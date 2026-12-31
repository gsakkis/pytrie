"""

Mapping tests adapted from stdlib test.mapping_tests

Essentially replaced non-iterable hardcoded keys with string keys,
plus a few more extra tests.
"""

import copy
from collections import UserDict

import pytest

from pytrie import StringTrie

from . import mapping_tests


class TestMappingTrie(mapping_tests.TestMappingProtocol):
    # Functions that can be useful to override to adapt to dictionary
    # semantics

    # which class is being tested (overwrite in subclasses)
    type2test = StringTrie

    def _reference(self):
        # The last item is held out as "not in the mapping": "key" is a prefix of
        # the stored keys, so lookups hit a node that exists but has no value.
        return {"key1": "value1", "key2": (1, 2, 3), "key": None}

    def test_values(self):
        d = self._empty_mapping()
        assert list(d.values()) == []
        d = self._full_mapping({"1": 2})
        assert list(d.values()) == [2]

    def test_items(self):
        d = self._empty_mapping()
        assert list(d.items()) == []
        d = self._full_mapping({"1": 2})
        assert list(d.items()) == [("1", 2)]

    def test_contains(self):
        super().test_contains()
        # Keys that can't be split into parts raise, like unhashable keys in a dict
        d = self._full_mapping(self.reference)
        for key in (None, 0, 1.5):
            with self.subTest(key=key), pytest.raises(TypeError):
                _ = key in d

    def test_missing_key(self):
        d = self._full_mapping(self.reference)
        # "xyz" has no node
        # "key" is a prefix of the stored keys: it has a node but no value
        for missing in ["xyz", "key"]:
            for method in [d.__getitem__, d.__delitem__]:
                with (
                    self.subTest(missing=missing, method=method.__name__),
                    pytest.raises(KeyError, match=f"'{missing}'"),
                ):
                    method(missing)
        assert d == self.reference

    def test_reversed(self):
        d = self._full_mapping(self.reference)
        d[""] = "!"  # the root's key comes last
        assert list(reversed(d)) == list(d)[::-1]

    def test_change_values_during_iteration(self):
        d = self._full_mapping(self.reference)
        for k in d:
            d[k] = 0
        assert set(d.values()) == {0}

    def test_mutation_during_iteration(self):
        mutations = {
            "add": lambda d: d.__setitem__("new", 1),
            "delete": lambda d: d.__delitem__(next(iter(self.inmapping))),
            "clear": lambda d: d.clear(),
        }
        for method in "__iter__", "__reversed__", "keys", "values", "items":
            for name, mutate in mutations.items():
                with self.subTest(method=method, mutation=name):
                    d = self._full_mapping(self.reference)
                    it = iter(getattr(d, method)())
                    next(it)
                    mutate(d)
                    with pytest.raises(RuntimeError):
                        next(it)

    def test_eq(self):
        d = self._full_mapping(self.reference)
        cases = {
            "dict": (self.reference, True),
            "trie": (self._full_mapping(self.reference), True),
            "fewer keys": ({"key2": (1, 2, 3)}, False),
            "different key": ({"x": "value1", "key2": (1, 2, 3)}, False),
            "different value": (dict.fromkeys(self.reference, "x"), False),
            "not a mapping": (list(self.reference.items()), False),
        }
        for name, (other, expected) in cases.items():
            with self.subTest(other=name):
                assert (d == other) is expected
                assert (other == d) is expected
                assert (d != other) is not expected

    def test_or(self):
        d = self._full_mapping({"a": 1, "b": 2})
        other = {"b": 3, "c": 4}
        cases = {
            "trie | dict": (d, other, {"a": 1, "b": 3, "c": 4}),
            "dict | trie": (other, d, {"a": 1, "b": 2, "c": 4}),
            "trie | trie": (d, self._full_mapping(other), {"a": 1, "b": 3, "c": 4}),
        }
        for name, (left, right, expected) in cases.items():
            with self.subTest(op=name):
                result = left | right
                assert type(result) is self.type2test
                assert result == expected
        # The operands are not changed
        assert d == {"a": 1, "b": 2}
        assert other == {"b": 3, "c": 4}
        # Like dict, | takes only mappings
        pairs = list(other.items())
        with pytest.raises(TypeError):
            d | pairs
        with pytest.raises(TypeError):
            pairs | d

    def test_ior(self):
        d = orig = self._full_mapping({"a": 1, "b": 2})
        d |= {"b": 3}
        d |= [("c", 4)]  # like dict, |= takes anything update() does
        assert d is orig
        assert d == {"a": 1, "b": 3, "c": 4}
        with pytest.raises(TypeError):
            d |= 1

    def test_clear(self):
        d = self._full_mapping(self.reference)
        d[""] = None  # the empty key's value is stored on the root node
        d.clear()
        assert d == {}
        assert "" not in d
        with pytest.raises(TypeError):
            d.clear(None)

    def test_update(self):
        # Not super(): TestMappingProtocol.test_update uses int keys, which
        # are not iterable.
        mapping_tests.BasicTestMappingProtocol.test_update(self)
        # mapping argument
        d = self._empty_mapping()
        d.update({"1": 100})
        d.update({"2": 20})
        d.update({"1": 1, "2": 2, "3": 3})
        assert d == {"1": 1, "2": 2, "3": 3}

        # no argument
        d.update()
        assert d == {"1": 1, "2": 2, "3": 3}

        # keyword arguments
        d = self._empty_mapping()
        d.update(x=100)
        d.update(y=20)
        d.update(x=1, y=2, z=3)
        assert d == {"x": 1, "y": 2, "z": 3}

        # item sequence
        d = self._empty_mapping()
        d.update([("x", 100), ("y", 20)])
        assert d == {"x": 100, "y": 20}

        # Both item sequence and keyword arguments
        d = self._empty_mapping()
        d.update([("x", 100), ("y", 20)], x=1, y=2)
        assert d == {"x": 1, "y": 2}

        # iterator
        d = self._full_mapping({"1": 3, "2": 4})
        d.update(self._full_mapping({"1": 2, "3": 4, "5": 6}).items())
        assert d == {"1": 2, "2": 4, "3": 4, "5": 6}

        class SimpleUserDict:
            def __init__(self):
                self.d = {"1": 1, "2": 2, "3": 3}

            def keys(self):
                return self.d.keys()

            def __getitem__(self, i):
                return self.d[i]

        d.clear()
        d.update(SimpleUserDict())
        assert d == {"1": 1, "2": 2, "3": 3}

    def test_fromkeys(self):
        assert self.type2test.fromkeys("abc") == {"a": None, "b": None, "c": None}
        d = self._empty_mapping()
        assert d.fromkeys("abc") is not d
        assert d.fromkeys("abc") == {"a": None, "b": None, "c": None}
        assert d.fromkeys(("4", "5"), 0) == {"4": 0, "5": 0}
        assert d.fromkeys([]) == {}

        def g():
            yield "1"

        assert d.fromkeys(g()) == {"1": None}
        with pytest.raises(TypeError):
            d.fromkeys(3)

        class DictLike(self.type2test):
            pass

        assert DictLike.fromkeys("a") == {"a": None}
        assert DictLike().fromkeys("a") == {"a": None}
        assert DictLike.fromkeys("a").__class__ is DictLike
        assert DictLike().fromkeys("a").__class__ is DictLike
        assert type(DictLike.fromkeys("a")) is DictLike

        class MyDict(self.type2test):
            def __new__(cls):
                return UserDict()

        ud = MyDict.fromkeys("ab")
        assert ud == {"a": None, "b": None}
        assert isinstance(ud, UserDict)
        with pytest.raises(TypeError):
            dict.fromkeys()

        class Error(Exception):
            pass

        class BadDict1(self.type2test):
            def __init__(self):
                raise Error

        with pytest.raises(Error):
            BadDict1.fromkeys([1])

        class BadSeq:
            def __iter__(self):
                return self

            def __next__(self):
                raise Error

        with pytest.raises(Error):
            self.type2test.fromkeys(BadSeq())

        class BadDict2(self.type2test):
            def __setitem__(self, key, value):
                raise Error

        with pytest.raises(Error):
            BadDict2.fromkeys([1])

    def test_copy(self):
        copiers = {"copy()": lambda m: m.copy(), "copy.copy": copy.copy}
        for name, copier in copiers.items():
            with self.subTest(copier=name):
                d = self._full_mapping({"1": 1, "2": 2, "3": 3, "": []})

                d2 = copier(d)
                assert d2 == d

                # Shallow copy: values are shared
                d[""].append("x")
                assert d2[""] == ["x"]

                # Keys are not: adding or deleting in one doesn't affect the other
                d["4"] = 4
                del d2["1"]
                d2["5"] = 5
                assert d == {"1": 1, "2": 2, "3": 3, "": ["x"], "4": 4}
                assert d2 == {"2": 2, "3": 3, "": ["x"], "5": 5}

        d = self._empty_mapping()
        assert d.copy() == d
        assert isinstance(d.copy(), d.__class__)
        with pytest.raises(TypeError):
            d.copy(None)


class SortedStringTrie(StringTrie):
    sorted = True


class TestMappingSortedStringTrie(TestMappingTrie):
    type2test = SortedStringTrie
