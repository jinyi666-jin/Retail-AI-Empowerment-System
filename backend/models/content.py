"""
内容生产模型 - AI生成内容 + 修改记录
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Boolean
from sqlalchemy.sql import func
from .database import Base


class GeneratedContent(Base):
    __tablename__ = "generated_contents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, nullable=False, index=True)
    product_name = Column(String(255), default="")

    # 生成的内容
    title = Column(String(500), default="", comment="AI生成标题")
    detail_html = Column(Text, default="", comment="AI生成详情页文案")
    keywords = Column(JSON, default=list, comment="关键词列表")
    selling_points = Column(JSON, default=list, comment="提炼的卖点")

    # 合规校验
    compliance_status = Column(String(20), default="pending", comment="pending/passed/rejected")
    compliance_issues = Column(JSON, default=list, comment="合规问题列表")
    compliance_iterations = Column(Integer, default=0, comment="合规迭代次数")

    # 状态
    status = Column(String(20), default="draft", comment="draft/review/published/rejected")
    batch_id = Column(String(50), default="", index=True, comment="批量生成批次ID")

    # 元数据
    source_material = Column(JSON, default=dict, comment="原始素材")
    generation_log = Column(JSON, default=list, comment="生成过程日志")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ContentRevision(Base):
    __tablename__ = "content_revisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    content_id = Column(Integer, nullable=False, index=True)
    editor_type = Column(String(20), default="ai", comment="ai / human")
    editor_id = Column(Integer, default=0)
    editor_name = Column(String(100), default="")
    field_changed = Column(String(50), default="", comment="修改的字段")
    old_value = Column(Text, default="")
    new_value = Column(Text, default="")
    created_at = Column(DateTime, server_default=func.now())
