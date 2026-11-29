#!/bin/bash
# Open a shell in the environment, or run one command in it, with the repo at /work.
#
#   env/shell.sh                         # interactive shell
#   env/shell.sh smoke-test              # run a command
#   env/shell.sh gs-run /opt/vortex/tests/opencl/vecadd SM80_A100 -n4096
set -euo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd)
IMAGE=${IMAGE:-vnc-env:latest}
TTY=(); [ -t 0 ] && [ -t 1 ] && TTY=(-it)
exec docker run --rm --platform linux/amd64 "${TTY[@]}" -v "$REPO":/work -w /work "$IMAGE" "${@:-bash}"
