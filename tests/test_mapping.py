"""

Mapping tests adapted from stdlib test.mapping_tests

Essentially replaced non-iterable hardcoded keys with string keys,
plus a few more extra tests.
"""

from collections import UserDict

import pytest

from pytrie import SortedStringTrie, StringTrie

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
        assert d.values() == []
        d = self._full_mapping({"1": 2})
        assert d.values() == [2]

    def test_items(self):
        d = self._empty_mapping()
        assert d.items() == []
        d = self._full_mapping({"1": 2})
        assert d.items() == [("1", 2)]

    def test_contains(self):
        super().test_contains()
        # Non-iterable keys can't be in a trie
        d = self._full_mapping(self.reference)
        for key in (None, 0, 1.5):
            assert key not in d

    def test_clear(self):
        d = self._full_mapping(self.reference)
        d.clear()
        assert d == {}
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
        d.update(self._full_mapping({"1": 2, "3": 4, "5": 6}).iteritems())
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
        d = self._full_mapping({"1": 1, "2": 2, "3": 3, "": []})

        d2 = d.copy()
        assert d2 == d

        d[""].append("x")
        assert d2[""] == ["x"]

        d["4"] = 4
        assert d2 != d

        d2["4"] = 4
        assert d2 == d

        d2["5"] = 5
        assert d2 != d

        d = self._empty_mapping()
        assert d.copy() == d
        assert isinstance(d.copy(), d.__class__)
        with pytest.raises(TypeError):
            d.copy(None)


class TestMappingSortedStringTrie(TestMappingTrie):
    type2test = SortedStringTrie
