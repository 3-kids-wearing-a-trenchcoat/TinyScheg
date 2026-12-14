# Future work

Ideas and features that have been discussed and deliberately **deferred**; each item would get its own ADR when it's
taken up. Items are listed in priority order. Some have since been taken up, in whole or in part: their status notes
say so, and they keep the measurements and reasoning that led there.

When and in what order items are taken up is in the [Roadmap](../roadmap.md); each item deferred here is also listed
in its "Later" section.

## Schedule history

> [!NOTE]
> **Implemented** on 2026-11-12 ([ADR 0029](../decisions/0029-schedule-history-input.md),
> [ADR 0030](../decisions/0030-history-in-scoring.md), [ADR 0031](../decisions/0031-history-as-the-filled-part-of-one-schedule.md)),
> with the audit across schedules (Phase 7 of the [roadmap](../roadmap.md)). What's still open is below.

Without a history, every run creates a **new** schedule, in which every worker is "fresh". When schedules are created
for consecutive periods (typically 24–48 hours), this causes two problems at the boundary between periods:

* **Rest:** a worker who took the last shift of the previous schedule could be given the first shift of the new one,
  breaking the minimum rest period.
* **Fairness:** workload and rest fairness start over every period, so small imbalances can accumulate across
  schedules.

The solution: the input lists **previous schedules**, each as its input and its schedule file
([output](../reference/output-format.md#reading-the-output-back), which is designed to be read back). Their
assignments are **fixed**: the history is the already-filled first part of one schedule, which the search continues
and which is scored as a whole, from scratch, so the algorithm effectively *extends* the earlier schedules:

* the minimum rest holds across the boundary, as a hard constraint;
* workload is counted over the history and the new period together, relative to each worker's availability in
  each, so a worker who carried more before is given less now, and being away is never a debt;
* the rest after each worker's last history shift counts like any other.

Past short straws are partly compensated: each worker's rest shortfall is squared over the whole schedule, history
included ([ADR 0036](../decisions/0036-rest-targets-from-the-input-convex-per-worker.md)), so a worker who had short
rests is spared more of them. Disliked pairings aren't; making up for them across the parts of the penalty is
[deferred](#compensation-across-the-parts-of-the-penalty).

### A schedule that leaves the next one with no legal schedule

> [!WARNING]
> **Partially implemented.** Found on 2026-11-14. A schedule that leaves the next period **no** legal schedule is
> warned about since 2026-11-16 ([ADR 0042](../decisions/0042-warn-when-the-next-period-cant-be-filled.md)); one that
> leaves it a **worse** schedule, below, is still open.

The search finds the best schedule for its own period, with no regard for the period after it. A first period starts
with every worker rested, which the next one doesn't, and nothing tells the search that work in its last hours limits
who can start the next. In real use, that can be a schedule after which the next one can't be made.

**On the benchmark** (continued for a second day with the first as history, the inputs staffed at the minimum the
first day needs plus 1–2 workers), 6 of the 15 inputs first had no legal second day for some or all of the scorings
tried. Looked at again on 2026-11-15/16:
* **`sweep_01`, `sweep_03`, `sweep_04`:** a flaw in the test. These are 16-hour periods from 16:00 to 08:00, and the
  second ran from 08:00 to midnight, not the same schedule: 12 hours of a desk open 08:00–20:00, against 4 in the
  first. Since 2026-11-16 the second period covers the same hours, a whole number of days later (the author), and all
  three have a legal second day.
* **`sweep_05`, `sweep_09`** (20 hours): the end of the first day had used the holders of a role the gate needs at
  night, so the second day, starting right after, was stuck at its first slot. Starting at the same hours a day later,
  4 hours after the first ends, they have a legal second day.
* **`sweep_08`** (24 hours, so the next day starts right after): the same, at midnight, with the medics; both days
  planned as one schedule could be filled. It's the one benchmark input, at the defaults, the warning catches.
* **The example** (`exampleInput.yml`, 24 hours) does the same with the security holders the front gate needs at night.
  One more worker with the security role would remove the warning, but the example is also the input the default
  weights' trade-offs are checked on ([ADR 0039](../decisions/0039-default-weights-from-the-users-trade-offs.md),
  `tools/tune.py`), and with that worker one of the author's rules no longer holds there: a 2-2-4 costs 0.83 times as
  much as one worker resting at the minimum twice, against 1.38 now (the known limit of looser inputs,
  [Tuning](tuning.md#known-limits)). Left as it is for now (the author, 2026-11-16), to be revisited: keep it, change it
  and re-examine the defaults, or keep the current file as the reference for tuning and tests and give the
  user-facing example the extra worker.

**The decision** (the author, 2026-11-15/16): **warn**, as long as it's computationally cheap, with the next period
assumed to have exactly the same parameters, at the same hours a whole number of days later. Done in
[ADR 0042](../decisions/0042-warn-when-the-next-period-cant-be-filled.md): after writing a schedule, the command line
searches for any legal schedule of the next period, with this one as history, within about 500,000 nodes (a few
seconds at most), and warns if there's none, or notes that it couldn't tell. Measured on the laptop (2026-11-16)
after the best schedule of the example and of every benchmark input: under 1 ms each on CPython (median 0.5 ms), 1–7
ms on PyPy (median 2.6 ms); a check that runs into the node limit, on the hardest legal-schedule
search known, took 2.0 s on CPython and 0.6 s on PyPy. The tuning still counts a setting whose first day leaves no
legal second day as a failure.

A milder form (2026-11-14): a first period that leaves the next a worse schedule than another first period would
have. On `sweep_02`, with the workload weight raised from 0.38 to 1.0, the first day's best schedule no longer had an
avoidable gap of two shifts, but the second day continued from it had 17 complaints with an easy fix instead of none.
From the same first day, every setting gave the same second day, so the difference came from the first day alone; by
the 1.0 setting's own scoring, the two days together were better continued from the 0.38 setting's first day, gap and
all. The best schedule for each period isn't always the best start for the next.

## Explaining infeasibility

> [!WARNING]
> **Not yet implemented.**

When no legal schedule exists, TinyScheg reports that and produces no output (see
[ADR 0011](../decisions/0011-no-output-for-infeasible-inputs.md)). It would help to also say **why**. Cheap checks
before the search can catch many causes, e.g. a slot whose domain is empty right after availability and role
pruning ("no worker with the supervisor role is available on 2025-01-02 04:00–07:00").

Reporting the slots no worker can fill, and the point at which the search ran out of options, is decided
([ADR 0020](../decisions/0020-report-where-infeasibility-was-found.md)). What remains here is a fuller explanation:
further cheap checks (e.g. a shift needing more distinct workers than its slots' domains hold together), or a
minimal set of conflicting requirements.

## Search performance

> [!IMPORTANT]
> **Partially implemented.** Cheapest-first value ordering and a lower bound on workload were implemented on
> 2026-11-11 ([ADR 0024](../decisions/0024-cheapest-first-value-order-and-workload-bound.md)), when search speed
> blocked [tuning](tuning.md), and on 2026-11-12, symmetry breaking within shifts
> ([ADR 0025](../decisions/0025-order-interchangeable-slots.md)) and look-ahead bounds for likes and workload, and on
> 2026-11-15 a workload bound in whole slots ([ADR 0040](../decisions/0040-workload-bound-in-whole-slots.md)). The
> rest below is deferred. Branch and bound runs
> to the end with no limit; it shows its progress, and Ctrl+C stops it, keeping the best schedule found so far
> ([ADR 0035](../decisions/0035-search-progress-and-keeping-the-best-on-interrupt.md)).

Measured on the example on 2026-11-11, with prototypes in which each idea was checked against brute force on small
inputs (before ADR 0024, branch and bound proved the best 24-hour schedule, 17 slots, in about 200 s, but didn't
finish a 48-hour one, 32 slots, in 5 minutes, nor a 72-hour one, 47 slots, in 10):

| Prototype | 24 h: time to prove the best | 48 h: best after 5 min | 72 h: best after 60 s |
|---|---|---|---|
| Before ADR 0024 | 202 s | 2.70 | 3.28 |
| Stronger workload bound | 49 s | 2.70 | 3.22 |
| Cheapest-first value ordering | more than 300 s | 2.54 | 2.90 |
| Both (as implemented) | 93 s | 2.53 | 2.90 (after 1.5 s) |
| Symmetry breaking | — | — | 3.28 |

As implemented then, the command line proved the 24-hour example in about 100 s. Cheapest-first finds good schedules
far sooner, but costs time per step, so on some inputs the bound alone would be faster. Neither finished a 48-hour
schedule. (On 2026-11-15, with everything below and the weights of ADR 0039, the 24-hour example took about 30 s,
9 s on PyPy, in one process, and about 20 s, 5½ on PyPy, with the cheaper bound below; the 48-hour example still
didn't finish in 15 minutes, its progress estimating about an hour. In parallel,
[ADR 0041](../decisions/0041-parallel-search-with-the-sequential-result.md), it takes about 12 minutes on PyPy, its
best schedule found at 9½.)
Still deferred:

* **Symmetry breaking between workers.** Within a shift it's done (ADR 0025): on the one benchmark input with
  interchangeable slots, 43 times fewer nodes (174 s down to 4.5 s); none of the example's shifts have any. Two
  workers identical in every respect (roles, availability, their likes and dislikes, and everyone else's of them)
  could be ordered too, but that's rare and easy to get subtly wrong. Shifts are never interchangeable: in asymmetric
  schedules they differ in length, rest targets and availability.
* **Tighter bounds.** Done on 2026-11-12 for likes (each pair of slots in a shared shift adds at least the cheapest
  pairing its domains allow) and workload (each worker gains at most the hours of the slots they could take). Measured
  on the example and the 15 benchmark inputs, with the best penalty unchanged on every one:

  | | Total time | Nodes | 24-hour example |
  |---|---|---|---|
  | ADR 0024 only | 1172 s | 27.3 M | 168 s |
  | + symmetry within shifts (ADR 0025) | 1027 s | 24.3 M | 172 s |
  | + workload caps only | 1240 s | 24.3 M | 161 s |
  | + likes look-ahead only | 540 s | 9.8 M | 10.5 s |
  | + both (as implemented) | 117 s | 2.8 M | 7.1 s |

  (Run 12 at a time, so times are noisy; node counts aren't. Alone, the caps cost more than they save; with the
  likes look-ahead, they cut the nodes by another 3½ times.)

  Done on 2026-11-15: a workload bound in whole slots
  ([ADR 0040](../decisions/0040-workload-bound-in-whole-slots.md)). Water-filling spreads the remaining work as if
  it could be split finely, and the workload weight multiplies that gap: raising the weight from 0.38 to 1.0
  (2026-11-14) took the search to about 4.5 times the nodes on the tuning inputs (15.6 M to 70 M). Measured, almost
  all of the slack was whole slots; roles and rest between the unfilled slots added about nothing. With the bound,
  every benchmark input gives the same schedules, alone and as day 2, with 3–75 times fewer nodes (see the ADR);
  `confirm_01` takes 4½ minutes instead of 2 hours.

  Done on 2026-11-15, without changing a decision: the whole-slot estimate then cost most of the search's time (76%
  on CPython on the example, 33–56% on PyPy), and at 17–54% of the nodes checked against the pocket, the bound
  without it already pruned. The search now checks that cheaper bound first, computed with the same expression so
  that it's never above the full one, and skips the whole-slot estimate where it already prunes; the estimate's
  inner loop was also rewritten for speed, with the same arithmetic. Every node and schedule stayed exactly the same
  (37 inputs traced, byte for byte); about 1.8 times faster on CPython (the example 31 s to 18 s), and 1.0–1.3 times
  on PyPy, varying from run to run with its just-in-time compiler.

  Still open: a rest look-ahead (none is valid that's cheap, since a worker can always get no further shifts; one was
  found on 2026-11-17, below), caps
  that account for overlapping slots, and whole-slot sets per worker that count only the slots in their own domains
  (tighter, but they'd have to be kept up to date as forward checking narrows the domains). Candidates for
  [Phase 11](../roadmap.md#phase-11-faster-search-through-the-bounds) (2026-11-16): a per-slot rest look-ahead (slots
  no worker can take two of go to different workers, each adding at least the smallest rest increase among those who
  could take it), a workload bound aware of roles, and a cheaper whole-slot bound. Further off: a strong bound used
  only near the top of the tree, with a multiplier per slot and each worker's best set of slots found on its own,
  covering roles, overlaps, rest and workload together; too costly at every node, but the top levels have few nodes
  and a prune there removes the most.

  Measured on 2026-11-16, outside the program (the program's search, with each candidate asked only after its own
  bounds fail, and every run giving exactly the program's schedule), on the example, 12 benchmark inputs of 16–24
  hours and four of 48 (`multiday_02`, `_04`, `_05` and seed 3009):

  | Candidate | Nodes, searched to the end (of the program's) | Slow 48 hours: share finished in 40 million nodes |
  |---|---|---|
  | The whole-slot multiplier found exactly | 0.56–1.00 | `multiday_05` 34×, `multiday_04` 1.8×, seed 3009 1.0× |
  | The rest look-ahead | 0.50–0.99 | seed 3009 2.6×, `multiday_04` 1.1×, `multiday_05` 1.0× |
  | Both | 0.44–0.93 | 34×, 2.0×, 2.7× |
  | Prices per slot (role-aware, too slow as tried) | 0.52–0.99 | (would prune about half the nodes kept) |
  | Prices per slot and rest | 0.42–0.99 | (would prune 53–81% of the nodes kept) |
  | The multiplier started from the parent's | 0.95–1.52 | — |

  Searched for the true best completion at sampled deep nodes, the gap was mostly in workload on the 48-hour inputs
  with scarce roles, and in workload and rest on seed 3009; prices per slot closed a quarter to a third of the
  workload gap, the rest presumably coming from slots too close together for one worker, which no candidate sees.
  The whole-slot bound tries 4.7–5.0 multipliers per node, and on slots of one load, a greedy gave exactly the best
  multiplier's bound on every sample. A strong bound near the top only does little: the pruning that matters is deep
  in the tree. The loose `multiday_02`, with no scarce roles, gained at most 7%.

  Done on 2026-11-17: the whole-slot multiplier found exactly, by tangents
  ([ADR 0044](../decisions/0044-best-whole-slot-multiplier-by-tangents.md)), at about the cost of the five tries it
  replaces; the same schedules, 12% less time on PyPy for the 16 inputs searched to the end, 15% less on CPython's
  small inputs, and 1.3–1.7 times the progress on 48-hour inputs (up to 12% slower where it prunes no more, as on
  `sweep_11`). Computing it from each worker's convex envelope instead gave the same bound but cost far more on PyPy
  (searches about 2.5 times as long as with tangents, and 0.27–0.40 times their progress on 48-hour inputs); it was
  faster only on CPython's small inputs.

  Done on 2026-11-17: the rest look-ahead ([ADR 0045](../decisions/0045-rest-lookahead.md)), asked only where the
  rest of the bound doesn't prune; the same schedules, 4–7% less time on PyPy for the 16 inputs searched to the end
  (`sweep_12` about 35% less), 2.3 and 1.7–1.85 times the progress on seed 3009 and `multiday_04`, and with 12
  processes, 17–20% less time as day 2. Its cost, 4–12% of the search's time, is a loss where no slot's rest cost is
  certain (`multiday_05` 0.85–0.94 times the progress, `sweep_11` 10–13% slower). Left for if it's ever worth it: the
  look-ahead kept up to date incrementally (which slots could add anything, which changes only near each
  assignment), and a quicker test for slots that add nothing (each candidate's nearest slots' deficits, before the
  full increase; about a quarter of the cost on some inputs, none on others). Also left: tuning the tangent search's
  `MU_GROWTH` and `OPTIMUM_GAP` (ADR 0044), which costs up to 12% where it prunes no more (`sweep_11`).

  Done on 2026-11-17: the whole-slot bound's sets from each worker's own domain
  ([ADR 0046](../decisions/0046-whole-slot-sets-from-each-workers-own-domain.md)), the role-aware bound worth its cost
  among those tried (groups of slots with a price each never bound; a price per slot cost too much); the same schedules,
  6–10% less time on PyPy for the 16 inputs searched to the end, 60–71 and 3.5–3.9 times the progress on `multiday_05`
  and seed 3009, and `multiday_05` searched to the end in 689 s (3107 s before ADRs 0044–0046). Where roles and
  availability narrow the domains it prunes much more, but elsewhere its bookkeeping costs up to about a third more time
  (`sweep_06`; `multiday_04` 0.9 times the progress). Then done the same day, as the author asked: a setting to turn
  it on or off, `auto` by default, choosing from how the input narrows the domains
  ([ADR 0047](../decisions/0047-choosing-the-role-aware-bound.md)); right 24 times of 30 on the inputs it was fitted on,
  and 15 of 17 on fresh ones, which had no input where on wins much. To revisit as more inputs are tried.

  Phase 11 step 5 (2026-11-17), the smaller speed-ups, tried outside the program first, one process on PyPy:
  * **Kept: each worker's sets cached in a plain dict** keyed by their counts, instead of `functools.lru_cache` keyed
    by the (load, count) pairs built at every bound (PyPy runs its `lru_cache` as Python code). The same search, node
    for node, and 11–32% less time with the role-aware bound on (`sweep_11` 0.68, `sweep_06` 0.74, `multiday_04`
    0.80, seed 3009 0.85). It was where the bound's cost on PyPy lay: with it on, `multiday_04`'s second period was
    10% slower than with it off; now it's as fast.
  * **The role-aware bound now costs little,** and `auto`'s rule
    ([ADR 0047](../decisions/0047-choosing-the-role-aware-bound.md)) is kept as it is. The comparisons it was fitted
    and checked on, measured again with the plain dict (two rounds, three searches at a time): where on prunes more,
    it still takes far less time (`sweep_08` and `sweep_12` 0.47 of off's, `confirm_01` 0.67); elsewhere the two are
    now within about 5% (the held-out 48-hour inputs 0.99–1.06, against 0.83–0.88 times the progress before). In all,
    51 comparisons: always off 1240 s, always on 1198 s, `auto` 1166 s, choosing right every time 1159 s. `auto` is
    right 37 times, and its wrong choices now cost little. Making it always choose on would be simpler, at about 3%
    more time in all; the author kept the rule (2026-11-17).
  * **Not taken: skipping children whose own penalty already reaches the pocket**, without setting them up (they'd be
    pruned at once: a child's bound is never below its penalty). Correct, but it skipped 0.3–11% of the nodes, and
    the check cost more than it saved: 14–36% slower on `sweep_04`, `sweep_08`, `sweep_11` and `multiday_02`.
  * **Not taken: the whole-slot bound only where the cheap bound is near the pocket's.** Where it prunes, the cheap
    bound isn't much nearer the pocket than where it doesn't: on `multiday_04`'s second period, skipping it 0.5% or
    more below the pocket would save 18% of its calls but lose 3% of its prunes, each a whole subtree; and the gap
    that matters differs by input (1% on `multiday_05`, 2% on `sweep_06`).
  * **Not taken, a lead: each worker's possible extra loads as one sorted list,** their lowest term found by a binary
    search instead of over every combination, with what doesn't change with $\mu$ computed once per bound. The same
    search; 28% less time on CPython (`multiday_05`), but on PyPy, which already runs the loop over combinations
    fast, even in all (12 inputs: 799 s against 791 s): 0.79 on `multiday_05`, 0.87 on `multiday_04`'s second period,
    but 1.18–1.31 on `sweep_02`, `sweep_04` and `sweep_11`. Perhaps worth it in a form that uses the list only where
    it's short. Written with Python's `bisect` instead of the search written out, it was slower still.
* **A limit.** Stop the search after a given time or number of nodes and return the best pocket schedule found so
  far. A node limit keeps the result deterministic; a time limit makes it depend on the machine. With either, value
  ordering affects the *result* and not just the speed. Decided against (2026-11-11, confirmed 2026-11-12): long
  runs for a single schedule aren't to be forbidden in real use, so the search runs to the end. Instead, since
  2026-11-14 ([ADR 0035](../decisions/0035-search-progress-and-keeping-the-best-on-interrupt.md)), it shows its
  progress with a rough time left, and Ctrl+C stops it, writing the best schedule found so far: stopping is the
  user's choice, made with the progress in view.

### Speeds on the two machines (2026-11-16)

Every timing above, and in the rest of the docs up to 2026-11-15, was measured on a desktop with a Ryzen 7 5800X3D
(8 cores, 16 threads, 96 MB of cache). Development moved to a laptop with a Ryzen AI 9 HX 370 (12 cores, 4 full and 8
compact, 24 threads, 24 MB of cache), which is the working machine from now on, so it was measured again on the
current code, with the same schedules and node counts on every input (archived outside the repository):
* **In one process,** the laptop is faster: about 1.6 times on PyPy (the example 3.3 s against 5.1–5.5 s) and 1.35
  times on CPython (13.8 s against 18.7 s).
* **In parallel,** it's held back by heat (its processor stays at its 95 °C limit): `confirm_01` takes about 25 s
  with 12 or 16 processes, as on the desktop with 16, but about 35 s with 24, one per logical processor, which was
  the default ([ADR 0041](../decisions/0041-parallel-search-with-the-sequential-result.md)); it's one per physical
  core since ([ADR 0043](../decisions/0043-one-process-per-physical-core.md)). On the desktop, the
  second thread of each core gained little and cost nothing; here it costs a third. Timings vary by up to 15% from
  run to run.
* **The benchmark inputs,** with 12 processes: each under 25 s, alone and as a second period.
* **The 48-hour inputs,** with 12 processes, and when the best schedule was found:

  | Input | First 48 hours (desktop, 16 processes) | Best found after | Second 48 hours (desktop) |
  |---|---|---|---|
  | `multiday_01` | 372 s (387 s) | 2 s | 8 s (11 s) |
  | `multiday_02` | 94 s (98 s) | 39 s | under 1 s |
  | `multiday_03` | 363 s (367 s) | 19 s | 27 s (29 s) |
  | `multiday_04` | 1,189 s (1,247 s) | 196 s | 150 s (157 s) |
  | `multiday_05` | 3,107 s (3,224 s) | 132 s | 505 s (364 s) |

  The best schedule was found within the first 41% of each first period's search, mostly far sooner; every search
  had a schedule within 1% of the best penalty within 2 seconds, and within 0.1% within 40. The rest of the time
  proves nothing beats it. The penalty's share isn't a measure of fairness, though: the schedules found early weren't
  audited.
* **Seed 3009,** left out of the tier for going over its limit, searched to the end with 12 processes
  (2026-11-16): **5 hours 57 minutes**, 12.7 billion nodes. Unlike the tier's inputs, its best schedule came late,
  after 3 hours 46 minutes (63% of the time); it had one within 1% of the best penalty after 14 seconds, within 0.5%
  after 3¼ minutes, and within 0.1% only after 31 minutes.

### Search time on 48-hour first periods

> [!NOTE]
> **Accepted for now** (2026-11-16, Phase 10); faster search through the bounds was taken up in
> [Phase 11](../roadmap.md#phase-11-faster-search-through-the-bounds), complete on 2026-11-18. Reconsidered after it
> ([below](#after-phase-11s-step-5-2026-11-18)): 3.7 times faster in all, the tier's five inputs in 2–12 minutes, but
> seed 3009 still takes 1 hour 28, so it stays deferred (the author's choice, 2026-11-18). Leads left: each worker's
> extra loads as a sorted list where it's short ([Search performance](#search-performance), step 5), the rest
> look-ahead kept up to date incrementally, and the tangent search's dials; and, as before, workload slack from slots
> too close together for one worker to take both.

About half the generated 48-hour inputs took over half an hour to search as a first period, with no history, and
some far longer ([the 48-hour check](tuning.md#the-48-hour-check-2026-11-1516)): seed 3009 took 6 hours on the laptop
([Speeds on the two machines](#speeds-on-the-two-machines-2026-11-16)). For now that's accepted. The best schedule is
usually found early, and the rest of the time goes to proving nothing beats it, so stopping with Ctrl+C after a minute
or two usually gives a schedule close to the best in penalty
([ADR 0035](../decisions/0035-search-progress-and-keeping-the-best-on-interrupt.md)), though not always the best:
seed 3009's came after 3¾ hours, and it was within 0.1% only after 31 minutes. In steady use, with the previous period
as history, the 48-hour second periods took at most 8½ minutes. What could help is
[stronger pruning](#search-performance), and checking whether the schedules found early are as fair, by the audit, as
the best one.

#### After Phase 11's steps 2–4 (2026-11-17)

The same 48-hour inputs searched to the end again on the laptop, with 12 processes on PyPy, after the exact
multiplier, the rest look-ahead and the role-aware bound
([ADRs 0044](../decisions/0044-best-whole-slot-multiplier-by-tangents.md)–[0047](../decisions/0047-choosing-the-role-aware-bound.md)),
the role-aware bound at its default (`auto`), against [the times of 2026-11-16](#speeds-on-the-two-machines-2026-11-16).
Every schedule is the recorded one:

| Input | Role-aware bound (`auto`) | First 48 hours (on 2026-11-16) | Best found after (then) | Second 48 hours (then) |
|---|---|---|---|---|
| `multiday_01` | on | 271 s (372 s), 1.4× | 1 s (2 s) | 7 s (8 s) |
| `multiday_02` | off | 98 s (88–99 s), even* | 44 s (39 s) | under 1 s (under 1 s) |
| `multiday_03` | on | 260 s (363 s), 1.4× | 15 s (19 s) | 21 s (27 s), 1.3× |
| `multiday_04` | on | 802 s (1,189 s), 1.5× | 140 s (196 s) | 175–185 s (154–156 s), 0.85×* |
| `multiday_05` | on | 732 s (3,107 s), 4.2× | 42 s (132 s) | 234 s (505 s), 2.2× |
| seed 3009 | on | **1 h 40 min** (5 h 57 min), 3.6× | 1 h 02 min (3 h 46 min) | 15 min (not measured) |

\* Timed again in pairs, alternating with the code of 2026-11-16, as the first runs were slower (112 s and 184 s); the
other figures are single runs, which vary by up to 15%.

* **In all,** the six first periods took 2 hours 16 minutes, against 7 hours 22: 3.3 times faster. The second periods
  of the tier's five took 446 s against 690 s.
* **Seed 3009 finds its best schedule far sooner** (after 1 hour 02 instead of 3 hours 46), and is within 0.1% of it
  after 8½ minutes instead of 31. Stopping with Ctrl+C early gives a schedule nearer the best than before.
* **Still slow:** seed 3009's first period takes over the half hour or so that's acceptable for one schedule, and its
  second period, 15 minutes, is the longest second period measured (the tier's took at most 8½).
* **`multiday_02`**, loose and with no scarce roles, gained nothing: nothing tried in Phase 11 prunes more there.
* **`auto` chose wrong on `multiday_04`'s second period:** with the role-aware bound off it takes 154–161 s, as on
  2026-11-16, against 175–185 s on. Its first period, with it on, is 1.5 times faster, but wasn't timed with it off.
  The bound's cost per node is what [Phase 11 step 5](../roadmap.md#phase-11-faster-search-through-the-bounds)
  would cut first.

#### After Phase 11's step 5 (2026-11-18)

The same again after step 5 (each worker's sets cached in a plain dict), the same way, in seconds unless marked: the
time after steps 2–4 (above) and on 2026-11-16 alongside. Every schedule is the recorded one:

| Input | First 48 hours | After steps 2–4 | 2026-11-16 | Best found after | Second 48 hours | After steps 2–4 | 2026-11-16 |
|---|---|---|---|---|---|---|---|
| `multiday_01` | 251 | 271 | 372 | 2 | 7 | 7 | 8 |
| `multiday_02` (off) | 112 | 112 | 94 | 44 | under 1 | under 1 | under 1 |
| `multiday_03` | 238 | 260 | 363 | 9 | 20 | 21 | 27 |
| `multiday_04` | 713 | 802 | 1,189 | 124 | 168 | 175–185 | 154–156 |
| `multiday_05` | 619 | 732 | 3,107 | 33 | 214 | 234 | 505 |
| seed 3009 | **1 h 28 min** | 1 h 40 min | 5 h 57 min | 54 min | 13 min | 15 min | not measured |

* **In all,** the six first periods took 2 hours, against 2 hours 16 after steps 2–4 and 7 hours 22 on 2026-11-16:
  3.7 times faster than before Phase 11. The tier's five second periods took 409 s (446 s, 690 s).
* **Step 5 took 7–15% off** every input where the role-aware bound is on, first periods and second; `multiday_02`,
  where `auto` leaves it off, is unchanged (112 s, a single run; 98 s when timed in pairs after steps 2–4).
* **`multiday_04`'s second period** is still a little slower than on 2026-11-16 (168 s against 150 s), but on is now
  the right choice there: with the cheaper bound it's about 1.07 times as fast as off.
* **Seed 3009** finds its best schedule after 54 minutes, and is within 0.1% of it after under 8 minutes. Its first
  period is still about three times the half hour or so that's acceptable for one schedule.

### Phase 12's measurements (2026-11-18)

> [!NOTE]
> **Measured; partly taken up.** [Phase 12](../roadmap.md#phase-12-where-speed-is-left-on-the-table) measured, outside
> the program, where speed was still left; it built one cheaper node step (a rest's hours from whole microseconds),
> stopped the exact matching bound after its lab, and deferred or dropped the rest, as below.

Eleven measurements, on the example and the 15 benchmark inputs (alone and as day 2), the multiday tier and seed 3009,
each keeping exactly the program's schedule wherever a schedule could change only by ties:

1. **The best penalty known from the start** (the pocket's threshold set to it, which keeps the same schedule): 0.74
   of the time on the small inputs, 0.90–0.99 on 48-hour first periods (seed 3009 0.90, though its best comes at 54
   of 88 minutes), 0.73–0.87 on their second periods. The slow searches are almost all proof, which a better first
   schedule doesn't shorten.
2. **Where a node's time goes** (PyPy): 10–12 µs a node on every input; the JIT healthy. cProfile triples the time
   and inflates small functions, so each part was timed by running it twice: water-filling 17–42%, the whole-slot
   bound 20–35% where it's on, the rest changes 13–20%, the rest look-ahead up to 20%. The rest's hours computed
   from whole microseconds instead of datetimes: the same values, 8–17% less time.
3. **How close the kept nodes come to being pruned:** the root's bound is 1–8% below the best penalty; a bound
   higher at every node by 1% of that gap would leave 0.91 of the nodes, by 10% 0.44, by 30% 0.09. Most kept nodes are
   in the middle and lower part of the tree, with 5–15% of the root's gap left.
4. **The gap at deep nodes, split up** (the bound against the best completion, at about 110 kept nodes with at most
   14 slots left per search): rest 43%, workload 30%, likes 27%; 63% is each part's own bound's slack, 37% what the
   best completion trades between the parts. Slots too close together for one worker are 4%; how slots and workers
   are matched given roles and whole slots is 19%, and 80–92% of the gap on `multiday_04` and `multiday_05`.
5. **An exact matching bound for workload** (conflicts relaxed: a greedy over the workers' counts, exact since they
   form a polymatroid, the few slots of another load enumerated), asked where the program's bounds don't prune: the
   same schedules; 0.55 of the nodes on the small inputs (`confirm_03` 0.015); `multiday_05` searched to the end in
   104,698 nodes (about 248 million before); `multiday_04` 18 times the progress, seed 3009 1.4 times. Rounding the
   other loads instead pruned almost nothing. As prototyped it costs 1–3.6 ms a call.
6. **Ties:** more than one schedule at the best penalty on 24 of 37 searches, often hundreds or thousands; none
   that aren't exact; almost none from identical workers.
7. **Other orders of the slots** (the threshold at the best penalty): none better overall (mrv with regret 1.05 of
   the nodes, the cheapest worker's cost 1.49, regret 2.08, by time about 20), but each far better on some inputs
   (by time `multiday_02` 6.9 times the progress, the cheapest worker's cost `multiday_05` 15.5 times) and far worse on
   others, and each keeps another tied schedule on some.
8. **Each worker's number of shifts decided first:** 120–360 vectors of counts that could still beat the best on a
   few one- or two-load inputs, over 2 million on most.
9. **Dominance** (a swap of two filled slots that changes nothing the future sees): a strictly better one at under
   0.5% of the kept nodes, an equal one (a tie) at up to 26%, but only deep in the tree: pruning both left 0.998 of
   the nodes.
10. **Many searches at once** (30 searches, each a fresh process): one after another with 12 processes 99–107 s, side
    by side with one process 131–141 s (heat, and the longest search), 6 at a time with 2 processes 95 s; side by
    side, the searching added up to 43 s per process against 96 s, so a large batch would run about twice as fast.
    Starting up: 0.3–0.6 s on PyPy, 0.1–0.16 s on CPython.
11. **The parallel speed-up on the laptop:** 2.8–4.9 times with 12 processes; the processes busy 94–100% of the time
    and the nodes about the same, so what's lost is each process's own speed (4 full and 8 compact cores, and heat).

Taken up in Phase 12: the rest's hours without datetimes (built: the same values, about 4–5% less time), a cheaper
water-filling and the exact matching bound (both stopped by the author on 2026-11-19, the speed work having reached
diminishing returns; see below). Deferred: a stronger rest bound; a portfolio of slot orders in the parallel search, which would need a tie rule that
doesn't depend on the order; bounds across the parts; dominance higher in the tree; and, for the tuning tool, running
searches side by side and starting each run's threshold from the previous setting's best schedule. Dropped: caps for
slots too close together for one worker, the counts decided first, and any single other order.

#### The exact matching bound's lab (2026-11-18 to 2026-11-19)

> [!NOTE]
> **Not yet implemented.** Stopped after its lab; kept as a possible opt-in setting
> ([Later](../roadmap.md#later)).

Four versions of measurement 5's matching bound were written outside the program, each checked to prune exactly
where the prototype does, so the schedules stayed the same everywhere. The first asks only whether the bound prunes:
it stops at the first way of handing out the odd-load slots that comes in below the threshold, skips those a cheap
estimate puts above it, and skips the matching altogether where each worker's best count on their own can already be
matched, which is so for over 95% of the calls: most of the gain is from handling the odd loads in whole slots
exactly, not from who can fill what. The later versions repair the counts by exchanges instead of enumerating: from
about 200–530 µs a call down to 40–140 µs on the small inputs, and 1.6 ms on `multiday_04`, where who can fill what
binds at 80% of the calls. Used in place of the whole-slot bound (which, where it's exact, it never falls below), it
pruned nothing more.

Against the program (the last version, on PyPy, one process):

| Input | Matching bound against the program |
|---|---|
| `multiday_05` | searched to the end in 9 s (the program: about 10 minutes on 12 processes) |
| `multiday_04` | about 90 times the progress in a million nodes |
| `confirm_03`, `sweep_07`, `confirm_01` | 0.30, 0.81, 0.91 of the time |
| the small inputs, together | 1.45 times the time (308 s to 446 s; 27 of 30 slower) |
| seed 3009 | 0.58 of the progress (its gap is mostly rest) |
| `multiday_02` | 0.41 of the progress |

Part of the cost is the lab's (it works out the rest look-ahead again), but not enough to change the picture. What
stopped it is choosing when to use it: inputs that look alike from outside (long, with roles) gain hugely or lose,
the role-aware bound's `auto` rule doesn't separate them (the inputs it turns on are still 1.19 times slower in total,
seed 3009 worse), and choosing during the search would be one more elaborate layer for a gain on a few inputs. An
opt-in setting, off by default, would make the search no slower for anyone, but a user couldn't tell when to turn it
on other than by trying both, so it was left out until tuning or a real input shows a need. A cheaper water-filling
(measurement 2's largest part of a node) was stopped with it, before its lab: step 3, measured at 8–17% in the lab,
gave 4–5% in the program, and this would likely give a similar few percent.

## Faster search by non-heuristic means

> [!NOTE]
> **Done, as far as it's worth going** (2026-11-15). Deferred 2026-11-12; PyPy adopted for development runs on
> 2026-11-13 ([ADR 0033](../decisions/0033-pypy-for-development-runs.md)); parallel search on 2026-11-15
> ([ADR 0041](../decisions/0041-parallel-search-with-the-sequential-result.md)), and the same day the bound without
> its whole-slot part checked first ([Search performance](#search-performance)). A compiled core and domains as
> bitsets were decided against for now (below). Parallel search where processes are spawned measured on Linux on
> 2026-12-10 (below). The scoring then rewritten and compiled with Cython after all (2026-12-14,
> [ADR 0064](../decisions/0064-cpython-with-compiled-scoring-in-one-file.md); *Rewriting the hot modules*, below).

Everything under [Search performance](#search-performance) speeds the search up by searching smarter: finding a good
pocket sooner, or pruning more. The other way is to run the same search faster, without changing what it explores:

* **Libraries**, such as a compiled numeric library for the scoring, or a constraint or optimization solver.
* **Parallelization**, such as splitting the search tree between processes, which then share the pocket's penalty
  so that each prunes on the best found by any. *Done on 2026-11-15*
  ([ADR 0041](../decisions/0041-parallel-search-with-the-sequential-result.md)): with the subtrees numbered in the
  sequential order and that number deciding ties, the schedule is the same as in one process, and 8 processes ran
  about 7.6 times faster on 8 cores. Where processes are spawned rather than forked (Windows, macOS), each loads and
  warms up on its own: *measured on Linux by forcing it* (2026-12-10, in
  [Phase 15](../roadmap.md#phase-15-a-first-release-version-10)'s platform checks;
  [Parallel search](search-algorithm.md#parallel-search)). The schedules stay identical; starting costs a fraction
  of a second, about 1 s on PyPy in the worst case measured, once `src/main.py` stopped loading the command line in
  each process; the default of one process per physical core is kept. Linux stands in for correctness and for each
  process's own start-up work, not for how fast Windows creates processes, nor for whether they start together or
  one after another, which depends on the size of the pipes the problem is sent through. *Measured on a Windows 11
  virtual machine* (2026-12-14, 8 processes): identical schedules; the processes start one after another, so
  start-up takes about 1 s on CPython and 1.8 s on PyPy (3.3 s and 6.4 s before `src/main.py`'s change), growing
  with the number of processes; the default still pays off. Found along the way,
  for the [packaging](#accessibility-for-non-technical-users): on Windows, PyPy 3.11 can't run more than about 60
  processes (which matters only with 61 or more physical cores; CPython 3.13 has no such limit, and the release uses
  CPython, ADR 0064); on runs under about 3 s, CPython with spawned processes
  beat PyPy, whose processes each warm up their compiler alone, while on longer runs PyPy is far ahead; and standard
  output on Windows uses the code page when redirected, so characters outside it are now written as escapes rather
  than crashing the program (a graphical interface reading the search's output should ask for UTF-8; PyPy on
  Windows writes it in UTF-8 when redirected, CPython in the code page). On the Windows virtual machine, three more
  findings for the packaging: psutil has no ready-built copy for PyPy on any system, so pip compiles it, which
  needs a C compiler (it worked there, with Visual Studio installed; a user's machine has none; psutil was then
  dropped, the cores counted with the standard library,
  [ADR 0062](../decisions/0062-counting-physical-cores-without-psutil.md)); PyPy sometimes fails
  to create the parallel search's shared memory on Windows (`FileExistsError: Cannot find name for new mmap`, from
  the standard library's `multiprocessing`, seen in 3 tests but in none of 30 separate runs; CPython doesn't; a
  second round on the virtual machine found it certain from the second search in one process, and the cause, since
  fixed, [Search algorithm](search-algorithm.md#parallel-search), though the fix is still to be checked on Windows,
  left for later by the author, 2026-12-14);
  and the development tool `tools/benchmarks/generate.py` doesn't run on Windows, since it times out with a Unix-only
  signal.
* **Rewriting the hot modules in another language**, such as the search and scoring in a compiled language, called
  from Python. *Decided against for now (2026-11-15).* It's the one option with much potential left, but it needs a
  build toolchain, either gives up PyPy or keeps two implementations, complicates the simple
  [distribution](#accessibility-for-non-technical-users) wanted, and would have to match Python's arithmetic exactly
  for the results to stay the same. The profile then showed one hot function (the whole-slot estimate), since made
  cheaper, rather than a slow language throughout; with the example taking about 2 seconds in parallel, and long
  schedules limited by how much is pruned rather than by the cost of each node, it isn't worth that cost. To be
  reconsidered only if a real need appears that pruning can't meet. *Reopened as an optional measurement* in
  [Phase 15](../roadmap.md#phase-15-a-first-release-version-10) (the author, 2026-12-10): mypyc (below) compiled the
  code as it is, with every value still a Python object, which says nothing about code written with C types, such as
  Cython's typed mode. The measurement: the hottest parts rewritten that way in the lab, timed on CPython against
  PyPy, before anything is decided. *Measured in the lab* (2026-12-14; Cython 3.3 on CPython 3.13, one process,
  medians of 3 runs on the example and the hard inputs `hard_09`, `hard_03` and `hard_02`; every schedule the same as
  the current code's):
    * **Compiled as it is,** `scoring/` ran 1.8 times faster than CPython; PyPy, 2.1–4.0 times.
    * **Rewritten with C types,** declared in `.pxd` files beside the `.py` files, which stay plain Python that PyPy
      runs unchanged. First the whole-slot bound: each worker's sets kept as tables of plain numbers, in one evaluator
      reused for every bound; the bound alone became 6 times faster than compiled as it is, and 1.7 times faster than
      on PyPy. Then the incremental scoring (each move's change in the likes, workload and rest totals, and the rest
      look-ahead, from tables of the constants) and the water-filling and likes look-aheads (plain loops instead of
      generators, sets, sorting and a frozen record; the water-filling's sum in a plain loop rather than `fsum`).
    * **In all,** compiled CPython ran 5.1–5.5 times faster than CPython (`hard_02`: 13.5 s against 73.7 s), ahead of
      PyPy on the current code (18.3 s). But **PyPy running the rewritten code was faster still** on the long inputs
      (11.3 s; `hard_03` 4.1 s against 4.5 s), the rewrite helping it as much; on the short ones compiled CPython was
      ahead (the example in 2.2 s against 2.5 s).
    * **Costs:** a C compiler on every system a release is built for; uncompiled CPython 1.3–1.5 times slower on the
      rewritten code than on today's, so development on CPython would need the build step; `.pxd` files to keep in
      step with the code; and pitfalls only the generated C shows: Cython's `//` on floats rounds unlike Python's
      (`1.0 // 0.1` is 9.0 in Python, 10.0 compiled), `math.floor` stays a call into Python, and one untyped call in
      the bound's loop kept every term a Python object, 4.5 times slower, without any error.

  On a Windows virtual machine (2026-12-14, 8 virtual cores, every schedule the same as Linux's), `hard_02` took
  35.0 s on PyPy, 21.9 s on PyPy with the rewrite and 32.0 s compiled (Microsoft's compiler), in one process; with 8
  processes, 8.2 s, 6.2 s and 5.4 s, compiled CPython ahead on every input there, since each PyPy process warms up
  its compiler alone (the example: 1.7 s against 3.8 s). *The rewrite brought in* (the author, 2026-12-14), since it
  helps either way, with its `.pxd` files, which do nothing unless it's compiled. The release then chosen to be
  compiled CPython, and development to compile it too
  ([ADR 0064](../decisions/0064-cpython-with-compiled-scoring-in-one-file.md)), by `tools/build_scoring.py`
  ([Development setup](../how-to/development-setup.md#compiling-the-scoring)).

Any of these must keep the result deterministic and exactly the same (the same best penalty, and the same schedule
among equally good ones, or a rule for which one is kept), and adding a library needs the usual justification
(see the project's working rules). Profiling first would show where the time actually goes (when this was written,
the penalty and bound were computed from scratch at every node; they're now kept incrementally, see
[Incremental scoring](#incremental-scoring)).

Profiled on 2026-11-13: on the slower inputs, the search finds its best schedule within the first 10% of the run
(59% at most); the rest is proving that nothing beats it, so a better first pocket would hardly help. A table of every
pair's like value, computed once instead of at every step of the likes look-ahead, was then done in plain Python: on
the example and the 15 benchmark inputs, the same nodes, penalties and schedules, 1.12 times faster in total
(568 s to 508 s; 1.0–1.5 times per input).

PyPy, tried on 2026-11-13 (PyPy 3.11, v7.3.23, from pypy.org; conda-forge's stops at Python 3.9, which the code can't
run on): the code and its libraries run unchanged, and the search is about 3 times faster on the same inputs. Its
results first differed in the last digits, and on 3 inputs it kept a different one of two exactly tied schedules:
`sum()` rounds differently on CPython 3.12+ (which compensates) than on 3.11 and PyPy. The scoring now adds lists of
floats with `math.fsum`, which rounds only once: CPython's results stayed exactly the same, its time too (513 s), and
PyPy's became identical to CPython's, in 190 s (2.7 times faster; `fsum` costs PyPy about a tenth).

Experiments on 2026-11-13, each checked for exactly the same nodes, penalties and schedules on the example and the 15
benchmark inputs, under CPython and PyPy:

* **Kept:** cheaper bookkeeping per node (the next slot chosen in one pass, a worker dropped from a domain by slicing,
  the undo record keeping a position instead of a copy of the worker's slots) and plain loops instead of `fsum` in the
  incremental totals, which only steer: 1.08 times faster on CPython, 1.22 on PyPy.
* **mypyc** (compiling `csp/` and `scoring/` to C extensions): 2.34 times faster than CPython, after small
  type-annotation edits; compiling `model/` too broke input validation (compiled classes check argument types
  strictly). Slower than PyPy and a build step after every change, so not adopted; an option for a CPython
  distribution (which, in the end, compiles the rewritten scoring with Cython instead, ADR 0064).
* **No gain:** stopping the likes look-ahead's minimum at the lowest possible value (1.02 times); recomputing only the
  look-ahead's pairs that touch the changed slot (nothing to gain: every shared shift in the benchmark has two slots,
  so one pair); workload caps that account for overlapping slots (up to 23% fewer nodes, but 0.94 times on CPython,
  since the caps rarely bind: the workload bound's looseness is elsewhere); symmetry between identical workers (only
  3 of the 16 inputs have even one identical pair).

Final comparison (3 rounds, per-input medians): CPython 509 s, CPython with mypyc 218 s, PyPy 156 s, all with the
kept changes but the first, which is CPython before them.

An optional idea, not tried (2026-11-14): **domains as bitsets.** Each slot's domain, the workers who can still fill
it, held as the bits of one integer instead of a tuple: dropping a worker is one operation, a domain's size (for
choosing the next slot) a bit count (`int.bit_count()`), and an emptied domain a test for zero, so many workers are
handled per machine instruction. Python integers do this well and PyPy compiles it to tight code, unlike a numeric
library such as NumPy, which pays a fixed cost per call that's larger than the work on arrays this small, and is
slow on PyPy. Whether it pays off has to be measured: domain handling is only part of the cost per node, the
incremental scores being the other large part. *Decided against (2026-11-15):* profiled, forward checking was 4–7%
of the time on PyPy and choosing the next slot 1–2%, so even a large gain there would be worth perhaps 5–10% in
all, against rewriting every domain operation and its undo.

## Incremental scoring

> [!NOTE]
> **Implemented** on 2026-11-12 ([ADR 0027](../decisions/0027-incremental-scoring-for-steering.md)).

Penalties are first computed from scratch for every state. Updating them incrementally would be faster, but must
stay exactly path-independent (see [ADR 0012](../decisions/0012-deterministic-path-independent-scoring.md)), for
example by using exact arithmetic. The from-scratch computation then serves as a test oracle.

Done on 2026-11-12 ([ADR 0027](../decisions/0027-incremental-scoring-for-steering.md)): incremental totals only
to steer the search (the value order, and pruning away from near-ties), with near-ties and complete schedules scored
exactly from scratch, so that the result stays exactly the same. On the example and the 15 benchmark inputs, the same
nodes, penalties and schedules, 1.7 times faster overall (1.1–3.1 times per input); computing the water level in one
sweep instead of from every breakpoint was part of it. No single hotspot remains: what's left is spread over the
incremental updates, the workload bound's pool and the search's own bookkeeping, which tuning the Python (see
[Faster search by non-heuristic means](#faster-search-by-non-heuristic-means)) could still speed up.

## Dangling shifts

> [!WARNING]
> **Not decided.** Deferred (2026-11-10, when TinyScheg didn't yet run end to end; it does now).

When a segment's length isn't a multiple of the shift length, its last shift is cut short
([ADR 0018](../decisions/0018-slot-generation-by-segments.md)). This is expected to be rare in real use. Options if it
needs handling: keep the short shift (current behaviour), merge it into the previous shift, or let the input set a
minimum shift length. If the segment scheme itself doesn't work well in practice, it will be revisited.

The worker panel ([ADR 0052](../decisions/0052-a-worker-panel-as-a-check-on-the-audit.md)) raised one-hour shifts more
than once in Phase 13's step 4 (2026-11-21): a trip in for an hour's work, often right after a short rest.

## Time and post preferences

> [!WARNING]
> **Not yet implemented.** Low priority.

Workers' preferences currently concern only other workers (likes and dislikes). They could be extended to
preferences about *when* or *where* they work, e.g. avoiding mornings or preferring a particular post. These would
be additional, monotone penalty components.

## Forcing a worker into a shift

> [!WARNING]
> **Not yet implemented.** Low priority; deferred 2026-11-12.

Letting the input name a worker who must fill a particular shift (for example, someone who has to be at a post at a
certain time), as a hard constraint rather than a preference. The machinery exists since
[ADR 0031](../decisions/0031-history-as-the-filled-part-of-one-schedule.md): such a slot could be filled before the
search starts, like a history slot, with forward checking from it, and the scoring would count it like any other.
Open: how the input names the shift (post and start time) and the role if the shift has several slots, and what to
report when the forced assignment itself breaks a hard constraint (the worker unavailable, without the role, or too
close to another forced shift).

## Workers who must never share a shift

> [!NOTE]
> **Done** on 2026-12-10 ([ADR 0061](../decisions/0061-workers-who-must-never-share-a-shift.md)), in
> [Phase 15](../roadmap.md#phase-15-a-first-release-version-10)'s step 2: `never_with` in the
> [input](../reference/input-format.md#workers), kept apart by the search
> ([CSP formulation](csp-formulation.md#workers-who-must-never-share-a-shift)). Deferred 2026-12-04; planned for a
> first release (the author, 2026-12-09).

A dislike is a preference, weighed in the penalty: TinyScheg may still put two workers who dislike each other in one
shift when keeping them apart would cost someone more elsewhere, for example a clearly worse rest or load. In the
author's words (2026-12-04), workers who dislike each other "can be told to suck it up". For the rarer case of
workers who truly can't work together, the input could also name an exclusion: two workers who may never share a
shift, as a hard constraint rather than a preference, checked like the others during the search and by the schedule
checker. The questions this left open, how the input names it (on the worker, like dislikes, or as a list of pairs),
whether it's always mutual, and how a schedule made impossible by it is reported, are answered in ADR 0061: on the
worker, always mutual, overriding likes and dislikes between the pair, and named before the search where a shift
can only be staffed by the pair together.

## Spreadsheet presentation

> [!WARNING]
> **Not yet implemented.** Low priority.

* **Right-to-left sheets.** XLSX and ODS sheets can be displayed right to left, as rosters in Hebrew and other
  right-to-left languages usually are, e.g. through an input setting. Output is left to right for now.
* **Roles in the output.** The grid doesn't show which worker fills which role. Cells could show it, e.g.
  `Jack (security)`.

## A fairness term for liked pairings

> [!WARNING]
> **Not yet implemented.** The alternative not taken, 2026-11-11, when the audit
> [counted liked-partner complaints apart](schedule-audit.md#liked-partner-complaints-are-counted-apart); revisit if
> the new audit's [missing likes](schedule-audit.md#missing-likes)
> ([ADR 0049](../decisions/0049-partners-in-the-audit.md), [ADR 0051](../decisions/0051-the-audit-after-reading-cards-by-hand.md)),
> read in tuning, show the uneven spread matters.

The likes penalty rewards the total of liked pairing, not how evenly it's spread, so the best schedule can leave one
worker never sharing a shift with anyone they like while a pair of friends share several. The audit used to count
such liked-partner complaints apart instead of fixing them through tuning; the new audit lists them like any other
kind, and the reading weighs them last. If they turn out to matter, the fix is in the formula: each worker's shortfall of liked pairings through a convex function, as workload does, which needs an ADR,
a check that the penalty stays monotone along the search, and new tuning runs.

## Compensation across the parts of the penalty

> [!WARNING]
> **Not yet implemented.** Deferred on 2026-11-14, until the weights had been checked again; they have since
> ([ADR 0039](../decisions/0039-default-weights-from-the-users-trade-offs.md)).

The author (2026-11-14): a shift with someone a worker likes "is in and of itself making up for drawing the short
straw": a liked pairing can make up for one short rest, or for being the one who has to take the extra shift in an
unavoidable 2-2-3, and a dislike likewise justifies being screwed over once, but no more. The author hoped this would
arise from the penalties' convexity.

It arises only *within* a part: each worker's workload, and each worker's rest shortfall, go through their own convex
function, so a worker who already has more of either is spared more of the same. *Across* parts it doesn't: each part
is convex separately, and the likes part is a plain sum over pairings, so a like is worth the same whoever gets it,
and the model has no reason to give it to the worker who drew the short straw. Where the extra shift can itself be the
one with a friend, the model picks that; where the liked pairing is elsewhere, it doesn't care who gets it.

For compensation to arise naturally, each worker's parts would go through **one** convex function: their rest
shortfall and the cost of their pairings (and perhaps their workload) added up per worker first, then made convex,
so that sparing a worker whose total is already high is worth more. It stays monotone, as branch and bound needs,
since a liked partner adds nothing where a neutral or disliked one adds a cost. The parts' units would have to be made
commensurate within each worker's total, rather than only weighed against each other in the sum, and the workload's
availability-relative form fitted in. It needs an ADR, new provable properties and tuning again. Related:
[a fairness term for liked pairings](#a-fairness-term-for-liked-pairings), the likes-only version of the same idea.

## Workload in hours only

> [!WARNING]
> **Not yet implemented.** Deferred on 2026-11-14.

The workload part counts shifts as well as hours: the shift share $\sigma$ blends each slot's hours with one average
slot ([ADR 0026](../decisions/0026-workload-counts-shifts-and-hours.md)), an exchange rate between shifts and hours
set by hand, which the author would rather not set. It was added when the rest part ignored the rest after a short
shift, so nothing kept one worker from being given several short shifts while another had one long one at the same
hours. The author (2026-11-14) would measure workload only as the hours worked over the hours available, and leave
spreading shifts out to rest; of two workers like those below, the one who worked more hours drew the short straw,
and even when that was unavoidable it has to count, so that it can be made up for later.

The rest part ([ADR 0036](../decisions/0036-rest-targets-from-the-input-convex-per-worker.md)) gives each rest a
target in proportion to the two shifts around it (since [ADR 0059](../decisions/0059-the-rest-target-is-owed-to-the-shift-just-done.md), to the shift just done), and nothing for
rest beyond it. In tight schedules the target
between two short shifts sits at or near the minimum rest (between two 2-hour shifts, 6 hours, the minimum itself, on
`sweep_02`; 6.85 on `sweep_11`), so there rest can't keep short shifts apart, and with hours alone nothing else does.
On `sweep_11` over two days, $\sigma = 0$ gave one worker five 2-hour shifts (10 hours) with rests of 6–8 hours, and
another two 4-hour shifts (8 hours) with one rest of 16: hours alone see the 2 extra hours, but not that they came as
three more, shorter shifts with shorter rests. At $\sigma = 0.5$, every fully available worker had 3 or 4 shifts. So
$\sigma$ stayed at 0.5 (0.25 since Phase 14's tuning, below), above 0 until the rest part keeps short shifts apart
in tight schedules too; then it could go to 0.

Since [ADR 0051](../decisions/0051-the-audit-after-reading-cards-by-hand.md) (2026-11-20), the audit measures load
in hours alone: reading cards by hand, the author didn't count two 2-hour shifts as more load than one 4-hour shift. So
tuning can now compare shift shares on the audit's own terms. Phase 14's tuning loop did (2026-12-08 to 2026-12-10,
on loose inputs only): from 0.5 it moved to 0.25, and there no lower value did better (0 won one comparison and lost
one, 0.125 lost one, 0.1875 changed nothing), so 0.25 is proposed as the default
([ADR 0060](../decisions/0060-default-shift-share-0-25.md)) and hours only stays here.

Counting shifts also works the other way round, with a [dangling shift](#dangling-shifts) (`sweep_06`,
2026-11-14). One worker has a 6-hour shift and a 1-hour shift left over at the end of the period, 7 hours against a
peer's 4, where an even share is 5. Moving the 1-hour shift to the peer evens the hours, but at $\sigma = 0.5$ it
counts as 1.8 hours, and as a whole extra shift for the peer, so the model keeps it where it is, at every weight
tried; at $\sigma = 0$ it moves it. All 12 of that input's complaints with an easy fix are this one move.

## A rest target judged by the shift before it

> [!NOTE]
> **Implemented** on 2026-12-09 ([ADR 0059](../decisions/0059-the-rest-target-is-owed-to-the-shift-just-done.md)): taken up in Phase 14 before more tuning rounds, after a
> measurement showed the mean target misses about twice as many hours short as it adds. Kept below as it was
> written.

The scoring's rest target was in proportion to the mean length of the two shifts around a rest
([ADR 0036](../decisions/0036-rest-targets-from-the-input-convex-per-worker.md)). Since
[ADR 0051](../decisions/0051-the-audit-after-reading-cards-by-hand.md), the audit judges a rest by the shift before it
alone: the author expects the rest after a shift twice as long to be twice as long, and doesn't count a rest as short
for the shift that follows it. So the model aims at something slightly different from what the audit checks. If
tuning shows it matters, the target could follow the shift before a rest, which needs an ADR, its lower bounds
checked again and tuning.

## Symmetric preferences

> [!NOTE]
> **Decided against** on 2026-12-09. Floated by the author on 2026-11-20.

Each worker lists whom they like and dislike, so feelings can be one-sided: on one card read by hand, Gray liked
Casey, who disliked Gray. The scoring rates each side of a pair from its own lists, a dislike outweighing a like
([ADR 0023](../decisions/0023-dislikes-outweigh-likes.md)), and the audit lets a dislike cancel the like it meets
([ADR 0051](../decisions/0051-the-audit-after-reading-cards-by-hand.md)). Symmetric preferences would give each pair
of workers one relation (liked, disliked or neither), leaving it to whoever writes the input to decide how to read
one-sided feelings. That changes the input format, the scoring of partners (and its constants, such as
`neutral_partner`), every benchmark input and the tuning.

**Why not** (the author, 2026-12-09). The case it would settle, a like met by a dislike, is settled already: the
scoring prices such a pair above a neutral one, and the audit lets the dislike cancel the like. What it would lose is
the most common one-sided case, a like the other worker doesn't share: as a liked pair, the other worker would gain a
like they never stated and miss it on every other shift; as neither, the first worker's wish is gone. It would also
lose the difference between a mutual feeling and a one-sided one. Instead, whoever makes the schedule decides where
it matters: the [graphical interface](#accessibility-for-non-technical-users) shows the pairs whose preferences
conflict, so that either side can be edited, and [workers who must never share a shift](#workers-who-must-never-share-a-shift)
cover those who truly can't work together, a relation that is naturally one per pair.

## The rest weight under the new audit

> [!WARNING]
> **Not decided.** Deferred on 2026-11-21, at the end of Phase 13's step 4.

Audited again with the rebuilt audit, the defaults
([ADR 0039](../decisions/0039-default-weights-from-the-users-trade-offs.md)) are dominated in `s3-candidates`' first
periods by the same setting with a rest weight of 0.3 instead of 0.25. They're the same in every measure but rest's,
which it betters: on 8 inputs, 2.38 rest events per input against 2.62, and 7.38 hours short against 9.38. In the
second periods, and in `s4-check` where the defaults were chosen, no setting dominates. Whether to raise the rest weight
is for tuning to settle, with the author's rules for likes and short rests
([reading the audit](tuning.md#reading-the-audit)) deciding between settings neither of which dominates.

## A shared typical rest in the tuning report

> [!WARNING]
> **Not yet implemented.** Deferred 2026-12-04.

Two schedules of one input are compared against the typical rest they share
([ADR 0058](../decisions/0058-two-schedules-compared-against-the-typical-rest-they-share.md)), so that neither looks
better at rest only because its shorter rests lowered its own typical rest. `tools/tune.py report` doesn't do so yet:
it audits each schedule once, against its own typical rest, and compares settings by those audits
([reading the audit](tuning.md#reading-the-audit)), so its dominance can still be fooled that way. Phase 14's
comparisons are of pairs and don't go through it, so the author deferred it. Two ways to do it:
* **One typical rest per input, over all the stage's schedules of it** (the leaning): one more audit per schedule, and
  every setting is compared on the same yardstick, so dominance stays consistent across three or more settings. But
  adding a setting to a stage changes every setting's measures on its inputs.
* **One typical rest per pair of settings, per input:** what ADR 0058 does for a pair, but the audits grow with the
  square of the number of settings, and a schedule's measures differ in each pair.

## Phase 14's lean order: what comes after the first real round

> [!WARNING]
> **Partly done.** Moved after Phase 14's first real round of tuning on 2026-12-04. The worker panel and batch 5 are
> done; the rest was deferred until after version 1.0 when the author closed Phase 14 (2026-12-10).

To reach a first tuning result sooner, the author chose a lean order for Phase 14's step 3 (2026-12-04): the hard
tier, the test with planted mistakes run on it, the loop, a first round from a worse leader as the loop's test, then a
real round. Two things planned before the first real round now come after it, and two more wait without blocking:
* **The worker panel on the hard tier,** run once at the defaults, with a pass reconciling it with the audit (neither
  built yet). It checks the audit's facts on the new inputs
  ([ADR 0052](../decisions/0052-a-worker-panel-as-a-check-on-the-audit.md)). The audit has held up on the hand-written
  harder input, under the panel (no false claims) and the test with planted mistakes, so the first round goes ahead
  without it; the panel then checks the facts the rounds were decided on. **Done** on 2026-12-10 at shift share 0.25,
  the new default ([ADR 0060](../decisions/0060-default-shift-share-0-25.md)), rather than at the old defaults: no
  false claim about another worker, no grievance the audit misses, and every difference from the audit accounted for
  by the audit's rules (the results are in the ADR).
* **The author's rules written down** (after version 1.0), in [what "better" means](tuning.md#what-better-means) and
  an ADR. Calibration added rules (V, W and P) and settled some questions only tentatively: a cycle among three of the
  author's calls, settled for W as written, and P kept against one weak call. Written down after a real round,
  tuning's results can show which rules matter. Until then they're leanings, kept in the judge's prompt (version 5,
  in the lab).
* **The judge's version 6** (not blocking): the dislike's exchange rate taken out of the text of rules R and T, which
  version 5 only overrides by saying that P replaces them. With it, the author's notes on batch 7 (2026-12-10, still
  leanings): rule W says a short rest "can't" be made up later, but a later boon, such as a longer rest, can make up
  for it, and anything short of a hard constraint can in principle be made up over a long enough time; and rule T's
  "a like is worth one short rest" holds for one worker's own trade, but may not carry over between workers. Of
  `real-3`'s 12 steady verdicts, T was among the deciding rules of 10 and W of 4, and they held the likes and rest
  shares where they are (the shift share's move doesn't rest on them). So once version 6 is written, those verdicts
  are asked again; the author put both after version 1.0 (2026-12-10).
* **Batch 5's answers** (not blocking): two pairs asked again on the calibration page, on the lists of ADR 0058.
  **Done** on 2026-12-09: both now decided by dominance, the author's calls, the judge and dominance agreeing.
* **The author's review of the verdicts** (Phase 14's step 4, after version 1.0): a sample of the judge's verdicts,
  those that moved the weights most first, read by the author; corrections go into the rules, and only the verdicts
  that cited a changed rule are asked again. Deferred with version 6, which may change the rules it would check.

## Tuning on longer schedules

> [!NOTE]
> **Done** on 2026-11-16 ([the 48-hour check](tuning.md#the-48-hour-check-2026-11-1516)): the defaults hold on 48
> hours, for now.

The defaults were tuned on schedules of 16 to 24 hours ([ADR 0028](../decisions/0028-rest-factor-default-2-5.md),
[ADR 0039](../decisions/0039-default-weights-from-the-users-trade-offs.md)), the longest branch and bound could finish
then, and on those the whole schedule is the day. With the parallel search
([ADR 0041](../decisions/0041-parallel-search-with-the-sequential-result.md)), the multiday tier's 48-hour inputs
could be searched, and the defaults were checked on them: load within a day, the reason for the check, was uneven
only where a long rest fell, with even totals, which the author considers fair; the audit gained a correction. Left
open: about half the generated 48-hour inputs took over half an hour to search, some much longer
([deferred](#search-time-on-48-hour-first-periods)).

## Schedule audit

> [!NOTE]
> **Answered** on 2026-11-19, in [Phase 13](../roadmap.md#phase-13-a-reliable-audit)'s decisions (easy fixes);
> deferred 2026-11-11. Checked in step 4 (2026-11-21): with today's audit, every grievance on all four seeds has a
> harmless fix.

* **Samples with no easy fix at all.** In one sample of the example (seed 16 of `tools/audit_sample.py`, 2026-11-11),
  none of its 74 complaints had an easy fix, though most samples have many. With the audit and search of 2026-11-15,
  seed 16 has fixes, but 4 of 200 samples have none (seeds 150, 165, 174 and 190; seed 150 has 18 complaints). Worth
  finding out why: whether the greedy chain search misses fixes there, or the schedule really has none.
  **The answer:** the search misses them. It requires each change of a chain to be harmless on its own, and on
  three of those seeds at most 28 schedules can be reached that way. Yet every complaint on all four has a fix of
  2 or 3 changes judged together (on seed 150, for example, two moves that each create a complaint on their own and
  balance each other out). So a fix is now a nearby schedule, judged only as a whole, and found by a complete search up to a
  stated number of changes.

## Documentation

> [!WARNING]
> **Not yet implemented.** Low priority.

* **Tutorials**, now that TinyScheg runs end to end. A getting-started guide for the graphical interface is
  planned for the first release ([Phase 15](../roadmap.md#phase-15-a-first-release-version-10), step 6).
* **A generated API reference** (e.g. mkdocstrings), replacing the hand-written pages in `docs/reference/api/`.
* **Publishing the docs site**, e.g. to GitHub Pages. *Done* on 2026-11-24.

## Accessibility for non-technical users

> [!WARNING]
> **Not yet implemented.** For once TinyScheg is finished and working, to make it usable by people who don't work
> with the command line. The graphical interface is a condition for a first release (the author, 2026-12-09), since
> few would use TinyScheg through the command line and input files. Both are scheduled in
> [Phase 15](../roadmap.md#phase-15-a-first-release-version-10) (2026-12-10).

* **A graphical interface.** A GUI for people put off by the command line, alongside the command-line interface
  rather than replacing it: a local web page, opened by itself in the browser
  ([ADR 0063](../decisions/0063-the-interface-as-a-local-web-page.md), 2026-12-14). It shows the pairs of workers whose preferences conflict (one likes the other, who
  dislikes them), so that whoever makes the schedule can decide how to read them
  ([symmetric preferences](#symmetric-preferences), decided against).
* **Simple distribution.** Per platform, something that needs no installation of Python or other dependencies, and
  can be used either from the command line or through the GUI. Windows and Linux versions, and possibly a macOS
  version. It needn't be a single file (the author, 2026-11-13), but a non-technical user must be able to just click one
  obvious file to run it; a single file if possible (the author, 2026-12-14). *Chosen* (2026-12-14,
  [ADR 0064](../decisions/0064-cpython-with-compiled-scoring-in-one-file.md)): CPython with the scoring compiled by
  Cython, one file per system made by PyInstaller and built by GitHub Actions; Windows and Linux first, macOS
  afterwards. A folder with a portable PyPy was the other option, but no standard tool makes one file of it. Planned
  in [Phase 15](../roadmap.md#phase-15-a-first-release-version-10).
