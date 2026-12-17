import os
from collections.abc import Mapping

API_BASE_URL_KEY = "API_BASE_URL"
DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"
RECOMMEND_PATH = "/recommend"


def _read_secret(secrets, key: str):
    try:
        return secrets.get(key)
    # st.secrets raises a FileNotFoundError subclass when no secrets.toml exists.
    except FileNotFoundError:
        return None


def configured_api_base_url(secrets=None, environ: Mapping | None = None) -> str | None:
    environ = os.environ if environ is None else environ
    candidates = (
        _read_secret(secrets, API_BASE_URL_KEY) if secrets is not None else None,
        environ.get(API_BASE_URL_KEY),
    )
    for value in candidates:
        if value and str(value).strip():
            return str(value).strip()
    return None


def resolve_api_base_url(secrets=None, environ: Mapping | None = None) -> str:
    return configured_api_base_url(secrets, environ) or DEFAULT_API_BASE_URL


def recommend_endpoint(base_url: str) -> str:
    base = base_url.strip().rstrip("/")
    if base.endswith(RECOMMEND_PATH):
        base = base[: -len(RECOMMEND_PATH)]
    return base + RECOMMEND_PATH
