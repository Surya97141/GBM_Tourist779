import pytest

from demo_ui.api_config import (
    DEFAULT_API_BASE_URL,
    configured_api_base_url,
    recommend_endpoint,
    resolve_api_base_url,
)

SECRET_URL = "https://secret.example.com"
ENV_URL = "https://env.example.com"


class MissingSecretsFile:
    def get(self, key, default=None):
        raise FileNotFoundError("No secrets found")


def test_secret_takes_precedence_over_environment():
    url = resolve_api_base_url({"API_BASE_URL": SECRET_URL}, {"API_BASE_URL": ENV_URL})
    assert url == SECRET_URL


def test_environment_used_when_secret_absent():
    assert resolve_api_base_url({}, {"API_BASE_URL": ENV_URL}) == ENV_URL


def test_environment_used_when_secret_blank():
    assert resolve_api_base_url({"API_BASE_URL": "  "}, {"API_BASE_URL": ENV_URL}) == ENV_URL


def test_environment_used_when_secrets_file_missing():
    assert resolve_api_base_url(MissingSecretsFile(), {"API_BASE_URL": ENV_URL}) == ENV_URL


def test_local_default_when_nothing_configured():
    assert resolve_api_base_url(MissingSecretsFile(), {}) == DEFAULT_API_BASE_URL
    assert resolve_api_base_url(None, {}) == DEFAULT_API_BASE_URL


def test_values_are_stripped():
    assert resolve_api_base_url({"API_BASE_URL": f" {SECRET_URL}\n"}, {}) == SECRET_URL


def test_reads_process_environment_by_default(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", ENV_URL)
    assert resolve_api_base_url({}) == ENV_URL


@pytest.mark.parametrize(
    "base_url",
    [
        "https://api.example.com",
        "https://api.example.com/",
        "https://api.example.com/recommend",
        "https://api.example.com/recommend/",
        " https://api.example.com ",
    ],
)
def test_recommend_endpoint_appended_exactly_once(base_url):
    assert recommend_endpoint(base_url) == "https://api.example.com/recommend"


def test_recommend_endpoint_keeps_base_path():
    assert recommend_endpoint("https://example.com/api/") == "https://example.com/api/recommend"


def test_local_default_endpoint():
    assert recommend_endpoint(DEFAULT_API_BASE_URL) == "http://127.0.0.1:8000/recommend"


def test_configured_url_is_none_when_nothing_set():
    assert configured_api_base_url(MissingSecretsFile(), {}) is None
    assert configured_api_base_url({"API_BASE_URL": " "}, {"API_BASE_URL": ""}) is None


def test_configured_url_uses_same_precedence():
    assert configured_api_base_url({"API_BASE_URL": SECRET_URL}, {"API_BASE_URL": ENV_URL}) == SECRET_URL
    assert configured_api_base_url({}, {"API_BASE_URL": ENV_URL}) == ENV_URL
