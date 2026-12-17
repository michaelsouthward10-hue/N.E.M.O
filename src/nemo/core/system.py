from .config import load_settings
from pathlib import Path
import requests
from .scanner import VaultScanner
from nemo.ai.ollama_client import OllamaClient

class SystemManager:

    def __init__(self):
        self.settings = load_settings()
        self.ai = OllamaClient(
            self.settings["ai"]["endpoint"],
            self.settings["ai"]["model"]
        )

    def scan_vault(self):
        # instantiate and run the vault scanner
        if not self.check_vault():
            raise FileNotFoundError("Choose an existing Obsidian vault before indexing.")
        scanner = VaultScanner(
            self.settings["vault"]["path"],
            self.ai,
        )

        return scanner.scan()

    def check_vault(self):
        vault = self.settings["vault"]["path"]
        return bool(vault) and Path(vault).is_dir()

    def check_ollama(self):
        try:
            response = requests.get(
                self.settings["ai"]["endpoint"],
                timeout=2
            )
            return response.status_code == 200
        except Exception:
            return False

    def status(self):
        return {
            "vault": self.check_vault(),
            "ollama": self.check_ollama(),
        }