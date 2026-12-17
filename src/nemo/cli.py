"""Optional terminal interface; the desktop app remains the main entry point."""
from rich.console import Console
from rich.panel import Panel

from nemo.ai.chat import NemoChat
from nemo.ai.ollama_client import OllamaClient
from nemo.core.config import load_settings, recovery_notice
from nemo.core.system import SystemManager
from nemo.version import APP_VERSION


def main():
    settings = load_settings()
    ai_settings = settings["ai"]
    ai = OllamaClient(ai_settings["endpoint"], ai_settings["model"],
                      ai_settings["context_tokens"], ai_settings["embedding_model"])
    chat = NemoChat(ai, vault_path=settings["vault"]["path"],
                    recall_all=settings["memory"]["recall_other_conversations"])
    console = Console()
    console.print(Panel.fit(
        "[bold cyan]NEMO[/bold cyan]\nNarrative Engine for Mythological Organisation",
        title=f"Version {APP_VERSION}",
    ))
    if recovery_notice():
        console.print(recovery_notice(), markup=False)

    while True:
        try:
            command = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not command:
            continue
        if command.lower() == "exit":
            break
        if command.lower() == "help":
            console.print("Ask a question, or use 'new note: <title>' to explicitly create a note.",
                          markup=False)
            console.print("Commands: reindex, status, help, exit.")
            continue
        try:
            if command.lower() == "reindex":
                SystemManager().scan_vault()
                chat.refresh_index()
                console.print("Vault index refreshed.")
            elif command.lower() == "status":
                status = SystemManager().status()
                console.print(f"Vault: {'Found' if status['vault'] else 'Not selected or unavailable'}")
                console.print(f"Ollama: {'Connected' if status['ollama'] else 'Offline'}")
            else:
                result = chat.ask(command)
                console.print("\nNEMO:\n")
                console.print(result["answer"], markup=False)
                for warning in result.get("warnings", []):
                    console.print(warning, markup=False)
                if result.get("sources"):
                    console.print("\nSources:")
                    for source in result["sources"]:
                        console.print(f"- {source}", markup=False)
        except Exception as error:
            console.print(f"N.E.M.O could not complete the request: {error}", markup=False)


if __name__ == "__main__":
    main()
