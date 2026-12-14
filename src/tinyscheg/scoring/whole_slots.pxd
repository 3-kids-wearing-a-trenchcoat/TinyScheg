# C types for whole_slots.py when it's compiled with Cython; the module itself stays plain Python
cimport cython
from tinyscheg.scoring.constants cimport integer_power

cdef int _NO_SLOTS, _EXACT, _INTERVALS  # the kinds of a worker's sets, as C numbers


cdef class _Evaluator:
    cdef public double handed

    cpdef double value(self, double mu) except? -1.0


cdef class _FunctionEvaluator(_Evaluator):
    cdef object evaluate


cdef class _OwnEvaluator(_Evaluator):
    cdef int power
    cdef double remaining
    cdef public double at_zero
    cdef Py_ssize_t size, worker_room, combination_room
    cdef double[:] availabilities, loads, caps, step_loads, top_loads, partials
    cdef int[:] kinds, step_counts, starts

    @cython.locals(worker=Py_ssize_t, row=Py_ssize_t, used=Py_ssize_t, combinations=Py_ssize_t, availability=double,
                   load=double, at_zero=double, partial=double)
    cpdef fill(self, int power, availabilities, loads, caps, double remaining, own_counts, load_classes)

    @cython.locals(power=int, worker=Py_ssize_t, index=Py_ssize_t, kind=int, free_count=int,
                   availability=double, load=double, total=double, best=double, best_extra=double, root=double,
                   ideal=double, free_load=double, partial=double, below=double, extra=double, term=double,
                   value=double, handed=double)
    cpdef double value(self, double mu) except? -1.0

    @cython.locals(power=int, availability=double, load=double, cap=double, smallest=double, largest=double,
                   most_slots=int, slots=int, has_second=bint, first=double, second=double, best=double,
                   best_extra=double, term=double)
    cdef tuple _interval_minimum(self, Py_ssize_t worker, double mu, double ideal)


@cython.locals(evaluator=_Evaluator, best=double, low_mu=double, low_value=double, low_slope=double, mu=double,
               steps=int, value=double, handed=double, slope=double, high_mu=double, high_value=double,
               high_slope=double, ceiling=double)
cpdef double _best_over_mu(object evaluate, double remaining, double start, double at_zero) except? -1.0

@cython.locals(total=double)
cpdef double _term(int power, double availability, double load, double extra, double mu) except? -1.0

@cython.locals(whole="long long")
cdef double _floor(double value) noexcept

@cython.locals(availability=double, cap=double)
cpdef own_whole_slot_bound(int power, availabilities, loads, caps, double remaining, own_counts, load_classes,
                           double level)
