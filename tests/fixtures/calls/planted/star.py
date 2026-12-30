"""Names that come through star imports."""
from .helpers import *
from .shadow import *


def second() -> int:                        # the star import of helpers brings a "second" as well
    return 3


def through_star() -> None:
    helper()                                # helpers.helper, through the star import
    second()                                # not tied: bound here and brought in by a star import
    print("planted.shadow.print")           # shadow.print, through the star import; not the builtin
    len("the builtin")                      # outside: no star import has a len
