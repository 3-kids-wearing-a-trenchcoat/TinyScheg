"""
Compile the scoring with Cython, in place (ADR 0064): every module of the tinyscheg package with a .pxd file beside
it is compiled into an extension module next to its .py file. CPython then loads the extension module instead of the
.py file; PyPy can't load it, and keeps running the .py file. Only what changed since the last build is recompiled.
After a build, a fingerprint of the sources it compiled is written, which the tests check (tests/conftest.py), so
that they never run compiled modules older than their sources.
Usage: python tools/build_scoring.py [--force | --clean]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.machinery
import json
import os
import shutil
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
SOURCE_ROOT = REPOSITORY / "src"
PACKAGE = SOURCE_ROOT / "tinyscheg"
BUILD_FOLDER = REPOSITORY / "build" / "scoring"  # the generated C, the compiler's objects and the fingerprint
FINGERPRINT_NAME = "sources.json"

# Every value's type comes from the .pxd files alone: types inferred from annotations such as dict[int, float] made
# a missing key's None crash (the Cython lab, 2026-12-14). Indexing isn't bounds-checked; negative indices still work
DIRECTIVES = {"language_level": 3, "annotation_typing": False, "boundscheck": False}
# No fused multiply-add, so that floats round as Python's do and the results stay the same as the plain code's
GCC_FLAGS = ["-O2", "-ffp-contract=off", "-Wno-stringop-overflow"]  # the warning: a false one, in Cython's own code
MSVC_FLAGS = ["/O2", "/fp:precise"]

EXIT_SUCCESS = 0
EXIT_FAILURE = 1


def compiled_sources(package: Path = PACKAGE) -> list[Path]:
    """The .py files that are compiled: those with a .pxd file beside them, in name order."""
    return sorted(declarations.with_suffix(".py") for declarations in package.rglob("*.pxd")
                  if declarations.with_suffix(".py").exists())


def module_name(source: Path, source_root: Path = SOURCE_ROOT) -> str:
    """A source file's module name, e.g. 'tinyscheg.scoring.penalty'."""
    return ".".join(source.relative_to(source_root).with_suffix("").parts)


def fingerprint(package: Path = PACKAGE) -> dict[str, str]:
    """The SHA-256 of every compiled module's .py file and of every .pxd file, by path within the package."""
    files = compiled_sources(package) + sorted(package.rglob("*.pxd"))
    return {path.relative_to(package).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def compiled_files(package: Path = PACKAGE) -> list[Path]:
    """This interpreter's extension modules found beside the compiled modules' sources."""
    return [source.with_name(source.stem + suffix) for source in compiled_sources(package)
            for suffix in importlib.machinery.EXTENSION_SUFFIXES
            if source.with_name(source.stem + suffix).exists()]


def stale_reason(package: Path = PACKAGE, build_folder: Path = BUILD_FOLDER) -> str | None:
    """
    Why the compiled modules can't be trusted, if they can't
    :param package: the package folder
    :param build_folder: where the last build wrote its fingerprint
    :return: the reason, or None if the extension modules match their sources, or there are none (plain Python runs)
    """
    found = compiled_files(package)
    if not found:
        return None
    sources = compiled_sources(package)
    compiled_stems = {path.name.split(".")[0] for path in found}
    missing = [source.name for source in sources if source.stem not in compiled_stems]
    if missing:
        return f"only some modules are compiled ({', '.join(missing)} not)"
    path = build_folder / FINGERPRINT_NAME
    if not path.exists():
        return "the last build's fingerprint is missing"
    recorded = json.loads(path.read_text(encoding="utf-8"))
    current = fingerprint(package)
    changed = sorted(name for name in recorded.keys() | current.keys() if recorded.get(name) != current.get(name))
    if changed:
        return f"changed since the last build: {', '.join(changed)}"
    return None


def describe(package: Path = PACKAGE) -> str:
    """Whether this interpreter runs the scoring compiled or as plain Python, for the tests' header."""
    found = compiled_files(package)
    if found:
        return f"compiled ({len(found)} modules)"
    if sys.implementation.name != "cpython":
        return f"plain Python ({sys.implementation.name} doesn't load compiled modules)"
    return "plain Python (not compiled: python tools/build_scoring.py)"


def build(force: bool) -> int:
    """
    Compile what changed (everything, if forced), then write the fingerprint
    :param force: bool, recompile every module even if it seems up to date
    :return: the exit code
    """
    try:
        from Cython.Build import cythonize
        from setuptools import Extension
        from setuptools.command.build_ext import build_ext
        from setuptools.dist import Distribution
    except ImportError as error:
        print(f"Cython and setuptools are needed ({error}): update the environment from environment.yml")
        return EXIT_FAILURE

    class BuildExtensions(build_ext):
        """build_ext with the flags of whichever compiler it finds."""

        def build_extensions(self) -> None:
            flags = MSVC_FLAGS if self.compiler.compiler_type == "msvc" else GCC_FLAGS
            for extension in self.extensions:
                extension.extra_compile_args = flags
            super().build_extensions()

    os.chdir(REPOSITORY)  # cythonize places the generated C under build_dir by the sources' relative paths
    sources = compiled_sources()
    extensions = [Extension(module_name(source), [source.relative_to(REPOSITORY).as_posix()]) for source in sources]
    compiled = cythonize(extensions, compiler_directives=DIRECTIVES, build_dir=str(BUILD_FOLDER / "c"), force=force,
                         quiet=True)
    distribution = Distribution({"ext_modules": compiled, "package_dir": {"": "src"},
                                 "cmdclass": {"build_ext": BuildExtensions}})
    command = distribution.get_command_obj("build_ext")
    command.inplace = True
    command.force = force
    command.build_temp = str(BUILD_FOLDER / "temp")
    command.build_lib = str(BUILD_FOLDER / "lib")
    distribution.run_command("build_ext")
    (BUILD_FOLDER / FINGERPRINT_NAME).write_text(json.dumps(fingerprint(), indent=2), encoding="utf-8")
    print(f"The scoring is compiled: {', '.join(module_name(source) for source in sources)}")
    return EXIT_SUCCESS


def clean() -> int:
    """Remove the extension modules and the build folder, so that CPython runs the plain Python again."""
    for path in compiled_files():
        path.unlink()
    shutil.rmtree(BUILD_FOLDER, ignore_errors=True)
    print("The compiled scoring is removed: CPython runs the plain Python")
    return EXIT_SUCCESS


def main(argv: list[str] | None = None) -> int:
    """Build or clean, as asked."""
    parser = argparse.ArgumentParser(description="Compile the scoring with Cython, in place (ADR 0064).")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--force", action="store_true", help="recompile every module, even those up to date")
    choice.add_argument("--clean", action="store_true", help="remove the compiled modules")
    arguments = parser.parse_args(argv)
    if arguments.clean:
        return clean()
    if sys.implementation.name != "cpython":
        print(f"Run this with CPython: {sys.implementation.name} can't load the modules it compiles")
        return EXIT_FAILURE
    return build(arguments.force)


if __name__ == "__main__":
    sys.exit(main())
