import io
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

from shared.barrier_store import barrier_store

MODEL_PATH = Path(__file__).resolve().parent / "yolov8n_best.pt"
PERSON_CLASS = [0]
CONF_THRESHOLD = 0.35


def load_model() -> YOLO:
    return YOLO(str(MODEL_PATH))


def preprocess_image(image_bytes: bytes) -> np.ndarray:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    imgbgr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

    h, w = imgbgr.shape[:2]
    if max(h, w) > 640:
        scale = 640 / max(h, w)
        imgbgr = cv2.resize(imgbgr, (int(w * scale), int(h * scale)))
    gray = cv2.cvtColor(imgbgr, cv2.COLOR_BGR2GRAY)
    if np.mean(gray) < 80:
        lab = cv2.cvtColor(imgbgr, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l_enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(
            l
        )
        imgbgr = cv2.cvtColor(
            cv2.merge((l_enhanced, a, b)), cv2.COLOR_LAB2BGR
        )

    return imgbgr


def determine_crowd_level(count: int) -> str:
    if count <= 5:
        return "LOW"
    elif count <= 15:
        return "MEDIUM"
    elif count <= 35:
        return "HIGH"
    else:
        return "VERY_HIGH"


def detect_crowd(model, image_bytes: bytes, destination_id: str) -> dict:
    try:
        processed_img = preprocess_image(image_bytes)

        results = model.predict(
            source=processed_img, classes=PERSON_CLASS, conf=CONF_THRESHOLD, verbose=False
        )

        boxes = results[0].boxes
        estimated_count = len(boxes) if boxes is not None else 0
        crowd_level = determine_crowd_level(estimated_count)
        barrier_store.set(destination_id, crowd_level, estimated_count)

        return {
            "status": "success",
            "destination_id": destination_id,
            "estimated_count": estimated_count,
            "crowd_level": crowd_level,
            "confidence_scores": (
                [round(float(c), 2) for c in boxes.conf.tolist()]
                if boxes is not None and len(boxes) > 0
                else []
            ),
        }

    except Exception as e:
        return {
            "status": "fallback",
            "destination_id": destination_id,
            "estimated_count": None,
            "crowd_level": "unknown",
            "error_message": str(e),
        }
