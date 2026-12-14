"""
Incremental scoring (ADR 0027): running totals of the penalty and its lower bound, updated by what each assignment
changes and rolled back on backtracking by restoring saved values. They only steer the search (the value order, and
pruning away from near-ties); what decides its result is scored from scratch with tinyscheg.scoring.penalty, which
also defines what these totals must equal, up to rounding.
"""
from __future__ import annotations

import math
from array import array
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from tinyscheg.scoring.constants import MICROSECONDS_PER_HOUR, ScoringConstants, integer_power
from tinyscheg.scoring.penalty import (REST_POWER, _assigned_load, _slots_by_worker, likes_total, normalized_likes,
                                       rest_penalty, shift_likes_lower_bound, water_filling_of, whole_slots,
                                       worker_deficits, workload_total)


@dataclass(slots=True)
class _Saved:
    """Everything one assignment changed in an IncrementalScore, as it was before, so that undo restores it exactly."""
    likes: float
    workload: float
    rest: float
    likes_bound: float
    remaining: float
    worker: int                                  # the worker assigned
    load: float                                  # their load before
    deficit: float                               # their rest deficit before
    position: int                                # where the slot went among their slots
    caps: tuple[tuple[int, float], ...]          # (worker, cap before), for every cap changed
    shift_bounds: tuple[tuple[int, float], ...]  # (shift index, its likes look-ahead before), for every one changed
    counts_lowered: tuple[Any, ...]              # each count lowered by one: (worker, load class), or with the global
                                                 # sets the load class


