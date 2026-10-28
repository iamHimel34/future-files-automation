from __future__ import annotations

import argparse
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from providers import load_config, missing_live_secrets

ROOT = Path(__file__).resolve().parents[1]
TOPICS_FILE = ROOT / "config" / "topics.json"
ARTIFACTS = ROOT / "artifacts"


def choose_topic(topics: list[str]) -> str:
    # Deterministic enough for a run manifest, without needing an external service.
    index = secrets.randbelow(len(topics))
    return topics[index]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = load_config()
    dry_run = args.dry_run or config.dry_run
    channel = json.loads(TOPICS_FILE.read_text())
    topic = choose_topic(channel["topics"])
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if not dry_run:
        missing = missing_live_secrets(config)
        if missing:
            print("Live mode is blocked; missing GitHub secrets:")
            for name in missing:
                print(f"- {name}")
            return 2

    manifest = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "channel": channel["channel_name"],
        "topic": topic,
        "format": "short",
        "status": "dry-run" if dry_run else "ready-for-provider-implementation",
        "next_steps": [
            "Generate and fact-check an original script",
            "Generate or license original visuals",
            "Create narration and captions",
            "Render vertical video",
            "Upload through YouTube Data API after review",
        ],
    }

    output = ARTIFACTS / f"{run_id}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
