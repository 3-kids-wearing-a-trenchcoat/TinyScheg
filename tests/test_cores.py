"""Tests for tinyscheg.csp.cores: counting physical cores on each operating system (ADR 0062)."""
import os
import pathlib
import subprocess
import sys

import pytest

from tinyscheg.csp import cores

# A Windows record: its relationship and size, then the rest of a record of that size
RECORD_SIZE = 48
WINDOWS_RELATION_CACHE = 2


def write_core_lists(cpu_folder: pathlib.Path, file_name: str, lists: list[str]) -> None:
    """Write one core list per logical processor, as Linux describes them."""
    for processor, core_list in enumerate(lists):
        topology = cpu_folder / f"cpu{processor}" / "topology"
        topology.mkdir(parents=True)
        (topology / file_name).write_text(core_list + "\n", encoding="ascii")


def record(relationship: int, size: int = RECORD_SIZE) -> bytes:
    """One of GetLogicalProcessorInformationEx's records, with zeros after its header."""
    return cores.WINDOWS_RECORD_HEADER.pack(relationship, size) + bytes(size - cores.WINDOWS_RECORD_HEADER.size)


def test_linux_counts_the_distinct_core_lists(tmp_path: pathlib.Path) -> None:
    # 4 logical processors on 2 cores, and a folder that isn't a processor
    write_core_lists(tmp_path, "core_cpus_list", ["0-1", "0-1", "2-3", "2-3"])
    (tmp_path / "cpufreq").mkdir()
    assert cores._linux_cores(tmp_path) == 2


def test_linux_falls_back_to_the_older_name(tmp_path: pathlib.Path) -> None:
    write_core_lists(tmp_path, "thread_siblings_list", ["0,4", "1,5", "2,6", "3,7", "0,4", "1,5", "2,6", "3,7"])
    assert cores._linux_cores(tmp_path) == 4


def test_linux_without_core_lists_cant_tell(tmp_path: pathlib.Path) -> None:
    assert cores._linux_cores(tmp_path) is None


def test_windows_counts_the_core_records() -> None:
    records = record(cores.WINDOWS_RELATION_PROCESSOR_CORE) * 3 + record(WINDOWS_RELATION_CACHE)
    assert cores._count_core_records(records) == 3


def test_windows_with_no_or_broken_records_cant_tell() -> None:
    assert cores._count_core_records(b"") is None
    assert cores._count_core_records(record(WINDOWS_RELATION_CACHE)) is None
    broken = cores.WINDOWS_RECORD_HEADER.pack(cores.WINDOWS_RELATION_PROCESSOR_CORE, 0)
    assert cores._count_core_records(broken) is None


def test_macos_reads_sysctl(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(command: tuple[str, ...], **options: object) -> subprocess.CompletedProcess:
        assert command == cores.MACOS_COMMAND
        return subprocess.CompletedProcess(command, 0, stdout="8\n", stderr="")

    monkeypatch.setattr(cores.subprocess, "run", run)
    assert cores._macos_cores() == 8


@pytest.mark.parametrize("failure", [OSError("no such file"), subprocess.TimeoutExpired("sysctl", 5.0),
                                     subprocess.CalledProcessError(1, "sysctl")])
def test_macos_cant_tell_when_sysctl_fails(failure: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
    def run(command: tuple[str, ...], **options: object) -> subprocess.CompletedProcess:
        raise failure

    monkeypatch.setattr(cores.subprocess, "run", run)
    assert cores._macos_cores() is None


@pytest.mark.parametrize("output", ["", "zero", "0"])
def test_macos_cant_tell_from_an_odd_answer(output: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cores.subprocess, "run",
                        lambda command, **options: subprocess.CompletedProcess(command, 0, stdout=output, stderr=""))
    assert cores._macos_cores() is None


def test_another_system_cant_tell(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cores.sys, "platform", "sunos5")
    assert cores.physical_cores() is None


@pytest.mark.skipif(not sys.platform.startswith(("linux", "win32", "darwin")), reason="no core count on this system")
def test_this_machine_has_between_one_core_and_one_per_processor() -> None:
    # the real count, on whichever system runs the tests (on Windows, the only test of the real call)
    count = cores.physical_cores()
    assert count is not None
    assert 1 <= count <= (os.cpu_count() or count)
