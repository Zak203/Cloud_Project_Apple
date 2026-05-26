<div align="center">

# 🏠 Home Climate Companion — *Maison Vivante*

**Un assistant domotique intelligent qui combine capteurs intérieurs, météo extérieure, cloud analytics et IA vocale pour transformer une simple station météo en un compagnon de vie quotidien.**

[![Live App](https://img.shields.io/badge/🌐_Live_App-myhome.powerthink.ch-0d9488?style=for-the-badge)](https://myhome.powerthink.ch/)
[![Video](https://img.shields.io/badge/🎬_Video-YouTube-red?style=for-the-badge)](https://www.youtube.com/watch?v=XXXXXXX)

---

*Projet Cloud Computing — HEC Lausanne / UNIL*

**Zakaria Charouite** · **Lucas Menoni**

</div>

---

## 📋 Table des matières

- [🎯 Le problème](#-le-problème)
- [💡 Notre solution](#-notre-solution)
- [🏗️ Architecture](#️-architecture)
- [📂 Structure du repo](#-structure-du-repo)
- [🔧 Technologies utilisées](#-technologies-utilisées)
- [🚀 Déploiement](#-déploiement)
  - [Prérequis](#prérequis)
  - [1. Backend — Cloud Run](#1-backend--cloud-run)
  - [2. Frontend — Streamlit](#2-frontend--streamlit)
  - [3. M5Stack — MicroPython](#3-m5stack--micropython)
- [📊 Base de données BigQuery](#-base-de-données-bigquery)
- [🤖 Assistant IA](#-assistant-ia)
- [🎬 Vidéo de présentation](#-vidéo-de-présentation)
- [👥 Contributions individuelles](#-contributions-individuelles)
- [📄 Licence](#-licence)

---

## 🎯 Le problème

> *"Les applications météo nous disent ce qui se passe dehors, mais ignorent complètement l'endroit où nous vivons réellement : l'intérieur de notre maison."*

Une personne qui vit à Genève et qui part vite le matin n'a aucun moyen simple de savoir :
- Si sa maison est confortable et saine
- Quelle pièce aérer en priorité
- S'il faut prendre un parapluie
- Comment l'intérieur réagit aux conditions extérieures

---

## 💡 Notre solution

**Home Climate Companion** transforme un M5Stack Core2 équipé de capteurs en un véritable assistant maison contextuel.

### Scénario type

Le matin, quand un mouvement est détecté dans le salon, le système peut dire :

> *"Bonjour. Il fait 21 degrés dans le salon, l'humidité est correcte. Dehors il fait 12 degrés et il risque de pleuvoir cet après-midi, prends un parapluie."*

### Fonctionnalités clés

| Fonctionnalité | Description |
|:--|:--|
| 🌡️ **Monitoring multi-pièces** | Température, humidité, TVOC, eCO₂ dans 5 pièces (Salon, Chambre, Cuisine, Bureau, Balcon) |
| 🚶 **Détection de présence** | Capteur PIR pour l'activité humaine avec annonces vocales automatiques |
| 🌤️ **Météo extérieure** | Données temps réel + prévisions 3 jours via OpenWeatherMap |
| ☁️ **Cloud Analytics** | Stockage dans BigQuery avec historique complet et requêtes analytiques |
| 🗣️ **Assistant vocal IA** | Pipeline STT → Gemini → TTS directement sur le M5Stack |
| 💬 **Chatbot web IA** | Assistant ChatGPT connecté à BigQuery sur le dashboard Streamlit |
| 📊 **Dashboard web** | Interface Streamlit moderne avec visualisations temps réel et historiques |
| 🔔 **Alertes intelligentes** | Notifications automatiques CO₂ élevé, humidité basse, pluie prévue |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                        UTILISATEUR                                   │
│   🌐 Dashboard Web (Streamlit)     🔊 M5Stack Core2 (écran + voix)  │
└─────────────┬──────────────────────────────────┬─────────────────────┘
              │                                  │
              │  HTTPS                           │  HTTPS
              ▼                                  ▼
┌─────────────────────────┐    ┌────────────────────────────────────────┐
│  VPS Infomaniak         │    │         Google Cloud Run               │
│  (myhome.powerthink.ch) │    │                                        │
│  Zakaria Charouite      │    │  ┌──────────────┐  ┌───────────────┐   │
│   ┌─────────────────┐   │    │  │weather-service│  │ weather-voice │   │
│   │  app.py         │   │    │  │ (data ingest) │  │ (STT)        │   │
│   │  data_service   │   │    │  └──────────────┘  └───────────────┘   │
│   │  chat_service   │   │    │  ┌──────────────┐  ┌───────────────┐   │
│   │  (OpenAI GPT)   │   │    │  │ weather-ask  │  │ weather-resp  │   │
│   └────────┬────────┘   │    │  │ (Gemini LLM) │  │ (TTS)        │   │
│            │            │    │  └──────────────┘  └───────────────┘   │
└────────────┼────────────┘    └────────────────┬───────────────────────┘
             │                                  │
             ▼                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     Google BigQuery                                   │
│                                                                      │
│   📋 indoor_readings          📋 weather_readings                     │
│   (temp, humidity, tvoc,      (outdoor_temp, weather_main,           │
│    eco2, motion, room)         forecast_day_1/2/3, location)         │
└──────────────────────────────────────────────────────────────────────┘
              ▲
              │
┌─────────────┴──────────────────────────────┐
│         M5Stack Core2 (MicroPython)         │
│                                             │
│   🌡️ ENV III (temp + humidité)              │
│   🚶 PIR (mouvement)                        │
│   🎤 Microphone intégré                     │
│   🔊 Speaker intégré                        │
│   📡 WiFi (multi-réseau auto)               │
└─────────────────────────────────────────────┘
```

### Pipeline vocal (M5Stack)

```
🎤 Enregistrement WAV (7s)
        │
        ▼
☁️ Cloud Run: weather-voice (Google Speech-to-Text)
        │
        ▼ transcription
☁️ Cloud Run: weather-ask (Gemini 2.5 Flash → SQL → BigQuery → réponse)
        │
        ▼ réponse texte
☁️ Cloud Run: weather-resp (Google Text-to-Speech)
        │
        ▼ audio WAV
🔊 Lecture sur le speaker M5Stack
```

---

## 📂 Structure du repo

```
Cloud_Project_Apple/
│
├── 📁 M5stack/                    # Code embarqué MicroPython
│   ├── main.py                    # Programme principal M5Stack (~1800 lignes)
│   └── weather_assets_resized/    # Assets météo (icônes PNG embarquées)
│
├── 📁 backend/                    # Microservices Cloud Run
│   ├── wheather-service.py        # Ingestion données capteurs → BigQuery
│   ├── wheater-ask.py             # Pipeline question → Gemini SQL → BigQuery → réponse
│   ├── wheater-voice.py           # Speech-to-Text (Google Cloud Speech)
│   ├── wheater-resp.py            # Text-to-Speech (Google Cloud TTS)
│   ├── deploy.sh                  # Script de déploiement Cloud Run
│   └── requirements.txt           # Dépendances Python backend
│
├── 📁 Streamlit/                  # Dashboard web
│   ├── app.py                     # Application Streamlit principale (~7000 lignes)
│   ├── data_service.py            # Couche d'accès BigQuery
│   ├── chat_service.py            # Chatbot IA (OpenAI GPT → SQL → BigQuery)
│   ├── audio_endpoint.py          # Endpoint audio pour le dashboard
│   ├── requirements.txt           # Dépendances Python frontend
│   ├── assets/                    # Assets visuels (plan maison, etc.)
│   └── .streamlit/                # Configuration Streamlit (secrets exclus)
│
├── .gitignore                     # Exclusion des secrets, venv, etc.
└── readme.md                      # Ce fichier
```

---

## 🔧 Technologies utilisées

### Cloud & Backend

| Technologie | Rôle |
|:--|:--|
| **Google Cloud Run** | Hébergement des 4 microservices backend (serverless) |
| **VPS Infomaniak** | Hébergement de l'application web Streamlit (VPS de Zakaria Charouite) |
| **Google BigQuery** | Data warehouse — stockage et analytics des données capteurs + météo |
| **Google Cloud Speech-to-Text** | Transcription vocale depuis le M5Stack |
| **Google Cloud Text-to-Speech** | Synthèse vocale des réponses IA |
| **Google Gemini 2.5 Flash** | Génération SQL intelligente à partir de questions naturelles |
| **OpenWeatherMap API** | Données météo temps réel et prévisions 3 jours |
| **Functions Framework** | Framework HTTP pour les Cloud Functions déployées sur Cloud Run |

### Frontend

| Technologie | Rôle |
|:--|:--|
| **Streamlit** | Framework du dashboard web interactif |
| **Plotly** | Visualisations avancées (courbes, heatmaps, timelines) |
| **OpenAI GPT-4.1-mini** | Chatbot IA du dashboard web connecté à BigQuery |
| **CSS custom** | Design glassmorphism, animations, thème teal moderne |

### IoT / Embarqué

| Technologie | Rôle |
|:--|:--|
| **M5Stack Core2** | Microcontrôleur avec écran tactile, speaker et micro |
| **MicroPython (UIFlow)** | Langage de programmation embarqué |
| **ENV III Unit** | Capteur température + humidité (Port A) |
| **PIR Unit** | Capteur de mouvement infrarouge (Port B) |
| **Imprimante 3D** | Support physique custom pour le M5Stack |

---

## 🚀 Déploiement

### Prérequis

- Un compte **Google Cloud** avec un projet configuré
- **gcloud CLI** installé et authentifié
- **Python 3.10+**
- Un **M5Stack Core2** avec les capteurs ENV III et PIR
- Une clé API **OpenWeatherMap** (gratuite)
- Une clé API **OpenAI** (pour le chatbot web)

### 1. Backend — Cloud Run

Les 4 microservices sont déployés sur Google Cloud Run via le script `deploy.sh`.

```bash
cd backend

# Déployer un service spécifique
./deploy.sh voice      # Speech-to-Text
./deploy.sh ask        # Question → Gemini → BigQuery → Réponse
./deploy.sh resp       # Text-to-Speech
./deploy.sh weather    # Ingestion données capteurs/météo

# Ou déployer tous les services d'un coup
./deploy.sh all
```

Le script :
1. Copie le fichier Python source dans un dossier temporaire
2. Génère un `Procfile` pour le buildpack
3. Déploie sur Cloud Run (région `europe-west6`, 512 Mi RAM)

> ⚠️ **Variables à configurer** dans les fichiers backend :
> - `PROJECT_ID` : votre ID projet GCP
> - `DATASET_ID` : nom du dataset BigQuery
> - `API_KEY` : clé d'authentification pour les endpoints (à définir comme variable d'environnement en production)

### 2. Frontend — Streamlit

```bash
# Depuis la racine du projet
python -m venv .venv
source .venv/bin/activate
pip install -r Streamlit/requirements.txt

# Lancement local
streamlit run Streamlit/app.py
```

#### Configuration des secrets

Créer le fichier `Streamlit/.streamlit/secrets.toml` :

```toml
bq_dataset = "weather_monitor"

[gcp_service_account]
project_id = "votre-projet-gcp"
type = "service_account"
private_key_id = "..."
private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
client_email = "..."
client_id = "..."
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"

# Chatbot IA (optionnel)
openai_api_key = "sk-..."
openai_model = "gpt-4.1-mini"
```

> 🔒 **Ne jamais commiter ce fichier !** Il est exclu via `.gitignore`.

#### Déploiement sur VPS Infomaniak

L'application web est hébergée sur un **VPS Infomaniak** appartenant à **Zakaria Charouite**, accessible à l'adresse [myhome.powerthink.ch](https://myhome.powerthink.ch/).

1. Se connecter au VPS Infomaniak via SSH
2. Cloner le repo et installer les dépendances
3. Configurer les secrets dans `Streamlit/.streamlit/secrets.toml`
4. Lancer l'application avec `streamlit run Streamlit/app.py --server.port 8501`
5. Configurer un reverse proxy (Nginx) pour servir l'app sur le domaine `myhome.powerthink.ch` avec HTTPS

### 3. M5Stack — MicroPython

1. Flasher le M5Stack Core2 avec le firmware **UIFlow** (v1.x)
2. Ouvrir [flow.m5stack.com](https://flow.m5stack.com) et connecter le device
3. Uploader `M5stack/main.py` sur le device
4. Configurer les paramètres WiFi et API dans le code :

```python
# Réseaux WiFi (dans main.py)
WIFI_NETWORKS = [
    ('Votre_SSID_1', 'mot_de_passe_1'),
    ('Votre_SSID_2', 'mot_de_passe_2'),
]

# API OpenWeatherMap
OW_API_KEY = 'votre_cle_openweathermap'

# Endpoints Cloud Run (remplacer par vos URLs)
CLOUD_HOST = 'weather-service-XXXXX.europe-west6.run.app'
VOICE_HOST = 'weather-voice-XXXXX.europe-west6.run.app'
ASK_HOST   = 'weather-ask-XXXXX.europe-west6.run.app'
RESP_HOST  = 'weather-resp-XXXXX.europe-west6.run.app'
```

5. Connecter les capteurs :
   - **ENV III** → Port A
   - **PIR** → Port B
6. Redémarrer le M5Stack — il se connecte automatiquement au WiFi et commence à envoyer des données

---

## 📊 Base de données BigQuery

Le dataset `weather_monitor` contient deux tables :

### `indoor_readings`

| Colonne | Type | Description |
|:--|:--|:--|
| `event_time` | TIMESTAMP | Horodatage de la mesure |
| `room` | STRING | Pièce (Salon, Chambre, Cuisine, Bureau, Balcon) |
| `indoor_temp` | FLOAT | Température intérieure (°C) |
| `indoor_humidity` | FLOAT | Humidité relative (%) |
| `tvoc` | INTEGER | Composés organiques volatils (ppb) |
| `eco2` | INTEGER | CO₂ équivalent (ppm) |
| `motion_detected` | BOOLEAN | Mouvement détecté par le PIR |

### `weather_readings`

| Colonne | Type | Description |
|:--|:--|:--|
| `event_time` | TIMESTAMP | Horodatage |
| `location` | STRING | Ville (Geneva) |
| `outdoor_temp` | FLOAT | Température extérieure (°C) |
| `weather_main` | STRING | Condition principale (Clear, Clouds, Rain…) |
| `weather_desc` | STRING | Description détaillée |
| `forecast_day_1` | STRING | Prévision J+1 |
| `forecast_day_2` | STRING | Prévision J+2 |
| `forecast_day_3` | STRING | Prévision J+3 |

---

## 🤖 Assistant IA

Le projet intègre **deux assistants IA** complémentaires :

### 1. Assistant vocal (M5Stack)

- **STT** : Google Cloud Speech-to-Text avec vocabulaire métier boosté (pièces, capteurs, météo)
- **LLM** : Gemini 2.5 Flash génère une requête SQL sécurisée, l'exécute sur BigQuery, puis formule une réponse vocale courte
- **TTS** : Google Cloud Text-to-Speech (voix `fr-FR-Standard-C`)
- Exemples de questions vocales :
  - *"Quelle est la température dans le salon ?"*
  - *"Est-ce qu'il y a eu du mouvement dans la chambre ?"*
  - *"Est-ce que je dois prendre un parapluie demain ?"*

### 2. Chatbot web (Dashboard Streamlit)

- **LLM** : OpenAI GPT-4.1-mini
- Connecté à BigQuery en lecture seule (requêtes `SELECT` uniquement, avec validation et sandboxing)
- Exemples de questions textuelles :
  - *"Quelle pièce était la plus humide hier ?"*
  - *"Quelle pièce dois-je aérer en priorité ?"*
  - *"Compare la température intérieure et extérieure cette semaine"*

---

## 🎬 Vidéo de présentation

📹 **Lien YouTube** : [https://www.youtube.com/watch?v=XXXXXXX](https://www.youtube.com/watch?v=XXXXXXX)

> *Remplacer par le lien définitif de la vidéo.*

La vidéo présente :
1. **Le problème** — Les apps météo ignorent l'intérieur de nos maisons
2. **La solution** — Home Climate Companion : IoT + Cloud + IA vocale
3. **Démo M5Stack** — Navigation multi-pièces, capteurs, météo, assistant vocal
4. **Démo Dashboard** — Historique BigQuery, confort par pièce, alertes, chatbot IA
5. **La valeur** — Un petit assistant maison qui connecte météo, confort et activité humaine

---

## 👥 Contributions individuelles

### Zakaria Charouite

| Domaine | Détail |
|:--|:--|
| ☁️ **Backend Cloud** | Développement des 4 microservices Cloud Run (ingestion, STT, LLM/SQL, TTS) |
| 🗄️ **Infrastructure Cloud** | Configuration GCP : BigQuery (schéma, tables), Cloud Run (déploiement, permissions), APIs |
| 🌐 **Hébergement web** | Hébergement de l'app Streamlit sur son VPS Infomaniak personnel (myhome.powerthink.ch) |
| 🔧 **Script de déploiement** | `deploy.sh` — automatisation du build et déploiement Cloud Run |
| 🤖 **Pipeline IA vocal** | Intégration Gemini 2.5 Flash pour la génération SQL sécurisée + pipeline vocal complet |
| 📊 **Frontend (partiel)** | Contributions au dashboard Streamlit : data service, intégration BigQuery, chatbot IA |
| 🔌 **Code M5Stack** | Développement du firmware MicroPython (capteurs, envoi cloud, interface, voice pipeline) |

### Lucas Menoni

| Domaine | Détail |
|:--|:--|
| 🎨 **Frontend Streamlit** | Design et développement de l'interface web complète (UI/UX, CSS glassmorphism, animations, visualisations Plotly) |
| 💡 **Conception du projet** | Idéation du concept, définition des scénarios d'usage et du storytelling |
| 🖨️ **Support 3D** | Conception et impression 3D du support physique pour le M5Stack |
| 🎬 **Vidéo** | Réalisation, tournage et montage de la vidéo de présentation YouTube |
| 📐 **Design des pages** | Architecture des sections du dashboard : Today At Home, Room Comfort, Presence Timeline, etc. |

---

## 🔗 Liens

| Ressource | URL |
|:--|:--|
| 🌐 Application live | [myhome.powerthink.ch](https://myhome.powerthink.ch/) — hébergée sur VPS Infomaniak (Zakaria Charouite) |
| 🎬 Vidéo YouTube | [Lien vidéo](https://www.youtube.com/watch?v=XXXXXXX) |
| 📦 Repository GitHub | [github.com/Zak203/project-weather-app](https://github.com/Zak203/project-weather-app.git) |

---

## 📄 Licence

Projet académique — HEC Lausanne / UNIL — Cloud Computing 2025.

---

<div align="center">

*"This is not just a weather monitor. It is a small home assistant that connects weather, comfort and human activity."*

**⌂ Home Climate Companion** — Fait avec ❤️ à Lausanne

</div>
