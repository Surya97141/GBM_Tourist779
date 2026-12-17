# Tourist Crowd Detection & Alternative Recommendation System

A photo-driven prototype for helping visitors in Jaipur find alternatives when a destination appears crowded. The system combines computer-vision crowd estimation, destination filtering/retrieval, and natural-language explanations in one recommendation flow.

## How it works

1. A visitor selects a destination and uploads a photo in the Streamlit interface.
2. The orchestrator checks whether the saved crowd reading is stale and, when needed, calls the YOLO-based crowd detector. It runs inside the Streamlit app by default, or in the FastAPI service when `API_BASE_URL` is set.
3. The recommendation component searches nearby destinations using the project's curated destination data and vector index.
4. An explanation is generated with the optional Groq API; a rule-based explanation is used when Groq is unavailable.

The Streamlit photo-upload flow does **not** require a webcam, locally or when hosted. The OpenCV camera overlay (`track_B_CV/live_demo.py`) is a local-only demonstration script and is not part of the hosted flow.

## Run locally

Run these commands from the repository root. The model and Python dependencies take time and disk space to install.

### Single app (no API server)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r demo_ui/requirements.txt
streamlit run demo_ui/app.py
```

Open the address Streamlit prints (normally `http://localhost:8501`). The app loads the YOLO model once per process on the first submit, then runs detection, recommendations and explanations in the same process.

`demo_ui/requirements.txt` installs CPU-only `torch`/`torchvision` wheels on Python 3.12, Linux x86_64. On other Python versions or platforms it installs `torch==2.13.0`/`torchvision==0.28.0` from PyPI, which on Linux is the larger CUDA build. It also installs `opencv-python` (required by Ultralytics), which needs the system libraries listed in `packages.txt` (`libgl1`, `libglib2.0-0` on Debian/Ubuntu).

### API and UI as separate processes

```bash
pip install -r requirements.txt streamlit==1.61.1
uvicorn agent_orchestrator.app:app --reload                  # terminal 1
API_BASE_URL=http://127.0.0.1:8000 streamlit run demo_ui/app.py  # terminal 2
```

The app calls a remote API only when `API_BASE_URL` is set, read first from the Streamlit secret and then from the environment variable. When it is unset or blank, the app runs the pipeline in-process. It appends `/recommend` itself; a value that already ends in `/recommend` is not doubled.

### Optional keys

- Set `GROQ_API_KEY` in `.env` (copy `.env.example`) to enable LLM-generated explanations. Without it, the rule-based explanation is used.
- Set `OPENWEATHER_API_KEY` in `demo_ui/.env` (copy `demo_ui/.env.example`) to show weather. Weather is optional.

## Tests

```bash
pip install -r requirements.txt streamlit==1.61.1
pytest tests/
```

`tests/test_streamlit_app.py` drives `demo_ui/app.py` with Streamlit's `AppTest` (upload, submit, rendered result) and is skipped if Streamlit is not installed.

## Deployment

Two hosted setups are supported. The single Streamlit app needs no backend service; the Render setup runs the API separately.

### Option 1: single app on Streamlit Community Cloud

Files Community Cloud uses:

- `demo_ui/requirements.txt`: Community Cloud looks for a dependency file in the entrypoint's directory before the repository root, so this file is used instead of the root `requirements.txt`. It pins CPU-only `torch`/`torchvision` wheels for Python 3.12 by direct URL, which works with both uv and pip; an `--extra-index-url` would make uv take packages such as `requests` from the PyTorch index, where the pinned versions are missing.
- `packages.txt` (repository root): `libgl1` and `libglib2.0-0`, needed by `opencv-python`, which Ultralytics installs.

Steps:

1. Push the repository to GitHub.
2. In Community Cloud, create an app from the repository with main file path `demo_ui/app.py`.
3. Under **Advanced settings**, select Python **3.12**; other versions fall back to the PyPI `torch` build. Changing the Python version later requires deleting and redeploying the app.
4. Optionally add secrets (TOML). Root-level secrets are also exposed as environment variables, which is how the Groq and weather code read them:

   ```toml
   GROQ_API_KEY = "<optional>"
   OPENWEATHER_API_KEY = "<optional>"
   ```

   Do not set `API_BASE_URL` for this setup; setting it switches the app to calling a remote API.
5. Deploy, select a destination, upload a JPG/PNG photo, and submit. The first submit after a start loads the model.

Community Cloud limits, from Streamlit's documentation ([manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app), stated "as of February 2024" and "may change at any time without notice"): about 690 MB minimum to 2.7 GB maximum memory, 0.078 to 2 CPU cores, up to 50 GB storage. Apps with no traffic for 12 hours go to sleep. Apps that exceed their limits may be throttled or stop working. Other sources: [app dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization), [secrets](https://docs.streamlit.io/develop/concepts/connections/secrets-management), [Python version](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

