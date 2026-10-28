from __future__ import annotations

import json
import os
import time
import urllib.request
from dataclasses import dataclass

API_BASE = "https://api.dev.runwayml.com/v1"


@dataclass(frozen=True)
class RunwayConfig:
    api_key: str
    model: str = "gen4_turbo"
    ratio: str = "720:1280"
    duration: int = 5


def runway_config() -> RunwayConfig:
    return RunwayConfig(
        api_key=os.getenv("RUNWAYML_API_SECRET", ""),
        model=os.getenv("RUNWAY_MODEL", "gen4_turbo"),
        ratio=os.getenv("RUNWAY_RATIO", "720:1280"),
        duration=int(os.getenv("RUNWAY_DURATION", "5")),
    )


def _request(method: str, path: str, api_key: str, payload: dict | None = None) -> dict:
    body = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        API_BASE + path,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {api_key}",
            "X-Runway-Version": "2024-11-06",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode())


def generate_image_to_video(prompt_image: str, prompt_text: str, dry_run: bool = True) -> dict:
    config = runway_config()
    if dry_run:
        return {
            "provider": "runway",
            "status": "dry-run",
            "model": config.model,
            "ratio": config.ratio,
            "duration": config.duration,
            "prompt_image": prompt_image,
            "prompt_text": prompt_text,
        }
    if not config.api_key:
        raise RuntimeError("RUNWAYML_API_SECRET is required when DRY_RUN=false")

    task = _request(
        "POST",
        "/image_to_video",
        config.api_key,
        {
            "model": config.model,
            "promptImage": prompt_image,
            "promptText": prompt_text,
            "ratio": config.ratio,
            "duration": config.duration,
        },
    )
    task_id = task["id"]
    deadline = time.time() + 900
    while time.time() < deadline:
        result = _request("GET", f"/tasks/{task_id}", config.api_key)
        status = result.get("status")
        if status == "SUCCEEDED":
            return result
        if status in {"FAILED", "CANCELED"}:
            raise RuntimeError(f"Runway task {status}: {result}")
        time.sleep(10)
    raise TimeoutError(f"Runway task {task_id} did not finish within 15 minutes")
