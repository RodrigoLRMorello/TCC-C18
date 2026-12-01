#!/usr/bin/env bash
# Prepare a batch host once; keep experiment execution under the ubuntu user.
set -euo pipefail
if [[ $(id -un) != ubuntu || $(uname -m) != x86_64 ]]; then
  echo 'Batch hosts require ubuntu on x86-64.' >&2
  exit 1
fi
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]]
if ! command -v docker >/dev/null; then
  bash "$(dirname "$0")/bootstrap-vm.sh"
fi
for executable in git python3 tmux flock; do command -v "$executable" >/dev/null; done
if ! command -v aws >/dev/null; then
  sudo apt-get install -y unzip
  temporary=$(mktemp -d)
  trap 'rm -rf "$temporary"' EXIT
  curl --fail --silent --show-error --location \
    https://awscli.amazonaws.com/awscli-exe-linux-x86_64-2.37.12.zip -o "$temporary/aws.zip"
  unzip -q "$temporary/aws.zip" -d "$temporary"
  sudo "$temporary/aws/install"
fi
aws --version
[[ $(aws --version) == aws-cli/2.* ]]
aws s3api put-object --generate-cli-skeleton input |
  python3 -c 'import json,sys; sys.exit(0 if "IfNoneMatch" in json.load(sys.stdin) else 1)'
sudo install -d -o ubuntu -g ubuntu /opt/tcc-mutation /opt/tcc-packages /opt/tcc-batches
printf '%s\n' 'ubuntu ALL=(root) NOPASSWD: /usr/sbin/shutdown -h now' |
  sudo tee /etc/sudoers.d/tcc-mutation-shutdown >/dev/null
sudo chmod 0440 /etc/sudoers.d/tcc-mutation-shutdown
sudo visudo -cf /etc/sudoers.d/tcc-mutation-shutdown
