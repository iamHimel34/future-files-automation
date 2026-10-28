from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
MEDIA = ARTIFACTS / "source_media"
UA = "FutureFilesAutomation/1.1 (github.com/iamHimel34/future-files-automation)"
ALLOWED = {"Public domain", "CC0", "CC BY 4.0", "CC BY-SA 4.0", "CC BY 3.0", "CC BY-SA 3.0"}
FALLBACK_SEARCHES = ["planet Earth seen from orbit", "underwater habitat", "astronaut on Mars", "future city", "scientist observatory", "star field"]


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode())


def clean(value: str) -> str:
    return re.sub(r"<[^>]+>", "", value or "").strip()


def search_commons(query: str) -> dict | None:
    params = {
        "action": "query", "generator": "search", "gsrsearch": query,
        "gsrnamespace": "6", "gsrlimit": "8", "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata", "iiurlwidth": "960", "format": "json", "origin": "*",
    }
    data = get_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params))
    pages = data.get("query", {}).get("pages", {}).values()
    for page in pages:
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = clean(meta.get("LicenseShortName", {}).get("value", ""))
        mime = info.get("mime", "")
        if license_name in ALLOWED and mime.startswith("image/") and info.get("thumburl"):
            return {
                "title": page.get("title", ""),
                "source_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page.get("title", "").replace(" ", "_")),
                "download_url": info["thumburl"],
                "creator": clean(meta.get("Artist", {}).get("value", "Unknown")),
                "license": license_name,
                "license_url": clean(meta.get("LicenseUrl", {}).get("value", "")),
            }
    return None


def download(item: dict, path: Path) -> None:
    req = urllib.request.Request(item["download_url"], headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=45) as response:
        path.write_bytes(response.read())
    with Image.open(path) as raw:
        raw.convert("RGB").save(path, "JPEG", quality=90)


def main() -> None:
    episode_path = ARTIFACTS / "episode.json"
    if not episode_path.exists():
        raise SystemExit("episode.json must be created first")
    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    MEDIA.mkdir(parents=True, exist_ok=True)
    records = []
    prompts = [str(scene.get("visual_prompt", "")) for scene in episode.get("scenes", [])]
    searches = [
        re.split(r"[,;]", prompt, maxsplit=1)[0].strip()
        for prompt in prompts
    ]
    if not searches or not any(searches):
        searches = FALLBACK_SEARCHES
    while len(searches) < 6:
        searches.append(FALLBACK_SEARCHES[len(searches) % len(FALLBACK_SEARCHES)])

    for index, query in enumerate(searches[:6], 1):
        try:
            item = search_commons(query or FALLBACK_SEARCHES[(index - 1) % len(FALLBACK_SEARCHES)])
            if not item:
                print(f"No compatible Wikimedia Commons result for scene {index}: {query}")
                continue
            filename = MEDIA / f"commons-{index:02d}.jpg"
            download(item, filename)
            item.update({"local_file": str(filename.relative_to(ROOT)), "query": query})
            records.append(item)
        except Exception as exc:
            print(f"asset source skipped for scene {index} ({query}): {type(exc).__name__}: {exc}")

    (ARTIFACTS / "attribution.json").write_text(
        json.dumps({
            "policy": "Only public-domain or listed Creative Commons assets are downloaded; each record must remain with the generated episode.",
            "episode": episode["title"],
            "assets": records,
        }, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Downloaded {len(records)} reusable visual assets")


if __name__ == "__main__":
    main()
