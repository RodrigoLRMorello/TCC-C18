#!/bin/sh
# Prepares the EC2 machine with the layout of the batch machine. Runs on the machine, in two stages:
#
#     ssh tcc-aws 'sh -s system' < aws/setup-host.sh   packages, docker group, empty repository
#     (push the branch from the local machine)
#     ssh tcc-aws 'sh -s python' < aws/setup-host.sh   virtual environment of temporal-analysis
#
# The packages are the Ubuntu ones the batch machine uses (docker.io, docker-buildx, git 2.43,
# Python 3.12). The repository receives pushes into its working tree (updateInstead), so the
# results committed here are fetched back by the local machine, which keeps the GitHub credentials.
# The python stage writes the versions of the machine to ~/Repositories/pilot-repos/host.txt.
set -eu
stage=$1
base="$HOME/Repositories"
case $stage in
    system)
        sudo apt-get update -qq
        sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
            docker.io docker-buildx git python3.12-venv tmux rsync >/dev/null
        sudo usermod -aG docker "$USER"
        mkdir -p "$base/pilot-repos"
        if [ ! -d "$base/TCC-C18/.git" ]; then
            git init -q "$base/TCC-C18"
            git -C "$base/TCC-C18" config receive.denyCurrentBranch updateInstead
        fi
        echo "system ready"
        ;;
    python)
        git -C "$base/TCC-C18" checkout -q feat/coverage-batch
        [ -x "$base/temporal-analysis-venv/bin/python" ] || python3 -m venv "$base/temporal-analysis-venv"
        # The versions of the batch machine, so that both run the same packages.
        "$base/temporal-analysis-venv/bin/pip" install -q -e "$base/TCC-C18/tools/temporal-analysis" \
            attrs==26.1.0 jsonschema==4.26.0 jsonschema-specifications==2025.9.1 referencing==0.37.0 \
            rpds-py==2026.9.1 typing_extensions==4.16.0
        token=$(curl -fsS -X PUT -H "X-aws-ec2-metadata-token-ttl-seconds: 60" http://169.254.169.254/latest/api/token)
        metadata() { curl -fsS -H "X-aws-ec2-metadata-token: $token" "http://169.254.169.254/latest/meta-data/$1"; }
        {
            echo "instance_type: $(metadata instance-type)"
            echo "availability_zone: $(metadata placement/availability-zone)"
            echo "cpu: $(nproc) x $(awk -F': ' '/^model name/ {print $2; exit}' /proc/cpuinfo)"
            echo "memory_kb: $(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"
            echo "os: $(. /etc/os-release && echo "$PRETTY_NAME"), kernel $(uname -r)"
            echo "docker: $(sg docker -c 'docker version --format "{{.Server.Version}}"')"
            echo "buildx: $(sg docker -c 'docker buildx version')"
            echo "git: $(git --version)"
            echo "python: $("$base/temporal-analysis-venv/bin/python" --version)"
            echo "disk_free: $(df -h --output=avail "$HOME" | tail -1 | tr -d ' ')"
        } > "$base/pilot-repos/host.txt"
        cat "$base/pilot-repos/host.txt"
        ;;
    *)
        echo "usage: setup-host.sh system|python"
        exit 2
        ;;
esac
