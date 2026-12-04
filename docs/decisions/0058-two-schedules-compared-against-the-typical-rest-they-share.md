# 0058. Two schedules of one input are compared against the typical rest they share

**Status:** Accepted (2026-12-04). Amends [ADR 0054](0054-rest-against-the-typical-rest.md) (a schedule's rests are
judged against its own typical rest) and [ADR 0055](0055-rests-that-could-have-been-longer.md) (nearby schedules are
judged against the audited schedule's typical rest) where two schedules are compared.

## Context

[ADR 0054](0054-rest-against-the-typical-rest.md) judges each rest against the schedule's typical rest: the median of
every rest in the schedule, each per hour of the shift before it.
[ADR 0055](0055-rests-that-could-have-been-longer.md) judges a nearby schedule against the audited schedule's typical
rest, not its own: a nearby schedule that shortens several rests would lower its own typical rest with them. The same
reasoning wasn't applied when two schedules are compared: each was audited against its own typical rest.

**What the planted mistakes showed** (2026-12-04, Phase 14's test of the audit). 151 of the edits damaged one of the
harder input's solved schedules: a single change that makes one worker worse off and nobody better off.
* 108 damaged schedules were dominated by the original, as they should be. The other 43 were dominated by neither.
* Those 43 are exactly the edits that lowered the typical rest, from 3.33 to 3.0 hours per hour of the shift before.
  The damaged schedule then showed fewer short rests than the original (1 or 2 against 4), though nobody rested longer.

**The same happens between settings.** At shift share 0, the harder input's first period has a typical rest of 3.0;
at the defaults, 3.33. Their rests, per hour of the shift before each:

| Setting | Rests per hour of the shift before | Typical | Short rests |
|---|---|---|---|
| Defaults | 2.5, 3, 3, 3, 3.33, 4, 4, 4, 4.5 | 3.33 | 4 |
| Shift share 0 | 2.5, 3, 3, 3, 3, 4, 4, 4, 4.5 | 3 | 1 |

Sorted, shift share 0's rests are nowhere longer than the defaults' and once shorter, yet it showed a quarter of
the short rests. On
the calibration page, the author called shift share 0 the better schedule against rest share 0.5 (batch 2), partly
because its rest problems "are about being at the typical range", and against the defaults (batch 1).

**The risk.** Dominance, and a judge reading the problem lists, can prefer a schedule that shortens everyone's rests,
because it lowers its own yardstick.

**The author's worry** (2026-12-04): a shared standard might smooth out the difference the length of the shift before
makes, a problem met before ([ADR 0051](0051-the-audit-after-reading-cards-by-hand.md)). It doesn't: rests are still
read per hour of the shift before; only the median is taken over both schedules. The author chose a shared typical
rest on 2026-12-04, to be reverted if it does worse.

## Decision

1. **When two schedules of the same input and period are compared, both are audited against one typical rest:** the
   median of every rest in both schedules, each per hour of the shift before it. With a history (the same in both),
   its rests count, as they do in each schedule's own typical rest. The shared typical rest lies between the two
   schedules' own.
2. **Everything in those audits that is judged against the typical rest uses it:** the rest events and their hours
   short, the nearby schedules of the fix search (in place of the audited schedule's own,
   [ADR 0055](0055-rests-that-could-have-been-longer.md)), and which workers' shortest rests are at the typical rest
   and are checked for a rest that could have been longer.
3. **A schedule audited on its own is unchanged:** it's judged against its own typical rest.
4. **Where it applies:** the pairs of schedules the judge and the author compare (Phase 14, step 2) and the
   comparisons of step 3. `tools/tune.py`'s report compares settings over several inputs and audits each schedule
   once, against its own typical rest; how it should use a shared one is left open.

## Consequences

* A damaged schedule no longer passes for better at rest: against the typical rest they share, all 151 damaged
  schedules were dominated by their originals.
* A schedule's problems depend on the schedule it's compared with: in two pairs, the same schedule may show different
  rest events and different fixes (a fix may need more changes to reach a higher typical rest). Each problem names
  the typical rest it's measured against.
* Each pair has its own typical rest, so with three schedules of one input, dominance between the first two and
  between the last two says nothing about the first and the last.
* Of the 29 calibration pairs, the 4 that compare the first period at shift share 0 with another setting changed:
  each is now dominated by the other setting. The second periods all have a typical rest of 3.0 in every setting, so
  nothing else changed. The author's calls on 2 of those 4 were made on the lists before this decision.
* Comparing two schedules costs an audit of each against the shared typical rest, even if they were audited on their
  own before.
