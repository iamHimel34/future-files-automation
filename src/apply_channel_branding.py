from __future__ import annotations

import os
from pathlib import Path


def main() -> int:
    refresh_token = os.getenv("YOUTUBE_BRANDING_REFRESH_TOKEN", "").strip()
    if not refresh_token:
        print(
            "Channel banner not applied: add YOUTUBE_BRANDING_REFRESH_TOKEN with the "
            "YouTube Data API scope https://www.googleapis.com/auth/youtube, then rerun "
            "the Apply channel branding workflow."
        )
        return 0

    missing = [
        key for key in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")
        if not os.getenv(key)
    ]
    if missing:
        raise RuntimeError("Missing required OAuth secrets: " + ", ".join(missing))

    banner_path = Path("artifacts/future-files-banner.jpg")
    if not banner_path.exists():
        raise FileNotFoundError(f"Generated channel banner not found: {banner_path}")

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    youtube = build("youtube", "v3", credentials=credentials)
    mine = youtube.channels().list(part="id,brandingSettings", mine=True).execute()
    items = mine.get("items", [])
    if not items:
        raise RuntimeError("YouTube returned no channel for the supplied branding authorization.")

    channel = items[0]
    upload = youtube.channelBanners().insert(
        body={},
        media_body=MediaFileUpload(str(banner_path), mimetype="image/jpeg", resumable=True),
    ).execute()
    banner_url = upload.get("url")
    if not banner_url:
        raise RuntimeError("YouTube did not return a banner URL.")

    current = channel.get("brandingSettings", {})
    current_channel = current.get("channel", {})
    preserved_channel_fields = (
        "country",
        "description",
        "defaultLanguage",
        "keywords",
        "trackingAnalyticsAccountId",
        "unsubscribedTrailer",
    )
    channel_settings = {
        key: current_channel[key]
        for key in preserved_channel_fields
        if key in current_channel
    }
    new_branding = {"image": {"bannerExternalUrl": banner_url}}
    if channel_settings:
        new_branding["channel"] = channel_settings

    youtube.channels().update(
        part="brandingSettings",
        body={"id": channel["id"], "brandingSettings": new_branding},
    ).execute()
    print(f"Channel banner applied for channel ID {channel['id']}.")
    print("The profile avatar still needs to be applied in YouTube Studio.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
