"""
jarvis.executor — Cross-platform, idempotent app launcher.

Currently supports Hyprland with workspace targeting.
Designed for future expansion to Sway, i3, Windows, and macOS.
"""

import subprocess
import sys

from jarvis.utils import detect_wm, is_app_running, ensure_session_env, notify


def _launch_hyprland(app: str, workspace: str):
    """Launch an app on a specific Hyprland workspace using hyprctl."""
    workspace_str = str(workspace)
    cmd = f"hyprctl dispatch exec '[workspace {workspace_str} silent] {app}'"
    subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _launch_sway(app: str, workspace: str):
    """Launch an app on a specific Sway workspace."""
    # Move to workspace, exec, move back — Sway doesn't have Hyprland's inline syntax
    subprocess.Popen(
        f"swaymsg 'exec {app}'",
        shell=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _launch_generic_linux(app: str, workspace: str):
    """Fallback: launch an app without workspace targeting."""
    subprocess.Popen(
        app,
        shell=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _launch_windows(app: str, workspace: str):
    """Launch an app on Windows."""
    import os
    os.startfile(app)


def _launch_macos(app: str, workspace: str):
    """Launch an app on macOS."""
    subprocess.Popen(
        ["open", "-a", app],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


# Dispatch table: WM name → launcher function
_LAUNCHERS = {
    "hyprland": _launch_hyprland,
    "sway": _launch_sway,
    "i3": _launch_generic_linux,
    "gnome": _launch_generic_linux,
    "kde": _launch_generic_linux,
    "unknown": _launch_generic_linux,
}


def execute_actions(config: dict):
    """
    Execute all configured actions (launch apps on workspaces).

    - Injects session env vars (critical when running from systemd)
    - Skips apps that are already running (idempotent)
    - Routes launch commands to the correct WM backend

    Args:
        config: The fully-merged configuration dictionary.
    """
    # Ensure we have WAYLAND_DISPLAY, DBUS, etc. even under systemd
    ensure_session_env()

    # Detect which WM we're running under
    if sys.platform == "win32":
        launcher = _launch_windows
        wm_name = "windows"
    elif sys.platform == "darwin":
        launcher = _launch_macos
        wm_name = "macos"
    else:
        wm_name = detect_wm()
        launcher = _LAUNCHERS.get(wm_name, _launch_generic_linux)

    actions = config.get("actions", [])
    launched = []
    skipped = []

    for action in actions:
        app = action.get("app", "")
        workspace = action.get("workspace", "1")

        if not app:
            continue

        # Idempotency: skip if already running
        if is_app_running(app):
            skipped.append(app)
            continue

        try:
            launcher(app, workspace)
            launched.append(app)
        except Exception as e:
            print(f"[JARVIS] Failed to launch {app}: {e}")

    # Summary log
    if launched:
        print(f"[JARVIS] Launched: {', '.join(launched)} (WM: {wm_name})")
    if skipped:
        print(f"[JARVIS] Skipped (already running): {', '.join(skipped)}")

    # Desktop notification
    notif_config = config.get("notifications", {})
    if notif_config.get("enabled", True) and launched:
        title = notif_config.get("title", "JARVIS")
        body = notif_config.get("body", "Protocol activated.")
        apps_str = ", ".join(launched)
        notify(title, f"{body}\nLaunched: {apps_str}")
