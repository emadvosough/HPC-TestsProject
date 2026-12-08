def environs():
    return [
        {
            'name': 'foss-2025a',
            'modules': ['env/testing/2025a', 'toolchain/foss/2025a'],
            'cc': 'mpicc',
            'cxx': 'mpicxx',
            'ftn': 'mpifort',
        }
    ]


site_configuration = {
    'systems': [
        {
            'name': 'aion',
            'descr': 'ULHPC Aion cluster',
            'hostnames': [r'aion'],
            'modules_system': 'lmod',
            'modules': ['env/testing/2025a'],
            'partitions': [
                {
                    'name': 'batch',
                    'descr': 'Aion regular CPU nodes',
                    'scheduler': 'slurm',
                    'launcher': 'srun',
                    'access': ['--partition=batch', '--qos=normal'],
                    'prepare_cmds': ['unset SLURM_TRES_PER_TASK SLURM_CPUS_PER_TASK'],
                    'environs': ['foss-2025a'],
                    'max_jobs': 8,
                }
            ],
        },
        {
            'name': 'iris',
            'descr': 'ULHPC Iris cluster',
            'hostnames': [r'iris'],
            'modules_system': 'lmod',
            'modules': ['env/testing/2025a'],
            'partitions': [
                {
                    'name': 'batch',
                    'descr': 'Iris regular CPU nodes',
                    'scheduler': 'slurm',
                    'launcher': 'srun',
                    'access': ['--partition=batch', '--qos=normal',
                               '--constraint=skylake'],
                    'env_vars': [['PMIX_MCA_gds', 'hash']],
                    'prepare_cmds': ['unset SLURM_TRES_PER_TASK SLURM_CPUS_PER_TASK'],
                    'environs': ['foss-2025a'],
                    'max_jobs': 8,
                }
            ],
        },
    ],
    'environments': environs(),
    'logging': [
        {
            'level': 'debug',
            'handlers': [
                {
                    'type': 'stream',
                    'name': 'stdout',
                    'level': 'info',
                    'format': '%(message)s',
                },
                {
                    'type': 'file',
                    'name': 'reframe.log',
                    'level': 'debug',
                    'format': '[%(asctime)s] %(levelname)s: %(check_info)s: %(message)s',
                    'append': False,
                },
            ],
            'handlers_perflog': [
                {
                    'type': 'filelog',
                    'prefix': '%(check_system)s/%(check_partition)s',
                    'level': 'info',
                    'format': (
                        '%(check_job_completion_time)s|%(check_system)s|'
                        '%(check_partition)s|%(check_binary_source)s|'
                        '%(check_benchmark)s|%(check_placement)s|'
                        '%(check_perfvalues)s'
                    ),
                    'format_perfvars': (
                        '%(check_perf_var)s|%(check_perf_value)s|'
                        '%(check_perf_unit)s|%(check_perf_ref)s|'
                    ),
                    'datefmt': '%Y-%m-%dT%H:%M:%S',
                    'append': True,
                }
            ],
        }
    ],
}
