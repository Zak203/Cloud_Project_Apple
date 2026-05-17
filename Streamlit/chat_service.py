from __future__ import annotations

import json
import os
import re
import tomllib
import urllib.error
import urllib.request
import ssl
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import streamlit as st
from google.cloud import bigquery


FORBIDDEN_SQL_WORDS = (
    "insert",
    "update",
    "delete",
    "drop",
    "create",
    "alter",
    "truncate",
    "merge",
    "grant",
    "revoke",
    "execute",
    "call",
    "load",
    "export",
)


@dataclass
class ChatResult:
    ok: bool
    answer: str
    sql: str = ""
    rows: list[dict[str, Any]] | None = None
    error: str = ""


def _secret_openai_api_key() -> str:
    local = _local_secrets()
    try:
        if "openai_api_key" in st.secrets:
            return str(st.secrets["openai_api_key"])
        if "openai" in st.secrets and "api_key" in st.secrets["openai"]:
            return str(st.secrets["openai"]["api_key"])
    except Exception:
        pass
    if "openai_api_key" in local:
        return str(local["openai_api_key"])
    if isinstance(local.get("openai"), dict) and "api_key" in local["openai"]:
        return str(local["openai"]["api_key"])
    return os.getenv("OPENAI_API_KEY", "")


def _secret_openai_model() -> str:
    local = _local_secrets()
    try:
        if "openai_model" in st.secrets:
            return str(st.secrets["openai_model"])
        if "openai" in st.secrets and "model" in st.secrets["openai"]:
            return str(st.secrets["openai"]["model"])
    except Exception:
        pass
    if "openai_model" in local:
        return str(local["openai_model"])
    if isinstance(local.get("openai"), dict) and "model" in local["openai"]:
        return str(local["openai"]["model"])
    return os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


def _local_secrets() -> dict[str, Any]:
    """Fallback pour `streamlit run Streamlit/app.py` lancé depuis la racine."""
    paths = [
        Path.cwd() / ".streamlit" / "secrets.toml",
        Path.cwd() / ".streamlit" / "secret.toml",
        Path.cwd() / ".streamlit" / "secret.tml",
        Path(__file__).resolve().parent / ".streamlit" / "secrets.toml",
        Path(__file__).resolve().parent / ".streamlit" / "secret.toml",
        Path(__file__).resolve().parent / ".streamlit" / "secret.tml",
    ]
    for path in paths:
        try:
            if path.exists():
                with path.open("rb") as f:
                    return tomllib.load(f)
        except Exception:
            pass
    return {}


def chatbot_ready() -> tuple[bool, str]:
    if not _secret_openai_api_key():
        return False, "Clé OpenAI manquante : ajoute `openai_api_key` dans Streamlit secrets."
    return True, ""


def _table_names(project: str, dataset: str) -> tuple[str, str]:
    return (
        f"{project}.{dataset}.indoor_readings",
        f"{project}.{dataset}.weather_readings",
    )


def _strip_code_fence(text: str) -> str:
    sql = text.strip()
    sql = re.sub(r"^```sql\s*", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"^```\s*", "", sql)
    sql = re.sub(r"\s*```$", "", sql)
    return sql.strip().rstrip(";")


def validate_sql(sql: str, project: str, dataset: str) -> tuple[bool, str, str]:
    cleaned = _strip_code_fence(sql)
    normalized = cleaned.lower()

    if not re.match(r"(?is)^\s*(select|with)\b", cleaned):
        return False, "Le chatbot ne peut exécuter que des requêtes SELECT.", cleaned
    if ";" in cleaned:
        return False, "Une seule requête SQL est autorisée.", cleaned

    for word in FORBIDDEN_SQL_WORDS:
        if re.search(rf"(?is)\b{word}\b", normalized):
            return False, f"Mot SQL interdit détecté : {word}.", cleaned

    indoor_table, weather_table = _table_names(project, dataset)
    allowed = {indoor_table.lower(), weather_table.lower()}
    referenced = set(re.findall(r"`([^`]+)`", normalized))
    if not referenced:
        return False, "La requête doit référencer explicitement une table BigQuery autorisée.", cleaned
    unauthorized = referenced - allowed
    if unauthorized:
        return False, "Table non autorisée : " + ", ".join(sorted(unauthorized)), cleaned

    return True, "", cleaned


def _bounded_sql(sql: str, limit: int = 50) -> str:
    match = re.search(r"(?is)\blimit\s+(\d+)\s*$", sql)
    if not match:
        return f"{sql}\nLIMIT {int(limit)}"
    current_limit = int(match.group(1))
    if current_limit <= limit:
        return sql
    return re.sub(r"(?is)\blimit\s+\d+\s*$", f"LIMIT {int(limit)}", sql)


def _rows_to_dicts(rows) -> list[dict[str, Any]]:
    payload = []
    for row in rows:
        item = {}
        for key, value in dict(row.items()).items():
            item[key] = value.isoformat() if hasattr(value, "isoformat") else value
        payload.append(item)
    return payload


