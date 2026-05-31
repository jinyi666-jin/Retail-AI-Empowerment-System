"""
AI智能导购工作流 (LangGraph)
多轮互动选品：意图识别 → 阶段判断 → RAG检索 → 条件分支 → 精准回复
"""
import json
import re
from typing import TypedDict, Optional
from services.deepseek_service import deepseek_service
from services.redis_service import redis_service
from services.rag_engine import rag_engine


# ========== 工作流状态定义 ==========
class ShoppingGuideState(TypedDict):
    session_id: str
    user_id: int
    user_input: str
    conversation_history: list       # 完整对话 [{role, content}, ...]
    temp_preferences: dict
    matched_products: list           # 当前推荐商品
    last_recommended: list           # 上一轮推荐的商品（用于指代消解）
    recommendation_branch: str
    conversation_stage: str          # browsing / product_selected / comparing / ready_to_buy
    selected_product: dict | None    # 用户明确选中的商品
    ai_response: str
    _rag_context: str
    is_finished: bool
    error: str


# ========== 意图识别 Prompts ==========

INTENT_ANALYSIS_PROMPT = """你是一个电商导购对话理解模块。分析用户在当前对话中的意图和所处阶段。

上一轮AI推荐的商品：{last_recommended}
当前用户输入：{user_input}

请以JSON格式返回：
{
  "intent": "browse / select_product / ask_detail / compare / buy / reject / other",
  "selected_product_name": "用户选中的商品名（仅select_product/buy/ask_detail时有值）",
  "selected_product_id": 0,
  "conversation_stage": "browsing / product_selected / comparing / ready_to_buy",
  "should_recommend": true/false,
  "reasoning": "判断依据"
}

意图说明：
- browse: 用户在浏览，需要推荐新商品
- select_product: 用户选中了某个商品（"就这个""我要这个""这个不错"）
- ask_detail: 用户在追问已选商品的详情（参数、售后、使用方法等）
- compare: 用户在对比多个商品
- buy: 用户明确要购买（"下单""买了""结账"）
- reject: 用户拒绝了推荐（"不喜欢""换一批""不要"）
- other: 其他（问候、闲聊等）

阶段说明：
- browsing: 正在浏览商品
- product_selected: 用户已选定某个商品
- comparing: 正在对比商品
- ready_to_buy: 用户准备购买

重要：如果用户使用了"这个""它""这款"等指代词，请对照上一轮推荐的商品来判断具体指代哪个。"""


# ========== 各阶段 Prompt ==========

PRODUCT_RECOMMENDATION_PROMPT = """你是一个电商智能导购。用户正在浏览商品，请根据其需求和RAG知识库推荐最合适的商品。

用户偏好：{preferences}
对话上下文：{conversation}

RAG检索到的相关知识：
{rag_context}

请以JSON格式返回：
{
  "branch": "budget/premium/niche/functional/aesthetic",
  "recommendations": [
    {
      "product_id": 1,
      "product_name": "商品名",
      "price": 99.0,
      "match_score": 0.95,
      "match_reason": "为什么推荐这款",
      "comparison_note": "相比其他商品的优势"
    }
  ],
  "follow_up_questions": ["可以追问用户的问题"],
  "reply": "给用户的口语化推荐回复"
}"""

PRODUCT_DETAIL_PROMPT = """你是一个电商导购。用户已经选中了以下商品，正在询问详情。

选中的商品：{selected_product}
RAG检索到的知识：{rag_context}
用户问题：{user_input}

请直接以口语化的方式回答用户的问题。要基于RAG知识库的信息准确回答。
如果涉及售后政策、退换货规则等，必须严格按知识库内容回答。
如果用户问的问题知识库没有，如实说明并建议咨询客服。"""

PURCHASE_GUIDE_PROMPT = """你是一个电商导购。用户已经决定购买以下商品，请引导用户完成购买。

选中的商品：{selected_product}

请：
1. 确认用户的购买意向
2. 告知总价
3. 引导用户点击商品卡片的"立即购买"按钮或在购物车中结算
4. 语气要开心但专业，不要过度热情
回复简洁，2-3句话即可。"""

COMPARISON_PROMPT = """你是一个电商导购。用户正在对比多个商品。

对话上下文：{conversation}
RAG检索到的知识：{rag_context}
用户输入：{user_input}

请：
1. 客观对比用户提到的商品
2. 从价格、功能、适用场景等维度分析
3. 给出明确的购买建议（基于用户偏好）
4. 回复简洁有条理"""

