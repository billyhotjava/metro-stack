# 实施路线图

## 总体规划

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           Implementation Roadmap                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Phase 1: 基础设施 (4周)                                                    │
│  ════════════════════                                                       │
│  Week 1-2: K8s 环境搭建、基础组件部署                                        │
│  Week 3-4: Kafka、Flink、SeaTunnel 部署                                     │
│                                                                             │
│  Phase 2: 数据湖仓 (4周)                                                    │
│  ════════════════════                                                       │
│  Week 5-6: Iceberg + Nessie 部署、ODS 表设计                                │
│  Week 7-8: Doris 部署、DWD/DWS/ADS 建模                                     │
│                                                                             │
│  Phase 3: AI 基础能力 (6周)                                                 │
│  ════════════════════════                                                   │
│  Week 9-10: 文档解析服务、Embedding 服务                                     │
│  Week 11-12: pgvector 部署、RAG 服务开发                                    │
│  Week 13-14: LiteLLM 网关、Prompt 管理                                      │
│                                                                             │
│  Phase 4: 智能诊断 (4周)                                                    │
│  ═════════════════════                                                      │
│  Week 15-16: Agent 服务开发、工具集成                                       │
│  Week 17-18: 小模型训练、端到端测试                                         │
│                                                                             │
│  Phase 5: 前端 & 上线 (4周)                                                 │
│  ═════════════════════════                                                  │
│  Week 19-20: AI Portal 前端开发                                             │
│  Week 21-22: 集成测试、性能优化、上线                                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Phase 1: 基础设施 (Week 1-4)

### 目标
- K8s 集群就绪
- 消息队列和流处理组件部署完成
- 数据采集链路打通

### 任务清单

| 周 | 任务 | 交付物 | 负责人 |
|----|------|--------|--------|
| W1 | Rancher Server 部署 | 管理节点就绪 | Infra |
| W1 | RKE2 集群创建 | 3 Master + 3 Worker + 1 GPU 集群 | Infra |
| W1 | Longhorn 部署 | 分布式存储就绪 | Infra |
| W1 | 存储类配置 | longhorn-standard + local-ssd | Infra |
| W2 | Traefik 部署 | Ingress 路由配置 | Infra |
| W2 | GPU Operator 部署 | Nvidia GPU Operator | Infra |
| W2 | Namespace 规划 | dts-platform/data/ai/infra | Infra |
| W2 | Kafka 部署 | 3 节点 Kafka 集群 (Strimzi) | Infra |
| W2 | Kafka Topic 创建 | logs-*, metrics-*, cdc-* | Data |
| W3 | Flink 部署 | Flink Operator + Session Cluster | Data |
| W3 | SeaTunnel 部署 | SeaTunnel 服务 | Data |
| W4 | Telegraf 部署 | DaemonSet | Data |
| W4 | Filebeat 部署 | DaemonSet | Data |
| W4 | 监控配置 | Rancher Monitoring + ServiceMonitor | Infra |
| W4 | 端到端测试 | 数据流测试报告 | QA |

### 验收标准
- [ ] Rancher Dashboard 可正常访问和管理集群
- [ ] RKE2 集群所有节点 Ready
- [ ] Longhorn 存储可正常分配 PV
- [ ] GPU 节点识别正常
- [ ] Kafka 消息收发正常
- [ ] Flink 作业可提交运行
- [ ] SeaTunnel 同步任务成功执行
- [ ] Telegraf/Filebeat 数据采集正常
- [ ] Prometheus/Grafana 监控正常

---

## Phase 2: 数据湖仓 (Week 5-8)

### 目标
- 湖仓架构搭建完成
- ODS/DWD/DWS/ADS 分层落地
- dbt 转换流程就绪

### 任务清单

| 周 | 任务 | 交付物 | 负责人 |
|----|------|--------|--------|
| W5 | MinIO 部署 | 4 节点 MinIO 集群 | Infra |
| W5 | Nessie 部署 | Nessie Catalog 服务 | Data |
| W5 | Iceberg 表创建 | ODS 层表 (device_logs, metrics) | Data |
| W6 | Trino 部署 | Trino + Iceberg Connector | Data |
| W6 | DWD 表设计 | DWD 层表结构 | Data |
| W7 | Doris 部署 | 3FE + 3BE 集群 | Infra |
| W7 | DWS/ADS 表设计 | Doris 表结构 | Data |
| W8 | dbt 项目搭建 | dbt 项目结构 | Data |
| W8 | dbt 模型开发 | staging/intermediate/marts 模型 | Data |
| W8 | 联邦查询测试 | Trino 查询 Iceberg + Doris | QA |

### 验收标准
- [ ] Iceberg 表可写入和查询
- [ ] Doris 集群健康，查询响应 < 1s
- [ ] dbt 转换流程成功运行
- [ ] Trino 联邦查询正常

---

## Phase 3: AI 基础能力 (Week 9-14)

### 目标
- 文档解析和向量化流水线就绪
- RAG 服务可用
- LLM 网关统一调用

### 任务清单

