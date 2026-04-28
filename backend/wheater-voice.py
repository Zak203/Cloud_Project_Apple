import json
import base64
import struct
import functions_framework
from google.cloud import speech

API_KEY    = "weather123"
stt_client = speech.SpeechClient()

def json_response(payload, status=200):
    return (
        json.dumps(payload),
        status,
        {"Content-Type": "application/json"},
    )

def read_wav_sample_rate(audio_bytes):
    """
    Lit le sample rate depuis le header WAV.
    Header WAV : bytes 24-27 = sample rate (little-endian uint32)
    Fallback à 8000 si le header est invalide.
    """
    try:
        if len(audio_bytes) >= 28 and audio_bytes[:4] == b'RIFF':
            sample_rate = struct.unpack_from('<I', audio_bytes, 24)[0]
            if 8000 <= sample_rate <= 48000:
                return sample_rate
    except Exception:
        pass
    return 8000   # fallback M5Stack default

@functions_framework.http
def voice_stt(request):
    api_key = request.headers.get("x-api-key")
    if api_key != API_KEY:
        return json_response({"ok": False, "error": "unauthorized"}, 401)

    if request.method != "POST":
        return json_response({"ok": False, "error": "method not allowed"}, 405)

    body = request.get_json(silent=True)
    if not body or "audio_base64" not in body:
        return json_response({"ok": False, "error": "missing audio_base64"}, 400)

    try:
        # 1. Décoder le base64 → bytes WAV
        audio_bytes = base64.b64decode(body["audio_base64"])

        # 2. Lire le sample rate depuis le header WAV
        sample_rate   = read_wav_sample_rate(audio_bytes)
        language_code = body.get("language_code", "fr-FR")

        print(f"Audio size: {len(audio_bytes)} bytes, sample rate: {sample_rate}Hz")

        # 3. Vocabulaire métier — booste fortement la reconnaissance
        #    des mots récurrents du projet (capteurs, pièces, météo)
        speech_context = speech.SpeechContext(
            phrases=[
                # Pièces
                "salon", "chambre", "cuisine", "bureau",
                # Capteurs / mesures
                "température", "humidité", "CO2", "eCO2",
                "TVOC", "composés organiques volatils",
                "mouvement", "détecté", "capteur",
                # Météo
                "météo", "prévision", "extérieur", "intérieur",
                "ensoleillé", "nuageux", "pluvieux", "pluie",
                "Genève", "degrés", "pourcent",
                # Verbes / formules courantes
                "quelle est", "quel est", "donne-moi", "affiche",
                "dans le", "dans la", "actuellement", "maintenant",
            ],
            boost=18.0,   # 0–20 ; 18 = forte priorité sans masquer le reste
        )

        # 4. Appel Google STT avec config optimale
        audio  = speech.RecognitionAudio(content=audio_bytes)
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=sample_rate,
            audio_channel_count=1,
            language_code=language_code,
            enable_automatic_punctuation=True,
            # latest_short = optimisé commandes courtes (< 15s)
            # bien meilleur que latest_long pour notre cas d'usage
            model="latest_short",
            use_enhanced=True,
            speech_contexts=[speech_context],
            # Force Google à renvoyer un seul segment continu plutôt que
            # de découper sur les micro-pauses → évite les phrases tronquées
            enable_separate_recognition_per_channel=False,
        )

        response = stt_client.recognize(config=config, audio=audio)

        # 5. Extraire la transcription COMPLÈTE
        #    BUG FIX : Google découpe l'audio en plusieurs `results` quand
        #    il détecte des pauses. L'ancien code prenait results[0] →
        #    perdait toute la suite de la phrase. On concatène TOUS les
        #    segments pour obtenir la phrase entière.
        if not response.results:
            return json_response({
                "ok"        : True,
                "transcript": "",
                "confidence": 0.0,
                "note"      : "no speech detected"
            }, 200)

        parts       = []
        confidences = []
        for result in response.results:
            if not result.alternatives:
                continue
            alt = result.alternatives[0]
            if alt.transcript:
                parts.append(alt.transcript.strip())
            if alt.confidence:
                confidences.append(alt.confidence)

        transcript = " ".join(parts).strip()
        confidence = round(sum(confidences) / len(confidences), 2) if confidences else 0.0

        print(f"STT result ({len(response.results)} segments): '{transcript}' (confidence: {confidence})")

        return json_response({
            "ok"         : True,
            "transcript" : transcript,
            "confidence" : confidence,
            "sample_rate": sample_rate,
            "segments"   : len(response.results),
        }, 200)

    except Exception as e:
        print(f"STT error: {e}")
        return json_response({"ok": False, "error": str(e)}, 500)