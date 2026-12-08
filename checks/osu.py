import json
import os

import reframe as rfm
import reframe.utility.sanity as sn
from reframe.core.builtins import (fixture, parameter, run_after, run_before,
                                   sanity_function, variable)

OSU_VERSION = '7.5'
OSU_DIR = f'osu-micro-benchmarks-{OSU_VERSION}'
OSU_TARBALL = f'{OSU_DIR}.tar.gz'
OSU_URL = f'https://mvapich.cse.ohio-state.edu/download/mvapich/{OSU_TARBALL}'
OSU_SHA256 = '1cf84ac5419456202757a757c5f9a4f5c6ecd05c65783c7976421cfd6020b3b3'

BENCHMARKS = {
    'osu_latency': {'size': 8192, 'metric': 'latency', 'unit': 'us'},
    'osu_bw': {'size': 1048576, 'metric': 'bandwidth', 'unit': 'MB/s'},
}

CPU_MAPS = {
    'aion': {
        'same_numa': '0,1',
        'cross_numa': '0,16',
        'cross_socket': '0,64',
        'inter_node': '0',
    },
    'iris': {
        'same_numa': '0,1',
        'cross_socket': '0,14',
        'inter_node': '0',
    },
}

with open(os.path.join(os.path.dirname(__file__), 'references.json')) as fp:
    REFERENCES = json.load(fp)

TOLERANCE = 0.2


class fetch_osu(rfm.RunOnlyRegressionTest):
    descr = 'Download the OSU Micro-Benchmarks source tarball'
    local = True
    executable = 'curl'
    executable_opts = ['-fsSL', '-o', OSU_TARBALL, OSU_URL]
    postrun_cmds = [f'sha256sum {OSU_TARBALL}']

    @sanity_function
    def validate_download(self):
        return sn.assert_found(OSU_SHA256, self.stdout)


class build_osu_generic(rfm.CompileOnlyRegressionTest):
    descr = 'Compile the OSU Micro-Benchmarks from source'
    build_system = 'Autotools'
    build_locally = False
    build_time_limit = '30m'
    osu_source = fixture(fetch_osu, scope='session')

    @run_before('compile')
    def prepare_build(self):
        tarball = os.path.join(self.osu_source.stagedir, OSU_TARBALL)
        self.prebuild_cmds = [f'tar xzf {tarball}', f'cd {OSU_DIR}']
        self.build_system.max_concurrency = 4

    @sanity_function
    def validate_build(self):
        bindir = os.path.join(self.stagedir, OSU_DIR, 'c', 'mpi', 'pt2pt',
                              'standard')
        return sn.all([
            sn.path_exists(os.path.join(bindir, 'osu_latency')),
            sn.path_exists(os.path.join(bindir, 'osu_bw')),
        ])


class build_osu_easybuild(rfm.CompileOnlyRegressionTest):
    descr = 'Build the OSU Micro-Benchmarks with EasyBuild'
    build_system = 'EasyBuild'
    build_locally = False
    build_time_limit = '30m'
    sourcesdir = 'easyconfigs'
    easybuild_module = variable(str, value='tools/EasyBuild')
    easyconfig = variable(str,
                          value='OSU-Micro-Benchmarks-7.5-gompi-2025a-reframe.eb')
    osu_source = fixture(fetch_osu, scope='session')

    @run_after('init')
    def load_easybuild(self):
        self.modules = [self.easybuild_module]

    @run_before('compile')
    def prepare_build(self):
        tarball = os.path.join(self.osu_source.stagedir, OSU_TARBALL)
        srcdir = os.path.join(self.stagedir, 'sources')
        self.prebuild_cmds = [
            f'mkdir -p {srcdir}/o/OSU-Micro-Benchmarks',
            f'cp {tarball} {srcdir}/o/OSU-Micro-Benchmarks/',
        ]
        self.build_system.easyconfigs = [self.easyconfig]
        self.build_system.options = [
            f'--sourcepath={srcdir}',
            '--module-naming-scheme=CategorizedModuleNamingScheme',
            '--optarch=GENERIC',
        ]

    @sanity_function
    def validate_build(self):
        return sn.assert_found(r'Build succeeded for 1 out of 1', self.stdout)


