from typing import List, NewType, Union


class Node:
    text = ""


Key = NewType("Key", str)
Value = Union[str, int, Node]
Nodes = List[Node]
