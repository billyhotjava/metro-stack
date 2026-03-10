# 基础设施层设计

## 1. 概述

基于 **Rancher + RKE2** 构建容器化基础设施，提供集群管理、认证、网关、监控、存储等基础能力。

## 2. 组件清单

| 组件 | 用途 | 版本 |
|------|------|------|
| **Rancher** | K8s 集群管理平台 | 2.8+ |
| **RKE2** | K8s 发行版 | 1.29+ |
| **Longhorn** | 分布式存储 | 1.6+ |
| **Keycloak** | 身份认证 | 26.x |
| **Traefik** | API 网关 / Ingress | 3.x |
| **Prometheus** | 监控 (Rancher 内置) | 2.x |
| **Grafana** | 可视化 (Rancher 内置) | 10.x |
| **Nvidia GPU Operator** | GPU 管理 | 23.x |

## 3. 部署架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          Infrastructure Architecture                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                    Rancher Management Node                            │ │
│  │                                                                       │ │
│  │  ┌─────────────────────────────────────────────────────────────────┐ │ │
│  │  │                   Rancher Server (Docker)                       │ │ │
│  │  │                                                                 │ │ │
│  │  │  • Dashboard UI        • Fleet (GitOps)                        │ │ │
│  │  │  • App Catalog         • CIS Benchmark                        │ │ │
│  │  │  • RBAC Management     • Backup/Restore                       │ │ │
│  │  │  • Monitoring Stack    • Alert Management                     │ │ │
│  │  │                                                                 │ │ │
│  │  └─────────────────────────────────────────────────────────────────┘ │ │
│  │                                                                       │ │
│  │  推荐配置: 4C8G, 独立部署                                             │ │
│  │                                                                       │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                    │                                        │
│                                    │ Manage                                 │
│                                    ▼                                        │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                     RKE2 Downstream Cluster                           │ │
│  │                                                                       │ │
│  │  ┌────────────────────── Control Plane ──────────────────────────┐   │ │
│  │  │  ┌──────────┐    ┌──────────┐    ┌──────────┐                │   │ │
│  │  │  │ Master-1 │    │ Master-2 │    │ Master-3 │                │   │ │
│  │  │  │  4C8G    │    │  4C8G    │    │  4C8G    │                │   │ │
│  │  │  │ etcd     │    │ etcd     │    │ etcd     │                │   │ │
│  │  │  └──────────┘    └──────────┘    └──────────┘                │   │ │
│  │  └──────────────────────────────────────────────────────────────┘   │ │
│  │                                                                       │ │
│  │  ┌──────────────────── Data/Compute ────────────────────────────┐   │ │
│  │  │  ┌──────────┐    ┌──────────┐    ┌──────────┐               │   │ │
│  │  │  │ Worker-1 │    │ Worker-2 │    │ Worker-3 │               │   │ │
│  │  │  │ 16C64G   │    │ 16C64G   │    │ 16C64G   │               │   │ │
│  │  │  │ 1TB SSD  │    │ 1TB SSD  │    │ 1TB SSD  │               │   │ │
│  │  │  │ Longhorn │    │ Longhorn │    │ Longhorn │               │   │ │
│  │  │  └──────────┘    └──────────┘    └──────────┘               │   │ │
│  │  └──────────────────────────────────────────────────────────────┘   │ │
│  │                                                                       │ │
│  │  ┌──────────────────── GPU Nodes ───────────────────────────────┐   │ │
│  │  │  ┌──────────┐    ┌──────────┐                                │   │ │
│  │  │  │  GPU-1   │    │  GPU-2   │  (按需扩展)                    │   │ │
│  │  │  │ 16C64G   │    │ 16C64G   │                                │   │ │
│  │  │  │ A10 24GB │    │ A100 40G │                                │   │ │
│  │  │  └──────────┘    └──────────┘                                │   │ │
│  │  └──────────────────────────────────────────────────────────────┘   │ │
│  │                                                                       │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 4. Rancher 安装

### 4.1 安装 Rancher Server

