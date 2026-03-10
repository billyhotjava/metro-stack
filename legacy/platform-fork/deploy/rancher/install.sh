#!/bin/bash
# ============================================================================
# Rancher Server Installation Script
# ============================================================================
# Usage: ./install.sh [OPTIONS]
#
# Options:
#   --hostname HOSTNAME    Rancher hostname (default: rancher.dts.local)
#   --version VERSION      Rancher version (default: v2.8.5)
#   --data-dir DIR         Data directory (default: /opt/rancher)
#   --password PASSWORD    Bootstrap password (default: auto-generated)
#   --ssl-mode MODE        SSL mode: self-signed|letsencrypt|external
#                          (default: self-signed)
#   --help                 Show this help
# ============================================================================

set -euo pipefail

# ---- Default Configuration ----
RANCHER_HOSTNAME="${RANCHER_HOSTNAME:-rancher.dts.local}"
RANCHER_VERSION="${RANCHER_VERSION:-v2.8.5}"
RANCHER_DATA_DIR="${RANCHER_DATA_DIR:-/opt/rancher}"
RANCHER_PASSWORD=""
SSL_MODE="self-signed"

# ---- Color Output ----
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
        --hostname)   RANCHER_HOSTNAME="$2"; shift 2 ;;
        --version)    RANCHER_VERSION="$2"; shift 2 ;;
        --data-dir)   RANCHER_DATA_DIR="$2"; shift 2 ;;
        --password)   RANCHER_PASSWORD="$2"; shift 2 ;;
        --ssl-mode)   SSL_MODE="$2"; shift 2 ;;
        --help)
            head -15 "$0" | tail -13
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            exit 1
            ;;
    esac
done

# ---- Generate password if not set ----
if [ -z "$RANCHER_PASSWORD" ]; then
    RANCHER_PASSWORD=$(openssl rand -base64 16 | tr -dc 'a-zA-Z0-9' | head -c 16)
fi

# ---- Pre-flight Checks ----
preflight_check() {
    log_info "Running pre-flight checks..."

    # Check root
    if [ "$EUID" -ne 0 ]; then
        log_error "Please run as root or with sudo"
        exit 1
    fi

    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_warn "Docker not found. Installing Docker..."
        install_docker
    fi

    docker_version=$(docker version --format '{{.Server.Version}}' 2>/dev/null || echo "unknown")
    log_info "Docker version: ${docker_version}"

    # Check resources
    total_mem=$(free -g | awk '/^Mem:/{print $2}')
    total_cpu=$(nproc)

    if [ "$total_mem" -lt 4 ]; then
        log_warn "Recommended minimum 4GB RAM, found ${total_mem}GB"
    fi

    if [ "$total_cpu" -lt 2 ]; then
        log_warn "Recommended minimum 2 CPUs, found ${total_cpu}"
    fi

    # Check ports
    for port in 80 443; do
        if ss -tlnp | grep -q ":${port} "; then
            log_error "Port ${port} is already in use"
            exit 1
        fi
    done

    log_info "Pre-flight checks passed"
}

# ---- Install Docker ----
install_docker() {
    curl -fsSL https://get.docker.com | sh
    systemctl enable docker
    systemctl start docker
    log_info "Docker installed successfully"
}

# ---- Create Data Directory ----
setup_directories() {
    log_info "Setting up directories..."
    mkdir -p "${RANCHER_DATA_DIR}"
    mkdir -p "${RANCHER_DATA_DIR}/auditlog"
}

# ---- Install Rancher ----
install_rancher() {
    log_info "Installing Rancher ${RANCHER_VERSION}..."
    log_info "Hostname: ${RANCHER_HOSTNAME}"
    log_info "Data directory: ${RANCHER_DATA_DIR}"
    log_info "SSL mode: ${SSL_MODE}"

    # Stop existing Rancher container if running
    if docker ps -a --format '{{.Names}}' | grep -q '^rancher$'; then
        log_warn "Stopping existing Rancher container..."
        docker stop rancher && docker rm rancher
    fi

    # Build docker run command
    local docker_args=(
        "run" "-d"
        "--name" "rancher"
        "--restart=unless-stopped"
        "--privileged"
        "-p" "80:80"
        "-p" "443:443"
        "-v" "${RANCHER_DATA_DIR}:/var/lib/rancher"
        "-v" "${RANCHER_DATA_DIR}/auditlog:/var/log/auditlog"
        "-e" "AUDIT_LEVEL=1"
    )

    # Add SSL configuration
    case ${SSL_MODE} in
        "self-signed")
            # Rancher generates self-signed certs automatically
            ;;
        "letsencrypt")
            docker_args+=("-e" "CATTLE_LETSENCRYPT_DOMAIN=${RANCHER_HOSTNAME}")
            docker_args+=("-e" "CATTLE_LETSENCRYPT_EMAIL=admin@${RANCHER_HOSTNAME}")
            ;;
        "external")
            docker_args+=("--no-cacerts")
            ;;
    esac

    docker_args+=("rancher/rancher:${RANCHER_VERSION}")

    docker "${docker_args[@]}"

    log_info "Rancher container started"
}

