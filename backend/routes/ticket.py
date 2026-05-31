"""
售后工单路由
"""
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from models.database import create_session
from models.ticket import AfterSaleTicket, TicketOperationLog
from langgraph_workflows.ticket_processor import ticket_processor_workflow
from services.redis_service import redis_service

router = APIRouter(prefix="/api/tickets", tags=["售后工单"])


class TicketCreateRequest(BaseModel):
    user_id: int = 0
    user_name: str = ""
    order_id: str = ""
    product_id: int = 0
    product_name: str = ""
    user_request: str


class TicketHumanReview(BaseModel):
    ticket_id: int
    operator_id: int = 0
    operator_name: str = ""
    action: str  # approve / reject / modify
    human_reply: str = ""
    final_status: str = ""  # resolved / closed / reassign


@router.post("/create")
async def create_ticket(req: TicketCreateRequest):
    """创建售后工单并触发AI处理"""
    if not req.user_request or not req.user_request.strip():
        raise HTTPException(status_code=400, detail="用户诉求不能为空")

    db = create_session()
    try:
        # 生成工单编号
        ticket_no = f"TK{datetime.now().strftime('%Y%m%d%H%M%S')}{datetime.now().microsecond // 1000:04d}"

        # 创建工单
        ticket = AfterSaleTicket(
            ticket_no=ticket_no,
            user_id=req.user_id,
            user_name=req.user_name,
            order_id=req.order_id,
            product_id=req.product_id,
            product_name=req.product_name,
            user_request=req.user_request.strip(),
            status="processing",
        )
        db.add(ticket)
        db.flush()

        # 记录创建日志
        log = TicketOperationLog(
            ticket_id=ticket.id,
            operator_type="system",
            action="created",
            detail="工单创建，触发AI处理",
            before_status="",
            after_status="processing",
        )
        db.add(log)
        db.commit()

        # 触发AI工单处理工作流
        result = await ticket_processor_workflow.process({
            "ticket_id": ticket.id,
            "ticket_no": ticket_no,
            "user_id": req.user_id,
            "user_request": req.user_request.strip(),
            "order_id": req.order_id,
            "product_name": req.product_name,
        })

        # 更新工单AI处理结果
        ticket.main_category = result.get("main_category", "")
        ticket.sub_category = result.get("sub_category", "")
        ticket.tags = result.get("tags", [])
        ticket.risk_level = result.get("risk_level", "low")
        ticket.is_high_risk = result.get("is_high_risk", False)
        ticket.need_human = result.get("need_human", False)
        ticket.ai_diagnosis = result.get("ai_diagnosis", "")
        ticket.ai_suggestion = result.get("ai_suggestion", "")
        ticket.ai_reply = result.get("ai_reply", "")
        ticket.status = result.get("status", "pending")

        # 记录AI处理日志
        log = TicketOperationLog(
            ticket_id=ticket.id,
            operator_type="ai",
            action=f"classified_{ticket.main_category}",
            detail=f"分类: {ticket.main_category}/{ticket.sub_category}, 风险: {ticket.risk_level}, 需人工: {ticket.need_human}",
            before_status="processing",
            after_status=ticket.status,
        )
        db.add(log)
        db.commit()
        db.refresh(ticket)

        return {
            "success": True,
            "ticket": {
                "id": ticket.id,
                "ticket_no": ticket.ticket_no,
                "main_category": ticket.main_category,
                "sub_category": ticket.sub_category,
                "tags": ticket.tags,
                "risk_level": ticket.risk_level,
                "is_high_risk": ticket.is_high_risk,
                "need_human": ticket.need_human,
                "status": ticket.status,
                "ai_diagnosis": ticket.ai_diagnosis,
                "ai_reply": ticket.ai_reply,
            },
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@router.get("/list")
async def list_tickets(
    status: str = "",
    main_category: str = "",
    risk_level: str = "",
    need_human: bool = None,
    page: int = 1,
    page_size: int = 20,
):
    """查询工单列表"""
    db = create_session()
    try:
        query = db.query(AfterSaleTicket)
        if status:
            query = query.filter(AfterSaleTicket.status == status)
        if main_category:
            query = query.filter(AfterSaleTicket.main_category == main_category)
        if risk_level:
            query = query.filter(AfterSaleTicket.risk_level == risk_level)
        if need_human is not None:
            query = query.filter(AfterSaleTicket.need_human == need_human)

        total = query.count()
        tickets = query.order_by(AfterSaleTicket.created_at.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        return {
            "success": True,
            "total": total,
            "page": page,
            "page_size": page_size,
            "tickets": [{
                "id": t.id,
                "ticket_no": t.ticket_no,
                "user_name": t.user_name,
                "user_request": t.user_request[:200],
                "main_category": t.main_category,
                "sub_category": t.sub_category,
                "tags": t.tags,
                "risk_level": t.risk_level,
                "is_high_risk": t.is_high_risk,
                "need_human": t.need_human,
                "status": t.status,
                "ai_reply": t.ai_reply[:200] if t.ai_reply else "",
                "created_at": t.created_at.isoformat() if t.created_at else "",
            } for t in tickets],
        }
    finally:
        db.close()


@router.get("/{ticket_id}")
async def get_ticket(ticket_id: int):
    """获取工单详情"""
    db = create_session()
    try:
        ticket = db.query(AfterSaleTicket).filter(AfterSaleTicket.id == ticket_id).first()
        if not ticket:
            raise HTTPException(status_code=404, detail="工单不存在")

        # 获取操作日志
        logs = db.query(TicketOperationLog).filter(
            TicketOperationLog.ticket_id == ticket_id
        ).order_by(TicketOperationLog.created_at.asc()).all()

        return {
            "success": True,
            "ticket": {
                "id": ticket.id,
                "ticket_no": ticket.ticket_no,
                "user_id": ticket.user_id,
                "user_name": ticket.user_name,
                "order_id": ticket.order_id,
                "product_id": ticket.product_id,
                "product_name": ticket.product_name,
                "user_request": ticket.user_request,
                "main_category": ticket.main_category,
                "sub_category": ticket.sub_category,
                "tags": ticket.tags,
                "risk_level": ticket.risk_level,
                "is_high_risk": ticket.is_high_risk,
                "need_human": ticket.need_human,
                "status": ticket.status,
                "ai_diagnosis": ticket.ai_diagnosis,
                "ai_suggestion": ticket.ai_suggestion,
                "ai_reply": ticket.ai_reply,
                "human_reply": ticket.human_reply,
                "resolution": ticket.resolution,
                "created_at": ticket.created_at.isoformat() if ticket.created_at else "",
                "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else "",
            },
            "logs": [{
                "id": log.id,
                "operator_type": log.operator_type,
                "operator_name": log.operator_name,
                "action": log.action,
                "detail": log.detail,
                "before_status": log.before_status,
                "after_status": log.after_status,
                "created_at": log.created_at.isoformat() if log.created_at else "",
            } for log in logs],
        }
    finally:
        db.close()


@router.post("/review")
async def human_review(req: TicketHumanReview):
    """人工审核处理工单"""
    db = create_session()
    try:
        ticket = db.query(AfterSaleTicket).filter(AfterSaleTicket.id == req.ticket_id).first()
        if not ticket:
            raise HTTPException(status_code=404, detail="工单不存在")

        old_status = ticket.status

        # 更新工单
        ticket.human_reply = req.human_reply
        ticket.operator_id = req.operator_id
        ticket.operator_name = req.operator_name

        if req.final_status:
            ticket.status = req.final_status
            if req.final_status in ("resolved", "closed"):
                ticket.resolved_at = datetime.now()

        # 记录人工操作日志
        log = TicketOperationLog(
            ticket_id=ticket.id,
            operator_type="human",
            operator_id=req.operator_id,
            operator_name=req.operator_name,
            action=req.action,
            detail=req.human_reply,
            before_status=old_status,
            after_status=ticket.status,
        )
        db.add(log)

        # 更新工单context缓存
        redis_service.cache_ticket_context(ticket.id, {
            "status": ticket.status,
            "human_reply": ticket.human_reply,
            "operator_name": req.operator_name,
        })

        db.commit()

        return {"success": True, "message": "人工处理完成", "ticket_id": ticket.id, "status": ticket.status}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@router.get("/stats/summary")
async def ticket_stats():
    """工单统计摘要"""
    db = create_session()
    try:
        total = db.query(AfterSaleTicket).count()
        pending = db.query(AfterSaleTicket).filter(AfterSaleTicket.status == "pending").count()
        processing = db.query(AfterSaleTicket).filter(AfterSaleTicket.status == "processing").count()
        ai_closed = db.query(AfterSaleTicket).filter(AfterSaleTicket.status == "ai_closed").count()
        human_review = db.query(AfterSaleTicket).filter(AfterSaleTicket.status == "human_review").count()
        resolved = db.query(AfterSaleTicket).filter(AfterSaleTicket.status == "resolved").count()
        high_risk = db.query(AfterSaleTicket).filter(AfterSaleTicket.is_high_risk == True).count()

        category_stats = {}
        for mc in ["consulting", "refund", "complaint"]:
            category_stats[mc] = db.query(AfterSaleTicket).filter(
                AfterSaleTicket.main_category == mc
            ).count()

        return {
            "success": True,
            "total": total,
            "by_status": {
                "pending": pending,
                "processing": processing,
                "ai_closed": ai_closed,
                "human_review": human_review,
                "resolved": resolved,
            },
            "high_risk": high_risk,
            "by_category": category_stats,
        }
    finally:
        db.close()