| 周 | 任务 | 交付物 | 负责人 |
|----|------|--------|--------|
| W9 | PostgreSQL 扩展 | AGE + pgvector 安装 | Infra |
| W9 | 文档解析服务 | Marker 服务部署 | AI |
| W10 | TEI 部署 | Embedding 服务 | AI |
| W10 | Embedding Pipeline | 向量化 Airflow DAG | AI |
| W11 | 向量表设计 | pgvector 表结构 | AI |
| W11 | 向量接口抽象 | VectorStore Interface | AI |
| W12 | RAG 服务开发 | RAG API 服务 | AI |
| W12 | Prompt 管理 | Prompt 表结构和 API | AI |
| W13 | LiteLLM 部署 | LLM 网关服务 | AI |
| W13 | vLLM 部署 | 本地模型推理服务 | AI |
| W14 | 知识图谱构建 | AGE 图结构和数据 | AI |
| W14 | GraphRAG 集成 | 图+向量混合检索 | AI |

### 验收标准
- [ ] PDF 文档可成功解析和向量化
- [ ] RAG 查询响应 < 3s
- [ ] LLM 网关支持多模型切换
- [ ] 知识图谱可查询

---

## Phase 4: 智能诊断 (Week 15-18)

### 目标
- 诊断 Agent 可用
- 小模型训练和部署
- 端到端诊断流程验证

### 任务清单

| 周 | 任务 | 交付物 | 负责人 |
|----|------|--------|--------|
| W15 | Agent 框架搭建 | LangGraph Agent 结构 | AI |
| W15 | 诊断工具开发 | 日志查询、指标查询工具 | AI |
| W16 | Agent 服务开发 | Agent API 服务 | AI |
| W16 | 诊断流程测试 | 测试用例和报告 | QA |
| W17 | Ray 部署 | Ray Cluster on K8s | Infra |
| W17 | SFT 数据准备 | 微调数据集 (dbt 生成) | Data |
| W18 | 模型微调 | 故障诊断模型 | AI |
| W18 | 模型部署 | vLLM 部署微调模型 | AI |

### 验收标准
- [ ] Agent 能自主调用工具完成诊断
- [ ] 诊断准确率 > 80%
- [ ] 微调模型成功部署

---

## Phase 5: 前端 & 上线 (Week 19-22)

### 目标
- AI Portal 前端完成
- 系统集成测试通过
- 生产环境上线

### 任务清单

| 周 | 任务 | 交付物 | 负责人 |
|----|------|--------|--------|
| W19 | AI 助手模块 | RAG 对话界面 | FE |
| W19 | 知识库管理模块 | 文档上传和管理界面 | FE |
| W20 | 诊断模块 | 故障诊断界面 | FE |
| W20 | Prompt 工作台 | Prompt 编辑和测试界面 | FE |
| W21 | 集成测试 | 端到端测试报告 | QA |
| W21 | 性能优化 | 性能测试和优化报告 | All |
| W22 | 文档完善 | 用户手册、运维手册 | All |
| W22 | 生产部署 | 生产环境上线 | Infra |

### 验收标准
- [ ] 所有功能通过集成测试
- [ ] 系统响应满足 SLA
- [ ] 监控告警配置完成
- [ ] 文档齐全

---

## 里程碑

| 里程碑 | 日期 | 标志 |
|--------|------|------|
| **M1: 基础设施就绪** | Week 4 | 数据采集链路打通 |
| **M2: 湖仓架构完成** | Week 8 | dbt 转换流程可用 |
| **M3: RAG 服务上线** | Week 14 | 知识库问答可用 |
| **M4: 智能诊断完成** | Week 18 | 诊断 Agent 可用 |
| **M5: 系统上线** | Week 22 | 生产环境运行 |

---

## 风险与应对

| 风险 | 可能性 | 影响 | 应对措施 |
|------|--------|------|----------|
| GPU 资源不足 | 中 | 高 | 优先使用云端 LLM，本地模型延后 |
| 数据质量差 | 中 | 中 | 增加数据清洗和验证环节 |
| 模型效果不达标 | 中 | 高 | 预留调优时间，准备备选方案 |
| 集成复杂度高 | 高 | 中 | 分阶段集成，增加测试覆盖 |

---

## 资源需求

### 人员

| 角色 | 人数 | 阶段 |
|------|------|------|
| 架构师 | 1 | 全程 |
| 后端开发 | 2-3 | Phase 1-4 |
| AI 开发 | 2 | Phase 3-4 |
| 前端开发 | 1-2 | Phase 5 |
| DevOps | 1-2 | 全程 |
| QA | 1 | 全程 |

### 硬件

| 资源 | 配置 | 数量 | 说明 |
|------|------|------|------|
| Rancher Server | 4C8G 100G | 1 | 管理节点，独立部署 |
| RKE2 Master | 4C8G 100G | 3 | 控制平面 + etcd |
| RKE2 Worker | 16C64G 1TB SSD | 3+ | 通用工作负载 |
| GPU Node | 16C64G + A10/A100 | 1+ | AI 训练/推理 |
