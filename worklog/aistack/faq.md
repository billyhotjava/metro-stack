# 常见问题 (FAQ)

## 1. 架构相关

### Q: 为什么选择 Iceberg + Doris 而不是纯 Doris？

**A:** 湖仓分层设计，各有优势：
- **Iceberg (ODS/DWD)**：ACID 事务、时间旅行、Schema 演进，适合存储原始和明细数据
- **Doris (DWS/ADS)**：MPP 架构、亚秒查询、高并发，适合聚合和应用层

这样既保留了数据湖的灵活性，又获得了 OLAP 的高性能。

### Q: 为什么选择 pgvector 而不是 Milvus？

**A:** 基于松耦合和渐进式原则：
- **pgvector**：复用现有 PostgreSQL，运维简单，千万级数据足够
- **预留接口**：通过 VectorStoreInterface 抽象，后续可切换到 Milvus/Qdrant

当数据量超过千万或需要更高性能时，可无缝切换。

### Q: 为什么选择 Apache AGE 而不是 Neo4j？

**A:**
- 复用 PostgreSQL 技术栈，减少运维复杂度
- 社区版 Neo4j 功能受限
- AGE 支持 Cypher 查询语法，学习成本低
- 对于平台规模的知识图谱，AGE 性能足够

### Q: SeaTunnel vs Addax 的选择理由？

**A:**
- SeaTunnel 支持更多连接器（时序数据库）
- 流批一体架构，支持 CDC
- Apache 顶级项目，社区更活跃
- 更适合对接客户已有的各种数据源

---

## 2. AI 服务相关

### Q: 为什么选择 LlamaIndex 而不是 LangChain 做 RAG？

**A:**
- LlamaIndex 专注于 RAG 场景，API 更简洁
- LangChain 抽象过度，调试困难
- Agent 部分使用 LangGraph（LangChain 子项目），专门做流程编排

### Q: 本地模型 vs 云端 API 如何选择？

**A:** 建议混合策略：
- **云端 (OpenAI/Claude)**：通用对话、复杂推理
- **本地 (vLLM)**：敏感数据处理、高频调用、微调模型

通过 LiteLLM 网关统一管理，可灵活切换。

### Q: RAG 检索效果不好怎么办？

**A:** 可从以下方面优化：
1. **文档切片**：调整 chunk_size，尝试不同的切片策略
2. **Embedding 模型**：尝试不同的模型（bge-large, jina-v2）
3. **混合检索**：结合向量搜索 + 全文搜索 + 图谱搜索
4. **Reranking**：添加重排序步骤
5. **Query 改写**：使用 LLM 改写用户查询

### Q: 如何保证 AI 输出的准确性？

**A:**
1. **RAG 约束**：要求基于检索结果回答
2. **Prompt 工程**：设计好的 Prompt 模板
3. **置信度评估**：低置信度时提示用户
4. **人工审核**：关键场景加入人工审核环节
5. **反馈闭环**：收集用户反馈持续优化

---

## 3. 数据相关

### Q: 时序数据如何处理？

**A:** 两种场景：
1. **客户已有时序库**：通过 SeaTunnel 同步到 Iceberg
2. **新建时序存储**：可选 TimescaleDB（PostgreSQL 扩展）

热数据保留 7-30 天在时序库，冷数据归档到 Iceberg。

### Q: 日志数据量大如何处理？

**A:**
1. **分层存储**：热数据在 ES (30天)，冷数据在 Iceberg
2. **日志采样**：非关键日志可降采样
3. **压缩**：Kafka 使用 snappy/lz4 压缩
4. **分区**：按时间和设备分区，便于裁剪

### Q: 如何保证数据一致性？

**A:**
- **Iceberg**：提供 ACID 事务
- **Flink**：Exactly-Once 语义
- **Kafka**：事务消息
- **Doris**：Stream Load 支持事务

---

## 4. 运维相关

### Q: 为什么选择 Rancher + RKE2？

**A:**
- **Rancher**：多集群管理、GUI 运维、内置监控、App Catalog 简化组件部署
- **RKE2**：安全加固（CIS Benchmark）、FIPS 合规、SUSE 长期支持
- Rancher 独立部署，故障不影响业务集群
- Longhorn 分布式存储与 Rancher 深度集成

