# OSU Micro-Benchmarks ReFrame regression tests (ULHPC Iris & Aion)

ReFrame tests measuring MPI point-to-point latency (`osu_latency`, 8192 B) and
bandwidth (`osu_bw`, 1 MiB) between two processes placed at different
locations in the system, using OSU Micro-Benchmarks 7.5 obtained in three ways:

| Binary source | Test class | How the binary is obtained |
|---|---|---|
| `generic` | `OSUGenericCheck` | Compiled from source by `build_osu_generic` (Autotools, `toolchain/foss/2025a`) |
| `easybuild` | `OSUEasyBuildCheck` | Built by `build_osu_easybuild` with EasyBuild from [checks/easyconfigs/OSU-Micro-Benchmarks-7.5-gompi-2025a-reframe.eb](checks/easyconfigs/OSU-Micro-Benchmarks-7.5-gompi-2025a-reframe.eb), giving the module `perf/OSU-Micro-Benchmarks/7.5-gompi-2025a-reframe` (named differently from the prebuilt module, otherwise EasyBuild skips the build) |
| `module` | `OSUModuleCheck` | Prebuilt module `perf/OSU-Micro-Benchmarks/7.5-gompi-2025a` from `env/testing/2025a` |

Process placements (see [report/REPORT.md](report/REPORT.md) for the rationale):

| Placement | Aion cores | Iris cores |
|---|---|---|
| `same_numa` | 0,1 | 0,1 |
| `cross_numa` (same socket) | 0,16 | not applicable |
| `cross_socket` | 0,64 | 0,14 |
| `inter_node` | core 0 on two nodes | core 0 on two nodes |

All tests use the `foss-2025a` programming environment
(`env/testing/2025a` + `toolchain/foss/2025a`) and the `batch` partition
(Iris restricted to regular Skylake CPU nodes).

## Repository layout

```
config/ulhpc.py                 ReFrame site configuration for Iris and Aion
checks/osu.py                   All tests (download, builds, benchmarks)
checks/references.json          Reference values per system/source/benchmark/placement
checks/easyconfigs/             Easyconfig used by the EasyBuild build
scripts/topology.sh             Dumps the node topology with hwloc
scripts/run.sh                  Runs the whole test suite on one cluster
scripts/submit.sh               Submits one Slurm job that does everything on one cluster
scripts/analyze.py              Builds tables, plots and reference values from perflogs
report/REPORT.md                Performance analysis report
perflogs/                       Performance logs produced by the runs
```

## Reproducing the results

### 1. Install ReFrame (once, on the cluster access node)

```bash
git clone <this repository> osu-reframe
cd osu-reframe
python3 -m venv ~/venvs/reframe
source ~/venvs/reframe/bin/activate
pip install 'reframe-hpc~=4.7' matplotlib
```

The access nodes have no Lmod, which ReFrame needs, so run ReFrame from an
interactive job. ReFrame submits every build and benchmark from there as a
separate Slurm job:

```bash
salloc -p interactive --qos debug -t 2:00:00
source ~/venvs/reframe/bin/activate
```

### 2. Run everything with one command (recommended)

From the access node, inside the repository:

```bash
./scripts/submit.sh aion 5
./scripts/submit.sh iris 5
```

Each command submits one Slurm job that runs ReFrame and, in order: saves the
topology, runs the whole test suite the given number of times, stores the
medians as reference values for that cluster, runs the suite once more to
verify it passes against the new references, and regenerates the table and
plots. Progress is written to `submit-<cluster>-<jobid>.out`; follow it with
`squeue --me` and `tail -f submit-aion-*.out`. The steps below do the same
thing by hand.

### 3. Inspect the topology

```bash
./scripts/topology.sh aion
./scripts/topology.sh iris
```

Outputs are stored in `report/topology/<cluster>.txt`.

### 4. Run the tests

```bash
./scripts/run.sh aion 5
./scripts/run.sh iris 5
```

The second argument is the number of repetitions (default 1). Extra arguments
are passed to ReFrame, e.g. only the prebuilt module tests:

```bash
./scripts/run.sh aion 1 -n OSUModuleCheck
```

or only the latency tests:

```bash
./scripts/run.sh aion 1 -n 'benchmark=osu_latency'
```

Listing the tests without running them:

```bash
reframe -C config/ulhpc.py --system aion:batch -c checks/osu.py -l
```

### 5. Analyse and extract references

```bash
python3 scripts/analyze.py --update-references
```

This reads `perflogs/`, writes `report/results.md` (median, min, max and
coefficient of variation per configuration), the plots in `report/figures/`
and, with `--update-references`, stores the medians in
`checks/references.json`. Subsequent runs of `./scripts/run.sh` fail if
latency is more than 20 % above, or bandwidth more than 20 % below, the
reference.

## Adjustable settings

Module names can be overridden from the command line without editing the code:

```bash
./scripts/run.sh aion 1 -S OSUModuleCheck.osu_module=perf/OSU-Micro-Benchmarks/7.5-gompi-2025a \
                        -S build_osu_easybuild.easybuild_module=tools/EasyBuild
```
