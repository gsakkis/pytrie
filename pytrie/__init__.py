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
TrieKeysView(['all', 'allot', 'alloy', 'aloe'])
>>> t.items(prefix='an')
TrieItemsView([('an', 0), ('ant', 1)])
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

__all__ = ["BaseTrie", "SortedStringTrie", "SortedTrie", "StringTrie", "Trie"]

import copy
import itertools as it
import operator as op
from collections.abc import (
    Callable,
    Hashable,
    ItemsView,
    Iterable,
    Iterator,
    KeysView,
    Mapping,
    MappingView,
    MutableMapping,
    ValuesView,
)
from typing import TYPE_CHECKING, Any, ClassVar, Self, overload, override

from typing_extensions import sentinel

if TYPE_CHECKING:
    from _typeshed import SupportsKeysAndGetItem


# Singleton sentinel for nodes without a value.
NULL = sentinel("NULL")


class _Node[P: Hashable, V]:
    """A trie node.

    :ivar value: The value of the key ending at this node, or :const:`NULL` if
        no key ends here.
    :ivar children: A ``{key part: child node}`` dict.
    """

    __slots__ = ("children", "value")

    value: V | NULL
    children: dict[P, _Node[P, V]]

    def __init__(self, value: V | NULL = NULL) -> None:
        self.value = value
        self.children = {}

    def __copy__(self) -> _Node[P, V]:
        self_clone = _Node(self.value)
        stack: list[tuple[_Node[P, V], _Node[P, V]]] = [(self, self_clone)]
        while stack:
            orig, clone = stack.pop()
            for key, orig_child in orig.children.items():
                clone_child = _Node(orig_child.value)
                clone.children[key] = clone_child
                stack.append((orig_child, clone_child))
        return self_clone


class TrieMappingView[P: Hashable, K: Iterable[Any], V, T](MappingView, Iterable[T]):
    """Base of the live views of the items whose keys start with a prefix."""

    __slots__ = ("_prefix",)
    _mapping: BaseTrie[P, K, V]

    def __init__(self, trie: BaseTrie[P, K, V], prefix: Iterable[P] | None) -> None:
        super().__init__(trie)
        self._prefix = tuple(prefix or ())

    @override
    def __len__(self) -> int:
        if not self._prefix:
            return len(self._mapping)

        # Count the values under the prefix node directly: unlike iteration, this
        # needs no keys, no sorting and no change detection
        count = 0
        node = self._mapping._find(self._prefix)  # noqa: SLF001
        if node is not None:
            stack = [node]
            while stack:
                node = stack.pop()
                if node.value is not NULL:
                    count += 1
                stack.extend(node.children.values())
        return count

    @override
    def __repr__(self) -> str:
        return f"{type(self).__name__}({list(self)!r})"

    def _has_prefix(self, key: object) -> bool:
        if not isinstance(key, Iterable):
            return False
        return tuple(it.islice(key, len(self._prefix))) == self._prefix


class TrieKeysView[P: Hashable, K: Iterable[Any], V](
    TrieMappingView[P, K, V, K], KeysView[K]
):
    """A live view of a trie's keys that start with a prefix."""

    __slots__ = ()

    @override
    def __iter__(self) -> Iterator[K]:
        return self._mapping.iterkeys(self._prefix)

    @override
    def __contains__(self, key: object) -> bool:
        return self._has_prefix(key) and key in self._mapping


class TrieValuesView[P: Hashable, K: Iterable[Any], V](
    TrieMappingView[P, K, V, V], ValuesView[V]
):
    """A live view of a trie's values whose keys start with a prefix."""

    __slots__ = ()

    @override
    def __iter__(self) -> Iterator[V]:
        return self._mapping.itervalues(self._prefix)

    @override
    def __contains__(self, value: object) -> bool:
        return any(v is value or v == value for v in self)


class TrieItemsView[P: Hashable, K: Iterable[Any], V](
    TrieMappingView[P, K, V, tuple[K, V]], ItemsView[K, V]
):
    """A live view of a trie's items whose keys start with a prefix."""

    __slots__ = ()

    @override
    def __iter__(self) -> Iterator[tuple[K, V]]:
        return self._mapping.iteritems(self._prefix)

    @override
    def __contains__(self, item: object) -> bool:
        if not isinstance(item, tuple) or len(item) != 2:  # noqa: PLR2004
            return False
        key, value = item
        if not self._has_prefix(key):
            return False
        try:
            trie_value = self._mapping[key]
        except KeyError:
            return False
        return trie_value is value or trie_value == value


