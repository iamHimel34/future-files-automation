from __future__ import annotations

import os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

VIDEO_IDS = ["DyUXyyjEos8", "b1VYOnF2Sqs"]

creds = Credentials(
    token=None,
    refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YOUTUBE_CLIENT_ID"],
    client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    scopes=["https://www.googleapis.com/auth/youtube"],
)
youtube = build("youtube", "v3", credentials=creds)
for video_id in VIDEO_IDS:
    youtube.videos().update(part="status", body={"id": video_id, "status": {"privacyStatus": "public"}}).execute()
    print(f"published={video_id}")
