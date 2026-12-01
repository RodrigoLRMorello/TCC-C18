#!/usr/bin/env bash
set -euo pipefail
exec bash "$(dirname "$0")/../mutation_analysis/infrastructure/batch/bootstrap-batch.sh" "$@"
