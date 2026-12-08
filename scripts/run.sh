#!/bin/bash
set -uo pipefail

cluster=${1:?usage: $0 aion|iris [repetitions] [reframe options]}
reps=${2:-1}
root=$(cd "$(dirname "$0")/.." && pwd)
rc=0

for i in $(seq 1 "$reps"); do
    reframe -C "$root/config/ulhpc.py" \
        --system "$cluster:batch" \
        -c "$root/checks/osu.py" \
        --prefix "$root/runs/$cluster" \
        --perflogdir "$root/perflogs" \
        -r "${@:3}" || rc=$?
done

exit $rc
