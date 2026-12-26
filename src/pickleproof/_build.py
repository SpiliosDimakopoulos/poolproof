"""Builds an exception from the signature of its class, with made-up arguments."""

from __future__ import annotations

import ast
import datetime
import enum
import functools
import inspect
import pathlib
import pickle
import re
import sys
import types
import typing
import uuid
from collections import abc

CALLS: dict = {}  # id of a class -> how the package calls it with keywords, filled by the audit


class Unbuilt(Exception):
    pass


class Endless(Exception):
    pass


_DEEPEST = 20  # a made-up object in a made-up object in ...
_MOST = 10_000  # answers of made-up objects while one exception is made
_answers = None  # how many it were, None if no exception is being made
_known: dict = {}  # name of an argument -> {way to an answer: the answer}, see `_as_received`


def _make(cls, /, *args, **kwargs):
    """The exception, after its text was asked for. A loop over a made-up object ends in Endless."""
    global _answers
    _answers = 0
    try:
        exc = cls(*args, **kwargs)
        str(exc)
        return exc
    finally:
        _answers = None


class StandIn:
    """Stands for a response, a node or another object: has any attribute and can be pickled.

    `known` has the answers that are not another stand-in, by the way to them: ("args", "[]").
    """

    def __init__(self, name="v", deep=0, known=None):
        self.__dict__.update(_name=name, _deep=deep, _known=known or {}, _way=())

    def __reduce__(self):
        mine = self.__dict__
        return StandIn, (mine.get("_name", "v"), mine.get("_deep", 0), mine.get("_known"))

    def _answer(self, name, step):
        """What is found in it. The last one holds None, so that `while op: op = op.parent` ends."""
        global _answers
        if _answers is not None:
            _answers += 1
            if _answers > _MOST:
                raise Endless("a loop over a made-up object does not end")
        known = self.__dict__.get("_known") or {}
        if (step,) in known:
            return known[(step,)]
        deep = self.__dict__.get("_deep", 0) + 1
        if deep > _DEEPEST:
            return None
        found = StandIn(name, deep, {way[1:]: v for way, v in known.items() if way[0] == step})
        found.__dict__["_way"] = (*self.__dict__.get("_way", ()), step)
        found.__dict__["_root"] = self.__dict__.get("_root", self)
        return found

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return self._answer(name, name)

    def __call__(self, *args, **kwargs):
        return self._answer("v", "()")

    def __getitem__(self, key):
        if isinstance(key, int) and key > 0:
            raise IndexError(key)
        return self._answer("v", "[]")

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 1

    def __contains__(self, item):
        return False

    def __int__(self):
        return 7

    __index__ = __int__

    def __float__(self):
        return 7.0

    def __eq__(self, other):
        return isinstance(other, StandIn) and str(self) == str(other)

    def __hash__(self):
        return hash(str(self))

    def __lt__(self, other):
        return False

    __gt__ = __le__ = __ge__ = __lt__

    def __add__(self, other):
        return str(self) + str(other)

    def __radd__(self, other):
        return str(other) + str(self)

    def __str__(self):
        return self.__dict__.get("_name", "v")

    def __repr__(self):
        return f"<{self}>"

    def __format__(self, spec):
        return str(self)


_SIMPLE = {
    str: "value", int: 7, float: 7.5, bool: True, bytes: b"v", complex: 7j, object: "value",
    pathlib.Path: pathlib.PurePosixPath("v"), pathlib.PurePath: pathlib.PurePosixPath("v"),
    datetime.datetime: datetime.datetime(2020, 1, 1), datetime.date: datetime.date(2020, 1, 1),
    datetime.timedelta: datetime.timedelta(7), uuid.UUID: uuid.UUID(int=7),
}  # fmt: skip
_INT_NAMES = {
    "code",
    "status",
    "status_code",
    "lineno",
    "line",
    "pos",
    "errno",
    "index",
    "count",
    "retry_after",
}
_DICT_NAMES = {
    "body",
    "headers",
    "kwargs",
    "error_response",
    "params",
    "context",
    "data",
    "info",
    "details",
}
_EXC_NAMES = {
    "exc",
    "cause",
    "original_exception",
    "exception",
    "orig",
    "original_error",
    "inner_exception",
}


