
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
]

_wlan = network.WLAN(network.STA_IF)
try:    _wlan.active(True)
except: pass

def _wifi_try_connect(ssid, password, timeout_s=8):
    """Tente une connexion ; True si OK avant timeout."""
    try:    wifiCfg.doConnect(ssid, password)
    except: pass
    for _ in range(timeout_s * 2):
        try:
            if _wlan.isconnected():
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

freq_indoor_idx  = 0
freq_weather_idx = 2
freq_fetch_idx   = 2

# ╔══════════════════════════════════════════════════════╗
# ║                     PALETTE                          ║
# ╚══════════════════════════════════════════════════════╝
C_BG     = 0x0A1628    # fond principal (deep navy)
C_BAR    = 0x0F1F38    # top app bar
C_CARD   = 0x142A47    # carte sur fond
C_CARD2  = 0x1B3559    # carte hover / active
C_ACCENT = 0x00BCD4    # accent (cyan, CTA, actif)
C_ACCENT2= 0x0097A7    # accent foncé (bg pill actif)
C_HI     = 0xFFFFFF    # texte bright (gros chiffres)
C_PRI    = 0xE3F2F7    # texte primaire
C_MUT    = 0x6E8AA0    # texte secondaire
C_DIM    = 0x3E5876    # texte très faible / lignes
C_OK     = 0x4CE0A1    # vert succès
C_WARN   = 0xFFCA28    # ambre warning
C_ERR    = 0xFF5C7A    # rouge erreur
C_SEP    = 0x1F3553    # séparateur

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
cloud_status    = 'En attente'
last_cloud_send = '--:--:--'
last_api_time   = '--:--:--'
time_valid      = False

outdoor_temp = '--'
weather_main = '--'
weather_desc = '--'
forecast_1 = forecast_2 = forecast_3 = '--'

indoor_temp = indoor_hum = tvoc_val = eco2_val = '--'
motion_on = False

t_clock = t_iread = t_wifi = t_wfetch = t_isend = t_wsend = t_ntp = 0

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

# Helper sûr (fait rien si la méthode n'existe pas dans cette version d'UIFlow)
def _set_lbg(lbl, color):
    try: lbl.set_bg_color(color)
    except: pass

boot_msg = M5Label('Initialisation...', x=70, y=108, color=C_MUT, font=FONT_MONT_14)

# ── HEADER (top app bar) ─────────────────────────────
h_app  = M5Label('WEATHER',  x=8,   y=4,  color=C_ACCENT, font=FONT_MONT_14)
h_room = M5Label('Salon',    x=92,  y=4,  color=C_PRI,    font=FONT_MONT_14)
h_time = M5Label('--:--',    x=222, y=4,  color=C_PRI,    font=FONT_MONT_14)
h_dot  = M5Label('o',        x=300, y=4,  color=C_ERR,    font=FONT_MONT_14)
h_sep  = M5Label('________________________________', x=0, y=22, color=C_SEP, font=FONT_MONT_10)

# ── STEPPER (1 label par étape, libellés combinés "N TITRE") ─
STEP_TITLES = ['HOME', 'AIR', 'METEO', 'CLOUD', 'VOIX', 'OPT.']
step_lbls = []
_x = 4
for _i in range(6):
    _w = M5Label(str(_i+1) + ' ' + STEP_TITLES[_i], x=_x, y=32, color=C_MUT, font=FONT_MONT_10)
    step_lbls.append(_w)
    _x += 52

# ── FOOTER (bottom action bar) ───────────────────────
f_sep  = M5Label('________________________________', x=0, y=202, color=C_SEP, font=FONT_MONT_10)
btn_a  = M5Label('', x=8,   y=216, color=C_MUT,    font=FONT_MONT_14)
btn_b  = M5Label('', x=120, y=216, color=C_ACCENT, font=FONT_MONT_14)
btn_c  = M5Label('', x=240, y=216, color=C_MUT,    font=FONT_MONT_14)

