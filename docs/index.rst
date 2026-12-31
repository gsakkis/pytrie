.. PyTrie documentation master file, created by
   sphinx-quickstart on Sat Dec 26 19:56:21 2020.
   You can adapt this file completely to your liking, but it should at least
   contain the root `toctree` directive.

Welcome to PyTrie's documentation!
==================================

.. toctree::
   :maxdepth: 2
   :caption: Contents:

.. automodule:: pytrie

Reference documentation
-----------------------

Classes
~~~~~~~
.. autoclass:: BaseTrie
    :show-inheritance:
    :members: __init__, fromkeys, key_from_parts, parts_from_key, sorted
.. py:type:: Mappable[K, V]
    :canonical: SupportsKeysAndGetItem[K, V] | Iterable[tuple[K, V]]

    Anything ``dict()`` and ``update()`` accept: a mapping or an iterable of
    ``(key, value)`` pairs.

.. autoclass:: Trie
    :show-inheritance:
.. autoclass:: StringTrie
    :show-inheritance:

Trie methods
~~~~~~~~~~~~
The following methods are specific to tries; they are not part of the mapping API.

.. automethod:: BaseTrie.longest_prefix(key[, default])
.. automethod:: BaseTrie.longest_prefix_value(key[, default])
.. automethod:: BaseTrie.longest_prefix_item(key[, default])
.. automethod:: BaseTrie.iter_prefixes
.. automethod:: BaseTrie.iter_prefix_values
.. automethod:: BaseTrie.iter_prefix_items

Extended mapping API methods
~~~~~~~~~~~~~~~~~~~~~~~~~~~~
The following methods extend the respective mapping API methods with an optional
``prefix`` parameter. If not ``None``, only keys (or associated values/items)
that start with ``prefix`` are returned.

.. automethod:: BaseTrie.keys
.. automethod:: BaseTrie.values
.. automethod:: BaseTrie.items

Original mapping API methods
~~~~~~~~~~~~~~~~~~~~~~~~~~~~
The following methods have the standard mapping signature and semantics.

.. automethod:: BaseTrie.__len__
.. automethod:: BaseTrie.__iter__
.. automethod:: BaseTrie.__contains__
.. automethod:: BaseTrie.__getitem__
.. automethod:: BaseTrie.__setitem__
.. automethod:: BaseTrie.__delitem__
.. automethod:: BaseTrie.__repr__
.. automethod:: BaseTrie.clear
.. automethod:: BaseTrie.copy
.. automethod:: BaseTrie.__or__
.. automethod:: BaseTrie.__ior__

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
