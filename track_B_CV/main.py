
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import cv2
from fastapi import FastAPI, File, Form,UploadFile
from fastapi.responses import Response
import numpy as np

from track_B_CV import detector
from track_B_CV.detector import MODEL_PATH, determine_crowd_level, load_model, preprocess_image  # noqa: F401

app = FastAPI(title=" ML Service - Track A & B")
model = load_model()


def drawgrid(image: np.ndarray) -> np.ndarray:
    grid_img = image.copy()
    h, w, _ = grid_img.shape
    gridclr = (0, 0, 255)
    thickness = 3
    cv2.line(grid_img, (w // 3, 0), (w // 3, h), gridclr, thickness)
    cv2.line(grid_img, (2 * w // 3, 0), (2 * w // 3, h), gridclr, thickness)
    cv2.line(grid_img, (0, h // 3), (w, h // 3), gridclr, thickness)
    cv2.line(grid_img, (0, 2 * h // 3), (w, 2 * h // 3), gridclr, thickness)
    return grid_img


@app.get("/")
def home():
    return {"message": "crowd detection api is running"}


@app.post("/detect-crowd")
async def detect_crowd( destination_id:str=Form(...),file: UploadFile = File(...)):
    contents = await file.read()
    return detector.detect_crowd(model, contents, destination_id)


@app.post("/detect-image")
async def detect_image(file: UploadFile = File(...)):
    contents = await file.read()
    processed_img = preprocess_image(contents)
    results = model.predict(
        source=processed_img, classes=[0], conf=0.35, verbose=False
    )
    annote_img = drawgrid(results[0].plot())
    _, encoded_img = cv2.imencode(".jpg", annote_img)
    return Response(content=encoded_img.tobytes(), media_type="image/jpeg")

       