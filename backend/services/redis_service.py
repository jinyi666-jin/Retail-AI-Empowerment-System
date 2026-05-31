"""
Redis 服务 - 会话缓存、对话记录、临时偏好管理
当 Redis 不可用时自动降级为内存缓存
"""
import json
import time
import redis
from config import REDIS_HOST, REDIS_PORT, REDIS_DB, REDIS_PASSWORD, REDIS_SESSION_TTL


class RedisService:
    def __init__(self):
        self.client = None
        self._connected = None
        # 内存缓存（Redis 不可用时的降级方案）
        self._memory_store = {}
        self._memory_expires = {}

    def _try_connect(self):
        """尝试连接 Redis，失败则使用内存缓存"""
        if self._connected is not None:
            return self._connected
        try:
            self.client = redis.Redis(
                host=REDIS_HOST,
                port=REDIS_PORT,
                db=REDIS_DB,
                password=REDIS_PASSWORD or None,
                decode_responses=True,
                socket_connect_timeout=2,
            )
            self.client.ping()
            self._connected = True
            print("[OK] Redis 连接成功")
        except Exception:
            self._connected = False
            print("[WARN] Redis 不可用，使用内存缓存（重启后数据丢失）")
        return self._connected

    def ping(self) -> bool:
        return self._try_connect()

    def _get_key(self, key: str) -> str | None:
        if self._try_connect():
            return self.client.get(key)
        else:
            # 检查内存缓存是否过期
            if key in self._memory_store:
                expires = self._memory_expires.get(key, 0)
                if expires > time.time():
                    return self._memory_store[key]
            return None

    def _set_key(self, key: str, value: str, ttl: int = None):
        if self._try_connect():
            self.client.set(key, value, ex=ttl or REDIS_SESSION_TTL)
        else:
            self._memory_store[key] = value
            self._memory_expires[key] = time.time() + (ttl or REDIS_SESSION_TTL)

    def _delete_key(self, key: str):
        if self._try_connect():
            self.client.delete(key)
        else:
            self._memory_store.pop(key, None)
            self._memory_expires.pop(key, None)

    # ========== 会话管理 ==========
    def get_session(self, session_id: str) -> dict:
        data = self._get_key(f"session:{session_id}")
        if data:
            return json.loads(data)
        return {}

    def save_session(self, session_id: str, data: dict, ttl: int = None):
        self._set_key(f"session:{session_id}", json.dumps(data, ensure_ascii=False), ttl)

    def delete_session(self, session_id: str):
        self._delete_key(f"session:{session_id}")

    # ========== 对话记录 ==========
    def get_conversation(self, session_id: str) -> list:
        data = self._get_key(f"conversation:{session_id}")
        if data:
            return json.loads(data)
        return []

    def append_conversation(self, session_id: str, role: str, content: str):
        key = f"conversation:{session_id}"
        history = self.get_conversation(session_id)
        history.append({"role": role, "content": content})
        self._set_key(key, json.dumps(history, ensure_ascii=False))

    def get_conversation_text(self, session_id: str) -> str:
        history = self.get_conversation(session_id)
        lines = []
        for msg in history:
            role_label = "用户" if msg["role"] == "user" else "AI助手"
            lines.append(f"{role_label}: {msg['content']}")
        return "\n".join(lines)

    # ========== 临时偏好 ==========
    def get_temp_preferences(self, session_id: str) -> dict:
        data = self._get_key(f"prefs:{session_id}")
        if data:
            return json.loads(data)
        return {}

    def update_temp_preferences(self, session_id: str, prefs: dict):
        key = f"prefs:{session_id}"
        existing = self.get_temp_preferences(session_id)
        existing.update(prefs)
        self._set_key(key, json.dumps(existing, ensure_ascii=False))

    # ========== 工单临时缓存 ==========
    def cache_ticket_context(self, ticket_id: int, context: dict):
        self._set_key(f"ticket:{ticket_id}", json.dumps(context, ensure_ascii=False))

    def get_ticket_context(self, ticket_id: int) -> dict:
        data = self._get_key(f"ticket:{ticket_id}")
        if data:
            return json.loads(data)
        return {}

    # ========== 登录 Token ==========
    def cache_token(self, token: str, user_info: dict, ttl: int):
        self._set_key(f"token:{token}", json.dumps(user_info, ensure_ascii=False), ttl)

    def get_token(self, token: str) -> dict:
        data = self._get_key(f"token:{token}")
        if data:
            return json.loads(data)
        return {}

    def revoke_token(self, token: str):
        self._delete_key(f"token:{token}")


# 全局单例
redis_service = RedisService()
