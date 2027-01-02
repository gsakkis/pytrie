"""
:mod:`pytrie` is a pure Python implementation of the
`trie <http://en.wikipedia.org/wiki/Trie>`_ (prefix tree) data structure.

A *trie* is a tree data structure that is used to store a mapping where the keys
are sequences, usually strings over an alphabet. In addition to implementing the
mapping interface, tries facilitate finding the items for a given prefix, and
vice versa, finding the items whose keys are prefixes of a given key ``K``. As a
common special case, finding the longest-prefix item is also supported.

Algorithmically, tries are more efficient than binary search trees (BSTs) both
in lookup time and memory when they contain many keys sharing relatively few
prefixes. Unlike hash tables, trie keys don't need to be hashable. In the
current implementation, a key can be any finite iterable with hashable elements.

Usage
-----
>>> from pytrie import SortedStringTrie as Trie
>>> t = Trie(an=0, ant=1, all=2, allot=3, alloy=4, aloe=5, are=6, be=7)
>>> t  # doctest: +NORMALIZE_WHITESPACE
SortedStringTrie({'all': 2, 'allot': 3, 'alloy': 4, 'aloe': 5,
                  'an': 0, 'ant': 1, 'are': 6, 'be': 7})
>>> t.keys(prefix='al')
['all', 'allot', 'alloy', 'aloe']
>>> t.items(prefix='an')
[('an', 0), ('ant', 1)]
>>> t.longest_prefix('antonym')
'ant'
>>> t.longest_prefix_item('allstar')
('all', 2)
>>> t.longest_prefix_value('area', default='N/A')
6
>>> t.longest_prefix('alsa')
Traceback (most recent call last):
    ...
KeyError: 'alsa'
>>> t.longest_prefix_value('alsa', default=-1)
-1
>>> list(t.iter_prefixes('allotment'))
['all', 'allot']
>>> list(t.iter_prefix_items('antonym'))
[('an', 0), ('ant', 1)]
"""

from __future__ import annotations

__all__ = ["Node", "SortedStringTrie", "SortedTrie", "StringTrie", "Trie"]

import threading
from collections.abc import Callable, Hashable, Iterable, Iterator, MutableMapping
from copy import copy
from enum import Enum
from typing import TYPE_CHECKING, Any, Generic, TypeVar, overload

import sortedcontainers

if TYPE_CHECKING:
    from _typeshed import SupportsKeysAndGetItem
    from typing_extensions import Self, override
else:
    # No-op at runtime, so typing_extensions is not a runtime dependency.
    def override(method: object) -> object:
        return method


class NullType(Enum):
    NULL = "NULL"


# Singleton sentinel - works with pickling, including pickles made when NULL was a
# class: they reference it by name.
NULL = NullType.NULL

P = TypeVar("P", bound=Hashable)  # key part
V = TypeVar("V")  # value


class Node(Generic[P, V]):
    """Trie node class.

    Subclasses may extend it to replace :attr:`ChildrenFactory` with a different
    mapping class (e.g. `sorteddict <http://pypi.python.org/pypi/sorteddict/>`_)

    :ivar value: The value of the key corresponding to this node or
        :const:`NULL` if there is no such key.
    :ivar children: A ``{key-part : child-node}`` mapping.
    """

    __slots__ = ("children", "value")

    value: V | NullType
    children: dict[P, Node[P, V]]

    #: A callable for creating a new :attr:`children` mapping.
    ChildrenFactory: Callable[[], dict[P, Node[P, V]]] = dict

    def __init__(self, value: V | NullType = NULL) -> None:
        self.value = value
        self.children = self.ChildrenFactory()

    def __len__(self) -> int:
        """Return the number of keys in the subtree rooted at this node."""
        n = 0
        stack: list[Node[P, V]] = [self]
        while stack:
            node = stack.pop()
            n += int(node.value is not NULL)
            stack.extend(node.children.values())
        return n

    def __repr__(self) -> str:
        value = "NULL" if self.value is NULL else repr(self.value)
        return f"({value}, {dict(self.children)!r})"

    def __copy__(self) -> Self:
        self_clone = self.__class__(self.value)
        stack: list[tuple[Node[P, V], Node[P, V]]] = [(self, self_clone)]
        while stack:
            orig, clone = stack.pop()
            for key, orig_child in orig.children.items():
                clone_child = orig_child.__class__(orig_child.value)
                clone.children[key] = clone_child
                stack.append((orig_child, clone_child))
        return self_clone

    def __getstate__(self) -> tuple[V | NullType, dict[P, Node[P, V]]]:
        return self.value, self.children

    def __setstate__(self, state: tuple[V | NullType, dict[P, Node[P, V]]]) -> None:
        self.value, self.children = state


