# 0059. The rest target is owed to the shift just done

**Status:** Proposed (drafted 2026-12-09). Would amend [ADR 0036](0036-rest-targets-from-the-input-convex-per-worker.md)
(its decision 2: the target for the rest between two shifts is $\gamma$ times the mean of their lengths) and
[ADR 0014](0014-exact-worst-rest-deficit.md) (each step's target in the worst possible shortfall).

## Context

[ADR 0036](0036-rest-targets-from-the-input-convex-per-worker.md) gives the rest between two consecutive shifts $s$
and $s'$ of a worker the target $\gamma \cdot (|s| + |s'|) / 2$: each shift sits in the middle of its share of free
time, half before it and half after, so that nothing is assumed about which side of a shift its demand falls on (a
patrol is tiring after; being on call may not be).

**The author judges a rest by the shift before it.** Reading schedules by hand on 2026-11-20, the author expected the
rest after a shift twice as long to be twice as long, and didn't count a rest as short because of the shift that
follows it ([ADR 0051](0051-the-audit-after-reading-cards-by-hand.md)): offered the choice between judging a rest by
both shifts around it, by the shift before it, or as shorter only if shorter both in hours and per hour, the author
chose the shift before it. The audit has judged rests that way since
([ADR 0054](0054-rest-against-the-typical-rest.md)). On 2026-12-08, the author added that rest in proportion to the
shift just done is appropriate rest: five 2-hour shifts with 6-hour rests between them are as fair as two 4-hour
shifts and a 2-hour one with 12-hour rests, at the same 10 hours. On 2026-12-09, asked whether rest is owed to the
shift just done whatever the work, the author agreed, accepting that this assumes a shift's demand falls after it.
So the model aimed at something slightly different from what the audit checks
([future work](../explanation/future-work.md#a-rest-target-judged-by-the-shift-before-it), deferred on 2026-11-20
until tuning showed whether it matters).

**How often the two targets disagree** (2026-12-09, measured in the lab on schedules the current model chose, each
judged rest of the new period measured against both targets, at the same $\gamma$):

| Schedules | Rests | Between shifts of different lengths | Short only by the shift before | Short only by the mean | Hours short the mean misses | Hours short the mean adds |
|---|---|---|---|---|---|---|
| Hard tier, 6 tuning inputs, both periods | 135 | 44 | 4 | 15 | 57 | 30 |
| 9 benchmark inputs mixing 1–2-hour shifts with 4–8-hour ones | 280 | 73 | 14 | 17 | 104 | 52 |

About a third of the rests lie between shifts of different lengths, the only ones where the targets differ, and on
both sets the mean misses about twice as many hours short as it adds. What it misses are rests after a long shift
followed by a shorter one: after an 8-hour shift and before a 4-hour one, a 17-hour rest is 3.9 hours short of the
mean's 20.9-hour target and 10.8 hours short of the 27.8 hours owed to the 8-hour shift ($\gamma = 3.48$). What it
adds are rests before a longer shift: between a 2-hour and a 3-hour shift, a 7-hour rest is 1.2 hours short of the
mean's 8.2 hours, and meets the 6.6 hours owed to the 2-hour shift ($\gamma = 3.28$).

**Solved with the target owed to the shift before** (2026-12-09, in the lab, at the tuning leader's setting, the
target swapped in the program's one function for it), against the same setting's schedules with the mean target, on
the 6 tuning inputs' 12 comparisons: 6 identical schedules (five first periods, where few rests lie between shifts of
different lengths, and one second period); 3 where the new target's schedule dominates (no worse in any of the
audit's measures, better in at least one: both periods of `tier_hard_04` and the second of `tier_hard_05`); none
where it's dominated; 3 left to the judge (the second periods of `tier_hard_01`, `tier_hard_02` and `tier_hard_07`),
which chose the new target's schedule in all 4 answers on each (both ways round, twice). So 6 wins and no losses, the
judge calling 5 of its 12 answers clear and 7 weak. On `tier_hard_07` the new target's schedule also avoided a disliked
partner, at the cost of its most aggrieved worker resting 1 hour less. All 24 schedules were proven the best.

## Decision

1. **The target for the rest between two consecutive shifts $s$ and $s'$ of a worker is $\gamma \cdot |s|$:** owed to
   the shift just done, whatever the shift after it. Everything else in
   [ADR 0036](0036-rest-targets-from-the-input-convex-per-worker.md) stays: $\gamma$ derived from the input, the rests
   before a worker's first shift and after their last not judged, each worker's shortfall squared and measured in
   typical targets $\tau = \gamma \cdot \bar{|s|}$, and rests counted in available time
   ([ADR 0038](0038-rests-count-only-available-time.md)).
2. **The worst possible shortfall** $M_w$ ([ADR 0014](0014-exact-worst-rest-deficit.md)) is computed with the same
   target, as it was with the mean.
3. **The model and the audit now judge a rest by the same shift.** They still measure against different standards:
   the model against $\gamma$, derived from the input; the audit against the schedule's typical rest, per hour of the
   shift before ([ADR 0054](0054-rest-against-the-typical-rest.md)).

The penalty stays monotone along the search, as branch and bound needs
([ADR 0004](0004-branch-and-bound-with-monotone-penalty.md)). A shift $s$ placed between a worker's shifts $e$ and
$l$ splits their rest $R$ into two rests that add up to $R - |s|$ (the worker is available during $s$), while the
targets become $\gamma |e|$ and $\gamma |s|$ in place of $\gamma |e|$: the two shortfalls before clipping at 0 add up
to the old one plus $(\gamma + 1) \cdot |s|$, so the clipped ones add up to at least the old clipped one. A shift
added before a worker's first or after their last adds a rest with a shortfall of at least 0. So each worker's
shortfall never falls as slots are filled, and the rest look-ahead's argument
([ADR 0045](0045-rest-lookahead.md)), which needs only that, holds unchanged. In the program, every rest target goes
through one function, used by the penalty, the incremental scoring, the look-ahead and the worst shortfall.

## Consequences

* **Rests after long shifts are protected, and rests before them aren't.** A worker given a long shift is owed a long
  rest after it: after an 8-hour shift on the hard tier, 26 to 28 hours; after a 12-hour shift, about 40. With the
  shortfall squared per worker, workers who do long shifts can carry much of the rest penalty. The author accepted
  this on 2026-12-09: real schedules rarely have that much slack or shifts that long, and where they do, rest should
  follow the shift before. The rest before a long shift is no longer asked for beyond what the shift before it is
  owed: between a 2-hour and an 8-hour shift, the target falls from $5\gamma$ to $2\gamma$.
* **Work whose demand falls before a shift isn't modelled** (being on call, a shift that needs preparation). The
  minimum rest still applies before every shift; anything more before a shift would need a setting, which the author
  didn't ask for.
* **Rests after short shifts sit near the minimum.** With $\gamma$ about 3.3 on the hard tier, the target after a
  2-hour shift is 6.6 hours, just above a 6-hour minimum rest. That matches the author's answer of 2026-12-08 (2-hour
  shifts at the minimum rest are fair), and the case ADR 0036 already noted for shifts of one length (`sweep_02`).
  Between a 2-hour shift and a longer one, the mean used to lift the target; it no longer does.
* **The same two shifts no longer cost the same in either order.** ADR 0036's provable property "the same pair costs
  the same in either order" is replaced by its opposite: a long shift followed by a short one asks for more rest than
  the same two shifts the other way round. The test of the target as a mean is replaced likewise. The other
  properties (resting well beats resting at the minimum, a long shift earns its rest, the same shortfall spread beats
  it on one worker, ...) still hold and stay.
* **Tuning starts again from the leader under the new target.** The weights were tuned with the mean target, and the
  balance between rest and the other parts moves with it; round 2 of the first real tuning run was stopped on
  2026-12-09 for this reason. The loop needs no change.
* **The docs** describing the rest part ([scoring](../explanation/scoring.md), the API reference of
  `tinyscheg.scoring`) change with it, and the future-work entry and the roadmap's item for it are closed.
