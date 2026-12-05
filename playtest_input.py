# ==============================================================================
# Program: playtest_input.py
# Programmer: Ethan-da-Tech-Wizard
# Last Modified: November 18, 2026
# Purpose: Headless automated gameplay testing input driver for Unreal Engine.
#          Creates a virtual Linux uinput hardware device using python-evdev,
#          translates command-line input script commands (wait, move, key press,
#          mouse buttons) into hardware input events, and synchronizes events
#          with the running game process for repeatable regression testing.
# ==============================================================================

# How this file fits the project
# ------------------------------
# ironfront-tooling holds the helper tooling for the IronFront game project. This is its one script: a
# test driver that plays a game by typing keys and moving the mouse the way a person would, but from a
# command line. Because it feeds the operating system's own input layer (not the game's code), it works
# with any game or window and needs no support from the game, which suits automated, repeatable
# "playtest" runs on a Linux machine. Nothing else in this repository imports it.
#
# Inputs : positional command-line "actions", executed left to right (grammar in run_playtest below).
#          Example: python3 playtest_input.py wait:2 w:1.5 move:40,-10 left enter
#          Use --dry-run to validate and preview parsed actions without touching /dev/uinput.
# Outputs: none on stdout during live injection (or parsed action summary with --dry-run); the effect
#          in live mode is the key and mouse events the game receives.
# Needs  : Linux, the python-evdev package, and permission to open /dev/uinput (typically root or a
#          udev rule that grants the user access). On other systems the script prints a notice unless
#          invoked with --dry-run or --help.
# Limits : only the keys listed in `SUPPORTED_KEY_NAMES` / `keys` below can be pressed.

import argparse
import math
import sys
import time

# evdev is Linux-only. Importing inside try/except lets the file be syntax-checked, tested, and
# dry-run on macOS/Windows or CI without the package.
try:
    from evdev import UInput, ecodes as e
except ImportError:
    # Fall back to None markers; run_playtest() checks them and explains the problem instead of crashing.
    UInput = None
    e = None

# Explicit allowlist of supported action key/button names mapped to evdev ecode attribute names.
# Using an explicit allowlist prevents arbitrary getattr() lookups on evdev.ecodes and guarantees
# every accepted action corresponds to a key capability registered on the virtual uinput device.
SUPPORTED_KEY_ECODES = {
    "enter": "KEY_ENTER",
    "esc": "KEY_ESC",
    "w": "KEY_W",
    "a": "KEY_A",
    "s": "KEY_S",
    "d": "KEY_D",
    "1": "KEY_1",
    "2": "KEY_2",
    "3": "KEY_3",
    "4": "KEY_4",
    "g": "KEY_G",
    "r": "KEY_R",
    "e": "KEY_E",
    "q": "KEY_Q",
    "tab": "KEY_TAB",
    "leftshift": "KEY_LEFTSHIFT",
    "space": "KEY_SPACE",
    "c": "KEY_C",
    "left": "BTN_LEFT",
    "right": "BTN_RIGHT",
}

MAX_DURATION_SECONDS = 300.0
MAX_MOVE_DELTA = 10000

# Hardware key codes registered to the virtual uinput device
# These ecodes define the input capability bitmask advertised to the Linux kernel.
# The kernel creates a virtual character device (/dev/input/eventX) matching these specs.
#
# The list is the game's complete control set: Enter/Esc for menus, WASD for movement, number keys,
# G/R/E/Q/C/Tab/Shift/Space for in-game actions, and the left/right mouse buttons. A key that is not
# registered here cannot be sent later, because the kernel rejects events the device never declared.
# Add a code to SUPPORTED_KEY_ECODES above before using a new key in an action.
if e:
    keys = [getattr(e, ecode_name) for ecode_name in SUPPORTED_KEY_ECODES.values()]
else:
    # Without evdev there are no ecodes; an empty list keeps the module importable.
    keys = []


