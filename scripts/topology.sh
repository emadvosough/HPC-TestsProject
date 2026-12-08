#!/bin/bash
set -euo pipefail

cluster=${1:?usage: $0 aion|iris}
root=$(cd "$(dirname "$0")/.." && pwd)
opts=(--partition=batch --qos=normal -N1 --exclusive -t 00:05:00)
[ "$cluster" = iris ] && opts+=(--constraint=skylake)

mkdir -p "$root/report/topology"
srun "${opts[@]}" bash -lc '
module load env/testing/2025a system/hwloc
lstopo-no-graphics --whole-system --no-io
echo
for t in package numanode; do
    n=$(hwloc-calc --whole-system --number-of $t machine:0)
    for i in $(seq 0 $((n - 1))); do
        echo "$t $i: PU os indexes $(hwloc-calc --whole-system --physical-output --intersect pu $t:$i)"
    done
done
' > "$root/report/topology/$cluster.txt"
cat "$root/report/topology/$cluster.txt"
