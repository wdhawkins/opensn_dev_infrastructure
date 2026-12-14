# OpenSn Linux development stacks

This standalone project installs the compiler and dependency stacks used to
develop OpenSn. It does not require an OpenSn source checkout or installation.

`install.py` generates a reviewable Linux installer. Spack is private: the
generated script checks out a pinned Spack, installs shared Python, installs
compiler-specific OpenSn dependency stacks, installs Python packages with pip,
installs shared Doxygen, Pandoc, Coveralls, gdb, tmux, and GitHub CLI tools and
OpenMC, validates each stack's `mpi4py` and `h5py`, and writes public Tcl
modulefiles. It does not build or install OpenSn. One GCC stack, the
applications stack, also has what OpenSnApp and the OpenSnExamples coupling
problem need: libROM, ScaLAPACK, and OpenFOAM.

Everything an installation contains lives under its `root`, so several
installations can exist side by side and users switch between them by changing
which `root/modulefiles` they load (see Switching installations).

## Generate and run

```sh
cp example.json /tmp/opensn-toolchains.json
python3 install.py /tmp/opensn-toolchains.json \
  --output /tmp/install-opensn-toolchains.sh
bash -n /tmp/install-opensn-toolchains.sh
less /tmp/install-opensn-toolchains.sh
bash /tmp/install-opensn-toolchains.sh
```

The generated script is self-contained: it writes this project's Spack recipes,
`check_compilers.py`, the Python requirement and constraint files, and the
validated configuration into `root/.spack/installer`, copies itself there as
`install.sh`, and uses only those copies. Running it needs no checkout of this
project, and a recipe removed from the project is removed from the installation.

