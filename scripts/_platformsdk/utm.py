"""Canonical UTM URLs for registry-facing platform client metadata."""

from __future__ import annotations

import re
from urllib.parse import urlencode


def crawlora_url(*, source: str, platform: str, surface: str, destination: str, path: str = "/") -> str:
    """Build a consistent, validated marketing URL for a client surface."""
    for label, value in (("source", source), ("platform", platform), ("surface", surface), ("destination", destination)):
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", value):
            raise ValueError(f"invalid UTM {label}: {value!r}")
    if not path.startswith("/") or path.startswith("//") or "?" in path or "#" in path:
        raise ValueError(f"invalid Crawlora marketing path: {path!r}")
    query = urlencode(
        (
            ("utm_source", source),
            ("utm_medium", "referral"),
            ("utm_campaign", "platform-clients"),
            ("utm_content", f"{platform}-{surface}-{destination}"),
        )
    )
    return f"https://crawlora.net{path}?{query}"


def start_links(source: str, platform: str, surface: str) -> str:
    """Render the entry points readers need before running their first request."""
    playground = "/playground/bing-search" if platform == "bing" else "/playground"
    links = (
        ("Try in Playground", "playground", playground),
        ("Sign up", "signup", "/signup"),
        ("Get an API key", "api-keys", "/app/api-keys"),
        ("Pricing", "pricing", "/pricing"),
    )
    return " · ".join(
        f"[{label}]({crawlora_url(source=source, platform=platform, surface=surface, destination=destination, path=path)})"
        for label, destination, path in links
    )
