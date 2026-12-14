"""Tests for tools/build_scoring.py's checks of the compiled scoring against its sources (ADR 0064)."""
import importlib.machinery
import json
from pathlib import Path

import build_scoring

SUFFIX = importlib.machinery.EXTENSION_SUFFIXES[0]  # this interpreter's own


def fake_package(root: Path) -> Path:
    """A package with two compiled modules (a.py, b.py with .pxd files) and a plain one (c.py)."""
    package = root / "src" / "pkg"
    package.mkdir(parents=True)
    for name in ("a", "b", "c"):
        (package / f"{name}.py").write_text(f"VALUE = '{name}'\n", encoding="utf-8")
    for name in ("a", "b"):
        (package / f"{name}.pxd").write_text("cdef int unused\n", encoding="utf-8")
    return package


def compile_fakes(package: Path, build_folder: Path, names: tuple[str, ...] = ("a", "b")) -> None:
    """Stand-ins for the extension modules, and the fingerprint a build would write."""
    for name in names:
        (package / f"{name}{SUFFIX}").write_bytes(b"")
    build_folder.mkdir(parents=True, exist_ok=True)
    (build_folder / build_scoring.FINGERPRINT_NAME).write_text(json.dumps(build_scoring.fingerprint(package)),
                                                               encoding="utf-8")


def test_only_modules_with_declarations_are_compiled(tmp_path: Path) -> None:
    package = fake_package(tmp_path)
    assert [path.name for path in build_scoring.compiled_sources(package)] == ["a.py", "b.py"]
    assert build_scoring.module_name(package / "a.py", tmp_path / "src") == "pkg.a"


def test_nothing_compiled_is_plain_python_not_stale(tmp_path: Path) -> None:
    package = fake_package(tmp_path)
    assert build_scoring.stale_reason(package, tmp_path / "build") is None


def test_a_fresh_build_is_not_stale(tmp_path: Path) -> None:
    package = fake_package(tmp_path)
    compile_fakes(package, tmp_path / "build")
    assert build_scoring.stale_reason(package, tmp_path / "build") is None


def test_an_edited_module_or_declaration_makes_it_stale(tmp_path: Path) -> None:
    package = fake_package(tmp_path)
    compile_fakes(package, tmp_path / "build")
    (package / "a.py").write_text("VALUE = 'changed'\n", encoding="utf-8")
    assert "a.py" in build_scoring.stale_reason(package, tmp_path / "build")
    compile_fakes(package, tmp_path / "build")
    (package / "b.pxd").write_text("cdef int changed\n", encoding="utf-8")
    assert "b.pxd" in build_scoring.stale_reason(package, tmp_path / "build")


def test_a_plain_module_edited_needs_no_build(tmp_path: Path) -> None:
    package = fake_package(tmp_path)
    compile_fakes(package, tmp_path / "build")
    (package / "c.py").write_text("VALUE = 'changed'\n", encoding="utf-8")
    assert build_scoring.stale_reason(package, tmp_path / "build") is None


def test_a_new_declaration_file_makes_it_stale(tmp_path: Path) -> None:
    # c.py becomes a compiled module, and isn't compiled yet
    package = fake_package(tmp_path)
    compile_fakes(package, tmp_path / "build")
    (package / "c.pxd").write_text("cdef int unused\n", encoding="utf-8")
    assert "c.py" in build_scoring.stale_reason(package, tmp_path / "build")


def test_some_modules_compiled_or_no_fingerprint_is_stale(tmp_path: Path) -> None:
    package = fake_package(tmp_path)
    compile_fakes(package, tmp_path / "build", names=("a",))
    assert "b.py" in build_scoring.stale_reason(package, tmp_path / "build")
    compile_fakes(package, tmp_path / "build")
    (tmp_path / "build" / build_scoring.FINGERPRINT_NAME).unlink()
    assert "fingerprint" in build_scoring.stale_reason(package, tmp_path / "build")
