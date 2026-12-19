#!/usr/bin/env python3
"""Publish one Kids 2D Short now and schedule its companion episode for tomorrow."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

DHAKA = ZoneInfo("Asia/Dhaka")
UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
TAGS = [
    "বাংলা কার্টুন",
    "শিশুদের গল্প",
    "শিক্ষামূলক গল্প",
    "বাংলা শিশুতোষ",
    "2D animation",
    "kids cartoon",
]


def next_day_publish_time(now: datetime | None = None) -> datetime:
    """Return the next calendar day's 08:00 Asia/Dhaka slot."""
    current = now or datetime.now(DHAKA)
    if current.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local_now = current.astimezone(DHAKA)
    target = datetime.combine(
        local_now.date() + timedelta(days=1),
        time(hour=8, minute=0),
        tzinfo=DHAKA,
    )
    if target <= local_now:
        target += timedelta(days=1)
    return target


def build_video_body(story: dict, kind: str, publish_at: datetime | None = None) -> dict:
    if kind not in {"short", "long"}:
        raise ValueError("kind must be 'short' or 'long'")
    title = str(story.get("title", "")).strip()
    summary = str(story.get("summary", "")).strip()
    if not title or not summary:
        raise ValueError("story.json must contain a non-empty title and summary")

    if kind == "short":
        upload_title = title[:88].rstrip()
        if "#shorts" not in upload_title.lower():
            upload_title = (upload_title + " #Shorts")[:100]
        if publish_at is not None:
            if publish_at.tzinfo is None:
                raise ValueError("A timezone-aware publish_at is required for a scheduled Short")
            status = {
                "privacyStatus": "private",
                "publishAt": publish_at.astimezone(ZoneInfo("UTC")).isoformat(timespec="seconds").replace("+00:00", "Z"),
                "selfDeclaredMadeForKids": True,
                "containsSyntheticMedia": True,
            }
        else:
            status = {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": True,
                "containsSyntheticMedia": True,
            }
    else:
        if publish_at is None or publish_at.tzinfo is None:
            raise ValueError("A timezone-aware publish_at is required for the scheduled long video")
        upload_title = title[:100]
        status = {
            "privacyStatus": "private",
            "publishAt": publish_at.astimezone(ZoneInfo("UTC")).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "selfDeclaredMadeForKids": True,
            "containsSyntheticMedia": True,
        }

    description = (
        summary
        + "\n\nএটি শিশুদের জন্য তৈরি একটি মৌলিক বাংলা 2D অ্যানিমেটেড গল্প।"
        + "\nগল্পটি বিনোদনের পাশাপাশি সহজভাবে শেখার সুযোগ তৈরি করে।"
    )
    return {
        "snippet": {
            "title": upload_title,
            "description": description[:4900],
            "categoryId": "1",
            "defaultLanguage": "bn",
            "defaultAudioLanguage": "bn",
            "tags": TAGS,
        },
        "status": status,
    }


def load_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    required = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        raise RuntimeError("Missing YouTube Actions secrets: " + ", ".join(missing))

    credentials = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=[UPLOAD_SCOPE],
    )
    credentials.refresh(Request())
    return credentials


def preflight() -> None:
    credentials = load_credentials()
    url = "https://oauth2.googleapis.com/tokeninfo?" + urlencode(
        {"access_token": credentials.token}
    )
    with urlopen(url, timeout=20) as response:
        token_info = json.loads(response.read().decode("utf-8"))
    granted = set(str(token_info.get("scope", "")).split())
    if UPLOAD_SCOPE not in granted:
        raise RuntimeError(
            "YouTube OAuth token refreshed but does not grant youtube.upload. "
            "Re-authorize the second channel with that scope."
        )
    print("YOUTUBE_OAUTH_PREFLIGHT_OK: youtube.upload scope verified.")


def verify_upload_response(response: dict, body: dict) -> None:
    """Fail unless YouTube confirms the exact privacy and publishAt requested."""
    returned = response.get("status") or {}
    expected = body.get("status") or {}
    expected_privacy = str(expected.get("privacyStatus", "")).strip()
    actual_privacy = str(returned.get("privacyStatus", "")).strip()
    if actual_privacy != expected_privacy:
        raise RuntimeError(
            f"YouTube did not confirm privacyStatus={expected_privacy!r}; "
            f"returned status={returned!r}"
        )
    expected_at = str(expected.get("publishAt", "")).strip()
    if expected_at:
        actual_at = str(returned.get("publishAt", "")).strip()
        if actual_at != expected_at:
            raise RuntimeError(
                f"YouTube did not confirm the requested publishAt={expected_at!r}; "
                f"returned publishAt={actual_at!r}"
            )
    elif returned.get("publishAt"):
        raise RuntimeError(
            "Unexpected scheduled publishAt on a video intended to be public immediately."
        )


