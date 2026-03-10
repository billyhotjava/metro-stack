# Agent 服务详细设计

## 1. 概述

Agent 服务使用 LangGraph 构建智能诊断代理，能够自主调用工具、查询知识库、执行推理，完成复杂的故障诊断任务。

## 2. 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                    Diagnosis Agent Architecture                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                      LangGraph Agent                      │ │
│  │                                                           │ │
│  │  ┌─────────┐     ┌─────────┐     ┌─────────┐            │ │
│  │  │ Analyze │────►│ Retrieve│────►│ Diagnose│            │ │
│  │  │  State  │     │  Info   │     │  Cause  │            │ │
│  │  └────┬────┘     └────┬────┘     └────┬────┘            │ │
│  │       │               │               │                  │ │
│  │       │               │               ▼                  │ │
│  │       │               │         ┌─────────┐              │ │
│  │       │               │         │ Generate│              │ │
│  │       │               │         │Solution │              │ │
│  │       │               │         └────┬────┘              │ │
│  │       │               │              │                   │ │
│  │       ▼               ▼              ▼                   │ │
│  │  ┌─────────────────────────────────────────────────────┐ │ │
│  │  │                     Tools                           │ │ │
│  │  │                                                     │ │ │
│  │  │ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐       │ │ │
│  │  │ │  RAG   │ │ 小模型 │ │ 日志   │ │ 指标   │       │ │ │
│  │  │ │ Query  │ │ 推理   │ │ 查询   │ │ 查询   │       │ │ │
│  │  │ └────────┘ └────────┘ └────────┘ └────────┘       │ │ │
│  │  │                                                     │ │ │
│  │  └─────────────────────────────────────────────────────┘ │ │
│  │                                                           │ │
│  └───────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 3. LangGraph 实现

### 3.1 Agent 状态定义

```python
# agent/state.py
from typing import TypedDict, List, Optional, Annotated
from langgraph.graph import add_messages

class DiagnosisState(TypedDict):
    """诊断 Agent 状态"""
    # 输入
    device_id: str
    symptom: str
    logs: List[str]
    metrics: dict

    # 中间状态
    messages: Annotated[list, add_messages]
    retrieved_context: List[str]
    model_predictions: dict
    analysis_result: str

    # 输出
    root_cause: Optional[str]
    solution: Optional[str]
    confidence: float
    sources: List[dict]
```

### 3.2 Agent 图定义

```python
# agent/graph.py
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from .state import DiagnosisState
from .tools import tools
from .nodes import (
    analyze_symptom,
    retrieve_knowledge,
    run_model_inference,
    diagnose_cause,
    generate_solution,
    should_continue
)

def create_diagnosis_agent():
    """创建诊断 Agent 图"""

    # 创建图
    workflow = StateGraph(DiagnosisState)

    # 添加节点
    workflow.add_node("analyze", analyze_symptom)
    workflow.add_node("retrieve", retrieve_knowledge)
    workflow.add_node("model_inference", run_model_inference)
    workflow.add_node("diagnose", diagnose_cause)
    workflow.add_node("solution", generate_solution)
    workflow.add_node("tools", ToolNode(tools))

    # 设置入口
    workflow.set_entry_point("analyze")

    # 添加边
    workflow.add_edge("analyze", "retrieve")
    workflow.add_edge("retrieve", "model_inference")
    workflow.add_edge("model_inference", "diagnose")

    # 条件边：是否需要更多信息
    workflow.add_conditional_edges(
        "diagnose",
        should_continue,
        {
            "continue": "tools",
            "solution": "solution",
        }
    )

    workflow.add_edge("tools", "diagnose")
    workflow.add_edge("solution", END)

    return workflow.compile()
```

### 3.3 节点实现

