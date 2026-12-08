# Performance analysis report: MPI latency and bandwidth on Iris and Aion

## 1. Goal

The tests detect performance changes in MPI point-to-point communication on
the ULHPC clusters (e.g. after driver, firmware, UCX/OpenMPI or compiler
updates). Each test runs one OSU Micro-Benchmark with exactly two MPI
processes and one message size:

| Benchmark | Message size | Metric | Regression threshold |
|---|---|---|---|
| `osu_latency` | 8192 B | one-way latency (us) | fail if > reference + 20 % |
| `osu_bw` | 1 MiB | uni-directional bandwidth (MB/s) | fail if < reference - 20 % |

8 KiB is large enough to leave the purely latency-bound regime of tiny
messages but still uses the eager/short-message path, so it is sensitive to the
software stack. 1 MiB is in the rendezvous regime where the bandwidth is
saturated, so it measures the achievable link (or memory copy) bandwidth.

## 2. System topology

Topology dumps are produced by `scripts/topology.sh` (`system/hwloc`,
`lstopo-no-graphics --no-io` and `hwloc-calc`) and stored in
`report/topology/aion.txt` and `report/topology/iris.txt`.

**Aion** (regular node): 2 sockets x AMD EPYC 7H12 (64 cores each, 128 cores
total), 4 NUMA domains per socket (NPS4), 16 cores per NUMA domain. PU indexes
are contiguous: NUMA *n* holds cores 16n..16n+15, socket 0 holds cores 0-63 and
socket 1 cores 64-127. Nodes are connected with InfiniBand HDR100.

**Iris** (regular Skylake node): 2 sockets x Intel Xeon Gold 6132 (14 cores
each, 28 cores total), one NUMA domain per socket. Core numbers alternate between the sockets:
socket 0 holds the even cores 0, 2, ..., 26 and socket 1 the odd cores 1, 3,
..., 27. Nodes are connected with InfiniBand EDR.

## 3. Test selection

The four scenarios of the project description map to four placements, enforced
with `srun --cpu-bind=map_cpu:<list>` on exclusively allocated nodes
(`--cpu-bind=verbose` prints the effective binding in the job error file):

| Placement | Aion | Iris | Communication path |
|---|---|---|---|
| `same_numa` | 0,1 | 0,2 | shared memory, same memory controller, shared L3 |
| `cross_numa` | 0,16 | n/a | shared memory, different memory controller, same socket (Infinity Fabric within the package) |
| `cross_socket` | 0,64 | 0,1 | shared memory across the socket interconnect (xGMI on Aion, UPI on Iris) |
| `inter_node` | core 0 of 2 nodes | core 0 of 2 nodes | InfiniBand network |

On Iris, MPI start-up with the 2025a OpenMPI/PMIx crashed with a segmentation
fault inside PMIx (`pmix_gds_shmem2_fetch`). The Iris partition therefore sets
`PMIX_MCA_gds=hash`, which only changes how PMIx exchanges start-up data and
has no effect on the measured communication.

`cross_numa` is not generated for Iris because each Iris socket is a single NUMA
domain; the scenario does not exist there.

Every placement is run for every binary source (`generic`, `easybuild`,
`module`), giving 24 benchmark tests on Aion and 18 on Iris. Comparing the
sources shows whether the way the binary was obtained has any effect; since all
three link the same OpenMPI from `foss/2025a`/`gompi/2025a` the expected
answer is no, and a divergence would point to a build problem.

## 4. Results

All tests were run on 8 December 2026 with `scripts/submit.sh`: 5 measurement
runs followed by 1 verification run per cluster, i.e. 6 values per test.
`scripts/analyze.py` generates the full table and the figures from `perflogs/`:

* full table (median, min, max, coefficient of variation): [results.md](results.md)
* Aion latency: ![](figures/aion_batch_osu_latency.png)
* Aion bandwidth: ![](figures/aion_batch_osu_bw.png)
* Iris latency: ![](figures/iris_batch_osu_latency.png)
* Iris bandwidth: ![](figures/iris_batch_osu_bw.png)

Bars are medians over the runs, error bars show min and max.

Medians (the three binary sources differ by about 1 % at most, so one value
is shown per placement):

