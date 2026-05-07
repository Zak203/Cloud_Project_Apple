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

from data_service import (
    FreshnessStatus,
    enrich_freshness_with_fallback,
    fetch_latest_indoor,
    fetch_latest_weather,
    fmt_fallback_note,
    fmt_ts_fr,
    get_freshness_status,
)


st.set_page_config(
    page_title="Maison Vivante",
    page_icon="⌂",
    layout="wide",
    initial_sidebar_state="collapsed",
)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

:root {
    --bg: #f8faf9;
    --ink: #111827;
    --soft-ink: #374151;
    --muted: #6b7280;
    --line: #e5e7eb;
    --card: #ffffff;
    --card-hover: #f9fafb;
    --teal: #0d9488;
    --teal-light: #ccfbf1;
    --blue: #2563eb;
    --amber: #d97706;
    --amber-light: #fef3c7;
    --red: #dc2626;
    --red-light: #fee2e2;
    --green: #16a34a;
    --green-light: #dcfce7;
    --shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.05);
    --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
    --shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1);
    --radius: 12px;
}

html, body, .stApp {
    background: var(--bg) !important;
    color: var(--ink) !important;
    font-family: 'Inter', system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.stApp {
    background: linear-gradient(180deg, #ffffff 0%, #f8faf9 100%) !important;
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
    padding: 24px 32px 48px !important;
}

/* Base widgets */
.stSelectbox label,
.stButton button,
.stExpander,
.stTabs,
.stDataFrame,
.stAlert,
label, p {
    color: var(--ink);
}

div[data-baseweb="select"] > div {
    background: #ffffff !important;
    border: 1px solid var(--line) !important;
    border-radius: 8px !important;
    min-height: 44px;
    box-shadow: var(--shadow-sm) !important;
    transition: all 0.2s ease;
}

div[data-baseweb="select"] > div:hover {
    border-color: #d1d5db !important;
}

div[data-baseweb="select"] * {
    color: #111827 !important;
    font-weight: 600 !important;
}

.stButton button {
    width: 100%;
    min-height: 44px;
    border-radius: 8px;
    border: 1px solid var(--teal);
    background: var(--teal);
    color: #ffffff !important;
    font-weight: 700;
    box-shadow: var(--shadow-sm);
    transition: all 0.2s ease;
}

.stButton button:hover {
    background: #0f766e;
    border-color: #0f766e;
    transform: translateY(-1px);
    box-shadow: var(--shadow-md);
}

.app-shell {
    border: 1px solid var(--line);
    border-radius: 16px;
    overflow: hidden;
    background: rgba(255, 255, 255, 0.8);
    backdrop-filter: blur(12px);
    box-shadow: var(--shadow-lg);
    margin-bottom: 32px;
}

.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    padding: 16px 24px;
    background: rgba(255, 255, 255, 0.95);
    border-bottom: 1px solid var(--line);
}

.brand {
    display: flex;
    align-items: center;
    gap: 16px;
}

.brand-mark {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border-radius: 10px;
    background: linear-gradient(135deg, var(--teal) 0%, #0f766e 100%);
    color: white;
    font-size: 1.25rem;
    font-weight: 900;
    box-shadow: 0 4px 12px rgba(13, 148, 136, 0.3);
}

.brand-title {
    font-size: 1.125rem;
    font-weight: 900;
    color: var(--ink);
    letter-spacing: -0.02em;
}

.brand-subtitle {
    margin-top: 4px;
    font-size: 0.875rem;
    color: var(--muted);
    font-weight: 600;
}

.nav-pills {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    justify-content: flex-end;
}

.nav-pill {
    padding: 8px 16px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: #ffffff;
    color: var(--soft-ink);
    font-size: 0.875rem;
    font-weight: 700;
    transition: all 0.2s ease;
    cursor: default;
}
.nav-pill:first-child {
    background: var(--ink);
    color: white;
    border-color: var(--ink);
}

.control-panel {
    margin: 24px 0 32px;
    padding: 24px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #ffffff;
    box-shadow: var(--shadow-sm);
}

.hero {
    position: relative;
    display: grid;
    grid-template-columns: minmax(0, 1.12fr) minmax(360px, 0.88fr);
    min-height: 420px;
    overflow: hidden;
    border-bottom: 1px solid var(--line);
    background: linear-gradient(135deg, #ffffff 0%, #f0fdfa 100%);
}

.hero-copy {
    padding: 48px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}

.eyebrow {
    color: var(--teal);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    font-size: 0.875rem;
    font-weight: 800;
    margin-bottom: 12px;
}

.hero h1 {
    margin: 0;
    color: var(--ink);
    font-size: clamp(2.5rem, 5vw, 4rem);
    line-height: 1.1;
    letter-spacing: -0.03em;
    font-weight: 900;
}

.hero-text {
    max-width: 600px;
    margin-top: 24px;
    color: var(--soft-ink);
    font-size: 1.125rem;
    line-height: 1.6;
}

.hero-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-top: 40px;
}

.chip {
    padding: 8px 16px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.9);
    color: var(--soft-ink);
    font-size: 0.875rem;
    font-weight: 700;
    backdrop-filter: blur(4px);
    box-shadow: var(--shadow-sm);
}

.scene {
    position: relative;
    min-height: 420px;
    overflow: hidden;
    border-left: 1px solid var(--line);
    background: linear-gradient(180deg, #bae6fd 0%, #fef3c7 62%, #dcfce7 100%);
}

.scene-rain {
    background: linear-gradient(180deg, #94a3b8 0%, #cbd5e1 58%, #e2e8f0 100%);
}

.scene-cloud {
    background: linear-gradient(180deg, #e2e8f0 0%, #f8fafc 58%, #f1f5f9 100%);
}

.sun {
    position: absolute;
    width: 140px;
    height: 140px;
    left: 48px;
    top: 48px;
    border-radius: 999px;
    background: #fbbf24;
    box-shadow: 0 0 0 24px rgba(251, 191, 36, 0.15), 0 0 80px rgba(251, 191, 36, 0.4);
    animation: floatSun 8s ease-in-out infinite;
}

@keyframes floatSun {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(12px); }
}

.cloud {
    position: absolute;
    width: 220px;
    height: 76px;
    right: 48px;
    top: 110px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.95);
    box-shadow: 0 20px 40px rgba(0, 0, 0, 0.08);
    animation: driftCloud 12s ease-in-out infinite;
}

.cloud:before,
.cloud:after {
    content: "";
    position: absolute;
    border-radius: 999px;
    background: inherit;
}

.cloud:before {
    width: 96px;
    height: 96px;
    left: 30px;
    top: -45px;
}

.cloud:after {
    width: 116px;
    height: 116px;
    right: 32px;
    top: -60px;
}

.cloud.small {
    width: 140px;
    height: 48px;
    left: 72px;
    right: auto;
    top: 240px;
    opacity: 0.7;
    animation-duration: 15s;
}

.cloud.small:before {
    width: 60px;
    height: 60px;
    left: 24px;
    top: -30px;
}

.cloud.small:after {
    width: 70px;
    height: 70px;
    right: 20px;
    top: -36px;
}

@keyframes driftCloud {
    0%, 100% { transform: translateX(0); }
    50% { transform: translateX(-30px); }
}

.rain {
    position: absolute;
    right: 68px;
    top: 190px;
    width: 200px;
    height: 130px;
    opacity: 0;
}

.scene-rain .rain {
    opacity: 1;
}

.drop {
    position: absolute;
    width: 3px;
    height: 32px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.6);
    animation: rainDrop 0.8s linear infinite;
}

.drop:nth-child(1) { left: 12px; animation-delay: 0.00s; }
.drop:nth-child(2) { left: 50px; animation-delay: 0.15s; }
.drop:nth-child(3) { left: 90px; animation-delay: 0.30s; }
.drop:nth-child(4) { left: 130px; animation-delay: 0.08s; }
.drop:nth-child(5) { left: 170px; animation-delay: 0.22s; }

@keyframes rainDrop {
    0% { transform: translateY(-20px); opacity: 0; }
    20% { opacity: 1; }
    100% { transform: translateY(100px); opacity: 0; }
}

.weather-card {
    position: absolute;
    left: 32px;
    right: 32px;
    bottom: 32px;
    padding: 24px;
    border: 1px solid rgba(255, 255, 255, 0.4);
    border-radius: var(--radius);
    background: rgba(255, 255, 255, 0.7);
    backdrop-filter: blur(20px);
    box-shadow: var(--shadow-lg);
}

.weather-label,
.card-label,
.section-label {
    color: var(--muted);
    font-size: 0.75rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}

.section-label {
    display: flex;
    align-items: center;
    margin: 48px 0 24px;
    color: var(--ink);
    font-size: 1.25rem;
    letter-spacing: -0.01em;
    text-transform: none;
    font-weight: 800;
}

.section-label::after {
    content: "";
    flex: 1;
    height: 1px;
    background: var(--line);
    margin-left: 16px;
}

.weather-temp {
    color: var(--ink);
    margin-top: 8px;
    font-size: 4rem;
    line-height: 1;
    font-weight: 900;
    letter-spacing: -0.04em;
}

.weather-desc {
    margin-top: 8px;
    color: var(--soft-ink);
    font-size: 1.125rem;
    font-weight: 600;
}

.grid-card {
    height: 100%;
    padding: 24px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--card);
    box-shadow: var(--shadow-sm);
    margin-bottom: 24px;
    transition: all 0.2s ease;
    position: relative;
    overflow: hidden;
    box-sizing: border-box;
}
.grid-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0; height: 4px;
    background: linear-gradient(90deg, var(--line), transparent);
    opacity: 0.5;
}

