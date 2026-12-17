# SPDX-FileCopyrightText: 2026 The OpenSn Authors <https://open-sn.github.io/opensn/>
# SPDX-License-Identifier: MIT
import copy
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import check_compilers
import install

CONFIG = {
    "python": "3.13.17",
    "mpich": "4.3.2",
    "dependencies": copy.deepcopy(install.DEPENDENCIES),
    "compilers": [
        {"family": "gcc", "version": "16.2.0"},
        {"family": "clang", "version": "23.1.2", "gcc_toolchain": "16.2.0"},
        {"family": "oneapi", "version": "2026.2.0", "gcc_toolchain": "16.2.0"},
    ],
}


INSTALLER = "/opt/local/.spack/installer"
CHECK = f"python3 {INSTALLER}/check_compilers.py "
PINNED = f"-m pip install -c {INSTALLER}/constraints.txt"


def body(script):
    """Return the script without the section that writes this project's files into the
    installation, whose recipes would otherwise match the assertions about the script."""
    start = script.index(f"rm -rf -- {INSTALLER}\n")
    end = script.index("\n", script.index('cp -- "${BASH_SOURCE[0]}"', start))
    return script[:start] + script[end + 1:]


def generate(config):
    return body(install.generate(install.validate(copy.deepcopy(config))))


def heredoc(script, path):
    """Return the content that the generated script writes to path."""
    return script.split(f"cat > {path} <<'OPENSN_EOF'\n", 1)[1].split("OPENSN_EOF", 1)[0]


CUDA_EXTERNAL = '      - spec: "cuda@13.4.1"\n        prefix: /opt/local/gpu/cuda/13.4.1/view'


