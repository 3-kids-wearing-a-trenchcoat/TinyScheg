# C types for penalty.py when it's compiled with Cython; the module itself stays plain Python
cimport cython
from tinyscheg.scoring.constants cimport integer_power


cdef class _WaterFiller:
    cdef double[:] points, changes
    cdef Py_ssize_t room
    cdef public double level

    @cython.locals(workers=Py_ssize_t, worker=Py_ssize_t, count=Py_ssize_t, availability=double, ratio=double,
                   highest=double, level=double, filled=double, raised=double, load=double, cap=double)
    cpdef double fill(self, int power, availabilities, loads, caps, double remaining) except? -1.0

    @cython.locals(position=Py_ssize_t)
    cdef Py_ssize_t _insert(self, Py_ssize_t count, double point, double change) except? -1

    @cython.locals(index=Py_ssize_t, level=double, spread=double, slope=double, point=double)
    cdef double _level(self, Py_ssize_t count, double remaining) except? -1.0


@cython.locals(others=Py_ssize_t, total=double, first=Py_ssize_t, second=Py_ssize_t, least=double, value=double,
               worker=Py_ssize_t, partner=Py_ssize_t, values=tuple, row=tuple)
cpdef double shift_likes_lower_bound(constants, shift, assignment, domains) except? -1.0
