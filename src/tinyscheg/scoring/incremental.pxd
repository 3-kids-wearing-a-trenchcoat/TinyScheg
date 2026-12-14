# C types for incremental.py when it's compiled with Cython; the module itself stays plain Python
cimport cython
from tinyscheg.scoring.constants cimport integer_power


cdef class _Tables:
    cdef Py_ssize_t workers, slots
    cdef int power
    cdef double rest_unit, rest_factor, rest_scale, per_hour
    cdef double[:] availabilities, worst_deficits, slot_loads, slot_hours, unavailable_at_start, unavailable_at_end
    cdef double[:] pair_values, weights
    cdef long long[:] starts, ends
    cdef int[:] slot_shift, shift_members, shift_starts
    cdef public Py_ssize_t position
    cdef public double change

    @cython.locals(shift=Py_ssize_t, first=Py_ssize_t, last=Py_ssize_t, others=Py_ssize_t, total=double,
                   index=Py_ssize_t, other=Py_ssize_t, partner_index=Py_ssize_t)
    cpdef double likes_delta(self, Py_ssize_t slot, Py_ssize_t worker, assignment) except? -1.0

    @cython.locals(availability=double, power=int)
    cpdef double workload_delta(self, Py_ssize_t worker, Py_ssize_t slot, double load) except? -1.0

    @cython.locals(low=Py_ssize_t, high=Py_ssize_t, middle=Py_ssize_t, has_earlier=bint, has_later=bint,
                   earlier=Py_ssize_t, later=Py_ssize_t, change=double)
    cpdef double rest_delta(self, Py_ssize_t worker, Py_ssize_t slot, list slots, double deficit) except? -1.0

    @cython.locals(away=double, gap="long long", rest=double, shortfall=double)
    cdef double rest_deficit(self, Py_ssize_t worker, Py_ssize_t earlier, Py_ssize_t later) except? -1.0

    @cython.locals(worst=double, term=double, _=Py_ssize_t)
    cdef double rest_term(self, Py_ssize_t worker, double deficit) except? -1.0

    @cython.locals(first=Py_ssize_t, last=Py_ssize_t, others=Py_ssize_t, index=Py_ssize_t, slot=Py_ssize_t,
                   total=double, one=Py_ssize_t, two=Py_ssize_t, least=double, value=double,
                   worker_index=Py_ssize_t, partner=Py_ssize_t, candidates=list)
    cpdef double shift_bound(self, Py_ssize_t shift, assignment, domains) except? -1.0

    @cython.locals(slot=Py_ssize_t, least=double, found=bint, candidate=Py_ssize_t, increase=double,
                   heaviest=double, weight=double, group=double, other=Py_ssize_t)
    cpdef double lookahead(self, assignment, domains, list slots, list deficits, neighbours) except? -1.0
