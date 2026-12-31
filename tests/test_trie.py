import copy
import functools
import pickle

import pytest

from pytrie import BaseTrie, StringTrie, Trie

WORDS = ["an", "ant", "all", "allot", "alloy", "aloe", "are", "ate", "be"]


class SortedTrie(Trie):
    sorted = True


class SortedStringTrie(StringTrie):
    sorted = True


@pytest.fixture(params=[Trie, StringTrie, SortedTrie, SortedStringTrie])
def trie_cls(request):
    return request.param


@pytest.fixture
def trie(trie_cls):
    return trie_cls(zip(WORDS, range(len(WORDS)), strict=True))


@pytest.fixture
def key(trie_cls):
    """Convert a string to the key type of ``trie_cls``: str or tuple of chars."""
    return trie_cls.key_from_parts


@pytest.fixture
def ordered(trie_cls):
    """Normalize a list for comparison: unsorted tries iterate in insertion order."""
    if trie_cls.sorted:
        return list
    return lambda items: sorted(items, key=repr)


def _join(parts, sep="-"):
    return sep.join(parts)


def _split(key, sep="-"):
    return key.split(sep) if key else []


class _Joiner:
    def __init__(self, sep):
        self.sep = sep

    def __call__(self, parts):
        return self.sep.join(parts)


@pytest.mark.parametrize(
    "factory",
    [
        pytest.param(_join, id="function"),
        pytest.param(functools.partial(_join, sep="-"), id="partial"),
        pytest.param("-".join, id="bound-method"),
        pytest.param(staticmethod(_join), id="staticmethod"),
        pytest.param(classmethod(lambda _, parts: "-".join(parts)), id="classmethod"),
        pytest.param(_Joiner("-"), id="callable-instance"),
    ],
)
def test_custom_key_type(factory):
    class DashTrie(BaseTrie):
        key_from_parts = factory
        parts_from_key = _split

    trie = DashTrie({"": 0, "b-a": 1, "a-b": 2, "a-c": 3})
    assert list(trie.items()) == [("", 0), ("b-a", 1), ("a-b", 2), ("a-c", 3)]
    assert "a-b" in trie
    assert "ab" not in trie
    assert trie.longest_prefix_item("a-b-c") == ("a-b", 2)
    assert list(trie.iter_prefixes("a-b-c")) == ["", "a-b"]
    assert list(trie.iter_prefix_items("a-b-c")) == [("", 0), ("a-b", 2)]
    assert list(trie.keys("a")) == ["a-b", "a-c"]


def test_unhashable_keys():
    class ListTrie(BaseTrie):
        key_from_parts = list
        parts_from_key = iter

    trie = ListTrie([(["a"], 0), (["a", "b"], 1)])
    assert trie[["a", "b"]] == 1
    assert list(trie.items()) == [(["a"], 0), (["a", "b"], 1)]
    assert repr(trie) == "ListTrie({['a']: 0, ['a', 'b']: 1})"
    assert trie != {"a": 0, "ab": 1}


def test_longest_prefix(trie, key):
    assert trie.longest_prefix("antonym") == key("ant")
    assert trie.longest_prefix("are") == key("are")
    assert trie.longest_prefix("alla") == key("all")
    assert trie.longest_prefix("allo") == key("all")
    with pytest.raises(KeyError, match="'alumni'"):
        trie.longest_prefix("alumni")
    assert trie.longest_prefix("alumni", default=None) is None
    assert trie.longest_prefix("linux", default=-1) == -1


def test_longest_prefix_value(trie):
    assert trie.longest_prefix_value("antonym") == 1
    assert trie.longest_prefix_value("are") == 6
    assert trie.longest_prefix_value("alla") == 2
    assert trie.longest_prefix_value("allo") == 2
    with pytest.raises(KeyError, match="'alumni'"):
        trie.longest_prefix_value("alumni")
    assert trie.longest_prefix_value("alumni", default=None) is None
    assert trie.longest_prefix_value("linux", default=-1) == -1


def test_longest_prefix_item(trie, key):
    assert trie.longest_prefix_item("antonym") == (key("ant"), 1)
    assert trie.longest_prefix_item("are") == (key("are"), 6)
    assert trie.longest_prefix_item("alla") == (key("all"), 2)
    assert trie.longest_prefix_item("allo") == (key("all"), 2)
    with pytest.raises(KeyError, match="'alumni'"):
        trie.longest_prefix_item("alumni")
    assert trie.longest_prefix_item("alumni", default=None) is None
    assert trie.longest_prefix_item("linux", default=-1) == -1


def test_iter_prefixes(trie, key):
    assert list(trie.iter_prefixes("antonym")) == [key("an"), key("ant")]
    assert list(trie.iter_prefixes("are")) == [key("are")]
    assert list(trie.iter_prefixes("alumni")) == []


def test_iter_prefix_values(trie):
    assert list(trie.iter_prefix_values("antonym")) == [0, 1]
    assert list(trie.iter_prefix_values("are")) == [6]
    assert list(trie.iter_prefix_values("alumni")) == []


