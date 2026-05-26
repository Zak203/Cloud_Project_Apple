
from m5stack import *
from m5stack_ui import *
from uiflow import *
from MediaTrans.MicRecord import MicRecord
from m5stack import speaker

import network
import wifiCfg
import unit
import urequests
import usocket
import ussl
import time
import ntptime
import json
import os
import gc
import ubinascii

# ╔══════════════════════════════════════════════════════╗
# ║                    WIFI AUTO                         ║
# ╚══════════════════════════════════════════════════════╝
from m5stack import btnA
time.sleep_ms(1500)
if btnA.isPressed():
    raise SystemExit   # maintenir A au boot = rester dans UIFlow

# Liste des réseaux (ordre = priorité)
WIFI_NETWORKS = [
    ('Sunrise_2.4GHz_8E1A20', '7tgH1w4EZy3q'),
    ('Zakaria',               '12345678'),
    ('iot-unil',              '4u6uch4hpY9pJ2f9'),
    ('Sunrise_Wi-Fi_3643669', 'vm2wyLwyncg9')
]

_wlan = network.WLAN(network.STA_IF)
try:    _wlan.active(True)
except: pass

def _wifi_try_connect(ssid, password, timeout_s=8):
    """Tente une connexion ; True si OK avant timeout."""
    global current_ssid
    try:    wifiCfg.doConnect(ssid, password)
    except: pass
    for _ in range(timeout_s * 2):
        try:
            if _wlan.isconnected():
                current_ssid = ssid
                return True
        except: pass
        time.sleep_ms(500)
    return False

# ╔══════════════════════════════════════════════════════╗
# ║                    CONFIGURATION                     ║
# ╚══════════════════════════════════════════════════════╝
OW_API_KEY    = '225b371ea357af5179adf9b196eb4be6'
LAT           = '46.2044'
LON           = '6.1432'

# Cloud Run — données capteurs
CLOUD_HOST    = 'weather-service-622761578105.europe-west6.run.app'
CLOUD_PORT    = 443
CLOUD_API_KEY = 'weather123'

# Cloud Run — voice pipeline
VOICE_HOST    = 'weather-voice-622761578105.europe-west6.run.app'
ASK_HOST      = 'weather-ask-622761578105.europe-west6.run.app'
RESP_HOST     = 'weather-resp-622761578105.europe-west6.run.app'

VOICE_FILE      = '/flash/voice.wav'
RESP_FILE_FLASH = '/flash/res/resp.wav'
RECORD_SECONDS  = 7

ROOMS = ['Salon', 'Chambre', 'Cuisine', 'Bureau', 'Balcon']

FREQ_OPTS = [
    ('30s',  30000),
    ('1min', 60000),
    ('5min', 300000),
    ('10m',  600000),
    ('30m',  1800000),
    ('1h',   3600000),
]

freq_indoor_idx  = 4   # 30m par défaut
freq_weather_idx = 4   # 30m par défaut
freq_fetch_idx   = 4   # 30m par défaut

# ╔══════════════════════════════════════════════════════╗
# ║                     PALETTE                          ║
# ╚══════════════════════════════════════════════════════╝
# LIGHT THEME — inspiré écran LCD techno line
C_BG     = 0xF5F5F0    # fond off-white (papier)
C_BAR    = 0xEBEBE6    # bar légèrement teintée
C_CARD   = 0xFFFFFF    # carte blanche pure
C_CARD2  = 0xE0F2F0    # carte highlight (teal pâle)
C_ACCENT = 0x0F766E    # accent teal foncé (titres)
C_ACCENT2= 0xCDEAE6    # accent doux (highlight bg)
C_HI     = 0x0A0A0A    # texte LCD style (presque noir)
C_PRI    = 0x1A2128    # texte primaire (encre)
C_MUT    = 0x6F7B83    # texte secondaire
C_DIM    = 0xB0BAC0    # texte/ligne très faible
C_OK     = 0x16824C    # vert
C_WARN   = 0xC97913    # ambre
C_ERR    = 0xC24135    # rouge
C_SEP    = 0xD8D8D2    # séparateur (gris pâle)

# ╔══════════════════════════════════════════════════════╗
# ║                      STATE                           ║
# ╚══════════════════════════════════════════════════════╝
PAGE_HOME     = 0
PAGE_INDOOR   = 1
PAGE_FORECAST = 2
PAGE_CLOUD    = 3
PAGE_SETTINGS = 4
PAGE_VOICE    = 5
PAGE_WIFI_SEL = 6
TOTAL_PAGES   = 7
NAV_PAGES     = [PAGE_HOME, PAGE_INDOOR, PAGE_FORECAST, PAGE_CLOUD,
                 PAGE_VOICE, PAGE_SETTINGS, PAGE_WIFI_SEL]

current_page = PAGE_HOME
prev_page    = PAGE_HOME
room_idx     = 0
settings_sel = 0
wifi_sel_idx = 0

wifi_ok         = False
current_ssid    = ''                # SSID du réseau connecté
cloud_status    = 'En attente'
_anim_frame     = 0                 # frame animation icône météo (0 ou 1)
t_anim          = 0
last_cloud_send = '--:--:--'
last_api_time   = '--:--:--'
time_valid      = False
last_indoor_send = '--:--:--'

outdoor_temp = '--'
weather_main = '--'
weather_desc = '--'
forecast_1 = forecast_2 = forecast_3 = '--'

indoor_temp = indoor_hum = tvoc_val = eco2_val = '--'
motion_on = False
last_sent_temp = last_sent_hum = last_sent_tvoc = last_sent_eco2 = '--'
last_sent_motion = '--'

t_clock = t_iread = t_wifi = t_wfetch = t_isend = t_wsend = t_ntp = 0

# ── ALARME CO2 ───────────────────────────────────────
ALARM_ECO2_THRESHOLD = 1200      # ppm — seuil d'alerte chambre
ALARM_COOLDOWN_MS    = 5 * 60 * 1000   # 5 min entre 2 alarmes
_alarm_last_ts       = -ALARM_COOLDOWN_MS
_alarm_audio_ready   = False     # le WAV a-t-il déjà été synthétisé ?
_alarm_led_on        = False     # LED rouge active si eCO2 trop haut

# ── ANNONCE MOUVEMENT ────────────────────────────────
MOTION_ANNOUNCE_COOLDOWN_MS = 30 * 60 * 1000
MOTION_AUDIO_FILE           = '/flash/res/motion.wav'
_motion_last_ts             = -MOTION_ANNOUNCE_COOLDOWN_MS

# Spinner voice
SPIN_FRAMES = ['|', '/', '-', '\\']
_spin_i = 0

# ╔══════════════════════════════════════════════════════╗
# ║                    SCREEN SETUP                      ║
# ╚══════════════════════════════════════════════════════╝
# Layout :
#   0-28    Top app bar
#   28-58   Stepper (breadcrumb visuel)
#   58-200  Contenu page
#   200-240 Bottom action bar (boutons)
screen = M5Screen()
screen.clean_screen()
screen.set_screen_bg_color(C_BG)

try:
    WEATHER_ICON_FONT = FONT_MONT_48
except:
    try:    WEATHER_ICON_FONT = FONT_MONT_26
    except: WEATHER_ICON_FONT = FONT_MONT_14

try:
    BIG_WEATHER_FONT = FONT_MONT_26
except:
    BIG_WEATHER_FONT = FONT_MONT_14

# Helper sûr (fait rien si la méthode n'existe pas dans cette version d'UIFlow)
def _set_lbg(lbl, color):
    try: lbl.set_bg_color(color)
    except: pass

# ── ASSETS METEO EMBARQUES (evite upload manuel PNG) ─────
WEATHER_ASSETS_B64 = {
    'weather_cloud.png': (
        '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',
    ),
    'weather_rain.png': (
        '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',
    ),
    'weather_sun_0.png': (
        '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',
    ),
    'weather_sun_1.png': (
        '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',
    ),
}

def _asset_exists(path):
    try:
        os.stat(path)
        return True
    except:
        return False

def _write_b64_asset(path, chunks):
    if _asset_exists(path):
        return
    f = None
    try:
        f = open(path, 'wb')
        for c in chunks:
            f.write(ubinascii.a2b_base64(c))
            gc.collect()
    except:
        pass
    finally:
        if f:
            try: f.close()
            except: pass

def _ensure_weather_assets():
    try: os.mkdir('res')
    except: pass
    for name, chunks in WEATHER_ASSETS_B64.items():
        _write_b64_asset('res/' + name, chunks)

boot_msg = M5Label('Initialisation...', x=70, y=108, color=C_MUT, font=FONT_MONT_14)

