from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass

import pandas as pd
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account


ALL_ROOMS_VALUE = "__all__"


@dataclass(frozen=True)
class FreshnessStatus:
    level: str
    label: str
    chip_color: str
    chip_border: str
    last_ts: pd.Timestamp | None = None


@st.cache_resource
def _get_bq_client() -> bigquery.Client:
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


def _safe_table(project: str, dataset: str, table: str) -> str:
    return f"`{project}.{dataset}.{table}`"


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if df.empty:
        df["timestamp"] = pd.to_datetime([])
        return df

    df["timestamp"] = pd.to_datetime(df["event_time"], errors="coerce")
    for col in ["indoor_temp", "indoor_humidity", "tvoc", "eco2", "outdoor_temp"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "motion_detected" in df.columns:
        df["motion_detected"] = df["motion_detected"].fillna(False).astype(bool)
    return df.dropna(subset=["timestamp"]).sort_values("timestamp")


def _room_filter(room: str) -> tuple[str, list[bigquery.ScalarQueryParameter]]:
    if room == ALL_ROOMS_VALUE:
        return "", []
    return "AND room = @room", [bigquery.ScalarQueryParameter("room", "STRING", room)]


@st.cache_data(ttl=300, show_spinner=False)
def fetch_latest_indoor(room: str, project: str, dataset: str) -> pd.DataFrame:
    client = _get_bq_client()
    room_filter, params = _room_filter(room)
    query = f"""
        WITH ranked AS (
            SELECT
                event_time,
                room,
                indoor_temp,
                indoor_humidity,
                tvoc,
                eco2,
                motion_detected,
                ROW_NUMBER() OVER (PARTITION BY room ORDER BY event_time DESC) AS rn
            FROM {_safe_table(project, dataset, "indoor_readings")}
            WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
            {room_filter}
        )
        SELECT
            event_time,
            room,
            indoor_temp,
            indoor_humidity,
            tvoc,
            eco2,
            motion_detected
        FROM ranked
        WHERE rn = 1
        ORDER BY event_time DESC
        LIMIT 20
    """
    df = client.query(
        query,
        job_config=bigquery.QueryJobConfig(query_parameters=params),
    ).to_dataframe()
    return _prepare(df)


@st.cache_data(ttl=300, show_spinner=False)
def fetch_latest_weather(project: str, dataset: str) -> pd.DataFrame:
    client = _get_bq_client()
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
        FROM {_safe_table(project, dataset, "weather_readings")}
        WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
        ORDER BY event_time DESC
        LIMIT 1
    """
    return _prepare(client.query(query).to_dataframe())


def _now_for(ts: pd.Timestamp) -> pd.Timestamp:
    if ts.tzinfo is not None:
        return pd.Timestamp.now(tz=ts.tzinfo)
    return pd.Timestamp(dt.datetime.utcnow())


def _fmt_age(age_minutes: int) -> str:
    """Formate un âge en minutes vers une chaîne lisible :
       '12 min' / '3 h' / '5 j 4 h' / '12 jours'."""
    if age_minutes < 1:
        return "à l'instant"
    if age_minutes < 60:
        return f"{age_minutes} min"
    age_hours = age_minutes // 60
    rem_min  = age_minutes % 60
    if age_hours < 24:
        if rem_min == 0 or age_hours >= 12:
            return f"{age_hours} h"
        return f"{age_hours} h {rem_min} min"
    age_days = age_hours // 24
    rem_hours = age_hours % 24
    if age_days < 7 and rem_hours > 0:
        return f"{age_days} j {rem_hours} h"
    if age_days == 1:
        return "1 jour"
    return f"{age_days} jours"


def get_freshness_status(df: pd.DataFrame, hours: int) -> FreshnessStatus:
    if df.empty or "timestamp" not in df.columns:
        return FreshnessStatus("offline", "Aucune donnée récente", "#c24135", "#fecaca")

    last_ts = pd.to_datetime(df["timestamp"]).max()
    if pd.isna(last_ts):
        return FreshnessStatus("offline", "Aucune donnée récente", "#c24135", "#fecaca")

    age_minutes = max(0, int((_now_for(last_ts) - last_ts).total_seconds() / 60))
    age_str = _fmt_age(age_minutes)
    if age_minutes <= 20:
        return FreshnessStatus("live", "M5Stack en ligne", "#16824c", "#bbf7d0", last_ts)
    if age_minutes <= max(120, hours * 60):
        return FreshnessStatus(
            "stale",
            f"Dernière mesure il y a {age_str}",
            "#c97913",
            "#fde68a",
            last_ts,
        )
    return FreshnessStatus(
        "offline",
        f"Hors ligne depuis {age_str}",
        "#c24135",
        "#fecaca",
        last_ts,
    )


def enrich_freshness_with_fallback(
    status: FreshnessStatus, fallback_df: pd.DataFrame
) -> FreshnessStatus:
    if status.last_ts is not None or fallback_df.empty or "timestamp" not in fallback_df.columns:
        return status
    last_ts = pd.to_datetime(fallback_df["timestamp"]).max()
    if pd.isna(last_ts):
        return status
    return FreshnessStatus(
        "offline",
        "Dernières données connues",
        "#c97913",
        "#fde68a",
        last_ts,
    )


def fmt_ts_fr(value) -> str:
    if value is None or pd.isna(value):
        return "date inconnue"
    ts = pd.to_datetime(value)
    return ts.strftime("%d/%m/%Y à %H:%M")


def fmt_fallback_note(row) -> str:
    if row is None:
        return "Dernière valeur connue indisponible"
    try:
        ts = row.get("timestamp")
    except AttributeError:
        ts = None
    return f"Dernière valeur connue : {fmt_ts_fr(ts)}"
