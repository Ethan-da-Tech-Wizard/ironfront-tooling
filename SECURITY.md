# Security Policy

## Reporting a Vulnerability

Please report security vulnerabilities privately through GitHub Security Advisories:

- https://github.com/Ethan-da-Tech-Wizard/ironfront-tooling/security/advisories/new

Please do not open public issues for suspected security vulnerabilities. Include reproduction steps, the affected file(s), and any relevant Linux kernel or `python-evdev` version details.

## Trust Boundary: Local Linux `uinput` / `evdev`

`playtest_input.py` is a **local development and automated playtest helper** that injects synthetic keyboard and mouse events through the Linux kernel `uinput` subsystem (`/dev/uinput`) via `python-evdev`.

Keep the following trust boundary in mind:

- **Trusted local operator only:** Action arguments passed on the command line directly drive real OS-level keyboard and pointer events. Never pass untrusted or remotely supplied arguments to `playtest_input.py`.
- **Focused window receives input:** Events emitted through `/dev/uinput` are delivered by the compositor/display server to whichever window currently holds input focus. Only run the script when the intended playtest target is focused, or inside an isolated test session.
- **Least-privilege device access:** Opening `/dev/uinput` requires write permission to the device node. Prefer granting scoped group access via a `udev` rule (for example, an `input` or `uinput` group) rather than running the script as `root`.
- **Allowlisted key capabilities:** The virtual device only registers the explicit `EV_KEY` codes declared in `keys` and relative mouse axes (`REL_X`, `REL_Y`, `REL_WHEEL`), and releases the virtual device on exit.
- **No network surface:** The script does not open sockets, listen on ports, or execute external shell commands.
