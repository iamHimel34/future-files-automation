from __future__ import annotations

import json
import os
from pathlib import Path


def set_custom_thumbnail(youtube, video_id: str) -> None:
    """Apply the generated thumbnail when YouTube permits it; never lose a successful video upload."""
    thumbnail = Path("artifacts/future-files-thumbnail.jpg")
    if not thumbnail.exists():
        print("Custom thumbnail skipped: artifacts/future-files-thumbnail.jpg not found.")
        return
    try:
        from googleapiclient.http import MediaFileUpload

        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(thumbnail), mimetype="image/jpeg"),
        ).execute()
        print(f"thumbnail_set_for={video_id}")
    except Exception as exc:
        print(f"Custom thumbnail not applied for {video_id} ({type(exc).__name__}); video upload remains successful.")


def upload_video(video_path: Path, episode_path: Path, long_form: bool = False) -> str:
    if os.getenv("UPLOAD_TO_YOUTUBE", "false").lower() not in {"1", "true", "yes"}:
        raise RuntimeError("Upload disabled. Enable it explicitly in the workflow.")
    privacy = os.getenv("YOUTUBE_PRIVACY_STATUS", "private")
    if privacy not in {"private", "public", "unlisted"}:
        raise RuntimeError("YOUTUBE_PRIVACY_STATUS must be private, unlisted, or public.")

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials

    required = ("YOUTUBE_REFRESH_TOKEN", "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError("Missing required YouTube secrets: " + ", ".join(missing))

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    if long_form:
        suffix = "— Full Episode" if episode.get("generation_mode") == "openrouter" else "— Landscape Companion"
    else:
        suffix = "— Short"
    title = f"{episode['title']} {suffix}"
    body = {
        "snippet": {
            "title": title[:100],
            "description": episode["description"],
            "tags": episode["tags"],
            "categoryId": "24",
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True),
    )
    try:
        response = request.execute()
    except Exception as exc:
        from google.auth.exceptions import RefreshError

        if isinstance(exc, RefreshError):
            raise RuntimeError(
                "YouTube OAuth refresh failed. The YOUTUBE_REFRESH_TOKEN is expired or revoked; "
                "reauthorize the channel and replace that GitHub Actions secret."
            ) from exc
        raise
    video_id = response.get("id")
    if not video_id:
        raise RuntimeError("YouTube upload response did not include a video ID.")
    set_custom_thumbnail(youtube, video_id)
    return video_id


def main() -> int:
    artifacts = Path("artifacts")
    episode = artifacts / "episode.json"
    short = artifacts / "future-files-episode.mp4"
    long_form = artifacts / "future-files-long.mp4"
    if not short.exists() or not long_form.exists() or not episode.exists():
        raise SystemExit("Missing Short, landscape video, or episode manifest.")

    kind = os.getenv("YOUTUBE_UPLOAD_KIND", "both").strip().lower()
    if kind not in {"short", "long", "both"}:
        raise SystemExit("YOUTUBE_UPLOAD_KIND must be short, long, or both.")

    if kind in {"short", "both"}:
        video_id = upload_video(short, episode)
        print(f"short_id={video_id}")
        print(f"short_url=https://www.youtube.com/watch?v={video_id}")
        print(f"short_requested_privacy={os.getenv('YOUTUBE_PRIVACY_STATUS', 'private')}")

    if kind in {"long", "both"}:
        video_id = upload_video(long_form, episode, long_form=True)
        print(f"long_id={video_id}")
        print(f"long_url=https://www.youtube.com/watch?v={video_id}")
        print(f"long_requested_privacy={os.getenv('YOUTUBE_PRIVACY_STATUS', 'private')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
