#!/bin/bash
# Build vnc-env:profile-test-cta64 (Dockerfile.cta64) and pin it with an idle container
# (the daily image prune removes unused images older than 24 h).
cd ~/projects/vnc-profile-test
DOCKER_BUILDKIT=1 docker build -f Dockerfile.cta64 -t vnc-env:profile-test-cta64 . > logs/build-cta64.log 2>&1 \
  || { echo BUILD-CTA64-FAILED >> logs/build-cta64.log; exit 1; }
docker rm -f keep-vnc-env-profile-test-cta64 >/dev/null 2>&1
docker create --name keep-vnc-env-profile-test-cta64 --label vnc.keep=1 vnc-env:profile-test-cta64 true >/dev/null
echo "BUILD-CTA64-DONE $(docker image inspect vnc-env:profile-test-cta64 --format '{{.Id}}')" >> logs/build-cta64.log
