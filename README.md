# AlloArtisan Backend

Backend MVP pour AlloArtisan — Transforme les appels manqués en SMS intelligents.

## Architecture

```
Vapi (agent vocal) → Webhook POST → Ce backend → Claude Haiku (analyse) → Twilio SMS → Artisan
```

## Déploiement sur Railway (10 minutes)

### Étape 1 — Créer un repo GitHub

1. Va sur https://github.com/new
2. Nom du repo : `alloartisan-backend`
3. Laisse en privé
4. Crée le repo
5. Upload les 3 fichiers : `main.py`, `requirements.txt`, `Procfile`

### Étape 2 — Déployer sur Railway

1. Va sur https://railway.app et connecte-toi avec GitHub
2. Clique **New Project → Deploy from GitHub repo**
3. Sélectionne `alloartisan-backend`
4. Railway va détecter Python et déployer automatiquement

### Étape 3 — Configurer les variables d'environnement

Dans Railway, va dans ton service → **Variables** → ajoute :

```
ANTHROPIC_API_KEY=sk-ant-...
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_PHONE_NUMBER=+33...
ARTISAN_PHONE_NUMBER=+336...
```

### Étape 4 — Générer l'URL publique

Dans Railway → ton service → **Settings → Networking → Generate Domain**

Tu obtiens une URL du type : `https://alloartisan-backend-production.up.railway.app`

Teste avec : `https://TON-URL.up.railway.app/health`
Tu dois voir : `{"status": "ok", "service": "alloartisan"}`

### Étape 5 — Connecter Vapi

1. Va dans Vapi → ton assistant → **Advanced**
2. Dans **Server URL**, colle : `https://TON-URL.up.railway.app/webhook/vapi`
3. Save

### Étape 6 — Tester le flow complet

1. Appelle ton numéro Vapi/Twilio
2. Joue le client : "Bonjour, j'ai claqué ma porte, je suis bloqué au 12 rue de la Paix à Lyon"
3. Raccroche
4. Attends 10-15 secondes
5. Tu dois recevoir un SMS sur le numéro de l'artisan

## Fichiers

- `main.py` — Le backend complet (1 route webhook + 1 route health)
- `requirements.txt` — Les dépendances Python
- `Procfile` — Config de démarrage pour Railway
- `.env.example` — Template des variables d'environnement

## Coût par appel

| Poste | Coût |
|---|---|
| Vapi (conversation ~1min) | ~$0.15 |
| Claude Haiku (analyse) | ~$0.01 |
| Twilio SMS | ~€0.07 |
| **Total** | **~€0.20/appel** |
