# pgvector 详细设计

## 1. 概述

pgvector 是 PostgreSQL 的向量存储扩展，用于存储文档 Embedding 向量，支持相似度搜索。作为主向量存储，预留 Milvus/Qdrant 接口。

## 2. 安装配置

```sql
-- 安装扩展
CREATE EXTENSION IF NOT EXISTS vector;

-- 创建 Schema
CREATE SCHEMA IF NOT EXISTS vector_store;
```

## 3. 表结构设计

### 3.1 文档向量表

```sql
-- 文档向量表
CREATE TABLE vector_store.document_embeddings (
    id SERIAL PRIMARY KEY,
    doc_id VARCHAR(64) NOT NULL,
    chunk_id VARCHAR(64) NOT NULL UNIQUE,
    collection VARCHAR(100) NOT NULL,

    -- 向量数据 (1024维，适配 BGE-large 等模型)
    embedding vector(1024) NOT NULL,

    -- 元数据
    content TEXT NOT NULL,
    metadata JSONB,
    source_path VARCHAR(500),
    page_number INT,

    -- 时间戳
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建向量索引 (IVFFlat)
CREATE INDEX idx_doc_embedding_ivfflat
ON vector_store.document_embeddings
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- 或使用 HNSW 索引 (更快但占用更多内存)
CREATE INDEX idx_doc_embedding_hnsw
ON vector_store.document_embeddings
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- 元数据索引
CREATE INDEX idx_doc_collection ON vector_store.document_embeddings(collection);
CREATE INDEX idx_doc_metadata ON vector_store.document_embeddings USING gin(metadata);
```

### 3.2 Query 缓存表

```sql
-- Query 向量缓存
CREATE TABLE vector_store.query_cache (
    id SERIAL PRIMARY KEY,
    query_hash VARCHAR(64) NOT NULL UNIQUE,
    query_text TEXT NOT NULL,
    embedding vector(1024) NOT NULL,
    result_ids TEXT[], -- 缓存的结果 chunk_ids
    hit_count INT DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_hit_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_query_cache_embedding
ON vector_store.query_cache
USING hnsw (embedding vector_cosine_ops);
```

### 3.3 Collection 管理表

```sql
-- Collection 元数据
CREATE TABLE vector_store.collections (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    dimension INT NOT NULL DEFAULT 1024,
    distance_metric VARCHAR(20) DEFAULT 'cosine',
    embedding_model VARCHAR(100),
    doc_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 预定义 Collection
INSERT INTO vector_store.collections (name, description, embedding_model) VALUES
('manual_embeddings', '维护手册向量', 'bge-large-zh'),
('log_embeddings', '日志样本向量', 'bge-large-zh'),
('qa_embeddings', 'QA对话向量', 'bge-large-zh');
```

## 4. 向量搜索

### 4.1 基本搜索

```sql
-- 余弦相似度搜索 (最常用)
SELECT
    chunk_id,
    content,
    metadata,
    1 - (embedding <=> $1::vector) as similarity
FROM vector_store.document_embeddings
WHERE collection = 'manual_embeddings'
ORDER BY embedding <=> $1::vector
LIMIT 10;

-- L2 距离搜索
SELECT chunk_id, content, embedding <-> $1::vector as distance
FROM vector_store.document_embeddings
ORDER BY embedding <-> $1::vector
LIMIT 10;

-- 内积搜索
SELECT chunk_id, content, embedding <#> $1::vector as neg_inner_product
FROM vector_store.document_embeddings
ORDER BY embedding <#> $1::vector
LIMIT 10;
```

### 4.2 带过滤的搜索

```sql
-- 元数据过滤 + 向量搜索
SELECT
    chunk_id,
    content,
    1 - (embedding <=> $1::vector) as similarity
FROM vector_store.document_embeddings
WHERE collection = 'manual_embeddings'
  AND metadata->>'device_type' = 'ATP'
  AND metadata->>'doc_version' = 'v2.0'
ORDER BY embedding <=> $1::vector
LIMIT 10;

-- 时间范围过滤
SELECT chunk_id, content, 1 - (embedding <=> $1::vector) as similarity
FROM vector_store.document_embeddings
WHERE collection = 'log_embeddings'
  AND created_at >= NOW() - INTERVAL '7 days'
ORDER BY embedding <=> $1::vector
LIMIT 10;
```