K = TypeVar("K", bound=Iterable[Any])  # key
T = TypeVar("T")  # default


class Trie(MutableMapping[K, V], Generic[P, K, V]):
    """Base trie class.

    As with regular dicts, keys are not necessarily returned sorted. Use
    :class:`SortedTrie` if sorting is required.
    """

    #: Callable for forming a key from its parts.
    KeyFactory: Callable[[list[P]], K] = tuple  # pyrefly: ignore[bad-assignment]

    #: Callable for creating new trie nodes.
    NodeFactory = Node

    def __init__(
        self,
        other: SupportsKeysAndGetItem[K, V] | Iterable[tuple[K, V]] = (),
        /,
        **kwargs: V,
    ) -> None:
        """Create a new trie.

        Parameters are the same with ``dict()``.
        """
        self._root = self.NodeFactory()
        # Incremented when a key is added/removed so that iterators can detect changes
        self._version = 0
        self._len = 0
        self._lock = threading.Lock()
        self.update(other, **kwargs)

    @classmethod
    def fromkeys(cls, iterable: Iterable[K], value: V = None) -> Self:
        """
        Create a new trie with keys from ``iterable`` and values set to
        ``value``.

        Parameters are the same with ``dict.fromkeys()``.
        """
        trie = cls()
        for key in iterable:
            trie[key] = value
        return trie

    # ----- trie-specific methods -----------------------------------------------

    @overload
    def longest_prefix(self, key: Iterable[P]) -> K: ...
    @overload
    def longest_prefix(self, key: Iterable[P], default: T) -> K | T: ...
    def longest_prefix(self, key: Iterable[P], default: T | NullType = NULL) -> K | T:
        """Return the longest key in this trie that is a prefix of ``key``.

        If the trie doesn't contain any prefix of ``key``:
          - if ``default`` is given, return it
          - otherwise raise ``KeyError``
        """
        try:
            return self.longest_prefix_item(key)[0]
        except KeyError:
            if default is not NULL:
                return default
            raise

    @overload
    def longest_prefix_value(self, key: Iterable[P]) -> V: ...
    @overload
    def longest_prefix_value(self, key: Iterable[P], default: T) -> V | T: ...
    def longest_prefix_value(
        self, key: Iterable[P], default: T | NullType = NULL
    ) -> V | T:
        """Return the value associated with the longest key in this trie that is
        a prefix of ``key``.

        If the trie doesn't contain any prefix of ``key``:
          - if ``default`` is given, return it
          - otherwise raise ``KeyError``
        """
        node = self._root
        longest_prefix_value = node.value
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
            value = node.value
            if value is not NULL:
                longest_prefix_value = value
        # NullType.NULL, not NULL: pyrefly 1.5.3 widens NULL after a loop with break.
        if longest_prefix_value is not NullType.NULL:
            return longest_prefix_value
        if default is not NullType.NULL:
            return default
        raise KeyError(key)

    @overload
    def longest_prefix_item(self, key: Iterable[P]) -> tuple[K, V]: ...
    @overload
    def longest_prefix_item(self, key: Iterable[P], default: T) -> tuple[K, V] | T: ...
    def longest_prefix_item(
        self, key: Iterable[P], default: T | NullType = NULL
    ) -> tuple[K, V] | T:
        """Return the item (``(key,value)`` tuple) associated with the longest
        key in this trie that is a prefix of ``key``.

        If the trie doesn't contain any prefix of ``key``:
          - if ``default`` is given, return it
          - otherwise raise ``KeyError``
        """
        prefix = []
        node = self._root
        longest_prefix_value = node.value
        max_non_null_index = -1
        for i, part in enumerate(key):
            node = node.children.get(part)
            if node is None:
                break
            prefix.append(part)
            value = node.value
            if value is not NULL:
                longest_prefix_value = value
                max_non_null_index = i
        # NullType.NULL, not NULL: pyrefly 1.5.3 widens NULL after a loop with break.
        if longest_prefix_value is not NullType.NULL:
            del prefix[max_non_null_index + 1 :]
            return self.KeyFactory(prefix), longest_prefix_value
        if default is not NullType.NULL:
            return default
        raise KeyError(key)

    def iter_prefixes(self, key: Iterable[P]) -> Iterator[K]:
        """
        Return an iterator over the keys of this trie that are prefixes of
        ``key``.
        """
        key_factory = self.KeyFactory
        node = self._root
        if node.value is not NULL:
            yield key_factory([])
        prefix = []
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
            prefix.append(part)
            if node.value is not NULL:
                yield key_factory(prefix)

    def iter_prefix_values(self, key: Iterable[P]) -> Iterator[V]:
        """Return an iterator over the values of this trie that are associated
        with keys that are prefixes of ``key``.
        """
        node = self._root
        if node.value is not NULL:
            yield node.value
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
            if node.value is not NULL:
                yield node.value

    def iter_prefix_items(self, key: Iterable[P]) -> Iterator[tuple[K, V]]:
        """Return an iterator over the items (``(key,value)`` tuples) of this
        trie that are associated with keys that are prefixes of ``key``.
        """
        key_factory = self.KeyFactory
        node = self._root
        if node.value is not NULL:
            yield (key_factory([]), node.value)
        prefix = []
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
            prefix.append(part)
            if node.value is not NULL:
                yield (key_factory(prefix), node.value)

    # ----- extended mapping API methods ----------------------------------------

    @override
    def keys(self, prefix: Iterable[P] | None = None) -> list[K]:  # pyrefly: ignore[bad-override]
        """Return a list of this trie's keys.

        :param prefix: If not None, return only the keys prefixed by ``prefix``.
        """
        return list(self.iterkeys(prefix))

    @override
    def values(self, prefix: Iterable[P] | None = None) -> list[V]:  # pyrefly: ignore[bad-override]
        """Return a list of this trie's values.

        :param prefix: If not None, return only the values associated with keys
            prefixed by ``prefix``.
        """
        return list(self.itervalues(prefix))

    @override
    def items(self, prefix: Iterable[P] | None = None) -> list[tuple[K, V]]:  # pyrefly: ignore[bad-override]
        """Return a list of this trie's items (``(key,value)`` tuples).

        :param prefix: If not None, return only the items associated with keys
            prefixed by ``prefix``.
        """
        return list(self.iteritems(prefix))

    def iterkeys(self, prefix: Iterable[P] | None = None) -> Iterator[K]:
        """Return an iterator over this trie's keys.

        :param prefix: If not None, yield only the keys prefixed by ``prefix``.
        """
        return (key for key, value in self.iteritems(prefix))

    def itervalues(self, prefix: Iterable[P] | None = None) -> Iterator[V]:
        """Return an iterator over this trie's values.

        :param prefix: If not None, yield only the values associated with keys
            prefixed by ``prefix``.
        """
        if prefix is None:
            node = self._root
        else:
            node = self._find(prefix)
            if node is None:
                node = self.NodeFactory()

        version = self._version
        stack = [node]
        while stack:
            node = stack.pop()
            if node.value is not NULL:
                yield node.value
                if self._version != version:
                    raise RuntimeError("trie keys changed during iteration")
            stack.extend(reversed(node.children.values()))

    def iteritems(self, prefix: Iterable[P] | None = None) -> Iterator[tuple[K, V]]:
        """Return an iterator over this trie's items (``(key,value)`` tuples).

        :param prefix: If not None, yield only the items associated with keys
            prefixed by ``prefix``.
        """
        parts = []
        node = self._root
        for part in prefix or ():
            parts.append(part)
            node = node.children.get(part)
            if node is None:
                node = self.NodeFactory()
                break

        key_factory = self.KeyFactory
        version = self._version
        stack = [(node, parts)]
        while stack:
            node, parts = stack.pop()
            if node.value is not NULL:
                yield key_factory(parts), node.value
                if self._version != version:
                    raise RuntimeError("trie keys changed during iteration")
            for part, child in reversed(node.children.items()):
                stack.append((child, [*parts, part]))

    # ----- original mapping API methods ----------------------------------------

    def __len__(self) -> int:
        return self._len

    def __iter__(self) -> Iterator[K]:
        return self.iterkeys()

    @override
    def __contains__(self, key: K) -> bool:  # pyrefly: ignore[bad-override]
        node = self._find(key)
        return node is not None and node.value is not NULL

    def __getitem__(self, key: K) -> V:
        node = self._find(key)
        if node is None or node.value is NULL:
            raise KeyError(key)
        return node.value

    def __setitem__(self, key: K, value: V) -> None:
        node = self._root
        factory = self.NodeFactory
        with self._lock:
            for part in key:
                child = node.children.get(part)
                if child is None:
                    child = node.children.setdefault(part, factory())
                node = child
            if node.value is NULL:
                self._version += 1
                self._len += 1
            node.value = value

    def __delitem__(self, key: K) -> None:
        nodes_parts = []
        node = self._root
        with self._lock:
            for part in key:
                nodes_parts.append((node, part))
                node = node.children.get(part)
                if node is None:
                    raise KeyError(key)
            if node.value is NULL:
                raise KeyError(key)
            self._version += 1
            self._len -= 1
            node.value = NULL
            while node.value is NULL and not node.children and nodes_parts:
                node, part = nodes_parts.pop()
                del node.children[part]

    @override
    def clear(self) -> None:
        with self._lock:
            self._version += 1
            self._len = 0
            self._root.value = NULL
            self._root.children.clear()

    def copy(self) -> Self:
        cls = self.__class__
        clone = cls.__new__(cls)
        clone.__dict__.update(self.__dict__)
        clone._root = copy(self._root)  # noqa: SLF001
        clone._lock = threading.Lock()  # noqa: SLF001
        return clone

    def __copy__(self) -> Self:
        return self.copy()

    def __reduce__(
        self,
    ) -> tuple[type[Self], tuple[()], dict[str, object], None, Iterator[tuple[K, V]]]:
        state = self.__dict__.copy()
        del state["_root"], state["_version"], state["_len"], state["_lock"]
        # see https://peps.python.org/pep-0307/#extended-reduce-api
        return self.__class__, (), state, None, self.iteritems()

    def __setstate__(self, state: dict[str, object]) -> None:
        self.__dict__.update(state)
        # Missing when loading 0.4.0 pickles, which don't call __init__.
        if not hasattr(self, "_version"):
            self._version = 0
        if not hasattr(self, "_len"):
            self._len = len(self._root)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({dict(self.iteritems())!r})"

    def _find(self, key: Iterable[P]) -> Node[P, V] | None:
        node = self._root
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
        return node


class StringTrie(Trie[str, str, V]):
    """A more appropriate for string keys :class:`Trie`."""

    KeyFactory = "".join


class _SortedNode(Node[P, V]):
    __slots__ = ()

    ChildrenFactory = sortedcontainers.SortedDict


class SortedTrie(Trie[P, K, V]):
    """
    A :class:`Trie` that returns its keys (and associated values/items) sorted.
    """

    NodeFactory = _SortedNode


class SortedStringTrie(SortedTrie[str, str, V], StringTrie[V]):
    """
    A :class:`Trie` that is both a :class:`StringTrie` and a :class:`SortedTrie`
    """