_PARTS: dict = {}  # id of a class -> (the class, so that the id stays its own, what `_parts` found)
_ALIKE = _EXC_NAMES | {
    "parent", "parent_node", "root", "root_node", "previous", "prev", "next", "inner", "original",
    "copy", "child", "left", "right", "operand", "func",
}  # fmt: skip
_TEXT = re.compile(  # a method called so gives a text or plain data, `resolve` or `head` do not
    r"(?<!con)text|message|msg|name|title|str|json|dict|reason|detail|format|render|dump|decode"
    r"|^describe|^read|^get$"
)


class Hints(dict):
    """The annotations of a function that can be evaluated."""

    def __init__(self, func, found):
        super().__init__(found)
        self.func, self.all = func, None

    def told(self) -> dict:
        """Also those that only the type checker can evaluate."""
        if self.all is None:
            from ._carries import _names

            names = _names(sys.modules.get(getattr(self.func, "__module__", None)))
            self.all = {**_evaluated(self.func, names), **self}
        return self.all


def _classes(tp) -> list:
    """The classes that an annotation names, without None."""
    if typing.get_origin(tp) is typing.Annotated:
        return _classes(typing.get_args(tp)[0])
    if _is_union(tp):
        return [c for arg in typing.get_args(tp) for c in _classes(arg)]
    if tp is typing.Any:  # a class from Python 3.11
        return []
    base = typing.get_origin(tp) or tp
    return [base] if isinstance(base, type) and base is not type(None) else []


def _same_kind(tp) -> bool:
    """`Self`, or a type variable: the method gives what it was called on, or nobody knows."""
    if _is_union(tp):
        return any(map(_same_kind, typing.get_args(tp)))
    return isinstance(tp, typing.TypeVar) or getattr(tp, "_name", None) == "Self"


def _library(tp):
    """`httpx` or `requests` if it is a class of theirs, "" if of another, None if not known."""
    classes = _classes(tp)
    for cls in classes:
        for klass in cls.__mro__:
            if klass.__module__.partition(".")[0] in ("httpx", "requests"):
                return klass.__module__.partition(".")[0]
    return "" if classes and object not in classes else None


def _http(name: str, annotation: str, library=None):
    """A real httpx or requests object where the package uses one."""
    is_request = name in ("request", "req") or annotation.endswith("Request")
    if not (is_request or name in ("response", "resp") or annotation.endswith("Response")):
        return None
    httpx, requests = sys.modules.get("httpx"), sys.modules.get("requests")
    if httpx is not None and "requests" not in annotation and library != "requests":
        request = httpx.Request("GET", "http://localhost/")
        return request if is_request else httpx.Response(400, request=request)
    if requests is not None:
        request = requests.Request("GET", "http://localhost/").prepare()
        if is_request:
            return request
        response = requests.Response()
        response.status_code, response.reason = 400, "Bad Request"
        response.url, response.request = request.url, request
        return response
    return _stand_in(name)


def _stand_in(name: str) -> StandIn:
    return StandIn(name, 0, _known.get(name.lower()))


def _is_union(tp) -> bool:
    origin = typing.get_origin(tp)
    return origin is typing.Union or getattr(origin, "__name__", "") == "UnionType"


