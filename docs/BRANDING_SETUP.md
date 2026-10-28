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

The current OAuth refresh token only supports `youtube.upload` and cannot be used to update channel branding. The generated assets are ready, but applying the name, avatar, and banner requires channel-owner access in Studio. Do not replace the refresh token with a guessed value; if channel-setting automation is added later, it needs a freshly authorized OAuth token with the proper scope.
