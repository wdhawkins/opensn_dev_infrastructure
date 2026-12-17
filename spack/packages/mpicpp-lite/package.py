# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT

from spack.package import *


class MpicppLite(CMakePackage):
    """Header-only MPI C++ wrappers used by OpenSn."""

    homepage = "https://github.com/andrsd/mpicpp-lite"
    git = "https://github.com/andrsd/mpicpp-lite.git"
    url = "https://github.com/andrsd/mpicpp-lite/archive/refs/tags/v3.1.4.tar.gz"

    version("3.1.4", sha256="ffd9bc919373b38c5ee63d6b06c72cc64a82688f2a6edbb4be025b2e5c4d3810")
    version("3.1.3", sha256="d202f456865f68e9eed8efdfb57794de3dfc49f7991e6c356e029b66987c6a44")
    version("3.1.0", sha256="d11e4b1b4fbb8d703a6cb5587b599e3d2a1633c7a488b906e9eb6ca9f1761253")
    version("2.7.1", sha256="d2833fb61486215c0fbb2bff76354bfeadc516d59daef88f4dcaba151c06256d")

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("cmake@3.12:", type="build")
    depends_on("mpi")