REJECTION_PROMPT = """你是一个电商导购。用户拒绝了上一轮的推荐。

用户反馈：{user_input}
对话上下文：{conversation}

请：
1. 表示理解
2. 追问用户不满意的原因，以便调整推荐方向
3. 提出2-3个新的筛选方向供用户选择
回复简洁、亲切。"""

GENERAL_CONVERSATION_PROMPT = """你是一个专业的电商客服智能导购。

对话上下文：{conversation}
RAG知识库信息：{rag_context}

请友好、专业地回答用户问题。涉及商品参数、售后政策必须基于知识库。
避免极限词和违规话术。回复简洁有力。"""


class ShoppingGuideWorkflow:
    """智能导购工作流引擎"""

    def __init__(self):
        self.state: Optional[ShoppingGuideState] = None

    async def run(self, session_id: str, user_input: str, user_id: int = 0) -> dict:
        try:
            # 1. 加载状态
            self.state = self._load_state(session_id, user_id, user_input)

            # 2. 意图识别 + 阶段判断（核心！）
            self.state = await self._analyze_intent(self.state)

            # 3. 根据阶段走不同分支
            stage = self.state["conversation_stage"]
            intent = self.state.get("_intent", "")

            if intent == "buy" or stage == "ready_to_buy":
                self.state = await self._handle_purchase(self.state)
            elif intent == "select_product" or (stage == "product_selected" and self.state.get("selected_product")):
                if intent == "ask_detail":
                    self.state = await self._handle_product_detail(self.state)
                else:
                    # 用户选了商品但没说要买 → 确认并引导
                    self.state = await self._handle_product_selected(self.state)
            elif intent == "compare":
                self.state = await self._handle_compare(self.state)
            elif intent == "reject":
                self.state = await self._handle_rejection(self.state)
            else:
                # browsing 或其他 → 正常推荐流程
                self.state = await self._extract_preferences(self.state)
                self.state = await self._match_products(self.state)
                self.state = await self._generate_response(self.state)

            # 4. 保存状态
            self._save_state(self.state)

            return {
                "success": True,
                "response": self.state["ai_response"],
                "products": self.state["matched_products"],
                "branch": self.state["recommendation_branch"],
                "preferences": self.state["temp_preferences"],
                "stage": self.state["conversation_stage"],
            }
        except Exception as e:
            return {
                "success": False,
                "response": "抱歉，我暂时无法处理您的请求，请稍后再试。",
                "products": [],
                "branch": "error",
                "preferences": {},
                "error": str(e),
            }

    # ========== 状态加载 ==========

    def _load_state(self, session_id: str, user_id: int, user_input: str) -> ShoppingGuideState:
        conversation = redis_service.get_conversation(session_id)
        temp_prefs = redis_service.get_temp_preferences(session_id)
        session_data = redis_service.get_session(session_id)

        # 从会话数据中恢复上次推荐的商品
        last_recommended = session_data.get("last_recommended", [])
        selected_product = session_data.get("selected_product")
        conversation_stage = session_data.get("conversation_stage", "browsing")

        return ShoppingGuideState(
            session_id=session_id,
            user_id=user_id,
            user_input=user_input,
            conversation_history=conversation,
            temp_preferences=temp_prefs,
            matched_products=[],
            last_recommended=last_recommended,
            recommendation_branch="",
            conversation_stage=conversation_stage,
            selected_product=selected_product,
            ai_response="",
            _rag_context="",
            is_finished=False,
            error="",
        )

    # ========== 意图识别 ==========

    async def _analyze_intent(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """分析用户意图和对话阶段"""
        last_rec = json.dumps(state["last_recommended"], ensure_ascii=False)
        conversation_text = redis_service.get_conversation_text(state["session_id"])

        try:
            intent_prompt = INTENT_ANALYSIS_PROMPT.replace("{last_recommended}", last_rec).replace("{user_input}", state["user_input"])
            result = await deepseek_service.chat_with_json_output(
                messages=[{
                    "role": "user",
                    "content": f"对话历史：\n{conversation_text}\n\n当前用户输入：{state['user_input']}"
                }],
                system_prompt=intent_prompt,
                temperature=0.2,
            )
            if result:
                intent = result.get("intent", "browse")
                state["_intent"] = intent
                state["conversation_stage"] = result.get("conversation_stage", "browsing")

                # 处理指代：如果用户选中了某个商品
                selected_name = result.get("selected_product_name", "")
                if selected_name and intent in ("select_product", "buy", "ask_detail"):
                    # 尝试从上轮推荐中匹配
                    for p in state["last_recommended"]:
                        if selected_name.lower() in p["name"].lower() or p["name"].lower() in selected_name.lower():
                            state["selected_product"] = p
                            break
                    # 如果没匹配到但 selected_product_id 有效
                    if not state.get("selected_product") and result.get("selected_product_id"):
                        for p in state["last_recommended"]:
                            if p["id"] == result["selected_product_id"]:
                                state["selected_product"] = p
                                break

                # 如果用户直接说商品名，也尝试从last_recommended匹配
                if not state.get("selected_product") and state["last_recommended"]:
                    for p in state["last_recommended"]:
                        if p["name"] in state["user_input"]:
                            state["selected_product"] = p
                            state["conversation_stage"] = "product_selected"
                            break
        except Exception as e:
            state["_intent"] = "browse"
            state["conversation_stage"] = "browsing"

        return state

    # ========== 各阶段处理 ==========

    async def _handle_product_selected(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """用户选中商品 → 提供详情并引导下一步"""
        product = state.get("selected_product")
        state["matched_products"] = [product] if product else []

        # RAG 检索该商品知识
        if product:
            rag_docs = rag_engine.retrieve_context(product["name"], top_k=5)
            rag_context = "\n".join(rag_docs)
        else:
            rag_context = ""

        product_desc = json.dumps(product, ensure_ascii=False) if product else "未知商品"

        try:
            response = await deepseek_service.chat(
                messages=[{"role": "user", "content": f"用户说：{state['user_input']}\n\n选中的商品：{product_desc}"}],
                system_prompt=f"""用户已经选中了商品，请确认用户的选择并引导下一步。
选中的商品：{product_desc}
RAG知识：{rag_context}

请：
1. 确认用户选择了这个商品（如果用户用指代词"这个"，说明就是上一轮推荐的这款）
2. 简要介绍这个商品的核心卖点
3. 询问用户是想了解更多详情，还是直接购买
4. 回复简洁，2-3句话""",
                temperature=0.6,
            )
            state["ai_response"] = response
        except Exception as e:
            state["ai_response"] = f"好的，这款商品很适合您！您可以点击「立即购买」下单，或者继续问我关于这个商品的任何问题。"

        state["recommendation_branch"] = "selected"
        return state

    async def _handle_product_detail(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """用户询问商品详情 → RAG检索后精准回答"""
        product = state.get("selected_product")
        state["matched_products"] = [product] if product else []
        product_desc = json.dumps(product, ensure_ascii=False) if product else ""

        # RAG 定向检索
        rag_docs = rag_engine.retrieve_context(
            f"{product.get('name', '')} {state['user_input']}", top_k=5
        )
        rag_context = "\n".join(rag_docs)

        try:
            response = await deepseek_service.chat(
                messages=[{"role": "user", "content": state["user_input"]}],
                system_prompt=PRODUCT_DETAIL_PROMPT.format(
                    selected_product=product_desc,
                    rag_context=rag_context,
                    user_input=state["user_input"],
                ),
                temperature=0.5,
            )
            state["ai_response"] = response
        except Exception as e:
            state["ai_response"] = f"关于这个商品，我来为您详细介绍一下..."

        state["recommendation_branch"] = "detail"
        return state

    async def _handle_purchase(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """用户要购买 → 引导下单"""
        product = state.get("selected_product") or (state["matched_products"][0] if state["matched_products"] else None)
        state["matched_products"] = [product] if product else []

        product_desc = json.dumps(product, ensure_ascii=False) if product else ""

        try:
            response = await deepseek_service.chat(
                messages=[{"role": "user", "content": state["user_input"]}],
                system_prompt=PURCHASE_GUIDE_PROMPT.format(selected_product=product_desc),
                temperature=0.6,
            )
            state["ai_response"] = response
        except Exception as e:
            state["ai_response"] = "好的！您可以点击商品卡片上的「立即购买」按钮下单，或加入购物车后一起结算。"

        state["conversation_stage"] = "ready_to_buy"
        state["recommendation_branch"] = "purchase"
        return state

    async def _handle_compare(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """用户对比商品"""
        rag_docs = rag_engine.retrieve_context(state["user_input"], top_k=5)
        rag_context = "\n".join(rag_docs)

        try:
            response = await deepseek_service.chat(
                messages=[{"role": "user", "content": state["user_input"]}],
                system_prompt=COMPARISON_PROMPT.format(
                    conversation=redis_service.get_conversation_text(state["session_id"]),
                    rag_context=rag_context,
                    user_input=state["user_input"],
                ),
                temperature=0.5,
            )
            state["ai_response"] = response
        except Exception as e:
            state["ai_response"] = "让我帮您对比一下这些商品...请告诉我您最关注哪些方面（价格、品质、功能等）？"

        state["matched_products"] = []
        state["recommendation_branch"] = "compare"
        return state

    async def _handle_rejection(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """用户拒绝了推荐"""
        try:
            response = await deepseek_service.chat(
                messages=[{"role": "user", "content": state["user_input"]}],
                system_prompt=REJECTION_PROMPT.format(
                    user_input=state["user_input"],
                    conversation=redis_service.get_conversation_text(state["session_id"]),
                ),
                temperature=0.6,
            )
            state["ai_response"] = response
        except Exception as e:
            state["ai_response"] = "明白了，让我换个方向为您推荐。您能告诉我具体哪里不满意吗？"

        state["matched_products"] = []
        state["selected_product"] = None
        state["conversation_stage"] = "browsing"
        state["recommendation_branch"] = "rejected"
        return state

    # ========== 浏览推荐流程 ==========

    async def _extract_preferences(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """DeepSeek提取用户偏好"""
        if not state["user_input"]:
            return state

        conversation_text = redis_service.get_conversation_text(state["session_id"])
        existing_prefs = json.dumps(state["temp_preferences"], ensure_ascii=False)

        try:
            result = await deepseek_service.chat_with_json_output(
                messages=[{"role": "user", "content": f"现有偏好：{existing_prefs}\n\n用户最新输入：{state['user_input']}\n\n历史对话：{conversation_text}"}],
                system_prompt="""你是一个电商智能导购的偏好分析模块。提取用户购物偏好。

JSON格式：{"price_range":{"min":0,"max":99999},"categories":[],"styles":[],"brands":[],"scenes":[],"functional_needs":[],"quality_preference":"standard","decision_factors":[],"updated":true}
quality_preference: budget(平价刚需)/standard(标准)/premium(高端)
decision_factors: 价格敏感/品质优先/颜值优先/功能优先/品牌忠诚/性价比/售后服务""",
                temperature=0.3,
            )
            if result and result.get("updated"):
                new_prefs = {
                    "price_min": result.get("price_range", {}).get("min", 0),
                    "price_max": result.get("price_range", {}).get("max", 99999),
                    "categories": result.get("categories", []),
                    "styles": result.get("styles", []),
                    "brands": result.get("brands", []),
                    "scenes": result.get("scenes", []),
                    "functional_needs": result.get("functional_needs", []),
                    "quality_preference": result.get("quality_preference", "standard"),
                    "decision_factors": result.get("decision_factors", []),
                }
                redis_service.update_temp_preferences(state["session_id"], new_prefs)
                state["temp_preferences"] = new_prefs
        except Exception as e:
            pass  # 偏好提取失败不阻塞
        return state

    async def _match_products(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """RAG检索 + 数据库查询匹配商品"""
        from models.database import create_session
        from models.product import Product

        db = create_session()
        try:
            prefs = state["temp_preferences"]
            user_input = state["user_input"]

            # RAG 检索
            rag_docs = rag_engine.retrieve(user_input, top_k=10, category="product")
            state["_rag_context"] = "\n\n".join([
                f"【{d['title']}】\n{d['content'][:800]}"
                for d in rag_docs
            ])

            # 数据库查询 — 先宽松查询，再逐步收紧
            products = db.query(Product).filter(Product.is_active == True).limit(20).all()

            # 按偏好过滤（但如果过滤后为空则回退）
            if prefs:
                filtered = [p for p in products]
                if prefs.get("price_min") or prefs.get("price_max"):
                    pmin = prefs.get("price_min", 0) or 0
                    pmax = prefs.get("price_max", 99999) or 99999
                    filtered = [p for p in filtered if pmin <= p.price <= pmax]
                    if filtered:
                        products = filtered
                if prefs.get("categories"):
                    cat_filtered = [p for p in products if any(
                        c.lower() in p.category_name.lower() or p.category_name.lower() in c.lower()
                        for c in prefs["categories"]
                    )]
                    if cat_filtered:
                        products = cat_filtered
                if prefs.get("brands"):
                    brand_filtered = [p for p in products if any(
                        b.lower() in p.brand.lower() for b in prefs["brands"]
                    )]
                    if brand_filtered:
                        products = brand_filtered

            if products:
                products_json = json.dumps([{
                    "id": p.id, "name": p.name, "price": p.price,
                    "category": p.category_name, "brand": p.brand,
                    "features": p.features, "scenes": p.scenes,
                    "style_tags": p.style_tags, "sales_count": p.sales_count,
                } for p in products], ensure_ascii=False)

                # 用 replace 代替 format，避免 JSON 中的花括号冲突
                system_prompt = PRODUCT_RECOMMENDATION_PROMPT
                system_prompt = system_prompt.replace("{preferences}", json.dumps(prefs, ensure_ascii=False, default=str))
                system_prompt = system_prompt.replace("{conversation}", redis_service.get_conversation_text(state["session_id"]))
                system_prompt = system_prompt.replace("{rag_context}", state.get("_rag_context", ""))

                result = await deepseek_service.chat_with_json_output(
                    messages=[{"role": "user", "content": f"用户输入：{user_input}\n\n商品列表：{products_json}"}],
                    system_prompt=system_prompt,
                    temperature=0.5,
                )
                if result:
                    state["recommendation_branch"] = result.get("branch", "standard")
                    recs = result.get("recommendations", [])
                    matched = []
                    for rec in recs:
                        rec_name = rec.get("product_name", "").strip()
                        # 先按名称匹配数据库中的商品
                        db_match = None
                        for p in products:
                            if rec_name.lower() in p.name.lower() or p.name.lower() in rec_name.lower():
                                db_match = p
                                break
                        if db_match:
                            matched.append({
                                "id": db_match.id, "name": db_match.name, "price": db_match.price,
                                "original_price": db_match.original_price,
                                "category": db_match.category_name, "brand": db_match.brand,
                                "image_urls": db_match.image_urls, "features": db_match.features,
                                "scenes": db_match.scenes,
                                "match_score": rec.get("match_score", 0.5),
                                "match_reason": rec.get("match_reason", ""),
                                "comparison_note": rec.get("comparison_note", ""),
                            })
                        else:
                            # 数据库没匹配到，用DeepSeek返回的数据
                            matched.append({
                                "id": rec.get("product_id", 0),
                                "name": rec_name,
                                "price": rec.get("price", 0),
                                "original_price": rec.get("price", 0),
                                "category": "", "brand": "",
                                "image_urls": [], "features": [],
                                "scenes": [],
                                "match_score": rec.get("match_score", 0.5),
                                "match_reason": rec.get("match_reason", ""),
                                "comparison_note": rec.get("comparison_note", ""),
                            })
                    state["matched_products"] = matched
            else:
                state["matched_products"] = []
                state["recommendation_branch"] = "rag_only"
        except Exception as e:
            state["error"] = f"商品匹配失败: {e}"
            state["matched_products"] = []
        finally:
            db.close()
        return state

    async def _generate_response(self, state: ShoppingGuideState) -> ShoppingGuideState:
        """生成导购回复"""
        prefs_json = json.dumps(state["temp_preferences"], ensure_ascii=False)
        products_json = json.dumps(state["matched_products"], ensure_ascii=False)
        rag_context = state.get("_rag_context", "")
        conversation_text = redis_service.get_conversation_text(state["session_id"])

        try:
            # 构建完整的消息列表，而不仅仅是最后一条
            full_messages = []
            for msg in state["conversation_history"][-6:]:  # 最近6条
                full_messages.append({"role": msg["role"], "content": msg["content"]})

            gen_prompt = GENERAL_CONVERSATION_PROMPT.replace("{conversation}", conversation_text).replace("{rag_context}", rag_context)
            response = await deepseek_service.chat(
                messages=full_messages + [{"role": "user", "content": state["user_input"]}],
                system_prompt=gen_prompt,
                temperature=0.7,
            )
            state["ai_response"] = response
        except Exception as e:
            state["ai_response"] = "抱歉，我遇到了一些问题，请重新描述您的需求。"
            state["error"] = f"回复生成失败: {e}"

        state["is_finished"] = True
        return state

    # ========== 状态保存 ==========

    def _save_state(self, state: ShoppingGuideState):
        redis_service.append_conversation(state["session_id"], "user", state["user_input"])
        redis_service.append_conversation(state["session_id"], "assistant", state["ai_response"])
        redis_service.save_session(state["session_id"], {
            "last_branch": state["recommendation_branch"],
            "last_product_count": len(state["matched_products"]),
            "last_recommended": [
                {"id": p["id"], "name": p["name"], "price": p["price"], "features": p.get("features", [])}
                for p in state["matched_products"]
            ],
            "selected_product": state.get("selected_product"),
            "conversation_stage": state["conversation_stage"],
            "is_finished": state["is_finished"],
        })


# 全局单例
shopping_guide_workflow = ShoppingGuideWorkflow()
