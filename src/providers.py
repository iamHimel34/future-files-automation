from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderConfig:
    llm_provider: str
    video_provider: str
    dry_run: bool


def load_config() -> ProviderConfig:
    return ProviderConfig(
        llm_provider=os.getenv("LLM_PROVIDER", "openai"),
        video_provider=os.getenv("VIDEO_PROVIDER", "mock"),
        dry_run=os.getenv("DRY_RUN", "true").lower() in {"1", "true", "yes", "on"},
    )


def missing_live_secrets(config: ProviderConfig) -> list[str]:
    if config.dry_run:
        return []

    required = [
        "YOUTUBE_CLIENT_ID",
        "YOUTUBE_CLIENT_SECRET",
        "YOUTUBE_REFRESH_TOKEN",
    ]
    if config.llm_provider == "openai":
        required.append("OPENAI_API_KEY")
    if config.video_provider == "runway":
        required.append("RUNWAYML_API_SECRET")
    elif config.video_provider not in {"mock", "free-renderer"}:
        required.append("VIDEO_PROVIDER_API_KEY")

    return [name for name in required if not os.getenv(name)]
