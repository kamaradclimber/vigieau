"""Helpers for safely resolving known municipal decree PDFs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

import aiohttp

MUNICIPAL_DECREE_ONLY_KEY = "_municipal_decree_only"
MUNICIPAL_DECREE_FILE_KEY = "arreteMunicipalCheminFichier"
MUNICIPAL_DECREE_SHA256_KEY = "_municipal_decree_sha256"
MUNICIPAL_DECREE_RULES_KEY = "_municipal_decree_rules"

MUNICIPAL_PDF_USER_AGENT = (
    "HomeAssistant-Vigieau (+https://github.com/kamaradclimber/vigieau)"
)
MUNICIPAL_PDF_ALLOWED_HOSTS = {"regleau.s3.gra.perf.cloud.ovh.net"}
MUNICIPAL_PDF_MAX_SIZE = 10 * 1024 * 1024
MUNICIPAL_DECREE_DATABASE = (
    Path(__file__).parent / "data" / "municipal_decrees.json"
)


def is_municipal_decree_only(data: object) -> bool:
    """Return whether the API returned a municipal decree without zone data."""
    if not isinstance(data, dict):
        return False

    municipal_decree = data.get(MUNICIPAL_DECREE_FILE_KEY)
    return (
        data.get("id") is None
        and data.get("type") in ("AEP", "SUP", "SOU")
        and isinstance(municipal_decree, str)
        and bool(municipal_decree.strip())
        and data.get("niveauGravite") is None
        and data.get("usages") in (None, [])
    )


def load_municipal_decree_database() -> dict:
    """Load the small, shipped checksum-to-rules database."""
    with MUNICIPAL_DECREE_DATABASE.open(encoding="utf-8") as database_file:
        database = json.load(database_file)

    if database.get("schema_version") != 1 or not isinstance(
        database.get("decrees"), dict
    ):
        raise ValueError("Unsupported municipal decree database schema")

    return database


def find_municipal_decree_rules(
    database: dict, checksum: str, commune_code: str, zone_type: str
) -> dict | None:
    """Find rules for this file, municipality, and water-source type."""
    decree = database.get("decrees", {}).get(checksum.lower())
    if not isinstance(decree, dict):
        return None

    commune_codes = decree.get("commune_codes")
    if not isinstance(commune_codes, list) or str(commune_code) not in commune_codes:
        return None

    zone_types = decree.get("zone_types")
    if not isinstance(zone_types, dict):
        return None
    zone_rules = zone_types.get(zone_type)
    if not isinstance(zone_rules, dict):
        return None

    if zone_rules.get("default") not in ("allowed", "prohibited"):
        return None

    exceptions = zone_rules.get("exceptions", {})
    if not isinstance(exceptions, dict) or any(
        status not in ("allowed", "prohibited") for status in exceptions.values()
    ):
        return None

    return {**decree, "zone_rules": zone_rules}


def municipal_sensor_status(rules: dict, sensor_key: str) -> str | None:
    """Resolve an entity's status from the decree's default and exceptions."""
    zone_rules = rules.get("zone_rules")
    if not isinstance(zone_rules, dict):
        return None

    status = zone_rules.get("exceptions", {}).get(
        sensor_key, zone_rules.get("default")
    )
    return status if status in ("allowed", "prohibited") else None


async def async_download_municipal_pdf_sha256(
    session: aiohttp.ClientSession, url: str
) -> str:
    """Download a municipal PDF and return its SHA-256."""
    parsed_url = urlparse(url)
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname not in MUNICIPAL_PDF_ALLOWED_HOSTS
        or parsed_url.username is not None
        or parsed_url.password is not None
        or parsed_url.port not in (None, 443)
    ):
        raise ValueError("Municipal decree URL is not from an allowed HTTPS host")

    headers = {"User-Agent": MUNICIPAL_PDF_USER_AGENT}
    timeout = aiohttp.ClientTimeout(total=30)
    async with session.get(
        url, headers=headers, timeout=timeout, allow_redirects=False
    ) as response:
        if response.status != 200:
            raise aiohttp.ClientResponseError(
                response.request_info,
                response.history,
                status=response.status,
                message="Unable to download municipal decree PDF",
                headers=response.headers,
            )
        if (
            response.content_length is not None
            and response.content_length > MUNICIPAL_PDF_MAX_SIZE
        ):
            raise ValueError("Municipal decree PDF exceeds the size limit")

        digest = hashlib.sha256()
        prefix = bytearray()
        total_size = 0
        async for chunk in response.content.iter_chunked(64 * 1024):
            total_size += len(chunk)
            if total_size > MUNICIPAL_PDF_MAX_SIZE:
                raise ValueError("Municipal decree PDF exceeds the size limit")
            if len(prefix) < 5:
                prefix.extend(chunk[: 5 - len(prefix)])
            digest.update(chunk)

        if bytes(prefix) != b"%PDF-":
            raise ValueError("Municipal decree response is not a PDF")

        return digest.hexdigest()
