"""External breed metadata enrichment via TheDogAPI with zero-key offline fallback."""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from typing import Any

from .dog_profile import infer_size_from_weight_kg


def _parse_avg_weight_kg(metric_range: str) -> float | None:
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", metric_range or "")]
    if not nums:
        return None
    return sum(nums) / len(nums)


def lookup_breed_thedogapi(breed_query: str) -> dict[str, Any] | None:
    """Query TheDogAPI for breed weight/group metadata when THEDOGAPI_KEY is configured.

    Returns None silently when offline or unconfigured so callers fall back to the
    bundled morphology catalog without failing.
    """
    api_key = os.environ.get("THEDOGAPI_KEY", "").strip()
    if not api_key or not breed_query.strip():
        return None

    url = f"https://api.thedogapi.com/v1/breeds/search?q={urllib.parse.quote(breed_query.strip())}"
    req = urllib.request.Request(
        url,
        headers={"x-api-key": api_key, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    if not items or not isinstance(items, list):
        return None

    top = items[0]
    weight_metric = (top.get("weight") or {}).get("metric", "")
    avg_kg = _parse_avg_weight_kg(weight_metric)
    return {
        "breed": top.get("name", breed_query),
        "breed_group": top.get("breed_group", ""),
        "size_class": infer_size_from_weight_kg(avg_kg),
        "avg_weight_kg": avg_kg,
        # No ear/muzzle/tail/coat keys on purpose: TheDogAPI doesn't report
        # anatomy, and guessing "long tail / clear coat" would hide occlusions
        # from B3. dog_profile.resolve_dog_profile fills those from the catalog
        # or user input instead.
    }
