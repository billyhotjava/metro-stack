# LLM 网关详细设计

## 1. 概述

LLM 网关 (LiteLLM) 提供统一的 LLM 调用接口，支持 OpenAI、Claude、本地 vLLM 等多种后端，实现负载均衡、fallback、成本追踪。

## 2. 部署配置

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: litellm
  namespace: dts-aistack
spec:
  replicas: 2
  selector:
    matchLabels:
      app: litellm
  template:
    metadata:
      labels:
        app: litellm
    spec:
      containers:
      - name: litellm
        image: ghcr.io/berriai/litellm:main-latest
        ports:
        - containerPort: 4000
        env:
        - name: LITELLM_MASTER_KEY
          valueFrom:
            secretKeyRef:
              name: litellm-secret
              key: master-key
        - name: DATABASE_URL
          value: "postgresql://user:pass@postgresql:5432/litellm"
        volumeMounts:
        - name: config
          mountPath: /app/config.yaml
          subPath: config.yaml
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
      volumes:
      - name: config
        configMap:
          name: litellm-config
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: litellm-config
  namespace: dts-aistack
data:
  config.yaml: |
    model_list:
      # OpenAI
      - model_name: gpt-4
        litellm_params:
          model: openai/gpt-4-turbo
          api_key: os.environ/OPENAI_API_KEY

      - model_name: gpt-3.5-turbo
        litellm_params:
          model: openai/gpt-3.5-turbo
          api_key: os.environ/OPENAI_API_KEY

      # Claude
      - model_name: claude-3-sonnet
        litellm_params:
          model: anthropic/claude-3-sonnet-20240229
          api_key: os.environ/ANTHROPIC_API_KEY

      # 本地 vLLM
      - model_name: qwen-7b
        litellm_params:
          model: openai/qwen-7b
          api_base: http://vllm:8000/v1
          api_key: "fake-key"

      - model_name: fault-classifier
        litellm_params:
          model: openai/fault-classifier
          api_base: http://vllm:8000/v1
          api_key: "fake-key"

    litellm_settings:
      drop_params: true
      set_verbose: false

    router_settings:
      routing_strategy: "least-busy"
      model_group_alias:
        default-chat: ["gpt-3.5-turbo", "claude-3-sonnet"]
        advanced-chat: ["gpt-4", "claude-3-sonnet"]
        local-model: ["qwen-7b"]
```

## 3. 统一调用接口

```python
# llm/client.py
from typing import List, Dict, Optional, AsyncGenerator
import httpx
from pydantic import BaseModel

class Message(BaseModel):
    role: str
    content: str

class LLMClient:
    def __init__(self, base_url: str = "http://litellm:4000", api_key: str = None):
        self.base_url = base_url
        self.api_key = api_key
        self.client = httpx.AsyncClient(timeout=120.0)

    async def chat(
        self,
        messages: List[Message],
        model: str = "gpt-3.5-turbo",
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs
    ) -> str:
        """同步聊天"""
        response = await self.client.post(
            f"{self.base_url}/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": model,
                "messages": [m.dict() for m in messages],
                "temperature": temperature,
                "max_tokens": max_tokens,
                **kwargs
            }
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    async def chat_stream(
        self,
        messages: List[Message],
        model: str = "gpt-3.5-turbo",
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """流式聊天"""
        async with self.client.stream(
            "POST",
            f"{self.base_url}/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": model,
                "messages": [m.dict() for m in messages],
                "stream": True,
                **kwargs
            }
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = line[6:]
                    if data != "[DONE]":
                        import json
                        chunk = json.loads(data)
                        if chunk["choices"][0].get("delta", {}).get("content"):
                            yield chunk["choices"][0]["delta"]["content"]

    async def embed(
        self,
        texts: List[str],
        model: str = "text-embedding-3-small"
    ) -> List[List[float]]:
        """文本向量化"""
        response = await self.client.post(
            f"{self.base_url}/v1/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": model, "input": texts}
        )
        response.raise_for_status()
        return [item["embedding"] for item in response.json()["data"]]
```

## 4. 负载均衡与 Fallback

```yaml
# LiteLLM 高级配置
model_list:
  # 主模型组
  - model_name: chat-primary
    litellm_params:
      model: openai/gpt-4-turbo
      api_key: os.environ/OPENAI_API_KEY
    model_info:
      max_tokens: 128000

  # 备用模型组
  - model_name: chat-fallback
    litellm_params:
      model: anthropic/claude-3-sonnet-20240229
      api_key: os.environ/ANTHROPIC_API_KEY

router_settings:
  # 负载均衡策略
  routing_strategy: "least-busy"  # or "round-robin", "latency-based"

  # Fallback 配置
  fallbacks: [
    {"chat-primary": ["chat-fallback"]}
  ]

  # 重试配置
  num_retries: 3
  retry_after: 5

  # 超时配置
  timeout: 120
  stream_timeout: 600

  # 速率限制
  max_parallel_requests: 100
```

## 5. 成本追踪

```python
# llm/cost_tracker.py
from datetime import datetime
from typing import Dict
import asyncpg

class CostTracker:
    # 模型定价 (USD per 1K tokens)
    PRICING = {
        "gpt-4-turbo": {"input": 0.01, "output": 0.03},
        "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
        "claude-3-sonnet": {"input": 0.003, "output": 0.015},
        "qwen-7b": {"input": 0, "output": 0},  # 本地模型
    }

    def __init__(self, db_pool: asyncpg.Pool):
        self.db = db_pool

    async def track_usage(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        user_id: str = None,
        request_id: str = None
    ):
        pricing = self.PRICING.get(model, {"input": 0, "output": 0})
        cost = (input_tokens * pricing["input"] + output_tokens * pricing["output"]) / 1000

        await self.db.execute("""
            INSERT INTO ai.llm_usage_logs
            (model, input_tokens, output_tokens, cost_usd, user_id, request_id, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
        """, model, input_tokens, output_tokens, cost, user_id, request_id, datetime.utcnow())

    async def get_daily_cost(self, date: datetime = None) -> Dict:
        date = date or datetime.utcnow().date()
        rows = await self.db.fetch("""
            SELECT model, SUM(cost_usd) as total_cost, SUM(input_tokens + output_tokens) as total_tokens
            FROM ai.llm_usage_logs
            WHERE DATE(created_at) = $1
            GROUP BY model
        """, date)
        return {row['model']: {'cost': row['total_cost'], 'tokens': row['total_tokens']} for row in rows}
```

## 6. 监控指标

| 指标 | 说明 | 告警阈值 |
|------|------|----------|
| llm_request_latency_ms | 请求延迟 | > 30000ms |
| llm_request_errors | 错误数 | > 10/min |
| llm_tokens_used | Token 使用量 | 按预算 |
| llm_cost_daily | 每日成本 | 按预算 |

## 7. Prometheus 指标

```python
# llm/metrics.py
from prometheus_client import Counter, Histogram

llm_requests_total = Counter(
    'llm_requests_total',
    'Total LLM requests',
    ['model', 'status']
)

llm_latency_seconds = Histogram(
    'llm_latency_seconds',
    'LLM request latency',
    ['model'],
    buckets=[0.5, 1, 2, 5, 10, 30, 60, 120]
)

llm_tokens_total = Counter(
    'llm_tokens_total',
    'Total tokens used',
    ['model', 'type']  # type: input/output
)
```
