"""
Maison Vivante
==============
Dashboard Streamlit du projet M5Stack, pensé comme une vraie interface web:
température, humidité, présence, météo extérieure, prévisions et historique.
"""

from __future__ import annotations

import datetime as dt
import html
import os
import textwrap

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account

from data_service import (
    FreshnessStatus,
    enrich_freshness_with_fallback,
    fetch_latest_indoor,
    fetch_latest_weather,
    fmt_fallback_note,
    fmt_ts_fr,
    get_freshness_status,
)
from chat_service import answer_question, chatbot_ready


st.set_page_config(
    page_title="Maison Vivante",
    page_icon="⌂",
    layout="wide",
    initial_sidebar_state="collapsed",
)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

:root {
    --bg: #f8faf9;
    --ink: #111827;
    --soft-ink: #374151;
    --muted: #6b7280;
    --line: #e5e7eb;
    --card: #ffffff;
    --card-hover: #f9fafb;
    --teal: #0d9488;
    --teal-light: #ccfbf1;
    --blue: #2563eb;
    --amber: #d97706;
    --amber-light: #fef3c7;
    --red: #dc2626;
    --red-light: #fee2e2;
    --green: #16a34a;
    --green-light: #dcfce7;
    --shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.05);
    --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
    --shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1);
    --radius: 12px;
}

html, body, .stApp {
    background: var(--bg) !important;
    color: var(--ink) !important;
    font-family: 'Inter', system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

/* ════════════════════ FOND ANIMÉ ════════════════════ */
/* Base : dégradé doux statique (les orbes animés sont en overlay) */
.stApp {
    background:
        linear-gradient(180deg, #fbfdfc 0%, #f4f8f6 50%, #eef5f2 100%) !important;
    overflow-x: hidden;
}
html, body { overflow-x: hidden; }

/* Overlay animé global — fixed derrière tout, n'attrape pas les clics */
.app-bg {
    position: fixed;
    inset: 0;
    z-index: 0;
    pointer-events: none;
    overflow: hidden;
    contain: strict;
}
.app-bg-orb {
    position: absolute;
    border-radius: 50%;
    filter: blur(80px);
    opacity: 0.75;
    transform: translateZ(0);
    will-change: transform;
}
.app-bg-orb-1 {
    width: 560px; height: 560px;
    background: radial-gradient(circle, #14b8a6 0%, transparent 70%);
    top: -140px; left: -140px;
    animation: orbDrift1 22s ease-in-out infinite;
}
.app-bg-orb-2 {
    width: 640px; height: 640px;
    background: radial-gradient(circle, #fbbf24 0%, transparent 70%);
    top: 40%; right: -200px;
    animation: orbDrift2 28s ease-in-out infinite;
    opacity: 0.55;
}
.app-bg-orb-3 {
    width: 580px; height: 580px;
    background: radial-gradient(circle, #5eead4 0%, transparent 70%);
    bottom: -180px; left: 28%;
    animation: orbDrift3 32s ease-in-out infinite;
    opacity: 0.65;
}
@keyframes orbDrift1 {
    0%, 100% { transform: translate3d(0, 0, 0) scale(1); }
    33%      { transform: translate3d(80px, 60px, 0) scale(1.10); }
    66%      { transform: translate3d(40px, 120px, 0) scale(0.95); }
}
@keyframes orbDrift2 {
    0%, 100% { transform: translate3d(0, 0, 0) scale(1); }
    50%      { transform: translate3d(-120px, -80px, 0) scale(1.12); }
}
@keyframes orbDrift3 {
    0%, 100% { transform: translate3d(0, 0, 0) scale(1); }
    33%      { transform: translate3d(-60px, -80px, 0) scale(1.08); }
    66%      { transform: translate3d(80px, -40px, 0) scale(1.04); }
}

/* Grille néon subtile (sans vignette blanche qui blanchit les orbes) */
.app-bg-grid {
    position: absolute;
    inset: 0;
    background-image:
        linear-gradient(rgba(13, 148, 136, 0.04) 1px, transparent 1px),
        linear-gradient(90deg, rgba(13, 148, 136, 0.04) 1px, transparent 1px);
    background-size: 48px 48px;
    opacity: 0.7;
}

/* Coupe toutes les animations de fond sur tactile / réduction mouvement */
@media (max-width: 900px), (hover: none), (prefers-reduced-motion: reduce) {
    .app-bg-orb { animation: none !important; }
}

/* ══════════════ PERF SCROLL : zéro backdrop-filter ══════════════
   Chaque backdrop-filter force un re-blur du contenu sous la card à chaque
   repaint de scroll → c'est LE plus gros killer de fluidité. On les retire
   en masse et on compense avec une opacité un peu plus haute sur les fonds. */
.grid-card, .verdict-card, .forecast-card, .room-card-big,
.fp-label, .freq-wrap, .maison-legend-wrap,
.weather-scene-card, .room-detail-overlay,
.room-compass-card, .reco-card, .mv-glass,
.chatbot-fab, .chatbot-pop,
[class*="st-key-roomcell_"] > div {
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
}

/* Le contenu doit passer au-dessus du fond animé */
.block-container { position: relative; z-index: 1; }

header[data-testid="stHeader"],
footer,
section[data-testid="stSidebar"],
button[kind="header"],
div[data-testid="stToolbar"],
div[data-testid="stDecoration"],
div[data-testid="collapsedControl"] {
    display: none !important;
}

.block-container {
    max-width: 1420px;
    padding: 0 32px 48px !important;
}
/* Streamlit ajoute son propre padding-top via .stMainBlockContainer / stAppViewContainer */
.stApp > div, .stAppViewContainer, .stMainBlockContainer,
section.main > div.block-container,
[data-testid="stMainBlockContainer"],
[data-testid="stAppViewBlockContainer"] {
    padding-top: 0 !important;
}
section.main { padding-top: 0 !important; }

/* Base widgets */
.stSelectbox label,
.stButton button,
.stExpander,
.stTabs,
.stDataFrame,
.stAlert,
label, p {
    color: var(--ink);
}

div[data-baseweb="select"] > div {
    background: #ffffff !important;
    border: 1px solid var(--line) !important;
    border-radius: 8px !important;
    min-height: 44px;
    box-shadow: var(--shadow-sm) !important;
    transition: all 0.2s ease;
}

div[data-baseweb="select"] > div:hover {
    border-color: #d1d5db !important;
}

div[data-baseweb="select"] * {
    color: #111827 !important;
    font-weight: 600 !important;
}

.stButton button {
    width: 100%;
    min-height: 44px;
    border-radius: 8px;
    border: 1px solid var(--teal);
    background: var(--teal);
    color: #ffffff !important;
    font-weight: 700;
    box-shadow: var(--shadow-sm);
    transition: all 0.2s ease;
}

.stButton button:hover {
    background: #0f766e;
    border-color: #0f766e;
    transform: translateY(-1px);
    box-shadow: var(--shadow-md);
}

.app-shell {
    border: 1px solid var(--line);
    border-radius: 16px;
    overflow: hidden;
    background: rgba(255, 255, 255, 0.8);
    backdrop-filter: blur(12px);
    box-shadow: var(--shadow-lg);
    margin-bottom: 32px;
}

.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    padding: 16px 24px;
    background: rgba(255, 255, 255, 0.95);
    border-bottom: 1px solid var(--line);
}

.brand {
    display: flex;
    align-items: center;
    gap: 16px;
}

.brand-mark {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border-radius: 10px;
    background: linear-gradient(135deg, var(--teal) 0%, #0f766e 100%);
    color: white;
    font-size: 1.25rem;
    font-weight: 900;
    box-shadow: 0 4px 12px rgba(13, 148, 136, 0.3);
}

.brand-title {
    font-size: 1.125rem;
    font-weight: 900;
    color: var(--ink);
    letter-spacing: -0.02em;
}

.brand-subtitle {
    margin-top: 4px;
    font-size: 0.875rem;
    color: var(--muted);
    font-weight: 600;
}

.nav-pills {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    justify-content: flex-end;
}

.nav-pill {
    padding: 8px 16px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: #ffffff;
    color: var(--soft-ink);
    font-size: 0.875rem;
    font-weight: 700;
    transition: all 0.2s ease;
    cursor: default;
}
.nav-pill:first-child {
    background: var(--ink);
    color: white;
    border-color: var(--ink);
}

/* ════════════ FILTER BAR (command bar style) ════════════ */
.controls-marker, .filterbar-marker { height: 0; padding: 0; margin: 0; visibility: hidden; overflow: hidden; }
.room-pills-marker { height: 0; padding: 0; margin: 0; visibility: hidden; overflow: hidden; }
.refresh-slot { height: 0; padding: 0; margin: 0; visibility: hidden; }

/* Container : pill horizontal slim avec glass effect */
[data-testid="element-container"]:has(.filterbar-marker) + [data-testid="stHorizontalBlock"] {
    margin: 8px 0 24px !important;
    padding: 6px 10px !important;
    background: rgba(255, 255, 255, 0.55) !important;
    border: 1px solid rgba(13, 148, 136, 0.12) !important;
    border-radius: 14px !important;
    backdrop-filter: blur(14px) saturate(120%);
    -webkit-backdrop-filter: blur(14px) saturate(120%);
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.04) !important;
    gap: 8px !important;
    align-items: center !important;
}

/* Badge FILTRES à gauche */
.filterbar-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 6px 12px;
    background: linear-gradient(135deg, rgba(13, 148, 136, 0.18) 0%, rgba(15, 118, 110, 0.12) 100%);
    border: 1px solid rgba(13, 148, 136, 0.30);
    border-radius: 8px;
    color: #0d9488;
    font-size: 0.7rem;
    font-weight: 900;
    letter-spacing: 0.10em;
    height: 34px;
    white-space: nowrap;
}

/* Selectboxes DANS la filter bar : encore plus slim, sans bord */
[data-testid="element-container"]:has(.filterbar-marker) + [data-testid="stHorizontalBlock"] div[data-baseweb="select"] > div {
    background: transparent !important;
    border: 0 !important;
    border-left: 1px solid rgba(15, 23, 42, 0.10) !important;
    border-radius: 0 !important;
    min-height: 34px !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
}
[data-testid="element-container"]:has(.filterbar-marker) + [data-testid="stHorizontalBlock"] div[data-baseweb="select"] > div:hover {
    background: rgba(13, 148, 136, 0.05) !important;
}
[data-testid="element-container"]:has(.filterbar-marker) + [data-testid="stHorizontalBlock"] div[data-baseweb="select"]:focus-within > div {
    background: rgba(13, 148, 136, 0.06) !important;
    border-left: 1px solid #0d9488 !important;
    box-shadow: none !important;
}

/* Refresh button dans la filter bar : icône circle teal subtile */
[data-testid="element-container"]:has(.filterbar-marker) + [data-testid="stHorizontalBlock"] button[title*="Rafraîchir"] {
    width: 34px !important;
    min-width: 34px !important;
    height: 34px !important;
    padding: 0 !important;
    border-radius: 8px !important;
    background: transparent !important;
    color: var(--muted) !important;
    border: 1px solid rgba(15, 23, 42, 0.10) !important;
    font-size: 1.1rem !important;
    box-shadow: none !important;
}
[data-testid="element-container"]:has(.filterbar-marker) + [data-testid="stHorizontalBlock"] button[title*="Rafraîchir"]:hover {
    background: rgba(13, 148, 136, 0.10) !important;
    color: #0d9488 !important;
    border-color: #0d9488 !important;
    transform: rotate(180deg);
    transition: all 0.3s ease;
}

/* ── Bouton REFRESH (icône discrète, ronde) ───────────────── */
button[kind="secondary"][data-testid="stBaseButton-secondary"][aria-label*="Rafraîchir"],
.stButton:has(button[key="refresh_btn"]) button,
button[data-testid="stBaseButton-secondary"]:has-text("↻") {
    /* fallback : ciblage via help-text */
}
[data-testid="stButton"] button[title*="Rafraîchir"],
[data-testid="stHorizontalBlock"] [data-testid="column"]:last-child button[title*="Rafraîchir"] {
    width: 42px !important;
    min-width: 42px !important;
    height: 42px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: transparent !important;
    color: var(--muted) !important;
    border: 1px solid var(--line) !important;
    font-size: 1.2rem !important;
    font-weight: 700 !important;
    box-shadow: none !important;
}
[data-testid="stButton"] button[title*="Rafraîchir"]:hover {
    background: #f4f6f8 !important;
    color: var(--ink) !important;
    transform: rotate(120deg);
    transition: all 0.3s ease;
}

/* ── Boutons "Pièce" (style pill icône + label) ───────────── */
[data-testid="element-container"]:has(.room-pills-marker) + div [data-testid="stHorizontalBlock"] button,
[data-testid="element-container"]:has(.room-pills-marker) ~ [data-testid="stHorizontalBlock"] button {
    width: 100% !important;
    padding: 12px 8px !important;
    min-height: 56px !important;
    border-radius: 14px !important;
    border: 1.5px solid var(--line) !important;
    background: #ffffff !important;
    color: var(--soft-ink) !important;
    font-size: 0.88rem !important;
    font-weight: 700 !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04) !important;
    transition: all 0.18s ease !important;
}
[data-testid="element-container"]:has(.room-pills-marker) + div [data-testid="stHorizontalBlock"] button:hover,
[data-testid="element-container"]:has(.room-pills-marker) ~ [data-testid="stHorizontalBlock"] button:hover {
    border-color: #0d9488 !important;
    background: #f0fdfa !important;
    color: #115e59 !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 14px rgba(13, 148, 136, 0.16) !important;
}
/* Bouton actif (type=primary) en teal */
[data-testid="element-container"]:has(.room-pills-marker) ~ [data-testid="stHorizontalBlock"] button[kind="primary"] {
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%) !important;
    color: #ffffff !important;
    border-color: #0d9488 !important;
    box-shadow: 0 8px 20px rgba(15, 118, 110, 0.30) !important;
}
[data-testid="element-container"]:has(.room-pills-marker) ~ [data-testid="stHorizontalBlock"] button[kind="primary"]:hover {
    transform: translateY(-2px) !important;
    background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%) !important;
    color: #ffffff !important;
}

/* Row de contrôles : transparent, slim, presque invisible */
[data-testid="element-container"]:has(.controls-marker) + [data-testid="stHorizontalBlock"],
[data-testid="element-container"]:has(.controls-marker) + div [data-testid="stHorizontalBlock"]:first-child {
    margin: 6px 0 18px !important;
    padding: 0 !important;
    border: 0 !important;
    background: transparent !important;
    box-shadow: none !important;
}

/* Selectbox : quasi-transparente, juste un bord teal subtile */
div[data-baseweb="select"] > div {
    background: rgba(255, 255, 255, 0.18) !important;
    border: 1px solid rgba(13, 148, 136, 0.20) !important;
    border-radius: 10px !important;
    min-height: 38px !important;
    backdrop-filter: blur(14px) saturate(120%);
    -webkit-backdrop-filter: blur(14px) saturate(120%);
    box-shadow: none !important;
    transition: all 0.18s ease;
}
div[data-baseweb="select"] > div:hover {
    background: rgba(255, 255, 255, 0.32) !important;
    border-color: rgba(13, 148, 136, 0.50) !important;
}
div[data-baseweb="select"]:focus-within > div {
    border-color: #0d9488 !important;
    box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.12) !important;
}

/* Texte sélectionné dans la selectbox */
div[data-baseweb="select"] span,
div[data-baseweb="select"] [data-testid="stSelectbox"] span {
    color: #0a1a1f !important;
    font-weight: 700 !important;
}

/* ════════════ DROPDOWN SELECTBOX — fond blanc forcé NUCLÉAIRE ════════════ */
/* 1) Tous les wrappers BaseWeb du popover passent en transparent */
[data-baseweb="layer"] > div,
[data-baseweb="popover"],
[data-baseweb="popover"] > div,
[data-baseweb="popover"] > div > div,
[data-baseweb="popover"] [role="presentation"] {
    background: transparent !important;
    background-color: transparent !important;
}
/* 2) Le menu (la liste) lui-même : carte blanche propre */
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="popover"] ul[role="listbox"],
[data-baseweb="popover"] [data-baseweb="menu"],
[data-baseweb="popover"] [data-baseweb="select-dropdown"],
[data-baseweb="popover"] [role="presentation"] > div:not(:empty),
ul[role="listbox"],
[data-baseweb="menu"] {
    background: #ffffff !important;
    background-color: #ffffff !important;
    border: 1px solid rgba(13, 148, 136, 0.20) !important;
    border-radius: 12px !important;
    box-shadow: 0 12px 40px rgba(15, 23, 42, 0.18) !important;
    padding: 4px !important;
    overflow: hidden !important;
}
/* 3) Chaque option */
ul[role="listbox"] li,
[data-baseweb="popover"] li,
[data-baseweb="menu"] li,
li[role="option"] {
    background: transparent !important;
    background-color: transparent !important;
    color: #0a1a1f !important;
    border-radius: 8px !important;
    padding: 8px 12px !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
}
ul[role="listbox"] li:hover,
li[role="option"]:hover,
li[aria-selected="true"] {
    background: rgba(13, 148, 136, 0.10) !important;
    background-color: rgba(13, 148, 136, 0.10) !important;
    color: #0a1a1f !important;
}
li[role="option"] * {
    color: inherit !important;
    background: transparent !important;
}

/* Label "Période observée" / "Pièce" : plus discret */
[data-testid="stWidgetLabel"], .stSelectbox label {
    color: var(--muted) !important;
    font-size: 0.72rem !important;
    font-weight: 700 !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 4px !important;
}

/* Bouton refresh : transparent aussi (au lieu du carré teal) */
button[title*="Rafraîchir"], button[title*="rafraîchir"] {
    width: 42px !important;
    min-width: 42px !important;
    height: 42px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: rgba(255, 255, 255, 0.18) !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    color: var(--muted) !important;
    border: 1px solid rgba(13, 148, 136, 0.20) !important;
    font-size: 1.2rem !important;
    font-weight: 700 !important;
    box-shadow: none !important;
    transition: all 0.3s ease;
}
button[title*="Rafraîchir"]:hover {
    background: rgba(13, 148, 136, 0.12) !important;
    color: #0d9488 !important;
    transform: rotate(180deg);
}

/* ════════════ ANIMATIONS GÉNÉRALES (rendu pro) ════════════ */
@keyframes fadeInUp {
    0%   { opacity: 0; transform: translateY(14px); }
    100% { opacity: 1; transform: translateY(0); }
}
@keyframes fadeInRight {
    0%   { opacity: 0; transform: translateX(-12px); }
    100% { opacity: 1; transform: translateX(0); }
}
@keyframes shimmer {
    0%   { background-position: -180px 0; }
    100% { background-position: 180px 0; }
}
@keyframes pulseGlow {
    0%, 100% { box-shadow: 0 4px 14px rgba(15, 118, 110, 0.18); }
    50%      { box-shadow: 0 6px 22px rgba(15, 118, 110, 0.32); }
}

/* Fade-in subtil sur cards et metrics au chargement */
.grid-card,
[data-testid="metric-container"],
.insight,
.app-shell {
    animation: fadeInUp 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* ── STAGGER : décale les delays pour effet cascade ── */
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(1) [data-testid="metric-container"],
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(1) .grid-card { animation-delay: 0.05s; }
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(2) [data-testid="metric-container"],
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(2) .grid-card { animation-delay: 0.12s; }
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(3) [data-testid="metric-container"],
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(3) .grid-card { animation-delay: 0.19s; }
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(4) [data-testid="metric-container"],
[data-testid="stHorizontalBlock"] > [data-testid="column"]:nth-child(4) .grid-card { animation-delay: 0.26s; }
.insight:nth-child(1) { animation-delay: 0.08s; }
.insight:nth-child(2) { animation-delay: 0.16s; }
.insight:nth-child(3) { animation-delay: 0.24s; }
.insight:nth-child(4) { animation-delay: 0.32s; }
.insight:nth-child(5) { animation-delay: 0.40s; }

/* Cards avec léger effet "glass" via opacité (sans backdrop-filter) */
.grid-card,
[data-testid="metric-container"] {
    background: rgba(255, 255, 255, 0.92) !important;
    border: 1px solid rgba(15, 23, 42, 0.06) !important;
    transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1),
                box-shadow 0.25s ease,
                border-color 0.25s ease !important;
}

.grid-card:hover,
[data-testid="metric-container"]:hover {
    transform: translateY(-4px) !important;
    box-shadow: 0 16px 38px rgba(15, 23, 42, 0.12) !important;
    border-color: rgba(13, 148, 136, 0.28) !important;
}

/* Section labels qui apparaissent en glissant depuis la gauche */
.section-label, .section-header {
    animation: fadeInRight 0.5s cubic-bezier(0.16, 1, 0.3, 1) both;
    animation-delay: 0.05s;
}

/* Bouton hover plus doux partout */
.stButton button {
    transition: transform 0.18s cubic-bezier(0.16, 1, 0.3, 1),
                box-shadow 0.18s ease, background 0.18s ease !important;
}
.stButton button:hover {
    transform: translateY(-1px);
}

/* Scrollbar custom pour toute l'app */
*::-webkit-scrollbar { width: 10px; height: 10px; }
*::-webkit-scrollbar-track { background: transparent; }
*::-webkit-scrollbar-thumb {
    background: rgba(15, 118, 110, 0.22);
    border-radius: 99px;
    border: 2px solid transparent;
    background-clip: content-box;
}
*::-webkit-scrollbar-thumb:hover {
    background: rgba(15, 118, 110, 0.42);
    background-clip: content-box;
}

