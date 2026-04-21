"""Thin wrapper around the Apify Python SDK.

Handles actor runs, polling for completion, and returning dataset items.
"""

import time
from datetime import datetime, timezone
from typing import Any

from apify_client import ApifyClient

from backend.app.config import settings


_client: ApifyClient | None = None


def get_client() -> ApifyClient:
    global _client
    if _client is None:
        _client = ApifyClient(settings.apify_api_token)
    return _client


def run_actor(
    actor_id: str,
    run_input: dict[str, Any],
    timeout_secs: int = 300,
    poll_interval_secs: int = 5,
) -> tuple[list[dict[str, Any]], float]:
    """Run an Apify actor synchronously and return (items, cost_usd).

    Polls until the run finishes or timeout is reached.
    Raises RuntimeError on actor failure or timeout.
    """
    client = get_client()
    run = client.actor(actor_id).call(run_input=run_input, timeout_secs=timeout_secs)

    run_id = run["id"]
    started = time.monotonic()

    while True:
        run_info = client.run(run_id).get()
        status = run_info["status"]

        if status == "SUCCEEDED":
            items = list(client.dataset(run_info["defaultDatasetId"]).iterate_items())
            cost_usd = run_info.get("stats", {}).get("computeUnits", 0) * 0.3
            return items, cost_usd

        if status in ("FAILED", "ABORTED", "TIMED-OUT"):
            raise RuntimeError(f"Apify actor {actor_id} run {run_id} ended with status {status}")

        if time.monotonic() - started > timeout_secs:
            raise TimeoutError(f"Apify actor {actor_id} run {run_id} exceeded {timeout_secs}s")

        time.sleep(poll_interval_secs)
