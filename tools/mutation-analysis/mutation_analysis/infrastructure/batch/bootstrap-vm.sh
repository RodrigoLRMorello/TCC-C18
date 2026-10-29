#!/usr/bin/env bash
# Install host tools on a fresh EC2 Ubuntu 24.04 x86-64 VM; never launch experiments.
set -euo pipefail

if [[ $(id -u) -eq 0 || $# -ne 0 ]]; then
    echo "Run without arguments as the VM user with sudo access." >&2
    exit 1
fi
source /etc/os-release
if [[ $ID != ubuntu || $VERSION_ID != 24.04 || $(uname -m) != x86_64 ]]; then
    echo "This bootstrap requires Ubuntu 24.04 x86-64." >&2
    exit 1
fi
if command -v docker >/dev/null 2>&1; then
    echo "Docker is already installed; inspect it manually rather than upgrading an experiment host." >&2
    exit 1
fi

sudo apt-get update
sudo apt-get install -y ca-certificates curl git python3 python3-venv tmux
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$(id -un)"
echo "Host tools installed. Reconnect over SSH before using Docker as this user."
echo "Create a Python virtual environment separately. No collection was started."