def _parts(cls: type) -> dict:
    """The annotations of what an object of the class has, as far as they are written down.

    An argument of its __init__ counts for the attribute of that name, and what a method returns
    for the method.
    """
    if id(cls) in _PARTS:
        return _PARTS[id(cls)][1]
    found: dict = {}
    _PARTS[id(cls)] = cls, found
    for klass in cls.__mro__[::-1]:
        if klass.__module__ == "builtins":
            continue
        init = vars(klass).get("__init__")
        if inspect.isfunction(init):
            found.update(_hints(init).told())
        found.update(_hints(klass).told())
        for name, value in vars(klass).items():
            func = value
            if isinstance(value, (property, functools.cached_property)):
                func = getattr(value, "fget", None) or getattr(value, "func", None)
            if isinstance(func, types.FunctionType) and not name.startswith("__"):
                hints = _hints(func).told()
                found.pop(name, None)
                if "return" in hints:
                    found[name] = hints["return"]
    found.pop("return", None)
    return found


def _with_parts(tp, name: str) -> StandIn:
    """A stand-in whose attributes are what the class of the annotation says."""
    known = {}
    for cls in _classes(tp)[:1]:
        for part, hint in _parts(cls).items():
            value = _from_type(hint, part, ())
            if value is not None and type(value) is not StandIn and _pickles(value):
                method = isinstance(inspect.getattr_static(cls, part, None), types.FunctionType)
                way = (part, "()") if method else (part,)
                known[way] = 1 if type(value) is int else value  # may be a place in a text
    return StandIn(name, 0, known)


def _from_type(tp, name: str, keys):
    """A value for the annotation, or None if it does not help."""
    if isinstance(tp, typing.TypeVar) and isinstance(tp.__bound__, type):
        tp = tp.__bound__
    if tp is typing.Any:
        return None
    origin = typing.get_origin(tp)
    if _is_union(tp):
        for arg in typing.get_args(tp):
            if arg is not type(None):
                value = _from_type(arg, name, keys)
                if value is not None:
                    return value
        return None
    if origin is typing.Literal:
        return typing.get_args(tp)[0]
    if origin is typing.Annotated:
        return _from_type(typing.get_args(tp)[0], name, keys)
    base = origin or tp
    if not isinstance(base, type):
        return None
    if base in _SIMPLE:
        return _SIMPLE[base]
    if issubclass(base, enum.Enum):
        return next(iter(base), None)
    if issubclass(base, OSError):
        try:
            return base(7, "v")
        except Exception:
            return OSError(7, "v")
    if issubclass(base, BaseException):
        return ValueError("v")
    if base is type:
        return str
    if base is abc.Callable:
        return len
    if issubclass(base, (dict, abc.Mapping)):
        return {"k": "v", **{k: "v" for k in keys}}
    if issubclass(base, (list, abc.MutableSequence)) or base in (
        abc.Sequence,
        abc.Iterable,
        abc.Collection,
        abc.Iterator,
    ):
        args = typing.get_args(tp)
        inner = _from_type(args[0], name, keys) if args else None
        return ["value" if inner is None else inner] * 2
    if issubclass(base, tuple):
        return ("value", "value")
    if issubclass(base, (set, frozenset, abc.Set)):
        return base(["v"]) if base in (set, frozenset) else {"v"}
    return _stand_in(name)


