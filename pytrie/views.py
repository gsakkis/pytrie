"""Live views of the keys, values and items of a trie."""

from __future__ import annotations

import itertools as it
from collections.abc import (
    Hashable,
    ItemsView,
    Iterable,
    Iterator,
    KeysView,
    MappingView,
    ValuesView,
)
from typing import TYPE_CHECKING, Literal, overload, override

from .node import NULL, Node

if TYPE_CHECKING:
    from .base import BaseTrie


class TrieMappingView[P: Hashable, K, V, T](MappingView, Iterable[T]):
    """Base of the live views of the items whose keys start with a prefix."""

    __slots__ = ("_prefix",)
    _mapping: BaseTrie[P, K, V]
    _prefix: tuple[P, ...]

    def __init__(self, trie: BaseTrie[P, K, V], prefix: K | None) -> None:
        super().__init__(trie)
        if prefix is None:
            self._prefix = ()
        else:
            parts_from_key = type(trie).parts_from_key  # pyrefly: ignore[missing-attribute]
            self._prefix = tuple(parts_from_key(prefix))

    @override
    def __len__(self) -> int:
        if not self._prefix:
            return len(self._mapping)

        # Count the values under the prefix node directly: unlike iteration, this
        # needs no keys, no sorting and no change detection
        count = 0
        node = self._find_node()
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
        parts_from_key = type(self._mapping).parts_from_key  # pyrefly: ignore[missing-attribute]
        return tuple(it.islice(parts_from_key(key), len(self._prefix))) == self._prefix

    @overload
    def _walk(self, what: Literal["keys"]) -> Iterator[K]: ...
    @overload
    def _walk(self, what: Literal["values"]) -> Iterator[V]: ...
    @overload
    def _walk(self, what: Literal["items"]) -> Iterator[tuple[K, V]]: ...
    def _walk(self, what: Literal["keys", "values", "items"]) -> Iterator[object]:
        """Yield the keys, values or items under the prefix, depth first."""
        node = self._find_node()
        if node is None:
            return

        trie = self._mapping
        key_from_parts = type(trie).key_from_parts  # pyrefly: ignore[missing-attribute]
        initial_version = trie._version  # noqa: SLF001
        sort = trie.sorted
        # Parts are only needed to build the keys
        with_parts = what != "values"
        stack = [(node, list(self._prefix) if with_parts else [])]
        while stack:
            node, parts = stack.pop()
            if node.value is not NULL:
                match what:
                    case "keys":
                        yield key_from_parts(parts)
                    case "values":
                        yield node.value
                    case "items":
                        yield key_from_parts(parts), node.value
                if trie._version != initial_version:  # noqa: SLF001
                    raise RuntimeError("trie keys changed during iteration")
            for part, child in reversed(node.iter_children(sort)):
                stack.append((child, [*parts, part] if with_parts else parts))

    def _find_node(self) -> Node[P, V] | None:
        """Return the node for the prefix, or None if it doesn't exist."""
        return self._mapping._find_node(self._prefix)  # noqa: SLF001


class TrieKeysView[P: Hashable, K, V](TrieMappingView[P, K, V, K], KeysView[K]):
    """A live view of a trie's keys that start with a prefix."""

    __slots__ = ()

    @override
    def __iter__(self) -> Iterator[K]:
        return self._walk("keys")

    @override
    def __contains__(self, key: object) -> bool:
        return self._has_prefix(key) and key in self._mapping


class TrieValuesView[P: Hashable, K, V](TrieMappingView[P, K, V, V], ValuesView[V]):
    """A live view of a trie's values whose keys start with a prefix."""

    __slots__ = ()

    @override
    def __iter__(self) -> Iterator[V]:
        return self._walk("values")

    @override
    def __contains__(self, value: object) -> bool:
        return any(v is value or v == value for v in self)


class TrieItemsView[P: Hashable, K, V](
    TrieMappingView[P, K, V, tuple[K, V]], ItemsView[K, V]
):
    """A live view of a trie's items whose keys start with a prefix."""

    __slots__ = ()

    @override
    def __iter__(self) -> Iterator[tuple[K, V]]:
        return self._walk("items")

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
