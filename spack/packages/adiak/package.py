# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import functools

from spack_repo.builtin.packages.adiak.package import Adiak as BuiltinAdiak

from spack.package import *


class Adiak(BuiltinAdiak):
    """Build Adiak without a Fortran compiler; it contains no Fortran and its CMake project
    enables only C and C++."""


def _is_unconditional_fortran(directive):
    if not isinstance(directive, functools.partial):
        raise TypeError("adiak overlay: unexpected Spack depends_on directive layout")
    return directive.keywords.get("spec") == "fortran" and directive.keywords.get("when") is None


# The builtin recipe declares depends_on("fortran", type="build") unconditionally. Directives
# cannot be removed by a subclass, so drop it from this class's own directive queue.
Adiak._directives_to_be_executed["depends_on"] = [
    directive
    for directive in Adiak._directives_to_be_executed["depends_on"]
    if not _is_unconditional_fortran(directive)
]
