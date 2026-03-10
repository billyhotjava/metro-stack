#!/bin/bash
# ============================================================================
# RKE2 Node Setup Script
# ============================================================================
# Usage: ./setup-node.sh --role [master|worker|gpu] [OPTIONS]
#
# Options:
#   --role ROLE            Node role: master, worker, gpu
#   --server SERVER        First master address (for joining nodes)
#   --token TOKEN          Node token (for joining nodes)
#   --cluster-init         Initialize new cluster (first master only)
#   --help                 Show this help
# ============================================================================

set -euo pipefail

ROLE=""
SERVER=""
TOKEN=""
CLUSTER_INIT=false
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ---- Parse Arguments ----
while [[ $# -gt 0 ]]; do
    case $1 in
        --role)          ROLE="$2"; shift 2 ;;
        --server)        SERVER="$2"; shift 2 ;;
        --token)         TOKEN="$2"; shift 2 ;;
        --cluster-init)  CLUSTER_INIT=true; shift ;;
        --help)
            head -14 "$0" | tail -12
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            exit 1
            ;;
    esac
done

if [ -z "$ROLE" ]; then
    log_error "Role is required. Use --role master|worker|gpu"
    exit 1
fi

# ---- Pre-flight ----
preflight() {
    if [ "$EUID" -ne 0 ]; then
        log_error "Please run as root"
        exit 1
    fi

    # Disable swap
    swapoff -a
    sed -i '/swap/d' /etc/fstab
    log_info "Swap disabled"

    # Load kernel modules
    cat > /etc/modules-load.d/rke2.conf << EOF
overlay
br_netfilter
ip_conntrack
EOF
    modprobe overlay
    modprobe br_netfilter
    modprobe ip_conntrack || true

    # Sysctl settings
    cat > /etc/sysctl.d/99-rke2.conf << EOF
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
net.ipv4.tcp_max_syn_backlog        = 65536
net.core.somaxconn                  = 65536
fs.inotify.max_user_watches         = 524288
fs.inotify.max_user_instances       = 8192
vm.max_map_count                    = 262144
EOF
    sysctl --system > /dev/null 2>&1

    log_info "Kernel parameters configured"

    # Open firewall ports
    if command -v ufw &> /dev/null; then
        ufw allow 6443/tcp   # K8s API
        ufw allow 9345/tcp   # RKE2 supervisor
        ufw allow 10250/tcp  # Kubelet
        ufw allow 2379:2380/tcp  # etcd
        ufw allow 8472/udp   # VXLAN
        ufw allow 30000:32767/tcp  # NodePort
        log_info "Firewall rules added (ufw)"
    elif command -v firewall-cmd &> /dev/null; then
        firewall-cmd --permanent --add-port=6443/tcp
        firewall-cmd --permanent --add-port=9345/tcp
        firewall-cmd --permanent --add-port=10250/tcp
        firewall-cmd --permanent --add-port=2379-2380/tcp
        firewall-cmd --permanent --add-port=8472/udp
        firewall-cmd --permanent --add-port=30000-32767/tcp
        firewall-cmd --reload
        log_info "Firewall rules added (firewalld)"
    fi
}

# ---- Install RKE2 ----
install_rke2() {
    local rke2_type="server"
    if [ "$ROLE" = "worker" ] || [ "$ROLE" = "gpu" ]; then
        rke2_type="agent"
    fi

    log_info "Installing RKE2 (type: ${rke2_type})..."
    curl -sfL https://get.rke2.io | INSTALL_RKE2_TYPE="${rke2_type}" sh -

    # Enable service
    if [ "$rke2_type" = "server" ]; then
        systemctl enable rke2-server.service
    else
        systemctl enable rke2-agent.service
    fi

    log_info "RKE2 installed"
}

