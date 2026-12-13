# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import functools

from spack_repo.builtin.packages.slepc.package import Slepc as BuiltinSlepc

from spack.package import *


class Slepc(BuiltinSlepc):
    """Build SLEPc without a Fortran compiler. SLEPc's configure takes its compilers from PETSc's
    configuration, and PETSc is built without Fortran."""


def _is_unconditional_fortran(directive):
    if not isinstance(directive, functools.partial):
        raise TypeError("slepc overlay: unexpected Spack depends_on directive layout")
    return directive.keywords.get("spec") == "fortran" and directive.keywords.get("when") is None


# The builtin recipe declares depends_on("fortran", type="build") unconditionally. Directives
# cannot be removed by a subclass, so drop it from this class's own directive queue.
Slepc._directives_to_be_executed["depends_on"] = [
    directive
    for directive in Slepc._directives_to_be_executed["depends_on"]
    if not _is_unconditional_fortran(directive)
]
