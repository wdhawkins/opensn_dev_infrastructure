# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT

import platform

from spack.package import *

# Release archives of the statically linked reporter, by machine: (archive, sha256).
_RELEASES = {
    "0.6.22": {
        "x86_64": (
            "coveralls-linux-x86_64.tar.gz",
            "cd042b63bcb2c03fd0fd3372c040507331f5013a997828071e2ab7f9584fc7d6",
        ),
        "aarch64": (
            "coveralls-linux-aarch64.tar.gz",
            "8a421baa5412a79a2de98625c360fd7b28c1032301263189e2077dbc2698b6e9",
        ),
    },
}


class Coveralls(Package):
    """Coveralls' universal coverage reporter, which uploads OpenSn's coverage results.

    Coveralls publishes a statically linked binary for each Linux machine, so this installs
    that binary; nothing is compiled.
    """

    homepage = "https://github.com/coverallsapp/coverage-reporter"

    license("MIT")

    for _release, _archives in _RELEASES.items():
        if platform.machine() in _archives:
            _archive, _sha256 = _archives[platform.machine()]
            version(
                _release,
                sha256=_sha256,
                url="https://github.com/coverallsapp/coverage-reporter/releases/download/"
                f"v{_release}/{_archive}",
            )

    def install(self, spec, prefix):
        # The archive holds only the executable.
        mkdirp(prefix.bin)
        install("coveralls", prefix.bin)
        set_executable(join_path(prefix.bin, "coveralls"))