# ── PAGE 0 — HOME ────────────────────────────────────
h0_label = M5Label('Exterieur',           x=8,   y=58,  color=C_MUT,    font=FONT_MONT_10)
h0_temp  = M5Label('--',                  x=8,   y=78,  color=C_HI,     font=FONT_MONT_14)
h0_unit  = M5Label('C',                   x=80,  y=78,  color=C_ACCENT, font=FONT_MONT_14)
h0_main  = M5Label('--',                  x=8,   y=110, color=C_PRI,    font=FONT_MONT_14)
h0_desc  = M5Label('--',                  x=8,   y=140, color=C_MUT,    font=FONT_MONT_10)
h0_date  = M5Label('--',                  x=8,   y=170, color=C_MUT,    font=FONT_MONT_14)
h0_api   = M5Label('',                    x=8,   y=190, color=C_DIM,    font=FONT_MONT_10)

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
cl_wifi = M5Label('WiFi  : --',         x=8, y=58,  color=C_PRI, font=FONT_MONT_14)
cl_stat = M5Label('Cloud : --',         x=8, y=82,  color=C_PRI, font=FONT_MONT_14)
cl_last = M5Label('Envoi : --',         x=8, y=106, color=C_MUT, font=FONT_MONT_14)
cl_ni   = M5Label('Next indoor  : --',  x=8, y=140, color=C_MUT, font=FONT_MONT_10)
cl_nw   = M5Label('Next weather : --',  x=8, y=160, color=C_MUT, font=FONT_MONT_10)
cl_hint = M5Label('B = envoi manuel maintenant', x=8, y=190, color=C_DIM, font=FONT_MONT_10)

# ── PAGE 4 — SETTINGS ────────────────────────────────
st_l0   = M5Label('1. Indoor send  ',  x=8,  y=60,  color=C_MUT, font=FONT_MONT_14)
st_v0   = M5Label('--',                x=210,y=60,  color=C_ACCENT, font=FONT_MONT_14)
st_l1   = M5Label('2. Weather send ',  x=8,  y=92,  color=C_MUT, font=FONT_MONT_14)
st_v1   = M5Label('--',                x=210,y=92,  color=C_ACCENT, font=FONT_MONT_14)
st_l2   = M5Label('3. Weather fetch',  x=8,  y=124, color=C_MUT, font=FONT_MONT_14)
st_v2   = M5Label('--',                x=210,y=124, color=C_ACCENT, font=FONT_MONT_14)
st_hint = M5Label('A : -   B : suivant   C : +',   x=50, y=170, color=C_MUT, font=FONT_MONT_10)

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

# ── PAGE 6 — WIFI SELECTOR ───────────────────────────
wf_title  = M5Label('Choix du reseau WiFi',           x=8, y=58, color=C_ACCENT, font=FONT_MONT_14)
wf_sub    = M5Label('A : haut   B : connecter   C : bas', x=8, y=80, color=C_MUT, font=FONT_MONT_10)
wf_n0   = M5Label('1. ' + WIFI_NETWORKS[0][0][:28], x=8, y=104, color=C_PRI, font=FONT_MONT_14)
wf_n1   = M5Label('2. ' + WIFI_NETWORKS[1][0][:28], x=8, y=132, color=C_PRI, font=FONT_MONT_14)
wf_n2   = M5Label('3. ' + WIFI_NETWORKS[2][0][:28], x=8, y=160, color=C_PRI, font=FONT_MONT_14)
wf_status = M5Label('', x=8, y=190, color=C_MUT, font=FONT_MONT_10)