def upload_one(youtube, video_path: Path, body: dict) -> str:
    from googleapiclient.http import MediaFileUpload

    if not video_path.is_file() or video_path.stat().st_size < 100_000:
        raise RuntimeError(f"Video file is missing or unexpectedly small: {video_path}")
    try:
        response = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=MediaFileUpload(
                str(video_path),
                mimetype="video/mp4",
                chunksize=8 * 1024 * 1024,
                resumable=True,
            ),
        ).execute(num_retries=5)
    except Exception as exc:
        detail = str(exc)
        raw_content = getattr(exc, "content", b"")
        if isinstance(raw_content, bytes):
            detail += " " + raw_content.decode("utf-8", errors="replace")
        if "uploadLimitExceeded" in detail:
            print(
                "YOUTUBE_DAILY_UPLOAD_LIMIT_REACHED: YouTube rejected this upload "
                "because this channel reached its current daily upload allowance. "
                "Do not retry again until the next daily recovery window."
            )
            raise RuntimeError("YOUTUBE_DAILY_UPLOAD_LIMIT_REACHED") from exc
        raise
    video_id = str(response.get("id", "")).strip()
    if not video_id:
        raise RuntimeError("YouTube upload response did not include a video ID")
    verify_upload_response(response, body)
    print(
        f"YOUTUBE_UPLOAD_STATUS_CONFIRMED: {video_id} "
        f"privacy={response['status']['privacyStatus']} "
        f"publishAt={response['status'].get('publishAt', 'immediate')}"
    )
    return video_id



def find_existing_scheduled_short(
    short_at: datetime | None,
    uploads_dir: Path = Path("kids-2d/uploads"),
) -> dict | None:
    """Reuse a previously uploaded Short when its companion Long needs retrying."""
    if short_at is None or not uploads_dir.is_dir():
        return None
    expected = short_at.astimezone(ZoneInfo("UTC"))
    for record_path in sorted(uploads_dir.glob("*.json")):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            # Never reuse a Short from the retired low-volume audio generation.
            if record.get("quality_version") != "voice-mix-v2":
                continue
            short = record.get("short") or {}
            scheduled = str(short.get("scheduled_for", "")).strip()
            if (
                not short.get("video_id")
                or short.get("privacy") != "private"
                or short.get("published") is not False
                or not scheduled
            ):
                continue
            actual = datetime.fromisoformat(scheduled.replace("Z", "+00:00"))
            if actual.tzinfo is None:
                continue
            if actual.astimezone(ZoneInfo("UTC")) == expected:
                return short
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
    return None


def parse_publish_time(value: str | None) -> datetime | None:
    if not value or not value.strip():
        return None
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Scheduled publish times must include a timezone offset")
    if parsed <= datetime.now(parsed.tzinfo) + timedelta(minutes=15):
        raise ValueError("Scheduled publish time must be at least 15 minutes in the future")
    return parsed.astimezone(DHAKA)


