"""
AI商品内容自动化生产路由
"""
import uuid
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from models.database import create_session
from models.product import Product
from models.content import GeneratedContent, ContentRevision
from langgraph_workflows.content_generator import content_generator_workflow

router = APIRouter(prefix="/api/content", tags=["内容生产"])


class ContentGenerateRequest(BaseModel):
    product_id: int
    product_name: str = ""
    specs: dict = {}
    features: list = []
    images: list = []
    scenes: list = []
    extra_info: dict = {}


class BatchGenerateRequest(BaseModel):
    product_ids: list[int]


class ContentEditRequest(BaseModel):
    content_id: int
    editor_name: str = ""
    field: str  # title / detail_html
    new_value: str


@router.post("/generate")
async def generate_content(req: ContentGenerateRequest):
    """生成单个商品的内容（标题+详情页）"""
    product_data = {
        "product_id": req.product_id,
        "product_name": req.product_name,
        "specs": req.specs,
        "features": req.features,
        "images": req.images,
        "scenes": req.scenes,
        "extra_info": req.extra_info,
    }

    batch_id = f"BAT{datetime.now().strftime('%Y%m%d%H%M%S')}"

    # 执行内容生成工作流
    result = await content_generator_workflow.generate(product_data, batch_id)

    # 持久化到数据库
    db = create_session()
    try:
        content = GeneratedContent(
            product_id=req.product_id,
            product_name=req.product_name,
            title=result.get("title", ""),
            detail_html=result.get("detail_html", ""),
            keywords=result.get("keywords", []),
            selling_points=result.get("selling_points", []),
            compliance_status=result.get("compliance_status", "pending"),
            compliance_issues=result.get("compliance_issues", []),
            compliance_iterations=result.get("compliance_iterations", 0),
            status=result.get("status", "draft"),
            batch_id=batch_id,
            source_material=product_data,
            generation_log=result.get("generation_log", []),
        )
        db.add(content)
        db.flush()

        # 同步更新商品的AI内容
        product = db.query(Product).filter(Product.id == req.product_id).first()
        if product:
            product.ai_title = result.get("title", "")
            product.ai_detail = result.get("detail_html", "")

        db.commit()
        db.refresh(content)

        return {
            "success": True,
            "content": {
                "id": content.id,
                "product_id": content.product_id,
                "product_name": content.product_name,
                "title": content.title,
                "detail_html": content.detail_html,
                "keywords": content.keywords,
                "selling_points": content.selling_points,
                "compliance_status": content.compliance_status,
                "compliance_issues": content.compliance_issues,
                "compliance_iterations": content.compliance_iterations,
                "status": content.status,
                "batch_id": content.batch_id,
            },
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@router.post("/batch-generate")
async def batch_generate(req: BatchGenerateRequest):
    """批量生成商品内容（异步后台执行）"""
    batch_id = f"BAT{datetime.now().strftime('%Y%m%d%H%M%S')}"

    db = create_session()
    results = []
    try:
        for product_id in req.product_ids:
            product = db.query(Product).filter(Product.id == product_id).first()
            if not product:
                results.append({"product_id": product_id, "success": False, "error": "商品不存在"})
                continue

            product_data = {
                "product_id": product.id,
                "product_name": product.name,
                "specs": product.specs or {},
                "features": product.features or [],
                "images": product.image_urls or [],
                "scenes": product.scenes or [],
            }

            result = await content_generator_workflow.generate(product_data, batch_id)

            content = GeneratedContent(
                product_id=product.id,
                product_name=product.name,
                title=result.get("title", ""),
                detail_html=result.get("detail_html", ""),
                keywords=result.get("keywords", []),
                selling_points=result.get("selling_points", []),
                compliance_status=result.get("compliance_status", "pending"),
                compliance_issues=result.get("compliance_issues", []),
                compliance_iterations=result.get("compliance_iterations", 0),
                status=result.get("status", "draft"),
                batch_id=batch_id,
                source_material=product_data,
                generation_log=result.get("generation_log", []),
            )
            db.add(content)
            db.flush()

            product.ai_title = result.get("title", "")
            product.ai_detail = result.get("detail_html", "")

            results.append({
                "product_id": product.id,
                "product_name": product.name,
                "success": True,
                "content_id": content.id,
                "title": content.title[:100] if content.title else "",
            })

        db.commit()

        return {"success": True, "batch_id": batch_id, "total": len(req.product_ids), "results": results}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@router.get("/list")
async def list_contents(
    product_id: int = 0,
    status: str = "",
    page: int = 1,
    page_size: int = 20,
):
    """查询生成内容列表"""
    db = create_session()
    try:
        query = db.query(GeneratedContent)
        if product_id:
            query = query.filter(GeneratedContent.product_id == product_id)
        if status:
            query = query.filter(GeneratedContent.status == status)

        total = query.count()
        contents = query.order_by(GeneratedContent.created_at.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        return {
            "success": True,
            "total": total,
            "page": page,
            "page_size": page_size,
            "contents": [{
                "id": c.id,
                "product_id": c.product_id,
                "product_name": c.product_name,
                "title": c.title[:200] if c.title else "",
                "keywords": c.keywords,
                "compliance_status": c.compliance_status,
                "compliance_iterations": c.compliance_iterations,
                "status": c.status,
                "batch_id": c.batch_id,
                "created_at": c.created_at.isoformat() if c.created_at else "",
            } for c in contents],
        }
    finally:
        db.close()


@router.get("/{content_id}")
async def get_content(content_id: int):
    """获取生成内容详情"""
    db = create_session()
    try:
        content = db.query(GeneratedContent).filter(GeneratedContent.id == content_id).first()
        if not content:
            raise HTTPException(status_code=404, detail="内容不存在")

        revisions = db.query(ContentRevision).filter(
            ContentRevision.content_id == content_id
        ).order_by(ContentRevision.created_at.desc()).all()

        return {
            "success": True,
            "content": {
                "id": content.id,
                "product_id": content.product_id,
                "product_name": content.product_name,
                "title": content.title,
                "detail_html": content.detail_html,
                "keywords": content.keywords,
                "selling_points": content.selling_points,
                "compliance_status": content.compliance_status,
                "compliance_issues": content.compliance_issues,
                "compliance_iterations": content.compliance_iterations,
                "status": content.status,
                "batch_id": content.batch_id,
                "generation_log": content.generation_log,
                "created_at": content.created_at.isoformat() if content.created_at else "",
                "updated_at": content.updated_at.isoformat() if content.updated_at else "",
            },
            "revisions": [{
                "id": r.id,
                "editor_type": r.editor_type,
                "editor_name": r.editor_name,
                "field_changed": r.field_changed,
                "old_value": r.old_value[:500] if r.old_value else "",
                "new_value": r.new_value[:500] if r.new_value else "",
                "created_at": r.created_at.isoformat() if r.created_at else "",
            } for r in revisions],
        }
    finally:
        db.close()


@router.post("/edit")
async def edit_content(req: ContentEditRequest):
    """人工编辑内容（保存修改记录）"""
    db = create_session()
    try:
        content = db.query(GeneratedContent).filter(GeneratedContent.id == req.content_id).first()
        if not content:
            raise HTTPException(status_code=404, detail="内容不存在")

        old_value = getattr(content, req.field, "")
        setattr(content, req.field, req.new_value)

        revision = ContentRevision(
            content_id=content.id,
            editor_type="human",
            editor_name=req.editor_name,
            field_changed=req.field,
            old_value=old_value,
            new_value=req.new_value,
        )
        db.add(revision)
        db.commit()

        return {"success": True, "message": "编辑保存成功", "content_id": content.id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@router.delete("/{content_id}")
async def delete_content(content_id: int):
    """删除生成内容"""
    db = create_session()
    try:
        content = db.query(GeneratedContent).filter(GeneratedContent.id == content_id).first()
        if not content:
            raise HTTPException(status_code=404, detail="内容不存在")

        db.query(ContentRevision).filter(ContentRevision.content_id == content_id).delete()
        db.delete(content)
        db.commit()

        return {"success": True, "message": "内容已删除"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()