.grid-card:hover {
    box-shadow: var(--shadow-md);
    transform: translateY(-2px);
}

.metric-value {
    color: var(--ink);
    margin-top: 12px;
    font-size: 2.5rem;
    line-height: 1;
    font-weight: 900;
    letter-spacing: -0.03em;
}

.card-note {
    color: var(--muted);
    margin-top: 12px;
    font-size: 0.875rem;
    line-height: 1.5;
    font-weight: 500;
}

.verdict {
    border-left: 6px solid var(--teal);
    background: linear-gradient(to right, rgba(13, 148, 136, 0.05), transparent);
}

.verdict.good { border-left-color: var(--green); background: linear-gradient(to right, rgba(22, 163, 74, 0.05), transparent); }
.verdict.warn { border-left-color: var(--amber); background: linear-gradient(to right, rgba(217, 119, 6, 0.05), transparent); }
.verdict.bad { border-left-color: var(--red); background: linear-gradient(to right, rgba(220, 38, 38, 0.05), transparent); }

.verdict-title {
    color: var(--ink);
    margin-top: 12px;
    font-size: 1.75rem;
    line-height: 1.2;
    font-weight: 900;
    letter-spacing: -0.02em;
}

.verdict-body {
    color: var(--soft-ink);
    margin-top: 12px;
    font-size: 1rem;
    line-height: 1.6;
}

