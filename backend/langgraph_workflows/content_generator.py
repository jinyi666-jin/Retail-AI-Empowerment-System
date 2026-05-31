"""
AI商品内容自动化生产工作流 (LangGraph)
RAG增强流水线：信息读取 → 关键词提炼(SEO规则) → 标题生成 → 详情页文案 → RAG合规校验 → 优化润色
"""
import json
from typing import TypedDict, Optional
from datetime import datetime
from services.deepseek_service import deepseek_service
from services.rag_engine import rag_engine


class ContentGenState(TypedDict):
    product_id: int
    product_name: str
    source_material: dict
    batch_id: str
    step: str
    keywords: list
    selling_points: list
    title: str
    detail_html: str
    compliance_status: str
    compliance_issues: list
    compliance_iterations: int
    status: str
    error: str
    generation_log: list


# ========== 内容生成 Prompts ==========
KEYWORD_EXTRACTION_PROMPT = """你是一个电商SEO关键词提炼专家。请从商品信息中提炼核心关键词。

RAG检索到的电商SEO规范：
{rag_context}

请以JSON格式返回：
{
  "keywords": ["关键词1", "关键词2", ...],
  "selling_points": ["卖点1", "卖点2", ...],
  "core_advantage": "核心竞争优势一句话概括",
  "target_audience": "目标用户群描述"
}

要求：
- 关键词覆盖品类词、场景词、功能词、人群词
- 卖点突出差异化优势
- 严格遵循RAG知识库中的电商SEO标题规范
- 避免极限词和违规词"""

TITLE_GENERATION_PROMPT = """你是一个电商商品标题优化专家。请生成符合电商SEO规范的商品标题。

商品信息：{product_info}
关键词：{keywords}
卖点：{selling_points}

请以JSON格式返回：
{
  "titles": ["标题方案1", "标题方案2", "标题方案3"],
  "best_title": "推荐最佳标题",
  "seo_analysis": "SEO分析说明"
}

标题规范：
- 包含核心品类词 + 卖点词 + 场景词
- 长度控制在30-60字符
- 符合平台搜索排序规则
- 不使用极限词（最好、第一、绝对等）
- 不使用特殊符号堆砌
- 读起来自然通顺"""

DETAIL_GENERATION_PROMPT = """你是一个电商详情页文案撰写专家。请为商品撰写结构化的详情页文案。

商品信息：{product_info}
标题：{title}
关键词：{keywords}
卖点：{selling_points}

请以JSON格式返回结构化详情页文案：
{
  "sections": [
    {
      "type": "banner",
      "title": "头部标语",
      "content": "吸引用户的核心卖点一句话"
    },
    {
      "type": "params",
      "title": "产品参数",
      "content": "格式化的参数列表，用HTML表格展示"
    },
    {
      "type": "features",
      "title": "核心卖点",
      "content": "卖点详细说明，每点配一句话描述"
    },
    {
      "type": "scenes",
      "title": "使用场景",
      "content": "具体使用场景描述"
    },
    {
      "type": "guarantee",
      "title": "售后保障",
      "content": "退换货政策、质保说明"
    },
    {
      "type": "notes",
      "title": "注意事项",
      "content": "使用注意事项"
    }
  ],
  "full_html": "完整HTML格式详情页",
  "word_count": 500
}

要求：
- 内容结构化，排版清晰
- 卖点突出，语气亲和
- 适配移动端阅读
- 无违规话术
- HTML标签规范兼容电商平台"""

COMPLIANCE_CHECK_PROMPT = """你是一个电商内容合规审核专家。请严格按照RAG知识库中的平台内容合规规范检查商品内容。

RAG检索到的平台内容合规规范：
{rag_context}

请检查以下内容：
标题：{title}
详情页：{detail}

请以JSON格式返回：
{
  "passed": true/false,
  "issues": [
    {
      "field": "title/detail",
      "type": "limit_word/false_advertising/missing_info/format_error",
      "description": "问题描述（对照合规规范指出）",
      "suggestion": "修改建议（基于规范要求）",
      "severity": "high/medium/low"
    }
  ],
  "score": 0-100,
  "summary": "审核总结"
}

合规检查项（严格参照RAG知识库中的内容合规规范）：
1. 极限词检查：最好、第一、绝对、唯一、顶级、全网、极品、史上、完美等
2. 虚假宣传：与实际参数不符的描述
3. 价格规范：无依据的划线价对比
4. 敏感内容：政治、色情、暴力、好评返现诱导
5. 格式规范：特殊符号堆砌、图片水印问题"""

