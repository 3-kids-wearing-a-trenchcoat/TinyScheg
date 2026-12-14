# `scoring` package

Sources: [`src/tinyscheg/scoring/constants.py`](https://github.com/3-kids-wearing-a-trenchcoat/TinyScheg/blob/main/src/tinyscheg/scoring/constants.py),
[`src/tinyscheg/scoring/penalty.py`](https://github.com/3-kids-wearing-a-trenchcoat/TinyScheg/blob/main/src/tinyscheg/scoring/penalty.py),
[`src/tinyscheg/scoring/whole_slots.py`](https://github.com/3-kids-wearing-a-trenchcoat/TinyScheg/blob/main/src/tinyscheg/scoring/whole_slots.py) and
[`src/tinyscheg/scoring/incremental.py`](https://github.com/3-kids-wearing-a-trenchcoat/TinyScheg/blob/main/src/tinyscheg/scoring/incremental.py)

See [Scoring](../../explanation/scoring.md) for the formulas and why, and
[`ScoringParameters`](schedule-input.md#class-scoringparameterslikes_weight-workload_weight-rest_weight-workload_power-neutral_partner-shift_share)
for the parameters. The package depends only on `model` and `timing`: it receives slots, shifts, workers and domains
as plain data, and the search uses it rather than the other way round. All durations are in hours, as `float`.
All four modules have a `.pxd` file beside them declaring C types, and are compiled with Cython for CPython
([ADR 0064](../../decisions/0064-cpython-with-compiled-scoring-in-one-file.md),
[Development setup](../../how-to/development-setup.md#compiling-the-scoring)); PyPy runs them as plain Python.

## `constants` module

> [!NOTE]
> **Implemented**, and covered by tests (`tests/test_scoring_constants.py`).

The constants every penalty is computed from, calculated once per run, before the search.

### `build_constants(settings, workers, shifts, slots, domains) -> ScoringConstants`

* `settings` — [`Settings`](schedule-input.md#class-settingsperiod-min_restdefault_min_rest-scoringscoringparameters-role_aware_bounddefault_role_aware_bound),
  for the period, the minimum rest and the scoring parameters.
* `workers`, `shifts`, `slots` — in input and stable order, as in [`Problem`](problem.md).
* `domains` — for each slot, the indexes of the workers who could fill it from scratch, as `Problem.scoring_domains`:
  with a history, every worker who could have filled a history slot, not only the one who did ([ADR 0037](../../decisions/0037-worst-rest-deficit-from-scratch-over-the-history.md)). Only the
  worst rest deficits use it.

### `class ScoringConstants`

Immutable.

* `parameters` — the `ScoringParameters`.
* `min_rest` — the minimum rest, in hours.
* `slots`, `shifts` — as given.
* `slot_hours` — `tuple[float, ...]`, each slot's length.
* `slot_load` — `tuple[float, ...]`, each slot's load for the workload penalty, from `slot_load`
  ([ADR 0026](../../decisions/0026-workload-counts-shifts-and-hours.md)).
* `workers` — a `WorkerConstants` per worker, in input order.
* `shared_slots` — $n_\text{shared}$, the number of slots in shifts of more than one slot.
* `workload_unit` — $u_W$, the unit the workload penalty is measured in
  ([ADR 0032](../../decisions/0032-flat-penalty-parts.md)): (mean slot load)$^p$ / (mean availability)$^{p-1}$, over
  the workers with some availability; 0 if there are none.
* `rest_unit` — $\bar{M}$, the mean `worst_deficit` of the workers who could have one; 0 if none can.
* `rest_factor` — $\gamma$, from `rest_factor` below ([ADR 0036](../../decisions/0036-rest-targets-from-the-input-convex-per-worker.md)).
* `unavailable_at_start`, `unavailable_at_end` — `tuple[tuple[float, ...], ...]`: for each worker and slot, the
  worker's unavailable hours before the slot starts and ends, from `unavailable_before`; a rest's available time is
  its length less the difference ([ADR 0038](../../decisions/0038-rests-count-only-available-time.md)).
* `slot_start_microseconds`, `slot_end_microseconds` — `tuple[int, ...]`: when each slot starts and ends, in whole
  microseconds from the first slot's start (`whole_microseconds`). A rest's hours are the difference divided by
  `MICROSECONDS_PER_HOUR`, exactly the hours datetime arithmetic gives (both divide the same two integers), without
  subtracting datetimes at every rest the search scores (PyPy runs `datetime` as Python code; 2026-11-18).
* `rest_scale` — $\tau = \gamma \cdot \overline{|s|}$, one typical rest target (the mean slot length times $\gamma$),
  the unit each worker's squared hours short are measured in.
* `pair_values` — `tuple[tuple[float, ...], ...]`: `pair_values[w][p]` is what workers `w` and `p` add to the likes
  total as a pair, before dividing by the shift's other slots: both their like values of each other, from
  `pair_values`. Computed once, since the search asks for them at every step.
* `load_classes`, `slot_load_class` — the distinct slot loads, ascending, and for each slot the index of its load
  among them, from `load_classes`, for the workload bound in whole slots
  ([ADR 0040](../../decisions/0040-workload-bound-in-whole-slots.md)).
* `own_whole_slot_sets` — whether that bound takes each worker's sets from their own domain
  ([ADR 0046](../../decisions/0046-whole-slot-sets-from-each-workers-own-domain.md)), as the settings'
  `role_aware_bound` resolves for the run (`uses_own_whole_slot_sets`,
  [ADR 0047](../../decisions/0047-choosing-the-role-aware-bound.md)).

### `uses_own_whole_slot_sets(setting, workers, domains, loads) -> bool`

The role-aware bound's setting resolved: `"on"` gives `True`, `"off"` `False`, and `"auto"` `True` only where the
slots' domains are of at least `AUTO_MIN_DISTINCT_DOMAINS` (3) kinds and at least `AUTO_MIN_LOAD_OUTSIDE` (0.2) of the
load lies outside them: each slot's load times the number of workers not in its domain, over the total load times
the number of workers. Fitted on the benchmark inputs (2026-11-17); a few microseconds.

### `class WorkerConstants`

Immutable.

* `availability` — $\mathrm{av}$, the hours within the period during which the worker is available. Overlapping
  unavailability is counted once.
* `worst_deficit` — $M_w$, the largest total rest deficit the worker could have.
* `likes`, `dislikes` — `frozenset[int]`, the indexes of the workers they like and dislike.

### `availability(worker, period) -> float`

The period's length minus the worker's unavailability within it.

### `slot_load(slot_hours, mean_hours, shift_share) -> float`

A slot's load: $(1 - \sigma) \cdot$ `slot_hours` $+ \; \sigma \cdot$ `mean_hours`, where `mean_hours` is the mean length
of the schedule's slots. With $\sigma = 0$ the load is the slot's hours; with $\sigma = 1$ every slot has the same load.
The total load of all slots equals their total hours.

### `rest_factor(available, slot_hours) -> float` and `rest_target(rest_factor, earlier_hours, later_hours) -> float`

The rest factor and the rest targets ([ADR 0036](../../decisions/0036-rest-targets-from-the-input-convex-per-worker.md),
[ADR 0059](../../decisions/0059-the-rest-target-is-owed-to-the-shift-just-done.md)):

* `rest_factor` — $\gamma = (\sum \text{available} - H) / H$, $H$ the total of `slot_hours`: the schedule's free
  hours per hour of work. 0 if there are no slots.
* `rest_target` — the target for the rest between two consecutive shifts of a worker,
  $\gamma \cdot \text{earlier}$: owed to the shift just done, whatever the later one (`later_hours` is unused, so that
  every caller names both shifts).

### `unavailable_before(unavailable, moment) -> float`

How many hours of a worker's unavailability (sorted, as `Worker` keeps it; overlaps count once) fall before a
moment; 0.0 exactly if none does ([ADR 0038](../../decisions/0038-rests-count-only-available-time.md)).

### `worst_deficit(ranges, min_rest, rest_factor, unavailable=()) -> float`

$M_w$, as the heaviest path through a worker's possible shifts
([ADR 0014](../../decisions/0014-exact-worst-rest-deficit.md)):

* `ranges` — the distinct time ranges of the slots in the worker's domain, sorted. Slots at the same time count once,
  since a worker can only work one of them.
* There's a step from one range to a later one when it starts at least `min_rest` after the first ends, and never
  right as it ends ([ADR 0034](../../decisions/0034-never-back-to-back.md)).
* Each step weighs the deficit it causes, $\max(0, \text{rest target} - \text{rest})$, the target from `rest_target`
  and the rest in available time: less the worker's `unavailable` time within it (ADR 0038). Which steps are legal
  stays on the clock. A sequence's last shift has no rest after it, so no deficit.

It takes $O(n^2)$ time for $n$ ranges. Tests check it against trying every legal sequence.

### `integer_power(base, exponent) -> float`

`base` raised to a whole `exponent`, multiplied out one factor at a time; the workload part's powers use it. Python's
`float ** int` rounds differently in the last digit from one interpreter to another (CPython's `pow` differs from
repeated multiplication for about one value in a thousand), which could make CPython and PyPy break a tie
differently; multiplication rounds the same on both.

### `workload_unit(workers, loads, power) -> float` and `rest_unit(workers) -> float`

The two units above ([ADR 0032](../../decisions/0032-flat-penalty-parts.md)). Measured in them, one shift of imbalance
and the average hour short cost the same at any schedule length.

### `like_value(worker, partner, neutral_partner) -> float` and `pair_values(workers, neutral_partner)`

`like_value` is $l(\text{partner})$ for a worker (a `WorkerConstants`): `LIKED_PARTNER` for a liked partner,
`DISLIKED_PARTNER` for a disliked one, and `neutral_partner` times `DISLIKED_PARTNER` for anyone else. The like values
are named constants with $\beta$ as the unit: `LIKED_PARTNER = 0.0`, `DISLIKED_PARTNER = 1.0`. `pair_values` gives
the table of every pair's value, the same worker twice included (the likes look-ahead may ask for it).

### `load_classes(loads) -> tuple[tuple[float, ...], tuple[int, ...]]`

The distinct loads, ascending, and each slot's index among them. Loads are grouped only when exactly equal, as slots
of the same length are; a load a rounding apart gets a class of its own, which only loosens the bound a little.

### `hours(length) -> float`

A `datetime.timedelta` in hours.

### `whole_microseconds(length) -> int`

A `datetime.timedelta` in whole microseconds, exactly. `MICROSECONDS_PER_HOUR` is an hour in the same unit.

## `penalty` module

> [!NOTE]
> **Implemented**, and covered by tests (`tests/test_penalty.py`). Used by branch and bound
> ([`find_best_schedule`](search.md#find_best_scheduleproblem-constants-prunetrue-on_improvementnone-incrementaltrue-on_progressnone-keep_best_on_interruptfalse-searchresult)), and by the command
> line to show the written schedule's penalty.

The penalty of a (partial) schedule. An **assignment** holds a worker index per slot, in stable slot order, or
`None` for an unfilled slot, as the search state's `assigned` list does. Unfilled slots contribute nothing.

Every penalty is computed from scratch, as a `float`, with sums always taken in the same order (shifts, slots and
workers in their stable order). The same assignment therefore always gets exactly the same penalty, however it was
reached, and filling another slot never lowers it.

### `score(constants, assignment) -> Penalty`

The penalty of a (partial) schedule.

### `class Penalty(total, likes, workload, rest)`

Immutable. `likes`, `workload` and `rest` are the parts before weighting, each in its own units
([ADR 0032](../../decisions/0032-flat-penalty-parts.md)) and at least 0; `total` is their weighted sum,
$a \cdot$ `likes` $+ \; b \cdot$ `workload` $+ \; c \cdot$ `rest`. Only differences between schedules mean anything.

### `lower_bound(constants, assignment, domains) -> float`

A lower bound on the total penalty of every complete schedule extending a partial one, for pruning
([ADR 0024](../../decisions/0024-cheapest-first-value-order-and-workload-bound.md)): the weighted
`likes_lower_bound` and `workload_lower_bound`, plus the weighted rest penalty so far. At most the total penalty of
every completion, and at least the partial schedule's own. Neither look-ahead assumes anything about shift lengths,
so it holds for asymmetric schedules.

* `domains` — for each slot, the workers who can still fill it (in the search, the current domains); only the
  unfilled slots' are used.

There's no look-ahead for rest: a worker can always be given no further shifts, so no future rest deficit is certain.

### `likes_lower_bound(constants, assignment, domains) -> float`

The lowest likes penalty any completion could have. In a complete schedule, each pair of slots in a shared
shift adds both workers' like values of each other, over the shift's other slots; a pair with an unfilled slot adds at
least the lowest such value any workers still in the slots' domains could give. Each pair's best is chosen
independently (even the same worker for both), which can only lower the bound. At least
$\mathcal{L}^{**}(\text{partial})$.

### `workload_lower_bound(constants, assignment, domains) -> float`

The lowest workload penalty any completion could have: `workload_bound_total` of the loads so far, the caps and the
unfilled slots, divided by `workload_unit`. Each worker can gain at most the load of the unfilled slots whose domain
they're in. Which slots overlap is ignored, so it may be lower than anything reachable. At least
$\mathcal{W}^*(\text{partial})$.

### `workload_bound_total(constants, assigned_load, caps, remaining, own_counts) -> float`

The workload bound before normalizing, the higher of two:

* **water-filling** ([ADR 0024](../../decisions/0024-cheapest-first-value-order-and-workload-bound.md)): the unfilled
  slots' load spread so that the least loaded workers are topped up to a common level of load per available hour,
  which minimizes the sum of convex terms; a worker who could take little stops rising early;
* **whole slots** (`whole_slot_bound`, [ADR 0040](../../decisions/0040-workload-bound-in-whole-slots.md)): each
  unfilled slot's load goes whole to one worker, who takes only slots in their own domain
  ([ADR 0046](../../decisions/0046-whole-slot-sets-from-each-workers-own-domain.md)).

Parameters: `assigned_load`, each worker's load so far; `caps`, the load of the unfilled slots in each worker's domains;
`remaining`, the load of the unfilled slots; `own_counts`, for each worker, the number of unfilled slots of each of
`load_classes` in their domain. `workload_lower_bound` calls it, and the `incremental` module its two parts, so they do
the same arithmetic.

`water_filling(constants, assigned_load, caps, remaining)` gives the water-filling part and its level, as
(total, level), and `water_filling_of(power, availabilities, assigned_load, caps, remaining)` the same from the
availabilities, which `IncrementalScore` keeps; `whole_slots(constants, assigned_load, caps, remaining, own_counts,
level, availabilities=None)` the whole-slot part (or `None` where it doesn't apply), from that level. The water level
is found by a sweep over each worker's change points, kept in order in reused arrays of plain numbers
(`_WaterFiller`), and the total is added in a plain loop.

### `likes_penalty(constants, assignment) -> float`

$\mathcal{L}^{**}$: for each filled slot in a shift of more than one slot, its worker's like value of the workers in
the shift's other slots, averaged over those other slots; in units of $\beta$, a disliked partner. The like values are those of `like_value`
in the `constants` module. 0 if every shift has one slot.

### `workload_penalty(constants, assignment) -> float`

$\mathcal{W}^*$: the sum of $\mathrm{av} \cdot (\text{assigned load} / \mathrm{av})^p$ over workers with some
availability, divided by `workload_unit`. 0 if no worker can be assigned anything.

### `rest_penalty(constants, assignment) -> float`

$\mathcal{R}^{**}$ ([ADR 0036](../../decisions/0036-rest-targets-from-the-input-convex-per-worker.md)): for each worker, their deficit $D_w$, the sum over their consecutive shifts of
$\max(0, \text{rest target} - \text{rest})$, and their term `rest_unit` / `worst_deficit` $\cdot D_w^{p_R} /$
`rest_scale`, with $p_R$ = `REST_POWER` (2, so squared; multiplied out one factor at a time, which rounds the same on
every interpreter): squared, so the same shortfall costs more on a worker who already has some, and weighing more for a
worker who could rarely be short. Workers whose worst deficit is 0 can never have one, and count 0.

`worker_deficits(constants, assignment)` gives each worker's $D_w$, and `rest_term(constants, worker, deficit)` one
worker's term.

### Helpers shared with the `incremental` module

`likes_total(constants, assignment)` and `workload_total(constants, assignment)` (the likes and workload penalties
before dividing by their units), `shift_likes_lower_bound(constants, shift, assignment, domains)` (one shift's share of the likes
look-ahead),
`pair_like_value(constants, worker, partner)` (both workers' like values of each other, from `pair_values`), `normalized_likes(constants,
total)`, `rest_deficit(constants, worker, earlier, later)` (one rest's deficit, its rest in available time, from the slots'
times in whole microseconds),
`worker_deficits` and `rest_term` (above). Both modules use them, so that they do the
same arithmetic.

## `whole_slots` module

> [!NOTE]
> **Implemented**, and covered by tests (`tests/test_whole_slots.py`, against brute force).
> See [ADR 0040](../../decisions/0040-workload-bound-in-whole-slots.md),
> [ADR 0044](../../decisions/0044-best-whole-slot-multiplier-by-tangents.md) and
> [ADR 0046](../../decisions/0046-whole-slot-sets-from-each-workers-own-domain.md).

### `whole_slot_bound(power, availabilities, loads, caps, remaining, classes, level) -> float | None`

The bound with the global sets ([ADR 0040](../../decisions/0040-workload-bound-in-whole-slots.md)), used where the
role-aware bound is off ([ADR 0047](../../decisions/0047-choosing-the-role-aware-bound.md)): $T_w$ is the exact
combinations of the remaining slot loads (at most `MAX_LOAD_COMBINATIONS`), or else the intervals
$\lbrace 0 \rbrace \cup [u, L] \cup [2u, 2L] \cup \dots$; both cut at the worker's cap and at
$\lfloor \mathrm{cap} / u \rfloor$ slots. `classes` is (load, count) for every load at least one unfilled slot has,
ascending. Otherwise as `own_whole_slot_bound`.

### `own_whole_slot_bound(power, availabilities, loads, caps, remaining, own_counts, load_classes, level) -> float | None`

A lower bound on the sum of $\mathrm{av} \cdot (\text{load} / \mathrm{av})^p$ over every completion, handing out
the unfilled slots whole, by Lagrangian relaxation: for any $\mu$,
$LB(\mu) = \mu R + \sum_w \min_{z \in T_w} (f_w(z) - \mu z)$ is at most every completion's sum, where
$f_w(z) = \mathrm{av}_w ((x_w + z) / \mathrm{av}_w)^p$ and $T_w$ holds every extra load worker $w$ could get.
$T_w$ comes from the unfilled slots in the worker's own domain (ADR 0046): the exact combinations of their loads,
no more of each load than the worker is in the domain of (at most `MAX_LOAD_COMBINATIONS` combinations), or else
the intervals $\lbrace 0 \rbrace \cup [u_w, L_w] \cup [2u_w, 2L_w] \cup \dots$ up to the number of those slots, cut
at the worker's cap ($u_w$, $L_w$ the smallest and largest of their loads). A worker's sets depend only on their
counts per load, so they're built once per set of counts (`_own_sets`) and kept in a plain dict keyed by the counts
(`_SetsCache`, up to `COMBINATIONS_CACHE_SIZE` sets of counts, for one set of loads and one `MAX_LOAD_COMBINATIONS` at
a time; starting afresh when either changes or it's full). It replaced `functools.lru_cache` keyed by the
(load, count) pairs, which PyPy runs as Python code: with the pairs built and hashed at every bound, that cost the
search 11–32% of its time on PyPy (Phase 11 step 5, 2026-11-17).

The best $\mu$ is found exactly, by tangents (`_best_over_mu`, ADR 0044). $LB$ is concave and piecewise linear in
$\mu$, and each evaluation gives its value and its slope, $R$ less the load the per-worker minimizers hand out:

1. $\mu = 0$ is the rising end: $LB(0) = \sum_w f_w(0)$, computed directly, with slope $R$.
2. From the water level's marginal cost, $\mu$ is multiplied by `MU_GROWTH` until the slope turns negative: the
   falling end (each $\mu$ on the way with a positive slope becomes the rising end).
3. The next $\mu$ is where the tangent lines at the two ends cross. No $LB(\mu)$ is above the crossing's height, so
   the search stops when the value there reaches it (up to a relative `OPTIMUM_GAP`) or its slope is 0; otherwise
   that $\mu$ replaces the end whose slope has the same sign.
4. At most `MAX_MU_STEPS` evaluations, a safeguard; whatever stops the search, the highest value found is returned,
   always a valid bound.

* `own_counts` — per worker, how many unfilled slots in their domain have each load of `load_classes`.
* `load_classes` — the schedule's distinct slot loads, ascending (`ScoringConstants.load_classes`).
* `level` — the water-filling bound's level.
* Returns the bound lowered by a relative `ROUNDING_MARGIN`, or `None` if nothing is left to fill, or a worker with
  no availability (whose term isn't counted) could take load.

Named constants: `MAX_LOAD_COMBINATIONS = 64` (per worker), `COMBINATIONS_CACHE_SIZE = 4096`, `MU_GROWTH = 2.0`,
`OPTIMUM_GAP = 1e-12`, `MAX_MU_STEPS = 60`, `LOAD_TOLERANCE = 1e-9` (hours; so that a count or cap rounding put a hair
short of a whole slot still allows it), `ROUNDING_MARGIN = 1e-9`.

The evaluator is most of the search's time, so it's written for speed: one evaluator (`_OwnEvaluator`), reused and
refilled for every bound, keeps each worker's sets as a table of plain numbers in arrays, and computes each
candidate's term in place, with plain comparisons and the second candidate only where it differs. `_floor` and
`_floor_divide` are written out so that the module gives Python's results when compiled with Cython, whose own
versions of them differ ([Development setup](../../how-to/development-setup.md#compiling-the-scoring)).

## `incremental` module

> [!NOTE]
> **Implemented**, and covered by tests (`tests/test_incremental.py`, against the `penalty` module as the oracle).
> Used by branch and bound ([ADR 0027](../../decisions/0027-incremental-scoring-for-steering.md)).

### `class IncrementalScore(constants, assignment, domains)`

The running totals of one search, kept in step with its assignments, for the value order and the lower bound. They
equal the `penalty` module's values up to rounding (about $10^{-14}$), and so only steer the search.

* `assignment`, `domains` — the search's own (empty) assignment list and current domains, read as the search changes
  them, never changed.

Methods:

* `total()` — the current schedule's total penalty, as `score` would give it.
* `cost_if(slot, worker)` — the total with the worker in the unfilled slot, for the value order.
* `bound()` — the lower bound, as `lower_bound` would give it.
* `bound_without_whole_slots()` — the same bound with the workload part's water-filling alone, computed with the same
  expression, so never above `bound()`. The search checks it first, and computes `bound()`, whose whole-slot part
  costs most of the search's time, only where it doesn't already reach the pocket: the same decisions, at less cost
  (2026-11-15). The water-filling is computed once per state, for both, until the next `assign` or `undo`.
* `rest_lookahead(neighbours)` — the rest look-ahead
  ([ADR 0045](../../decisions/0045-rest-lookahead.md)), before `rest_weight`: for each unfilled slot, the smallest
  increase in the rest penalty among the workers still in its domain against their current slots (`_rest_delta`),
  0 as soon as one would add nothing; then the heaviest group of pairwise conflicting slots, each slot $t$ with the
  earlier slots among its `neighbours` (the problem's, ascending). Computed from scratch on each call. Not part of
  `bound()`, which stays equal to `lower_bound`.
* `assign(slot, worker, narrowed)` — update the totals after the search assigned the slot; `narrowed` is the change
  record's `saved_domains`, (slot, domain before) pairs. Only the assigned worker's load and rest, the shifts with a
  slot assigned or narrowed, and the caps and counts of own slots per load of the workers in the slot's domain and of
  those dropped from a domain change.
* `undo()` — restore the totals from before the latest `assign`, exactly: saved values are put back, never
  subtracted.

Each move's change in the likes, workload and rest totals, the likes look-ahead of a shift and the rest look-ahead
are computed from tables of the constants made once per search (`_Tables`), with plain loops and lists.

The assignment may already be partly filled, as with a history
([ADR 0031](../../decisions/0031-history-as-the-filled-part-of-one-schedule.md)): the totals of what's filled are
then computed from scratch, with `likes_total`, `workload_total` and `rest_penalty`, and kept up to date from there.

