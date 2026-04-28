import json
import os
import re

import functions_framework
from google.cloud import bigquery
from google.genai import Client
from google.genai.types import HttpOptions

API_KEY = "weather123"

PROJECT_ID = "cloud-weather-monitor-project"
DATASET_ID = "weather_monitor"

INDOOR_TABLE = f"{PROJECT_ID}.{DATASET_ID}.indoor_readings"
WEATHER_TABLE = f"{PROJECT_ID}.{DATASET_ID}.weather_readings"

# Gemini on Vertex AI
GCP_PROJECT = PROJECT_ID
GCP_LOCATION = "global"
MODEL_NAME = "gemini-2.5-flash"

bq_client = bigquery.Client()
genai_client = Client(
    vertexai=True,
    project=GCP_PROJECT,
    location=GCP_LOCATION,
    http_options=HttpOptions(api_version="v1"),
)

SYSTEM_PROMPT = f"""
You are a BigQuery SQL generator for an IoT weather monitoring project.

Return ONLY valid BigQuery Standard SQL.
Return ONLY one SQL query.
Generate ONLY SELECT queries.
Never generate INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, TRUNCATE, MERGE, CALL, EXECUTE IMMEDIATE.

Allowed tables only:

1) `{INDOOR_TABLE}`
Columns:
- event_time TIMESTAMP
- room STRING
- indoor_temp FLOAT
- indoor_humidity FLOAT
- tvoc INTEGER
- eco2 INTEGER
- motion_detected BOOLEAN

2) `{WEATHER_TABLE}`
Columns:
- event_time TIMESTAMP
- location STRING
- outdoor_temp FLOAT
- weather_main STRING
- weather_desc STRING
- forecast_day_1 STRING
- forecast_day_2 STRING
- forecast_day_3 STRING

Rules:
- Use BigQuery Standard SQL.
- Use CURRENT_DATE() / CURRENT_TIMESTAMP() when needed.
- If the user asks about "hier soir", interpret it as yesterday between 18:00 and 23:59.
- If the user asks about "ce matin", interpret it as today between 06:00 and 11:59.
- If the user asks about "demain", use the latest row in weather_readings and forecast_day_1.
- If the user asks about "après-demain", use the latest row and forecast_day_2.
- If the user asks about "dans 3 jours", use the latest row and forecast_day_3 when relevant.
- If weather location is not specified, assume Geneva.
- If room is not specified for indoor questions, do not force a room filter.
- Use LIMIT when useful.
- Prefer AVG, MAX, MIN when the question asks for averages or extremes.

Examples:

Question: Quelle était la température intérieure moyenne hier dans le salon ?
SQL:
SELECT AVG(indoor_temp) AS avg_indoor_temp
FROM `{INDOOR_TABLE}`
WHERE LOWER(room) = 'salon'
  AND DATE(event_time) = DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY)

Question: Quelle était la météo hier soir à Genève ?
SQL:
SELECT
  AVG(outdoor_temp) AS avg_outdoor_temp,
  ANY_VALUE(weather_desc) AS weather_desc
FROM `{WEATHER_TABLE}`
WHERE LOWER(location) = 'geneva'
  AND DATE(event_time) = DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY)
  AND EXTRACT(HOUR FROM event_time) BETWEEN 18 AND 23

Question: Quelle est la météo de demain à Genève ?
SQL:
SELECT
  forecast_day_1,
  outdoor_temp,
  weather_desc
FROM `{WEATHER_TABLE}`
WHERE LOWER(location) = 'geneva'
ORDER BY event_time DESC
LIMIT 1
""".strip()


def json_response(payload, status=200):
    return (
        json.dumps(payload, default=str),
        status,
        {"Content-Type": "application/json"},
    )


def validate_sql(sql: str):
    sql_clean = sql.strip()

    # retire éventuels ```sql ... ```
    sql_clean = re.sub(r"^```sql\s*", "", sql_clean, flags=re.IGNORECASE)
    sql_clean = re.sub(r"^```\s*", "", sql_clean)
    sql_clean = re.sub(r"\s*```$", "", sql_clean)

    if not re.match(r"(?is)^\s*select\b", sql_clean):
        return False, "only SELECT queries are allowed", sql_clean

    forbidden = [
        "insert", "update", "delete", "drop", "create", "alter",
        "truncate", "merge", "grant", "revoke", "execute", "call"
    ]
    for word in forbidden:
        if re.search(rf"(?is)\b{word}\b", sql_clean):
            return False, f"forbidden keyword detected: {word}", sql_clean

    referenced_tables = re.findall(r"`([^`]+)`", sql_clean.lower())
    allowed_tables = {INDOOR_TABLE.lower(), WEATHER_TABLE.lower()}

    for table in referenced_tables:
        if table not in allowed_tables:
            return False, f"unauthorized table referenced: {table}", sql_clean

    return True, None, sql_clean


def generate_sql(question: str):
    prompt = f"""
Question utilisateur:
{question}

Generate the SQL query now.
""".strip()

    response = genai_client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0.1,
        },
    )

    text = response.text.strip() if response.text else ""
    return text


def build_answer(question: str, rows):
    if not rows:
        return "Je n'ai trouvé aucune donnée pour cette question."

    # Formater les données pour Gemini
    data_str = json.dumps(rows, default=str)

    prompt = f"""
Question posée : {question}
Données obtenues : {data_str}

Formule une réponse vocale en français, en UNE seule phrase naturelle de maximum 12 mots.
Pas de JSON, pas de clés techniques, pas de virgules de données.
Exemple correct : "Il fait 22 degrés au salon, c'est confortable."
"""

    response = genai_client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={
            "system_instruction": "Tu es un assistant vocal domotique. Tu réponds TOUJOURS en une phrase courte et naturelle en français, jamais de données brutes.",
            "temperature": 0.3,
        },
    )

    return response.text.strip() if response.text else "Je n'ai pas pu formuler une réponse."

@functions_framework.http
def weather_ask(request):
    api_key = request.headers.get("x-api-key")
    if api_key != API_KEY:
        return json_response({"ok": False, "error": "unauthorized"}, 401)

    if request.method != "POST":
        return json_response({"ok": False, "error": "method not allowed"}, 405)

    body = request.get_json(silent=True)
    if not body:
        return json_response({"ok": False, "error": "missing json body"}, 400)

    question = body.get("question", "").strip()
    if not question:
        return json_response({"ok": False, "error": "missing question"}, 400)

    try:
        sql = generate_sql(question)

        is_valid, error_msg, cleaned_sql = validate_sql(sql)
        if not is_valid:
            return json_response(
                {
                    "ok": False,
                    "error": error_msg,
                    "raw_sql": sql,
                },
                400,
            )

        query_job = bq_client.query(cleaned_sql)
        results = list(query_job.result())

        rows = []
        for row in results[:10]:
            rows.append(dict(row.items()))

        answer = build_answer(question, rows)

        return json_response(
            {
                "ok": True,
                "question": question,
                "sql": cleaned_sql,
                "rows": rows,
                "answer": answer,
            },
            200,
        )

    except Exception as e:
        return json_response({"ok": False, "error": str(e)}, 500)