"""Exceptions that say what they keep with a name of another module, or whose calls say it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Union, cast

from . import types

if TYPE_CHECKING:
    from . import types as kinds
    from .types import Given, Key, Nodes, Value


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


class AlwaysText(Exception):  # may be a node, but every call passes text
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


class Counted(Exception):  # the nodes are gone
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