`root` is the installation directory. It may be any absolute path without
spaces and defaults to `/opt/local`. Choose it before installing, because an
installation cannot be moved afterwards (see Switching installations). `work`,
the build and download directory, defaults to `/tmp/opensn-toolchains`; put it
on a disk with room for the builds. Each compiler may override the default
MPICH version. The installer updates Spack's builtin package repository to the
exact commit in `spack.packages_ref`. Generation resolves `latest-3` GCC and
Clang entries against that same commit, rather than selecting versions absent
from the installed recipes. Every direct OpenSn build dependency and each
numerically significant PETSc dependency has an exact version in the required
`dependencies` JSON object. To upgrade one, change its JSON value and regenerate
the installer. The selected version must exist in the corresponding Spack
package recipe at `spack.packages_ref` (or in this project's local overlay).
Installation requires Linux, Git, Python, a bootstrap C/C++
compiler, `flock`, normal build tools, network access, and writable `root` and
`work` directories. It never invokes an OS package manager or sudo. Spack stages
builds in `work/spack-stage` rather than the shared `/tmp/$USER/spack-stage`,
and a lock in `root/.spack` makes a second concurrent run against the same
`root` exit immediately instead of interleaving builds with the first. pip's
cache is `work/pip-cache`, and user site-packages are ignored, so nothing is
written to the caller's home directory. Intel's
offline installers clean up files under `/tmp/$USER`, including other packages'
Spack stages, so each stack installs `intel-oneapi-compilers` (oneAPI only) and,
on x86_64, `intel-oneapi-mkl` on their own before building the rest.

Before concretization, the installer asks Spack to detect compatible system
packages tagged as build tools and records them in its private user
configuration. Detected tools remain buildable, so Spack falls back to its own
package whenever the external version cannot satisfy a dependency. Python,
CMake, GNU Make, Python packages, and the small number of libraries carrying a
build-tool tag are excluded from automatic detection. Perl is also excluded:
executable-based detection cannot establish that a system Perl includes core
modules such as `FindBin`, which OpenSSL's configuration requires. Curl is
excluded because finding its executable does not establish that its development
headers and library are installed, which CMake requires. Ninja is excluded
because older distributions' versions cannot read current build files: RHEL 8's
Ninja 1.8.2 cannot read LLVM's. M4, Flex, and Bison are detected, but each must
be at least the version in `BUILD_TOOL_MINIMUMS` (RHEL 9's M4 1.4.19, Flex
2.6.4, and Bison 3.7.4, which build every package). RHEL 8's Flex 2.6.1 and M4
1.4.18 cannot process Doxygen's scanner, so Spack builds its own tools there.
Python, CMake, and GNU Make are managed by the shared common environment;
libraries, compilers, MPI, and the OpenSn dependency stack remain under explicit
version and ABI control. The installer deliberately does not use broad `external
find --all` discovery. It also removes Perl, Curl, M4, Flex, Bison, and Ninja
entries that an earlier installer may have written to its private configuration
before detecting the remaining tools.

## Layout

For `root=/opt/local/toolchains/2026.11`, packages live in a private
hash-addressed store. Stable views and modules hide that store from users
(paths below are relative to `root`):

```text
.spack/                                    private Spack and package store
.spack/installer/                          recipes, scripts, and configuration of this install
python/python-P.Y.Z/                       shared Python/CMake/GNU Make view
python/common-P.Y.Z/                       shared pip environment (with OpenMC's Python API)
tools/TOOL/X.Y.Z/view/                     shared Doxygen, Pandoc, Coveralls, gdb, tmux, or gh view
openmc/X.Y.Z/view/                         OpenMC
openmc/data/                               optional OpenMC nuclear data
gpu/cuda/X.Y.Z/view/                       optional CUDA toolkit view
gpu/rocm/X.Y.Z/view/                       optional ROCm/HIP toolkit view
gpu/hip-nvidia/X.Y.Z/view/                 optional HIP for NVIDIA (CUDA backend)
compilers/FAMILY/X.Y.Z/view/               compiler view
compilers/oneapi/X.Y.Z/ur-adapter-cuda/view/  SYCL CUDA adapter (oneAPI with gpu.cuda)
opensn/FAMILY/FAMILY-X.Y.Z/
    mpich-M.Y.Z/view/                      MPI and OpenSn dependencies
    mpich-M.Y.Z/venv/                      stack-specific mpi4py and h5py
    mpich-M.Y.Z/librom-V/                  libROM (applications stack only)
    mpich-M.Y.Z/openfoam-org-V/            OpenFOAM (applications stack only)
    cuda-C.Y.Z-mpich-M.Y.Z/view/           optional CUDA stack (GCC only)
modulefiles/opensn/FAMILY/X.Y.Z            public stack modulefile (gcc, clang, oneapi)
modulefiles/opensn/gcc-cuda/X.Y.Z          public CUDA stack modulefile
modulefiles/TOOL/X.Y.Z                     public tool modulefile (doxygen, pandoc, coveralls, gdb, tmux, gh)
modulefiles/openmc/X.Y.Z                   public OpenMC modulefile
modulefiles/openfoam-org/V                 public OpenFOAM modulefile
modulefiles/cuda/X.Y.Z                     public CUDA modulefile
modulefiles/rocm/X.Y.Z                     public ROCm modulefile
modulefiles/hip-nvidia/X.Y.Z               public HIP-on-NVIDIA modulefile
```

### Switching installations

Install each new collection of stacks into a new `root`, for example
`/opt/local/toolchains/2026.11`, and keep the old one until the new one is
tested. Users run `module use /opt/local/modulefiles`, where
`/opt/local/modulefiles` is a symbolic link to the current installation's
`modulefiles`. Switching is one atomic replacement of that link:

```sh
ln -sfn /opt/local/toolchains/2026.11/modulefiles /opt/local/modulefiles.new
mv -T /opt/local/modulefiles.new /opt/local/modulefiles
```

Moving the link back restores the previous installation. The modulefiles and
everything they name contain absolute paths in their own `root`, so an
installation must not be moved or renamed after it is installed. Remove an old
installation by deleting its `root` once no user loads its modules.

Each compiler and its dependency stack are separate Spack spec groups in one
environment. The stack group explicitly depends on the compiler group, so Spack
solves the compiler first and makes only that result available to the stack
solve. After installation, the script explicitly regenerates every named view;
this also repairs views removed by forced reconcretization when every package is
already installed and the install itself is a no-op. Unrestricted reuse is
disabled, preventing an already installed stack from a different compiler from
enlarging or contaminating the next solve. Reuse is
instead filtered to the exact bootstrap and target compiler versions for each
environment. Thus LLVM can reuse prerequisites already built with its GCC
bootstrap compiler, while a Clang dependency stack cannot reuse libraries from
a GCC or different-Clang stack. The stacks contain no Fortran: GCC is built
with only C and C++, LLVM is built without Flang, and the modules set no `FC`,
`F77`, or `MPIFC`, except in the applications stack (see Applications stack). The oneAPI compiler package always installs ifx, but no stack
package uses it; the script checks this after concretizing each stack (see
Compiler selection). The oneAPI module uses Intel's installed ``compiler/latest/bin`` entry
point, while GCC and LLVM expose their drivers directly in the view's ``bin``
directory. A compiler view links only the compiler package (`link: roots`), not
its dependencies, so the compiler's own libraries never shadow the stack's on
`LD_LIBRARY_PATH`. Intel's binaries, including `sycl-ls` and programs built with `icx`
or `icpx`, have no RPATH to the compiler runtime, so the oneAPI module also sets
what Intel's `compiler/latest/env/vars.sh` sets for it: `CMPLR_ROOT`, the
runtime directories on `LD_LIBRARY_PATH` and `LIBRARY_PATH`, and
`OCL_ICD_FILENAMES` for the SYCL CPU device. It also adds Intel's UMF, which the
Unified Runtime adapters load, as `umf/latest/env/vars.sh` does (see SYCL on
NVIDIA GPUs). Clang and oneAPI environments contain an additional bootstrap group for
their selected GCC toolchain, which reuses the GCC that its GCC stack installed
in the store; compiler mixing remains disabled, except that the compiler group
may reuse that GCC's `binutils`. The system compiler built it, and Spack's LLVM
links it when GCC is `+binutils` (the default). MPICH, PETSc, Hypre, SuperLU_DIST, and Scotch are built
`~fortran`. The `opensn_toolchains`
repository subclasses two builtin recipes so they follow the pinned
`packages_ref`: `petsc` defines `superlu-dist` without the builtin `+fortran`
condition, and `superlu-dist` adds a `fortran` variant (default off) that sets
`XSDK_ENABLE_Fortran` instead of always building the Fortran interface. With
CUDA, the `superlu-dist` overlay also passes MPI's include directory to nvcc,
whose host compiler is not the MPI wrapper. Both
overlays also make the builtin recipes' unconditional Fortran build dependency
conditional on `+fortran`. Caliper's `adiak` and `papi` dependencies need no
Fortran to build their libraries, so their overlays drop the generated,
unconditional Fortran build dependency of the builtin recipes; PAPI is also
configured `--disable-fortran`, without its Fortran bindings. Each stack also
has SLEPc, which OpenSn's `tools/dependencies` build adds to PETSc with
`--download-slepc`. Its minor version must match PETSc's, and the stack module
sets `SLEPC_DIR` with `PETSC_DIR`. SLEPc's configure takes its compilers from
PETSc, so its overlay also drops the generated, unconditional Fortran build
dependency. Spack
installs no Python application
packages. Pip installs the packages in `python-requirements.txt` once in the
shared environment. It also installs `documentation-requirements.txt` by
default for Sphinx documentation and notebook tutorials. Each stack has a small
virtual environment where pip builds `mpi4py` from source with that stack's
`mpicc`, and `h5py` against that stack's HDF5 with MPI support. Both are rebuilt
on every run, so they follow changes to the stack. The stack's own `h5py` is
required: the OpenSn console loads the stack's `libhdf5` before Python starts, so
the extension of an `h5py` wheel, which bundles its own HDF5, binds to the
stack's library and fails (`ValueError: Not a datatype`) unless the two HDF5
versions match. The script checks that each stack's `h5py` reports the stack's
HDF5 version and MPI support. A `.pth` file makes the shared packages available
there, and the stack
module adds the shared environment's Jupyter data, such as nbconvert's
templates, to `JUPYTER_PATH`. It also sets `SPHINXBUILD` to run Sphinx with the stack's
Python, since the shared `sphinx-build` cannot import the stack's `mpi4py`. Every pip
install is constrained to the exact versions in `constraints.txt` (see Updating
the Python packages). CUDA and ROCm
are excluded, except in a CUDA stack (below). Clang optionally includes X86 and NVPTX. Each stack manifest
requires PETSc, Hypre, and SuperLU_DIST to use oneMKL or OpenBLAS for BLAS and
LAPACK, and requires oneMKL on x86_64 targets (sequential, LP64, no Fortran
interface layer). oneMKL exists only for x86_64 Linux, so other architectures
use `openblas~fortran`, which builds an f2c-converted LAPACK. After installing
each stack, including a CUDA stack, the script checks the result with `ldd` on
the stack's `libpetsc.so`. On x86_64, PETSc must load `libmkl_intel_lp64`,
`libmkl_sequential`, and `libmkl_core` from that environment's
`intel-oneapi-mkl` installation and must not load OpenBLAS; elsewhere it must
load OpenBLAS.

### Compiler selection

Spack offers every compiler installed in its store, including ROCm's
`llvm-amdgpu` and every stack's compiler, to every environment, whatever its
reuse settings. Reuse filtering therefore does not decide which compiler builds
a package, so each manifest requires its C and C++ compilers:

- GCC stacks, the CUDA stack, and the shared Python, tool, CUDA, and
  HIP-on-NVIDIA environments: GCC;
- Clang stacks: GCC or LLVM;
- oneAPI stacks: GCC or the oneAPI compilers;
- ROCm: GCC or `llvm-amdgpu`.

After concretizing each environment, the script runs `check_compilers.py` on its
lock file. It stops if any package uses another C, C++, or Fortran compiler, or
if any package in a stack uses a Fortran compiler at all. Before the first
environment, the script registers the compilers in `/usr/bin` (`spack compiler
find --scope user /usr/bin`), so Spack never detects compilers itself: a
compiler on the caller's `PATH`, such as one from a loaded OpenSn module, is
never a candidate, and Spack does not rewrite the generated manifests. On a
fresh root, the system GCC builds the shared Python, the tools, the GPU
toolkits, and the first GCC; a later GCC may be built with one that an earlier
stack installed.

Python, CMake, and GNU Make are installed once in the common Spack view and
registered as non-buildable externals in every compiler environment. They are
tooling rather than ABI-bearing OpenSn libraries, so rebuilding them for each
compiler would consume space without increasing compiler coverage. Libraries
linked into OpenSn remain compiler-specific.

Doxygen and Pandoc are installed once in independent Spack environments. Their
modulefiles do not select a compiler or MPI stack, so the tools can be loaded
with any OpenSn development stack and upgraded independently.

The shared Python, tool, and GPU toolkit environments name no compiler, so on a
fresh root Spack builds them with the system GCC. Unlike the stacks, they reuse
any installed package. Without reuse, a later run would rebuild them with the
newest GCC that the installer itself had built, and ROCm's `hipify-clang` then
fails to link against the `llvm-amdgpu` built earlier. With reuse, a rerun keeps
the installed packages, and a changed version rebuilds only what it affects.

## GPU toolkits

The optional `gpu` object installs the CUDA toolkit, the ROCm HIP toolkit, and
HIP for NVIDIA GPUs, each in its own Spack environment like Doxygen and Pandoc.
They belong to no compiler stack:

```json
"gpu": {"cuda": "latest", "rocm": "latest", "hip_nvidia": "latest"}
```

Each value is an exact release or `latest`, which `install.py` resolves to the
newest release in the recipes at `spack.packages_ref` when it generates the
script (CUDA 13.4.2 and ROCm/HIP 10.1.0 at the default commit). Omit a key, or
the whole object, to skip that toolkit. `hip_nvidia` requires `cuda`. Spack installs NVIDIA's CUDA binary
installer, so CUDA needs no compiler and is installed on x86_64 and aarch64.
ROCm is built from source, which takes several hours because it includes AMD's
LLVM; like the Doxygen and Pandoc environments, its environment names no
compiler, so Spack chooses one of the available GCCs. It is installed only on
x86_64. HIP for NVIDIA is Spack's `hip~rocm+cuda`: HIP's headers and `hipcc` on
top of CUDA, built against the installed CUDA toolkit and without AMD's LLVM. It
is installed on x86_64 and aarch64. The script skips a toolkit on other
architectures. Old releases are not pruned.

The CUDA module sets `CUDA_HOME`, `CUDA_PATH`, and `CUDAToolkit_ROOT`. The ROCm
module sets `ROCM_PATH`, `HIP_PATH`, `HIP_PLATFORM=amd`, and `HIPCXX` (AMD's
`clang++`). The HIP-on-NVIDIA module sets `HIP_PATH`, `HIP_PLATFORM=nvidia`,
and `HIP_COMPILER=nvcc`, and unsets `HIPFLAGS` (below). All three add the
toolkit to `PATH`, `CMAKE_PREFIX_PATH`, and `LD_LIBRARY_PATH`. Load one together
with a stack module:

```sh
module load opensn/gcc/16.2.0 cuda/13.4.2
cmake -S . -B build-cuda -DOPENSN_WITH_CUDA=ON \
  -DCMAKE_CUDA_ARCHITECTURES="$CUDA_ARCH" -DOPENSN_WITH_PYTHON_MODULE=ON
```

OpenSn passes the stack's C++ compiler to `nvcc` as its host compiler, and
each CUDA release supports only host compilers up to a certain version. Spack's
records show CUDA 13.4 supports GCC up to 16 and Clang up to 22, so `nvcc`
rejects the Clang 23 stack. Use a supported stack with CUDA, or add
`-DCMAKE_CUDA_FLAGS=-allow-unsupported-compiler` at your own risk.

HIP code is compiled by AMD's `clang++`, which would otherwise use the system
GCC's C++ headers and `libstdc++`, while the rest of OpenSn uses the stack's.
Each stack module therefore sets `HIPFLAGS=--gcc-toolchain=GCC_VIEW`, naming the
same GCC whose `libstdc++` the module preloads: the stack's own GCC, or the
`gcc_toolchain` of a Clang or oneAPI stack. CMake reads `HIPFLAGS` only when it
first configures a build directory, so load the modules before configuring, and
reconfigure an existing HIP build directory from scratch. On NVIDIA, `nvcc`
compiles HIP code and rejects `--gcc-toolchain`, so a stack module does not set
`HIPFLAGS` when `HIP_PLATFORM` is `nvidia`, and the HIP-on-NVIDIA module unsets
it. Load `hip-nvidia` before or after the stack module.

## CUDA stack

A GCC entry with `cuda_arch` adds a second stack for that GCC in which every
OpenSn dependency with CUDA support is built with it: MPICH (GPU-aware MPI),
Caliper (CUPTI and NVTX services), PETSc, SLEPc, Hypre, and SuperLU_DIST. Hypre's CUDA
build also brings in Umpire. The other dependencies have no CUDA support.

Only this stack has GPU-aware MPI; the CPU stacks build MPICH with
`--without-cuda`. Spack configures the CUDA stack's MPICH with
`--with-cuda=PREFIX`, and after installing it the script checks that
`MPI_Get_library_version` reports that option, which is what OpenSn's CMake
check reads. Build OpenSn with `-DOPENSN_USE_GPU_AWARE_MPI=ON` to pass device
buffers to MPI. MPICH enables its GPU support at run time by default
(`MPIR_CVAR_ENABLE_GPU=1`). MPICH's `libfabric` is built `+cuda_dlopen`: it
loads `libcudart.so`, the driver's `libcuda.so.1`, and NVML's
`libnvidia-ml.so.1` when it runs instead of linking them. Linking requires the
unversioned `libnvidia-ml.so`, which many NVIDIA driver installations do not
provide.

The default MPICH is 4.3.2. With MPICH 5.0.2, OpenSn's GPU-aware AAH sweeps fail
in `transport_dsa_reflecting_residual.py` (`case_set="cycles"`,
`use_gpus=True`) with `MPI_ERR_IN_STATUS` from `MPIDI_GPU_ipc_handle_map`: a
cached CUDA IPC handle cannot be mapped by the receiving rank. Setting
`MPIR_CVAR_CH4_IPC_GPU_HANDLE_CACHE=disabled` avoids it; MPICH 4.3.2 passes
without any setting. All stacks use the same MPICH so that CPU and GPU results
come from the same MPI.

```json
"gpu": {"cuda": "latest"},
"compilers": [
  {"family": "gcc", "version": "latest-3"},
  {"family": "gcc", "version": "latest", "cuda_arch": "89"}
]
```

- `cuda_arch` is the Spack CUDA architecture list, such as `"89"` or
  `"80,90a"`. The module sets `CUDAARCHS` to it, so CMake builds OpenSn for the
  same architectures unless `CMAKE_CUDA_ARCHITECTURES` is given.
- The stack uses `gpu.cuda`, registered as an external, so PETSc, the `cuda`
  module, and HIP on NVIDIA share one toolkit. CUDA is installed only on x86_64
  and aarch64, and the script skips the CUDA stack on other architectures.
- The GCC must also be a plain GCC stack, whose compiler and compiler view the
  CUDA stack reuses. `latest` selects the newest configured GCC. The CUDA
  release must support it as a host compiler (CUDA 13.4 supports GCC up to 16);
  Spack's CUDA conflicts reject an unsupported pair when concretizing.
- `dependencies` in any compiler entry overrides versions for that stack only.
  Hypre 3.1.0 and earlier conflict with CUDA 13.2 and later, so a CUDA stack
  needs Hypre 3.2.0 or later; the project default is 3.2.1.

The stack lives in `opensn/gcc/gcc-X.Y.Z/cuda-C.Y.Z-mpich-M.Y.Z` with its own
`mpi4py` environment, and its module is `opensn/gcc-cuda/X.Y.Z`. The module also
sets `CUDA_HOME`, `CUDA_PATH`, and `CUDAToolkit_ROOT`, so it does not need the
`cuda` module:

```sh
module use /opt/local/modulefiles
module load opensn/gcc-cuda/16.2.0
cmake -S . -B build-cuda -DOPENSN_WITH_CUDA=ON -DOPENSN_WITH_PYTHON_MODULE=ON
```

The public module preloads the selected GCC toolchain's ``libstdc++``. Binary
Python packages in the shared environment can contain an RPATH to the older
compiler runtime used to build their wheels. Without the preload, importing one
of those packages before a newer-compiler ``pyopensn`` module can select an old
``libstdc++`` that lacks the required ``GLIBCXX`` symbols. The newer GCC runtime
is backward compatible with those shared Python packages and is also the C++
runtime selected by the GCC bootstrap toolchain for Clang and oneAPI stacks.

VTK's OpenGL dependency brings in Mesa. Mesa is constrained to `~llvm` because
OpenSn uses VTK for data structures and file I/O, not Mesa's LLVM-based software
rasterizer. This also prevents Spack from selecting ROCm's `llvm-amdgpu` as a
provider of Mesa's virtual `libllvm` dependency in an otherwise CPU-only stack.
The local scnlib overlay disables its separate build-time and binary-size
benchmark targets. They are not installed, and scnlib 4.0.1 otherwise enables
them by default even when its main runtime benchmark option is disabled.

The generated environments do not contain the `opensn` or `opensn-develop`
Spack packages. Instead, the packages named in `dependencies` are independent
roots of the stack group. Consequently, installation does not require an
OpenSn package recipe or source checkout. Spack still resolves and versions
incidental transitive build dependencies that are not part of the documented
OpenSn/PETSc interface.

Documentation packages are installed by default. Set `"docs": false` only for
a reduced installation that does not need to build the manuals or execute the
notebook tutorials.

## SYCL on NVIDIA GPUs

Since 2025.3, oneAPI releases do not include the Unified Runtime CUDA adapter,
which the SYCL runtime needs to use NVIDIA GPUs. With `gpu.cuda`, the script
builds that adapter for each oneAPI stack, after the stack, in its own
environment. The stack's `gcc_toolchain` builds it against the `gpu.cuda`
toolkit. The `ur-adapter-cuda` recipe builds Unified Runtime from intel/llvm
and installs only `libur_adapter_cuda.so`, in
`compilers/oneapi/X.Y.Z/ur-adapter-cuda/view`. The oneAPI release keeps its own
Unified Runtime loader and Unified Memory Framework (UMF). A second copy of
either on `LD_LIBRARY_PATH` would replace them. The loader looks for an adapter
in its own directory first, then on `LD_LIBRARY_PATH`, so the oneAPI module
adds the adapter's `lib` directory there, together with Intel's
`umf/latest/lib`.

The adapter must come from the intel/llvm release whose loader matches the
oneAPI release's. Both report Unified Runtime 0.12.0, but an adapter from
another release lacks dispatch tables that the loader requests, and the SYCL
runtime crashes. `SYCL_CUDA_ADAPTERS` in `install.py` maps each oneAPI release
to its intel/llvm release: 2026.2.0 to v7.2.0. Intel's release notes name
v6.3.0, which does not match 2026.2.0. A oneAPI release that is not in the map
cannot be combined with `gpu.cuda`.

After installing the adapter, the script checks that it exports every
`urGet*ProcAddrTable` function that the oneAPI loader exports. It also fails if
a CUDA adapter in the loader's directory, where Intel's instructions copy one,
would hide it. On a machine with an NVIDIA GPU, it checks that `sycl-ls` lists
a CUDA device with this adapter.

```sh
module use /opt/local/modulefiles
module load opensn/oneapi/2026.2.0
sycl-ls     # [cuda:gpu][cuda:0] NVIDIA CUDA BACKEND, ...
icpx -fsycl -fsycl-targets=nvptx64-nvidia-cuda \
  -Xsycl-target-backend --cuda-gpu-arch=sm_89 app.cpp
```

To support another oneAPI release, find the intel/llvm release whose
`unified-runtime/source/loader/loader.map.in` lists exactly the `ur` functions
that the release's `compiler/latest/lib/libur_loader.so.0` exports
(`nm -D --defined-only`). Add it as a version of the recipe, and add the pair to
`SYCL_CUDA_ADAPTERS`.

## Applications stack

`"applications": "gcc/latest"` (or `gcc/X.Y.Z`, which must be a configured GCC
stack) adds to that GCC stack what OpenSnApp's ROM application and the
OpenSnExamples OpenSn/OpenFOAM coupling problem need:

- libROM, whose ScaLAPACK wrapper is Fortran and which links MPI's Fortran
  bindings. That GCC is therefore built with `languages:=c,c++,fortran`, the
  stack's MPICH is `+fortran`, and the stack has the reference ScaLAPACK
  (`netlib-scalapack`). libROM uses the stack's oneMKL or OpenBLAS like PETSc.
  Only MPICH, ScaLAPACK, and libROM may use Fortran; `check_compilers.py`
  rejects a Fortran compiler in any other package. Spack's builtin libROM recipe
  builds an old Autotools layout, so this project's `librom` recipe replaces it.
  The v1.0.0 tag (2021) predates the API that OpenSnApp's ROM application uses,
  so the recipe's version is a dated commit of libROM's development branch
  (`2026.05.14`), whose CMake project version is still 1.0.0. libROM is not
  linked into the stack view, because CMake searches `CMAKE_PREFIX_PATH` before
  the `LIBROM_DIR` hint, so a libROM in the view would hide the one that
  OpenSnApp's latest-libROM workflow builds;
  `opensn/FAMILY/FAMILY-X.Y.Z/mpich-M.Y.Z/librom-V` links to its installation.
- OpenFOAM Foundation v14 (`openfoam-org`, with an overlay that adds releases 13
  and 14). It uses the stack's MPICH and Scotch. PETSc's 64-bit indices make that
  Scotch 64-bit, so OpenFOAM is built `+int64`. The builtin recipe sets
  `SCOTCH_TYPE=none`, with which OpenFOAM 14 builds only its dummy Scotch
  decomposition and `decomposePar` fails, so the overlay sets `SCOTCH_TYPE=system`
  and Scotch's include and library directories. The installer checks for the real
  `libscotchDecomp.so` and `libptscotchDecomp.so`. OpenFOAM's tree is not linked
  into the stack view; `opensn/FAMILY/FAMILY-X.Y.Z/mpich-M.Y.Z/openfoam-org-V`
  links to its installation.

Every stack also has preCICE (3.5.0, through an overlay that drops a generated
Fortran build dependency and patches a receive that can leave coupled data
uninitialized), so any stack can build OpenSn with
`-DOPENSN_WITH_PRECICE=ON`, and every stack module adds the view's `pkgconfig`
directories to `PKG_CONFIG_PATH` for `libprecice.pc`.

The applications stack's module also sets `FC` (gfortran), `MPIFC` (mpifort),
`LIBROM_DIR` (the libROM link above), which OpenSnApp's ROM CMake reads, and
`SCALAPACK_DIR`. The
OpenFOAM module applies OpenFOAM's own `etc/bashrc` with `source-sh` and
requires the stack module. Lmod has `source_sh` only in Lua modulefiles, so the
installer also writes `openfoam-org/X.lua`, which Lmod uses instead:

```sh
module load opensn/gcc/16.2.0 openfoam-org/14
```

Because it is the `gcc_toolchain` of the Clang and oneAPI stacks when it is the
newest GCC, the applications GCC's gfortran is also in their bootstrap GCC; their
stacks still contain no Fortran.

## OpenMC

The installer always installs OpenMC (`dependencies.openmc`, OpenMP, no MPI) in
its own environment, for the OpenSnExamples reference solutions. It has no DAGMC
CAD geometry: no example's tests need it, and only the Coiled Wire example's
offline OpenMC photon reference uses it.

- The `openmc` overlay adds 0.16.0 and its `libpng` dependency.
- The system GCC builds OpenMC when its major version is at least
  `OPENMC_MIN_SYSTEM_GCC` (11). An older system GCC cannot build it (RHEL 8's
  GCC 8 lacks `std::exclusive_scan`), so the oldest configured GCC stack's
  compiler builds it instead, after the stacks. Either way, `libopenmc.so` runs
  under every stack module's preloaded `libstdc++`, which is at least as new.
  The spec names the compiler, which the script chooses when it runs. The
  environment allows any GCC, because the system GCC built the installed GCC's own
  dependencies. OpenMC builds its C++ libraries itself, so its other
  dependencies are C libraries. `openmc.lib` needs a stack module's preloaded
  `libstdc++` when the system GCC that built the shared Python is older than
  OpenMC's compiler, and the installer's import check preloads it the same way.
  The `openmc` executable finds its `libstdc++` through its runpath.
- pip installs OpenMC's Python API from its release tag, whose commit the script
  checks, into the shared Python environment, so it is available with every
  stack. `openmc.lib` loads the installed `libopenmc.so` through a link in its
  package directory.
- With `openmc_data`, the script downloads and checks a data archive (an
  `https://` or `file://` URL, its sha256, and the path of `cross_sections.xml`
  inside it) into `root/openmc/data`, and the module sets
  `OPENMC_CROSS_SECTIONS`. `example.json` names the official ENDF/B-VIII.0 HDF5
  library from https://openmc.org/data.

```sh
module load opensn/gcc/16.2.0 openmc/0.16.0
```

## Coveralls

Coveralls' coverage reporter is a shared tool like Doxygen and Pandoc
(`module load coveralls/0.6.22`). Its recipe installs the statically linked
binary that Coveralls publishes for x86_64 and aarch64 Linux. The repository
token belongs in the CI secret store, not in the installation.

## Debugging, terminal, and GitHub tools

gdb and tmux are shared tools like Doxygen and Pandoc
(`module load gdb/18.1 tmux/3.6a`). The gdb of an older distribution may not
read the DWARF 5 debugging information that current GCC and Clang write by
default, and some machines have no tmux. A tool's view links only the tool, not
its dependencies, so loading the gdb module does not put gdb's Python on
`PATH`.

The GitHub CLI is a shared tool too (`module load gh/2.96.0`). Spack builds it
with Go, which it installs from Go's published bootstrap binaries. Each user
authenticates separately with `gh auth login`, which stores the token in that
user's `~/.config/gh`, not in the installation.

## Use

Users need only Environment Modules or Lmod:

```sh
module use /opt/local/modulefiles
module load opensn/gcc/16.2.0
module load doxygen/1.18.0 pandoc/3.13
cmake -S . -B build-gcc -DOPENSN_WITH_PYTHON_MODULE=ON \
  -DPython3_EXECUTABLE="$Python3_EXECUTABLE"
cmake --build build-gcc -j4
build-gcc/test/opensn-unit
test/run_tests -d test/python --exe "$PWD/build-gcc/python/opensn" -j4 -v1 -w3
```

Every stack module sets `CLANG_FORMAT` to the clang-format 19.1.7 that pip
installs in the shared environment, the version OpenSn's style requires. Use
`"$CLANG_FORMAT"` rather than `clang-format`: in a Clang module, the compiler's
own, newer `clang-format` comes first on `PATH`.

Stack modules are `opensn/gcc/X.Y.Z`, `opensn/clang/X.Y.Z`,
`opensn/oneapi/X.Y.Z`, and `opensn/gcc-cuda/X.Y.Z`. They conflict with one
another, so unload one stack before loading another. Use a separate OpenSn
build directory for every module. The module selects the
stack virtual environment and its matching `mpi4py`; users never run Spack or
activate a Python or Spack environment.

## Maintenance

### Running the private Spack

Maintainers sometimes need to inspect or rebuild a stack by hand. Always use the
installer's private Spack and configuration; a `spack` found on `PATH` has a
different configuration and fails with `Unknown namespace: opensn_toolchains`.
For `root=/opt/local/toolchains/2026.11`:

```sh
root=/opt/local/toolchains/2026.11
export SPACK_USER_CONFIG_PATH=$root/.spack/config
export SPACK_USER_CACHE_PATH=$root/.spack/cache
spack=$root/.spack/spack/bin/spack
"$spack" --version
```

The environments are under `$root/.spack/environments`:
`FAMILY-X.Y.Z-mpich-M.Y.Z` for each stack (`gcc-X.Y.Z-cuda-C.Y.Z-mpich-M.Y.Z`
for a CUDA stack), `python-P.Y.Z` for the shared Python environment,
`openmc-X.Y.Z` for OpenMC, `ur-adapter-cuda-oneapi-X.Y.Z` for the SYCL CUDA
adapter of a oneAPI stack, and `doxygen-X.Y.Z`, `pandoc-X.Y.Z`,
`coveralls-X.Y.Z`, `gdb-X.Y`, `tmux-X.Y`, and `gh-X.Y.Z` for the tools.

```sh
env=$root/.spack/environments/gcc-16.2.0-mpich-4.3.2
"$spack" -e "$env" find              # installed root specs
"$spack" -e "$env" find -c           # concretized but not yet installed
"$spack" -e "$env" install -p 1 PKG  # rebuild one package without parallel builds
```

The generated script rewrites these manifests, so change the JSON
configuration and regenerate the script rather than editing a `spack.yaml`.

### Adding one tool to an installation

A full run reuses everything already installed, but it reinstalls each stack's
mpi4py and h5py, and it installs anything else the configuration added since
the last run. To add only a shared tool, such as gh, add its version to the
configuration, regenerate the script, and run the script's header and the
tool's section:

```sh
python3 install.py --output install.sh deployments/MACHINE/config.json
tool=gh-2.96.0
start=$(grep -n "^mkdir -p .*/environments/$tool\$" install.sh | cut -d: -f1)
end=$(awk -v s="$start" 'NR > s && /^OPENSN_EOF$/ && ++n == 2 {print NR; exit}' install.sh)
{
  sed -n '1,2p; /^exec 9>/,/^flock /p; /^export PIP_CACHE_DIR/,/^export PYTHONNOUSERSITE/p' install.sh
  sed -n '/^export SPACK_USER_CONFIG_PATH/,/^spack=/p' install.sh
  sed -n "${start},${end}p" install.sh
} > install-tool.sh
bash install-tool.sh
```

The section writes the tool's environment, concretizes and checks it, installs
it, checks the tool runs, and writes its modulefile. It uses the installation's
lock, so it fails if a full run is in progress. Record the partial run in the
machine's `deployments/MACHINE/STATUS.md`.

### Changing a package version

1. List the versions that the pinned recipe knows about. `--safe` shows only
   checksummed versions, which are the only ones the installer can use:

   ```sh
   "$spack" versions --safe petsc
   "$spack" info petsc                  # also shows variants and dependencies
   ```

   Without an existing installation, read the recipe at the pinned commit
   instead:
   `https://github.com/spack/spack-packages/blob/PACKAGES_REF/repos/spack_repo/builtin/packages/NAME/package.py`.
   Recipe directories use underscores (`superlu_dist`), while specs and JSON
   keys use the package name (`superlu-dist`).
2. Set the new version in your configuration file. Keys in `dependencies` are
   Spack package names. Python and MPICH are top-level keys (`python`, `mpich`,
   or a per-compiler `mpich`), and compilers are entries in `compilers`. A
   `latest-3` GCC or Clang entry follows `spack.packages_ref` automatically;
   other compiler versions are exact.
3. Regenerate the script and run it again:

   ```sh
   python3 install.py /tmp/opensn-toolchains.json \
     --output /tmp/install-opensn-toolchains.sh
   bash /tmp/install-opensn-toolchains.sh
   ```

   Each stack is reconcretized. Packages whose specs are unchanged are reused
   from the store; the changed package and everything that depends on it are
   rebuilt, and the views are regenerated. Earlier builds remain in the private
   store.

To change a project default rather than only your own configuration, update the
value in both `DEPENDENCIES` in `install.py` and `example.json`, then run the
tests. A version that the pinned recipe does not know about requires either a
newer `spack.packages_ref` (below) or a new `version(...)` entry, described
next.

### Adding a new version to a recipe

The generated script writes this project's `spack` directory to
`root/.spack/installer/spack` and adds that copy to Spack as the
`opensn_toolchains` repository, which takes precedence over the builtin one.
Edit the recipes in this project, then regenerate and run the script: the
copy, not the checkout, is what Spack reads. Run the commands below with the
private Spack described above.

**A package with its own recipe here**, such as `mpicpp-lite`:

1. Generate the version line. `spack checksum` derives the release URL from the
   recipe's `url`, downloads the tarball, and prints a checksummed directive:

   ```sh
   "$spack" checksum mpicpp-lite 3.2.0
   ```

   Add the printed line to `spack/packages/mpicpp-lite/package.py` above the
   existing versions:

   ```python
   version("3.2.0", sha256="...")
   version("3.1.0", sha256="d11e4b1b...")
   ```

   Keep the older versions, so that existing environments still concretize.
   Change dependencies or build options with a `when="@3.2.0:"` condition if the
   new release needs them.
2. Confirm that Spack sees it:

   ```sh
   "$spack" versions mpicpp-lite
   "$spack" info mpicpp-lite
   ```

3. Set `"mpicpp-lite": "3.2.0"` in your configuration, regenerate the script,
   and run it. The new version has a new hash, so Spack builds it and
   everything that depends on it; `mpicpp-lite` is a stack root that nothing
   else depends on, so only it is rebuilt.

**A builtin package**, such as `petsc` or `hypre`, gets a version from a newer
`spack.packages_ref` when upstream has added it, which is the preferred route.
Otherwise, add the version in an overlay:

1. Run `"$spack" checksum NAME X.Y.Z` as above.
2. If `spack/packages/NAME/package.py` already exists, add the printed
   `version(...)` line to its class. Otherwise create a subclass that inherits
   everything else from the pinned recipe:

   ```python
   # Copyright Spack Project Developers. See COPYRIGHT file for details.
   #
   # SPDX-License-Identifier: (Apache-2.0 OR MIT)

   from spack_repo.builtin.packages.hypre.package import Hypre as BuiltinHypre

   from spack.package import *


   class Hypre(BuiltinHypre):
       """Add a release that the pinned builtin recipe does not include."""

       version("3.1.0", sha256="...")
   ```

   The directory uses the package name with hyphens (`spack/packages/superlu-dist`),
   while the import path uses the builtin directory name with underscores
   (`spack_repo.builtin.packages.superlu_dist.package`). The class name is the
   one in the builtin recipe (`SuperluDist`).
3. Set the version in your configuration, regenerate, and run the script.

The tests for the `petsc` and `superlu-dist` overlays assert that they contain
no `version(` lines, to keep those overlays minimal. Adding a version to either
overlay requires relaxing those assertions in `test_install.py`. Remove the
added version once a newer `spack.packages_ref` provides it.

To make a new version the project default, also update `DEPENDENCIES` in
`install.py`, `example.json`, and any test that names the old version (for
example `mpicpp-lite@3.1.0` in `test_install.py`), then run the tests.

### Choosing the GCC toolchain for Clang and oneAPI

Each Clang or oneAPI entry in `compilers` names a `gcc_toolchain`. The value
`latest` selects the newest GCC in the same configuration after `latest-3` is
expanded; an explicit version must match a configured GCC stack, and
`install.py` rejects any other value. That GCC builds LLVM or installs the
oneAPI compilers, is reused from the store by the stack manifest's bootstrap
group, and its view `root/compilers/gcc/X.Y.Z/view` supplies the `libstdc++`
that the module preloads. Clang and oneAPI environment names do not include the GCC
version, so when `latest` moves to a newer GCC, the next run rebuilds those
stacks in place against it.

### Updating the Python packages

`python-requirements.txt` and `documentation-requirements.txt` name the Python
packages. `constraints.txt` pins the exact version of each of them and of every
package they bring in, as well as pip, setuptools, wheel, and `mpi4py`, so every
machine and every run installs the same versions. To update them, resolve the
requirements in a scratch environment that uses the shared Python and one
stack's MPI, review the differences, and replace the lock (for
`root=/opt/local/toolchains/2026.11`). To add a package without moving the existing pins, pass
`-c constraints.txt` to each `pip install`; omit it to update everything:

