"""
数据库引擎与基础模型
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from config import DATABASE_URL

Base = declarative_base()

# 使用可变容器存储，避免 import 引用问题
_store = {"engine": None, "SessionLocal": None}


def _lazy_init():
    """延迟初始化数据库引擎（避免导入时报错）"""
    if _store["engine"] is None:
        try:
            _store["engine"] = create_engine(DATABASE_URL, pool_size=10, max_overflow=20, pool_recycle=3600)
            _store["SessionLocal"] = sessionmaker(autocommit=False, autoflush=False, bind=_store["engine"])
        except Exception as e:
            raise RuntimeError(f"数据库连接失败: {e}")


def create_session():
    """创建新的数据库会话（便捷方法）"""
    _lazy_init()
    return _store["SessionLocal"]()


def get_db():
    """获取数据库会话（FastAPI 依赖注入）"""
    _lazy_init()
    db = _store["SessionLocal"]()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库表结构"""
    try:
        _lazy_init()
        Base.metadata.create_all(bind=_store["engine"])
    except Exception as e:
        raise RuntimeError(f"数据库表初始化失败: {e}")
