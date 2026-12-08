import argparse
import glob
import json
import os
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = ['generic', 'easybuild', 'module']
PLACEMENTS = ['same_numa', 'cross_numa', 'cross_socket', 'inter_node']
BENCHMARKS = {'osu_latency': 'Latency (us), 8192 B',
              'osu_bw': 'Bandwidth (MB/s), 1 MiB'}


def load(perflogdir):
    data = defaultdict(list)
    for path in glob.glob(os.path.join(perflogdir, '**', '*.log'),
                          recursive=True):
        with open(path) as fp:
            for line in fp:
                fields = line.strip().split('|')
                if len(fields) < 9:
                    continue
                _, system, part, source, bench, place, _, value, _ = fields[:9]
                try:
                    value = float(value)
                except ValueError:
                    continue
                data[(f'{system}:{part}', source, bench, place)].append(value)
    return data


def summarize(data):
    rows = []
    for key in sorted(data):
        vals = data[key]
        med = statistics.median(vals)
        cv = 100 * statistics.pstdev(vals) / statistics.mean(vals)
        rows.append((*key, len(vals), med, min(vals), max(vals), cv))
    return rows


def write_table(rows, path):
    with open(path, 'w') as fp:
        fp.write('| System | Source | Benchmark | Placement | Runs | Median | '
                 'Min | Max | CV (%) |\n')
        fp.write('|---|---|---|---|---|---|---|---|---|\n')
        for part, src, bench, place, n, med, lo, hi, cv in rows:
            fp.write(f'| {part} | {src} | {bench} | {place} | {n} | '
                     f'{med:.2f} | {lo:.2f} | {hi:.2f} | {cv:.2f} |\n')


def plot(rows, outdir):
    stats = {(r[0], r[1], r[2], r[3]): r for r in rows}
    for part in sorted({r[0] for r in rows}):
        for bench, label in BENCHMARKS.items():
            places = [p for p in PLACEMENTS
                      if any((part, s, bench, p) in stats for s in SOURCES)]
            if not places:
                continue
            fig, ax = plt.subplots(figsize=(8, 4.5))
            width = 0.8 / len(SOURCES)
            for i, src in enumerate(SOURCES):
                xs, meds, errs = [], [], [[], []]
                for j, place in enumerate(places):
                    r = stats.get((part, src, bench, place))
                    if r is None:
                        continue
                    xs.append(j + (i - 1) * width)
                    meds.append(r[5])
                    errs[0].append(r[5] - r[6])
                    errs[1].append(r[7] - r[5])
                ax.bar(xs, meds, width, yerr=errs, capsize=3, label=src)
            ax.set_xticks(range(len(places)))
            ax.set_xticklabels(places)
            ax.set_ylabel(label)
            ax.set_title(f'{bench} on {part} (median, min-max)')
            ax.legend()
            fig.tight_layout()
            name = f'{part.replace(":", "_")}_{bench}.png'
            fig.savefig(os.path.join(outdir, name), dpi=120)
            plt.close(fig)


def update_references(rows, path, system):
    with open(path) as fp:
        refs = json.load(fp)
    for part, src, bench, place, _, med, *_ in rows:
        if system and part.split(':')[0] != system:
            continue
        (refs.setdefault(part, {}).setdefault(src, {})
         .setdefault(bench, {}))[place] = round(med, 2)
    with open(path, 'w') as fp:
        json.dump(refs, fp, indent=2)
        fp.write('\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--perflogdir', default=os.path.join(ROOT, 'perflogs'))
    parser.add_argument('--update-references', action='store_true')
    parser.add_argument('--system')
    args = parser.parse_args()

    rows = summarize(load(args.perflogdir))
    outdir = os.path.join(ROOT, 'report', 'figures')
    os.makedirs(outdir, exist_ok=True)
    write_table(rows, os.path.join(ROOT, 'report', 'results.md'))
    plot(rows, outdir)
    if args.update_references:
        update_references(rows,
                          os.path.join(ROOT, 'checks', 'references.json'),
                          args.system)
    with open(os.path.join(ROOT, 'report', 'results.md')) as fp:
        print(fp.read())


if __name__ == '__main__':
    main()