def _guess(param: inspect.Parameter, hints: dict, plan: str, keys):
    name = param.name.lower()
    raw = param.annotation
    text = (
        ""
        if raw is param.empty
        else (raw if isinstance(raw, str) else getattr(raw, "__name__", str(raw)))
    )
    hint = hints.get(param.name)
    if plan == "parts":
        hint = hints.told().get(param.name) if isinstance(hints, Hints) else hint
    library = _library(hint)
    # "response" may be that of another library, such as httplib2: the last plans take none of ours.
    value = None
    if plan == "words" or (library != "" and (text or plan != "bytes")):
        value = _http(name, text, library)
    if value is None and hint is not None:
        value = _from_type(hint, name, keys)
        if plan == "parts" and type(value) is StandIn:
            return _with_parts(hint, name)
    if value is not None and not (plan == "stand-ins" and isinstance(value, str)):
        return value
    if plan == "stand-ins":
        return _stand_in(name)
    if plan == "bytes":
        return b"v" if name in ("content", "body", "data", "raw", "payload") else _stand_in(name)
    if plan == "lists":
        return ["value", "value"]
    if plan == "ints":
        return 7
    if plan == "dicts":
        return {"k": "v", **{k: "v" for k in keys}}
    if plan == "types":
        return str
    if plan == "errors":
        return ValueError("v")
    if param.default is not param.empty and param.default is not None:
        default = param.default
        if isinstance(default, bool):
            return not default
        if type(default) in _SIMPLE:
            return _SIMPLE[type(default)]
        if isinstance(default, (list, tuple)):
            return type(default)(["value", "value"]) if type(default) in (list, tuple) else default
        if isinstance(default, enum.Enum):
            return default
    low = text.lower()
    if low.startswith("int") or name in _INT_NAMES:
        return 7
    if "dict" in low or "mapping" in low or name in _DICT_NAMES:
        return {"k": "v", **{k: "v" for k in keys}}
    if low.startswith(("list", "sequence", "iterable", "tuple")) or name in (
        "errors",
        "exceptions",
    ):
        return ["value", "value"]
    if "exception" in low or name in _EXC_NAMES:
        return ValueError("v")
    return "value"


_PLANS = ("plain", "stand-ins", "dicts", "lists", "ints", "errors", "types", "bytes", "bare")
# For what is not built until then: objects with the parts that their class names, and `Response`
# as that of httpx or requests although the annotation says otherwise.
_PLANS += ("parts", "words")


def _constructor(cls: type):
    """The __init__ or __new__ that decides which arguments the class takes."""
    found = []
    for name in ("__init__", "__new__"):
        for klass in cls.__mro__:
            if name in vars(klass):
                if klass.__module__ != "builtins":
                    func = vars(klass)[name]
                    found.append(getattr(func, "__func__", func))
                break
    best = None
    for func in found:
        try:
            params = list(inspect.signature(func).parameters.values())[1:]
        except (TypeError, ValueError):
            return func, None
        needed = sum(
            p.default is p.empty and p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in params
        )
        if best is None or needed > best[0]:
            best = (needed, func, params)
    return (best[1], best[2]) if best else (None, [])


def _builtin_args(cls: type):
    if issubclass(cls, UnicodeDecodeError):
        return ("utf-8", b"v", 0, 1, "v")
    if issubclass(cls, UnicodeEncodeError):
        return ("utf-8", "v", 0, 1, "v")
    if issubclass(cls, UnicodeTranslateError):
        return ("v", 0, 1, "v")
    group = getattr(sys.modules["builtins"], "BaseExceptionGroup", None)
    if group is not None and issubclass(cls, group):
        return ("v", [ValueError("v")])
    return ("value",)


def _pickles(value) -> bool:
    try:
        pickle.loads(pickle.dumps(value))
        return True
    except Exception:
        return False


def _value(param, hints, plan, keys):
    value = _guess(param, hints, plan, keys)
    return value if _pickles(value) else _stand_in(param.name)


def _as_received(exc, params, hints, again):
    """The exception as `again()` makes it with plain values where `exc.args` has made-up objects.

    With `super().__init__(response.message)` the class gets the message when it is unpickled, not
    a response. A made-up object would hide that: it has any attribute, and so has its message.
    """
    global _known
    known = {}
    try:
        known = _plain_parts(exc, params, hints)
    except Exception:  # the package's own classes are looked at, and may refuse
        pass
    if not known:
        return exc
    _known = known
    try:
        return again()
    except Exception:
        return exc
    finally:
        _known = {}


