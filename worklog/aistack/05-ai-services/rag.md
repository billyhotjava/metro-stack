# RAG 服务详细设计

## 1. 概述

RAG (Retrieval-Augmented Generation) 服务结合向量检索和大模型生成，为用户提供基于知识库的智能问答能力。

## 2. 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                       RAG Service Architecture                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  User Query                                                     │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                   Query Processing                       │   │
│  │  • Query Rewriting      • Intent Classification         │   │
│  │  • Query Expansion      • Entity Extraction             │   │
│  └─────────────────────────────────────────────────────────┘   │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     Retrieval                            │   │
│  │                                                          │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │   │
│  │  │   Vector    │  │    Graph    │  │    Text     │     │   │
│  │  │   Search    │  │   Search    │  │   Search    │     │   │
│  │  │ (pgvector)  │  │   (AGE)     │  │   (ES)      │     │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘     │   │
│  │                                                          │   │
│  └─────────────────────────────────────────────────────────┘   │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                   Context Assembly                       │   │
│  │  • Reranking            • Deduplication                 │   │
│  │  • Context Compression  • Source Tracking               │   │
│  └─────────────────────────────────────────────────────────┘   │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                     Generation                           │   │
│  │  • Prompt Construction  • LLM Call (LiteLLM)            │   │
│  │  • Response Formatting  • Citation Generation           │   │
│  └─────────────────────────────────────────────────────────┘   │
│      │                                                          │
│      ▼                                                          │
│  Response + Sources                                             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 3. 代码实现

### 3.1 RAG 服务核心

```python
# rag/service.py
from typing import List, Dict, Optional
from dataclasses import dataclass
from llama_index.core import VectorStoreIndex, Settings
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.query_engine import RetrieverQueryEngine

@dataclass
class RAGResponse:
    answer: str
    sources: List[Dict]
    confidence: float

class RAGService:
    def __init__(
        self,
        vector_store,
        graph_store,
        llm_client,
        embedding_service,
        prompt_manager
    ):
        self.vector_store = vector_store
        self.graph_store = graph_store
        self.llm = llm_client
        self.embedding = embedding_service
        self.prompts = prompt_manager

    async def query(
        self,
        question: str,
        collection: str = "manual_embeddings",
        top_k: int = 5,
        use_graph: bool = True,
        filters: Dict = None
    ) -> RAGResponse:
        """执行 RAG 查询"""

        # 1. Query Embedding
        query_embedding = (await self.embedding.embed([question]))[0]

        # 2. Vector Search
        vector_results = await self.vector_store.search(
            collection=collection,
            query_embedding=query_embedding,
            top_k=top_k,
            filter=filters
        )

        # 3. Graph Search (可选)
        graph_results = []
        if use_graph:
            entities = await self._extract_entities(question)
            for entity in entities:
                related = await self.graph_store.get_related_knowledge(entity)
                graph_results.extend(related)

        # 4. Merge & Rerank
        all_results = self._merge_results(vector_results, graph_results)
        reranked = await self._rerank(question, all_results)

        # 5. Build Context
        context = self._build_context(reranked[:top_k])

        # 6. Generate Answer
        prompt = await self.prompts.get_prompt(
            "rag_qa",
            context=context,
            question=question
        )

        answer = await self.llm.chat(
            messages=[{"role": "user", "content": prompt}],
            model="gpt-4"
        )

        # 7. Extract Sources
        sources = [
            {
                "chunk_id": r.id,
                "content": r.content[:200] + "...",
                "score": r.score,
                "metadata": r.metadata
            }
            for r in reranked[:top_k]
        ]

        return RAGResponse(
            answer=answer,
            sources=sources,
            confidence=self._calculate_confidence(reranked)
        )

    async def _extract_entities(self, text: str) -> List[str]:
        """提取实体用于图谱搜索"""
        # 简化实现：关键词提取
        # 生产环境可用 NER 模型
        keywords = ['ATP', 'ATO', 'CI', '信号', '故障', '设备']
        return [kw for kw in keywords if kw in text]

    def _merge_results(self, vector_results, graph_results):
        """合并向量搜索和图谱搜索结果"""
        seen = set()
        merged = []

        for r in vector_results:
            if r.id not in seen:
                seen.add(r.id)
                merged.append(r)

        for r in graph_results:
            if r['chunk_id'] not in seen:
                seen.add(r['chunk_id'])
                merged.append(SearchResult(
                    id=r['chunk_id'],
                    content=r['content'],
                    score=0.5,  # 图谱结果默认分数
                    metadata={}
                ))

        return merged

    async def _rerank(self, query: str, results: List) -> List:
        """重排序"""
        # 可选：使用 reranker 模型
        # 简化实现：按分数排序
        return sorted(results, key=lambda x: x.score, reverse=True)

    def _build_context(self, results: List) -> str:
        """构建上下文"""
        context_parts = []
        for i, r in enumerate(results, 1):
            context_parts.append(f"[{i}] {r.content}")
        return "\n\n".join(context_parts)

    def _calculate_confidence(self, results: List) -> float:
        """计算置信度"""
        if not results:
            return 0.0
        top_score = results[0].score
        return min(top_score, 1.0)
```

