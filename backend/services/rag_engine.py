"""
RAG 检索引擎 — TF-IDF 向量化 + 余弦相似度检索 + DeepSeek 增强生成
负责加载知识库、索引文档、检索相关上下文
"""
import json
import math
import re
from collections import defaultdict
from models.database import create_session
from models.product import Product


# ========== 内置知识库文档 ==========

AFTERSALE_RULES = [
    {
        "id": "asr_001",
        "title": "退换货政策",
        "category": "refund",
        "content": """
电商平台退换货政策：
1. 七天无理由退货：用户签收后7天内可无理由退货，商品需保持原状、不影响二次销售
2. 质量问题退换：签收后15天内出现质量问题，可申请退换，需提供实物照片/视频
3. 物流损坏：签收时发现外包装破损，应拒收并联系客服，平台协调物流赔付
4. 尺码不合适：支持同款换尺码，来回运费用户承担；商家标注尺码不准则由商家承担
5. 退货流程：用户发起退货申请 → 商家审核(24h内) → 用户寄回 → 商家验货(48h内) → 退款到账(1-3工作日)
6. 换货流程：用户发起换货申请 → 商家审核 → 用户寄回 → 商家寄出新商品
7. 退款时效：退货退款3-5个工作日，仅退款1-3个工作日
8. 运费承担：质量问题/发错货由商家承担，个人原因由用户承担
9. 特殊商品：食品、内衣、定制商品不支持七天无理由退货
10. 大额商品(>500元)：退货需商家确认后才能寄回
"""
    },
    {
        "id": "asr_002",
        "title": "投诉处理规范",
        "category": "complaint",
        "content": """
电商平台投诉处理规范：
1. 投诉分类：服务态度投诉、商品质量问题投诉、物流服务投诉、虚假宣传投诉、恶意行为投诉
2. 处理时效：普通投诉24小时内响应，紧急投诉2小时内响应
3. 态度投诉处理：核实聊天记录 → 确认服务问题 → 道歉+补偿方案 → 内部追责
4. 质量问题处理：要求用户提供证据 → 核实判断 → 退换/赔偿方案 → 反馈供应链
5. 虚假宣传处理：核实商品描述与实际是否一致 → 确认则退货退款+平台罚则 → 不确认则驳回
6. 升级机制：用户不满意处理结果可升级至平台客服介入
7. 补偿标准：服务问题补偿5-20元优惠券，质量问题补偿10%-30%订单金额
8. 恶意投诉识别：频繁投诉记录、证据不充分、索要不合理赔偿 → 标记并驳回
9. 投诉完结标准：用户确认满意或平台裁定，工单关闭后不可二次投诉同一问题
10. 重大投诉（涉及人身安全/大额赔付>500元）必须人工处理，禁止AI自动闭环
"""
    },
    {
        "id": "asr_003",
        "title": "物流问题处理",
        "category": "consulting",
        "content": """
电商平台物流问题处理规则：
1. 物流查询：提供快递单号及当前物流状态，预计送达时间
2. 延迟处理：超预计时效48小时以上，可申请物流催单
3. 丢件处理：确认丢件后，商家补发或全额退款，物流公司承担赔付
4. 包裹破损：建议用户拒收，已签收需提供开箱视频/照片作为证据
5. 错发/漏发：核实仓库发货记录，确认后补发正确商品或漏发商品
6. 物流投诉：严重延迟或服务态度问题可升级至物流公司投诉渠道
"""
    },
]

