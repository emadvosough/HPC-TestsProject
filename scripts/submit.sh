#!/bin/bash -l
#SBATCH --job-name=osu-reframe
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --time=24:00:00
set -uo pipefail

cluster=${1:?usage: $0 aion|iris [repetitions]}
reps=${2:-5}

if [ -z "${OSU_ROOT:-}" ]; then
    root=$(cd "$(dirname "$0")/.." && pwd)
    opts=(--partition=batch --qos=normal
          --output="$root/submit-$cluster-%j.out"
          --export=ALL,OSU_ROOT="$root")
    [ "$cluster" = iris ] && opts+=(--constraint=skylake)
    sbatch "${opts[@]}" "$root/scripts/submit.sh" "$cluster" "$reps"
    exit
fi

root=$OSU_ROOT
lock="$root/runs/references.lock"
module load env/testing/2025a
module list
source "${REFRAME_VENV:-$HOME/venvs/reframe}/bin/activate"
cd "$root"
mkdir -p "$root/runs"

echo "=== $(date) topology"
"$root/scripts/topology.sh" "$cluster"

echo "=== $(date) $reps measurement run(s)"
"$root/scripts/run.sh" "$cluster" "$reps"

echo "=== $(date) reference values"
flock "$lock" python3 "$root/scripts/analyze.py" --update-references --system "$cluster"

echo "=== $(date) verification run"
"$root/scripts/run.sh" "$cluster" 1

echo "=== $(date) final analysis"
flock "$lock" python3 "$root/scripts/analyze.py"

echo "=== $(date) done"
