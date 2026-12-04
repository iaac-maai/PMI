from threading import Event
import unittest

from optimization import CacheKey, JobQueue, evaluate_alternatives, fingerprint, graph_rebuild_scope


def key(*values):
    return CacheKey("geometry", tuple(fingerprint(v) for v in values), fingerprint(b"{}"), "SI", "test-1")


class Optimization(unittest.TestCase):
    def test_coalesces_same_ordered_key_and_bounds_pipeline(self):
        queue = JobQueue(workers=1, pending=0)
        release = Event()
        self.addCleanup(queue.close)
        self.addCleanup(release.set)

        def finish():
            release.wait(timeout=10)
            return b"identical"

        a = queue.submit(key(b"A", b"B"), finish)
        self.assertIs(queue.submit(key(b"A", b"B"), lambda: b"incorrect"), a)
        with self.assertRaises(RuntimeError):
            queue.submit(key(b"B", b"A"), finish)
        release.set()
        self.assertEqual(a.result(timeout=10), b"identical")
        self.assertEqual(queue.submit(key(b"A", b"B"), lambda: b"incorrect").result(), b"identical")

    def test_rebuild_uses_both_removed_and_added_edges(self):
        old = {"A": "1", "B": "2", "C": "3", "D": "4", "E": "5", "F": "6"}
        new = {**old, "A": "10", "G": "7"}
        old_edges = {("A", "B", "x"), ("B", "C", "x"), ("D", "E", "x")}
        new_edges = {("A", "B", "x"), ("B", "G", "x"), ("D", "E", "x")}
        self.assertEqual(graph_rebuild_scope(old, new, old_edges, new_edges), {"A", "B", "C", "G"})
        self.assertEqual(graph_rebuild_scope(old, old, old_edges, old_edges), set())

    def test_alternatives_keep_original_order_and_repeat_uses_cached_bytes(self):
        queue = JobQueue(workers=2, pending=2)
        self.addCleanup(queue.close)
        options = [b"C", b"B", b"A"]
        rows = list(evaluate_alternatives(queue, [(key(v), lambda v=v: v) for v in options], window=2))
        again = list(evaluate_alternatives(queue, [(key(v), lambda: b"miss") for v in options], window=2))
        self.assertEqual(rows, options)
        self.assertEqual(again, rows)


if __name__ == "__main__":
    unittest.main()