.verdict-air {
    margin-top: 10px;
    font-size: 0.88rem;
    color: var(--soft-ink);
    font-weight: 500;
}

.improve-section {
    margin-top: 14px;
    border-top: 1px solid rgba(24,33,40,0.10);
    padding-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
}

.improve-title {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--soft-ink);
    margin-bottom: 2px;
}

.improve-item {
    font-size: 0.9rem;
    line-height: 1.5;
    color: var(--soft-ink);
}

.improve-label {
    font-weight: 700;
    color: var(--ink);
    margin-right: 4px;
}

.insight-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.insight {
    position: relative;
    padding: 16px 20px 16px 44px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #ffffff;
    color: var(--soft-ink);
    line-height: 1.5;
    font-size: 0.9375rem;
    box-shadow: var(--shadow-sm);
}

.insight::before {
    content: "•";
    position: absolute;
    left: 20px;
    top: 16px;
    color: var(--teal);
    font-size: 1.5rem;
    line-height: 1;
}

.insight b {
    color: var(--ink);
    font-weight: 700;
}

.room-card,
.forecast-card {
    min-height: 180px;
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #ffffff;
    box-shadow: var(--shadow-sm);
    transition: all 0.2s ease;
}

.room-card:hover, .forecast-card:hover {
    box-shadow: var(--shadow-md);
    transform: translateY(-2px);
}

.room-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
}

.room-name {
    color: var(--ink);
    font-size: 1.125rem;
    font-weight: 800;
}

.room-score {
    color: var(--teal);
    font-size: 1.75rem;
    font-weight: 900;
    letter-spacing: -0.02em;
}

.progress {
    height: 8px;
    margin: 20px 0 16px;
    border-radius: 999px;
    background: var(--line);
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
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}

.forecast-icon {
    position: absolute;
    right: 20px;
    top: 38px;
    font-size: 2.5rem;
    font-weight: 900;
    opacity: 0.9;
}

.forecast-day {
    color: var(--muted);
    font-size: 0.875rem;
    font-weight: 800;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}

.forecast-main {
    color: var(--ink);
    max-width: 80%;
    margin-top: 32px;
    font-size: 1.25rem;
    line-height: 1.3;
    font-weight: 800;
}

.forecast-temp {
    color: var(--soft-ink);
    margin-top: 12px;
    font-weight: 700;
    font-size: 1.125rem;
}

