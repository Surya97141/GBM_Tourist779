"""Streamlit crowd check: runs the pipeline in-process, or calls a remote API when API_BASE_URL is set."""

import json
import sys
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

from api_config import configured_api_base_url, recommend_endpoint
from weather import get_weather

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(REPO_ROOT / ".env")

API_BASE_URL = configured_api_base_url(st.secrets)
RECOMMEND_ENDPOINT = recommend_endpoint(API_BASE_URL) if API_BASE_URL else None

DEMO_DESTINATIONS = [
    ("dest_001", "Amber Fort"),
    ("dest_006", "Jaigarh Fort"),
    ("dest_003", "Hawa Mahal"),
    ("dest_012", "Johari Bazaar"),
    ("dest_009", "Birla Mandir"),
]

DESTINATIONS_PATH = REPO_ROOT / "track_A_filtering" / "destinations.json"


def load_destination_coordinates():
    with open(DESTINATIONS_PATH, encoding="utf-8") as f:
        destinations = json.load(f)
    return {d["destination_id"]: (d["lat"], d["lng"]) for d in destinations}


SUBMIT_TIMEOUT_SECONDS = 15


def submit_photo_remote(uploaded_file, destination_id):
    try:
        response = requests.post(
            RECOMMEND_ENDPOINT,
            data={"destination_id": destination_id},
            files={"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)},
            timeout=SUBMIT_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError:
        return {
            "status": "error",
            "message": f"Could not reach the backend at {RECOMMEND_ENDPOINT}. Is agent_orchestrator/app.py running?",
        }
    except requests.exceptions.Timeout:
        return {"status": "error", "message": f"Request timed out after {SUBMIT_TIMEOUT_SECONDS} seconds."}
    except requests.exceptions.RequestException as e:
        return {"status": "error", "message": str(e)}


@st.cache_resource(show_spinner="Loading crowd detection model...")
def load_local_pipeline():
    from agent_orchestrator.local_track_b_client import LocalTrackBClient
    from agent_orchestrator.track_c_client import GroqTrackCClient
    from track_B_CV.detector import load_model

    return LocalTrackBClient(load_model()), GroqTrackCClient()


def submit_photo_local(uploaded_file, destination_id):
    try:
        from agent_orchestrator.orchestrator import recommend_from_photo

        track_b_client, track_c_client = load_local_pipeline()
        return recommend_from_photo(destination_id, uploaded_file.getvalue(), track_b_client, track_c_client)
    except Exception as e:
        return {"status": "error", "message": f"Recommendation pipeline failed: {e}"}


def submit_photo(uploaded_file, destination_id):
    if RECOMMEND_ENDPOINT:
        return submit_photo_remote(uploaded_file, destination_id)
    return submit_photo_local(uploaded_file, destination_id)


def render_recommendation_card(rec):
    with st.container(border=True):
        st.markdown(f"**{rec['name']}**")
        st.caption(f"{rec['category']} · {rec['distance_km']:.1f} km away")
        st.write(rec["explanation"])


def render_response(response):
    status = response.get("status")

    if status in ("error", "invalid_request"):
        st.error(response["message"])
        return

    if status == "success":
        crowd_level = response.get("crowd_level")
        if crowd_level:
            st.error(f"Crowd level: {crowd_level}")
        else:
            st.error("This destination is currently crowded.")
        st.subheader("Nearby alternatives")
        for rec in response.get("recommendations", []):
            render_recommendation_card(rec)
        return

    if status == "not_barriered":
        crowd_level = response.get("crowd_level", "unknown")
        st.success(f"Crowd level: {crowd_level} — no rerouting needed, this destination looks fine to visit.")
        return

    if status == "unknown_destination":
        st.error(f"Unknown destination_id: {response.get('destination_id')}")
        return

    if status == "no_alternatives_found":
        crowd_level = response.get("crowd_level")
        if crowd_level:
            st.error(f"Crowd level: {crowd_level}")
        else:
            st.error("This destination is currently crowded.")
        radius_used = response.get("radius_used")
        radius_expanded = response.get("radius_expanded")
        if radius_expanded:
            st.warning(
                f"Looked within {radius_used} km (widened from the default search radius) "
                f"and found no clear alternative nearby."
            )
        else:
            st.warning(f"Looked within {radius_used} km and found no clear alternative nearby.")
        return

    st.warning(f"Unexpected response status: {status!r} — showing the raw response so nothing is hidden.")
    st.json(response)


st.title("Crowd Check Demo")
if RECOMMEND_ENDPOINT:
    st.caption("Sends the photo to the recommendation API at " + RECOMMEND_ENDPOINT)
else:
    st.caption("Runs crowd detection and recommendations in this app.")

destination_names = [name for _, name in DEMO_DESTINATIONS]
destination_lookup = {name: dest_id for dest_id, name in DEMO_DESTINATIONS}
destination_coordinates = load_destination_coordinates()

selected_name = st.selectbox("Destination", destination_names)
selected_id = destination_lookup[selected_name]

coordinates = destination_coordinates.get(selected_id)
if coordinates is not None:
    weather = get_weather(*coordinates)
    if weather.get("available"):
        st.caption(f"{selected_name} — {weather['temperature']:.0f}°C, {weather['description']}")

uploaded_file = st.file_uploader("Photo of the destination", type=["jpg", "jpeg", "png"])

col1, col2 = st.columns(2)

with col1:
    if uploaded_file is not None:
        st.image(uploaded_file, caption="Uploaded photo")

if st.button("Check crowd & get alternatives", disabled=uploaded_file is None):
    with st.spinner("Checking..."):
        response = submit_photo(uploaded_file, selected_id)
    with col2:
        render_response(response)
