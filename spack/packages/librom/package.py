# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT

from spack.package import *


class Librom(CMakePackage):
    """libROM, LLNL's library for reduced-order models, as OpenSnApp's ROM application uses it.

    This replaces the builtin recipe, which builds an old Autotools layout. The v1.0.0 tag (2021)
    predates the API that OpenSnApp uses, so the version is a dated commit of the development
    branch, whose CMake project version is still 1.0.0. ScaLAPACK is the reference
    implementation: libROM's own MKL search is disabled.
    """

    homepage = "https://www.librom.net"
    git = "https://github.com/LLNL/libROM.git"

    license("Apache-2.0 OR MIT")

    version("2026.05.14", commit="4de362064727a0c00167c2914af9e89f7f127888")

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    # libROM's ScaLAPACK wrapper is Fortran, and it links MPI's Fortran bindings.
    depends_on("fortran", type="build")
    depends_on("cmake@3.12:", type="build")
    depends_on("mpi")
    depends_on("blas")
    depends_on("lapack")
    depends_on("scalapack")
    depends_on("hdf5")
    depends_on("zlib-api")

    def cmake_args(self):
        spec = self.spec
        vendor = "Intel10_64lp_seq" if spec["blas"].name == "intel-oneapi-mkl" else "All"
        return [
            self.define("BUILD_STATIC", False),
            self.define("USE_MFEM", False),
            self.define("ENABLE_EXAMPLES", False),
            self.define("ENABLE_TESTS", False),
            self.define("ENABLE_DOCS", False),
            self.define("BLA_VENDOR", vendor),
            self.define("BLAS_LIBRARIES", spec["blas"].libs.joined(";")),
            self.define("LAPACK_LIBRARIES", spec["lapack"].libs.joined(";")),
            self.define("ScaLAPACK_LIBRARY", spec["scalapack"].libs.joined(";")),
            self.define("MPI_C_COMPILER", spec["mpi"].mpicc),
            self.define("MPI_CXX_COMPILER", spec["mpi"].mpicxx),
            self.define("MPI_Fortran_COMPILER", spec["mpi"].mpifc),
            self.define("HDF5_ROOT", spec["hdf5"].prefix),
            self.define("CMAKE_DISABLE_FIND_PACKAGE_MKL", True),
        ]
