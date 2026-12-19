# class03

RHEL 9, system GCC 11.5, Environment Modules, one NVIDIA RTX PRO 6000
Blackwell GPU (`cuda_arch` 120).

## Installation

- Root: `/opt/local/toolchains/2026.11`. Work directory:
  `/opt/local/toolchains/work`.
- `/opt/local/modulefiles` is a link to the root's `modulefiles`. It has been
  the production module tree since 2026-12-01.
- `/opt/local` is a link to `/data/local`. Tools that compare physical and
  logical paths, such as gcovr, need `-r "$PWD"` rather than `-r .`.
- The `visit/3.5.0` modulefile was copied into the module tree by hand. VisIt
  is installed in `/opt/local/visit` and is not managed by the installer.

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

The installer last ran on 2026-12-18, from `config.json`, to install
mpicpp-lite 3.1.4 and the SYCL CUDA adapter. A preview of the run first showed
that it changes nothing else. Before the run, the adapter libraries that had
been copied by hand into the oneAPI compiler's `lib` directory were removed,
because they would shadow the installed adapter. They are kept in
`~/stack-backups/ur-adapter-manual-20261218` with the old oneAPI modulefile.

## Pending

None.

## Validation

- 2026-11-28: all 25 CI workflow jobs passed on these stacks.
- 2026-12-01, after the switch to production: 24 of 25 jobs passed. The
  weekly job failed one CMFD test whose gold values predate a change in
  OpenSn's CMFD coarse mesh. It was not a stack problem.
- 2026-12-09: `module load gh/2.96.0` works and `gh --version` reports
  2.96.0. The binary is static and readable by all users.
- 2026-12-13, after the installer run: with each of the 7 CPU stacks, and with
  CUDA 13.4.2 through `cuda/13.4.2 opensn/gcc/16.2.0` and
  `opensn/gcc-cuda/16.2.0`, a fresh OpenSn checkout of main 2d8c9e963 with PR
  #1301 on top builds, CMake finds mpicpp-lite 3.1.3, `opensn-unit` passes at
  2 ranks (652 tests), a pure-absorber input at 3 ranks matches its gold
  inflow, and `pyopensn` imports. The SLEPc eigenvalue check passes with every
  stack (error at most 4e-15). The gdb, tmux, and gh modules load and run.
- 2026-12-18, after the installer run: with only `opensn/oneapi/2026.2.0`
  loaded, `sycl-ls` lists the GPUs on the CUDA backend and a SYCL SAXPY built
  for sm_120 matches on all elements. With each of the 7 CPU stacks, and with
  CUDA 13.4.2 through `cuda/13.4.2 opensn/gcc/16.2.0` and
  `opensn/gcc-cuda/16.2.0`, a fresh OpenSn checkout of main 7fda8c9a0 with PR
  #1342 on top builds without warnings, CMake finds mpicpp-lite 3.1.4,
  `opensn-unit` passes at 2 ranks (709 tests), the pure-absorber input at 3
  ranks matches its gold inflow, and `pyopensn` imports. The SLEPc eigenvalue
  check passes with every stack (error at most 4e-15). The gdb, tmux, and gh
  modules load and run.
