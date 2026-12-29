import copy
import pickle

import pytest

from pytrie import Node, SortedStringTrie, SortedTrie, StringTrie, Trie

WORDS = ["an", "ant", "all", "allot", "alloy", "aloe", "are", "ate", "be"]


@pytest.fixture(params=[Trie, StringTrie, SortedTrie, SortedStringTrie])
def trie_cls(request):
    return request.param


@pytest.fixture
def trie(trie_cls):
    return trie_cls(zip(WORDS, range(len(WORDS)), strict=True))


@pytest.fixture
def key(trie_cls):
    """Convert a string to the key type of ``trie_cls``: str or tuple of chars."""
    return trie_cls.KeyFactory


@pytest.fixture
def ordered(trie_cls):
    """Normalize a list for comparison: unsorted tries iterate in insertion order."""
    if issubclass(trie_cls, SortedTrie):
        return list
    return lambda items: sorted(items, key=repr)


def test_copy_module_does_not_share_nodes(trie):
    clone = copy.copy(trie)
    assert clone == trie
    clone["zebra"] = 99
    del clone["ant"]
    assert "zebra" not in trie
    assert "ant" in trie


@pytest.mark.parametrize(
    "missing",
    [
        "xyz",  # no node for the key
        "al",  # node exists but has no value
    ],
)
def test_delitem_missing(trie, missing):
    with pytest.raises(KeyError):
        del trie[missing]
    assert len(trie) == len(WORDS)


def test_clear_removes_empty_key(trie):
    trie[""] = None
    trie.clear()
    assert not trie
    assert "" not in trie


def test_longest_prefix(trie, key):
    assert trie.longest_prefix("antonym") == key("ant")
    assert trie.longest_prefix("are") == key("are")
    assert trie.longest_prefix("alla") == key("all")
    assert trie.longest_prefix("allo") == key("all")
    with pytest.raises(KeyError):
        trie.longest_prefix("alumni")
    assert trie.longest_prefix("alumni", default=None) is None
    assert trie.longest_prefix("linux", default=-1) == -1


def test_longest_prefix_value(trie):
    assert trie.longest_prefix_value("antonym") == 1
    assert trie.longest_prefix_value("are") == 6
    assert trie.longest_prefix_value("alla") == 2
    assert trie.longest_prefix_value("allo") == 2
    with pytest.raises(KeyError):
        trie.longest_prefix_value("alumni")
    assert trie.longest_prefix_value("alumni", default=None) is None
    assert trie.longest_prefix_value("linux", default=-1) == -1


def test_longest_prefix_item(trie, key):
    assert trie.longest_prefix_item("antonym") == (key("ant"), 1)
    assert trie.longest_prefix_item("are") == (key("are"), 6)
    assert trie.longest_prefix_item("alla") == (key("all"), 2)
    assert trie.longest_prefix_item("allo") == (key("all"), 2)
    with pytest.raises(KeyError):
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
    expected = [key(k) for k in ["all", "allot", "alloy", "aloe"]]
    assert ordered(trie.keys("al")) == ordered(expected)
    assert trie.keys("are") == [key("are")]
    assert trie.keys("ann") == []


def test_values_wprefix(trie, ordered):
    assert ordered(trie.values("al")) == ordered([2, 3, 4, 5])
    assert trie.values("are") == [6]
    assert trie.values("ann") == []


def test_items_wprefix(trie, key, ordered):
    expected = [(key("all"), 2), (key("allot"), 3), (key("alloy"), 4), (key("aloe"), 5)]
    assert ordered(trie.items("al")) == ordered(expected)
    assert trie.items("are") == [(key("are"), 6)]
    assert trie.items("ann") == []


@pytest.mark.parametrize("prefix", ["al", "are", "ann"])
def test_consistency_wprefix(trie, prefix):
    items = list(zip(trie.keys(prefix), trie.values(prefix), strict=True))
    assert trie.items(prefix) == items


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


def test_node_repr():
    node = Node()
    assert repr(node) == "(NULL, {})"
    node.children["a"] = Node(1)
    assert repr(node) == "(NULL, {'a': (1, {})})"


recursive = pytest.mark.xfail(raises=RecursionError, strict=True)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(lambda t, _: len(t) == 1, id="len", marks=recursive),
        pytest.param(lambda t, k: next(iter(t)) == k, id="iter", marks=recursive),
        pytest.param(
            lambda t, k: next(t.iterkeys()) == k, id="iterkeys", marks=recursive
        ),
        pytest.param(
            lambda t, _: next(t.itervalues()) == 1, id="itervalues", marks=recursive
        ),
        pytest.param(
            lambda t, k: next(t.iteritems()) == (k, 1), id="iteritems", marks=recursive
        ),
        pytest.param(lambda t, k: t.keys() == [k], id="keys", marks=recursive),
        pytest.param(lambda t, _: t.values() == [1], id="values", marks=recursive),
        pytest.param(lambda t, k: t.items() == [(k, 1)], id="items", marks=recursive),
        pytest.param(lambda t, k: t.popitem() == (k, 1), id="popitem", marks=recursive),
        pytest.param(lambda t, k: t == {k: 1}, id="eq", marks=recursive),
        pytest.param(lambda t, k: repr({k: 1}) in repr(t), id="repr", marks=recursive),
        pytest.param(lambda t, k: t.copy()[k] == 1, id="copy", marks=recursive),
        pytest.param(
            lambda t, k: copy.deepcopy(t)[k] == 1, id="deepcopy", marks=recursive
        ),
        pytest.param(
            lambda t, k: pickle.loads(pickle.dumps(t))[k] == 1,  # noqa: S301
            id="pickle",
            # Recursion depth of the C pickler varies by Python version and class.
            marks=pytest.mark.xfail(raises=RecursionError, strict=False),
        ),
    ],
)
def test_deep_key(trie_cls, key, check):
    deep_key = key("a" * 2000)  # deeper than the default recursion limit of 1000
    assert check(trie_cls({deep_key: 1}), deep_key)
