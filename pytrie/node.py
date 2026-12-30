"""Trie nodes."""

from __future__ import annotations

from collections.abc import Hashable

from typing_extensions import sentinel

# Singleton sentinel for nodes without a value.
NULL = sentinel("NULL")


class Node[P: Hashable, V]:
    """A trie node.

    :ivar value: The value of the key ending at this node, or :const:`NULL` if
        no key ends here.
    :ivar children: A ``{key part: child node}`` dict.
    """

    __slots__ = ("children", "value")

    value: V | NULL
    children: dict[P, Node[P, V]]

    def __init__(self, value: V | NULL = NULL) -> None:
        self.value = value
        self.children = {}

    def __copy__(self) -> Node[P, V]:
        self_clone = Node(self.value)
        stack: list[tuple[Node[P, V], Node[P, V]]] = [(self, self_clone)]
        while stack:
            orig, clone = stack.pop()
            for key, orig_child in orig.children.items():
                clone_child = Node(orig_child.value)
                clone.children[key] = clone_child
                stack.append((orig_child, clone_child))
        return self_clone
