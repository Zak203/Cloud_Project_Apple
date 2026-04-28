Home Climate Companion
Un assistant maison qui comprend le contexte intérieur + extérieur pour aider l’utilisateur à prendre de meilleures décisions au quotidien : s’habiller, aérer, surveiller l’humidité, voir quelles pièces sont utilisées, et retrouver l’historique à distance.

Scénario Principal
Imagine une personne qui vit à Genève et part souvent vite le matin.

Le M5Stack est posé dans la maison. Il mesure la température, l’humidité et la présence dans plusieurs pièces : Salon, Chambre, Cuisine, Bureau, Balcon. En parallèle, il récupère la météo extérieure et les prévisions via OpenWeatherMap.

Le matin, quand un mouvement est détecté dans le salon, le système peut dire :

“Bonjour. Il fait 21 degrés dans le salon, l’humidité est correcte. Dehors il fait 12 degrés et il risque de pleuvoir cet après-midi, prends un parapluie.”

Sur le dashboard web, l’utilisateur peut ensuite consulter à distance :

quelle pièce est la plus confortable
si l’humidité est trop basse ou trop haute
quand il y a eu du mouvement
comment l’intérieur réagit à la météo extérieure
l’historique par pièce
L’idée n’est donc pas juste “afficher des données”, mais répondre à une question simple :

Est-ce que ma maison est confortable, saine et adaptée à la météo du jour ?

Structure Pour Ton Interface Web
Au lieu d’un dashboard plat avec des graphes, organise Streamlit comme une vraie app utile :

Today At Home

Température intérieure actuelle
Humidité actuelle
Dernier mouvement détecté
Météo extérieure actuelle
Petit verdict : “Comfortable”, “Too dry”, “Room inactive”, “Rain expected”
Room Comfort

Comparaison Salon / Chambre / Cuisine / Bureau / Balcon
Score de confort par pièce
La meilleure pièce du moment : “Best room right now: Salon”
Presence Timeline

Historique des mouvements
Permet de montrer que le capteur PIR n’est pas inutile : il donne du contexte d’activité humaine
Humidity Watch

Graphe humidité par pièce
Alertes si < 40%
Message humain : “Bedroom humidity was below comfort level for 3 hours”
Indoor vs Outdoor

Température intérieure vs extérieure
Ça donne du sens cloud/analytics : voir si la maison garde bien la chaleur ou suit trop la météo
AI Voice Assistant

Section qui explique les questions possibles :
“What was the humidity yesterday?”
“Was there movement in the living room?”
“Should I take an umbrella today?”
Pitch Vidéo
Tu peux faire une vidéo en 5 actes.

Acte 1: Problème
“Weather apps tell us what happens outside, but they ignore where we actually live: inside our homes.”

Acte 2: Solution
“We built Home Climate Companion: an IoT system that combines indoor sensors, outdoor weather, cloud storage, and voice AI.”

Acte 3: Démo M5Stack
Montre :

navigation entre les pièces
température/humidité intérieure
météo extérieure
forecast
page WiFi
page vocal IA
détection mouvement
Acte 4: Démo Dashboard
Montre :

historique BigQuery
choix de pièce
courbes
alertes humidité
mouvement dans le temps
météo extérieure stockée
Acte 5: Valeur
“This is not just a weather monitor. It is a small home assistant that connects weather, comfort and human activity.”

Phrase De Présentation Forte
Tu peux utiliser ça :

Our project transforms a simple weather station into a contextual home assistant. Instead of only showing temperature, it combines indoor comfort, outdoor forecasts, room activity and voice interaction to help people understand what is happening in their home and what actions they should take.

Point Important
Attention : le sujet demande explicitement un capteur de qualité d’air. Si vous ne l’avez vraiment pas intégré, ne faites pas semblant dans la vidéo. Mais pour la note, c’est un risque. Le mieux serait soit de récupérer le capteur, soit d’adapter proprement le dashboard pour ne pas afficher eCO₂/TVOC comme si c’était réel.

Pour ton projet actuel, le storytelling le plus solide est : confort intérieur + présence + météo extérieure + assistant vocal + historique cloud.





