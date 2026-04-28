import functions_framework
from google.cloud import bigquery
import json
from datetime import datetime, timezone

client = bigquery.Client()

PROJECT_ID = "cloud-weather-monitor-project"
DATASET_ID = "weather_monitor"
INDOOR_TABLE = f"{PROJECT_ID}.{DATASET_ID}.indoor_readings"
WEATHER_TABLE = f"{PROJECT_ID}.{DATASET_ID}.weather_readings"

API_KEY = "weather123"


@functions_framework.http
def weather_ingest(request):
    api_key = request.headers.get("x-api-key")
    if api_key != API_KEY:
        return (
            json.dumps({"ok": False, "error": "unauthorized"}),
            401,
            {"Content-Type": "application/json"},
        )

    data_type = request.args.get("type", "")
    request_json = request.get_json(silent=True)

    if not request_json:
        return (
            json.dumps({"ok": False, "error": "missing json body"}),
            400,
            {"Content-Type": "application/json"},
        )

    try:
        if data_type == "indoor":
            required_fields = [
                "room",
                "indoor_temp",
                "indoor_humidity",
                "tvoc",
                "eco2",
                "motion_detected",
            ]

            missing = [f for f in required_fields if f not in request_json]
            if missing:
                return (
                    json.dumps(
                        {
                            "ok": False,
                            "error": "missing fields",
                            "missing": missing,
                        }
                    ),
                    400,
                    {"Content-Type": "application/json"},
                )

            row = {
                "event_time": request_json.get(
                    "event_time", datetime.now(timezone.utc).isoformat()
                ),
                "room": str(request_json["room"]),
                "indoor_temp": float(request_json["indoor_temp"]),
                "indoor_humidity": float(request_json["indoor_humidity"]),
                "tvoc": int(request_json["tvoc"]),
                "eco2": int(request_json["eco2"]),
                "motion_detected": bool(request_json["motion_detected"]),
            }

            print("\nInserting indoor row:")
            print(json.dumps(row, default=str))

            errors = client.insert_rows_json(INDOOR_TABLE, [row])

            if errors:
                return (
                    json.dumps({"ok": False, "errors": errors}),
                    500,
                    {"Content-Type": "application/json"},
                )

            return (
                json.dumps({"ok": True, "type": "indoor", "row": row}, default=str),
                200,
                {"Content-Type": "application/json"},
            )

        elif data_type == "weather":
            required_fields = [
                "location",
                "outdoor_temp",
                "weather_main",
                "weather_desc",
                "forecast_day_1",
                "forecast_day_2",
                "forecast_day_3",
            ]

            missing = [f for f in required_fields if f not in request_json]
            if missing:
                return (
                    json.dumps(
                        {
                            "ok": False,
                            "error": "missing fields",
                            "missing": missing,
                        }
                    ),
                    400,
                    {"Content-Type": "application/json"},
                )

            row = {
                "event_time": request_json.get(
                    "event_time", datetime.now(timezone.utc).isoformat()
                ),
                "location": str(request_json["location"]),
                "outdoor_temp": float(request_json["outdoor_temp"]),
                "weather_main": str(request_json["weather_main"]),
                "weather_desc": str(request_json["weather_desc"]),
                "forecast_day_1": str(request_json["forecast_day_1"]),
                "forecast_day_2": str(request_json["forecast_day_2"]),
                "forecast_day_3": str(request_json["forecast_day_3"]),
            }

            print("\nInserting weather row:")
            print(json.dumps(row, default=str))

            errors = client.insert_rows_json(WEATHER_TABLE, [row])

            if errors:
                return (
                    json.dumps({"ok": False, "errors": errors}),
                    500,
                    {"Content-Type": "application/json"},
                )

            return (
                json.dumps({"ok": True, "type": "weather", "row": row}, default=str),
                200,
                {"Content-Type": "application/json"},
            )

        else:
            return (
                json.dumps(
                    {
                        "ok": False,
                        "error": "invalid type",
                        "accepted_types": ["indoor", "weather"],
                    }
                ),
                400,
                {"Content-Type": "application/json"},
            )

    except Exception as e:
        return (
            json.dumps({"ok": False, "error": str(e)}),
            500,
            {"Content-Type": "application/json"},
        )