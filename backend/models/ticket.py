"""
售后工单模型 - 全量工单信息 + 分类标签 + 处理流程 + AI/人工记录
"""
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Boolean
from sqlalchemy.sql import func
from .database import Base


class AfterSaleTicket(Base):
    __tablename__ = "after_sale_tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_no = Column(String(50), unique=True, nullable=False, index=True, comment="工单编号")
    user_id = Column(Integer, default=0)
    user_name = Column(String(100), default="")
    order_id = Column(String(100), default="", comment="关联订单号")
    product_id = Column(Integer, default=0)
    product_name = Column(String(255), default="")

    # 工单分类
    main_category = Column(String(50), default="", comment="主分类: consulting/refund/complaint")
    sub_category = Column(String(100), default="", comment="子分类: logistics/quality/size/attitude/false_advertising")
    tags = Column(JSON, default=list, comment="自动打的工单标签")

    # 用户诉求
    user_request = Column(Text, default="", comment="用户原始诉求")
    ai_diagnosis = Column(Text, default="", comment="AI研判结果")
    ai_suggestion = Column(Text, default="", comment="AI处理建议")

    # 处理状态
    status = Column(String(30), default="pending", comment="pending/processing/ai_closed/human_review/resolved/closed")
    risk_level = Column(String(20), default="low", comment="low/medium/high")
    is_high_risk = Column(Boolean, default=False, comment="是否高风险工单")
    need_human = Column(Boolean, default=False, comment="是否需要人工介入")

    # 处理记录
    ai_reply = Column(Text, default="", comment="AI自动回复内容")
    human_reply = Column(Text, default="", comment="人工处理意见")
    resolution = Column(Text, default="", comment="最终处理结果")

    # 对话记录
    conversation_history = Column(JSON, default=list, comment="完整对话记录")

    # 操作者
    operator_id = Column(Integer, default=0, comment="处理人ID")
    operator_name = Column(String(100), default="")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    resolved_at = Column(DateTime, nullable=True)


class TicketOperationLog(Base):
    __tablename__ = "ticket_operation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(Integer, nullable=False, index=True)
    operator_type = Column(String(20), default="ai", comment="ai / human")
    operator_id = Column(Integer, default=0)
    operator_name = Column(String(100), default="")
    action = Column(String(50), default="", comment="操作类型")
    detail = Column(Text, default="", comment="操作详情")
    before_status = Column(String(30), default="")
    after_status = Column(String(30), default="")
    created_at = Column(DateTime, server_default=func.now())