```sh
python=/opt/local/toolchains/2026.11/python/python-3.13.17/bin/python3
mpicc=/opt/local/toolchains/2026.11/opensn/gcc/gcc-16.2.0/mpich-4.3.2/view/bin/mpicc
"$python" -m venv /tmp/opensn-pip-lock
/tmp/opensn-pip-lock/bin/python -m pip install --upgrade pip setuptools wheel
/tmp/opensn-pip-lock/bin/python -m pip install \
  -r python-requirements.txt -r documentation-requirements.txt
MPI4PY_BUILD_MPICC="$mpicc" /tmp/opensn-pip-lock/bin/python -m pip install \
  --no-cache-dir --no-binary=mpi4py mpi4py
{ grep '^#' constraints.txt
  /tmp/opensn-pip-lock/bin/python -m pip freeze --all | sort -f; } > constraints.new
diff constraints.txt constraints.new
mv constraints.new constraints.txt
```

Then regenerate the script and run it: pip changes each installed package whose
version differs from the lock and leaves the others in place. OpenMC's Python
API is not in the lock: the script installs it from a release tag whose commit
it checks. Its dependencies and build tool (setuptools-scm) are in
`python-requirements.txt`, so the lock pins them.

### Removing stacks that are no longer configured

The installer never removes anything by default. When a stack leaves the
configuration, for example because a newer `spack.packages_ref` moves a
`latest-3` entry to a newer release, its environment, views, virtual
environment, and module remain usable. Set `"prune": true` to remove them.
After every configured stack installs successfully, the script then:

