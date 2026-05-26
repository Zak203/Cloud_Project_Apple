<div align="center">

# 🏠 Home Climate Companion

**An intelligent home assistant that combines indoor sensors, outdoor weather data, cloud analytics, and voice AI to transform a simple weather station into a daily life companion.**

[![Live App](https://img.shields.io/badge/🌐_Live_App-myhome.powerthink.ch-0d9488?style=for-the-badge)](https://myhome.powerthink.ch/)
[![Video](https://img.shields.io/badge/🎬_Video-YouTube-red?style=for-the-badge)](https://youtu.be/OHyXnc3Lq3s)
[![GitHub](https://img.shields.io/badge/📦_GitHub-Repository-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Zak203/project-weather-app.git)

---

*Cloud Computing Project — HEC Lausanne / UNIL*

**Zakaria Charouite** · **Lucas Menoni**

</div>

---

## 📋 Table of Contents

- [🎯 The Problem](#-the-problem)
- [💡 Our Solution](#-our-solution)
- [🏗️ Architecture](#️-architecture)
- [📂 Repository Structure](#-repository-structure)
- [🔧 Technologies Used](#-technologies-used)
- [🚀 Deployment](#-deployment)
  - [Prerequisites](#prerequisites)
  - [1. Backend — Cloud Run](#1-backend--cloud-run)
  - [2. Frontend — Streamlit](#2-frontend--streamlit)
  - [3. M5Stack — MicroPython](#3-m5stack--micropython)
- [📊 BigQuery Database](#-bigquery-database)
- [🤖 AI Assistant](#-ai-assistant)
- [🎬 Presentation Video](#-presentation-video)
- [👥 Individual Contributions](#-individual-contributions)
- [📄 License](#-license)

---

## 🎯 The Problem

> *"Weather apps tell us what's happening outside, but completely ignore the place where we actually live: the inside of our home."*

A person living in Geneva who rushes out in the morning has no simple way to know:
- Whether their home is comfortable and healthy
- Which room to ventilate first
- Whether to bring an umbrella
- How indoor conditions react to outdoor weather

---

## 💡 Our Solution

**Home Climate Companion** turns an M5Stack Core2 equipped with sensors into a truly contextual home assistant.

### Typical Scenario

In the morning, the system can tell you:

> *"Good morning. It's 21°C in the living room, humidity is fine. Outside it's 12°C and rain is expected this afternoon — take an umbrella."*

### Key Features

| Feature | Description |
|:--|:--|
| 🌡️ **Multi-room monitoring** | Temperature, humidity, TVOC, eCO₂ across 5 rooms (Living Room, Bedroom, Kitchen, Office, Balcony) |
| 🚶 **Presence detection** | PIR infrared motion sensor for human activity with automatic voice announcements |
| 🌤️ **Outdoor weather** | Real-time data + 3-day forecasts via OpenWeatherMap |
| ☁️ **Cloud Analytics** | Storage in BigQuery with full history and analytical queries |
| 🗣️ **Voice AI Assistant** | STT → Gemini → TTS pipeline directly on the M5Stack |
| 💬 **Web AI Chatbot** | ChatGPT-powered assistant connected to BigQuery on the Streamlit dashboard |
| 📊 **Web Dashboard** | Modern Streamlit interface with real-time and historical visualizations |
| 🔔 **Smart Alerts** | Automatic notifications for high CO₂, low humidity, rain forecast, etc. |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                            USER                                      │
│   🌐 Web Dashboard (Streamlit)       🔊 M5Stack Core2 (screen+voice)│
└─────────────┬──────────────────────────────────┬─────────────────────┘
              │                                  │
              │  HTTPS                           │  HTTPS
              ▼                                  ▼
┌─────────────────────────────┐    ┌────────────────────────────────────────┐
│  Infomaniak VPS             │    │         Google Cloud Run               │
│  (myhome.powerthink.ch)     │    │                                        │
│  Zakaria Charouite          │    │  ┌──────────────┐  ┌───────────────┐   │
│   ┌─────────────────┐       │    │  │weather-service│  │ weather-voice │   │
│   │  app.py          │      │    │  │ (data ingest) │  │ (STT)        │   │
│   │  data_service    │      │    │  └──────────────┘  └───────────────┘   │
│   │  chat_service    │      │    │  ┌──────────────┐  ┌───────────────┐   │
│   │  (OpenAI GPT)    │      │    │  │ weather-ask  │  │ weather-resp  │   │
│   └────────┬─────────┘      │    │  │ (Gemini LLM) │  │ (TTS)        │   │
│            │                │    │  └──────────────┘  └───────────────┘   │
└────────────┼────────────────┘    └────────────────┬───────────────────────┘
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
│   🌡️ ENV III (temp + humidity)              │
│   🌬️ TVOC / eCO₂ (air quality)             │
│   🚶 PIR (motion detection)                 │
│   🎤 Built-in microphone                    │
│   🔊 Built-in speaker                       │
│   📡 WiFi (multi-network auto)              │
└─────────────────────────────────────────────┘
```

### Voice Pipeline (M5Stack)

```
🎤 WAV Recording (7s)
        │
        ▼
☁️ Cloud Run: weather-voice (Google Speech-to-Text)
        │
        ▼ transcription
☁️ Cloud Run: weather-ask (Gemini 2.5 Flash → SQL → BigQuery → response)
        │
        ▼ text response
☁️ Cloud Run: weather-resp (Google Text-to-Speech)
        │
        ▼ WAV audio
🔊 Playback on M5Stack speaker
```

---

## 📂 Repository Structure

```
Cloud_Project_Apple/
│
├── 📁 M5stack/                    # Embedded MicroPython code
│   ├── main.py                    # Main M5Stack program (~1800 lines)
│   └── weather_assets_resized/    # Weather assets (embedded PNG icons)
│
├── 📁 backend/                    # Cloud Run microservices
│   ├── wheather-service.py        # Sensor data ingestion → BigQuery
│   ├── wheater-ask.py             # Question → Gemini SQL → BigQuery → response
│   ├── wheater-voice.py           # Speech-to-Text (Google Cloud Speech)
│   ├── wheater-resp.py            # Text-to-Speech (Google Cloud TTS)
│   ├── deploy.sh                  # Cloud Run deployment script
│   └── requirements.txt           # Backend Python dependencies
│
├── 📁 Streamlit/                  # Web dashboard
│   ├── app.py                     # Main Streamlit application (~7000 lines)
│   ├── data_service.py            # BigQuery data access layer
│   ├── chat_service.py            # AI Chatbot (OpenAI GPT → SQL → BigQuery)
│   ├── audio_endpoint.py          # Audio endpoint for the dashboard
│   ├── requirements.txt           # Frontend Python dependencies
│   ├── assets/                    # Visual assets (house plan, etc.)
│   └── .streamlit/                # Streamlit configuration (secrets excluded)
│
├── .gitignore                     # Exclusion of secrets, venv, etc.
└── readme.md                      # This file
```

---

## 🔧 Technologies Used

### Cloud & Backend

| Technology | Role |
|:--|:--|
| **Google Cloud Run** | Hosting of the 4 backend microservices (serverless) |
| **Infomaniak VPS** | Hosting the Streamlit web application (Zakaria Charouite's VPS) |
| **Google BigQuery** | Data warehouse — storage and analytics for sensor + weather data |
| **Google Cloud Speech-to-Text** | Voice transcription from the M5Stack |
| **Google Cloud Text-to-Speech** | Voice synthesis for AI responses |
| **Google Gemini 2.5 Flash** | Intelligent SQL generation from natural language questions |
| **OpenWeatherMap API** | Real-time weather data and 3-day forecasts |
| **Functions Framework** | HTTP framework for Cloud Functions deployed on Cloud Run |

### Frontend

| Technology | Role |
|:--|:--|
| **Streamlit** | Interactive web dashboard framework |
| **Plotly** | Advanced visualizations (charts, heatmaps, timelines) |
| **OpenAI GPT-4.1-mini** | AI chatbot on the web dashboard connected to BigQuery |
| **Custom CSS** | Glassmorphism design, animations, modern teal theme |

### IoT / Embedded

| Technology | Role |
|:--|:--|
| **M5Stack Core2** | Microcontroller with touchscreen, speaker and microphone |
| **MicroPython (UIFlow)** | Embedded programming language |
| **ENV III Unit** | Temperature + humidity sensor (Port A) |
| **PIR Unit** | Infrared motion sensor (Port B) |
| **TVOC/eCO₂ Sensor** | Air quality monitoring (volatile organic compounds + CO₂ equivalent) |
| **3D Printer** | Custom physical stand for the M5Stack |

---

## 🚀 Deployment

### Prerequisites

- A **Google Cloud** account with a configured project
- **gcloud CLI** installed and authenticated
- **Python 3.10+**
- An **M5Stack Core2** with ENV III, PIR, and TVOC/eCO₂ sensors
- An **OpenWeatherMap** API key (free)
- An **OpenAI** API key (for the web chatbot)

### 1. Backend — Cloud Run

The 4 microservices are deployed to Google Cloud Run via the `deploy.sh` script.

```bash
cd backend

# Deploy a specific service
./deploy.sh voice      # Speech-to-Text
./deploy.sh ask        # Question → Gemini → BigQuery → Response
./deploy.sh resp       # Text-to-Speech
./deploy.sh weather    # Sensor/weather data ingestion

# Or deploy all services at once
./deploy.sh all
```

The script:
1. Copies the Python source file into a temporary folder
2. Generates a `Procfile` for the buildpack
3. Deploys to Cloud Run (region `europe-west6`, 512 Mi RAM)

> ⚠️ **Variables to configure** in the backend files:
> - `PROJECT_ID`: your GCP project ID
> - `DATASET_ID`: BigQuery dataset name
> - `API_KEY`: authentication key for the endpoints (set as an environment variable in production)

### 2. Frontend — Streamlit

```bash
# From the project root
python -m venv .venv
source .venv/bin/activate
pip install -r Streamlit/requirements.txt

# Local launch
streamlit run Streamlit/app.py
```

#### Secrets Configuration

Create the file `Streamlit/.streamlit/secrets.toml`:

```toml
bq_dataset = "weather_monitor"

[gcp_service_account]
project_id = "your-gcp-project"
type = "service_account"
private_key_id = "..."
private_key = "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"
client_email = "..."
client_id = "..."
auth_uri = "https://accounts.google.com/o/oauth2/auth"
token_uri = "https://oauth2.googleapis.com/token"

# AI Chatbot (optional)
openai_api_key = "sk-..."
openai_model = "gpt-4.1-mini"
```

> 🔒 **Never commit this file!** It is excluded via `.gitignore`.

#### Deployment on Infomaniak VPS

The web application is hosted on an **Infomaniak VPS** owned by **Zakaria Charouite**, accessible at [myhome.powerthink.ch](https://myhome.powerthink.ch/).

1. Connect to the Infomaniak VPS via SSH
2. Clone the repo and install dependencies
3. Configure secrets in `Streamlit/.streamlit/secrets.toml`
4. Launch the application with `streamlit run Streamlit/app.py --server.port 8501`
5. Configure a reverse proxy (Nginx) to serve the app on the domain `myhome.powerthink.ch` with HTTPS

### 3. M5Stack — MicroPython

1. Flash the M5Stack Core2 with the **UIFlow** firmware (v1.x)
2. Open [flow.m5stack.com](https://flow.m5stack.com) and connect the device
3. Upload `M5stack/main.py` to the device
4. Configure WiFi and API settings in the code:

```python
# WiFi networks (in main.py)
WIFI_NETWORKS = [
    ('Your_SSID_1', 'password_1'),
    ('Your_SSID_2', 'password_2'),
]

# OpenWeatherMap API
OW_API_KEY = 'your_openweathermap_key'

# Cloud Run endpoints (replace with your URLs)
CLOUD_HOST = 'weather-service-XXXXX.europe-west6.run.app'
VOICE_HOST = 'weather-voice-XXXXX.europe-west6.run.app'
ASK_HOST   = 'weather-ask-XXXXX.europe-west6.run.app'
RESP_HOST  = 'weather-resp-XXXXX.europe-west6.run.app'
```

5. Restart the M5Stack — it automatically connects to WiFi and starts sending data

---

## 📊 BigQuery Database

The `weather_monitor` dataset contains two tables:

### `indoor_readings`

| Column | Type | Description |
|:--|:--|:--|
| `event_time` | TIMESTAMP | Measurement timestamp |
| `room` | STRING | Room (Living Room, Bedroom, Kitchen, Office, Balcony) |
| `indoor_temp` | FLOAT | Indoor temperature (°C) |
| `indoor_humidity` | FLOAT | Relative humidity (%) |
| `tvoc` | INTEGER | Total volatile organic compounds (ppb) |
| `eco2` | INTEGER | CO₂ equivalent (ppm) |
| `motion_detected` | BOOLEAN | Motion detected by PIR sensor |

### `weather_readings`

| Column | Type | Description |
|:--|:--|:--|
| `event_time` | TIMESTAMP | Timestamp |
| `location` | STRING | City (Geneva) |
| `outdoor_temp` | FLOAT | Outdoor temperature (°C) |
| `weather_main` | STRING | Main condition (Clear, Clouds, Rain…) |
| `weather_desc` | STRING | Detailed description |
| `forecast_day_1` | STRING | Day+1 forecast |
| `forecast_day_2` | STRING | Day+2 forecast |
| `forecast_day_3` | STRING | Day+3 forecast |

---

## 🤖 AI Assistant

The project integrates **two complementary AI assistants**:

### 1. Voice Assistant (M5Stack)

- **STT**: Google Cloud Speech-to-Text with boosted domain vocabulary (rooms, sensors, weather)
- **LLM**: Gemini 2.5 Flash generates a secure SQL query, executes it on BigQuery, then formulates a short spoken response
- **TTS**: Google Cloud Text-to-Speech (voice `fr-FR-Standard-C`)
- Example voice questions:
  - *"What's the temperature in the living room?"*
  - *"Was there any motion in the bedroom?"*
  - *"Should I bring an umbrella tomorrow?"*
  - *"Which room has the highest CO₂ right now?"*

### 2. Web Chatbot (Streamlit Dashboard)

- **LLM**: OpenAI GPT-4.1-mini
- Connected to BigQuery in read-only mode (`SELECT` queries only, with validation and sandboxing)
- Example text questions:
  - *"Which room was the most humid yesterday?"*
  - *"Which room should I ventilate first?"*
  - *"Compare indoor and outdoor temperature this week"*

---

## 🎬 Presentation Video

📹 **YouTube Link**: [https://youtu.be/OHyXnc3Lq3s](https://youtu.be/OHyXnc3Lq3s)

The video presents:
1. **The Problem** — Weather apps ignore the inside of our homes
2. **The Solution** — Home Climate Companion: IoT + Cloud + Voice AI
3. **M5Stack Demo** — Multi-room navigation, sensors, weather, voice assistant
4. **Dashboard Demo** — BigQuery history, room comfort, alerts, AI chatbot
5. **The Value** — A small home assistant that connects weather, comfort and human activity

---

## 👥 Individual Contributions

### Zakaria Charouite

| Area | Details |
|:--|:--|
| ☁️ **Cloud Backend** | Development of the 4 Cloud Run microservices (ingestion, STT, LLM/SQL, TTS) |
| 🗄️ **Cloud Infrastructure** | GCP configuration: BigQuery (schema, tables), Cloud Run (deployment, permissions), APIs |
| 🌐 **Web Hosting** | Hosting the Streamlit app on his personal Infomaniak VPS (myhome.powerthink.ch) |
| 🔧 **Deployment Script** | `deploy.sh` — automated Cloud Run build and deployment |
| 🤖 **Voice AI Pipeline** | Gemini 2.5 Flash integration for secure SQL generation + full voice pipeline |
| 📊 **Frontend (partial)** | Contributions to the Streamlit dashboard: data service, BigQuery integration, AI chatbot |
| 🔌 **M5Stack Code** | MicroPython firmware development (sensors, cloud upload, interface, voice pipeline) |

### Lucas Menoni

| Area | Details |
|:--|:--|
| 🎨 **Streamlit Frontend** | Design and development of the complete web interface (UI/UX, CSS glassmorphism, animations, Plotly visualizations) |
| 💡 **Project Conception** | Ideation of the concept, definition of use cases and storytelling |
| 🖨️ **3D Stand** | Design and 3D printing of the physical stand for the M5Stack |
| 🎬 **Video** | Production, filming and editing of the YouTube presentation video |
| 📐 **Page Design** | Architecture of the dashboard sections: Today At Home, Room Comfort, Presence Timeline, etc. |

---

## 🔗 Links

| Resource | URL |
|:--|:--|
| 🌐 Live Application | [myhome.powerthink.ch](https://myhome.powerthink.ch/) — hosted on Infomaniak VPS (Zakaria Charouite) |
| 🎬 YouTube Video | [Watch the video](https://youtu.be/OHyXnc3Lq3s) |
| 📦 GitHub Repository | [github.com/Zak203/project-weather-app](https://github.com/Zak203/project-weather-app.git) |

---

## 📄 License

Academic project — HEC Lausanne / UNIL — Cloud Computing 2025.

---

<div align="center">

*"This is not just a weather monitor. It is a small home assistant that connects weather, comfort and human activity."*

**⌂ Home Climate Companion** — Made with ❤️ in Lausanne

</div>
