"""
AI售后工单智能处理工作流 (LangGraph)
RAG检索售后规则 → 自动分类 → 条件分支 → 自动处理/人工介入 → 闭环
"""
import json
from typing import TypedDict, Optional
from datetime import datetime
from services.deepseek_service import deepseek_service
from services.redis_service import redis_service
from services.rag_engine import rag_engine


class TicketState(TypedDict):
    ticket_id: int
    ticket_no: str
    user_id: int
    user_request: str
    conversation_history: list
    main_category: str
    sub_category: str
    tags: list
    risk_level: str
    is_high_risk: bool
    need_human: bool
    ai_diagnosis: str
    ai_suggestion: str
    ai_reply: str
    status: str
    error: str


# ========== 工单处理 Prompts ==========
TICKET_CLASSIFICATION_PROMPT = """你是一个电商售后工单智能分类系统。根据用户诉求和RAG检索到的售后规则，自动将工单分类并打标签。

RAG检索到的售后处理规则：
{rag_context}

请以JSON格式返回：
{
  "main_category": "consulting/refund/complaint",
  "sub_category": "logistics/quality/size/usage/attitude/false_advertising/other",
  "tags": ["标签1", "标签2"],
  "risk_level": "low/medium/high",
  "is_high_risk": false,
  "need_human": false,
  "reasoning": "分类理由（结合售后规则说明）"
}

分类规则（严格参照RAG知识库中的售后规则）：
- consulting(商品咨询): 使用、参数、库存等咨询问题 → 低风险，可AI自动处理
- refund(退换货): 物流问题、质量问题、尺码问题 → 中低风险，AI校验后处理
- complaint(投诉维权): 态度投诉、虚假宣传、严重质量问题、大额赔付 → 高风险，需要人工介入

高风险判定（参照售后规则中的升级条件）：
- 涉及金额超过500元赔付/退款
- 投诉类型为虚假宣传、欺诈
- 用户情绪激烈、提及12315/平台投诉/法律途径
- 涉及人身安全的质量问题"""

TICKET_AUTO_REPLY_PROMPT = """你是一个电商售后客服。请根据工单分类和RAG知识库中的售后规则，自动生成专业的回复。

工单信息：
- 分类：{main_category} / {sub_category}
- 风险等级：{risk_level}
- 用户诉求：{user_request}

RAG检索到的售后规则（必须基于此规则回复）：
{rag_context}

回复规则：
1. 咨询类：基于售后规则准确解答问题，提供操作指引
2. 退换货：严格按照平台退换货政策告知流程、时效、运费承担
3. 投诉类（低风险）：表达歉意，说明处理方案，安抚用户情绪
4. 语气专业、礼貌、真诚
5. 不要做出超出平台规则的承诺
6. 需要用户操作的步骤要清晰明确，引用具体规则条款"""

TICKET_RISK_ASSESSMENT_PROMPT = """你是一个电商售后工单风险评估专家。请对工单进行深度风险评估。

工单信息：
- 用户诉求：{user_request}
- 初步分类：{main_category} / {sub_category}
- 订单信息：{order_info}

请以JSON格式返回：
{
  "final_risk_level": "low/medium/high",
  "is_high_risk": false,
  "need_human_intervention": false,
  "risk_factors": ["风险因素"],
  "recommended_action": "auto_resolve/escalate/human_review",
  "analysis": "详细分析"
}"""