class _Tables:
    """
    The constants the running totals read most often, as tables of plain numbers, so that the compiled module
    (incremental.pxd) reads them in C; and the parts computed from them: each move's change in the likes, workload and
    rest totals, a shift's likes look-ahead, and the rest look-ahead. Each computes what tinyscheg.scoring.penalty's
    function of the same name does, with the same arithmetic.
    """

    def __init__(self, constants: ScoringConstants) -> None:
        workers, slots = len(constants.workers), len(constants.slots)
        self.workers, self.slots = workers, slots
        self.power = constants.parameters.workload_power
        self.rest_unit, self.rest_factor, self.rest_scale = constants.rest_unit, constants.rest_factor, constants.rest_scale
        self.per_hour = MICROSECONDS_PER_HOUR
        availabilities, worst_deficits = [0.0] * (workers + 1), [0.0] * (workers + 1)
        for index, worker in enumerate(constants.workers):
            availabilities[index], worst_deficits[index] = worker.availability, worker.worst_deficit
        self.availabilities, self.worst_deficits = array("d", availabilities), array("d", worst_deficits)
        self.slot_loads = array("d", list(constants.slot_load) + [0.0])
        self.slot_hours = array("d", list(constants.slot_hours) + [0.0])
        self.starts = array("q", list(constants.slot_start_microseconds) + [0])
        self.ends = array("q", list(constants.slot_end_microseconds) + [0])
        # per worker and slot, worker * slots + slot
        at_start, at_end = [0.0], [0.0]
        for worker_start, worker_end in zip(constants.unavailable_at_start, constants.unavailable_at_end):
            at_start.extend(worker_start)
            at_end.extend(worker_end)
        self.unavailable_at_start, self.unavailable_at_end = array("d", at_start[1:] + [0.0]), array("d", at_end[1:] + [0.0])
        values = [0.0]
        for row in constants.pair_values:  # per worker and partner, worker * workers + partner
            values.extend(row)
        self.pair_values = array("d", values[1:] + [0.0])
        # each slot's shift; each shift's slots one after another, shift k's from shift_starts[k] to shift_starts[k + 1]
        members, shift_starts = [], [0]
        for shift in constants.shifts:
            for slot in shift.slots:
                members.append(slot.index)
            shift_starts.append(len(members))
        self.slot_shift = array("i", [slot.shift_index for slot in constants.slots] + [0])
        self.shift_members, self.shift_starts = array("i", members + [0]), array("i", shift_starts)
        self.weights = array("d", [0.0]) * (slots + 1)  # the rest look-ahead's m(s), reused
        self.position, self.change = 0, 0.0  # what rest_delta found besides its result

    def likes_delta(self, slot: int, worker: int, assignment: Sequence[int | None]) -> float:
        """What putting the worker in the slot adds to the likes total: their pairings with the shift's other filled
        slots."""
        shift = self.slot_shift[slot]
        first, last = self.shift_starts[shift], self.shift_starts[shift + 1]
        others = last - first - 1
        if others == 0:
            return 0.0
        total = 0.0
        for index in range(first, last):
            other = self.shift_members[index]
            partner = assignment[other]
            if other != slot and partner is not None:
                partner_index = partner
                total += self.pair_values[worker * self.workers + partner_index] / others
        return total

    def workload_delta(self, worker: int, slot: int, load: float) -> float:
        """What giving the worker (whose load so far is load) the slot adds to the sum of av * (load / av) ** p."""
        availability = self.availabilities[worker]
        if availability <= 0:
            return 0.0
        power = self.power
        return availability * (integer_power((load + self.slot_loads[slot]) / availability, power)
                               - integer_power(load / availability, power))

    def rest_delta(self, worker: int, slot: int, slots: list[int], deficit: float) -> float:
        """
        What giving the worker the slot adds to their rest term; sets position, the slot's place among their slots,
        and change, the change in their deficit in hours
        :param worker: int
        :param slot: int
        :param slots: the worker's slots, in order
        :param deficit: the worker's rest deficit so far
        :return: the change in the worker's rest term
        """
        low, high = 0, len(slots)  # bisect_left
        while low < high:
            middle = (low + high) // 2
            if slots[middle] < slot:
                low = middle + 1
            else:
                high = middle
        self.position, self.change = low, 0.0
        if self.worst_deficits[worker] == 0:
            return 0.0
        has_earlier, has_later = low > 0, low < len(slots)
        earlier = slots[low - 1] if has_earlier else 0
        later = slots[low] if has_later else 0
        change = 0.0
        if has_earlier:
            change += self.rest_deficit(worker, earlier, slot)
        if has_later:
            change += self.rest_deficit(worker, slot, later)
        if has_earlier and has_later:
            change -= self.rest_deficit(worker, earlier, later)
        self.change = change
        return self.rest_term(worker, deficit + change) - self.rest_term(worker, deficit)

    def rest_deficit(self, worker: int, earlier: int, later: int) -> float:
        """penalty.rest_deficit: the hours by which the rest between the two slots falls short of its target."""
        away = (self.unavailable_at_start[worker * self.slots + later]
                - self.unavailable_at_end[worker * self.slots + earlier])
        gap = self.starts[later] - self.ends[earlier]
        rest = gap / self.per_hour - away
        shortfall = self.rest_factor * self.slot_hours[earlier] - rest  # constants.rest_target
        return shortfall if shortfall > 0.0 else 0.0

    def rest_term(self, worker: int, deficit: float) -> float:
        """penalty.rest_term: the worker's term of the rest penalty."""
        worst = self.worst_deficits[worker]
        if worst == 0 or self.rest_scale <= 0:
            return 0.0
        term = self.rest_unit / worst
        for _ in range(REST_POWER):
            term *= deficit
        return term / self.rest_scale

    def shift_bound(self, shift: int, assignment: Sequence[int | None], domains: Sequence[Sequence[int]]) -> float:
        """penalty.shift_likes_lower_bound of the shift with this index."""
        first, last = self.shift_starts[shift], self.shift_starts[shift + 1]
        others = last - first - 1
        if others == 0:
            return 0.0
        candidates = []
        for index in range(first, last):
            slot = self.shift_members[index]
            worker = assignment[slot]
            candidates.append((worker,) if worker is not None else domains[slot])
        total = 0.0
        for one in range(last - first):
            firsts = candidates[one]
            for two in range(one + 1, last - first):
                seconds = candidates[two]
                if not firsts or not seconds:
                    continue  # an empty domain: there's no completion at all, so any value bounds it; 0 is the lowest
                least = math.inf
                for worker_index in firsts:
                    for partner in seconds:
                        value = self.pair_values[worker_index * self.workers + partner]
                        if value < least:
                            least = value
                total += least / others
        return total

    def lookahead(self, assignment: Sequence[int | None], domains: Sequence[Sequence[int]], slots: list[list[int]],
                  deficits: list[float], neighbours: Sequence[Sequence[int]]) -> float:
        """IncrementalScore.rest_lookahead, from the worker's slots and deficits; 0 in weights marks a slot adding none."""
        weights = self.weights
        for slot in range(self.slots):
            weights[slot] = 0.0
            if assignment[slot] is not None:
                continue
            least, found = 0.0, False
            for candidate in domains[slot]:
                increase = self.rest_delta(candidate, slot, slots[candidate], deficits[candidate])
                if increase <= 0:  # a worker who'd take it with no added deficit: m(s) = 0
                    found = False
                    break
                if not found or increase < least:
                    least, found = increase, True
            if found:
                weights[slot] = least
        heaviest = 0.0
        for slot in range(self.slots):
            weight = weights[slot]
            if weight == 0.0:
                continue
            group = weight
            for other in neighbours[slot]:  # the earlier slots that conflict with it
                if other >= slot:
                    break
                group += weights[other]
            if group > heaviest:
                heaviest = group
        return heaviest


