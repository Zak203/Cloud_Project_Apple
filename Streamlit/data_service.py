"""
data_service.py
===============
Logique de fallback et de fraîcheur des données pour Maison Vivante.
Isolée ici pour garder app.py propre et modulaire.
"""
from __future__ import annotations

from dataclasses import dataclass



import pandas as pd
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account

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
    if "gcp_service_account" in st.secrets:
        creds = service_account.Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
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


@st.cache_data(ttl=300)
def fetch_latest_weather(project: str, dataset: str) -> pd.DataFrame:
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
