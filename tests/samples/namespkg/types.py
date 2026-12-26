import multiprocessing.pool
import multiprocessing.queues
import sqlite3  # noqa: F401
from typing import List, NewType, Union


class Node:
    text = ""


Absent = None  # the fast one, where it could be built
Key = NewType("Key", str)
Value = Union[str, int, Node]
Nodes = List[Node]


class Shut:  # as Cython writes a class that it cannot pickle
    def __reduce_cython__(self):
        return self.no

    __reduce__ = __reduce_cython__


class Open(Shut):  # and one that it can, for which it writes the function below
    def __reduce_cython__(self):
        return __pyx_unpickle_Open, ()

    __reduce__ = __reduce_cython__


def __pyx_unpickle_Open():
    return Open()
