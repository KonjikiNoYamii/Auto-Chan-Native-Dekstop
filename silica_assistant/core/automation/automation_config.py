"""
AutomationConfig - Load and manage JSON automation configurations.
Each app/game can have a JSON file defining trigger phrases and step sequences.
No hardcoding needed — user adds new JSON file for new game/app.
"""

import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

AUTOMATIONS_DIR = Path(__file__).parent.parent.parent / "automations"


class AutomationConfig:
    """Loads automation configs from JSON files."""

    def __init__(self):
        self._configs: list[dict] = []
        self._ensure_dir()
        self.reload()

    def _ensure_dir(self):
        AUTOMATIONS_DIR.mkdir(parents=True, exist_ok=True)

    def reload(self):
        """Reload all JSON configs from automations directory."""
        self._configs = []
        if not AUTOMATIONS_DIR.exists():
            return
        for f in sorted(AUTOMATIONS_DIR.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data["_file"] = str(f.name)
                    self._configs.append(data)
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            item["_file"] = str(f.name)
                            self._configs.append(item)
            except Exception as e:
                logger.warning(f"Failed to load automation {f.name}: {e}")

    def match(self, text: str) -> Optional[dict]:
        """Match user text against automation triggers. Returns config or None."""
        text_lower = text.lower().strip()
        for cfg in self._configs:
            triggers = cfg.get("triggers", [])
            for trigger in triggers:
                if trigger.lower() in text_lower or text_lower in trigger.lower():
                    return cfg
        return None

    def get_all(self) -> list[dict]:
        return self._configs

    def get_by_name(self, name: str) -> Optional[dict]:
        for cfg in self._configs:
            if cfg.get("name", "").lower() == name.lower():
                return cfg
        return None

    def save(self, config: dict, filename: Optional[str] = None):
        """Save a config to automations directory."""
        if not filename:
            name = config.get("name", "unnamed").lower().replace(" ", "_")
            filename = f"{name}.json"
        filepath = AUTOMATIONS_DIR / filename
        data = {k: v for k, v in config.items() if not k.startswith("_")}
        filepath.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        self.reload()

    def delete(self, filename: str) -> bool:
        filepath = AUTOMATIONS_DIR / filename
        if filepath.exists():
            filepath.unlink()
            self.reload()
            return True
        return False
