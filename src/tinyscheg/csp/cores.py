"""
Counting the processor's physical cores (ADR 0062) with the standard library alone, which counts only logical
processors (os.cpu_count): each operating system reports its cores in its own way. Every count gives None when it
can't tell, and its caller then counts logical processors instead.
"""
from __future__ import annotations

import ctypes
import struct
import subprocess
import sys
from pathlib import Path

# Linux: for each logical processor, a file listing the logical processors on its core; one distinct list per core.
# core_cpus_list is the current name, thread_siblings_list the older one (kernels before 5.7)
LINUX_CPU_FOLDER = Path("/sys/devices/system/cpu")
LINUX_CORE_LIST_PATTERNS = ("cpu[0-9]*/topology/core_cpus_list", "cpu[0-9]*/topology/thread_siblings_list")
# Windows: GetLogicalProcessorInformationEx lists variable-size records, each starting with its relationship and its
# size in bytes, two 32-bit numbers; a record of relationship RelationProcessorCore stands for one core
WINDOWS_RELATION_PROCESSOR_CORE = 0
WINDOWS_ERROR_INSUFFICIENT_BUFFER = 122
WINDOWS_RECORD_HEADER = struct.Struct("<II")
# macOS: the system's own count of physical cores, at the command's usual place
MACOS_COMMAND = ("/usr/sbin/sysctl", "-n", "hw.physicalcpu")
MACOS_COMMAND_TIMEOUT_SECONDS = 5.0


def physical_cores() -> int | None:
    """
    The number of physical processor cores
    :return: int, at least 1; None if this operating system's count isn't known here or fails
    """
    if sys.platform.startswith("linux"):
        return _linux_cores(LINUX_CPU_FOLDER)
    if sys.platform == "win32":
        return _windows_cores()
    if sys.platform == "darwin":
        return _macos_cores()
    return None


def _linux_cores(cpu_folder: Path) -> int | None:
    """
    The physical cores on Linux: the distinct lists of logical processors sharing a core, one per core
    :param cpu_folder: the folder describing the processors (LINUX_CPU_FOLDER)
    :return: int, or None if no list could be read
    """
    for pattern in LINUX_CORE_LIST_PATTERNS:
        try:
            core_lists = set()
            for path in cpu_folder.glob(pattern):
                with open(path, encoding="ascii") as file:
                    core_lists.add(file.read().strip())
        except OSError:
            return None
        if core_lists:
            return len(core_lists)
    return None


def _windows_cores() -> int | None:
    """
    The physical cores on Windows, from GetLogicalProcessorInformationEx: asked once for the size of its records and
    once for the records themselves
    :return: int, or None if the call fails
    """
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        function = kernel32.GetLogicalProcessorInformationEx
    except (AttributeError, OSError):  # not Windows, or no such function
        return None
    function.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    function.restype = ctypes.c_int
    size = ctypes.c_uint32(0)
    function(WINDOWS_RELATION_PROCESSOR_CORE, None, ctypes.byref(size))  # fails by design, giving the size needed
    if ctypes.get_last_error() != WINDOWS_ERROR_INSUFFICIENT_BUFFER or size.value == 0:
        return None
    records = ctypes.create_string_buffer(size.value)
    if not function(WINDOWS_RELATION_PROCESSOR_CORE, records, ctypes.byref(size)):
        return None
    return _count_core_records(records.raw[:size.value])


def _count_core_records(records: bytes) -> int | None:
    """
    The number of core records among GetLogicalProcessorInformationEx's records
    :param records: the records, one after another
    :return: int, or None if there's none or a record's size makes no sense
    """
    cores, offset = 0, 0
    while offset + WINDOWS_RECORD_HEADER.size <= len(records):
        relationship, size = WINDOWS_RECORD_HEADER.unpack_from(records, offset)
        if size < WINDOWS_RECORD_HEADER.size:
            return None  # a broken list: stop rather than loop forever
        if relationship == WINDOWS_RELATION_PROCESSOR_CORE:
            cores += 1
        offset += size
    return cores or None


def _macos_cores() -> int | None:
    """
    The physical cores on macOS, as sysctl reports them
    :return: int, or None if the command fails or gives no positive number
    """
    try:
        done = subprocess.run(MACOS_COMMAND, capture_output=True, text=True, check=True,
                              timeout=MACOS_COMMAND_TIMEOUT_SECONDS)
        cores = int(done.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return cores if cores > 0 else None
