# 0057. Avoidable events are those a harmless fix removes, and avoidable hours short those it saves

**Status:** Accepted (2026-12-02). Amends [ADR 0048](0048-an-audit-that-only-observes.md) (which events
`tools/tune.py` records as having a harmless fix) and [ADR 0051](0051-the-audit-after-reading-cards-by-hand.md) (the
same measure in hours).

## Context

In [Phase 14](../roadmap.md#phase-14-tuning-with-the-audit-and-a-judge), a language model judges pairs of schedules.
On 2026-12-02 its second version was given each kind's measures as a table, beside each worker's problems. One of its
answers noted that the table counted 2 avoidable missing likes where the problem lists marked 1.

* **The cause.** The measure of [ADR 0048](0048-an-audit-that-only-observes.md), "the events with a harmless fix",
  counted every event of a grievance that has one. But a fix may remove only some of them: its card says how many.
* **An example.** The second period of the lab's `hard_01` input, solved at shift share 0:
  * Avery has two short rests, 6 hours short in all. The smallest harmless fix removes one of them.
  * Blake has two shifts with nobody they like. Their fix also removes one.
  * The measure counted 2 rest events and 6 hours short, and 2 missing likes. No fix that was found removes
    Avery's second short rest, yet it counted as avoidable.
* **What the measure is for.** The tuning notes read it as "the clearest sign the model chose worse than it could
  have". Only what a fix removes is such a sign.

The user decided to count only what fixes remove, and made three choices on 2026-12-02 (below).

## Decision

1. **The measure counts the events harmless fixes remove.** For each grievance with a harmless fix, that is the
   number of events its fix removes, as its card shows. A worker's disliked partners are separate grievances, and
   are added together within the kind.
2. **The fix is the one the card shows:** the grievance's smallest harmless fix, the first found among those with
   the fewest changes. Another fix of the same size might remove more. The measure follows the card rather than
   search for the most a fix could remove, which would cost more search and could name a different fix from the
   card's.
3. **In hours:**
   * **Load is unchanged.** A load fix removes the worker's load event, and with it the whole excess.
   * **Rest counts the hours short the fix saves its worker:** their hours short before the fix, minus after,
     against the audited schedule's typical rest ([ADR 0055](0055-rests-that-could-have-been-longer.md)). A fix
     reshuffles shifts, so the rests it removes can't be matched one to one with those before it.
4. **The closing table stays as it is.** It sorts each grievance's events by its fix: harmless, only transfers, no
   fix within reach, or in the history. Splitting one grievance's events across those columns would muddle what it
   shows. Only the measures that tuning reads change.

## Consequences

* The avoidable measures never exceed the counts they replace, and they now say what the cards say. The judge's
  table and its problem lists agree.
* A grievance's cards and its closing table cell are unchanged. So are which fixes are found and the cost of the
  search, since the fix records the hours it saves as it's found.
* Results recorded before this decision count the old way. They aren't comparable on the avoidable measures until
  re-audited with `python tools/tune.py reaudit STAGE`.
* Where fixes of the same size remove different numbers of events, the count depends on which one the search finds
  first. That's rare, and it matches what the card reports.