def _parse_duration(raw_value, label):
    """Parse and validate a finite, non-negative duration in seconds."""
    try:
        seconds = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"Invalid {label} duration: {raw_value!r}") from exc
    if not math.isfinite(seconds) or seconds < 0 or seconds > MAX_DURATION_SECONDS:
        raise ValueError(
            f"{label.capitalize()} duration must be between 0 and {MAX_DURATION_SECONDS} seconds, got {raw_value!r}"
        )
    return seconds


def parse_action(arg):
    """Parse and validate a single CLI action token into a structured tuple.

    Returns:
        ("wait", seconds)
        ("move", x, y)
        ("key", ecode_name, duration)
    """
    if not arg or not isinstance(arg, str):
        raise ValueError("Action must be a non-empty string.")

    if arg.startswith("wait:"):
        parts = arg.split(":")
        if len(parts) != 2 or not parts[1]:
            raise ValueError(f"Malformed wait action: {arg!r} (expected wait:<seconds>)")
        return ("wait", _parse_duration(parts[1], "wait"))

    if arg.startswith("move:"):
        parts = arg.split(":")
        if len(parts) != 2 or not parts[1]:
            raise ValueError(f"Malformed move action: {arg!r} (expected move:<x>,<y>)")
        coords = parts[1].split(",")
        if len(coords) != 2:
            raise ValueError(f"Malformed move coordinates: {arg!r} (expected move:<x>,<y>)")
        try:
            x, y = int(coords[0]), int(coords[1])
        except ValueError as exc:
            raise ValueError(f"Move coordinates must be integers: {arg!r}") from exc
        if abs(x) > MAX_MOVE_DELTA or abs(y) > MAX_MOVE_DELTA:
            raise ValueError(
                f"Move delta out of range (-{MAX_MOVE_DELTA}..{MAX_MOVE_DELTA}): {arg!r}"
            )
        return ("move", x, y)

    parts = arg.split(":")
    if len(parts) > 2 or not parts[0]:
        raise ValueError(f"Malformed key action: {arg!r} (expected <key>[:<duration>])")
    key_name = parts[0].lower()
    if key_name not in SUPPORTED_KEY_ECODES:
        allowed = ", ".join(sorted(SUPPORTED_KEY_ECODES))
        raise ValueError(f"Unsupported key {parts[0]!r}. Allowed keys: {allowed}")
    duration = _parse_duration(parts[1], "key") if len(parts) == 2 else 0.12
    return ("key", SUPPORTED_KEY_ECODES[key_name], duration)


def parse_actions(args):
    """Parse and validate a sequence of CLI action tokens."""
    return [parse_action(arg) for arg in args]


