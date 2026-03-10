# Apache AGE 详细设计

## 1. 概述

Apache AGE (A Graph Extension) 是 PostgreSQL 的图数据库扩展，用于存储知识图谱、实体关系和 AI 血缘追踪。

## 2. 安装配置

```sql
-- 安装 AGE 扩展
CREATE EXTENSION IF NOT EXISTS age;

-- 加载 AGE
LOAD 'age';

-- 设置搜索路径
SET search_path = ag_catalog, "$user", public;

-- 创建图
SELECT create_graph('knowledge_graph');
SELECT create_graph('ai_lineage');
```

## 3. 知识图谱设计

### 3.1 节点类型

```cypher
-- 设备节点
CREATE (:Device {
    device_id: 'DEV001',
    device_name: 'ATP设备-01',
    device_type: 'ATP',
    model: 'ATP-2000',
    manufacturer: 'Siemens',
    install_date: '2020-01-15'
})

-- 站点节点
CREATE (:Station {
    station_id: 'STA001',
    station_name: '中央站',
    line_id: 'LINE01',
    line_name: '1号线'
})

-- 故障模式节点
CREATE (:FaultMode {
    fault_id: 'FAULT001',
    fault_name: '信号丢失',
    fault_code: 'E001',
    severity: 'HIGH',
    description: 'ATP与地面通信信号丢失'
})

-- 维护手册节点
CREATE (:Manual {
    manual_id: 'MAN001',
    title: 'ATP设备维护手册',
    version: 'v2.0',
    doc_path: 's3://docs/atp_manual_v2.pdf'
})

-- 知识片段节点
CREATE (:KnowledgeChunk {
    chunk_id: 'CHUNK001',
    content: '当ATP出现E001错误时...',
    source_manual: 'MAN001',
    page_number: 45,
    embedding_id: 'EMB001'
})
```

### 3.2 关系类型

```cypher
-- 设备-站点关系
MATCH (d:Device {device_id: 'DEV001'}), (s:Station {station_id: 'STA001'})
CREATE (d)-[:LOCATED_AT {since: '2020-01-15'}]->(s)

-- 设备-故障关系
MATCH (d:Device {device_id: 'DEV001'}), (f:FaultMode {fault_id: 'FAULT001'})
CREATE (d)-[:CAN_HAVE {frequency: 'LOW', mtbf: 8760}]->(f)

-- 故障因果关系
MATCH (f1:FaultMode {fault_id: 'FAULT001'}), (f2:FaultMode {fault_id: 'FAULT002'})
CREATE (f1)-[:CAUSES {probability: 0.7}]->(f2)

-- 手册-知识关系
MATCH (m:Manual {manual_id: 'MAN001'}), (k:KnowledgeChunk {chunk_id: 'CHUNK001'})
CREATE (m)-[:CONTAINS]->(k)

-- 知识-故障关系
MATCH (k:KnowledgeChunk {chunk_id: 'CHUNK001'}), (f:FaultMode {fault_id: 'FAULT001'})
CREATE (k)-[:DESCRIBES]->(f)
```

## 4. AI 血缘图设计

### 4.1 节点类型

```cypher
-- 使用 ai_lineage 图
SET graph_path = ai_lineage;

-- 数据源节点
CREATE (:DataSource {
    source_id: 'SRC001',
    source_type: 'document',
    source_path: 's3://docs/manual.pdf',
    created_at: '2025-01-15'
})

-- 向量库节点
CREATE (:VectorStore {
    store_id: 'VS001',
    collection_name: 'manual_embeddings',
    vector_count: 1500,
    dimension: 1024
})

-- Prompt 模板节点
CREATE (:PromptTemplate {
    prompt_id: 'PROMPT001',
    name: 'fault_diagnosis',
    version: 'v1.2'
})

-- Agent 节点
CREATE (:Agent {
    agent_id: 'AGENT001',
    agent_name: 'DiagnosisAgent',
    agent_type: 'RAG'
})

-- 模型节点
CREATE (:Model {
    model_id: 'MODEL001',
    model_name: 'fault_classifier',
    version: 'v1.0',
    base_model: 'bert-base'
})
```

### 4.2 血缘关系

```cypher
-- 文档 -> 向量库
MATCH (s:DataSource {source_id: 'SRC001'}), (v:VectorStore {store_id: 'VS001'})
CREATE (s)-[:VECTORIZED_TO {
    process: 'embedding',
    model: 'bge-large',
    chunk_size: 512,
    processed_at: '2025-01-15'
}]->(v)

-- 向量库 -> Agent
MATCH (v:VectorStore {store_id: 'VS001'}), (a:Agent {agent_id: 'AGENT001'})
CREATE (v)-[:USED_BY]->(a)

-- Prompt -> Agent
MATCH (p:PromptTemplate {prompt_id: 'PROMPT001'}), (a:Agent {agent_id: 'AGENT001'})
CREATE (p)-[:USED_BY]->(a)

-- 模型 -> Agent
MATCH (m:Model {model_id: 'MODEL001'}), (a:Agent {agent_id: 'AGENT001'})
CREATE (m)-[:USED_BY]->(a)
```

## 5. 查询示例

### 5.1 图查询 (Cypher)

