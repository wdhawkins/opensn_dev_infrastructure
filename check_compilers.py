#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT
"""Check the compilers of a concretized Spack environment.

Usage: check_compilers.py SPACK_LOCK PROVIDERS FORTRAN

Fails unless every C, C++, and Fortran compiler in SPACK_LOCK is one of the comma-separated
PROVIDERS (Spack package names). FORTRAN is 1 when any package may depend on a Fortran
compiler, 0 when none may, or the comma-separated names of the only packages that may.
Spack offers every compiler installed in its store to every environment, so this catches a
package built with a compiler that its environment did not ask for.
"""

import json
import sys


def unexpected(lock, providers, fortran):
    """Return the unexpected compiler edges. ``fortran`` is True, False, or a set of names."""
    specs = json.loads(lock)["concrete_specs"]
    found = set()
    for spec in specs.values():
        for dep in spec.get("dependencies", []):
            virtuals = set(dep.get("parameters", {}).get("virtuals", []))
            provider = specs[dep["hash"]]["name"]
            allowed = fortran if isinstance(fortran, bool) else spec["name"] in fortran
            if ("fortran" in virtuals and not allowed
                    or virtuals & {"c", "cxx", "fortran"} and provider not in providers):
                found.add(f"{spec['name']} -> {provider} ({','.join(sorted(virtuals))})")
    return sorted(found)


def main():
    path, providers = sys.argv[1], set(sys.argv[2].split(","))
    fortran = {"0": False, "1": True}.get(sys.argv[3], set(sys.argv[3].split(",")))
    with open(path) as stream:
        found = unexpected(stream.read(), providers, fortran)
    if found:
        sys.exit(f"{path}: unexpected compilers:\n  " + "\n  ".join(found))


if __name__ == "__main__":
    main()