# ── HEADER (top app bar) ─────────────────────────────
h_app  = M5Label('My Home',  x=8,   y=4,  color=C_ACCENT, font=FONT_MONT_14)
h_room = M5Label('Salon',    x=92,  y=4,  color=C_PRI,    font=FONT_MONT_14)
h_time = M5Label('--:--',    x=222, y=4,  color=C_PRI,    font=FONT_MONT_14)
h_dot  = M5Label('o',        x=300, y=4,  color=C_ERR,    font=FONT_MONT_14)
h_sep  = M5Label('________________________________', x=0, y=22, color=C_SEP, font=FONT_MONT_10)

# ── STEPPER compact ──────────────────────────────────
STEP_TITLES = ['EXTER', 'INTER', 'METEO', 'CLOUD', 'VOIX', 'OPT']
step_lbls = []
_x = 8
for _i in range(6):
    _w = M5Label(STEP_TITLES[_i], x=_x, y=34, color=C_MUT, font=FONT_MONT_10)
    step_lbls.append(_w)
    _x += 50

# ── FOOTER (bottom action bar) ───────────────────────
f_sep  = M5Label('________________________________', x=0, y=202, color=C_SEP, font=FONT_MONT_10)
btn_a  = M5Label('', x=8,   y=216, color=C_MUT,    font=FONT_MONT_14)
btn_b  = M5Label('', x=120, y=216, color=C_ACCENT, font=FONT_MONT_14)
btn_c  = M5Label('', x=240, y=216, color=C_MUT,    font=FONT_MONT_14)

# ── PAGE 0 — HOME (gauche : données / droite : icône météo) ──
h0_label = M5Label('Meteo exterieure',    x=8,   y=58,  color=C_ACCENT, font=FONT_MONT_10)
h0_temp  = M5Label('--',                  x=8,   y=78,  color=C_HI,     font=FONT_MONT_14)
h0_unit  = M5Label('C',                   x=80,  y=78,  color=C_ACCENT, font=FONT_MONT_14)
h0_main  = M5Label('--',                  x=8,   y=110, color=C_PRI,    font=FONT_MONT_14)
h0_desc  = M5Label('--',                  x=8,   y=140, color=C_MUT,    font=FONT_MONT_10)
h0_date  = M5Label('--',                  x=8,   y=170, color=C_MUT,    font=FONT_MONT_14)
h0_api   = M5Label('',                    x=8,   y=190, color=C_DIM,    font=FONT_MONT_10)
# ── Icône météo grosse à droite (ASCII art avec FONT_MONT_14) ─
h0_ico1  = M5Label('', x=200, y=66,  color=C_WARN, font=BIG_WEATHER_FONT)
h0_ico2  = M5Label('', x=200, y=92,  color=C_WARN, font=BIG_WEATHER_FONT)
h0_ico3  = M5Label('', x=200, y=118, color=C_WARN, font=BIG_WEATHER_FONT)
h0_ico4  = M5Label('', x=200, y=144, color=C_WARN, font=BIG_WEATHER_FONT)
h0_ico_shadow = M5Label('', x=229, y=88, color=0x263238, font=WEATHER_ICON_FONT)
h0_ico_big    = M5Label('', x=226, y=84, color=C_WARN,   font=WEATHER_ICON_FONT)

# ── Images météo optionnelles ────────────────────────
# Les PNG sont embarqués dans ce fichier et créés dans res/ au boot.
_ensure_weather_assets()
WEATHER_ASSETS_B64 = None
gc.collect()
weather_img_a = None
weather_img_b = None
weather_img_kind = ''
try:
    weather_img_a = M5Img('res/weather_sun_0.png', x=194, y=72, parent=None)
    weather_img_b = M5Img('res/weather_sun_1.png', x=194, y=72, parent=None)
    weather_img_a.set_hidden(True)
    weather_img_b.set_hidden(True)
    weather_img_kind = 'sun'
except:
    weather_img_a = None
    weather_img_b = None
    weather_img_kind = ''

# ── PAGE 1 — INDOOR (1 ligne par mesure) ─────────────
i_temp   = M5Label('Temperature  : --',  x=8,  y=58,  color=C_PRI, font=FONT_MONT_14)
i_hum    = M5Label('Humidite     : --',  x=8,  y=82,  color=C_PRI, font=FONT_MONT_14)
i_tvoc   = M5Label('TVOC         : --',  x=8,  y=110, color=C_PRI, font=FONT_MONT_14)
i_eco2   = M5Label('eCO2         : --',  x=8,  y=134, color=C_PRI, font=FONT_MONT_14)
i_motion = M5Label('Mouvement    : --',  x=8,  y=170, color=C_MUT, font=FONT_MONT_14)

# ── PAGE 2 — FORECAST ────────────────────────────────
fc_d1 = M5Label('Demain',         x=8,   y=58,  color=C_ACCENT, font=FONT_MONT_10)
fc_v1 = M5Label('--',             x=8,   y=72,  color=C_PRI,    font=FONT_MONT_14)
fc_d2 = M5Label('Apres-demain',   x=8,   y=104, color=C_ACCENT, font=FONT_MONT_10)
fc_v2 = M5Label('--',             x=8,   y=118, color=C_PRI,    font=FONT_MONT_14)
fc_d3 = M5Label('J+3',            x=8,   y=150, color=C_ACCENT, font=FONT_MONT_10)
fc_v3 = M5Label('--',             x=8,   y=164, color=C_PRI,    font=FONT_MONT_14)
fc_api= M5Label('',               x=8,   y=190, color=C_DIM,    font=FONT_MONT_10)

# ── PAGE 3 — CLOUD ───────────────────────────────────
cl_wifi = M5Label('WiFi : --',                  x=8, y=56,  color=C_PRI, font=FONT_MONT_10)
cl_stat = M5Label('Cloud : --',                 x=8, y=72,  color=C_PRI, font=FONT_MONT_10)
cl_last = M5Label('Dernier envoi : --',         x=8, y=88,  color=C_MUT, font=FONT_MONT_10)
cl_data0= M5Label('Dernieres donnees',          x=8, y=112, color=C_ACCENT, font=FONT_MONT_10)
cl_data1= M5Label('Temp -- C   Hum -- %',       x=8, y=128, color=C_PRI, font=FONT_MONT_10)
cl_data2= M5Label('CO2 -- ppm  TVOC --',        x=8, y=144, color=C_PRI, font=FONT_MONT_10)
cl_data3= M5Label('Mouvement : --',             x=8, y=160, color=C_MUT, font=FONT_MONT_10)
cl_ni   = M5Label('Next capteurs : --',         x=8, y=178, color=C_MUT, font=FONT_MONT_10)
cl_nw   = M5Label('Next meteo    : --',         x=150,y=178, color=C_MUT, font=FONT_MONT_10)
cl_hint = M5Label('B = envoyer maintenant',     x=8, y=190, color=C_DIM, font=FONT_MONT_10)

# ── PAGE 4 — SETTINGS (3 fréquences + 1 raccourci WiFi) ──
st_l0   = M5Label('1. Envoi capteurs',  x=8,  y=58,  color=C_MUT, font=FONT_MONT_14)
st_v0   = M5Label('--',                 x=220,y=58,  color=C_ACCENT, font=FONT_MONT_14)
st_l1   = M5Label('2. Envoi meteo',     x=8,  y=88,  color=C_MUT, font=FONT_MONT_14)
st_v1   = M5Label('--',                 x=220,y=88,  color=C_ACCENT, font=FONT_MONT_14)
st_l2   = M5Label('3. Refresh meteo',   x=8,  y=118, color=C_MUT, font=FONT_MONT_14)
st_v2   = M5Label('--',                 x=220,y=118, color=C_ACCENT, font=FONT_MONT_14)
st_l3   = M5Label('4. Changer WiFi',    x=8,  y=148, color=C_MUT, font=FONT_MONT_14)
st_v3   = M5Label('>',                  x=220,y=148, color=C_ACCENT, font=FONT_MONT_14)
st_hint = M5Label('A : -   B : suivant   C : +',  x=50, y=180, color=C_MUT, font=FONT_MONT_10)

# ── PAGE 5 — VOICE ───────────────────────────────────
vc_status = M5Label('Pret a ecouter',          x=8,  y=58,  color=C_ACCENT, font=FONT_MONT_14)
vc_step   = M5Label('Appuie sur B pour parler',x=8,  y=82,  color=C_MUT,    font=FONT_MONT_10)
vc_spin   = M5Label('',                         x=295,y=82,  color=C_ACCENT, font=FONT_MONT_14)
vc_q_tag  = M5Label('',  x=8, y=104, color=C_DIM, font=FONT_MONT_10)
vc_q1     = M5Label('',  x=8, y=120, color=C_PRI, font=FONT_MONT_10)
vc_q2     = M5Label('',  x=8, y=134, color=C_PRI, font=FONT_MONT_10)
vc_r_tag  = M5Label('',  x=8, y=154, color=C_DIM, font=FONT_MONT_10)
vc_r1     = M5Label('',  x=8, y=170, color=C_OK,  font=FONT_MONT_10)
vc_r2     = M5Label('',  x=8, y=184, color=C_OK,  font=FONT_MONT_10)