def _sql_prompt(project: str, dataset: str) -> str:
    indoor_table, weather_table = _table_names(project, dataset)
    return f"""
Tu es le moteur SQL sécurisé d'une application Streamlit pour un projet IoT météo.

Retourne uniquement une requête BigQuery Standard SQL.
Ne retourne jamais d'explication, jamais de markdown.
Tu dois générer uniquement des requêtes SELECT.

Tables autorisées :

1) `{indoor_table}`
Colonnes :
- event_time TIMESTAMP
- room STRING
- indoor_temp FLOAT
- indoor_humidity FLOAT
- tvoc INTEGER
- eco2 INTEGER
- motion_detected BOOLEAN

2) `{weather_table}`
Colonnes :
- event_time TIMESTAMP
- location STRING
- outdoor_temp FLOAT
- weather_main STRING
- weather_desc STRING
- forecast_day_1 STRING
- forecast_day_2 STRING
- forecast_day_3 STRING

Règles métier :
- Réponds aux questions en français mais écris la requête SQL en BigQuery.
- Utilise CURRENT_DATE() et CURRENT_TIMESTAMP() pour les périodes relatives.
- **IMPORTANT — fenêtre temporelle par défaut :** sauf si l'utilisateur précise
  explicitement une période (ex: "hier", "la semaine dernière", "ce mois-ci",
  "depuis 3 jours"), tu DOIS toujours ajouter un filtre
  `WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)`
  pour rester cohérent avec le dashboard qui affiche les 30 derniers jours.
  Cela évite de remonter des pièces ou mesures obsolètes qui ne sont plus
  visibles dans le dashboard.
- Si l'utilisateur dit "hier", utilise DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY).
- Si l'utilisateur dit "ce matin", filtre les heures entre 6 et 11.
- Si l'utilisateur dit "hier soir", filtre les heures entre 18 et 23.
- Si l'utilisateur demande la météo de demain, lis la ligne météo la plus récente et forecast_day_1.
- Si l'utilisateur demande après-demain, utilise forecast_day_2.
- Si aucune pièce n'est précisée, ne force pas de filtre room.
- Si la ville n'est pas précisée, suppose Geneva.
- Utilise LIMIT quand la question demande des lignes ou événements.
- Préfère AVG, MIN, MAX, COUNTIF pour les questions historiques.
- Mets toujours les noms de tables entre backticks.
- Ne mentionne JAMAIS une pièce qui n'apparaît pas dans tes résultats SQL.
  Si la requête ne renvoie rien pour la Cuisine, ne parle pas de la Cuisine.
""".strip()


def _answer_prompt(question: str, sql: str, rows: list[dict[str, Any]]) -> str:
    data_json = json.dumps(rows, ensure_ascii=False, default=str)
    return f"""
Question utilisateur :
{question}

SQL exécuté :
{sql}

Résultats BigQuery (UNIQUE SOURCE DE VÉRITÉ) :
{data_json}

Règles ABSOLUES :
- Réponds en français comme un assistant maison intelligent.
- Réponse courte : 2 à 5 phrases maximum.
- N'invente AUCUNE valeur, pièce, température, humidité, etc.
  Toutes les valeurs que tu mentionnes DOIVENT exister explicitement dans les
  Résultats BigQuery ci-dessus.
- Si les résultats sont vides ou n'ont pas de valeur pour ce qui est demandé,
  dis-le honnêtement (ex: "Je n'ai pas de mesure récente pour cette pièce").
- Ne mentionne PAS de pièce (Cuisine, Bureau, etc.) qui n'apparaît pas dans
  les colonnes/lignes des résultats.
- Si la question demande une recommandation, donne une action concrète basée
  sur les valeurs réelles des résultats.
- Ne dis pas "selon les données fournies" à chaque phrase.
- Ne mentionne pas le SQL sauf si l'utilisateur demande un détail technique.
""".strip()


def _extract_response_text(payload: dict[str, Any]) -> str:
    try:
        return payload["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError):
        return ""


def _call_openai(system: str, user: str, temperature: float = 0.2, max_tokens: int = 700) -> str:
    api_key = _secret_openai_api_key()
    if not api_key:
        raise RuntimeError("Clé OpenAI manquante.")

    body = {
        "model": _secret_openai_model(),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    try:
        with urllib.request.urlopen(req, timeout=45, context=ctx) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenAI HTTP {exc.code}: {detail[:280]}") from exc

    text = _extract_response_text(payload)
    if not text:
        raise RuntimeError("Réponse OpenAI vide.")
    return text


def answer_question(
    question: str,
    bq_client: bigquery.Client,
    project: str,
    dataset: str,
) -> ChatResult:
    question = question.strip()
    if not question:
        return ChatResult(False, "", error="Question vide.")

    ready, reason = chatbot_ready()
    if not ready:
        return ChatResult(False, "", error=reason)

    try:
        raw_sql = _call_openai(
            _sql_prompt(project, dataset),
            f"Question utilisateur : {question}",
            temperature=0.1,
            max_tokens=650,
        )
        valid, error, sql = validate_sql(raw_sql, project, dataset)
        if not valid:
            return ChatResult(False, "", sql=raw_sql, error=error)

        bounded = _bounded_sql(sql)
        job_config = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
        rows = _rows_to_dicts(list(bq_client.query(bounded, job_config=job_config).result())[:50])

        if not rows:
            return ChatResult(
                True,
                "Je n'ai trouvé aucune donnée BigQuery correspondant à cette question.",
                sql=bounded,
                rows=[],
            )

        answer = _call_openai(
            "Tu es l'assistant IA du dashboard Maison Vivante.",
            _answer_prompt(question, bounded, rows),
            temperature=0.35,
            max_tokens=500,
        )
        return ChatResult(True, answer, sql=bounded, rows=rows)

    except Exception as exc:
        return ChatResult(False, "", error=str(exc))
