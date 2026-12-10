"""Tests for workers who must never share a shift (ADR 0061): the input, the search, the check before it, the schedule
checker and the audit."""
import dataclasses
import datetime as dt
import itertools
import math
import pathlib
import random
import sys
from itertools import product

import pytest

from audit import AuditContext, nearby_schedules
from schedule_checker import hard_constraint_violations
from test_audit_fixes import expected_fixes, fixes_for, make_context, one_shift_post, trade_context
from test_cli import write
from test_search import BRUTE_FORCE_LIMIT, BRUTE_FORCE_MINIMUM, constants_of, random_small_input
from tinyscheg.cli import EXIT_NO_SCHEDULE, default_output_path, main
from tinyscheg.csp import next_period
from tinyscheg.csp.next_period import NextPeriodCheck, check_next_period
from tinyscheg.csp.parallel import find_best_schedule_in_parallel
from tinyscheg.csp.problem import build_problem, kept_apart, shifts_only_a_kept_apart_pair_can_fill
from tinyscheg.csp.search import find_best_schedule, find_first_schedule
from tinyscheg.csp.state import SearchState
from tinyscheg.model.post import Post, ShiftRules
from tinyscheg.model.schedule_input import PreviousSchedule, ScheduleInput, Settings
from tinyscheg.model.worker import Worker
from tinyscheg.parsing.input_reader import parse_input
from tinyscheg.parsing.validation import find_problems
from tinyscheg.scoring.penalty import score
from tinyscheg.timing.datetime_range import DateTimeRange

KEPT_APART_INPUTS = 25   # how many random small inputs with a kept-apart pair are compared with brute force
PROCESSES = 3

START = dt.datetime(2025, 1, 1)
forked = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the parallel test relies on forking")


def at(hour: int) -> dt.datetime:
    """A moment, in hours from the start of 2025."""
    return START + dt.timedelta(hours=hour)


def gate_input(workers: list[Worker], hours: int = 4, crew: int = 2, min_rest: int = 0,
               history: tuple[PreviousSchedule, ...] = (), start: int = 0) -> ScheduleInput:
    """An input with one gate of 2-hour shifts, each needing `crew` workers, over the hours given."""
    settings = Settings(DateTimeRange(at(start), at(start + hours)), dt.timedelta(hours=min_rest))
    gate = Post("gate", ShiftRules(dt.timedelta(hours=2), (("any", crew),)))
    return ScheduleInput(settings, tuple(workers), (gate,), history)


JILL_AND_JEFF = [Worker("Jill", never_with=frozenset({"Jeff"})), Worker("Jeff"), Worker("Jack")]
JILL, JEFF, JACK = range(3)


# --- the input ---

def test_never_with_is_read_from_the_input() -> None:
    schedule_input = parse_input({"settings": {"time": ["2025-01-01", "2025-01-02"]},
                                  "workers": [{"name": "Jill", "never_with": ["Jeff"]}, {"name": "Jeff"}],
                                  "posts": [{"name": "gate", "roles": {"any": 1}, "length": 4}]})
    jill, jeff = schedule_input.workers
    assert jill.never_with == frozenset({"Jeff"}) and jeff.never_with == frozenset()
    assert jill.kept_apart_from(jeff) and jeff.kept_apart_from(jill)  # mutual, whichever names it


def test_never_with_must_name_other_existing_workers() -> None:
    problems = find_problems(gate_input([Worker("Jill", never_with=frozenset({"Jill", "Nobody"})), Worker("Jeff")]))
    assert problems == ['worker #1 ("Jill"), never_with: a worker can\'t list themselves',
                        'worker #1 ("Jill"), never_with: unknown worker "Nobody"']


def test_never_with_overrides_likes_and_dislikes_and_is_no_error() -> None:
    workers = [Worker("Jill", likes=frozenset({"Jeff"}), never_with=frozenset({"Jeff"})),
               Worker("Jeff", dislikes=frozenset({"Jill"}))]
    assert find_problems(gate_input(workers)) == []


def test_kept_apart_pairs_are_mutual_and_empty_when_none_is_named() -> None:
    assert kept_apart(JILL_AND_JEFF) == ((JEFF,), (JILL,), ())
    assert kept_apart([Worker("Jill"), Worker("Jeff")]) == ()


# --- the search ---

def test_assigning_a_worker_removes_those_kept_apart_from_their_shift_only() -> None:
    problem = build_problem(gate_input(JILL_AND_JEFF))  # two shifts of two slots: 0 and 1, then 2 and 3
    state = SearchState(problem)
    before = list(state.domains)
    changes = state.assign(0, JILL)
    assert state.domains[1] == (JACK,)                          # Jill's own slot neighbour loses Jill and Jeff
    assert state.domains[2] == state.domains[3] == (JEFF, JACK)  # the next shift loses only Jill (back to back)
    assert changes.emptied is None
    state.undo(changes)
    assert state.domains == before


