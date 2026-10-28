"""Deliberately disabled: existing-video publishing needs fresh OAuth consent.

The previous refresh token returned invalid_scope when requesting the broader
youtube scope. Do not repeatedly retry with the same token. Re-authorize the
channel with the required YouTube Data API scope, then implement and verify an
explicitly selected video-ID update flow. This script never changes visibility.
"""

raise SystemExit(
    "Existing-video publishing is disabled. The saved OAuth refresh token lacks "
    "the required scope. Re-authorize OAuth before implementing this action."
)
