# Development setup

> [!NOTE]
> **Implemented.**

## Requirements

* [Conda](https://docs.conda.io/) (Miniconda, Miniforge or Anaconda)
* Git
* A C compiler, to compile the scoring: gcc on Linux (on Fedora, `sudo dnf install gcc`; on Debian and Ubuntu,
  `sudo apt install build-essential`), Microsoft's C++ Build Tools on Windows

## Setting up

1. Clone the repository and enter it:
   ```bash
   git clone <repository-url>
   cd TinyScheg
   ```
2. Create the Conda environment from `environment.yml`. This installs Python 3.13 and the project's dependencies:
   ```bash
   conda env create -f environment.yml
   ```
3. Activate the environment:
   ```bash
   conda activate tinyscheg
   ```
4. Compile the scoring (see [Compiling the scoring](#compiling-the-scoring)):
   ```bash
   python tools/build_scoring.py
   ```

## Running code

With the environment activated, run scripts with plain `python` from the repository root:

```bash
python src/main.py exampleInput.yml
```

This writes `exampleInput_schedule.csv` next to the input; see [Command line](../reference/command-line.md) for the
options.

The code is the `tinyscheg` package in `src/tinyscheg/` (see
[Architecture](../explanation/architecture.md#code-layout)), and modules import each other by full package path
(e.g. `from tinyscheg.timing.datetime_range import DateTimeRange`). Running `src/main.py` puts `src/` on the import
path automatically. For anything else, such as `python -c` or an interactive session, set `PYTHONPATH`:

```bash
PYTHONPATH=src python -c "from tinyscheg.timing.datetime_range import DateTimeRange"
```

## Compiling the scoring

> [!NOTE]
> **Implemented.** See [ADR 0064](../decisions/0064-cpython-with-compiled-scoring-in-one-file.md).

Four of the scoring's modules take most of the search's time: `constants`, `penalty`, `whole_slots` and
`incremental`, in `src/tinyscheg/scoring/`. Each has a `.pxd` file beside it, declaring C types for
[Cython](https://cython.org/), which compiles them into extension modules in the same folder. CPython then loads
those instead of the `.py` files and runs the search about 6 times faster (the example in one process: 2.2 s against
14.2 s, 2026-12-14), with exactly the same results. PyPy can't load them and runs the `.py` files.

```bash
python tools/build_scoring.py          # compile what changed since the last build
python tools/build_scoring.py --force  # compile everything again
python tools/build_scoring.py --clean  # remove the compiled modules: CPython runs the plain Python
```

A first build takes about 20 seconds, one module after a change about 6, and nothing changed under a second. The
generated C and the compiler's files go into `build/`, and the extension modules (`.so` on Linux, `.pyd` on
Windows) beside the sources; git ignores both.

**Rebuild after editing any of the four modules or a `.pxd` file.** Python loads an extension module rather than
its `.py` file whenever both are there, so until the rebuild, CPython silently runs the old code. The tests guard
against it: they stop before running if a compiled module doesn't match its sources (`tests/conftest.py`), and their
header says whether the scoring under test is compiled. Running the program or a tool doesn't check.

When editing these modules:

* **Keep the `.pxd` file in step** with its module: a changed signature or attribute must change there too. A
  mismatch stops the build; a variable left untyped only costs speed, sometimes a lot, without any error.
* **Some operations compile differently from Python's:** Cython's `//` on two C doubles rounds unlike Python's
  (`1.0 // 0.1` is 9.0 in Python, 10.0 compiled), so the modules call `_floor_divide` and `_floor` instead; and
  `math.floor` stays a call into Python. Running the tests under both interpreters catches such differences, since
  PyPy runs the plain Python.
* Types come from the `.pxd` files alone, not from the annotations, and indexing isn't bounds-checked in the
  compiled code: an index out of range there is a crash rather than an `IndexError`.

## Running the tests

Tests live in `tests/` and use pytest. With the environment activated, run them from the repository root:

```bash
python -m pytest
```

`pyproject.toml` puts `src/` and `tools/` (the development tools the tests share, such as the independent
hard-constraint checker) on pytest's import path, so no `PYTHONPATH` is needed.

The tests are also run under PyPy, which runs the plain Python of the compiled modules; see
[Using PyPy for development runs](use-pypy.md).

## Updating dependencies

Dependencies are listed in `environment.yml`. After changing it, update the environment with:

```bash
conda env update -f environment.yml --prune
```

## Viewing the docs

The docs are plain Markdown in `docs/` and can be read directly on GitHub. They can also be viewed as a website,
built with [MkDocs](https://www.mkdocs.org/) and the [Material](https://squidfunk.github.io/mkdocs-material/) theme
(both installed by `environment.yml`).

To browse the docs locally, run from the repository root:

```bash
mkdocs serve
```

and open <http://127.0.0.1:8000>. The site reloads automatically whenever a file in `docs/` or `mkdocs.yml` changes.

To check the docs for broken links and other problems, build them in strict mode, which turns warnings into errors:

```bash
mkdocs build --strict
```

The built site goes into `site/`, which is ignored by git.

When adding a page, also add it to `nav` in `mkdocs.yml`. Write docs so they render correctly both on GitHub and
on the site: link to other pages with relative links, and link to files outside `docs/` (such as source files) with
full GitHub URLs.
