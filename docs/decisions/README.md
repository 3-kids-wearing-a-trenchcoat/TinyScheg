# Architecture Decision Records

This folder records TinyScheg's significant design decisions as
[Architecture Decision Records](https://adr.github.io/) (ADRs), in the format proposed by
[Michael Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions).

An ADR records a decision and the reasoning behind it, not whether it's implemented — implementation status is
tracked in the rest of the docs.

## Statuses

* **Proposed** — under consideration, not yet settled.
* **Accepted** — decided.
* **Amended** — still accepted, but part of it (named in its status) is changed by a later ADR, which is linked.
* **Superseded** — replaced by a later ADR, which is linked. Superseded ADRs are kept, not deleted, so the reasoning
  behind past decisions isn't lost.

ADRs aren't edited after they're accepted, other than to change their status. To change a decision, write a new
ADR that supersedes the old one.

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [0001](0001-model-scheduling-as-csp.md) | Model scheduling as a constraint satisfaction problem | Accepted |
| [0002](0002-backtracking-with-forward-checking.md) | Backtracking search with forward checking | Accepted, amended by [0017](0017-plain-forward-checking-and-pruning-on-ties.md) and [0024](0024-cheapest-first-value-order-and-workload-bound.md) |
| [0003](0003-variable-ordering-mrv-degree.md) | Order variables by MRV and the degree heuristic; no value ordering | Accepted, amended by [0024](0024-cheapest-first-value-order-and-workload-bound.md) |
| [0004](0004-branch-and-bound-with-monotone-penalty.md) | Find the best schedule with branch and bound over a monotone penalty | Accepted, amended by [0017](0017-plain-forward-checking-and-pruning-on-ties.md) and [0024](0024-cheapest-first-value-order-and-workload-bound.md) |
| [0005](0005-weighted-sum-of-normalized-penalties.md) | Score as a weighted sum of normalized per-worker penalties | Accepted, amended by [0032](0032-flat-penalty-parts.md) |
| [0006](0006-convex-function-for-workload-fairness.md) | Use a convex function for workload fairness | Accepted, amended by [0013](0013-availability-weighted-workload.md) and [0021](0021-power-function-for-workload-fairness.md) |
| [0007](0007-greedy-bound-for-worst-rest-deficit.md) | Bound the worst rest deficit greedily | Superseded by [0014](0014-exact-worst-rest-deficit.md) |
| [0008](0008-undo-through-trail.md) | Undo assignments through a trail | Superseded by [0016](0016-undo-through-change-records-on-the-call-stack.md) |
| [0009](0009-yaml-input-with-time-based-variations.md) | YAML input with time-based post variations | Accepted |
| [0010](0010-python-rewrite.md) | Rewrite in Python | Accepted |
| [0011](0011-no-output-for-infeasible-inputs.md) | No output for infeasible inputs | Accepted |
| [0012](0012-deterministic-path-independent-scoring.md) | Deterministic, path-independent scoring and output | Accepted, amended by [0027](0027-incremental-scoring-for-steering.md) |
| [0013](0013-availability-weighted-workload.md) | Weight the workload penalty by availability | Accepted, amended by [0015](0015-normalize-workload-by-packable-maximum.md) and [0026](0026-workload-counts-shifts-and-hours.md) |
| [0014](0014-exact-worst-rest-deficit.md) | Calculate the worst rest deficit exactly | Accepted, amended by [0036](0036-rest-targets-from-the-input-convex-per-worker.md), [0038](0038-rests-count-only-available-time.md) and [0059](0059-the-rest-target-is-owed-to-the-shift-just-done.md) |
| [0015](0015-normalize-workload-by-packable-maximum.md) | Normalize workload by each worker's packable maximum | Superseded by [0032](0032-flat-penalty-parts.md) |
| [0016](0016-undo-through-change-records-on-the-call-stack.md) | Undo through change records on the call stack | Accepted |
| [0017](0017-plain-forward-checking-and-pruning-on-ties.md) | Plain forward checking, and pruning on ties | Accepted |
| [0018](0018-slot-generation-by-segments.md) | Generate shifts per segment | Accepted |
| [0019](0019-output-as-a-time-by-post-grid.md) | Output the schedule as a time-by-post grid | Accepted |
| [0020](0020-report-where-infeasibility-was-found.md) | Report where infeasibility was found | Accepted |
| [0021](0021-power-function-for-workload-fairness.md) | Use a whole-number power for workload fairness | Accepted |
| [0022](0022-scoring-parameters-with-defaults-and-input-overrides.md) | Scoring parameters: named defaults, optionally set in the input | Accepted, amended by [0023](0023-dislikes-outweigh-likes.md), [0028](0028-rest-factor-default-2-5.md), [0032](0032-flat-penalty-parts.md) and [0039](0039-default-weights-from-the-users-trade-offs.md) |
| [0023](0023-dislikes-outweigh-likes.md) | A dislike outweighs a like: the neutral partner value stays below 1/2 | Accepted |
| [0024](0024-cheapest-first-value-order-and-workload-bound.md) | Speed up branch and bound: cheapest-first value order and a lower bound on workload | Accepted, amended by [0040](0040-workload-bound-in-whole-slots.md) and [0045](0045-rest-lookahead.md) |
| [0025](0025-order-interchangeable-slots.md) | Fill a shift's interchangeable slots in ascending worker order | Accepted |
| [0026](0026-workload-counts-shifts-and-hours.md) | Workload counts shifts as well as hours | Accepted |
| [0027](0027-incremental-scoring-for-steering.md) | Incremental scoring to steer the search, exact scoring to decide it | Accepted |
| [0028](0028-rest-factor-default-2-5.md) | Default rest factor 2.5 | Superseded by [0036](0036-rest-targets-from-the-input-convex-per-worker.md) |
| [0029](0029-schedule-history-input.md) | Schedule history: previous inputs and their schedules, read back as fixed history | Accepted, amended by [0031](0031-history-as-the-filled-part-of-one-schedule.md) |
| [0030](0030-history-in-scoring.md) | History in scoring: the history and the new schedule scored as one | Accepted, amended by [0031](0031-history-as-the-filled-part-of-one-schedule.md) |
| [0031](0031-history-as-the-filled-part-of-one-schedule.md) | History as the already-filled part of one schedule | Accepted, refined by [0037](0037-worst-rest-deficit-from-scratch-over-the-history.md) |
| [0032](0032-flat-penalty-parts.md) | Flat penalty parts: one event costs the same at any schedule length | Accepted, amended by [0039](0039-default-weights-from-the-users-trade-offs.md) |
| [0033](0033-pypy-for-development-runs.md) | PyPy for development runs; the code stays Python 3.11-compatible | Accepted; point 4 superseded by 0064 |
| [0034](0034-never-back-to-back.md) | A worker is never assigned back-to-back shifts, whatever the minimum rest | Accepted |
| [0035](0035-search-progress-and-keeping-the-best-on-interrupt.md) | The search shows its progress, and Ctrl+C keeps the best schedule found so far | Accepted |
| [0036](0036-rest-targets-from-the-input-convex-per-worker.md) | Rest targets derived from the input, for the rest between two shifts, with each worker's shortfall squared | Accepted, amended by [0038](0038-rests-count-only-available-time.md) and [0059](0059-the-rest-target-is-owed-to-the-shift-just-done.md) |
| [0037](0037-worst-rest-deficit-from-scratch-over-the-history.md) | Each worker's worst rest deficit counts every history slot they could have filled | Accepted |
| [0038](0038-rests-count-only-available-time.md) | A rest counts only the time the worker was available | Accepted |
| [0039](0039-default-weights-from-the-users-trade-offs.md) | Default weights from the user's trade-offs: likes : workload : rest = 0.45 : 1 : 0.25, neutral partner 0.44 | Accepted, amended by [0060](0060-default-shift-share-0-25.md) |
| [0040](0040-workload-bound-in-whole-slots.md) | A workload bound in whole slots | Accepted, amended by [0044](0044-best-whole-slot-multiplier-by-tangents.md) and [0046](0046-whole-slot-sets-from-each-workers-own-domain.md) |
| [0041](0041-parallel-search-with-the-sequential-result.md) | Branch and bound in parallel processes, with exactly the sequential result | Accepted, amended by [0043](0043-one-process-per-physical-core.md) |
| [0042](0042-warn-when-the-next-period-cant-be-filled.md) | Warn when a schedule leaves the next period no legal schedule | Accepted |
| [0043](0043-one-process-per-physical-core.md) | By default, one search process per physical core | Superseded by [0062](0062-counting-physical-cores-without-psutil.md) |
| [0044](0044-best-whole-slot-multiplier-by-tangents.md) | The whole-slot bound's best multiplier, found exactly by tangents | Accepted |
| [0045](0045-rest-lookahead.md) | A rest look-ahead in the lower bound | Accepted |
| [0046](0046-whole-slot-sets-from-each-workers-own-domain.md) | The whole-slot bound's sets from each worker's own domain | Accepted, amended by [0047](0047-choosing-the-role-aware-bound.md) |
| [0047](0047-choosing-the-role-aware-bound.md) | Choosing the role-aware bound: on, off, or automatically from the input | Accepted |
| [0048](0048-an-audit-that-only-observes.md) | An audit that only observes: each worker's grievances as events, against the best-off peer | Accepted, amended by [0050](0050-a-fix-harms-only-where-a-workers-own-situation-gets-worse.md), [0051](0051-the-audit-after-reading-cards-by-hand.md), [0053](0053-load-against-the-workers-own-share.md), [0054](0054-rest-against-the-typical-rest.md) and [0057](0057-avoidable-events-are-those-a-harmless-fix-removes.md) |
| [0049](0049-partners-in-the-audit.md) | Partners in the audit: a disliked person in a shift is an event in itself; a missing like, by the worker's own likes applied to a peer's shifts | Accepted, amended by [0051](0051-the-audit-after-reading-cards-by-hand.md) |
| [0050](0050-a-fix-harms-only-where-a-workers-own-situation-gets-worse.md) | A fix harms a worker only where their own situation gets worse | Accepted |
| [0051](0051-the-audit-after-reading-cards-by-hand.md) | The audit after reading cards by hand: load in hours, rest by the shift just done, a missing like in the worker's own shifts, a dislike cancels the like it meets | Accepted, amended by [0053](0053-load-against-the-workers-own-share.md) and [0057](0057-avoidable-events-are-those-a-harmless-fix-removes.md) |
| [0052](0052-a-worker-panel-as-a-check-on-the-audit.md) | A worker panel: a language model plays each worker, as a check on the audit | Accepted, amended by [0055](0055-rests-that-could-have-been-longer.md) and [0056](0056-the-worker-panel-states-when-each-complaint-counts.md) |
| [0053](0053-load-against-the-workers-own-share.md) | Load against the worker's own share, its events rounded to the nearest shift | Accepted |
| [0054](0054-rest-against-the-typical-rest.md) | Rest against the schedule's typical rest, per hour of the shift before it | Accepted, amended by [0055](0055-rests-that-could-have-been-longer.md) and [0058](0058-two-schedules-compared-against-the-typical-rest-they-share.md) |
| [0055](0055-rests-that-could-have-been-longer.md) | Rests that could have been longer, and nearby schedules judged against the audited schedule's typical rest | Accepted, amended by [0058](0058-two-schedules-compared-against-the-typical-rest-they-share.md) |
| [0056](0056-the-worker-panel-states-when-each-complaint-counts.md) | The worker panel states when each kind of complaint counts, and runs on Haiku | Accepted |
| [0057](0057-avoidable-events-are-those-a-harmless-fix-removes.md) | Avoidable events are those a harmless fix removes, and avoidable hours short those it saves | Accepted |
| [0058](0058-two-schedules-compared-against-the-typical-rest-they-share.md) | Two schedules of one input are compared against the typical rest they share | Accepted |
| [0059](0059-the-rest-target-is-owed-to-the-shift-just-done.md) | The rest target is owed to the shift just done | Accepted |
| [0060](0060-default-shift-share-0-25.md) | Default shift share 0.25 | Accepted |
| [0061](0061-workers-who-must-never-share-a-shift.md) | Workers who must never share a shift | Accepted |
| [0062](0062-counting-physical-cores-without-psutil.md) | Counting physical cores without psutil | Accepted |
| [0063](0063-the-interface-as-a-local-web-page.md) | The graphical interface as a local web page | Accepted |
| [0064](0064-cpython-with-compiled-scoring-in-one-file.md) | The release as one file: CPython with the scoring compiled by Cython | Accepted |

## Template

```markdown
# NNNN. Title

**Status:** Proposed | Accepted | Superseded by [NNNN](NNNN-....md)

## Context

What is the issue that motivates this decision?

## Decision

What is the change being made?

## Consequences

What becomes easier or harder because of this decision?
```
