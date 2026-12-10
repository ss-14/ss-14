#!/usr/bin/env python3
"""Local tests for tree.py: python3 scripts/test_tree.py"""
import os
import re
import sys
import unittest
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tree  # noqa: E402

DAY, NEXT = "2026-12-11", "2026-12-12"


def issue(n, login, title, kind="User"):
    return {"number": n, "title": title, "user": {"login": login, "type": kind}}


class TreeTest(unittest.TestCase):
    def setUp(self):
        self.s = tree.new_state()

    def test_water_ok(self):
        ok, msg = tree.water(self.s, "alice", "tree: water", DAY)
        self.assertTrue(ok, msg)
        self.assertEqual(self.s["waterings"], 1)
        self.assertEqual(self.s["recent"], ["alice"])

    def test_bad_titles(self):
        for t in ["tree: Water", "Tree: water", "tree:water", "tree: water pls",
                  "tree: water\nx", "tree: $(id)", "tree", ""]:
            ok, _ = tree.water(self.s, "alice", t, DAY)
            self.assertFalse(ok, t)
        self.assertEqual(self.s["waterings"], 0)

    def test_bad_logins(self):
        for login in ["", "a" * 40, "<img src=x>", "bob; ls", "-bob", "bob_"]:
            ok, _ = tree.water(self.s, login, "tree: water", DAY)
            self.assertFalse(ok, login)

    def test_once_per_day_and_prune(self):
        tree.water(self.s, "alice", "tree: water", DAY)
        ok, msg = tree.water(self.s, "alice", "tree: water", DAY)
        self.assertFalse(ok)
        self.assertIn("already watered", msg)
        ok, _ = tree.water(self.s, "alice", "tree: water", NEXT)
        self.assertTrue(ok)
        tree.water(self.s, "bob", "tree: water", NEXT)
        self.assertEqual(set(self.s["last_water"]), {"alice", "bob"})
        self.assertEqual(self.s["waterings"], 2 + 0 + 1)

    def test_process_batch_and_replays(self):
        batch = [issue(1, "alice", "tree: water"), issue(2, "alice", "tree: water"),
                 issue(3, "bob", "tree please"), issue(4, "dependabot", "tree: water", "Bot"),
                 issue(5, "bob", "tree: water")]
        replies = tree.process(self.s, batch, DAY)
        self.assertEqual([r["ok"] for r in replies], [True, False, False, False, True])
        again = tree.process(self.s, batch[:1], DAY)
        self.assertEqual(self.s["waterings"], 2)
        self.assertIn("already counted", again[0]["body"])

    def test_growth_monotonic_and_svg_valid(self):
        prev = -1
        for c in (0, 5, 30, 120, 300, 600, 5000):
            self.s["contributions"] = c
            st = tree.stage(self.s)
            self.assertGreaterEqual(st, prev)
            prev = st
            for t in tree.THEMES.values():
                svg = tree.svg(self.s, t)
                xml.dom.minidom.parseString(svg)
                self.assertLess(len(svg), 25_000)
        self.assertEqual(prev, 5)

    def test_section_width_and_escaping(self):
        self.s["recent"] = ["a" * 39, "b" * 39]
        self.s["waterings"] = 9999
        out = tree.section(self.s)
        body = out.split("<pre>", 1)[1]
        for line in body.splitlines():
            visible = re.sub(r"<[^>]+>", "", line).replace("&amp;", "&")
            self.assertLessEqual(len(visible), 40, line)
        self.assertNotIn("<img src=x>", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
