from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path


SCOPES = ["https://www.googleapis.com/auth/youtube"]
UTC = timezone.utc


def next_publish_at(weekday: int, now: datetime) -> datetime:
    """Return the next 20:00 Dhaka (14:00 UTC) slot for weekday (Mon=0)."""
    candidate = now.replace(hour=14, minute=0, second=0, microsecond=0)
    days = (weekday - candidate.weekday()) % 7
    candidate += timedelta(days=days)
    if candidate <= now + timedelta(minutes=10):
        candidate += timedelta(days=7)
    return candidate


def locate(root: Path, filename: str) -> Path:
    matches = list(root.rglob(filename))
    if len(matches) != 1:
        raise RuntimeError(f"Expected exactly one {filename} under {root}, found {len(matches)}")
    return matches[0]


def yt_client():
    required = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing YouTube Actions secrets: " + ", ".join(missing))

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds)


def channel_identity(youtube, expected: str) -> tuple[str, str]:
    response = youtube.channels().list(part="snippet", mine=True, maxResults=5).execute()
    items = response.get("items", [])
    if len(items) != 1:
        raise RuntimeError(f"Expected one authenticated YouTube channel, found {len(items)}")
    channel = items[0]
    title = channel.get("snippet", {}).get("title", "")
    channel_id = channel.get("id", "")
    if expected.casefold() not in title.casefold():
        raise RuntimeError(
            f"Upload stopped before any video was sent: authenticated channel is "
            f"{title!r}, expected a channel containing {expected!r}."
        )
    print(f"verified_channel={title} channel_id={channel_id}")
    return title, channel_id


def upload_private(youtube, video: Path, story: dict, kind: str, expected_channel_id: str) -> str:
    from googleapiclient.http import MediaFileUpload

    base_title = str(story.get("title") or "বাংলা রহস্য গল্প").strip()
    suffix = " | সম্পূর্ণ গল্প" if kind == "long" else " | শর্টস"
    title = (base_title + suffix)[:100]
    description = str(story.get("description") or "").strip()
    tags = story.get("tags", [])
    if not isinstance(tags, list):
        tags = []
    if "বাংলা গল্প" not in tags:
        tags = ["বাংলা গল্প", *tags]

    body = {
        "snippet": {
            "title": title,
            "description": description[:5000],
            "tags": [str(tag)[:100] for tag in tags[:25]],
            "categoryId": "24",
            "defaultLanguage": "bn",
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    response = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True),
    ).execute()
    video_id = response.get("id")
    snippet = response.get("snippet", {})
    returned_channel = snippet.get("channelId", "")
    returned_title = snippet.get("channelTitle", "")
    if not video_id or returned_channel != expected_channel_id:
        raise RuntimeError(
            f"{kind} upload did not return the verified Future Files channel; "
            f"the video remains private. returned_channel={returned_channel!r}"
        )
    print(f"uploaded_private kind={kind} title={title!r} channel={returned_title!r} video_id={video_id}")
    return video_id


def schedule_private(youtube, video_id: str, publish_at: datetime, kind: str) -> None:
    body = {
        "id": video_id,
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }
    youtube.videos().update(part="status", body=body).execute()
    local = publish_at.astimezone(timezone(timedelta(hours=6)))
    print(f"scheduled kind={kind} publish_at_dhaka={local.isoformat(timespec='minutes')}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--expected-channel", default="Future Files")
    args = parser.parse_args()
    root = args.artifact_root
    long_video = locate(root, "golper-alo-long.mp4")
    short_video = locate(root, "golper-alo-short.mp4")
    story_file = locate(root, "story.json")
    story = json.loads(story_file.read_text(encoding="utf-8"))

    youtube = yt_client()
    _, channel_id = channel_identity(youtube, args.expected_channel)

    now = datetime.now(UTC)
    # Long-form publishes Wednesday; the companion Short follows Sunday.
    long_at = next_publish_at(2, now)
    short_at = next_publish_at(6, max(now, long_at))

    long_id = upload_private(youtube, long_video, story, "long", channel_id)
    schedule_private(youtube, long_id, long_at, "long")
    short_id = upload_private(youtube, short_video, story, "short", channel_id)
    schedule_private(youtube, short_id, short_at, "short")
    print(f"long_url=https://www.youtube.com/watch?v={long_id}")
    print(f"short_url=https://www.youtube.com/watch?v={short_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