def _plain_parts(exc, params, hints) -> dict:
    """The plain values to put into `exc.args`: name of the argument -> {way: value}."""
    by_name = {p.name.lower(): p for p in params}
    known: dict = {}
    for value in BaseException.args.__get__(exc):
        way = value.__dict__.get("_way") if type(value) is StandIn else None
        if not way:
            continue
        name = value.__dict__["_root"].__dict__["_name"].lower()
        param = by_name.get(name)
        tp = hints.told().get(param.name) if param is not None else None
        for step in way:
            if step != "()":  # what a method returns stands for the method
                classes = _classes(tp)
                if classes and issubclass(classes[0], abc.Collection) and typing.get_args(tp):
                    tp = typing.get_args(tp)[-1]
                    if step == "[]":
                        continue
                    classes = _classes(tp)
                tp = _parts(classes[0]).get(step) if classes else None
        plain = _from_type(tp, name, ()) if tp is not None else None
        named = [step for step in way if step not in ("()", "[]")]
        if plain is None and named and named[-1] in _ALIKE:
            continue  # the parent of a node is a node, also when nobody wrote it down
        if _same_kind(tp):
            continue
        silent = way[-1] == "()" and (tp is None or tp is typing.Any)
        if silent and not (named and _TEXT.search(named[-1])):
            continue  # path.resolve() is a path, when.replace(...) a time
        if type(plain) is not StandIn:  # an object may well have what the class asks for
            plain = "value" if plain is None or not _pickles(plain) else plain
            known.setdefault(name, {})[way] = plain
    return known


def _attempt(cls, func, params, hints, plan, optional, given=None):
    """Call the class. If it raises KeyError for a missing keyword, add that and try again."""
    takes_kwargs = any(p.kind is p.VAR_KEYWORD for p in params)
    keys: list = []
    more = [v for p in params if p.kind is p.VAR_POSITIONAL for v in (given or {}).get(p.name, ())]
    while True:
        args, kwargs = [], {k: "v" for k in keys} if takes_kwargs else {}
        for p in params:
            if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) or (
                p.default is not p.empty and p.name not in optional
            ):
                continue
            value = given[p.name] if given and p.name in given else _value(p, hints, plan, keys)
            if p.kind is p.KEYWORD_ONLY or (
                p.default is not p.empty and p.kind is not p.POSITIONAL_ONLY and not more
            ):
                kwargs[p.name] = value
            else:
                args.append(value)
        args += more
        if (
            not args
            and any(p.kind is p.VAR_POSITIONAL for p in params)
            and not (takes_kwargs and keys)
            and plan != "bare"  # an argument with a default would get this one
        ):
            args = list(_builtin_args(cls))
        if takes_kwargs and given:
            named = {p.name for p in params}
            kwargs.update({k: v for k, v in given.items() if k not in named})
        try:
            return _make(cls, *args, **kwargs)
        except KeyError as err:
            key = err.args[0] if err.args else None
            if not isinstance(key, str) or key in keys or len(keys) > 20:
                raise
            keys.append(key)


def _hints(func) -> Hints:
    try:
        return Hints(func, typing.get_type_hints(func))
    except Exception:
        return Hints(func, _evaluated(func, vars(sys.modules.get(func.__module__, typing))))


def _evaluated(func, names: dict) -> dict:
    hints = {}
    try:
        written = dict(func.__annotations__)
    except Exception:  # none, or from Python 3.14 a name that is not there
        return hints
    for name, value in written.items():
        try:  # one unresolvable name must not hide the others
            hints[name] = eval(value, dict(names)) if isinstance(value, str) else value
        except Exception:
            pass
    return hints


