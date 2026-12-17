"""Regression coverage for the issues found in the v1.1.0 development audit."""
from pathlib import Path
import threading

import pytest
import yaml

from nemo.ai.chat import NemoChat
from nemo.core import config, system
from nemo.core.scanner import VaultScanner
from nemo.search.ranking import passages
from nemo.search.search_engine import SearchEngine
from nemo.services.router import QuestionRouter
from nemo.version import APP_VERSION
from test_chat_routing import FakeAI
from test_vault_storage import write_note


@pytest.mark.parametrize("phrase", ["new notebook ideas", "create notes for me", "new note ideas", "/notebook ideas", "new note:"])
def test_ordinary_phrases_and_empty_commands_cannot_write_notes(tmp_path, phrase):
    chat = NemoChat(FakeAI(), vault_path=tmp_path)
    chat.ask(phrase)
    assert not list(tmp_path.glob("*.md"))


@pytest.mark.parametrize("mode", ["Find connections", "Develop idea", "Summarize topic"])
def test_other_oracle_modes_are_read_only(tmp_path, mode):
    chat = NemoChat(FakeAI(), vault_path=tmp_path)
    chat.ask("new note: A draft", mode=mode)
    assert not list(tmp_path.glob("*.md"))


@pytest.mark.parametrize("command", ["new note: A draft", "CREATE NOTE: A draft", "/note A draft", "/note: A draft"])
def test_explicit_command_still_writes_without_overwriting(tmp_path, command):
    chat = NemoChat(FakeAI(), vault_path=tmp_path)
    result = chat.ask(command)
    note = tmp_path / "A draft.md"
    assert "Created the note" in result["answer"]
    original = note.read_bytes()
    assert "already exists" in chat.ask(command)["answer"]
    assert note.read_bytes() == original


@pytest.mark.parametrize("command", ["/note", "/note :", "/note:"])
def test_empty_slash_commands_do_not_write(tmp_path, command):
    chat = NemoChat(FakeAI(), vault_path=tmp_path)
    assert "give the new note a title" in chat.ask(command)["answer"]
    assert not list(tmp_path.glob("*.md"))


def test_unbound_chat_never_writes_to_a_previous_vault(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "load_settings", lambda: {"vault": {"path": str(tmp_path)}})
    chat = NemoChat(FakeAI(), vault_path="")
    assert "couldn't find" in chat.ask("new note: Do not write")["answer"]
    assert not list(tmp_path.glob("*.md"))


@pytest.fixture
def graph_chat(tmp_path):
    vault = tmp_path / "vault"
    write_note(vault, "Archangel Michael.md", "---\naliases: [The Protector]\n---\nMichael is linked to [[God]].")
    write_note(vault, "God.md", "God is linked to [[Lucifer]].")
    write_note(vault, "Lucifer.md", "A fallen angel.")
    VaultScanner(vault).scan()
    return NemoChat(FakeAI(), vault_path=vault)


@pytest.mark.parametrize("question,mode", [
    ("michael and lucifer", "Find connections"),
    ("Show connections between Michael and Lucifer", "Ask"),
    ("how is archangel michael connected to lucifer?", "Ask"),
    ("the protector and lucifer", "Find connections"),
])
def test_relationship_queries_resolve_real_indexed_mentions(graph_chat, question, mode):
    result = graph_chat.ask(question, mode=mode)
    assert result["sources"] == ["Archangel Michael.md", "God.md", "Lucifer.md"]
    assert not graph_chat.ai.prompts


def test_relationship_comparison_stays_general(graph_chat):
    assert graph_chat.router.route("Compare Michael and Lucifer's relationship") == "general"
    assert QuestionRouter().parser.detect_intent("unrelatedness") == "general"


def test_relationship_ambiguity_requires_qualified_path(tmp_path):
    write_note(tmp_path, "Angels/Michael.md", "[[Lucifer]]")
    write_note(tmp_path, "Mortals/Michael.md", "An unrelated human.")
    write_note(tmp_path, "Lucifer.md", "A fallen angel.")
    VaultScanner(tmp_path).scan()
    chat = NemoChat(FakeAI(), vault_path=tmp_path)
    result = chat.ask("michael and lucifer", mode="Find connections")
    assert "Which note" in result["answer"]
    assert "Angels/Michael.md" in result["answer"]
    assert "Mortals/Michael.md" in result["answer"]
    assert not result["sources"]
    assert chat.ask("Angels/Michael.md and lucifer", mode="Find connections")["sources"] == [
        "Angels/Michael.md", "Lucifer.md",
    ]


def test_three_relationship_entities_ask_for_two(graph_chat):
    result = graph_chat.ask("Michael, God and Lucifer", mode="Find connections")
    assert "Which two" in result["answer"]
    assert not result["sources"]


@pytest.mark.parametrize("question", ["Who is his brother?", "What are their powers?", "Where did he go?"])
def test_model_planning_failure_resolves_possessive_followups(graph_chat, question):
    graph_chat.memory.add("user", "Tell me about Michael.")
    graph_chat.memory.add("assistant", "An archangel", ["Archangel Michael.md"])
    graph_chat.memory.add("user", question)
    plan = graph_chat._prepare_question(question, threading.Event())
    assert "Archangel Michael.md" in plan["resolved_question"]
    assert not plan["clarification"]


def test_planning_exception_uses_possessive_fallback(graph_chat):
    class FailedPlanner:
        def plan_question(self, *args):
            raise RuntimeError("Ollama planning unavailable")
    graph_chat.ai = FailedPlanner()
    graph_chat.memory.add("assistant", "An archangel", ["Archangel Michael.md"])
    graph_chat.memory.add("user", "Who is his brother?")
    plan = graph_chat._prepare_question("Who is his brother?", threading.Event())
    assert "Archangel Michael.md" in plan["resolved_question"]