CONTENT_RULES = [
    {
        "id": "cr_001",
        "title": "电商内容合规规范",
        "category": "compliance",
        "content": """
电商平台内容发布合规规范：
1. 极限词禁止使用：最好、第一、唯一、绝对、顶级、全网、极品、史上、无敌、完美、100%
2. 虚假宣传禁止：不得夸大产品功效、不得虚构原材料来源、不得虚标参数
3. 敏感词禁止：涉及政治人物、政治事件、色情暗示、暴力描述一律禁止
4. 价格规范：不得出现"原价"与"现价"无依据对比，划线价需有真实成交记录
5. 比较广告：不得贬低竞品、不得使用"比XX品牌好"等拉踩描述
6. 资质展示：涉及功效宣称（美白、祛痘、减肥等）需提供检测报告或备案证明
7. 图片规范：主图需为白底或纯色背景，不得有水印、拼接、文字覆盖超过20%
8. 售后承诺：不得承诺超出平台规则的退换货政策、质保期限需有依据
9. 好评返现：严禁在详情页、标题、主图中出现"好评返现"等诱导内容
10. 违禁品：涉及管制刀具、野生动物制品、盗版内容的商品一律不得上架
"""
    },
    {
        "id": "cr_002",
        "title": "电商SEO标题规范",
        "category": "seo",
        "content": """
电商平台商品标题SEO规范：
1. 标题结构：核心词+属性词+场景词+品牌词，按搜索权重排序
2. 长度限制：30-60个字符，移动端展示前20个字符最为关键
3. 禁用符号：不得使用★●◆等特殊符号堆砌，不得全角半角混用
4. 关键词堆砌：同一关键词不得重复超过3次，违者降权
5. 品牌规范：品牌词需与入驻品牌一致，不得蹭知名品牌流量
6. 促销信息：不得在标题中出现"秒杀""清仓""最后一天"等时效性促销词
7. 属性完整：服饰需包含性别+款式+材质，3C需包含型号+核心参数
8. 搜索权重排序：核心品类词 > 属性修饰词 > 场景词 > 品牌词 > 型号
9. 违规后果：标题违规的商品会被搜索降权，严重的下架处理
10. 优化建议：定期根据搜索热词更新标题，但每周修改不超过2次避免降权
"""
    },
]