class TicketProcessorWorkflow:
    """售后工单处理工作流引擎"""

    def __init__(self):
        self.state: Optional[TicketState] = None

    async def process(self, ticket_data: dict) -> dict:
        """
        执行工单处理工作流
        ticket_data: {ticket_id, ticket_no, user_id, user_request, order_id, product_name, ...}
        """
        try:
            # 1. 初始化状态
            self.state = self._init_state(ticket_data)

            # 2. 工单智能分类
            self.state = await self._classify_ticket(self.state)

            # 3. 风险评估
            self.state = await self._assess_risk(self.state)

            # 4. 条件分支：自动处理 or 人工介入
            if self.state["need_human"] or self.state["is_high_risk"]:
                self.state["status"] = "human_review"
                self.state = await self._prepare_human_handoff(self.state)
            else:
                self.state = await self._auto_resolve(self.state)

            # 5. 缓存工单上下文
            self._cache_ticket_state(self.state)

            return {
                "success": True,
                "ticket_id": self.state["ticket_id"],
                "main_category": self.state["main_category"],
                "sub_category": self.state["sub_category"],
                "tags": self.state["tags"],
                "risk_level": self.state["risk_level"],
                "is_high_risk": self.state["is_high_risk"],
                "need_human": self.state["need_human"],
                "status": self.state["status"],
                "ai_diagnosis": self.state["ai_diagnosis"],
                "ai_suggestion": self.state["ai_suggestion"],
                "ai_reply": self.state["ai_reply"],
            }
        except Exception as e:
            return {
                "success": False,
                "ticket_id": ticket_data.get("ticket_id", 0),
                "status": "error",
                "error": str(e),
            }

    def _init_state(self, ticket_data: dict) -> TicketState:
        return TicketState(
            ticket_id=ticket_data.get("ticket_id", 0),
            ticket_no=ticket_data.get("ticket_no", ""),
            user_id=ticket_data.get("user_id", 0),
            user_request=ticket_data.get("user_request", ""),
            conversation_history=ticket_data.get("conversation_history", []),
            main_category="",
            sub_category="",
            tags=[],
            risk_level="low",
            is_high_risk=False,
            need_human=False,
            ai_diagnosis="",
            ai_suggestion="",
            ai_reply="",
            status="pending",
            error="",
        )

    async def _classify_ticket(self, state: TicketState) -> TicketState:
        """RAG检索售后规则 + DeepSeek语义理解和分类"""
        try:
            # RAG 检索相关售后规则
            rag_docs = rag_engine.retrieve(
                state["user_request"],
                top_k=5,
                category="refund"  # 优先检索退换货和投诉规则
            )
            if not rag_docs:
                rag_docs = rag_engine.retrieve(state["user_request"], top_k=5)

            rag_context = "\n\n---\n\n".join([
                f"【{d['title']}】\n{d['content'][:1000]}"
                for d in rag_docs
            ])

            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": f"用户售后诉求：{state['user_request']}"}],
                system_prompt=TICKET_CLASSIFICATION_PROMPT.format(rag_context=rag_context),
                temperature=0.2,
            )
            if result:
                state["main_category"] = result.get("main_category", "consulting")
                state["sub_category"] = result.get("sub_category", "")
                state["tags"] = result.get("tags", [])
                state["risk_level"] = result.get("risk_level", "low")
                state["is_high_risk"] = result.get("is_high_risk", False)
                state["need_human"] = result.get("need_human", False)
        except Exception as e:
            state["error"] = f"分类失败: {e}"
            state["main_category"] = "consulting"
            state["risk_level"] = "low"
        return state

    async def _assess_risk(self, state: TicketState) -> TicketState:
        """深度风险评估（高风险工单需要二次确认）"""
        if state["risk_level"] != "high" and not state["is_high_risk"]:
            return state

        try:
            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": state["user_request"]}],
                system_prompt=TICKET_RISK_ASSESSMENT_PROMPT.format(
                    user_request=state["user_request"],
                    main_category=state["main_category"],
                    sub_category=state["sub_category"],
                    order_info="详见系统订单数据",
                ),
                temperature=0.2,
            )
            if result:
                state["risk_level"] = result.get("final_risk_level", state["risk_level"])
                state["is_high_risk"] = result.get("is_high_risk", state["is_high_risk"])
                state["need_human"] = result.get("need_human_intervention", state["need_human"])
                state["ai_suggestion"] = result.get("recommended_action", "")
        except Exception as e:
            state["error"] = f"风险评估失败: {e}"
        return state

    async def _auto_resolve(self, state: TicketState) -> TicketState:
        """AI自动处理工单（基于RAG售后规则生成回复）"""
        try:
            # RAG 检索对应分类的售后规则
            rag_docs = rag_engine.retrieve(
                state["user_request"],
                top_k=5,
                category=state["main_category"]
            )
            if not rag_docs:
                rag_docs = rag_engine.retrieve(state["user_request"], top_k=5)

            rag_context = "\n\n---\n\n".join([
                f"【{d['title']}】\n{d['content'][:1200]}"
                for d in rag_docs
            ])

            reply = await deepseek_service.chat(
                messages=[{"role": "user", "content": state["user_request"]}],
                system_prompt=TICKET_AUTO_REPLY_PROMPT.format(
                    main_category=state["main_category"],
                    sub_category=state["sub_category"],
                    risk_level=state["risk_level"],
                    user_request=state["user_request"],
                    rag_context=rag_context,
                ),
                temperature=0.6,
            )
            state["ai_reply"] = reply
            state["ai_diagnosis"] = f"AI自动处理(RAG) - 分类: {state['main_category']}/{state['sub_category']}"
            state["status"] = "ai_closed"
        except Exception as e:
            state["ai_reply"] = "系统处理中遇到问题，已转人工处理。"
            state["status"] = "human_review"
            state["need_human"] = True
            state["error"] = f"自动回复生成失败: {e}"
        return state

    async def _prepare_human_handoff(self, state: TicketState) -> TicketState:
        """准备人工介入 - 生成工单摘要和处理建议"""
        try:
            summary = await deepseek_service.chat(
                messages=[{"role": "user", "content": state["user_request"]}],
                system_prompt=f"""你是售后工单分析专家。请为人工客服生成工单摘要和处理建议。

                工单分类：{state['main_category']}/{state['sub_category']}
                风险等级：{state['risk_level']}
                标签：{', '.join(state['tags'])}

                请简要总结：
                1. 用户核心诉求
                2. 需要人工关注的关键点
                3. 建议处理方向""",
                temperature=0.4,
            )
            state["ai_diagnosis"] = summary
            state["ai_suggestion"] = "已转人工处理，请人工客服审核后给出处理意见"
        except Exception as e:
            state["ai_diagnosis"] = f"高风险工单，需要人工处理。分类: {state['main_category']}"
        return state

    def _cache_ticket_state(self, state: TicketState):
        """缓存工单状态到Redis"""
        redis_service.cache_ticket_context(state["ticket_id"], {
            "main_category": state["main_category"],
            "sub_category": state["sub_category"],
            "tags": state["tags"],
            "risk_level": state["risk_level"],
            "is_high_risk": state["is_high_risk"],
            "need_human": state["need_human"],
            "status": state["status"],
            "ai_diagnosis": state["ai_diagnosis"],
            "ai_suggestion": state["ai_suggestion"],
            "ai_reply": state["ai_reply"],
            "processed_at": datetime.now().isoformat(),
        })


# 全局单例
ticket_processor_workflow = TicketProcessorWorkflow()
