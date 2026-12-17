# Tourist Crowd Detection & Alternative Recommendation System

A photo-driven prototype for helping visitors in Jaipur find alternatives when a destination appears crowded. The system combines computer-vision crowd estimation, destination filtering/retrieval, and natural-language explanations in one recommendation flow.

## How it works

1. A visitor selects a destination and uploads a photo in the Streamlit interface.
2. The FastAPI orchestrator checks whether the saved crowd reading is stale and, when needed, calls the YOLO-based crowd detector.
3. The recommendation component searches nearby destinations using the project's curated destination data and vector index.
4. An explanation is generated with the optional Groq API; a rule-based explanation is used when Groq is unavailable.

The Streamlit photo-upload flow does **not** require a webcam, locally or when hosted. The OpenCV camera overlay (`track_B_CV/live_demo.py`) is a local-only demonstration script and is not part of the hosted flow.

## Run locally

Use Python and run these commands from the repository root. The model and Python dependencies can take time and disk space to install.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional keys:

- Copy `.env.example` to `.env` and set `GROQ_API_KEY` to enable LLM-generated recommendation explanations. Without it, the rule-based explanation is used.
- Copy `demo_ui/.env.example` to `demo_ui/.env` and set `OPENWEATHER_API_KEY` to show weather context. Weather is optional.

Start the API and Streamlit UI in separate terminals, both from the repository root:

```bash
# Terminal 1: API and recommendation pipeline
uvicorn agent_orchestrator.app:app --reload
```

```bash
# Terminal 2: photo-upload UI
pip install -r demo_ui/requirements.txt
streamlit run demo_ui/app.py
```

Open the local Streamlit address printed in the terminal (normally `http://localhost:8501`).

The UI reads the API base URL from, in order: the Streamlit secret `API_BASE_URL`, the environment variable `API_BASE_URL`, then `http://127.0.0.1:8000`. It appends `/recommend` itself, so set only the base URL (a value that already ends in `/recommend` is accepted and not doubled).

## Tests

```bash
pytest tests/
```

## Deployment

The hosted setup splits into two services: the FastAPI backend (detection, retrieval, explanation) on Render, and the Streamlit UI on Streamlit Community Cloud. The UI only makes HTTP calls to the backend and does not install torch or the model.

### 1. Backend on Render

`render.yaml` at the repository root defines one Python web service:

- build: `pip install -r requirements-render.txt && pip install --no-deps ultralytics==8.4.120`, from the repository root
- start: `uvicorn agent_orchestrator.app:app --host 0.0.0.0 --port $PORT`
- health check: `GET /`
- `PYTHON_VERSION=3.12.3`

`requirements-render.txt` holds only what the API imports at runtime:
- CPU-only `torch`/`torchvision` from the PyTorch CPU index
- `opencv-python-headless`
- Ultralytics' other dependencies, pinned

Ultralytics itself is installed with `--no-deps` so it cannot pull in the GUI `opencv-python`, which needs the system library `libGL.so.1`. Training, embedding-build and test packages (`sentence-transformers`, `pandas`, `pytest`) are left out. The root `requirements.txt` is unchanged and remains the local development setup.

This build command was run in the `python:3.12.3-slim` container (Debian 12, no `libGL`), not on Render itself. It installed with exit code 0 and `cv2` was the headless 5.0.0 build. With `pytest` added afterwards, the full test suite passed. The API answered `GET /` and a real image `POST /recommend` with HTTP 200. `pip check` reports `ultralytics 8.4.120 requires opencv-python, which is not installed`. This is expected and does not affect inference.

`render.yaml` deliberately sets no `plan`. Choose the instance type yourself in Render before applying the Blueprint, and check what Render preselects, because it may default to a paid type when no plan is given. See [Resource limitations](#resource-limitations) for sizing.

Steps:

1. Push the repository to GitHub.
2. In Render, choose **New > Blueprint**, select the repository, pick the instance type, and apply `render.yaml`.
3. When prompted, enter `GROQ_API_KEY`, or leave it empty to use rule-based explanations.
4. After the deploy finishes, open `https://<service-name>.onrender.com/` and confirm it returns `{"status": "running", ...}`.

The model weights (`track_B_CV/yolov8n_best.pt`) and the vector index (`track_A_filtering/vector_index.faiss`) are committed to the repository, so no download step is needed at build or start time.

### 2. UI on Streamlit Community Cloud

1. In Streamlit Community Cloud, create an app from this repository with main file path `demo_ui/app.py`. Streamlit uses `demo_ui/requirements.txt` because it sits next to the entrypoint.
2. Under **Advanced settings**, choose Python 3.12 or newer, and add secrets in TOML form:

   ```toml
   API_BASE_URL = "https://<service-name>.onrender.com"
   OPENWEATHER_API_KEY = "<optional>"
   ```

3. Deploy, select a destination, upload a JPG/PNG photo, and submit.

### Required settings

| Where | Name | Required | Purpose |
| --- | --- | --- | --- |
| Render | `GROQ_API_KEY` | No | LLM explanations; rule-based text is used without it |
| Render | `PYTHON_VERSION` | Set in `render.yaml` | Python runtime for the build |
| Streamlit | `API_BASE_URL` | Yes | Public HTTPS base URL of the Render service |
| Streamlit | `OPENWEATHER_API_KEY` | No | Weather caption next to the destination |

Do not commit `.env` files or `secrets.toml`; enter these values in the Render and Streamlit dashboards.

### Resource limitations

- **Memory:** the backend loads torch, Ultralytics YOLO and FAISS in one process. Measured with the Render build on Python 3.12.3: 340 MiB resident after startup and a 464 MiB peak after one `/recommend` request. Larger photos and concurrent requests will use more. A 512 MB instance leaves under 50 MiB of headroom and may be killed for running out of memory; choose an instance with at least 1 GB, and 2 GB for margin.
- **Build size:** the Render install takes about 1.5 GB of site-packages, mostly CPU-only torch (a 192 MB download).
- **Dependency drift:** `requirements-render.txt` pins direct dependencies only. Transitive packages such as `starlette` and `pydantic` resolve at build time and can change between deploys. When upgrading `ultralytics`, check its declared dependencies and update `requirements-render.txt` to match, keeping `opencv-python` out.
- **Cold starts:** if the chosen instance type sleeps when idle, waking it and loading the model takes time. The UI times out after 15 seconds, so the first request after a sleep can fail; retry once the health check responds.
- **State:** crowd readings live in process memory, so they reset on every restart or redeploy and are not shared between instances.

## Repository map

- `agent_orchestrator/` — API and coordination of detection, recommendation, and explanation
- `track_A_filtering/` — destination data and recommendation retrieval
- `track_B_CV/` — YOLO-based crowd detection API and local camera demo
- `track_C_NLP/` — recommendation explanation logic
- `demo_ui/` — Streamlit photo-upload interface
- `tests/` — API, orchestration, and recommendation tests

## Limitations

Crowd levels are inferred from the submitted image and configured thresholds; this is not a live sensor feed or a guarantee of current conditions at a destination. Treat recommendations as decision support, and verify conditions before travelling.
