# 0063. The graphical interface as a local web page

**Status:** Accepted (2026-12-14).

## Context

A graphical interface is a condition for the first release (the author, 2026-12-09): few would use TinyScheg through
the command line and input files. Its plan ([roadmap](../roadmap.md#phase-15-a-first-release-version-10), Phase 15's
step 4) has two parts: the search as a separate program that the interface starts and reads lines from (4a), and the
interface itself (4b). The toolkit was left open on 2026-12-10, between two candidates:

* **A web page** served by the program to this computer only and opened in the browser by itself. The author's
  condition: it must open by itself on launch, with nothing to type.
* **Qt** (PySide6), a desktop toolkit. The author was open to it, but wary of how it copes with later changes.

The platform checks (Phase 15's step 3) then showed that the toolkit constrains the packaging. Qt runs only on
CPython; with it, a PyPy release would have to ship both interpreters, CPython for the interface and PyPy for the
search. A web page needs nothing beyond Python's standard library (a local HTTP server and `webbrowser`), on either
interpreter. PyPy is about 3 times faster than CPython on the search, and with the scoring's hot parts rewritten
(the Cython lab, [future work](../explanation/future-work.md#faster-search-by-non-heuristic-means)), still faster on
long runs than CPython with them compiled.

## Decision

**The graphical interface is a local web page:** the program serves it to this computer only and opens it in the
default browser when it starts. It's built with the standard library alone, and talks to the search through 4a's
lines, like any other interface would.

## Consequences

* **The interface sets no constraint on the interpreter:** the release can use PyPy or CPython, whichever the
  packaging choice (step 3) prefers.
* **No new library;** the page itself is written in HTML, CSS and JavaScript, new to the project.
* **Served to this computer only,** on the loopback address; the server must also refuse requests from other pages
  open in the same browser (for instance by a secret in the address it opens), since any page can send requests to
  a local address.
* **It needs a browser,** which every desktop has, and works the same on Windows, Linux and macOS.
* **Closing the browser tab doesn't stop the program by itself:** how the program learns that the page is gone, and
  when it stops, is part of 4b's design.