### 3.2 Prompt 管理

```python
# rag/prompts.py
from typing import Dict

class PromptManager:
    def __init__(self, db_pool):
        self.db = db_pool
        self.cache = {}

    async def get_prompt(self, name: str, **kwargs) -> str:
        """获取并渲染 Prompt 模板"""
        if name not in self.cache:
            row = await self.db.fetchrow("""
                SELECT template FROM ai.prompt_templates
                WHERE name = $1 AND is_active = true
            """, name)
            if row:
                self.cache[name] = row['template']

        template = self.cache.get(name, self._default_prompts.get(name, ""))
        return template.format(**kwargs)

    _default_prompts = {
        "rag_qa": """你是一个地铁信号系统专家助手。请根据以下参考资料回答用户问题。

参考资料:
{context}

用户问题: {question}

要求:
1. 仅基于参考资料回答，如果资料不足以回答，请说明
2. 回答要准确、专业
3. 如果涉及安全操作，请特别标注
4. 在回答末尾标注引用来源 [1], [2] 等

回答:""",

        "fault_diagnosis": """你是一个地铁信号系统故障诊断专家。

故障现象:
{symptom}

相关日志:
{logs}

参考手册:
{manual_context}

请分析可能的故障原因，并给出排查建议和解决方案。

分析:"""
    }
```

### 3.3 API 服务

```python
# rag/api.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict

app = FastAPI(title="RAG Service")

class QueryRequest(BaseModel):
    question: str
    collection: str = "manual_embeddings"
    top_k: int = 5
    use_graph: bool = True
    filters: Optional[Dict] = None

class QueryResponse(BaseModel):
    answer: str
    sources: List[Dict]
    confidence: float

@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """RAG 查询接口"""
    try:
        result = await rag_service.query(
            question=request.question,
            collection=request.collection,
            top_k=request.top_k,
            use_graph=request.use_graph,
            filters=request.filters
        )
        return QueryResponse(
            answer=result.answer,
            sources=result.sources,
            confidence=result.confidence
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query/stream")
async def query_stream(request: QueryRequest):
    """RAG 流式查询接口"""
    async def generate():
        async for chunk in rag_service.query_stream(
            question=request.question,
            collection=request.collection,
            top_k=request.top_k
        ):
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
```

## 4. 部署配置

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rag-service
  namespace: dts-aistack
spec:
  replicas: 2
  selector:
    matchLabels:
      app: rag-service
  template:
    metadata:
      labels:
        app: rag-service
    spec:
      containers:
      - name: rag
        image: dts-aistack/rag-service:latest
        ports:
        - containerPort: 8000
        env:
        - name: VECTOR_STORE_URL
          value: "postgresql://user:pass@postgresql:5432/dts_platform"
        - name: LITELLM_URL
          value: "http://litellm:4000"
        - name: EMBEDDING_URL
          value: "http://text-embeddings:8080"
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
```

## 5. 高级功能

### 5.1 Query Rewriting

```python
async def rewrite_query(self, query: str) -> List[str]:
    """查询改写，提高召回率"""
    prompt = f"""将以下查询改写为3个不同的表述，保持原意：

原始查询: {query}

改写:"""

    response = await self.llm.chat([{"role": "user", "content": prompt}])
    queries = [q.strip() for q in response.split("\n") if q.strip()]
    return [query] + queries[:3]
```

### 5.2 Hybrid Search

```python
async def hybrid_search(self, query: str, top_k: int = 10):
    """混合搜索：向量 + 全文 + 图谱"""

    # 并行执行三种搜索
    vector_task = self.vector_store.search(query)
    text_task = self.text_search(query)
    graph_task = self.graph_search(query)

    vector_results, text_results, graph_results = await asyncio.gather(
        vector_task, text_task, graph_task
    )

    # RRF (Reciprocal Rank Fusion) 融合
    return self._rrf_fusion([vector_results, text_results, graph_results])
```

## 6. 监控指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| rag_query_latency_ms | 查询延迟 | > 5000ms |
| rag_retrieval_recall | 检索召回率 | < 0.7 |
| rag_answer_relevance | 回答相关性 | < 0.8 |
| rag_queries_total | 查询总数 | - |
