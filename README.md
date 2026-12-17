# Tourist Crowd Detection & Alternative Recommendation System

A photo-driven prototype for helping visitors in Jaipur find alternatives when a destination appears crowded. The system combines computer-vision crowd estimation, destination filtering/retrieval, and natural-language explanations in one recommendation flow.

## How it works

1. A visitor selects a destination and uploads a photo in the Streamlit interface.
2. The FastAPI orchestrator checks whether the saved crowd reading is stale and, when needed, calls the YOLO-based crowd detector.
3. The recommendation component searches nearby destinations using the project's curated destination data and vector index.
4. An explanation is generated with the optional Groq API; a rule-based explanation is used when Groq is unavailable.

The Streamlit photo-upload flow does **not** require a webcam. A separate OpenCV camera overlay exists for local, venue-specific demonstrations and is not required to run the recommendation UI.

## Run locally

Use Python and run these commands from the repository root. The model and Python dependencies can take time and disk space to install.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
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

Open the local Streamlit address printed in the terminal (normally `http://localhost:8501`). The UI's API endpoint defaults to `http://127.0.0.1:8000/recommend`, so this setup is for local use on one machine.

## Tests

```bash
pytest tests/
```

## Demo and deployment status

There is no hosted demo URL published in this repository. You can make a short demo recording now by running the local API and UI above, uploading a sample crowd photo, and showing the resulting crowd level and alternatives; no camera is needed for that walkthrough.

For a public interactive demo, deploy the API/model service to a reachable HTTPS endpoint and configure the Streamlit UI to call that endpoint. The current `127.0.0.1` address only works locally and will not reach your computer from a hosted Streamlit app. Keep the local camera overlay as an optional presentation extra rather than a requirement for reviewers.

## Repository map

- `agent_orchestrator/` — API and coordination of detection, recommendation, and explanation
- `track_A_filtering/` — destination data and recommendation retrieval
- `track_B_CV/` — YOLO-based crowd detection API and local camera demo
- `track_C_NLP/` — recommendation explanation logic
- `demo_ui/` — Streamlit photo-upload interface
- `tests/` — API, orchestration, and recommendation tests

## Limitations

Crowd levels are inferred from the submitted image and configured thresholds; this is not a live sensor feed or a guarantee of current conditions at a destination. Treat recommendations as decision support, and verify conditions before travelling.
