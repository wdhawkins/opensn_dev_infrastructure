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
- CUDA 13.4.2, ROCm 10.1.0, and HIP on NVIDIA 10.1.0.
- OpenMC 0.16.0 with ENDF/B-VIII.0 data.
- Tools: Doxygen 1.18.0, Pandoc 3.13, Coveralls 0.6.22, and gh 2.96.0.

The stacks and tools other than gh were installed by the installer at commit
e4ef40f. gh was added on 2026-12-09 by running only its section of the
generated script (see "Adding one tool to an installation" in the main
README).

## Pending

`config.json` lists these, but they are not installed. The next full run
installs them:

- SLEPc 3.26.1 in every stack.
- gdb 18.1 and tmux 3.6a.

A full run reinstalls each stack's mpi4py and h5py, so each stack's Python is
briefly unusable. Run it when no CI jobs or user jobs need the stacks.

## Validation

- 2026-11-28: all 25 CI workflow jobs passed on these stacks.
- 2026-12-01, after the switch to production: 24 of 25 jobs passed. The
  weekly job failed one CMFD test whose gold values predate a change in
  OpenSn's CMFD coarse mesh. It was not a stack problem.
- 2026-12-09: `module load gh/2.96.0` works and `gh --version` reports
  2.96.0. The binary is static and readable by all users.
