# Changelog

## 0.5.0

* Require Python 3.10 or later; tested on Python 3.10 to 3.14.
* Require `sortedcontainers>=2.0.5`.
* Raise `RuntimeError` when keys are added or removed while iterating over a trie.
* Raise `KeyError(key)` instead of a bare `KeyError`.
* Fix `RecursionError` with keys longer than about 1,000 elements.
* Fix `clear()` not removing the value of the empty key.
* Fix `copy.copy(trie)` sharing nodes with the original.
* Fix `Trie.copy()` raising `AttributeError` on Python 3.14.
* Make `len()` O(1) and sorted tries slightly smaller in memory.
* Tries are now pickled as a flat list of items instead of a tree of nodes.
  Pickles made by 0.4.0 still load and 0.4.0 can load the new pickles.
* Remove `Trie.has_key()` and `Trie.__cmp__()` (Python 2 leftovers) and
  `Node.numkeys()` (use `len(node)`).
* Add type hints (the package ships `py.typed`).

## 0.4.0

* Drop Python 2 support

## 0.3.1

* Fixed iteritems/itervalues for SortedDicts in Python 2.7.

## 0.3

* Fixed bug for tries with zero-length keys.
* Added `__bool__` (`__nonzero__`) and `__cmp__` methods to `Trie`.
* Added `sortedcontainers` dependency.
* Linting.
* Converted from Mercurial to Git.

## 0.2

* Initial Python 3 support (thanks Dmitrijs Milajevs)

## 0.1

* Initial release