```sql
-- 通过 AGE 执行 Cypher 查询
SELECT * FROM cypher('knowledge_graph', $$
    -- 查找设备可能的故障模式
    MATCH (d:Device {device_type: 'ATP'})-[:CAN_HAVE]->(f:FaultMode)
    RETURN d.device_name, f.fault_name, f.severity
    ORDER BY f.severity DESC
$$) AS (device_name agtype, fault_name agtype, severity agtype);

-- 查找故障因果链
SELECT * FROM cypher('knowledge_graph', $$
    MATCH path = (f1:FaultMode)-[:CAUSES*1..3]->(f2:FaultMode)
    WHERE f1.fault_id = 'FAULT001'
    RETURN nodes(path), relationships(path)
$$) AS (nodes agtype, relations agtype);

-- 查找相关知识
SELECT * FROM cypher('knowledge_graph', $$
    MATCH (f:FaultMode {fault_id: 'FAULT001'})<-[:DESCRIBES]-(k:KnowledgeChunk)
    RETURN k.content, k.source_manual
$$) AS (content agtype, source agtype);
```

### 5.2 AI 血缘查询

```sql
-- 追踪数据来源
SELECT * FROM cypher('ai_lineage', $$
    MATCH path = (a:Agent {agent_id: 'AGENT001'})<-[:USED_BY*]-(source)
    RETURN path
$$) AS (path agtype);

-- 查找受影响的 Agent
SELECT * FROM cypher('ai_lineage', $$
    MATCH (s:DataSource {source_id: 'SRC001'})-[*]->(a:Agent)
    RETURN DISTINCT a.agent_name
$$) AS (agent_name agtype);
```

## 6. 与应用集成

### 6.1 Python 客户端

```python
# graph_client.py
import psycopg2
from psycopg2.extras import RealDictCursor

class GraphClient:
    def __init__(self, connection_string):
        self.conn = psycopg2.connect(connection_string)
        self._setup_age()

    def _setup_age(self):
        with self.conn.cursor() as cur:
            cur.execute("LOAD 'age';")
            cur.execute("SET search_path = ag_catalog, '$user', public;")

    def execute_cypher(self, graph_name: str, query: str):
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = f"""
                SELECT * FROM cypher('{graph_name}', $$
                    {query}
                $$) AS result(data agtype);
            """
            cur.execute(sql)
            return cur.fetchall()

    def get_fault_chain(self, fault_id: str):
        query = f"""
            MATCH path = (f1:FaultMode {{fault_id: '{fault_id}'}})-[:CAUSES*1..5]->(f2:FaultMode)
            RETURN nodes(path) as nodes
        """
        return self.execute_cypher('knowledge_graph', query)

    def get_related_knowledge(self, fault_id: str):
        query = f"""
            MATCH (f:FaultMode {{fault_id: '{fault_id}'}})<-[:DESCRIBES]-(k:KnowledgeChunk)
            RETURN k.chunk_id as chunk_id, k.content as content
        """
        return self.execute_cypher('knowledge_graph', query)
```

### 6.2 GraphRAG 集成

```python
# graphrag_service.py
from typing import List, Dict
from graph_client import GraphClient
from vector_client import VectorClient

class GraphRAGService:
    def __init__(self, graph_client: GraphClient, vector_client: VectorClient):
        self.graph = graph_client
        self.vector = vector_client

    async def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        # 1. 向量检索
        vector_results = await self.vector.search(query, top_k=top_k)

        # 2. 提取实体
        entities = self._extract_entities(query)

        # 3. 图谱扩展
        graph_context = []
        for entity in entities:
            # 获取相关节点
            related = self.graph.get_related_nodes(entity)
            graph_context.extend(related)

        # 4. 合并结果
        combined = self._merge_results(vector_results, graph_context)

        return combined

    def _extract_entities(self, query: str) -> List[str]:
        # 使用 NER 或关键词提取
        # 简化示例
        keywords = ['ATP', 'ATO', '信号', '故障']
        return [kw for kw in keywords if kw in query]

    def _merge_results(self, vector_results, graph_context):
        # 去重并排序
        seen = set()
        merged = []
        for item in vector_results + graph_context:
            if item['id'] not in seen:
                seen.add(item['id'])
                merged.append(item)
        return merged
```

## 7. 维护操作

### 7.1 图统计

```sql
-- 节点统计
SELECT * FROM cypher('knowledge_graph', $$
    MATCH (n)
    RETURN labels(n) as label, count(*) as count
$$) AS (label agtype, count agtype);

-- 关系统计
SELECT * FROM cypher('knowledge_graph', $$
    MATCH ()-[r]->()
    RETURN type(r) as rel_type, count(*) as count
$$) AS (rel_type agtype, count agtype);
```

### 7.2 索引管理

```sql
-- 创建属性索引
SELECT create_vlabel('knowledge_graph', 'Device');
CREATE INDEX ON knowledge_graph.Device (device_id);

-- 查看索引
\di+ knowledge_graph.*
```

## 8. 最佳实践

1. **节点设计**：每种实体类型一个 Label
2. **关系设计**：关系名使用动词形式
3. **属性存储**：常用查询字段建索引
4. **查询优化**：限制路径深度，使用 LIMIT
5. **数据同步**：与 OpenMetadata 保持元数据同步
