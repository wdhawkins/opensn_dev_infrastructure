# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.packages.openmc.package import Openmc as BuiltinOpenmc

from spack.package import *


class Openmc(BuiltinOpenmc):
    """Add OpenMC 0.16.0."""

    version(
        "0.16.0",
        commit="617d35a5063c57796b43428bc401e627d2011046",
        submodules=True,
        get_full_repo=True,
    )

    # OpenMC writes PNG plots when CMake finds libpng. Without this dependency CMake could link
    # the system libpng from outside the Spack build.
    depends_on("libpng", when="@0.16.0:")