.voice-panel {
    padding: 24px;
    border: 1px solid rgba(13, 148, 136, 0.2);
    border-radius: var(--radius);
    background: linear-gradient(135deg, #ffffff 0%, #f0fdfa 100%);
    box-shadow: var(--shadow-sm);
}

.voice-chip {
    display: inline-block;
    margin: 8px 8px 0 0;
    padding: 8px 16px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: #ffffff;
    color: var(--teal);
    font-size: 0.875rem;
    font-weight: 600;
    box-shadow: var(--shadow-sm);
}

.honesty {
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #f8fafc;
    color: var(--muted);
    line-height: 1.6;
    font-size: 0.9375rem;
}

.footer-note {
    margin-top: 48px;
    padding-top: 24px;
    border-top: 1px solid var(--line);
    color: var(--muted);
    font-size: 0.875rem;
    text-align: center;
    font-weight: 500;
}

@media (max-width: 980px) {
    .block-container { padding: 16px 20px 40px !important; }
    .topbar { flex-direction: column; align-items: flex-start; gap: 16px; }
    .nav-pills { justify-content: flex-start; }
    .hero { grid-template-columns: 1fr; }
    .scene {
        min-height: 360px;
        border-left: 0;
        border-top: 1px solid var(--line);
    }
    .hero-copy { padding: 32px; }
    .hero h1 { font-size: 2.5rem; }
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
        "clear": "☀️",
        "cloud": "☁️",
        "rain": "☔️",
        "thunderstorm": "⚡️",
        "snow": "❄️",
        "fog": "🌫️",
        "default": "🌤️",
    }.get(weather_keyword(text), "🌤️")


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


def comfort_score(temp, humidity, co2=None, tvoc=None):
    if temp is None or humidity is None or pd.isna(temp) or pd.isna(humidity):
        return None
    temp_score     = max(0, 100 - abs(float(temp) - 21.5) * 11.5)
    humidity_score = max(0, 100 - abs(float(humidity) - 47.0) * 3.2)

    has_co2  = co2  is not None and not pd.isna(co2)  and float(co2)  > 0
    has_tvoc = tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 0

    co2_score  = max(0, 100 - max(0, float(co2)  - 800) * 0.08)  if has_co2  else None
    tvoc_score = max(0, 100 - max(0, float(tvoc) - 220) * 0.065) if has_tvoc else None

    if has_co2 and has_tvoc:
        score = temp_score * 0.38 + humidity_score * 0.28 + co2_score * 0.20 + tvoc_score * 0.14
    elif has_co2:
        score = temp_score * 0.44 + humidity_score * 0.34 + co2_score * 0.22
    elif has_tvoc:
        score = temp_score * 0.44 + humidity_score * 0.34 + tvoc_score * 0.22
    else:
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
        return "Humidité inconnue", "Aucune mesure d'humidité disponible pour cette sélection."
    humidity = float(humidity)
    if humidity < 40:
        return "Air trop sec", "L'humidité est sous 40 %. Aérer ne suffit pas toujours : vérifiez surtout la chambre et le bureau."
    if humidity > 60:
        return "Humidité élevée", "La pièce dépasse 60 %. Aérez quelques minutes et vérifiez si la courbe redescend."
    return "Humidité saine", "La pièce est dans la zone de confort utilisée par l'alerte locale du M5Stack."


def co2_advice(co2):
    if co2 is None or pd.isna(co2) or float(co2) <= 0:
        return None, None
    co2 = float(co2)
    if co2 < 800:
        return "CO₂ sain", None
    if co2 < 1000:
        return "CO₂ légèrement élevé", f"Le CO₂ atteint {co2:.0f} ppm. Aérez quelques minutes pour renouveler l'air."
    if co2 < 1500:
        return "CO₂ élevé", f"Le CO₂ est à {co2:.0f} ppm. Ouvrez une fenêtre : au-dessus de 1 000 ppm la concentration fatigue et réduit la concentration."
    return "CO₂ très élevé", f"Le CO₂ dépasse {co2:.0f} ppm — seuil critique. Aérez immédiatement et évitez de rester longtemps dans la pièce."


def tvoc_advice(tvoc):
    if tvoc is None or pd.isna(tvoc) or float(tvoc) <= 0:
        return None, None
    tvoc = float(tvoc)
    if tvoc < 220:
        return "COV sains", None
    if tvoc < 660:
        return "COV modérés", f"Les composés organiques volatils (COV) sont à {tvoc:.0f} ppb. Aérez et évitez les produits ménagers chimiques."
    if tvoc < 2200:
        return "COV élevés", f"Les COV dépassent {tvoc:.0f} ppb. Aérez immédiatement : peintures, sprays, nettoyants et mobilier neuf sont souvent en cause."
    return "COV très élevés", f"Les COV sont à {tvoc:.0f} ppb — niveau potentiellement irritant. Aérez en urgence et identifiez la source (produits chimiques, combustion)."


def comfort_improvements(temp, humidity, co2=None, tvoc=None) -> list[tuple[str, str]]:
    """Returns a list of (label, advice) for factors pulling the score down."""
    tips = []
    if temp is not None and not pd.isna(temp):
        t = float(temp)
        if t < 18:
            tips.append(("🌡 Trop froid", f"{t:.1f} °C — chauffez la pièce pour revenir entre 19 et 24 °C."))
        elif t > 26:
            tips.append(("🌡 Trop chaud", f"{t:.1f} °C — aérez ou activez la climatisation pour redescendre sous 25 °C."))
    if humidity is not None and not pd.isna(humidity):
        h = float(humidity)
        if h < 40:
            tips.append(("💧 Air trop sec", f"{h:.0f} % — un humidificateur ou un linge humide peut aider à remonter au-dessus de 40 %."))
        elif h > 60:
            tips.append(("💧 Humidité trop élevée", f"{h:.0f} % — aérez ou activez un déshumidificateur pour descendre sous 60 %."))
    if co2 is not None and not pd.isna(co2) and float(co2) > 800:
        c = float(co2)
        label, text = co2_advice(c)
        if text:
            tips.append((f"🌬 {label}", text))
    if tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 220:
        v = float(tvoc)
        label, text = tvoc_advice(v)
        if text:
            tips.append((f"⚗ {label}", text))
    return tips


def motion_advice(df: pd.DataFrame) -> str:
    if df.empty or "motion_detected" not in df.columns:
        return "Aucun signal de présence reçu sur cette période."
    total = len(df)
    motion_df = df[df["motion_detected"]]
    if motion_df.empty:
        return f"Aucun mouvement détecté ({total} mesures reçues, toutes sans présence)."
    last = motion_df["timestamp"].iloc[-1]
    room = motion_df["room"].iloc[-1] if "room" in motion_df.columns else "la maison"
    return f"Dernier mouvement dans {room} à {fmt_time(last)} ({len(motion_df)} événements sur la période)."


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
        score = comfort_score(
            last.get("indoor_temp"), last.get("indoor_humidity"),
            last.get("eco2"), last.get("tvoc"),
        )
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
        temp     = row.get("indoor_temp")
        humidity = row.get("indoor_humidity")
        co2      = row.get("eco2")
        tvoc     = row.get("tvoc")
        room     = row.get("room", "maison")
        score    = comfort_score(temp, humidity, co2, tvoc)
        label, _ = comfort_status(score)
        insights.append(
            f"<b>{e(room)}</b> est actuellement <b>{e(label.lower())}</b> "
            f"avec {fmt_num(temp, '°C')} et {fmt_num(humidity, '%')} d'humidité."
        )
        title, advice = humidity_advice(humidity)
        insights.append(f"<b>{e(title)}.</b> {e(advice)}")
        co2_title, co2_text = co2_advice(co2)
        if co2_text:
            insights.append(f"<b>{e(co2_title)}.</b> {e(co2_text)}")
        tvoc_title, tvoc_text = tvoc_advice(tvoc)
        if tvoc_text:
            insights.append(f"<b>{e(tvoc_title)}.</b> {e(tvoc_text)}")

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
            </div>
        """,
        unsafe_allow_html=True,
    )


def close_shell():
    st.markdown("</div>", unsafe_allow_html=True)


def render_controls(room_options: list[str], room_labels: dict[str, str]):
    st.markdown('<div class="control-panel">', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.1, 1.0, 0.72], vertical_alignment="bottom")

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


def render_offline_banner(freshness: FreshnessStatus, fallback_df: pd.DataFrame) -> None:
    """Bannière amber affichée quand la fenêtre 24h est vide mais des données existent."""
    age_txt = ""
    if freshness.last_ts is not None:
        age_txt = f" depuis le {fmt_ts_fr(freshness.last_ts)}"
    has_fallback = fallback_df is not None and not fallback_df.empty
    fallback_txt = (
        " Les dernières données connues sont affichées ci-dessous."
        if has_fallback else ""
    )
    st.markdown(
        f"""
        <div style="
            margin:12px 0;
            padding:14px 18px;
            border:1px solid rgba(201,121,19,0.35);
            border-radius:10px;
            background:#fffbeb;
            color:#7c5c00;
            font-size:0.93rem;
            line-height:1.5;
        ">
            <b>🔌 M5Stack hors ligne{age_txt}.</b>
            Aucune mesure reçue sur la période sélectionnée.{fallback_txt}<br>
            <span style="font-size:0.84rem;opacity:0.8;">
                Consultez la vue <b>7 jours</b> ou <b>30 jours</b> pour l'historique complet.
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero(
    indoor_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    room_label: str,
    range_label: str,
    freshness: FreshnessStatus | None = None,
    effective_indoor: pd.DataFrame | None = None,
    effective_weather: pd.DataFrame | None = None,
):
    indoor = latest_row(indoor_df)
    weather = latest_row(weather_df)

    temp     = indoor.get("indoor_temp")     if indoor is not None else None
    humidity = indoor.get("indoor_humidity") if indoor is not None else None
    co2      = indoor.get("eco2")            if indoor is not None else None
    tvoc     = indoor.get("tvoc")            if indoor is not None else None
    score    = comfort_score(temp, humidity, co2, tvoc)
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

    # Chip de fraîcheur (optionnel)
    freshness_chip = ""
    if freshness is not None:
        fc = html.escape(freshness.label)
        freshness_chip = (
            f'<span class="chip" style="border-color:{freshness.chip_border};'
            f'color:{freshness.chip_color};font-weight:800;">{fc}</span>'
        )

    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-copy">
                <div>
                    <div class="eyebrow">Dashboard maison connecté</div>
                    <h1>Est-ce que la maison est confortable aujourd'hui ?</h1>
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
                    {freshness_chip}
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


def render_verdict(
    indoor_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    fallback_row=None,
    freshness: FreshnessStatus | None = None,
):
    row = latest_row(indoor_df)
    is_fallback = False
    if row is None and fallback_row is not None:
        row = fallback_row
        is_fallback = True
    if row is None:
        st.markdown(
            """
            <div class="grid-card verdict warn">
                <div class="card-label">Diagnostic</div>
                <div class="verdict-title">En attente de données</div>
                <div class="verdict-body">Aucune mesure intérieure disponible. Le M5Stack n'a pas encore transmis de données.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    temp     = row.get("indoor_temp")
    humidity = row.get("indoor_humidity")
    co2      = row.get("eco2")
    tvoc     = row.get("tvoc")
    score    = comfort_score(temp, humidity, co2, tvoc)
    label, tone = comfort_status(score)
    hum_title, hum_text = humidity_advice(humidity)
    weather = latest_row(weather_df)
    weather_text = ""
    if weather is not None:
        desc = str(weather.get("weather_desc") or weather.get("weather_main") or "")
        if weather_keyword(desc) in ["rain", "thunderstorm"]:
            weather_text = " La météo extérieure indique un risque de pluie : le M5Stack peut rappeler de prendre un parapluie."
        else:
            weather_text = " La météo extérieure ne demande pas d'action immédiate."

    co2_line = ""
    has_co2_val  = co2  is not None and not pd.isna(co2)  and float(co2)  > 0
    has_tvoc_val = tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 0
    if has_co2_val or has_tvoc_val:
        parts = []
        if has_co2_val:
            co2_lbl, _ = co2_advice(co2)
            parts.append(f"CO₂ {int(float(co2))} ppm — {e(co2_lbl)}")
        if has_tvoc_val:
            tvoc_lbl, _ = tvoc_advice(tvoc)
            parts.append(f"COV {int(float(tvoc))} ppb — {e(tvoc_lbl)}")
        co2_line = f'<div class="verdict-air"> {" · ".join(parts)}</div>'

    improvements = comfort_improvements(temp, humidity, co2, tvoc)
    improve_html = ""
    if improvements and score is not None and score < 82:
        items_html = "".join(
            f'<div class="improve-item"><span class="improve-label">{e(lbl)}</span> {e(txt)}</div>'
            for lbl, txt in improvements
        )
        improve_html = f'<div class="improve-section"><div class="improve-title">Ce qui peut être amélioré</div>{items_html}</div>'

    fallback_note = f'<div style="margin-top:8px;font-size:0.82rem;color:#c97913;">⚠ {e(fmt_fallback_note(row))}</div>' if is_fallback else ""
    st.markdown(
        f"""
        <div class="grid-card verdict {tone}">
            <div class="card-label">Diagnostic</div>
            <div class="verdict-title">{e(label)} · {score if score is not None else '—'}/100</div>
            <div class="verdict-body">{e(hum_title)}. {e(hum_text)}{e(weather_text)}</div>
            {co2_line}
            {improve_html}
            {fallback_note}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insights(insights: list[str]):
    items = "".join(f'<div class="insight">{item}</div>' for item in insights)
    st.markdown(f'<div class="insight-list">{items}</div>', unsafe_allow_html=True)


def chart_layout(title: str, height: int = 330, margin_l: int = 45) -> dict:
    return dict(
        title=dict(text=title, x=0, font=dict(size=16, color="#182128")),
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.72)",
        margin=dict(l=margin_l, r=20, t=48, b=28),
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


def render_room_compass(summary: pd.DataFrame, fallback_summary: pd.DataFrame | None = None):
    active = summary if not summary.empty else (fallback_summary or pd.DataFrame())
    is_fallback = summary.empty and not active.empty
    if active.empty:
        st.info("Aucune mesure par pièce disponible. Sélectionnez une pièce sur le M5Stack avant de le poser.")
        return
    if is_fallback:
        st.markdown(
            '<div style="font-size:0.82rem;color:#c97913;margin-bottom:8px;">'
            '⚠ Aucune nouvelle mesure par pièce sur cette période. Dernières pièces connues :'
            '</div>',
            unsafe_allow_html=True,
        )
    columns = st.columns(min(4, len(active)))
    for idx, (_, row) in enumerate(active.head(8).iterrows()):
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
                        {fmt_num(row.get('temp'), '°C')} · {fmt_num(row.get('humidity'), '%')} d'humidité<br>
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
    fig.update_layout(**chart_layout("Présence détectée dans le temps", 285, margin_l=85))
    fig.update_yaxes(tickvals=[0, 1], ticktext=["calme", "mouvement"], range=[0, 1.15])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)


def render_forecasts(weather_df: pd.DataFrame, fallback_weather_df: pd.DataFrame | None = None):
    active_df = weather_df if not weather_df.empty else (fallback_weather_df or pd.DataFrame())
    if active_df.empty:
        st.markdown(
            """
            <div class="grid-card">
                <div class="card-label">Prévisions</div>
                <div class="verdict-title" style="font-size:1.1rem;">Prévisions indisponibles</div>
                <div class="card-note">Aucune donnée météo reçue sur cette période.
                Consultez la vue 30 jours pour accéder aux dernières prévisions enregistrées.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return
    is_fallback = weather_df.empty and not active_df.empty
    row = latest_row(active_df)
    forecasts = [
        parse_forecast(row.get("forecast_day_1", ""), 1),
        parse_forecast(row.get("forecast_day_2", ""), 2),
        parse_forecast(row.get("forecast_day_3", ""), 3),
    ]
    if is_fallback:
        st.markdown(
            f'<div style="font-size:0.82rem;color:#c97913;margin-bottom:8px;">⚠ Prévisions issues de la dernière météo connue · {html.escape(fmt_ts_fr(row.get("timestamp")))}</div>',
            unsafe_allow_html=True,
        )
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
        "Quelle était l'humidité hier ?",
        "Est-ce qu'il y a eu du mouvement dans le salon ?",
        "Dois-je prendre un parapluie ?",
        "Quelle pièce est la plus confortable ?",
    ]
    chips = "".join(f'<span class="voice-chip">{e(text)}</span>' for text in examples)
    st.markdown(
        f"""
        <div class="voice-panel">
            <div class="card-label">Assistant vocal</div>
            <div class="verdict-title">Interrogez l'historique, même hors ligne.</div>
            <div class="verdict-body">
                Le M5Stack répond en local quand il est actif.
                BigQuery conserve l'intégralité de l'historique &mdash;
                les données passées restent consultables à tout moment,
                même si l'appareil est éteint.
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

    # ── Logique de fraîcheur et fallback ────────────────────────────────────
    project, dataset = get_project_dataset()
    freshness = get_freshness_status(indoor_df, hours)

    fallback_indoor = pd.DataFrame()
    fallback_all_indoor = pd.DataFrame()
    fallback_weather = pd.DataFrame()

    if indoor_df.empty:
        fallback_indoor = fetch_latest_indoor(selected_room, project, dataset)
        fallback_all_indoor = fetch_latest_indoor(ALL_ROOMS_VALUE, project, dataset)
        freshness = enrich_freshness_with_fallback(freshness, fallback_indoor)
    if weather_df.empty:
        fallback_weather = fetch_latest_weather(project, dataset)

    # Données effectives : primaires si disponibles, sinon fallback
    eff_indoor = indoor_df if not indoor_df.empty else fallback_indoor
    eff_all_indoor = all_indoor if not all_indoor.empty else fallback_all_indoor
    eff_weather = weather_df if not weather_df.empty else fallback_weather
    using_fallback_indoor = indoor_df.empty and not eff_indoor.empty
    using_fallback_weather = weather_df.empty and not eff_weather.empty

    # ── Hero ─────────────────────────────────────────────────────────────────
    # Pour le hero on utilise les données effectives pour ne pas afficher "—"
    render_hero(
        eff_indoor, eff_weather,
        room_labels[selected_room], selected_range,
        freshness=freshness,
    )

    # ── Bannière offline (uniquement si fenêtre courte et pas de données) ────
    if freshness.level in ("offline", "stale") and hours <= 24:
        render_offline_banner(freshness, fallback_indoor)

    # ── Vue d'ensemble (KPIs) ────────────────────────────────────────────────
    st.markdown('<div class="section-label">Vue d\'ensemble</div>', unsafe_allow_html=True)
    row = latest_row(eff_indoor)
    weather = latest_row(eff_weather)

    fallback_note_indoor = fmt_fallback_note(row) if using_fallback_indoor and row is not None else None
    fallback_note_weather = fmt_fallback_note(weather) if using_fallback_weather and weather is not None else None

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        note = fallback_note_indoor or f"Variation récente : {fmt_num(kpi_delta(indoor_df, 'indoor_temp'), '°C', empty='—')}"
        render_metric(
            "Température intérieure",
            fmt_num(row.get("indoor_temp") if row is not None else None, "°C"),
            note,
        )
    with m2:
        humidity = row.get("indoor_humidity") if row is not None else None
        h_note = fallback_note_indoor or humidity_advice(humidity)[0]
        render_metric("Humidité", fmt_num(humidity, "%"), h_note)
    with m3:
        if indoor_df.empty and eff_indoor.empty:
            render_metric("Présence", "—", "Aucun signal de présence reçu sur cette période.")
        elif indoor_df.empty and using_fallback_indoor:
            render_metric("Présence", "—", "Données de présence indisponibles sur 24h.")
        else:
            motion_count = int(indoor_df["motion_detected"].sum()) if "motion_detected" in indoor_df else 0
            render_metric("Présence", str(motion_count), "mesures avec mouvement sur la période")
    with m4:
        note_w = fallback_note_weather or str(weather.get("weather_desc") if weather is not None else "Aucune météo")
        render_metric(
            "Météo extérieure",
            fmt_num(weather.get("outdoor_temp") if weather is not None else None, "°C"),
            note_w,
        )

    # ── Qualité de l'air (CO₂ + TVOC) ───────────────────────────────────────
    co2_val  = row.get("eco2")  if row is not None else None
    tvoc_val = row.get("tvoc")  if row is not None else None
    has_co2_data  = co2_val  is not None and not pd.isna(co2_val)  and float(co2_val)  > 0
    has_tvoc_data = tvoc_val is not None and not pd.isna(tvoc_val) and float(tvoc_val) > 0
    if has_co2_data or has_tvoc_data:
        a1, a2 = st.columns(2)
        with a1:
            if has_co2_data:
                co2_label, _ = co2_advice(co2_val)
                note_co2 = fallback_note_indoor or co2_label
                render_metric("CO₂ (eCO₂)", f"{int(float(co2_val))} ppm", note_co2)
            else:
                render_metric("CO₂ (eCO₂)", "—", "Capteur non connecte")
        with a2:
            if has_tvoc_data:
                tvoc_label, _ = tvoc_advice(tvoc_val)
                note_tvoc = fallback_note_indoor or tvoc_label
                render_metric("COV (TVOC)", f"{int(float(tvoc_val))} ppb", note_tvoc)
            else:
                render_metric("COV (TVOC)", "—", "Capteur non connecte")

    # ── Diagnostic + Insights ────────────────────────────────────────────────
    st.markdown('<div style="height: 16px;"></div>', unsafe_allow_html=True)
    v_col, i_col = st.columns([0.95, 1.05])
    with v_col:
        render_verdict(indoor_df, eff_weather, fallback_row=latest_row(fallback_indoor), freshness=freshness)
    with i_col:
        render_insights(generate_insights(eff_indoor, eff_all_indoor, eff_weather))

    # ── Confort par pièce ─────────────────────────────────────────────────────
    st.markdown('<div class="section-label">Confort par pièce</div>', unsafe_allow_html=True)
    fallback_room_summary = build_room_summary(eff_all_indoor) if using_fallback_indoor else pd.DataFrame()
    render_room_compass(build_room_summary(all_indoor), fallback_summary=fallback_room_summary)

    # ── Historique intérieur ──────────────────────────────────────────────────
    st.markdown('<div class="section-label">Historique intérieur</div>', unsafe_allow_html=True)
    if indoor_df.empty:
        has_any = not eff_indoor.empty
        st.markdown(
            f"""
            <div class="grid-card" style="padding:22px;">
                <div class="card-label">Historique intérieur</div>
                <div class="verdict-title" style="font-size:1.1rem;margin-top:8px;">
                    Pas de données sur cette période
                </div>
                <div class="card-note" style="margin-top:10px;">
                    Aucune mesure reçue sur les {selected_range.lower()}.
                    {"Des données existent sur des périodes plus larges — consultez la vue <b>7 jours</b> ou <b>30 jours</b>." if has_any else "Aucune donnée historisée disponible."}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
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
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)
        with c2:
            render_motion_chart(indoor_df)

    # ── Intérieur contre extérieur ────────────────────────────────────────────
    st.markdown('<div class="section-label">Intérieur contre extérieur</div>', unsafe_allow_html=True)
    if indoor_df.empty or weather_df.empty:
        # Message amélioré + dernières valeurs connues si disponibles
        last_in = latest_row(eff_indoor)
        last_out = latest_row(eff_weather)
        col_msg, col_in, col_out = st.columns([1.4, 0.8, 0.8])
        with col_msg:
            st.markdown(
                f"""
                <div class="grid-card" style="padding:18px;">
                    <div class="card-label">Comparaison</div>
                    <div class="verdict-title" style="font-size:1rem;margin-top:8px;">
                        Données insuffisantes sur {selected_range.lower()}
                    </div>
                    <div class="card-note" style="margin-top:8px;">
                        Pas assez de données pour comparer intérieur et extérieur sur cette période.
                        Les tendances complètes sont disponibles sur <b>7 jours</b> ou <b>30 jours</b>.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_in:
            render_metric(
                "Dernière temp. intérieure",
                fmt_num(last_in.get("indoor_temp") if last_in is not None else None, "°C"),
                fmt_fallback_note(last_in) if last_in is not None else "Aucune donnée",
            )
        with col_out:
            render_metric(
                "Dernière temp. extérieure",
                fmt_num(last_out.get("outdoor_temp") if last_out is not None else None, "°C"),
                fmt_fallback_note(last_out) if last_out is not None else "Aucune donnée",
            )
    else:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=indoor_df["timestamp"], y=indoor_df["indoor_temp"],
            mode="lines", name="Intérieur",
            line=dict(color="#c97913", width=3, shape="spline", smoothing=0.7),
        ))
        fig.add_trace(go.Scatter(
            x=weather_df["timestamp"], y=weather_df["outdoor_temp"],
            mode="lines", name="Extérieur",
            line=dict(color="#2563eb", width=3, shape="spline", smoothing=0.7),
        ))
        fig.update_layout(**chart_layout("Comment la maison réagit à la météo de Genève", 340))
        fig.update_yaxes(title_text="Température °C")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)

    # ── Prévisions et assistant ───────────────────────────────────────────────
    st.markdown('<div class="section-label">Prévisions et assistant</div>', unsafe_allow_html=True)
    f_col, voice_col = st.columns([1.08, 0.92])
    with f_col:
        render_forecasts(weather_df, fallback_weather_df=fallback_weather)
    with voice_col:
        render_voice_panel()

    # ── Qualité de l'air / Transparence capteur ───────────────────────────────
    if has_air_quality_data(all_indoor):
        st.markdown('<div class="section-label">Qualité de l\'air</div>', unsafe_allow_html=True)
        fig = line_chart(
            all_indoor,
            [
                {"column": "eco2", "name": "eCO2", "color": "#16824c"},
                {"column": "tvoc", "name": "TVOC", "color": "#c24135"},
            ],
            "Mesures de qualité de l'air",
            310,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)
    else:
        st.markdown('<div class="section-label">Transparence capteur</div>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="honesty">
                <b>eCO2 / TVOC</b> — Colonnes présentes en base, capteur non connecté.<br>
                Les valeurs <code>0</code> transmises par le M5Stack ne sont pas des mesures réelles
                et ne sont pas affichées dans le dashboard.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ── Données brutes ────────────────────────────────────────────────────────
    with st.expander("Données brutes"):
        tab1, tab2, tab3 = st.tabs(["Sélection", "Toutes les pièces", "Météo"])
        with tab1:
            display_df = indoor_df if not indoor_df.empty else eff_indoor
            st.dataframe(display_df.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        with tab2:
            display_all = all_indoor if not all_indoor.empty else eff_all_indoor
            st.dataframe(display_all.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        with tab3:
            display_w = weather_df if not weather_df.empty else eff_weather
            st.dataframe(display_w.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)

    st.markdown(
        '<div class="footer-note">Projet Cloud and Advanced Analytics · M5Stack Core2 · BigQuery · OpenWeatherMap · Streamlit · IA vocale</div>',
        unsafe_allow_html=True,
    )
    close_shell()



if __name__ == "__main__":
    main()

