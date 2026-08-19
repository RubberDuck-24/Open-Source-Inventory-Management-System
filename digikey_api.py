"""
digikey_api.py  –  DigiKey Product Information API v4 client

Looks up a part by DigiKey part number or manufacturer part number and
returns normalised fields (manufacturer, description, package, datasheet
URL, etc). Uses the OAuth2 client-credentials flow with the Client ID /
Secret configured in Settings.

Requires a free app registration at https://developer.digikey.com
subscribed to the "Product Information API v4".
"""

import time
import requests

import settings as cfg

PROD_BASE_URL    = "https://api.digikey.com"
SANDBOX_BASE_URL = "https://sandbox-api.digikey.com"

_token_cache = {"access_token": None, "expires_at": 0}


class DigiKeyError(Exception):
    pass


def _base_url() -> str:
    return SANDBOX_BASE_URL if cfg.get("digikey_sandbox") else PROD_BASE_URL


def _get_token() -> str:
    """Return a cached OAuth2 access token, fetching a new one if needed."""
    if _token_cache["access_token"] and time.time() < _token_cache["expires_at"]:
        return _token_cache["access_token"]

    client_id     = cfg.get("digikey_client_id")
    client_secret = cfg.get("digikey_client_secret")
    if not client_id or not client_secret:
        raise DigiKeyError(
            "DigiKey API credentials are not set. Add your Client ID and "
            "Client Secret in Settings → DigiKey API."
        )

    try:
        resp = requests.post(
            f"{_base_url()}/v1/oauth2/token",
            data={
                "client_id":     client_id,
                "client_secret": client_secret,
                "grant_type":    "client_credentials",
            },
            timeout=15,
        )
    except requests.RequestException as e:
        raise DigiKeyError(f"Could not reach DigiKey: {e}")

    if resp.status_code != 200:
        raise DigiKeyError(
            f"DigiKey authentication failed ({resp.status_code}): {resp.text[:300]}"
        )

    data  = resp.json()
    token = data.get("access_token")
    if not token:
        raise DigiKeyError("DigiKey did not return an access token.")

    _token_cache["access_token"] = token
    _token_cache["expires_at"]   = time.time() + int(data.get("expires_in", 600)) - 30
    return token


def _headers() -> dict:
    client_id = cfg.get("digikey_client_id")
    return {
        "Authorization":         f"Bearer {_get_token()}",
        "X-DIGIKEY-Client-Id":   client_id,
        "X-DIGIKEY-Locale-Site": "US",
        "X-DIGIKEY-Locale-Language": "en",
        "X-DIGIKEY-Locale-Currency": "USD",
        "X-DIGIKEY-Customer-Id": "0",
        "Content-Type":          "application/json",
        "Accept":                "application/json",
    }


def _extract_param(parameters: list, *names) -> str:
    """Best-effort lookup of a named parameter (e.g. 'Package / Case') from
    the product's Parameters list. Matches an exact name first (e.g.
    'Resistance'), then falls back to a prefix match to catch DigiKey
    naming variants (e.g. 'Resistance (Ohms)'). Returns '' if not found."""
    if not parameters:
        return ""
    wanted = [n.lower() for n in names]
    for p in parameters:
        text = (p.get("ParameterText") or p.get("Parameter") or "").lower()
        if text in wanted:
            return p.get("ValueText") or p.get("Value") or ""
    for p in parameters:
        text = (p.get("ParameterText") or p.get("Parameter") or "").lower()
        if "tolerance" in text or "coefficient" in text:
            continue
        if any(text.startswith(w) for w in wanted):
            return p.get("ValueText") or p.get("Value") or ""
    return ""


