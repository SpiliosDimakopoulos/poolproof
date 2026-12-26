"""Exceptions that say what they keep with a name of another module, or whose calls say it."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, Callable, Union, cast

from . import types

if TYPE_CHECKING:
    import _thread
    from collections.abc import MutableMapping
    from _thread import allocate_lock as Lock  # a function, as Lock is before Python 3.13
    from io import TextIOWrapper
    from multiprocessing.pool import ThreadPool
    from multiprocessing.queues import JoinableQueue, Queue
    from multiprocessing.sharedctypes import Synchronized
    from socket import socket
    from sqlite3 import Row
    from types import MappingProxyType

    from . import types as kinds
    from .types import Absent, Context, Given, Key, Nodes, Open, Point, Request, Shut, Value
    from .types import Absent as Faster
    from .types import Node as Stopgap
else:
    Stopgap = None

if TYPE_CHECKING:
    try:
        from .types import Node as Tried
    except ImportError:
        pass
    Either = Union[types.Node, str]
else:
    Tried = Either = None
if TYPE_CHECKING:
    from .types import Node as StoodFor
else:
    StoodFor = object()  # finds the class when it is asked
Late = None  # filled by a function

Faster = types.Absent or types.Node
try:
    from no_such_package import Array
except ImportError:
    Array = None
try:
    from logging import NoSuchRecord as Record
except ImportError:
    Record = None


class NewName(Exception):  # a new name for text, imported only for the type checker
    def __init__(self, message: str, keys: set[Key] = None, more: kinds.Key | Any = ""):
        super().__init__(message)
        self.keys, self.more = keys, more


class Unloaded(Exception):  # one name is not known, the other is
    def __init__(self, keys: set[Key] | list[Unheard], key: Key | set[UnheardError] = ""):
        super().__init__(keys)
        self.keys, self.key = keys, key


class Quoted(Exception):
    def __init__(self, key: "Key", node: "types.Node" = None):
        super().__init__(key)
        self.key, self.node = key, node


class AlwaysText(Exception):  # may be a node: other calls than those that are found may pass one
    def __init__(self, reason: Value):
        super().__init__("x")
        self.reason = reason


class SometimesNode(Exception):  # the same, but one call passes something else
    def __init__(self, reason: Value):
        super().__init__("x")
        self.reason = reason


class NotAllRead(Exception):  # the same, but one call cannot be read
    def __init__(self, reason: Value):
        super().__init__("x")
        self.reason = reason


class FilledLater(Exception):  # a list that is empty in the source
    def __init__(self, nodes: Union[Nodes, None]):
        super().__init__("x")
        self.nodes = nodes


class Several(Exception):  # kept under a name of its own, and only real nodes are taken
    def __init__(self, reason: str = "", *source: types.Node):
        super().__init__(reason)
        self.sources = source
        assert all(isinstance(node, types.Node) for node in source)


class Second(Exception):
    def __init__(self, *found):
        super().__init__("x")
        if len(found) > 1:
            self.node = found[1]


class Counted(Exception):  # the nodes are gone, but that cannot be told from kept deep inside
    def __init__(self, *nodes):
        super().__init__(len(nodes))


class InArgs(Exception):
    def __init__(self, *nodes):
        super().__init__(*nodes)


class SaysName(Exception):  # the annotation is wrong: a call passes a function
    def __init__(self, name: str):
        super().__init__(name)


class NameOrFunction(Exception):  # which one it is cannot be told, so the annotation counts
    def __init__(self, name: str):
        super().__init__(name)


def check(given, error, node: types.Node, function: Callable, either: Union[str, Callable]):
    if not isinstance(given, types.Node):
        text = str(given)
    else:
        text = cast("str", given.text)
    if text:
        raise AlwaysText(text)
    if error:
        raise SometimesNode(text)
    if given is None:
        raise SometimesNode(cast(types.Node, given))
    if given is error:
        raise NotAllRead(text)
    if either:
        raise NotAllRead(*given)
    nodes = []
    for one in given:
        nodes.append(one)
    if nodes:
        raise FilledLater(nodes)
    if len(given) > 2:
        raise Several("x", node, node)
    if len(given) > 1:
        raise Second("x", node)
    if len(given) > 0:
        raise Counted(node)
    if error is None:
        raise InArgs(node)
    if node is None:
        raise SaysName(function)
    raise NameOrFunction(either)


def call_twice(function: Callable):
    if not function:
        function = "none"
    raise NameOrFunction(function)


class Placed(Exception):  # each place on its own
    def __init__(self, *parts):
        super().__init__("x")
        self.message = parts[0]
        self.node = parts[1] if len(parts) > 1 else None


class Last(Exception):  # which place it is depends on how many there are
    def __init__(self, *parts):
        super().__init__("x")
        self.node = parts[-1]


class OnlyTwo(Exception):
    def __init__(self, *parts):
        super().__init__("x")
        self.node = parts[1] if len(parts) == 2 else None


class Filled(Exception):  # kept only in another shape
    def __init__(self, *nodes):
        super().__init__("x")
        self.nodes = dict.fromkeys(nodes)


class AfterText(Exception):  # which one keeps them depends on the text before them
    def __init__(self, message="", *nodes):
        super().__init__(message)
        if message:
            self.nodes = nodes
        else:
            self.unnamed = nodes


class CalledFirst(Exception):  # the function gives the text
    def __init__(self, message: str):
        super().__init__(message)


class FirstOnly(Exception):
    def __init__(self, *parts):
        super().__init__(parts[0])
        self.message = parts[0]


class TwoPlaces(Exception):  # the second one is kept in another shape
    def __init__(self, *parts):
        super().__init__("x")
        self.cause = parts[0]
        self.by = {parts[1]: 1} if len(parts) > 1 else None


class Stopped(Exception):  # the name is None while the program runs
    def __init__(self, node: Stopgap | None):
        super().__init__("x")
        self.node = node


class NoKey(type):  # its classes cannot be keys of a dict
    def __eq__(cls, other):
        return cls is other


@dataclasses.dataclass
class Data(metaclass=NoKey):
    node: types.Node


class KeepsData(Exception):
    def __init__(self, data: list[Data] = (), node: types.Node = None):
        super().__init__("x")
        self.data, self.node = data, node


class OneOfTwo(Exception):  # the type checker is told another name than the program uses
    def __init__(self, node: Faster):
        super().__init__("x")
        self.node = node


class NeverThere(Exception):  # its name is None also where it is imported from
    def __init__(self, node: Absent):
        super().__init__("x")
        self.node = node


class Stopgaps(Exception):  # each name is None while the program runs
    def __init__(self, tried: Tried | None, either: Either | None = "", late: Late | None = ""):
        super().__init__("x")
        self.tried, self.either, self.late = tried, either, late


class StandIn(Exception):
    def __init__(self, node: StoodFor | None):
        super().__init__("x")
        self.node = node


class NotInstalled(Exception):  # nobody can pass one
    def __init__(self, array: Array = None, other: Array | None = None):
        super().__init__("x")
        self.array, self.other = array, other


class MadeByFunction(Exception):
    def __init__(self, lock: Lock, other: Lock | None = None, then: callable | None = None):
        super().__init__("x")
        self.lock, self.other, self.then = lock, other, then


class MadeByModule(Exception):
    def __init__(self, lock: _thread.allocate_lock, others: list[_thread.allocate_lock] = ()):
        super().__init__("x")
        self.lock, self.others = lock, others


class Refuses(Exception):  # both have a method for pickle, and it raises
    def __init__(self, link: socket | None, file: TextIOWrapper | None = None):
        super().__init__("x")
        self.link, self.file = link, file


class OnlyAtTheStart(Exception):  # these are sent only while a process starts, or never
    def __init__(self, queue: Queue, other: JoinableQueue = None, pool: ThreadPool = None):
        super().__init__("x")
        self.queue, self.other, self.pool = queue, other, pool


class SharedNumber(Exception):  # what Value of multiprocessing gives
    def __init__(self, number: Synchronized):
        super().__init__("x")
        self.number = number


class MoreThanItsKeys(Exception):  # the first is a mapping and keeps a function too
    def __init__(self, request: Request | None, keys: MutableMapping[str, str] | None = None):
        super().__init__("x")
        self.request, self.keys = request, keys


class OneStepDown(Exception):  # the first has a request as a field, the second only text
    def __init__(self, context: Context, point: Point = None):
        super().__init__("x")
        self.context, self.point = context, point


class WrittenInC(Exception):  # it has the methods of a container, and pickle refuses it
    def __init__(self, view: MappingProxyType, rows: list[Row] = (), shut: Shut = 0, open: Open = 0):
        super().__init__("x")
        self.view, self.rows, self.shut, self.open = view, rows, shut, open


class NotLoaded(Exception):  # the package is there, only the name is not
    def __init__(self, record: Record | None = None):
        super().__init__("x")
        self.record = record


def two_places(node: types.Node):
    try:
        return node.text
    except ValueError as err:
        raise TwoPlaces(err, node)


def by_place(number, node: types.Node):
    if number == 1:
        raise Placed("x", node)
    if number == 2:
        raise Last("x", node)
    if number == 3:
        raise Last("x", node, "y")
    if number == 4:
        raise OnlyTwo("x", node)
    if number == 5:
        raise OnlyTwo("x", "y", "z")
    if number == 6:
        raise Filled(node)
    if number == 7:
        raise AfterText("x", node)
    raise FirstOnly("x", node)


def call_first(message: Callable[[], str]):
    message = message()
    raise CalledFirst(message)
