# Project: TinyScheg
TinyScheg is a shift scheduler meant to automate the creation of fair shift schedules for any group of workers.
Given a set of workers, a set of posts that need to be manned and a time period, it produces a schedule that satisfies
all hard constraints (availability, roles, minimum rest between shifts) while being as fair as possible and taking
workers' personal preferences into account.

The core approach is to treat scheduling as a **constraint satisfaction problem (CSP)** combined with a **scoring
(penalty) system** that quantifies how good a (partial) schedule is. The score is monotone along the search, which
allows pruning partial assignments that are guaranteed to be no better than the best complete schedule found so far.

Input is a YAML file (see `exampleInput.yml`), output is a time-by-post grid written as CSV, XLSX or ODS
(see `docs/reference/output-format.md`).

## Project Status
* The project has been developed on-and-off over several years and through several iterations
  (an earlier Java version existed and was deleted from the repository on 2025-10-21).
  The current iteration is Python, started October 2025.
* The code runs end to end and is covered by tests: after an audit found bugs throughout (2026-11-10), it was
  rebuilt module by module. It isn't released yet; `docs/roadmap.md` lists what's left before version 1.0.
  Tests don't cover everything, so still verify a piece of existing code before relying on it.
* The design reflects the plans made so far. These plans are **open to revision** — they are a starting point, not a
  commitment.

## Roadmap
`docs/roadmap.md` is **the reference point for what needs to be done and in what order**. When starting a session
without context, read it first to see where the work stands and what the next step is.
* Tick a step's checkboxes in the same commit as the work that completes it, and keep the progress line accurate.
* New scheduled work goes into the roadmap, in its place in the order.
* Anything deferred goes into **both** the roadmap's "Later" section and `docs/explanation/future-work.md`.

