# DTS AIStack Deployment

## Directory Structure

```
deploy/
├── rancher/                    # Rancher Server 安装
│   └── install.sh
├── rke2/                       # RKE2 集群配置
│   ├── config-master.yaml
│   ├── config-worker.yaml
│   └── setup-node.sh
├── namespaces/                 # Namespace 定义
│   └── namespaces.yaml
├── storage/                    # 存储配置
│   ├── longhorn-values.yaml
│   └── storageclasses.yaml
├── base/                       # 基础组件部署
│   ├── postgresql/
│   │   ├── namespace-config.yaml    # ConfigMap (init SQL + tuning)
│   │   ├── statefulset.yaml         # StatefulSet + Service + Backup
│   │   └── install-age.yaml         # Apache AGE extension installer
│   ├── minio/
│   │   └── statefulset.yaml         # StatefulSet + Service + Bucket init
│   ├── kafka/
│   │   ├── strimzi-operator.yaml    # Operator installation notes
│   │   ├── kafka-cluster.yaml       # KRaft cluster (3 controller + 3 broker)
│   │   ├── topics.yaml              # Topic definitions
│   │   └── users.yaml               # User ACLs
│   ├── keycloak/
│   │   └── deployment.yaml          # Deployment + Service + Realm init
│   └── traefik/
│       ├── traefik-values.yaml      # Helm values
│       ├── middleware.yaml          # Rate limit, CORS, auth, headers
│       └── ingressroutes.yaml       # IngressRoute definitions
└── scripts/                    # 运维脚本
```

## Deployment Order (P0)

```bash
# 1. Install Rancher Server (on management node)
./rancher/install.sh

# 2. Setup RKE2 nodes
# First master (cluster init):
./rke2/setup-node.sh --role master --cluster-init
# Additional masters:
./rke2/setup-node.sh --role master --server <first-master-ip> --token <token>
# Workers:
./rke2/setup-node.sh --role worker --server <first-master-ip> --token <token>
# GPU workers:
./rke2/setup-node.sh --role gpu --server <first-master-ip> --token <token>

# 3. Apply namespaces and resource quotas
kubectl apply -f namespaces/namespaces.yaml

# 4. Install Longhorn storage
helm repo add longhorn https://charts.longhorn.io
helm install longhorn longhorn/longhorn -n longhorn-system \
  --create-namespace -f storage/longhorn-values.yaml
kubectl apply -f storage/storageclasses.yaml

# 5. Install Traefik ingress
helm repo add traefik https://traefik.github.io/charts
helm install traefik traefik/traefik -n dts-infra -f base/traefik/traefik-values.yaml
kubectl apply -f base/traefik/middleware.yaml
kubectl apply -f base/traefik/ingressroutes.yaml

# 6. Deploy PostgreSQL (with pgvector)
kubectl apply -f base/postgresql/namespace-config.yaml
kubectl apply -f base/postgresql/statefulset.yaml
# Wait for PG ready, then install AGE:
kubectl apply -f base/postgresql/install-age.yaml

# 7. Deploy MinIO
kubectl apply -f base/minio/statefulset.yaml

# 8. Deploy Kafka (Strimzi)
helm repo add strimzi https://strimzi.io/charts/
helm install strimzi-kafka-operator strimzi/strimzi-kafka-operator \
  -n dts-data --set watchNamespaces="{dts-data}"
# Wait for operator ready:
kubectl apply -f base/kafka/kafka-cluster.yaml
# Wait for cluster ready:
kubectl apply -f base/kafka/topics.yaml
kubectl apply -f base/kafka/users.yaml

# 9. Deploy Keycloak
kubectl apply -f base/keycloak/deployment.yaml
```

## Prerequisites

- Docker 24+ (Rancher management node)
- Ubuntu 22.04 / RHEL 9 (all nodes)
- Min 3 master + 3 worker nodes
- Network connectivity between all nodes
- DNS entries for *.dts.local (or /etc/hosts)

## Namespaces

| Namespace | Purpose | Components |
|-----------|---------|------------|
| dts-platform | Application services | Gateway, Microservices |
| dts-data | Data infrastructure | PostgreSQL, MinIO, Kafka, Iceberg |
| dts-ai | AI workloads | Embedding, RAG, LLM, Agents |
| dts-infra | Infrastructure | Keycloak, Traefik |

## Storage Classes

| StorageClass | Provisioner | Use Case |
|-------------|-------------|----------|
| longhorn-standard | Longhorn (2 replicas) | General stateful workloads |
| longhorn-fast | Longhorn (SSD selector) | High-performance workloads |
| local-ssd | No provisioner | Kafka, Doris (manual PV) |
| longhorn-backup | Longhorn (1 replica) | Backup data |

## Important Notes

- **Change all passwords** in Secret resources before production deployment
- **TLS certificates**: Configure cert-manager or provide certificates for Traefik
- **DNS**: All IngressRoutes use `*.dts.local` - update for your domain
- **GPU nodes**: Install NVIDIA GPU Operator after RKE2 cluster is ready