# ── PAGE 6 — WIFI SELECTOR (widgets dynamiques selon WIFI_NETWORKS) ──
wf_title  = M5Label('Choix du reseau WiFi',           x=8, y=58, color=C_ACCENT, font=FONT_MONT_14)
wf_sub    = M5Label('A : haut   B : connecter   C : bas', x=8, y=80, color=C_MUT, font=FONT_MONT_10)

# Crée 1 label par réseau, espacé verticalement
wf_labels = []
_wf_y_start = 104
_wf_y_step  = 22   # serré pour caser jusqu'à ~5 réseaux dans la zone
for _wi, (_ssid, _) in enumerate(WIFI_NETWORKS):
    _wf_y = _wf_y_start + _wi * _wf_y_step
    _lbl = M5Label('  ' + str(_wi + 1) + '. ' + _ssid[:28],
                   x=8, y=_wf_y, color=C_PRI, font=FONT_MONT_14)
    wf_labels.append(_lbl)

# Status en bas, placé après le dernier réseau
_wf_status_y = min(220, _wf_y_start + len(WIFI_NETWORKS) * _wf_y_step + 6)
wf_status = M5Label('', x=8, y=_wf_status_y, color=C_MUT, font=FONT_MONT_10)

# ── GROUPES PAR PAGE ─────────────────────────────────
PAGES = [
    [h0_label, h0_temp, h0_unit, h0_main, h0_desc, h0_date, h0_api,
     h0_ico1, h0_ico2, h0_ico3, h0_ico4, h0_ico_shadow, h0_ico_big],           # HOME
    [i_temp, i_hum, i_tvoc, i_eco2, i_motion],                                # INDOOR
    [fc_d1, fc_v1, fc_d2, fc_v2, fc_d3, fc_v3, fc_api],                       # FORECAST
    [cl_wifi, cl_stat, cl_last, cl_data0, cl_data1, cl_data2, cl_data3,
     cl_ni, cl_nw, cl_hint],                                                  # CLOUD
    [st_l0, st_v0, st_l1, st_v1, st_l2, st_v2, st_l3, st_v3, st_hint],        # SETTINGS
    [vc_status, vc_step, vc_spin, vc_q_tag, vc_q1, vc_q2, vc_r_tag, vc_r1, vc_r2],  # VOICE
    [wf_title, wf_sub, wf_status] + wf_labels,                                # WIFI (dynamic)
]

BTN_MAP = {
    PAGE_HOME:     ('< prev', 'ROOM',    'next >'),
    PAGE_INDOOR:   ('< prev', 'ROOM',    'next >'),
    PAGE_FORECAST: ('< prev', 'REFRESH', 'next >'),
    PAGE_CLOUD:    ('< prev', 'SEND',    'next >'),
    PAGE_SETTINGS: ('-',      'NEXT',    '+'),
    PAGE_VOICE:    ('< prev', 'PARLER',  'next >'),
    PAGE_WIFI_SEL: ('^',      'CONNECT', 'v'),
}

for _pg in PAGES:
    for _w in _pg:
        _w.set_hidden(True)

# ╔══════════════════════════════════════════════════════╗
# ║                     SENSORS                          ║
# ╚══════════════════════════════════════════════════════╝
env3 = None; pir = None; gas = None
try:    env3 = unit.get(unit.ENV3, unit.PORTA)
except: pass
try:    pir  = unit.get(unit.PIR,  unit.PORTB)
except: pass

# ── TVOC / eCO2 ──────────────────────────────────────
# /!\ Sur M5Stack Core2, NE JAMAIS toggler le pin 17 manuellement :
#     il pilote l'ampli interne (speaker), un set OUTPUT plante le firmware
#     (Guru Meditation Error / LoadProhibited).
# On tente juste plusieurs fois sur PORTC puis PORTA en laissant
# au capteur SGP30 le temps de répondre (warm-up firmware).
def _init_gas():
    # Récupère le constructeur TVOC selon ce qu'expose la version d'UIFlow
    tvoc_type = None
    for attr in ('TVOC', 'TVOC_SGP30', 'SGP30'):
        if hasattr(unit, attr):
            tvoc_type = getattr(unit, attr)
            break
    if tvoc_type is None:
        return None

    for uport in (unit.PORTC, unit.PORTA):
        for _ in range(2):
            try:
                g = unit.get(tvoc_type, uport)
                if g is not None:
                    return g
            except: pass
            time.sleep_ms(200)
    return None

gas = _init_gas()

mic = MicRecord()

# ╔══════════════════════════════════════════════════════╗
# ║                 HELPERS GÉNÉRAUX                     ║
# ╚══════════════════════════════════════════════════════╝
def room():    return ROOMS[room_idx]
def now_str():
    t = time.localtime()
    return '{:02d}:{:02d}:{:02d}'.format(t[3], t[4], t[5])
def date_str():
    t = time.localtime()
    return '{:02d} / {:02d} / {}'.format(t[2], t[1], t[0])
def ms_to_str(ms):
    if ms <= 0: return '0s'
    s = int(ms / 1000)
    return '{}m{}s'.format(int(s/60), s%60) if s >= 60 else '{}s'.format(s)
def trunc(text, n=36):
    s = str(text); return s if len(s) <= n else s[:n]
def cloud_c(s):
    if 'OK' in s: return C_OK
    if any(x in s for x in ('ERR','EXC','No')): return C_ERR
    return C_WARN
def safe_close(r):
    try:
        if r: r.close()
    except: pass
def free_ram():
    gc.collect()
def boot_status(text, color=C_MUT):
    boot_msg.set_text(str(text)[:38])
    boot_msg.set_text_color(color)
def safe_remove(path):
    try:    os.remove(path)
    except: pass
def file_exists(path):
    try:    os.stat(path); return True
    except: return False
def file_size(path):
    try:    return os.stat(path)[6]
    except: return 0

# ╔══════════════════════════════════════════════════════╗
# ║             HELPERS DISPLAY VOICE                    ║
# ╚══════════════════════════════════════════════════════╝
def vc_set_status(text, color=C_PRI):
    vc_status.set_text(str(text)[:38])
    vc_status.set_text_color(color)

def vc_set_step(text):
    vc_step.set_text(str(text)[:38])

def vc_spin_tick():
    global _spin_i
    _spin_i = (_spin_i + 1) % 4
    vc_spin.set_text(SPIN_FRAMES[_spin_i])

def vc_spin_clear():
    vc_spin.set_text('')

def vc_show_question(text):
    vc_q_tag.set_text('QUESTION :')
    s = str(text)
    vc_q1.set_text(s[:38])
    vc_q2.set_text(s[38:76])

def vc_show_answer(text):
    vc_r_tag.set_text('REPONSE :')
    s = str(text)
    vc_r1.set_text(s[:38])
    vc_r2.set_text(s[38:76])

def vc_reset():
    vc_q_tag.set_text(''); vc_q1.set_text(''); vc_q2.set_text('')
    vc_r_tag.set_text(''); vc_r1.set_text(''); vc_r2.set_text('')
    vc_set_step(''); vc_spin_clear()

# ╔══════════════════════════════════════════════════════╗
# ║          HTTPS POST JSON (avec spinner voice)        ║
# ╚══════════════════════════════════════════════════════╝
def https_post_json_voice(host, port, path, payload_dict, api_key):
    body   = json.dumps(payload_dict)
    body_b = body.encode('utf-8')
    req = (
        'POST ' + path + ' HTTP/1.1\r\n'
        'Host: ' + host + '\r\n'
        'Content-Type: application/json\r\n'
        'x-api-key: ' + api_key + '\r\n'
        'Content-Length: ' + str(len(body_b)) + '\r\n'
        'Connection: close\r\n\r\n'
    ).encode('utf-8') + body_b
    s = ss = None
    try:
        addr = usocket.getaddrinfo(host, port, 0, usocket.SOCK_STREAM)[0][-1]
        s = usocket.socket(usocket.AF_INET, usocket.SOCK_STREAM)
        s.settimeout(30)
        s.connect(addr)
        ss = ussl.wrap_socket(s, server_hostname=host)
        ss.write(req)
        raw = b''
        while True:
            chunk = ss.read(512)
            if not chunk: break
            raw += chunk
            vc_spin_tick()
        first_line  = raw.split(b'\r\n')[0].decode('utf-8')
        status_code = int(first_line.split(' ')[1])
        parts       = raw.split(b'\r\n\r\n', 1)
        body_text   = parts[1].decode('utf-8') if len(parts) > 1 else ''
        return status_code, body_text
    except Exception as e:
        return None, str(e)
    finally:
        if ss:
            try: ss.close()
            except: pass
        elif s:
            try: s.close()
            except: pass

