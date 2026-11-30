# 0056. The worker panel states when each kind of complaint counts, and runs on Haiku

**Status:** Accepted (2026-11-30). Amends [ADR 0052](0052-a-worker-panel-as-a-check-on-the-audit.md): what a worker
is asked (its section 3), what a worker sees (section 2, with additions) and the model it runs on (section 4.1, and
Haiku under "not taken").

## Context

Under [ADR 0052](0052-a-worker-panel-as-a-check-on-the-audit.md), the panel's instructions are minimal: read the
schedule as this worker would and raise what you'd actually raise. The panel then raises what stands out to the
model, not everything that fits. ADR 0052 noted it already: workers whose own rest was at the minimum often didn't
raise it, and none raised a rest that was short only in proportion to the shift before it.

From 2026-11-22 to 2026-11-29 the wording was worked on in a lab, on 15 workers of the step 4 schedules, then on 13
more whose audit found nothing, and on one 48-hour schedule:
* **Local language models** (run on the author's own machines) made it cheap to try many wordings, with Claude's
  Haiku and Sonnet run at milestones.
* **Every complaint any run raised went into one labelled pool:** what in the worker's schedule it's about, and
  whether it states something false or something the input rules out. Each wording was scored by the legitimate
  complaints it raised and the false ones it made. A legitimate rest complaint is a rest at or below the schedule's
  typical rest per hour of the shift before it ([ADR 0054](0054-rest-against-the-typical-rest.md)), with someone
  else resting more.

What was learned:
1. **Left to judge, models judge differently and miss a lot.** On the 15 workers, the current instructions with
   Sonnet raised 21 of the 36 legitimate complaints: 9 of 22 rests, 8 of 10 workloads, 4 of 4 likes. Each model also
   brought its own priors, such as night shifts, against the input's rule.
2. **Stating, for each kind of complaint, when it's worth raising** closed the gap: 36 of 36 on Sonnet.
3. **How a condition is phrased matters.** It works when the others are its subject and it counts in one direction:
   "at least one other worker gets more rest than you". "Your rest is shorter than at least one other's" was read
   backwards, by Haiku always and by a local model sometimes.
4. **Some mistakes were lookups, not judgement.**
   * A model read the shift after a rest as the one before it.
   * A model took another worker's line in the list of everyone's shifts as its own.

   Two input additions, a rest line that names the shift before it and the worker's own shifts repeated in their
   profile, removed every such slip on every model tried.
5. **Haiku at low effort sometimes answers an empty list without thinking at all.** At medium effort this mostly
   stops. On the 48-hour schedule, medium effort again gave empty and cut-short answers, and high effort didn't.

## Decision

### 1. What a worker is asked: when each kind of complaint counts

1. **For each kind of complaint the panel checks, the instructions state the conditions under which it's worth
   raising.** The kinds are workload, rest, people the worker likes and people they dislike.
   * **The conditions compare the worker with the others,** never with a threshold. A rest isn't too short on its
     own, only against the others' rests.
   * **A condition may say when a complaint is legitimate, never what it's worth against another kind.** How much a
     liked partner is worth in rest stays for the model to weigh.
2. **The conditions, as decided now:**
   * **Workload:** the worker's hours, as a share of their available hours, are a bigger share than at least one
     other worker's, and greater than or equal to most others'.
   * **Rest,** per hour of the shift before it ([ADR 0054](0054-rest-against-the-typical-rest.md)): at least one
     other worker gets more rest, and most of the rests listed in the schedule are as long or longer.
   * **People they like:** a shift shared with others, none of whom is on their list of people they like, when that
     list isn't empty. Each such shift is a complaint of its own.
   * **People they dislike:** someone on their list of people they don't like is on the shift, even if someone they
     like is there too. Someone who isn't on the list of people they like isn't someone they dislike.
3. **What isn't a reason to complain** is stated with them, from the input's own rules:
   * the shifts themselves: their times, lengths and slots (a shift's length still matters for the rest after it);
   * the time of day, since every hour counts the same;
   * having less work than others;
   * other people's schedules;
   * working with the same people or at the same post again and again;
   * which post or role the worker is given.
4. **Every complaint that fits is raised, however small,** each on its own, even if the worker thinks it couldn't
   have been avoided. The answer format is unchanged.
5. **The text itself is in `tools/worker_panel.py`.**
   * Rewording within these principles is an ordinary change to the code, such as a clearer phrasing or a sentence
     that heads off a misreading.
   * A new kind of complaint, dropping a condition or changing what a condition compares needs a new ADR.

### 2. What a worker sees: three additions, still facts only

The input stays as in ADR 0052 (section 2) and [ADR 0055](0055-rests-that-could-have-been-longer.md) (rests), with
three additions:
1. **Each worker's list of shifts says who each is with:** "#4 (2 h, with Drew)", or "alone". The grid already shows
   it; this saves reading it off the grid.
2. **Each rest line names the length of the shift before it:** "rest between #11 and #18: 10 h, after a 4 h shift".
3. **The worker's own shifts and rests are repeated in their profile,** under their name.

These do lookups for the model but compute no verdict: no rest per hour, no median, no share compared. They're still
cues, so the input without them can be written too, for comparison.

### 3. How it runs: Haiku

1. **Haiku at medium effort,** and at high effort when the schedule is longer than 48 hours.
   * **The schedule's length includes its history.** The history is part of what the panel and the audit judge,
     since fairness carries over from it ([ADR 0031](0031-history-as-the-filled-part-of-one-schedule.md)). The input
     shows all of it, and the input's length is what made medium effort slip.
   * **The tests bound the switch, without fixing it.** Medium effort did as well as Sonnet on schedules of 32 to 40
     hours, history included, and slipped on one of 96. 48 hours is a judgement within that gap, and one value to
     change if later runs show otherwise.
2. **A reply that's an empty list with no thinking at all is asked again,** once.
3. **Sonnet at low effort stays the occasional quality reference.**

Everything else in ADR 0052 (section 4) stands: headless Claude Code, the shared part cached in the system prompt,
4 workers per schedule for a routine check.

**Not taken:**
* **Keeping the minimal instructions:** 21 against 36 legitimate complaints on the same 15 workers.
* **Sonnet as the default:** the same score as Haiku at medium effort (36 against 35.5). It uses fewer tokens, but
  weighs about 15 to 17 times as much against the plan's usage limits, at API prices.
* **Haiku at low effort:** the empty replies.
* **Haiku at high effort everywhere:** not tried on the shorter schedules, where medium effort already scores within
  half a complaint of Sonnet. On the 48-hour schedule it weighed about a fifth more against the limits.
* **Asking each complaint about a person to name the list they're on:** tried against one local model's habit of
  wording a missing like as a dislike. It didn't stop it.
* **Local models in the committed tool:** they stay in the lab. Adding them would be a decision of its own.

## Consequences

* **The panel checks against stated rules.** It now asks whether each worker's schedule meets conditions the author
  has set, more than what a worker would make of it alone.
  * It no longer raises kinds of complaint outside its list. Findings like the first run's short shifts or long desk
    shifts worked alone won't come up.
  * A closing invitation to raise anything else, kept apart as an "other" kind, is an idea not yet tried.
* **Results** (per hour of the shift before for rests; mean of 2 draws):

  | set | Sonnet low | Haiku medium | Haiku high | local model (qwen3.8) |
  |---|---|---|---|---|
  | 15 workers, current instructions (one draw) | 21 of 36 | – | – | – |
  | 15 workers, this ADR | 36 of 36 | 35.5 | – | 35.5 |
  | 28 workers (13 with nothing to raise) | – | 66 of 67 | – | 66.5 |
  | 48-hour schedule, 12 workers | – | 53, 43 of 57 | 55, 55 | 57, 57 |

  * **False complaints:** none for Sonnet. About one every two draws for Haiku at medium effort.
  * **The 13 workers with nothing to raise** raised nothing extra.
  * **Haiku at medium effort still gives an empty reply now and then,** 1 in 30 on the 15 workers.
* **Every schedule tested had at most one previous period.** A longer history makes the input longer, and is
  counted in the schedule's length for the effort.
* **Answers from before this ADR aren't comparable** with those after.
* **Wording work goes on in the lab,** starting from the committed text.
* **The tests are kept in the lab folder** (`tools/benchmarks/results/2026-11-22-local-panel/`): every answer, the
  labelled pool and the scoring scripts.
