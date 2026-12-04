"""
API key auth for lab deployments.

- Unset keys → open (local dev), unless ``EHR_REQUIRE_API_KEY=1`` / workspace
  ``require_api_key`` forces configuration.
- ``API_KEY`` → full **operator** access (mutations + jobs).
- ``API_KEY_READONLY`` → **viewer** (GET / HEAD only).
- Header: ``X-API-Key``.
"""

from __future__ import annotations

import os
from typing import Literal

from fastapi import Header, HTTPException, Request

Role = Literal["operator", "viewer"]


def _truthy(raw: str | None) -> bool:
    return (raw or "").strip().lower() in {"1", "true", "yes", "on"}


def require_api_key_enforced() -> bool:
    if _truthy(os.environ.get("EHR_REQUIRE_API_KEY")):
        return True
    try:
        from openhealth.config_store import load_config

        return bool(load_config().get("require_api_key"))
    except Exception:
        return False


def configured_keys() -> dict[str, Role]:
    """Map plaintext key → role (operator wins if duplicated)."""
    out: dict[str, Role] = {}
    ro = os.environ.get("API_KEY_READONLY", "").strip()
    if ro:
        out[ro] = "viewer"
    full = os.environ.get("API_KEY", "").strip()
    if full:
        out[full] = "operator"
    return out


def resolve_role(x_api_key: str | None) -> Role | None:
    keys = configured_keys()
    if not keys:
        return None
    if not x_api_key:
        return None
    return keys.get(x_api_key.strip())


def require_api_key_if_configured(
    request: Request,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
) -> bool:
    keys = configured_keys()
    enforced = require_api_key_enforced()

    if not keys:
        if enforced:
            raise HTTPException(
                status_code=503,
                detail=(
                    "API key required but not configured. "
                    "Set API_KEY (operator) and optionally API_KEY_READONLY (viewer)."
                ),
            )
        request.state.api_role = "operator"
        request.state.api_actor = "anonymous"
        return True

    role = resolve_role(x_api_key)
    if role is None:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

    if role == "viewer" and request.method not in {"GET", "HEAD", "OPTIONS"}:
        raise HTTPException(
            status_code=403,
            detail="Read-only API key cannot mutate datasets, jobs, or models",
        )

    from openhealth.data_audit import actor_from_api_key

    request.state.api_role = role
    request.state.api_actor = actor_from_api_key(x_api_key)
    return True
