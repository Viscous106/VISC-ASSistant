"""
jarvis.utils — WM detection, process checking, and environment helpers.
"""

import os
import re
import shutil
import subprocess


def detect_wm() -> str:
    """
    Detect the current window manager / compositor.

    Returns one of: "hyprland", "sway", "i3", "gnome", "kde", "unknown"
    """
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    session = os.environ.get("DESKTOP_SESSION", "").lower()

    for indicator in (desktop, session):
        if "hyprland" in indicator:
            return "hyprland"
        if "sway" in indicator:
            return "sway"
        if "i3" in indicator:
            return "i3"
        if "gnome" in indicator:
            return "gnome"
        if "kde" in indicator or "plasma" in indicator:
            return "kde"

    return "unknown"


def detect_session_type() -> str:
    """Returns 'wayland' or 'x11'."""
    return os.environ.get("XDG_SESSION_TYPE", "x11").lower()


def get_wayland_display() -> str:
    """
    Get the current Wayland display socket name.
    Falls back to 'wayland-0' if unset.
    """
    return os.environ.get("WAYLAND_DISPLAY", "wayland-0")


def is_app_running(app_name: str) -> bool:
    """
    Check if a process with the given name is already running.

    Extracts the binary name from a command string (e.g., "kitty -e tmux" → "kitty")
    and checks via `pgrep -x`.
    """
    binary = app_name.strip().split()[0]
    # Resolve to the base binary name if it's a full path
    binary = os.path.basename(binary)

    try:
        result = subprocess.run(
            ["pgrep", "-x", binary],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return result.returncode == 0
    except FileNotFoundError:
        # pgrep not available (shouldn't happen on Arch, but be safe)
        return False


def get_user_session_env() -> dict:
    """
    Read environment variables from the running Hyprland session.

    When running under systemd, the service process may not inherit
    DISPLAY, WAYLAND_DISPLAY, etc. This function reads them from
    the actual Hyprland process's /proc/<pid>/environ.

    Returns a dict of key environment variables.
    """
    env_vars = {}
    try:
        result = subprocess.run(
            ["pgrep", "-x", "Hyprland"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return env_vars

        pid = result.stdout.strip().split("\n")[0]
        environ_path = f"/proc/{pid}/environ"

        if not os.path.isfile(environ_path):
            return env_vars

        with open(environ_path, "r") as f:
            environ_data = f.read()

        # /proc/<pid>/environ uses null bytes as separators
        for entry in environ_data.split("\0"):
            if "=" in entry:
                key, _, value = entry.partition("=")
                if key in (
                    "DISPLAY",
                    "WAYLAND_DISPLAY",
                    "XDG_RUNTIME_DIR",
                    "DBUS_SESSION_BUS_ADDRESS",
                    "XDG_CURRENT_DESKTOP",
                    "XDG_SESSION_TYPE",
                ):
                    env_vars[key] = value

    except (PermissionError, OSError):
        pass

    return env_vars


def ensure_session_env():
    """
    Inject missing session environment variables into the current process.
    This is critical when running under systemd, where graphical env vars
    are not inherited.
    """
    needed = ["WAYLAND_DISPLAY", "DISPLAY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"]
    missing = [v for v in needed if v not in os.environ]

    if not missing:
        return  # All present, nothing to do

    session_env = get_user_session_env()
    for key, value in session_env.items():
        if key not in os.environ:
            os.environ[key] = value


def notify(title: str, body: str):
    """Send a desktop notification via notify-send."""
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(
                ["notify-send", "-a", title, "-u", "normal", title, body],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass
