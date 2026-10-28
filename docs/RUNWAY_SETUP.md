# Runway Dev setup

Runway Dev is the selected first video provider because it offers an official API and asynchronous generation tasks.

1. Create or sign in to a Runway developer account at [dev.runway.com](https://dev.runway.com/).
2. Create a project/API key in the developer portal.
3. Add the key to GitHub as a repository secret named `RUNWAYML_API_SECRET`.
4. Add these repository variables under **Settings → Secrets and variables → Actions → Variables**:

```text
VIDEO_PROVIDER=runway
RUNWAY_MODEL=gen4_turbo
RUNWAY_RATIO=720:1280
RUNWAY_DURATION=5
DRY_RUN=true
```

The first test remains dry-run and does not spend credits. When the adapter has been tested, the workflow can be changed to call Runway. Runway's current pricing page lists `gen4_turbo` at 5 credits per second, and credits are listed at $0.01 each, so a 5-second test is approximately 25 credits before tax or other charges. Check the provider's current portal pricing before funding the account.

Do not make `DRY_RUN=false` yet. The next stage still needs a visual input strategy and YouTube upload/render integration.
