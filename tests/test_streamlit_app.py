import io
from pathlib import Path

import pytest
from PIL import Image

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from shared.barrier_store import barrier_store

APP_PATH = str(Path(__file__).resolve().parent.parent / "demo_ui" / "app.py")
RUN_TIMEOUT_SECONDS = 180


def _jpeg_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), color=(120, 130, 140)).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def no_remote_api(monkeypatch):
    monkeypatch.delenv("API_BASE_URL", raising=False)
    monkeypatch.delenv("OPENWEATHER_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def _submit(at, destination_name):
    at.selectbox[0].set_value(destination_name)
    at.file_uploader[0].set_value(("photo.jpg", _jpeg_bytes(), "image/jpeg"))
    at.run(timeout=RUN_TIMEOUT_SECONDS)
    at.button[0].click()
    at.run(timeout=RUN_TIMEOUT_SECONDS)


def test_app_runs_detection_in_process(no_remote_api):
    at = AppTest.from_file(APP_PATH, default_timeout=RUN_TIMEOUT_SECONDS)
    at.run()
    assert "Runs crowd detection and recommendations in this app." in [c.value for c in at.caption]

    _submit(at, "Amber Fort")

    assert not at.exception
    assert [s.value for s in at.success] == [
        "Crowd level: LOW — no rerouting needed, this destination looks fine to visit."
    ]
    assert barrier_store.get("dest_001")["crowd_level"] == "LOW"


def test_app_shows_alternatives_for_crowded_destination(no_remote_api):
    barrier_store.set("dest_001", "VERY_HIGH", estimated_count=40)
    at = AppTest.from_file(APP_PATH, default_timeout=RUN_TIMEOUT_SECONDS)
    at.run()

    _submit(at, "Amber Fort")

    assert not at.exception
    assert "Nearby alternatives" in [s.value for s in at.subheader]
    assert any("km away" in c.value for c in at.caption)
    assert not any("°C" in c.value for c in at.caption)


def test_app_loads_model_once_per_process(no_remote_api, monkeypatch):
    import streamlit as st
    from track_B_CV import detector

    st.cache_resource.clear()
    calls = []
    real_load_model = detector.load_model

    def counting_load_model():
        calls.append(1)
        return real_load_model()

    monkeypatch.setattr(detector, "load_model", counting_load_model)

    for destination_name in ("Amber Fort", "Hawa Mahal"):
        at = AppTest.from_file(APP_PATH, default_timeout=RUN_TIMEOUT_SECONDS)
        at.run()
        _submit(at, destination_name)
        assert not at.exception

    assert len(calls) == 1
    st.cache_resource.clear()


def test_app_uses_remote_api_when_configured(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "https://api.example.invalid/")
    at = AppTest.from_file(APP_PATH, default_timeout=RUN_TIMEOUT_SECONDS)
    at.run()
    assert "Sends the photo to the recommendation API at https://api.example.invalid/recommend" in [
        c.value for c in at.caption
    ]