| Placement | Aion latency (us) | Aion bandwidth (MB/s) | Iris latency (us) | Iris bandwidth (MB/s) |
|---|---|---|---|---|
| `same_numa` | 0.58 | 14 700 | 1.94 | 19 900 |
| `cross_numa` | 2.32 | 12 070 | n/a | n/a |
| `cross_socket` | 3.78 | 9 500 | 3.78 | 19 900 |
| `inter_node` | 4.33 | 12 326 | 4.63 | 12 118 |

Observations:

* **Binary source has no influence.** Generic, EasyBuild and module binaries
  give the same medians within about 1 %, as expected since all three use the
  same OpenMPI 5.0.7 from `gompi/2025a`.
* **Latency grows with the distance between the processes.** On Aion, cores 0
  and 1 share one 16 MB L3 cache (4-core CCX), so the 8 KiB message hardly
  leaves the cache (0.58 us). Crossing to another NUMA domain of the same socket
  costs 2.32 us, which matches the "~2.3 us intra-node" value of the project
  description, and crossing to the other socket over xGMI costs 3.78 us. On
  Iris, two cores of the same socket communicate in 1.94 us and cores on
  different sockets (UPI) in 3.78 us.
* **Intra-node bandwidth.** On Aion it decreases with distance
  (14.7, 12.1 and 9.5 GB/s). On Iris it is about 20 GB/s both within a socket
  and across sockets: the copy performed by a single core is the limit, not
  the UPI link.
* **Inter-node bandwidth is at the link limit.** 12.3 GB/s on Aion (HDR100)
  and 12.1 GB/s on Iris (EDR) are 97-99 % of the 12.5 GB/s of a 100 Gb/s link,
  with a coefficient of variation of at most 0.24 %.
* **Inter-node latency depends on the node pair.** On Aion the values fall into
  two groups, about 3.88 us and about 4.33 us, depending on which two nodes
  Slurm allocates (number of switches between them); the "~3.9 us inter-node"
  of the project description corresponds to the first group. On Iris the values
  range from 4.4 to 4.8 us.

## 5. Reference values

The reference of each (system, binary source, benchmark, placement) is the
median over the repetitions, stored in `checks/references.json` by
`scripts/analyze.py --update-references`. The median is used instead of the
mean so a single disturbed run does not shift the reference.

The current references are the medians of the 5 measurement runs of
8 December 2026, written automatically by `scripts/submit.sh` after those runs.
The verification run that followed passed every test on both clusters
(27/27 on Aion, 21/21 on Iris).

Before these measurements the file held estimates. For Iris the estimates of
the `cross_socket` latency (2.8 us) and of the `inter_node` latency (3.5 us)
were too optimistic: the measured values (3.78 us and about 4.6 us) are more
than 20 % higher, and the corresponding 6 tests failed in each measurement
run. This shows that the tests do detect a deviation larger than the 20 %
tolerance.

## 6. Stability of the references

The values are expected to stay stable because:

* Each test uses two pinned processes on exclusively allocated nodes, so there
  is no interference from other jobs on the same node and no migration of the
  processes between cores.
* The quantity measured is set by hardware (memory subsystem, socket
  interconnect, InfiniBand link) and by the MPI/UCX stack, all of which are
  fixed for a given software environment (`env/testing/2025a`).
* OSU averages thousands of iterations after warm-up iterations, which removes
  most short-term noise. The measured run-to-run coefficient of variation
  (`results.md`) is below 3.5 % for 39 of the 42 tests and at most 7.3 %
  overall. In the direction that triggers an alarm (latency higher, bandwidth
  lower) no single run deviates more than 7.8 % from its median, so the 20 %
  tolerance does not produce false alarms.
* Binaries are built with generic optimisation flags, and the benchmark loops
  are dominated by communication, not computation, so compiler changes have
  little influence.

Known cases where the references must be re-measured:

* updates of OpenMPI, UCX, libfabric, PMIx or the toolchain (new
  `env/testing/*` release);
* InfiniBand driver (OFED/MLNX), HCA firmware or switch firmware updates, or
  fabric topology changes (inter-node tests);
* BIOS changes affecting NUMA configuration (e.g. NPS mode on Aion), memory
  frequency, or CPU frequency/power settings (intra-node tests);
* kernel changes affecting CMA/XPMEM/KNEM shared-memory transports.

The inter-node latency also depends on which pair of nodes is allocated (about
3.88 us or 4.33 us on Aion) and on the network load caused by other jobs; this
is the main source of variability (coefficient of variation up to 5.5 %). The
largest variation of all (7.3 %, Aion `cross_numa` bandwidth of the generic
binary) comes from a single run that was faster than the others.