```python
# agent/nodes.py
from langchain_core.messages import HumanMessage, AIMessage
from .state import DiagnosisState

async def analyze_symptom(state: DiagnosisState) -> DiagnosisState:
    """分析故障现象"""
    symptom = state["symptom"]
    logs = state.get("logs", [])

    # 使用 LLM 分析故障现象
    prompt = f"""分析以下故障现象，提取关键信息：

故障描述: {symptom}

相关日志:
{chr(10).join(logs[:10])}

请提取:
1. 故障类型
2. 涉及设备/系统
3. 关键错误码
4. 时间特征
"""

    response = await llm.chat([HumanMessage(content=prompt)])

    state["messages"].append(AIMessage(content=response))
    state["analysis_result"] = response

    return state

async def retrieve_knowledge(state: DiagnosisState) -> DiagnosisState:
    """检索相关知识"""
    symptom = state["symptom"]
    analysis = state.get("analysis_result", "")

    # 构建检索查询
    query = f"{symptom} {analysis}"

    # RAG 检索
    results = await rag_service.query(
        question=query,
        collection="manual_embeddings",
        top_k=5
    )

    state["retrieved_context"] = [r["content"] for r in results.sources]
    state["sources"].extend(results.sources)

    return state

async def run_model_inference(state: DiagnosisState) -> DiagnosisState:
    """运行小模型推理"""
    metrics = state.get("metrics", {})

    if not metrics:
        return state

    # 调用故障分类模型
    prediction = await model_client.predict(
        model="fault-classifier",
        input=metrics
    )

    state["model_predictions"] = prediction

    return state

async def diagnose_cause(state: DiagnosisState) -> DiagnosisState:
    """诊断根因"""
    context = state.get("retrieved_context", [])
    analysis = state.get("analysis_result", "")
    predictions = state.get("model_predictions", {})

    prompt = f"""基于以下信息，诊断故障根因：

故障分析:
{analysis}

参考知识:
{chr(10).join(context)}

模型预测:
{predictions}

请给出:
1. 最可能的根因
2. 置信度 (0-1)
3. 诊断依据
"""

    response = await llm.chat([HumanMessage(content=prompt)])

    # 解析响应
    state["root_cause"] = response
    state["confidence"] = 0.8  # 简化，实际应从响应中提取

    return state

async def generate_solution(state: DiagnosisState) -> DiagnosisState:
    """生成解决方案"""
    root_cause = state.get("root_cause", "")
    context = state.get("retrieved_context", [])

    prompt = f"""针对以下故障根因，给出解决方案：

故障根因:
{root_cause}

参考资料:
{chr(10).join(context)}

请给出:
1. 立即处置措施
2. 详细修复步骤
3. 预防建议
4. 注意事项（特别是安全相关）
"""

    response = await llm.chat([HumanMessage(content=prompt)])

    state["solution"] = response

    return state

def should_continue(state: DiagnosisState) -> str:
    """判断是否需要继续收集信息"""
    confidence = state.get("confidence", 0)

    if confidence < 0.6:
        return "continue"  # 需要更多信息
    return "solution"  # 可以生成解决方案
```

### 3.4 工具定义

