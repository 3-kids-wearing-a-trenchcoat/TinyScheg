# 0060. Default shift share 0.25

**Status:** Accepted (2026-12-10). Amends [0039](0039-default-weights-from-the-users-trade-offs.md) (the default shift
share, which stayed 0.5 there).

## Context

The shift share $\sigma$ blends each slot's hours with one average slot when counting a worker's load
([ADR 0026](0026-workload-counts-shifts-and-hours.md)): a slot counts $(1 - \sigma)$ times its hours plus $\sigma$
times the mean slot's. [ADR 0039](0039-default-weights-from-the-users-trade-offs.md) kept it at 0.5: at 0, hours only,
tight schedules gave one worker several short shifts with short rests where the rest part couldn't keep them apart
([future work](../explanation/future-work.md#workload-in-hours-only)).

Since then:

* The audit measures load in hours alone ([ADR 0051](0051-the-audit-after-reading-cards-by-hand.md)), and the author
  confirmed it (2026-12-08): hours are the load, given appropriate rest after each shift, and rest in proportion to
  the shift just done is appropriate. Five 2-hour shifts with the minimum rest between them equal two 4-hour shifts
  and a 2-hour one with 12-hour rests, at the same 10 hours.
* The model's rest target follows the shift just done
  ([ADR 0059](0059-the-rest-target-is-owed-to-the-shift-just-done.md)), as the audit's does.
* Phase 14's tuning loop ([roadmap](../roadmap.md#phase-14-tuning-with-the-audit-and-a-judge), step 3) compares
  settings without supervision. Each round, each of the five parameters gets a challenger one step either side of the
  leader, compared with it on the hard tier's 6 tuning inputs, each period alone and the second after a fixed first (12
  comparisons per challenger). A comparison is even if the schedules are the same; otherwise dominance on the typical
  rest they share decides ([ADR 0058](0058-two-schedules-compared-against-the-typical-rest-they-share.md)); otherwise
  the judge (version 5 of the author's rules, on a local language model), asked both ways round and twice each way,
  counting only if every answer agrees. A challenger replaces the leader with at least 2 net wins and no net loss by
  dominance; with none, the steps halve, down to a floor.

## Decision

The default shift share is **0.25**. The other defaults stay as
[ADR 0039](0039-default-weights-from-the-users-trade-offs.md) set them: likes : workload : rest = 0.45 : 1 : 0.25,
neutral partner 0.44, workload power 2.

The evidence:

* **From the defaults** (`real-2`, 2026-12-08, under ADR 0036's rest target): shift share 0.25 won 2 comparisons and
  lost none, one by dominance and one by the judge in all 4 answers. The author's call on the judge's decision
  (2026-12-09): the same schedule, and clearly better, on load and rest, at the cost of one missing like. No other
  challenger qualified; shift share 0.75 won one and lost one.
* **From 0.25, under ADR 0059's rest target** (`real-3`, 2026-12-09 and 2026-12-10): three rounds, the steps halving
  from 0.1 for the three weights' shares and the neutral partner, 0.25 for the shift share and 1 for the power, down to
  0.025 and 0.0625. No challenger qualified. Of 312 comparisons, 239 were the same schedules, 26 decided by dominance
  (all for 0.25), 25 judged (12 steadily: 8 for 0.25, and 4 for four different challengers) and 22 left unjudged once
  their challengers could no longer qualify.
* **Below 0.25:** hours only (0) won one comparison by the judge and lost one by dominance; 0.125 lost one by
  dominance; 0.1875 gave the same schedules in 11 of 12. So the evidence moves the shift share to 0.25, not to 0.
* **On the 3 held-back inputs**, 0.25 against 0.5: better by dominance on `hard_03`, in both periods; the same
  schedules on `hard_09`; on `hard_06`, the judge preferred 0.5 in the first period (all 4 answers) and in 3 of 4
  answers in the second (unsteady, so even). The author, asked on both `hard_06` pairs (2026-12-10, both weakly):
  0.25. Two won, one lost.
* Every schedule in these comparisons was proven the best within 10 minutes.
* The author's trade-offs hold as before (`tests/test_default_tradeoffs.py`), with the same costs: they're priced for
  an average shift, where the shift share changes nothing.
* **The worker panel** ([ADR 0052](0052-a-worker-panel-as-a-check-on-the-audit.md)) on the hard tier at 0.25
  (2026-12-10: a language model playing each of the 262 workers of the 18 schedules) raised 479 of the 484 complaints
  the schedules' facts support, made no false claim about another worker, and raised 10 that the facts don't support.
  Checked against the audit, it found no grievance the audit misses. Where the two differ, the audit's own rules
  account for it: 62 rests at or above the typical rest, which the panel's instructions count when others got more
  rest per hour, but the audit doesn't; 117 loads that the audit doesn't count, 96 of them above the worker's own share
  by less than half a shift, which the audit rounds away, and 21 above some peers but not above the worker's own share;
  and 7 missing likes, which differ because the audit doesn't count a like of a worker who dislikes back, and the panel,
  seeing only each worker's own preferences, can't know that. One thing a schedule maker might ask about: in
  `hard_09`'s first period, one worker available for 12 hours works none, as at 0.5.

## Consequences

* Load leans further towards hours. Where the mean slot is 3 hours, a 2-hour shift counts 2.25 hours instead of 2.5,
  and an 8-hour one 6.75 instead of 5.5. Giving a worker one shift more costs less than before, as long as the hours
  stay even.
* ADR 0039's concern about hours only, several short shifts at short rests in tight schedules, is eased, not removed:
  a shift still counts a quarter of an average one on top of its hours. The tuning ran on loose inputs only (the hard
  tier: 24-hour periods, 12 to 16 workers, shifts of 2 to 4 hours and an 8-hour desk); tight inputs and longer periods
  weren't compared. Hours only stays [future work](../explanation/future-work.md#workload-in-hours-only).
* Most of the judge's verdicts that kept the likes and rest shares where they are cited rule T, a like worth one short
  rest (10 of the 12 steady ones), and some cited rule W, that a short rest can't be made up later (4). The author
  questioned both on 2026-12-10: T may not hold between different workers, and a short rest can be made up later, for
  example by a longer rest. The shift share's move rests on dominance and on rules L, R and K, so this ADR doesn't
  depend on them. The judge's next version and a re-judging of those verdicts come after version 1.0
  ([future work](../explanation/future-work.md#phase-14s-lean-order-what-comes-after-the-first-real-round)).
* Inputs that set `shift_share` aren't affected.