### 4.3 混合搜索 (向量 + 全文)

```sql
-- 创建全文搜索索引
CREATE INDEX idx_doc_content_fts
ON vector_store.document_embeddings
USING gin(to_tsvector('simple', content));

-- 混合搜索
WITH vector_search AS (
    SELECT
        chunk_id,
        content,
        1 - (embedding <=> $1::vector) as vector_score
    FROM vector_store.document_embeddings
    WHERE collection = 'manual_embeddings'
    ORDER BY embedding <=> $1::vector
    LIMIT 20
),
text_search AS (
    SELECT
        chunk_id,
        content,
        ts_rank(to_tsvector('simple', content), plainto_tsquery('simple', $2)) as text_score
    FROM vector_store.document_embeddings
    WHERE collection = 'manual_embeddings'
      AND to_tsvector('simple', content) @@ plainto_tsquery('simple', $2)
    LIMIT 20
)
SELECT
    COALESCE(v.chunk_id, t.chunk_id) as chunk_id,
    COALESCE(v.content, t.content) as content,
    COALESCE(v.vector_score, 0) as vector_score,
    COALESCE(t.text_score, 0) as text_score,
    -- RRF (Reciprocal Rank Fusion)
    COALESCE(1.0 / (60 + ROW_NUMBER() OVER (ORDER BY v.vector_score DESC NULLS LAST)), 0) +
    COALESCE(1.0 / (60 + ROW_NUMBER() OVER (ORDER BY t.text_score DESC NULLS LAST)), 0) as rrf_score
FROM vector_search v
FULL OUTER JOIN text_search t ON v.chunk_id = t.chunk_id
ORDER BY rrf_score DESC
LIMIT 10;
```

## 5. 向量存储接口抽象

### 5.1 接口定义

```python
# vector_store/interface.py
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from dataclasses import dataclass

@dataclass
class VectorDocument:
    id: str
    content: str
    embedding: List[float]
    metadata: Dict = None

@dataclass
class SearchResult:
    id: str
    content: str
    score: float
    metadata: Dict = None

class VectorStoreInterface(ABC):
    """向量存储抽象接口"""

    @abstractmethod
    async def upsert(self, collection: str, documents: List[VectorDocument]) -> None:
        """插入或更新向量"""
        pass

    @abstractmethod
    async def search(
        self,
        collection: str,
        query_embedding: List[float],
        top_k: int = 10,
        filter: Dict = None
    ) -> List[SearchResult]:
        """相似度搜索"""
        pass

    @abstractmethod
    async def delete(self, collection: str, ids: List[str]) -> None:
        """删除向量"""
        pass

    @abstractmethod
    async def get_collection_info(self, collection: str) -> Dict:
        """获取 Collection 信息"""
        pass
```

### 5.2 pgvector 实现