### Q: 如何监控整个平台？

**A:** 基于 Rancher Monitoring V2 (kube-prometheus-stack)：
- **Prometheus**：采集各组件指标 (ServiceMonitor)
- **Grafana**：Rancher 内置，预配置 Dashboard
- **Alertmanager**：Rancher 内置，统一告警通知
- **DCGM Exporter**：GPU 监控
- **各组件自带**：Kafka Manager, Flink Dashboard, Doris FE UI

### Q: 如何处理组件故障？

**A:**
1. **高可用部署**：关键组件多副本
2. **自动恢复**：K8s 自动重启失败 Pod
3. **检查点**：Flink 检查点支持故障恢复
4. **数据备份**：定期备份 PostgreSQL、MinIO

### Q: GPU 资源如何管理？

**A:**
1. **Nvidia GPU Operator**：通过 Rancher App Catalog 安装，自动配置 GPU 节点
2. **节点 Taint**：GPU 节点设置 Taint，避免非 GPU 任务占用
3. **资源配额**：限制 Namespace GPU 使用量 (ResourceQuota)
4. **时间片**：使用 MIG (A100) 或 MPS 多任务共享
5. **Rancher 可视化**：在 Rancher Dashboard 查看 GPU 使用情况

---

## 5. 开发相关

### Q: 如何添加新的数据源？

**A:**
1. 在 SeaTunnel 中添加 Source Connector 配置
2. 创建对应的 ODS 表
3. 编写 dbt 模型处理数据
4. 配置 Airflow DAG 调度

### Q: 如何添加新的 AI 能力？

**A:**
1. **新的 Prompt**：在 Prompt 管理中添加模板
2. **新的工具**：在 Agent 中添加 Tool 函数
3. **新的模型**：在 LiteLLM 中配置，在 MLflow 中注册

### Q: 如何进行模型微调？

**A:**
1. 使用 dbt 准备 SFT 数据集
2. 通过 Airflow 提交 Ray 微调任务
3. 微调完成后在 MLflow 中注册
4. 部署到 vLLM 提供推理服务

---

## 6. 安全相关

### Q: 敏感数据如何处理？

**A:**
1. **数据脱敏**：在 ETL 阶段脱敏
2. **访问控制**：Keycloak RBAC
3. **审计日志**：记录所有数据访问
4. **本地模型**：敏感数据用本地模型处理

### Q: LLM 输出如何审核？

**A:**
1. **内容过滤**：输出前检查敏感内容
2. **安全提示**：涉及安全操作时特别标注
3. **审计日志**：记录所有 LLM 输出
4. **人工审核**：关键场景加入审核流程

---

## 7. 性能相关

### Q: RAG 查询慢怎么办？

**A:** 检查以下方面：
1. **向量索引**：使用 HNSW 索引，调整参数
2. **Embedding 服务**：增加副本数
3. **LLM 延迟**：检查 LLM 响应时间
4. **缓存**：对热点查询结果缓存

### Q: Doris 查询慢怎么办？

**A:**
1. **分区裁剪**：确保查询条件包含分区字段
2. **物化视图**：创建常用聚合的物化视图
3. **Colocate Join**：相关表使用相同分桶策略
4. **资源组**：查询资源隔离

---

## 8. 扩展相关

### Q: 如何支持更多文档格式？

**A:**
1. 添加对应的 Parser 实现
2. 在 ParserFactory 中注册
3. 更新支持的格式列表

### Q: 如何支持更多 LLM 提供商？

**A:**
LiteLLM 已支持 100+ 模型，只需在配置中添加即可。自定义模型可通过 OpenAI 兼容 API 接入。

### Q: 如何水平扩展？

**A:**
- **无状态服务**：直接增加副本
- **Kafka**：增加分区和 Broker
- **Flink**：增加 TaskManager
- **Doris**：增加 BE 节点
- **pgvector**：考虑迁移到 Milvus

---

## 联系方式

如有其他问题，请通过以下方式联系：
- Issue: https://github.com/your-org/dts-aistack/issues
- 内部文档: https://docs.your-company.com/dts-aistack
