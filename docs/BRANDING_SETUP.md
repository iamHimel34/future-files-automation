# Apply Future Files branding

The pipeline generates `future-files-avatar.jpg` (800 × 800), `future-files-banner.jpg` (2560 × 1440), and `future-files-thumbnail.jpg`. Generating these files does not apply them to the channel.

## Get the files

1. Open the [latest Future Files Actions run](https://github.com/iamHimel34/future-files-automation/actions).
2. Open the successful run and download its `future-files-production-<run number>` artifact.
3. Extract the ZIP and find the three JPG files at the root.

## Apply them in YouTube Studio

1. Open YouTube Studio and select **Customization**.
2. Under **Profile**, set the channel name to **Future Files**.
3. Under the profile picture setting, upload `future-files-avatar.jpg`.
4. Under the banner image setting, upload `future-files-banner.jpg`.
5. Review the mobile/desktop crop, then select **Publish**.

The regular upload token only supports `youtube.upload`. For optional banner automation, authorize a separate refresh token with the scope `https://www.googleapis.com/auth/youtube`, add it in repository Actions secrets as `YOUTUBE_BRANDING_REFRESH_TOKEN`, then open **Actions → Apply Future Files channel branding → Run workflow**. Keep the normal `YOUTUBE_REFRESH_TOKEN` unchanged.

The workflow can apply the channel banner through the YouTube Data API. The API does not provide the same channel-avatar update flow, so set `future-files-avatar.jpg` manually in YouTube Studio. If you do not add the extra branding token, the workflow safely reports that the banner step was skipped.