# ╔══════════════════════════════════════════════════════╗
# ║       HTTPS POST AUDIO → FILE (chunked stream)       ║
# ╚══════════════════════════════════════════════════════╝
def https_post_audio_to_file(host, port, path, payload_dict, api_key, out_file):
    body   = json.dumps(payload_dict)
    body_b = body.encode('utf-8')
    req = (
        'POST ' + path + ' HTTP/1.1\r\n'
        'Host: ' + host + '\r\n'
        'Content-Type: application/json\r\n'
        'x-api-key: ' + api_key + '\r\n'
        'Content-Length: ' + str(len(body_b)) + '\r\n'
        'Connection: close\r\n\r\n'
    ).encode('utf-8') + body_b
    s = ss = f = None
    try:
        addr = usocket.getaddrinfo(host, port, 0, usocket.SOCK_STREAM)[0][-1]
        s = usocket.socket(usocket.AF_INET, usocket.SOCK_STREAM)
        s.settimeout(30)
        s.connect(addr)
        ss = ussl.wrap_socket(s, server_hostname=host)
        ss.write(req)
        header_data = b''
        while b'\r\n\r\n' not in header_data:
            chunk = ss.read(128)
            if not chunk: break
            header_data += chunk
            vc_spin_tick()
        if b'\r\n\r\n' not in header_data:
            return False, 'Invalid HTTP response'
        header_part, body_start = header_data.split(b'\r\n\r\n', 1)
        first_line  = header_part.split(b'\r\n')[0].decode('utf-8')
        status_code = int(first_line.split(' ')[1])
        if status_code != 200:
            return False, 'HTTP ' + str(status_code)
        safe_remove(out_file)
        f = open(out_file, 'wb')
        if body_start:
            f.write(body_start)
        bw = len(body_start)
        while True:
            chunk = ss.read(512)
            if not chunk: break
            f.write(chunk)
            bw += len(chunk)
            vc_spin_tick()
        f.close(); f = None
        return True, str(bw) + 'B'
    except Exception as e:
        return False, str(e)
    finally:
        if f:
            try: f.close()
            except: pass
        if ss:
            try: ss.close()
            except: pass
        elif s:
            try: s.close()
            except: pass

