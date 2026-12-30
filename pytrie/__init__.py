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
current implementation, a key can be any sequence with hashable elements.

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

from collections.abc import Hashable

from .base import BaseTrie, Sorted


class Trie[P: Hashable, V](BaseTrie[P, tuple[P, ...], V]):
    """A trie whose keys are tuples of their parts."""

    key_factory = tuple


class StringTrie[V](BaseTrie[str, str, V]):
    """A trie whose keys are strings."""

    key_factory = "".join


class SortedTrie[P: Hashable, V](Sorted, Trie[P, V]):
    """A :class:`Trie` that returns its keys (and associated values/items) sorted."""


class SortedStringTrie[V](Sorted, StringTrie[V]):
    """
    A :class:`StringTrie` that returns its keys (and associated values/items) sorted.
    """