class OSUBase(rfm.RunOnlyRegressionTest):
    benchmark = parameter(list(BENCHMARKS))
    placement = parameter(['same_numa', 'cross_numa', 'cross_socket',
                           'inter_node'])
    binary_source = variable(str)
    valid_systems = ['aion:batch', 'iris:batch']
    valid_prog_environs = ['foss-2025a']
    num_tasks = 2
    exclusive_access = True
    time_limit = '10m'
    tags = {'osu'}

    @run_after('init')
    def restrict_systems(self):
        self.valid_systems = [f'{name}:batch' for name, maps in CPU_MAPS.items()
                              if self.placement in maps]

    @run_after('setup')
    def set_placement(self):
        cpu_maps = CPU_MAPS[self.current_system.name]
        self.num_tasks_per_node = 1 if self.placement == 'inter_node' else 2
        self.cpu_map = cpu_maps[self.placement]

    @run_after('setup')
    def set_executable_opts(self):
        size = BENCHMARKS[self.benchmark]['size']
        self.executable_opts = ['-m', f'{size}:{size}']

    @run_before('run')
    def set_binding(self):
        self.job.launcher.options = ['--whole',
                                     f'--cpu-bind=verbose,map_cpu:{self.cpu_map}']

    @run_after('setup')
    def set_reference(self):
        part = self.current_partition.fullname
        info = BENCHMARKS[self.benchmark]
        value = (REFERENCES.get(part, {}).get(self.binary_source, {})
                 .get(self.benchmark, {}).get(self.placement))
        if value is None:
            return

        if info['metric'] == 'latency':
            bounds = (None, TOLERANCE)
        else:
            bounds = (-TOLERANCE, None)

        self.reference = {
            part: {info['metric']: (value, *bounds, info['unit'])}
        }

    @run_after('setup')
    def set_perf_variables(self):
        info = BENCHMARKS[self.benchmark]
        value = sn.extractsingle(rf'^{info["size"]}\s+(\S+)', self.stdout, 1,
                                 float)
        self.perf_variables = {
            info['metric']: sn.make_performance_function(value, info['unit'])
        }

    @sanity_function
    def validate_run(self):
        size = BENCHMARKS[self.benchmark]['size']
        return sn.all([
            sn.assert_found(rf'^# OSU MPI.*v{OSU_VERSION}', self.stdout),
            sn.assert_found(rf'^{size}\s+\d+\.\d+', self.stdout),
        ])


@rfm.simple_test
class OSUGenericCheck(OSUBase):
    descr = 'OSU point-to-point benchmark compiled from source'
    binary_source = 'generic'
    osu_binaries = fixture(build_osu_generic, scope='environment')

    @run_after('setup')
    def set_executable(self):
        self.executable = os.path.join(self.osu_binaries.stagedir, OSU_DIR,
                                       'c', 'mpi', 'pt2pt', 'standard',
                                       self.benchmark)


@rfm.simple_test
class OSUEasyBuildCheck(OSUBase):
    descr = 'OSU point-to-point benchmark built with EasyBuild'
    binary_source = 'easybuild'
    osu_module = variable(str,
                          value='perf/OSU-Micro-Benchmarks/7.5-gompi-2025a-reframe')
    osu_binaries = fixture(build_osu_easybuild, scope='environment')

    @run_after('setup')
    def set_executable(self):
        modpath = os.path.join(self.osu_binaries.stagedir, 'easybuild',
                               'modules', 'all')
        self.prerun_cmds = [f'module use {modpath}',
                            f'module load {self.osu_module}']
        self.executable = self.benchmark


@rfm.simple_test
class OSUModuleCheck(OSUBase):
    descr = 'OSU point-to-point benchmark from the prebuilt module'
    binary_source = 'module'
    osu_module = variable(str,
                          value='perf/OSU-Micro-Benchmarks/7.5-gompi-2025a')

    @run_after('init')
    def set_executable(self):
        self.modules = [self.osu_module]
        self.executable = self.benchmark