class RAGEngine:
    """RAG 检索引擎"""

    def __init__(self):
        self.documents = []           # 所有文档列表
        self.doc_ids = []             # 文档ID
        self.doc_texts = []           # 文档文本（用于检索）
        self.inverted_index = {}      # 倒排索引 {term: {doc_idx: tf}}
        self.idf = {}                 # IDF 值
        self.initialized = False

    # ========== 知识库加载 ==========

    def load_knowledge_base(self):
        """加载全部知识库"""
        if self.initialized:
            return
        print("[RAG] 开始加载知识库...")

        # 1. 加载商品数据（从MySQL）
        self._load_products()

        # 2. 加载售后规则
        for doc in AFTERSALE_RULES:
            self._add_doc(doc["id"], doc["title"], doc["content"], doc["category"])

        # 3. 加载内容合规规则
        for doc in CONTENT_RULES:
            self._add_doc(doc["id"], doc["title"], doc["content"], doc["category"])

        # 4. 构建索引
        self._build_index()
        self.initialized = True
        print(f"[RAG] 知识库加载完成，共 {len(self.documents)} 篇文档")

    def _load_products(self):
        """从数据库加载商品信息作为RAG文档"""
        try:
            db = create_session()
            products = db.query(Product).filter(Product.is_active == True).limit(200).all()
            for p in products:
                text_parts = [
                    f"商品名称：{p.name}",
                    f"品类：{p.category_name}",
                    f"品牌：{p.brand}",
                    f"价格：¥{p.price}",
                    f"原价：¥{p.original_price}" if p.original_price > p.price else "",
                    f"卖点：{', '.join(p.features) if p.features else ''}",
                    f"适用场景：{', '.join(p.scenes) if p.scenes else ''}",
                    f"风格标签：{', '.join(p.style_tags) if p.style_tags else ''}",
                    f"品质等级：{p.quality_level}",
                    f"销量：{p.sales_count}",
                    f"库存：{p.stock}",
                    f"描述：{p.description or ''}",
                ]
                text = "\n".join([t for t in text_parts if t])
                self._add_doc(f"product_{p.id}", p.name, text, "product")
            db.close()
        except Exception as e:
            print(f"[RAG] 商品数据加载失败（DB未连接）: {e}")

    def _add_doc(self, doc_id: str, title: str, content: str, category: str):
        """添加一篇文档到知识库"""
        self.documents.append({
            "id": doc_id,
            "title": title,
            "content": content,
            "category": category,
        })
        self.doc_ids.append(doc_id)
        self.doc_texts.append(f"{title}\n{content}")

    # ========== 索引构建 ==========

    def _tokenize(self, text: str) -> list[str]:
        """中文分词（简易版：字符级 bigram + 词级切分）"""
        # 去标点、转小写
        text = re.sub(r'[^\w一-鿿]', ' ', text.lower())
        tokens = []
        # 按空格和标点切词
        words = text.split()
        for w in words:
            if len(w) == 1:
                tokens.append(w)
            else:
                # 字符 bigram
                for i in range(len(w) - 1):
                    tokens.append(w[i:i + 2])
                tokens.append(w)  # 整词也保留
        return tokens

    def _build_index(self):
        """构建 TF-IDF 倒排索引"""
        N = len(self.doc_texts)
        # 计算 DF (document frequency)
        df = defaultdict(int)
        doc_tokens = []

        for i, text in enumerate(self.doc_texts):
            tokens = self._tokenize(text)
            doc_tokens.append(tokens)
            unique_tokens = set(tokens)
            for token in unique_tokens:
                df[token] += 1

        # 计算 IDF
        for token, count in df.items():
            self.idf[token] = math.log((N + 1) / (count + 1)) + 1.0

        # 构建倒排索引 {term: {doc_idx: tf_norm}}
        for i, tokens in enumerate(doc_tokens):
            tf = defaultdict(int)
            for token in tokens:
                tf[token] += 1
            # 归一化 TF
            max_tf = max(tf.values()) if tf else 1
            for token, count in tf.items():
                if token not in self.inverted_index:
                    self.inverted_index[token] = {}
                self.inverted_index[token][i] = count / max_tf

    # ========== 检索 ==========

    def retrieve(self, query: str, top_k: int = 5, category: str = "") -> list[dict]:
        """
        检索与 query 最相关的 top_k 篇文档
        返回: [{id, title, content, category, score}, ...]
        """
        if not self.initialized:
            self.load_knowledge_base()

        if not self.documents:
            return []

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        # 计算 query TF 向量
        query_tf = defaultdict(float)
        for token in query_tokens:
            query_tf[token] += 1.0
        max_tf = max(query_tf.values())
        for token in query_tf:
            query_tf[token] /= max_tf

        # 计算余弦相似度
        scores = defaultdict(float)
        query_norm = 0
        for token, q_tf in query_tf.items():
            if token not in self.idf:
                continue
            q_weight = q_tf * self.idf[token]
            query_norm += q_weight ** 2

            # 遍历包含此 token 的文档
            for doc_idx, doc_tf in self.inverted_index.get(token, {}).items():
                d_weight = doc_tf * self.idf[token]
                scores[doc_idx] += q_weight * d_weight

        if query_norm == 0:
            return []

        query_norm = math.sqrt(query_norm)

        # 归一化并排序
        results = []
        for doc_idx, score in scores.items():
            doc = self.documents[doc_idx]
            if category and doc["category"] != category:
                continue
            # 计算文档向量范数
            doc_norm = 0
            # 近似：假设文档向量长度归一化
            results.append({
                **doc,
                "score": score / query_norm,
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def retrieve_context(self, query: str, top_k: int = 5, category: str = "") -> list[str]:
        """检索并返回格式化文本上下文"""
        docs = self.retrieve(query, top_k, category)
        contexts = []
        for doc in docs:
            contexts.append(f"【{doc['title']}】(相关度: {doc['score']:.2f})\n{doc['content']}")
        return contexts

    # ========== 问答 ==========

    async def ask(self, query: str, top_k: int = 5, category: str = "") -> str:
        """RAG问答：检索 + 增强生成"""
        from services.deepseek_service import deepseek_service

        contexts = self.retrieve_context(query, top_k, category)
        if not contexts:
            return "抱歉，知识库中暂无相关信息。"

        return await deepseek_service.rag_query(
            query=query,
            context_docs=contexts,
            system_prompt="你是一个专业的电商客服助手，请基于知识库中的信息准确回答用户问题。如信息不完整请如实说明。",
        )


# 全局单例
rag_engine = RAGEngine()
