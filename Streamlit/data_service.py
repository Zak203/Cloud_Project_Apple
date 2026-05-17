<<<<<<< HEAD
from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass

=======
"""
data_service.py
===============
Logique de fallback et de fraîcheur des données pour Maison Vivante.
Isolée ici pour garder app.py propre et modulaire.
"""
from __future__ import annotations

from dataclasses import dataclass



>>>>>>> 6a7fec7d053a5d49479dbf39b81eb3516a6c5fc0
import pandas as pd
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account

<<<<<<< HEAD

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
=======
# ── Seuils de fraîcheur ──────────────────────────────────────────────────────
FRESHNESS_RECENT_H = 2     # < 2h  → données récentes
FRESHNESS_STALE_H  = 48    # < 48h → données anciennes, sinon hors-ligne
FALLBACK_HORIZON_H = 720   # chercher jusqu'à 30 jours en arrière


# ── Dataclass ────────────────────────────────────────────────────────────────

@dataclass
class FreshnessStatus:
    level: str           # "recent" | "stale" | "offline" | "unknown"
    label: str           # texte affiché dans l'UI
    age_hours: float | None = None
    last_ts: object = None  # pd.Timestamp | None

    @property
    def chip_color(self) -> str:
        return {
            "recent":  "#16824c",
            "stale":   "#c97913",
            "offline": "#c24135",
            "unknown": "#6f7b83",
        }.get(self.level, "#6f7b83")

    @property
    def chip_border(self) -> str:
        return {
            "recent":  "rgba(22,130,76,0.35)",
            "stale":   "rgba(201,121,19,0.35)",
            "offline": "rgba(194,65,53,0.35)",
            "unknown": "rgba(111,123,131,0.25)",
        }.get(self.level, "rgba(111,123,131,0.25)")


# ── Helpers de formatage ─────────────────────────────────────────────────────

