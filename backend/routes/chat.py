"""
对话/智能导购路由
"""
import uuid
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from langgraph_workflows.shopping_guide import shopping_guide_workflow
from services.redis_service import redis_service
from services.deepseek_service import deepseek_service
from models.database import create_session
from models.product import Product
from models.user import UserPreference

router = APIRouter(prefix="/api/chat", tags=["智能导购"])


class ChatRequest(BaseModel):
    session_id: str = ""
    user_id: int = 0
    message: str


class ChatResponse(BaseModel):
    success: bool
    session_id: str = ""
    response: str = ""
    products: list = []
    branch: str = ""
    preferences: dict = {}
    error: str = ""


@router.post("/send", response_model=ChatResponse)
async def send_message(req: ChatRequest):
    """发送导购对话消息"""
    if not req.message or not req.message.strip():
        return ChatResponse(success=False, error="消息不能为空")

    # 生成或使用已有session_id
    session_id = req.session_id or f"sg_{uuid.uuid4().hex[:12]}"

    # 保存用户消息到Redis
    redis_service.append_conversation(session_id, "user", req.message.strip())

    # 执行导购工作流
    result = await shopping_guide_workflow.run(
        session_id=session_id,
        user_input=req.message.strip(),
        user_id=req.user_id,
    )

    return ChatResponse(
        success=result["success"],
        session_id=session_id,
        response=result["response"],
        products=result["products"],
        branch=result.get("branch", ""),
        preferences=result.get("preferences", {}),
        error=result.get("error", ""),
    )


@router.get("/history")
async def get_history(session_id: str):
    """获取对话历史"""
    history = redis_service.get_conversation(session_id)
    return {"success": True, "session_id": session_id, "history": history}


@router.delete("/history")
async def clear_history(session_id: str):
    """清空对话历史"""
    redis_service.delete_session(session_id)
    redis_service.client.delete(f"conversation:{session_id}")
    redis_service.client.delete(f"prefs:{session_id}")
    return {"success": True, "message": "对话历史已清空"}


@router.get("/preferences")
async def get_preferences(session_id: str, user_id: int = 0):
    """获取用户偏好（临时+长期）"""
    temp = redis_service.get_temp_preferences(session_id)
    long_term = {}
    if user_id:
        db = create_session()
        try:
            pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
            if pref:
                long_term = {
                    "price_range_min": pref.price_range_min,
                    "price_range_max": pref.price_range_max,
                    "categories": pref.preferred_categories,
                    "styles": pref.preferred_styles,
                    "brands": pref.preferred_brands,
                    "scenes": pref.usage_scenarios,
                    "functional_needs": pref.functional_needs,
                }
        finally:
            db.close()

    return {"success": True, "temporary": temp, "long_term": long_term}


@router.get("/products/search")
async def search_products(keyword: str = "", category: str = "", page: int = 1, page_size: int = 20):
    """商品搜索（用于导购兜底）"""
    db = create_session()
    try:
        query = db.query(Product).filter(Product.is_active == True)
        if keyword:
            query = query.filter(
                Product.name.contains(keyword) | Product.description.contains(keyword)
            )
        if category:
            query = query.filter(Product.category_name == category)

        total = query.count()
        products = query.offset((page - 1) * page_size).limit(page_size).all()

        return {
            "success": True,
            "total": total,
            "page": page,
            "page_size": page_size,
            "products": [{
                "id": p.id,
                "name": p.name,
                "price": p.price,
                "original_price": p.original_price,
                "category": p.category_name,
                "brand": p.brand,
                "image_urls": p.image_urls,
                "features": p.features,
                "sales_count": p.sales_count,
            } for p in products],
        }
    finally:
        db.close()