/* ════════════ PLOTLY — Style LED / néon ════════════ */
@keyframes chartReveal {
    0%   { opacity: 0; transform: translateY(14px) scale(0.985); }
    100% { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes scanLine {
    0%   { transform: translateX(-100%); opacity: 0; }
    20%  { opacity: 1; }
    80%  { opacity: 1; }
    100% { transform: translateX(100%); opacity: 0; }
}
@keyframes ledPulse {
    0%, 100% { box-shadow: 0 8px 30px rgba(13, 148, 136, 0.08),
                           0 0 0 1px rgba(13, 148, 136, 0.06) inset; }
    50%      { box-shadow: 0 8px 30px rgba(13, 148, 136, 0.16),
                           0 0 0 1px rgba(13, 148, 136, 0.12) inset; }
}

[data-testid="stPlotlyChart"] {
    position: relative;
    background: transparent !important;
    border: 0 !important;
    border-radius: 0;
    padding: 16px 4px 4px;
    overflow: hidden;
    box-shadow: none !important;
    animation: chartReveal 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* Bordure animée néon en haut de chaque graphe */
[data-testid="stPlotlyChart"]::before {
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: linear-gradient(90deg,
        transparent 0%,
        rgba(13, 148, 136, 0) 5%,
        #14b8a6 20%, #5eead4 50%, #14b8a6 80%,
        rgba(13, 148, 136, 0) 95%,
        transparent 100%);
    pointer-events: none;
    z-index: 2;
}

/* Ligne de scan qui traverse le graphe pour effet "LIVE" */
[data-testid="stPlotlyChart"]::after {
    content: "";
    position: absolute;
    top: 0; bottom: 0;
    width: 80px;
    background: linear-gradient(90deg,
        transparent 0%,
        rgba(20, 184, 166, 0.04) 40%,
        rgba(94, 234, 212, 0.10) 50%,
        rgba(20, 184, 166, 0.04) 60%,
        transparent 100%);
    pointer-events: none;
    animation: scanLine 6s ease-in-out infinite;
    z-index: 1;
}

/* Le SVG Plotly doit être au-dessus du scan */
[data-testid="stPlotlyChart"] .main-svg {
    position: relative;
    z-index: 3;
    background: transparent !important;
}
[data-testid="stPlotlyChart"] .plot-container .svg-container .bg {
    fill: transparent !important;
}

/* Tooltip Plotly : look LED dark */
[data-testid="stPlotlyChart"] .hoverlayer .hovertext > rect {
    fill: rgba(10, 26, 31, 0.92) !important;
    stroke: rgba(13, 148, 136, 0.4) !important;
    stroke-width: 1px !important;
    rx: 8px;
}
[data-testid="stPlotlyChart"] .hoverlayer .hovertext text {
    fill: #ffffff !important;
}

/* Selectbox + inputs : transitions douces */
div[data-baseweb="select"] > div {
    transition: border-color 0.18s ease, box-shadow 0.18s ease;
}
div[data-baseweb="select"] > div:hover {
    border-color: rgba(13, 148, 136, 0.5) !important;
    box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.08) !important;
}

/* Topbar / app-shell : élévation subtile au hover */
.app-shell {
    transition: box-shadow 0.3s ease;
}
.app-shell:hover {
    box-shadow: 0 12px 36px rgba(15, 23, 42, 0.10);
}

/* ══════════════ WEATHER ADVISOR — robot agent flottant ══════════════ */
@keyframes robotFloat {
    0%, 100% { transform: translateY(0) rotate(-1deg); }
    50%      { transform: translateY(-10px) rotate(1deg); }
}
@keyframes robotShadow {
    0%, 100% { transform: scaleX(1); opacity: 0.4; }
    50%      { transform: scaleX(0.78); opacity: 0.18; }
}
@keyframes antennaPulse {
    0%, 100% { opacity: 1; filter: drop-shadow(0 0 6px #fbbf24); }
    50%      { opacity: 0.55; filter: drop-shadow(0 0 16px #fbbf24); }
}
@keyframes robotBlink {
    0%, 92%, 100% { transform: scaleY(1); }
    95%           { transform: scaleY(0.05); }
}
@keyframes bubbleIn {
    0%   { opacity: 0; transform: translateX(-20px) scale(0.96); }
    100% { opacity: 1; transform: translateX(0) scale(1); }
}
@keyframes tipFade {
    0%   { opacity: 0; transform: translateY(8px); }
    100% { opacity: 1; transform: translateY(0); }
}

.advisor-card {
    display: flex;
    gap: 28px;
    align-items: stretch;
    margin: 8px 0 24px;
    padding: 28px;
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.78) 0%, rgba(240, 253, 250, 0.55) 100%);
    border: 1px solid rgba(13, 148, 136, 0.18);
    border-radius: 22px;
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    position: relative;
    overflow: hidden;
}
.advisor-card::before {
    content: "";
    position: absolute;
    top: -80px; right: -60px;
    width: 320px; height: 320px;
    background: radial-gradient(circle, rgba(13, 148, 136, 0.10) 0%, transparent 70%);
    pointer-events: none;
    border-radius: 50%;
}

/* ── Le robot ── */
.advisor-left {
    flex: 0 0 140px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    position: relative;
    z-index: 1;
}
.advisor-robot {
    position: relative;
    width: 140px;
    height: 170px;
    display: flex;
    align-items: center;
    justify-content: center;
}
.robot-svg {
    width: 130px;
    height: 165px;
    filter: drop-shadow(0 12px 28px rgba(13, 148, 136, 0.32));
    animation: robotFloat 3.6s ease-in-out infinite;
}
.robot-antenna-light {
    transform-origin: center;
    animation: antennaPulse 1.4s ease-in-out infinite;
}
.robot-eye {
    transform-origin: center;
    animation: robotBlink 4s ease-in-out infinite;
}
.robot-eye:nth-of-type(2) { animation-delay: 0.1s; }
.robot-shadow {
    position: absolute;
    bottom: 6px;
    width: 90px;
    height: 16px;
    background: radial-gradient(ellipse, rgba(15, 23, 42, 0.35) 0%, transparent 70%);
    border-radius: 50%;
    transform-origin: center;
    animation: robotShadow 3.6s ease-in-out infinite;
}

/* ── Bulle de dialogue ── */
.advisor-right {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 14px;
    position: relative;
    z-index: 1;
}

.advisor-bubble {
    position: relative;
    padding: 18px 22px;
    background: #ffffff;
    border: 1.5px solid rgba(13, 148, 136, 0.22);
    border-radius: 18px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
    animation: bubbleIn 0.5s cubic-bezier(0.16, 1, 0.3, 1) 0.2s both;
}
.advisor-bubble-arrow {
    position: absolute;
    left: -10px;
    top: 30px;
    width: 18px;
    height: 18px;
    background: #ffffff;
    border-left: 1.5px solid rgba(13, 148, 136, 0.22);
    border-bottom: 1.5px solid rgba(13, 148, 136, 0.22);
    transform: rotate(45deg);
}

.advisor-meta {
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    color: var(--muted);
    margin-bottom: 8px;
}
.advisor-temp {
    color: #0d9488;
    font-weight: 900;
    font-size: 0.96rem;
}
.advisor-desc {
    color: var(--muted);
    margin-left: 4px;
}

.advisor-main {
    display: flex;
    gap: 14px;
    align-items: flex-start;
}
.advisor-main-icon {
    font-size: 2.4rem;
    line-height: 1;
    flex-shrink: 0;
}
.advisor-main-title {
    color: #0a1a1f;
    font-size: 1.15rem;
    font-weight: 900;
    line-height: 1.2;
    margin-bottom: 4px;
}
.advisor-main-text {
    color: var(--soft-ink);
    font-size: 0.92rem;
    line-height: 1.5;
    font-weight: 600;
}

/* ── Liste des tips secondaires ── */
.advisor-tips {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px;
}
.advisor-tip {
    display: flex;
    gap: 12px;
    padding: 12px 14px;
    background: rgba(255, 255, 255, 0.65);
    border: 1px solid rgba(15, 23, 42, 0.06);
    border-radius: 12px;
    backdrop-filter: blur(6px);
    -webkit-backdrop-filter: blur(6px);
    animation: tipFade 0.4s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.advisor-tip:nth-child(1) { animation-delay: 0.4s; }
.advisor-tip:nth-child(2) { animation-delay: 0.5s; }
.advisor-tip:nth-child(3) { animation-delay: 0.6s; }
.advisor-tip-icon {
    font-size: 1.5rem;
    line-height: 1;
    flex-shrink: 0;
}
.advisor-tip-title {
    color: #0d9488;
    font-size: 0.78rem;
    font-weight: 900;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 3px;
}
.advisor-tip-text {
    color: var(--soft-ink);
    font-size: 0.82rem;
    line-height: 1.45;
    font-weight: 600;
}

/* Responsive : le robot passe au-dessus sur mobile */
@media (max-width: 760px) {
    .advisor-card { flex-direction: column; gap: 18px; padding: 20px; }
    .advisor-left { flex: 0 0 auto; }
    .advisor-bubble-arrow { display: none; }
    .advisor-tips { grid-template-columns: 1fr; }
}

/* ══════════════ M5STACK FEATURES (illustration + capacités) ══════════════ */
@keyframes m5Float {
    0%, 100% { transform: translateY(0) rotate(-2deg); }
    50%      { transform: translateY(-14px) rotate(2deg); }
}
@keyframes m5GlowPulse {
    0%, 100% { opacity: 0.55; transform: scale(1); }
    50%      { opacity: 0.85; transform: scale(1.12); }
}
@keyframes m5LedBlink {
    0%, 78%, 100% { opacity: 1; }
    80%, 86%      { opacity: 0.2; }
}
@keyframes m5WavesGrow {
    0%   { opacity: 0.85; transform: scale(0.7); }
    100% { opacity: 0; transform: scale(1.4); }
}
@keyframes m5SoundPulse {
    0%, 100% { opacity: 0.7; transform: scale(1); }
    50%      { opacity: 0.2; transform: scale(1.3); }
}
@keyframes m5TempBlink {
    0%, 92%, 100% { fill: #ffffff; }
    96%           { fill: #fbbf24; }
}
@keyframes m5FeatSlide {
    0%   { opacity: 0; transform: translateX(20px); }
    100% { opacity: 1; transform: translateX(0); }
}

.m5-features {
    display: grid;
    grid-template-columns: 320px 1fr;
    gap: 36px;
    align-items: center;
    margin: 20px 0 28px;
    padding: 32px 36px;
    background: linear-gradient(135deg, rgba(255,255,255,0.62) 0%, rgba(240,253,250,0.45) 100%);
    border: 1px solid rgba(13, 148, 136, 0.12);
    border-radius: 24px;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 8px 28px rgba(15, 23, 42, 0.06);
    position: relative;
    overflow: hidden;
    animation: fadeInUp 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.m5-features::before {
    content: "";
    position: absolute;
    top: -100px; left: -60px;
    width: 360px; height: 360px;
    background: radial-gradient(circle, rgba(13, 148, 136, 0.10) 0%, transparent 70%);
    pointer-events: none;
    border-radius: 50%;
}

/* ── Illustration M5Stack (gauche) ── */
.m5-device-wrap {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 240px;
}
.m5-device {
    width: 220px;
    height: 240px;
    filter: drop-shadow(0 18px 36px rgba(15, 23, 42, 0.28));
    animation: m5Float 4s ease-in-out infinite;
    position: relative;
    z-index: 2;
}
.m5-glow {
    position: absolute;
    width: 240px;
    height: 240px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(13, 148, 136, 0.35) 0%, transparent 70%);
    filter: blur(20px);
    z-index: 1;
    animation: m5GlowPulse 3.6s ease-in-out infinite;
}
.m5-led { animation: m5LedBlink 2.4s ease-in-out infinite; transform-origin: center; }
.m5-waves > * { transform-origin: 0 32px; animation: m5WavesGrow 2.2s ease-out infinite; }
.m5-waves > *:nth-child(1) { animation-delay: 0s; }
.m5-waves > *:nth-child(2) { animation-delay: 0.35s; }
.m5-waves > *:nth-child(3) { animation-delay: 0.7s; }
.m5-sound > * { transform-origin: 12px 0; animation: m5SoundPulse 1.8s ease-in-out infinite; }
.m5-sound > *:nth-child(2) { animation-delay: 0.4s; }
.m5-temp { animation: m5TempBlink 5s ease-in-out infinite; transform-origin: center; }

/* ── Features list (droite) ── */
.m5-features-list {
    display: flex;
    flex-direction: column;
    gap: 14px;
    position: relative;
    z-index: 1;
}
.m5-features-title {
    margin-bottom: 6px;
}
.m5-features-title .eyebrow {
    color: var(--teal);
    text-transform: uppercase;
    letter-spacing: 0.12em;
    font-size: 0.72rem;
    font-weight: 900;
}
.m5-features-headline {
    margin-top: 4px;
    color: #0a1a1f;
    font-size: 1.5rem;
    font-weight: 900;
    line-height: 1.15;
    letter-spacing: -0.01em;
}
.m5-feature {
    display: flex;
    gap: 14px;
    align-items: flex-start;
    padding: 14px 16px;
    background: rgba(255, 255, 255, 0.72);
    border: 1px solid rgba(15, 23, 42, 0.06);
    border-left: 3px solid #0d9488;
    border-radius: 12px;
    animation: m5FeatSlide 0.5s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.m5-feature:nth-child(2) { animation-delay: 0.10s; }
.m5-feature:nth-child(3) { animation-delay: 0.18s; }
.m5-feature:nth-child(4) { animation-delay: 0.26s; }
.m5-feature:nth-child(5) { animation-delay: 0.34s; }
.m5-feat-icon {
    flex-shrink: 0;
    width: 38px;
    height: 38px;
    display: grid;
    place-items: center;
    border-radius: 10px;
    background: linear-gradient(135deg, rgba(13, 148, 136, 0.14) 0%, rgba(20, 184, 166, 0.06) 100%);
    font-size: 1.4rem;
}
.m5-feat-title {
    color: #0a1a1f;
    font-size: 1rem;
    font-weight: 900;
    margin-bottom: 3px;
}
.m5-feat-text {
    color: var(--soft-ink);
    font-size: 0.9rem;
    line-height: 1.5;
    font-weight: 500;
}
.m5-feat-text b { color: var(--teal); font-weight: 800; }

/* Responsive : pile en colonne sur écran étroit */
@media (max-width: 880px) {
    .m5-features { grid-template-columns: 1fr; gap: 22px; padding: 22px; }
    .m5-device-wrap { min-height: 200px; }
    .m5-device { width: 180px; height: 200px; }
    .m5-glow { width: 200px; height: 200px; }
}

/* ══════════════ TOP ROOM QUIP CARD (pièce préférée + blague) ══════════════ */
@keyframes quipFloat {
    0%, 100% { transform: translateY(0); }
    50%      { transform: translateY(-4px); }
}

.top-room-card {
    display: flex;
    align-items: center;
    gap: 24px;
    margin: 16px 0 22px;
    padding: 22px 28px;
    background: linear-gradient(135deg, rgba(13, 148, 136, 0.10) 0%, rgba(248, 189, 69, 0.10) 100%);
    border: 1px solid rgba(13, 148, 136, 0.18);
    border-left: 5px solid #0d9488;
    border-radius: 18px;
    position: relative;
    overflow: hidden;
    animation: fadeInUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.top-room-card::before {
    content: "";
    position: absolute;
    top: -60px; right: -40px;
    width: 200px; height: 200px;
    background: radial-gradient(circle, rgba(13, 148, 136, 0.20) 0%, transparent 70%);
    pointer-events: none;
    border-radius: 50%;
}
.top-room-icon {
    font-size: 3.8rem;
    line-height: 1;
    flex-shrink: 0;
    filter: drop-shadow(0 6px 18px rgba(13, 148, 136, 0.25));
    animation: quipFloat 3s ease-in-out infinite;
}
.top-room-info { flex: 1; position: relative; z-index: 1; }
.top-room-eyebrow {
    color: #0d9488;
    font-size: 0.72rem;
    font-weight: 900;
    letter-spacing: 0.12em;
}
.top-room-title {
    margin: 6px 0 6px;
    color: #0a1a1f;
    font-size: 1.6rem;
    font-weight: 900;
    letter-spacing: -0.01em;
    line-height: 1.15;
}
.top-room-text {
    color: var(--soft-ink);
    font-size: 0.96rem;
    font-weight: 600;
    line-height: 1.5;
    max-width: 720px;
}
.top-room-meta {
    margin-top: 8px;
    color: var(--muted);
    font-size: 0.78rem;
    font-weight: 600;
}

/* ══════════════ ROOM DIVE TRANSITION (effet immersif "on entre dans la pièce") ══════════════ */
@keyframes diveExit {
    0%, 60%   { opacity: 1; visibility: visible; pointer-events: all; }
    100%      { opacity: 0; visibility: hidden; pointer-events: none; transform: scale(1.3); }
}
@keyframes diveBgPulse {
    0%   { transform: scale(0.5); opacity: 0; filter: blur(20px); }
    25%  { opacity: 1; filter: blur(0); }
    100% { transform: scale(1); opacity: 1; filter: blur(0); }
}
@keyframes diveIcon {
    0%   { opacity: 0; transform: scale(0.2) rotate(-30deg); filter: blur(20px); }
    50%  { opacity: 1; transform: scale(1.25) rotate(8deg); filter: blur(0); }
    75%  { transform: scale(0.95) rotate(-3deg); }
    100% { opacity: 1; transform: scale(1) rotate(0); filter: blur(0); }
}
@keyframes diveText {
    0%   { opacity: 0; transform: translateY(30px); letter-spacing: 0.3em; filter: blur(8px); }
    100% { opacity: 1; transform: translateY(0); letter-spacing: 0.05em; filter: blur(0); }
}

.room-dive {
    position: fixed;
    inset: 0;
    z-index: 99997;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(10, 26, 31, 0.5);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    overflow: hidden;
    animation: diveExit 1.4s cubic-bezier(0.5, 0, 0.75, 0) forwards;
}

/* Le background coloré de la pièce qui s'expanse depuis le centre */
.room-dive-bg {
    position: absolute;
    inset: 0;
    transform-origin: center;
    animation: diveBgPulse 0.9s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.room-dive-content {
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 20px;
    padding: 0 40px;
}

.room-dive-icon {
    font-size: 8rem;
    line-height: 1;
    filter: drop-shadow(0 12px 32px rgba(0,0,0,0.30));
    animation: diveIcon 0.95s cubic-bezier(0.34, 1.56, 0.64, 1) 0.25s both;
}

.room-dive-text {
    text-align: center;
    animation: diveText 0.7s cubic-bezier(0.22, 1, 0.36, 1) 0.55s both;
}

.room-dive-eyebrow {
    color: rgba(10, 26, 31, 0.65);
    font-size: 0.8rem;
    font-weight: 900;
    letter-spacing: 0.14em;
    text-shadow: 0 1px 3px rgba(255,255,255,0.4);
}

.room-dive-title {
    margin-top: 8px;
    color: #0a1a1f;
    font-size: clamp(2.6rem, 6vw, 4.4rem);
    font-weight: 900;
    line-height: 1;
    letter-spacing: -0.02em;
    text-shadow: 0 2px 8px rgba(255,255,255,0.5);
}

/* ══════════════ PAGE TRANSITION SPINNER ══════════════ */
@keyframes ptOverlayOut {
    0%, 70%   { opacity: 1; visibility: visible; pointer-events: all; }
    100%      { opacity: 0; visibility: hidden; pointer-events: none; }
}
@keyframes ptIconRoll {
    0%   { transform: translateX(0); }
    100% { transform: translateX(-50%); }   /* 50% = pile la moitié du track dupliqué */
}
@keyframes ptCardPop {
    0%   { transform: scale(0.85); opacity: 0; }
    55%  { transform: scale(1.04); opacity: 1; }
    100% { transform: scale(1); opacity: 1; }
}
@keyframes ptDots {
    0%   { content: ""; }
    25%  { content: "."; }
    50%  { content: ".."; }
    75%  { content: "..."; }
    100% { content: ""; }
}

.page-transition {
    position: fixed;
    inset: 0;
    z-index: 99998;
    display: flex;
    align-items: center;
    justify-content: center;
    background:
        radial-gradient(circle at 30% 40%, rgba(13, 148, 136, 0.20), transparent 60%),
        radial-gradient(circle at 70% 60%, rgba(248, 189, 69, 0.12), transparent 60%),
        rgba(248, 250, 250, 0.82);
    backdrop-filter: blur(12px) saturate(120%);
    -webkit-backdrop-filter: blur(12px) saturate(120%);
    animation: ptOverlayOut 1.4s ease-out forwards;
}

.page-transition-card {
    padding: 32px 44px;
    background: #ffffff;
    border-radius: 26px;
    border: 1px solid rgba(13, 148, 136, 0.18);
    box-shadow:
        0 1px 3px rgba(15, 23, 42, 0.06),
        0 14px 30px rgba(15, 23, 42, 0.10),
        0 40px 80px rgba(15, 23, 42, 0.22);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 18px;
    animation: ptCardPop 0.55s cubic-bezier(0.34, 1.56, 0.64, 1) both;
}

/* WRAPPER : fenêtre visible (overflow hidden + mask) */
.pt-icons-wrap {
    width: 260px;
    height: 86px;
    overflow: hidden;
    mask-image: linear-gradient(90deg, transparent 0%, black 18%, black 82%, transparent 100%);
    -webkit-mask-image: linear-gradient(90deg, transparent 0%, black 18%, black 82%, transparent 100%);
}

/* TRACK : ligne d'icônes qui défile (largeur = 12 icônes × 70px = 840px) */
.pt-icons-track {
    display: flex;
    width: 840px;
    height: 86px;
    animation: ptIconRoll 3.2s linear infinite;
    will-change: transform;
}
.pt-icons-track span {
    flex: 0 0 70px;
    height: 86px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 2.8rem;
    line-height: 1;
    filter: drop-shadow(0 4px 8px rgba(13, 148, 136, 0.20));
}

.pt-text {
    color: #0d9488;
    font-size: 0.88rem;
    font-weight: 900;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    position: relative;
    min-width: 130px;
    text-align: center;
}
.pt-text::after {
    content: "...";
    display: inline-block;
    width: 1em;
    text-align: left;
    animation: ptDots 1.2s steps(1, end) infinite;
}

/* ══════════════ PLAN DE LA MAISON (page Maison) ══════════════ */
@keyframes fpRoomBreathe {
    0%, 100% { filter: saturate(1) brightness(1); }
    50%      { filter: saturate(1.20) brightness(1.06); }
}
@keyframes fpIconFloat {
    0%, 100% { transform: translateY(0); }
    50%      { transform: translateY(-4px); }
}
@keyframes fpAlertPulse {
    0%, 100% { box-shadow: inset 0 0 0 4px #c24135, 0 0 0 0 rgba(194, 65, 53, 0.4); }
    50%      { box-shadow: inset 0 0 0 4px #c24135, 0 0 0 12px rgba(194, 65, 53, 0); }
}

/* ── Card extérieure (papier architecte) ── */
.floorplan-card {
    position: relative;
    margin: 8px 0 22px;
    padding: 24px 28px 28px;
    background: #f8f9f4;
    border: 2px solid rgba(13, 148, 136, 0.18);
    border-radius: 18px;
    box-shadow:
        0 1px 3px rgba(15, 23, 42, 0.05),
        0 16px 40px rgba(15, 23, 42, 0.10);
    animation: fadeInUp 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
    overflow: hidden;
}
.floorplan-card::before,
.floorplan-card::after {
    content: "";
    position: absolute;
    width: 28px; height: 28px;
    border: 2px solid #1a2530;
    pointer-events: none;
}
.floorplan-card::before { top: 12px; left: 12px; border-right: 0; border-bottom: 0; }
.floorplan-card::after  { bottom: 12px; right: 12px; border-left: 0; border-top: 0; }

.floorplan-meta {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin: 0 0 18px;
    padding: 0 12px;
}
.floorplan-title {
    font-size: 0.88rem;
    font-weight: 900;
    letter-spacing: 0.32em;
    color: #1a2530;
}
.floorplan-sub {
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.10em;
    color: var(--muted);
}

/* ── Blueprint : fond papier + cadre mural ── */
.floorplan-blueprint {
    position: relative;
    padding: 18px;
    background:
        linear-gradient(rgba(13, 148, 136, 0.10) 1px, transparent 1px) 0 0 / 20px 20px,
        linear-gradient(90deg, rgba(13, 148, 136, 0.10) 1px, transparent 1px) 0 0 / 20px 20px,
        #f0eee4;
    border: 3px solid rgba(26, 37, 48, 0.18);
    border-radius: 12px;
    box-shadow: inset 0 2px 12px rgba(26, 37, 48, 0.08);
}

/* Le SVG plan */
.floorplan {
    width: 100%;
    height: auto;
    display: block;
}

/* Pièce SVG : hover */
.fp-room {
    cursor: pointer;
    transition: filter 0.3s ease, transform 0.3s ease;
    transform-origin: center center;
}
.fp-room:hover {
    filter: brightness(1.08) drop-shadow(0 8px 18px rgba(15, 23, 42, 0.25));
}

/* Animations : pulse heatmap subtil sur les pièces */
.fp-room rect:first-child {
    animation: fpRoomBreathe 5s ease-in-out infinite;
}
.fp-room:nth-of-type(2) rect:first-child { animation-delay: 0.6s; }
.fp-room:nth-of-type(3) rect:first-child { animation-delay: 1.2s; }
.fp-room:nth-of-type(4) rect:first-child { animation-delay: 1.8s; }
.fp-room:nth-of-type(5) rect:first-child { animation-delay: 2.4s; }

/* Pièce chaude (alerte) — clignote rouge */
.fp-room-hot rect:first-child {
    animation: fpRoomBreathe 5s ease-in-out infinite,
               fpAlertPulse 1.6s ease-in-out infinite;
}
@keyframes fpAlertPulse {
    0%, 100% { filter: saturate(1.2) brightness(1.05); }
    50%      { filter: saturate(1.5) brightness(1.18) drop-shadow(0 0 20px rgba(239, 68, 68, 0.6)); }
}

/* Légende thermique en bas */
.floorplan-legend {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 16px auto 0;
    padding: 10px 18px;
    background: rgba(255, 255, 255, 0.85);
    border: 1px solid rgba(26, 37, 48, 0.18);
    border-radius: 10px;
    width: fit-content;
    box-shadow: 0 2px 8px rgba(26, 37, 48, 0.06);
}
.fp-legend-label {
    font-size: 0.84rem;
    font-weight: 900;
    color: #1a2530;
    letter-spacing: 0.05em;
}
.fp-legend-bar {
    width: 240px;
    height: 14px;
    border-radius: 7px;
    background: linear-gradient(90deg,
        rgb(96, 165, 250)  0%,
        rgb(52, 211, 153) 33%,
        rgb(251, 191, 36) 66%,
        rgb(239, 68, 68) 100%);
    border: 1.5px solid #1a2530;
    box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.15);
}

/* ══════════════ ROOM DETAIL — scène par pièce ══════════════ */
/* Animation "Zoom dans la carte" : on rentre littéralement dedans */
@keyframes zoomInCard {
    0%   { opacity: 0; transform: scale(0.55) translateY(60px); filter: blur(28px); }
    40%  { opacity: 0.85; transform: scale(0.96) translateY(8px); filter: blur(6px); }
    70%  { opacity: 1; transform: scale(1.015) translateY(-2px); filter: blur(0); }
    100% { opacity: 1; transform: scale(1) translateY(0); filter: blur(0); }
}
@keyframes warpContentFade {
    0%   { opacity: 0; transform: translateY(40px) scale(0.92); filter: blur(8px); }
    100% { opacity: 1; transform: translateY(0) scale(1); filter: blur(0); }
}
@keyframes pageLanding {
    0%   { opacity: 0; transform: translateY(30px); }
    100% { opacity: 1; transform: translateY(0); }
}
@keyframes bgFloat {
    0%, 100% { background-position: 0% 50%, 100% 50%; }
    50%      { background-position: 100% 50%, 0% 50%; }
}
@keyframes iconBurst {
    0%   { opacity: 0; transform: scale(0.3) rotate(-20deg); filter: blur(10px); }
    50%  { opacity: 1; transform: scale(1.18) rotate(6deg); filter: blur(0); }
    75%  { transform: scale(0.96) rotate(-2deg); }
    100% { opacity: 1; transform: scale(1) rotate(0); filter: blur(0); }
}

.room-detail-scene {
    position: relative;
    min-height: 260px;
    border-radius: 28px;
    overflow: hidden;
    margin: 8px 0 18px;
    background-size: 200% 200%;
    animation:
        zoomInCard 0.95s cubic-bezier(0.22, 1, 0.36, 1) both,
        bgFloat 16s ease-in-out infinite;
    transform-origin: center center;
}

/* Overlay glass au-dessus du gradient pour rendre le texte lisible */
.room-detail-overlay {
    position: absolute;
    inset: 0;
    background:
        radial-gradient(ellipse at 80% 20%, rgba(255,255,255,0.40) 0%, transparent 50%),
        linear-gradient(180deg, rgba(255,255,255,0.08) 0%, rgba(255,255,255,0.18) 100%);
    backdrop-filter: blur(2px);
    -webkit-backdrop-filter: blur(2px);
}

.room-detail-content {
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    gap: 28px;
    padding: 40px 44px;
    animation: warpContentFade 0.7s cubic-bezier(0.16, 1, 0.3, 1) 0.45s both;
}

.room-detail-icon {
    font-size: 6.2rem;
    line-height: 1;
    filter: drop-shadow(0 10px 24px rgba(0,0,0,0.20));
    animation: iconBurst 0.9s cubic-bezier(0.34, 1.56, 0.64, 1) 0.55s both;
}

.room-detail-info { flex: 1; }

.room-detail-eyebrow {
    color: rgba(15, 23, 42, 0.70);
    font-size: 0.74rem;
    font-weight: 900;
    letter-spacing: 0.14em;
    text-shadow: 0 1px 2px rgba(255,255,255,0.4);
}

.room-detail-title {
    margin: 6px 0 14px;
    color: #0a1a1f;
    font-size: clamp(2.2rem, 4.5vw, 3.6rem);
    font-weight: 900;
    line-height: 1;
    letter-spacing: -0.02em;
    text-shadow: 0 2px 6px rgba(255,255,255,0.5);
}

.room-detail-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}

.room-detail-chip {
    padding: 7px 13px;
    background: rgba(255, 255, 255, 0.72);
    border: 1px solid rgba(15, 23, 42, 0.10);
    border-radius: 999px;
    color: #0a1a1f;
    font-size: 0.78rem;
    font-weight: 700;
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
}

/* Stack des recommandations */
.reco-stack {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin: 8px 0 16px;
}
.reco-row {
    display: flex;
    align-items: baseline;
    gap: 12px;
    padding: 14px 18px;
    background: rgba(255, 255, 255, 0.86);
    border: 1px solid rgba(13, 148, 136, 0.18);
    border-left: 4px solid #0d9488;
    border-radius: 12px;
    animation: warpContentFade 0.5s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.reco-row:nth-child(2) { animation-delay: 0.05s; }
.reco-row:nth-child(3) { animation-delay: 0.10s; }
.reco-row:nth-child(4) { animation-delay: 0.15s; }
.reco-row-label {
    flex-shrink: 0;
    color: #0d9488;
    font-weight: 900;
    font-size: 0.84rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    min-width: 110px;
}
.reco-row-text {
    color: var(--soft-ink);
    font-weight: 600;
    line-height: 1.5;
    font-size: 0.95rem;
}

/* Carte room cliquable : curseur + plus grande */
.room-card-clickable {
    cursor: pointer;
    position: relative;
}
.room-card-big {
    min-height: 360px !important;
    padding: 28px 26px !important;
    border-width: 2px !important;
}
.room-card-big .room-name {
    font-size: 1.5rem !important;
    margin-bottom: 4px;
}
.room-card-big .room-score {
    font-size: 2.4rem !important;
}
.room-card-big .room-metrics {
    font-size: 0.95rem !important;
    margin: 12px 0 14px;
}
.room-card-big .progress {
    height: 10px;
    margin: 22px 0 14px;
}
.room-card-big .room-reco {
    padding: 14px 16px;
}
.room-card-big .reco-item {
    font-size: 0.88rem;
    line-height: 1.5;
}

/* ══════════════ MAISON — légende thermique sous le plan ══════════════ */
.maison-legend-wrap {
    display: flex;
    align-items: center;
    gap: 14px;
    justify-content: center;
    margin: 18px auto 8px;
    padding: 12px 22px;
    max-width: 620px;
    background: rgba(255, 255, 255, 0.65);
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 999px;
    backdrop-filter: blur(10px);
    box-shadow: 0 8px 22px rgba(15, 23, 42, 0.08);
}
.maison-legend-label {
    font-size: 0.78rem;
    font-weight: 800;
    color: #475569;
    letter-spacing: 0.04em;
}
.maison-legend-bar {
    flex: 1;
    height: 10px;
    border-radius: 999px;
    background: linear-gradient(90deg,
        #2563eb 0%,
        #06b6d4 25%,
        #16a34a 45%,
        #eab308 70%,
        #f97316 88%,
        #dc2626 100%);
    box-shadow: inset 0 1px 2px rgba(0,0,0,0.10);
}
.maison-legend-hint {
    font-size: 0.78rem;
    font-weight: 700;
    color: #0d9488;
    margin-left: 8px;
    white-space: nowrap;
}
@media (max-width: 640px) {
    .maison-legend-hint { display: none; }
}

/* ══════════════ ROOM CELL — card cliquable entièrement ══════════════ */
/* Cibles : seulement les st.container avec key="roomcell_..." (data-testid="st-key-roomcell_...") */

/* ── Stagger : alterne haut/bas pour effet désordonné ── */
.roomwrap-up   { margin-top: 0 !important; }
.roomwrap-down { margin-top: 36px !important; }

/* ══════════════ CARDS EN ALERTE ROUGE (tone=bad) ══════════════ */
@keyframes alertPulse {
    0%, 100% {
        box-shadow:
            0 8px 22px rgba(194, 65, 53, 0.30),
            0 0 0 0 rgba(194, 65, 53, 0.55);
    }
    50% {
        box-shadow:
            0 14px 36px rgba(194, 65, 53, 0.40),
            0 0 0 18px rgba(194, 65, 53, 0);
    }
}
@keyframes alertBadge {
    0%, 100% { opacity: 1; transform: scale(1); }
    50%      { opacity: 0.55; transform: scale(1.18); }
}
@keyframes alertStripeMove {
    0%   { background-position: 0 0; }
    100% { background-position: 28px 0; }
}
@keyframes alertGlowBg {
    0%, 100% { background-color: rgba(254, 226, 226, 0.42); }
    50%      { background-color: rgba(254, 202, 202, 0.55); }
}

/* Container alerte : pulse rouge + halo */
.roomwrap-alert .room-card-big {
    border: 0 !important;
    border-left: 6px solid #c24135 !important;
    background:
        linear-gradient(135deg, rgba(254, 226, 226, 0.60) 0%, rgba(255, 245, 245, 0.92) 60%) !important;
    animation:
        alertPulse 1.6s ease-in-out infinite,
        alertGlowBg 2.4s ease-in-out infinite;
    position: relative;
    overflow: hidden;
}

/* Bandeau "ALERTE" en haut de la card alerte */
.roomwrap-alert .room-card-big::after {
    content: "⚠  ATTENTION REQUISE  ⚠";
    position: absolute;
    top: 0; left: 0; right: 0;
    padding: 6px 14px;
    background:
        repeating-linear-gradient(
            -45deg,
            #c24135 0,
            #c24135 14px,
            #a53028 14px,
            #a53028 28px
        );
    background-size: 28px 28px;
    animation: alertStripeMove 0.8s linear infinite;
    color: #ffffff;
    font-size: 0.72rem;
    font-weight: 900;
    letter-spacing: 0.20em;
    text-align: center;
    text-shadow: 0 1px 2px rgba(0,0,0,0.3);
    z-index: 5;
    pointer-events: none;
}

/* Décale le contenu vers le bas pour laisser place au bandeau */
.roomwrap-alert .room-card-big > * {
    margin-top: 0;
}
.roomwrap-alert .room-top {
    margin-top: 28px !important;
}

/* Icône warning à côté du nom de pièce */
.roomwrap-alert .room-name {
    color: #c24135 !important;
}
.roomwrap-alert .room-name::before {
    content: "🚨 ";
    margin-right: 4px;
    display: inline-block;
    animation: alertBadge 1s ease-in-out infinite;
}

/* Score "bad" devient encore plus marqué */
.roomwrap-alert .room-score-bad {
    color: #c24135 !important;
    text-shadow: 0 0 16px rgba(194, 65, 53, 0.55);
    font-size: 2.7rem !important;
}

/* Bloc reco renforcé en rouge sur alerte */
.roomwrap-alert .room-reco {
    background: rgba(194, 65, 53, 0.10) !important;
    border-color: rgba(194, 65, 53, 0.35) !important;
}
.roomwrap-alert .reco-title {
    color: #c24135 !important;
}

/* Bouton CTA "Ouvrir" devient rouge sur card alerte */
.roomwrap-alert + .roomcta-marker + div [data-testid="stButton"] button,
.roomwrap-alert .stButton button[kind="primary"] {
    background: linear-gradient(135deg, #c24135 0%, #931f1f 100%) !important;
    box-shadow: 0 10px 26px rgba(194, 65, 53, 0.45) !important;
}
.roomwrap-alert + .roomcta-marker + div [data-testid="stButton"] button:hover {
    background: linear-gradient(135deg, #d4564a 0%, #c24135 100%) !important;
    box-shadow: 0 14px 34px rgba(194, 65, 53, 0.55) !important;
}

/* ── HOVER spectaculaire sur la card (uniquement la cellule survolée) ── */
@keyframes shimmerSweep {
    0%   { transform: translateX(-100%); }
    100% { transform: translateX(200%); }
}
@keyframes hintBounce {
    0%, 100% { transform: translateX(0); }
    50%      { transform: translateX(4px); }
}

.roomwrap .room-card-big {
    cursor: pointer;
    position: relative;
    overflow: hidden;
    transition:
        transform 0.32s cubic-bezier(0.16, 1, 0.3, 1),
        box-shadow 0.32s cubic-bezier(0.16, 1, 0.3, 1),
        border-color 0.32s ease;
    z-index: 1;
}

/* Bande brillante qui balaie au hover */
.roomwrap .room-card-big::before {
    content: "";
    position: absolute;
    top: 0; bottom: 0;
    left: -50%;
    width: 50%;
    background: linear-gradient(105deg,
        transparent 0%,
        rgba(255, 255, 255, 0.6) 50%,
        transparent 100%);
    transform: translateX(-100%);
    pointer-events: none;
    z-index: 2;
}

.roomwrap:hover .room-card-big {
    transform: translateY(-10px) scale(1.02);
    border-color: rgba(13, 148, 136, 0.50) !important;
    box-shadow:
        0 1px 3px rgba(15, 23, 42, 0.08),
        0 24px 48px rgba(15, 23, 42, 0.18),
        0 0 0 1px rgba(13, 148, 136, 0.20) inset;
}
.roomwrap:hover .room-card-big::before {
    animation: shimmerSweep 0.9s cubic-bezier(0.4, 0, 0.2, 1);
}

/* Hint "Cliquer pour ouvrir" */
.room-card-hint {
    margin-top: 16px;
    padding-top: 14px;
    border-top: 1px dashed rgba(13, 148, 136, 0.20);
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 6px;
    color: #0d9488;
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    opacity: 0.55;
    transition: opacity 0.25s ease, gap 0.25s ease;
}
.hint-arrow {
    display: inline-block;
    transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1);
}
.roomwrap:hover .room-card-hint {
    opacity: 1;
    gap: 10px;
}
.roomwrap:hover .hint-arrow {
    transform: translateX(6px);
    animation: hintBounce 0.6s ease-in-out infinite;
}

/* ── MODE B (fallback) : hover direct sur .room-card-big sans container key ── */
.room-card-big {
    cursor: pointer;
    position: relative;
    overflow: hidden;
    transition:
        transform 0.32s cubic-bezier(0.16, 1, 0.3, 1),
        box-shadow 0.32s cubic-bezier(0.16, 1, 0.3, 1),
        border-color 0.32s ease;
}
.room-card-big::before {
    content: "";
    position: absolute;
    top: 0; bottom: 0;
    left: -50%;
    width: 50%;
    background: linear-gradient(105deg,
        transparent 0%,
        rgba(255, 255, 255, 0.6) 50%,
        transparent 100%);
    transform: translateX(-100%);
    pointer-events: none;
    z-index: 2;
}
.room-card-big:hover {
    transform: translateY(-10px) scale(1.02);
    border-color: rgba(13, 148, 136, 0.50) !important;
    box-shadow:
        0 1px 3px rgba(15, 23, 42, 0.08),
        0 24px 48px rgba(15, 23, 42, 0.18),
        0 0 0 1px rgba(13, 148, 136, 0.20) inset;
}
.room-card-big:hover::before {
    animation: shimmerSweep 0.9s cubic-bezier(0.4, 0, 0.2, 1);
}

/* CTA "Ouvrir <pièce> →" en mode B */
.roomcta-marker { height: 0; padding: 0; margin: 0; }
[data-testid="element-container"]:has(.roomcta-marker) + [data-testid="element-container"] button[kind="primary"],
[data-testid="element-container"]:has(.roomcta-marker) + [data-testid="element-container"] button[data-testid="stBaseButton-primary"] {
    margin-top: -10px !important;
    width: 100% !important;
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%) !important;
    color: #ffffff !important;
    border: 0 !important;
    border-radius: 12px !important;
    box-shadow: 0 10px 26px rgba(15, 118, 110, 0.32) !important;
    font-weight: 800 !important;
    font-size: 0.92rem !important;
    padding: 14px 18px !important;
    min-height: 48px !important;
    transition: transform 0.18s ease, box-shadow 0.18s ease, background 0.18s ease !important;
}
[data-testid="element-container"]:has(.roomcta-marker) + [data-testid="element-container"] button:hover {
    background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%) !important;
    transform: translateY(-3px) !important;
    box-shadow: 0 14px 34px rgba(15, 118, 110, 0.42) !important;
}

/* Hint au-dessus du bouton (mode A) */
.room-card-hint-outer {
    margin-top: -8px;
    margin-bottom: 4px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 6px;
    color: #0d9488;
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    opacity: 0.55;
    transition: opacity 0.25s ease, gap 0.25s ease;
}
.roomwrap:hover .room-card-hint-outer {
    opacity: 1;
    gap: 10px;
}

/* ══════════════ PAGE-HERO (titre de page) ══════════════ */
.page-hero {
    margin: 22px 0 18px;
    padding: 28px 32px;
    background: linear-gradient(135deg, rgba(13,148,136,0.08) 0%, rgba(248,189,69,0.05) 100%);
    border: 1px solid rgba(13, 148, 136, 0.12);
    border-radius: 18px;
    position: relative;
    overflow: hidden;
    animation: fadeInUp 0.5s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.page-hero::before {
    content: "";
    position: absolute;
    top: -50px; right: -30px;
    width: 180px; height: 180px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(13,148,136,0.18) 0%, transparent 70%);
    pointer-events: none;
}
.page-hero-eyebrow {
    color: #0d9488;
    text-transform: uppercase;
    letter-spacing: 0.16em;
    font-size: 0.74rem;
    font-weight: 900;
}
.page-hero-title {
    margin: 6px 0 8px;
    color: #0a1a1f;
    font-size: clamp(1.6rem, 3.4vw, 2.4rem);
    font-weight: 900;
    line-height: 1.05;
    letter-spacing: -0.01em;
}
.page-hero-text {
    color: var(--soft-ink);
    font-size: 0.96rem;
    font-weight: 600;
    max-width: 720px;
    line-height: 1.5;
}

/* ══════════════ TOP NAV (Linear/Stripe style — pro corporate) ══════════════ */
.topnav {
    margin: 0 0 6px;
    padding: 0;
    animation: fadeInUp 0.4s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* ── Brand (logo + nom de l'entreprise) ── */
.topnav-brand {
    display: inline-flex;
    align-items: center;
    gap: 12px;
    text-decoration: none !important;
    color: inherit !important;
    transition: opacity 0.18s ease;
    padding: 4px 6px;
}
.topnav-brand:hover { opacity: 0.85; }

.topnav-logo {
    width: 58px;
    height: 58px;
    border-radius: 14px;
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%);
    display: grid;
    place-items: center;
    flex-shrink: 0;
    box-shadow: 0 6px 18px rgba(15, 118, 110, 0.32);
}
.topnav-logo svg { width: 30px; height: 30px; }

.topnav-brand-text {
    display: flex;
    flex-direction: column;
    line-height: 1.05;
}
.topnav-brand-name {
    color: #0a1a1f;
    font-size: 1.35rem;
    font-weight: 900;
    letter-spacing: 0.10em;
    line-height: 1.1;
}
.topnav-brand-sub {
    margin-top: 5px;
    color: var(--muted);
    font-size: 0.82rem;
    font-weight: 600;
    letter-spacing: 0.04em;
}

/* ── Nav links (text only, underline actif) ── */
.topnav-links {
    display: flex;
    align-items: center;
    gap: 4px;
}

.navlink {
    position: relative;
    padding: 9px 16px;
    text-decoration: none !important;
    color: var(--muted) !important;
    font-size: 0.86rem;
    font-weight: 700;
    letter-spacing: 0.01em;
    border-radius: 8px;
    transition: color 0.18s ease, background 0.18s ease;
}
.navlink:hover {
    color: #0a1a1f !important;
    background: rgba(15, 23, 42, 0.04);
}

/* Indicateur actif : barre teal sous le lien + texte teal */
.navlink-active {
    color: #0d9488 !important;
    background: transparent !important;
}
.navlink-active::after {
    content: "";
    position: absolute;
    left: 16px;
    right: 16px;
    bottom: 0;
    height: 2px;
    background: linear-gradient(90deg, #0d9488 0%, #14b8a6 100%);
    border-radius: 2px 2px 0 0;
}
.navlink-active:hover {
    color: #115e59 !important;
    background: transparent !important;
}

/* Responsive : nav passe en sous-ligne sur mobile */
@media (max-width: 760px) {
    .topnav-inner { flex-direction: column; align-items: flex-start; gap: 12px; padding: 14px 16px; }
    .topnav-links { width: 100%; justify-content: space-between; gap: 2px; }
    .navlink { padding: 8px 10px; font-size: 0.78rem; }
}

/* ── Nav texte avec underline (style Linear / Stripe) ── */
/* Sélecteur GLOBAL : tous les boutons natifs Streamlit type secondary/primary
   prennent le look "text link". Les exceptions (chat send, refresh) sont overridées
   plus loin avec une spécificité plus haute. */

button[data-testid="stBaseButton-secondary"],
.stButton button[kind="secondary"] {
    background: transparent !important;
    color: var(--muted) !important;
    border: 0 !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    font-weight: 700 !important;
    font-size: 0.92rem !important;
    padding: 12px 10px !important;
    min-height: 42px !important;
    transition: color 0.18s ease, background 0.18s ease !important;
    margin: 0 !important;
}
button[data-testid="stBaseButton-secondary"]:hover,
.stButton button[kind="secondary"]:hover {
    color: #0a1a1f !important;
    background: rgba(15, 23, 42, 0.03) !important;
    transform: none !important;
}

/* Bouton actif (primary) : teal + underline */
button[data-testid="stBaseButton-primary"],
.stButton button[kind="primary"] {
    background: transparent !important;
    color: #0d9488 !important;
    border: 0 !important;
    border-radius: 0 !important;
    box-shadow: inset 0 -3px 0 0 #0d9488 !important;
    font-weight: 800 !important;
    font-size: 0.92rem !important;
    padding: 12px 10px !important;
    min-height: 42px !important;
    transition: color 0.18s ease, background 0.18s ease !important;
    margin: 0 !important;
}
button[data-testid="stBaseButton-primary"]:hover,
.stButton button[kind="primary"]:hover {
    background: rgba(13, 148, 136, 0.05) !important;
    color: #115e59 !important;
    box-shadow: inset 0 -3px 0 0 #115e59 !important;
    transform: none !important;
}

/* Container de la nav row : juste une border-bottom subtile */
.topnav-tabs-marker { height: 0; padding: 0; margin: 0; visibility: hidden; }
.topnav-tabs-marker + div [data-testid="stHorizontalBlock"],
.topnav ~ div [data-testid="stHorizontalBlock"]:first-of-type {
    border-bottom: 1px solid rgba(15, 23, 42, 0.08) !important;
}

/* ── OVERRIDE : bouton SEND du chat reste en pill teal ── */
[data-baseweb="popover"] button[data-testid="stBaseButton-primary"],
[data-baseweb="popover"] .stButton button[kind="primary"],
[data-baseweb="popover"] [data-testid="stForm"] button {
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%) !important;
    color: #ffffff !important;
    border: 0 !important;
    border-radius: 22px !important;
    box-shadow: 0 4px 14px rgba(15, 118, 110, 0.25) !important;
    font-weight: 800 !important;
    font-size: 0.88rem !important;
    padding: 10px 18px !important;
    min-height: 40px !important;
}
[data-baseweb="popover"] button[data-testid="stBaseButton-primary"]:hover,
[data-baseweb="popover"] [data-testid="stForm"] button:hover {
    transform: translateY(-1px) !important;
    background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%) !important;
    color: #ffffff !important;
    box-shadow: 0 6px 18px rgba(15, 118, 110, 0.32) !important;
}

.hero {
    position: relative;
    display: grid;
    grid-template-columns: minmax(0, 1.12fr) minmax(360px, 0.88fr);
    min-height: 420px;
    overflow: visible;
    border: 0;
    border-radius: 0;
    background: transparent;
    padding: 8px 0 24px;
    /* Subtil halo radial centré pour donner du volume sans box */
    box-shadow: none;
}
/* Halo radial doux derrière le hero (vie sans contour rigide) */
.hero::before {
    content: "";
    position: absolute;
    inset: -10% -5% -10% -5%;
    background: radial-gradient(ellipse at 30% 50%, rgba(13, 148, 136, 0.10) 0%, transparent 55%),
                radial-gradient(ellipse at 80% 60%, rgba(248, 189, 69, 0.10) 0%, transparent 55%);
    pointer-events: none;
    z-index: 0;
    filter: blur(40px);
}
.hero > * { position: relative; z-index: 1; }

.hero-copy {
    padding: 48px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}

.eyebrow {
    color: var(--teal);
    text-transform: uppercase;
    letter-spacing: 0.1em;
    font-size: 0.875rem;
    font-weight: 800;
    margin-bottom: 12px;
}

.hero h1 {
    margin: 0;
    color: var(--ink);
    font-size: clamp(2.5rem, 5vw, 4rem);
    line-height: 1.1;
    letter-spacing: -0.03em;
    font-weight: 900;
}

.hero-text {
    max-width: 600px;
    margin-top: 24px;
    color: var(--soft-ink);
    font-size: 1.125rem;
    line-height: 1.6;
}

.hero-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-top: 40px;
}

.chip {
    padding: 8px 16px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.9);
    color: var(--soft-ink);
    font-size: 0.875rem;
    font-weight: 700;
    backdrop-filter: blur(4px);
    box-shadow: var(--shadow-sm);
}

.scene {
    position: relative;
    min-height: 420px;
    overflow: hidden;
    border: 0;
    border-radius: 28px;
    margin: 0 0 0 8px;
    background: linear-gradient(180deg, rgba(186,230,253,0.65) 0%, rgba(254,243,199,0.55) 62%, rgba(220,252,231,0.65) 100%);
    /* Estompe seulement les bords externes pour fondre dans le fond animé */
    -webkit-mask-image: radial-gradient(ellipse 95% 92% at center,
        black 78%,
        transparent 100%);
    mask-image: radial-gradient(ellipse 95% 92% at center,
        black 78%,
        transparent 100%);
}

/* Variante "scene seule" pour la page Météo : pleine largeur, plus haute */
.scene-solo {
    margin: 8px 0 22px !important;
    min-height: 480px;
    border-radius: 32px;
    animation: fadeInUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.scene-rain {
    background: linear-gradient(180deg, #94a3b8 0%, #cbd5e1 58%, #e2e8f0 100%);
}

.scene-cloud {
    background: linear-gradient(180deg, #e2e8f0 0%, #f8fafc 58%, #f1f5f9 100%);
}

.sun {
    position: absolute;
    width: 140px;
    height: 140px;
    left: 48px;
    top: 48px;
    border-radius: 999px;
    background: #fbbf24;
    box-shadow: 0 0 0 24px rgba(251, 191, 36, 0.15), 0 0 80px rgba(251, 191, 36, 0.4);
    animation: floatSun 8s ease-in-out infinite;
}

@keyframes floatSun {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(12px); }
}

.cloud {
    position: absolute;
    width: 220px;
    height: 76px;
    right: 48px;
    top: 110px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.95);
    box-shadow: 0 20px 40px rgba(0, 0, 0, 0.08);
    animation: driftCloud 12s ease-in-out infinite;
}

.cloud:before,
.cloud:after {
    content: "";
    position: absolute;
    border-radius: 999px;
    background: inherit;
}

.cloud:before {
    width: 96px;
    height: 96px;
    left: 30px;
    top: -45px;
}

.cloud:after {
    width: 116px;
    height: 116px;
    right: 32px;
    top: -60px;
}

.cloud.small {
    width: 140px;
    height: 48px;
    left: 72px;
    right: auto;
    top: 240px;
    opacity: 0.7;
    animation-duration: 15s;
}

.cloud.small:before {
    width: 60px;
    height: 60px;
    left: 24px;
    top: -30px;
}

.cloud.small:after {
    width: 70px;
    height: 70px;
    right: 20px;
    top: -36px;
}

@keyframes driftCloud {
    0%, 100% { transform: translateX(0); }
    50% { transform: translateX(-30px); }
}

.rain {
    position: absolute;
    right: 68px;
    top: 190px;
    width: 200px;
    height: 130px;
    opacity: 0;
}

.scene-rain .rain {
    opacity: 1;
}

.drop {
    position: absolute;
    width: 3px;
    height: 32px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.6);
    animation: rainDrop 0.8s linear infinite;
}

.drop:nth-child(1) { left: 12px; animation-delay: 0.00s; }
.drop:nth-child(2) { left: 50px; animation-delay: 0.15s; }
.drop:nth-child(3) { left: 90px; animation-delay: 0.30s; }
.drop:nth-child(4) { left: 130px; animation-delay: 0.08s; }
.drop:nth-child(5) { left: 170px; animation-delay: 0.22s; }

@keyframes rainDrop {
    0% { transform: translateY(-20px); opacity: 0; }
    20% { opacity: 1; }
    100% { transform: translateY(100px); opacity: 0; }
}

.weather-card {
    position: absolute;
    left: 32px;
    right: 32px;
    bottom: 32px;
    padding: 24px;
    border: 1px solid rgba(255, 255, 255, 0.4);
    border-radius: var(--radius);
    background: rgba(255, 255, 255, 0.7);
    backdrop-filter: blur(20px);
    box-shadow: var(--shadow-lg);
}

.weather-label,
.card-label,
.section-label {
    color: var(--muted);
    font-size: 0.75rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}

.section-label {
    display: flex;
    align-items: center;
    margin: 48px 0 24px;
    color: var(--ink);
    font-size: 1.25rem;
    letter-spacing: -0.01em;
    text-transform: none;
    font-weight: 800;
}

.section-label::after {
    content: "";
    flex: 1;
    height: 1px;
    background: var(--line);
    margin-left: 16px;
}

.weather-temp {
    color: var(--ink);
    margin-top: 8px;
    font-size: 4rem;
    line-height: 1;
    font-weight: 900;
    letter-spacing: -0.04em;
}

.weather-desc {
    margin-top: 8px;
    color: var(--soft-ink);
    font-size: 1.125rem;
    font-weight: 600;
}

.grid-card {
    height: 100%;
    padding: 24px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--card);
    box-shadow: var(--shadow-sm);
    margin-bottom: 24px;
    transition: all 0.2s ease;
    position: relative;
    overflow: hidden;
    box-sizing: border-box;
}
.grid-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0; height: 4px;
    background: linear-gradient(90deg, var(--line), transparent);
    opacity: 0.5;
}

.grid-card:hover {
    box-shadow: var(--shadow-md);
    transform: translateY(-2px);
}

.metric-value {
    color: var(--ink);
    margin-top: 12px;
    font-size: 2.5rem;
    line-height: 1;
    font-weight: 900;
    letter-spacing: -0.03em;
}

.card-note {
    color: var(--muted);
    margin-top: 12px;
    font-size: 0.875rem;
    line-height: 1.5;
    font-weight: 500;
}

/* Verdict : bord gauche coloré selon le niveau de confort */
.grid-card.verdict {
    border-left: 6px solid var(--teal) !important;
    background: linear-gradient(to right, rgba(13, 148, 136, 0.06), rgba(255,255,255,0.92)) !important;
}
.grid-card.verdict.good {
    border-left: 6px solid #16824c !important;
    background: linear-gradient(to right, rgba(22, 130, 76, 0.10), rgba(255,255,255,0.92)) !important;
}
.grid-card.verdict.warn {
    border-left: 6px solid #c97913 !important;
    background: linear-gradient(to right, rgba(201, 121, 19, 0.10), rgba(255,255,255,0.92)) !important;
}
.grid-card.verdict.bad {
    border-left: 6px solid #c24135 !important;
    background: linear-gradient(to right, rgba(194, 65, 53, 0.10), rgba(255,255,255,0.92)) !important;
}

.verdict-title {
    color: var(--ink);
    margin-top: 12px;
    font-size: 1.75rem;
    line-height: 1.2;
    font-weight: 900;
    letter-spacing: -0.02em;
}

.verdict-body {
    color: var(--soft-ink);
    margin-top: 12px;
    font-size: 1rem;
    line-height: 1.6;
}

.verdict-air {
    margin-top: 10px;
    font-size: 0.88rem;
    color: var(--soft-ink);
    font-weight: 500;
}

.improve-section {
    margin-top: 14px;
    border-top: 1px solid rgba(24,33,40,0.10);
    padding-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
}

.improve-title {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--soft-ink);
    margin-bottom: 2px;
}

.improve-item {
    font-size: 0.9rem;
    line-height: 1.5;
    color: var(--soft-ink);
}

.improve-label {
    font-weight: 700;
    color: var(--ink);
    margin-right: 4px;
}

.insight-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.insight {
    position: relative;
    padding: 16px 20px 16px 44px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #ffffff;
    color: var(--soft-ink);
    line-height: 1.5;
    font-size: 0.9375rem;
    box-shadow: var(--shadow-sm);
}

.insight::before {
    content: "•";
    position: absolute;
    left: 20px;
    top: 16px;
    color: var(--teal);
    font-size: 1.5rem;
    line-height: 1;
}

.insight b {
    color: var(--ink);
    font-weight: 700;
}

.room-card,
.forecast-card {
    min-height: 180px;
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #ffffff;
    box-shadow: var(--shadow-sm);
    transition: all 0.2s ease;
}

.room-card:hover, .forecast-card:hover {
    box-shadow: var(--shadow-md);
    transform: translateY(-2px);
}

.room-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
}

.room-name {
    color: var(--ink);
    font-size: 1.125rem;
    font-weight: 800;
}

.room-score {
    color: var(--teal);
    font-size: 1.75rem;
    font-weight: 900;
    letter-spacing: -0.02em;
}
.room-score-good { color: #16824c; }
.room-score-warn { color: #c97913; }
.room-score-bad  { color: #c24135; }

/* Bord gauche coloré selon le tone */
.room-card-good { border-left: 4px solid #16824c !important; }
.room-card-warn { border-left: 4px solid #c97913 !important; }
.room-card-bad  { border-left: 4px solid #c24135 !important; }

.progress {
    height: 8px;
    margin: 18px 0 12px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.06);
    overflow: hidden;
}

.progress span {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--teal), var(--green));
}

/* Métriques en ligne (temp / hum / mouvement) */
.room-metrics {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 0;
    font-size: 0.85rem;
    font-weight: 700;
    color: var(--ink) !important;
    margin: 6px 0 12px;
}

/* Bloc recommandation au bas de la carte */
.room-reco {
    margin-top: 10px;
    padding: 10px 12px;
    background: rgba(13, 148, 136, 0.05);
    border: 1px solid rgba(13, 148, 136, 0.15);
    border-radius: 10px;
}
.room-reco.reco-ok {
    background: rgba(22, 130, 76, 0.06);
    border-color: rgba(22, 130, 76, 0.18);
}
.reco-title {
    font-size: 0.7rem;
    font-weight: 800;
    color: var(--teal);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 6px;
}
.room-reco.reco-ok .reco-title { color: #16824c; }
.reco-item {
    font-size: 0.82rem;
    color: var(--soft-ink);
    line-height: 1.45;
    margin-bottom: 4px;
}
.reco-item:last-child { margin-bottom: 0; }
.reco-item b {
    color: var(--ink);
    font-weight: 800;
    margin-right: 3px;
}

.forecast-card {
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}

.forecast-icon {
    position: absolute;
    right: 20px;
    top: 38px;
    font-size: 2.5rem;
    font-weight: 900;
    opacity: 0.9;
}

.forecast-day {
    color: var(--muted);
    font-size: 0.875rem;
    font-weight: 800;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}

.forecast-main {
    color: var(--ink);
    max-width: 80%;
    margin-top: 32px;
    font-size: 1.25rem;
    line-height: 1.3;
    font-weight: 800;
}

.forecast-temp {
    color: var(--soft-ink);
    margin-top: 12px;
    font-weight: 700;
    font-size: 1.125rem;
}

.voice-panel {
    padding: 24px;
    border: 1px solid rgba(13, 148, 136, 0.2);
    border-radius: var(--radius);
    background: linear-gradient(135deg, #ffffff 0%, #f0fdfa 100%);
    box-shadow: var(--shadow-sm);
}

.voice-chip {
    display: inline-block;
    margin: 8px 8px 0 0;
    padding: 8px 16px;
    border: 1px solid var(--line);
    border-radius: 999px;
    background: #ffffff;
    color: var(--teal);
    font-size: 0.875rem;
    font-weight: 600;
    box-shadow: var(--shadow-sm);
}

.honesty {
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #f8fafc;
    color: var(--muted);
    line-height: 1.6;
    font-size: 0.9375rem;
}

.footer-note {
    margin-top: 48px;
    padding-top: 24px;
    border-top: 1px solid var(--line);
    color: var(--muted);
    font-size: 0.875rem;
    text-align: center;
    font-weight: 500;
}

/* ════════════ FLOATING CHATBOT BUTTON ════════════ */
/* Wrapper fixé en bas à droite, taille contrainte au cercle */
div[data-testid="stPopover"],
div.stPopover {
    position: fixed !important;
    right: 28px !important;
    bottom: 28px !important;
    z-index: 9999 !important;
    width: 64px !important;
    height: 64px !important;
    margin: 0 !important;
    padding: 0 !important;
}

/* Tous les wrappers internes : contraints au cercle */
div[data-testid="stPopover"] > div,
div[data-testid="stPopover"] > div > div {
    width: 64px !important;
    height: 64px !important;
    min-width: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
}

@keyframes botPulse {
    0%, 100% { box-shadow: 0 16px 38px rgba(15, 118, 110, 0.32), 0 0 0 0 rgba(52, 211, 153, 0.55); }
    50%      { box-shadow: 0 16px 38px rgba(15, 118, 110, 0.32), 0 0 0 14px rgba(52, 211, 153, 0); }
}

/* Cible le bouton du popover quelle que soit la version Streamlit */
div[data-testid="stPopover"] button,
div[data-testid="stPopover"] [data-testid="stBaseButton-secondary"],
div[data-testid="stPopover"] [data-testid="baseButton-secondary"],
button[data-testid="stPopoverButton"] {
    position: relative !important;
    width: 64px !important;
    height: 64px !important;
    min-width: 64px !important;
    min-height: 64px !important;
    max-width: 64px !important;
    padding: 0 !important;
    margin: 0 !important;
    border-radius: 50% !important;
    border: 0 !important;
    background: linear-gradient(135deg, #0d9488 0%, #0f766e 60%, #115e59 100%) !important;
    color: transparent !important;
    overflow: visible !important;
    animation: botPulse 2.8s ease-in-out infinite;
    transition: transform 0.2s ease;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

div[data-testid="stPopover"] button:hover {
    transform: translateY(-2px) scale(1.04) !important;
    background: linear-gradient(135deg, #14b8a6 0%, #0d9488 60%, #0f766e 100%) !important;
}

/* Texte du bouton ("Chat") caché et remplacé par SVG en background */
div[data-testid="stPopover"] button > div,
div[data-testid="stPopover"] button p,
div[data-testid="stPopover"] button span {
    font-size: 0 !important;
    color: transparent !important;
    margin: 0 !important;
    padding: 0 !important;
}

div[data-testid="stPopover"] button::before {
    content: "";
    position: absolute;
    inset: 0;
    background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z'/><circle cx='8.5' cy='12' r='1' fill='white'/><circle cx='12' cy='12' r='1' fill='white'/><circle cx='15.5' cy='12' r='1' fill='white'/></svg>");
    background-repeat: no-repeat;
    background-position: center;
    background-size: 28px 28px;
    pointer-events: none;
}

/* Pastille verte "en ligne" */
div[data-testid="stPopover"] button::after {
    content: "";
    position: absolute;
    right: 4px;
    top: 4px;
    width: 13px;
    height: 13px;
    border-radius: 50%;
    background: #34d399;
    border: 3px solid #ffffff;
    box-shadow: 0 0 8px rgba(52, 211, 153, 0.8);
    pointer-events: none;
}


/* ════════════ CHAT PANEL ════════════ */
/* Tuer le fond sombre + padding sombre des wrappers BaseWeb */
[data-baseweb="popover"],
[data-baseweb="popover"] > div,
[data-baseweb="popover"] > div > div,
[data-baseweb="popover"] [data-baseweb="popover-inner"],
[data-baseweb="popover"] [class*="popover"],
[data-baseweb="popover"] [class*="Popover"] {
    background: transparent !important;
    background-color: transparent !important;
    padding: 0 !important;
    border: 0 !important;
    box-shadow: none !important;
}

/* La carte blanche : contour visible + ombrage prononcé */
[data-baseweb="popover"] [data-testid="stPopoverBody"] {
    width: 380px !important;
    min-width: 380px !important;
    max-width: 420px !important;
    padding: 0 !important;
    background: #ffffff !important;
    border-radius: 18px !important;
    box-shadow:
        0 1px 3px rgba(15, 23, 42, 0.10),
        0 8px 20px rgba(15, 23, 42, 0.14),
        0 30px 80px rgba(15, 23, 42, 0.30),
        0 50px 120px rgba(13, 148, 136, 0.12) !important;
    overflow: hidden !important;
    border: 2px solid #cbd5e1 !important;
}

/* ════════════ TYPING INDICATOR (3 points bondissants) ════════════ */
.typing-bubble {
    display: inline-flex !important;
    align-items: center;
    gap: 5px;
    padding: 12px 16px !important;
    min-height: 36px;
}
.typing-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #0d9488;
    display: inline-block;
    animation: typingBounce 1.1s infinite ease-in-out;
}
.typing-dot:nth-child(2) { animation-delay: 0.18s; }
.typing-dot:nth-child(3) { animation-delay: 0.36s; }
@keyframes typingBounce {
    0%, 70%, 100% { transform: translateY(0); opacity: 0.35; }
    35%           { transform: translateY(-6px); opacity: 1; }
}

/* Vertical block interne : pas de gap, pas de padding */
[data-baseweb="popover"] [data-testid="stVerticalBlock"],
[data-baseweb="popover"] [data-testid="stPopoverBody"] > div {
    padding: 0 !important;
    gap: 0 !important;
    background: #ffffff !important;
}

/* Tuer marges des éléments enfants */
[data-baseweb="popover"] [data-testid="stMarkdown"],
[data-baseweb="popover"] [data-testid="element-container"] {
    margin: 0 !important;
    padding: 0 !important;
    background: transparent !important;
}

.chatbot-head {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px 18px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.08);
    background: #ffffff;
}

.bot-avatar {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%);
    display: grid;
    place-items: center;
    flex-shrink: 0;
    position: relative;
    box-shadow: 0 6px 16px rgba(15, 118, 110, 0.32);
}
.bot-avatar svg { width: 22px; height: 22px; }
.bot-avatar::after {
    content: "";
    position: absolute;
    right: -1px;
    bottom: -1px;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #34d399;
    border: 2px solid #ffffff;
}

.chatbot-title {
    color: var(--ink);
    font-size: 1.02rem;
    font-weight: 900;
    line-height: 1.15;
    letter-spacing: -0.01em;
}

.chatbot-subtitle {
    margin-top: 3px;
    color: var(--muted);
    font-size: 0.78rem;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 6px;
}

.chatbot-subtitle::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #34d399;
    box-shadow: 0 0 6px rgba(52, 211, 153, 0.7);
}

/* ════════════ CHIPS ════════════ */
.chatbot-quick-title {
    font-size: 0.7rem;
    font-weight: 800;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin: 6px 0 8px;
}

/* Restyle des boutons Streamlit utilisés comme chips */
div[data-testid="stPopover"] div[data-testid="column"] .stButton button {
    width: 100%;
    min-height: 0;
    padding: 8px 10px !important;
    border-radius: 999px !important;
    border: 1px solid rgba(15, 118, 110, 0.22) !important;
    background: #f0fdfa !important;
    color: #115e59 !important;
    font-size: 0.74rem !important;
    font-weight: 700 !important;
    line-height: 1.2 !important;
    text-align: center;
    transition: all 0.15s ease;
}

div[data-testid="stPopover"] div[data-testid="column"] .stButton button:hover {
    background: #ccfbf1 !important;
    border-color: #14b8a6 !important;
    transform: translateY(-1px);
}

/* ════════════ MESSAGES BUBBLES ════════════ */
.chatbot-stream {
    height: 280px;
    overflow-y: auto;
    overflow-x: hidden;
    padding: 14px 14px 10px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    background: #ffffff;
}
.chatbot-stream::-webkit-scrollbar { width: 6px; }
.chatbot-stream::-webkit-scrollbar-thumb {
    background: rgba(15, 118, 110, 0.3);
    border-radius: 99px;
}

.chat-row {
    display: flex;
    align-items: flex-end;
    gap: 8px;
}
.chat-row.user { justify-content: flex-end; }

.chat-avatar-mini {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%);
    display: grid;
    place-items: center;
    flex-shrink: 0;
    color: white;
    font-size: 0.7rem;
    font-weight: 900;
}

.chat-bubble {
    max-width: 78%;
    padding: 10px 14px;
    font-size: 0.88rem;
    line-height: 1.5;
    word-wrap: break-word;
}

.chat-bubble.assistant {
    background: #ffffff;
    color: var(--ink);
    border: 1px solid var(--line);
    border-radius: 16px 16px 16px 4px;
    box-shadow: 0 2px 8px rgba(24, 33, 40, 0.06);
}

.chat-bubble.user {
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%);
    color: #ffffff;
    border-radius: 16px 16px 4px 16px;
    box-shadow: 0 4px 14px rgba(15, 118, 110, 0.28);
}

.chat-sql {
    margin-top: 6px;
    padding-top: 6px;
    border-top: 1px dashed rgba(0,0,0,0.08);
    color: var(--muted);
    font-size: 0.7rem;
    font-weight: 700;
}

.chat-error {
    margin-top: 6px;
    color: #c24135;
    font-size: 0.74rem;
    font-weight: 700;
}

/* ════════════ INPUT AREA (footer du chat) ════════════ */
/* Conteneur form : pas de bordure, pas de fond foncé */
[data-baseweb="popover"] [data-testid="stForm"],
[data-baseweb="popover"] div[data-testid="stForm"] {
    padding: 10px 14px 14px !important;
    background: #ffffff !important;
    border: 0 !important;
    border-top: 1px solid rgba(15, 23, 42, 0.08) !important;
    border-radius: 0 !important;
    margin: 0 !important;
    box-shadow: none !important;
}

/* Wrapper interne du textarea : tuer toute déco */
[data-baseweb="popover"] [data-testid="stTextArea"] {
    margin: 0 !important;
    background: transparent !important;
}
[data-baseweb="popover"] [data-testid="stTextArea"] > div,
[data-baseweb="popover"] [data-testid="stTextArea"] [data-baseweb="textarea"],
[data-baseweb="popover"] [data-testid="stTextArea"] [data-baseweb="base-input"] {
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
    padding: 0 !important;
}

/* Le textarea LUI-MÊME : bord arrondi, fond gris clair, texte noir lisible */
[data-baseweb="popover"] [data-testid="stTextArea"] textarea {
    border-radius: 18px !important;
    border: 1.5px solid #e2e8f0 !important;
    padding: 10px 14px !important;
    font-size: 0.92rem !important;
    background: #f4f6f8 !important;
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
    transition: all 0.15s ease;
    resize: none !important;
    min-height: 42px !important;
    outline: none !important;
    box-shadow: none !important;
}
[data-baseweb="popover"] [data-testid="stTextArea"] textarea:focus {
    border-color: #0d9488 !important;
    background: #ffffff !important;
    box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.14) !important;
}
/* Placeholder visible (gris, pas blanc) */
[data-baseweb="popover"] [data-testid="stTextArea"] textarea::placeholder {
    color: #94a3b8 !important;
    -webkit-text-fill-color: #94a3b8 !important;
    opacity: 1 !important;
}
[data-baseweb="popover"] [data-testid="stTextArea"] textarea::-webkit-input-placeholder {
    color: #94a3b8 !important;
}

/* Bouton Envoyer : gradient teal, pleine largeur */
[data-baseweb="popover"] [data-testid="stForm"] .stButton,
[data-baseweb="popover"] [data-testid="stFormSubmitButton"] {
    margin-top: 8px !important;
}
[data-baseweb="popover"] [data-testid="stForm"] button,
[data-baseweb="popover"] [data-testid="stFormSubmitButton"] button {
    width: 100% !important;
    border-radius: 18px !important;
    background: linear-gradient(135deg, #0d9488 0%, #115e59 100%) !important;
    color: #ffffff !important;
    border: 0 !important;
    font-weight: 800 !important;
    font-size: 0.88rem !important;
    padding: 10px 18px !important;
    min-height: 40px !important;
    box-shadow: 0 4px 14px rgba(15, 118, 110, 0.25) !important;
    transition: transform 0.15s ease;
}
[data-baseweb="popover"] [data-testid="stForm"] button:hover,
[data-baseweb="popover"] [data-testid="stFormSubmitButton"] button:hover {
    transform: translateY(-1px);
    background: linear-gradient(135deg, #14b8a6 0%, #0d9488 100%) !important;
}
[data-baseweb="popover"] [data-testid="stForm"] button:disabled,
[data-baseweb="popover"] [data-testid="stFormSubmitButton"] button:disabled {
    background: #cbd5e1 !important;
    box-shadow: none !important;
    transform: none !important;
}

/* Label "Question" caché par label_visibility=collapsed Streamlit */
[data-baseweb="popover"] [data-testid="stTextArea"] label,
[data-baseweb="popover"] [data-testid="stWidgetLabel"] {
    display: none !important;
}

/* ════════════════════ RESPONSIVE ════════════════════ */
/* Tablette (≤ 980px) */
@media (max-width: 980px) {
    .block-container { padding: 14px 16px 40px !important; }
    .topbar { flex-direction: column; align-items: flex-start; gap: 14px; padding: 14px 16px; }
    .nav-pills { justify-content: flex-start; }
    .hero { grid-template-columns: 1fr; }
    .scene {
        min-height: 320px;
        border-left: 0;
        border-top: 1px solid var(--line);
    }
    .hero-copy { padding: 28px; }
    .hero h1 { font-size: clamp(2.2rem, 7vw, 3.5rem); }
    .hero-text { font-size: 0.98rem; }

    /* Cards: forcer 1-2 colonnes */
    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        min-width: calc(50% - 8px) !important;
        flex: 1 1 calc(50% - 8px) !important;
    }

    /* Chatbot */
    div[data-testid="stPopover"] {
        right: 16px !important;
        bottom: 16px !important;
        width: 56px !important;
        height: 56px !important;
    }
    div[data-testid="stPopover"] button {
        width: 56px !important;
        height: 56px !important;
        min-width: 56px !important;
        min-height: 56px !important;
        max-width: 56px !important;
    }
    [data-baseweb="popover"] [data-testid="stPopoverBody"] {
        width: 92vw !important;
        min-width: 0 !important;
        max-width: 380px !important;
    }
    .chatbot-stream { height: 240px !important; }

    /* Splash : ajustements */
    .splash-title { font-size: clamp(2.2rem, 9vw, 3.6rem) !important; }
    .splash-house { width: 100px !important; height: 100px !important; }
    .splash-subtitle { font-size: 0.78rem !important; letter-spacing: 0.12em !important; padding: 0 16px; text-align: center; }
    .splash-loader { width: 180px !important; }
}

/* Smartphone (≤ 640px) — 1 colonne, plus serré */
@media (max-width: 640px) {
    .block-container { padding: 10px 12px 36px !important; }
    .brand-title { font-size: 0.96rem !important; }
    .brand-subtitle { font-size: 0.74rem !important; }
    .brand-mark { width: 36px !important; height: 36px !important; font-size: 1rem !important; }
    .hero-copy { padding: 22px 20px !important; }
    .hero h1 { font-size: clamp(1.9rem, 8vw, 2.6rem) !important; }
    .hero-text { font-size: 0.92rem !important; line-height: 1.45 !important; }
    .scene { min-height: 240px !important; }

    /* Cards en 1 colonne sur smartphone */
    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        min-width: 100% !important;
        flex: 1 1 100% !important;
    }
    [data-testid="metric-container"] { padding: 14px 16px !important; }
    [data-testid="metric-container"] [data-testid="metric-value"] {
        font-size: 1.5rem !important;
    }

    /* Controls : période + pièce + refresh en colonne */
    .controls-marker + div [data-testid="stHorizontalBlock"],
    [data-testid="element-container"]:has(.controls-marker) ~ [data-testid="stHorizontalBlock"] {
        flex-direction: column !important;
        gap: 8px !important;
    }

    /* Bouton refresh : plein largeur mobile */
    [data-testid="stButton"] button[title*="Rafraîchir"] {
        width: 100% !important;
        border-radius: 12px !important;
        height: 42px !important;
        font-size: 1rem !important;
    }

    /* Plotly charts : pas trop hauts */
    [data-testid="stPlotlyChart"] { min-height: 280px !important; }

    /* Chatbot bulles plus petites */
    .chat-bubble { max-width: 86% !important; font-size: 0.84rem !important; }
    [data-baseweb="popover"] [data-testid="stPopoverBody"] {
        width: 94vw !important;
        max-width: 94vw !important;
    }
    .chatbot-stream { height: 220px !important; padding: 12px !important; }

    /* Splash : encore plus compact */
    .splash-title { font-size: clamp(1.8rem, 10vw, 2.8rem) !important; }
    .splash-house { width: 84px !important; height: 84px !important; }
    .splash-loader { width: 160px !important; height: 2px !important; }
    .splash-content { gap: 16px !important; padding: 0 20px; }
}

/* Très petits écrans (≤ 380px) */
@media (max-width: 380px) {
    .block-container { padding: 8px 10px 32px !important; }
    .hero h1 { font-size: 1.7rem !important; }
    .splash-title { font-size: 1.7rem !important; }
    [data-baseweb="popover"] [data-testid="stPopoverBody"] {
        width: 96vw !important;
    }
}

/* Touch-friendly : surfaces de clic minimum 44px sur mobile */
@media (hover: none) and (pointer: coarse) {
    button, .stButton button, [data-baseweb="select"] > div {
        min-height: 44px !important;
    }
    /* Désactive les animations hover sur tactile pour pas de "stuck hover" */
    .grid-card:hover, [data-testid="metric-container"]:hover {
        transform: none !important;
    }
}
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)

# Force le meta viewport pour rendu mobile à l'échelle réelle
st.markdown(
    '<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=5">',
    unsafe_allow_html=True,
)


PROJECT_DEFAULT = "your-project-id"
DATASET_DEFAULT = "weather_iot"
REFRESH_TTL_SECONDS = 60
ALL_ROOMS_VALUE = "__all__"

FRENCH_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
FRENCH_MONTHS = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


@st.cache_resource
def get_bq_client() -> bigquery.Client:
    if "gcp_service_account" in st.secrets:
        creds = service_account.Credentials.from_service_account_info(
            st.secrets["gcp_service_account"],
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        return bigquery.Client(
            credentials=creds,
            project=st.secrets["gcp_service_account"]["project_id"],
        )
    return bigquery.Client()


def get_project_dataset() -> tuple[str, str]:
    if "gcp_service_account" in st.secrets:
        project = st.secrets["gcp_service_account"]["project_id"]
    else:
        project = os.getenv("GCP_PROJECT_ID", PROJECT_DEFAULT)
    dataset = st.secrets.get("bq_dataset", os.getenv("BQ_DATASET", DATASET_DEFAULT))
    return project, dataset


@st.cache_data(ttl=REFRESH_TTL_SECONDS, show_spinner=False)
def fetch_indoor(room: str, hours: int) -> pd.DataFrame:
    client = get_bq_client()
    project, dataset = get_project_dataset()
    is_all = room == ALL_ROOMS_VALUE
    room_filter = "" if is_all else "AND room = @room"
    query = f"""
        SELECT
            event_time,
            room,
            indoor_temp,
            indoor_humidity,
            tvoc,
            eco2,
            motion_detected
        FROM `{project}.{dataset}.indoor_readings`
        WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(hours)} HOUR)
        {room_filter}
        ORDER BY event_time ASC
        LIMIT 5000
    """
    params = []
    if not is_all:
        params.append(bigquery.ScalarQueryParameter("room", "STRING", room))
    df = client.query(query, job_config=bigquery.QueryJobConfig(query_parameters=params)).to_dataframe()
    return prepare_indoor(df)


@st.cache_data(ttl=REFRESH_TTL_SECONDS, show_spinner=False)
def fetch_weather(hours: int) -> pd.DataFrame:
    client = get_bq_client()
    project, dataset = get_project_dataset()
    # Filtre les rows polluées : 0.0°C bidon ou erreurs API renvoyées par le M5Stack
    query = f"""
        SELECT
            event_time,
            location,
            outdoor_temp,
            weather_main,
            weather_desc,
            forecast_day_1,
            forecast_day_2,
            forecast_day_3
        FROM `{project}.{dataset}.weather_readings`
        WHERE event_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(hours)} HOUR)
          AND outdoor_temp IS NOT NULL
          AND outdoor_temp != 0
          AND weather_main NOT IN ('API ERR', 'No WiFi', '--', '')
          AND weather_main NOT LIKE 'OSError%'
          AND weather_main NOT LIKE 'HTTP %'
          AND weather_main NOT LIKE 'PARSE %'
        ORDER BY event_time ASC
        LIMIT 2500
    """
    df = client.query(query).to_dataframe()
    return prepare_weather(df)


@st.cache_data(ttl=300, show_spinner=False)
def fetch_rooms() -> list[str]:
    client = get_bq_client()
    project, dataset = get_project_dataset()
    query = f"SELECT DISTINCT room FROM `{project}.{dataset}.indoor_readings` ORDER BY room"
    df = client.query(query).to_dataframe()
    if df.empty:
        return []
    return [str(room) for room in df["room"].dropna().tolist()]


def prepare_indoor(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["event_time"] if "event_time" in df.columns else [], errors="coerce")
    if df.empty:
        return df
    for col in ["indoor_temp", "indoor_humidity", "tvoc", "eco2"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "motion_detected" in df.columns:
        df["motion_detected"] = df["motion_detected"].fillna(False).astype(bool)
    return df.dropna(subset=["timestamp"]).sort_values("timestamp")


def prepare_weather(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["event_time"] if "event_time" in df.columns else [], errors="coerce")
    if df.empty:
        return df
    if "outdoor_temp" in df.columns:
        df["outdoor_temp"] = pd.to_numeric(df["outdoor_temp"], errors="coerce")
    return df.dropna(subset=["timestamp"]).sort_values("timestamp")


def e(value) -> str:
    return html.escape(str(value))


def latest_row(df: pd.DataFrame):
    if df.empty:
        return None
    return df.sort_values("timestamp").iloc[-1]


def fmt_num(value, suffix: str = "", decimals: int = 1, empty: str = "—") -> str:
    if value is None or pd.isna(value):
        return empty
    try:
        return f"{float(value):.{decimals}f}{suffix}"
    except Exception:
        return empty


def fmt_time(value) -> str:
    if value is None or pd.isna(value):
        return "aucune donnée"
    ts = pd.to_datetime(value)
    return ts.strftime("%H:%M")


def date_label(date_value: dt.date) -> str:
    return f"{FRENCH_DAYS[date_value.weekday()]} {date_value.day} {FRENCH_MONTHS[date_value.month - 1]}"


def forecast_day_label(offset: int) -> str:
    target = dt.date.today() + dt.timedelta(days=offset)
    if offset == 1:
        return f"Demain · {date_label(target)}"
    return date_label(target).capitalize()


def kpi_delta(df: pd.DataFrame, col: str):
    if df.empty or col not in df.columns:
        return None
    values = df[col].dropna()
    if len(values) < 2:
        return None
    return float(values.iloc[-1] - values.iloc[max(0, len(values) - 10)])


def weather_keyword(text: str) -> str:
    desc = str(text).lower()
    if any(word in desc for word in ["thunder", "storm", "orage"]):
        return "thunderstorm"
    if any(word in desc for word in ["rain", "drizzle", "pluie"]):
        return "rain"
    if any(word in desc for word in ["snow", "neige"]):
        return "snow"
    if any(word in desc for word in ["cloud", "nuage"]):
        return "cloud"
    if any(word in desc for word in ["mist", "fog", "haze", "brouillard"]):
        return "fog"
    if any(word in desc for word in ["clear", "sun", "soleil"]):
        return "clear"
    return "default"


def weather_icon(text: str) -> str:
    return {
        "clear": "☀️",
        "cloud": "☁️",
        "rain": "☔️",
        "thunderstorm": "⚡️",
        "snow": "❄️",
        "fog": "🌫️",
        "default": "🌤️",
    }.get(weather_keyword(text), "🌤️")


def weather_stage_class(text: str) -> str:
    key = weather_keyword(text)
    if key in ["rain", "thunderstorm"]:
        return "scene-rain"
    if key in ["cloud", "fog"]:
        return "scene-cloud"
    return "scene-clear"


def parse_forecast(raw: str, offset: int) -> dict:
    text = str(raw or "").strip()
    if not text or text.lower() == "nan":
        text = "Prévision indisponible"
    if ":" in text:
        _, text = text.split(":", 1)
        text = text.strip()

    temp = "—"
    for token in text.replace("/", " ").replace(",", " ").split():
        cleaned = token.replace("°", "").replace("C", "").replace("c", "")
        try:
            float(cleaned)
            temp = token if "C" in token.upper() else f"{cleaned}°C"
            break
        except ValueError:
            continue

    return {
        "day": forecast_day_label(offset),
        "description": text,
        "temp": temp,
        "icon": weather_icon(text),
    }


def comfort_score(temp, humidity, co2=None, tvoc=None):
    if temp is None or humidity is None or pd.isna(temp) or pd.isna(humidity):
        return None
    temp_score     = max(0, 100 - abs(float(temp) - 21.5) * 11.5)
    humidity_score = max(0, 100 - abs(float(humidity) - 47.0) * 3.2)

    has_co2  = co2  is not None and not pd.isna(co2)  and float(co2)  > 0
    has_tvoc = tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 0

    co2_score  = max(0, 100 - max(0, float(co2)  - 800) * 0.08)  if has_co2  else None
    tvoc_score = max(0, 100 - max(0, float(tvoc) - 220) * 0.065) if has_tvoc else None

    if has_co2 and has_tvoc:
        score = temp_score * 0.38 + humidity_score * 0.28 + co2_score * 0.20 + tvoc_score * 0.14
    elif has_co2:
        score = temp_score * 0.44 + humidity_score * 0.34 + co2_score * 0.22
    elif has_tvoc:
        score = temp_score * 0.44 + humidity_score * 0.34 + tvoc_score * 0.22
    else:
        score = temp_score * 0.56 + humidity_score * 0.44

    return int(round(max(0, min(100, score))))


def comfort_status(score):
    if score is None:
        return "Signal incomplet", "warn"
    if score >= 82:
        return "Confortable", "good"
    if score >= 62:
        return "À surveiller", "warn"
    return "Action recommandée", "bad"


def humidity_advice(humidity):
    if humidity is None or pd.isna(humidity):
        return "Humidité inconnue", "Aucune mesure d'humidité disponible pour cette sélection."
    humidity = float(humidity)
    if humidity < 40:
        return "Air trop sec", "L'humidité est sous 40 %. Aérer ne suffit pas toujours : vérifiez surtout la chambre et le bureau."
    if humidity > 60:
        return "Humidité élevée", "La pièce dépasse 60 %. Aérez quelques minutes et vérifiez si la courbe redescend."
    return "Humidité saine", "La pièce est dans la zone de confort utilisée par l'alerte locale du M5Stack."


def co2_advice(co2):
    if co2 is None or pd.isna(co2) or float(co2) <= 0:
        return None, None
    co2 = float(co2)
    if co2 < 800:
        return "CO₂ sain", None
    if co2 < 1000:
        return "CO₂ légèrement élevé", f"Le CO₂ atteint {co2:.0f} ppm. Aérez quelques minutes pour renouveler l'air."
    if co2 < 1500:
        return "CO₂ élevé", f"Le CO₂ est à {co2:.0f} ppm. Ouvrez une fenêtre : au-dessus de 1 000 ppm la concentration fatigue et réduit la concentration."
    return "CO₂ très élevé", f"Le CO₂ dépasse {co2:.0f} ppm — seuil critique. Aérez immédiatement et évitez de rester longtemps dans la pièce."


def tvoc_advice(tvoc):
    if tvoc is None or pd.isna(tvoc) or float(tvoc) <= 0:
        return None, None
    tvoc = float(tvoc)
    if tvoc < 220:
        return "COV sains", None
    if tvoc < 660:
        return "COV modérés", f"Les composés organiques volatils (COV) sont à {tvoc:.0f} ppb. Aérez et évitez les produits ménagers chimiques."
    if tvoc < 2200:
        return "COV élevés", f"Les COV dépassent {tvoc:.0f} ppb. Aérez immédiatement : peintures, sprays, nettoyants et mobilier neuf sont souvent en cause."
    return "COV très élevés", f"Les COV sont à {tvoc:.0f} ppb — niveau potentiellement irritant. Aérez en urgence et identifiez la source (produits chimiques, combustion)."


def comfort_improvements(temp, humidity, co2=None, tvoc=None) -> list[tuple[str, str]]:
    """Returns a list of (label, advice) for factors pulling the score down."""
    tips = []
    if temp is not None and not pd.isna(temp):
        t = float(temp)
        if t < 18:
            tips.append(("🌡 Trop froid", f"{t:.1f} °C — chauffez la pièce pour revenir entre 19 et 24 °C."))
        elif t > 26:
            tips.append(("🌡 Trop chaud", f"{t:.1f} °C — aérez ou activez la climatisation pour redescendre sous 25 °C."))
    if humidity is not None and not pd.isna(humidity):
        h = float(humidity)
        if h < 40:
            tips.append(("💧 Air trop sec", f"{h:.0f} % — un humidificateur ou un linge humide peut aider à remonter au-dessus de 40 %."))
        elif h > 60:
            tips.append(("💧 Humidité trop élevée", f"{h:.0f} % — aérez ou activez un déshumidificateur pour descendre sous 60 %."))
    if co2 is not None and not pd.isna(co2) and float(co2) > 800:
        c = float(co2)
        label, text = co2_advice(c)
        if text:
            tips.append((f"🌬 {label}", text))
    if tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 220:
        v = float(tvoc)
        label, text = tvoc_advice(v)
        if text:
            tips.append((f"⚗ {label}", text))
    return tips


def motion_advice(df: pd.DataFrame) -> str:
    if df.empty or "motion_detected" not in df.columns:
        return "Aucun signal de présence reçu sur cette période."
    total = len(df)
    motion_df = df[df["motion_detected"]]
    if motion_df.empty:
        return f"Aucun mouvement détecté ({total} mesures reçues, toutes sans présence)."
    last = motion_df["timestamp"].iloc[-1]
    room = motion_df["room"].iloc[-1] if "room" in motion_df.columns else "la maison"
    return f"Dernier mouvement dans {room} à {fmt_time(last)} ({len(motion_df)} événements sur la période)."


def has_air_quality_data(df: pd.DataFrame) -> bool:
    if df.empty:
        return False
    for col in ["tvoc", "eco2"]:
        if col in df.columns and df[col].fillna(0).gt(0).any():
            return True
    return False


def build_room_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "room" not in df.columns:
        return pd.DataFrame()

    rows = []
    for room, group in df.groupby("room"):
        group = group.sort_values("timestamp")
        last = group.iloc[-1]
        score = comfort_score(
            last.get("indoor_temp"), last.get("indoor_humidity"),
            last.get("eco2"), last.get("tvoc"),
        )
        rows.append({
            "room": str(room),
            "score": score,
            "temp": last.get("indoor_temp"),
            "humidity": last.get("indoor_humidity"),
            "co2":  last.get("eco2"),
            "tvoc": last.get("tvoc"),
            "motion_count": int(group.get("motion_detected", pd.Series(dtype=bool)).sum()),
            "last_seen": last.get("timestamp"),
        })
    summary = pd.DataFrame(rows)
    if summary.empty:
        return summary
    return summary.sort_values(["score", "last_seen"], ascending=[False, False])


def generate_insights(indoor_df: pd.DataFrame, all_indoor: pd.DataFrame, weather_df: pd.DataFrame) -> list[str]:
    insights = []
    row = latest_row(indoor_df)
    weather = latest_row(weather_df)
    rooms = build_room_summary(all_indoor)

    if row is not None:
        temp     = row.get("indoor_temp")
        humidity = row.get("indoor_humidity")
        co2      = row.get("eco2")
        tvoc     = row.get("tvoc")
        room     = row.get("room", "maison")
        score    = comfort_score(temp, humidity, co2, tvoc)
        label, _ = comfort_status(score)
        insights.append(
            f"<b>{e(room)}</b> est actuellement <b>{e(label.lower())}</b> "
            f"avec {fmt_num(temp, '°C')} et {fmt_num(humidity, '%')} d'humidité."
        )
        title, advice = humidity_advice(humidity)
        insights.append(f"<b>{e(title)}.</b> {e(advice)}")
        co2_title, co2_text = co2_advice(co2)
        if co2_text:
            insights.append(f"<b>{e(co2_title)}.</b> {e(co2_text)}")
        tvoc_title, tvoc_text = tvoc_advice(tvoc)
        if tvoc_text:
            insights.append(f"<b>{e(tvoc_title)}.</b> {e(tvoc_text)}")

    if weather is not None:
        desc = str(weather.get("weather_desc") or weather.get("weather_main") or "")
        temp_out = weather.get("outdoor_temp")
        if weather_keyword(desc) in ["rain", "thunderstorm"]:
            insights.append(f"<b>Sortie pluie.</b> La météo extérieure annonce {e(desc)} à {fmt_num(temp_out, '°C')}.")
        else:
            insights.append(f"<b>Contexte extérieur.</b> {e(desc or 'météo disponible')} à {fmt_num(temp_out, '°C')}.")

    if not rooms.empty:
        best = rooms.iloc[0]
        score = "—" if pd.isna(best["score"]) else int(best["score"])
        insights.append(f"<b>Pièce la plus confortable :</b> {e(best['room'])}, score {score}/100.")

    insights.append(f"<b>Présence :</b> {e(motion_advice(indoor_df))}")
    return insights[:5]


# ════════════════════════════════════════════════════════════
#                   NAVIGATION 4 PAGES
# ════════════════════════════════════════════════════════════
PAGES = [
    ("accueil",   "Accueil"),
    ("maison",    "Maison"),
    ("tendances", "Tendances"),
    ("pieces",    "Pièces"),
    ("meteo",     "Météo"),
]
PAGE_KEYS = {key for key, _ in PAGES}


def get_current_page() -> str:
    if "page" not in st.session_state:
        st.session_state.page = "accueil"
    return st.session_state.page


def render_topbar():
    """Top bar pro : brand + nav (boutons natifs stylés en onglets)."""
    current = get_current_page()

    # 1) Brand seul (logo + nom)
    st.markdown(
        """
        <div class="topnav">
            <div class="topnav-brand">
                <span class="topnav-logo">
                    <svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.4"
                         stroke-linecap="round" stroke-linejoin="round">
                        <path d="M3 11l9-8 9 8v9a2 2 0 0 1-2 2h-4v-7h-6v7H5a2 2 0 0 1-2-2z"/>
                    </svg>
                </span>
                <span class="topnav-brand-text">
                    <span class="topnav-brand-name">MAISON VIVANTE</span>
                    <span class="topnav-brand-sub">Smart home monitoring</span>
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2) Onglets de navigation — boutons natifs Streamlit, type=primary si actif
    st.markdown('<div class="topnav-tabs-marker"></div>', unsafe_allow_html=True)
    btn_cols = st.columns(len(PAGES))
    for idx, (key, label) in enumerate(PAGES):
        active = (key == current)
        with btn_cols[idx]:
            if st.button(
                label,
                key=f"nav_{key}",
                use_container_width=True,
                type=("primary" if active else "secondary"),
            ):
                st.session_state.page = key
                st.rerun()


def close_shell():
    pass  # kept for compatibility


ROOM_ICONS = {
    ALL_ROOMS_VALUE: "🏠",
    "Salon":   "🛋️",
    "Chambre": "🛏️",
    "Cuisine": "🍳",
    "Bureau":  "💻",
    "Balcon":  "🌿",
}


def render_controls(room_options: list[str], room_labels: dict[str, str]):
    """Barre filtres slim, glass, alignée à droite — command bar style."""
    st.markdown('<div class="filterbar-marker"></div>', unsafe_allow_html=True)

    # Layout : badge FILTRES | période | pièce | refresh — tous slim
    cL, c1, c2, c3 = st.columns([0.8, 2.2, 2.2, 0.5], vertical_alignment="center")

    time_options = {
        "Dernière heure": 1,
        "6 dernières heures": 6,
        "24 dernières heures": 24,
        "7 derniers jours": 168,
        "30 derniers jours": 720,
    }
    time_keys = list(time_options.keys())

    with cL:
        st.markdown('<div class="filterbar-badge">FILTRES</div>', unsafe_allow_html=True)
    with c1:
        # Période avec icône intégrée
        period_display = [f"🗓  {k}" for k in time_keys]
        period_idx = st.selectbox(
            "Période",
            list(range(len(time_keys))),
            index=len(time_keys) - 1,
            format_func=lambda i: period_display[i],
            label_visibility="collapsed",
        )
        selected_range = time_keys[period_idx]
    with c2:
        room_display = [
            f"{ROOM_ICONS.get(r, '🏠')}  {room_labels[r]}" for r in room_options
        ]
        selected_idx = st.selectbox(
            "Pièce",
            list(range(len(room_options))),
            index=0,
            format_func=lambda i: room_display[i],
            label_visibility="collapsed",
        )
        selected_room = room_options[selected_idx]
    with c3:
        refresh = st.button("↻", key="refresh_btn", help="Rafraîchir les données")

    if refresh:
        st.cache_data.clear()
        st.rerun()

    return selected_room, selected_range, time_options[selected_range]


def render_offline_banner(freshness: FreshnessStatus, fallback_df: pd.DataFrame) -> None:
    """Bannière amber affichée quand la fenêtre 24h est vide mais des données existent."""
    age_txt = ""
    if freshness.last_ts is not None:
        age_txt = f" depuis le {fmt_ts_fr(freshness.last_ts)}"
    has_fallback = fallback_df is not None and not fallback_df.empty
    fallback_txt = (
        " Les dernières données connues sont affichées ci-dessous."
        if has_fallback else ""
    )
    st.markdown(
        f"""
        <div style="
            margin:12px 0;
            padding:14px 18px;
            border:1px solid rgba(201,121,19,0.35);
            border-radius:10px;
            background:#fffbeb;
            color:#7c5c00;
            font-size:0.93rem;
            line-height:1.5;
        ">
            <b>🔌 M5Stack hors ligne{age_txt}.</b>
            Aucune mesure reçue sur la période sélectionnée.{fallback_txt}<br>
            <span style="font-size:0.84rem;opacity:0.8;">
                Consultez la vue <b>7 jours</b> ou <b>30 jours</b> pour l'historique complet.
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero(
    indoor_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    room_label: str,
    range_label: str,
    freshness: FreshnessStatus | None = None,
    effective_indoor: pd.DataFrame | None = None,
    effective_weather: pd.DataFrame | None = None,
):
    indoor = latest_row(indoor_df)
    weather = latest_row(weather_df)

    temp     = indoor.get("indoor_temp")     if indoor is not None else None
    humidity = indoor.get("indoor_humidity") if indoor is not None else None
    co2      = indoor.get("eco2")            if indoor is not None else None
    tvoc     = indoor.get("tvoc")            if indoor is not None else None
    score    = comfort_score(temp, humidity, co2, tvoc)
    status, _ = comfort_status(score)

    weather_desc = "Aucune météo disponible"
    weather_main = "Météo"
    outdoor_temp = None
    location = "Genève"
    if weather is not None:
        weather_desc = str(weather.get("weather_desc") or weather.get("weather_main") or "Météo")
        weather_main = str(weather.get("weather_main") or weather_desc)
        outdoor_temp = weather.get("outdoor_temp")
        location = str(weather.get("location") or "Genève")

    last_sync = fmt_time(indoor.get("timestamp")) if indoor is not None else "—"
    stage_class = weather_stage_class(weather_desc)
    score_text = "—" if score is None else f"{score}/100"

    # Chip de fraîcheur : on intègre l'heure de la dernière mesure quand pertinent
    freshness_chip = ""
    if freshness is not None:
        label = freshness.label
        if freshness.level in ("stale", "offline") and last_sync and last_sync != "—":
            label = f"{label} à {last_sync}"
        fc = html.escape(label)
        freshness_chip = (
            f'<span class="chip" style="border-color:{freshness.chip_border};'
            f'color:{freshness.chip_color};font-weight:800;">{fc}</span>'
        )

    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-copy">
                <div>
                    <div class="eyebrow">Dashboard maison connecté</div>
                    <h1>Est-ce que la maison est confortable aujourd'hui ?</h1>
                    <div class="hero-text">
                        Le M5Stack transforme chaque pièce en signal utile : température, humidité,
                        mouvement et météo extérieure deviennent une lecture simple de la journée.
                    </div>
                </div>
                <div class="hero-chips">
                    <span class="chip">Confort : {e(status)} · {e(score_text)}</span>
                    {freshness_chip}
                </div>
            </div>
            <div class="scene {stage_class}">
                <div class="sun"></div>
                <div class="cloud"></div>
                <div class="cloud small"></div>
                <div class="rain">
                    <span class="drop"></span><span class="drop"></span><span class="drop"></span>
                    <span class="drop"></span><span class="drop"></span>
                </div>
                <div class="weather-card">
                    <div class="weather-label">{e(location)} dehors</div>
                    <div class="weather-temp">{fmt_num(outdoor_temp, '°C')}</div>
                    <div class="weather-desc">{e(weather_main)} · {e(weather_desc)}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )



def render_weather_scene(weather_df: pd.DataFrame):
    """Rend uniquement la scène météo (sans la copy 'maison confortable…').
    Utilisé sur la page Météo où on veut juste l'animation + la temp extérieure."""
    weather = latest_row(weather_df)
    weather_desc = "Aucune météo disponible"
    weather_main = "Météo"
    outdoor_temp = None
    location = "Genève"
    if weather is not None:
        weather_desc = str(weather.get("weather_desc") or weather.get("weather_main") or "Météo")
        weather_main = str(weather.get("weather_main") or weather_desc)
        outdoor_temp = weather.get("outdoor_temp")
        location = str(weather.get("location") or "Genève")
    stage_class = weather_stage_class(weather_desc)

    st.markdown(
        f"""
        <div class="scene scene-solo {stage_class}">
            <div class="sun"></div>
            <div class="cloud"></div>
            <div class="cloud small"></div>
            <div class="rain">
                <span class="drop"></span><span class="drop"></span><span class="drop"></span>
                <span class="drop"></span><span class="drop"></span>
            </div>
            <div class="weather-card">
                <div class="weather-label">{e(location)} dehors</div>
                <div class="weather-temp">{fmt_num(outdoor_temp, '°C')}</div>
                <div class="weather-desc">{e(weather_main)} · {e(weather_desc)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric(label: str, value: str, note: str):
    st.markdown(
        f"""
        <div class="grid-card">
            <div class="card-label">{e(label)}</div>
            <div class="metric-value">{e(value)}</div>
            <div class="card-note">{e(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_verdict(
    indoor_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    fallback_row=None,
    freshness: FreshnessStatus | None = None,
):
    row = latest_row(indoor_df)
    is_fallback = False
    if row is None and fallback_row is not None:
        row = fallback_row
        is_fallback = True
    if row is None:
        st.markdown(
            """
            <div class="grid-card verdict warn">
                <div class="card-label">Diagnostic</div>
                <div class="verdict-title">En attente de données</div>
                <div class="verdict-body">Aucune mesure intérieure disponible. Le M5Stack n'a pas encore transmis de données.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    temp     = row.get("indoor_temp")
    humidity = row.get("indoor_humidity")
    co2      = row.get("eco2")
    tvoc     = row.get("tvoc")
    score    = comfort_score(temp, humidity, co2, tvoc)
    label, tone = comfort_status(score)
    hum_title, hum_text = humidity_advice(humidity)
    weather = latest_row(weather_df)
    weather_text = ""
    if weather is not None:
        desc = str(weather.get("weather_desc") or weather.get("weather_main") or "")
        if weather_keyword(desc) in ["rain", "thunderstorm"]:
            weather_text = " La météo extérieure indique un risque de pluie : le M5Stack peut rappeler de prendre un parapluie."
        else:
            weather_text = " La météo extérieure ne demande pas d'action immédiate."

    co2_line = ""
    has_co2_val  = co2  is not None and not pd.isna(co2)  and float(co2)  > 0
    has_tvoc_val = tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 0
    if has_co2_val or has_tvoc_val:
        parts = []
        if has_co2_val:
            co2_lbl, _ = co2_advice(co2)
            parts.append(f"CO₂ {int(float(co2))} ppm — {e(co2_lbl)}")
        if has_tvoc_val:
            tvoc_lbl, _ = tvoc_advice(tvoc)
            parts.append(f"COV {int(float(tvoc))} ppb — {e(tvoc_lbl)}")
        co2_line = f'<div class="verdict-air"> {" · ".join(parts)}</div>'

    improvements = comfort_improvements(temp, humidity, co2, tvoc)
    improve_html = ""
    if improvements and score is not None and score < 82:
        items_html = "".join(
            f'<div class="improve-item"><span class="improve-label">{e(lbl)}</span> {e(txt)}</div>'
            for lbl, txt in improvements
        )
        improve_html = f'<div class="improve-section"><div class="improve-title">Ce qui peut être amélioré</div>{items_html}</div>'

    # NB : on dédente l'HTML pour éviter que Markdown interprète
    # l'indentation comme un bloc de code (bug des f-strings indentés).
    card_html = (
        f'<div class="grid-card verdict {tone}">'
        f'<div class="card-label">Diagnostic</div>'
        f'<div class="verdict-title">{e(label)} · {score if score is not None else "—"}/100</div>'
        f'<div class="verdict-body">{e(hum_title)}. {e(hum_text)}{e(weather_text)}</div>'
        f'{co2_line}'
        f'{improve_html}'
    )
    if is_fallback:
        card_html += (
            f'<div style="margin-top:8px;font-size:0.82rem;color:#c97913;">'
            f'⚠ {e(fmt_fallback_note(row))}</div>'
        )
    card_html += '</div>'
    st.markdown(card_html, unsafe_allow_html=True)


def render_insights(insights: list[str]):
    items = "".join(f'<div class="insight">{item}</div>' for item in insights)
    st.markdown(f'<div class="insight-list">{items}</div>', unsafe_allow_html=True)


def chart_layout(title: str, height: int = 330, margin_l: int = 45) -> dict:
    """Layout LED — fond 100% transparent, grilles très discrètes, polices Inter."""
    return dict(
        title=dict(
            text=title,
            x=0,
            font=dict(size=15, color="#0a1a1f", family="Inter, sans-serif", weight=900),
        ) if title else dict(text=""),
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=margin_l, r=20, t=48 if title else 18, b=32),
        font=dict(family="Inter, sans-serif", color="#3d4a52", size=11),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="rgba(10, 26, 31, 0.92)",
            bordercolor="rgba(13, 148, 136, 0.40)",
            font=dict(family="Inter, sans-serif", color="#ffffff", size=12),
        ),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
            bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, sans-serif", color="#3d4a52", size=11),
        ),
        xaxis=dict(
            gridcolor="rgba(15, 23, 42, 0.05)",
            linecolor="rgba(15, 23, 42, 0.08)",
            zerolinecolor="rgba(15, 23, 42, 0.06)",
            showspikes=True, spikecolor="rgba(13, 148, 136, 0.35)",
            spikethickness=1, spikedash="dot", spikemode="across",
        ),
        yaxis=dict(
            gridcolor="rgba(15, 23, 42, 0.05)",
            linecolor="rgba(15, 23, 42, 0.08)",
            zerolinecolor="rgba(15, 23, 42, 0.06)",
        ),
    )


def _hex_to_rgba(hex_str: str, alpha: float) -> str:
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def line_chart(df: pd.DataFrame, y_columns: list[dict], title: str, height: int = 330) -> go.Figure:
    """Effet LED par triple-stack : 3 traces empilées (bloom large + glow + ligne)."""
    fig = go.Figure()
    if not df.empty:
        for item in y_columns:
            color = item["color"]
            x = df["timestamp"]
            y = df[item["column"]]

            # Layer 1 : bloom large (donne le halo flou)
            fig.add_trace(go.Scatter(
                x=x, y=y, mode="lines",
                line=dict(color=_hex_to_rgba(color, 0.12), width=12, shape="spline", smoothing=0.85),
                hoverinfo="skip",
                showlegend=False,
            ))
            # Layer 2 : glow intermédiaire
            fig.add_trace(go.Scatter(
                x=x, y=y, mode="lines",
                line=dict(color=_hex_to_rgba(color, 0.30), width=6, shape="spline", smoothing=0.85),
                hoverinfo="skip",
                showlegend=False,
            ))
            # Layer 3 : ligne nette (la trace officielle = hover + légende)
            fig.add_trace(go.Scatter(
                x=x, y=y, mode="lines",
                name=item["name"],
                line=dict(color=color, width=2.6, shape="spline", smoothing=0.85),
                fill=item.get("fill", None),
                fillcolor=item.get("fillcolor", _hex_to_rgba(color, 0.06)) if item.get("fill") else None,
            ))
    fig.update_layout(**chart_layout(title, height))
    return fig


def render_room_compass(summary: pd.DataFrame, fallback_summary: pd.DataFrame | None = None):
    if not summary.empty:
        active = summary
    elif fallback_summary is not None and not fallback_summary.empty:
        active = fallback_summary
    else:
        active = pd.DataFrame()
    is_fallback = summary.empty and not active.empty
    if active.empty:
        st.info("Aucune mesure par pièce disponible. Sélectionnez une pièce sur le M5Stack avant de le poser.")
        return
    if is_fallback:
        st.markdown(
            '<div style="font-size:0.82rem;color:#c97913;margin-bottom:8px;">'
            '⚠ Aucune nouvelle mesure par pièce sur cette période. Dernières pièces connues :'
            '</div>',
            unsafe_allow_html=True,
        )
    columns = st.columns(min(4, len(active)))
    for idx, (_, row) in enumerate(active.head(8).iterrows()):
        score = row.get("score")
        score_value = 0 if pd.isna(score) else int(score)
        status, tone = comfort_status(score_value)
        motion = int(row.get("motion_count") or 0)

        # ── Recommandation par pièce (top 1 ou 2 actions) ──
        temp = row.get("temp"); humidity = row.get("humidity")
        co2 = row.get("co2");   tvoc = row.get("tvoc")
        improvements = comfort_improvements(temp, humidity, co2, tvoc)
        if improvements:
            reco_items = "".join(
                f'<div class="reco-item"><b>{e(lbl)}</b> {e(txt)}</div>'
                for lbl, txt in improvements[:2]
            )
            reco_html = (
                '<div class="room-reco">'
                '<div class="reco-title">À surveiller</div>'
                f'{reco_items}'
                '</div>'
            )
        else:
            reco_html = (
                '<div class="room-reco reco-ok">'
                '<div class="reco-title">Tout est OK</div>'
                '<div class="reco-item">Aucune action recommandée pour cette pièce.</div>'
                '</div>'
            )

        with columns[idx % len(columns)]:
            st.markdown(
                f"""
                <div class="room-card room-card-{tone}">
                    <div class="room-top">
                        <div>
                            <div class="room-name">{e(row['room'])}</div>
                            <div class="card-note">{e(status)} · {e(fmt_time(row['last_seen']))}</div>
                        </div>
                        <div class="room-score room-score-{tone}">{score_value}</div>
                    </div>
                    <div class="progress"><span style="width:{score_value}%"></span></div>
                    <div class="card-note room-metrics">
                        🌡️ {fmt_num(row.get('temp'), '°C')}
                        &nbsp;·&nbsp; 💧 {fmt_num(row.get('humidity'), '%')}
                        &nbsp;·&nbsp; 👣 {motion}
                    </div>
                    {reco_html}
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_motion_chart(df: pd.DataFrame):
    if df.empty or "motion_detected" not in df.columns:
        st.info("Aucune donnée de mouvement.")
        return
    motion_df = df.copy()
    motion_df["motion_level"] = motion_df["motion_detected"].astype(int)
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=motion_df["timestamp"],
        y=motion_df["motion_level"],
        name="Mouvement",
        marker_color="rgba(194,65,53,0.70)",
        hovertemplate="%{x}<br>mouvement=%{y}<extra></extra>",
    ))
    fig.update_layout(**chart_layout("", 285, margin_l=85))
    fig.update_yaxes(tickvals=[0, 1], ticktext=["calme", "mouvement"], range=[0, 1.15])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)


def render_room_frequentation_chart(df: pd.DataFrame):
    """Classement design des pièces les plus fréquentées (barres horizontales animées)."""
    if df.empty or "motion_detected" not in df.columns or "room" not in df.columns:
        st.info("Pas de données de présence pour classer les pièces.")
        return

    grouped = (
        df.assign(motion=df["motion_detected"].astype(int))
          .groupby("room", as_index=False)["motion"].sum()
          .rename(columns={"motion": "count"})
          .sort_values("count", ascending=False)
    )
    grouped = grouped[grouped["count"] > 0]
    if grouped.empty:
        st.info("Aucun mouvement détecté sur cette période.")
        return

    total = float(grouped["count"].sum()) or 1.0
    max_count = float(grouped["count"].max()) or 1.0
    medals = ["🥇", "🥈", "🥉"]
    rows_html = []
    for idx, row in enumerate(grouped.itertuples(index=False)):
        room = str(row.room)
        count = int(row.count)
        pct_total = 100.0 * count / total
        pct_bar   = 100.0 * count / max_count
        medal = medals[idx] if idx < 3 else f"<span class='freq-rank'>#{idx + 1}</span>"
        top_cls = "freq-top" if idx == 0 else ""
        rows_html.append(
            f"""
            <div class="freq-row {top_cls}">
                <div class="freq-name">
                    <span class="freq-medal">{medal}</span>
                    <span class="freq-roomname">{e(room)}</span>
                </div>
                <div class="freq-track">
                    <div class="freq-bar" style="--w:{pct_bar:.1f}%;">
                        <span class="freq-count">{count}</span>
                    </div>
                </div>
                <div class="freq-pct">{pct_total:.0f}%</div>
            </div>
            """
        )

    html_block = f"""
<style>
.freq-wrap {{
    background: linear-gradient(160deg, rgba(255,255,255,0.85), rgba(244,253,251,0.65));
    border: 1px solid rgba(13, 148, 136, 0.14);
    border-radius: 22px;
    padding: 22px 26px;
    box-shadow: 0 18px 44px rgba(15, 23, 42, 0.08),
                inset 0 1px 0 rgba(255,255,255,0.7);
    backdrop-filter: blur(8px);
}}
.freq-head {{
    display: flex; align-items: baseline; justify-content: space-between;
    margin-bottom: 18px;
}}
.freq-title {{
    font-size: 0.95rem; font-weight: 900; letter-spacing: 0.06em;
    color: #0f172a; text-transform: uppercase;
}}
.freq-total {{
    font-size: 0.78rem; font-weight: 800; color: #0d9488;
    background: rgba(13, 148, 136, 0.10);
    padding: 4px 10px; border-radius: 999px;
}}
.freq-row {{
    display: grid;
    grid-template-columns: 150px 1fr 60px;
    align-items: center;
    gap: 14px;
    padding: 8px 0;
}}
.freq-row + .freq-row {{ border-top: 1px dashed rgba(15, 23, 42, 0.06); }}
.freq-name {{
    display: flex; align-items: center; gap: 8px;
    font-weight: 800; color: #0a1a1f; font-size: 0.92rem;
}}
.freq-medal {{ font-size: 1.15rem; }}
.freq-rank {{
    font-size: 0.72rem; font-weight: 900;
    color: #64748b; background: rgba(100, 116, 139, 0.12);
    padding: 2px 7px; border-radius: 8px;
}}
.freq-track {{
    position: relative;
    height: 22px;
    background: rgba(15, 23, 42, 0.05);
    border-radius: 999px;
    overflow: hidden;
}}
.freq-bar {{
    height: 100%;
    width: var(--w);
    border-radius: 999px;
    background: linear-gradient(90deg, #06b6d4 0%, #0d9488 45%, #14b8a6 80%, #34d399 100%);
    box-shadow: 0 4px 14px rgba(13, 148, 136, 0.30),
                inset 0 1px 0 rgba(255,255,255,0.45);
    position: relative;
    display: flex; align-items: center; justify-content: flex-end;
    padding-right: 10px;
    animation: freqGrow 1.1s cubic-bezier(0.22, 1, 0.36, 1) both;
    overflow: hidden;
}}
.freq-bar::after {{
    content: ""; position: absolute; inset: 0;
    background: linear-gradient(120deg,
        transparent 0%, transparent 38%,
        rgba(255,255,255,0.45) 50%,
        transparent 62%, transparent 100%);
    background-size: 220% 100%;
    animation: freqShine 3.4s ease-in-out infinite;
    pointer-events: none;
}}
.freq-count {{
    position: relative; z-index: 2;
    font-size: 0.78rem; font-weight: 900; color: #ffffff;
    text-shadow: 0 1px 2px rgba(0,0,0,0.25);
}}
.freq-row.freq-top .freq-bar {{
    background: linear-gradient(90deg, #f59e0b 0%, #f97316 45%, #ef4444 80%, #ec4899 100%);
    box-shadow: 0 6px 20px rgba(249, 115, 22, 0.45),
                inset 0 1px 0 rgba(255,255,255,0.5);
}}
.freq-row.freq-top .freq-roomname {{
    background: linear-gradient(90deg, #f59e0b, #ef4444);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent;
}}
.freq-pct {{
    text-align: right; font-weight: 900; color: #0d9488;
    font-size: 0.95rem;
}}
@keyframes freqGrow {{
    from {{ width: 0; }}
    to   {{ width: var(--w); }}
}}
@keyframes freqShine {{
    0%, 100% {{ background-position: -120% 0; }}
    50%      {{ background-position:  220% 0; }}
}}
@media (max-width: 640px) {{
    .freq-row {{ grid-template-columns: 110px 1fr 50px; gap: 8px; }}
    .freq-name {{ font-size: 0.82rem; }}
}}
</style>
<div class="freq-wrap">
    <div class="freq-head">
        <span class="freq-title">🏆 Classement présence</span>
        <span class="freq-total">{int(total)} passages cumulés</span>
    </div>
    {''.join(rows_html)}
</div>
"""
    if hasattr(st, "html"):
        st.html(html_block)
    else:
        st.markdown(html_block, unsafe_allow_html=True)


def render_forecasts(weather_df: pd.DataFrame, fallback_weather_df: pd.DataFrame | None = None):
    if not weather_df.empty:
        active_df = weather_df
    elif fallback_weather_df is not None and not fallback_weather_df.empty:
        active_df = fallback_weather_df
    else:
        active_df = pd.DataFrame()
    if active_df.empty:
        st.markdown(
            """
            <div class="grid-card">
                <div class="card-label">Prévisions</div>
                <div class="verdict-title" style="font-size:1.1rem;">Prévisions indisponibles</div>
                <div class="card-note">Aucune donnée météo reçue sur cette période.
                Consultez la vue 30 jours pour accéder aux dernières prévisions enregistrées.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return
    is_fallback = weather_df.empty and not active_df.empty
    row = latest_row(active_df)
    forecasts = [
        parse_forecast(row.get("forecast_day_1", ""), 1),
        parse_forecast(row.get("forecast_day_2", ""), 2),
        parse_forecast(row.get("forecast_day_3", ""), 3),
    ]
    if is_fallback:
        st.markdown(
            f'<div style="font-size:0.82rem;color:#c97913;margin-bottom:8px;">⚠ Prévisions issues de la dernière météo connue · {html.escape(fmt_ts_fr(row.get("timestamp")))}</div>',
            unsafe_allow_html=True,
        )
    cols = st.columns(3)
    for col, forecast in zip(cols, forecasts):
        with col:
            st.markdown(
                f"""
                <div class="forecast-card">
                    <div class="forecast-icon">{e(forecast['icon'])}</div>
                    <div class="forecast-day">{e(forecast['day'])}</div>
                    <div class="forecast-main">{e(forecast['description'])}</div>
                    <div class="forecast-temp">{e(forecast['temp'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_voice_panel():
    examples = [
        "Quelle était l'humidité hier ?",
        "Est-ce qu'il y a eu du mouvement dans le salon ?",
        "Dois-je prendre un parapluie ?",
        "Quelle pièce est la plus confortable ?",
    ]
    chips = "".join(f'<span class="voice-chip">{e(text)}</span>' for text in examples)
    st.markdown(
        f"""
        <div class="voice-panel">
            <div class="card-label">Assistant vocal</div>
            <div class="verdict-title">Interrogez l'historique, même hors ligne.</div>
            <div class="verdict-body">
                Le M5Stack répond en local quand il est actif.
                BigQuery conserve l'intégralité de l'historique &mdash;
                les données passées restent consultables à tout moment,
                même si l'appareil est éteint.
            </div>
            <div style="margin-top:12px;">{chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _chat_content(project: str, dataset: str):
    """Contenu du chat — isolé en fragment pour que les reruns
       ne ferment pas le popover Streamlit."""
    ready, reason = chatbot_ready()

    avatar_svg = (
        '<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>'
        '<circle cx="8.5" cy="12" r="1" fill="white"/>'
        '<circle cx="12" cy="12" r="1" fill="white"/>'
        '<circle cx="15.5" cy="12" r="1" fill="white"/>'
        '</svg>'
    )

    # 1) HEADER
    st.markdown(
        f"""
        <div class="chatbot-head">
            <div class="bot-avatar">{avatar_svg}</div>
            <div>
                <div class="chatbot-title">Assistant Maison</div>
                <div class="chatbot-subtitle">En ligne</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not ready:
        st.warning(reason)

    # 2) MESSAGES + typing indicator
    pending_q = st.session_state.get("maison_chat_pending_q")
    bubbles_html = []
    for msg in st.session_state.maison_chat_messages[-12:]:
        role = "user" if msg.get("role") == "user" else "assistant"
        extras = ""
        if msg.get("error"):
            extras += f'<div class="chat-error">{e(msg["error"])}</div>'
        content = e(msg.get("content", "")).replace("\n", "<br>")
        if role == "assistant":
            bubbles_html.append(
                '<div class="chat-row assistant">'
                '<div class="chat-avatar-mini">AI</div>'
                f'<div class="chat-bubble assistant">{content}{extras}</div>'
                '</div>'
            )
        else:
            bubbles_html.append(
                '<div class="chat-row user">'
                f'<div class="chat-bubble user">{content}</div>'
                '</div>'
            )
    if pending_q:
        bubbles_html.append(
            '<div class="chat-row assistant">'
            '<div class="chat-avatar-mini">AI</div>'
            '<div class="chat-bubble assistant typing-bubble">'
            '<span class="typing-dot"></span>'
            '<span class="typing-dot"></span>'
            '<span class="typing-dot"></span>'
            '</div></div>'
        )
    st.markdown(
        '<div class="chatbot-stream">' + "".join(bubbles_html) + "</div>",
        unsafe_allow_html=True,
    )

    # 3) INPUT
    with st.form("maison_chatbot_form", clear_on_submit=True):
        question = st.text_area(
            "Question",
            placeholder="Écrivez un message…",
            height=68,
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("Envoyer", disabled=not ready)

    # ── PHASE 1 : nouvelle question → affiche bulle user + typing
    if submitted and question.strip():
        user_question = question.strip()
        st.session_state.maison_chat_messages.append(
            {"role": "user", "content": user_question, "sql": ""}
        )
        st.session_state["maison_chat_pending_q"] = user_question
        st.rerun(scope="fragment")
        return

    # ── PHASE 2 : traitement de la question en attente
    if pending_q:
        result = answer_question(
            pending_q,
            get_bq_client(),
            project,
            dataset,
        )
        if result.ok:
            st.session_state.maison_chat_messages.append(
                {"role": "assistant", "content": result.answer, "sql": result.sql}
            )
        else:
            st.session_state.maison_chat_messages.append(
                {
                    "role": "assistant",
                    "content": "Désolé, je n'ai pas pu trouver la réponse.",
                    "sql": result.sql,
                    "error": result.error,
                }
            )
        st.session_state["maison_chat_pending_q"] = None
        st.rerun(scope="fragment")


# Décorateur fragment : isole le rerun à l'intérieur du chat
# → le popover reste OUVERT entre les envois de messages
if hasattr(st, "fragment"):
    _chat_fragment = st.fragment(_chat_content)
else:
    # Fallback pour vieilles versions Streamlit (avant 1.33)
    _chat_fragment = _chat_content


def render_chatbot(project: str, dataset: str):
    if "maison_chat_messages" not in st.session_state:
        st.session_state.maison_chat_messages = [
            {
                "role": "assistant",
                "content": (
                    "Bonjour, je suis l'assistant de votre maison. "
                    "Posez-moi une question."
                ),
                "sql": "",
            }
        ]

    with st.popover("Chat", use_container_width=False):
        _chat_fragment(project, dataset)



SPLASH_HTML = """
<style>
/* ════════════════════ SPLASH SCREEN ════════════════════ */
@keyframes splashExit {
    0%, 85%   { opacity: 1; visibility: visible; pointer-events: all; }
    100%      { opacity: 0; visibility: hidden; pointer-events: none; }
}
@keyframes bgPulse {
    0%, 100% { background-position: 0% 50%; }
    50%      { background-position: 100% 50%; }
}
@keyframes ringExpand {
    0%   { transform: scale(0); opacity: 0.85; border-width: 4px; }
    100% { transform: scale(7); opacity: 0; border-width: 1px; }
}
@keyframes drawHouse {
    0%   { stroke-dashoffset: 600; opacity: 0; }
    10%  { opacity: 1; }
    100% { stroke-dashoffset: 0; opacity: 1; }
}
@keyframes fillHouse {
    0%, 60% { fill-opacity: 0; }
    100%    { fill-opacity: 1; }
}
@keyframes houseGlow {
    0%, 100% { filter: drop-shadow(0 0 18px rgba(20, 184, 166, 0.55)); }
    50%      { filter: drop-shadow(0 0 38px rgba(52, 211, 153, 0.95)); }
}
@keyframes letterPop {
    0%   { opacity: 0; transform: translateY(28px) scale(0.6) rotateX(-90deg); filter: blur(8px); }
    60%  { opacity: 1; transform: translateY(-4px) scale(1.06) rotateX(0deg); filter: blur(0); }
    100% { transform: translateY(0) scale(1) rotateX(0deg); }
}
@keyframes subtitleReveal {
    0%, 60% { opacity: 0; transform: translateY(10px); letter-spacing: 0.4em; }
    100%    { opacity: 1; transform: translateY(0); letter-spacing: 0.18em; }
}
@keyframes loaderFill {
    0%   { width: 0%; }
    100% { width: 100%; }
}
@keyframes particleFloat {
    0%   { transform: translate3d(0,0,0) scale(0.6); opacity: 0; }
    20%  { opacity: 0.9; }
    100% { transform: translate3d(var(--dx), var(--dy), 0) scale(1.2); opacity: 0; }
}
@keyframes scanLine {
    0%   { transform: translateY(-100vh); opacity: 0; }
    20%  { opacity: 1; }
    80%  { opacity: 1; }
    100% { transform: translateY(100vh); opacity: 0; }
}

.splash-overlay {
    position: fixed;
    inset: 0;
    z-index: 999999;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    background:
        radial-gradient(circle at 30% 40%, #134e4a 0%, transparent 50%),
        radial-gradient(circle at 70% 65%, #0d9488 0%, transparent 55%),
        linear-gradient(135deg, #020617 0%, #0f172a 40%, #134e4a 100%);
    background-size: 200% 200%;
    animation:
        bgPulse 5s ease-in-out infinite,
        splashExit 4.6s ease-out forwards;
}

/* Ondes concentriques qui s'expandent */
.splash-overlay::before,
.splash-overlay::after {
    content: "";
    position: absolute;
    top: 50%; left: 50%;
    width: 120px; height: 120px;
    margin: -60px 0 0 -60px;
    border: 2px solid rgba(52, 211, 153, 0.55);
    border-radius: 50%;
    animation: ringExpand 2.8s ease-out infinite;
}
.splash-overlay::after { animation-delay: 0.9s; }

/* Ligne de scan vertical (effet sci-fi) */
.splash-scan {
    position: absolute;
    inset: 0;
    background: linear-gradient(180deg, transparent 48%, rgba(52, 211, 153, 0.18) 50%, transparent 52%);
    animation: scanLine 2.2s ease-in-out forwards;
    pointer-events: none;
}

/* Particules flottantes */
.splash-particles {
    position: absolute;
    inset: 0;
    pointer-events: none;
}
.splash-particles span {
    position: absolute;
    width: 6px; height: 6px;
    border-radius: 50%;
    background: #34d399;
    box-shadow: 0 0 14px #34d399;
    opacity: 0;
    animation: particleFloat 2.6s ease-out forwards;
}

/* Contenu central */
.splash-content {
    position: relative;
    z-index: 5;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 22px;
}

.splash-house {
    width: 130px;
    height: 130px;
    animation: houseGlow 2.4s ease-in-out infinite;
}
.splash-house path {
    stroke: #34d399;
    stroke-width: 3;
    fill: #14b8a6;
    fill-opacity: 0;
    stroke-dasharray: 600;
    stroke-dashoffset: 600;
    stroke-linecap: round;
    stroke-linejoin: round;
    animation:
        drawHouse 2.0s cubic-bezier(0.6, 0.04, 0.2, 1) 0.3s forwards,
        fillHouse 1.4s ease-out 1.9s forwards;
}

.splash-title {
    font-family: Inter, system-ui, sans-serif;
    font-size: 4.2rem;
    font-weight: 900;
    letter-spacing: -0.02em;
    color: #ffffff;
    margin: 0;
    perspective: 600px;
    text-shadow: 0 0 30px rgba(52, 211, 153, 0.4);
}
.splash-title span {
    display: inline-block;
    opacity: 0;
    animation: letterPop 0.65s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
}
.splash-title span.gap { width: 0.45ch; }

.splash-subtitle {
    color: rgba(255,255,255,0.78);
    font-size: 0.95rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.18em;
    opacity: 0;
    animation: subtitleReveal 1.2s ease-out 2.8s forwards;
}

.splash-loader {
    width: 240px;
    height: 3px;
    background: rgba(255,255,255,0.12);
    border-radius: 99px;
    overflow: hidden;
    margin-top: 12px;
    opacity: 0;
    animation: subtitleReveal 0.5s ease-out 3.1s forwards;
}
.splash-loader-bar {
    height: 100%;
    background: linear-gradient(90deg, #14b8a6, #34d399, #fbbf24);
    border-radius: 99px;
    box-shadow: 0 0 12px rgba(52, 211, 153, 0.8);
    animation: loaderFill 1.3s cubic-bezier(0.4, 0, 0.2, 1) 3.2s forwards;
}

/* Bande défilante d'icônes des pièces dans la splash */
@keyframes splashRoomsRoll {
    0%   { transform: translateX(0); }
    100% { transform: translateX(-50%); }
}
@keyframes splashRoomsReveal {
    0%   { opacity: 0; transform: translateY(20px); }
    100% { opacity: 1; transform: translateY(0); }
}
.splash-rooms {
    width: 320px;
    height: 64px;
    overflow: hidden;
    margin-top: 4px;
    opacity: 0;
    mask-image: linear-gradient(90deg, transparent 0%, black 12%, black 88%, transparent 100%);
    -webkit-mask-image: linear-gradient(90deg, transparent 0%, black 12%, black 88%, transparent 100%);
    animation: splashRoomsReveal 0.6s ease-out 2.4s both;
}
.splash-rooms-track {
    display: flex;
    width: 100%;
    animation: splashRoomsRoll 7s linear 2.6s infinite;
}
.splash-rooms-track span {
    flex-shrink: 0;
    width: 64px;
    height: 64px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 2.4rem;
    filter: drop-shadow(0 0 12px rgba(52, 211, 153, 0.45));
}
</style>

<div class="splash-overlay">
  <div class="splash-scan"></div>

  <div class="splash-particles">
    <span style="left:12%; top:80%; --dx:20px; --dy:-380px; animation-delay:0.1s;"></span>
    <span style="left:22%; top:90%; --dx:-30px; --dy:-450px; animation-delay:0.25s;"></span>
    <span style="left:34%; top:85%; --dx:14px; --dy:-420px; animation-delay:0.4s;"></span>
    <span style="left:46%; top:95%; --dx:-22px; --dy:-500px; animation-delay:0.15s;"></span>
    <span style="left:58%; top:88%; --dx:28px; --dy:-440px; animation-delay:0.35s;"></span>
    <span style="left:70%; top:82%; --dx:-18px; --dy:-410px; animation-delay:0.2s;"></span>
    <span style="left:84%; top:90%; --dx:12px; --dy:-460px; animation-delay:0.5s;"></span>
    <span style="left:18%; top:20%; --dx:-30px; --dy:300px; animation-delay:0.6s;"></span>
    <span style="left:48%; top:14%; --dx:20px; --dy:350px; animation-delay:0.8s;"></span>
    <span style="left:80%; top:18%; --dx:-15px; --dy:280px; animation-delay:1.0s;"></span>
    <span style="left:5%; top:50%; --dx:380px; --dy:-30px; animation-delay:0.3s;"></span>
    <span style="left:95%; top:50%; --dx:-380px; --dy:-30px; animation-delay:0.45s;"></span>
  </div>

  <div class="splash-content">
    <svg class="splash-house" viewBox="0 0 100 100">
      <path d="M50 12 L88 48 L80 48 L80 86 L58 86 L58 60 L42 60 L42 86 L20 86 L20 48 L12 48 Z"/>
    </svg>

    <h1 class="splash-title">__TITLE_SPANS__</h1>

    <div class="splash-subtitle">Confort intelligent · en temps réel</div>

    <!-- Bande défilante d'icônes des pièces -->
    <div class="splash-rooms">
      <div class="splash-rooms-track">
        <span>🛋️</span><span>🛏️</span><span>🍳</span>
        <span>💻</span><span>🌿</span><span>🏠</span>
        <span>🛋️</span><span>🛏️</span><span>🍳</span>
        <span>💻</span><span>🌿</span><span>🏠</span>
      </div>
    </div>

    <div class="splash-loader">
      <div class="splash-loader-bar"></div>
    </div>
  </div>
</div>
"""


def _build_splash_html() -> str:
    # Lettres avec leurs delays (en s) ; None = gap entre mots
    letters = [
        ("M", 1.30), ("a", 1.40), ("i", 1.50), ("s", 1.60),
        ("o", 1.70), ("n", 1.80),
        (" ", None),
        ("V", 2.00), ("i", 2.10), ("v", 2.20), ("a", 2.30),
        ("n", 2.40), ("t", 2.50), ("e", 2.60),
    ]
    parts = []
    for char, delay in letters:
        if delay is None:
            parts.append('<span class="gap"></span>')
        else:
            parts.append(f'<span style="animation-delay:{delay}s;">{char}</span>')
    # Un span par ligne pour éviter que Markdown sorte du mode HTML
    spans = "\n".join(parts)
    return SPLASH_HTML.replace("__TITLE_SPANS__", spans)


# ════════════════════════════════════════════════════════════
#                LOADER DE DONNÉES (partagé)
# ════════════════════════════════════════════════════════════
def load_data(selected_room: str, hours: int):
    """Charge indoor + all_indoor + weather + fallback pour la période donnée."""
    project, dataset = get_project_dataset()
    try:
        all_indoor = fetch_indoor(ALL_ROOMS_VALUE, hours)
        indoor_df = fetch_indoor(selected_room, hours)
        weather_df = fetch_weather(hours)
    except Exception as exc:
        st.error("Connexion BigQuery impossible.")
        st.code(str(exc))
        return None

    freshness = get_freshness_status(indoor_df, hours)
    fallback_indoor = pd.DataFrame()
    fallback_all_indoor = pd.DataFrame()
    fallback_weather = pd.DataFrame()

    if indoor_df.empty:
        fallback_indoor = fetch_latest_indoor(selected_room, project, dataset)
        fallback_all_indoor = fetch_latest_indoor(ALL_ROOMS_VALUE, project, dataset)
        freshness = enrich_freshness_with_fallback(freshness, fallback_indoor)
    if weather_df.empty:
        fallback_weather = fetch_latest_weather(project, dataset)

    eff_indoor = indoor_df if not indoor_df.empty else fallback_indoor
    eff_all_indoor = all_indoor if not all_indoor.empty else fallback_all_indoor
    eff_weather = weather_df if not weather_df.empty else fallback_weather

    return {
        "project": project, "dataset": dataset,
        "indoor_df": indoor_df, "all_indoor": all_indoor, "weather_df": weather_df,
        "fallback_indoor": fallback_indoor, "fallback_all_indoor": fallback_all_indoor,
        "fallback_weather": fallback_weather,
        "eff_indoor": eff_indoor, "eff_all_indoor": eff_all_indoor, "eff_weather": eff_weather,
        "freshness": freshness,
        "using_fallback_indoor": indoor_df.empty and not eff_indoor.empty,
        "using_fallback_weather": weather_df.empty and not eff_weather.empty,
    }


# ════════════════════════════════════════════════════════════
#                 PAGE : ACCUEIL (vue globale)
# ════════════════════════════════════════════════════════════
# Messages rigolos selon la pièce où on passe le plus de temps
TOP_ROOM_QUIPS = {
    "Salon":   ("🛋️", "Roi du canapé",
                "Toi et le sofa, c'est une belle histoire d'amour. Pense quand même à bouger un peu."),
    "Chambre": ("🛏️", "Sortez un peu de votre grotte",
                "Vous passez clairement plus de temps au lit que la moyenne. Le monde extérieur existe, promis."),
    "Cuisine": ("🍳", "Sacré cuisinier",
                "À ce rythme, on attend votre passage à Top Chef. Ou alors c'est juste le frigo qui parle…"),
    "Bureau":  ("💻", "Workaholic detected",
                "Vous tenez plus longtemps que votre chaise. Pensez à respirer un coup et boire de l'eau."),
    "Balcon":  ("🌿", "Amateur d'air frais",
                "Le balcon vous appelle plus que votre lit. Petit côté écolo bien sympathique."),
}


def render_top_room_quip(all_indoor: pd.DataFrame):
    """Trouve la pièce avec le plus de mouvements détectés et balance un message rigolo."""
    if all_indoor.empty or "motion_detected" not in all_indoor.columns or "room" not in all_indoor.columns:
        return
    by_room = (
        all_indoor[all_indoor["motion_detected"] == True]   # noqa: E712
        .groupby("room").size().sort_values(ascending=False)
    )
    if by_room.empty:
        return
    top_room = str(by_room.index[0])
    top_count = int(by_room.iloc[0])
    total = int(by_room.sum())
    pct = round(100 * top_count / total) if total else 0

    icon, title, joke = TOP_ROOM_QUIPS.get(
        top_room,
        ("🏠", "Votre QG", f"Vous passez le plus de temps dans {top_room} — c'est votre pièce préférée !"),
    )

    st.markdown(
        f"""
        <div class="top-room-card">
            <div class="top-room-icon">{icon}</div>
            <div class="top-room-info">
                <div class="top-room-eyebrow">PIÈCE PRÉFÉRÉE · {pct}% DES MOUVEMENTS</div>
                <div class="top-room-title">{title}</div>
                <div class="top-room-text">{e(joke)}</div>
                <div class="top-room-meta">{top_count} mouvements détectés dans <b>{e(top_room)}</b> sur les {total} total.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_m5stack_features():
    """Présente ce que fait le M5Stack avec une illustration SVG flottante."""
    # textwrap.dedent retire l'indentation commune → Markdown rend l'HTML proprement
    html_block = textwrap.dedent("""
<div class="m5-features">
            <!-- Illustration M5Stack à gauche -->
            <div class="m5-device-wrap">
                <div class="m5-glow"></div>
                <svg class="m5-device" viewBox="0 0 200 220" xmlns="http://www.w3.org/2000/svg">
                    <defs>
                        <linearGradient id="m5Body" x1="0%" y1="0%" x2="0%" y2="100%">
                            <stop offset="0%" stop-color="#2a2f38"/>
                            <stop offset="100%" stop-color="#0f1116"/>
                        </linearGradient>
                        <linearGradient id="m5Screen" x1="0%" y1="0%" x2="100%" y2="100%">
                            <stop offset="0%" stop-color="#fb7185"/>
                            <stop offset="50%" stop-color="#fbbf24"/>
                            <stop offset="100%" stop-color="#34d399"/>
                        </linearGradient>
                    </defs>
                    <!-- Corps du M5Stack Core2 -->
                    <rect x="30" y="30" width="140" height="150" rx="14" fill="url(#m5Body)" stroke="#1a1d24" stroke-width="2"/>
                    <!-- Écran -->
                    <rect x="44" y="44" width="112" height="100" rx="6" fill="#0a0b0e"/>
                    <!-- Contenu écran : "MAISON" + valeurs -->
                    <text x="100" y="62" text-anchor="middle" font-family="Inter, sans-serif" font-size="9" font-weight="900" fill="#34d399">MAISON</text>
                    <text x="100" y="93" text-anchor="middle" font-family="Inter, sans-serif" font-size="26" font-weight="900" fill="#ffffff" class="m5-temp">22°</text>
                    <text x="100" y="113" text-anchor="middle" font-family="Inter, sans-serif" font-size="8" font-weight="700" fill="#fbbf24">SALON</text>
                    <text x="100" y="130" text-anchor="middle" font-family="Inter, sans-serif" font-size="7" font-weight="600" fill="#5eead4">CO2 · 432 ppm</text>
                    <!-- 3 boutons en bas -->
                    <circle cx="64" cy="160" r="6" fill="#3a3f48" stroke="#1a1d24"/>
                    <circle cx="100" cy="160" r="6" fill="#3a3f48" stroke="#1a1d24"/>
                    <circle cx="136" cy="160" r="6" fill="#3a3f48" stroke="#1a1d24"/>
                    <!-- LED status -->
                    <circle cx="170" cy="40" r="3" fill="#34d399" class="m5-led"/>
                    <!-- Logo M5 -->
                    <text x="100" y="195" text-anchor="middle" font-family="Inter, sans-serif" font-size="9" font-weight="900" fill="#fbbf24" letter-spacing="2">M5 STACK</text>
                    <!-- Ondes WiFi (3 arcs) -->
                    <g class="m5-waves" transform="translate(160, 30)">
                        <path d="M0,18 A18 18 0 0 1 18,0" stroke="#34d399" stroke-width="2.5" fill="none" stroke-linecap="round" opacity="0.85"/>
                        <path d="M4,22 A14 14 0 0 1 22,4" stroke="#34d399" stroke-width="2" fill="none" stroke-linecap="round" opacity="0.6"/>
                        <path d="M8,26 A10 10 0 0 1 26,8" stroke="#34d399" stroke-width="1.6" fill="none" stroke-linecap="round" opacity="0.4"/>
                    </g>
                    <!-- Ondes son alarme (côté gauche, ressort sur "alarme CO2") -->
                    <g class="m5-sound" transform="translate(20, 100)">
                        <path d="M10,-10 A14 14 0 0 0 10,10" stroke="#fb7185" stroke-width="2" fill="none" stroke-linecap="round" opacity="0.7"/>
                        <path d="M4,-14 A20 20 0 0 0 4,14" stroke="#fb7185" stroke-width="1.5" fill="none" stroke-linecap="round" opacity="0.4"/>
                    </g>
                </svg>
            </div>

            <!-- Features à droite -->
            <div class="m5-features-list">
                <div class="m5-features-title">
                    <span class="eyebrow">Que fait le M5Stack ?</span>
                    <div class="m5-features-headline">Un compagnon de pièce intelligent</div>
                </div>
                <div class="m5-feature">
                    <div class="m5-feat-icon">🗣️</div>
                    <div>
                        <div class="m5-feat-title">Annonce vocale à votre arrivée</div>
                        <div class="m5-feat-text">Quand vous entrez dans une pièce, le M5Stack <b>annonce à voix haute</b> la <b>température</b>, l'<b>humidité</b> et la <b>qualité de l'air</b> autour de vous.</div>
                    </div>
                </div>
                <div class="m5-feature">
                    <div class="m5-feat-icon">🚨</div>
                    <div>
                        <div class="m5-feat-title">Alarme CO₂ avec voix</div>
                        <div class="m5-feat-text">Si le <b>CO₂ dépasse 1200&nbsp;ppm</b>, l'écran clignote en rouge, un bip d'alarme retentit et une <b>voix vous demande d'ouvrir la fenêtre</b>.</div>
                    </div>
                </div>
                <div class="m5-feature">
                    <div class="m5-feat-icon">🎙️</div>
                    <div>
                        <div class="m5-feat-title">Assistant vocal intégré</div>
                        <div class="m5-feat-text">Appuyez sur le bouton dédié pour poser une question à voix haute. Le M5Stack <b>écoute, comprend et répond</b> via le cloud.</div>
                    </div>
                </div>
                <div class="m5-feature">
                    <div class="m5-feat-icon">☁️</div>
                    <div>
                        <div class="m5-feat-title">Connecté au cloud en temps réel</div>
                        <div class="m5-feat-text">Toutes les mesures sont envoyées sur <b>BigQuery</b> et la météo de Genève est récupérée via <b>OpenWeather</b>.</div>
                    </div>
                </div>
            </div>
        </div>
""")
    # Force tous les lignes en colonne 0 pour éviter le bug Markdown "code block"
    html_block = "\n".join(line.lstrip() for line in html_block.splitlines())
    st.markdown(html_block, unsafe_allow_html=True)


def page_accueil(data, selected_room, room_labels, selected_range, hours):
    eff_indoor = data["eff_indoor"]
    eff_weather = data["eff_weather"]
    eff_all_indoor = data["eff_all_indoor"]
    indoor_df = data["indoor_df"]
    all_indoor = data["all_indoor"]
    weather_df = data["weather_df"]
    freshness = data["freshness"]
    using_fallback_indoor = data["using_fallback_indoor"]
    using_fallback_weather = data["using_fallback_weather"]
    fallback_indoor = data["fallback_indoor"]
    fallback_all_indoor = data["fallback_all_indoor"]
    fallback_weather = data["fallback_weather"]
    project = data["project"]
    dataset = data["dataset"]

    # Hero
    render_hero(
        eff_indoor, eff_weather,
        room_labels[selected_room], selected_range,
        freshness=freshness,
    )

    # ── Capacités du M5Stack (illustration + features) ───────────────────────
    render_m5stack_features()

    # ── Bannière offline (uniquement si fenêtre courte et pas de données) ────
    if freshness.level in ("offline", "stale") and hours <= 24:
        render_offline_banner(freshness, fallback_indoor)

    # ── Vue d'ensemble (KPIs) ────────────────────────────────────────────────
    st.markdown('<div class="section-label">Vue d\'ensemble</div>', unsafe_allow_html=True)
    row = latest_row(eff_indoor)
    weather = latest_row(eff_weather)

    fallback_note_indoor = fmt_fallback_note(row) if using_fallback_indoor and row is not None else None
    fallback_note_weather = fmt_fallback_note(weather) if using_fallback_weather and weather is not None else None

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        note = fallback_note_indoor or f"Variation récente : {fmt_num(kpi_delta(indoor_df, 'indoor_temp'), '°C', empty='—')}"
        render_metric(
            "Température intérieure",
            fmt_num(row.get("indoor_temp") if row is not None else None, "°C"),
            note,
        )
    with m2:
        humidity = row.get("indoor_humidity") if row is not None else None
        h_note = fallback_note_indoor or humidity_advice(humidity)[0]
        render_metric("Humidité", fmt_num(humidity, "%"), h_note)
    with m3:
        if indoor_df.empty and eff_indoor.empty:
            render_metric("Présence", "—", "Aucun signal de présence reçu sur cette période.")
        elif indoor_df.empty and using_fallback_indoor:
            render_metric("Présence", "—", "Données de présence indisponibles sur 24h.")
        else:
            motion_count = int(indoor_df["motion_detected"].sum()) if "motion_detected" in indoor_df else 0
            render_metric("Présence", str(motion_count), "mesures avec mouvement sur la période")
    with m4:
        note_w = fallback_note_weather or str(weather.get("weather_desc") if weather is not None else "Aucune météo")
        render_metric(
            "Météo extérieure",
            fmt_num(weather.get("outdoor_temp") if weather is not None else None, "°C"),
            note_w,
        )

    # ── Qualité de l'air (CO₂ + TVOC) ───────────────────────────────────────
    co2_val  = row.get("eco2")  if row is not None else None
    tvoc_val = row.get("tvoc")  if row is not None else None
    has_co2_data  = co2_val  is not None and not pd.isna(co2_val)  and float(co2_val)  > 0
    has_tvoc_data = tvoc_val is not None and not pd.isna(tvoc_val) and float(tvoc_val) > 0
    if has_co2_data or has_tvoc_data:
        a1, a2 = st.columns(2)
        with a1:
            if has_co2_data:
                co2_label, _ = co2_advice(co2_val)
                note_co2 = fallback_note_indoor or co2_label
                render_metric("CO₂ (eCO₂)", f"{int(float(co2_val))} ppm", note_co2)
            else:
                render_metric("CO₂ (eCO₂)", "—", "Capteur non connecte")
        with a2:
            if has_tvoc_data:
                tvoc_label, _ = tvoc_advice(tvoc_val)
                note_tvoc = fallback_note_indoor or tvoc_label
                render_metric("COV (TVOC)", f"{int(float(tvoc_val))} ppb", note_tvoc)
            else:
                render_metric("COV (TVOC)", "—", "Capteur non connecte")

    # ── Diagnostic + Insights ────────────────────────────────────────────────
    st.markdown('<div style="height: 16px;"></div>', unsafe_allow_html=True)
    v_col, i_col = st.columns([0.95, 1.05])
    with v_col:
        render_verdict(indoor_df, eff_weather, fallback_row=latest_row(fallback_indoor), freshness=freshness)
    with i_col:
        render_insights(generate_insights(eff_indoor, eff_all_indoor, eff_weather))

    # ── Pièce préférée + message rigolo ───────────────────────────────────────
    render_top_room_quip(eff_all_indoor)

    # ── Confort par pièce ─────────────────────────────────────────────────────
    st.markdown('<div class="section-label">Confort par pièce</div>', unsafe_allow_html=True)
    fallback_room_summary = build_room_summary(eff_all_indoor) if using_fallback_indoor else pd.DataFrame()
    render_room_compass(build_room_summary(all_indoor), fallback_summary=fallback_room_summary)

    # ── Mini-aperçu : courbe température (toutes pièces) ───────────────────
    if not eff_all_indoor.empty:
        st.markdown('<div class="section-label">Aperçu température</div>', unsafe_allow_html=True)
        # Une courbe par pièce pour visualiser globalement
        if "room" in eff_all_indoor.columns:
            fig = go.Figure()
            colors = ["#0d9488", "#c97913", "#2563eb", "#7c3aed", "#db2777"]
            for i, room in enumerate(sorted(eff_all_indoor["room"].dropna().unique())):
                sub = eff_all_indoor[eff_all_indoor["room"] == room].sort_values("timestamp")
                fig.add_trace(go.Scatter(
                    x=sub["timestamp"], y=sub["indoor_temp"],
                    mode="lines", name=str(room),
                    line=dict(color=colors[i % len(colors)], width=2.4, shape="spline", smoothing=0.6),
                ))
            fig.update_layout(**chart_layout("", 320))
            fig.update_yaxes(title_text="°C")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)
            st.caption("→ Onglet **Tendances** pour les graphes détaillés (CO₂, TVOC, présence, intérieur vs extérieur).")



# ════════════════════════════════════════════════════════════
#                PAGE : TENDANCES (graphes)
# ════════════════════════════════════════════════════════════
def page_tendances(data, selected_room, room_labels, selected_range, hours):
    eff_indoor = data["eff_indoor"]
    eff_all_indoor = data["eff_all_indoor"]
    eff_weather = data["eff_weather"]
    indoor_df = data["indoor_df"]
    all_indoor = data["all_indoor"]
    weather_df = data["weather_df"]

    st.markdown(
        f"""
        <div class="page-hero">
            <div class="page-hero-eyebrow">Tendances</div>
            <div class="page-hero-title">Évolution dans le temps</div>
            <div class="page-hero-text">
                Suivez les courbes de température, d'humidité, de qualité de l'air et de présence
                sur <b>{e(selected_range.lower())}</b>, pour <b>{e(room_labels[selected_room])}</b>.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if eff_indoor.empty and eff_weather.empty:
        st.markdown(
            '<div class="grid-card" style="padding:24px;text-align:center;">'
            '<div class="card-label">Aucune donnée</div>'
            '<div class="verdict-title" style="margin-top:8px;">Pas encore de mesure historisée</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    # ── Graphe 1 : Température + Humidité (intérieur sélection) ────
    st.markdown('<div class="section-label">Température et humidité</div>', unsafe_allow_html=True)
    if not eff_indoor.empty:
        fig = line_chart(
            eff_indoor,
            [
                {"column": "indoor_temp", "name": "Température (°C)", "color": "#c97913", "fill": "tozeroy", "fillcolor": "rgba(201,121,19,0.10)"},
                {"column": "indoor_humidity", "name": "Humidité (%)", "color": "#007f7a", "fill": "tozeroy", "fillcolor": "rgba(0,127,122,0.08)"},
            ],
            "",
            360,
        )
        fig.update_yaxes(title_text="")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)
    else:
        st.info("Pas de données indoor sur cette période.")

    # ── Graphe 2 : Qualité de l'air CO2 + TVOC ──────────────────────
    if has_air_quality_data(all_indoor):
        st.markdown('<div class="section-label">Qualité de l\'air (CO₂ et TVOC)</div>', unsafe_allow_html=True)
        fig = line_chart(
            all_indoor,
            [
                {"column": "eco2", "name": "CO₂ (ppm)", "color": "#16824c"},
                {"column": "tvoc", "name": "TVOC (ppb)", "color": "#c24135"},
            ],
            "",
            320,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)

    # ── Graphe 3 : Présence (mouvements détectés) ──────────────────
    if not indoor_df.empty and "motion_detected" in indoor_df.columns:
        st.markdown('<div class="section-label">Présence détectée</div>', unsafe_allow_html=True)
        render_motion_chart(indoor_df)

    # ── Graphe 3bis : Classement des pièces les plus fréquentées ───
    if not eff_all_indoor.empty and "motion_detected" in eff_all_indoor.columns:
        st.markdown(
            '<div class="section-label">Pièces les plus fréquentées</div>',
            unsafe_allow_html=True,
        )
        render_room_frequentation_chart(eff_all_indoor)

    # ── Graphe 4 : Intérieur vs Extérieur (température) ────────────
    if not eff_indoor.empty and not eff_weather.empty:
        st.markdown('<div class="section-label">Intérieur contre extérieur</div>', unsafe_allow_html=True)
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=eff_indoor["timestamp"], y=eff_indoor["indoor_temp"],
            mode="lines", name="Intérieur",
            line=dict(color="#c97913", width=3, shape="spline", smoothing=0.7),
        ))
        fig.add_trace(go.Scatter(
            x=eff_weather["timestamp"], y=eff_weather["outdoor_temp"],
            mode="lines", name="Extérieur",
            line=dict(color="#2563eb", width=3, shape="spline", smoothing=0.7),
        ))
        fig.update_layout(**chart_layout("", 340))
        fig.update_yaxes(title_text="Température (°C)")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)


# ════════════════════════════════════════════════════════════
#                PAGE : PIÈCES (drill-down)
# ════════════════════════════════════════════════════════════
# Détecte si st.container() accepte le paramètre `key` (Streamlit >= 1.41)
# On combine 2 méthodes (inspect peut être trompeur sur les décorateurs Streamlit) :
#   1) version directe via st.__version__
#   2) fallback try/except à la première utilisation
def _detect_container_key_support() -> bool:
    try:
        parts = str(st.__version__).split(".")
        major = int(parts[0]); minor = int(parts[1])
        if (major, minor) >= (1, 41):
            return True
    except Exception:
        pass
    try:
        import inspect as _inspect
        return "key" in _inspect.signature(st.container).parameters
    except Exception:
        return False

_STREAMLIT_CONTAINER_HAS_KEY = _detect_container_key_support()


def page_pieces(data, selected_room, room_labels, selected_range, hours):
    all_indoor = data["all_indoor"]
    eff_all_indoor = data["eff_all_indoor"]
    using_fallback_indoor = data["using_fallback_indoor"]

    st.markdown(
        """
        <div class="page-hero">
            <div class="page-hero-eyebrow">Pièces</div>
            <div class="page-hero-title">État de chaque pièce</div>
            <div class="page-hero-text">
                Clique sur une pièce pour voir son tableau de bord détaillé.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    fallback_room_summary = build_room_summary(eff_all_indoor) if using_fallback_indoor else pd.DataFrame()
    summary = build_room_summary(all_indoor)
    if not summary.empty:
        active = summary
    elif not fallback_room_summary.empty:
        active = fallback_room_summary
    else:
        active = pd.DataFrame()

    if active.empty:
        st.info("Aucune mesure par pièce disponible.")
        return

    # Affichage des cartes + bouton clickable par pièce
    # Max 2 colonnes pour des cards plus larges + lisibles
    cols = st.columns(min(2, len(active)))
    for idx, (_, row) in enumerate(active.head(8).iterrows()):
        score = row.get("score")
        score_value = 0 if pd.isna(score) else int(score)
        status, tone = comfort_status(score_value)
        motion = int(row.get("motion_count") or 0)
        room = str(row["room"])
        icon = ROOM_ICONS.get(room, "🏠")

        # Recommandation top 1
        temp = row.get("temp"); humidity = row.get("humidity")
        co2 = row.get("co2");   tvoc = row.get("tvoc")
        improvements = comfort_improvements(temp, humidity, co2, tvoc)
        if improvements:
            lbl, txt = improvements[0]
            reco_html = (
                '<div class="room-reco">'
                '<div class="reco-title">À surveiller</div>'
                f'<div class="reco-item"><b>{e(lbl)}</b> {e(txt)}</div>'
                '</div>'
            )
        else:
            reco_html = (
                '<div class="room-reco reco-ok">'
                '<div class="reco-title">Tout est OK</div>'
                '<div class="reco-item">Aucune action recommandée.</div>'
                '</div>'
            )

        room_slug = ''.join(c if c.isalnum() else '_' for c in room.lower())
        card_html = f"""
<div class="room-card room-card-big room-card-{tone}">
    <div class="room-top">
        <div>
            <div class="room-name">{icon}&nbsp;&nbsp;{e(room)}</div>
            <div class="card-note">{e(status)} · {e(fmt_time(row['last_seen']))}</div>
        </div>
        <div class="room-score room-score-{tone}">{score_value}</div>
    </div>
    <div class="progress"><span style="width:{score_value}%"></span></div>
    <div class="card-note room-metrics">
        🌡️ {fmt_num(row.get('temp'), '°C')}
        &nbsp;·&nbsp; 💧 {fmt_num(row.get('humidity'), '%')}
        &nbsp;·&nbsp; 👣 {motion}
    </div>
    {reco_html}
</div>
"""

        # Plus de hint "Cliquer pour ouvrir" — on a le bouton CTA en dessous
        card_html_with_hint = card_html

        # Classe pour le stagger (alternance up/down) + tone alerte
        stagger_cls = "roomwrap-up" if idx % 2 == 0 else "roomwrap-down"
        alert_cls   = "roomwrap-alert" if tone == "bad" else ""

        with cols[idx % len(cols)]:
            st.markdown(
                f'<div class="roomwrap {stagger_cls} {alert_cls}">',
                unsafe_allow_html=True,
            )
            st.markdown(card_html_with_hint, unsafe_allow_html=True)
            st.markdown('<div class="roomcta-marker"></div>', unsafe_allow_html=True)
            if st.button(f"Ouvrir {room} →",
                         key=f"open_room_{room_slug}_{idx}",
                         use_container_width=True, type="primary"):
                st.session_state.room_detail = room
                st.session_state.page = "room_detail"
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════
#                PAGE : MÉTÉO (extérieur + prévisions)
# ════════════════════════════════════════════════════════════
# ════════════════════════════════════════════════════════════
#         PAGE : ROOM DETAIL (drill-down avec scène)
# ════════════════════════════════════════════════════════════
# Thèmes de fond visuel par pièce (gradients + couleur d'accent)
ROOM_THEMES = {
    "Salon":   {"bg": "linear-gradient(135deg, #fef3c7 0%, #fde68a 40%, #fbbf24 100%)",
                "accent": "#c97913", "icon": "🛋️", "ambient": "Espace de vie chaleureux"},
    "Chambre": {"bg": "linear-gradient(135deg, #fce7f3 0%, #f5d0fe 40%, #c4b5fd 100%)",
                "accent": "#9333ea", "icon": "🛏️", "ambient": "Sanctuaire de repos"},
    "Cuisine": {"bg": "linear-gradient(135deg, #ffedd5 0%, #fdba74 50%, #f97316 100%)",
                "accent": "#ea580c", "icon": "🍳", "ambient": "Le cœur gourmand"},
    "Bureau":  {"bg": "linear-gradient(135deg, #dbeafe 0%, #bfdbfe 40%, #60a5fa 100%)",
                "accent": "#2563eb", "icon": "💻", "ambient": "Zone de concentration"},
    "Balcon":  {"bg": "linear-gradient(135deg, #dcfce7 0%, #bbf7d0 40%, #4ade80 100%)",
                "accent": "#16a34a", "icon": "🌿", "ambient": "Bouffée d'extérieur"},
}


def page_room_detail(data, room_labels):
    room = st.session_state.get("room_detail")
    if not room:
        st.session_state.page = "pieces"
        st.rerun()
        return

    theme = ROOM_THEMES.get(room, {
        "bg": "linear-gradient(135deg, #e2e8f0 0%, #cbd5e1 100%)",
        "accent": "#0d9488", "icon": "🏠", "ambient": "Pièce surveillée",
    })

    # Données spécifiques à la pièce
    eff_all_indoor = data["eff_all_indoor"]
    room_df = pd.DataFrame()
    if not eff_all_indoor.empty and "room" in eff_all_indoor.columns:
        room_df = eff_all_indoor[eff_all_indoor["room"] == room].sort_values("timestamp")

    if room_df.empty:
        st.markdown(
            f'<div class="grid-card" style="padding:24px;text-align:center;margin-top:24px;">'
            f'<div class="card-label">Pièce</div>'
            f'<div class="verdict-title" style="margin-top:8px;">'
            f'Aucune donnée pour {e(room)}</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("← Retour aux pièces", key="back_to_pieces_empty"):
            st.session_state.room_detail = None
            st.session_state.page = "pieces"
            st.rerun()
        return

    last = room_df.iloc[-1]
    temp = last.get("indoor_temp"); humidity = last.get("indoor_humidity")
    co2 = last.get("eco2"); tvoc = last.get("tvoc")
    score = comfort_score(temp, humidity, co2, tvoc)
    score_value = 0 if score is None else int(score)
    status, tone = comfort_status(score_value)

    # ── HEADER avec scène de pièce (gradient + icône) ──
    st.markdown(
        f"""
        <div class="room-detail-scene" data-room="{e(room)}" style="background:{theme['bg']};">
            <div class="room-detail-overlay"></div>
            <div class="room-detail-content">
                <div class="room-detail-icon">{theme['icon']}</div>
                <div class="room-detail-info">
                    <div class="room-detail-eyebrow">{theme['ambient'].upper()}</div>
                    <div class="room-detail-title">{e(room)}</div>
                    <div class="room-detail-meta">
                        <span class="room-detail-chip">Score · {score_value}/100</span>
                        <span class="room-detail-chip">{e(status)}</span>
                        <span class="room-detail-chip">Mesure · {e(fmt_ts_fr(last.get('timestamp')))}</span>
                    </div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Bouton retour ──
    if st.button("← Retour aux pièces", key="back_to_pieces"):
        st.session_state.room_detail = None
        st.session_state.page = "pieces"
        st.rerun()

    # ── KPI grid : 4 mesures clés ──
    st.markdown('<div class="section-label">Mesures actuelles</div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric("Température", fmt_num(temp, "°C"), humidity_advice(humidity)[0] if humidity is not None else "—")
    with c2:
        render_metric("Humidité", fmt_num(humidity, "%"), humidity_advice(humidity)[0] if humidity is not None else "—")
    with c3:
        if co2 is not None and not pd.isna(co2) and float(co2) > 0:
            lbl, _ = co2_advice(co2)
            render_metric("CO₂", f"{int(float(co2))} ppm", lbl)
        else:
            render_metric("CO₂", "—", "Capteur non connecté")
    with c4:
        if tvoc is not None and not pd.isna(tvoc) and float(tvoc) > 0:
            lbl, _ = tvoc_advice(tvoc)
            render_metric("TVOC", f"{int(float(tvoc))} ppb", lbl)
        else:
            render_metric("TVOC", "—", "Capteur non connecté")

    # ── Recommandations (full list) ──
    improvements = comfort_improvements(temp, humidity, co2, tvoc)
    if improvements:
        st.markdown('<div class="section-label">Recommandations</div>', unsafe_allow_html=True)
        items_html = "".join(
            f'<div class="reco-row"><div class="reco-row-label">{e(lbl)}</div>'
            f'<div class="reco-row-text">{e(txt)}</div></div>'
            for lbl, txt in improvements
        )
        st.markdown(f'<div class="reco-stack">{items_html}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="grid-card" style="padding:18px;border-left:4px solid #16824c;">'
            '<div class="card-label" style="color:#16824c;">Tout est OK</div>'
            '<div class="verdict-title" style="font-size:1.1rem;margin-top:6px;">'
            'Aucune action recommandée pour cette pièce.</div></div>',
            unsafe_allow_html=True,
        )

    # ── Graphes : évolution sur cette pièce ──
    if len(room_df) > 1:
        st.markdown('<div class="section-label">Évolution dans le temps</div>', unsafe_allow_html=True)
        fig = line_chart(
            room_df,
            [
                {"column": "indoor_temp", "name": "Température (°C)", "color": theme["accent"]},
                {"column": "indoor_humidity", "name": "Humidité (%)", "color": "#0d9488"},
            ],
            "",
            340,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)

        # CO2/TVOC chart si données dispo
        if has_air_quality_data(room_df):
            st.markdown('<div class="section-label">Qualité de l\'air</div>', unsafe_allow_html=True)
            fig2 = line_chart(
                room_df,
                [
                    {"column": "eco2", "name": "CO₂ (ppm)", "color": "#16824c"},
                    {"column": "tvoc", "name": "TVOC (ppb)", "color": "#c24135"},
                ],
                "",
                280,
            )
            st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False}, theme=None)


def _weather_advice(temp, weather_main: str, indoor_temp=None) -> list[tuple[str, str, str]]:
    """Génère 3-5 conseils contextuels (icône, titre, texte)."""
    tips: list[tuple[str, str, str]] = []
    main = (weather_main or "").lower()

    # ── 1. Habillement selon temp extérieure
    if temp is None or pd.isna(temp):
        tips.append(("👕", "Habillement", "Pas de données météo pour vous conseiller."))
    else:
        t = float(temp)
        if t < 0:
            tips.append(("🥶", "Habillement", "Glacial dehors. Manteau, bonnet, gants et écharpe obligatoires. Pensez à des chaussettes épaisses."))
        elif t < 8:
            tips.append(("🧥", "Habillement", "Froid. Bon manteau, écharpe et pull. Évitez de sortir trop léger."))
        elif t < 14:
            tips.append(("🧣", "Habillement", "Frais. Une veste chaude ou un pull suffit."))
        elif t < 20:
            tips.append(("👔", "Habillement", "Doux. T-shirt manches longues ou pull léger. Une veste pour le soir."))
        elif t < 26:
            tips.append(("👕", "Habillement", "Agréable. T-shirt et pantalon léger. Profitez du beau temps !"))
        elif t < 30:
            tips.append(("🩳", "Habillement", "Chaud. Habits légers, casquette et lunettes de soleil. Hydratez-vous."))
        else:
            tips.append(("☀️", "Canicule", "Très chaud. Vêtements ultra-légers, beaucoup d'eau. Évitez l'effort entre 12h et 16h."))

    # ── 2. Conditions spéciales (pluie, neige, orage)
    if "rain" in main or "pluie" in main or "drizzle" in main or "shower" in main:
        tips.append(("☔", "Pluie attendue", "Prenez un parapluie ou un imperméable. Vérifiez que toutes les fenêtres soient bien fermées."))
    elif "thunder" in main or "storm" in main or "orage" in main:
        tips.append(("⚡", "Orage", "Restez à l'intérieur si possible. Débranchez les appareils sensibles (TV, ordinateurs)."))
    elif "snow" in main or "neige" in main:
        tips.append(("❄️", "Neige", "Chaussures antidérapantes. Pelletez devant la porte. Mettez l'antigel sur les vitres de la voiture."))
    elif "fog" in main or "mist" in main or "brume" in main:
        tips.append(("🌫️", "Brume", "Visibilité réduite. Phares allumés en voiture, distance de sécurité augmentée."))

    # ── 3. Maison : aération
    if temp is not None and not pd.isna(temp):
        t = float(temp)
        if t > 26:
            tips.append(("🏠", "Garder la maison fraîche", "Fermez volets et rideaux côté soleil pendant la journée. Aérez tôt le matin et tard le soir."))
        elif t < 5:
            tips.append(("🏠", "Garder la chaleur", "Aérez seulement 5 minutes. Fermez les volets la nuit. Vérifiez les courants d'air."))
        elif 18 <= t <= 24:
            tips.append(("🪟", "Aération idéale", "Conditions parfaites pour ouvrir grand les fenêtres et renouveler l'air."))

    # ── 4. Comparaison int/ext
    if indoor_temp is not None and temp is not None and not pd.isna(indoor_temp) and not pd.isna(temp):
        diff = float(indoor_temp) - float(temp)
        if diff > 8:
            tips.append(("🌡️", "Maison bien isolée", f"Il fait {abs(diff):.0f}°C de plus chez vous. Profitez d'aérer si l'extérieur reste sain."))
        elif diff < -3:
            tips.append(("🥵", "Maison plus chaude", f"L'extérieur est plus frais. Ouvrez 15 min pour rafraîchir naturellement."))

    return tips[:4]


def render_weather_advisor(eff_weather: pd.DataFrame, eff_indoor: pd.DataFrame):
    """Robot agent flottant qui donne des recommandations basées sur la météo."""
    weather = latest_row(eff_weather)
    indoor  = latest_row(eff_indoor)
    if weather is None:
        return

    temp = weather.get("outdoor_temp")
    weather_main = str(weather.get("weather_main") or "")
    weather_desc = str(weather.get("weather_desc") or "")
    indoor_temp = indoor.get("indoor_temp") if indoor is not None else None

    tips = _weather_advice(temp, weather_main, indoor_temp)
    if not tips:
        return

    # Premier tip = main quote (gros, dans la bulle)
    main_icon, main_title, main_text = tips[0]
    secondary = tips[1:]

    sec_html = "".join(
        f'<div class="advisor-tip">'
        f'<span class="advisor-tip-icon">{ic}</span>'
        f'<div><div class="advisor-tip-title">{e(t)}</div>'
        f'<div class="advisor-tip-text">{e(tx)}</div></div>'
        f'</div>'
        for ic, t, tx in secondary
    )

    # Description météo concise
    weather_desc_show = (weather_desc or weather_main or "—").capitalize()
    temp_show = "—" if temp is None or pd.isna(temp) else f"{float(temp):.1f}°C"

    st.markdown(
        f"""
        <div class="advisor-card">
            <div class="advisor-left">
                <div class="advisor-robot">
                    <svg viewBox="0 0 100 130" class="robot-svg">
                        <!-- antenne -->
                        <line x1="50" y1="6" x2="50" y2="18" stroke="#0d9488" stroke-width="2.5" stroke-linecap="round"/>
                        <circle cx="50" cy="6" r="4" fill="#fbbf24" class="robot-antenna-light"/>
                        <!-- tête -->
                        <rect x="22" y="18" width="56" height="44" rx="11" fill="url(#robotHead)"/>
                        <!-- visor (yeux dans un écran) -->
                        <rect x="28" y="28" width="44" height="20" rx="6" fill="#0a1a1f"/>
                        <circle cx="40" cy="38" r="3.5" fill="#34d399" class="robot-eye"/>
                        <circle cx="60" cy="38" r="3.5" fill="#34d399" class="robot-eye"/>
                        <!-- sourire LED -->
                        <path d="M40 53 Q50 58 60 53" stroke="#5eead4" stroke-width="2" fill="none" stroke-linecap="round"/>
                        <!-- cou -->
                        <rect x="44" y="62" width="12" height="6" fill="#0a1a1f"/>
                        <!-- corps -->
                        <rect x="20" y="68" width="60" height="46" rx="10" fill="url(#robotBody)"/>
                        <!-- panel détail -->
                        <rect x="30" y="78" width="40" height="20" rx="4" fill="rgba(10,26,31,0.65)"/>
                        <circle cx="38" cy="88" r="2.5" fill="#fbbf24"/>
                        <circle cx="50" cy="88" r="2.5" fill="#34d399"/>
                        <circle cx="62" cy="88" r="2.5" fill="#fce7f3"/>
                        <!-- bras -->
                        <rect x="8" y="74" width="12" height="28" rx="5" fill="#0d9488"/>
                        <rect x="80" y="74" width="12" height="28" rx="5" fill="#0d9488"/>
                        <circle cx="14" cy="106" r="6" fill="#14b8a6"/>
                        <circle cx="86" cy="106" r="6" fill="#14b8a6"/>
                        <defs>
                            <linearGradient id="robotHead" x1="0%" y1="0%" x2="0%" y2="100%">
                                <stop offset="0%" stop-color="#14b8a6"/>
                                <stop offset="100%" stop-color="#0d9488"/>
                            </linearGradient>
                            <linearGradient id="robotBody" x1="0%" y1="0%" x2="0%" y2="100%">
                                <stop offset="0%" stop-color="#0d9488"/>
                                <stop offset="100%" stop-color="#115e59"/>
                            </linearGradient>
                        </defs>
                    </svg>
                    <div class="robot-shadow"></div>
                </div>
            </div>
            <div class="advisor-right">
                <div class="advisor-bubble">
                    <div class="advisor-bubble-arrow"></div>
                    <div class="advisor-meta">
                        <span class="advisor-temp">{temp_show}</span>
                        <span class="advisor-desc">· {e(weather_desc_show)}</span>
                    </div>
                    <div class="advisor-main">
                        <span class="advisor-main-icon">{main_icon}</span>
                        <div>
                            <div class="advisor-main-title">{e(main_title)}</div>
                            <div class="advisor-main-text">{e(main_text)}</div>
                        </div>
                    </div>
                </div>
                <div class="advisor-tips">{sec_html}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ════════════════════════════════════════════════════════════
#       PAGE : MAISON (plan architectural + heatmap)
# ════════════════════════════════════════════════════════════
# Layout du plan architecte — coords SVG (x, y, w, h) + surface estimée + mobilier
ROOM_LAYOUT = {
    "Salon":   {"x": 20,  "y": 20,  "w": 480, "h": 340, "icon": "🛋", "area_m2": 32, "rotate": 0},
    "Cuisine": {"x": 500, "y": 20,  "w": 480, "h": 340, "icon": "🍳", "area_m2": 24, "rotate": 0},
    "Bureau":  {"x": 20,  "y": 360, "w": 480, "h": 200, "icon": "💻", "area_m2": 14, "rotate": 0},
    "Chambre": {"x": 500, "y": 360, "w": 480, "h": 200, "icon": "🛏", "area_m2": 18, "rotate": 0},
    "Balcon":  {"x": 20,  "y": 560, "w": 960, "h": 120, "icon": "🌿", "area_m2": 12, "rotate": 0},
}


def _room_furniture_svg(room_name: str, x: int, y: int, w: int, h: int) -> str:
    """Retourne le SVG du mobilier — UNIQUEMENT des traits blancs (style architecte)."""
    # Style ligne uniforme : traits blancs fins, aucune surface remplie
    LINE = "#ffffff"; LINE_W = "1.8"
    s = f' stroke="{LINE}" stroke-width="{LINE_W}" fill="none"'
    sR = f' stroke="{LINE}" stroke-width="{LINE_W}" fill="none" stroke-linejoin="round"'

    cx = x + w // 2
    cy = y + h // 2

    if room_name == "Salon":
        return (
            # Canapé 3 places
            f'<rect x="{x+50}" y="{y+h-100}" width="{w-180}" height="60" rx="12"{sR}/>'
            f'<line x1="{x+50}" y1="{y+h-80}" x2="{x+w-130}" y2="{y+h-80}"{s}/>'
            # Coussins
            f'<rect x="{x+70}"  y="{y+h-90}" width="60" height="40" rx="6"{sR}/>'
            f'<rect x="{x+140}" y="{y+h-90}" width="60" height="40" rx="6"{sR}/>'
            f'<rect x="{x+210}" y="{y+h-90}" width="60" height="40" rx="6"{sR}/>'
            # Fauteuil
            f'<rect x="{x+w-110}" y="{y+h-180}" width="70" height="80" rx="10"{sR}/>'
            # Table basse
            f'<rect x="{x+90}" y="{y+h-200}" width="160" height="70" rx="6"{sR}/>'
            # Tapis stylisé (ellipse pointillée)
            f'<ellipse cx="{x+170}" cy="{y+h-130}" rx="220" ry="80"{s} stroke-dasharray="4,4"/>'
            # TV (rectangle fin au mur)
            f'<rect x="{x+30}" y="{y+40}" width="120" height="14" rx="2"{s}/>'
        )

    if room_name == "Cuisine":
        return (
            # Plan de travail
            f'<rect x="{x+30}" y="{y+30}" width="{w-60}" height="42" rx="3"{sR}/>'
            # Évier
            f'<circle cx="{x+80}" cy="{y+51}" r="14"{s}/>'
            f'<circle cx="{x+80}" cy="{y+51}" r="3"{s}/>'
            # Plaque (4 feux)
            f'<rect x="{x+130}" y="{y+38}" width="50" height="28" rx="3"{s}/>'
            f'<circle cx="{x+143}" cy="{y+47}" r="4"{s}/>'
            f'<circle cx="{x+168}" cy="{y+47}" r="4"{s}/>'
            f'<circle cx="{x+143}" cy="{y+60}" r="4"{s}/>'
            f'<circle cx="{x+168}" cy="{y+60}" r="4"{s}/>'
            # Frigo
            f'<rect x="{x+w-90}" y="{y+30}" width="60" height="110" rx="3"{sR}/>'
            f'<line x1="{x+w-90}" y1="{y+85}" x2="{x+w-30}" y2="{y+85}"{s}/>'
            # Îlot
            f'<rect x="{x+90}" y="{y+150}" width="200" height="80" rx="6"{sR}/>'
            # 4 chaises
            f'<rect x="{x+100}" y="{y+240}" width="30" height="30" rx="4"{sR}/>'
            f'<rect x="{x+155}" y="{y+240}" width="30" height="30" rx="4"{sR}/>'
            f'<rect x="{x+210}" y="{y+240}" width="30" height="30" rx="4"{sR}/>'
            f'<rect x="{x+265}" y="{y+240}" width="30" height="30" rx="4"{sR}/>'
        )

    if room_name == "Bureau":
        return (
            # Bureau
            f'<rect x="{x+40}" y="{y+50}" width="180" height="70" rx="6"{sR}/>'
            # Écran (rect haut)
            f'<rect x="{x+90}" y="{y+58}" width="80" height="44" rx="3"{sR}/>'
            # Clavier
            f'<rect x="{x+90}" y="{y+108}" width="80" height="6" rx="2"{s}/>'
            # Chaise de bureau
            f'<rect x="{x+115}" y="{y+135}" width="50" height="50" rx="8"{sR}/>'
            f'<circle cx="{x+140}" cy="{y+160}" r="5"{s}/>'
            # Bibliothèque (rect + 3 étagères)
            f'<rect x="{x+w-130}" y="{y+30}" width="100" height="160" rx="3"{sR}/>'
            f'<line x1="{x+w-130}" y1="{y+70}"  x2="{x+w-30}" y2="{y+70}"{s}/>'
            f'<line x1="{x+w-130}" y1="{y+110}" x2="{x+w-30}" y2="{y+110}"{s}/>'
            f'<line x1="{x+w-130}" y1="{y+150}" x2="{x+w-30}" y2="{y+150}"{s}/>'
        )

    if room_name == "Chambre":
        return (
            # Lit
            f'<rect x="{x+60}" y="{y+30}" width="180" height="140" rx="8"{sR}/>'
            # Tête de lit (zone du haut)
            f'<line x1="{x+60}" y1="{y+52}" x2="{x+240}" y2="{y+52}"{s}/>'
            # 2 oreillers
            f'<rect x="{x+74}"  y="{y+58}" width="70" height="32" rx="6"{sR}/>'
            f'<rect x="{x+156}" y="{y+58}" width="70" height="32" rx="6"{sR}/>'
            # Tables de chevet
            f'<rect x="{x+15}"  y="{y+58}" width="40" height="44" rx="4"{sR}/>'
            f'<circle cx="{x+35}"  cy="{y+50}" r="8"{s}/>'
            f'<rect x="{x+245}" y="{y+58}" width="40" height="44" rx="4"{sR}/>'
            # Armoire (2 portes)
            f'<rect x="{x+w-130}" y="{y+30}" width="100" height="140" rx="3"{sR}/>'
            f'<line x1="{x+w-80}" y1="{y+30}" x2="{x+w-80}" y2="{y+170}"{s}/>'
        )

    if room_name == "Balcon":
        return (
            # Plantes (cercles)
            f'<circle cx="{x+60}"     cy="{y+50}" r="22"{s}/>'
            f'<circle cx="{x+w-60}"   cy="{y+50}" r="22"{s}/>'
            f'<circle cx="{x+w//2-200}" cy="{y+50}" r="18"{s}/>'
            f'<circle cx="{x+w//2+200}" cy="{y+50}" r="18"{s}/>'
            # 2 chaises
            f'<rect x="{x+(w//2)-100}" y="{y+45}" width="44" height="44" rx="6"{sR}/>'
            f'<rect x="{x+(w//2)+56}"  y="{y+45}" width="44" height="44" rx="6"{sR}/>'
            # Table basse ronde
            f'<circle cx="{x+(w//2)}" cy="{y+67}" r="22"{s}/>'
        )

    return ""


def _temp_to_heatmap_color(temp) -> str:
    """Mappe une température sur un dégradé bleu→vert→jaune→rouge (15°C à 28°C)."""
    if temp is None or pd.isna(temp):
        return "#cbd5e1"
    t = max(15.0, min(28.0, float(temp)))
    ratio = (t - 15.0) / 13.0   # 0..1
    if ratio < 0.33:
        a = (96, 165, 250); b = (52, 211, 153); local = ratio / 0.33
    elif ratio < 0.66:
        a = (52, 211, 153); b = (251, 191, 36); local = (ratio - 0.33) / 0.33
    else:
        a = (251, 191, 36); b = (239, 68, 68);  local = (ratio - 0.66) / 0.34
    r = int(a[0] + (b[0] - a[0]) * local)
    g = int(a[1] + (b[1] - a[1]) * local)
    bl = int(a[2] + (b[2] - a[2]) * local)
    return f"rgb({r},{g},{bl})"


def page_maison(data, room_labels):
    eff_all_indoor = data["eff_all_indoor"]

    st.markdown(
        """
<div class="page-hero">
    <div class="page-hero-eyebrow">Maison</div>
    <div class="page-hero-title">Plan thermique de la maison</div>
    <div class="page-hero-text">
        Chaque pièce est colorée selon sa température en temps réel.
        Bleu&nbsp;=&nbsp;frais, rouge&nbsp;=&nbsp;chaud. Cliquez sur une pièce pour ses détails.
    </div>
</div>
""",
        unsafe_allow_html=True,
    )

    if eff_all_indoor.empty:
        st.info("Aucune donnée par pièce disponible.")
        return

    # Récupère la dernière mesure par pièce
    summary = build_room_summary(eff_all_indoor)
    room_data = {}
    for _, row in summary.iterrows():
        room_data[str(row["room"])] = {
            "temp": row.get("temp"),
            "humidity": row.get("humidity"),
            "score": int(row.get("score") or 0) if not pd.isna(row.get("score")) else None,
        }

    # ── Positions des heat zones / labels en % du plan (basées sur l'image fournie) ──
    # Chaque pièce a (cx_pct, cy_pct, radius_pct) où les % sont relatifs à l'image
    HEAT_POSITIONS = {
        "Balcon":  (31, 16, 8),  # balcon / terrasse en haut
        "Salon":   (80, 17, 1),  # salon bien en haut-droite
        "Chambre": (25, 34, 1),  # chambre centrée sur le lit
        "Cuisine": (57, 80, 1),   # cuisine / îlot
        "Bureau":  (30, 79, 1),   # couloir / bureau bas-centre
    }

    # ── Charge l'image background (encode en base64 si présente) ──
    import base64, os
    img_path = os.path.join(os.path.dirname(__file__), "assets", "maison_plan.png")
    img_b64 = None
    if os.path.exists(img_path):
        try:
            with open(img_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()
        except Exception:
            img_b64 = None

    # Si pas d'image → message clair pour l'utilisateur
    if not img_b64:
        st.warning(
            "📁 Dépose ton image de plan dans **`Streamlit/assets/maison_plan.png`** "
            "pour activer le rendu immersif avec l'image de fond."
        )
        st.info("En attendant, voici la version SVG basique :")
        # Fallback simple : juste la légende thermique
        return

    # Récupère motion_count par pièce (présence)
    motion_by_room = {}
    if not eff_all_indoor.empty and "motion_detected" in eff_all_indoor.columns:
        for _, srow in summary.iterrows():
            motion_by_room[str(srow["room"])] = int(srow.get("motion_count") or 0)

    # ── Construit les heatzones + labels en pourcentage ──
    heat_html = []
    for room_name, layout in ROOM_LAYOUT.items():
        rd = room_data.get(room_name, {})
        temp = rd.get("temp")
        humidity = rd.get("humidity")
        motion = motion_by_room.get(room_name, 0)
        color = _temp_to_heatmap_color(temp)
        temp_str = "—" if (temp is None or pd.isna(temp)) else f"{float(temp):.1f}°"
        hum_str  = "" if (humidity is None or pd.isna(humidity)) else f"{float(humidity):.0f}%"

        pos = HEAT_POSITIONS.get(room_name)
        if not pos:
            continue
        cx_pct, cy_pct, r_pct = pos

        is_hot = (temp is not None and not pd.isna(temp) and float(temp) > 26)
        hot_cls = "fp-hot" if is_hot else ""
        active_cls = "fp-active" if motion > 5 else ""   # présence active = plus de 5 mouvements

        # Heatmap avec multiple couches → effet nuance (purement visuel, sous le lien)
        heat_html.append(
            f'<div class="fp-heat fp-heat-outer {hot_cls}" '
            f'style="left:{cx_pct}%; top:{cy_pct}%; '
            f'width:{r_pct*2.4}%; padding-bottom:{r_pct*2.4}%; '
            f'background:radial-gradient(circle, {color}66 0%, {color}33 40%, transparent 70%);">'
            f'</div>'
            f'<div class="fp-heat fp-heat-inner {hot_cls}" '
            f'style="left:{cx_pct}%; top:{cy_pct}%; '
            f'width:{r_pct*1.4}%; padding-bottom:{r_pct*1.4}%; '
            f'background:radial-gradient(circle, {color} 0%, {color}aa 45%, transparent 75%);">'
            f'</div>'
        )

        # Lien cliquable : couvre la zone (cercle ~r_pct*2) + contient le label
        presence_chip = (
            f'<div class="fp-label-presence fp-presence-on">🚶 Actif</div>' if motion > 5
            else f'<div class="fp-label-presence">{motion} passages</div>'
        )
        room_url = f"?goto_room={room_name}"
        heat_html.append(
            f'<a class="fp-click-zone {active_cls}" href="{room_url}" '
            f'title="Ouvrir {e(room_name)}" '
            f'style="left:{cx_pct}%; top:{cy_pct}%; '
            f'width:{r_pct*2.2}%; padding-bottom:{r_pct*2.2}%;">'
            f'<span class="fp-click-ring"></span>'
            f'<div class="fp-label {active_cls}">'
            f'<div class="fp-label-name">{layout["icon"]} {e(room_name)}</div>'
            f'<div class="fp-label-temp">{temp_str}</div>'
            f'<div class="fp-label-meta">'
            f'<span class="fp-meta-chip">💧 {hum_str if hum_str else "—"}{"%" if hum_str else ""}</span>'
            f'</div>'
            f'{presence_chip}'
            f'</div>'
            f'</a>'
        )

    iframe_html = """
<style>
.fp-root, .fp-root * { box-sizing: border-box; }
.fp-root {
    font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
    width: 100%;
    max-width: 760px;
    margin: 0 auto;
}
.fp-root .fp-wrap {
    position: relative;
    width: 100%;
    aspect-ratio: 1 / 1;
}
.fp-root .fp-bg {
    position: absolute;
    inset: 0;
    background-image: url('""" + f"data:image/png;base64,{img_b64}" + """');
    background-repeat: no-repeat;
    background-position: center;
    background-size: 102% auto;
    /* fond fondu : mask radial pour effet vignette douce */
    -webkit-mask-image: radial-gradient(ellipse 90% 90% at center, black 72%, transparent 100%);
    mask-image: radial-gradient(ellipse 90% 90% at center, black 72%, transparent 100%);
}

/* ── Heatmap circulaire multi-couches LED ── */
@keyframes fpPulse {
    0%, 100% { transform: translate(-50%, -50%) scale(1);    opacity: 0.75; }
    50%      { transform: translate(-50%, -50%) scale(1.10); opacity: 1; }
}
@keyframes fpHotPulse {
    0%, 100% { transform: translate(-50%, -50%) scale(1);    filter: brightness(1) saturate(1.4); }
    50%      { transform: translate(-50%, -50%) scale(1.18); filter: brightness(1.4) saturate(1.7); }
}
.fp-root .fp-heat {
    position: absolute;
    transform: translate(-50%, -50%);
    border-radius: 50%;
    pointer-events: none;
    mix-blend-mode: multiply;
}
.fp-root .fp-heat-outer {
    filter: blur(28px);
    animation: fpPulse 5s ease-in-out infinite;
}
.fp-root .fp-heat-inner {
    filter: blur(14px);
    animation: fpPulse 3.5s ease-in-out infinite;
    animation-delay: 0.3s;
}
.fp-root .fp-heat.fp-hot {
    mix-blend-mode: normal;
    animation: fpHotPulse 1.4s ease-in-out infinite;
}

/* ── Zone cliquable (cercle invisible englobant heat + label) ── */
.fp-root .fp-click-zone {
    position: absolute;
    transform: translate(-50%, -50%);
    border-radius: 50%;
    cursor: pointer;
    text-decoration: none;
    color: inherit;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
    z-index: 5;
}
.fp-root .fp-click-zone:hover { transform: translate(-50%, -50%) scale(1.06); z-index: 20; }
.fp-root .fp-click-zone:active { transform: translate(-50%, -50%) scale(0.96); }

/* Anneau lumineux qui apparaît au hover */
.fp-root .fp-click-ring {
    position: absolute;
    inset: 0;
    border-radius: 50%;
    border: 2px dashed rgba(13, 148, 136, 0);
    transition: border-color 0.3s, box-shadow 0.3s;
    pointer-events: none;
}
.fp-root .fp-click-zone:hover .fp-click-ring {
    border-color: rgba(13, 148, 136, 0.55);
    box-shadow: 0 0 0 6px rgba(13, 148, 136, 0.10),
                0 0 32px rgba(13, 148, 136, 0.25);
    animation: fpRingSpin 8s linear infinite;
}
@keyframes fpRingSpin { to { transform: rotate(360deg); } }

/* ── Labels flottants (au centre de la zone cliquable) ── */
.fp-root .fp-label {
    padding: 10px 16px;
    background: rgba(255, 255, 255, 0.95);
    border: 1.5px solid rgba(15, 23, 42, 0.10);
    border-radius: 14px;
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.18);
    text-align: center;
    min-width: 110px;
    backdrop-filter: blur(10px);
    pointer-events: none;
    transition: box-shadow 0.3s, transform 0.3s;
}
.fp-root .fp-click-zone:hover .fp-label {
    box-shadow: 0 16px 38px rgba(13, 148, 136, 0.30),
                0 0 0 2px rgba(13, 148, 136, 0.30);
}
.fp-root .fp-label-name {
    font-size: 11px;
    font-weight: 900;
    color: #0a1a1f;
    letter-spacing: 0.08em;
    margin-bottom: 4px;
}
.fp-root .fp-label-temp {
    font-size: 20px;
    font-weight: 900;
    color: #0d9488;
    line-height: 1;
    margin-bottom: 4px;
}
.fp-root .fp-label-meta {
    display: flex;
    justify-content: center;
    gap: 4px;
    margin-bottom: 4px;
}
.fp-root .fp-meta-chip {
    font-size: 9px;
    font-weight: 800;
    padding: 2px 6px;
    background: rgba(13, 148, 136, 0.10);
    border-radius: 8px;
    color: #115e59;
}
.fp-root .fp-label-presence {
    font-size: 9px;
    font-weight: 800;
    color: #94a3b8;
    margin-top: 2px;
}
.fp-root .fp-presence-on {
    color: #16a34a;
}
.fp-root .fp-label.fp-active {
    border-color: rgba(22, 163, 74, 0.45);
    box-shadow: 0 10px 26px rgba(22, 163, 74, 0.22),
                0 0 0 3px rgba(22, 163, 74, 0.10);
}

/* ══════════════ TRANSITION DIVE-IN ══════════════ */
.fp-dive-veil {
    position: fixed; inset: 0;
    background: radial-gradient(circle at var(--vx, 50%) var(--vy, 50%),
        rgba(13, 148, 136, 0.0) 0%,
        rgba(13, 148, 136, 0.55) 45%,
        rgba(15, 23, 42, 0.92) 100%);
    opacity: 0;
    pointer-events: none;
    z-index: 99998;
    transition: opacity 0.65s ease-in;
}
body.fp-diving .fp-dive-veil { opacity: 1; }

.fp-root.fp-diving .fp-wrap {
    transform-origin: var(--zoom-x, 50%) var(--zoom-y, 50%);
    animation: fpDiveZoom 0.75s cubic-bezier(0.55, 0, 0.7, 0.2) forwards;
    will-change: transform, filter;
}
@keyframes fpDiveZoom {
    0%   { transform: scale(1);    filter: blur(0)   brightness(1);   }
    55%  { transform: scale(2.6);  filter: blur(1px) brightness(1.05);}
    100% { transform: scale(7);    filter: blur(8px) brightness(1.25);}
}

.fp-root.fp-diving .fp-click-zone:not(.fp-diving-target) {
    opacity: 0;
    transition: opacity 0.35s ease-out;
}
.fp-root.fp-diving .fp-diving-target {
    animation: fpDiveTarget 0.75s cubic-bezier(0.55, 0, 0.7, 0.2) forwards;
}
@keyframes fpDiveTarget {
    0%   { transform: translate(-50%, -50%) scale(1);    filter: brightness(1)   drop-shadow(0 0 0    rgba(255,255,255,0)); }
    40%  { transform: translate(-50%, -50%) scale(1.30); filter: brightness(1.4) drop-shadow(0 0 22px rgba(255,255,255,0.7)); }
    100% { transform: translate(-50%, -50%) scale(2.4);  filter: brightness(2)   drop-shadow(0 0 60px rgba(255,255,255,0.95)); opacity: 0; }
}

.fp-dive-pulse {
    position: absolute;
    width: 20px; height: 20px;
    border-radius: 50%;
    border: 3px solid rgba(13, 148, 136, 0.9);
    transform: translate(-50%, -50%) scale(0);
    pointer-events: none;
    z-index: 30;
    animation: fpDivePulse 0.75s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}
@keyframes fpDivePulse {
    0%   { transform: translate(-50%, -50%) scale(0);  opacity: 1; border-width: 4px; }
    100% { transform: translate(-50%, -50%) scale(30); opacity: 0; border-width: 1px; }
}
</style>
<div class="fp-root">
  <div class="fp-wrap">
    <div class="fp-bg"></div>
""" + ''.join(heat_html) + """
  </div>
</div>
<div class="fp-dive-veil"></div>
<script>
(function() {
    if (window.__fpDiveBound) return;
    window.__fpDiveBound = true;

    document.addEventListener('click', function(ev) {
        var zone = ev.target.closest('.fp-click-zone');
        if (!zone) return;
        var root = zone.closest('.fp-root');
        var wrap = root && root.querySelector('.fp-wrap');
        if (!root || !wrap) return;

        ev.preventDefault();
        var href = zone.getAttribute('href');

        var wr = wrap.getBoundingClientRect();
        var zr = zone.getBoundingClientRect();
        var cx = ((zr.left + zr.width/2)  - wr.left) / wr.width  * 100;
        var cy = ((zr.top  + zr.height/2) - wr.top)  / wr.height * 100;
        wrap.style.setProperty('--zoom-x', cx + '%');
        wrap.style.setProperty('--zoom-y', cy + '%');

        var vx = (ev.clientX / window.innerWidth)  * 100;
        var vy = (ev.clientY / window.innerHeight) * 100;
        var veil = document.querySelector('.fp-dive-veil');
        if (veil) {
            veil.style.setProperty('--vx', vx + '%');
            veil.style.setProperty('--vy', vy + '%');
        }

        var pulse = document.createElement('div');
        pulse.className = 'fp-dive-pulse';
        pulse.style.left = cx + '%';
        pulse.style.top  = cy + '%';
        wrap.appendChild(pulse);

        zone.classList.add('fp-diving-target');
        root.classList.add('fp-diving');
        document.body.classList.add('fp-diving');

        setTimeout(function() {
            window.__fpDiveBound = false;
            if (href) window.location.href = href;
        }, 680);
    }, false);
})();
</script>
"""

    # ── Rendu DIRECT dans le DOM (pas d'iframe) pour que les liens navigate ──
    if hasattr(st, "html"):
        st.html(iframe_html)
    else:
        st.markdown(iframe_html, unsafe_allow_html=True)

    # Légende thermique en bas
    st.markdown(
        '<div class="maison-legend-wrap">'
        '<span class="maison-legend-label">15°</span>'
        '<div class="maison-legend-bar"></div>'
        '<span class="maison-legend-label">28°</span>'
        '<span class="maison-legend-hint">Clique sur une pièce du plan pour entrer ✨</span>'
        '</div>',
        unsafe_allow_html=True,
    )


def page_meteo(data, selected_room, room_labels, selected_range, hours):
    weather_df = data["weather_df"]
    eff_weather = data["eff_weather"]
    fallback_weather = data["fallback_weather"]
    eff_indoor = data["eff_indoor"]

    st.markdown(
        """
        <div class="page-hero">
            <div class="page-hero-eyebrow">Météo</div>
            <div class="page-hero-title">Conditions extérieures</div>
            <div class="page-hero-text">
                Météo actuelle à Genève, prévisions à 3 jours et impact sur l'intérieur.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Scène météo animée (sans la copy "maison confortable") ──
    render_weather_scene(eff_weather)

    # ── Agent robot avec recommandations contextuelles ────────
    st.markdown('<div class="section-label">Recommandations du jour</div>', unsafe_allow_html=True)
    render_weather_advisor(eff_weather, eff_indoor)

    # Prévisions J+1, J+2, J+3
    st.markdown('<div class="section-label">Prévisions</div>', unsafe_allow_html=True)
    render_forecasts(weather_df, fallback_weather_df=fallback_weather)

    # Évolution température extérieure
    if not eff_weather.empty:
        st.markdown('<div class="section-label">Évolution météo extérieure</div>', unsafe_allow_html=True)
        fig = line_chart(
            eff_weather,
            [{"column": "outdoor_temp", "name": "Température extérieure", "color": "#2563eb",
              "fill": "tozeroy", "fillcolor": "rgba(37,99,235,0.10)"}],
            "",
            340,
        )
        fig.update_yaxes(title_text="°C")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)


# ════════════════════════════════════════════════════════════
#                       MAIN (dispatcher)
# ════════════════════════════════════════════════════════════
ANIMATED_BG_HTML = """
<div class="app-bg">
  <div class="app-bg-orb app-bg-orb-1"></div>
  <div class="app-bg-orb app-bg-orb-2"></div>
  <div class="app-bg-orb app-bg-orb-3"></div>
  <div class="app-bg-grid"></div>
</div>
"""

# Parallax doux des orbes de fond — la souris "pousse" les éléments du décor
# AUCUN pointeur visible sur le curseur. Effet ludique : les 3 orbes du fond
# bougent légèrement en sens inverse de la souris, comme un parallaxe 3D.
# Tous les mouvements via CSS variables → 1 seule mise à jour par frame.
MOUSE_AURORA_HTML = """
<style>
/* Décale les orbes en fonction de --mx/--my (souris normalisée -1..+1) */
/* Chaque orbe a sa propre profondeur → effet 3D feuilleté */
.app-bg-orb-1 { --depth: 30px; }
.app-bg-orb-2 { --depth: 45px; }
.app-bg-orb-3 { --depth: 22px; }
.app-bg {
    --mx: 0;
    --my: 0;
    transition: none;
}
.app-bg-orb {
    /* On garde l'animation orbDrift sur l'élément, le parallax sur un pseudo-wrap
       impossible ici → on combine via translate dans l'animation déjà existante.
       À la place, on déplace tout le .app-bg, plus simple : */
}
.app-bg {
    transform: translate3d(
        calc(var(--mx) * -22px),
        calc(var(--my) * -16px),
        0);
    transition: transform 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}
/* L'orbe ambre (plus "lourd") bouge un peu plus que les autres */
.app-bg-orb-2 {
    transform: translate3d(
        calc(var(--mx, 0) * -28px),
        calc(var(--my, 0) * -22px),
        0);
    transition: transform 0.7s cubic-bezier(0.22, 1, 0.36, 1);
}
/* ── Mini boules / ombres : devant le contenu, qui bougent en permanence ── */
.mv-leaves {
    position: fixed;
    inset: 0;
    pointer-events: none;     /* ne bloque jamais les clics */
    z-index: 0;               /* derrière .block-container (z-index 1) → derrière texte/cards */
    overflow: hidden;
    contain: strict;
}
.mv-leaf {
    position: absolute;
    width: 12px; height: 12px;
    border-radius: 50%;
    will-change: transform;
}
/* Inner = la "bulle" visuelle, qui flotte en permanence via une keyframe CSS.
   L'outer porte la translation physique pilotée par JS (mouse-push).
   Les deux transforms composent naturellement. */
.mv-leaf-inner {
    display: block;
    width: 100%; height: 100%;
    border-radius: 50%;
    background: radial-gradient(circle at 35% 35%,
        rgba(20, 184, 166, 0.60) 0%,
        rgba(20, 184, 166, 0.20) 60%,
        transparent 100%);
    box-shadow: 0 4px 14px rgba(13, 148, 136, 0.18);
    opacity: 0.55;
    animation: bubbleFloat 9s ease-in-out infinite;
}
@keyframes bubbleFloat {
    0%   { transform: translate(0, 0)         scale(1);    }
    20%  { transform: translate(28px, -22px)  scale(1.08); }
    40%  { transform: translate(-18px, -42px) scale(0.94); }
    60%  { transform: translate(-34px, -16px) scale(1.05); }
    80%  { transform: translate(16px, -28px)  scale(0.98); }
    100% { transform: translate(0, 0)         scale(1);    }
}
/* Variantes de durée/délai pour casser la synchro */
.mv-leaf:nth-child(3n)   .mv-leaf-inner { animation-duration:  9s; animation-delay: -1.4s; }
.mv-leaf:nth-child(3n+1) .mv-leaf-inner { animation-duration:  7s; animation-delay: -3.1s; }
.mv-leaf:nth-child(3n+2) .mv-leaf-inner { animation-duration: 11s; animation-delay: -5.6s; }
.mv-leaf:nth-child(5n)   .mv-leaf-inner { animation-duration: 12s; animation-delay: -2.2s; }
.mv-leaf:nth-child(7n)   .mv-leaf-inner { animation-duration:  8s; animation-delay: -4.8s; }
/* Variantes de taille + couleur pour casser la monotonie */
.mv-leaf.s-1 { width: 9px;  height: 9px; }
.mv-leaf.s-2 { width: 14px; height: 14px; }
.mv-leaf.s-3 { width: 18px; height: 18px; }
.mv-leaf.c-amber .mv-leaf-inner {
    background: radial-gradient(circle at 35% 35%,
        rgba(251, 191, 36, 0.55) 0%,
        rgba(251, 191, 36, 0.18) 60%,
        transparent 100%);
    box-shadow: 0 4px 14px rgba(217, 119, 6, 0.18);
}
.mv-leaf.c-mint .mv-leaf-inner {
    background: radial-gradient(circle at 35% 35%,
        rgba(94, 234, 212, 0.55) 0%,
        rgba(94, 234, 212, 0.18) 60%,
        transparent 100%);
    box-shadow: 0 4px 14px rgba(20, 184, 166, 0.18);
}
.mv-leaf.shadow .mv-leaf-inner {
    background: radial-gradient(circle at 35% 35%,
        rgba(15, 23, 42, 0.18) 0%,
        rgba(15, 23, 42, 0.05) 60%,
        transparent 100%);
    box-shadow: none;
}

@media (max-width: 900px), (hover: none), (prefers-reduced-motion: reduce) {
    .mv-leaves { display: none !important; }
    .app-bg, .app-bg-orb-2 { transform: none !important; }
}
</style>

<div class="mv-leaves" id="mv-leaves" aria-hidden="true">
  <span class="mv-leaf s-2"         data-x="6"  data-y="14" style="left:6%; top:14%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-amber" data-x="14" data-y="34" style="left:14%;top:34%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-3 c-mint"  data-x="22" data-y="68" style="left:22%;top:68%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1"         data-x="9"  data-y="82" style="left:9%; top:82%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2 shadow"  data-x="3"  data-y="56" style="left:3%; top:56%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-mint"  data-x="18" data-y="8"  style="left:18%;top:8%;" ><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2"         data-x="28" data-y="46" style="left:28%;top:46%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-amber" data-x="33" data-y="22" style="left:33%;top:22%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-3 shadow"  data-x="38" data-y="78" style="left:38%;top:78%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1"         data-x="42" data-y="6"  style="left:42%;top:6%;" ><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2 c-mint"  data-x="46" data-y="38" style="left:46%;top:38%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-amber" data-x="50" data-y="92" style="left:50%;top:92%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2"         data-x="54" data-y="62" style="left:54%;top:62%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-3"         data-x="58" data-y="16" style="left:58%;top:16%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 shadow"  data-x="62" data-y="48" style="left:62%;top:48%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2 c-amber" data-x="66" data-y="74" style="left:66%;top:74%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-mint"  data-x="70" data-y="28" style="left:70%;top:28%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2"         data-x="74" data-y="58" style="left:74%;top:58%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-3 c-mint"  data-x="78" data-y="86" style="left:78%;top:86%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-amber" data-x="82" data-y="12" style="left:82%;top:12%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2 shadow"  data-x="86" data-y="44" style="left:86%;top:44%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1"         data-x="90" data-y="68" style="left:90%;top:68%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2 c-mint"  data-x="94" data-y="24" style="left:94%;top:24%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 c-amber" data-x="96" data-y="88" style="left:96%;top:88%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-2"         data-x="26" data-y="92" style="left:26%;top:92%;"><span class="mv-leaf-inner"></span></span>
  <span class="mv-leaf s-1 shadow"  data-x="56" data-y="32" style="left:56%;top:32%;"><span class="mv-leaf-inner"></span></span>
</div>

<script>
(function() {
    if (window.__mvParallaxInit) return;
    window.__mvParallaxInit = true;

    if (window.matchMedia('(hover: none)').matches || window.innerWidth < 900) return;

    var bg = document.querySelector('.app-bg');
    var leavesWrap = document.getElementById('mv-leaves');
    if (!bg && !leavesWrap) return;

    // === PHYSIQUE des bulles : inertie + friction + spring vers home ===
    var leaves = leavesWrap ? Array.prototype.slice.call(leavesWrap.querySelectorAll('.mv-leaf')) : [];
    var leafState = leaves.map(function(el) {
        return {
            el: el,
            bx: parseFloat(el.dataset.x),  // % home X (viewport)
            by: parseFloat(el.dataset.y),  // % home Y (viewport)
            px: 0, py: 0,                   // offset courant en px (push souris)
            vx: 0, vy: 0                    // vélocité
        };
    });

    // Souris : viewport coords + vélocité (pour fling)
    var mpxX = -9999, mpxY = -9999;        // hors écran tant que pas bougée
    var mvxLast = 0, mvyLast = 0;
    var mvx = 0, mvy = 0;

    // Scroll : effet PARALLAX. Les bulles dérivent à 35% de la vitesse de scroll
    // → détachées du contenu, comme un plan d'arrière-plan qui glisse lentement.
    var PARALLAX = 0.35;
    var scrollY = window.scrollY || 0;
    function applyScroll() {
        if (leavesWrap) {
            leavesWrap.style.transform = 'translate3d(0,' + (-scrollY * PARALLAX) + 'px,0)';
        }
    }
    applyScroll();

    var mxNorm = 0, myNorm = 0;
    var rafId = null;
    var running = false;
    var idleFrames = 0;

    function step() {
        // Parallax orbes
        if (bg) {
            bg.style.setProperty('--mx', mxNorm.toFixed(3));
            bg.style.setProperty('--my', myNorm.toFixed(3));
        }

        var w = window.innerWidth, h = window.innerHeight;
        var anyMoving = false;

        for (var i = 0; i < leafState.length; i++) {
            var s = leafState[i];
            // Position visible à l'écran = home (en viewport) + push + (-scrollY déjà appliqué au wrap)
            // Mais comme le wrap entier est translaté de -scrollY, la position
            // visuelle de la bulle dans le viewport est : home_y - scrollY + py
            var lx = (s.bx / 100) * w + s.px;
            var ly = (s.by / 100) * h + s.py - scrollY * PARALLAX;
            var dx = lx - mpxX;
            var dy = ly - mpxY;
            var dist = Math.sqrt(dx * dx + dy * dy) || 0.0001;

            // Rayon de poussée généreux + force qui monte vite
            var pushRadius = 220;
            if (dist < pushRadius) {
                var prox = 1 - dist / pushRadius;            // 0..1
                var nx = dx / dist;
                var ny = dy / dist;
                var mvMag = Math.sqrt(mvx * mvx + mvy * mvy);
                // Force de base + bonus selon la vitesse souris
                var force = prox * prox * (6 + mvMag * 0.9);
                s.vx += nx * force;
                s.vy += ny * force;
            }

            // Spring rappel vers home (plus doux pour qu'elles fassent un vrai chemin)
            s.vx += -s.px * 0.010;
            s.vy += -s.py * 0.010;
            // Friction
            s.vx *= 0.88;
            s.vy *= 0.88;
            // Intégration
            s.px += s.vx;
            s.py += s.vy;

            s.el.style.transform = 'translate3d(' + s.px.toFixed(1) + 'px,' + s.py.toFixed(1) + 'px,0)';

            if (Math.abs(s.vx) > 0.05 || Math.abs(s.vy) > 0.05 ||
                Math.abs(s.px) > 0.5  || Math.abs(s.py) > 0.5) {
                anyMoving = true;
            }
        }

        // Décélération de la vélocité souris
        mvx *= 0.85;
        mvy *= 0.85;
        if (Math.abs(mvx) > 0.05 || Math.abs(mvy) > 0.05) anyMoving = true;

        if (anyMoving) {
            idleFrames = 0;
            rafId = requestAnimationFrame(step);
        } else {
            idleFrames++;
            if (idleFrames < 6) {
                rafId = requestAnimationFrame(step);
            } else {
                running = false;
                rafId = null;
            }
        }
    }

    function start() {
        if (running) return;
        running = true;
        idleFrames = 0;
        rafId = requestAnimationFrame(step);
    }

    document.addEventListener('mousemove', function(e) {
        mvx = e.clientX - mvxLast;
        mvy = e.clientY - mvyLast;
        mvxLast = e.clientX;
        mvyLast = e.clientY;
        mpxX = e.clientX;
        mpxY = e.clientY;
        mxNorm = (e.clientX / window.innerWidth)  * 2 - 1;
        myNorm = (e.clientY / window.innerHeight) * 2 - 1;
        start();
    }, { passive: true });

    // Scroll : le wrap suit la page (et non le viewport)
    window.addEventListener('scroll', function() {
        scrollY = window.scrollY || 0;
        applyScroll();
        start();   // relance la boucle pour recalculer les distances
    }, { passive: true });

    document.addEventListener('visibilitychange', function() {
        if (document.hidden && rafId) {
            cancelAnimationFrame(rafId);
            rafId = null;
            running = false;
        }
    });
})();
</script>
"""

# Spinner de transition — défile les icônes des pièces, s'auto-cache en 1.3s
# Structure : wrap (fenêtre fixe, overflow hidden) > track (largeur double, anim)
PAGE_TRANSITION_HTML = """
<div class="page-transition">
  <div class="page-transition-card">
    <div class="pt-icons-wrap">
      <div class="pt-icons-track">
        <span>🛋️</span><span>🛏️</span><span>🍳</span><span>💻</span><span>🌿</span><span>🏠</span>
        <span>🛋️</span><span>🛏️</span><span>🍳</span><span>💻</span><span>🌿</span><span>🏠</span>
      </div>
    </div>
    <div class="pt-text">Chargement</div>
  </div>
</div>
"""


def main():
    # ── Intercept clic depuis le plan Maison (iframe → ?goto_room=) ──
    try:
        _goto = st.query_params.get("goto_room")
    except Exception:
        _goto = None
    if _goto:
        st.session_state.room_detail = _goto
        st.session_state.page = "room_detail"
        st.session_state["_maison_zoom_origin"] = _goto
        # Navigation interne : pas de splash, on enchaîne direct sur la pièce
        st.session_state.splash_shown = True
        try:
            del st.query_params["goto_room"]
        except Exception:
            pass

    # ── Fond animé (orbes dérivants + grille subtile) ─────────
    st.markdown(ANIMATED_BG_HTML, unsafe_allow_html=True)

    # ── Aurore lumineuse qui suit la souris (effet wow) ──────
    # st.html exécute le JS inline (≠ st.components.html qui crée un iframe)
    if hasattr(st, "html"):
        st.html(MOUSE_AURORA_HTML)
    else:
        st.markdown(MOUSE_AURORA_HTML, unsafe_allow_html=True)

    # ── Splash d'ouverture (cinématique, ~4.6s) ───────────────
    if not st.session_state.get("splash_shown"):
        st.session_state.splash_shown = True
        if hasattr(st, "html"):
            st.html(_build_splash_html())
        else:
            st.markdown(_build_splash_html(), unsafe_allow_html=True)

    # ── Transition entre pages : générique OU immersive vers room_detail ──
    current_page_key = get_current_page()
    room_detail_target = None
    if current_page_key == "room_detail":
        room_detail_target = st.session_state.get('room_detail', '')
        current_page_key = f"room_detail::{room_detail_target}"
    prev = st.session_state.get("_last_page_for_transition")
    if prev is not None and prev != current_page_key:
        if room_detail_target:
            # Transition immersive — on plonge dans la pièce avec son thème
            theme = ROOM_THEMES.get(room_detail_target, {
                "bg": "linear-gradient(135deg, #0d9488 0%, #115e59 100%)",
                "icon": "🏠",
            })
            st.markdown(
                f"""
                <div class="room-dive">
                    <div class="room-dive-bg" style="background:{theme['bg']};"></div>
                    <div class="room-dive-content">
                        <div class="room-dive-icon">{theme['icon']}</div>
                        <div class="room-dive-text">
                            <div class="room-dive-eyebrow">VOUS ENTREZ DANS</div>
                            <div class="room-dive-title">{e(room_detail_target)}</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            # Transition générique (entre Accueil/Tendances/Pièces/Météo)
            st.markdown(PAGE_TRANSITION_HTML, unsafe_allow_html=True)
    st.session_state["_last_page_for_transition"] = current_page_key

    # ── Données disponibles ─────────────────────────────────────
    try:
        rooms = fetch_rooms()
    except Exception:
        rooms = []

    room_options = [ALL_ROOMS_VALUE] + rooms
    room_labels = {ALL_ROOMS_VALUE: "Toute la maison"}
    room_labels.update({room: room for room in rooms})

    # ── Top bar + navigation ────────────────────────────────────
    render_topbar()

    # ── Pas de filtres : on charge TOUTES les données disponibles ────
    # (vue globale par défaut, drill-down par pièce via la page Pièces)
    selected_room  = ALL_ROOMS_VALUE
    selected_range = "tout l'historique"
    hours          = 8760   # 1 an — capture toutes les données

    # ── Chargement données partagé ──────────────────────────────
    data = load_data(selected_room, hours)
    if data is None:
        return

    # ── Dispatcher : routing vers la bonne page ─────────────────
    page = get_current_page()
    if page == "accueil":
        page_accueil(data, selected_room, room_labels, selected_range, hours)
    elif page == "maison":
        page_maison(data, room_labels)
    elif page == "tendances":
        page_tendances(data, selected_room, room_labels, selected_range, hours)
    elif page == "pieces":
        page_pieces(data, selected_room, room_labels, selected_range, hours)
    elif page == "meteo":
        page_meteo(data, selected_room, room_labels, selected_range, hours)
    elif page == "room_detail":
        page_room_detail(data, room_labels)
    else:
        page_accueil(data, selected_room, room_labels, selected_range, hours)

    # ── Chatbot flottant (toutes pages) ─────────────────────────
    render_chatbot(data["project"], data["dataset"])

    # ── Footer ──────────────────────────────────────────────────
    st.markdown(
        '<div class="footer-note">Maison Vivante · Cloud & Advanced Analytics · M5Stack Core2 · BigQuery · OpenWeather</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