```bash
# 单节点 Docker 安装 (适合管理节点)
docker run -d --restart=unless-stopped \
  -p 80:80 -p 443:443 \
  --privileged \
  -v /opt/rancher:/var/lib/rancher \
  rancher/rancher:v2.8.5

# 或 Helm 安装 (高可用)
helm repo add rancher-stable https://releases.rancher.com/server-charts/stable
helm repo update

kubectl create namespace cattle-system

# 安装 cert-manager
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.14.0/cert-manager.yaml

# 安装 Rancher
helm install rancher rancher-stable/rancher \
  --namespace cattle-system \
  --set hostname=rancher.dts.local \
  --set bootstrapPassword=admin \
  --set replicas=3
```

### 4.2 创建 RKE2 下游集群

```bash
# 在 Rancher UI 中创建集群后，在各节点执行注册命令

# Master 节点
curl -fL https://rancher.dts.local/system-agent-install.sh | \
  sudo sh -s - \
  --server https://rancher.dts.local \
  --label 'cattle.io/os=linux' \
  --token <TOKEN> \
  --etcd --controlplane

# Worker 节点
curl -fL https://rancher.dts.local/system-agent-install.sh | \
  sudo sh -s - \
  --server https://rancher.dts.local \
  --label 'cattle.io/os=linux' \
  --token <TOKEN> \
  --worker

# GPU 节点 (额外标签)
curl -fL https://rancher.dts.local/system-agent-install.sh | \
  sudo sh -s - \
  --server https://rancher.dts.local \
  --label 'cattle.io/os=linux' \
  --label 'node.kubernetes.io/gpu=true' \
  --token <TOKEN> \
  --worker
```

### 4.3 RKE2 配置

```yaml
# /etc/rancher/rke2/config.yaml (Master)
write-kubeconfig-mode: "0644"
tls-san:
  - "rancher.dts.local"
  - "10.0.0.10"
cni: calico
disable:
  - rke2-ingress-nginx    # 使用 Traefik 替代
etcd-expose-metrics: true
kube-apiserver-arg:
  - "audit-log-maxage=30"
  - "audit-log-maxbackup=10"
  - "audit-log-maxsize=100"
kubelet-arg:
  - "max-pods=250"

---
# /etc/rancher/rke2/config.yaml (Worker)
write-kubeconfig-mode: "0644"
kubelet-arg:
  - "max-pods=250"
  - "system-reserved=cpu=500m,memory=1Gi"
  - "kube-reserved=cpu=500m,memory=1Gi"
```

## 5. 集群规划

### 5.1 节点规划

| 节点类型 | 数量 | 配置 | 用途 | 标签 |
|----------|------|------|------|------|
| **Rancher** | 1 | 4C8G 100G | 管理平面 | - |
| **Master** | 3 | 4C8G 100G | 控制平面 + etcd | `node-role=master` |
| **Worker** | 3+ | 16C64G 1TB SSD | 通用工作负载 | `node-role=worker` |
| **GPU** | 1+ | 16C64G + GPU | AI 训练/推理 | `node-role=gpu` |

### 5.2 Namespace 规划

```yaml
# 创建 Namespace
apiVersion: v1
kind: Namespace
metadata:
  name: dts-platform
  labels:
    project: dts-aistack
    tier: application
---
apiVersion: v1
kind: Namespace
metadata:
  name: dts-data
  labels:
    project: dts-aistack
    tier: data
---
apiVersion: v1
kind: Namespace
metadata:
  name: dts-ai
  labels:
    project: dts-aistack
    tier: ai
---
apiVersion: v1
kind: Namespace
metadata:
  name: dts-infra
  labels:
    project: dts-aistack
    tier: infrastructure
```

### 5.3 Namespace 与组件映射

| Namespace | 组件 |
|-----------|------|
| `dts-platform` | dts-admin, dts-platform, 前端应用 |
| `dts-data` | Kafka, Flink, Doris, Iceberg/Nessie, dbt, SeaTunnel |
| `dts-ai` | RAG, Agent, TEI, vLLM, LiteLLM, Ray, MLflow |
| `dts-infra` | PostgreSQL, MinIO, ES, Keycloak, Traefik |
| `cattle-monitoring-system` | Prometheus, Grafana (Rancher 管理) |
| `longhorn-system` | Longhorn (Rancher 管理) |

## 6. 存储策略

### 6.1 Longhorn 配置

