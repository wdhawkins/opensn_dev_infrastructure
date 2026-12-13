# class001

RHEL 8.10, glibc 2.28, system GCC 8.5, Lmod 8.7, no GPU.

## Installation

- Root: `/scratch-local/software/toolchains/2026.11`. Work directory:
  `/scratch-local/software/toolchains/work`.
- `/scratch-local/software/modulefiles` is on every user's `MODULEPATH`. Since
  2026-12-06 it holds links to the root's `modulefiles/opensn`, `openmc`,
  `openfoam-org`, `gdb`, `tmux`, `doxygen`, `pandoc`, and `coveralls`
  directories. The old stacks were removed.
- There is no oneAPI stack. Intel no longer supports RHEL 8.

## Installed

- GCC 16.2.0 stack, which is the applications stack (OpenFOAM 14, libROM,
  ScaLAPACK, and preCICE).
- Clang 23.1.6 stack, with the GCC 16.2.0 toolchain.
- SLEPc 3.26.1 in both stacks.
- OpenMC 0.16.0 with ENDF/B-VIII.0 data. The system GCC is too old for
  OpenMC, so it is built with the GCC 16.2.0 stack's compiler. `openmc.lib`
  works only with a stack module loaded, because the module preloads that
  GCC's libstdc++.
- Tools: Doxygen 1.18.0, Pandoc 3.13, Coveralls 0.6.22, gdb 18.1, and
  tmux 3.6a. The system gdb cannot read DWARF 5, and the system has no tmux.

All of these come from the installer with the uncommitted changes of
2026-12-05 and 2026-12-06 (RHEL 8 build-tool exclusions, the OpenMC compiler,
the OpenFOAM Lua modulefile, OpenMC data permissions, and SLEPc).

## Pending

`config.json` lists gh 2.96.0, which is not installed. The next run installs
it.

## Validation

- Both stacks: mpi4py and h5py at 2 ranks, PETSc 3.26.1 at 2 ranks, VTK 9.7,
  and `import openmc.lib`.
- OpenMC pincell eigenvalue run. The OpenFOAM cavity tutorial ran to
  completion.
- OpenSn main 5535745 builds with both stacks. Unit tests at 2 ranks: 504
  passed, 7 skipped. A pure-absorber regression input at 3 ranks matched its
  gold inflow.
- SLEPc, with both stacks: the largest eigenvalue of the 100-point 1D
  Laplacian at 2 ranks matched 2 - 2cos(100 pi / 101) to within 4e-15.
