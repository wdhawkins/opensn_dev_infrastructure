# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import functools

from spack_repo.builtin.packages.vtk.package import Vtk as BuiltinVtk

from spack.package import *


class Vtk(BuiltinVtk):
    """Build VTK against HDF5 2.

    The builtin recipe limits netcdf-c to 4.9.2, which does not compile against HDF5 2. netcdf-c
    4.10.0 is the first release that supports HDF5 2, so with HDF5 2 VTK uses netcdf-c 4.10.0 or
    later. With HDF5 1, the builtin limit applies.

    VTK's HDF5 module requires HDF5_IS_PARALLEL. CMake's FindHDF5 sets it from the
    HDF5_ENABLE_PARALLEL of an HDF5 1 package configuration, but HDF5 2 sets
    HDF5_PROVIDES_PARALLEL instead, so the recipe passes it.

    With OSMesa the builtin recipe turns X off, and VTK 9.7 then defaults to Wayland render
    windows on Linux, which require Wayland. An OSMesa build renders offscreen, so it turns
    Wayland off.
    """

    for _when in ("io=exodusii", "io=netcdf ~mpi", "io=netcdf +mpi"):
        _mpi = "~mpi" if _when.endswith("~mpi") else "+mpi" if _when.endswith("+mpi") else ""
        depends_on(f"netcdf-c@:4.9.2{_mpi}", when=f"{_when} ^hdf5@:1")
        depends_on(f"netcdf-c@4.10.0:{_mpi}", when=f"{_when} ^hdf5@2:")
    del _when, _mpi

    def cmake_args(self):
        args = super().cmake_args()
        if self.spec.satisfies("^hdf5@2:"):
            args.append(self.define("HDF5_IS_PARALLEL", self.spec["hdf5"].satisfies("+mpi")))
        if self.spec.satisfies("^[virtuals=gl] osmesa"):
            args.append(self.define("VTK_USE_Wayland", False))
        return args


def _is_netcdf_limit(directive):
    if not isinstance(directive, functools.partial):
        raise TypeError("vtk overlay: unexpected Spack depends_on directive layout")
    spec = directive.keywords.get("spec") or (directive.args[0] if directive.args else "")
    return str(spec).startswith("netcdf-c@:4.9.2") and "^hdf5" not in str(
        directive.keywords.get("when") or ""
    )


# The builtin recipe declares the netcdf-c limits unconditionally. Directives cannot be removed by
# a subclass, so drop them from this class's own directive queue; the conditional ones above
# replace them.
Vtk._directives_to_be_executed["depends_on"] = [
    directive
    for directive in Vtk._directives_to_be_executed["depends_on"]
    if not _is_netcdf_limit(directive)
]
