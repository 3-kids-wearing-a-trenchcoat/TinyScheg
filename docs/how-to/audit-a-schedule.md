# Auditing a schedule

> [!NOTE]
> **Implemented**, and covered by tests (`tests/test_audit.py`, `tests/test_audit_sample.py`).

The [schedule audit](../explanation/schedule-audit.md) is a development tool that lists, for each worker, the
grievances they could point to in a schedule, with the facts behind each and the changes that would remove it. These
steps assume the `tinyscheg` environment is activated, from the repository root (see
[Development setup](development-setup.md)). The tools live in `tools/`, outside the `tinyscheg` package, so `src/`
has to be put on the import path with `PYTHONPATH=src`. They run fastest with the scoring compiled
([Development setup](development-setup.md#compiling-the-scoring)) or on [PyPy](use-pypy.md), with the same results.

## Audit one schedule

1. Write a schedule (as CSV here; XLSX and ODS work the same):
   ```bash
   python src/main.py exampleInput.yml -o schedule.csv
   ```
   This finds the best schedule, which takes a few seconds (see [Command line](../reference/command-line.md)).
2. Audit it against the same input:
   ```bash
   PYTHONPATH=src python tools/audit.py exampleInput.yml schedule.csv
   ```

An audit of the example takes about a second and a half. The report starts with how far the search for fixes
reached, then has a card per worker, in input order. A card gives the worker's facts (shifts and hours, availability,
rests, partners, liked pairings), then each grievance: what it points to, what it's measured against, and its size.
Two cards from the example's best schedule (2026-12-10), with the long lines wrapped:

```
fixes searched up to 3 changes

Jack: 1 shift, 4 h; available 22 h (of 24 h with a post staffed)
  rests: none
  partners: none; liked pairings: 0
  grievances: none

Siduri: 2 shifts, 6 h; available 24 h (of 24 h with a post staffed)
  rests: 10 h
  partners: Gilgamesh ×1; liked pairings: 0
  grievances:
    - rest: 1 rest shorter than the typical rest of 4.17 h per hour of the shift before it
        10 h, between front gate 2025-01-01 03:00–06:00 (with Gilgamesh) and front gate 2025-01-01 16:00–19:00:
          2.5 h short, after a 3 h shift (3.33 h per hour of it), of the typical 12.5 h after a shift this long
      harmless fix (3 changes, removes 1 event): swap Gilgamesh's front gate 2025-01-01 03:00–06:00 with Jeff's
        front gate 2025-01-01 06:00–07:00; swap Jeff's front gate 2025-01-01 13:00–16:00 with Gilgamesh's front
        gate 2025-01-01 19:00–22:00; swap Siduri's front gate 2025-01-01 16:00–19:00 with Enkidu's front gate
        2025-01-01 19:00–22:00
```

Each grievance ends with one of these:

* its smallest **harmless fix**: changes that remove events without making anyone's own situation worse;
* its **transfers**, fewest changes first: changes that remove events but create others, each with what it creates
  and for whom. All of them are listed, so a card can be long: on the example's best schedule, Jill's three
  grievances have 19, 6 and 14;
* "no fix of up to K changes".

A grievance whose events all lie in the history says that no change can reach it instead. After the grievances, a
note may say that the worker's shortest rest could have been longer at no one's expense. What each kind of grievance
means, and how fixes are found, is in [the audit's explanation](../explanation/schedule-audit.md#grievances).

The report ends with a table of counts, per worker and per kind. In brackets, each cell splits the events by their
grievance's fix, and counts those in the history:

```
events by kind (with a harmless fix / only transfers / no fix of up to 3 changes / in the history)
           load         rest         disliked partner  missing like
Jack       0            0            0                 0
Jill       1 (0/1/0/0)  1 (0/1/0/0)  0                 1 (0/1/0/0)
...
Siduri     0            1 (1/0/0/0)  0                 0
```

Nothing is added across kinds, and the workers aren't ranked: either would need a rule for weighing one kind against
another, which the audit leaves to whoever reads it.

### Options

* `--max-changes K`: how many moves and swaps the search for fixes reaches, 3 by default. Each step further takes
  much longer on large schedules; `--max-changes 0` turns the search off, leaving only the grievances and the table.
* `--json`: the same report as JSON, for tools (as `tools/tune.py` reads it).

The audit exits with 1 if the schedule breaks a hard constraint (listing the violations), and with 2 if the files
can't be read or don't match each other.

### With a history

If the input has a [history](../reference/input-format.md#history), the schedule is audited together with it, as one
schedule. The report's first line says how many previous schedules it includes and how many slots no fix may change.
The cards and the table cover the history too, and fixes change only the new period.

## Compare the audit with the internal penalty

```bash
PYTHONPATH=src python tools/audit_sample.py exampleInput.yml -n 20
```

This makes 20 legal schedules (the default) by shuffling the workers' order before the search, keeping the first
schedule each search finds rather than the best, and audits and scores each. On the example it takes about 8 seconds.
It lists them, lowest penalty first, with each kind's events and, in brackets, how many harmless fixes remove:

```
each kind's events (that harmless fixes remove); fixes searched up to 3 changes
seed   6: penalty 25.42  load 3 (3), 6.3 h more  rest 4 (3), 6.42 h short  disliked partner 1 (1)  missing like 5 (4)
seed   2: penalty 25.62  load 3 (3), 5.85 h more  rest 4 (4), 4 h short  disliked partner 0 (0)  missing like 2 (2)
...
```

It ends, kind by kind, with the rank correlations between the penalty and the events (all of them, and those
harmless fixes remove; for load and rest, in hours too), and the **disagreements**: schedules among the best quarter
by penalty that still have events of that kind with a harmless fix, named by the seed of their shuffle (see
[sampling](../explanation/schedule-audit.md#sampling) for what they show).

`--max-changes K` works as in the audit. The sampler exits with 1 if the input has no legal schedule.

The audit's constants (how far the fix search reaches by default, how much of a shift counts as a load event, how
many decimals are shown) are at the top of `tools/audit.py`, and the sampler's at the top of `tools/audit_sample.py`.