# ── GROUPES PAR PAGE ─────────────────────────────────
PAGES = [
    # 0 HOME
    [h0_label, h0_temp, h0_unit, h0_icon, h0_main, h0_desc, h0_date],
    # 1 INDOOR
    [i_l1, i_v1, i_u1, i_l2, i_v2, i_u2,
     i_l3, i_v3, i_u3, i_l4, i_v4, i_u4,
     i_motion],
    # 2 FORECAST
    [fc_d1, fc_t1, fc_w1,
     fc_d2, fc_t2, fc_w2,
     fc_d3, fc_t3, fc_w3],
    # 3 CLOUD
    [cl_dot, cl_st_l, cl_stat, cl_last,
     cl_t1, cl_ni, cl_t2, cl_nw],
    # 4 SETTINGS
    [st_r0n, st_l0, st_v0,
     st_r1n, st_l1, st_v1,
     st_r2n, st_l2, st_v2,
     st_hint],
    # 5 VOICE
    [vc_mic, vc_status, vc_step, vc_spin,
     vc_q_tag, vc_q1, vc_q2,
     vc_r_tag, vc_r1, vc_r2],
    # 6 WIFI SELECTOR
    [wf_title, wf_sub,
     wf_n0, wf_c0,
     wf_n1, wf_c1,
     wf_n2, wf_c2,
     wf_status],
]

