"""Exceptions that are made from an object: of this package, of requests, or of no known type."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

from .things import Amount, Capabilities, Node, Reply, Response, Step

if TYPE_CHECKING:
    from pathlib import Path

    from .things import Token


class OwnResponse(Exception):
    """Its Response is not that of requests."""

    def __init__(self, response: Response, msg: Optional[str] = None):
        super().__init__(msg or response.error_message)
        self.text = response.error_message


class BadToken(Exception):
    """Works with the fields of the token as text and number."""

    def __init__(self, *args, token: Token):
        super().__init__(*args)
        self.token = token

    def __str__(self):
        if self.token.index >= len(self.token.path):
            raise ValueError("outside of the text")
        return self.token.path + "^" * len(self.token.value)


class Unsupported(Exception):
    """In the parent it gets the text, which has no error_message."""

    def __init__(self, capabilities: Capabilities):
        super().__init__(capabilities.error_message)
        self.capabilities = capabilities


class Untyped(Exception):
    def __init__(self, answer):
        super().__init__(answer.json()["errors"][0].title)


class TextToo(Exception):
    """Takes the text as well, so nothing is lost."""

    def __init__(self, error: Any):
        super().__init__(getattr(error, "msg", error))
        self.msg = getattr(error, "msg", error)


class KeepsNode(Exception):
    """The parent of a node is a node."""

    def __init__(self, node: Node):
        super().__init__(node.parent)
        self.top = node.parent.parent


class OwnReduce(Exception):
    def __init__(self, capabilities: Capabilities):
        self.capabilities = capabilities
        self.text = capabilities.error_message
        super().__init__(self.text)

    def __reduce__(self):
        return type(self), (self.capabilities,)


class KeepsFirst(Exception):
    """Not told apart: a node stands where a list is asked for."""

    def __init__(self, nodes: list[Node], more: Optional[dict[str, Node]] = None):
        super().__init__(nodes[0].parent if more is None else more["k"].parent)


class TwoParts(Exception):
    def __init__(self, reply: Reply):
        super().__init__(reply.status, reply.reason)


class OnlyOptional(Exception):
    def __init__(self, message, response: Any = None):
        if response is None:
            super().__init__(message)
        else:
            super().__init__(message, response.status_code, response.text)


class Joined(Exception):
    """Wants a method and a field of the reply as they are."""

    def __init__(self, reply: Reply):
        if reply.status >= len(reply.reason):
            raise ValueError("no such place")
        super().__init__(", ".join([reply.text(), reply.reason]))


class StepFailed(Exception):
    """The parent of a step is a step, though nobody wrote it down."""

    def __init__(self, step: Step):
        super().__init__(step.parent or step)


class HoldsLazy(Exception):
    def __init__(self, held: Reply):
        super().__init__(held.lazy.message)


class OutputExists(Exception):
    """A method that says nothing may give what it was called on."""

    def __init__(self, path: Path):
        super().__init__(path.resolve())


class Expired(Exception):
    def __init__(self, when):
        super().__init__(when.replace(microsecond=0))


class TooMuch(Exception):
    def __init__(self, amount: Amount):
        super().__init__(amount.rounded())


class HalfTooMuch(Exception):
    def __init__(self, amount: Amount):
        super().__init__(amount.half())


class Wrapped(Exception):
    def __init__(self, error):
        self.given = error.args
        super().__init__(error.original_error or error)


class Said(Exception):
    """This one tells by its name that it gives a text."""

    def __init__(self, answer):
        super().__init__(answer.get_message())
