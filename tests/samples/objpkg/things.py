from __future__ import annotations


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
