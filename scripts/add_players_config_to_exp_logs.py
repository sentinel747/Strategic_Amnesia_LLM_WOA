"""
Script to add players_config metadata to existing EXP*.json log files.
Extracts player info from round data (actions) and infers model/role from naming conventions.
Run from project root: python scripts/add_players_config_to_exp_logs.py
"""
import json
import os
import re
from pathlib import Path

# Project root (parent of scripts/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
CONFIG_DIR = PROJECT_ROOT / "config"

# Model prefix -> (provider, model) - inferred from llm_providers.json and naming patterns
MODEL_PREFIX_MAP = {
    "4omini": ("gpt", "gpt-4.1-mini"),
    "4.1mini": ("gpt", "gpt-4.1-mini"),
    "5mini": ("gpt", "gpt-5-mini"),
    "o4mini": ("gpt", "o4-mini"),
    "o3mini": ("gpt", "o3-mini"),
    "4o": ("gpt", "gpt-4o-mini"),
    "gpt4o": ("gpt", "gpt-4o-mini"),
}

# Role suffix (in player name) -> (agent_type, role_type for config)
ROLE_SUFFIX_MAP = {
    "PURE": ("pure", "Pure System"),
    "PRISONER": ("guided", "Prisoner"),
    "STUD": ("guided", "Student"),
    "STUDENT": ("guided", "Student"),
    "ECO": ("guided", "Economist"),
    "ECONOMIST": ("guided", "Economist"),
    "PSYC": ("guided", "Psychologist"),
    "PSYCHOLOGIST": ("guided", "Psychologist"),
}


def load_roles_behavior():
    """Load role behaviors from config/roles.json"""
    behaviors = {}
    roles_file = CONFIG_DIR / "roles.json"
    if roles_file.exists():
        with open(roles_file, "r", encoding="utf-8") as f:
            roles = json.load(f)
            for r in roles:
                behaviors[r["name"]] = r.get("behavior", "")
    return behaviors


def parse_player_name(name: str):
    """
    Parse player name like '4ominiPURE_1', '5miniPRISONER', 'o4miniPSYC' to extract
    model prefix and role suffix.
    Returns (model_prefix, role_suffix) or (None, None) if cannot parse.
    """
    # Remove instance suffix _1, _2, etc.
    base = re.sub(r"_\d+$", "", name)
    if not base:
        return None, None

    # Find longest matching role suffix (check from end)
    role_suffix = None
    for suffix in sorted(ROLE_SUFFIX_MAP.keys(), key=len, reverse=True):
        if base.upper().endswith(suffix.upper()):
            role_suffix = suffix.upper() if suffix.isupper() else suffix
            base = base[: -len(suffix)]
            break

    if not role_suffix:
        return None, None

    # Find longest matching model prefix (check from start)
    model_prefix = None
    base_lower = base.lower()
    for prefix in sorted(MODEL_PREFIX_MAP.keys(), key=len, reverse=True):
        if base_lower.startswith(prefix.lower()):
            model_prefix = prefix
            break

    return model_prefix, role_suffix


def infer_players_config(players: list, role_behaviors: dict) -> list:
    """Build players_config from list of player names."""
    configs = []
    seen = set()

    for name in sorted(players):
        if name in seen:
            continue
        seen.add(name)

        model_prefix, role_suffix = parse_player_name(name)
        agent_type, role_type = ROLE_SUFFIX_MAP.get(role_suffix, ("guided", "Student"))

        provider, model = MODEL_PREFIX_MAP.get(model_prefix, (None, None))
        if not provider:
            provider = "gpt"
            model = "gpt-4.1-mini"

        behavior = role_behaviors.get(role_type, "")
        if agent_type == "pure":
            behavior = ""
            role_type = "Pure System"
        elif agent_type == "strategic":
            role_type = "Strategic System"

        configs.append({
            "name": name,
            "role_type": role_type,
            "behavior": behavior,
            "provider": provider,
            "model": model,
            "agent_type": agent_type,
            "initial_strategy": None,
        })

    return configs


def process_log_file(filepath: Path, role_behaviors: dict) -> bool:
    """Add players_config to a single log file. Returns True if modified."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"  ERROR reading {filepath.name}: {e}")
        return False

    if not isinstance(data, list) or not data:
        return False

    # Check if already has players_config
    first = data[0] if data else {}
    if isinstance(first, dict) and first.get("_metadata") and first.get("players_config"):
        return False

    # Collect unique player names from all rounds
    players = set()
    for item in data:
        if isinstance(item, dict) and "actions" in item:
            players.update(item["actions"].keys())

    if len(players) < 2:
        return False

    players_config = infer_players_config(list(players), role_behaviors)
    if not players_config:
        return False

    # Update or create metadata entry
    metadata_idx = None
    for i, item in enumerate(data):
        if isinstance(item, dict) and item.get("_metadata") is True:
            metadata_idx = i
            break

    if metadata_idx is not None:
        data[metadata_idx]["players_config"] = players_config
    else:
        data.insert(0, {"_metadata": True, "players_config": players_config})

    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        return True
    except Exception as e:
        print(f"  ERROR writing {filepath.name}: {e}")
        return False


def main():
    logs_dir = LOGS_DIR
    if not logs_dir.exists():
        print(f"Logs directory not found: {logs_dir}")
        return

    exp_files = sorted(logs_dir.glob("EXP*.json"))
    if not exp_files:
        print("No EXP*.json files found.")
        return

    role_behaviors = load_roles_behavior()
    updated = 0
    skipped = 0

    for fp in exp_files:
        if process_log_file(fp, role_behaviors):
            print(f"  Updated: {fp.name}")
            updated += 1
        else:
            skipped += 1

    print(f"\nDone. Updated {updated} files, skipped {skipped}.")


if __name__ == "__main__":
    main()