```bash
# 通过 Rancher App Catalog 安装 Longhorn
# 或 Helm 安装
helm repo add longhorn https://charts.longhorn.io
helm repo update

helm install longhorn longhorn/longhorn \
  --namespace longhorn-system \
  --create-namespace \
  --set defaultSettings.defaultDataPath="/longhorn" \
  --set defaultSettings.defaultReplicaCount=2 \
  --set defaultSettings.storageOverProvisioningPercentage=200
```

### 6.2 StorageClass 规划

```yaml
# 通用存储 (Longhorn, 2 副本)
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: longhorn-standard
provisioner: driver.longhorn.io
allowVolumeExpansion: true
parameters:
  numberOfReplicas: "2"
  staleReplicaTimeout: "2880"
  fromBackup: ""
reclaimPolicy: Retain

---
# 高性能存储 (Local SSD, 无副本)
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-ssd
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
```

### 6.3 存储分配策略

```
┌──────────────────────────────────────────────────────────────────────┐
│                       Storage Allocation                              │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Longhorn (longhorn-standard)                                        │
│  ├── PostgreSQL           50Gi   (元数据 + AGE + pgvector)           │
│  ├── Keycloak             10Gi                                       │
│  ├── Nessie               10Gi                                       │
│  ├── MLflow               20Gi                                       │
│  ├── OpenMetadata          20Gi                                       │
│  └── Airflow               20Gi                                       │
│  Total: ~130Gi                                                       │
│                                                                      │
│  Local SSD (local-ssd) - 高 IO 场景                                  │
│  ├── Kafka Broker         500Gi × 3 = 1.5TB                         │
│  ├── Doris BE             500Gi × 3 = 1.5TB                         │
│  ├── Elasticsearch        200Gi × 3 = 600GB                         │
│  └── Flink RocksDB         50Gi × 3 = 150GB                         │
│  Total: ~3.75TB                                                      │
│                                                                      │
│  MinIO (S3 API) - 对象存储                                           │
│  ├── Iceberg 数据文件      按需扩展                                   │
│  ├── 原始文档              按需扩展                                   │
│  ├── 模型文件              按需扩展                                   │
│  └── 检查点/备份           按需扩展                                   │
│  Total: 500Gi × 4 = 2TB (初始)                                      │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

## 7. 网络配置

### 7.1 CNI 选择

RKE2 默认使用 **Canal (Calico + Flannel)**，满足需求：
- NetworkPolicy 支持
- Pod 间通信
- Service Mesh 兼容

### 7.2 Traefik Ingress

```yaml
# 通过 Helm 安装 Traefik (替代 RKE2 默认的 nginx-ingress)
helm repo add traefik https://traefik.github.io/charts
helm install traefik traefik/traefik \
  --namespace dts-infra \
  --set ports.web.nodePort=30080 \
  --set ports.websecure.nodePort=30443 \
  --set service.type=NodePort
```

### 7.3 Ingress 路由规划

```yaml
# IngressRoute - 平台服务
apiVersion: traefik.io/v1alpha1
kind: IngressRoute
metadata:
  name: dts-platform-routes
  namespace: dts-infra
spec:
  entryPoints:
    - websecure
  routes:
    # Admin 管理后台
    - match: Host(`admin.dts.local`)
      kind: Rule
      services:
        - name: dts-admin-webapp
          namespace: dts-platform
          port: 80

    # Platform 数据平台
    - match: Host(`platform.dts.local`)
      kind: Rule
      services:
        - name: dts-platform-webapp
          namespace: dts-platform
          port: 80

    # API 服务
    - match: Host(`api.dts.local`) && PathPrefix(`/admin`)
      kind: Rule
      services:
        - name: dts-admin
          namespace: dts-platform
          port: 8080

    - match: Host(`api.dts.local`) && PathPrefix(`/platform`)
      kind: Rule
      services:
        - name: dts-platform
          namespace: dts-platform
          port: 8080

    # AI 服务
    - match: Host(`api.dts.local`) && PathPrefix(`/ai/rag`)
      kind: Rule
      services:
        - name: rag-service
          namespace: dts-ai
          port: 8000

    - match: Host(`api.dts.local`) && PathPrefix(`/ai/agent`)
      kind: Rule
      services:
        - name: agent-service
          namespace: dts-ai
          port: 8000

    - match: Host(`api.dts.local`) && PathPrefix(`/ai/chat`)
      kind: Rule
      services:
        - name: litellm
          namespace: dts-ai
          port: 4000
  tls:
    secretName: dts-tls-cert
