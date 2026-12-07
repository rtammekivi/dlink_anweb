from __future__ import annotations

import re

_NOISE = {
    "ab",
    "ag",
    "beijing",
    "co",
    "communication",
    "communications",
    "corp",
    "corporate",
    "corporation",
    "electronic",
    "electronics",
    "gmbh",
    "guangdong",
    "hangzhou",
    "inc",
    "international",
    "limited",
    "llc",
    "ltd",
    "mobile",
    "plc",
    "shanghai",
    "shenzhen",
    "software",
    "tech",
    "technologies",
    "technology",
    "trading",
}


def is_private_mac(mac: str) -> bool:
    try:
        return bool(int(mac.split(":")[0], 16) & 0x02)
    except ValueError:
        return False


def short_vendor(vendor: str | None) -> str | None:
    if not vendor:
        return None
    words = [w for w in re.split(r"[\s,.]+", vendor) if w and w.lower() not in _NOISE]
    return " ".join(words[:2]) or None


def device_name(mac: str, hostname: str | None, vendor: str | None) -> str:
    if hostname:
        return hostname
    suffix = mac[-8:]
    if is_private_mac(mac):
        return f"Private {suffix}"
    if short := short_vendor(vendor):
        return f"{short} {suffix}"
    return mac