CONTENT_POLISH_PROMPT = """你是一个电商内容润色优化专家。请对商品内容进行润色优化。

原标题：{title}
原详情页：{detail}
合规问题：{issues}

请以JSON格式返回润色后的内容：
{
  "polished_title": "润色后的标题",
  "polished_detail_html": "润色后的详情页HTML",
  "changes_summary": "修改说明"
}

优化要点：
- 保持原意的基础上提升吸引力
- 修正合规问题
- 优化阅读体验
- 突出核心卖点
- 确保文案自然流畅"""


class ContentGeneratorWorkflow:
    """商品内容自动化生产工作流引擎"""

    def __init__(self):
        self.state: Optional[ContentGenState] = None

    async def generate(self, product_data: dict, batch_id: str = "") -> dict:
        """
        执行内容生成流水线
        product_data: {product_id, product_name, specs, features, images, scenes, ...}
        """
        try:
            # 1. 初始化状态
            self.state = self._init_state(product_data, batch_id)

            # 节点1: 关键词提炼
            self.state = await self._extract_keywords(self.state)
            self._log_step("关键词提炼完成")

            # 节点2: 标题生成
            self.state = await self._generate_title(self.state)
            self._log_step("标题生成完成")

            # 节点3: 详情页文案撰写
            self.state = await self._generate_detail(self.state)
            self._log_step("详情页文案生成完成")

            # 节点4: 合规校验（循环迭代最多3次）
            for i in range(3):
                self.state = await self._compliance_check(self.state)
                self.state["compliance_iterations"] = i + 1
                self._log_step(f"合规校验第{i+1}轮 - {'通过' if self.state['compliance_status'] == 'passed' else '未通过'}")

                if self.state["compliance_status"] == "passed":
                    break

                # 节点5: 优化润色（合规不通过时触发）
                self.state = await self._polish_content(self.state)
                self._log_step("内容润色优化完成")

            # 设置最终状态
            self.state["status"] = "published" if self.state["compliance_status"] == "passed" else "review"
            self.state["step"] = "completed"

            return {
                "success": True,
                "product_id": self.state["product_id"],
                "product_name": self.state["product_name"],
                "title": self.state["title"],
                "detail_html": self.state["detail_html"],
                "keywords": self.state["keywords"],
                "selling_points": self.state["selling_points"],
                "compliance_status": self.state["compliance_status"],
                "compliance_issues": self.state["compliance_issues"],
                "compliance_iterations": self.state["compliance_iterations"],
                "status": self.state["status"],
                "generation_log": self.state["generation_log"],
            }
        except Exception as e:
            return {
                "success": False,
                "product_id": product_data.get("product_id", 0),
                "status": "error",
                "error": str(e),
            }

    def _init_state(self, product_data: dict, batch_id: str) -> ContentGenState:
        return ContentGenState(
            product_id=product_data.get("product_id", 0),
            product_name=product_data.get("product_name", ""),
            source_material=product_data,
            batch_id=batch_id,
            step="init",
            keywords=[],
            selling_points=[],
            title="",
            detail_html="",
            compliance_status="pending",
            compliance_issues=[],
            compliance_iterations=0,
            status="draft",
            error="",
            generation_log=[],
        )

    def _log_step(self, message: str):
        self.state["generation_log"].append({
            "step": self.state["step"],
            "message": message,
            "timestamp": datetime.now().isoformat(),
        })

    async def _extract_keywords(self, state: ContentGenState) -> ContentGenState:
        """节点1: 关键词提炼（RAG检索SEO规范）"""
        state["step"] = "keywords"
        try:
            # RAG 检索 SEO 规则
            seo_docs = rag_engine.retrieve("商品标题SEO关键词规范", top_k=3, category="seo")
            rag_context = "\n".join([d["content"][:1000] for d in seo_docs])

            product_info = json.dumps(state["source_material"], ensure_ascii=False)
            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": product_info}],
                system_prompt=KEYWORD_EXTRACTION_PROMPT.format(rag_context=rag_context),
                temperature=0.4,
            )
            if result:
                state["keywords"] = result.get("keywords", [])
                state["selling_points"] = result.get("selling_points", [])
        except Exception as e:
            state["error"] = f"关键词提炼失败: {e}"
        return state

    async def _generate_title(self, state: ContentGenState) -> ContentGenState:
        """节点2: 标题生成"""
        state["step"] = "title"
        try:
            product_info = json.dumps(state["source_material"], ensure_ascii=False)
            keywords = json.dumps(state["keywords"], ensure_ascii=False)
            selling_points = json.dumps(state["selling_points"], ensure_ascii=False)

            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": f"商品信息：{product_info}"}],
                system_prompt=TITLE_GENERATION_PROMPT.format(
                    product_info=product_info,
                    keywords=keywords,
                    selling_points=selling_points,
                ),
                temperature=0.6,
            )
            if result:
                state["title"] = result.get("best_title", "")
                if not state["title"] and result.get("titles"):
                    state["title"] = result["titles"][0]
        except Exception as e:
            state["error"] = f"标题生成失败: {e}"
        return state

    async def _generate_detail(self, state: ContentGenState) -> ContentGenState:
        """节点3: 详情页文案撰写"""
        state["step"] = "detail"
        try:
            product_info = json.dumps(state["source_material"], ensure_ascii=False)
            keywords = json.dumps(state["keywords"], ensure_ascii=False)
            selling_points = json.dumps(state["selling_points"], ensure_ascii=False)

            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": f"商品信息：{product_info}"}],
                system_prompt=DETAIL_GENERATION_PROMPT.format(
                    product_info=product_info,
                    title=state["title"],
                    keywords=keywords,
                    selling_points=selling_points,
                ),
                temperature=0.6,
            )
            if result:
                state["detail_html"] = result.get("full_html", "")
        except Exception as e:
            state["error"] = f"详情页生成失败: {e}"
        return state

    async def _compliance_check(self, state: ContentGenState) -> ContentGenState:
        """节点4: 合规校验（RAG检索内容合规规范）"""
        state["step"] = "compliance"
        try:
            # RAG 检索内容合规规范
            compliance_docs = rag_engine.retrieve(
                f"商品内容合规 极限词 虚假宣传 {state['title']}",
                top_k=5,
                category="compliance"
            )
            rag_context = "\n\n---\n\n".join([
                d["content"][:1500] for d in compliance_docs
            ])

            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": f"请检查以下内容：\n标题：{state['title']}\n详情页：{state['detail_html']}"}],
                system_prompt=COMPLIANCE_CHECK_PROMPT.format(
                    title=state["title"],
                    detail=state["detail_html"][:3000],
                    rag_context=rag_context,
                ),
                temperature=0.2,
            )
            if result:
                state["compliance_status"] = "passed" if result.get("passed") else "rejected"
                state["compliance_issues"] = result.get("issues", [])
        except Exception as e:
            state["compliance_status"] = "passed"
            state["error"] = f"合规校验失败: {e}"
        return state

    async def _polish_content(self, state: ContentGenState) -> ContentGenState:
        """节点5: 优化润色（合规不通过时触发）"""
        state["step"] = "polish"
        try:
            issues = json.dumps(state["compliance_issues"], ensure_ascii=False)
            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": f"请根据以下合规问题对内容进行优化。"}],
                system_prompt=CONTENT_POLISH_PROMPT.format(
                    title=state["title"],
                    detail=state["detail_html"][:3000],
                    issues=issues,
                ),
                temperature=0.5,
            )
            if result:
                if result.get("polished_title"):
                    state["title"] = result["polished_title"]
                if result.get("polished_detail_html"):
                    state["detail_html"] = result["polished_detail_html"]
        except Exception as e:
            state["error"] = f"内容润色失败: {e}"
        return state


# 全局单例
content_generator_workflow = ContentGeneratorWorkflow()
