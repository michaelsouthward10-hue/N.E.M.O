"""Desktop integration with real HTTP, SQLite, Tk and a temporary Markdown vault."""
import time

from nemo import gui
from nemo.core.scanner import VaultScanner
from conftest import clear_tk
from ollama_stub import ANSWER, MODEL, ollama_stub


def wait_for(root, predicate, description, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root.update()
        if predicate():
            return
        time.sleep(0.025)
    raise AssertionError(f"Timed out waiting for {description}")


def test_desktop_real_http_retrieval_note_creation_and_reopen(tmp_path, monkeypatch, tk_root):
    vault = tmp_path / "integration vault"
    vault.mkdir()
    original = vault / "Asterion.md"
    original.write_text("# Asterion\nAsterion guards the silver gates.\n", encoding="utf-8")
    VaultScanner(vault).scan()

    # The HTTP client itself is not mocked. Only the configured endpoint and
    # the model's responses are synthetic; no private notes or model downloads.
    with ollama_stub() as server:
        settings = {
            "vault": {"path": str(vault)},
            "ai": {"endpoint": server.endpoint, "model": MODEL, "context_tokens": 4096},
            "indexing": {"automatic": False},
        }
        monkeypatch.setattr(gui, "load_settings", lambda: settings)
        app = gui.NemoDesktopApp(tk_root)
        try:
            wait_for(tk_root, lambda: "model connected" in app.status_var.get(), "Ollama model readiness")

            app.prompt_var.set("Who is Asterion?")
            app.send_button.invoke()
            wait_for(tk_root, lambda: not app.busy, "streamed chat response")
            transcript = app.transcript.get("1.0", "end")
            assert ANSWER in transcript
            assert "[S1] Asterion (cited)" in transcript
            assert app.transcript.tag_ranges("source-link-0")

            calls = server.snapshot()
            assert any(method == "GET" and path == "/api/tags" for method, path, _ in calls)
            plans = [p for method, path, p in calls if method == "POST" and p.get("format") == "json"]
            replies = [p for method, path, p in calls if method == "POST" and not p.get("format")]
            assert plans and replies
            assert "Who is Asterion?" in plans[0]["prompt"]
            assert "Asterion guards the silver gates." in replies[0]["prompt"]
            assert "[S1] Asterion.md" in replies[0]["prompt"]
            assert replies[0]["stream"] is True

            app.prompt_var.set("new notebook ideas")
            app.send_button.invoke()
            wait_for(tk_root, lambda: not app.busy, "ordinary question")
            assert sorted(p.name for p in vault.glob("*.md")) == ["Asterion.md"]

            app.prompt_var.set("new note: Asterion profile")
            app.send_button.invoke()
            wait_for(tk_root, lambda: not app.busy, "explicit note command")
            created = vault / "Asterion profile.md"
            text = created.read_text(encoding="utf-8")
            assert ANSWER in text and "[[Asterion]]" in text
            assert "Created the note 'Asterion profile'" in app.transcript.get("1.0", "end")

            app.prompt_var.set("new note: Asterion profile")
            app.send_button.invoke()
            wait_for(tk_root, lambda: not app.busy, "duplicate note protection")
            assert created.read_text(encoding="utf-8") == text
            assert "already exists" in app.transcript.get("1.0", "end")
            assert original.read_text(encoding="utf-8") == "# Asterion\nAsterion guards the silver gates.\n"
        finally:
            app._closed = True
            app.cancel_event.set()
            clear_tk(tk_root)

        reopened = gui.NemoDesktopApp(tk_root)
        try:
            wait_for(tk_root, lambda: "model connected" in reopened.status_var.get(), "reopened model readiness")
            transcript = reopened.transcript.get("1.0", "end")
            assert "Who is Asterion?" in transcript
            assert ANSWER in transcript
            assert "Created the note 'Asterion profile'" in transcript
            assert reopened.chat.memory.history
        finally:
            reopened._closed = True
            reopened.cancel_event.set()
            clear_tk(tk_root)
