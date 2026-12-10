"""
An independent check of a schedule's hard constraints, for the tests and the schedule audit.
It works from the input and the slots alone and reuses nothing from tinyscheg.csp, so that a bug there can't hide
the same bug here.
"""
import datetime as dt
import itertools
from collections.abc import Sequence

from tinyscheg.model.schedule_input import ScheduleInput
from tinyscheg.model.shift import Slot
from tinyscheg.model.shift_generation import all_slots, generate_shifts
from tinyscheg.timing.datetime_range import DateTimeRange


def hard_constraint_violations(schedule_input: ScheduleInput, slots: Sequence[Slot],
                               assignment: Sequence[int | None]) -> list[str]:
    """
    Check every hard constraint of a schedule, including the minimum rest after each worker's history shifts, and
    workers who must never share a shift (ADR 0061; in the schedule's own period, not its history)
    :param schedule_input: ScheduleInput the schedule was made for
    :param slots: the schedule's slots (of its own period), in stable order
    :param assignment: a worker index (into schedule_input.workers) per slot
    :return: one message per violation; empty if the schedule is legal
    """
    workers = schedule_input.workers
    min_rest = schedule_input.settings.min_rest
    if len(assignment) != len(slots):
        return [f"{len(assignment)} assignments for {len(slots)} slots"]
    violations = []
    for slot, worker_index in zip(slots, assignment):
        if worker_index is None:
            violations.append(f"slot {slot.index} is unfilled")
            continue
        worker = workers[worker_index]
        if slot.role != "any" and slot.role not in worker.roles:
            violations.append(f"slot {slot.index}: {worker.name} lacks role {slot.role!r}")
        if any(away.start < slot.time.end and slot.time.start < away.end for away in worker.unavailable):
            violations.append(f"slot {slot.index}: {worker.name} is unavailable")
    for first, second in itertools.combinations(range(len(slots)), 2):
        if assignment[first] is None or assignment[first] != assignment[second]:
            continue
        earlier, later = sorted((slots[first].time, slots[second].time))
        if not rest_is_enough(later.start - earlier.end, min_rest):
            violations.append(f"slots {first} and {second}: {workers[assignment[first]].name} rests less than "
                              f"{min_rest} between them, or not at all")
    for first, second in itertools.combinations(range(len(slots)), 2):
        one, other = assignment[first], assignment[second]
        if one is None or other is None or slots[first].shift_index != slots[second].shift_index:
            continue
        if workers[other].name in workers[one].never_with or workers[one].name in workers[other].never_with:
            violations.append(f"slots {first} and {second}: {workers[one].name} and {workers[other].name} share a "
                              f"shift, but must never share one")
    for time, name in history_shifts(schedule_input):
        for slot, worker_index in zip(slots, assignment):
            if worker_index is not None and workers[worker_index].name == name:
                earlier, later = sorted((time, slot.time))
                if not rest_is_enough(later.start - earlier.end, min_rest):
                    violations.append(f"slot {slot.index}: {name} rests less than {min_rest} after their history "
                                      f"shift ending {time.end.isoformat()}")
    return violations


def rest_is_enough(rest: dt.timedelta, min_rest: dt.timedelta) -> bool:
    """True if a rest between two shifts is legal: more than none (negative is an overlap), and at least min_rest."""
    return rest > dt.timedelta(0) and rest >= min_rest


def history_shifts(schedule_input: ScheduleInput) -> list[tuple[DateTimeRange, str]]:
    """Every shift worked in the input's history, as (time, worker name), from each previous input and assignment."""
    result = []
    for previous in schedule_input.history:
        names = [worker.name for worker in previous.schedule_input.workers]
        period = previous.schedule_input.settings.period
        for slot in all_slots(generate_shifts(previous.schedule_input.posts, period)):
            result.append((slot.time, names[previous.assignment[slot.index]]))
    return result
