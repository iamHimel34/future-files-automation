from __future__ import annotations

import json
import os
from pathlib import Path


def upload_private(video_path: Path, episode_path: Path, long_form: bool = False) -> str:
    if os.getenv("UPLOAD_TO_YOUTUBE", "false").lower() not in {"1", "true", "yes"}:
        raise RuntimeError("Upload disabled. Set UPLOAD_TO_YOUTUBE=true only after reviewing the private test workflow.")
    privacy = os.getenv("YOUTUBE_PRIVACY_STATUS", "private")
    if privacy not in {"private", "public"}:
        raise RuntimeError("Safety guard: privacy must be exactly private or public.")

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    episode = json.loads(episode_path.read_text())
    title = f"{episode['title']} — Full Episode" if long_form else f"{episode['title']} — Short"
    body = {"snippet": {"title": title[:100], "description": episode["description"], "tags": episode["tags"], "categoryId": "24"}, "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True))
    response = request.execute()
    return response["id"]


if __name__ == "__main__":
    artifacts = Path("artifacts")
    episode = artifacts / "episode.json"
    short = artifacts / "future-files-episode.mp4"
    long_form = artifacts / "future-files-long.mp4"
    if not short.exists() or not long_form.exists() or not episode.exists():
        raise SystemExit("Missing Short, long-form video, or episode manifest")
    print(f"short={upload_private(short, episode)}")
    print(f"long={upload_private(long_form, episode, long_form=True)}")