1. removes each `FAMILY-X.Y.Z-mpich-M.Y.Z` or
   `gcc-X.Y.Z-cuda-C.Y.Z-mpich-M.Y.Z` environment that is not configured,
   together with its view and virtual environment under
   `opensn/FAMILY/FAMILY-X.Y.Z`;
2. removes the module (`modulefiles/opensn/FAMILY/X.Y.Z`, or
   `modulefiles/opensn/gcc-cuda/X.Y.Z`) of each removed stack that is no longer
   configured at all, and for a removed CPU stack also its compiler view (a
   stack that only changed MPICH or CUDA versions keeps them; a CUDA stack never
   removes the compiler view of its GCC stack); and
3. runs `spack gc -b`, keeping every package, including build dependencies,
   that any remaining environment under `root/.spack/environments` needs.

A GCC in use as a `gcc_toolchain` is always a configured stack, so pruning never
removes it. The Python, tool, and OpenMC environments are not pruned. To remove a stack
by hand, delete the same directories, then run `"$spack" gc -b` with
`-e ENV_DIR` for every remaining environment directory. Do not use `gc -E`:
it protects only Spack's named environments, not this installer's directory
environments, so it would also delete the stacks you keep.

### Changing the Spack version

`spack.ref` must be a Spack release tag or branch, such as `v1.2.2`, because the
installer clones it with `git clone --depth 1 --branch`. The installer clones
Spack only when `root/.spack/spack` does not exist yet, so changing `spack.ref`
does not update an existing root. Update the checkout yourself, then regenerate
and run the script:

