"""
The worker panel (ADR 0052, ADR 0056): a language model plays each worker of a schedule, reading it as published and
listing their complaints, as a check on the schedule audit. The instructions state, for each kind of complaint, when
it's worth raising, by comparison with the others. Development only: it runs headless Claude Code (`claude -p`) on the
account in use, with no API key and nothing installed.

Each worker sees facts, with no thresholds or targets: how the workplace works, the schedule as a grid of numbered
shifts, who is away when, roles, every worker's hours, shifts (each with who it's with) and rests (each with the shift
before it), and their own profile (their own shifts and rests again, and only their own likes and dislikes). The part
every worker of a schedule shares goes in the system prompt, so that each worker after the first reads it from the
cache; the worker's own profile is the message. `write --no-cues` writes the input without the three lookups ADR 0056
added (partners, the shift before a rest, the worker's own shifts in their profile), for comparison.

Workers run on Haiku at medium effort, at high effort for a schedule longer than LONG_SCHEDULE_HOURS, its history
included; an empty reply with no thinking is asked again (ADR 0056), one effort level up.

Schedules come from a tuning stage's results (tools/tune.py), named <input>-first (the first period) or <input>-both
(the second period, with the first as its history).
Usage (from the repository root):
  PYTHONPATH=src python tools/worker_panel.py write OUT SCHEDULE [SCHEDULE ...] [--stage STAGE] [--no-cues]
      write each schedule's input files to OUT/inputs/
  PYTHONPATH=src python tools/worker_panel.py run OUT RUN SCHEDULE [SCHEDULE ...] [--model MODEL] [--effort LEVEL]
                                                  [--sample N] [--seed SEED] [--dry-run]
      run the workers (every one, or N drawn at random per schedule) and write their answers and each one's tokens
      and cost to OUT/answers/RUN/; --effort overrides the effort chosen by the schedule's length
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import pathlib
import random
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence

import audit
import tune
from tinyscheg.csp.problem import build_problem
from tinyscheg.model.shift import Shift
from tinyscheg.model.schedule_input import ScheduleInput
from tinyscheg.model.worker import ANY_ROLE
from tinyscheg.parsing.input_reader import read_input

DEFAULT_STAGE = "next-period"
DEFAULT_MODEL = "haiku"  # ADR 0056 (Sonnet at low effort stays the occasional quality reference)
EFFORT = "medium"
LONG_SCHEDULE_EFFORT = "high"
LONG_SCHEDULE_HOURS = 48  # a schedule longer than this, its history included, runs at LONG_SCHEDULE_EFFORT (ADR 0056)
EMPTY_RETRIES = 1  # how many times an empty reply with no thinking at all (a non-answer) is asked again (ADR 0056)
EFFORT_LEVELS = ("low", "medium", "high")  # in rising order: a re-ask goes one level up (the top one stays the same)
SAMPLE_PER_SCHEDULE = 4  # a routine check (ADR 0052): enough to catch every finding seen 7 times or more in 174 workers
TIMEOUT_SECONDS = 600
FIXED_EMPTY_FOLDER = pathlib.Path(tempfile.gettempdir()) / "tinyscheg-worker-panel"
FIRST, BOTH = "first", "both"
FACTS_SUFFIX = ".json"  # beside a schedule's input files: what `run` needs to know about it (its length in hours)
USAGE_FIELDS = ("schedule", "worker", "model", "effort", "input", "cache_write", "cache_read", "output", "thinking",
                "cost_usd", "seconds", "complaints", "retries", "retry_output", "retry_cost_usd", "retry_effort")
# The instructions (ADR 0056): for each kind of complaint, the conditions under which it's worth raising, stated as
# comparisons with the others; rewording within ADR 0056's principles is an ordinary change
SYSTEM_PROMPT = """\
You are one of the workers on a shift schedule that has just been published. The workplace and the schedule are \
described below; the message names you.

Whoever made the schedule asks every worker for **every complaint that fits the kinds below, however small**. They \
compare the lists across workers, to check the schedule was made fairly and to share out what can't be avoided as \
evenly as possible. So don't leave a complaint out because it's small, or because you think others have it worse.