# ---- Configure Node ----
configure_node() {
    mkdir -p /etc/rancher/rke2
    mkdir -p /var/log/kube-audit

    local config_file="/etc/rancher/rke2/config.yaml"

    case $ROLE in
        master)
            cp "${SCRIPT_DIR}/config-master.yaml" "${config_file}"
            if [ "$CLUSTER_INIT" = true ]; then
                echo "cluster-init: true" >> "${config_file}"
                log_info "Configured as cluster initializer (first master)"
            elif [ -n "$SERVER" ] && [ -n "$TOKEN" ]; then
                echo "server: https://${SERVER}:9345" >> "${config_file}"
                echo "token: ${TOKEN}" >> "${config_file}"
                log_info "Configured to join master: ${SERVER}"
            fi
            ;;
        worker)
            cp "${SCRIPT_DIR}/config-worker.yaml" "${config_file}"
            # Add node labels
            cat >> "${config_file}" << EOF
node-label:
  - "node-role=worker"
EOF
            if [ -n "$SERVER" ] && [ -n "$TOKEN" ]; then
                echo "server: https://${SERVER}:9345" >> "${config_file}"
                echo "token: ${TOKEN}" >> "${config_file}"
            fi
            ;;
        gpu)
            cp "${SCRIPT_DIR}/config-worker.yaml" "${config_file}"
            # Add GPU labels and taints
            cat >> "${config_file}" << EOF
node-label:
  - "node-role=gpu"
  - "nvidia.com/gpu=true"
node-taint:
  - "nvidia.com/gpu=true:NoSchedule"
EOF
            if [ -n "$SERVER" ] && [ -n "$TOKEN" ]; then
                echo "server: https://${SERVER}:9345" >> "${config_file}"
                echo "token: ${TOKEN}" >> "${config_file}"
            fi
            ;;
    esac

    log_info "Node configured as: ${ROLE}"
}

# ---- Start RKE2 ----
start_rke2() {
    local service_name="rke2-server"
    if [ "$ROLE" = "worker" ] || [ "$ROLE" = "gpu" ]; then
        service_name="rke2-agent"
    fi

    log_info "Starting ${service_name}..."
    systemctl start "${service_name}"

    # Wait for service
    local attempts=0
    while [ $attempts -lt 60 ]; do
        if systemctl is-active --quiet "${service_name}"; then
            log_info "${service_name} is running"

            # Setup kubectl for master nodes
            if [ "$ROLE" = "master" ]; then
                mkdir -p ~/.kube
                ln -sf /etc/rancher/rke2/rke2.yaml ~/.kube/config
                export PATH=$PATH:/var/lib/rancher/rke2/bin
                echo 'export PATH=$PATH:/var/lib/rancher/rke2/bin' >> ~/.bashrc
                echo 'export KUBECONFIG=/etc/rancher/rke2/rke2.yaml' >> ~/.bashrc
                log_info "kubectl configured"
            fi
            return 0
        fi
        attempts=$((attempts + 1))
        sleep 5
    done

    log_error "Failed to start ${service_name}"
    journalctl -u "${service_name}" --no-pager -n 50
    exit 1
}

# ---- Print Info ----
print_info() {
    echo ""
    echo "============================================================================"
    echo "  RKE2 Node Setup Complete"
    echo "============================================================================"
    echo ""
    echo "  Role: ${ROLE}"
    echo "  Hostname: $(hostname)"
    echo "  IP: $(hostname -I | awk '{print $1}')"

    if [ "$ROLE" = "master" ] && [ "$CLUSTER_INIT" = true ]; then
        echo ""
        echo "  Node Token (for joining other nodes):"
        local token_file="/var/lib/rancher/rke2/server/node-token"
        if [ -f "$token_file" ]; then
            echo "  $(cat "$token_file")"
        else
            echo "  (waiting for token generation, check: cat ${token_file})"
        fi
        echo ""
        echo "  Join other masters:"
        echo "  ./setup-node.sh --role master --server $(hostname -I | awk '{print $1}') --token <TOKEN>"
        echo ""
        echo "  Join workers:"
        echo "  ./setup-node.sh --role worker --server $(hostname -I | awk '{print $1}') --token <TOKEN>"
    fi
    echo ""
    echo "============================================================================"
}

# ---- Main ----
main() {
    log_info "========================================="
    log_info "  DTS AIStack - RKE2 Node Setup"
    log_info "  Role: ${ROLE}"
    log_info "========================================="

    preflight
    install_rke2
    configure_node
    start_rke2
    print_info
}

main
