# 0062. Counting physical cores without psutil

**Status:** Accepted (2026-12-14). Supersedes [0043](0043-one-process-per-physical-core.md).

## Context

By default, the parallel search runs one process per physical core
([ADR 0043](0043-one-process-per-physical-core.md)): on a laptop whose processor ran at its heat limit, one process
per logical processor (two per core) was a third slower. The standard library counts only logical processors, so the
cores were counted with `psutil`, the program's only compiled dependency. At the time, counting them in each operating
system's own way meant code for two systems (Windows, macOS) that couldn't be tested.

The platform checks before the first release ([roadmap](../roadmap.md#phase-15-a-first-release-version-10), Phase 15's
step 3) found that `psutil` has no ready-built copy for PyPy on any system: installing it compiles it, which needs a C
compiler that a user's machine doesn't have. A release built on PyPy would have to compile it for each system
itself, macOS included, where there's no machine to do it on. Every other dependency is pure Python. A Windows
virtual machine is now available to test on.

## Decision

**The search still runs one process per physical core by default,** or one per logical processor
(`os.cpu_count()`) when the cores can't be counted, as before. **The cores are counted with the standard library,**
in `tinyscheg/csp/cores.py`, each system its own way:

* **Linux:** the distinct lists of logical processors sharing a core that the system gives for each processor
  (`/sys/devices/system/cpu/cpu*/topology/core_cpus_list`, or `thread_siblings_list` on kernels before 5.7);
* **Windows:** the number of core records that `GetLogicalProcessorInformationEx` returns, called through `ctypes`;
* **macOS:** `sysctl -n hw.physicalcpu`.

Any failure gives no count, and the search falls back to the logical processors. `psutil` is dropped.

## Consequences

* **Every dependency is pure Python,** so a release on PyPy needs nothing compiled, on any system.
* **macOS's count is untested** until a Mac is available. If it fails there, the default is one process per logical
  processor: slower on a hot laptop, but never wrong, and `--jobs` still sets any number.
* **Windows's count is tested on the virtual machine** (`tests/test_cores.py` checks the real count on whichever
  system runs the tests); Linux's here, where it agrees with `psutil` (12 cores, 24 logical processors).
* **About 60 lines of the project's own code** instead of a library, with tests for each system's reading.
