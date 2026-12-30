"""The base trie class."""

from __future__ import annotations

import copy
import operator as op
from collections.abc import (
    Callable,
    Hashable,
    Iterable,
    Iterator,
    Mapping,
    MutableMapping,
    Sequence,
)
from typing import TYPE_CHECKING, Any, ClassVar, Self, overload, override

from .node import NULL, Node
from .views import TrieItemsView, TrieKeysView, TrieValuesView

if TYPE_CHECKING:
    from _typeshed import SupportsKeysAndGetItem

    type Mappable[K, V] = SupportsKeysAndGetItem[K, V] | Iterable[tuple[K, V]]


class BaseTrie[P: Hashable, K: Sequence[Any], V](MutableMapping[K, V]):
    """Base trie class, generic in the key part, key and value types.

    Subclasses set :attr:`key_factory`; subclass it directly for a custom key type.
    As with regular dicts, keys are not necessarily returned sorted. Use
    :class:`SortedTrie` or :class:`SortedStringTrie` if sorting is required.
    """

    #: Callable for forming a key from its parts. Looked up on the class, so a
    #: plain function works without ``staticmethod``.
    key_factory: Callable[[list[P]], K]

    def __init__(self, other: Mappable[K, V] = (), /, **kwargs: V) -> None:
        """Create a new trie.

        Parameters are the same with ``dict()``.
        """
        self._root = Node()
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
    def longest_prefix(self, key: K) -> K: ...
    @overload
    def longest_prefix[T](self, key: K, default: T) -> K | T: ...
    def longest_prefix[T](self, key: K, default: T | NULL = NULL) -> K | T:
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
    def longest_prefix_value(self, key: K) -> V: ...
    @overload
    def longest_prefix_value[T](self, key: K, default: T) -> V | T: ...
    def longest_prefix_value[T](self, key: K, default: T | NULL = NULL) -> V | T:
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
    def longest_prefix_item(self, key: K) -> tuple[K, V]: ...
    @overload
    def longest_prefix_item[T](self, key: K, default: T) -> tuple[K, V] | T: ...
    def longest_prefix_item[T](
        self, key: K, default: T | NULL = NULL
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

    def iter_prefixes(self, key: K) -> Iterator[K]:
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

    def iter_prefix_values(self, key: K) -> Iterator[V]:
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

    def iter_prefix_items(self, key: K) -> Iterator[tuple[K, V]]:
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
    def keys(self, prefix: K | None = None) -> TrieKeysView[P, K, V]:
        """Return a live view of this trie's keys.

        :param prefix: If not None, include only the keys prefixed by ``prefix``.
        """
        return TrieKeysView(self, prefix)

    @override
    def values(self, prefix: K | None = None) -> TrieValuesView[P, K, V]:
        """Return a live view of this trie's values.

        :param prefix: If not None, include only the values associated with keys
            prefixed by ``prefix``.
        """
        return TrieValuesView(self, prefix)

    @override
    def items(self, prefix: K | None = None) -> TrieItemsView[P, K, V]:
        """Return a live view of this trie's items (``(key,value)`` tuples).

        :param prefix: If not None, include only the items associated with keys
            prefixed by ``prefix``.
        """
        return TrieItemsView(self, prefix)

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
        for key, value in self.items():
            other_value = get(key, NULL)
            # Identity first, like dict
            if other_value is not value and other_value != value:
                return False
        return True

    def __iter__(self) -> Iterator[K]:
        return iter(self.keys())

    def __reversed__(self) -> Iterator[K]:
        # The reverse of the depth-first order: a node's key comes after the keys
        # of its children, which come in reverse order
        key_factory = type(self).key_factory
        version = self._version
        stack: list[tuple[Node[P, V] | None, list[P]]] = [(self._root, [])]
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
        node = self._find_node(key)
        return node is not None and node.value is not NULL

    def __getitem__(self, key: K) -> V:
        node = self._find_node(key)
        if node is None or node.value is NULL:
            raise KeyError(key)
        return node.value

    def __setitem__(self, key: K, value: V) -> None:
        node = self._root
        for part in key:
            child = node.children.get(part)
            if child is None:
                child = node.children.setdefault(part, Node())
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

    def __ior__(self, other: Mappable[K, V]) -> Self:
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
        return self.__class__, (), state, None, iter(self.items())

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({dict(self.items())!r})"

    @staticmethod
    def _children(node: Node[P, V]) -> dict[P, Node[P, V]]:
        """Return the children of ``node``, ordered as iteration should visit them."""
        return node.children

    def _find_node(self, key: Iterable[P]) -> Node[P, V] | None:
        node = self._root
        for part in key:
            node = node.children.get(part)
            if node is None:
                break
        return node


class Sorted:
    """Mixin for tries that return their keys (and values/items) sorted."""

    @staticmethod
    def _children[P: Hashable, V](node: Node[P, V]) -> dict[P, Node[P, V]]:
        children = node.children
        if len(children) <= 1:  # most nodes: nothing to sort
            return children
        return dict(sorted(children.items(), key=op.itemgetter(0)))