```sh
git -C /opt/local/toolchains/2026.11/.spack/spack fetch --depth 1 origin tag v1.2.3
git -C /opt/local/toolchains/2026.11/.spack/spack checkout v1.2.3
```

Removing `root/.spack/spack` also works: the package store, environments, and
configuration live in sibling directories, so the next run clones the new
release and reuses installed packages whose specs are unchanged. A new Spack release must
support the package API of the pinned spack-packages commit; `"$spack" repo
list` shows the builtin repository's API version, which must lie in the range
the Spack release supports. Read the release notes for configuration
changes, such as the installer or concretizer options this project relies on.

### Changing the spack-packages commit

`spack.packages_ref` is a full commit hash from
`https://github.com/spack/spack-packages`. Each run moves the builtin repository
to exactly that commit with `spack repo update --commit`, and `latest-3`
compiler entries are resolved against the same commit when the script is
generated. To update it:

1. Choose a commit, normally the head of `develop` or a release branch such as
   `releases/v2026.06`. It must be compatible with `spack.ref`.
2. Check that every version in `dependencies` and the selected compiler versions
   still exist in the new recipes, using `"$spack" versions --safe NAME` after
   the update or the recipe links above.
3. Review the local overlays under `spack/packages`. They subclass the builtin
   recipes, so they follow upstream automatically, but each one exists to work
   around a specific upstream behavior:
   - `petsc` makes `superlu-dist` available without `+fortran`.
   - `superlu-dist` makes its Fortran interface optional.
   - `scnlib` disables two benchmark targets.
   - `adiak` and `papi` drop a generated, unconditional `fortran` build
     dependency, so Caliper builds without a Fortran compiler.
   - `comgr` drops a generated, unconditional `fortran` build dependency, so
     ROCm builds without a Fortran compiler.
   - `slepc` drops a generated, unconditional `fortran` build dependency, so
     SLEPc builds without a Fortran compiler, like PETSc.
   - `precice` drops a generated, unconditional `fortran` build dependency and
     applies `zero-receive-buffer.patch` to 3.5.0. Check that the patch is still
     needed, and still applies, before moving to a newer preCICE.
   - `vtk` replaces the builtin limit of netcdf-c to 4.9.2, which does not
     compile against HDF5 2, with netcdf-c 4.10.0 or later when HDF5 is 2.x; with
     HDF5 1.x the builtin limit applies. It drops the builtin directives through
     Spack internals, like `precice`. With HDF5 2 it also passes
     `HDF5_IS_PARALLEL`, which VTK requires and CMake 3's `FindHDF5` does not set
     from an HDF5 2 package configuration. With OSMesa it turns off VTK 9.7's default
     Wayland render windows, which would require Wayland.
   - `netcdf-c` applies the library part of upstream PR 3475 to 4.10.0: its DAOS
     check leaks the extended-attribute buffers on every open of an HDF5 file
     with extended attributes, which fails the sanitizer runs of Exodus inputs.
     Drop the patch once a netcdf-c release contains the fix.
   - `openfoam-org` adds releases 13 and 14, and carries a copy of the builtin
     recipe's `assets/bin/foamEtcFile`, which the recipe reads from the
     directory of the package being built.
   - `openmc` adds 0.16.0 and its `libpng` dependency.
   - `llvm-amdgpu` leaves `FLANG_RUNTIME_F128_MATH_LIB` unset instead of
     `libquadmath`, which only a GCC built with Fortran provides. AMD's Flang is
     still built, without `REAL(16)` math through libquadmath; HIP does not use it.

   If upstream has fixed one of these, delete that overlay. The `petsc` and
   `superlu-dist` overlays also remove an inherited unconditional `fortran`
   build dependency through Spack internals, as do `comgr` and `precice`; if
   those internals change, Spack
   reports a `TypeError` from the overlay when it loads the recipe.
   `"$spack" info petsc` and `"$spack" info superlu-dist` load both overlays.

   `mpicpp-lite`, `librom`, and `coveralls` are this project's own recipes, not
   overlays: Spack has none (Coveralls, mpicpp-lite) or one that cannot build
   the libROM that OpenSnApp needs. Check them against new upstream releases
   (for libROM, new commits of its development branch) instead.
4. Set the new hash in your configuration (and in `DEFAULT_PACKAGES_REF` and
   `example.json` for a project default), regenerate, and run the script.
   Packages whose versions, variants, or dependencies changed, and everything
   that depends on them, are rebuilt.

   The stacks reuse installed packages, so a recipe change that keeps the same
   version and variants (for example a fix in this project's `openfoam-org`
   overlay) does not rebuild an existing installation. Uninstall it from its
   environment first, for example
   `"$spack" -e .spack/environments/gcc-16.2.0-mpich-4.3.2 uninstall -y openfoam-org`,
   and run the script again.

## Validation and limits

```sh
python3 -m unittest discover -s . -p 'test_*.py' -v
flake8 install.py test_install.py check_compilers.py spack
```

Offline tests cover configuration, Bash syntax, stack isolation, shared Python,
and Tcl parsing. Full concretization and source builds require the target Linux
system.
