# Iron Front Playtest Input

[![CI](https://github.com/Ethan-da-Tech-Wizard/ironfront-tooling/actions/workflows/ci.yml/badge.svg)](https://github.com/Ethan-da-Tech-Wizard/ironfront-tooling/actions/workflows/ci.yml)

A small Linux `uinput` helper that sends timed keyboard and mouse actions to a focused playtest window.

**Status:** Development helper  
**Built with:** Python, `python-evdev`, Linux `uinput`

[Project guide](docs/PROJECT_GUIDE.md) · [Every file explained](docs/FILE_GUIDE.md) · [Licenses and dependencies](docs/LICENSE_REVIEW.md) · [Security policy](SECURITY.md)

## Quickstart

Requires Linux, Python 3, `python-evdev`, and write access to `/dev/uinput` (prefer a scoped `udev` rule / group membership over running as `root`).

```bash
pip install evdev
python3 playtest_input.py wait:2 w:1.5 move:40,-10 left enter
```

Action grammar:
- `wait:<seconds>` — pause between inputs
- `move:<x>,<y>` — relative mouse delta (`REL_X`, `REL_Y`)
- `<key>[:<duration>]` — press and release a registered key or mouse button (`left`, `right`, default `0.12` s)

## Start here

- [playtest_input.py](playtest_input.py) — Send short test inputs to the focused Unreal playtest through Linux `uinput`.

[Detailed setup, usage, and development notes](PROJECT_NOTES.md) preserve the previous project documentation.

## Repository layout

| Path | Role |
| --- | --- |
| [playtest_input.py](playtest_input.py) | Linux `uinput`/`evdev` playtest input driver. |
| [docs/](docs/) | Project documentation, decisions, and reference material (5 tracked entries). |
| [SECURITY.md](SECURITY.md) | Vulnerability reporting and `uinput`/`evdev` trust boundary. |

## Scope and trust boundary

This repository contains the local input helper only. Invoking `playtest_input.py` injects real OS-level keyboard and mouse events into whichever window currently has focus. Treat command-line arguments as trusted local input only, use least-privilege `/dev/uinput` permissions, and see [SECURITY.md](SECURITY.md) for full details.

## License

Original project code retains **MIT** terms in [LICENSE](LICENSE). Third-party libraries, media, data, models, and tools retain their own terms. See the [license review](docs/LICENSE_REVIEW.md) and [dependency inventory](docs/DEPENDENCIES.csv).
