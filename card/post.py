"""Post the card to Bluesky (AT Protocol) and Mastodon (official REST API)."""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

URL_RE = re.compile(r"(?:https?://)?(?:www\.)?buyittradeit\.com[^\s]*")
TAG_RE = re.compile(r"(?<!\w)#([A-Za-z0-9_]+)")


def _facets(text: str) -> list[dict]:
    """Bluesky needs byte offsets for clickable links and hashtags."""
    b = text.encode("utf-8")
    out = []

    def byte_span(start, end):
        return len(text[:start].encode()), len(text[:end].encode())

    for m in URL_RE.finditer(text):
        s, e = byte_span(m.start(), m.end())
        uri = m.group(0) if m.group(0).startswith("http") else "https://" + m.group(0)
        out.append({"index": {"byteStart": s, "byteEnd": e},
                    "features": [{"$type": "app.bsky.richtext.facet#link", "uri": uri}]})
    for m in TAG_RE.finditer(text):
        s, e = byte_span(m.start(), m.end())
        out.append({"index": {"byteStart": s, "byteEnd": e},
                    "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1)}]})
    assert all(f["index"]["byteEnd"] <= len(b) for f in out)
    return out


def bluesky(text: str, image: Path, alt: str) -> str:
    handle, pw = os.getenv("BLUESKY_HANDLE"), os.getenv("BLUESKY_APP_PASSWORD")
    if not (handle and pw):
        return "skipped (no BLUESKY_HANDLE / BLUESKY_APP_PASSWORD)"
    pds = os.getenv("BLUESKY_PDS", "https://bsky.social")
    s = requests.post(f"{pds}/xrpc/com.atproto.server.createSession",
                      json={"identifier": handle, "password": pw}, timeout=20)
    s.raise_for_status()
    sess = s.json()
    auth = {"Authorization": f"Bearer {sess['accessJwt']}"}
    mime = "image/png" if image.suffix == ".png" else "image/jpeg"
    up = requests.post(f"{pds}/xrpc/com.atproto.repo.uploadBlob", data=image.read_bytes(),
                       headers={**auth, "Content-Type": mime}, timeout=60)
    up.raise_for_status()
    record = {
        "$type": "app.bsky.feed.post", "text": text, "langs": ["en"],
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "facets": _facets(text),
        "embed": {"$type": "app.bsky.embed.images",
                  "images": [{"alt": alt[:2000], "image": up.json()["blob"],
                              "aspectRatio": {"width": 1080, "height": 1350}}]},
    }
    r = requests.post(f"{pds}/xrpc/com.atproto.repo.createRecord", headers=auth, timeout=20,
                      json={"repo": sess["did"], "collection": "app.bsky.feed.post", "record": record})
    r.raise_for_status()
    rkey = r.json()["uri"].rsplit("/", 1)[-1]
    return f"https://bsky.app/profile/{sess['handle']}/post/{rkey}"


def mastodon(text: str, image: Path, alt: str) -> str:
    inst, tok = os.getenv("MASTODON_INSTANCE", "mastodon.social"), os.getenv("MASTODON_TOKEN")
    if not tok:
        return "skipped (no MASTODON_TOKEN)"
    auth = {"Authorization": f"Bearer {tok}"}
    with image.open("rb") as fh:
        m = requests.post(f"https://{inst}/api/v2/media", headers=auth, timeout=60,
                          files={"file": (image.name, fh)}, data={"description": alt[:1500]})
    m.raise_for_status()
    media_id = m.json()["id"]
    r = requests.post(f"https://{inst}/api/v1/statuses", headers={**auth, "Idempotency-Key": image.stem},
                      timeout=30, data={"status": text, "media_ids[]": media_id,
                                        "visibility": "public", "language": "en"})
    if r.status_code == 422:  # media still processing; retry once
        import time
        time.sleep(5)
        r = requests.post(f"https://{inst}/api/v1/statuses", headers={**auth, "Idempotency-Key": image.stem},
                          timeout=30, data={"status": text, "media_ids[]": media_id,
                                            "visibility": "public", "language": "en"})
    r.raise_for_status()
    return r.json().get("url", "posted")