```

## 8. GPU 管理

### 8.1 安装 Nvidia GPU Operator

```bash
# 通过 Rancher App Catalog 安装
# 或 Helm 安装
helm repo add nvidia https://helm.ngc.nvidia.com/nvidia
helm repo update

helm install --wait gpu-operator nvidia/gpu-operator \
  --namespace gpu-operator \
  --create-namespace \
  --set driver.enabled=true \
  --set toolkit.enabled=true \
  --set devicePlugin.enabled=true \
  --set dcgmExporter.enabled=true
```

### 8.2 GPU 节点调度

```yaml
# GPU 节点 Taint (确保非 GPU 任务不调度到 GPU 节点)
kubectl taint nodes gpu-node-1 nvidia.com/gpu=true:NoSchedule

# GPU Pod 示例
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vllm-inference
  namespace: dts-ai
spec:
  template:
    spec:
      tolerations:
        - key: nvidia.com/gpu
          operator: Equal
          value: "true"
          effect: NoSchedule
      nodeSelector:
        node-role: gpu
      containers:
      - name: vllm
        image: vllm/vllm-openai:latest
        resources:
          limits:
            nvidia.com/gpu: 1
```

### 8.3 GPU 资源配额

```yaml
# GPU Namespace 配额
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-quota
  namespace: dts-ai
spec:
  hard:
    requests.nvidia.com/gpu: "4"
    limits.nvidia.com/gpu: "4"
```

## 9. 监控体系

### 9.1 Rancher Monitoring Stack

Rancher 内置 **Monitoring V2** (基于 kube-prometheus-stack)：

```
┌─────────────────────────────────────────────────────────┐
│                   Monitoring Architecture                │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐  │
│  │ Prometheus  │   │  Grafana    │   │ Alertmanager│  │
│  │             │   │             │   │             │  │
│  │  Metrics    │──►│ Dashboards  │   │  Rules      │  │
│  │  Storage    │   │             │   │  Routing    │  │
│  └──────┬──────┘   └─────────────┘   └─────────────┘  │
│         │                                               │
│         │ Scrape                                        │
│         │                                               │
│  ┌──────┴──────────────────────────────────────────┐   │
│  │              ServiceMonitor / PodMonitor         │   │
│  │                                                  │   │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐   │   │
│  │  │ Kafka  │ │ Flink  │ │ Doris  │ │  GPU   │   │   │
│  │  │Exporter│ │Metrics │ │Metrics │ │  DCGM  │   │   │
│  │  └────────┘ └────────┘ └────────┘ └────────┘   │   │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐   │   │
│  │  │ PG     │ │  ES    │ │ MinIO  │ │ Custom │   │   │
│  │  │Exporter│ │Exporter│ │Metrics │ │  App   │   │   │
│  │  └────────┘ └────────┘ └────────┘ └────────┘   │   │
│  │                                                  │   │
│  └──────────────────────────────────────────────────┘   │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 9.2 ServiceMonitor 示例

```yaml
# Kafka 监控
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: kafka-metrics
  namespace: cattle-monitoring-system
spec:
  selector:
    matchLabels:
      app: kafka-exporter
  namespaceSelector:
    matchNames:
      - dts-data
  endpoints:
    - port: metrics
      interval: 15s

---
# AI 服务监控
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: ai-services-metrics
  namespace: cattle-monitoring-system
spec:
  selector:
    matchLabels:
      monitoring: enabled
  namespaceSelector:
    matchNames:
      - dts-ai
  endpoints:
    - port: metrics
      interval: 30s
```

### 9.3 Grafana Dashboard

预置 Dashboard：

| Dashboard | 说明 |
|-----------|------|
| K8s Cluster Overview | 集群资源概览 |
| Kafka Monitoring | Broker、Topic、Consumer Lag |
| Flink Jobs | 作业状态、吞吐、延迟 |
| Doris Cluster | FE/BE 状态、查询性能 |
| PostgreSQL | 连接数、查询性能 |
| GPU Monitoring | GPU 利用率、显存、温度 |
| AI Services | RAG 延迟、Agent 执行、LLM 调用 |

