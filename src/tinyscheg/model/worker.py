"""Workers: the people assigned to slots."""
from __future__ import annotations

from dataclasses import dataclass

from tinyscheg.timing.datetime_range import DateTimeRange

ANY_ROLE = "any"
"""The wildcard role: every worker has it, including workers with no roles."""

NAME_SEPARATOR = " & "
"""Joins the names of workers sharing a cell in the output grid, so worker names must not contain it."""


@dataclass(frozen=True, slots=True)
class Worker:
    """
    A worker who can be assigned to slots. Workers are immutable, and hold no scoring or search state.
    likes, dislikes and never_with are names of other workers; never_with names those this worker must never share a
    shift with, a hard constraint that holds both ways, whichever of the two names it (ADR 0061).
    """
    name: str
    roles: frozenset[str] = frozenset()
    unavailable: tuple[DateTimeRange, ...] = ()
    likes: frozenset[str] = frozenset()
    dislikes: frozenset[str] = frozenset()
    never_with: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        """Store the collections in their canonical forms, keeping unavailability sorted by time."""
        # frozen dataclasses can only set their fields through object.__setattr__
        object.__setattr__(self, "roles", frozenset(self.roles))
        object.__setattr__(self, "unavailable", tuple(sorted(self.unavailable)))
        object.__setattr__(self, "likes", frozenset(self.likes))
        object.__setattr__(self, "dislikes", frozenset(self.dislikes))
        object.__setattr__(self, "never_with", frozenset(self.never_with))

    def has_role(self, role: str) -> bool:
        """True if the worker has the role. Every worker has the wildcard role "any"."""
        return role == ANY_ROLE or role in self.roles

    def is_available(self, time_range: DateTimeRange) -> bool:
        """True if the time range doesn't overlap any of the worker's unavailability."""
        return not any(unavailable.overlaps(time_range) for unavailable in self.unavailable)

    def likes_worker(self, other: Worker) -> bool:
        """True if this worker likes sharing a shift with other."""
        return other.name in self.likes

    def dislikes_worker(self, other: Worker) -> bool:
        """True if this worker dislikes sharing a shift with other."""
        return other.name in self.dislikes

    def kept_apart_from(self, other: Worker) -> bool:
        """True if this worker and other must never share a shift: either names the other in never_with (ADR 0061)."""
        return other.name in self.never_with or self.name in other.never_with