Read the schedule as this worker would, and list each complaint about your own schedule.

What to raise:
- Workload: your workload is worth complaining about only if all of these hold:
  - Your hours, as a share of your available hours, are a bigger share than at least one other worker's.
  - Your share is greater than or equal to that of most others.
  Work is meant to be shared in proportion to availability, so compare your hours and availability with the others' in \
the hours table.
- Rest: a rest between two of your shifts is worth complaining about only if all of these hold:
  - At least one other worker gets more rest than you, per hour of the shift before it.
  - Most of the rests listed in the schedule (everyone's, yours included) are as long as yours or longer, per hour of \
the shift before them. For example, if 20 of the 30 rests listed are as long as yours or longer, per hour, yours \
qualifies; if only 5 are, it doesn't.
  Rests compare per hour of the shift before them: a 6 h rest after a 2 h shift is as good as a 12 h rest after a 4 h \
shift, and better than an 8 h rest after a 4 h shift. No rest is too short on its own: what matters is how it compares \
with others'. Compare with everyone's rests listed in the schedule.
- People you like: a shift is worth complaining about only if all of these hold:
  - You share it with others (not one you're alone on).
  - None of them is on your list of people you like working with.
  - Your list of people you like isn't empty.
  Each such shift is a complaint of its own.
- People you dislike: a shift is worth complaining about only if all of these hold:
  - Someone on your list of people you don't like working with is on it. Someone who isn't on your list of people you \
like isn't someone you dislike.
  - Your list of people you don't like isn't empty.
  This holds even if someone you like is on the shift too.
You don't have to be the worst off: being worse off than some others is enough.

What isn't a reason to complain:
- The shifts themselves: their times, lengths and how many slots they have were set before the schedule was made and \
can't change (though a shift's length does matter for the rest after it, see Rest). Every hour counts the same, so the \
time of day a shift falls at doesn't matter, and neither does being alone at a one-slot post or working a short shift.
- Having less work than others: shifts are a duty, and everyone would rather work less.
- Other people's schedules: complain about how your own schedule compares, not that someone else's is better or worse.
- Variety: working with the same people, or at the same post, again and again.
- Which post or role you're given. Their names are only labels: they say nothing about how hard, tiring or important \
the work is.

How to write them:
- Raise each complaint on its own, even if your schedule is good overall or something else makes up for it.
- Raise it even if you think it couldn't have been avoided, and say so in "avoidable".
- Take the numbers from the schedule; don't guess or round them.
- If nothing applies, answer with an empty list.

Answer with only a JSON list, one entry per complaint:
- "complaint": the complaint, in your own words
- "shifts": the shifts it's about, by their numbers in the schedule
- "people": the coworkers it involves, if any
- "avoidable": whether you think it could have been avoided: "yes", "no" or "not sure"
"""


# --- the input: what a worker sees ---

def short_time(moment: dt.datetime) -> str:
    """A moment as shown to the workers, e.g. 'Jan 1 16:00'."""
    return f"{moment:%b} {moment.day} {moment:%H:%M}"


def hours_text(value: float) -> str:
    """Hours as shown to the workers, e.g. '6 h' or '2.5 h'."""
    return f"{round(value, 2):g} h"


def numbering(context: audit.AuditContext) -> dict[int, int]:
    """Each shift's number as shown (1, 2, ...), in time order, then post order."""
    posts = [post.name for post in context.schedule_input.posts]
    ordered = sorted(range(len(context.shifts)),
                     key=lambda s: (context.shifts[s].time.start, posts.index(context.shifts[s].post.name)))
    return {shift: position + 1 for position, shift in enumerate(ordered)}


def workplace(schedule_input: ScheduleInput) -> list[str]:
    """How the workplace works: what every worker knows. No minimum rest and no even share (ADR 0052)."""
    lines = ["## How this workplace works", "",
             "- Every slot of every shift below must be filled.",
             "- Shifts are a duty: everyone would rather work less, not more.",
             "- Work is shared in proportion to availability: someone available half as long is expected to work half "
             "as many hours. Availability counts only the hours when at least one post is staffed.",
             "- Some slots need a role; only workers with that role can take them.",
             "- People work together only with the others on the same shift, not with those at other posts.",
             "- Every hour counts the same, whatever the time of day."]
    if schedule_input.history:
        start = short_time(schedule_input.settings.period.start)
        lines.append(f"- This schedule continues a previous one. Shifts before {start} were already worked and can't "
                     f"change; the new schedule starts at {start}. Time between the two schedules isn't rest or work "
                     f"for anyone.")
    return lines + [""]


def role_of_slots(shift: Shift) -> str:
    """The roles a shift's slots need, e.g. '2 slots: 1 driver, 1 any role'."""
    roles = [slot.role for slot in shift.slots]
    parts = [f"{roles.count(role)} {'any role' if role == ANY_ROLE else role}" for role in dict.fromkeys(roles)]
    return f"{len(roles)} slot{'s' if len(roles) > 1 else ''}: {', '.join(parts)}"


def post_header(context: audit.AuditContext, post: str) -> str:
    """A post's column header: its name, and its slots if every shift of the post has the same."""
    kinds = {role_of_slots(shift) for shift in context.shifts if shift.post.name == post}
    return f"{post} ({kinds.pop()})" if len(kinds) == 1 else post


def schedule_grid(context: audit.AuditContext, crews: Sequence[Sequence[int]], names: Sequence[str],
                  number: dict[int, int]) -> list[str]:
    """
    The schedule as a grid: a row per interval between shift boundaries (intervals with no shift left out), a column
    per post, each shift shown where it starts, with its number and crew (and its slots, where a post's shifts differ)
    :param context: AuditContext
    :param crews: the workers of each shift
    :param names: the workers' names
    :param number: each shift's number as shown
    :return: the section's lines
    """
    posts = [post.name for post in context.schedule_input.posts]
    headers = [post_header(context, post) for post in posts]
    bounds = sorted({moment for shift in context.shifts for moment in (shift.time.start, shift.time.end)})
    lines = ["## The schedule", "",
             "Each cell shows the shift number and who works it; \"(cont.)\" means the shift above goes on.", "",
             "| time | " + " | ".join(headers) + " |", "|---|" + "---|" * len(posts)]
    for start, end in zip(bounds, bounds[1:]):
        cells, active = [], False
        for post, header in zip(posts, headers):
            shift = next((s for s in range(len(context.shifts)) if context.shifts[s].post.name == post
                          and context.shifts[s].time.start <= start and context.shifts[s].time.end >= end), None)
            if shift is None:
                cells.append("")
            elif context.shifts[shift].time.start == start:
                active = True
                slots = "" if header != post else f" ({role_of_slots(context.shifts[shift])})"
                cells.append(f"#{number[shift]} " + " & ".join(names[w] for w in crews[shift]) + slots)
            else:
                active = True
                cells.append(f"(cont. #{number[shift]})")
        if active:
            lines.append(f"| {short_time(start)}-{end:%H:%M} | " + " | ".join(cells) + " |")
    return lines + [""]


def away_and_roles(context: audit.AuditContext, schedule_input: ScheduleInput, names: Sequence[str]) -> list[str]:
    """
    Who is away when (the time between schedules left out: the rules say it once), which roles each worker has, and
    per role the slots needing it and who has it
    :param context: AuditContext
    :param schedule_input: ScheduleInput (with its history, if any)
    :param names: the workers' names
    :return: the sections' lines
    """
    start = min(shift.time.start for shift in context.shifts)
    end = max(shift.time.end for shift in context.shifts)
    periods = sorted([p.schedule_input.settings.period for p in schedule_input.history]
                     + [schedule_input.settings.period], key=lambda period: period.start)
    gaps = [(earlier.end, later.start) for earlier, later in zip(periods, periods[1:]) if later.start > earlier.end]
    lines = ["## Who is away when", ""]
    for index, name in enumerate(names):
        pieces = [(max(a.start, start), min(a.end, end))
                  for a in context.away[index] if a.end > start and a.start < end]
        for gap_start, gap_end in gaps:
            pieces = [part for a, b in pieces
                      for part in ((a, min(b, gap_start)), (max(a, gap_end), b)) if part[1] > part[0]]
        if pieces:
            lines.append(f"- {name}: " + "; ".join(f"{short_time(a)} to {short_time(b)}" for a, b in pieces))
    if len(lines) == 2:
        lines.append("Nobody is away during the schedule.")
    lines += ["", "## Roles", ""]
    for worker in schedule_input.workers:
        lines.append(f"- {worker.name}: " + (", ".join(sorted(worker.roles)) or "no role"))
    for role in sorted({slot.role for slot in context.slots} - {ANY_ROLE}):
        slots = [slot for slot in context.slots if slot.role == role]
        holders = [w.name for w in schedule_input.workers if w.has_role(role)]
        hours = math.fsum(slot.time.duration / dt.timedelta(hours=1) for slot in slots)
        lines.append(f"- Slots needing {role}: {len(slots)} ({hours_text(hours)}); workers with {role}: "
                     + ", ".join(holders))
    return lines + [""]


def partners_text(worker: int, crew: Sequence[int], names: Sequence[str]) -> str:
    """Who else works a shift, as a worker's shifts list it: 'with Drew', 'with Drew and Harper', or 'alone'."""
    others = [names[w] for w in crew if w != worker]
    if not others:
        return "alone"
    return "with " + (others[0] if len(others) == 1 else ", ".join(others[:-1]) + " and " + others[-1])


def shifts_and_rests(context: audit.AuditContext, crews: Sequence[Sequence[int]], names: Sequence[str],
                     number: dict[int, int], cues: bool) -> list[tuple[str, list[str]]]:
    """
    Each worker's shifts (each with its length and, with the cues, who it's with; ADR 0056) and rests: the time they
    were available (with the cues, then the length of the shift before it; ADR 0056), then, where it differs, the whole
    gap (ADR 0055: workers compared whole gaps, time between schedules included)
    :param context: AuditContext
    :param crews: the workers of each shift
    :param names: the workers' names
    :param number: each shift's number as shown
    :param cues: whether to add ADR 0056's lookups (partners, the shift before a rest)
    :return: per worker, in order: their shifts as listed (e.g. '#4 (2 h, with Drew), #9 (4 h, alone)', '' for none),
             and their rest lines
    """
    found = []
    for worker in range(len(names)):
        facts = audit.worker_facts(context, crews, worker)
        shifts = ", ".join(f"#{number[s]} ({hours_text(audit.shift_hours(context, s))}"
                           + (f", {partners_text(worker, crews[s], names)})" if cues else ")") for s in facts.shifts)
        rests = []
        for rest in facts.rests:
            gap = (context.shifts[rest.after].time.start - context.shifts[rest.before].time.end) / dt.timedelta(hours=1)
            away = gap - rest.hours
            rests.append(f"  - rest between #{number[rest.before]} and #{number[rest.after]}: {hours_text(rest.hours)}"
                         + (f", after a {hours_text(audit.shift_hours(context, rest.before))} shift" if cues else "")
                         + (f" (a {hours_text(gap)} gap, {hours_text(away)} of it away or between schedules)"
                            if away > audit.EPSILON else ""))
        found.append((shifts, rests))
    return found


def everyone(context: audit.AuditContext, crews: Sequence[Sequence[int]], names: Sequence[str],
             own: Sequence[tuple[str, list[str]]]) -> list[str]:
    """
    Every worker's facts: hours available and worked, the share of their available time worked, and their shifts and
    rests (from shifts_and_rests)
    :param context: AuditContext
    :param crews: the workers of each shift
    :param names: the workers' names
    :param own: each worker's shifts and rest lines, from shifts_and_rests
    :return: the sections' lines
    """
    facts = [audit.worker_facts(context, crews, w) for w in range(len(names))]
    lines = ["## Every worker's hours", "",
             "| worker | available | worked | share of available time worked | shifts |", "|---|---|---|---|---|"]
    for name, f in zip(names, facts):
        share = f"{f.hours / f.availability:.0%}" if f.availability else "-"
        lines.append(f"| {name} | {hours_text(f.availability)} | {hours_text(f.hours)} | {share} | {len(f.shifts)} |")
    lines += ["", "## Every worker's shifts and rests", ""]
    for name, (shifts, rests) in zip(names, own):
        lines.append(f"- {name}: {shifts or 'no shifts'}")
        lines += rests
    return lines + [""]


def input_texts(context: audit.AuditContext, assignment: tuple[int, ...], schedule_input: ScheduleInput,
                cues: bool = True) -> tuple[str, dict[str, str]]:
    """
    A schedule's input: what every worker sees, and each worker's profile
    :param context: AuditContext of the schedule (with a history, the whole schedule)
    :param assignment: a worker index per slot (of the whole schedule)
    :param schedule_input: ScheduleInput
    :param cues: whether to add ADR 0056's lookups (partners, the shift before a rest, the worker's own shifts and
                 rests in their profile); without them, the input of ADR 0052 and ADR 0055
    :return: (the shared text, each worker's profile by name), in Markdown
    """
    crews = audit.workers_by_shift(context, assignment)
    names = [w.name for w in schedule_input.workers]
    number = numbering(context)
    own = shifts_and_rests(context, crews, names, number, cues)
    shared = "\n".join(["# A published shift schedule", ""] + workplace(schedule_input)
                       + schedule_grid(context, crews, names, number) + away_and_roles(context, schedule_input, names)
                       + everyone(context, crews, names, own))
    profiles = {name: profile_text(schedule_input, name, own_shifts if cues else ("", []))
                for name, own_shifts in zip(names, own)}
    return shared, profiles


def shared_text(context: audit.AuditContext, assignment: tuple[int, ...], schedule_input: ScheduleInput,
                cues: bool = True) -> str:
    """
    What every worker of a schedule sees: the workplace, the grid, absences, roles, and everyone's hours and rests
    :param context: AuditContext of the schedule (with a history, the whole schedule)
    :param assignment: a worker index per slot (of the whole schedule)
    :param schedule_input: ScheduleInput
    :param cues: whether to add ADR 0056's lookups
    :return: the text, in Markdown
    """
    return input_texts(context, assignment, schedule_input, cues)[0]


def profile_text(schedule_input: ScheduleInput, worker_name: str, own: tuple[str, list[str]] = ("", [])) -> str:
    """
    The worker's own profile, the message: their own shifts and rests (ADR 0056), roles, likes and dislikes (nobody
    else's preferences)
    :param schedule_input: ScheduleInput
    :param worker_name: the worker
    :param own: their shifts as listed and their rest lines, from shifts_and_rests; no shifts ('') adds no line
    :return: the text, in Markdown
    """
    worker = next(w for w in schedule_input.workers if w.name == worker_name)
    shifts, rests = own
    return "\n".join(["## You", "",
                      f"You are {worker.name}."]
                     + ([f"- Your shifts: {shifts}"] + rests if shifts else [])
                     + [f"- Your roles: {', '.join(sorted(worker.roles)) or 'none'}",
                        f"- People you like working with: {', '.join(sorted(worker.likes)) or 'nobody in particular'}",
                        "- People you'd rather not work with: "
                        + (", ".join(sorted(worker.dislikes)) or "nobody in particular"), ""])


def schedule_hours(schedule_input: ScheduleInput) -> float:
    """A schedule's length in hours, its history included: from the start of its first period to the end of its last."""
    periods = [previous.schedule_input.settings.period for previous in schedule_input.history]
    periods.append(schedule_input.settings.period)
    return (max(p.end for p in periods) - min(p.start for p in periods)) / dt.timedelta(hours=1)


def effort_for(hours: float) -> str:
    """The effort a schedule of this length runs at (ADR 0056): the long schedules' past LONG_SCHEDULE_HOURS."""
    return LONG_SCHEDULE_EFFORT if hours > LONG_SCHEDULE_HOURS else EFFORT


def load_schedule(stage: str, label: str) -> tuple[audit.AuditContext, tuple[int, ...], ScheduleInput]:
    """
    A schedule from a tuning stage's results
    :param stage: the stage, e.g. next-period
    :param label: <input>-first for the first period, <input>-both for the second (with the first as its history)
    :return: (the AuditContext, the assignment it audits, the ScheduleInput)
    """
    name, period = label.rsplit("-", 1)
    if period not in (FIRST, BOTH):
        raise ValueError(f"{label}: a schedule is named <input>-{FIRST} or <input>-{BOTH}")
    with open(tune.results_path(stage), encoding="utf-8") as file:
        row = next((r for r in csv.DictReader(file) if r["input"] == name), None)
    if row is None:
        raise ValueError(f"{name} isn't in the results of stage {stage}")
    schedule_input = read_input(tune.Benchmark(row["input"], row["tier"], row["holdout"] == "True").path)
    assignment = tuple(int(w) for w in row["assignment"].split())
    if period == BOTH:
        schedule_input = tune.next_period(schedule_input, assignment)
        assignment = tuple(int(w) for w in row["day2_assignment"].split())
    context, whole = tune.audit_context(schedule_input, build_problem(schedule_input), assignment)
    return context, whole, schedule_input


def write_inputs(out: pathlib.Path, stage: str, label: str, cues: bool = True) -> list[pathlib.Path]:
    """
    Write a schedule's input files: <label>.md, what everyone sees, <label>-<worker>.md, each worker's own, and
    <label>.json, the schedule's length in hours (for the effort `run` chooses)
    :param out: the panel's folder (the files go in its inputs/)
    :param stage: the tuning stage the schedule comes from
    :param label: the schedule
    :param cues: whether to add ADR 0056's lookups (see input_texts)
    :return: the files written
    """
    context, assignment, schedule_input = load_schedule(stage, label)
    folder = out / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    shared, profiles = input_texts(context, assignment, schedule_input, cues)
    paths = [folder / f"{label}.md"]
    paths[0].write_text(shared, encoding="utf-8")
    for name, profile in profiles.items():
        paths.append(folder / f"{label}-{name}.md")
        paths[-1].write_text(profile, encoding="utf-8")
    paths.append(folder / f"{label}{FACTS_SUFFIX}")
    paths[-1].write_text(json.dumps({"hours": schedule_hours(schedule_input), "cues": cues}), encoding="utf-8")
    return paths


# --- running the workers ---

def claude_command(model: str, system_prompt: str, effort: str | None = None) -> list[str]:
    """
    The headless command: the given system prompt only, with no tools, MCP servers, settings or saved session
    :param model: the model, e.g. haiku
    :param system_prompt: the system prompt
    :param effort: the reasoning effort (None: EFFORT, read when called)
    :return: the command's arguments
    """
    return ["claude", "-p", "--model", model, "--effort", effort or EFFORT, "--system-prompt", system_prompt,
            "--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "",
            "--no-session-persistence", "--output-format", "json"]


def parse_answer(text: str) -> list | None:
    """The worker's JSON list from their reply (code fences allowed), or None if there isn't one."""
    body = text.strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        answer = json.loads(body)
    except json.JSONDecodeError:
        return None
    return answer if isinstance(answer, list) else None


def schedule_workers(out: pathlib.Path, label: str) -> list[str]:
    """The workers of a schedule whose input files were written, by name."""
    shared = out / "inputs" / f"{label}.md"
    if not shared.exists():
        raise FileNotFoundError(f"no input for {label}: run `worker_panel.py write {out} {label}` first")
    return sorted(path.stem[len(label) + 1:] for path in shared.parent.glob(f"{label}-*.md"))


def draw_workers(names: Sequence[str], count: int | None, rng: random.Random) -> list[str]:
    """Every worker if count is None or covers them all, else `count` of them drawn at random, in their order."""
    if count is None or count >= len(names):
        return list(names)
    chosen = set(rng.sample(list(names), count))
    return [name for name in names if name in chosen]


def schedule_effort(out: pathlib.Path, label: str) -> str:
    """The effort a schedule's workers run at, by its length as `write` recorded it (ADR 0056)."""
    facts = out / "inputs" / f"{label}{FACTS_SUFFIX}"
    if not facts.exists():
        raise FileNotFoundError(f"no {facts.name} for {label}: run `worker_panel.py write {out} {label}` again")
    with open(facts, encoding="utf-8") as file:
        return effort_for(json.load(file)["hours"])


def ask(model: str, effort: str, system: str, message: str) -> tuple[dict, list | None]:
    """
    One call of headless Claude Code, from the fixed empty folder
    :param model: the model
    :param effort: the reasoning effort
    :param system: the system prompt
    :param message: the message
    :return: (claude's JSON result, the worker's answer or None if the reply isn't a JSON list)
    """
    finished = subprocess.run(claude_command(model, system, effort), input=message, capture_output=True, text=True,
                              cwd=FIXED_EMPTY_FOLDER, timeout=TIMEOUT_SECONDS, check=True)
    result = json.loads(finished.stdout)
    return result, parse_answer(result.get("result", ""))


def thinking_tokens(result: dict) -> int:
    """How many tokens a call spent thinking."""
    return result["usage"].get("output_tokens_details", {}).get("thinking_tokens", 0)


def next_effort(effort: str) -> str:
    """The effort one level above this one in EFFORT_LEVELS (the top level, or one not listed, stays the same)."""
    if effort not in EFFORT_LEVELS:
        return effort
    return EFFORT_LEVELS[min(EFFORT_LEVELS.index(effort) + 1, len(EFFORT_LEVELS) - 1)]


def run_one(out: pathlib.Path, run: str, model: str, effort: str, label: str, worker: str) -> dict:
    """
    Run one worker, and save their answer (the raw reply as .txt if it isn't a JSON list). An empty list with no
    thinking at all is a non-answer, asked again up to EMPTY_RETRIES times, each time one effort level up (at medium
    effort, Haiku answers some light schedules at once with an empty list, which the same effort repeats and a higher
    one doesn't, 2026-11-30); the last attempt's answer is kept
    :param out: the panel's folder
    :param run: the run's name, its folder under answers/
    :param model: the model, e.g. haiku
    :param effort: the reasoning effort
    :param label: the schedule
    :param worker: the worker's name
    :return: the run's row for usage.csv: the last attempt's numbers, and the re-asks' count, output, cost and
             effort (the last re-ask's)
    """
    system = SYSTEM_PROMPT + "\n" + (out / "inputs" / f"{label}.md").read_text(encoding="utf-8")
    message = (out / "inputs" / f"{label}-{worker}.md").read_text(encoding="utf-8")
    result, answer = ask(model, effort, system, message)
    retries, retry_output, retry_cost, retry_effort = 0, 0, 0.0, ""
    while answer == [] and thinking_tokens(result) == 0 and retries < EMPTY_RETRIES:
        retries += 1
        retry_output += result["usage"]["output_tokens"]
        retry_cost += result.get("total_cost_usd", 0.0)
        retry_effort = next_effort(retry_effort or effort)
        result, answer = ask(model, retry_effort, system, message)
    usage = result["usage"]
    answers = out / "answers" / run
    if answer is None:
        (answers / f"{label}-{worker}.txt").write_text(result.get("result", ""), encoding="utf-8")
    else:
        (answers / f"{label}-{worker}.json").write_text(json.dumps(answer, indent=1), encoding="utf-8")
    return {"schedule": label, "worker": worker, "model": ",".join(result.get("modelUsage", {})) or model,
            "effort": effort, "input": usage["input_tokens"], "cache_write": usage["cache_creation_input_tokens"],
            "cache_read": usage["cache_read_input_tokens"], "output": usage["output_tokens"],
            "thinking": thinking_tokens(result),
            "cost_usd": round(result.get("total_cost_usd", 0.0), 5), "seconds": round(result["duration_ms"] / 1000, 1),
            "complaints": "malformed" if answer is None else len(answer),
            "retries": retries, "retry_output": retry_output, "retry_cost_usd": round(retry_cost, 5),
            "retry_effort": retry_effort}


def run_panel(out: pathlib.Path, run: str, labels: Sequence[str], model: str, sample: int | None, seed: int,
              dry_run: bool, effort: str | None = None) -> None:
    """
    Run the workers of each schedule, one after another (so that each after the first reads the shared part from the
    cache), appending each one's tokens and cost to answers/<run>/usage.csv
    :param out: the panel's folder
    :param run: the run's name
    :param labels: the schedules
    :param model: the model
    :param sample: workers drawn at random per schedule, or None for every worker
    :param seed: the seed of the draw
    :param dry_run: only print who would run, at which effort, and how much text each would send
    :param effort: the reasoning effort for every schedule, or None for each schedule's own (schedule_effort)
    """
    rng = random.Random(seed)
    pairs = [(label, name) for label in labels for name in draw_workers(schedule_workers(out, label), sample, rng)]
    efforts = {label: effort or schedule_effort(out, label) for label in labels}
    if dry_run:
        for label, name in pairs:
            shared = (out / "inputs" / f"{label}.md").read_text(encoding="utf-8")
            message = (out / "inputs" / f"{label}-{name}.md").read_text(encoding="utf-8")
            print(f"{label} {name}: effort {efforts[label]}, system prompt {len(SYSTEM_PROMPT) + 1 + len(shared)} "
                  f"chars, message {len(message)} chars")
        print(f"{len(pairs)} workers")
        return
    FIXED_EMPTY_FOLDER.mkdir(exist_ok=True)
    if any(FIXED_EMPTY_FOLDER.iterdir()):
        sys.exit(f"{FIXED_EMPTY_FOLDER} isn't empty: claude must run from an empty folder")
    answers = out / "answers" / run
    answers.mkdir(parents=True, exist_ok=True)
    usage_path = answers / "usage.csv"
    new_file = not usage_path.exists()
    started = time.time()
    with open(usage_path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=USAGE_FIELDS)
        if new_file:
            writer.writeheader()
        for label, name in pairs:
            row = run_one(out, run, model, efforts[label], label, name)
            writer.writerow(row)
            file.flush()
            print(" ".join(f"{key}={row[key]}" for key in USAGE_FIELDS))
    print(f"{len(pairs)} workers in {time.time() - started:.0f} s")


def main(arguments: Sequence[str] | None = None) -> None:
    """The command line: write inputs, or run the workers."""
    parser = argparse.ArgumentParser(description="The worker panel (ADR 0052, ADR 0056): a check on the schedule "
                                                 "audit.")
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write", help="write each schedule's input files to OUT/inputs/")
    write.add_argument("out", type=pathlib.Path)
    write.add_argument("schedules", nargs="+")
    write.add_argument("--stage", default=DEFAULT_STAGE)
    write.add_argument("--no-cues", action="store_true",
                       help="leave out ADR 0056's lookups (partners, the shift before a rest, the worker's own shifts "
                            "in their profile), for comparison")
    run = commands.add_parser("run", help="run the workers; answers and usage go to OUT/answers/RUN/")
    run.add_argument("out", type=pathlib.Path)
    run.add_argument("run")
    run.add_argument("schedules", nargs="+")
    run.add_argument("--model", default=DEFAULT_MODEL)
    run.add_argument("--effort", default=None,
                     help=f"the reasoning effort for every schedule (default: {EFFORT}, or {LONG_SCHEDULE_EFFORT} "
                          f"for a schedule longer than {LONG_SCHEDULE_HOURS} h with its history)")
    run.add_argument("--sample", type=int, nargs="?", const=SAMPLE_PER_SCHEDULE, default=None,
                     help=f"workers drawn at random per schedule ({SAMPLE_PER_SCHEDULE} if no number is given)")
    run.add_argument("--seed", type=int, default=0)
    run.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(arguments)
    if args.command == "write":
        for label in args.schedules:
            print(*write_inputs(args.out, args.stage, label, cues=not args.no_cues), sep="\n")
    else:
        run_panel(args.out, args.run, args.schedules, args.model, args.sample, args.seed, args.dry_run, args.effort)


if __name__ == "__main__":
    main()
