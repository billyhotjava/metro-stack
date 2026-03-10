# Embedding 服务详细设计

## 1. 概述

Embedding 服务负责将文本转换为向量表示，支持本地模型 (TEI) 和云端 API (OpenAI)。

## 2. 技术选型

| 组件 | 用途 | 说明 |
|------|------|------|
| **TEI** | 本地 Embedding | HuggingFace Text Embeddings Inference |
| **OpenAI** | 云端 Embedding | 备选，按量付费 |

## 3. Kubernetes 部署 (TEI)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: text-embeddings
  namespace: dts-aistack
spec:
  replicas: 2
  selector:
    matchLabels:
      app: text-embeddings
  template:
    metadata:
      labels:
        app: text-embeddings
    spec:
      containers:
      - name: tei
        image: ghcr.io/huggingface/text-embeddings-inference:1.2
        args:
          - --model-id=BAAI/bge-large-en-v1.5
          - --port=8080
          - --max-client-batch-size=32
          - --max-batch-tokens=16384
        ports:
        - containerPort: 8080
        resources:
          requests:
            memory: "4Gi"
            cpu: "2"
          limits:
            memory: "8Gi"
            cpu: "4"
            # GPU 配置 (如有)
            # nvidia.com/gpu: 1
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: text-embeddings
  namespace: dts-aistack
spec:
  selector:
    app: text-embeddings
  ports:
  - port: 8080
    targetPort: 8080
```

## 4. Embedding 服务封装

```python
# embedding/service.py
from abc import ABC, abstractmethod
from typing import List, Optional
import httpx
import openai

class EmbeddingInterface(ABC):
    @abstractmethod
    async def embed(self, texts: List[str]) -> List[List[float]]:
        pass

    @abstractmethod
    def dimension(self) -> int:
        pass

class TEIEmbedding(EmbeddingInterface):
    """HuggingFace TEI Embedding"""

    def __init__(self, endpoint: str = "http://text-embeddings:8080"):
        self.endpoint = endpoint
        self.client = httpx.AsyncClient(timeout=60.0)
        self._dimension = 1024  # bge-large

    async def embed(self, texts: List[str]) -> List[List[float]]:
        response = await self.client.post(
            f"{self.endpoint}/embed",
            json={"inputs": texts, "normalize": True}
        )
        response.raise_for_status()
        return response.json()

    def dimension(self) -> int:
        return self._dimension

class OpenAIEmbedding(EmbeddingInterface):
    """OpenAI Embedding (备选)"""

    def __init__(self, api_key: str, model: str = "text-embedding-3-small"):
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model
        self._dimension = 1536 if "large" in model else 1024

    async def embed(self, texts: List[str]) -> List[List[float]]:
        response = await self.client.embeddings.create(
            input=texts,
            model=self.model
        )
        return [item.embedding for item in response.data]

    def dimension(self) -> int:
        return self._dimension

# 工厂函数
def get_embedding_service(config: dict) -> EmbeddingInterface:
    if config.get('type') == 'tei':
        return TEIEmbedding(config.get('endpoint'))
    elif config.get('type') == 'openai':
        return OpenAIEmbedding(config.get('api_key'), config.get('model'))
    else:
        raise ValueError(f"Unknown embedding type: {config.get('type')}")
```

## 5. 批量 Embedding Pipeline

```python
# embedding/pipeline.py
from typing import List, AsyncGenerator
import asyncio
from .service import EmbeddingInterface

class EmbeddingPipeline:
    def __init__(
        self,
        embedding_service: EmbeddingInterface,
        batch_size: int = 32,
        max_concurrent: int = 4
    ):
        self.embedding = embedding_service
        self.batch_size = batch_size
        self.semaphore = asyncio.Semaphore(max_concurrent)

    async def embed_documents(
        self,
        documents: List[dict]
    ) -> AsyncGenerator[dict, None]:
        """批量 Embedding 文档"""

        # 分批处理
        for i in range(0, len(documents), self.batch_size):
            batch = documents[i:i + self.batch_size]
            texts = [doc['content'] for doc in batch]

            async with self.semaphore:
                embeddings = await self.embedding.embed(texts)

            # 组装结果
            for doc, embedding in zip(batch, embeddings):
                yield {
                    'chunk_id': doc['chunk_id'],
                    'doc_id': doc['doc_id'],
                    'content': doc['content'],
                    'embedding': embedding,
                    'metadata': doc.get('metadata', {})
                }
```

## 6. Airflow 集成

```python
# dags/embedding_dag.py
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

async def embed_new_chunks():
    """对新文档块进行向量化"""
    from embedding.service import TEIEmbedding
    from embedding.pipeline import EmbeddingPipeline
    from vector_store.pgvector_impl import PgVectorStore

    # 获取待向量化的 chunks
    chunks = await get_pending_chunks()

    if not chunks:
        return

    # 初始化服务
    embedding = TEIEmbedding()
    pipeline = EmbeddingPipeline(embedding, batch_size=32)
    vector_store = PgVectorStore(CONNECTION_STRING)
    await vector_store.connect()

    # 批量处理
    documents = []
    async for doc in pipeline.embed_documents(chunks):
        documents.append(VectorDocument(
            id=doc['chunk_id'],
            content=doc['content'],
            embedding=doc['embedding'],
            metadata=doc['metadata']
        ))

        # 每 100 个写入一次
        if len(documents) >= 100:
            await vector_store.upsert('manual_embeddings', documents)
            documents = []

    # 写入剩余
    if documents:
        await vector_store.upsert('manual_embeddings', documents)

with DAG(
    'embedding_pipeline',
    schedule_interval='*/10 * * * *',
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=['ai', 'embedding']
) as dag:

    embed_task = PythonOperator(
        task_id='embed_chunks',
        python_callable=lambda: asyncio.run(embed_new_chunks())
    )
```

## 7. API 服务

```python
# embedding/api.py
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List

app = FastAPI(title="Embedding Service")

class EmbedRequest(BaseModel):
    texts: List[str]
    model: str = "bge-large"

class EmbedResponse(BaseModel):
    embeddings: List[List[float]]
    model: str
    dimension: int

@app.post("/embed", response_model=EmbedResponse)
async def embed_texts(request: EmbedRequest):
    """文本向量化"""
    embedding_service = get_embedding_service({'type': 'tei'})
    embeddings = await embedding_service.embed(request.texts)

    return EmbedResponse(
        embeddings=embeddings,
        model=request.model,
        dimension=embedding_service.dimension()
    )
```

## 8. 性能优化

1. **批量处理**：单次请求多个文本，减少网络开销
2. **并发控制**：限制并发请求数，避免服务过载
3. **缓存**：对相同文本的 Embedding 结果进行缓存
4. **模型选择**：根据场景选择合适的模型大小

## 9. 监控指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| embed_latency_ms | Embedding 延迟 | > 1000ms |
| embed_throughput | 吞吐量 (texts/s) | < 100 |
| embed_errors | 错误数 | > 0 |
