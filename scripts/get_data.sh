#!/usr/bin/env bash
# Fetch the SkillCorner Open Data (A-League 2024/25) into data/opendata. Needs git-lfs.
set -euo pipefail
cd "$(dirname "$0")/.."
git lfs install --skip-repo >/dev/null
git clone --depth 1 https://github.com/SkillCorner/opendata.git data/opendata
