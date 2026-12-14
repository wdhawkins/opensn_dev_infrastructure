# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT

import glob
import shutil

from spack.package import *


class UrAdapterCuda(CMakePackage):
    """The CUDA adapter of the oneAPI Unified Runtime, which lets the SYCL runtime of an Intel
    oneAPI DPC++ release use NVIDIA GPUs.

    Since 2025.3, oneAPI releases include no CUDA adapter. Intel publishes it only as source in
    the open-source intel/llvm project. The adapter must come from the intel/llvm release whose
    Unified Runtime loader matches the oneAPI release's loader. Both report the same library
    version, while their dispatch tables can differ, and a mismatched adapter crashes the SYCL
    runtime. Only the adapter is installed. The oneAPI release provides the loader and the
    Unified Memory Framework (UMF), and a second copy of either on LD_LIBRARY_PATH would replace
    them.
    """

    homepage = "https://github.com/intel/llvm/tree/sycl/unified-runtime"
    git = "https://github.com/intel/llvm.git"
    # Unified Runtime builds the XPTI tracing proxy from the sibling xpti and xptifw
    # directories, and xptifw includes sycl/cmake/modules/FetchEmhash.cmake.
    git_sparse_paths = ["unified-runtime", "xpti", "xptifw", "sycl/cmake/modules"]
    root_cmakelists_dir = "unified-runtime"
    build_targets = ["ur_adapter_cuda"]

    license("Apache-2.0 WITH LLVM-exception")

    # oneAPI 2026.2.0. Its libur_loader exports exactly the entry points in v7.2.0's loader map.
    version("7.2.0", tag="v7.2.0", commit="71767974d44acf0464ebf4b26c2059781eb7d6ee")

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("cmake@3.20:", type="build")
    depends_on("python@3.8:", type="build")
    # CMake downloads UMF and other small dependencies with git while it configures.
    depends_on("git", type="build")
    depends_on("pkgconfig", type="build")
    # The adapter calls cuMemAdvise and cuMemPrefetchAsync with a CUmemLocation.
    depends_on("cuda@12.2:")
    # The build compiles its own UMF, which is not installed. Without hwloc, UMF downloads and
    # builds hwloc itself.
    depends_on("hwloc@2.3:")

    def cmake_args(self):
        return [
            self.define("UR_BUILD_ADAPTER_CUDA", True),
            self.define("UR_BUILD_TESTS", False),
            self.define("UR_BUILD_EXAMPLES", False),
            self.define("UR_BUILD_TOOLS", False),
            # XPTI tracing, as in Intel's instructions for building the adapter.
            self.define("UR_ENABLE_TRACING", True),
            # Compile against the UMF release that this Unified Runtime release pins, which is
            # the one the matching oneAPI release ships, not a UMF found on CMAKE_PREFIX_PATH.
            self.define("UR_USE_EXTERNAL_UMF", False),
            self.define("CUDAToolkit_ROOT", self.spec["cuda"].prefix),
            # The adapter links static XPTI and Unified Runtime libraries.
            self.define("CMAKE_POSITION_INDEPENDENT_CODE", True),
            # The adapter is installed as built, so it must already have its install RPATH.
            self.define("CMAKE_BUILD_WITH_INSTALL_RPATH", True),
        ]

    def install(self, spec, prefix):
        found = glob.glob(join_path(self.build_directory, "lib", "libur_adapter_cuda.so*"))
        if not found:
            raise InstallError("The build produced no libur_adapter_cuda.so")
        mkdirp(prefix.lib)
        for path in found:
            # The versioned library and its symbolic links.
            shutil.copy2(path, prefix.lib, follow_symlinks=False)
