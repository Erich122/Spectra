import unittest
from processes import rank


class RankingTests(unittest.TestCase):
    def test_grouping_and_pid_reuse(self):
        a, b, c = (1, 10, "foo"), (2, 20, "foo"), (3, 30, "bar")
        first = (0, {a: 0, b: 0, c: 0, (4, 10, "old"): 0})
        second = (1, {a: 5000000, b: 5000000, c: 4000000, (4, 50, "new"): 7000000})
        self.assertEqual(rank(first, second, 2), [("foo", 50), ("bar", 20)])

    def test_limit(self):
        data = {(n, 1, str(n)): n * 10000 for n in range(25)}
        self.assertEqual(len(rank((0, data), (1, data), 12)), 15)
