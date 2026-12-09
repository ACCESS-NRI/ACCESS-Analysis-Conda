#!/bin/bash
set -e
validation_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
eval "$(/g/data/xp65/public/apps/med_conda/bin/micromamba shell hook --shell bash)"
micromamba activate /g/data/xp65/public/apps/med_conda/envs/analysis3-26.12
cd "${PBS_JOBFS}"
python "${validation_dir}/smoke.py"
