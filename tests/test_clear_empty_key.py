import pytest

from pytrie import SortedStringTrie, SortedTrie, StringTrie, Trie


@pytest.mark.parametrize("trie_cls", [Trie, StringTrie, SortedTrie, SortedStringTrie])
@pytest.mark.parametrize("value", [None, 0, "root value"])
def test_clear_removes_empty_key(trie_cls, value):
    empty = "" if issubclass(trie_cls, StringTrie) else ()
    child = "ab" if issubclass(trie_cls, StringTrie) else (1, 2)
    trie = trie_cls({empty: value, child: "child"})
    trie.clear()
    trie.clear()
    assert len(trie) == 0
    assert not trie
    assert list(trie.items()) == []
    assert empty not in trie
    assert child not in trie
    with pytest.raises(KeyError):
        trie[empty]
    assert trie.longest_prefix(child, "missing") == "missing"
    trie[child] = "replacement"
    assert list(trie.items()) == [(child, "replacement")]
