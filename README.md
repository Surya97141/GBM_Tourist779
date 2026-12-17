# Tourist Crowd Detection & Alternative Recommendation

Popular places in Jaipur get packed, and when you arrive at a crowded fort or bazaar the
choice is usually to queue or give up. This project takes a photo of the place, counts
the people in it with a YOLO model, and if it's busy, suggests similar places nearby
that aren't, with a short note on why each one is worth a look.

**Live demo:** <https://gbmtourist779-csq83mkesmhakcbjudgide.streamlit.app/>

## Using the demo

Pick a destination, upload a photo of it (JPG or PNG), and click **Check crowd & get
alternatives**. The first request after the app wakes up takes a few extra seconds while
the model loads.

**About the dropdown:** the destination list is hardcoded to five places (Amber Fort,
Jaigarh Fort, Hawa Mahal, Johari Bazaar and Birla Mandir, in `DEMO_DESTINATIONS` in
`demo_ui/app.py`). The alternatives are still chosen from all 21 places in
`track_A_filtering/destinations.json`. To offer another place in the dropdown, add its id
and name to that list.

Crowd readings are kept for 30 minutes per destination, so a second photo of the same
place within that time reuses the first reading instead of being analysed again.

## How it works

The work is split into three tracks, with an orchestrator that decides what to call and
when.

- **Track B, crowd detection** (`track_B_CV/`): a YOLOv8n model fine-tuned on
  person-only data counts people in the photo (confidence threshold 0.35). Dark photos get
  a contrast boost (CLAHE) first. The count becomes a level: LOW (up to 5), MEDIUM (up to
  15), HIGH (up to 35) or VERY_HIGH.
- **Orchestrator** (`agent_orchestrator/`): if the level is LOW or MEDIUM, the place is
  fine and that's the answer. If it's HIGH or VERY_HIGH, it asks Track A for
  alternatives. If the detections are too uncertain (average confidence below 0.4), it asks
  for another photo instead of guessing.
- **Track A, recommendations** (`track_A_filtering/`): each place's description is
  embedded with `all-MiniLM-L6-v2` and stored in a FAISS index. Candidates are the most
  similar places within 20 km (widened once to 40 km if nothing turns up), skipping any
  that are crowded themselves. They're ranked by 70% similarity and 30% closeness, and
  the top three are returned.
- **Track C, explanations** (`track_C_NLP/`): one sentence per suggestion. With a Groq
  API key it uses `llama-3.1-8b-instant`; without one, or if the call fails, it falls back
  to built-in templates, so a missing key never breaks a recommendation.

Design decisions and their trade-offs are written up in
[track_A_filtering/LOGBOOK.md](track_A_filtering/LOGBOOK.md).

### The detection model

`track_B_CV/yolov8n_best.pt` started from COCO-pretrained YOLOv8n and was fine-tuned for
100 epochs at 640 px. Its training log reports precision 0.81, recall 0.64 and mAP50 0.74
on its validation set. `model_training/` has the scripts that pull those numbers out of
the checkpoint, a speed comparison of YOLOv8n/s/m on CPU (the nano model was about 1 s
per image, the medium one about 3.5 s), and a short
reproducible training run on Ultralytics' coco128 sample set.

## Running it locally

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r demo_ui/requirements.txt
streamlit run demo_ui/app.py
```

This runs everything in the Streamlit process. On Python 3.12 / Linux x86_64 it installs
the CPU-only PyTorch wheels; elsewhere it gets the regular (larger) build. OpenCV needs
`libgl1` and `libglib2.0-0` on Debian/Ubuntu (listed in `packages.txt`).

To run the API and the UI separately instead:

```bash
pip install -r requirements.txt streamlit==1.61.1
uvicorn agent_orchestrator.app:app --reload                       # terminal 1
API_BASE_URL=http://127.0.0.1:8000 streamlit run demo_ui/app.py   # terminal 2
```

Optional keys:

- `GROQ_API_KEY` in `.env` (copy `.env.example`) for LLM-written explanations.
- `OPENWEATHER_API_KEY` in `demo_ui/.env` (copy `demo_ui/.env.example`) to show the
  weather next to the destination.

## Tests

```bash
pip install -r requirements.txt streamlit==1.61.1
pytest tests/
```

The tests cover the API, the orchestrator's decisions, recommendations, explanations,
the crowd-reading store and the Streamlit app itself (through Streamlit's `AppTest`).

## Deployment

**Streamlit Community Cloud (what the live demo uses):** main file `demo_ui/app.py`,
Python 3.12 under Advanced settings (other versions fall back to the large PyTorch
build). Community Cloud picks up `demo_ui/requirements.txt` and the system packages in
`packages.txt`. Add `GROQ_API_KEY` and `OPENWEATHER_API_KEY` as secrets if you want them,
and leave `API_BASE_URL` unset.

**Render API + Streamlit UI:** `render.yaml` defines the API as a Render web service
(`requirements-render.txt`, CPU-only torch, headless OpenCV). Point the Streamlit app at
it with the secret `API_BASE_URL = "https://<service>.onrender.com"`. Choose an instance
with at least 1 GB of memory.

Measured locally in a container with one 1920×1080 photo: the single app peaked at about
470 MB including the first model load, and the API at about 460 MB. That fits Community
Cloud's free tier but leaves little room for several users at once.

## Limitations

- The crowd level comes from one photo and fixed thresholds. It isn't a live feed, so
  check conditions before you travel.
- Crowd readings live in memory: they're shared by everyone using the app and reset when
  it restarts.
- People counting with YOLO misses people in dense or far-away crowds, so very busy
  photos are likely undercounted.
- Two orchestrator outcomes, "send another photo" (low confidence) and "which do you
  prefer?" (near-tied suggestions), aren't handled by the demo UI yet; they show up as
  raw JSON.
- The catalogue is 21 places in one city, and some coordinates are approximate.

## Repository layout

```
agent_orchestrator/   FastAPI app and the decision logic tying the tracks together
track_A_filtering/    destination data, embeddings, FAISS index, recommendations
track_B_CV/           YOLO crowd detection (API, model, local webcam demo)
track_C_NLP/          rule-based explanations
shared/               the in-memory crowd-reading store
demo_ui/              Streamlit app
model_training/       training history, model comparison, a reproducible demo run
tests/                pytest suite
```

## Team

- **Surya** ([@Surya97141](https://github.com/Surya97141)): Track A (recommendations) and
  the orchestrator
- **Himanshi**: Track B (crowd detection)
- **Devansh**: Track C (explanations)

## License

MIT. See [LICENSE](LICENSE).
