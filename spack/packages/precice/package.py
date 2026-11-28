# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import functools

from spack_repo.builtin.packages.precice.package import Precice as BuiltinPrecice

from spack.package import *


class Precice(BuiltinPrecice):
    """Build preCICE without a Fortran compiler, and zero data that a rank does not receive.

    preCICE's intrinsic Fortran bindings are C++ functions with Fortran name mangling, so the
    library contains no Fortran.
    """

    # PointToPointCommunication::receive returns before zeroing its buffer on a rank that has
    # vertices but no communication partners, and the coupling scheme passes an uninitialized
    # buffer. With a conservative write mapping, a receiving rank none of whose vertices is the
    # nearest neighbor of a sending vertex then reads uninitialized memory instead of zero.
    # Every 3.x release through 3.5.0 has the early return; the patch is checked against 3.5.0.
    patch("zero-receive-buffer.patch", when="@3.5.0")


def _is_unconditional_fortran(directive):
    if not isinstance(directive, functools.partial):
        raise TypeError("precice overlay: unexpected Spack depends_on directive layout")
    return directive.keywords.get("spec") == "fortran" and directive.keywords.get("when") is None


# The builtin recipe declares depends_on("fortran", type="build") unconditionally. Directives
# cannot be removed by a subclass, so drop it from this class's own directive queue.
Precice._directives_to_be_executed["depends_on"] = [
    directive
    for directive in Precice._directives_to_be_executed["depends_on"]
    if not _is_unconditional_fortran(directive)
]
