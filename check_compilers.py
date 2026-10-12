#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT
"""Check the compilers of a concretized Spack environment.

Usage: check_compilers.py SPACK_LOCK PROVIDERS FORTRAN

Fails unless every C, C++, and Fortran compiler in SPACK_LOCK is one of the comma-separated
PROVIDERS (Spack package names) and, when FORTRAN is 0, nothing depends on a Fortran compiler.
Spack offers every compiler installed in its store to every environment, so this catches a
package built with a compiler that its environment did not ask for.
"""

import json
import sys


def unexpected(lock, providers, fortran):
    specs = json.loads(lock)["concrete_specs"]
    found = set()
    for spec in specs.values():
        for dep in spec.get("dependencies", []):
            virtuals = set(dep.get("parameters", {}).get("virtuals", []))
            provider = specs[dep["hash"]]["name"]
            if ("fortran" in virtuals and not fortran
                    or virtuals & {"c", "cxx", "fortran"} and provider not in providers):
                found.add(f"{spec['name']} -> {provider} ({','.join(sorted(virtuals))})")
    return sorted(found)


def main():
    path, providers, fortran = sys.argv[1], set(sys.argv[2].split(",")), sys.argv[3] == "1"
    with open(path) as stream:
        found = unexpected(stream.read(), providers, fortran)
    if found:
        sys.exit(f"{path}: unexpected compilers:\n  " + "\n  ".join(found))


if __name__ == "__main__":
    main()
