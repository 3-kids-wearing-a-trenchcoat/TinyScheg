# 0061. Workers who must never share a shift

**Status:** Accepted (2026-12-10).

## Context

A worker's dislikes are a preference, weighed in the penalty
([ADR 0023](0023-dislikes-outweigh-likes.md)): TinyScheg may still put two workers who dislike each other in one
shift when keeping them apart would cost someone more elsewhere, such as a clearly worse rest or load. In the author's
words (2026-12-04), workers who dislike each other "can be told to suck it up". Some can't: two workers who truly
can't work together have to be kept apart whatever it costs, and today the only way to do that is to edit the
schedule afterwards.

When symmetric preferences were decided against (2026-12-09,
[future work](../explanation/future-work.md#symmetric-preferences)), this case was left to a hard constraint, planned
for the first release ([roadmap](../roadmap.md#phase-15-a-first-release-version-10), Phase 15's step 2). Its design was
agreed with the author on 2026-12-10.

## Decision

The input can name workers who must **never share a shift**, as a hard constraint like availability, roles and the
minimum rest.

* **In the input,** on each worker, like `likes` and `dislikes`: an optional `never_with`, a list of other workers'
  names.

  ```yaml
  - name: "Jill"
    likes: ["Jack"]
    never_with: ["Jeff"]
  ```

* **Always mutual.** "A never shares a shift with B" is the same constraint as "B never shares a shift with A", so
  naming the pair on either worker is enough; naming it on both is allowed.
* **Sharing a shift** means what it means for likes and dislikes: holding two slots of the same shift (the same post
  at the same time). Two workers at different posts at the same time don't share a shift.
* **Checks on the input,** with the other rules spanning several entries: every name in `never_with` is another
  existing worker, not the worker themselves.
* **It overrides likes and dislikes between the pair** (the author, 2026-12-10). Either may like or dislike the
  other, in either direction, and it's no error; it just stops counting, since they never share a shift.
* **The new period only.** With a [history](0031-history-as-the-filled-part-of-one-schedule.md), the constraint
  applies to the new period's shifts. A history shift is what happened, even if the pair shared it before the
  constraint was added, and isn't a violation.
* **In the search,** it's checked like the other constraints, by forward checking: when a worker is given a slot, the
  workers they must never share a shift with are removed from the domains of the shift's other unfilled slots, and
  restored on undo.
* **Before the search,** a check per shift, alongside the slots no worker can fill
  ([ADR 0020](0020-report-where-infeasibility-was-found.md)): a shift whose slots can be filled by different workers
  from their initial domains, but only by putting together a pair who must never share a shift, makes the input
  unsolvable. Each such shift is reported, with the pairs among its candidates, e.g.
  `front gate, 2025-01-01 02:00–05:00 can only be filled by putting together workers who must never share a shift
  (Jill and Jeff)`. A shift that can't be filled by different workers at all is left to the search's report, as
  today.
* **Everywhere a schedule's legality is checked:** the independent schedule checker reports a pair sharing a shift
  in the new period as a violation, and the audit's search for fixes, which has its own legality check, never
  proposes a change that puts such a pair together.
* **In the audit,** a like between the pair doesn't count, as a like met by a dislike doesn't
  ([ADR 0051](0051-the-audit-after-reading-cards-by-hand.md)). Otherwise a worker whose only liked worker is one they
  must never share a shift with would have a missing like on every shift, which no change could remove. A dislike
  between them can't give a grievance, since they never share a shift.

## Consequences

* Two workers who must be kept apart are, by the search itself, with no editing afterwards. The constraint can make
  an input unsolvable; the likeliest way, a shift only the pair can staff together, is named before the search, and
  any other is left to the search's report of where it got stuck.
* The penalty doesn't change: a like or a dislike counts only between workers sharing a shift, so between the pair
  they're overridden with no change to the scoring. The pair's preferences are still in the scoring's constants,
  which only ever see fewer options in the search, so its bounds stay valid.
* The search prunes more on inputs that use it (the pair's partners removed early); inputs that don't are unaffected,
  apart from an empty check per assignment.
* The warning that the next period has no legal schedule
  ([ADR 0042](0042-warn-when-the-next-period-cant-be-filled.md)) includes the constraint, since it searches the same
  problem a period later.
* The graphical interface edits `never_with` on each worker, and can show it on both workers of the pair; a like or
  dislike between them needn't be shown among the conflicting preferences, since it doesn't count.
* Inputs written before this decision are unchanged: `never_with` is optional.
