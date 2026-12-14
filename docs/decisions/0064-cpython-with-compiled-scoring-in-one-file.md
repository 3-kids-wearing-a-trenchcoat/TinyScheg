# 0064. The release as one file: CPython with the scoring compiled by Cython

**Status:** Accepted (2026-12-14). Supersedes point 4 of [ADR 0033](0033-pypy-for-development-runs.md).

## Context

The first release must be simple to get and to run for a non-technical person: preferably a single file to open
(the author, 2026-12-14). It's for **Windows and Linux** first: Linux is what the author uses, Windows what most
other users likely use. macOS comes afterwards.

[ADR 0033](0033-pypy-for-development-runs.md) left a folder with a portable PyPy as the leading option. Phase 15's
platform checks and the Cython lab (2026-12-14,
[future work](../explanation/future-work.md#faster-search-by-non-heuristic-means)) then compared two options:

* **A folder with a portable PyPy, the code and a launcher.** Every dependency is now pure Python
  ([ADR 0062](0062-counting-physical-cores-without-psutil.md)), so building it needs no compiling. But the tools
  that bundle a Python program into one file (PyInstaller, Nuitka, Briefcase) all work only with CPython. The closest
  PyPy gets is an installer (one `setup.exe`, then a shortcut) or a zip to unpack. A single file would need a
  self-unpacking launcher written for the purpose, slower to start and more likely to be flagged by antivirus
  programs.
* **CPython with the scoring compiled by Cython,** bundled by PyInstaller into one file per system. This needs a C
  compiler on each system it's built on.

Both run the scoring as rewritten in the lab, around tables of plain numbers, with `.pxd` files declaring its C types
(brought into the code on 2026-12-14). Measured on a Windows virtual machine (8 virtual cores; every schedule the same
as Linux's), `hard_02` took:

| Variant | 1 process | 8 processes |
|---|---|---|
| PyPy, before the rewrite | 35.0 s | 8.2 s |
| PyPy, with the rewrite | 21.9 s | 6.2 s |
| CPython, rewrite compiled (Microsoft's compiler) | 32.0 s | 5.4 s |
| CPython, before the rewrite (an earlier round) | 137 s | 19.5 s |

With 8 processes, how the program runs by default, compiled CPython was fastest on all four inputs measured, since
each PyPy process warms up its compiler alone (the example: 1.7 s against 3.8 s). PyPy with the rewrite was fastest
in one process.

Uncompiled, CPython runs the rewritten scoring 1.3–1.5 times slower than before the rewrite. Development often runs
long schedules one after another, so the author wants development on CPython to run the compiled code too. Measured
on dev (2026-12-14): compiling the four modules takes 19 s, after a change to one module 5 s, and with nothing changed
0.2 s.

## Decision

1. **The release is CPython 3.13 with the scoring compiled by Cython,** bundled by PyInstaller into **one file per
   system**: Windows and Linux for the first release, macOS afterwards. Compiled are the modules with a `.pxd` file:
   `scoring/constants.py`, `penalty.py`, `whole_slots.py` and `incremental.py`. The rest stays plain Python.
2. **The release files are built by GitHub Actions,** one job per system: the author sets them up, with Claude's
   help, when distribution comes up (Phase 15's step 5). Linux's file is built on an older distribution than the
   author's, since a Linux program runs only where the system library it was built against is as new or newer.
3. **Development runs the compiled code too.** The modules are compiled in place, and a build script recompiles only
   what changed. A guard keeps the tests from running stale compiled modules: Python loads a compiled module rather
   than its `.py` file when both are there, so an edit without a rebuild would otherwise go unnoticed. Its details
   are settled when it's built.
4. **The compiled scoring gives the same results as Python's:** no fused multiply-add (`-ffp-contract=off` with gcc,
   `/fp:precise` with Microsoft's compiler), and the operations whose C version rounds differently written out
   (`_floor`, `_floor_divide`).
5. **New dependencies, for building only:** Cython and setuptools for the compiled modules, and PyInstaller for the
   release. They are added to `environment.yml` with the build script and with the release build respectively. The
   program itself still needs only PyYAML, openpyxl and odfpy.

Rejected:

* **The PyPy folder:** no standard tool makes it a single file. It was also slower with 8 processes on every input
  measured on Windows.
* **Compiling only for releases,** with development running the plain Python: the author's long schedules, run one
  after another, would be 1.3–1.5 times slower than before the rewrite.
* **Nuitka** instead of PyInstaller: it compiles the whole program, but with every value still a Python object, as
  mypyc did. The speed comes from the typed scoring, which Cython already compiles.

## Consequences

* **One file to open,** on Windows and Linux. A single PyInstaller file unpacks itself into a temporary folder at
  each start, which takes a second or a few. If that, or antivirus programs flagging it, turns out to be a problem,
  the fallback is the same build as a folder inside an installer.
* **The parallel search in a bundled program** needs `multiprocessing.freeze_support()` at the program's start, since
  each spawned process starts from the same file.
* **Unsigned files warn at first:** Windows shows "Windows protected your PC" for an unsigned program from the
  internet until the user chooses to run it anyway. macOS blocks it until the user allows it in its settings. Signing
  costs money, and is left open.
* **Development needs a C compiler:** gcc on Linux, and Microsoft's Build Tools on Windows. The `.pxd` files must be
  kept in step with the modules. A mismatch in a signature stops the build; a missing type only costs speed.
* **The compiled code has pitfalls only the generated C shows.** Examples are Cython's `//` on floats rounding
  differently from Python's, and an untyped call silently keeping a loop in Python objects. Running the tests under
  both interpreters covers it: CPython runs the compiled modules, and PyPy, which can't load them, the plain Python.
* **PyPy stays a development interpreter** ([ADR 0033](0033-pypy-for-development-runs.md), points 1–3): the code
  stays Python 3.11-compatible, and the tests run under both. Only its place in the distribution is superseded.