def load_story_metadata(outdir: Path) -> dict:
    """Load the validated story, or reconstruct metadata from audio timing."""
    story_path = outdir / "story.json"
    if story_path.is_file():
        story = json.loads(story_path.read_text(encoding="utf-8"))
        if not isinstance(story, dict) or not story.get("title") or not story.get("summary"):
            raise RuntimeError("story.json is present but lacks title/summary metadata.")
        return story

    timing_path = outdir / "dialogue_timing.json"
    if not timing_path.is_file():
        raise RuntimeError(
            "Neither story.json nor dialogue_timing.json exists; refusing to publish without story metadata."
        )
    timing = json.loads(timing_path.read_text(encoding="utf-8"))
    lines = timing.get("lines")
    title = str(timing.get("title", "")).strip()
    if not title or not isinstance(lines, list) or len(lines) < 48:
        raise RuntimeError(
            "dialogue_timing.json is incomplete; cannot reconstruct safe publishing metadata."
        )
    opening = " ".join(
        str(line.get("text", "")).strip()
        for line in lines[:3]
        if isinstance(line, dict) and line.get("text")
    )
    summary = opening[:300].strip()
    if len(summary) < 30:
        raise RuntimeError("Could not reconstruct a meaningful story summary from dialogue timing.")
    story = {
        "title": title,
        "summary": summary,
        "lines": lines,
        "language": "bn",
        "fps": int(timing.get("fps", 32)),
        "target_duration_seconds": int(timing.get("duration_seconds", 600)),
        "source": "reconstructed_from_validated_dialogue_timing",
        "line_count": len(lines),
    }
    story_path.write_text(
        json.dumps(story, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"KIDS_STORY_METADATA_RECONSTRUCTED: title={title!r}; "
        f"dialogue_lines={len(lines)}; source=dialogue_timing.json"
    )
    return story


def publish(
    outdir: Path,
    short_publish_at: str | None = None,
    long_publish_at: str | None = None,
) -> dict:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    story_path = outdir / "story.json"
    short_path = outdir / "kids-2d-cartoon-short.mp4"
    long_path = outdir / "kids-2d-cartoon-long.mp4"
    thumbnail_path = outdir / "thumbnail.jpg"
    for required in (short_path, long_path):
        if not required.is_file():
            raise RuntimeError(f"Required publishing artifact is missing: {required}")

    story = load_story_metadata(outdir)
    credentials = load_credentials()
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    short_at = parse_publish_time(short_publish_at)
    publish_at = parse_publish_time(long_publish_at) or next_day_publish_time()

    # Batch mode schedules both files privately in advance. Normal weekly mode
    # retains the established Short-now / Long-tomorrow behaviour.
    short_body = build_video_body(story, "short", short_at)
    existing_short = find_existing_scheduled_short(short_at)
    if existing_short:
        short_id = str(existing_short["video_id"])
        print(
            f"KIDS_SHORT_REUSED: {short_id} "
            f"publishAt={existing_short.get('scheduled_for')}"
        )
        short_record = dict(existing_short)
    else:
        short_id = upload_one(youtube, short_path, short_body)
        short_record = {
            "video_id": short_id,
            "url": f"https://youtube.com/shorts/{short_id}",
            "privacy": "private" if short_at else "public",
            "published": short_at is None,
            "scheduled_for": short_body["status"].get("publishAt"),
        }
    record = {
        "story_title": story["title"],
        "quality_version": "voice-mix-v2",
        "short": short_record,
        "long": None,
        "timezone": "Asia/Dhaka",
    }
    record_path = outdir / "youtube-publish.json"
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if short_at:
        print(f"KIDS_SHORT_SCHEDULED: https://youtube.com/shorts/{short_id}")
        print(f"KIDS_SHORT_PUBLISH_AT: {short_body['status']['publishAt']}")
    else:
        print(f"KIDS_SHORT_PUBLISHED: https://youtube.com/shorts/{short_id}")

    long_body = build_video_body(story, "long", publish_at)
    long_id = upload_one(youtube, long_path, long_body)
    thumbnail_uploaded = False
    if thumbnail_path.is_file():
        try:
            youtube.thumbnails().set(
                videoId=long_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
            ).execute(num_retries=3)
            thumbnail_uploaded = True
            print(f"KIDS_LONG_THUMBNAIL_SET: {long_id}")
        except Exception as exc:
            status = getattr(getattr(exc, "resp", None), "status", None)
            detail = str(exc).replace("\n", " ")[:400]
            print(
                f"KIDS_LONG_THUMBNAIL_WARNING: {type(exc).__name__} "
                f"http_status={status} detail={detail}; scheduled upload remains intact."
            )

    record["long"] = {
        "video_id": long_id,
        "url": f"https://youtube.com/watch?v={long_id}",
        "privacy": "private",
        "scheduled_for": long_body["status"]["publishAt"],
        "thumbnail_uploaded": thumbnail_uploaded,
    }
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"KIDS_LONG_SCHEDULED: https://youtube.com/watch?v={long_id}")
    print(f"KIDS_LONG_PUBLISH_AT: {publish_at.isoformat(timespec='minutes')} (Asia/Dhaka)")
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--publish", action="store_true")
    parser.add_argument("--outdir", type=Path, default=Path("kids-2d/artifacts"))
    parser.add_argument("--short-publish-at", default="")
    parser.add_argument("--long-publish-at", default="")
    args = parser.parse_args()

    if args.preflight:
        preflight()
    else:
        publish(args.outdir, args.short_publish_at, args.long_publish_at)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