def build_arg_parser():
    """Build the CLI argument parser for playtest_input."""
    parser = argparse.ArgumentParser(
        prog="playtest_input.py",
        description=(
            "Headless automated gameplay testing input driver for Linux uinput. "
            "Executes timed keyboard and mouse actions left-to-right."
        ),
        epilog=(
            "Action grammar:\n"
            "  wait:<seconds>      Sleep pause between steps (0..300s)\n"
            "  move:<x>,<y>        Relative mouse delta (-10000..10000)\n"
            "  <key>[:<duration>]  Key/button hold (default 0.12s)\n\n"
            "Example:\n"
            "  python3 playtest_input.py --dry-run wait:1 w:1.5 move:40,-10 left enter"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print parsed actions without opening /dev/uinput.",
    )
    parser.add_argument(
        "actions",
        nargs="*",
        help="Sequence of actions to execute (wait:<sec>, move:<x>,<y>, <key>[:<sec>]).",
    )
    return parser


def execute_actions(parsed_actions, device, ecodes_mod, sleep_fn=time.sleep):
    """Emit validated actions onto an open uinput-compatible device."""
    # Initial stabilization pause to let game window acquire OS focus. It also gives the desktop time to
    # notice the new device; events sent in the first moments after creation are often dropped.
    sleep_fn(1)
    for action in parsed_actions:
        kind = action[0]
        if kind == "wait":
            sleep_fn(action[1])
        elif kind == "move":
            _, x, y = action
            device.write(ecodes_mod.EV_REL, ecodes_mod.REL_X, x)
            device.write(ecodes_mod.EV_REL, ecodes_mod.REL_Y, y)
            # One SYN_REPORT after both axes so the game sees a single diagonal movement.
            device.syn()
            sleep_fn(0.2)
        elif kind == "key":
            _, ecode_name, duration = action
            code = getattr(ecodes_mod, ecode_name)
            # Press key down (value 1), wait, release key up (value 0), and sync.
            device.write(ecodes_mod.EV_KEY, code, 1)
            device.syn()
            try:
                sleep_fn(duration)
            finally:
                device.write(ecodes_mod.EV_KEY, code, 0)
                device.syn()
            # Fixed gap between actions to prevent frame-poll merging.
            sleep_fn(0.25)


def run_playtest(argv=None):
    """
    Parses command-line action arguments and delivers hardware inputs to the uinput device.

    Architecture & Kernel Invariants:
      1. Virtual Device Initialization:
         Registers an unprivileged user-space input device with EV_KEY (keys/buttons)
         and EV_REL (relative axes: X, Y, WHEEL) capabilities.
      2. Event Synchronization (SYN_REPORT):
         Linux input devices batch changes. Emitting EV_KEY or EV_REL alone does not
         deliver events to consumers until device.syn() generates an EV_SYN packet.
         This guarantees that multi-axis movements or chorded key strokes arrive
         in a single atomic input frame in the game engine loop.
      3. Action Grammar:
         - 'wait:<seconds>'    : Sleep pause between sequential test steps.
         - 'move:<x>,<y>'      : Relative mouse delta injection for aim/camera control.
         - '<key>[:<duration>]': Keydown -> wait -> keyup state cycle with hardware debounce.

    Raises:
        ValueError: for an unknown key name or malformed wait:/move:/duration field.
    """
    parser = build_arg_parser()
    ns = parser.parse_args(sys.argv[1:] if argv is None else argv)

    # Validate all actions upfront before opening /dev/uinput so malformed input never partially runs.
    parsed_actions = parse_actions(ns.actions)

    if ns.dry_run:
        print(f"Validated {len(parsed_actions)} action(s) (dry-run):")
        for idx, action in enumerate(parsed_actions, start=1):
            if action[0] == "wait":
                print(f"  {idx}. WAIT {action[1]:.2f}s")
            elif action[0] == "move":
                print(f"  {idx}. MOVE dx={action[1]}, dy={action[2]}")
            elif action[0] == "key":
                print(f"  {idx}. KEY  {action[1]} ({action[2]:.2f}s)")
        return 0

    # Guard for machines without python-evdev: report and return, so the script never half-runs.
    if not UInput or not e:
        print("evdev module required for live hardware input injection (Linux uinput environment).")
        return 1

    if not parsed_actions:
        return 0

    # Initialize the virtual hardware device with keyboard and relative mouse capabilities.
    # The context manager guarantees the device is destroyed on exit, even after an exception, so no
    # stale virtual keyboard stays registered with the kernel.
    try:
        uinput_cm = UInput(
            {e.EV_KEY: keys, e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL]},
            name="IronFront playtest input",
        )
    except PermissionError:
        print(
            "Permission denied opening /dev/uinput. Grant your user access via a least-privilege udev rule "
            "(for example, adding your account to the 'input' or 'uinput' group) instead of running as root.",
            file=sys.stderr,
        )
        return 1

    with uinput_cm as device:
        execute_actions(parsed_actions, device, e)
    return 0


# Entry point; the module can still be imported (for example to check `keys`) without sending any input.
if __name__ == "__main__":
    try:
        sys.exit(run_playtest())
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(2)