# ╔══════════════════════════════════════════════════════╗
# ║       HTTPS POST WAV BASE64 (stream, RAM faible)     ║
# ╚══════════════════════════════════════════════════════╝
def https_post_wav_file_voice(host, port, path, filepath, language_code, api_key):
    sz = file_size(filepath)
    if sz <= 0:
        return None, 'empty audio file'

    prefix = b'{"audio_base64":"'
    suffix = ('","language_code":"' + language_code + '"}').encode('utf-8')
    b64_len = ((sz + 2) // 3) * 4
    content_len = len(prefix) + b64_len + len(suffix)

    req = (
        'POST ' + path + ' HTTP/1.1\r\n'
        'Host: ' + host + '\r\n'
        'Content-Type: application/json\r\n'
        'x-api-key: ' + api_key + '\r\n'
        'Content-Length: ' + str(content_len) + '\r\n'
        'Connection: close\r\n\r\n'
    ).encode('utf-8')

    s = ss = f = None
    try:
        addr = usocket.getaddrinfo(host, port, 0, usocket.SOCK_STREAM)[0][-1]
        s = usocket.socket(usocket.AF_INET, usocket.SOCK_STREAM)
        s.settimeout(45)
        s.connect(addr)
        ss = ussl.wrap_socket(s, server_hostname=host)

        ss.write(req)
        ss.write(prefix)

        f = open(filepath, 'rb')
        while True:
            chunk = f.read(384)   # 384 → 512 chars base64
            if not chunk: break
            b64 = ubinascii.b2a_base64(chunk)
            if b64 and b64[-1] == 10:
                b64 = b64[:-1]
            ss.write(b64)
            free_ram()
            vc_spin_tick()

        f.close(); f = None
        ss.write(suffix)

        raw = b''
        while True:
            chunk = ss.read(512)
            if not chunk: break
            raw += chunk
            vc_spin_tick()

        first_line  = raw.split(b'\r\n')[0].decode('utf-8')
        status_code = int(first_line.split(' ')[1])
        parts       = raw.split(b'\r\n\r\n', 1)
        body_text   = parts[1].decode('utf-8') if len(parts) > 1 else ''
        return status_code, body_text
    except Exception as e:
        return None, str(e)
    finally:
        if f:
            try: f.close()
            except: pass
        if ss:
            try: ss.close()
            except: pass
        elif s:
            try: s.close()
            except: pass

# ╔══════════════════════════════════════════════════════╗
# ║                   VOICE FLOW                         ║
# ╚══════════════════════════════════════════════════════╝
def voice_flow():
    try:
        vc_reset()
        free_ram()

        # Feedback immédiat
        vc_set_status('Preparez-vous...', C_WARN)
        vc_set_step('Parlez normalement, pas besoin de crier')
        wait_ms(1200)

        # Bip sonore = top depart (comme un dictaphone)
        try:    speaker.sing(1200, 1, 200)
        except: pass
        wait_ms(150)

        vc_set_status('>>> PARLEZ MAINTENANT <<<', C_ERR)
        vc_set_step('1/5  Enregistrement (' + str(RECORD_SECONDS) + 's)...')

        # 1/5 Enregistrement
        mic.record2file(RECORD_SECONDS, VOICE_FILE)

        # Bip de fin
        try:    speaker.sing(800, 1, 150)
        except: pass

        vc_set_status('Enregistrement termine', C_ACCENT)
        free_ram()

        sz = file_size(VOICE_FILE)
        if sz < 1000:
            vc_set_status('Enregistrement vide', C_ERR)
            return

        vc_set_status('Traitement en cours...', C_ACCENT)

        # 2/5 + 3/5 Envoi audio et transcription sans charger tout le WAV en RAM
        vc_set_step('2/5  Envoi audio...')
        code, body = https_post_wav_file_voice(
            VOICE_HOST, 443, '/',
            VOICE_FILE, 'fr-FR',
            CLOUD_API_KEY
        )
        free_ram()

        if code is None:
            vc_set_status('STT erreur reseau', C_ERR)
            vc_set_step(str(body)[:38])
            vc_spin_clear(); return
        if code != 200:
            vc_set_status('STT HTTP ' + str(code), C_ERR)
            vc_set_step(str(body)[:38])
            vc_spin_clear(); return

        try:
            resp_data  = json.loads(body)
            transcript = resp_data.get('transcript', '').strip()
        except Exception as e:
            vc_set_status('STT JSON ERR', C_ERR)
            vc_set_step(str(e))
            vc_spin_clear(); return

        if not transcript:
            vc_set_status('Rien entendu, reessayez', C_WARN)
            vc_set_step('Parlez plus fort et plus pres')
            vc_spin_clear(); return

        vc_show_question(transcript)

        # 4/5 LLM
        vc_set_step('4/5  Reflexion...')
        code2, body2 = https_post_json_voice(
            ASK_HOST, 443, '/',
            {'question': transcript},
            CLOUD_API_KEY
        )
        free_ram()

        if code2 is None:
            vc_set_status('LLM erreur reseau', C_ERR)
            vc_set_step(str(body2)[:38])
            vc_spin_clear(); return
        if code2 != 200:
            vc_set_status('LLM HTTP ' + str(code2), C_ERR)
            vc_set_step(str(body2)[:38])
            vc_spin_clear(); return

        try:
            answer = json.loads(body2).get('answer', '')
        except Exception as e:
            vc_set_status('LLM JSON ERR', C_ERR)
            vc_set_step(str(e))
            vc_spin_clear(); return

        if not answer:
            vc_set_status('Reponse vide', C_WARN)
            vc_spin_clear(); return

        vc_show_answer(answer)

        # 5/5 TTS
        vc_set_step('5/5  Synthese vocale...')
        ok, msg = https_post_audio_to_file(
            RESP_HOST, 443, '/',
            {'answer': answer},
            CLOUD_API_KEY,
            RESP_FILE_FLASH
        )
        free_ram()

        if not ok:
            vc_set_status('TTS ERR', C_ERR)
            vc_set_step(msg)
            vc_spin_clear(); return

        # Lecture
        vc_set_step('Lecture...')
        vc_spin_clear()
        vc_set_status('Reponse en cours...', C_OK)
        speaker.playWAV('res/resp.wav', volume=10)

        vc_set_step('')
        vc_set_status('Pret — appuie sur B', C_PRI)

    except Exception as e:
        vc_set_status('ERREUR', C_ERR)
        vc_set_step(str(e)[:38])
        vc_spin_clear()
        free_ram()

# ╔══════════════════════════════════════════════════════╗
# ║                     DISPLAY                          ║
# ╚══════════════════════════════════════════════════════╝

# Mapping des pages "navigables" (dans le stepper)
STEPPER_PAGES = [PAGE_HOME, PAGE_INDOOR, PAGE_FORECAST, PAGE_CLOUD, PAGE_VOICE, PAGE_SETTINGS]

def _set_btn_labels(p):
    a, b, c = BTN_MAP.get(p, ('<', '', '>'))
    btn_a.set_text(a)
    btn_b.set_text(b)
    btn_c.set_text(c)

def _draw_stepper():
    """Stepper textuel : page active en teal foncé, autres en gris pâle."""
    is_wifi = (current_page == PAGE_WIFI_SEL)
    for i in range(6):
        if is_wifi:
            step_lbls[i].set_hidden(True)
        else:
            step_lbls[i].set_hidden(False)
            active = (STEPPER_PAGES[i] == current_page)
            step_lbls[i].set_text_color(C_ACCENT if active else C_DIM)

def show_page():
    boot_msg.set_hidden(True)
    for pg in PAGES:
        for w in pg:
            w.set_hidden(True)
    if current_page != PAGE_HOME:
        _hide_weather_images()
    for w in PAGES[current_page]:
        w.set_hidden(False)
    _draw_stepper()
    _set_btn_labels(current_page)
    _draw_header()
    _draw_page()

def _draw_header():
    """Top bar : nom + room + heure + indicateur wifi."""
    h_room.set_text(room())
    t = time.localtime()
    h_time.set_text('{:02d}:{:02d}'.format(t[3], t[4]))
    h_dot.set_text('o')
    h_dot.set_text_color(C_OK if wifi_ok else C_ERR)

# ── Icônes météo animées (4 lignes ASCII × 2 frames) ───
# Couleur dépend du type ; un seul frame switche toutes les 500ms
WEATHER_ICONS = {
    'sun': (
        ['\\ | /', '- O -', '/ | \\', '     '],
        ['     ', '\\ O /', '- | -', '     '],
    ),
    'cloud': (
        [' ___ ', '(   )', '(___)', '     '],
        ['  ___', ' (  )', '(___)', '     '],
    ),
    'rain': (
        [' ___ ', '(   )', '(___)', ' / / '],
        [' ___ ', '(   )', '(___)', '  / /'],
    ),
    'snow': (
        [' ___ ', '(   )', '(___)', ' * * '],
        [' ___ ', '(   )', '(___)', '  * *'],
    ),
    'storm': (
        [' ___ ', '(   )', '(___)', '  /\\ '],
        [' ___ ', '(   )', '(___)', ' /\\  '],
    ),
    'mist': (
        ['~~~~~', ' ~~~ ', '~~~~~', ' ~~~ '],
        [' ~~~ ', '~~~~~', ' ~~~ ', '~~~~~'],
    ),
    'none': (
        ['     ', '  .  ', '     ', '     '],
        ['     ', '     ', '  .  ', '     '],
    ),
}

def _weather_kind(main_str):
    """Retourne (kind, couleur) selon le type de météo."""
    s = str(main_str).lower()
    if 'thunder' in s or 'orage' in s:                 return ('storm', C_WARN)
    if 'snow' in s or 'neige' in s:                    return ('snow',  C_PRI)
    if 'rain' in s or 'pluie' in s or 'drizzle' in s:  return ('rain',  C_ACCENT)
    if 'mist' in s or 'fog'  in s or 'brume' in s:     return ('mist',  C_MUT)
    if 'cloud' in s or 'nuag' in s:                    return ('cloud', C_MUT)
    if 'clear' in s or 'soleil' in s or 'sun' in s:    return ('sun',   C_WARN)
    return ('none', C_MUT)

def _weather_img_paths(kind):
    """Retourne les 2 frames image pour une météo donnée.

    Fichiers attendus dans /flash/res/ :
    weather_sun_0.png, weather_sun_1.png
    weather_cloud.png
    weather_rain.png
    """
    if kind == 'sun':
        return ('res/weather_sun_0.png', 'res/weather_sun_1.png')
    if kind == 'cloud':
        return ('res/weather_cloud.png', 'res/weather_cloud.png')
    if kind == 'rain':
        return ('res/weather_rain.png', 'res/weather_rain.png')
    return ('res/weather_cloud.png', 'res/weather_cloud.png')

def _hide_weather_images():
    if weather_img_a:
        try: weather_img_a.set_hidden(True)
        except: pass
    if weather_img_b:
        try: weather_img_b.set_hidden(True)
        except: pass

def _show_weather_image(kind):
    """Affiche les JPG météo si présents dans /flash/res, sinon False."""
    global weather_img_kind
    if not weather_img_a or not weather_img_b:
        return False
    try:
        p0, p1 = _weather_img_paths(kind)
        if weather_img_kind != kind:
            weather_img_a.set_img_src(p0)
            weather_img_b.set_img_src(p1)
            weather_img_kind = kind
        if _anim_frame % 2 == 0:
            weather_img_a.set_hidden(False)
            weather_img_b.set_hidden(True)
        else:
            weather_img_a.set_hidden(True)
            weather_img_b.set_hidden(False)
        return True
    except:
        _hide_weather_images()
        return False

def _set_ascii_weather_hidden(hidden):
    for w in (h0_ico1, h0_ico2, h0_ico3, h0_ico4):
        try: w.set_hidden(hidden)
        except: pass

def _weather_symbol(kind):
    if kind == 'sun':   return '☀'
    if kind == 'cloud': return '☁'
    if kind == 'rain':  return '☂'
    if kind == 'storm': return '⚡'
    if kind == 'snow':  return '*'
    if kind == 'mist':  return '~'
    return '☀'

def _draw_weather_icon():
    """Met à jour la grosse icône météo à droite."""
    kind, col = _weather_kind(weather_main)
    _hide_weather_images()
    try: h0_ico_shadow.set_hidden(True)
    except: pass
    try: h0_ico_big.set_hidden(True)
    except: pass
    if _show_weather_image(kind):
        _set_ascii_weather_hidden(True)
        return
    _set_ascii_weather_hidden(False)
    frame = WEATHER_ICONS.get(kind, WEATHER_ICONS['none'])[_anim_frame % 2]
    icons = (h0_ico1, h0_ico2, h0_ico3, h0_ico4)
    for i in range(4):
        icons[i].set_text(frame[i])
        icons[i].set_text_color(col)

# ── Helpers sémantiques (rating étoiles, couleur) ───
def _air_stars(tvoc, eco2):
    """Retourne 'XXXXX' avec X = ★ et reste = ☆ selon qualité air.
    5 étoiles = excellent, 1 = mauvais. None = pas de données."""
    try:
        t = int(float(tvoc)); e = int(float(eco2))
    except:
        return '- - - - -'
    score = 5
    if t > 100  or e > 600:  score = 4
    if t > 220  or e > 800:  score = 3
    if t > 440  or e > 1200: score = 2
    if t > 660  or e > 1500: score = 1
    return '*' * score + '.' * (5 - score)

def _air_color(tvoc, eco2):
    try:
        t = int(float(tvoc)); e = int(float(eco2))
    except: return C_MUT
    if t > 660 or e > 1500: return C_ERR
    if t > 220 or e > 800:  return C_WARN
    return C_OK

def _draw_page():
    p = current_page

    if p == PAGE_HOME:
        h0_label.set_text('Meteo exterieure')
        h0_temp.set_text(str(outdoor_temp))
        h0_main.set_text(str(weather_main))
        h0_desc.set_text(trunc(str(weather_desc), 28))
        h0_date.set_text(date_str())
        h0_api.set_text('MAJ : ' + last_api_time)
        _draw_weather_icon()

    elif p == PAGE_INDOOR:
        i_temp.set_text('Temperature  : ' + str(indoor_temp) + ' C')
        i_hum.set_text('Humidite     : ' + str(indoor_hum) + ' %')
        # TVOC / eCO2 avec couleur sémantique
        i_tvoc.set_text('TVOC         : ' + str(tvoc_val) + ' ppb')
        i_eco2.set_text('eCO2         : ' + str(eco2_val) + ' ppm')
        air_col = _air_color(tvoc_val, eco2_val)
        i_tvoc.set_text_color(air_col)
        i_eco2.set_text_color(air_col)
        if motion_on:
            i_motion.set_text('Mouvement    : detecte')
            i_motion.set_text_color(C_WARN)
        else:
            i_motion.set_text('Mouvement    : aucun')
            i_motion.set_text_color(C_MUT)

    elif p == PAGE_FORECAST:
        fc_v1.set_text(str(forecast_1))
        fc_v2.set_text(str(forecast_2))
        fc_v3.set_text(str(forecast_3))
        fc_api.set_text('MAJ : ' + last_api_time)

    elif p == PAGE_CLOUD:
        if wifi_ok:
            ssid_show = current_ssid[:22] if current_ssid else 'connecte'
            cl_wifi.set_text('WiFi : ' + ssid_show)
            cl_wifi.set_text_color(C_OK)
        else:
            cl_wifi.set_text('WiFi : hors ligne')
            cl_wifi.set_text_color(C_ERR)
        cl_stat.set_text('Cloud : ' + cloud_status)
        cl_stat.set_text_color(cloud_c(cloud_status))
        cl_last.set_text('Dernier capteurs : ' + last_indoor_send)
        cl_data1.set_text('Temp ' + str(last_sent_temp) + ' C   Hum ' + str(last_sent_hum) + ' %')
        cl_data2.set_text('CO2 ' + str(last_sent_eco2) + ' ppm  TVOC ' + str(last_sent_tvoc))
        cl_data2.set_text_color(_air_color(last_sent_tvoc, last_sent_eco2))
        cl_data3.set_text('Mouvement envoye : ' + str(last_sent_motion))
        cl_data3.set_text_color(C_WARN if last_sent_motion == 'detecte' else C_MUT)
        now_ms = time.ticks_ms()
        ri = ms_to_str(FREQ_OPTS[freq_indoor_idx][1]  - time.ticks_diff(now_ms, t_isend))
        rw = ms_to_str(FREQ_OPTS[freq_weather_idx][1] - time.ticks_diff(now_ms, t_wsend))
        cl_ni.set_text('Next capteurs : ' + ri)
        cl_nw.set_text('Meteo : ' + rw)

    elif p == PAGE_SETTINGS:
        _draw_settings()

    elif p == PAGE_VOICE:
        pass

    elif p == PAGE_WIFI_SEL:
        _draw_wifi_sel()

def _draw_wifi_sel():
    # Utilise la liste dynamique wf_labels (fonctionne avec N réseaux)
    labels = wf_labels
    n = min(len(WIFI_NETWORKS), len(labels))
    for i in range(n):
        active = (wifi_sel_idx == i)
        # Préfixe ">" si actif, sinon espace
        prefix = '> ' if active else '  '
        labels[i].set_text(prefix + str(i+1) + '. ' + WIFI_NETWORKS[i][0][:26])
        labels[i].set_text_color(C_ACCENT if active else C_MUT)

def _wifi_sel_connect():
    """Connexion à un WiFi sélectionné avec compte à rebours DYNAMIQUE.
    Timeout total 4s — sort dès que connecté (souvent < 2s)."""
    global wifi_ok, current_page
    if wifi_sel_idx >= len(WIFI_NETWORKS):
        return
    ssid, pw = WIFI_NETWORKS[wifi_sel_idx]

    # Lance la connexion
    try:    wifiCfg.doConnect(ssid, pw)
    except: pass

    # Boucle countdown 4 → 1 (mise à jour visuelle chaque seconde)
    connected = False
    for sec_left in range(4, 0, -1):
        wf_status.set_text('Connexion ' + ssid[:16] + '... ' + str(sec_left) + 's')
        wf_status.set_text_color(C_WARN)
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < 1000:
            try:
                if _wlan.isconnected():
                    connected = True
                    break
            except: pass
            time.sleep_ms(200)
        if connected:
            break

    if connected:
        wifi_ok = True
        wf_status.set_text('Connecte ! ' + ssid[:20])
        wf_status.set_text_color(C_OK)
        try:    sync_ntp()
        except: pass
        wait_ms(600)
        current_page = prev_page if prev_page != PAGE_WIFI_SEL else PAGE_HOME
        show_page()
    else:
        wf_status.set_text('Echec ' + ssid[:18] + '. A/C : autre, B : retenter.')
        wf_status.set_text_color(C_ERR)

def _draw_settings():
    labs = [st_l0, st_l1, st_l2, st_l3]
    vals = [st_v0, st_v1, st_v2, st_v3]
    titles = ['1. Envoi capteurs',
              '2. Envoi meteo',
              '3. Refresh meteo',
              '4. Changer WiFi']
    for i in range(4):
        active = (settings_sel == i)
        labs[i].set_text(('> ' if active else '  ') + titles[i])
        labs[i].set_text_color(C_ACCENT if active else C_MUT)
        vals[i].set_text_color(C_HI if active else C_PRI)
    st_v0.set_text(FREQ_OPTS[freq_indoor_idx][0])
    st_v1.set_text(FREQ_OPTS[freq_weather_idx][0])
    st_v2.set_text(FREQ_OPTS[freq_fetch_idx][0])
    st_v3.set_text('ouvrir >')
    if settings_sel == 3:
        st_hint.set_text('B : ouvrir le selecteur WiFi')
    else:
        st_hint.set_text('A : -    B : ligne suivante    C : +')

def redraw():
    _draw_header()
    _draw_page()

def nav_page(delta):
    global current_page, prev_page
    try:
        nav_i = NAV_PAGES.index(current_page)
    except:
        nav_i = 0
    next_page = NAV_PAGES[(nav_i + delta) % len(NAV_PAGES)]
    if next_page == PAGE_SETTINGS or next_page == PAGE_WIFI_SEL:
        prev_page = current_page
    current_page = next_page
    show_page()

# ╔══════════════════════════════════════════════════════╗
# ║                   WIFI & TIME                        ║
# ╚══════════════════════════════════════════════════════╝
def check_wifi():
    global wifi_ok
    try:    wifi_ok = wifiCfg.is_connected()
    except: wifi_ok = False
    if not wifi_ok:
        try:    wifi_ok = _wlan.isconnected()
        except: pass

def _wifi_try_connect_with_countdown(ssid, password, total_s=4):
    """Connecte avec un compte à rebours DYNAMIQUE affiché à l'écran.
    Retourne dès que connecté (peut être < 1s si le WiFi est bon)."""
    try:    wifiCfg.doConnect(ssid, password)
    except: pass

    # Poll toutes les 250ms, met à jour le countdown chaque seconde
    for sec_left in range(total_s, 0, -1):
        boot_status('WiFi ' + ssid[:20] + '... ' + str(sec_left) + 's', C_WARN)
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < 1000:
            try:
                if _wlan.isconnected():
                    return True
            except: pass
            time.sleep_ms(250)
    # Dernière vérification
    try:    return _wlan.isconnected()
    except: return False


def wifi_auto_connect():
    """Tente UNIQUEMENT le 1er WiFi de la liste rapidement (4s max).
    Si ça échoue, l'utilisateur sera basculé sur la page WiFi pour choisir lui-même."""
    global wifi_ok

    # Déjà connecté (UIFlow / précédent) → on garde
    check_wifi()
    if wifi_ok:
        boot_status('WiFi deja connecte', C_OK)
        return True

    if not WIFI_NETWORKS:
        wifi_ok = False
        return False

    # Tentative rapide sur le 1er réseau seulement
    ssid, pw = WIFI_NETWORKS[0]
    if _wifi_try_connect_with_countdown(ssid, pw, total_s=4):
        wifi_ok = True
        boot_status('WiFi OK : ' + ssid[:22], C_OK)
        return True

    wifi_ok = False
    boot_status('Choisis ton WiFi (A/C/B)', C_ERR)
    return False

def sync_ntp():
    global time_valid
    try:    ntptime.client(host='pool.ntp.org', timezone=2); time_valid = True
    except:
        try:    ntptime.settime(); time_valid = True
        except: pass

# ╔══════════════════════════════════════════════════════╗
# ║                  OPENWEATHER                         ║
# ╚══════════════════════════════════════════════════════╝
def _fetch_with_retry(url, retries=2):
    """GET avec retry, GC avant, et retourne (json_dict, error_str_or_None)."""
    import gc
    last_err = 'unknown'
    for attempt in range(retries + 1):
        r = None
        try:
            gc.collect()
            r = urequests.get(url)
            status = getattr(r, 'status_code', 200)
            if status != 200:
                last_err = 'HTTP ' + str(status)
                safe_close(r)
                continue
            d = r.json()
            safe_close(r)
            return d, None
        except Exception as exc:
            last_err = type(exc).__name__ + ': ' + str(exc)[:30]
            safe_close(r)
        time.sleep_ms(400)
    return None, last_err


def fetch_weather():
    global outdoor_temp, weather_main, weather_desc, last_api_time
    url = ('http://api.openweathermap.org/data/2.5/weather?lat=' + LAT +
           '&lon=' + LON + '&appid=' + OW_API_KEY + '&units=metric&lang=fr')
    d, err = _fetch_with_retry(url)
    if err:
        outdoor_temp = '--'
        weather_main = err[:24]   # affiche l'erreur réelle (ex: "ENOMEM", "OSError")
        weather_desc = '--'
        return
    try:
        outdoor_temp  = str(round(d['main']['temp'], 1))
        weather_main  = str(d['weather'][0]['main'])
        weather_desc  = str(d['weather'][0]['description'])
        last_api_time = now_str()
    except Exception as exc:
        outdoor_temp = '--'
        weather_main = 'PARSE ' + type(exc).__name__[:12]
        weather_desc = '--'


def fetch_forecast():
    global forecast_1, forecast_2, forecast_3, last_api_time
    url = ('http://api.openweathermap.org/data/2.5/forecast?lat=' + LAT +
           '&lon=' + LON + '&appid=' + OW_API_KEY + '&units=metric&lang=fr')
    d, err = _fetch_with_retry(url)
    if err:
        forecast_1 = err[:20]
        forecast_2 = '--'
        forecast_3 = '--'
        return
    try:
        lst = d['list']
        def fmt(i): return str(int(lst[i]['main']['temp'])) + 'C  ' + lst[i]['weather'][0]['main']
        forecast_1 = fmt(8); forecast_2 = fmt(16); forecast_3 = fmt(24)
        last_api_time = now_str()
    except Exception as exc:
        forecast_1 = 'PARSE ' + type(exc).__name__[:12]
        forecast_2 = '--'
        forecast_3 = '--'

def do_weather_fetch():
    global outdoor_temp, weather_main, weather_desc, forecast_1, forecast_2, forecast_3
    if not wifi_ok:
        outdoor_temp = '--'
        weather_main = 'No WiFi'
        weather_desc = '--'
        forecast_1 = forecast_2 = forecast_3 = '--'
        redraw()
        return
    fetch_weather(); fetch_forecast(); redraw()

# ╔══════════════════════════════════════════════════════╗
# ║               CLOUD SEND (données capteurs)          ║
# ╚══════════════════════════════════════════════════════╝
def _https_post(host, path, payload):
    body = json.dumps(payload).encode('utf-8')
    req  = (
        'POST ' + path + ' HTTP/1.0\r\n'
        'Host: ' + host + '\r\n'
        'Content-Type: application/json\r\n'
        'x-api-key: ' + CLOUD_API_KEY + '\r\n'
        'Content-Length: ' + str(len(body)) + '\r\n'
        'Connection: close\r\n\r\n'
    ).encode('utf-8') + body
    s = ss = None
    try:
        addr = usocket.getaddrinfo(host, CLOUD_PORT, 0, usocket.SOCK_STREAM)[0][-1]
        s = usocket.socket(usocket.AF_INET, usocket.SOCK_STREAM)
        s.settimeout(15)
        s.connect(addr)
        ss = ussl.wrap_socket(s, server_hostname=host)
        ss.write(req)
        raw = b''
        while True:
            c = ss.read(512)
            if not c: break
            raw += c
        code  = int(raw.split(b'\r\n')[0].decode().split(' ')[1])
        parts = raw.split(b'\r\n\r\n', 1)
        body2 = parts[1].decode('utf-8') if len(parts) > 1 else ''
        return code, body2
    except Exception as e:
        return None, str(e)
    finally:
        if ss:
            try: ss.close()
            except: pass
        elif s:
            try: s.close()
            except: pass

def read_indoor():
    global indoor_temp, indoor_hum, tvoc_val, eco2_val, motion_on
    if env3:
        try:    indoor_temp = str(round(env3.temperature, 1))
        except: indoor_temp = '--'
        try:    indoor_hum  = str(round(env3.humidity, 1))
        except: indoor_hum  = '--'
    if gas:
        # API varie : .tvoc / .eco2 (TVOC unit) ou .TVOC / .eCO2 (SGP30)
        try:
            tvoc_val = str(gas.tvoc); eco2_val = str(gas.eco2)
        except:
            try:
                tvoc_val = str(gas.TVOC); eco2_val = str(gas.eCO2)
            except:
                tvoc_val = '--'; eco2_val = '--'
    if pir:
        try:    motion_on = bool(pir.state)
        except: motion_on = False

def send_indoor():
    global cloud_status, last_cloud_send, last_indoor_send
    global last_sent_temp, last_sent_hum, last_sent_tvoc, last_sent_eco2, last_sent_motion
    if not wifi_ok: cloud_status = 'No WiFi'; return False
    motion_sent = bool(motion_on)
    code, _ = _https_post(CLOUD_HOST, '/?type=indoor', {
        'room'            : room(),
        'indoor_temp'     : float(indoor_temp)  if indoor_temp != '--' else 0.0,
        'indoor_humidity' : float(indoor_hum)   if indoor_hum  != '--' else 0.0,
        'tvoc'            : int(float(tvoc_val)) if tvoc_val != '--' else 0,
        'eco2'            : int(float(eco2_val)) if eco2_val != '--' else 0,
        'motion_detected' : motion_sent,
    })
    if code == 200:
        cloud_status = 'Indoor OK'
        last_cloud_send = now_str()
        last_indoor_send = last_cloud_send
        last_sent_temp = indoor_temp
        last_sent_hum = indoor_hum
        last_sent_tvoc = tvoc_val
        last_sent_eco2 = eco2_val
        last_sent_motion = 'detecte' if motion_sent else 'aucun'
        return True
    cloud_status = 'Indoor ' + (str(code) if code else 'EXC'); return False

def send_weather():
    """Envoie la météo au cloud UNIQUEMENT si elle a vraiment été récupérée.
    Sinon on skip — évite de polluer BigQuery avec des 0.0°C bidon."""
    global cloud_status, last_cloud_send
    if not wifi_ok:
        cloud_status = 'No WiFi'
        return False
    # Skip si pas de vraie température récupérée (évite de poster 0.0)
    if outdoor_temp == '--' or outdoor_temp == '':
        cloud_status = 'Weather skip (no data)'
        return False
    try:
        temp_val = float(outdoor_temp)
    except (ValueError, TypeError):
        cloud_status = 'Weather skip (bad data)'
        return False

    code, _ = _https_post(CLOUD_HOST, '/?type=weather', {
        'location'      : 'Geneva',
        'outdoor_temp'  : temp_val,
        'weather_main'  : str(weather_main),
        'weather_desc'  : str(weather_desc),
        'forecast_day_1': str(forecast_1),
        'forecast_day_2': str(forecast_2),
        'forecast_day_3': str(forecast_3),
    })
    if code == 200:
        cloud_status = 'Weather OK'
        last_cloud_send = now_str()
        return True
    cloud_status = 'Weather ' + (str(code) if code else 'EXC')
    return False

def send_all():
    global cloud_status, last_cloud_send
    i = send_indoor(); w = send_weather()
    if i and w:   cloud_status = 'Cloud OK';    last_cloud_send = now_str()
    elif i:       cloud_status = 'Indoor only'
    elif w:       cloud_status = 'Weather only'
    else:         cloud_status = 'Cloud ERR'
    redraw()

# ╔══════════════════════════════════════════════════════╗
# ║                     BUTTONS                          ║
# ╚══════════════════════════════════════════════════════╝
def handle_buttons():
    global current_page, prev_page, room_idx, settings_sel, wifi_sel_idx
    global freq_indoor_idx, freq_weather_idx, freq_fetch_idx

    a = btnA.wasPressed()
    b = btnB.wasPressed()
    c = btnC.wasPressed()

    if not (a or b or c):
        return

    if current_page == PAGE_SETTINGS:
        if a:
            if   settings_sel == 0: freq_indoor_idx  = (freq_indoor_idx  - 1) % len(FREQ_OPTS)
            elif settings_sel == 1: freq_weather_idx = (freq_weather_idx - 1) % len(FREQ_OPTS)
            elif settings_sel == 2: freq_fetch_idx   = (freq_fetch_idx   - 1) % len(FREQ_OPTS)
            elif settings_sel == 3:
                # Sur la 4e ligne, A = sortir des settings
                settings_sel = 0
                current_page = prev_page if prev_page != PAGE_SETTINGS else PAGE_HOME
                show_page()
                return
            _draw_settings()
        elif c:
            if   settings_sel == 0: freq_indoor_idx  = (freq_indoor_idx  + 1) % len(FREQ_OPTS)
            elif settings_sel == 1: freq_weather_idx = (freq_weather_idx + 1) % len(FREQ_OPTS)
            elif settings_sel == 2: freq_fetch_idx   = (freq_fetch_idx   + 1) % len(FREQ_OPTS)
            _draw_settings()
        elif b:
            if settings_sel == 3:
                # 4e ligne : ouvrir le sélecteur WiFi
                prev_page = PAGE_SETTINGS
                settings_sel = 0
                current_page = PAGE_WIFI_SEL
                show_page()
            elif settings_sel < 3:
                settings_sel += 1
                _draw_settings()
    elif current_page == PAGE_WIFI_SEL:
        if a:
            current_page = prev_page
            show_page()
        elif c: wifi_sel_idx = (wifi_sel_idx + 1) % len(WIFI_NETWORKS); _draw_wifi_sel()
        elif b: _wifi_sel_connect()
    else:
        if a:
            nav_page(-1)
        elif c:
            nav_page(1)
        elif b:
            if   current_page == PAGE_HOME:     room_idx = (room_idx + 1) % len(ROOMS); redraw()
            elif current_page == PAGE_INDOOR:   room_idx = (room_idx + 1) % len(ROOMS); redraw()
            elif current_page == PAGE_FORECAST: do_weather_fetch()
            elif current_page == PAGE_CLOUD:    send_all()
            elif current_page == PAGE_VOICE:    voice_flow()

# ╔══════════════════════════════════════════════════════╗
# ║                    ALARME CO2                        ║
# ╚══════════════════════════════════════════════════════╝
ALARM_AUDIO_FILE = '/flash/res/alarm.wav'
ALARM_TEXT       = 'Attention. Le taux de CO2 est trop eleve dans le ' \
                   + 'salon. Veuillez ouvrir la fenetre pour aerer la piece.'

def _ensure_alarm_audio():
    """Synthétise le WAV d'alarme via Cloud TTS la 1re fois (puis cache flash)."""
    global _alarm_audio_ready
    if _alarm_audio_ready and file_exists(ALARM_AUDIO_FILE):
        return True
    if not wifi_ok:
        return False
    try:
        ok, _msg = https_post_audio_to_file(
            RESP_HOST, 443, '/',
            {'answer': ALARM_TEXT.replace('salon', room())},
            CLOUD_API_KEY,
            ALARM_AUDIO_FILE
        )
        _alarm_audio_ready = bool(ok)
        return _alarm_audio_ready
    except:
        return False

def _alarm_flash_screen(times=4):
    """Clignote l'écran en rouge pour simuler une LED d'alarme."""
    for _ in range(times):
        try:
            screen.set_screen_bg_color(0xE53935)   # rouge alarme
        except: pass
        try: speaker.sing(2200, 1, 250)
        except: pass
        wait_ms(160)
        try:
            screen.set_screen_bg_color(C_BG)
        except: pass
        wait_ms(140)

def _eco2_is_high():
    try:
        return eco2_val != '--' and int(float(eco2_val)) >= ALARM_ECO2_THRESHOLD
    except:
        return False

def _set_rgb_color(color, brightness=80):
    """Change la couleur LED RGB, si disponible sur ce firmware."""
    ok = False
    try:
        try: rgb.setBrightness(brightness)
        except: pass
        try:
            rgb.setColorAll(color)
            ok = True
        except:
            try:
                rgb.setColorFrom(0, 10, color)
                ok = True
            except:
                pass
    except:
        pass
    return ok

def _set_co2_led_red(on):
    """Allume la LED RGB en rouge si l'eCO2 est trop haut.

    Selon les firmwares UIFlow, l'objet `rgb` expose setColorAll()
    ou setColorFrom(). On tente les deux et on échoue silencieusement
    si le modèle/firmware n'expose pas de LED RGB.
    """
    global _alarm_led_on
    if _alarm_led_on == on:
        return

    color = 0xFF0000 if on else 0x000000
    if _set_rgb_color(color, 80):
        _alarm_led_on = on

def _update_co2_led():
    _set_co2_led_red(_eco2_is_high())

def _motion_announcement_text():
    temp = str(indoor_temp) if indoor_temp != '--' else 'inconnue'
    hum = str(indoor_hum) if indoor_hum != '--' else 'inconnue'
    return ('Mouvement detecte dans le ' + room() +
            '. Temperature ' + temp + ' degres. ' +
            'Humidite ' + hum + ' pourcent.')

def _trigger_motion_announcement():
    """Annonce température/humidité sur un nouveau mouvement.

    Cooldown court pour éviter de répéter en boucle si le PIR reste actif.
    """
    global _motion_last_ts
    now = time.ticks_ms()
    if time.ticks_diff(now, _motion_last_ts) < MOTION_ANNOUNCE_COOLDOWN_MS:
        return
    _motion_last_ts = now

    if _eco2_is_high():
        # Rouge CO2 prioritaire sur le vert mouvement.
        _update_co2_led()
    else:
        _set_rgb_color(0x00FF00, 70)

    if wifi_ok:
        try:
            ok, _msg = https_post_audio_to_file(
                RESP_HOST, 443, '/',
                {'answer': _motion_announcement_text()},
                CLOUD_API_KEY,
                MOTION_AUDIO_FILE
            )
            if ok:
                speaker.playWAV('res/motion.wav', volume=10)
            else:
                try: speaker.sing(1200, 1, 180)
                except: pass
        except:
            try: speaker.sing(1200, 1, 180)
            except: pass
    else:
        try: speaker.sing(1200, 1, 180)
        except: pass

    if _eco2_is_high():
        _update_co2_led()
    else:
        _set_rgb_color(0x000000, 70)

def _trigger_co2_alarm():
    """Déclenche l'alarme : flash rouge + bips + voix.
    Avec cooldown de ALARM_COOLDOWN_MS pour ne pas spammer."""
    global _alarm_last_ts
    now = time.ticks_ms()
    if time.ticks_diff(now, _alarm_last_ts) < ALARM_COOLDOWN_MS:
        return
    _alarm_last_ts = now

    # 1) Flash écran rouge + bips d'alarme aigus
    _alarm_flash_screen(times=4)

    # 2) Repaint l'UI propre
    try:    screen.set_screen_bg_color(C_BG)
    except: pass
    show_page()

    # 3) Voix : "veuillez ouvrir la fenêtre" via TTS Cloud
    if _ensure_alarm_audio():
        try:
            speaker.playWAV('res/alarm.wav', volume=11)
        except: pass

# ╔══════════════════════════════════════════════════════╗
# ║                       INIT                           ║
# ╚══════════════════════════════════════════════════════╝
wifi_auto_connect()
if wifi_ok: sync_ntp()
if time.localtime()[0] >= 2024: time_valid = True
read_indoor()
_update_co2_led()

# Si pas connecté au boot → ouvrir directement la page de sélection WiFi
if not wifi_ok:
    current_page = PAGE_WIFI_SEL
else:
    do_weather_fetch()

show_page()

now0     = time.ticks_ms()
t_clock  = now0; t_iread  = now0; t_wifi   = now0; t_anim = now0
t_wfetch = now0; t_isend  = now0; t_wsend  = now0; t_ntp = now0

# ╔══════════════════════════════════════════════════════╗
# ║                       LOOP                           ║
# ╚══════════════════════════════════════════════════════╝
while True:
    now = time.ticks_ms()

    handle_buttons()

    if current_page == PAGE_HOME and time.ticks_diff(now, t_anim) >= 700:
        _anim_frame = (_anim_frame + 1) % 2
        _draw_weather_icon()
        t_anim = now

    if time.ticks_diff(now, t_clock) >= 1000:
        if time.localtime()[0] >= 2024: time_valid = True
        _draw_header()
        if current_page == PAGE_CLOUD: _draw_page()
        t_clock = now

    if time.ticks_diff(now, t_iread) >= 3000:
        read_indoor()
        _update_co2_led()
        if current_page == PAGE_INDOOR: _draw_page()
        if motion_on:
            _trigger_motion_announcement()
        # Alarme CO2 : déclenche si seuil dépassé (avec cooldown intégré)
        try:
            if _eco2_is_high():
                _trigger_co2_alarm()
        except: pass
        t_iread = now

    if time.ticks_diff(now, t_wifi) >= 5000:
        check_wifi()
        h_dot.set_text_color(C_OK if wifi_ok else C_ERR)
        t_wifi = now

    if time.ticks_diff(now, t_wfetch) >= FREQ_OPTS[freq_fetch_idx][1]:
        do_weather_fetch()
        t_wfetch = now

    if time.ticks_diff(now, t_isend) >= FREQ_OPTS[freq_indoor_idx][1]:
        send_indoor()
        if current_page == PAGE_CLOUD: _draw_page()
        t_isend = now

    if time.ticks_diff(now, t_wsend) >= FREQ_OPTS[freq_weather_idx][1]:
        send_weather()
        if current_page == PAGE_CLOUD: _draw_page()
        t_wsend = now

    if (not time_valid) and time.ticks_diff(now, t_ntp) >= 60000:
        if wifi_ok: sync_ntp()
        t_ntp = now

    time.sleep_ms(15)