class BaseTrie[P: Hashable, K: Iterable[Any], V](MutableMapping[K, V]):
    """Base trie class, generic in the key part, key and value types.

    Subclasses set :attr:`key_factory`; subclass it directly for a custom key type.
    As with regular dicts, keys are not necessarily returned sorted. Use
    :class:`SortedTrie` or :class:`SortedStringTrie` if sorting is required.
    """

    #: Callable for forming a key from its parts. Looked up on the class, so a
    #: plain function works without ``staticmethod``.
    key_factory: Callable[[list[P]], K]

    def __init__(
        self,
        other: SupportsKeysAndGetItem[K, V] | Iterable[tuple[K, V]] = (),
        /,
        **kwargs: V,
    ) -> None:
        """Create a new trie.

        Parameters are the same with ``dict()``.
        """
        self._root = _Node()
        # Incremented when a key is added/removed so that iterators can detect changes
        self._version = 0
        self._len = 0
        self.update(other, **kwargs)

    @overload
    @classmethod
    def fromkeys(cls, iterable: Iterable[K]) -> BaseTrie[P, K, Any | None]: ...
    @overload
    @classmethod
    def fromkeys(cls, iterable: Iterable[K], value: V) -> BaseTrie[P, K, V]: ...
    @classmethod
    def fromkeys(cls, iterable: Iterable[K], value: Any = None) -> BaseTrie[P, K, Any]:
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
    def longest_prefix[T](self, key: Iterable[P], default: T) -> K | T: ...
    def longest_prefix[T](self, key: Iterable[P], default: T | NULL = NULL) -> K | T:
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
    def longest_prefix_value[T](self, key: Iterable[P], default: T) -> V | T: ...
    def longest_prefix_value[T](
        self, key: Iterable[P], default: T | NULL = NULL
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
        if longest_prefix_value is not NULL:
            return longest_prefix_value
        if default is not NULL:
            return default
        raise KeyError(key)

    @overload
    def longest_prefix_item(self, key: Iterable[P]) -> tuple[K, V]: ...
    @overload
    def longest_prefix_item[T](
        self, key: Iterable[P], default: T
    ) -> tuple[K, V] | T: ...
    def longest_prefix_item[T](
        self, key: Iterable[P], default: T | NULL = NULL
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
        if longest_prefix_value is not NULL:
            del prefix[max_non_null_index + 1 :]
            return type(self).key_factory(prefix), longest_prefix_value
        if default is not NULL:
            return default
        raise KeyError(key)

    def iter_prefixes(self, key: Iterable[P]) -> Iterator[K]:
        """
        Return an iterator over the keys of this trie that are prefixes of
        ``key``.
        """
        key_factory = type(self).key_factory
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
        key_factory = type(self).key_factory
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
    def keys(self, prefix: Iterable[P] | None = None) -> TrieKeysView[P, K, V]:
        """Return a live view of this trie's keys.

        :param prefix: If not None, include only the keys prefixed by ``prefix``.
        """
        return TrieKeysView(self, prefix)

    @override
    def values(self, prefix: Iterable[P] | None = None) -> TrieValuesView[P, K, V]:
        """Return a live view of this trie's values.

        :param prefix: If not None, include only the values associated with keys
            prefixed by ``prefix``.
        """
        return TrieValuesView(self, prefix)

    @override
    def items(self, prefix: Iterable[P] | None = None) -> TrieItemsView[P, K, V]:
        """Return a live view of this trie's items (``(key,value)`` tuples).

        :param prefix: If not None, include only the items associated with keys
            prefixed by ``prefix``.
        """
        return TrieItemsView(self, prefix)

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
                node = _Node()

        version = self._version
        stack = [node]
        while stack:
            node = stack.pop()
            if node.value is not NULL:
                yield node.value
                if self._version != version:
                    raise RuntimeError("trie keys changed during iteration")
            stack.extend(reversed(self._children(node).values()))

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
                node = _Node()
                break

        key_factory = type(self).key_factory
        version = self._version
        stack = [(node, parts)]
        while stack:
            node, parts = stack.pop()
            if node.value is not NULL:
                yield key_factory(parts), node.value
                if self._version != version:
                    raise RuntimeError("trie keys changed during iteration")
            for part, child in reversed(self._children(node).items()):
                stack.append((child, [*parts, part]))

    # ----- original mapping API methods ----------------------------------------

    def __len__(self) -> int:
        return self._len

    __hash__: ClassVar[None] = None  # mutable, like dict

    @override
    def __eq__(self, other: object) -> bool:
        # Look up each item in other instead of copying both sides into dicts
        # like Mapping.__eq__ does
        if not isinstance(other, Mapping):
            return NotImplemented
        if len(self) != len(other):
            return False
        # With equal lengths, finding every item of self in other means other has
        # no other keys, so one direction is enough (as in dict.__eq__)
        get = other.get
        for key, value in self.iteritems():
            other_value = get(key, NULL)
            # Identity first, like dict
            if other_value is not value and other_value != value:
                return False
        return True

    def __iter__(self) -> Iterator[K]:
        return self.iterkeys()

    def __reversed__(self) -> Iterator[K]:
        # The reverse of the depth-first order: a node's key comes after the keys
        # of its children, which come in reverse order
        key_factory = type(self).key_factory
        version = self._version
        stack: list[tuple[_Node[P, V] | None, list[P]]] = [(self._root, [])]
        while stack:
            node, parts = stack.pop()
            if node is None:
                yield key_factory(parts)
                if self._version != version:
                    raise RuntimeError("trie keys changed during iteration")
            else:
                if node.value is not NULL:
                    stack.append((None, parts))  # yield this key after the children
                for part, child in self._children(node).items():
                    stack.append((child, [*parts, part]))

    @override
    def __contains__(self, key: object) -> bool:
        if not isinstance(key, Iterable):
            return False
        node = self._find(key)
        return node is not None and node.value is not NULL

    def __getitem__(self, key: K) -> V:
        node = self._find(key)
        if node is None or node.value is NULL:
            raise KeyError(key)
        return node.value

    def __setitem__(self, key: K, value: V) -> None:
        node = self._root
        for part in key:
            child = node.children.get(part)
            if child is None:
                child = node.children.setdefault(part, _Node())
            node = child
        if node.value is NULL:
            self._version += 1
            self._len += 1
        node.value = value

    def __delitem__(self, key: K) -> None:
        nodes_parts = []
        node = self._root
        for part in key:
            nodes_parts.append((node, part))
            node = node.children.get(part)
            if node is None:
                break
        if node is None or node.value is NULL:
            raise KeyError(key)
        self._version += 1
        self._len -= 1
        node.value = NULL
        while node.value is NULL and not node.children and nodes_parts:
            node, part = nodes_parts.pop()
            del node.children[part]

    @override
    def clear(self) -> None:
        self._version += 1
        self._len = 0
        self._root.value = NULL
        self._root.children.clear()

    def copy(self) -> Self:
        cls = self.__class__
        clone = cls.__new__(cls)
        clone.__dict__.update(self.__dict__)
        clone._root = copy.copy(self._root)  # noqa: SLF001
        return clone

    def __or__(self, other: Mapping[K, V]) -> Self:
        if not isinstance(other, Mapping):
            return NotImplemented
        clone = self.copy()
        clone.update(other)
        return clone

    def __ror__(self, other: Mapping[K, V]) -> Self:
        if not isinstance(other, Mapping):
            return NotImplemented
        clone = type(self)(other)
        clone.update(self)
        return clone

    def __ior__(
        self, other: SupportsKeysAndGetItem[K, V] | Iterable[tuple[K, V]]
    ) -> Self:
        self.update(other)
        return self

    def __copy__(self) -> Self:
        return self.copy()

    def __reduce__(
        self,
    ) -> tuple[type[Self], tuple[()], dict[str, object], None, Iterator[tuple[K, V]]]:
        state = self.__dict__.copy()
        del state["_root"], state["_version"], state["_len"]
        # see https://peps.python.org/pep-0307/#extended-reduce-api
        return self.__class__, (), state, None, self.iteritems()

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({dict(self.iteritems())!r})"

    @staticmethod
    def _children(node: _Node[P, V]) -> dict[P, _Node[P, V]]:
        """Return the children of ``node``, ordered as iteration should visit them."""
        return node.children

    def _find(self, key: Iterable[P]) -> _Node[P, V] | None:
        node = self._root
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
        return node


class Trie[P: Hashable, V](BaseTrie[P, tuple[P, ...], V]):
    """A trie whose keys are tuples of their parts."""

    key_factory = tuple


class StringTrie[V](BaseTrie[str, str, V]):
    """A trie whose keys are strings."""

    key_factory = "".join


class _Sorted:
    """Mixin for tries that return their keys (and values/items) sorted."""

    @staticmethod
    def _children[P: Hashable, V](node: _Node[P, V]) -> dict[P, _Node[P, V]]:
        children = node.children
        if len(children) <= 1:  # most nodes: nothing to sort
            return children
        return dict(sorted(children.items(), key=op.itemgetter(0)))


class SortedTrie[P: Hashable, V](_Sorted, Trie[P, V]):
    """A :class:`Trie` that returns its keys (and associated values/items) sorted."""


class SortedStringTrie[V](_Sorted, StringTrie[V]):
    """
    A :class:`StringTrie` that returns its keys (and associated values/items) sorted.
    """