def test_iter_prefix_items(trie, key):
    assert list(trie.iter_prefix_items("antonym")) == [(key("an"), 0), (key("ant"), 1)]
    assert list(trie.iter_prefix_items("are")) == [(key("are"), 6)]
    assert list(trie.iter_prefix_items("alumni")) == []


def test_keys_wprefix(trie, key, ordered):
    keys = trie.keys("allo")
    assert ordered(keys) == ordered([key("allot"), key("alloy")])
    assert len(keys) == 2
    assert key("allot") in keys
    assert key("all") not in keys
    with pytest.raises(TypeError):
        _ = 1 in keys
    assert list(trie.keys("are")) == [key("are")]
    assert list(trie.keys("ann")) == []


def test_values_wprefix(trie, ordered):
    values = trie.values("allo")
    assert ordered(values) == ordered([3, 4])
    assert len(values) == 2
    assert 3 in values
    assert 2 not in values
    assert list(trie.values("are")) == [6]
    assert list(trie.values("ann")) == []


def test_items_wprefix(trie, key, ordered):
    items = trie.items("allo")
    assert ordered(items) == ordered([(key("allot"), 3), (key("alloy"), 4)])
    assert len(items) == 2
    assert (key("allot"), 3) in items
    assert (key("allot"), 0) not in items
    assert (key("all"), 2) not in items
    assert (key("allox"), 4) not in items
    assert 1 not in items
    assert list(trie.items("are")) == [(key("are"), 6)]
    assert list(trie.items("ann")) == []


@pytest.mark.parametrize("prefix", ["al", "are", "ann"])
def test_consistency_wprefix(trie, prefix):
    items = list(zip(trie.keys(prefix), trie.values(prefix), strict=True))
    assert list(trie.items(prefix)) == items


def test_empty_string(trie, key, ordered):
    trie[""] = "!"
    words = ["", "all", "allot", "alloy", "aloe", "an", "ant", "are", "ate", "be"]
    values = ["!", 2, 3, 4, 5, 0, 1, 6, 7, 8]

    assert ordered(trie.keys("")) == ordered([key(w) for w in words])
    assert ordered(trie.values("")) == ordered(values)
    expected = [(key(w), v) for w, v in zip(words, values, strict=True)]
    assert ordered(trie.items("")) == ordered(expected)

    assert list(trie.iter_prefixes("foo")) == [key("")]
    assert list(trie.iter_prefix_values("foo")) == ["!"]
    assert list(trie.iter_prefix_items("foo")) == [(key(""), "!")]

    assert trie.longest_prefix("foo") == key("")
    assert trie.longest_prefix_value("foo") == "!"
    assert trie.longest_prefix_item("foo") == (key(""), "!")


@pytest.mark.parametrize("proto", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickle(trie, proto):
    unpickled = pickle.loads(pickle.dumps(trie, proto))  # noqa: S301
    assert unpickled == trie
    assert type(unpickled) is type(trie)
    assert unpickled is not trie


def test_repr(trie, trie_cls):
    evaled = eval(repr(trie))  # noqa: S307
    assert evaled == trie
    assert type(evaled) is trie_cls


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(lambda t, _: len(t) == 1, id="len"),
        pytest.param(lambda t, k: next(iter(t)) == k, id="iter"),
        pytest.param(lambda t, k: list(t.keys()) == [k], id="keys"),
        pytest.param(lambda t, _: list(t.values()) == [1], id="values"),
        pytest.param(lambda t, k: list(t.items()) == [(k, 1)], id="items"),
        pytest.param(lambda t, k: t.popitem() == (k, 1), id="popitem"),
        pytest.param(lambda t, k: t == {k: 1}, id="eq"),
        pytest.param(lambda t, k: repr({k: 1}) in repr(t), id="repr"),
        pytest.param(lambda t, k: t.copy()[k] == 1, id="copy"),
        pytest.param(lambda t, k: copy.deepcopy(t)[k] == 1, id="deepcopy"),
        pytest.param(lambda t, k: pickle.loads(pickle.dumps(t))[k] == 1, id="pickle"),  # noqa: S301
    ],
)
def test_deep_key(trie_cls, key, check):
    deep_key = key("a" * 2000)  # deeper than the default recursion limit of 1000
    assert check(trie_cls({deep_key: 1}), deep_key)


def test_sorted_attribute():
    trie = StringTrie.fromkeys(["b", "a", "ab"])
    assert list(trie) == ["b", "a", "ab"]
    trie.sorted = True
    assert list(trie) == ["a", "ab", "b"]
    assert list(trie.copy()) == ["a", "ab", "b"]
    assert list(pickle.loads(pickle.dumps(trie))) == ["a", "ab", "b"]  # noqa: S301
    assert list(trie | {"c": 0}) == list({"c": 0} | trie) == ["a", "ab", "b", "c"]
