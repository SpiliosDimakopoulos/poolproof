import multiprocessing.pool
import multiprocessing.queues
import multiprocessing.sharedctypes
import sqlite3  # noqa: F401
from collections.abc import Mapping
from dataclasses import dataclass
from typing import List, NewType, Union


class Node:
    text = ""


Absent = None  # the fast one, where it could be built
Key = NewType("Key", str)
Value = Union[str, int, Node]
Nodes = List[Node]


class Request(Mapping):
    def __init__(self):
        self.send = lambda: None

    def __getitem__(self, key):
        return key

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0


@dataclass
class Context:  # it can be made again, but what it holds cannot
    request: Request
    parent: "Context | None" = None


@dataclass
class Point:
    x: int
    label: str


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
