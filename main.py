"""
AlloArtisan Backend — MVP
Reçoit les webhooks Vapi, analyse avec Claude, envoie un SMS à l'artisan.
"""

import os
import json
import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import anthropic
from twilio.rest import Client as TwilioClient

# --- Config ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("alloartisan")

app = FastAPI(title="AlloArtisan Backend", version="0.1.0")

# --- Clients API ---
claude_client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

_twilio_sid = os.environ.get("TWILIO_ACCOUNT_SID")
_twilio_token = os.environ.get("TWILIO_AUTH_TOKEN")
if _twilio_sid and _twilio_token:
    twilio_client = TwilioClient(_twilio_sid, _twilio_token)
else:
    twilio_client = None
    logger.warning("⚠️  TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN manquants — SMS désactivé")

TWILIO_PHONE_NUMBER = os.environ.get("TWILIO_PHONE_NUMBER")  # Le numéro FR qui envoie le SMS
ARTISAN_PHONE_NUMBER = os.environ.get("ARTISAN_PHONE_NUMBER")  # Le 06 de l'artisan


# --- Prompt Claude pour l'analyse ---
ANALYSIS_PROMPT = """Tu es un assistant qui analyse les transcriptions d'appels téléphoniques pour des artisans.

À partir de la transcription suivante, extrais les informations structurées en JSON.

RÈGLES :
- Si une information n'est pas mentionnée, mets null
- L'urgence est "high" si le client est bloqué/en danger/situation critique
- L'urgence est "medium" si c'est un problème actif mais pas critique (fuite légère, panne)
- L'urgence est "low" si c'est un devis, un entretien, une demande d'info
- Estime la valeur de la prestation en euros selon le type de problème
- Le résumé doit être en 1 phrase maximum, clair et direct

Réponds UNIQUEMENT avec le JSON, rien d'autre. Pas de markdown, pas de backticks.

TRANSCRIPTION :
{transcription}

FORMAT JSON ATTENDU :
{{
  "client_name": "string ou null",
  "client_phone": "string ou null",
  "address": "string ou null",
  "problem": "description courte du problème",
  "urgency": "high | medium | low",
  "prestation": "type de prestation",
  "estimated_value": "fourchette en euros",
  "summary": "résumé en 1 phrase"
}}"""


# --- Formater le SMS selon l'urgence ---
def format_sms(data: dict, caller_phone: str) -> str:
    urgency = data.get("urgency", "medium")

    if urgency == "high":
        header = "🔴 URGENT"
    elif urgency == "medium":
        header = "🟡 À RAPPELER"
    else:
        header = "🟢 PAS URGENT"

    name = data.get("client_name") or "Inconnu"
    problem = data.get("problem") or "Non précisé"
    address = data.get("address") or "Non précisée"
    phone = data.get("client_phone") or caller_phone or "Non récupéré"
    prestation = data.get("prestation") or ""
    value = data.get("estimated_value") or ""

    sms = f"""{header}

{name}
{problem}
{address}

📞 {phone}"""

    if prestation and value:
        sms += f"\n\n→ {prestation} (~{value})"
    elif prestation:
        sms += f"\n\n→ {prestation}"

    return sms


# --- Routes ---

@app.get("/health")
async def health():
    return {"status": "ok", "service": "alloartisan"}


@app.post("/webhook/vapi")
async def vapi_webhook(request: Request):
    """
    Reçoit le webhook de Vapi à la fin de chaque appel.
    Analyse la transcription avec Claude et envoie un SMS à l'artisan.
    """
    try:
        payload = await request.json()
        logger.info(f"Webhook reçu: {json.dumps(payload, indent=2)[:500]}")

        # --- Extraire les données du payload Vapi ---
        message = payload.get("message", {})
        message_type = message.get("type", "")

        # Vapi envoie plusieurs types de webhooks, on ne traite que "end-of-call-report"
        if message_type != "end-of-call-report":
            logger.info(f"Type de message ignoré: {message_type}")
            return JSONResponse(content={"status": "ignored", "type": message_type})

        # Récupérer la transcription
        transcript = message.get("transcript", "")
        if not transcript:
            logger.warning("Pas de transcription dans le webhook")
            return JSONResponse(content={"status": "error", "detail": "no transcript"})

        # Récupérer le numéro du client
        caller_phone = message.get("customer", {}).get("number", "inconnu")

        logger.info(f"Transcription reçue ({len(transcript)} chars) de {caller_phone}")

        # --- Analyser avec Claude ---
        claude_response = claude_client.messages.create(
            model="claude-haiku-4-5-20241022",
            max_tokens=500,
            messages=[
                {
                    "role": "user",
                    "content": ANALYSIS_PROMPT.format(transcription=transcript),
                }
            ],
        )

        response_text = claude_response.content[0].text
        logger.info(f"Réponse Claude: {response_text}")

        # Parser le JSON
        try:
            analysis = json.loads(response_text)
        except json.JSONDecodeError:
            # Essayer de nettoyer la réponse si Claude a ajouté du texte
            clean = response_text.strip()
            if clean.startswith("```"):
                clean = clean.split("\n", 1)[1].rsplit("```", 1)[0]
            analysis = json.loads(clean)

        logger.info(f"Analyse: {json.dumps(analysis, indent=2, ensure_ascii=False)}")

        # --- Formater et envoyer le SMS ---
        sms_body = format_sms(analysis, caller_phone)
        logger.info(f"SMS à envoyer:\n{sms_body}")

        sms_sid = None
        if twilio_client and TWILIO_PHONE_NUMBER and ARTISAN_PHONE_NUMBER:
            sms = twilio_client.messages.create(
                body=sms_body,
                from_=TWILIO_PHONE_NUMBER,
                to=ARTISAN_PHONE_NUMBER,
            )
            sms_sid = sms.sid
            logger.info(f"SMS envoyé! SID: {sms.sid}")
        else:
            logger.warning("⚠️  Twilio non configuré — SMS non envoyé")

        return JSONResponse(content={
            "status": "success",
            "analysis": analysis,
            "sms_sid": sms_sid,
        })

    except Exception as e:
        logger.error(f"Erreur: {str(e)}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"status": "error", "detail": str(e)},
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