## 10. 安全配置

### 10.1 RKE2 安全加固

RKE2 默认通过 CIS 1.6 Benchmark：

```yaml
# /etc/rancher/rke2/config.yaml
profile: cis-1.6
selinux: true
protect-kernel-defaults: true
```

### 10.2 RBAC 配置

```yaml
# 平台管理员
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: dts-platform-admin
rules:
  - apiGroups: [""]
    resources: ["*"]
    verbs: ["*"]
    namespaces: ["dts-platform", "dts-data", "dts-ai"]

---
# AI 开发者 (只能访问 AI 命名空间)
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: dts-ai-developer
  namespace: dts-ai
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "update", "patch"]
```

### 10.3 Keycloak 集成

```yaml
# Rancher 配置 Keycloak 作为外部认证
# Rancher UI → Global Settings → Authentication → OpenID Connect

# 配置参数
Client ID: rancher
Client Secret: <secret>
Auth Endpoint: https://keycloak.dts.local/realms/dts/protocol/openid-connect/auth
Token Endpoint: https://keycloak.dts.local/realms/dts/protocol/openid-connect/token
```

## 11. 备份与恢复

### 11.1 Rancher Backup

```bash
# 安装 Rancher Backup Operator (通过 App Catalog)
helm install rancher-backup-crd rancher-charts/rancher-backup-crd \
  --namespace cattle-resources-system \
  --create-namespace

helm install rancher-backup rancher-charts/rancher-backup \
  --namespace cattle-resources-system
```

```yaml
# 定时备份
apiVersion: resources.cattle.io/v1
kind: Backup
metadata:
  name: rancher-daily-backup
spec:
  schedule: "0 2 * * *"  # 每天凌晨 2 点
  retentionCount: 7
  storageLocation:
    s3:
      credentialSecretName: minio-credentials
      credentialSecretNamespace: cattle-resources-system
      bucketName: rancher-backups
      endpoint: minio.dts-infra:9000
      insecureTLSSkipVerify: true
```

### 11.2 etcd 备份

```bash
# RKE2 自动 etcd 快照 (默认每 12 小时)
# 配置保留策略
# /etc/rancher/rke2/config.yaml
etcd-snapshot-schedule-cron: "0 */6 * * *"   # 每 6 小时
etcd-snapshot-retention: 10                   # 保留 10 个
etcd-s3: true
etcd-s3-endpoint: minio.dts-infra:9000
etcd-s3-bucket: etcd-backups
etcd-s3-access-key: <key>
etcd-s3-secret-key: <secret>
etcd-s3-skip-ssl-verify: true
```

## 12. Fleet GitOps (可选)

Rancher 内置 **Fleet** 支持 GitOps 部署：

```yaml
# fleet.yaml
defaultNamespace: dts-ai
helm:
  releaseName: rag-service
  chart: ./charts/rag-service
  values:
    replicaCount: 2
    image:
      tag: "v1.0.0"
targetCustomizations:
  - name: production
    clusterSelector:
      matchLabels:
        env: production
    helm:
      values:
        replicaCount: 3
```

## 13. 最低硬件配置

### 13.1 最小规模 (开发/POC)

| 节点 | 数量 | 配置 | 说明 |
|------|------|------|------|
| Rancher | 1 | 4C8G 100G | 管理节点 |
| All-in-one | 3 | 16C64G 1TB SSD | Master + Worker |
| GPU | 1 | 16C64G + A10 | AI 训练/推理 |
| **合计** | **5** | | |

### 13.2 生产规模

| 节点 | 数量 | 配置 | 说明 |
|------|------|------|------|
| Rancher | 1 | 4C8G 100G | 管理节点 |
| Master | 3 | 4C8G 100G | 控制平面 |
| Worker | 5+ | 16C64G 1TB SSD | 通用工作负载 |
| GPU | 2+ | 16C64G + A100 | AI 训练/推理 |
| **合计** | **11+** | | |

## 14. 详细设计文档

- [Rancher 部署指南](./rancher.md)
- [RKE2 集群配置](./rke2.md)
- [Keycloak 详细设计](./keycloak.md)
- [Traefik 详细设计](./traefik.md)
- [GPU 管理详细设计](./gpu.md)