# Boutons : icônes claires + labels courts pour ne pas saturer
BTN_MAP = {
    PAGE_HOME:     ('< retour',   'ROOM',     'suite >'),
    PAGE_INDOOR:   ('< retour',   'ROOM',     'suite >'),
    PAGE_FORECAST: ('< retour',   'MAJ',      'suite >'),
    PAGE_CLOUD:    ('< retour',   'ENVOYER',  'suite >'),
    PAGE_SETTINGS: ('-',          'LIGNE',    '+'),
    PAGE_VOICE:    ('< retour',   'PARLER',   'suite >'),
    PAGE_WIFI_SEL: ('haut',       'CONNECT',  'bas'),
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

# ── TVOC / eCO2 sur PORT C ───────────────────────────
# Le capteur SGP30/TVOC nécessite un "reboot" du bus avant init :
# 1) toggle des pins SCL pour débloquer un éventuel esclave bloqué
# 2) délai de warm-up (le SGP30 reste à 400ppm/0ppb pendant ~15s)
def _init_gas_portc():
    try:
        from machine import Pin
        # Port C — pins typiques sur M5Core/Core2 : 16 (RX/SDA) + 17 (TX/SCL)
        scl = Pin(17, Pin.OUT)
        for _ in range(12):
            scl.value(0); time.sleep_us(5)
            scl.value(1); time.sleep_us(5)
        time.sleep_ms(200)
    except: pass

    # Plusieurs essais : on tente PORTC en priorité, puis PORTA en fallback
    attempts = [
        (unit.TVOC,  unit.PORTC),
        (unit.SGP30, unit.PORTC),
        (unit.TVOC,  unit.PORTA),
        (unit.SGP30, unit.PORTA),
    ]
    for utype, uport in attempts:
        for _ in range(3):
            try:
                g = unit.get(utype, uport)
                if g is not None:
                    return g
            except: pass
            time.sleep_ms(300)
    return None

gas = _init_gas_portc()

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

def _safe_rect(x, y, w, h, fill, border=None):
    """Wrapper sûr autour de lcd.rect (signatures variables)."""
    try:
        from m5stack import lcd
        if border is None:
            border = fill
        try:    lcd.rect(x, y, w, h, border, fill)
        except: lcd.rect(x, y, w, h, border)
    except: pass

def _set_btn_labels(p):
    a, b, c = BTN_MAP.get(p, ('<', '', '>'))
    btn_a.set_text(a)
    btn_b.set_text(b)
    btn_c.set_text(c)

def _paint_chrome():
    """Dessine tous les fonds (top bar, stepper pills, cards de la page,
    bottom bar) via lcd.rect. Appelé une fois par changement de page."""
    p = current_page
    is_wifi = (p == PAGE_WIFI_SEL)

    # Wipe contenu (entre stepper et bottom bar)
    _safe_rect(0, 58, 320, 149, C_BG)

    # Top app bar
    _safe_rect(0, 0,  320, 28, C_BAR)
    _safe_rect(0, 28, 320, 1,  C_SEP)

    # Stepper pills
    if is_wifi:
        _safe_rect(0, 28, 320, 30, C_BG)   # cache la zone stepper
    else:
        _safe_rect(0, 28, 320, 30, C_BG)
        for i in range(6):
            active = (STEPPER_PAGES[i] == p)
            x = STEP_X[i]
            _safe_rect(x, 31, 50, 24, C_ACCENT2 if active else C_CARD)

    # Cards spécifiques par page
    if p == PAGE_HOME:
        _safe_rect(8, 64, 304, 134, C_CARD)
    elif p == PAGE_INDOOR:
        _safe_rect(8,   64, 144, 56, C_CARD)
        _safe_rect(160, 64, 152, 56, C_CARD)
        _safe_rect(8,  128, 144, 56, C_CARD)
        _safe_rect(160,128, 152, 56, C_CARD)
    elif p == PAGE_FORECAST:
        _safe_rect(8, 64,  304, 42, C_CARD)
        _safe_rect(8, 110, 304, 42, C_CARD)
        _safe_rect(8, 156, 304, 42, C_CARD)
    elif p == PAGE_CLOUD:
        _safe_rect(8, 64,  304, 60, C_CARD)
        _safe_rect(8, 130, 304, 68, C_CARD)
    elif p == PAGE_SETTINGS:
        for i in range(3):
            y_card = 64 + i * 44
            active = (settings_sel == i)
            _safe_rect(8, y_card, 304, 38, C_ACCENT2 if active else C_CARD)
    elif p == PAGE_VOICE:
        _safe_rect(8, 64, 304, 50, C_CARD)
    elif p == PAGE_WIFI_SEL:
        for i in range(len(WIFI_NETWORKS)):
            y_card = 104 + i * 32
            active = (wifi_sel_idx == i)
            _safe_rect(8, y_card, 304, 28, C_ACCENT2 if active else C_CARD)

    # Bottom bar
    _safe_rect(0, 206, 320, 1,  C_SEP)
    _safe_rect(0, 207, 320, 33, C_BAR)

def _draw_stepper():
    """Met à jour textes + couleurs des numéros et labels du stepper."""
    is_wifi = (current_page == PAGE_WIFI_SEL)
    for i in range(6):
        active = (STEPPER_PAGES[i] == current_page) and not is_wifi
        if is_wifi:
            step_nums[i].set_hidden(True)
            step_labs[i].set_hidden(True)
        else:
            step_nums[i].set_hidden(False)
            step_labs[i].set_hidden(False)
            step_nums[i].set_text_color(C_HI if active else C_MUT)
            step_labs[i].set_text_color(C_HI if active else C_MUT)
            # bg du label/num matche la pill
            _set_lbg(step_nums[i], C_ACCENT2 if active else C_CARD)
            _set_lbg(step_labs[i], C_ACCENT2 if active else C_CARD)

def show_page():
    boot_msg.set_hidden(True)
    # 1) cache tous les widgets
    for pg in PAGES:
        for w in pg:
            w.set_hidden(True)
    # 2) peint les fonds (chrome) via lcd.rect
    _paint_chrome()
    # 3) montre les widgets de la page courante
    for w in PAGES[current_page]:
        w.set_hidden(False)
    _draw_stepper()
    _set_btn_labels(current_page)
    _draw_header()
    _draw_page()

def _draw_header():
    """Top app bar : nom appli, room actuel, heure, indicateur wifi."""
    ab_room.set_text('· ' + room())
    t = time.localtime()
    ab_time.set_text('{:02d}:{:02d}'.format(t[3], t[4]))
    ab_wdot.set_text_color(C_OK if wifi_ok else C_ERR)

# ── Helpers pour icônes / sémantique ─────────────────
def _weather_icon(main_str):
    """Retourne (icône Unicode, couleur) selon le type de météo."""
    s = str(main_str).lower()
    if 'clear'   in s or 'soleil' in s: return ('☼', C_WARN)
    if 'cloud'   in s or 'nuag'   in s: return ('☁', C_PRI)
    if 'rain'    in s or 'pluie'  in s: return ('☂', C_ACCENT)
    if 'snow'    in s or 'neige'  in s: return ('❄', C_HI)
    if 'thunder' in s or 'orage'  in s: return ('⚡', C_WARN)
    if 'mist'    in s or 'brume'  in s or 'fog' in s: return ('≈', C_MUT)
    return ('•', C_MUT)

def _tvoc_color(v):
    try:
        n = int(float(v))
        if n < 220:  return C_OK
        if n < 660:  return C_WARN
        return C_ERR
    except: return C_MUT

def _eco2_color(v):
    try:
        n = int(float(v))
        if n < 800:  return C_OK
        if n < 1500: return C_WARN
        return C_ERR
    except: return C_MUT

def _draw_page():
    p = current_page

    if p == PAGE_HOME:
        h0_label.set_text(room() + ' · exterieur')
        h0_temp.set_text(str(outdoor_temp))
        ico, col = _weather_icon(weather_main)
        h0_icon.set_text(ico); h0_icon.set_text_color(col)
        h0_main.set_text(str(weather_main))
        h0_desc.set_text(trunc(str(weather_desc), 28))
        h0_date.set_text(date_str())

    elif p == PAGE_INDOOR:
        i_v1.set_text(str(indoor_temp))
        i_v2.set_text(str(indoor_hum))
        i_v3.set_text(str(tvoc_val))
        i_v4.set_text(str(eco2_val))
        # Couleurs sémantiques sur TVOC/eCO2
        i_v3.set_text_color(_tvoc_color(tvoc_val))
        i_v4.set_text_color(_eco2_color(eco2_val))
        if motion_on:
            i_motion.set_text('● Mouvement detecte dans ' + room())
            i_motion.set_text_color(C_WARN)
        else:
            i_motion.set_text('· Aucun mouvement')
            i_motion.set_text_color(C_MUT)

    elif p == PAGE_FORECAST:
        # forecast strings format : "12C  Cloudy"
        def parse(s):
            try:
                t, w = str(s).split('  ', 1)
                return t.replace('C','°'), w
            except: return ('--°', '--')
        t1, w1 = parse(forecast_1)
        t2, w2 = parse(forecast_2)
        t3, w3 = parse(forecast_3)
        fc_t1.set_text(t1); fc_w1.set_text(w1)
        fc_t2.set_text(t2); fc_w2.set_text(w2)
        fc_t3.set_text(t3); fc_w3.set_text(w3)

    elif p == PAGE_CLOUD:
        # Status dot couleur selon état
        if 'OK' in cloud_status:
            cl_dot.set_text_color(C_OK)
        elif any(x in cloud_status for x in ('ERR','EXC','No')):
            cl_dot.set_text_color(C_ERR)
        else:
            cl_dot.set_text_color(C_WARN)
        cl_stat.set_text(cloud_status)
        cl_stat.set_text_color(cloud_c(cloud_status))
        cl_last.set_text('Dernier envoi : ' + last_cloud_send)
        now_ms = time.ticks_ms()
        ri = ms_to_str(FREQ_OPTS[freq_indoor_idx][1]  - time.ticks_diff(now_ms, t_isend))
        rw = ms_to_str(FREQ_OPTS[freq_weather_idx][1] - time.ticks_diff(now_ms, t_wsend))
        cl_ni.set_text(ri)
        cl_nw.set_text(rw)

    elif p == PAGE_SETTINGS:
        _draw_settings()

    elif p == PAGE_VOICE:
        pass   # géré dynamiquement par voice_flow()

    elif p == PAGE_WIFI_SEL:
        _draw_wifi_sel()

def _draw_wifi_sel():
    labels = [wf_n0, wf_n1, wf_n2]
    cursors= [wf_c0, wf_c1, wf_c2]
    for i in range(len(WIFI_NETWORKS)):
        active = (wifi_sel_idx == i)
        bg = C_ACCENT2 if active else C_CARD
        labels[i].set_text_color(C_HI if active else C_PRI)
        cursors[i].set_text('>' if active else '')
        _set_lbg(labels[i], bg)
        _set_lbg(cursors[i], bg)

def _wifi_sel_connect():
    global wifi_ok, current_page
    ssid, pw = WIFI_NETWORKS[wifi_sel_idx]
    wf_status.set_text('Connexion a ' + ssid[:22] + '...')
    wf_status.set_text_color(C_WARN)
    if _wifi_try_connect(ssid, pw, timeout_s=10):
        wifi_ok = True
        wf_status.set_text('Connecte ! ' + ssid[:20])
        wf_status.set_text_color(C_OK)
        sync_ntp()
        wait_ms(700)
        current_page = prev_page
        show_page()
    else:
        wf_status.set_text('Echec. Reessaie.')
        wf_status.set_text_color(C_ERR)

def _draw_settings():
    nums = [st_r0n, st_r1n, st_r2n]
    labs = [st_l0,  st_l1,  st_l2]
    vals = [st_v0,  st_v1,  st_v2]
    for i in range(3):
        active = (settings_sel == i)
        bg = C_ACCENT2 if active else C_CARD
        nums[i].set_text_color(C_HI if active else C_MUT)
        labs[i].set_text_color(C_HI if active else C_PRI)
        vals[i].set_text_color(C_HI if active else C_ACCENT)
        _set_lbg(nums[i], bg)
        _set_lbg(labs[i], bg)
        _set_lbg(vals[i], bg)
    st_v0.set_text(FREQ_OPTS[freq_indoor_idx][0])
    st_v1.set_text(FREQ_OPTS[freq_weather_idx][0])
    st_v2.set_text(FREQ_OPTS[freq_fetch_idx][0])
    if settings_sel == 2:
        st_hint.set_text('B : suivant -> retour aux pages')
    else:
        st_hint.set_text('A : -    B : ligne suivante    C : +')
    _set_lbg(st_hint, C_BG)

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

def wifi_auto_connect():
    global wifi_ok

    # Si UIFlow a deja connecte le WiFi, on garde cette connexion.
    check_wifi()
    if wifi_ok:
        boot_status('WiFi deja connecte', C_OK)
        return True

    for ssid, pw in WIFI_NETWORKS:
        boot_status('WiFi: ' + ssid[:28], C_WARN)
        if _wifi_try_connect(ssid, pw, timeout_s=5):
            wifi_ok = True
            boot_status('WiFi connecte', C_OK)
            return True

    wifi_ok = False
    boot_status('WiFi hors ligne', C_ERR)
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
def fetch_weather():
    global outdoor_temp, weather_main, weather_desc, last_api_time
    r = None
    try:
        url = ('http://api.openweathermap.org/data/2.5/weather?lat=' + LAT +
               '&lon=' + LON + '&appid=' + OW_API_KEY + '&units=metric&lang=fr')
        r = urequests.get(url)
        d = r.json()
        outdoor_temp  = str(round(d['main']['temp'], 1))
        weather_main  = str(d['weather'][0]['main'])
        weather_desc  = str(d['weather'][0]['description'])
        last_api_time = now_str()
    except:
        outdoor_temp = '--'; weather_main = 'API ERR'; weather_desc = '--'
    finally:
        safe_close(r)

def fetch_forecast():
    global forecast_1, forecast_2, forecast_3, last_api_time
    r = None
    try:
        url = ('http://api.openweathermap.org/data/2.5/forecast?lat=' + LAT +
               '&lon=' + LON + '&appid=' + OW_API_KEY + '&units=metric&lang=fr')
        r = urequests.get(url)
        d = r.json()
        lst = d['list']
        def fmt(i): return str(int(lst[i]['main']['temp'])) + 'C  ' + lst[i]['weather'][0]['main']
        forecast_1 = fmt(8); forecast_2 = fmt(16); forecast_3 = fmt(24)
        last_api_time = now_str()
    except:
        forecast_1 = 'ERR'; forecast_2 = '--'; forecast_3 = '--'
    finally:
        safe_close(r)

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
    global cloud_status, last_cloud_send
    if not wifi_ok: cloud_status = 'No WiFi'; return False
    code, _ = _https_post(CLOUD_HOST, '/?type=indoor', {
        'room'            : room(),
        'indoor_temp'     : float(indoor_temp)  if indoor_temp != '--' else 0.0,
        'indoor_humidity' : float(indoor_hum)   if indoor_hum  != '--' else 0.0,
        'tvoc'            : int(float(tvoc_val)) if tvoc_val != '--' else 0,
        'eco2'            : int(float(eco2_val)) if eco2_val != '--' else 0,
        'motion_detected' : bool(motion_on),
    })
    if code == 200: cloud_status = 'Indoor OK'; last_cloud_send = now_str(); return True
    cloud_status = 'Indoor ' + (str(code) if code else 'EXC'); return False

def send_weather():
    global cloud_status, last_cloud_send
    if not wifi_ok: cloud_status = 'No WiFi'; return False
    code, _ = _https_post(CLOUD_HOST, '/?type=weather', {
        'location'      : 'Geneva',
        'outdoor_temp'  : float(outdoor_temp) if outdoor_temp != '--' else 0.0,
        'weather_main'  : str(weather_main),
        'weather_desc'  : str(weather_desc),
        'forecast_day_1': str(forecast_1),
        'forecast_day_2': str(forecast_2),
        'forecast_day_3': str(forecast_3),
    })
    if code == 200: cloud_status = 'Weather OK'; last_cloud_send = now_str(); return True
    cloud_status = 'Weather ' + (str(code) if code else 'EXC'); return False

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
            else:                   freq_fetch_idx   = (freq_fetch_idx   - 1) % len(FREQ_OPTS)
            _draw_settings()
        elif c:
            if   settings_sel == 0: freq_indoor_idx  = (freq_indoor_idx  + 1) % len(FREQ_OPTS)
            elif settings_sel == 1: freq_weather_idx = (freq_weather_idx + 1) % len(FREQ_OPTS)
            else:                   freq_fetch_idx   = (freq_fetch_idx   + 1) % len(FREQ_OPTS)
            _draw_settings()
        elif b:
            if settings_sel < 2:
                settings_sel += 1
                _draw_settings()
            else:
                settings_sel = 0
                current_page = prev_page
                show_page()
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
# ║                       INIT                           ║
# ╚══════════════════════════════════════════════════════╝
wifi_auto_connect()
if wifi_ok: sync_ntp()
if time.localtime()[0] >= 2024: time_valid = True
read_indoor()

# Si pas connecté au boot → ouvrir directement la page de sélection WiFi
if not wifi_ok:
    current_page = PAGE_WIFI_SEL
else:
    do_weather_fetch()

show_page()

now0     = time.ticks_ms()
t_clock  = now0; t_iread  = now0; t_wifi   = now0
t_wfetch = now0; t_isend  = now0; t_wsend  = now0; t_ntp = now0

# ╔══════════════════════════════════════════════════════╗
# ║                       LOOP                           ║
# ╚══════════════════════════════════════════════════════╝
while True:
    now = time.ticks_ms()

    handle_buttons()

    if time.ticks_diff(now, t_clock) >= 1000:
        if time.localtime()[0] >= 2024: time_valid = True
        _draw_header()
        if current_page == PAGE_CLOUD: _draw_page()
        t_clock = now

    if time.ticks_diff(now, t_iread) >= 3000:
        read_indoor()
        if current_page == PAGE_INDOOR: _draw_page()
        t_iread = now

    if time.ticks_diff(now, t_wifi) >= 5000:
        check_wifi()
        ab_wdot.set_text_color(C_OK if wifi_ok else C_ERR)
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