Tested locally, not on Community Cloud: in a `python:3.12-slim-bullseye` container (Python 3.12.11, Debian 11), `uv pip install -r demo_ui/requirements.txt` succeeded with the CPU-only torch wheels (1.7 GB of site-packages). `cv2` failed to import (`libxcb.so.1` missing) until the `packages.txt` packages were installed. The Streamlit server answered its health check. One 1920x1080 photo submitted through `demo_ui/app.py` with Streamlit's `AppTest` took 12.6 s including the first model load and peaked at 466 MiB. This was one process running the app script, not a live server with browser sessions. The idle Streamlit server measured 59 MiB before any session. That fits the documented 690 MB minimum, with little room for larger photos or several concurrent users.

### Option 2: Render API with a Streamlit UI

`render.yaml` at the repository root defines one Python web service:

- build: `pip install -r requirements-render.txt && pip install --no-deps ultralytics==8.4.120`, from the repository root
- start: `uvicorn agent_orchestrator.app:app --host 0.0.0.0 --port $PORT`
- health check: `GET /`
- `PYTHON_VERSION=3.12.3`

`requirements-render.txt` holds only what the API imports at runtime: CPU-only `torch`/`torchvision` from the PyTorch CPU index, `opencv-python-headless`, and Ultralytics' other dependencies, pinned. Ultralytics is installed with `--no-deps` so it cannot pull in the GUI `opencv-python`. This build was run in the `python:3.12.3-slim` container (Debian 12, no `libGL`), not on Render: it installed with exit code 0, the test suite passed, and the API answered `GET /` and a real image `POST /recommend` with HTTP 200. `pip check` reports `ultralytics 8.4.120 requires opencv-python, which is not installed`; this is expected. API memory in that container: 340 MiB after startup, 464 MiB peak after one `/recommend` request, so a 512 MB instance has almost no headroom.

`render.yaml` sets no `plan`. Choose the instance type yourself and check what Render preselects.

Steps:

1. In Render, choose **New > Blueprint**, select the repository, pick an instance type with at least 1 GB, and apply `render.yaml`.
2. When prompted, enter `GROQ_API_KEY`, or leave it empty to use rule-based explanations.
3. Confirm `https://<service-name>.onrender.com/` returns `{"status": "running", ...}`.
4. Deploy the Streamlit app as in Option 1, and add the secret `API_BASE_URL = "https://<service-name>.onrender.com"`. The UI still installs the full `demo_ui/requirements.txt`, including torch, even though it only makes HTTP calls in this setup.

### Settings

| Where | Name | Required | Purpose |
| --- | --- | --- | --- |
| Streamlit | `GROQ_API_KEY` | No | Option 1: LLM explanations; rule-based text without it |
| Streamlit | `OPENWEATHER_API_KEY` | No | Weather caption next to the destination |
| Streamlit | `API_BASE_URL` | Option 2 only | Public HTTPS base URL of the Render service |
| Render | `GROQ_API_KEY` | No | Option 2: LLM explanations |
| Render | `PYTHON_VERSION` | Set in `render.yaml` | Python runtime for the build |

Do not commit `.env` files or `secrets.toml`; enter values in the Streamlit and Render dashboards.

### Resource limitations

- **Memory:** detection, retrieval and explanation share one process with torch, Ultralytics YOLO and FAISS. Measured peaks for one uploaded image are listed under each option above; larger photos and concurrent users use more. All Community Cloud sessions share one app process and one cached model.
- **Model loading:** the first submit after a start or sleep loads the model before running detection.
- **Concurrency:** in the single app, detections run one at a time on the shared model, so simultaneous users wait for each other.
- **System packages:** `packages.txt` installation was tested only in a Debian 11 container, where the `bullseye-security` source returned 404 and had to be disabled. If apt fails on Community Cloud, `import cv2` fails and every submit shows a `libxcb`/`libGL` error.
- **State:** crowd readings live in process memory. They reset when the app or service restarts and are shared by every user of that process.
- **Render dependency drift:** `requirements-render.txt` pins direct dependencies only. When upgrading `ultralytics`, update its dependency list there and keep `opencv-python` out.
- **Render cold starts:** if the chosen instance type sleeps when idle, the Option 2 UI's 15-second timeout can expire on the first request; retry once the health check responds.

## Repository map

- `agent_orchestrator/` — API and coordination of detection, recommendation, and explanation
- `track_A_filtering/` — destination data and recommendation retrieval
- `track_B_CV/` — YOLO-based crowd detection API and local camera demo
- `track_C_NLP/` — recommendation explanation logic
- `demo_ui/` — Streamlit photo-upload app (in-process pipeline or remote API client)
- `tests/` — API, orchestration, recommendation and Streamlit app tests

## Limitations

Crowd levels are inferred from the submitted image and configured thresholds; this is not a live sensor feed or a guarantee of current conditions at a destination. Treat recommendations as decision support, and verify conditions before travelling.