## Documentation
The docs in `docs/` are the **source of truth** for TinyScheg's design. Start at `docs/index.md`.
They follow the [Diátaxis](https://diataxis.fr/) structure:
* `docs/how-to/` — task-oriented guides (e.g. development setup)
* `docs/reference/` — input/output formats and an API reference for every module in `src/`
* `docs/explanation/` — architecture, domain model, CSP formulation, search algorithm, scoring, glossary
* `docs/decisions/` — Architecture Decision Records (ADRs), one per design decision

Docs rules:
* The docs describe **intended** behaviour. Where code doesn't match the docs, that's a bug — don't "fix" the docs to
  match buggy code without asking.
* Every section describing behaviour carries an implementation-status alert (Implemented / Partially implemented /
  Not yet implemented, see the legend in `docs/index.md`). Keep these markers, and the status table in
  `docs/index.md`, accurate as code changes.
* When code changes add or change behaviour, update the relevant reference and explanation pages. This can be
  postponed until after the implementation has been made, verified and approved, but must not be forgotten.
* Record new design decisions as new ADRs. ADRs aren't edited after being accepted (other than their status); a
  changed decision gets a new ADR that supersedes the old one. See `docs/decisions/README.md`.
* The docs use GitHub-flavored Markdown, including GitHub alerts (`> [!NOTE]`), `$...$` / `$$...$$` math and
  Mermaid diagrams. In math, write `\lbrace` / `\rbrace` instead of `\{` / `\}`, which GitHub can mangle.
* The docs are also built into a site with MkDocs + Material (`mkdocs.yml`). When adding a page, add it to `nav` in
  `mkdocs.yml`. Link to files outside `docs/` with full GitHub URLs, since relative links outside `docs/` break on
  the site. After changing the docs, check them with `mkdocs build --strict`.

## Knowledge Sources
The docs were migrated from notes in the Zettelkasten, the author's personal notes outside this repository, which are
now superseded by `docs/`: if they disagree with `docs/`, `docs/` wins.
The Zettelkasten is still the **original source** everything was rebuilt from. When the original intention behind a
design is unclear or ambiguous, consult the relevant note (e.g. `251028122014.md` for scoring, `251021115839.md` for
the roadmap, `251021115817.md` for the dev log) and bring what you find to me.
* The Zettelkasten is **read-only** — never modify it unless explicitly asked.
* It contains many unrelated notes, as well as stale notes from earlier iterations of TinyScheg (notes with IDs
  starting with `20250305` describe the deleted Java version).

## Stack
The program is written in Python 3.13, using the Conda environment `tinyscheg` defined in `environment.yml`.
Development runs (tests, benchmark, audit, tuning) also use PyPy 3.11, about 3 times faster with identical results
(ADR 0033, `docs/how-to/use-pypy.md`): it's set up in `.pypy/` by `python tools/setup_pypy.py`. So the code must stay
**Python 3.11-compatible**, give exactly the same results on both interpreters (add lists of floats in the scoring
with `math.fsum` or plain loops, never `sum()`), and close files explicitly (`with open(...)`). Run the tests under
both: `conda run --no-capture-output -n tinyscheg python -m pytest` and `.pypy/bin/pypy3 -m pytest`.
The scoring's hot modules, those with a `.pxd` file beside them in `src/tinyscheg/scoring/` (C types for Cython), are
compiled for CPython in place by `python tools/build_scoring.py` (ADR 0064, `docs/how-to/development-setup.md`),
which recompiles only what changed; CPython then runs them compiled (about 6 times faster), PyPy as plain Python.
After editing any of them or a `.pxd` file, rebuild before running anything on CPython: the tests refuse to run on a
stale build, but `src/main.py` and the tools don't check. Keep each `.pxd` file in step with its module, and mind
the operations that compile differently from Python's (e.g. `//` on floats, see the how-to).
The program's third-party dependencies are PyYAML (input) and openpyxl and odfpy (XLSX and ODS output), all pure
Python (psutil was dropped by ADR 0062). Cython and setuptools are used only to compile the scoring, MkDocs,
Material and markdown-callouts only to build the docs, and pytest only for testing.
New libraries should only be introduced under one of the following circumstances:
* A feature can't be implemented using the existing libraries.
* Implementing a feature with existing libraries would be less efficient.
* Implementing a feature with a new library would be "cleaner" in terms of readability.

If you want to add a new library or module, you must first explain to me why you want to do it, whether or not a
feature _could_ be implemented without introducing this new library and if so what implementing it with existing
libraries might look like.
You may only add this library or module after my explicit permission.
If you get this permission, make sure to also update `environment.yml` to reflect the change.

## Working rules
* Each modification to the code (be it changing, adding or deleting) must be briefly explained and applied only after
  my explicit permission.
* When editing, make the smallest change that solves the request.
* Do not rename files or reorganize directories unless asked.
* Commit changes you've made according to the Git Usage Rules outlined below.
* If you create new files under `/src` or `/docs`, add them to git.
* If something is ambiguous, inspect the existing code and follow its current patterns.
* If there is more than one sensible way to accomplish a task, offer both as options, list pros and cons for each
  approach, recommend one of these approaches and ask me which one to go with.
* No hard-coded values: every tunable value or parameter (weights, factors, defaults, thresholds) is a named
  constant, defined once, even if it's never expected to change. Don't assume the mathematics is final; changing a
  value should be a one-line change.
* Type hints required on all functions.
* Stick to PEP 8, with a 120 character line limit.
* Do not install Python packages yourself, I will handle that.
* Code should be readable. To that end:
  * Give variables meaningful names
  * Split long functions into smaller functions whenever practical
  * Add annotations at any point in which the code is not simple to understand
* Code should be split into sensible packages according to their domain and in a way that keeps dependency "flowing"
  in one direction.
  Ask me before creating a new package or moving a piece of logic from one package to another, and justify your request.
* Include docstrings. For simple functions and classes, one-line docstrings are enough.
  For non-trivial functions, docstrings should be of the following format:
  ```
  """
  Short description of the function
  :param x: specify what input parameter x is and what's its type
  (there should be one param line for each input parameter)
  :return: what this function returns
  """
  ```
* Use neutral, general-purpose scheduling language ("workers", "posts", "shifts") in code and documentation.
  TinyScheg is meant for any scheduling situation; don't tie it to a specific organization or domain.
* Leave TODO comments alone unless they're directly relevant to the task at hand.

## How to run
Code is run with the `tinyscheg` Conda environment (`environment.yml`). I work with it activated
(`conda activate tinyscheg`) and run scripts with plain `python`.
Since your shell state does not persist between commands, activation won't carry over for you. Instead, always run
code through the environment explicitly: `conda run --no-capture-output -n tinyscheg python <args>`
(e.g. `conda run --no-capture-output -n tinyscheg python src/main.py exampleInput.yml -o schedule.csv`;
see `docs/reference/command-line.md`).
In your shell, `conda` is a shell function copied from my profile without the `CONDA_EXE` variable it relies on, so
`conda run ...` fails with "bash: command not found". Call the executable instead: `/usr/bin/conda run ...` in place
of `conda run ...` in every command in this file. MkDocs runs the same way:
`/usr/bin/conda run --no-capture-output -n tinyscheg python -m mkdocs build --strict`.
The code is the `tinyscheg` package in `src/tinyscheg/`, split into subpackages by domain (see
`docs/explanation/architecture.md#code-layout`). Modules import each other by full package path
(e.g. `from tinyscheg.timing.datetime_range import DateTimeRange`). Running `python src/main.py` puts `src/` on the
import path automatically; for anything else (such as `python -c`), set `PYTHONPATH=src`.
Tests use pytest (a development-only dependency in `environment.yml`) and live in `tests/`. `pyproject.toml` puts
`src/` and `tools/` (development tools, outside the package) on pytest's import path, so run them from the
repository root:
`conda run --no-capture-output -n tinyscheg python -m pytest`.

## Git Usage Rules
When working on this repository, you MUST follow these rules:

### Branching
* Work on the single existing branch that isn't `main`. Consolidate work onto that one working branch rather than
  juggling several in parallel.
* Exception: with my permission, a piece of work (e.g. a speed-up that's kept only if it proves worthwhile) may get
  its own dedicated branch split from the working branch (`dev`), one at a time. When it's done, and again only with
  my permission, either merge it into the working branch and then delete it, or discard it outright (delete it
  unmerged, recording its outcome on the working branch).
* If no such branch exists (e.g. the previous one was merged and deleted), create a new one from `main`.
* If a branch exists and you are not sure whether you should use it or not, ask before continuing.
* Before applying git operations, make sure you're on the intended branch, as I may merge and delete branches and
  forget to notify you. If that happens, you may recreate the branch.
* NEVER work directly on `main`.

### Allowed Git Operations
You are allowed to:
* `git checkout -b <branch>` (if needed)
* `git checkout <branch>`
* `git add`
* `git commit`
* `git revert` (only for commits on your branch)
* `git merge <branch>` — LOCAL merges into your working branch only (e.g. consolidating another feature branch onto
  it). Never into `main`.
* `git branch -d <branch>` / `git branch -D <branch>` — only for a dedicated branch split from the working branch (see
  Branching), and only with my permission.

### Forbidden Git Operations
You are STRICTLY FORBIDDEN from:
* `git push`
* `git rebase`
* `git cherry-pick`
* `git pull` (unless explicitly instructed)
* Any operation that affects the `main` branch (including merging into it)

### Safety Rules
* Never delete branches, except a dedicated branch as described under Branching, with my permission.
* Never rewrite history (`rebase`, `commit --amend`, etc.).
* Only modify files relevant to the current task.
* Keep commits small and descriptive.

### Summary
You may make local commits, and local merges between feature branches, on your own working branch.
You may NEVER integrate your changes into `main` or interact with remotes.