```python
# vector_store/pgvector_impl.py
import asyncpg
from typing import List, Dict, Optional
from .interface import VectorStoreInterface, VectorDocument, SearchResult

class PgVectorStore(VectorStoreInterface):
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self.pool = None

    async def connect(self):
        self.pool = await asyncpg.create_pool(self.connection_string)

    async def upsert(self, collection: str, documents: List[VectorDocument]) -> None:
        async with self.pool.acquire() as conn:
            for doc in documents:
                await conn.execute("""
                    INSERT INTO vector_store.document_embeddings
                    (chunk_id, doc_id, collection, embedding, content, metadata)
                    VALUES ($1, $2, $3, $4::vector, $5, $6::jsonb)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        embedding = EXCLUDED.embedding,
                        content = EXCLUDED.content,
                        metadata = EXCLUDED.metadata,
                        updated_at = CURRENT_TIMESTAMP
                """, doc.id, doc.id.split('_')[0], collection,
                    str(doc.embedding), doc.content, doc.metadata or {})

    async def search(
        self,
        collection: str,
        query_embedding: List[float],
        top_k: int = 10,
        filter: Dict = None
    ) -> List[SearchResult]:
        async with self.pool.acquire() as conn:
            # 构建过滤条件
            filter_clause = ""
            params = [str(query_embedding), collection, top_k]
            if filter:
                filter_parts = []
                for i, (key, value) in enumerate(filter.items(), start=4):
                    filter_parts.append(f"metadata->>'{key}' = ${i}")
                    params.append(value)
                if filter_parts:
                    filter_clause = "AND " + " AND ".join(filter_parts)

            query = f"""
                SELECT
                    chunk_id,
                    content,
                    metadata,
                    1 - (embedding <=> $1::vector) as similarity
                FROM vector_store.document_embeddings
                WHERE collection = $2 {filter_clause}
                ORDER BY embedding <=> $1::vector
                LIMIT $3
            """

            rows = await conn.fetch(query, *params)
            return [
                SearchResult(
                    id=row['chunk_id'],
                    content=row['content'],
                    score=row['similarity'],
                    metadata=row['metadata']
                )
                for row in rows
            ]

    async def delete(self, collection: str, ids: List[str]) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute("""
                DELETE FROM vector_store.document_embeddings
                WHERE collection = $1 AND chunk_id = ANY($2)
            """, collection, ids)

    async def get_collection_info(self, collection: str) -> Dict:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT
                    c.name,
                    c.description,
                    c.dimension,
                    c.embedding_model,
                    COUNT(d.id) as doc_count
                FROM vector_store.collections c
                LEFT JOIN vector_store.document_embeddings d
                    ON c.name = d.collection
                WHERE c.name = $1
                GROUP BY c.name, c.description, c.dimension, c.embedding_model
            """, collection)
            return dict(row) if row else None
```

### 5.3 预留 Milvus/Qdrant 实现

```python
# vector_store/milvus_impl.py (预留)
class MilvusStore(VectorStoreInterface):
    """Milvus 实现 (预留)"""
    pass

# vector_store/qdrant_impl.py (预留)
class QdrantStore(VectorStoreInterface):
    """Qdrant 实现 (预留)"""
    pass

# vector_store/factory.py
def get_vector_store(store_type: str, config: Dict) -> VectorStoreInterface:
    """向量存储工厂"""
    if store_type == 'pgvector':
        return PgVectorStore(config['connection_string'])
    elif store_type == 'milvus':
        raise NotImplementedError("Milvus support coming soon")
    elif store_type == 'qdrant':
        raise NotImplementedError("Qdrant support coming soon")
    else:
        raise ValueError(f"Unknown vector store type: {store_type}")
```

## 6. 性能优化

### 6.1 索引调优

```sql
-- IVFFlat: lists 数量建议为 sqrt(row_count)
-- 100万数据 -> lists = 1000
ALTER INDEX idx_doc_embedding_ivfflat SET (lists = 1000);

-- HNSW: m 和 ef_construction 影响召回率和速度
-- m: 4-64, 默认 16
-- ef_construction: 64-512, 默认 64
CREATE INDEX idx_doc_embedding_hnsw
ON vector_store.document_embeddings
USING hnsw (embedding vector_cosine_ops)
WITH (m = 24, ef_construction = 128);
```

### 6.2 查询优化

```sql
-- 设置 HNSW 搜索参数
SET hnsw.ef_search = 100;  -- 默认 40，增大提高召回率

-- 设置 IVFFlat 搜索参数
SET ivfflat.probes = 10;  -- 默认 1，增大提高召回率
```

## 7. 监控

```sql
-- 查看索引使用情况
SELECT
    schemaname,
    tablename,
    indexname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'vector_store';

-- 查看表大小
SELECT
    pg_size_pretty(pg_total_relation_size('vector_store.document_embeddings')) as total_size,
    pg_size_pretty(pg_table_size('vector_store.document_embeddings')) as table_size,
    pg_size_pretty(pg_indexes_size('vector_store.document_embeddings')) as index_size;
```

## 8. 迁移到 Milvus/Qdrant

当数据量超过千万级或需要更高性能时，可通过接口无缝切换：

```python
# 配置切换
config = {
    'type': 'pgvector',  # 改为 'milvus' 或 'qdrant'
    'connection_string': '...'
}

vector_store = get_vector_store(config['type'], config)
```
