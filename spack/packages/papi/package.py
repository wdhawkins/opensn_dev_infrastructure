# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import functools

from spack_repo.builtin.packages.papi.package import Papi as BuiltinPapi

from spack.package import *


class Papi(BuiltinPapi):
    """Build PAPI without a Fortran compiler or its Fortran bindings."""

    # The builtin recipe runs autoreconf for oneAPI builds without declaring the tools it runs, so
    # the build used whatever the system provided, and failed where automake is not installed.
    depends_on("autoconf", type="build", when="@6.0.0: %oneapi")
    depends_on("automake", type="build", when="@6.0.0: %oneapi")
    depends_on("libtool", type="build", when="@6.0.0: %oneapi")
    depends_on("m4", type="build", when="@6.0.0: %oneapi")

    def configure_args(self):
        # Without --disable-fortran, configure finds Spack's gfortran wrapper on PATH, and the
        # build compiles Fortran test utilities that the wrapper then refuses to compile.
        return super().configure_args() + ["--disable-fortran"]


def _is_unconditional_fortran(directive):
    if not isinstance(directive, functools.partial):
        raise TypeError("papi overlay: unexpected Spack depends_on directive layout")
    return directive.keywords.get("spec") == "fortran" and directive.keywords.get("when") is None


# The builtin recipe declares depends_on("fortran", type="build") unconditionally. Directives
# cannot be removed by a subclass, so drop it from this class's own directive queue.
Papi._directives_to_be_executed["depends_on"] = [
    directive
    for directive in Papi._directives_to_be_executed["depends_on"]
    if not _is_unconditional_fortran(directive)
]
