import a_library_that_nobody_has

from . import InFailed


def fail():
    raise InFailed(a_library_that_nobody_has.node)