def test_a_domain_emptied_by_keeping_apart_is_reported() -> None:
    problem = build_problem(gate_input(JILL_AND_JEFF[:2], hours=2))  # one shift of two: only Jill and Jeff
    changes = SearchState(problem).assign(0, JILL)
    assert changes.emptied == 1


def kept_apart_small_inputs() -> list[ScheduleInput]:
    """Random small inputs (as test_search's) with one random pair of workers kept apart, small enough to try every
    schedule."""
    inputs = []
    seed = 0
    while len(inputs) < KEPT_APART_INPUTS:
        schedule_input = random_small_input(seed)
        rng = random.Random(seed)
        first, second = rng.sample(range(len(schedule_input.workers)), 2)
        workers = list(schedule_input.workers)
        workers[first] = dataclasses.replace(workers[first], never_with=frozenset({workers[second].name}))
        schedule_input = dataclasses.replace(schedule_input, workers=tuple(workers))
        schedules = math.prod(len(domain) for domain in build_problem(schedule_input).domains)
        if BRUTE_FORCE_MINIMUM <= schedules <= BRUTE_FORCE_LIMIT:
            inputs.append(schedule_input)
        seed += 1
    return inputs


def without_kept_apart(schedule_input: ScheduleInput) -> ScheduleInput:
    """The same input with no pair kept apart."""
    return dataclasses.replace(schedule_input, workers=tuple(dataclasses.replace(worker, never_with=frozenset())
                                                             for worker in schedule_input.workers))


@pytest.mark.parametrize("schedule_input", kept_apart_small_inputs())
def test_branch_and_bound_finds_the_best_schedule_that_keeps_the_pair_apart(schedule_input: ScheduleInput) -> None:
    problem = build_problem(schedule_input)
    constants = constants_of(schedule_input)
    legal = [assignment for assignment in product(*problem.domains)
             if not hard_constraint_violations(schedule_input, problem.slots, assignment)]
    result = find_best_schedule(problem, constants)
    if not legal:
        assert result.assignment is None
        return
    assert result.assignment is not None and result.penalty is not None
    assert hard_constraint_violations(schedule_input, problem.slots, result.assignment) == []
    assert result.penalty.total == min(score(constants, assignment).total for assignment in legal)
    from_scratch = find_best_schedule(problem, constants, incremental=False)
    assert (from_scratch.assignment, from_scratch.penalty) == (result.assignment, result.penalty)


def test_keeping_the_pair_apart_changes_some_best_schedules() -> None:
    changed = 0
    for schedule_input in kept_apart_small_inputs():
        kept = find_best_schedule(build_problem(schedule_input), constants_of(schedule_input))
        free = without_kept_apart(schedule_input)
        best_free = find_best_schedule(build_problem(free), constants_of(free))
        changed += kept.assignment != best_free.assignment
    assert changed > 0


@forked
def test_the_parallel_search_keeps_the_pair_apart_with_the_sequential_result() -> None:
    for schedule_input in kept_apart_small_inputs()[:5]:
        problem, constants = build_problem(schedule_input), constants_of(schedule_input)
        sequential = find_best_schedule(problem, constants)
        in_parallel = find_best_schedule_in_parallel(problem, constants, PROCESSES)
        assert (in_parallel.assignment, in_parallel.penalty) == (sequential.assignment, sequential.penalty)


# --- the check before the search ---

def test_a_shift_only_the_pair_can_fill_together_is_found_before_the_search() -> None:
    problem = build_problem(gate_input(JILL_AND_JEFF[:2], hours=2))
    found = shifts_only_a_kept_apart_pair_can_fill(problem)
    assert [(shift.index, pairs) for shift, pairs in found] == [(0, ((JILL, JEFF),))]
    assert find_first_schedule(problem).assignment is None  # the search agrees


def test_a_shift_others_can_fill_isnt_reported() -> None:
    assert shifts_only_a_kept_apart_pair_can_fill(build_problem(gate_input(JILL_AND_JEFF, hours=2))) == ()


def test_a_shift_different_workers_cant_fill_at_all_is_left_to_the_search() -> None:
    # three slots, and only Jill and Jeff to fill them, kept apart or not
    problem = build_problem(gate_input(JILL_AND_JEFF[:2], hours=2, crew=3))
    assert shifts_only_a_kept_apart_pair_can_fill(problem) == ()


def test_the_command_line_names_the_shift_and_the_pair(tmp_path: pathlib.Path,
                                                       capsys: pytest.CaptureFixture[str]) -> None:
    input_path = write(tmp_path, """
    settings:
      time: ["2025-01-01T02:00", "2025-01-01T05:00"]
    workers:
      - name: "Jill"
        never_with: ["Jeff"]
      - name: "Jeff"
    posts:
      - name: "front gate"
        roles: {any: 2}
        length: 3
    """)
    assert main([str(input_path)]) == EXIT_NO_SCHEDULE
    assert capsys.readouterr().err == ("tinyscheg: no legal schedule exists:\n"
                                       "  - front gate, 2025-01-01 02:00–05:00 can only be filled by putting together "
                                       "workers who must never share a shift (Jill and Jeff)\n")
    assert not default_output_path(input_path).exists()


