# Command line

Source: [`src/tinyscheg/cli.py`](https://github.com/3-kids-wearing-a-trenchcoat/TinyScheg/blob/main/src/tinyscheg/cli.py)

> [!NOTE]
> **Implemented**, and covered by tests (`tests/test_cli.py`).

## Usage

From the repository root, with the `tinyscheg` environment activated
(see [Development setup](../how-to/development-setup.md)):

```bash
python src/main.py [-h] INPUT [-o OUTPUT] [-j JOBS] [--role-aware-bound {auto,on,off}]
```

* `-h`, `--help` — list the options with a short description of each, and exit.
* `INPUT` — the YAML input file (see [Input format](input-format.md)).
* `-o OUTPUT`, `--output OUTPUT` — the schedule file to write. Its extension sets the format (see
  [Output format](output-format.md)); `.csv`, `.xlsx` and `.ods` are supported, in any case. If omitted, the schedule is
  written next to the input, named after it: `shifts/week1.yml` → `shifts/week1_schedule.csv`.
* `-j JOBS`, `--jobs JOBS` — how many processes search in parallel
  ([ADR 0041](../decisions/0041-parallel-search-with-the-sequential-result.md)): a whole number of at least 1, by
  default one per physical core ([ADR 0043](../decisions/0043-one-process-per-physical-core.md), counted as
  [ADR 0062](../decisions/0062-counting-physical-cores-without-psutil.md) says; one per processor the operating system
  reports if the cores can't be counted). The schedule is the same either way; `--jobs 1` searches
  in a single process. With 8 processes on 8 cores, the search was about 7.6 times faster than with one
  (2026-11-15, on a desktop); on a laptop with 12 cores, 12 processes did best, held back by heat
  ([ADR 0043](../decisions/0043-one-process-per-physical-core.md)).
* `--role-aware-bound {auto,on,off}` — whether the search's whole-slot bound limits each worker to the slots they can
  fill ([ADR 0046](../decisions/0046-whole-slot-sets-from-each-workers-own-domain.md),
  [ADR 0047](../decisions/0047-choosing-the-role-aware-bound.md)): faster where roles and unavailability narrow who
  can fill what, up to about a third slower where they don't. `auto` chooses from how the input narrows the domains.
  It overrides the input's `role_aware_bound` setting, which is `auto` if omitted: an option given on the command line
  always wins over the same option in the input. The schedule is the same either way. What was used is said on
  standard error before the search, e.g. `tinyscheg: role-aware bound: on (chosen from the input)`.

An existing file at the output path is replaced, but only once a schedule has been found: if anything goes wrong, no
file is written and an existing one is left as it was.

The schedule written is the **best** legal one: the one with the lowest
[penalty](../explanation/scoring.md), found by [branch and bound](../explanation/search-algorithm.md#branch-and-bound-the-pocket).
The search runs to the end, with no limit, which can take a while: for the 24-hour `exampleInput.yml`, about half a
second in parallel and 2 seconds in one process with the scoring compiled
([Development setup](../how-to/development-setup.md#compiling-the-scoring); 14 s in one process without it), and
much longer for longer schedules: 48-hour schedules took from minutes to hours before the scoring was compiled. These
were measured on the laptop TinyScheg has been developed on since 2026-11-16 (2026-12-14; the 48-hour times in
November, [Speeds on the two machines](../explanation/future-work.md#speeds-on-the-two-machines-2026-11-16)). Its progress is shown as
it goes (below), and Ctrl+C stops it, writing the best schedule found so far ([Stopping early](#stopping-early-ctrlc)). In parallel, the progress and the node counts are
those of all processes together, and differ a little from run to run; the schedule doesn't.

If the input has a [history](input-format.md#history), workers of a previous schedule who are no longer in the input
are named in a warning on standard error first (`tinyscheg: warning: ...`); the run goes on.

While it runs, its progress is shown on standard error
([ADR 0035](../decisions/0035-search-progress-and-keeping-the-best-on-interrupt.md)). On a terminal, it's a block of
two lines redrawn in place: the best schedule found so far, and how far the search has got:

```
best:     penalty 20.26 (likes 3.52, workload 32.76, rest 0.41), found after 0:11
progress: 82.9% finished, 241,664 nodes, 0:11 elapsed, about 0:02 left (rough)
```

* **Finished** is the share of the search space the search has finished: each partial schedule's share is split
  equally among the workers tried for its next slot, and a branch's share counts once the branch is searched to the
  end or pruned. It only rises, reaches 100% when the search ends, and can jump when a large branch is pruned.
* **Time left** is the time elapsed times the share left over the share finished, shown once `ESTIMATE_MIN_FINISHED`
  (1%) is finished. It's rough: the most promising workers are tried first, so the early branches take longest and
  the later ones are pruned fast, and the estimate starts high and improves as the run goes on.
* The block is redrawn at most every `REDRAW_SECONDS` (0.25 s), each line cut to the terminal's width. When the
  search ends, it stays as last drawn, ending in `done` (or `interrupted`), and the summary follows. Where the
  terminal doesn't understand the codes for redrawing several lines, one line is redrawn instead, the progress
  first: `82.9% finished, 241,664 nodes, 0:11 elapsed, about 0:02 left (rough) | best 20.26 after 0:11`.

When standard error isn't a terminal (redirected to a file, say), each better schedule found is reported on a line
of its own, with the seconds since the search started, and a progress line every `PLAIN_PROGRESS_SECONDS` (60 s):

```
tinyscheg: found penalty 20.37 after 0 s
tinyscheg: found penalty 20.35 after 2 s
tinyscheg: found penalty 20.28 after 10 s
tinyscheg: found penalty 20.26 after 11 s
tinyscheg: 81.3% of the search finished after 60 s, 9,118,208 nodes, about 14 s left (rough)
```

(These examples are from the example in one process without the compiled scoring, ending before a minute; the last
line is from a longer run. A schedule better by less than the decimals shown can repeat the line before it.)

The best schedule is often found long before the search ends: the rest of the time goes into making sure nothing
beats it. When it ends, two lines are printed on standard output: what was written, and the schedule's penalty —
lower is better — with its three parts before weighting, e.g.:

```
wrote exampleInput_schedule.csv: 12 shifts, 17 slots, 9 workers
penalty 20.26 (likes 3.52, workload 32.76, rest 0.41), the best possible
```

A character standard output's encoding lacks, such as a letter in a path outside the Windows code page when the
output is redirected, is written as an escape such as `\u0141` (`STDOUT_ENCODING_ERRORS`), as standard error does,
rather than stopping the program.

The penalty and each part are at least 0, each part in its own units ([Scoring](../explanation/scoring.md)); only
differences between schedules mean anything. They're shown to `PENALTY_DECIMALS` (2) decimals; the
seconds in plain progress lines to `ELAPSED_DECIMALS` (0), and the share finished to `PERCENT_DECIMALS` (1).

After the summary, the next period is checked
([ADR 0042](../decisions/0042-warn-when-the-next-period-cant-be-filled.md)): the same input a whole number of days
later, covering the same hours (right after a 24- or 48-hour period), with this schedule as the last part of its
history. If it has no legal schedule, a warning follows on standard error; nothing is printed if it can be filled:

```
tinyscheg: warning: after this schedule, the next period with the same parameters (2025-01-02 00:00–2025-01-03 00:00) has no legal schedule
```

The schedule is written all the same, with the same exit code: the warning is a chance to add workers, or change the
schedule by hand, before the next one is due. It assumes the next period has the same workers and posts; the real
one may differ. The check is a search for any legal schedule, not the best, and gives up after about
`NEXT_PERIOD_CHECK_NODES` (500,000) steps, a few seconds at most; if it does, a note says it couldn't tell.

With a [history](input-format.md#history), the schedule is searched as the continuation of the previous ones
([ADR 0031](../decisions/0031-history-as-the-filled-part-of-one-schedule.md)): the file written holds the new period
only, and the counts are the new period's, but the penalty is that of the whole schedule, history included, so it
isn't comparable with a run without one.

### Stopping early (Ctrl+C)

Ctrl+C stops the search. If it has found a schedule by then, the best one found so far is written as usual, and the
summary says that it isn't proven the best, and how much of the search was finished:

```
wrote exampleInput_schedule.csv: 12 shifts, 17 slots, 9 workers
penalty 20.26 (likes 3.52, workload 32.76, rest 0.41), the best found before the search was interrupted, not proven the best (82.9% of the search finished)
```

The exit code is still 130, so a script can tell that the run didn't finish. If no schedule has been found yet,
nothing is written: `interrupted before any schedule was found; no schedule written`.

## Errors

Every problem is reported on standard error, prefixed with `tinyscheg:`, and nothing is written.

* **Unsupported output format** — checked before anything else, so a long search doesn't end in a typo:
  `unsupported output format ".txt" (supported: .csv, .xlsx, .ods)`.
* **Missing or unreadable input file** — `can't read week1.yml: No such file or directory`.
* **Invalid input** — every problem found, each naming where it is (see [Input format](input-format.md#errors)).
* **No legal schedule** ([ADR 0011](../decisions/0011-no-output-for-infeasible-inputs.md),
  [ADR 0020](../decisions/0020-report-where-infeasibility-was-found.md)), described by what was encountered:
    * slots no worker can fill, and shifts that can only be filled by putting together workers who must never share
      a shift ([ADR 0061](../decisions/0061-workers-who-must-never-share-a-shift.md)), found before the search, all
      listed:
      ```
      tinyscheg: no legal schedule exists:
        - no worker can fill desk, 2025-01-02 08:00–12:00 (role "supervisor")
        - front gate, 2025-01-02 02:00–05:00 can only be filled by putting together workers who must never share a shift (Jill and Jeff)
      ```
    * otherwise, how far the search got and the slot it was stuck on:
      ```
      tinyscheg: no legal schedule exists; the search filled at most 2 of 4 slots, and got stuck at gate, 2025-01-01 04:00–08:00 (role "any")
      ```
      This is where the search found out, not necessarily the cause, which may be a slot or two later. The search
      fills the most constrained slots first, so it usually gets stuck early, at or near the bottleneck.
* **Interrupted** (Ctrl+C) before the search, or before it found any schedule — `interrupted; no schedule written`,
  or `interrupted before any schedule was found; no schedule written`. Interrupted after it found one, the best
  schedule found so far is written ([Stopping early](#stopping-early-ctrlc)).

## Exit codes

| Code | Meaning |
|------|---------|
| 0    | A schedule was written. |
| 1    | The input is valid, but no legal schedule exists. |
| 2    | Invalid arguments or input, or the input or output file couldn't be read or written. |
| 130  | Interrupted with Ctrl+C: the best schedule found so far was written, if the search had found one. |
