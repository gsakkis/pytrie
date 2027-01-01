import contextlib
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from pytrie import StringTrie


def test_threads_dont_lose_keys():
    """A set isn't lost when another thread's delete prunes the node it writes to."""
    trie = StringTrie()

    def change(key):
        for _ in range(10_000):
            trie[key] = 1
            del trie[key]

    run_in_threads(partial(change, "k"), partial(change, "kx"))


def test_threads_dont_double_count():
    """Two threads setting and deleting the same key keep len() in sync."""
    trie = StringTrie()

    def change():
        for _ in range(10_000):
            trie["k"] = 1
            with contextlib.suppress(KeyError):
                del trie["k"]

    run_in_threads(change, change)
    assert len(trie) == 0  # ValueError if negative


def run_in_threads(*targets):
    """Run each target in its own thread and re-raise the first exception."""
    switch_interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)  # switch threads as often as possible
    try:
        with ThreadPoolExecutor(len(targets)) as pool:
            futures = [pool.submit(target) for target in targets]
            for f in futures:
                f.result()  # re-raise exceptions
    finally:
        sys.setswitchinterval(switch_interval)