def _normalize(product: dict) -> dict:
    """Map a DigiKey v4 product object onto PartVault's part fields."""
    manufacturer = ""
    mfr = product.get("Manufacturer")
    if isinstance(mfr, dict):
        manufacturer = mfr.get("Name") or mfr.get("Value") or ""

    description = ""
    detailed_description = ""
    desc = product.get("Description")
    if isinstance(desc, dict):
        description = desc.get("ProductDescription") or desc.get("DetailedDescription") or ""
        detailed_description = desc.get("DetailedDescription") or desc.get("ProductDescription") or ""
    elif isinstance(desc, str):
        description = desc
        detailed_description = desc

    part_number = (
        product.get("ManufacturerProductNumber")
        or product.get("ManufacturerPartNumber")
        or ""
    )

    datasheet_url = product.get("DatasheetUrl") or product.get("PrimaryDatasheet") or ""
    product_url   = product.get("ProductUrl") or ""
    photo_url     = product.get("PhotoUrl") or ""

    category_name = ""
    category = product.get("Category")
    if isinstance(category, dict):
        category_name = category.get("Name") or category.get("Value") or ""
    elif isinstance(category, str):
        category_name = category
    family = product.get("Family")
    family_name = ""
    if isinstance(family, dict):
        family_name = family.get("Name") or family.get("Value") or ""
    elif isinstance(family, str):
        family_name = family

    parameters = product.get("Parameters") or []
    package = _extract_param(parameters, "Package / Case", "Package")
    value   = _extract_param(
        parameters,
        "Resistance", "Capacitance", "Inductance",
        "Voltage - Rated", "Voltage", "Frequency",
    )

    return {
        "manufacturer":         manufacturer,
        "part_number":          part_number,
        "description":          description,
        "detailed_description": detailed_description,
        "package":              package,
        "value":                value,
        "datasheet_url":        datasheet_url,
        "product_url":          product_url,
        "photo_url":            photo_url,
        "category_name":        category_name,
        "family_name":          family_name,
    }


def fetch_photo_bytes(photo_url: str) -> bytes:
    """Download raw image bytes from a DigiKey product photo URL."""
    resp = requests.get(photo_url, timeout=20)
    resp.raise_for_status()
    return resp.content


def test_credentials(client_id: str, client_secret: str, sandbox: bool = False) -> str:
    """
    Verify a Client ID/Secret pair by requesting an OAuth2 token directly
    (does not touch the saved settings or token cache). Returns a short
    success message. Raises DigiKeyError on failure.
    """
    client_id     = (client_id or "").strip()
    client_secret = (client_secret or "").strip()
    if not client_id or not client_secret:
        raise DigiKeyError("Enter both a Client ID and Client Secret first.")

    base = SANDBOX_BASE_URL if sandbox else PROD_BASE_URL
    try:
        resp = requests.post(
            f"{base}/v1/oauth2/token",
            data={
                "client_id":     client_id,
                "client_secret": client_secret,
                "grant_type":    "client_credentials",
            },
            timeout=15,
        )
    except requests.RequestException as e:
        raise DigiKeyError(f"Could not reach DigiKey: {e}")

    if resp.status_code != 200:
        raise DigiKeyError(
            f"Authentication failed ({resp.status_code}): {resp.text[:300]}"
        )
    if not resp.json().get("access_token"):
        raise DigiKeyError("DigiKey did not return an access token.")

    return f"Connected successfully ✓  ({'sandbox' if sandbox else 'production'} API)"


def lookup_part(part_number: str) -> dict:
    """
    Look up a part by DigiKey part number or manufacturer part number.
    Returns a normalised dict (see _normalize). Raises DigiKeyError on
    failure (missing credentials, network error, no results, etc).
    """
    part_number = (part_number or "").strip()
    if not part_number:
        raise DigiKeyError("Enter a part number before looking it up.")

    headers = _headers()

    # 1. Try as an exact DigiKey part number first.
    try:
        resp = requests.get(
            f"{_base_url()}/products/v4/search/{requests.utils.quote(part_number, safe='')}/productdetails",
            headers=headers,
            timeout=20,
        )
    except requests.RequestException as e:
        raise DigiKeyError(f"Could not reach DigiKey: {e}")

    if resp.status_code == 200:
        product = resp.json().get("Product")
        if product:
            return _normalize(product)

    # 2. Fall back to a keyword search (handles manufacturer part numbers).
    try:
        resp = requests.post(
            f"{_base_url()}/products/v4/search/keyword",
            headers=headers,
            json={"Keywords": part_number, "RecordCount": 1, "Offset": 0},
            timeout=20,
        )
    except requests.RequestException as e:
        raise DigiKeyError(f"Could not reach DigiKey: {e}")

    if resp.status_code != 200:
        raise DigiKeyError(
            f"DigiKey lookup failed ({resp.status_code}): {resp.text[:300]}"
        )

    products = resp.json().get("Products") or []
    if not products:
        raise DigiKeyError(f"No DigiKey results found for '{part_number}'.")

    return _normalize(products[0])
