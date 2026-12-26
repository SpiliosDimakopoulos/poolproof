from __future__ import annotations

from typing import TypeVar

Same = TypeVar("Same", bound="Amount")


class Response:
    def __init__(self, body: str):
        self.body = body
        self.error_message = None


class Token:
    __slots__ = ("index", "path", "value")

    def __init__(self, value: str, index: int, path: str):
        self.value, self.index, self.path = value, index, path


class Capabilities:
    ok: bool

    @property
    def error_message(self) -> str:
        return "" if self.ok else "not supported"


class Node:
    parent: Node


class Lazy:
    def __getattr__(self, name):
        raise RuntimeError("not set up")


class Reply:
    status: int
    reason: str
    lazy = Lazy()

    def text(self) -> str:
        return self.reason


class Step:
    def __init__(self, name, parent=None):
        self.name, self.parent = name, parent


class Amount:
    def rounded(self):
        return self

    def half(self: Same) -> Same:
        return self