class IncrementalScore:
    """
    The running totals of one search: the likes total over the filled pairs, the workload and rest totals, and each
    worker's load, rest deficit and slots in time order; and for the lower bound, each shift's likes look-ahead and each
    worker's workload cap. assign updates them, undo restores them; both must be called in step with the search's
    own assignments, the latest assignment undone first. For the workload bound in whole slots (ADR 0040), it also
    counts the unfilled slots of each load: overall, or for each worker the ones in their domain, as the run's sets
    need them (ADR 0046, ADR 0047).
    """

    def __init__(self, constants: ScoringConstants, assignment: Sequence[int | None],
                 domains: Sequence[Sequence[int]]) -> None:
        """
        :param constants: ScoringConstants of the run
        :param assignment: the search's assignment (a worker index per slot, or None), as it is when the search starts:
        empty, or with the history filled in (ADR 0031); it's read, not changed, so it must be the search's own list
        :param domains: the search's current domains, likewise read as the search changes them
        """
        self.constants = constants
        self.assignment = assignment
        self.domains = domains
        # the totals of what's filled already, computed from scratch; from here on they're kept up to date
        self.likes = likes_total(constants, assignment)        # over filled pairs, before normalizing
        self.workload = workload_total(constants, assignment)  # the sum of av * (load / av) ** p, before normalizing
        self.rest = rest_penalty(constants, assignment)        # the sum of each worker's rest term
        self.load = _assigned_load(constants, assignment)
        self.deficits = worker_deficits(constants, assignment)  # each worker's rest deficit, in hours
        self.slots: list[list[int]] = _slots_by_worker(constants, assignment)
        self.shift_bounds = [shift_likes_lower_bound(constants, shift, assignment, domains)
                             for shift in constants.shifts]
        self.likes_bound = 0.0
        for shift_bound in self.shift_bounds:  # a plain loop rounds the same on every interpreter, like fsum
            self.likes_bound += shift_bound
        self.caps = [0.0] * len(constants.workers)
        self.remaining = 0.0
        # the unfilled slots per load class (with each worker's own sets, ADR 0046: per worker, those in their domain)
        self.own_sets = constants.own_whole_slot_sets
        self.counts: list[Any] = ([[0] * len(constants.load_classes) for _ in constants.workers] if self.own_sets
                                  else [0] * len(constants.load_classes))
        for slot, domain in enumerate(domains):
            if assignment[slot] is None:
                self.remaining += constants.slot_load[slot]
                load_class = constants.slot_load_class[slot]
                if not self.own_sets:
                    self.counts[load_class] += 1
                for worker in domain:
                    self.caps[worker] += constants.slot_load[slot]
                    if self.own_sets:
                        self.counts[worker][load_class] += 1
        self._saved: list[_Saved] = []
        self._water: tuple[float, float] | None = None  # the current state's water-filling, once computed
        self._tables = _Tables(constants)
        self._availabilities = [worker.availability for worker in constants.workers]

    # --- the value order ---

    def total(self) -> float:
        """The current (partial) schedule's total penalty."""
        return self._total(self.likes, self.workload, self.rest)

    def cost_if(self, slot: int, worker: int) -> float:
        """
        The total penalty the current schedule would have with the worker in the (unfilled) slot
        :param slot: int
        :param worker: int
        :return: the total, as score() would give it, up to rounding
        """
        tables = self._tables
        return self._total(self.likes + tables.likes_delta(slot, worker, self.assignment),
                           self.workload + tables.workload_delta(worker, slot, self.load[worker]),
                           self.rest + tables.rest_delta(worker, slot, self.slots[worker], self.deficits[worker]))

    # --- the lower bound ---

    def bound(self) -> float:
        """The lower bound on every completion of the current schedule, as lower_bound() would give it, up to
        rounding."""
        return self._weighted_bound(self._workload_bound())

    def bound_without_whole_slots(self) -> float:
        """
        bound() with the workload part's water-filling alone, without its whole-slot part, which costs most of the
        search's time. It's computed with the same expression, so it's never above bound(): where it already reaches
        the pocket, so does bound(), and the search can decide without the whole-slot part. The water-filling is kept
        for bound() until the next assign or undo.
        """
        unit = self.constants.workload_unit
        return self._weighted_bound(self._water_filling()[0] / unit if unit else 0.0)

    def rest_lookahead(self, neighbours: Sequence[Sequence[int]]) -> float:
        """
        The rest look-ahead (ADR 0045): the least the rest penalty must still grow, before rest_weight. Each unfilled
        slot s would raise the rest penalty by at least m(s), the smallest increase among the workers still in its
        domain, against their current slots: a worker's rest term never falls as slots are added. Slots that conflict
        pairwise go to different workers, so a group of them adds at least the sum of their m(s). Conflicts follow
        time like intervals' overlaps (each slot reaching from its start to its end plus the minimum rest), so every
        such group lies within one slot t and the slots before it that conflict with t, and the heaviest group is
        the heaviest of those
        :param neighbours: for each slot, the slots it conflicts with, ascending (Problem.neighbours)
        :return: the heaviest group's sum of m(s); 0 if no unfilled slot would raise the rest penalty
        """
        return self._tables.lookahead(self.assignment, self.domains, self.slots, self.deficits, neighbours)

    def _weighted_bound(self, workload: float) -> float:
        """The bound's weighted sum, from its workload part (normalized); the same expression for both bounds."""
        constants = self.constants
        parameters = constants.parameters
        likes = normalized_likes(constants, self.likes_bound)
        return (parameters.likes_weight * likes + parameters.workload_weight * workload
                + parameters.rest_weight * self.rest)

    def _water_filling(self) -> tuple[float, float]:
        """water_filling of the running loads, caps and remaining load: computed once per state."""
        if self._water is None:
            self._water = water_filling_of(self.constants.parameters.workload_power, self._availabilities, self.load,
                                           self.caps, self.remaining)
        return self._water

    def _workload_bound(self) -> float:
        """workload_lower_bound, from the running loads, caps, remaining load and counts of unfilled slots."""
        constants = self.constants
        if constants.workload_unit == 0:
            return 0.0
        filled, level = self._water_filling()
        whole = whole_slots(constants, self.load, self.caps, self.remaining, self.counts, level, self._availabilities)
        return (filled if whole is None else max(filled, whole)) / constants.workload_unit

    # --- assigning and undoing ---

    def assign(self, slot: int, worker: int, narrowed: Sequence[tuple[int, Sequence[int]]]) -> None:
        """
        Update the totals for an assignment the search has just made
        :param slot: int, the slot just assigned (already in the search's assignment)
        :param worker: int, its worker
        :param narrowed: (slot, domain before) for each domain the assignment narrowed, as the search's change record
        lists them (a slot may appear more than once; its first entry holds the domain from before the assignment)
        """
        constants = self.constants
        self._water = None
        before: dict[int, Sequence[int]] = {}
        for narrowed_slot, domain in narrowed:
            before.setdefault(narrowed_slot, domain)
        changed_shifts = sorted({constants.slots[slot].shift_index}
                                | {constants.slots[other].shift_index for other in before})
        old_shift_bounds = tuple((shift, self.shift_bounds[shift]) for shift in changed_shifts)
        old = (self.likes, self.workload, self.rest, self.likes_bound, self.remaining, self.load[worker],
               self.deficits[worker])
        # the scores, from the deltas, taken before the worker's load, deficit and slots change
        tables = self._tables
        rest_delta = tables.rest_delta(worker, slot, self.slots[worker], self.deficits[worker])
        position, deficit_change = tables.position, tables.change
        self.likes += tables.likes_delta(slot, worker, self.assignment)
        self.workload += tables.workload_delta(worker, slot, self.load[worker])
        self.rest += rest_delta
        self.deficits[worker] += deficit_change
        self.load[worker] += constants.slot_load[slot]
        self.slots[worker].insert(position, slot)
        # the workload look-ahead: the slot's load is no longer to be spread, nor in anyone's cap or own slots; and a
        # worker dropped from a narrowed domain can no longer take that slot
        caps_before: dict[int, float] = {}
        own_sets, counts = self.own_sets, self.counts
        lowered: list[Any] = []  # each count lowered: (worker, load class), or with the global sets the load class
        self.remaining -= constants.slot_load[slot]
        load_class = constants.slot_load_class[slot]
        if not own_sets:
            counts[load_class] -= 1
            lowered.append(load_class)
        for candidate in self.domains[slot]:
            caps_before.setdefault(candidate, self.caps[candidate])
            self.caps[candidate] -= constants.slot_load[slot]
            if own_sets:
                counts[candidate][load_class] -= 1
                lowered.append((candidate, load_class))
        for narrowed_slot, domain in before.items():
            current = self.domains[narrowed_slot]  # short: a list's own search is quicker than building a set
            narrowed_class = constants.slot_load_class[narrowed_slot]
            for dropped in domain:
                if dropped not in current:
                    caps_before.setdefault(dropped, self.caps[dropped])
                    self.caps[dropped] -= constants.slot_load[narrowed_slot]
                    if own_sets:
                        counts[dropped][narrowed_class] -= 1
                        lowered.append((dropped, narrowed_class))
        # the likes look-ahead: only the shifts with a slot assigned or narrowed can change
        for shift in changed_shifts:
            new = tables.shift_bound(shift, self.assignment, self.domains)
            self.likes_bound += new - self.shift_bounds[shift]
            self.shift_bounds[shift] = new
        likes, workload, rest, likes_bound, remaining, load, deficit = old
        self._saved.append(_Saved(likes, workload, rest, likes_bound, remaining, worker, load, deficit, position,
                                  tuple(caps_before.items()), old_shift_bounds, tuple(lowered)))

    def undo(self) -> None:
        """Undo the latest assignment, restoring every total exactly as it was."""
        saved = self._saved.pop()
        self._water = None
        self.likes, self.workload, self.rest = saved.likes, saved.workload, saved.rest
        self.likes_bound, self.remaining = saved.likes_bound, saved.remaining
        if self.own_sets:
            for owner, load_class in saved.counts_lowered:
                self.counts[owner][load_class] += 1
        else:
            for load_class in saved.counts_lowered:
                self.counts[load_class] += 1
        self.load[saved.worker] = saved.load
        self.deficits[saved.worker] = saved.deficit
        del self.slots[saved.worker][saved.position]
        for capped, cap in saved.caps:
            self.caps[capped] = cap
        for shift, value in saved.shift_bounds:
            self.shift_bounds[shift] = value

    # --- the parts ---

    def _total(self, likes: float, workload: float, rest: float) -> float:
        """The weighted total of the raw running totals, normalized as score() normalizes them."""
        constants = self.constants
        parameters = constants.parameters
        normalized_workload = workload / constants.workload_unit if constants.workload_unit else 0.0
        normalized = normalized_likes(constants, likes)
        return (parameters.likes_weight * normalized + parameters.workload_weight * normalized_workload
                + parameters.rest_weight * rest)

    def _rest_delta(self, worker: int, slot: int) -> tuple[float, int, float]:
        """
        What giving the worker the slot adds to the rest total, and where the slot goes among their slots
        :return: (the change in the worker's rest term, the slot's position in their slots, the change in their
        deficit in hours)
        """
        tables = self._tables
        term_change = tables.rest_delta(worker, slot, self.slots[worker], self.deficits[worker])
        return term_change, tables.position, tables.change
