"""
商品模型 - 商品参数 + 品类 + 卖点（RAG 知识库数据源）
"""
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, JSON, Boolean
from sqlalchemy.sql import func
from .database import Base


class ProductCategory(Base):
    __tablename__ = "product_categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    parent_id = Column(Integer, default=0)
    description = Column(Text, default="")
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    category_id = Column(Integer, nullable=False, index=True)
    category_name = Column(String(100), default="")
    brand = Column(String(100), default="")
    price = Column(Float, nullable=False, default=0.0)
    original_price = Column(Float, default=0.0)
    stock = Column(Integer, default=0)
    sales_count = Column(Integer, default=0)
    image_urls = Column(JSON, default=list)
    specs = Column(JSON, default=dict, comment="规格参数")
    features = Column(JSON, default=list, comment="卖点列表")
    description = Column(Text, default="", comment="商品描述")
    detail_html = Column(Text, default="", comment="详情页HTML")
    scenes = Column(JSON, default=list, comment="适用场景")
    style_tags = Column(JSON, default=list, comment="风格标签")
    quality_level = Column(String(20), default="standard", comment="品质等级")
    target_user = Column(String(50), default="", comment="目标用户群")
    is_active = Column(Boolean, default=True)
    ai_title = Column(String(500), default="", comment="AI生成标题")
    ai_detail = Column(Text, default="", comment="AI生成详情")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
