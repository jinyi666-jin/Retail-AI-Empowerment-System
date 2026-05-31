"""
用户模型 - 用户基础信息 + 长期消费偏好
"""
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, JSON
from sqlalchemy.sql import func
from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="user", comment="admin / user / operator")
    display_name = Column(String(100), default="")
    phone = Column(String(20), default="")
    email = Column(String(100), default="")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    price_range_min = Column(Float, default=0.0, comment="价格区间-最低")
    price_range_max = Column(Float, default=99999.0, comment="价格区间-最高")
    preferred_categories = Column(JSON, default=list, comment="偏好品类列表")
    preferred_styles = Column(JSON, default=list, comment="风格偏好")
    preferred_brands = Column(JSON, default=list, comment="品牌偏好")
    usage_scenarios = Column(JSON, default=list, comment="使用场景")
    functional_needs = Column(JSON, default=list, comment="功能需求")
    purchase_history = Column(JSON, default=list, comment="购买历史摘要")
    browse_history = Column(JSON, default=list, comment="浏览历史摘要")
    extra_profile = Column(JSON, default=dict, comment="扩展偏好数据")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