def _fmt_age(hours: float) -> str:
    if hours < 1:
        return "moins d'1h"
    if hours < 24:
        return f"{int(hours)}h"
    days = int(hours // 24)
    return f"{days} jour{'s' if days > 1 else ''}"


def fmt_ts_fr(ts) -> str:
    """Formate un timestamp en 'JJ/MM à HH:MM'."""
    if ts is None:
        return "date inconnue"
    try:
        if pd.isna(ts):
            return "date inconnue"
    except Exception:
        pass
    try:
        return pd.to_datetime(ts).strftime("%d/%m à %H:%M")
    except Exception:
        return "date inconnue"


def _age_hours(ts) -> float | None:
    """Calcule l'âge en heures d'un timestamp par rapport à maintenant."""
    if ts is None:
        return None
    try:
        if pd.isna(ts):
            return None
    except Exception:
        pass
    try:
        ts_dt = pd.to_datetime(ts)
        if ts_dt.tzinfo is not None:
            ts_dt = ts_dt.tz_localize(None)
        now = pd.Timestamp.now()
        if now.tzinfo is not None:
            now = now.tz_localize(None)
        return (now - ts_dt).total_seconds() / 3600
    except Exception:
        return None


def fmt_fallback_note(fallback_row) -> str:
    """Note lisible indiquant qu'une valeur vient du fallback (dernière connue)."""
    if fallback_row is None:
        return "Aucune donnée historisée"
    ts = fallback_row.get("timestamp") if hasattr(fallback_row, "get") else None
    if ts is not None:
        try:
            if not pd.isna(ts):
                return f"Dernière mesure connue · {fmt_ts_fr(ts)}"
        except Exception:
            pass
    return "Dernière mesure connue"


# ── Calcul du statut de fraîcheur ────────────────────────────────────────────

def get_freshness_status(df: pd.DataFrame, hours: int) -> FreshnessStatus:
    """
    Calcule le statut de fraîcheur à partir du DataFrame déjà chargé.
    Ne fait pas de requête supplémentaire.
    """
    if df.empty or "timestamp" not in df.columns:
        return FreshnessStatus("offline", "🔌 Hors ligne · aucune mesure récente")

    last_ts = df["timestamp"].dropna().max()
    age_h = _age_hours(last_ts)

    if age_h is None:
        return FreshnessStatus("unknown", "○ Aucune donnée historisée")

    if age_h <= FRESHNESS_RECENT_H:
        return FreshnessStatus("recent", "✓ Données récentes",
                               age_hours=age_h, last_ts=last_ts)

    label = f"⚠ Données anciennes · il y a {_fmt_age(age_h)}"
    return FreshnessStatus("stale", label, age_hours=age_h, last_ts=last_ts)


def enrich_freshness_with_fallback(
    status: FreshnessStatus, fallback_df: pd.DataFrame
) -> FreshnessStatus:
    """Affine un statut 'offline' avec les infos du fallback."""
    if status.level != "offline" or fallback_df is None or fallback_df.empty:
        return status
    last_ts = fallback_df["timestamp"].dropna().max()
    age_h = _age_hours(last_ts)
    if age_h is None:
        return FreshnessStatus("unknown", "○ Aucune donnée historisée")
    label = f"🔌 Hors ligne · dernière mesure le {fmt_ts_fr(last_ts)}"
    return FreshnessStatus("offline", label, age_hours=age_h, last_ts=last_ts)


# ── Client BigQuery ──────────────────────────────────────────────────────────

def _make_bq_client(project: str) -> bigquery.Client:
>>>>>>> 6a7fec7d053a5d49479dbf39b81eb3516a6c5fc0
    if "gcp_service_account" in st.secrets:
        creds = service_account.Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
<<<<<<< HEAD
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


@st.cache_data(ttl=300)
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
    df = client.query(query, job_config=bigquery.QueryJobConfig(query_parameters=params)).to_dataframe()
    return _prepare(df)
=======
        return bigquery.Client(credentials=creds, project=project)
    return bigquery.Client(project=project)


# ── Requêtes fallback ────────────────────────────────────────────────────────

@st.cache_data(ttl=300)
def fetch_latest_indoor(room: str, project: str, dataset: str) -> pd.DataFrame:
    """
    Dernières mesures indoor connues toutes fenêtres confondues (30 jours max).
    Retourne un DataFrame trié ASC — compatible avec les helpers existants.
    """
    try:
        client = _make_bq_client(project)
        is_all = room == "__all__"
        room_filter = "" if is_all else "AND room = @room"
        query = f"""
            SELECT event_time, room, indoor_temp, indoor_humidity, tvoc, eco2, motion_detected
            FROM `{project}.{dataset}.indoor_readings`
            WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {FALLBACK_HORIZON_H} HOUR)
            {room_filter}
            ORDER BY event_time DESC
            LIMIT 50
        """
        params = [] if is_all else [bigquery.ScalarQueryParameter("room", "STRING", room)]
        df = client.query(
            query, job_config=bigquery.QueryJobConfig(query_parameters=params)
        ).to_dataframe()
        df["timestamp"] = pd.to_datetime(df["event_time"], errors="coerce")
        for col in ["indoor_temp", "indoor_humidity", "tvoc", "eco2"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        if "motion_detected" in df.columns:
            df["motion_detected"] = df["motion_detected"].fillna(False).astype(bool)
        return df.dropna(subset=["timestamp"]).sort_values("timestamp")
    except Exception:
        return pd.DataFrame()
>>>>>>> 6a7fec7d053a5d49479dbf39b81eb3516a6c5fc0


@st.cache_data(ttl=300)
def fetch_latest_weather(project: str, dataset: str) -> pd.DataFrame:
<<<<<<< HEAD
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


def get_freshness_status(df: pd.DataFrame, hours: int) -> FreshnessStatus:
    if df.empty or "timestamp" not in df.columns:
        return FreshnessStatus("offline", "Aucune donnée récente", "#c24135", "#fecaca")

    last_ts = pd.to_datetime(df["timestamp"]).max()
    if pd.isna(last_ts):
        return FreshnessStatus("offline", "Aucune donnée récente", "#c24135", "#fecaca")

    age_minutes = max(0, int((_now_for(last_ts) - last_ts).total_seconds() / 60))
    if age_minutes <= 20:
        return FreshnessStatus("live", "M5Stack en ligne", "#16824c", "#bbf7d0", last_ts)
    if age_minutes <= max(120, hours * 60):
        return FreshnessStatus("stale", f"Dernière mesure il y a {age_minutes} min", "#c97913", "#fde68a", last_ts)
    return FreshnessStatus("offline", f"Hors ligne depuis {age_minutes // 60} h", "#c24135", "#fecaca", last_ts)


def enrich_freshness_with_fallback(status: FreshnessStatus, fallback_df: pd.DataFrame) -> FreshnessStatus:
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
=======
    """
    Dernières mesures météo connues toutes fenêtres confondues (30 jours max).
    """
    try:
        client = _make_bq_client(project)
        query = f"""
            SELECT event_time, location, outdoor_temp, weather_main, weather_desc,
                   forecast_day_1, forecast_day_2, forecast_day_3
            FROM `{project}.{dataset}.weather_readings`
            WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {FALLBACK_HORIZON_H} HOUR)
            ORDER BY event_time DESC
            LIMIT 10
        """
        df = client.query(query).to_dataframe()
        df["timestamp"] = pd.to_datetime(df["event_time"], errors="coerce")
        if "outdoor_temp" in df.columns:
            df["outdoor_temp"] = pd.to_numeric(df["outdoor_temp"], errors="coerce")
        return df.dropna(subset=["timestamp"]).sort_values("timestamp")
    except Exception:
        return pd.DataFrame()
>>>>>>> 6a7fec7d053a5d49479dbf39b81eb3516a6c5fc0
