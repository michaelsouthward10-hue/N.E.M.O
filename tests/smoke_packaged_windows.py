"""Launch the extracted portable NEMO.exe with disposable app data and vault.

This is intentionally separate from pytest: it verifies a real built process,
its native window, the HTTP connection, and automatic indexing on Windows.
"""
import argparse
from contextlib import closing
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

from ollama_stub import MODEL, ollama_stub


def window_for(pid, expected_title):
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    windows = []

    @callback_type
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            title = ctypes.create_unicode_buffer(user32.GetWindowTextLengthW(hwnd) + 1)
            user32.GetWindowTextW(hwnd, title, len(title))
            if title.value.startswith(expected_title):
                windows.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    return windows[0] if windows else None


def wait_for(process, predicate, description, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"NEMO.exe exited unexpectedly (code {process.returncode}) waiting for {description}")
        try:
            value = predicate()
            if value:
                print(f"PASS: {description}", flush=True)
                return value
        except (OSError, ValueError, sqlite3.Error):
            pass  # Another process may be replacing the index or initializing SQLite.
        time.sleep(0.2)
    raise TimeoutError(f"Timed out waiting for {description}")


def read_notes(data):
    indexes = list((data / "vaults").glob("*/index.json"))
    if len(indexes) != 1:
        return {}
    return json.loads(indexes[0].read_text(encoding="utf-8"))["notes"]


def database_ready(data):
    files = list((data / "conversations").glob("*.sqlite3"))
    if len(files) != 1:
        return False
    with closing(sqlite3.connect(files[0].as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        return db.execute("SELECT title FROM conversations WHERE id='default'").fetchone() == ("Main conversation",)


def close_window(process, hwnd):
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    if not user32.PostMessageW(hwnd, 0x0010, 0, 0):  # WM_CLOSE, normal application shutdown
        raise OSError("Could not close N.E.M.O. window")
    code = process.wait(timeout=20)
    if code != 0:
        raise RuntimeError(f"NEMO.exe exited with code {code}")
    print("PASS: normal application shutdown", flush=True)


def launch(exe, env, cwd):
    return subprocess.Popen([str(exe)], env=env, cwd=cwd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This test needs a Windows runner.")
    exe = args.executable.resolve(strict=True)
    title = f"N.E.M.O {args.version}"

    with tempfile.TemporaryDirectory(prefix="nemo-packaged-smoke-") as folder, ollama_stub() as server:
        root = Path(folder)
        vault = root / "test vault"
        vault.mkdir()
        a = vault / "Asterion.md"
        a.write_text("Asterion guards the silver gates.", encoding="utf-8")
        b = vault / "Gate.md"
        b.write_text("A gate linked to [[Asterion]].", encoding="utf-8")

        roaming, local = root / "Roaming", root / "Local"
        config = roaming / "NEMO"
        config.mkdir(parents=True)
        data = local / "NEMO"
        local.mkdir()
        # JSON is a valid YAML document and avoids Windows path escaping.
        (config / "settings.yaml").write_text(json.dumps({
            "vault": {"path": str(vault)},
            "ai": {"endpoint": server.endpoint, "model": MODEL},
            "indexing": {"automatic": True, "interval_seconds": 5},
        }), encoding="utf-8")
        env = dict(os.environ, APPDATA=str(roaming), LOCALAPPDATA=str(local))
        process = launch(exe, env, root)
        try:
            hwnd = wait_for(process, lambda: window_for(process.pid, title), "packaged native window")
            wait_for(process, lambda: any(method == "GET" and path == "/api/tags" for method, path, _ in server.snapshot()),
                     "packaged Ollama model discovery over HTTP")
            wait_for(process, lambda: database_ready(data), "packaged SQLite conversation initialization")
            wait_for(process, lambda: set(read_notes(data)) == {"Asterion.md", "Gate.md"}, "automatic vault indexing")
            assert read_notes(data)["Asterion.md"]["text"] == "Asterion guards the silver gates."

            a.write_text("Asterion now guards the golden gates.", encoding="utf-8")
            b.unlink()
            (vault / "New.md").write_text("A new synthetic note.", encoding="utf-8")
            wait_for(process, lambda: (
                set(read_notes(data)) == {"Asterion.md", "New.md"}
                and read_notes(data)["Asterion.md"]["text"] == "Asterion now guards the golden gates."
            ), "incremental index updates after add/edit/delete")
            close_window(process, hwnd)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)

        before = len(server.snapshot())
        process = launch(exe, env, root)
        try:
            hwnd = wait_for(process, lambda: window_for(process.pid, title), "packaged restart")
            wait_for(process, lambda: len(server.snapshot()) > before, "model discovery after restart")
            assert database_ready(data)
            assert set(read_notes(data)) == {"Asterion.md", "New.md"}
            print("PASS: local index and conversation database survive restart", flush=True)
            close_window(process, hwnd)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
