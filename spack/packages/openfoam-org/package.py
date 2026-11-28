# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import os

from spack_repo.builtin.packages.openfoam.package import rewrite_environ_files, write_environ
from spack_repo.builtin.packages.openfoam_org.package import OpenfoamOrg as BuiltinOpenfoamOrg

from spack.package import *


class OpenfoamOrg(BuiltinOpenfoamOrg):
    """Add OpenFOAM Foundation releases 13 and 14, and build their Scotch decomposition.

    The builtin recipe copies ``assets/bin/foamEtcFile`` from the directory of the package that
    is being built, so this overlay carries an unchanged copy of that file.
    """

    version("14", sha256="f9eaa89b1f1986ff8b7ce04cf5aaf11ceeeb05bd0c4e4fc3d4bfd199d56f82e9")
    version("13", sha256="9969d7f09411d72450855f855f2f37760ff147e3f137fd7063ce6bc26d629632")

    def _scotch_type_selects_build(self):
        allwmake = join_path("src", "parallel", "decompose", "scotch", "Allwmake")
        with open(allwmake) as stream:
            return "SCOTCH_TYPE" in stream.read()

    def patch(self):
        super().patch()
        # The builtin patch sets SCOTCH_TYPE=none. Releases whose Allwmake reads SCOTCH_TYPE then
        # build only the dummy scotch and ptscotch libraries, and decomposePar fails.
        if "+scotch" in self.spec and self._scotch_type_selects_build():
            rewrite_environ_files(
                {"SCOTCH_TYPE": "system"},
                posix=join_path("etc", "bashrc"),
                cshell=join_path("etc", "cshrc"),
            )

    def configure(self, spec, prefix):
        super().configure(spec, prefix)
        if "+scotch" not in spec or not self._scotch_type_selects_build():
            return
        # Make/options searches SCOTCH_ARCH_PATH/lib and, without these, /usr/include/scotch.
        # Spack's Scotch installs its libraries in lib64 on some systems.
        scotch = spec["scotch"].prefix
        lib = scotch.lib64 if os.path.isdir(scotch.lib64) else scotch.lib
        config = dict(self.etc_config["scotch"])
        for name in ("SCOTCH", "PTSCOTCH"):
            config[f"{name}_INCLUDE_DIR"] = scotch.include
            config[f"{name}_LIB_DIR"] = lib
        write_environ(
            config,
            posix=join_path("etc", "config.sh", "scotch"),
            cshell=join_path("etc", "config.csh", "scotch"),
        )