def test_possessive_with_multiple_sources_requests_clarification(graph_chat):
    graph_chat.memory.add("assistant", "Two characters", ["Michael", "Lucifer"])
    result = graph_chat.ask("Who is his brother?")
    assert "Which character" in result["answer"]
    assert not graph_chat.ai.prompts


@pytest.fixture
def settings_path(tmp_path, monkeypatch):
    file = tmp_path / "settings.yaml"
    monkeypatch.setattr(config, "CONFIG_PATH", file)
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    return file


@pytest.mark.parametrize("raw", [b"ai: null\n", b"ai: [broken\n", b"\xff\xfe\xff"])
def test_invalid_settings_are_backed_up_before_recovery(settings_path, raw):
    settings_path.write_bytes(raw)
    settings = config.load_settings()
    assert settings["ai"]["endpoint"] == "http://localhost:11434"
    backups = list(settings_path.parent.glob("settings.yaml.invalid-*"))
    assert len(backups) == 1 and backups[0].read_bytes() == raw
    assert config.recovery_notice()
    assert yaml.safe_load(settings_path.read_text())["ai"]["model"] == "qwen3:8b"
    assert config.load_settings() == settings
    assert not config.recovery_notice()
    assert len(list(settings_path.parent.glob("settings.yaml.invalid-*"))) == 1


def test_recovery_keeps_valid_settings_and_resets_invalid_fields(settings_path):
    settings_path.write_text(
        "vault:\n  path: D:/My Vault\nai:\n  model: custom-model\n  endpoint: nope\n  context_tokens: true\n"
        "indexing:\n  automatic: 'false'\n  interval_seconds: -1\n", encoding="utf-8")
    settings = config.load_settings()
    assert settings["vault"]["path"] == "D:/My Vault"
    assert settings["ai"]["model"] == "custom-model"
    assert settings["ai"]["context_tokens"] == 8192
    assert settings["ai"]["endpoint"] == "http://localhost:11434"
    assert settings["indexing"]["automatic"] is True
    assert settings["indexing"]["interval_seconds"] == 10
    assert settings["project"]["version"] == APP_VERSION


def test_atomic_settings_save_failure_keeps_previous_bytes(settings_path, monkeypatch):
    original = b"vault:\n  path: old\n"
    settings_path.write_bytes(original)
    def fail(*args):
        raise OSError("simulated replace failure")
    monkeypatch.setattr(config.os, "replace", fail)
    with pytest.raises(OSError):
        config.save_settings(config.DEFAULT_SETTINGS)
    assert settings_path.read_bytes() == original
    assert not list(settings_path.parent.glob(".settings-*.tmp"))


def test_recovery_does_not_replace_original_when_backup_fails(settings_path, monkeypatch):
    raw = b"ai: null"
    settings_path.write_bytes(raw)
    def fail(*args):
        raise OSError("simulated backup failure")
    monkeypatch.setattr(config, "_backup", fail)
    assert config.load_settings()["ai"]["model"] == "qwen3:8b"
    assert settings_path.read_bytes() == raw
    assert "in memory only" in config.recovery_notice()


def test_truncated_retrieval_cites_only_represented_lines(tmp_path):
    write_note(tmp_path, "Lore.md", "Uniqueoracle first line\nSecond line\nThird line\n")
    VaultScanner(tmp_path).scan()
    item = SearchEngine(tmp_path).retrieve("Uniqueoracle", limit=1, max_chars=12)[0]
    assert item["text"] == "Uniqueoracle"
    assert (item["start_line"], item["end_line"]) == (1, 1)
    assert item["truncated"] is True


def test_split_long_passages_have_correct_source_lines():
    note = {"title": "Lore", "text": "a" * 20 + "\nSecond\nThird"}
    chunks = passages(note, "Lore", max_chars=8)
    source_lines = note["text"].splitlines()
    for chunk in chunks:
        assert chunk["text"].rstrip("\n") in "\n".join(source_lines[chunk["start_line"] - 1:chunk["end_line"]])
    assert chunks[-1]["start_line"] >= 2


def test_unconfigured_system_does_not_scan_working_directory(monkeypatch):
    monkeypatch.setattr(system, "load_settings", lambda: config.DEFAULT_SETTINGS)
    manager = system.SystemManager()
    assert not manager.check_vault()
    with pytest.raises(FileNotFoundError, match="Choose an existing"):
        manager.scan_vault()


def test_version_matches_bundled_settings():
    file = Path(__file__).resolve().parents[1] / "config" / "settings.yaml"
    assert yaml.safe_load(file.read_text())["project"]["version"] == APP_VERSION
    assert config.DEFAULT_SETTINGS["project"]["version"] == APP_VERSION


def test_cli_import_and_status_are_safe(monkeypatch, capsys):
    from nemo import cli
    monkeypatch.setattr(cli, "load_settings", lambda: config.DEFAULT_SETTINGS)
    monkeypatch.setattr(system, "load_settings", lambda: config.DEFAULT_SETTINGS)
    monkeypatch.setattr(cli, "recovery_notice", lambda: "")
    monkeypatch.setattr(cli.SystemManager, "status", lambda self: {"vault": False, "ollama": False})
    commands = iter(["status", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    cli.main()
    output = capsys.readouterr().out
    assert APP_VERSION in output
    assert "Vault: Not selected or unavailable" in output
    assert "Ollama: Offline" in output
    assert "TYPE:" not in output and "VALUE:" not in output