class InstallerTests(unittest.TestCase):
    def test_deployments(self):
        configs = sorted((install.PROJECT / "deployments").glob("*/config.json"))
        self.assertTrue(configs)
        for path in configs:
            with self.subTest(machine=path.parent.name):
                config = json.loads(path.read_text())
                self.assertEqual(list(config["dependencies"]), list(install.DEPENDENCIES))
                script = install.generate(install.validate(config))
                for tool in install.TOOLS:
                    release = config["dependencies"][tool]
                    self.assertIn(f"==> Installing {tool} {release}", script)
                self.assertTrue((path.parent / "STATUS.md").is_file())

    def test_selection(self):
        self.assertEqual(install.newest_majors(["16.1.0", "16.2.0", "15.3.0", "14.4.0"]),
                         ["16.2.0", "15.3.0", "14.4.0"])
        with patch.object(install, "compiler_releases",
                          return_value=["16.2.0", "15.3.0", "14.4.0"]):
            result = install.resolve_compilers([{"family": "gcc", "version": "latest-3"}])
        self.assertEqual(len(result), 3)

    def test_invalid(self):
        for change in ({"jobs": 0}, {"root": "/"}, {"cuda": False}, {"compilers": []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                install.validate(dict(CONFIG, **change))
        value = copy.deepcopy(CONFIG)
        value["compilers"][1]["gcc_toolchain"] = "12.1.0"
        with self.assertRaises(ValueError):
            install.validate(value)
        reordered = copy.deepcopy(CONFIG)
        reordered["compilers"] = list(reversed(reordered["compilers"]))
        self.assertEqual(install.validate(reordered)["compilers"][0]["family"], "gcc")
        for dependencies in ({}, {"mpicpp-lite": "3.0"}):
            with self.subTest(dependencies=dependencies), self.assertRaises(ValueError):
                install.validate(dict(CONFIG, dependencies=dependencies))
        bad = copy.deepcopy(CONFIG["dependencies"])
        bad["mpicpp-lite"] = "2.7:3.0"
        with self.assertRaises(ValueError):
            install.validate(dict(CONFIG, dependencies=bad))
        # SLEPc's minor version must match PETSc's.
        mismatched = dict(copy.deepcopy(CONFIG["dependencies"]), slepc="3.25.2")
        with self.assertRaisesRegex(ValueError, "slepc and petsc"):
            install.validate(dict(CONFIG, dependencies=mismatched))
        compatible = copy.deepcopy(CONFIG["dependencies"])
        compatible["hdf5"] = "1.14.4-3"
        self.assertEqual(install.validate(dict(CONFIG, dependencies=compatible))["dependencies"],
                         compatible)

    def test_generated_installer(self):
        script = generate(CONFIG)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "install.sh"
            path.write_text(script)
            subprocess.run(["bash", "-n", path], check=True)
        self.assertIn("git clone --depth 1 --branch v1.2.2", script)
        self.assertIn("repo update --commit " + install.DEFAULT_PACKAGES_REF + " builtin", script)
        self.assertIn('repo remove opensn_toolchains >/dev/null 2>&1 || true', script)
        self.assertIn("root: /opt/local/.spack/store", script)
        # The shared Python and tool environments reuse their own installations on a rerun;
        # the stacks reuse only packages built with their compilers.
        self.assertNotIn("reuse: false", script)
        # Python, Doxygen, Pandoc, Coveralls, gdb, tmux, gh, and OpenMC.
        self.assertEqual(script.count("reuse: true"), 8)
        for stack in script.split("- group: compiler")[1:]:
            self.assertNotIn("reuse: true", stack.split("OPENSN_EOF")[0])
        self.assertEqual(script.count("roots: true"), 3)
        self.assertEqual(script.count("- type: local"), 3)
        self.assertEqual(script.count("- type: external"), 3)
        common = script.split("- group: compiler", 1)[0]
        self.assertIn("- python@3.13.17+shared~libxml2", common)
        self.assertIn("- cmake@3.31.12", common)
        self.assertIn("- gmake@4.4.1", common)
        self.assertNotIn("  - py-", common)
        pinned = PINNED
        self.assertIn(pinned + f" -r {INSTALLER}/python-requirements.txt", common)
        self.assertIn(pinned + f" -r {INSTALLER}/documentation-requirements.txt", common)
        self.assertIn(pinned + " --upgrade pip setuptools wheel", common)
        # Every pip install uses the constraints: the shared environment, OpenMC's Python API,
        # and each stack's upgrade of pip, setuptools, and wheel, its mpi4py, and its h5py.
        self.assertEqual(script.count(" -m pip install "), script.count(pinned))
        self.assertEqual(script.count(pinned), 3 + 1 + 3 * 3)
        self.assertIn("assert not h5py.get_config().mpi", common)
        no_docs = copy.deepcopy(CONFIG)
        no_docs["docs"] = False
        self.assertNotIn("documentation-requirements.txt",
                         generate(no_docs))
        tool_requirements = (install.PROJECT / "python-requirements.txt").read_text()
        for package in ("pybind11", "numpy", "matplotlib", "h5py", "pytest", "scipy", "meshio",
                        "pyvista", "vtk", "pandas", "uncertainties", "endf", "setuptools-scm"):
            self.assertIn(package, tool_requirements.splitlines())
        doc_requirements = (
            install.PROJECT / "documentation-requirements.txt"
        ).read_text().splitlines()
        for package in ("Sphinx", "sphinx_design", "sphinx-rtd-theme",
                        "sphinxcontrib-bibtex", "nbsphinx", "ipython", "nbconvert",
                        "nbformat", "breathe", "exhale"):
            self.assertIn(package, doc_requirements)
        self.assertIn("flock -n 9 ||", script)
        self.assertEqual(script.count("install --only-concrete intel-oneapi-mkl"), 3)
        self.assertEqual(script.count("install --only-concrete intel-oneapi-compilers"), 1)
        mkl = script.index("install --only-concrete intel-oneapi-mkl")
        self.assertLess(script.index("concretize -f", script.index("Concretizing gcc 16.2.0")), mkl)
        self.assertLess(mkl, script.index("==> Installing gcc 16.2.0"))
        self.assertIn("config:build_stage:[/tmp/opensn-toolchains/spack-stage]", script)
        # gc runs outside an environment, so the user scope must name the store.
        self.assertIn("config --scope user add config:install_tree:root:/opt/local/.spack/store",
                      script)
        self.assertLess(script.index("config:install_tree:root:"),
                        script.index("Concretizing gcc 16.2.0"))
        self.assertIn("- doxygen@1.18.0", script)
        self.assertIn("- pandoc@3.13", script)
        self.assertIn("/opt/local/tools/doxygen/1.18.0/view", script)
        self.assertIn("/opt/local/tools/pandoc/3.13/view", script)
        self.assertIn("doxygen --version", script)
        self.assertIn("pandoc --version", script)
        compiler = "- gcc@16.2.0 languages:=c,c++"
        self.assertIn(compiler, script)
        self.assertNotIn("opensn-develop", script)
        self.assertNotIn("opensn@", script)
        self.assertIn("mpicpp-lite@3.1.4 %gcc@16.2.0 ^mpich@4.3.2", script)
        self.assertIn("precice@3.5.0 %gcc@16.2.0 ^mpich@4.3.2", script)
        self.assertNotIn("librom@", script)
        self.assertNotIn("openfoam-org@", script)
        self.assertNotIn("netlib-scalapack@", script)
        self.assertIn("petsc@3.26.1+mpi+double~complex+int64", script)
        self.assertIn("^hypre@3.2.1", script)
        self.assertIn("^superlu-dist@9.2.1~fortran", script)
        self.assertIn("+hypre+superlu-dist~fortran %gcc@16.2.0", script)
        # PETSc's own build adds SLEPc with --download-slepc.
        self.assertIn("    - slepc@3.26.1~examples %gcc@16.2.0\n", script)
        self.assertIn("setenv SLEPC_DIR /opt/local/opensn/gcc/gcc-16.2.0/mpich-4.3.2/view\n",
                      heredoc(script, "/opt/local/modulefiles/opensn/gcc/16.2.0"))
        self.assertIn("^scotch@7.0.18~fortran", script)
        self.assertIn("mpich@4.3.2~fortran %gcc@16.2.0", script)
        self.assertNotIn("mpich@4.3.2+fortran", script)
        self.assertNotIn("gfortran", script)
        self.assertNotIn("+flang", script)
        self.assertNotIn("^intel-oneapi-mkl", script)
        self.assertNotIn("^openblas", script)
        self.assertEqual(script.count('require: "@2026.2.0"'), 3)
        self.assertEqual(script.count('require: "@0.3.34~fortran"'), 3)
        self.assertEqual(script.count('- spec: "^[virtuals=blas,lapack] intel-oneapi-mkl"\n'
                                      '        when: "target=x86_64:"'), 9)
        self.assertIn("- group: compiler", script)
        self.assertIn("- group: stack", script)
        self.assertIn("needs: [compiler]", script)
        self.assertIn("group: compiler", script)
        self.assertIn("group: stack", script)
        self.assertIn("Concretizing gcc 16.2.0 / MPICH 4.3.2", script)
        self.assertIn("/opt/local/compilers/gcc/16.2.0/view", script)
        self.assertIn("llvm@23.1.2+clang+lld+lldb~flang", script)
        self.assertIn("%llvm@23.1.2", script)
        self.assertIn("%intel-oneapi-compilers@2026.2.0", script)
        self.assertEqual(script.count("- group: bootstrap"), 2)
        self.assertEqual(script.count("needs: [bootstrap]"), 2)
        # The stacks' only externals are the shared Python, CMake, and GNU Make.
        self.assertEqual(script.count("      externals:\n"), 9)
        self.assertNotIn("languages='c,c++'", script)
        self.assertEqual(script.count('spec: "python@3.13.17+shared~libxml2"'), 3)
        self.assertEqual(script.count('spec: "cmake@3.31.12"'), 3)
        self.assertEqual(script.count('spec: "gmake@4.4.1"'), 3)
        self.assertEqual(script.count('require: "~llvm"'), 3)
        self.assertNotIn("llvm-amdgpu", script)
        self.assertIn('- "%gcc@16.2.0"', script)
        self.assertIn('- "%llvm@23.1.2"', script)
        # Clang and oneAPI build with the GCC in the store, not an external at its view, and
        # system compilers are detected only in /usr/bin, never from the caller's PATH.
        self.assertNotIn("prefix: /opt/local/compilers/", script)
        self.assertNotIn("extra_attributes", script)
        self.assertEqual(script.count("compiler find"), 1)
        self.assertIn('"$spack" compiler find --scope user /usr/bin', script)
        self.assertLess(script.index("compiler find"), script.index("concretize"))
        self.assertIn("Missing GCC bootstrap view: /opt/local/compilers/gcc/16.2.0/view", script)
        clang = script[script.index("- group: bootstrap", script.index("llvm@23.1.2") - 300):]
        self.assertIn("- gcc@16.2.0 languages:=c,c++", clang)
        self.assertLess(clang.index("- group: bootstrap"), clang.index("- group: compiler"))
        self.assertLess(clang.index("- group: compiler"), clang.index("- group: stack"))
        self.assertEqual(script.count("compiler_mixing: false"), 3)
        # Compiler views hold only the compiler, not its dependencies.
        self.assertEqual(script.count("      group: compiler\n      link: roots\n"), 3)
        # Only the compiler groups built by the bootstrap GCC may reuse its binutils.
        self.assertEqual(script.count("needs: [bootstrap]\n    override:\n      concretizer:\n"
                                      "        compiler_mixing: [binutils]\n"), 2)
        self.assertNotIn("compiler_mixing: [superlu-dist]", script)
        self.assertNotIn("^python", script)
        self.assertNotIn("py-mpi4py", script)
        self.assertIn("MPI4PY_BUILD_MPICC=/opt/local/opensn/gcc/", script)
        self.assertIn("--no-binary=mpi4py mpi4py", script)
        self.assertIn("opensn-common.pth", script)
        self.assertIn("from mpi4py import MPI", script)
        self.assertNotIn("spack load", script)
        self.assertIn("external find --scope user --tag build-tools", script)
        self.assertIn("--exclude cmake --exclude gmake --exclude python", script)
        self.assertIn("--exclude 'py-.*' --exclude perl", script)
        self.assertIn("config --scope user remove packages:perl", script)
        self.assertIn("--exclude curl", script)
        self.assertIn("config --scope user remove packages:curl", script)
        # Older distributions' Ninja cannot read current LLVM build files. Their M4 and Flex fail
        # on current grammars, such as Doxygen's, so system M4, Flex, and Bison must be at least
        # versions known to build every package.
        self.assertIn("--exclude ninja", script)
        for tool, minimum in (("m4", "1.4.19"), ("flex", "2.6.4"), ("bison", "3.7.4")):
            self.assertNotIn(f"--exclude {tool}", script)
            self.assertIn(f"config --scope user add 'packages:{tool}:require:\"@{minimum}:\"'\n",
                          script)
        for tool in ("m4", "flex", "bison", "ninja"):
            self.assertIn(f"config --scope user remove packages:{tool}\n", script)
        # The requirements follow detection, which would otherwise not see them.
        self.assertLess(script.index("external find"), script.index("packages:m4:require"))
        self.assertNotIn("external find --all", script)
        self.assertEqual(script.count("env view regenerate"), 11)
        self.assertNotIn("externals::", script)
        # Each environment requires its C and C++ compilers and checks them after concretizing;
        # the stacks also reject any Fortran compiler.
        check = CHECK
        self.assertEqual(script.count("concretize -f\n" + check), 11)
        for env, providers, fortran in (
                ("python-3.13.17", "gcc", 1), ("doxygen-1.18.0", "gcc", 1),
                ("pandoc-3.13", "gcc", 1), ("coveralls-0.6.22", "gcc", 1),
                ("gdb-18.1", "gcc", 1), ("tmux-3.6a", "gcc", 1), ("gh-2.96.0", "gcc", 1),
                ("gcc-16.2.0-mpich-4.3.2", "gcc", 0),
                ("clang-23.1.2-mpich-4.3.2", "gcc,llvm", 0),
                ("oneapi-2026.2.0-mpich-4.3.2", "gcc,intel-oneapi-compilers", 0)):
            with self.subTest(env=env):
                self.assertIn(f"{check}/opt/local/.spack/environments/{env}/spack.lock "
                              f"{providers} {fortran}\n", script)
                manifest = heredoc(script, f"/opt/local/.spack/environments/{env}/spack.yaml")
                for language in ("c", "cxx"):
                    self.assertIn(f"    {language}:\n      require:\n"
                                  f"      - any_of: [{providers.replace(',', ', ')}]\n",
                                  manifest)
        self.assertNotIn("+cuda", script)
        for family, release in (("gcc", "16.2.0"), ("clang", "23.1.2"), ("oneapi", "2026.2.0")):
            self.assertIn(f"cat > /opt/local/modulefiles/opensn/{family}/{release} <<", script)
        self.assertIn("cat > /opt/local/modulefiles/doxygen/1.18.0 <<", script)
        self.assertNotIn("/opt/local/modules/", script)

    def test_modules(self):
        script = generate(CONFIG)
        modules = [x.split("OPENSN_EOF", 1)[0] for x in script.split("#%Module1.0\n")[1:]]
        # Three stacks, Doxygen, Pandoc, Coveralls, gdb, tmux, gh, and OpenMC.
        self.assertEqual(len(modules), 10)
        for module in modules:
            preamble = "\n".join(f"proc {x} {{args}} {{}}" for x in
                                 ["module-whatis", "conflict", "setenv", "prepend-path"])
            subprocess.run(["tclsh"], input=preamble + "\n" + module, text=True, check=True)
            self.assertNotIn(".spack", module)
        stack_modules = [module for module in modules if "module-whatis \"OpenSn " in module
                         and "development tool" not in module]
        self.assertEqual(len(stack_modules), 3)
        for module in stack_modules:
            self.assertIn("setenv VIRTUAL_ENV", module)
            self.assertNotIn("setenv FC", module)
            self.assertNotIn("setenv F77", module)
            self.assertNotIn("setenv MPIFC", module)
            self.assertIn("/venv/bin/python", module)
            self.assertIn("setenv pybind11_DIR", module)
            self.assertIn("/opt/local/compilers/", module)
            self.assertIn("/opt/local/python/python-3.13.17/bin", module)
            self.assertIn("prepend-path LD_PRELOAD", module)
            self.assertIn("setenv HIPFLAGS --gcc-toolchain=/opt/local/compilers/gcc/16.2.0/view",
                          module)
            self.assertIn("setenv CLANG_FORMAT /opt/local/python/common-3.13.17/bin/clang-format",
                          module)
            self.assertIn("prepend-path JUPYTER_PATH "
                          "/opt/local/python/common-3.13.17/share/jupyter", module)
            self.assertRegex(module, r'setenv SPHINXBUILD "/opt/local/opensn/\S+/venv/bin/python '
                                     r'-m sphinx"')
            self.assertIn("/lib64/libstdc++.so.6", module)
            self.assertIn("prepend-path PKG_CONFIG_PATH /opt/local/opensn/", module)
        doxygen = next(module for module in modules if "development tool doxygen" in module)
        self.assertIn("setenv DOXYGEN_ROOT /opt/local/tools/doxygen/1.18.0/view", doxygen)
        self.assertIn("prepend-path PATH /opt/local/tools/doxygen/1.18.0/view/bin", doxygen)
        pandoc = next(module for module in modules if "development tool pandoc" in module)
        self.assertIn("setenv PANDOC_ROOT /opt/local/tools/pandoc/3.13/view", pandoc)
        self.assertIn("prepend-path PATH /opt/local/tools/pandoc/3.13/view/bin", pandoc)
        oneapi = next(module for module in stack_modules if "OpenSn oneapi" in module)
        self.assertIn("/compiler/latest/bin/icx", oneapi)
        self.assertIn("/compiler/latest/bin/icpx", oneapi)
        root = "/opt/local/compilers/oneapi/2026.2.0/view/compiler/latest"
        self.assertIn(f"setenv CMPLR_ROOT {root}", oneapi)
        self.assertIn(f"prepend-path LD_LIBRARY_PATH {root}/lib", oneapi)
        self.assertIn(f"prepend-path OCL_ICD_FILENAMES {root}/lib/libintelocl.so", oneapi)
        for module in stack_modules:
            if module is not oneapi:
                self.assertNotIn("CMPLR_ROOT", module)

    def test_gpu_toolkits_are_independent_environments(self):
        script = generate(CONFIG)
        self.assertNotIn("cuda@", script)
        self.assertNotIn("hip@", script)
        config = dict(copy.deepcopy(CONFIG), gpu={"cuda": "latest", "rocm": "10.0.0"})
        with patch.object(install, "gpu_release", return_value="13.4.1") as latest:
            resolved = install.validate(config)
        latest.assert_called_once_with("cuda", install.DEFAULT_PACKAGES_REF)
        self.assertEqual(resolved["gpu"], {"cuda": "13.4.1", "rocm": "10.0.0"})
        script = body(install.generate(resolved))
        self.assertIn("  - cuda@13.4.1\n  view: /opt/local/gpu/cuda/13.4.1/view", script)
        self.assertIn("  - hip@10.0.0\n  view: /opt/local/gpu/rocm/10.0.0/view", script)
        self.assertIn('case "$(uname -m)" in x86_64|aarch64)', script)
        self.assertIn('case "$(uname -m)" in x86_64)', script)
        self.assertIn("setenv CUDAToolkit_ROOT /opt/local/gpu/cuda/13.4.1/view", script)
        self.assertIn("setenv HIPCXX /opt/local/gpu/rocm/10.0.0/view/bin/clang++", script)
        for module in ("/opt/local/modulefiles/cuda/13.4.1",
                       "/opt/local/modulefiles/rocm/10.0.0"):
            self.assertLess(script.index("--version >/dev/null"), script.index(module))
        env = script.index("environments/cuda-13.4.1/spack.yaml")
        self.assertNotIn("%", script[env:script.index("OPENSN_EOF", env)])
        self.assertLess(script.index("Installing rocm 10.0.0"),
                        script.index("Concretizing gcc 16.2.0"))
        for bad in ({"cuda": "13"}, {"opencl": "latest"}, ["cuda"]):
            with self.subTest(gpu=bad), self.assertRaises(ValueError):
                install.validate(dict(copy.deepcopy(CONFIG), gpu=bad))

    def test_gpu_release_reads_pinned_recipes(self):
        cuda = '    "13.4.1": {\n    "13.3.1": {\n    "12.9.1": {\n'
        hip = '    version("10.0.0", sha256="a")\n    version("7.14.0", sha256="b")\n'
        with patch.object(install, "read_url", return_value=cuda):
            self.assertEqual(install.gpu_release("cuda"), "13.4.1")
        with patch.object(install, "read_url", return_value=hip):
            self.assertEqual(install.gpu_release("rocm"), "10.0.0")

    def test_prune_is_opt_in(self):
        script = generate(CONFIG)
        self.assertNotIn("gc -y", script)
        script = generate(dict(copy.deepcopy(CONFIG), prune=True))
        self.assertIn("keep_stacks=' gcc-16.2.0-mpich-4.3.2 clang-23.1.2-mpich-4.3.2 "
                      "oneapi-2026.2.0-mpich-4.3.2 '", script)
        self.assertLess(script.rindex("install -j"), script.index("Pruning stacks"))
        with self.assertRaises(ValueError):
            install.validate(dict(copy.deepcopy(CONFIG), prune="yes"))

    def test_prune_removes_only_unconfigured_stacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            envs = root / ".spack/environments"
            paths = {
                "env_keep": envs / "gcc-16.2.0-mpich-4.3.2",
                "env_old_mpich": envs / "gcc-16.2.0-mpich-4.3.0",
                "env_old_gcc": envs / "gcc-13.4.0-mpich-4.3.2",
                "env_python": envs / "python-3.13.17",
                "env_unknown": envs / "custom-mpich-x",
                "stack_keep": root / "opensn/gcc/gcc-16.2.0/mpich-4.3.2",
                "stack_old_mpich": root / "opensn/gcc/gcc-16.2.0/mpich-4.3.0",
                "stack_old_gcc": root / "opensn/gcc/gcc-13.4.0/mpich-4.3.2",
                "compiler_keep": root / "compilers/gcc/16.2.0/view",
                "compiler_old": root / "compilers/gcc/13.4.0/view",
            }
            for path in paths.values():
                path.mkdir(parents=True)
            for name in ("16.2.0", "13.4.0"):
                (root / "modulefiles/opensn/gcc").mkdir(parents=True, exist_ok=True)
                (root / "modulefiles/opensn/gcc" / name).write_text("#%Module1.0\n")
            log = root / "spack.log"
            stub = root / "spack"
            stub.write_text(f'#!/bin/sh\necho "$@" > {log}\n')
            stub.chmod(0o755)
            lines = install.prune_lines(root, envs, ["gcc-16.2.0-mpich-4.3.2"], ["gcc/16.2.0"])
            script = "set -euo pipefail\n" + f"spack={stub}\n" + "\n".join(lines) + "\n"
            subprocess.run(["bash"], input=script, text=True, check=True, capture_output=True)
            for key in ("env_keep", "env_python", "env_unknown", "stack_keep", "compiler_keep"):
                self.assertTrue(paths[key].exists(), key)
            for key in ("env_old_mpich", "env_old_gcc", "stack_old_mpich", "stack_old_gcc",
                        "compiler_old"):
                self.assertFalse(paths[key].exists(), key)
            self.assertFalse((root / "opensn/gcc/gcc-13.4.0").exists())
            self.assertTrue((root / "modulefiles/opensn/gcc/16.2.0").exists())
            self.assertFalse((root / "modulefiles/opensn/gcc/13.4.0").exists())
            gc = log.read_text().split()
            self.assertEqual(gc[:3], ["gc", "-y", "-b"])
            kept = {Path(x).name for x in gc[3:] if x != "-e"}
            self.assertEqual(kept, {"gcc-16.2.0-mpich-4.3.2", "python-3.13.17",
                                    "custom-mpich-x"})

    def test_stack_modules_conflict_and_skip_hipflags_on_nvidia(self):
        script = generate(CONFIG)
        module = heredoc(script, "/opt/local/modulefiles/opensn/gcc/16.2.0")
        self.assertIn("conflict opensn/gcc opensn/gcc-cuda opensn/clang opensn/oneapi", module)
        preamble = "\n".join(f"proc {x} {{args}} {{}}"
                             for x in ["module-whatis", "conflict", "prepend-path"])
        preamble += "\nproc setenv {name args} { puts $name }"
        for platform, expected in ((None, True), ("amd", True), ("nvidia", False)):
            with self.subTest(platform=platform):
                env = {k: v for k, v in os.environ.items() if k != "HIP_PLATFORM"}
                if platform:
                    env["HIP_PLATFORM"] = platform
                result = subprocess.run(["tclsh"], input=preamble + "\n" + module, text=True,
                                        check=True, capture_output=True, env=env)
                self.assertEqual("HIPFLAGS" in result.stdout.split(), expected)

    def cuda_config(self, **entry):
        config = copy.deepcopy(CONFIG)
        config["gpu"] = {"cuda": "13.4.1"}
        config["compilers"].insert(0, dict({"family": "gcc", "version": "16.2.0",
                                            "cuda_arch": "89",
                                            "dependencies": {"hypre": "3.2.0"}}, **entry))
        return config

    def test_cuda_stack(self):
        resolved = install.validate(self.cuda_config())
        self.assertEqual([(x["family"], "cuda" in x) for x in resolved["compilers"]],
                         [("gcc", False), ("clang", False), ("oneapi", False), ("gcc", True)])
        self.assertEqual(resolved["compilers"][0]["dependencies"]["hypre"], "3.2.1")
        self.assertEqual(resolved["compilers"][-1]["dependencies"]["hypre"], "3.2.0")
        script = body(install.generate(resolved))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "install.sh"
            path.write_text(script)
            subprocess.run(["bash", "-n", path], check=True)
        env = "/opt/local/.spack/environments/gcc-16.2.0-cuda-13.4.1-mpich-4.3.2/spack.yaml"
        start = script.index(f"cat > {env}")
        manifest = script[start:script.index("OPENSN_EOF", script.index("\n", start) + 1)]
        self.assertIn("    - gcc@16.2.0 languages:=c,c++", manifest)
        self.assertIn("mpich@4.3.2~fortran+cuda cuda_arch=89 %gcc@16.2.0 ^cuda@13.4.1 "
                      "^libfabric+cuda_dlopen\n", manifest)
        self.assertIn("caliper@2.15.0+mpi~gotcha~kokkos+cuda cuda_arch=89 %gcc@16.2.0", manifest)
        self.assertIn("+hypre+superlu-dist~fortran+cuda cuda_arch=89 %gcc@16.2.0", manifest)
        self.assertIn("^hypre@3.2.0+cuda cuda_arch=89", manifest)
        self.assertIn("^superlu-dist@9.2.1~fortran+cuda cuda_arch=89", manifest)
        self.assertIn(CUDA_EXTERNAL, manifest)
        # The compiler view belongs to the GCC stack; the CUDA stack has only its own view.
        self.assertNotIn("/opt/local/compilers/gcc/16.2.0/view\n      group: compiler", manifest)
        self.assertIn("root: /opt/local/opensn/gcc/gcc-16.2.0/cuda-13.4.1-mpich-4.3.2/view",
                      manifest)
        self.assertLess(script.index("==> Installing gcc 16.2.0 / MPICH 4.3.2"),
                        script.index("==> Installing gcc 16.2.0 / CUDA 13.4.1 / MPICH 4.3.2"))
        self.assertLess(script.rindex('case "$(uname -m)" in x86_64|aarch64)'), start)
        cuda_section = script[start:]
        self.assertEqual(script.count("--with-cuda"), 1)
        self.assertIn("assert '\"'\"'--with-cuda'\"'\"' in MPI.Get_library_version()",
                      cuda_section)
        plain = script[:script.index("Concretizing clang")]
        self.assertNotIn("+cuda", plain)
        module = heredoc(script, "/opt/local/modulefiles/opensn/gcc-cuda/16.2.0")
        self.assertIn("setenv CUDA_HOME /opt/local/gpu/cuda/13.4.1/view", module)
        self.assertIn("setenv CUDAARCHS 89", module)
        self.assertIn("setenv OPENSN_STACK "
                      "/opt/local/opensn/gcc/gcc-16.2.0/cuda-13.4.1-mpich-4.3.2/view", module)
        self.assertIn("setenv CC /opt/local/compilers/gcc/16.2.0/view/bin/gcc", module)
        preamble = "\n".join(f"proc {x} {{args}} {{}}"
                             for x in ["module-whatis", "conflict", "setenv", "prepend-path"])
        subprocess.run(["tclsh"], input=preamble + "\n" + module, text=True, check=True)
        multi = install.validate(self.cuda_config(cuda_arch="80,90a"))
        self.assertIn("setenv CUDAARCHS 80;90a", body(install.generate(multi)))

    def test_cuda_stack_latest_gcc(self):
        config = self.cuda_config(version="latest")
        config["compilers"].insert(1, {"family": "gcc", "version": "15.3.0"})
        cuda = [x for x in install.validate(config)["compilers"] if "cuda" in x]
        self.assertEqual([x["version"] for x in cuda], ["16.2.0"])

    def test_cuda_stack_invalid(self):
        no_gpu = self.cuda_config()
        del no_gpu["gpu"]
        cases = [no_gpu, self.cuda_config(cuda_arch="sm_89"), self.cuda_config(cuda_arch=89),
                 self.cuda_config(version="15.3.0"), self.cuda_config(family="clang"),
                 self.cuda_config(dependencies={"kokkos": "4.0.0"})]
        for config in cases:
            with self.subTest(config=config["compilers"][0]), self.assertRaises(ValueError):
                install.validate(config)

    def test_hip_nvidia(self):
        config = dict(copy.deepcopy(CONFIG), gpu={"hip_nvidia": "7.1.1", "cuda": "13.4.1"})
        script = generate(config)
        self.assertIn("  - hip@7.1.1~rocm+cuda ^cuda@13.4.1\n"
                      "  view: /opt/local/gpu/hip-nvidia/7.1.1/view", script)
        self.assertIn(CUDA_EXTERNAL, script)
        self.assertLess(script.index("Installing cuda 13.4.1"),
                        script.index("Installing hip-nvidia 7.1.1"))
        module = heredoc(script, "/opt/local/modulefiles/hip-nvidia/7.1.1")
        for line in ("setenv HIP_PLATFORM nvidia", "setenv HIP_COMPILER nvcc",
                     "unsetenv HIPFLAGS", "setenv HIP_PATH /opt/local/gpu/hip-nvidia/7.1.1/view"):
            self.assertIn(line, module)
        with self.assertRaises(ValueError):
            install.validate(dict(copy.deepcopy(CONFIG), gpu={"hip_nvidia": "7.1.1"}))
        with patch.object(install, "gpu_release", return_value="10.0.0") as latest:
            resolved = install.validate(dict(copy.deepcopy(CONFIG),
                                             gpu={"cuda": "13.4.1", "hip_nvidia": "latest"}))
        latest.assert_called_once_with("rocm", install.DEFAULT_PACKAGES_REF)
        self.assertEqual(resolved["gpu"]["hip_nvidia"], "10.0.0")

    def test_sycl_cuda_adapter(self):
        env = "/opt/local/.spack/environments/ur-adapter-cuda-oneapi-2026.2.0"
        view = "/opt/local/compilers/oneapi/2026.2.0/ur-adapter-cuda/view"
        runtime = "/opt/local/compilers/oneapi/2026.2.0/view/compiler/latest"
        umf = ("prepend-path LD_LIBRARY_PATH "
               "/opt/local/compilers/oneapi/2026.2.0/view/umf/latest/lib")
        oneapi_module = "/opt/local/modulefiles/opensn/oneapi/2026.2.0"
        # Without gpu.cuda there is no adapter, but the oneAPI module still adds Intel's UMF.
        script = generate(CONFIG)
        self.assertNotIn("ur-adapter-cuda", script)
        self.assertIn(umf, heredoc(script, oneapi_module))
        script = generate(dict(copy.deepcopy(CONFIG), gpu={"cuda": "13.4.1"}))
        manifest = heredoc(script, f"{env}/spack.yaml")
        # The oneAPI stack's GCC toolchain builds it against the configured CUDA toolkit.
        self.assertIn("  specs:\n  - ur-adapter-cuda@7.2.0 %gcc@16.2.0\n", manifest)
        self.assertIn(f"      root: {view}\n      link: roots\n", manifest)
        self.assertIn("    cuda:\n      buildable: false\n      externals:\n" + CUDA_EXTERNAL,
                      manifest)
        self.assertIn(f"{CHECK}{env}/spack.lock gcc 0\n", script)
        installing = script.index("Installing the SYCL CUDA adapter 7.2.0 for oneAPI 2026.2.0")
        self.assertLess(script.index("Installing cuda 13.4.1"), installing)
        self.assertLess(script.index("Installing oneapi 2026.2.0"), installing)
        self.assertLess(installing, script.index(f"cat > {oneapi_module} <<"))
        self.assertIn(f"loader_tables=$(ur_tables {runtime}/lib/libur_loader.so.0)\n", script)
        self.assertIn(f"adapter_tables=$(ur_tables {view}/lib/libur_adapter_cuda.so.0)\n", script)
        # sycl-ls loads this adapter, whatever else the loader would find.
        self.assertIn(f"ONEAPI_DEVICE_SELECTOR='cuda:*' UR_ADAPTERS_FORCE_LOAD={view}/lib/"
                      f"libur_adapter_cuda.so.0 {runtime}/bin/sycl-ls)", script)
        module = heredoc(script, oneapi_module)
        self.assertIn(f"prepend-path LD_LIBRARY_PATH {view}/lib\n", module)
        self.assertIn(umf, module)
        self.assertNotIn(view, heredoc(script, "/opt/local/modulefiles/opensn/gcc/16.2.0"))
        # The checks fail when the adapter lacks a dispatch table that the loader requests, as
        # an adapter from another intel/llvm release does, and when an adapter in the loader's
        # directory would hide this one.
        start = script.index("ur_tables() {")
        check = script[start:script.index("\nif nvidia-smi", start)]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "nm").write_text('#!/bin/sh\ncat "$3"\n')
            (tmp / "nm").chmod(0o755)
            check = check.replace(runtime, str(tmp / "runtime")).replace(view, str(tmp / "view"))
            loader = tmp / "runtime/lib/libur_loader.so.0"
            adapter = tmp / "view/lib/libur_adapter_cuda.so.0"
            shadow = tmp / "runtime/lib/libur_adapter_cuda.so.0"
            for path in (loader, adapter):
                path.parent.mkdir(parents=True, exist_ok=True)
            loader.write_text("1 T urGetQueueProcAddrTable@@LIBUR_LOADER_0.12\n"
                              "2 T urGetQueueExpProcAddrTable@@LIBUR_LOADER_0.12\n"
                              "3 T urQueueCreate@@LIBUR_LOADER_0.12\n")
            run_env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}")
            complete = ["urGetQueueProcAddrTable", "urGetQueueExpProcAddrTable"]
            for tables, hidden, error in ((complete[:1], False, "urGetQueueExpProcAddrTable"),
                                          (complete, True, "Remove the CUDA adapter"),
                                          (complete, False, None)):
                with self.subTest(tables=tables, hidden=hidden):
                    adapter.write_text("".join(f"1 T {x}\n" for x in tables))
                    if hidden:
                        shadow.write_text("")
                    else:
                        shadow.unlink(missing_ok=True)
                    result = subprocess.run(["bash", "-c", "set -euo pipefail\n" + check],
                                            env=run_env, text=True, capture_output=True)
                    self.assertEqual(result.returncode == 0, error is None, result.stderr)
                    if error:
                        self.assertIn(error, result.stderr)
        # oneAPI releases without a known adapter are accepted only without gpu.cuda.
        compilers = [{"family": "gcc", "version": "16.2.0"},
                     {"family": "oneapi", "version": "2026.1.1", "gcc_toolchain": "16.2.0"}]
        install.validate(dict(copy.deepcopy(CONFIG), compilers=compilers))
        with self.assertRaisesRegex(ValueError, "SYCL CUDA adapter"):
            install.validate(dict(copy.deepcopy(CONFIG), compilers=compilers,
                                  gpu={"cuda": "13.4.1"}))

    def test_prune_cuda_stack_keeps_gcc_compiler(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            envs = root / ".spack/environments"
            cuda_env = envs / "gcc-16.2.0-cuda-13.4.1-mpich-4.3.2"
            cuda_stack = root / "opensn/gcc/gcc-16.2.0/cuda-13.4.1-mpich-4.3.2"
            plain_stack = root / "opensn/gcc/gcc-16.2.0/mpich-4.3.2"
            compiler = root / "compilers/gcc/16.2.0/view"
            for path in (cuda_env, envs / "gcc-16.2.0-mpich-4.3.2", cuda_stack, plain_stack,
                         compiler):
                path.mkdir(parents=True)
            modules = root / "modulefiles/opensn"
            for module in ("gcc/16.2.0", "gcc-cuda/16.2.0"):
                (modules / module).parent.mkdir(parents=True, exist_ok=True)
                (modules / module).write_text("#%Module1.0\n")
            stub = root / "spack"
            stub.write_text("#!/bin/sh\n")
            stub.chmod(0o755)
            lines = install.prune_lines(root, envs, ["gcc-16.2.0-mpich-4.3.2"], ["gcc/16.2.0"])
            script = "set -euo pipefail\n" + f"spack={stub}\n" + "\n".join(lines) + "\n"
            subprocess.run(["bash"], input=script, text=True, check=True, capture_output=True)
            self.assertFalse(cuda_env.exists())
            self.assertFalse(cuda_stack.exists())
            self.assertFalse((modules / "gcc-cuda/16.2.0").exists())
            for path in (plain_stack, compiler, modules / "gcc/16.2.0"):
                self.assertTrue(path.exists(), path)

    def test_petsc_blas_check(self):
        script = generate(CONFIG)
        self.assertEqual(script.count("petsc_libs=$(ldd "), 3)
        self.assertLess(script.index("petsc_libs=$(ldd /opt/local/opensn/gcc/gcc-16.2.0/"),
                        script.index("==> Concretizing clang"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env, view, mkl = root / "env", root / "view", root / "store/mkl"
            (mkl / "lib").mkdir(parents=True)
            (view / "lib").mkdir(parents=True)
            (view / "lib/libpetsc.so").write_text("")
            bin_dir = root / "bin"
            bin_dir.mkdir()
            for name in ("libmkl_intel_lp64", "libmkl_sequential", "libmkl_core"):
                (mkl / "lib" / f"{name}.so.2").write_text("")
            mkl_ldd = "".join(f"\t{name}.so.2 => {mkl}/lib/{name}.so.2 (0x0)\n"
                              for name in ("libmkl_intel_lp64", "libmkl_sequential",
                                           "libmkl_core"))
            openblas = "\tlibopenblas.so.0 => /x/libopenblas.so.0 (0x0)\n"
            spack = root / "spack"
            spack.write_text(f"#!/bin/sh\necho {mkl}\n")
            spack.chmod(0o755)
            lines = install.blas_check_lines(env, view, "gcc 16.2.0 / MPICH 4.3.2")
            cases = [("x86_64", mkl_ldd, True), ("x86_64", mkl_ldd + openblas, False),
                     ("x86_64", openblas, False),
                     ("x86_64", mkl_ldd.replace(str(mkl), "/usr/lib"), False),
                     ("aarch64", openblas, True), ("aarch64", mkl_ldd, False)]
            for machine, ldd, ok in cases:
                with self.subTest(machine=machine, ldd=ldd):
                    for name, output in (("uname", machine), ("ldd", ldd)):
                        stub = bin_dir / name
                        stub.write_text(f"#!/bin/sh\nprintf '%s' '{output}'\n")
                        stub.chmod(0o755)
                    script = (f'set -euo pipefail\nexport PATH="{bin_dir}:$PATH"\n'
                              f"spack={spack}\n" + "\n".join(lines) + "\n")
                    result = subprocess.run(["bash"], input=script, text=True,
                                            capture_output=True)
                    self.assertEqual(result.returncode == 0, ok, result.stderr)
                    if not ok:
                        self.assertIn("PETSc in gcc 16.2.0 / MPICH 4.3.2", result.stderr)

    def test_selected_petsc_version(self):
        self.assertEqual(install.DEPENDENCIES["petsc"], "3.26.1")

    def test_petsc_overlay_allows_superlu_dist_without_fortran(self):
        recipe = (install.PROJECT / "spack/packages/petsc/package.py").read_text()
        self.assertIn("class Petsc(BuiltinPetsc):", recipe)
        self.assertIn('"superlu-dist",', recipe)
        self.assertIn('depends_on("fortran", type="build", when="+fortran")', recipe)
        self.assertNotIn("version(", recipe)

    def test_overlays_drop_generated_fortran_dependency(self):
        for name, cls in (("comgr", "Comgr"), ("adiak", "Adiak"), ("papi", "Papi"),
                          ("precice", "Precice"), ("slepc", "Slepc")):
            with self.subTest(package=name):
                recipe = (install.PROJECT / f"spack/packages/{name}/package.py").read_text()
                self.assertIn(f"class {cls}(Builtin{cls}):", recipe)
                self.assertIn("_is_unconditional_fortran(directive)", recipe)
                if name != "precice":
                    self.assertNotIn("version(", recipe)
        papi = (install.PROJECT / "spack/packages/papi/package.py").read_text()
        self.assertIn('super().configure_args() + ["--disable-fortran"]', papi)
        for tool in ("autoconf", "automake", "libtool", "m4"):
            self.assertIn(f'depends_on("{tool}", type="build", when="@6.0.0: %oneapi")', papi)

    def test_llvm_amdgpu_overlay_drops_libquadmath(self):
        recipe = (install.PROJECT / "spack/packages/llvm-amdgpu/package.py").read_text()
        self.assertIn("class LlvmAmdgpu(BuiltinLlvmAmdgpu):", recipe)
        self.assertIn('arg.startswith("-DFLANG_RUNTIME_F128_MATH_LIB")', recipe)
        self.assertNotIn("version(", recipe)

    def test_superlu_dist_overlay_makes_fortran_optional(self):
        recipe = (install.PROJECT / "spack/packages/superlu-dist/package.py").read_text()
        self.assertIn("class SuperluDist(BuiltinSuperluDist):", recipe)
        self.assertIn('variant("fortran", default=False', recipe)
        self.assertIn('define_from_variant("XSDK_ENABLE_Fortran", "fortran")', recipe)
        self.assertIn('depends_on("fortran", type="build", when="+fortran")', recipe)
        # nvcc compiles the CUDA sources with the plain host compiler, not mpicxx.
        self.assertIn('"CMAKE_CUDA_FLAGS", f"-I{self.spec[\'mpi\'].prefix.include}"', recipe)
        self.assertNotIn("version(", recipe)

    def test_mpicpp_lite_declares_compiler_languages(self):
        recipe = install.PROJECT.joinpath("spack/packages/mpicpp-lite/package.py").read_text()
        self.assertIn('depends_on("c", type="build")', recipe)
        self.assertIn('depends_on("cxx", type="build")', recipe)
        # Released versions are checksummed archives, not git tags.
        self.assertNotIn("tag=", recipe)
        self.assertIn('version("2.7.1", sha256=', recipe)
        self.assertIn('version("3.1.0", sha256=', recipe)
        self.assertIn('version("3.1.3", sha256=', recipe)
        self.assertIn('version("3.1.4", sha256=', recipe)
        self.assertEqual(install.DEPENDENCIES["mpicpp-lite"], "3.1.4")

    def test_scnlib_overlay_disables_all_benchmarks(self):
        recipe = (install.PROJECT / "spack/packages/scnlib/package.py").read_text()
        self.assertIn('self.define("SCN_BENCHMARKS_BUILDTIME", False)', recipe)
        self.assertIn('self.define("SCN_BENCHMARKS_BINARYSIZE", False)', recipe)

    def test_gpu_environment_compilers(self):
        config = dict(copy.deepcopy(CONFIG), gpu={"cuda": "13.4.1", "rocm": "10.0.0"})
        script = generate(config)
        check = CHECK
        self.assertIn(check + "/opt/local/.spack/environments/rocm-10.0.0/spack.lock "
                      "gcc,llvm-amdgpu 1\n", script)
        self.assertIn(check + "/opt/local/.spack/environments/cuda-13.4.1/spack.lock gcc 1\n",
                      script)
        rocm = heredoc(script, "/opt/local/.spack/environments/rocm-10.0.0/spack.yaml")
        self.assertIn("      - any_of: [gcc, llvm-amdgpu]\n", rocm)

    def test_check_compilers(self):
        def lock(*edges):
            specs = {"gcc": {"name": "gcc"}, "llvm-amdgpu": {"name": "llvm-amdgpu"},
                     "zlib": {"name": "zlib", "dependencies": []}}
            for virtuals, provider in edges:
                specs["zlib"]["dependencies"].append(
                    {"hash": provider, "parameters": {"virtuals": virtuals}})
            return json.dumps({"concrete_specs": specs})

        self.assertEqual(check_compilers.unexpected(lock((["c"], "gcc")), {"gcc"}, False), [])
        self.assertEqual(
            check_compilers.unexpected(lock((["c", "cxx"], "llvm-amdgpu")), {"gcc"}, True),
            ["zlib -> llvm-amdgpu (c,cxx)"])
        fortran = lock((["fortran"], "gcc"))
        self.assertEqual(check_compilers.unexpected(fortran, {"gcc"}, False),
                         ["zlib -> gcc (fortran)"])
        self.assertEqual(check_compilers.unexpected(fortran, {"gcc"}, True), [])
        # Only the named packages may use a Fortran compiler.
        self.assertEqual(check_compilers.unexpected(fortran, {"gcc"}, {"zlib"}), [])
        self.assertEqual(check_compilers.unexpected(fortran, {"gcc"}, {"mpich"}),
                         ["zlib -> gcc (fortran)"])

    def test_installation_is_self_contained(self):
        """The script writes this project's recipes, scripts, and Python requirements into the
        installation and uses only those copies, so the installation needs no checkout."""
        config = dict(copy.deepcopy(CONFIG), root="/opt/local/toolchains/a",
                      applications="gcc/16.2.0")
        script = install.generate(install.validate(config))
        installer = "/opt/local/toolchains/a/.spack/installer"
        self.assertNotIn(str(install.PROJECT), script)
        self.assertIn(f"rm -rf -- {installer}\n", script)
        self.assertIn(f'"$spack" repo add {installer}/spack', script)
        for name in install.INSTALLER_FILES:
            self.assertEqual(heredoc(script, f"{installer}/{name}"),
                             (install.PROJECT / name).read_text())
        recipes = sorted(x for x in (install.PROJECT / "spack").rglob("*")
                         if x.is_file() and "__pycache__" not in x.parts)
        self.assertIn(install.PROJECT / "spack/repo.yaml", recipes)
        for path in recipes:
            with self.subTest(path=path):
                relative = path.relative_to(install.PROJECT)
                self.assertEqual(heredoc(script, f"{installer}/{relative}"), path.read_text())
        self.assertIn(f"chmod 755 {installer}/spack/packages/openfoam-org/assets/bin/foamEtcFile",
                      script)
        self.assertFalse((install.PROJECT / "spack/packages/hipcc").exists())
        saved = json.loads(heredoc(script, f"{installer}/config.json"))
        self.assertEqual(saved["root"], "/opt/local/toolchains/a")
        self.assertEqual(saved["applications"], "16.2.0")
        self.assertIn(f'cp -- "${{BASH_SOURCE[0]}}" {installer}/install.sh', script)
        # Everything else is under the root or the work directory.
        self.assertIn("export PIP_CACHE_DIR=/tmp/opensn-toolchains/pip-cache", script)
        self.assertIn("export PYTHONNOUSERSITE=1", script)
        for path in re.findall(r"cat > (\S+) <<", script):
            self.assertTrue(path.startswith("/opt/local/toolchains/a/"), path)
        # The copies come first: Spack reads the overlay repository and the checker from them.
        self.assertLess(script.index(f"cat > {installer}/check_compilers.py"),
                        script.index("concretize -f"))

    def test_add_file_rejects_delimiter(self):
        with self.assertRaises(ValueError):
            install.add_file([], "/x", "a\nOPENSN_EOF\nb")

    def test_applications_stack(self):
        config = dict(copy.deepcopy(CONFIG), applications="gcc/latest")
        config["compilers"].insert(1, {"family": "gcc", "version": "15.3.0"})
        resolved = install.validate(config)
        self.assertEqual(resolved["applications"], "16.2.0")
        script = body(install.generate(resolved))
        env = "/opt/local/.spack/environments/gcc-16.2.0-mpich-4.3.2/spack.yaml"
        manifest = heredoc(script, env)
        self.assertIn("    - gcc@16.2.0 languages:=c,c++,fortran\n", manifest)
        self.assertIn("    - mpich@4.3.2+fortran %gcc@16.2.0\n", manifest)
        self.assertIn("    - netlib-scalapack@2.2.3 %gcc@16.2.0 ^mpich@4.3.2\n", manifest)
        self.assertIn("    - librom@2026.05.14 %gcc@16.2.0 ^mpich@4.3.2 ^netlib-scalapack@2.2.3 "
                      "^hdf5@2.2.0\n", manifest)
        self.assertIn("    - openfoam-org@14+int64 %gcc@16.2.0 ^mpich@4.3.2\n", manifest)
        self.assertIn("      exclude: [openfoam-org, librom]\n", manifest)
        self.assertIn("    fortran:\n      require:\n      - any_of: [gcc]\n", manifest)
        for name in ("netlib-scalapack", "librom"):
            self.assertIn(f"    {name}:\n      require:\n      - one_of:", manifest)
        self.assertIn(f"{CHECK}/opt/local/.spack/environments/gcc-16.2.0-mpich-4.3.2/spack.lock "
                      "gcc mpich,netlib-scalapack,librom\n", script)
        # The other stacks keep their Fortran-free compilers and MPICH.
        other = heredoc(script, "/opt/local/.spack/environments/gcc-15.3.0-mpich-4.3.2/spack.yaml")
        self.assertIn("    - gcc@15.3.0 languages:=c,c++\n", other)
        self.assertIn("mpich@4.3.2~fortran", other)
        self.assertNotIn("librom", other)
        self.assertNotIn("    fortran:", other)
        # The Clang and oneAPI stacks bootstrap from the same GCC, so they name it identically.
        clang = heredoc(script,
                        "/opt/local/.spack/environments/clang-23.1.2-mpich-4.3.2/spack.yaml")
        self.assertIn("    - gcc@16.2.0 languages:=c,c++,fortran\n", clang)
        self.assertIn("mpich@4.3.2~fortran", clang)
        module = heredoc(script, "/opt/local/modulefiles/opensn/gcc/16.2.0")
        for line in ("setenv FC /opt/local/compilers/gcc/16.2.0/view/bin/gfortran",
                     "setenv MPIFC /opt/local/opensn/gcc/gcc-16.2.0/mpich-4.3.2/view/bin/mpifort",
                     "setenv LIBROM_DIR "
                     "/opt/local/opensn/gcc/gcc-16.2.0/mpich-4.3.2/librom-2026.05.14"):
            self.assertIn(line, module)
        librom = "/opt/local/opensn/gcc/gcc-16.2.0/mpich-4.3.2/librom-2026.05.14"
        self.assertIn(f'location -i librom)" {librom}', script)
        self.assertIn(f"[[ -f {librom}/lib/libROM.so && -f {librom}/include/librom.h ]]", script)
        self.assertIn("$FOAM_LIBBIN/$FOAM_MPI/libptscotchDecomp.so", script)
        self.assertNotIn("setenv FC", heredoc(script, "/opt/local/modulefiles/opensn/gcc/15.3.0"))
        project = "/opt/local/opensn/gcc/gcc-16.2.0/mpich-4.3.2/openfoam-org-14"
        self.assertIn(f'location -i openfoam-org)" {project}', script)
        foam = heredoc(script, "/opt/local/modulefiles/openfoam-org/14")
        self.assertIn("prereq opensn/gcc/16.2.0", foam)
        self.assertIn(f"source-sh bash {project}/etc/bashrc", foam)
        preamble = "\n".join(f"proc {x} {{args}} {{}}" for x in
                             ["module-whatis", "conflict", "prereq", "source-sh"])
        subprocess.run(["tclsh"], input=preamble + "\n" + foam, text=True, check=True)
        # Lmod has source_sh only in Lua modulefiles.
        lua = heredoc(script, "/opt/local/modulefiles/openfoam-org/14.lua")
        self.assertIn('prereq("opensn/gcc/16.2.0")', lua)
        self.assertIn(f'source_sh("bash", "{project}/etc/bashrc")', lua)
        self.assertNotIn("#%Module", lua)
        # A CUDA stack on the applications GCC reuses that compiler.
        cuda = dict(self.cuda_config(), applications="gcc/16.2.0")
        manifest = heredoc(body(install.generate(install.validate(cuda))),
                           "/opt/local/.spack/environments/gcc-16.2.0-cuda-13.4.1-mpich-4.3.2/"
                           "spack.yaml")
        self.assertIn("    - gcc@16.2.0 languages:=c,c++,fortran\n", manifest)
        self.assertIn("mpich@4.3.2~fortran+cuda", manifest)
        self.assertNotIn("librom", manifest)
        for bad in ("clang/23.1.2", "gcc/12.1.0", "gcc", 16):
            with self.subTest(applications=bad), self.assertRaises(ValueError):
                install.validate(dict(copy.deepcopy(CONFIG), applications=bad))

    def test_openmc_environment(self):
        script = generate(CONFIG)
        env = "/opt/local/.spack/environments/openmc-0.16.0"
        manifest = heredoc(script, f"{env}/spack.yaml")
        self.assertIn("  specs:\n  - openmc@0.16.0~mpi+openmp build_type=Release %gcc@16.2.0\n"
                      "  view:", manifest)
        self.assertNotIn("dagmc", script)
        self.assertNotIn("moab", script)
        self.assertIn("      root: /opt/local/openmc/0.16.0/view\n      link: roots\n", manifest)
        self.assertIn('    hdf5:\n      require: "@2.2.0+hl~mpi~fortran"', manifest)
        # The system GCC builds it when it is new enough. Otherwise the oldest GCC stack's
        # compiler builds it, after the stacks. Either way every stack module's preloaded
        # libstdc++ is at least as new as OpenMC's. The environment allows any GCC, because the
        # system GCC built the installed GCC's dependencies.
        for language in ("c", "cxx"):
            self.assertIn(f"    {language}:\n      require:\n      - any_of: [gcc]\n", manifest)
        self.assertIn("system_gcc=$(/usr/bin/gcc -dumpfullversion 2>/dev/null || echo 0)\n"
                      "if (( ${system_gcc%%.*} >= 11 )); then\n"
                      '  sed -i "s/ %gcc@16[.]2[.]0$/ %gcc@$system_gcc/" '
                      f"{env}/spack.yaml\nfi\necho '==> Concretizing OpenMC 0.16.0'\n", script)
        self.assertIn(f"{CHECK}{env}/spack.lock gcc 0\n", script)
        self.assertLess(script.index("Installing gcc 16.2.0"),
                        script.index("Installing OpenMC 0.16.0"))
        self.assertLess(script.index("Installing oneapi 2026.2.0"),
                        script.index("Installing OpenMC 0.16.0"))
        older = dict(copy.deepcopy(CONFIG), compilers=[
            {"family": "gcc", "version": "16.2.0"}, {"family": "gcc", "version": "14.4.0"}])
        self.assertIn("build_type=Release %gcc@14.4.0\n",
                      heredoc(generate(older), f"{env}/spack.yaml"))
        self.assertIn(f"rev-parse HEAD) == {install.OPENMC_COMMITS['0.16.0']} ]]", script)
        self.assertIn("--no-build-isolation /tmp/opensn-toolchains/src/openmc-0.16.0\n", script)
        self.assertIn("ln -sfn /opt/local/openmc/0.16.0/view/lib/libopenmc.so /opt/local/python/"
                      "common-3.13.17/lib/python3.13/site-packages/openmc/lib/libopenmc.so", script)
        self.assertIn("import openmc, openmc.lib", script)
        # The import check preloads the libstdc++ that the stack modules preload.
        self.assertIn("LD_PRELOAD=/opt/local/compilers/gcc/16.2.0/view/lib64/libstdc++.so.6 "
                      "/opt/local/python/common-3.13.17/bin/python -c 'import openmc, openmc.lib",
                      script)
        module = heredoc(script, "/opt/local/modulefiles/openmc/0.16.0")
        self.assertIn("prepend-path PATH /opt/local/openmc/0.16.0/view/bin", module)
        self.assertNotIn("OPENMC_CROSS_SECTIONS", module)
        self.assertNotIn("sha256sum", script)
        data = {"url": "https://example.org/endfb80.tar.xz", "sha256": "a" * 64,
                "cross_sections": "endfb-viii.0-hdf5/cross_sections.xml"}
        script = generate(dict(copy.deepcopy(CONFIG), openmc_data=data))
        self.assertIn("echo 'aaaa", script)
        self.assertIn("| sha256sum -c -", script)
        xs = "/opt/local/openmc/data/endfb-viii.0-hdf5/cross_sections.xml"
        self.assertIn("chmod -R a+rX /opt/local/openmc/data\n", script)
        self.assertIn(f"setenv OPENMC_CROSS_SECTIONS {xs}",
                      heredoc(script, "/opt/local/modulefiles/openmc/0.16.0"))
        self.assertIn(f"[[ -f {xs} ]]\n", script)
        for bad in (dict(data, sha256="x"), dict(data, url="ftp://x"),
                    dict(data, cross_sections="../x.xml"), {"url": data["url"]}):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                install.validate(dict(copy.deepcopy(CONFIG), openmc_data=bad))
        with self.assertRaises(ValueError):
            install.validate(dict(copy.deepcopy(CONFIG), dependencies=dict(
                CONFIG["dependencies"], openmc="0.15.2")))

    def test_coveralls_tool(self):
        script = generate(CONFIG)
        self.assertIn("  - coveralls@0.6.22\n  view:\n    default:\n"
                      "      root: /opt/local/tools/coveralls/0.6.22/view", script)
        self.assertIn("/opt/local/tools/coveralls/0.6.22/view/bin/coveralls --version", script)
        self.assertIn("setenv COVERALLS_ROOT /opt/local/tools/coveralls/0.6.22/view",
                      heredoc(script, "/opt/local/modulefiles/coveralls/0.6.22"))

    def test_debugging_tools(self):
        script = generate(CONFIG)
        for name, release, check in (("gdb", "18.1", "--version"), ("tmux", "3.6a", "-V"),
                                     ("gh", "2.96.0", "--version")):
            with self.subTest(tool=name):
                view = f"/opt/local/tools/{name}/{release}/view"
                manifest = heredoc(script, f"/opt/local/.spack/environments/{name}-{release}/"
                                   "spack.yaml")
                self.assertIn(f"  - {name}@{release}\n", manifest)
                # The view links only the tool, not its dependencies, such as gdb's Python.
                self.assertIn(f"      root: {view}\n      link: roots\n", manifest)
                self.assertIn(f"{view}/bin/{name} {check} >/dev/null", script)
                self.assertIn(f"prepend-path PATH {view}/bin",
                              heredoc(script, f"/opt/local/modulefiles/{name}/{release}"))

    def test_new_recipes(self):
        def recipe(name):
            return (install.PROJECT / f"spack/packages/{name}/package.py").read_text()

        librom = recipe("librom")
        self.assertIn('version("2026.05.14", commit="4de362064727a0c00167c2914af9e89f7f127888")',
                      librom)
        self.assertIn('depends_on("fortran", type="build")', librom)
        self.assertIn('self.define("CMAKE_DISABLE_FIND_PACKAGE_MKL", True)', librom)
        openmc = recipe("openmc")
        self.assertIn(f'commit="{install.OPENMC_COMMITS["0.16.0"]}"', openmc)
        self.assertNotIn("dagmc", openmc)
        for name in ("dagmc", "moab"):
            self.assertFalse((install.PROJECT / f"spack/packages/{name}").exists())
        openfoam = recipe("openfoam-org")
        self.assertIn('version("14", sha256=', openfoam)
        self.assertIn('{"SCOTCH_TYPE": "system"}', openfoam)
        self.assertIn('patch("zero-receive-buffer.patch", when="@3.5.0")', recipe("precice"))
        patch = (install.PROJECT / "spack/packages/precice/zero-receive-buffer.patch").read_text()
        self.assertIn("+  std::fill(itemsToReceive.begin(), itemsToReceive.end(), 0.0);", patch)
        self.assertIn('"0.6.22"', recipe("coveralls"))
        vtk = recipe("vtk")
        self.assertIn('depends_on(f"netcdf-c@4.10.0:{_mpi}", when=f"{_when} ^hdf5@2:")', vtk)
        self.assertIn('depends_on(f"netcdf-c@:4.9.2{_mpi}", when=f"{_when} ^hdf5@:1")', vtk)
        self.assertIn('self.define("HDF5_IS_PARALLEL", self.spec["hdf5"].satisfies("+mpi"))', vtk)
        self.assertIn('args.append(self.define("VTK_USE_Wayland", False))', vtk)
        self.assertIn('patch("isdaoscontainer-free.patch", when="@4.10.0")', recipe("netcdf-c"))
        fix = (install.PROJECT / "spack/packages/netcdf-c/isdaoscontainer-free.patch").read_text()
        self.assertIn("+\t    nullfree(xlist);", fix)
        self.assertTrue(os.access(install.PROJECT / "spack/packages/openfoam-org/assets/bin/"
                                  "foamEtcFile", os.X_OK))
        adapter = recipe("ur-adapter-cuda")
        for release in install.SYCL_CUDA_ADAPTERS.values():
            self.assertIn(f'version("{release}", tag="v{release}", commit=', adapter)
        self.assertIn('build_targets = ["ur_adapter_cuda"]', adapter)
        self.assertIn('self.define("UR_USE_EXTERNAL_UMF", False)', adapter)
        # Only the adapter: a loader or UMF in its view would replace oneAPI's.
        self.assertIn('"libur_adapter_cuda.so*"', adapter)
        self.assertNotIn("libumf", adapter)


if __name__ == "__main__":
    unittest.main()
