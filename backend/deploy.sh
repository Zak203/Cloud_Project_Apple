#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  Deploy script — Cloud Run (buildpacks + functions-framework)
#  Usage : ./deploy.sh <service>
#  où <service> ∈ { voice | ask | resp | weather | all }
# ─────────────────────────────────────────────────────────────
set -eo pipefail

REGION="europe-west6"
PROJECT="cloud-weather-monitor-project"

resolve() {
  case "$1" in
    voice)   SRC="wheater-voice.py";    ENTRY="voice_stt";       NAME="weather-voice"   ;;
    ask)     SRC="wheater-ask.py";      ENTRY="weather_ask";     NAME="weather-ask"     ;;
    resp)    SRC="wheater-resp.py";     ENTRY="resp";            NAME="weather-resp"    ;;
    weather) SRC="wheather-service.py"; ENTRY="weather_ingest";  NAME="weather-service" ;;
    *) echo "❌ Service inconnu : $1"; echo "Choix : voice | ask | resp | weather | all"; exit 1 ;;
  esac
}

deploy_one() {
  resolve "$1"

  if [ ! -f "$SRC" ]; then
    echo "❌ Fichier introuvable : $SRC"
    return 1
  fi

  echo "──────────────────────────────────────────────"
  echo "🚀 Déploiement : $NAME  ($SRC → $ENTRY)"
  echo "──────────────────────────────────────────────"

  TMP="$(mktemp -d)"
  cp "$SRC" "$TMP/main.py"
  cp requirements.txt "$TMP/requirements.txt"

  # Procfile : indique au buildpack Python comment lancer le service.
  # functions-framework écoute le port $PORT fourni par Cloud Run.
  cat > "$TMP/Procfile" <<EOF
web: functions-framework --target=$ENTRY --port=\$PORT
EOF

  gcloud run deploy "$NAME" \
    --source="$TMP" \
    --region="$REGION" \
    --project="$PROJECT" \
    --allow-unauthenticated \
    --memory=512Mi \
    --timeout=60s

  rm -rf "$TMP"
  echo "✅ $NAME déployé"
  echo
}

target="${1:-}"

if [ -z "$target" ]; then
  echo "Usage : ./deploy.sh <voice|ask|resp|weather|all>"
  exit 1
fi

if [ "$target" = "all" ]; then
  for k in voice ask resp weather; do deploy_one "$k"; done
else
  deploy_one "$target"
fi
