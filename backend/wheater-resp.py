import functions_framework
from google.cloud import texttospeech

API_KEY = "weather123"
tts_client = texttospeech.TextToSpeechClient()

@functions_framework.http
def resp(request):
    api_key = request.headers.get("x-api-key")
    if api_key != API_KEY:
        return ("unauthorized", 401, {"Content-Type": "text/plain"})

    body = request.get_json(silent=True)
    if not body or not body.get("answer"):
        return ("missing answer", 400, {"Content-Type": "text/plain"})

    answer = body["answer"]

    # Tronquer à 100 caractères max pour garder un fichier léger
    # Le LLM doit déjà envoyer des phrases courtes, c'est un filet de sécurité
    if len(answer) > 100:
        answer = answer[:100]

    synthesis_input = texttospeech.SynthesisInput(text=answer)

    voice = texttospeech.VoiceSelectionParams(
        language_code="fr-FR",
        name="fr-FR-Standard-C"
    )

    audio_config = texttospeech.AudioConfig(
        audio_encoding=texttospeech.AudioEncoding.LINEAR16,
        sample_rate_hertz=16000,  # qualité gardée
        speaking_rate=1.1,        # légèrement plus vite = fichier plus court
        volume_gain_db=3.0        # volume boosté pour le speaker M5Stack
    )

    response = tts_client.synthesize_speech(
        input=synthesis_input,
        voice=voice,
        audio_config=audio_config,
    )

    return (
        response.audio_content,
        200,
        {
            "Content-Type": "audio/wav",
            "Content-Length": str(len(response.audio_content)),
        }
    )