def test_the_next_period_check_finds_a_shift_only_the_pair_can_fill(monkeypatch: pytest.MonkeyPatch) -> None:
    # Jill and Jeff are away for this period's one shift, so Jack and Kim take it; with a minimum rest of 23 hours,
    # they can't take the next day's, which leaves it to Jill and Jeff together
    away = (DateTimeRange(at(0), at(2)),)
    workers = [Worker("Jill", unavailable=away, never_with=frozenset({"Jeff"})), Worker("Jeff", unavailable=away),
               Worker("Jack"), Worker("Kim")]
    schedule_input = gate_input(workers, hours=2, min_rest=23)
    problem = build_problem(schedule_input)
    result = find_first_schedule(problem)
    assert result.assignment is not None
    monkeypatch.setattr(next_period, "find_first_schedule", lambda *_: pytest.fail("found before any search"))
    assert check_next_period(schedule_input, problem, result.assignment) is NextPeriodCheck.NOT_FILLABLE


# --- the history ---

def test_a_pair_who_shared_a_history_shift_is_no_violation() -> None:
    workers = JILL_AND_JEFF + [Worker("Kim")]
    history = (PreviousSchedule("before", gate_input(workers, hours=2), (JILL, JEFF)),)  # together, before the rule
    now = gate_input(workers, start=4, history=history)
    problem = build_problem(now)
    result = find_best_schedule(problem, constants_of(now))
    assert result.assignment is not None
    new = [result.assignment[slot.index] for slot in problem.new_slots]
    assert hard_constraint_violations(now, problem.new_slots, new) == []
    for shift in problem.new_shifts:
        assert {JILL, JEFF} - {result.assignment[slot.index] for slot in shift.slots}


# --- the schedule checker ---

def test_the_checker_reports_a_pair_sharing_a_shift() -> None:
    schedule_input = gate_input(JILL_AND_JEFF + [Worker("Kim")])  # shifts 0-2 (slots 0 and 1) and 2-4 (2 and 3)
    slots = build_problem(schedule_input).slots
    assert hard_constraint_violations(schedule_input, slots, (JEFF, JILL, JACK, 3)) == [
        "slots 0 and 1: Jeff and Jill share a shift, but must never share one"]
    assert hard_constraint_violations(schedule_input, slots, (JILL, JACK, JEFF, 3)) == []  # in different shifts


# --- the audit ---

def test_the_audit_doesnt_count_a_like_between_workers_kept_apart() -> None:
    workers = [Worker("Jill", never_with=frozenset({"Jeff"})), Worker("Jeff", likes=frozenset({"Jill", "Jack"})),
               Worker("Jack")]
    context = make_context(workers, (one_shift_post("a", 0, 2),), 2)
    assert context.likes == (frozenset(), frozenset({JACK}), frozenset())


def kept_apart_trade_context() -> AuditContext:
    """The audit tests' trade input, with Anne and Bob kept apart and Bob liking Anne."""
    return trade_context([Worker("Anne", never_with=frozenset({"Bob"})), Worker("Bob", likes=frozenset({"Anne"})),
                          Worker("Cy")])


def test_no_nearby_schedule_puts_the_pair_together() -> None:
    context = kept_apart_trade_context()
    workers = len(context.schedule_input.workers)
    legal = [assignment for assignment in itertools.product(range(workers), repeat=len(context.slots))
             if not hard_constraint_violations(context.schedule_input, context.slots, assignment)]
    assert legal
    reached = 0
    for assignment in legal:
        for _, nearby in nearby_schedules(context, assignment, 3):
            assert hard_constraint_violations(context.schedule_input, context.slots, nearby) == []
            reached += 1
    assert reached > 0


def test_the_fix_search_with_a_pair_kept_apart_finds_what_brute_force_finds() -> None:
    context = kept_apart_trade_context()
    workers = len(context.schedule_input.workers)
    legal = [assignment for assignment in itertools.product(range(workers), repeat=len(context.slots))
             if not hard_constraint_violations(context.schedule_input, context.slots, assignment)]
    for assignment in legal:
        found = fixes_for(context, assignment)
        expected = expected_fixes(context, assignment, 3)
        assert set(found) == set(expected)
        for key, (harmless, transfers) in expected.items():
            fixes = found[key]
            assert (len(fixes.harmless.steps) if fixes.harmless else None) == harmless, (assignment, key)
            assert {(fix.creates, len(fix.steps)) for fix in fixes.transfers} == transfers, (assignment, key)
