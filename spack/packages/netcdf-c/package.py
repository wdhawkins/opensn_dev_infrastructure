# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# Spack finds a package's builders in its module, so the overlay provides the builtin ones.
from spack_repo.builtin.packages.netcdf_c.package import (  # noqa: F401
    AutotoolsBuilder,
    CMakeBuilder,
)
from spack_repo.builtin.packages.netcdf_c.package import NetcdfC as BuiltinNetcdfC

from spack.package import *


class NetcdfC(BuiltinNetcdfC):
    """Free the extended-attribute buffers that the DAOS check allocates on every file open.

    netcdf-c 4.10 checks whether each HDF5 file it opens is a DAOS container. The check allocates
    the file's extended-attribute names and values and never frees them, so every open of an
    HDF5-based file with extended attributes (an SELinux label is enough) leaks, which fails
    OpenSn's sanitizer runs of Exodus inputs read through VTK. The patch is the library part of
    upstream PR 3475, which is not in a release yet (4.10.1 still leaks).
    """

    patch("isdaoscontainer-free.patch", when="@4.10.0")
