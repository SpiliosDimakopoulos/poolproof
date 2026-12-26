from typing import List, NewType, Union


class Node:
    text = ""


Absent = None  # the fast one, where it could be built
Key = NewType("Key", str)
Value = Union[str, int, Node]
Nodes = List[Node]