# ---- Wait for Rancher ----
wait_for_rancher() {
    log_info "Waiting for Rancher to be ready..."

    local max_attempts=60
    local attempt=0

    while [ $attempt -lt $max_attempts ]; do
        if curl -sk "https://localhost/ping" 2>/dev/null | grep -q "pong"; then
            log_info "Rancher is ready!"
            return 0
        fi
        attempt=$((attempt + 1))
        echo -n "."
        sleep 5
    done

    log_error "Rancher failed to start within timeout"
    docker logs rancher --tail 50
    exit 1
}

# ---- Set Bootstrap Password ----
set_bootstrap_password() {
    log_info "Setting bootstrap password..."

    # Get bootstrap password from container logs
    local container_password=""
    local attempts=0
    while [ -z "$container_password" ] && [ $attempts -lt 30 ]; do
        container_password=$(docker logs rancher 2>&1 | grep "Bootstrap Password:" | awk '{print $NF}' || true)
        attempts=$((attempts + 1))
        sleep 2
    done

    if [ -n "$container_password" ]; then
        log_info "Bootstrap password found in logs"

        # Login with bootstrap password and set new password
        local login_token
        login_token=$(curl -sk "https://localhost/v3-public/localProviders/local?action=login" \
            -H 'Content-Type: application/json' \
            -d "{\"username\":\"admin\",\"password\":\"${container_password}\"}" \
            2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin).get('token',''))" 2>/dev/null || true)

        if [ -n "$login_token" ]; then
            # Set new password
            curl -sk "https://localhost/v3/users?action=changepassword" \
                -H 'Content-Type: application/json' \
                -H "Authorization: Bearer ${login_token}" \
                -d "{\"currentPassword\":\"${container_password}\",\"newPassword\":\"${RANCHER_PASSWORD}\"}" \
                2>/dev/null > /dev/null

            # Set server URL
            curl -sk "https://localhost/v3/settings/server-url" \
                -H 'Content-Type: application/json' \
                -H "Authorization: Bearer ${login_token}" \
                -X PUT \
                -d "{\"value\":\"https://${RANCHER_HOSTNAME}\"}" \
                2>/dev/null > /dev/null

            log_info "Admin password set successfully"
        else
            log_warn "Could not auto-configure. Use bootstrap password from logs."
        fi
    else
        log_warn "Bootstrap password not found in logs. Check: docker logs rancher 2>&1 | grep 'Bootstrap Password'"
    fi
}

# ---- Print Summary ----
print_summary() {
    echo ""
    echo "============================================================================"
    echo "  Rancher Server Installation Complete"
    echo "============================================================================"
    echo ""
    echo "  URL:       https://${RANCHER_HOSTNAME}"
    echo "  Username:  admin"
    echo "  Password:  ${RANCHER_PASSWORD}"
    echo ""
    echo "  Data Dir:  ${RANCHER_DATA_DIR}"
    echo "  Container: rancher"
    echo ""
    echo "  Next Steps:"
    echo "  1. Add DNS record: ${RANCHER_HOSTNAME} -> $(hostname -I | awk '{print $1}')"
    echo "  2. Login to Rancher UI"
    echo "  3. Create RKE2 downstream cluster"
    echo "  4. Register nodes using the provided command"
    echo ""
    echo "  Save these credentials securely!"
    echo "============================================================================"
    echo ""

    # Save credentials
    cat > "${RANCHER_DATA_DIR}/credentials.txt" << EOF
Rancher URL: https://${RANCHER_HOSTNAME}
Username: admin
Password: ${RANCHER_PASSWORD}
Installed: $(date -Iseconds)
Version: ${RANCHER_VERSION}
EOF
    chmod 600 "${RANCHER_DATA_DIR}/credentials.txt"
    log_info "Credentials saved to ${RANCHER_DATA_DIR}/credentials.txt"
}

# ---- Main ----
main() {
    echo ""
    log_info "========================================="
    log_info "  DTS AIStack - Rancher Server Installer"
    log_info "========================================="
    echo ""

    preflight_check
    setup_directories
    install_rancher
    wait_for_rancher
    set_bootstrap_password
    print_summary
}

main "$@"
