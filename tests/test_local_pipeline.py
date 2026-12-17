import io
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

from agent_orchestrator.config import MAX_UPLOAD_BYTES
from agent_orchestrator.local_track_b_client import LocalTrackBClient
from agent_orchestrator.orchestrator import TrackBClient, TrackCClient, recommend_from_photo
from shared.barrier_store import barrier_store
from track_B_CV.detector import detect_crowd, load_model


def _jpeg_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), color=(200, 200, 200)).save(buf, format="JPEG")
    return buf.getvalue()


class CountingTrackBClient(TrackBClient):
    def __init__(self, crowd_level="VERY_HIGH"):
        self.calls = 0
        self.crowd_level = crowd_level

    def detect(self, image_bytes, destination_id):
        self.calls += 1
        barrier_store.set(destination_id, self.crowd_level, estimated_count=40)
        return {
            "status": "success",
            "destination_id": destination_id,
            "estimated_count": 40,
            "crowd_level": self.crowd_level,
            "confidence_scores": [0.8, 0.9],
        }


class FixedTrackCClient(TrackCClient):
    def explain(self, recommendation):
        return f"{recommendation['name']} is quieter."


class FakeBoxes:
    def __init__(self, confidences):
        self.conf = self
        self._confidences = confidences

    def __len__(self):
        return len(self._confidences)

    def tolist(self):
        return self._confidences


class FakeResult:
    def __init__(self, confidences):
        self.boxes = FakeBoxes(confidences)


class FakeModel:
    def __init__(self, confidences=None, error=None):
        self.confidences = confidences or []
        self.error = error

    def predict(self, **kwargs):
        if self.error:
            raise self.error
        return [FakeResult(self.confidences)]


@pytest.mark.parametrize(
    "destination_id, image_bytes, message",
    [
        ("  ", b"x", "destination_id is required"),
        ("dest_001", b"", "uploaded file is empty"),
        ("dest_001", b"x" * (MAX_UPLOAD_BYTES + 1), "uploaded file is too large"),
    ],
)
def test_recommend_from_photo_rejects_invalid_input(destination_id, image_bytes, message):
    track_b = CountingTrackBClient()
    result = recommend_from_photo(destination_id, image_bytes, track_b, FixedTrackCClient())
    assert result == {"status": "invalid_request", "message": message}
    assert track_b.calls == 0


def test_recommend_from_photo_detects_when_no_fresh_reading():
    track_b = CountingTrackBClient()
    result = recommend_from_photo("dest_001", _jpeg_bytes(), track_b, FixedTrackCClient())
    assert track_b.calls == 1
    assert result["status"] == "success"
    assert result["recommendations"][0]["explanation"].endswith("is quieter.")


def test_recommend_from_photo_reuses_fresh_reading():
    barrier_store.set("dest_001", "LOW", estimated_count=2)
    track_b = CountingTrackBClient()
    result = recommend_from_photo("dest_001", _jpeg_bytes(), track_b, FixedTrackCClient())
    assert track_b.calls == 0
    assert result == {"status": "not_barriered", "destination_id": "dest_001", "crowd_level": "LOW"}


def test_detect_crowd_counts_people_and_stores_reading():
    result = detect_crowd(FakeModel([0.91, 0.5, 0.444]), _jpeg_bytes(), "dest_002")
    assert result == {
        "status": "success",
        "destination_id": "dest_002",
        "estimated_count": 3,
        "crowd_level": "LOW",
        "confidence_scores": [0.91, 0.5, 0.44],
    }
    assert barrier_store.get("dest_002")["crowd_level"] == "LOW"


def test_detect_crowd_returns_fallback_on_model_error():
    result = detect_crowd(FakeModel(error=RuntimeError("boom")), _jpeg_bytes(), "dest_002")
    assert result["status"] == "fallback"
    assert result["crowd_level"] == "unknown"
    assert result["error_message"] == "boom"
    assert barrier_store.get("dest_002") is None


def test_detect_crowd_returns_fallback_on_unreadable_image():
    result = detect_crowd(FakeModel(), b"not an image", "dest_002")
    assert result["status"] == "fallback"


def test_local_client_runs_tracked_weights():
    result = LocalTrackBClient(load_model()).detect(_jpeg_bytes(), "dest_010")
    assert result["status"] == "success"
    assert result["crowd_level"] == "LOW"
    assert barrier_store.get("dest_010") is not None


class ConcurrencyTrackingModel(FakeModel):
    def __init__(self):
        super().__init__()
        self.active = 0
        self.max_active = 0
        self._counter_lock = threading.Lock()

    def predict(self, **kwargs):
        with self._counter_lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        time.sleep(0.05)
        with self._counter_lock:
            self.active -= 1
        return super().predict(**kwargs)


def test_local_client_serializes_shared_model_inference():
    model = ConcurrencyTrackingModel()
    client = LocalTrackBClient(model)
    image = _jpeg_bytes()
    threads = [threading.Thread(target=client.detect, args=(image, f"dest_00{i}")) for i in range(1, 5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert model.max_active == 1


def test_in_process_pipeline_does_not_import_fastapi():
    repo_root = Path(__file__).resolve().parent.parent
    code = (
        "import sys; sys.path.insert(0, %r);"
        "import agent_orchestrator.local_track_b_client, agent_orchestrator.track_c_client, agent_orchestrator.orchestrator;"
        "loaded = sorted(m for m in sys.modules if m.split('.')[0] in ('fastapi', 'starlette', 'uvicorn') or m in ('agent_orchestrator.app', 'agent_orchestrator.track_b_client', 'track_B_CV.main'));"
        "print(loaded)"
    ) % str(repo_root)
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.strip().splitlines()[-1] == "[]"
