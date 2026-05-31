"""
认证路由 - 登录/登出/Token验证
"""
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from jose import jwt, JWTError
from config import ADMIN_USERNAME, ADMIN_PASSWORD, SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from services.redis_service import redis_service

router = APIRouter(prefix="/api/auth", tags=["认证"])


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    success: bool
    token: str = ""
    username: str = ""
    role: str = ""
    message: str = ""


def create_token(username: str, role: str) -> str:
    """生成JWT Token"""
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": username,
        "role": role,
        "exp": expire,
        "iat": datetime.utcnow(),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    # 缓存Token到Redis
    redis_service.cache_token(token, {"username": username, "role": role}, ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    return token


def verify_token(token: str) -> dict:
    """验证JWT Token - 先查Redis，再验证JWT"""
    cached = redis_service.get_token(token)
    if cached:
        return cached

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {"username": payload.get("sub"), "role": payload.get("role")}
    except JWTError:
        raise HTTPException(status_code=401, detail="Token无效或已过期")


def get_current_user(token: str = "") -> dict:
    """获取当前登录用户（依赖注入）"""
    if not token:
        raise HTTPException(status_code=401, detail="未提供认证Token")
    return verify_token(token)


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest):
    """登录接口 - 校验用户名密码"""
    if not req.username or not req.username.strip():
        return LoginResponse(success=False, message="用户名不能为空")

    if not req.password:
        return LoginResponse(success=False, message="密码不能为空")

    if req.username.strip() != ADMIN_USERNAME:
        return LoginResponse(success=False, message="用户名错误")

    if req.password != ADMIN_PASSWORD:
        return LoginResponse(success=False, message="密码错误")

    # 登录成功
    token = create_token(req.username.strip(), "admin")
    return LoginResponse(
        success=True,
        token=token,
        username=req.username.strip(),
        role="admin",
        message="登录成功",
    )


@router.post("/logout")
async def logout(token: str = ""):
    """登出 - 撤销Token"""
    if token:
        redis_service.revoke_token(token)
    return {"success": True, "message": "已登出"}


@router.get("/verify")
async def verify(token: str = ""):
    """验证Token是否有效"""
    try:
        user = verify_token(token)
        return {"success": True, "username": user["username"], "role": user["role"]}
    except HTTPException:
        return {"success": False, "message": "Token无效"}
