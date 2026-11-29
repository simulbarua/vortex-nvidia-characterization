#!/bin/bash
# Download the Vortex v3.0.2 prebuilt toolchain parts into env/downloads and verify them
# against env/vortex-toolchain-v3.0.2.sha256. Files already present and correct are kept.
# The pin is the vortex-toolchain-prebuilt commit behind tag v3.0.2 (TOOLCHAIN_REV in
# simulators/vortex/VERSION at ccf811e1). Only the 64-bit parts are listed (the image builds
# XLEN=64). Ubuntu builds exist only for focal; they run on 22.04.
set -euo pipefail
cd "$(dirname "$0")"
PIN=6cff3efdc1b721e4fec9165801ecd405be34dd11
BASE=https://github.com/vortexgpgpu/vortex-toolchain-prebuilt/raw/$PIN
LOCK=$PWD/vortex-toolchain-v3.0.2.sha256
DEST=$PWD/downloads/vortex-toolchain-v3.0.2
mkdir -p "$DEST"; cd "$DEST"

while read -r sum path; do
  if [ -f "$path" ] && [ "$(sha256sum "$path" | cut -d' ' -f1)" = "$sum" ]; then continue; fi
  echo "fetch $path"
  mkdir -p "$(dirname "$path")"
  curl -fL --retry 3 -o "$path" "$BASE/$path"
done < "$LOCK"
sha256sum -c --quiet "$LOCK" && echo "toolchain parts OK ($DEST)"
