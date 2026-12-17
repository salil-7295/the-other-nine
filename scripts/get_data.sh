#!/usr/bin/env bash
# Fetch SkillCorner Open Data (A-League 2024/25) into data/opendata, at the revision we analysed.
# Needs git-lfs (https://git-lfs.com). About 1.8 GB of match data.
set -euo pipefail
cd "$(dirname "$0")/.."
REVISION=4340d274572876239c154c90bc507a9b3250a656
git lfs install --skip-repo >/dev/null
if [ ! -d data/opendata/.git ]; then
  git clone https://github.com/SkillCorner/opendata.git data/opendata
fi
git -C data/opendata checkout -q "$REVISION"
git -C data/opendata lfs pull
echo "data ready at data/opendata (revision ${REVISION:0:7})"
