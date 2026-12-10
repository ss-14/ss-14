#!/usr/bin/env python3
"""Local tests for game.py: python3 scripts/test_game.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game  # noqa: E402


def issue(n, login, title, kind="User"):
    return {"number": n, "title": title, "user": {"login": login, "type": kind}}


class GameTest(unittest.TestCase):
    def setUp(self):
        self.s = game.new_state()

    def test_valid_move_and_bot_reply(self):
        ok, msg = game.play(self.s, "alice", "game: move 5")
        self.assertTrue(ok, msg)
        self.assertEqual(self.s["board"][4], "X")
        self.assertEqual(self.s["board"].count("O"), 1)
        self.assertIn("alice", self.s["players"])

    def test_bad_titles_rejected(self):
        for t in ["game: move 0", "game: move 10", "Game: move 5", "game: move 5 pls",
                  "game:move 5", "game: move $(rm -rf /)", "game: move 5\nx", ""]:
            ok, _ = game.play(self.s, "alice", t)
            self.assertFalse(ok, t)
        self.assertEqual(self.s["board"], [" "] * 9)

    def test_one_move_per_round(self):
        game.play(self.s, "alice", "game: move 1")
        ok, msg = game.play(self.s, "alice", "game: move 9")
        self.assertFalse(ok)
        self.assertIn("one move per player", msg)

    def test_taken_cell(self):
        game.play(self.s, "alice", "game: move 5")
        o = self.s["board"].index("O") + 1
        for cell, who in ((5, "bob"), (o, "carol")):
            ok, msg = game.play(self.s, who, f"game: move {cell}")
            self.assertFalse(ok)
            self.assertIn("taken", msg)

    def test_bad_login(self):
        for login in ["", "a" * 40, "<script>", "bob; ls", "-bob"]:
            ok, _ = game.play(self.s, login, "game: move 1")
            self.assertFalse(ok, login)

    def test_community_win_starts_new_round(self):
        self.s["board"] = list("XX OO    ")
        ok, msg = game.play(self.s, "dan", "game: move 3")
        self.assertTrue(ok)
        self.assertIn("win for the community", msg)
        self.assertEqual(self.s["round"], 2)
        self.assertEqual(self.s["board"], [" "] * 9)
        self.assertEqual(self.s["scores"]["dan"], 4)
        self.assertEqual(self.s["players"], [])

    def test_bot_blocks_then_wins(self):
        self.assertEqual(game.bot_move(list("XX  O    "), "s"), 2)   # block
        self.assertEqual(game.bot_move(list("X X OO X "), "s"), 3)   # win
        self.s["board"] = list("X X OO X ")
        ok, msg = game.play(self.s, "eve", "game: move 9")
        self.assertIn("bot takes round", msg)
        self.assertEqual(self.s["tally"]["bot"], 1)

    def test_draw(self):
        self.s["board"] = list("XOXOOX XO")
        ok, msg = game.play(self.s, "fay", "game: move 7")
        self.assertTrue(ok)
        self.assertIn("draw", msg)
        self.assertEqual(self.s["tally"]["draw"], 1)

    def test_process_batch_and_replays(self):
        batch = [issue(1, "alice", "game: move 5"),
                 issue(2, "alice", "game: move 1"),
                 issue(3, "bob", "game please"),
                 issue(4, "dependabot", "game: move 2", "Bot"),
                 issue(5, "bob", "game: move 1")]
        replies = game.process(self.s, batch)
        self.assertEqual([r["ok"] for r in replies], [True, False, False, False, True])
        # same issues seen again (e.g. respond step failed): no double moves
        board = self.s["board"][:]
        again = game.process(self.s, batch[:1])
        self.assertEqual(self.s["board"], board)
        self.assertIn("already played", again[0]["body"])

    def test_render_escapes_and_fits(self):
        self.s["recent"] = ["a" * 39, "b" * 39]
        self.s["scores"] = {"x" * 39: 9, "y" * 39: 3}
        out = game.render(self.s)
        self.assertEqual(out.count("issues/new?title=game"), 9)
        for line in out.splitlines():
            visible = line
            while "<" in visible:
                a = visible.index("<")
                visible = visible[:a] + visible[visible.index(">", a) + 1:]
            self.assertLessEqual(len(visible), 60, line)

    def test_save_and_reset_roundtrip(self):
        self.addCleanup(setattr, game, "STATE", game.STATE)
        self.addCleanup(setattr, game, "README", game.README)
        with tempfile.TemporaryDirectory() as d:
            game.STATE = os.path.join(d, "game", "state.json")
            game.README = os.path.join(d, "README.md")
            with open(game.README, "w") as f:
                f.write("top\n<!-- game:start -->\nold\n<!-- game:end -->\nbottom\n")
            game.play(self.s, "alice", "game: move 5")
            game.save(self.s)
            loaded = game.load()
            self.assertEqual(loaded["board"], self.s["board"])
            game.main(["game.py", "reset"])
            self.assertEqual(game.load()["round"], 2)
            with open(game.README) as f:
                text = f.read()
            self.assertTrue(text.startswith("top\n") and text.endswith("bottom\n"))
            self.assertNotIn("old", text)


if __name__ == "__main__":
    unittest.main(verbosity=1)
