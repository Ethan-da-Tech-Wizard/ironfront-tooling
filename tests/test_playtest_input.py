import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace

import playtest_input


class FakeDevice:
    def __init__(self):
        self.events = []

    def write(self, ev_type, code, value):
        self.events.append(("write", ev_type, code, value))

    def syn(self):
        self.events.append(("syn",))


def make_fake_ecodes():
    attrs = {
        "EV_KEY": 1,
        "EV_REL": 2,
        "REL_X": 0,
        "REL_Y": 1,
        "REL_WHEEL": 8,
    }
    for idx, name in enumerate(playtest_input.SUPPORTED_KEY_ECODES.values(), start=100):
        attrs[name] = idx
    return SimpleNamespace(**attrs)


class TestPlaytestInput(unittest.TestCase):
    def test_parse_valid_actions(self):
        actions = playtest_input.parse_actions(
            ["wait:1.5", "w:2", "move:40,-10", "left", "RIGHT:0.5", "LeftShift", "enter"]
        )
        self.assertEqual(
            actions,
            [
                ("wait", 1.5),
                ("key", "KEY_W", 2.0),
                ("move", 40, -10),
                ("key", "BTN_LEFT", 0.12),
                ("key", "BTN_RIGHT", 0.5),
                ("key", "KEY_LEFTSHIFT", 0.12),
                ("key", "KEY_ENTER", 0.12),
            ],
        )

    def test_rejects_unsupported_key_and_arbitrary_attr(self):
        for bad in ["__class__", "f12", "power", "a:1:2", ":0.5", ""]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    playtest_input.parse_action(bad)

    def test_rejects_invalid_durations(self):
        for bad in ["wait:-1", "wait:nan", "wait:inf", "wait:9999", "w:-0.1", "w:nan", "wait:"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    playtest_input.parse_action(bad)

    def test_rejects_invalid_moves(self):
        for bad in ["move:", "move:10", "move:10,20,30", "move:1.5,2", "move:99999,0"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    playtest_input.parse_action(bad)

    def test_execute_actions_emits_synchronized_events(self):
        ecodes = make_fake_ecodes()
        device = FakeDevice()
        sleeps = []
        actions = playtest_input.parse_actions(["wait:0.5", "move:12,-8", "w:1.0"])

        playtest_input.execute_actions(actions, device, ecodes, sleep_fn=sleeps.append)

        self.assertEqual(sleeps, [1, 0.5, 0.2, 1.0, 0.25])
        self.assertEqual(
            device.events,
            [
                ("write", ecodes.EV_REL, ecodes.REL_X, 12),
                ("write", ecodes.EV_REL, ecodes.REL_Y, -8),
                ("syn",),
                ("write", ecodes.EV_KEY, ecodes.KEY_W, 1),
                ("syn",),
                ("write", ecodes.EV_KEY, ecodes.KEY_W, 0),
                ("syn",),
            ],
        )

    def test_dry_run_mode(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = playtest_input.run_playtest(["--dry-run", "wait:0.5", "w:1.5", "move:40,-10", "left"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("Validated 4 action(s) (dry-run):", out)
        self.assertIn("KEY  KEY_W (1.50s)", out)
        self.assertIn("MOVE dx=40, dy=-10", out)
        self.assertIn("KEY  BTN_LEFT (0.12s)", out)

    def test_cli_help_and_error_exit_code(self):
        help_res = subprocess.run(
            [sys.executable, "playtest_input.py", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0)
        self.assertIn("Action grammar:", help_res.stdout)

        err_res = subprocess.run(
            [sys.executable, "playtest_input.py", "--dry-run", "wait:-5"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(err_res.returncode, 2)
        self.assertIn("Error:", err_res.stderr)


if __name__ == "__main__":
    unittest.main()
