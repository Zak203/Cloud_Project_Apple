"""
Maison Vivante
==============
Dashboard Streamlit du projet M5Stack, pensé comme une vraie interface web:
température, humidité, présence, météo extérieure, prévisions et historique.
"""

from __future__ import annotations

import datetime as dt
import html
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account


st.set_page_config(
    page_title="Maison Vivante",
    page_icon="⌂",
    layout="wide",
    initial_sidebar_state="collapsed",
)


CSS = """
<style>
:root {
    --bg: #f5f7f4;
    --ink: #182128;
    --soft-ink: #3d4a52;
    --muted: #6f7b83;
    --line: rgba(24, 33, 40, 0.12);
    --card: rgba(255, 255, 255, 0.88);
    --card-solid: #ffffff;
    --teal: #007f7a;
    --blue: #2563eb;
    --amber: #c97913;
    --red: #c24135;
    --green: #16824c;
    --shadow: 0 18px 50px rgba(24, 33, 40, 0.10);
}

html, body, .stApp {
    background: var(--bg) !important;
    color: var(--ink) !important;
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.stApp {
    background:
        linear-gradient(180deg, #fbfcf8 0%, #f5f7f4 48%, #eef5f2 100%) !important;
}

header[data-testid="stHeader"],
footer,
section[data-testid="stSidebar"],
button[kind="header"],
div[data-testid="stToolbar"],
div[data-testid="stDecoration"],
div[data-testid="collapsedControl"] {
    display: none !important;
}

.block-container {
    max-width: 1420px;
    padding: 18px 28px 42px !important;
}

/* Streamlit widgets: force readable light UI */
.stSelectbox label,
.stButton button,
.stExpander,
.stTabs,
.stDataFrame,
.stAlert,
label,
p,
span,
div {
    color: var(--ink);
}

div[data-baseweb="select"] > div {
    background: #ffffff !important;
    border: 1px solid var(--line) !important;
    border-radius: 8px !important;
    min-height: 42px;
    box-shadow: none !important;
}

div[data-baseweb="select"] span,
div[data-baseweb="select"] input {
    color: var(--ink) !important;
    font-weight: 650;
}

.stButton button {
    width: 100%;
    min-height: 42px;
    border-radius: 8px;
    border: 1px solid rgba(0, 127, 122, 0.24);
    background: #e6f3f1;
    color: #005b58 !important;
    font-weight: 800;
}

.app-shell {
    border: 1px solid var(--line);
    border-radius: 10px;
    overflow: hidden;
    background: rgba(255, 255, 255, 0.64);
    box-shadow: var(--shadow);
}

.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
    padding: 14px 18px;
    background: rgba(255, 255, 255, 0.92);
    border-bottom: 1px solid var(--line);
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
}

.brand-mark {
    width: 40px;
    height: 40px;
    display: grid;
    place-items: center;
    border-radius: 8px;
    background: #0f766e;
    color: white;
    font-size: 1.18rem;
    font-weight: 900;
}

.brand-title {
    font-size: 1.05rem;
    font-weight: 900;
    color: var(--ink);
    line-height: 1.05;
}

.brand-subtitle {
    margin-top: 2px;
    font-size: 0.78rem;
    color: var(--muted);
    font-weight: 650;
}

.nav-pills {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    justify-content: flex-end;
}

.nav-pill {
    padding: 7px 10px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: #ffffff;
    color: var(--soft-ink);
    font-size: 0.78rem;
    font-weight: 800;
}

.control-panel {
    margin: 14px 0 18px;
    padding: 14px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.84);
}

.hero {
    position: relative;
    display: grid;
    grid-template-columns: minmax(0, 1.12fr) minmax(360px, 0.88fr);
    min-height: 390px;
    overflow: hidden;
    border-bottom: 1px solid var(--line);
    background:
        radial-gradient(circle at 76% 20%, rgba(247, 187, 73, 0.28), transparent 29%),
        linear-gradient(135deg, #ffffff 0%, #eef8f6 56%, #edf5ec 100%);
}

.hero-copy {
    padding: 42px 42px 36px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}

.eyebrow {
    color: var(--teal);
    text-transform: uppercase;
    letter-spacing: 0.12em;
    font-size: 0.75rem;
    font-weight: 900;
}

.hero h1 {
    margin: 10px 0 0;
    color: var(--ink);
    font-size: clamp(2.6rem, 5.4vw, 5.8rem);
    line-height: 0.94;
    letter-spacing: 0;
}

.hero-text {
    max-width: 760px;
    margin-top: 18px;
    color: var(--soft-ink);
    font-size: 1.08rem;
    line-height: 1.55;
}

.hero-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 28px;
}

.chip {
    padding: 9px 12px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.82);
    color: var(--soft-ink);
    font-size: 0.82rem;
    font-weight: 800;
}

.scene {
    position: relative;
    min-height: 390px;
    overflow: hidden;
    border-left: 1px solid var(--line);
    background:
        linear-gradient(180deg, #cfeef3 0%, #f7efd3 62%, #dcebdd 100%);
}

.scene-rain {
    background:
        linear-gradient(180deg, #c9d6df 0%, #dce5ea 58%, #dcebdd 100%);
}

.scene-cloud {
    background:
        linear-gradient(180deg, #dce8ec 0%, #eef0e9 58%, #dcebdd 100%);
}

.sun {
    position: absolute;
    width: 118px;
    height: 118px;
    left: 40px;
    top: 36px;
    border-radius: 999px;
    background: #f8bd45;
    box-shadow: 0 0 0 20px rgba(248, 189, 69, 0.18), 0 0 70px rgba(248, 189, 69, 0.42);
    animation: floatSun 7s ease-in-out infinite;
}

@keyframes floatSun {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(9px); }
}

.cloud {
    position: absolute;
    width: 190px;
    height: 66px;
    right: 42px;
    top: 95px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.94);
    box-shadow: 0 18px 32px rgba(24, 33, 40, 0.12);
    animation: driftCloud 10s ease-in-out infinite;
}

.cloud:before,
.cloud:after {
    content: "";
    position: absolute;
    border-radius: 999px;
    background: inherit;
}

.cloud:before {
    width: 84px;
    height: 84px;
    left: 26px;
    top: -39px;
}

.cloud:after {
    width: 101px;
    height: 101px;
    right: 28px;
    top: -53px;
}

.cloud.small {
    width: 120px;
    height: 42px;
    left: 62px;
    right: auto;
    top: 210px;
    opacity: 0.68;
    animation-duration: 13s;
}

.cloud.small:before {
    width: 52px;
    height: 52px;
    left: 20px;
    top: -25px;
}

.cloud.small:after {
    width: 60px;
    height: 60px;
    right: 18px;
    top: -31px;
}

@keyframes driftCloud {
    0%, 100% { transform: translateX(0); }
    50% { transform: translateX(-24px); }
}

.rain {
    position: absolute;
    right: 58px;
    top: 166px;
    width: 172px;
    height: 110px;
    opacity: 0;
}

.scene-rain .rain {
    opacity: 1;
}

.drop {
    position: absolute;
    width: 2px;
    height: 28px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.56);
    animation: rainDrop 0.86s linear infinite;
}

.drop:nth-child(1) { left: 10px; animation-delay: 0.00s; }
.drop:nth-child(2) { left: 43px; animation-delay: 0.14s; }
.drop:nth-child(3) { left: 78px; animation-delay: 0.28s; }
.drop:nth-child(4) { left: 115px; animation-delay: 0.07s; }
.drop:nth-child(5) { left: 151px; animation-delay: 0.21s; }

@keyframes rainDrop {
    0% { transform: translateY(-20px); opacity: 0; }
    22% { opacity: 1; }
    100% { transform: translateY(82px); opacity: 0; }
}

.weather-card {
    position: absolute;
    left: 28px;
    right: 28px;
    bottom: 26px;
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.84);
    backdrop-filter: blur(14px);
}

.weather-label,
.card-label,
.section-label {
    color: var(--muted);
    font-size: 0.74rem;
    font-weight: 900;
    letter-spacing: 0.10em;
    text-transform: uppercase;
}

.weather-temp {
    color: var(--ink);
    margin-top: 8px;
    font-size: 3.2rem;
    line-height: 1;
    font-weight: 920;
}

.weather-desc {
    margin-top: 6px;
    color: var(--soft-ink);
    font-size: 0.96rem;
    font-weight: 760;
}

.section-label {
    margin: 26px 0 10px;
}

.grid-card {
    height: 100%;
    padding: 18px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: var(--card);
    box-shadow: 0 12px 38px rgba(24, 33, 40, 0.07);
}

.metric-value {
    color: var(--ink);
    margin-top: 9px;
    font-size: 2rem;
    line-height: 1;
    font-weight: 920;
}

.card-note {
    color: var(--muted);
    margin-top: 10px;
    font-size: 0.86rem;
    line-height: 1.38;
}

.verdict {
    border-left: 5px solid var(--teal);
}

.verdict.good { border-left-color: var(--green); }
.verdict.warn { border-left-color: var(--amber); }
.verdict.bad { border-left-color: var(--red); }

.verdict-title {
    color: var(--ink);
    margin-top: 8px;
    font-size: 1.45rem;
    line-height: 1.15;
    font-weight: 920;
}

.verdict-body {
    color: var(--soft-ink);
    margin-top: 10px;
    font-size: 0.96rem;
    line-height: 1.5;
}

.insight-list {
    display: grid;
    gap: 10px;
}

.insight {
    padding: 13px 14px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.82);
    color: var(--soft-ink);
    line-height: 1.44;
}

.insight b {
    color: var(--ink);
}

.room-card,
.forecast-card {
    min-height: 158px;
    padding: 16px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.84);
}

.room-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
}

.room-name {
    color: var(--ink);
    font-size: 1.08rem;
    font-weight: 900;
}

.room-score {
    color: var(--teal);
    font-size: 1.45rem;
    font-weight: 940;
}

.progress {
    height: 9px;
    margin: 15px 0 12px;
    border-radius: 999px;
    background: rgba(24, 33, 40, 0.09);
    overflow: hidden;
}

.progress span {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--teal), var(--green));
}

.forecast-card {
    position: relative;
    overflow: hidden;
}

.forecast-icon {
    position: absolute;
    right: 16px;
    top: 14px;
    color: var(--teal);
    font-size: 2.15rem;
    font-weight: 900;
}

.forecast-day {
    color: var(--muted);
    font-size: 0.76rem;
    font-weight: 900;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

.forecast-main {
    color: var(--ink);
    max-width: 82%;
    margin-top: 34px;
    font-size: 1.17rem;
    line-height: 1.25;
    font-weight: 900;
}

.forecast-temp {
    color: var(--soft-ink);
    margin-top: 8px;
    font-weight: 780;
}

.voice-panel {
    padding: 18px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: linear-gradient(135deg, rgba(255,255,255,0.92), rgba(234,247,244,0.86));
}

.voice-chip {
    display: inline-block;
    margin: 6px 6px 0 0;
    padding: 8px 11px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: #ffffff;
    color: var(--soft-ink);
    font-size: 0.82rem;
    font-weight: 740;
}

.honesty {
    padding: 16px;
    border: 1px solid rgba(194, 65, 53, 0.18);
    border-radius: 10px;
    background: #fff7ed;
    color: #7c2d12;
    line-height: 1.45;
}

.footer-note {
    margin-top: 24px;
    color: var(--muted);
    font-size: 0.8rem;
}

@media (max-width: 980px) {
    .block-container { padding: 12px 14px 32px !important; }
    .topbar { align-items: flex-start; flex-direction: column; }
    .nav-pills { justify-content: flex-start; }
    .hero { grid-template-columns: 1fr; }
    .scene {
        min-height: 320px;
        border-left: 0;
        border-top: 1px solid var(--line);
    }
    .hero-copy { padding: 28px; }
}
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)


PROJECT_DEFAULT = "your-project-id"
DATASET_DEFAULT = "weather_iot"
REFRESH_TTL_SECONDS = 60
ALL_ROOMS_VALUE = "__all__"

FRENCH_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
FRENCH_MONTHS = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


@st.cache_resource
def get_bq_client() -> bigquery.Client:
    if "gcp_service_account" in st.secrets:
        creds = service_account.Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        return bigquery.Client(
            credentials=creds,
            project=st.secrets["gcp_service_account"]["project_id"],
        )
    return bigquery.Client()


def get_project_dataset() -> tuple[str, str]:
    if "gcp_service_account" in st.secrets:
        project = st.secrets["gcp_service_account"]["project_id"]
    else:
        project = os.getenv("GCP_PROJECT_ID", PROJECT_DEFAULT)
    dataset = st.secrets.get("bq_dataset", os.getenv("BQ_DATASET", DATASET_DEFAULT))
    return project, dataset


@st.cache_data(ttl=REFRESH_TTL_SECONDS)
def fetch_indoor(room: str, hours: int) -> pd.DataFrame:
    client = get_bq_client()
    project, dataset = get_project_dataset()
    is_all = room == ALL_ROOMS_VALUE
    room_filter = "" if is_all else "AND room = @room"
    query = f"""
        SELECT
            event_time,
            room,
            indoor_temp,
            indoor_humidity,
            tvoc,
            eco2,
            motion_detected
        FROM `{project}.{dataset}.indoor_readings`
        WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(hours)} HOUR)
        {room_filter}
        ORDER BY event_time ASC
        LIMIT 5000
    """
    params = []
    if not is_all:
        params.append(bigquery.ScalarQueryParameter("room", "STRING", room))
    df = client.query(query, job_config=bigquery.QueryJobConfig(query_parameters=params)).to_dataframe()
    return prepare_indoor(df)


@st.cache_data(ttl=REFRESH_TTL_SECONDS)
def fetch_weather(hours: int) -> pd.DataFrame:
    client = get_bq_client()
    project, dataset = get_project_dataset()
    query = f"""
        SELECT
            event_time,
            location,
            outdoor_temp,
            weather_main,
            weather_desc,
            forecast_day_1,
            forecast_day_2,
            forecast_day_3
        FROM `{project}.{dataset}.weather_readings`
        WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(hours)} HOUR)
        ORDER BY event_time ASC
        LIMIT 2500
    """
    df = client.query(query).to_dataframe()
    return prepare_weather(df)


@st.cache_data(ttl=300)
def fetch_rooms() -> list[str]:
    client = get_bq_client()
    project, dataset = get_project_dataset()
    query = f"SELECT DISTINCT room FROM `{project}.{dataset}.indoor_readings` ORDER BY room"
    df = client.query(query).to_dataframe()
    if df.empty:
        return []
    return [str(room) for room in df["room"].dropna().tolist()]


def prepare_indoor(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["event_time"] if "event_time" in df.columns else [], errors="coerce")
    if df.empty:
        return df
    for col in ["indoor_temp", "indoor_humidity", "tvoc", "eco2"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "motion_detected" in df.columns:
        df["motion_detected"] = df["motion_detected"].fillna(False).astype(bool)
    return df.dropna(subset=["timestamp"]).sort_values("timestamp")


def prepare_weather(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["event_time"] if "event_time" in df.columns else [], errors="coerce")
    if df.empty:
        return df
    if "outdoor_temp" in df.columns:
        df["outdoor_temp"] = pd.to_numeric(df["outdoor_temp"], errors="coerce")
    return df.dropna(subset=["timestamp"]).sort_values("timestamp")


def e(value) -> str:
    return html.escape(str(value))


def latest_row(df: pd.DataFrame):
    if df.empty:
        return None
    return df.sort_values("timestamp").iloc[-1]


def fmt_num(value, suffix: str = "", decimals: int = 1, empty: str = "—") -> str:
    if value is None or pd.isna(value):
        return empty
    try:
        return f"{float(value):.{decimals}f}{suffix}"
    except Exception:
        return empty


def fmt_time(value) -> str:
    if value is None or pd.isna(value):
        return "aucune donnée"
    ts = pd.to_datetime(value)
    return ts.strftime("%H:%M")


def date_label(date_value: dt.date) -> str:
    return f"{FRENCH_DAYS[date_value.weekday()]} {date_value.day} {FRENCH_MONTHS[date_value.month - 1]}"


def forecast_day_label(offset: int) -> str:
    target = dt.date.today() + dt.timedelta(days=offset)
    if offset == 1:
        return f"Demain · {date_label(target)}"
    return date_label(target).capitalize()


def kpi_delta(df: pd.DataFrame, col: str):
    if df.empty or col not in df.columns:
        return None
    values = df[col].dropna()
    if len(values) < 2:
        return None
    return float(values.iloc[-1] - values.iloc[max(0, len(values) - 10)])


def weather_keyword(text: str) -> str:
    desc = str(text).lower()
    if any(word in desc for word in ["thunder", "storm", "orage"]):
        return "thunderstorm"
    if any(word in desc for word in ["rain", "drizzle", "pluie"]):
        return "rain"
    if any(word in desc for word in ["snow", "neige"]):
        return "snow"
    if any(word in desc for word in ["cloud", "nuage"]):
        return "cloud"
    if any(word in desc for word in ["mist", "fog", "haze", "brouillard"]):
        return "fog"
    if any(word in desc for word in ["clear", "sun", "soleil"]):
        return "clear"
    return "default"


def weather_icon(text: str) -> str:
    return {
        "clear": "☀",
        "cloud": "☁",
        "rain": "☔",
        "thunderstorm": "⚡",
        "snow": "❄",
        "fog": "≋",
        "default": "◌",
    }.get(weather_keyword(text), "◌")


def weather_stage_class(text: str) -> str:
    key = weather_keyword(text)
    if key in ["rain", "thunderstorm"]:
        return "scene-rain"
    if key in ["cloud", "fog"]:
        return "scene-cloud"
    return "scene-clear"


def parse_forecast(raw: str, offset: int) -> dict:
    text = str(raw or "").strip()
    if not text or text.lower() == "nan":
        text = "Prévision indisponible"
    if ":" in text:
        _, text = text.split(":", 1)
        text = text.strip()

    temp = "—"
    for token in text.replace("/", " ").replace(",", " ").split():
        cleaned = token.replace("°", "").replace("C", "").replace("c", "")
        try:
            float(cleaned)
            temp = token if "C" in token.upper() else f"{cleaned}°C"
            break
        except ValueError:
            continue

    return {
        "day": forecast_day_label(offset),
        "description": text,
        "temp": temp,
        "icon": weather_icon(text),
    }


def comfort_score(temp, humidity):
    if temp is None or humidity is None or pd.isna(temp) or pd.isna(humidity):
        return None
    temp_score = max(0, 100 - abs(float(temp) - 21.5) * 11.5)
    humidity_score = max(0, 100 - abs(float(humidity) - 47.0) * 3.2)
    score = temp_score * 0.56 + humidity_score * 0.44
    return int(round(max(0, min(100, score))))


def comfort_status(score):
    if score is None:
        return "Signal incomplet", "warn"
    if score >= 82:
        return "Confortable", "good"
    if score >= 62:
        return "À surveiller", "warn"
    return "Action recommandée", "bad"


def humidity_advice(humidity):
    if humidity is None or pd.isna(humidity):
        return "Humidité inconnue", "Aucune mesure d’humidité disponible pour cette sélection."
    humidity = float(humidity)
    if humidity < 40:
        return "Air trop sec", "L’humidité est sous 40 %. Aérer ne suffit pas toujours : vérifiez surtout la chambre et le bureau."
    if humidity > 60:
        return "Humidité élevée", "La pièce dépasse 60 %. Aérez quelques minutes et vérifiez si la courbe redescend."
    return "Humidité saine", "La pièce est dans la zone de confort utilisée par l’alerte locale du M5Stack."


def motion_advice(df: pd.DataFrame) -> str:
    if df.empty or "motion_detected" not in df.columns:
        return "Aucun signal de présence dans cette fenêtre."
    motion_df = df[df["motion_detected"]]
    if motion_df.empty:
        return "Aucun mouvement détecté dans cette fenêtre."
    last = motion_df["timestamp"].iloc[-1]
    room = motion_df["room"].iloc[-1] if "room" in motion_df.columns else "la maison"
    return f"Dernier mouvement dans {room} à {fmt_time(last)}."


def has_air_quality_data(df: pd.DataFrame) -> bool:
    if df.empty:
        return False
    for col in ["tvoc", "eco2"]:
        if col in df.columns and df[col].fillna(0).gt(0).any():
            return True
    return False


def build_room_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "room" not in df.columns:
        return pd.DataFrame()

    rows = []
    for room, group in df.groupby("room"):
        group = group.sort_values("timestamp")
        last = group.iloc[-1]
        score = comfort_score(last.get("indoor_temp"), last.get("indoor_humidity"))
        rows.append({
            "room": str(room),
            "score": score,
            "temp": last.get("indoor_temp"),
            "humidity": last.get("indoor_humidity"),
            "motion_count": int(group.get("motion_detected", pd.Series(dtype=bool)).sum()),
            "last_seen": last.get("timestamp"),
        })
    summary = pd.DataFrame(rows)
    if summary.empty:
        return summary
    return summary.sort_values(["score", "last_seen"], ascending=[False, False])


def generate_insights(indoor_df: pd.DataFrame, all_indoor: pd.DataFrame, weather_df: pd.DataFrame) -> list[str]:
    insights = []
    row = latest_row(indoor_df)
    weather = latest_row(weather_df)
    rooms = build_room_summary(all_indoor)

    if row is not None:
        temp = row.get("indoor_temp")
        humidity = row.get("indoor_humidity")
        room = row.get("room", "maison")
        score = comfort_score(temp, humidity)
        label, _ = comfort_status(score)
        insights.append(
            f"<b>{e(room)}</b> est actuellement <b>{e(label.lower())}</b> "
            f"avec {fmt_num(temp, '°C')} et {fmt_num(humidity, '%')} d’humidité."
        )
        title, advice = humidity_advice(humidity)
        insights.append(f"<b>{e(title)}.</b> {e(advice)}")

    if weather is not None:
        desc = str(weather.get("weather_desc") or weather.get("weather_main") or "")
        temp_out = weather.get("outdoor_temp")
        if weather_keyword(desc) in ["rain", "thunderstorm"]:
            insights.append(f"<b>Sortie pluie.</b> La météo extérieure annonce {e(desc)} à {fmt_num(temp_out, '°C')}.")
        else:
            insights.append(f"<b>Contexte extérieur.</b> {e(desc or 'météo disponible')} à {fmt_num(temp_out, '°C')}.")

    if not rooms.empty:
        best = rooms.iloc[0]
        score = "—" if pd.isna(best["score"]) else int(best["score"])
        insights.append(f"<b>Pièce la plus confortable :</b> {e(best['room'])}, score {score}/100.")

    insights.append(f"<b>Présence :</b> {e(motion_advice(indoor_df))}")
    return insights[:5]


def render_topbar():
    st.markdown(
        """
        <div class="app-shell">
            <div class="topbar">
                <div class="brand">
                    <div class="brand-mark">⌂</div>
                    <div>
                        <div class="brand-title">Maison Vivante</div>
                        <div class="brand-subtitle">Confort intérieur, météo et présence en temps réel</div>
                    </div>
                </div>
                <div class="nav-pills">
                    <span class="nav-pill">Vue d’ensemble</span>
                    <span class="nav-pill">Pièces</span>
                    <span class="nav-pill">Historique</span>
                    <span class="nav-pill">Prévisions</span>
                </div>
            </div>
        """,
        unsafe_allow_html=True,
    )


def close_shell():
    st.markdown("</div>", unsafe_allow_html=True)


def render_controls(room_options: list[str], room_labels: dict[str, str]):
    st.markdown('<div class="control-panel">', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.1, 1.0, 0.72])

    time_options = {
        "Dernière heure": 1,
        "6 dernières heures": 6,
        "24 dernières heures": 24,
        "7 derniers jours": 168,
        "30 derniers jours": 720,
    }
    with c1:
        selected_range = st.selectbox("Période observée", list(time_options.keys()), index=2)
    with c2:
        selected_label = st.selectbox("Pièce", [room_labels[r] for r in room_options], index=0)
    with c3:
        refresh = st.button("Rafraîchir")
    st.markdown("</div>", unsafe_allow_html=True)

    if refresh:
        st.cache_data.clear()
        st.rerun()

    label_to_room = {v: k for k, v in room_labels.items()}
    return label_to_room[selected_label], selected_range, time_options[selected_range]


def render_hero(indoor_df: pd.DataFrame, weather_df: pd.DataFrame, room_label: str, range_label: str):
    indoor = latest_row(indoor_df)
    weather = latest_row(weather_df)

    temp = indoor.get("indoor_temp") if indoor is not None else None
    humidity = indoor.get("indoor_humidity") if indoor is not None else None
    score = comfort_score(temp, humidity)
    status, _ = comfort_status(score)

    weather_desc = "Aucune météo disponible"
    weather_main = "Météo"
    outdoor_temp = None
    location = "Genève"
    if weather is not None:
        weather_desc = str(weather.get("weather_desc") or weather.get("weather_main") or "Météo")
        weather_main = str(weather.get("weather_main") or weather_desc)
        outdoor_temp = weather.get("outdoor_temp")
        location = str(weather.get("location") or "Genève")

    last_sync = fmt_time(indoor.get("timestamp")) if indoor is not None else "aucune donnée"
    stage_class = weather_stage_class(weather_desc)
    score_text = "—" if score is None else f"{score}/100"

    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-copy">
                <div>
                    <div class="eyebrow">Dashboard maison connecté</div>
                    <h1>Est-ce que la maison est confortable aujourd’hui ?</h1>
                    <div class="hero-text">
                        Le M5Stack transforme chaque pièce en signal utile : température, humidité,
                        mouvement et météo extérieure deviennent une lecture simple de la journée.
                    </div>
                </div>
                <div class="hero-chips">
                    <span class="chip">Pièce : {e(room_label)}</span>
                    <span class="chip">Période : {e(range_label)}</span>
                    <span class="chip">Dernière mesure : {e(last_sync)}</span>
                    <span class="chip">Confort : {e(status)} · {e(score_text)}</span>
                </div>
            </div>
            <div class="scene {stage_class}">
                <div class="sun"></div>
                <div class="cloud"></div>
                <div class="cloud small"></div>
                <div class="rain">
                    <span class="drop"></span><span class="drop"></span><span class="drop"></span>
                    <span class="drop"></span><span class="drop"></span>
                </div>
                <div class="weather-card">
                    <div class="weather-label">{e(location)} dehors</div>
                    <div class="weather-temp">{fmt_num(outdoor_temp, '°C')}</div>
                    <div class="weather-desc">{e(weather_main)} · {e(weather_desc)}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric(label: str, value: str, note: str):
    st.markdown(
        f"""
        <div class="grid-card">
            <div class="card-label">{e(label)}</div>
            <div class="metric-value">{e(value)}</div>
            <div class="card-note">{e(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_verdict(indoor_df: pd.DataFrame, weather_df: pd.DataFrame):
    row = latest_row(indoor_df)
    if row is None:
        st.markdown(
            """
            <div class="grid-card verdict warn">
                <div class="card-label">Diagnostic</div>
                <div class="verdict-title">En attente de données</div>
                <div class="verdict-body">Aucune mesure intérieure ne correspond aux filtres sélectionnés.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    temp = row.get("indoor_temp")
    humidity = row.get("indoor_humidity")
    score = comfort_score(temp, humidity)
    label, tone = comfort_status(score)
    hum_title, hum_text = humidity_advice(humidity)
    weather = latest_row(weather_df)
    weather_text = ""
    if weather is not None:
        desc = str(weather.get("weather_desc") or weather.get("weather_main") or "")
        if weather_keyword(desc) in ["rain", "thunderstorm"]:
            weather_text = " La météo extérieure indique un risque de pluie : le M5Stack peut rappeler de prendre un parapluie."
        else:
            weather_text = " La météo extérieure ne demande pas d’action immédiate."

    st.markdown(
        f"""
        <div class="grid-card verdict {tone}">
            <div class="card-label">Diagnostic</div>
            <div class="verdict-title">{e(label)} · {score if score is not None else '—'}/100</div>
            <div class="verdict-body">{e(hum_title)}. {e(hum_text)}{e(weather_text)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insights(insights: list[str]):
    items = "".join(f'<div class="insight">{item}</div>' for item in insights)
    st.markdown(f'<div class="insight-list">{items}</div>', unsafe_allow_html=True)


def chart_layout(title: str, height: int = 330) -> dict:
    return dict(
        title=dict(text=title, x=0, font=dict(size=16, color="#182128")),
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.72)",
        margin=dict(l=28, r=20, t=48, b=28),
        font=dict(family="Inter, sans-serif", color="#3d4a52", size=12),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor="rgba(24,33,40,0.08)", linecolor="rgba(24,33,40,0.14)"),
        yaxis=dict(gridcolor="rgba(24,33,40,0.08)", linecolor="rgba(24,33,40,0.14)"),
    )


def line_chart(df: pd.DataFrame, y_columns: list[dict], title: str, height: int = 330) -> go.Figure:
    fig = go.Figure()
    if not df.empty:
        for item in y_columns:
            fig.add_trace(go.Scatter(
                x=df["timestamp"],
                y=df[item["column"]],
                mode="lines",
                name=item["name"],
                line=dict(color=item["color"], width=3, shape="spline", smoothing=0.72),
                fill=item.get("fill", None),
                fillcolor=item.get("fillcolor", None),
            ))
    fig.update_layout(**chart_layout(title, height))
    return fig


def render_room_compass(summary: pd.DataFrame):
    if summary.empty:
        st.info("Aucune donnée par pièce. Sélectionnez une pièce sur le M5Stack avant de le poser.")
        return
    columns = st.columns(min(4, len(summary)))
    for idx, (_, row) in enumerate(summary.head(8).iterrows()):
        score = row.get("score")
        score_value = 0 if pd.isna(score) else int(score)
        status, _ = comfort_status(score_value)
        motion = int(row.get("motion_count") or 0)
        with columns[idx % len(columns)]:
            st.markdown(
                f"""
                <div class="room-card">
                    <div class="room-top">
                        <div>
                            <div class="room-name">{e(row['room'])}</div>
                            <div class="card-note">{e(status)} · dernière mesure {e(fmt_time(row['last_seen']))}</div>
                        </div>
                        <div class="room-score">{score_value}</div>
                    </div>
                    <div class="progress"><span style="width:{score_value}%"></span></div>
                    <div class="card-note">
                        {fmt_num(row.get('temp'), '°C')} · {fmt_num(row.get('humidity'), '%')} d’humidité<br>
                        {motion} mesures avec mouvement
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_motion_chart(df: pd.DataFrame):
    if df.empty or "motion_detected" not in df.columns:
        st.info("Aucune donnée de mouvement.")
        return
    motion_df = df.copy()
    motion_df["motion_level"] = motion_df["motion_detected"].astype(int)
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=motion_df["timestamp"],
        y=motion_df["motion_level"],
        name="Mouvement",
        marker_color="rgba(194,65,53,0.70)",
        hovertemplate="%{x}<br>mouvement=%{y}<extra></extra>",
    ))
    fig.update_layout(**chart_layout("Présence détectée dans le temps", 285))
    fig.update_yaxes(tickvals=[0, 1], ticktext=["calme", "mouvement"], range=[0, 1.15])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def render_forecasts(weather_df: pd.DataFrame):
    if weather_df.empty:
        st.info("Aucune prévision disponible.")
        return
    row = latest_row(weather_df)
    forecasts = [
        parse_forecast(row.get("forecast_day_1", ""), 1),
        parse_forecast(row.get("forecast_day_2", ""), 2),
        parse_forecast(row.get("forecast_day_3", ""), 3),
    ]
    cols = st.columns(3)
    for col, forecast in zip(cols, forecasts):
        with col:
            st.markdown(
                f"""
                <div class="forecast-card">
                    <div class="forecast-icon">{e(forecast['icon'])}</div>
                    <div class="forecast-day">{e(forecast['day'])}</div>
                    <div class="forecast-main">{e(forecast['description'])}</div>
                    <div class="forecast-temp">{e(forecast['temp'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_voice_panel():
    examples = [
        "Quelle était l’humidité hier ?",
        "Est-ce qu’il y a eu du mouvement dans le salon ?",
        "Dois-je prendre un parapluie ?",
        "Quelle pièce est la plus confortable ?",
    ]
    chips = "".join(f'<span class="voice-chip">{e(text)}</span>' for text in examples)
    st.markdown(
        f"""
        <div class="voice-panel">
            <div class="card-label">Assistant vocal</div>
            <div class="verdict-title">Le M5Stack parle, BigQuery se souvient.</div>
            <div class="verdict-body">
                L’interface locale peut répondre à des questions sur les mesures récentes,
                l’historique et les prévisions météo.
            </div>
            <div style="margin-top:12px;">{chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main():
    try:
        rooms = fetch_rooms()
    except Exception:
        rooms = []

    room_options = [ALL_ROOMS_VALUE] + rooms
    room_labels = {ALL_ROOMS_VALUE: "Toute la maison"}
    room_labels.update({room: room for room in rooms})

    render_topbar()
    selected_room, selected_range, hours = render_controls(room_options, room_labels)

    try:
        all_indoor = fetch_indoor(ALL_ROOMS_VALUE, hours)
        indoor_df = fetch_indoor(selected_room, hours)
        weather_df = fetch_weather(hours)
    except Exception as exc:
        st.error("Connexion BigQuery impossible.")
        st.code(str(exc))
        close_shell()
        return

    render_hero(indoor_df, weather_df, room_labels[selected_room], selected_range)

    st.markdown('<div class="section-label">Vue d’ensemble</div>', unsafe_allow_html=True)
    row = latest_row(indoor_df)
    weather = latest_row(weather_df)
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_metric(
            "Température intérieure",
            fmt_num(row.get("indoor_temp") if row is not None else None, "°C"),
            f"Variation récente : {fmt_num(kpi_delta(indoor_df, 'indoor_temp'), '°C', empty='—')}",
        )
    with m2:
        humidity = row.get("indoor_humidity") if row is not None else None
        render_metric("Humidité", fmt_num(humidity, "%"), humidity_advice(humidity)[0])
    with m3:
        motion_count = int(indoor_df["motion_detected"].sum()) if not indoor_df.empty and "motion_detected" in indoor_df else 0
        render_metric("Présence", str(motion_count), "mesures avec mouvement sur la période")
    with m4:
        render_metric(
            "Météo extérieure",
            fmt_num(weather.get("outdoor_temp") if weather is not None else None, "°C"),
            str(weather.get("weather_desc") if weather is not None else "Aucune météo"),
        )

    v_col, i_col = st.columns([0.95, 1.05])
    with v_col:
        render_verdict(indoor_df, weather_df)
    with i_col:
        render_insights(generate_insights(indoor_df, all_indoor, weather_df))

    st.markdown('<div class="section-label">Confort par pièce</div>', unsafe_allow_html=True)
    render_room_compass(build_room_summary(all_indoor))

    st.markdown('<div class="section-label">Historique intérieur</div>', unsafe_allow_html=True)
    if indoor_df.empty:
        st.info("Aucune donnée intérieure pour cette sélection.")
    else:
        c1, c2 = st.columns([1.08, 0.92])
        with c1:
            fig = line_chart(
                indoor_df,
                [
                    {"column": "indoor_temp", "name": "Température", "color": "#c97913", "fill": "tozeroy", "fillcolor": "rgba(201,121,19,0.10)"},
                    {"column": "indoor_humidity", "name": "Humidité", "color": "#007f7a", "fill": "tozeroy", "fillcolor": "rgba(0,127,122,0.08)"},
                ],
                "Température et humidité",
                360,
            )
            fig.update_yaxes(title_text="°C / %")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        with c2:
            render_motion_chart(indoor_df)

    st.markdown('<div class="section-label">Intérieur contre extérieur</div>', unsafe_allow_html=True)
    if indoor_df.empty or weather_df.empty:
        st.info("Il faut des données intérieures et extérieures pour comparer.")
    else:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=indoor_df["timestamp"],
            y=indoor_df["indoor_temp"],
            mode="lines",
            name="Intérieur",
            line=dict(color="#c97913", width=3, shape="spline", smoothing=0.7),
        ))
        fig.add_trace(go.Scatter(
            x=weather_df["timestamp"],
            y=weather_df["outdoor_temp"],
            mode="lines",
            name="Extérieur",
            line=dict(color="#2563eb", width=3, shape="spline", smoothing=0.7),
        ))
        fig.update_layout(**chart_layout("Comment la maison réagit à la météo de Genève", 340))
        fig.update_yaxes(title_text="Température °C")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown('<div class="section-label">Prévisions et assistant</div>', unsafe_allow_html=True)
    f_col, voice_col = st.columns([1.08, 0.92])
    with f_col:
        render_forecasts(weather_df)
    with voice_col:
        render_voice_panel()

    if has_air_quality_data(all_indoor):
        st.markdown('<div class="section-label">Qualité de l’air</div>', unsafe_allow_html=True)
        fig = line_chart(
            all_indoor,
            [
                {"column": "eco2", "name": "eCO2", "color": "#16824c"},
                {"column": "tvoc", "name": "TVOC", "color": "#c24135"},
            ],
            "Mesures de qualité de l’air",
            310,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.markdown('<div class="section-label">Transparence capteur</div>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="honesty">
                Les colonnes eCO2 et TVOC existent dans BigQuery pour rester compatibles avec le backend,
                mais le M5Stack envoie actuellement 0 car le capteur de qualité d’air n’est pas connecté.
                L’interface ne présente donc pas ces valeurs comme de vraies mesures.
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Données brutes"):
        tab1, tab2, tab3 = st.tabs(["Sélection", "Toutes les pièces", "Météo"])
        with tab1:
            st.dataframe(indoor_df.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        with tab2:
            st.dataframe(all_indoor.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        with tab3:
            st.dataframe(weather_df.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)

    st.markdown(
        '<div class="footer-note">Projet Cloud and Advanced Analytics · M5Stack Core2 · BigQuery · OpenWeatherMap · Streamlit · IA vocale</div>',
        unsafe_allow_html=True,
    )
    close_shell()


if __name__ == "__main__":
    main()