```python
# agent/tools.py
from langchain_core.tools import tool
from typing import List

@tool
def query_knowledge_base(query: str, collection: str = "manual_embeddings") -> str:
    """查询知识库获取相关文档

    Args:
        query: 查询问题
        collection: 知识库集合名称
    """
    results = rag_service.query(query, collection=collection, top_k=3)
    return "\n".join([r["content"] for r in results.sources])

@tool
def query_device_logs(device_id: str, hours: int = 24) -> List[str]:
    """查询设备最近的日志

    Args:
        device_id: 设备ID
        hours: 查询最近多少小时的日志
    """
    logs = es_client.search(
        index="logs-*",
        query={"bool": {"must": [
            {"term": {"device_id": device_id}},
            {"range": {"@timestamp": {"gte": f"now-{hours}h"}}}
        ]}},
        size=100
    )
    return [hit["_source"]["message"] for hit in logs["hits"]["hits"]]

@tool
def query_device_metrics(device_id: str, metric_name: str, hours: int = 24) -> dict:
    """查询设备指标数据

    Args:
        device_id: 设备ID
        metric_name: 指标名称
        hours: 查询最近多少小时
    """
    result = doris_client.query(f"""
        SELECT
            event_hour,
            avg_value,
            min_value,
            max_value
        FROM dws.device_metrics_1h
        WHERE device_id = '{device_id}'
            AND metric_name = '{metric_name}'
            AND event_hour >= NOW() - INTERVAL {hours} HOUR
        ORDER BY event_hour
    """)
    return {"data": result, "device_id": device_id, "metric_name": metric_name}

@tool
def run_anomaly_detection(device_id: str) -> dict:
    """运行异常检测模型

    Args:
        device_id: 设备ID
    """
    # 获取最新指标
    metrics = get_latest_metrics(device_id)

    # 调用异常检测模型
    result = model_client.predict("anomaly-detector", metrics)

    return {
        "device_id": device_id,
        "is_anomaly": result["is_anomaly"],
        "anomaly_score": result["score"],
        "anomaly_type": result.get("type")
    }

tools = [
    query_knowledge_base,
    query_device_logs,
    query_device_metrics,
    run_anomaly_detection
]
```

## 4. API 服务

```python
# agent/api.py
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional

app = FastAPI(title="Agent Service")

class DiagnosisRequest(BaseModel):
    device_id: str
    symptom: str
    logs: Optional[List[str]] = None
    include_metrics: bool = True

class DiagnosisResponse(BaseModel):
    root_cause: str
    solution: str
    confidence: float
    sources: List[dict]

@app.post("/diagnose", response_model=DiagnosisResponse)
async def diagnose(request: DiagnosisRequest):
    """执行故障诊断"""

    # 获取日志和指标
    logs = request.logs or await get_recent_logs(request.device_id)
    metrics = await get_device_metrics(request.device_id) if request.include_metrics else {}

    # 初始化状态
    initial_state = DiagnosisState(
        device_id=request.device_id,
        symptom=request.symptom,
        logs=logs,
        metrics=metrics,
        messages=[],
        retrieved_context=[],
        model_predictions={},
        analysis_result="",
        root_cause=None,
        solution=None,
        confidence=0.0,
        sources=[]
    )

    # 运行 Agent
    agent = create_diagnosis_agent()
    result = await agent.ainvoke(initial_state)

    return DiagnosisResponse(
        root_cause=result["root_cause"],
        solution=result["solution"],
        confidence=result["confidence"],
        sources=result["sources"]
    )
```

## 5. 部署配置

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: agent-service
  namespace: dts-aistack
spec:
  replicas: 2
  selector:
    matchLabels:
      app: agent-service
  template:
    metadata:
      labels:
        app: agent-service
    spec:
      containers:
      - name: agent
        image: dts-aistack/agent-service:latest
        ports:
        - containerPort: 8000
        env:
        - name: RAG_SERVICE_URL
          value: "http://rag-service:8000"
        - name: LITELLM_URL
          value: "http://litellm:4000"
        - name: ES_URL
          value: "http://elasticsearch:9200"
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
```

## 6. 监控与反馈

```python
# agent/feedback.py

async def record_diagnosis_result(
    diagnosis_id: str,
    result: DiagnosisResponse,
    feedback: str = None  # 'correct', 'partial', 'incorrect'
):
    """记录诊断结果，用于后续模型优化"""
    await db.execute("""
        INSERT INTO ai.diagnosis_history
        (diagnosis_id, device_id, symptom, root_cause, solution, confidence, feedback, created_at)
        VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
    """, ...)

    # 如果是正确的诊断，可以加入 SFT 数据集
    if feedback == 'correct':
        await add_to_sft_dataset(result)
```

## 7. 最佳实践

1. **工具设计**：每个工具职责单一，描述清晰
2. **状态管理**：合理设计状态结构，避免状态爆炸
3. **错误处理**：工具调用失败时优雅降级
4. **超时控制**：设置合理的执行超时
5. **反馈闭环**：收集用户反馈持续优化
