"""The base trie class."""

from __future__ import annotations

import copy
from collections.abc import (
    Callable,
    Hashable,
    Iterable,
    Iterator,
    Mapping,
    MutableMapping,
)
from typing import TYPE_CHECKING, Any, ClassVar, Self, overload, override

from .node import NULL, Node
from .views import TrieItemsView, TrieKeysView, TrieValuesView

if TYPE_CHECKING:
    from _typeshed import SupportsKeysAndGetItem

    type Mappable[K, V] = SupportsKeysAndGetItem[K, V] | Iterable[tuple[K, V]]


class BaseTrie[P: Hashable, K, V](MutableMapping[K, V]):
    """Base trie class, generic in the key part, key and value types.

    Subclasses set :attr:`key_from_parts` and :attr:`parts_from_key`; subclass it
    directly for a custom key type.
    As with regular dicts, keys are not necessarily returned sorted; set
    :attr:`sorted` if sorting is required.
    """

    #: Callable that forms a key from its parts. A plain function works without
    #: ``staticmethod``: subclasses wrap it in one.
    key_from_parts: Callable[[Iterable[P]], K]

    #: Callable that splits a key into its parts, the inverse of
    #: :attr:`key_from_parts`. Wrapped in ``staticmethod`` like it.
    parts_from_key: Callable[[K], Iterable[P]]

    #: Whether keys (and values/items) are returned sorted, at some cost in speed.
    #: Set it on a trie, or on a subclass for all its tries.
    sorted: bool = False

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        # Plain functions would bind as methods: make them static
        for name in ("key_from_parts", "parts_from_key"):
            func = cls.__dict__.get(name)
            if func is not None and not isinstance(func, (staticmethod, classmethod)):
                setattr(cls, name, staticmethod(func))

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
        for part in self.parts_from_key(key):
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
        for i, part in enumerate(self.parts_from_key(key)):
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
            return self.key_from_parts(prefix), longest_prefix_value
        if default is not NULL:
            return default
        raise KeyError(key)

    def iter_prefixes(self, key: K) -> Iterator[K]:
        """
        Return an iterator over the keys of this trie that are prefixes of
        ``key``.
        """
        node = self._root
        if node.value is not NULL:
            yield self.key_from_parts([])
        prefix = []
        for part in self.parts_from_key(key):
            node = node.children.get(part)
            if node is None:
                break
            prefix.append(part)
            if node.value is not NULL:
                yield self.key_from_parts(prefix)

    def iter_prefix_values(self, key: K) -> Iterator[V]:
        """Return an iterator over the values of this trie that are associated
        with keys that are prefixes of ``key``.
        """
        node = self._root
        if node.value is not NULL:
            yield node.value
        for part in self.parts_from_key(key):
            node = node.children.get(part)
            if node is None:
                break
            if node.value is not NULL:
                yield node.value

    def iter_prefix_items(self, key: K) -> Iterator[tuple[K, V]]:
        """Return an iterator over the items (``(key,value)`` tuples) of this
        trie that are associated with keys that are prefixes of ``key``.
        """
        node = self._root
        if node.value is not NULL:
            yield (self.key_from_parts([]), node.value)
        prefix = []
        for part in self.parts_from_key(key):
            node = node.children.get(part)
            if node is None:
                break
            prefix.append(part)
            if node.value is not NULL:
                yield (self.key_from_parts(prefix), node.value)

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
            try:
                other_value = get(key, NULL)
            except TypeError:  # an unhashable key can't be in a hash-based mapping
                return False
            # Identity first, like dict
            if other_value is not value and other_value != value:
                return False
        return True

    def __iter__(self) -> Iterator[K]:
        return iter(self.keys())

    def __reversed__(self) -> Iterator[K]:
        # The reverse of the depth-first order: a node's key comes after the keys
        # of its children, which come in reverse order
        key_from_parts = self.key_from_parts
        version = self._version
        sort = self.sorted
        stack: list[tuple[Node[P, V] | None, list[P]]] = [(self._root, [])]
        while stack:
            node, parts = stack.pop()
            if node is None:
                yield key_from_parts(parts)
                if self._version != version:
                    raise RuntimeError("trie keys changed during iteration")
            else:
                if node.value is not NULL:
                    stack.append((None, parts))  # yield this key after the children
                for part, child in node.iter_children(sort):
                    stack.append((child, [*parts, part]))

    @override
    def __contains__(self, key: object) -> bool:
        # Like dict, a key that can't be processed raises instead of returning False
        node = self._find_node(self.parts_from_key(key))  # pyrefly: ignore[bad-argument-type]
        return node is not None and node.value is not NULL

    def __getitem__(self, key: K) -> V:
        node = self._find_node(self.parts_from_key(key))
        if node is None or node.value is NULL:
            raise KeyError(key)
        return node.value

    def __setitem__(self, key: K, value: V) -> None:
        node = self._root
        for part in self.parts_from_key(key):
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
        for part in self.parts_from_key(key):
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
        clone.sorted = self.sorted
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
        # Not dict(self.items()): keys don't have to be hashable
        items = ", ".join(f"{key!r}: {value!r}" for key, value in self.items())
        return f"{self.__class__.__name__}({{{items}}})"

    def _find_node(self, parts: Iterable[P]) -> Node[P, V] | None:
        node = self._root
        for part in parts:
            node = node.children.get(part)
            if node is None:
                break
        return node
