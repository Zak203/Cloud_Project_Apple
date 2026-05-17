# Maison Vivante

Dashboard Streamlit du projet M5Stack. L’objectif n’est pas d’afficher des métriques sans contexte, mais de répondre à une question simple : **est-ce que la maison est confortable aujourd’hui ?**

L’interface met en scène les données BigQuery comme une vraie application web :

| Section | Rôle |
|---|---|
| Vue d’ensemble | Température, humidité, présence et météo actuelle |
| Diagnostic | Recommandation lisible à partir des seuils de confort |
| Confort par pièce | Classement Salon, Chambre, Cuisine, Bureau, Balcon |
| Historique intérieur | Courbes température/humidité et timeline de mouvement |
| Intérieur contre extérieur | Comparaison entre maison et météo de Genève |
| Prévisions | Vrais jours calendaires basés sur la date courante |
| Assistant | Chat IA connecté à BigQuery pour questions et recommandations |

## Données BigQuery

### `indoor_readings`

| Colonne | Utilisation |
|---|---|
| `event_time` | historique et fraîcheur des mesures |
| `room` | filtre par pièce et classement confort |
| `indoor_temp` | température intérieure |
| `indoor_humidity` | humidité et alertes sous 40 % |
| `motion_detected` | présence et activité humaine |
| `tvoc`, `eco2` | affichés seulement si le capteur air quality envoie de vraies valeurs |

### `weather_readings`

| Colonne | Utilisation |
|---|---|
| `event_time` | historique météo |
| `location` | ville affichée |
| `outdoor_temp` | météo extérieure et comparaison indoor/outdoor |
| `weather_main`, `weather_desc` | scène météo animée |
| `forecast_day_1/2/3` | cartes prévisions |

## Lancement local

```bash
cd Cloud_Project_Apple
python -m venv .venv
source .venv/bin/activate
pip install -r Streamlit/requirements.txt
streamlit run Streamlit/app.py
```

## Configuration

Utiliser Streamlit secrets ou Google ADC pour BigQuery :

```toml
bq_dataset = "weather_monitor"

[gcp_service_account]
project_id = "cloud-weather-monitor-project"
# autres champs du service account
```

Ne jamais commit les clés Google Cloud, mots de passe WiFi ou secrets API.

## Chatbot IA

Le bouton flottant en bas à droite ouvre un assistant ChatGPT connecté à BigQuery.
Il génère uniquement des requêtes `SELECT` sur les tables du projet, les exécute,
puis reformule la réponse en français.

Ajouter une clé OpenAI dans `.streamlit/secrets.toml` ou en variable d'environnement :

```toml
openai_api_key = "sk-..."
openai_model = "gpt-4.1-mini"
```

Exemples de questions :

- Quelle pièce était la plus humide hier ?
- Est-ce qu'il y a eu du mouvement dans le salon aujourd'hui ?
- Quelle pièce dois-je aérer en priorité ?
- Est-ce que je dois prendre un parapluie demain ?
