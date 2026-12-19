# class02

The CI machine. RHEL 9, system GCC 11.5, Environment Modules, NVIDIA L4 GPUs
(`cuda_arch` 89). The GitHub Actions runner runs as the installing user, and a
crontab entry restarts it every 15 minutes when it is not running.

## Installation

- Root: `/home/shared/toolchains/2026.11`. Work directory:
  `/home/shared/toolchains/work`.
- `/opt/local/modulefiles`, which the runner's `MODULEPATH` ends with, is a
  link to the root's `modulefiles`. It has been the production module tree
  since 2026-12-03.
- `/opt/local/opensn/coveralls/.coveralls.yml` holds the Coveralls repository
  token that `coverage.yaml` reads. It is not part of the installation.

## Installed

- GCC stacks 16.2.0, 15.3.0, and 14.4.0. The GCC 16.2.0 stack is the
  applications stack.
- Clang stacks 23.1.6, 22.1.8, and 21.1.8, with the GCC 16.2.0 toolchain.
- oneAPI 2026.2.0 stack, with the GCC 16.2.0 toolchain.
- GCC 16.2.0 CUDA 13.4.2 stack.
- mpicpp-lite 3.1.4 and SLEPc 3.26.1 in every stack.
- The SYCL CUDA adapter 7.2.0 for oneAPI 2026.2.0, in
  `compilers/oneapi/2026.2.0/ur-adapter-cuda/view`. The oneAPI modulefile
  adds it to the library path.
- CUDA 13.4.2, ROCm 10.1.0, and HIP on NVIDIA 10.1.0.
- OpenMC 0.16.0 with ENDF/B-VIII.0 data, built with the system GCC 11.5.
- Tools: Doxygen 1.18.0, Pandoc 3.13, Coveralls 0.6.22, gdb 18.1, tmux 3.6a,
  and gh 2.96.0.

The installer last ran on 2026-12-19, from `config.json`, to install
mpicpp-lite 3.1.4 and the SYCL CUDA adapter. A preview of the run first showed
that it changes nothing else, apart from hwloc 2.13.0, which the adapter needs.
Before the run, the adapter libraries that had been copied by hand into the
oneAPI compiler's `lib` directory were removed, because they would shadow the
installed adapter. They are kept in `~/stack-backups/ur-adapter-manual-20261219`
with the old oneAPI modulefile.

## Pending

None.

## Runner

One runner, in `~/actions-runner`. cron runs `check_runner_process.sh` every
15 minutes and starts the runner if it is not running. The script uses a login
shell: job steps get the module command and `MODULEPATH` only from the
runner's environment, and a runner started from cron's bare environment failed
every job at `module load` (exit code 127). Runner messages are appended to
`~/actions-runner/output.log`.

## CI schedule

The Open-Sn workflows have no GitHub schedule, because GitHub started scheduled
runs hours late. cron on class02 starts the nightly and weekly runs instead:
`ci-schedule.crontab` calls `dispatch-workflow.sh`, which runs
`gh workflow run` on main. The file lists the times (US Central) and how to
install it. The runs log to `~/ci-schedule/dispatch.log`.

gh is logged in with a fine-grained token (resource owner Open-Sn; opensn,
OpenSnApp, and OpenSnExamples; Actions read and write), stored in
`~/.config/gh/hosts.yml`. A dispatch to a missing branch returned HTTP 422
(not 403) in all three repositories on 2026-12-13, so the token can start
workflows. When the token expires, dispatches fail and the errors appear in
`dispatch.log`.

The whole `ci-schedule.crontab` was installed on 2026-12-13, after the
workflow changes that remove the GitHub schedules were merged in all three
repositories.

## Validation

- 2026-12-03: all CI workflow jobs passed on these stacks before the switch to
  production.
- 2026-12-13, after the installer run: with each of the 7 CPU stacks, and with
  CUDA 13.4.2 through `cuda/13.4.2 opensn/gcc/16.2.0` and
  `opensn/gcc-cuda/16.2.0`, a fresh OpenSn checkout of main 2d8c9e963 with PR
  #1301 on top builds, CMake finds mpicpp-lite 3.1.3, `opensn-unit` passes at
  2 ranks (652 tests), a pure-absorber input at 3 ranks matches its gold
  inflow, and `pyopensn` imports. The SLEPc eigenvalue check passes with every
  stack (error at most 4e-15). The gdb, tmux, and gh modules load and run.
- 2026-12-19, after the installer run: with only `opensn/oneapi/2026.2.0`
  loaded, `sycl-ls` lists the L4 on the CUDA backend and a SYCL SAXPY built
  for sm_89 matches on all elements. With each of the 7 CPU stacks, and with
  CUDA 13.4.2 through `cuda/13.4.2 opensn/gcc/16.2.0` and
  `opensn/gcc-cuda/16.2.0`, a fresh OpenSn checkout of main 7fda8c9a0 with PR
  #1342 on top builds without warnings, CMake finds mpicpp-lite 3.1.4,
  `opensn-unit` passes at 2 ranks (709 tests), the pure-absorber input at 3
  ranks matches its gold inflow, and `pyopensn` imports. The SLEPc eigenvalue
  check passes with every stack (error at most 4e-15). The gdb, tmux, and gh
  modules load and run.
