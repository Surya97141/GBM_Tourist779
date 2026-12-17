import sys
import threading
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent_orchestrator.orchestrator import TrackBClient
from track_B_CV.detector import detect_crowd


class LocalTrackBClient(TrackBClient):
    def __init__(self, model):
        self._model = model
        # Streamlit sessions share this cached client across threads; Ultralytics models are not thread-safe.
        self._lock = threading.Lock()

    def detect(self, image_bytes: bytes, destination_id: str) -> dict:
        with self._lock:
            return detect_crowd(self._model, image_bytes, destination_id)