def called(cls: type, how: str):
    """Build the class as in a call, or return None if it cannot be called like that.

    `how` is "called (..., code=404)": the arguments as in the source, with `...` for each value to
    make up. "by keyword" passes everything that is required by name.
    """
    func, params = _constructor(cls)
    if func is None or params is None:
        return None
    if how == "by keyword":
        needed = [
            p
            for p in params
            if p.default is p.empty and p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
        ]
        if all(p.kind is not p.POSITIONAL_OR_KEYWORD for p in needed):
            return None  # no other way than those of `_ways`
        args = [... for p in needed if p.kind is p.POSITIONAL_ONLY]
        kwargs = {p.name: ... for p in needed if p.kind is not p.POSITIONAL_ONLY}
    else:
        call = ast.parse("f" + how[len("called ") :], mode="eval").body
        args, kwargs = call.args, {k.arg: k.value for k in call.keywords}
    try:
        inspect.Signature(params).bind(*args, **kwargs)
    except (TypeError, ValueError):
        return None
    slots = [p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    rest = next((p for p in params if p.kind is p.VAR_POSITIONAL), None)
    named = {p.name: p for p in params if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)}
    hints = _hints(func)
    for plan in _PLANS:
        keys: list = []  # that a made-up dict has to have
        while len(keys) < 20:

            def fill(value, param, plan=plan, keys=keys):
                if value is ... or isinstance(value, ast.Constant) and value.value is ...:
                    return _value(param, hints, plan, keys)
                if isinstance(value, ast.Name):
                    return ...  # written as Ellipsis
                # Read again for each try, because the class may change a list.
                return ast.literal_eval(value) if isinstance(value, ast.AST) else value

            def again(fill=fill):
                return _make(
                    cls,
                    *[fill(v, slots[i] if i < len(slots) else rest) for i, v in enumerate(args)],
                    **{
                        k: fill(
                            v, named.get(k) or inspect.Parameter(k, inspect.Parameter.KEYWORD_ONLY)
                        )
                        for k, v in kwargs.items()
                    },
                )

            try:
                return _as_received(again(), params, hints, again)
            except KeyError as err:
                key = err.args[0] if err.args else None
                if not isinstance(key, str) or key in keys:
                    break
                keys.append(key)
                if how == "by keyword" and any(p.kind is p.VAR_KEYWORD for p in params):
                    kwargs.setdefault(key, "v")
            except Exception:
                break
    return None


def build(cls: type):
    """Yield (how, exc) for the ways to build it: "required", "optional", and as the package does."""
    error, count = None, 0
    try:
        for way in _ways(cls):
            count += 1
            yield way
    except Exception as err:
        error = err
    for how in CALLS.get(id(cls), ()):
        exc = called(cls, how)
        if exc is not None:
            count += 1
            yield how, exc
    if error is not None and not count:
        raise error


def _ways(cls: type):
    """("required", exc) and, if there are optional arguments, ("optional", exc)."""
    func, params = _constructor(cls)
    if params is None:  # compiled code without a signature
        for count in (1, 0, 2, 3, 4, 5, 6):
            for value in ("v", 7, StandIn()):
                try:
                    exc = _make(cls, *[value] * count)
                except Exception as err:
                    last = err
                    continue
                yield "required", exc
                return
        raise Unbuilt(f"no signature; {type(last).__name__}: {last}")
    if func is None:
        yield "required", cls(*_builtin_args(cls))
        return
    hints = _hints(func)

    def attempt(plan, optional):
        def again():
            return _attempt(cls, func, params, hints, plan, optional)

        return _as_received(again(), params, hints, again)

    first, plan = None, None
    errors = []
    for plan in _PLANS:
        try:
            first = attempt(plan, ())
            break
        except Exception as err:
            errors.append(f"{type(err).__name__}: {err}")
    if first is not None:
        yield "required", first
    names = [p.name for p in params if p.default is not p.empty]
    if names:
        for try_plan in [plan] if first is not None else _PLANS:
            try:
                yield "optional", attempt(try_plan, names)
                return
            except Exception:
                pass
        chosen, full = [], None
        for name in names[:12]:
            try:
                full = attempt(plan, [*chosen, name])
                chosen.append(name)
            except Exception:
                pass
        if full is not None:
            yield "optional", full
            return
    if (
        first is None
        and params
        and all(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in params)
    ):
        for args in (
            ("v", "v", 0),
            ("v", "v"),
            ("v", "v", "v"),
            ("v", 7),
        ):  # a parent class wants more than one
            try:
                first = _make(cls, *args)
            except Exception:
                first = None
                continue
            yield "required", first
            return
    if first is None:
        raise Unbuilt(errors[0][:200])
