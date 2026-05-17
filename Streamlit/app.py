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

/* ════════════════════ FOND ANIMÉ (mesh subtil) ════════════════════ */
.stApp {
    background:
        radial-gradient(circle at 18% 12%, rgba(13, 148, 136, 0.10) 0%, transparent 42%),
        radial-gradient(circle at 88% 8%, rgba(248, 189, 69, 0.12) 0%, transparent 45%),
        radial-gradient(circle at 78% 92%, rgba(20, 184, 166, 0.12) 0%, transparent 48%),
        radial-gradient(circle at 5% 70%, rgba(94, 234, 212, 0.08) 0%, transparent 45%),
        linear-gradient(180deg, #fbfdfc 0%, #f4f8f6 60%, #eef5f2 100%) !important;
}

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
    padding: 24px 32px 48px !important;
}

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

/* Marker invisible (utilisé pour styler le row de contrôles via sibling) */
.controls-marker { height: 0; padding: 0; margin: 0; visibility: hidden; overflow: hidden; }
.room-pills-marker { height: 0; padding: 0; margin: 0; visibility: hidden; overflow: hidden; }
.refresh-slot { height: 0; padding: 0; margin: 0; visibility: hidden; }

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

/* Row de contrôles : ciblage permissif (Streamlit wrap les éléments) */
[data-testid="element-container"]:has(.controls-marker) + [data-testid="stHorizontalBlock"],
[data-testid="element-container"]:has(.controls-marker) + div [data-testid="stHorizontalBlock"]:first-child {
    margin: 14px 0 22px !important;
    padding: 18px !important;
    border: 1px solid var(--line) !important;
    border-radius: var(--radius) !important;
    background: #ffffff !important;
    box-shadow: var(--shadow-sm) !important;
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

/* Plotly : conteneur avec ombre douce */
[data-testid="stPlotlyChart"] {
    background: rgba(255, 255, 255, 0.86);
    border: 1px solid rgba(15, 23, 42, 0.06);
    border-radius: 16px;
    padding: 10px;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.06);
    animation: fadeInUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) both;
    animation-delay: 0.1s;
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

.hero {
    position: relative;
    display: grid;
    grid-template-columns: minmax(0, 1.12fr) minmax(360px, 0.88fr);
    min-height: 420px;
    overflow: hidden;
    border-bottom: 1px solid var(--line);
    background: linear-gradient(135deg, #ffffff 0%, #f0fdfa 100%);
}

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
    border-left: 1px solid var(--line);
    background: linear-gradient(180deg, #bae6fd 0%, #fef3c7 62%, #dcfce7 100%);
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

.verdict {
    border-left: 6px solid var(--teal);
    background: linear-gradient(to right, rgba(13, 148, 136, 0.05), transparent);
}

.verdict.good { border-left-color: var(--green); background: linear-gradient(to right, rgba(22, 163, 74, 0.05), transparent); }
.verdict.warn { border-left-color: var(--amber); background: linear-gradient(to right, rgba(217, 119, 6, 0.05), transparent); }
.verdict.bad { border-left-color: var(--red); background: linear-gradient(to right, rgba(220, 38, 38, 0.05), transparent); }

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

.progress {
    height: 8px;
    margin: 20px 0 16px;
    border-radius: 999px;
    background: var(--line);
    overflow: hidden;
}

.progress span {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--teal), var(--green));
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


@st.cache_data(ttl=REFRESH_TTL_SECONDS)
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


@st.cache_data(ttl=REFRESH_TTL_SECONDS)
def fetch_weather(hours: int) -> pd.DataFrame:
    client = get_bq_client()
    project, dataset = get_project_dataset()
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
        ORDER BY event_time ASC
        LIMIT 2500
    """
    df = client.query(query).to_dataframe()
    return prepare_weather(df)


@st.cache_data(ttl=300)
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


def render_topbar():
    st.markdown(
        """
        <div class="app-shell">
            <div class="topbar">
                <div class="brand">
                    <div class="brand-mark">⌂</div>
                    <div>
                        <div class="brand-title">Maison Vivante</div>
                        <div class="brand-subtitle">Confort intérieur, météo et présence en temps réel</div>
                    </div>
                </div>
            </div>
        """,
        unsafe_allow_html=True,
    )


def close_shell():
    st.markdown("</div>", unsafe_allow_html=True)


ROOM_ICONS = {
    ALL_ROOMS_VALUE: "🏠",
    "Salon":   "🛋️",
    "Chambre": "🛏️",
    "Cuisine": "🍳",
    "Bureau":  "💻",
    "Balcon":  "🌿",
}


def render_controls(room_options: list[str], room_labels: dict[str, str]):
    # Marker invisible pour styler le row suivant via CSS sibling
    st.markdown('<div class="controls-marker"></div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns([2.4, 2.4, 0.7], vertical_alignment="bottom")

    time_options = {
        "Dernière heure": 1,
        "6 dernières heures": 6,
        "24 dernières heures": 24,
        "7 derniers jours": 168,
        "30 derniers jours": 720,
    }
    time_keys = list(time_options.keys())
    with c1:
        selected_range = st.selectbox(
            "Période observée",
            time_keys,
            index=len(time_keys) - 1,   # 30 derniers jours par défaut
        )
    with c2:
        # Selectbox des pièces avec icônes inline dans le label
        room_display = [
            f"{ROOM_ICONS.get(r, '🏠')}  {room_labels[r]}" for r in room_options
        ]
        selected_idx = st.selectbox(
            "Pièce",
            list(range(len(room_options))),
            index=0,
            format_func=lambda i: room_display[i],
        )
        selected_room = room_options[selected_idx]
    with c3:
        st.markdown('<div class="refresh-slot"></div>', unsafe_allow_html=True)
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

    last_sync = fmt_time(indoor.get("timestamp")) if indoor is not None else "aucune donnée"
    stage_class = weather_stage_class(weather_desc)
    score_text = "—" if score is None else f"{score}/100"

    # Chip de fraîcheur (optionnel)
    freshness_chip = ""
    if freshness is not None:
        fc = html.escape(freshness.label)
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
                    <span class="chip">Pièce : {e(room_label)}</span>
                    <span class="chip">Période : {e(range_label)}</span>
                    <span class="chip">Dernière mesure : {e(last_sync)}</span>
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
    return dict(
        title=dict(text=title, x=0, font=dict(size=16, color="#182128")),
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.72)",
        margin=dict(l=margin_l, r=20, t=48, b=28),
        font=dict(family="Inter, sans-serif", color="#3d4a52", size=12),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor="rgba(24,33,40,0.08)", linecolor="rgba(24,33,40,0.14)"),
        yaxis=dict(gridcolor="rgba(24,33,40,0.08)", linecolor="rgba(24,33,40,0.14)"),
    )


def line_chart(df: pd.DataFrame, y_columns: list[dict], title: str, height: int = 330) -> go.Figure:
    fig = go.Figure()
    if not df.empty:
        for item in y_columns:
            fig.add_trace(go.Scatter(
                x=df["timestamp"],
                y=df[item["column"]],
                mode="lines",
                name=item["name"],
                line=dict(color=item["color"], width=3, shape="spline", smoothing=0.72),
                fill=item.get("fill", None),
                fillcolor=item.get("fillcolor", None),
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
        status, _ = comfort_status(score_value)
        motion = int(row.get("motion_count") or 0)
        with columns[idx % len(columns)]:
            st.markdown(
                f"""
                <div class="room-card">
                    <div class="room-top">
                        <div>
                            <div class="room-name">{e(row['room'])}</div>
                            <div class="card-note">{e(status)} · dernière mesure {e(fmt_time(row['last_seen']))}</div>
                        </div>
                        <div class="room-score">{score_value}</div>
                    </div>
                    <div class="progress"><span style="width:{score_value}%"></span></div>
                    <div class="card-note">
                        {fmt_num(row.get('temp'), '°C')} · {fmt_num(row.get('humidity'), '%')} d'humidité<br>
                        {motion} mesures avec mouvement
                    </div>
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
    fig.update_layout(**chart_layout("Présence détectée dans le temps", 285, margin_l=85))
    fig.update_yaxes(tickvals=[0, 1], ticktext=["calme", "mouvement"], range=[0, 1.15])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)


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

    ready, reason = chatbot_ready()

    # SVG avatar inline pour le header
    avatar_svg = (
        '<svg viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>'
        '<circle cx="8.5" cy="12" r="1" fill="white"/>'
        '<circle cx="12" cy="12" r="1" fill="white"/>'
        '<circle cx="15.5" cy="12" r="1" fill="white"/>'
        '</svg>'
    )

    with st.popover("Chat", use_container_width=False):
        # 1) HEADER (haut)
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

        # 2) MESSAGES (zone centrale)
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

        # Si une question est en cours de traitement → typing indicator à la fin
        pending_q = st.session_state.get("maison_chat_pending_q")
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

        # 3) INPUT (bas)
        with st.form("maison_chatbot_form", clear_on_submit=True):
            question = st.text_area(
                "Question",
                placeholder="Écrivez un message…",
                height=68,
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button("Envoyer", disabled=not ready)

        # ── PHASE 1 : utilisateur soumet → on affiche son message + typing ─
        if submitted and question.strip():
            user_question = question.strip()
            st.session_state.maison_chat_messages.append(
                {"role": "user", "content": user_question, "sql": ""}
            )
            st.session_state["maison_chat_pending_q"] = user_question
            st.rerun()

        # ── PHASE 2 : on traite la question en attente ────────────────────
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
            st.rerun()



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


def main():
    # ── Splash d'ouverture (cinématique, ~4.6s) ───────────────
    if not st.session_state.get("splash_shown"):
        st.session_state.splash_shown = True
        # st.html() rend l'HTML sans passer par le parser Markdown
        # (évite les bugs de spans rendus en texte brut).
        if hasattr(st, "html"):
            st.html(_build_splash_html())
        else:
            st.markdown(_build_splash_html(), unsafe_allow_html=True)

    try:
        rooms = fetch_rooms()
    except Exception:
        rooms = []

    room_options = [ALL_ROOMS_VALUE] + rooms
    room_labels = {ALL_ROOMS_VALUE: "Toute la maison"}
    room_labels.update({room: room for room in rooms})

    render_topbar()
    selected_room, selected_range, hours = render_controls(room_options, room_labels)

    try:
        all_indoor = fetch_indoor(ALL_ROOMS_VALUE, hours)
        indoor_df = fetch_indoor(selected_room, hours)
        weather_df = fetch_weather(hours)
    except Exception as exc:
        st.error("Connexion BigQuery impossible.")
        st.code(str(exc))
        close_shell()
        return

    # ── Logique de fraîcheur et fallback ────────────────────────────────────
    project, dataset = get_project_dataset()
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

    # Données effectives : primaires si disponibles, sinon fallback
    eff_indoor = indoor_df if not indoor_df.empty else fallback_indoor
    eff_all_indoor = all_indoor if not all_indoor.empty else fallback_all_indoor
    eff_weather = weather_df if not weather_df.empty else fallback_weather
    using_fallback_indoor = indoor_df.empty and not eff_indoor.empty
    using_fallback_weather = weather_df.empty and not eff_weather.empty

    # ── Hero ─────────────────────────────────────────────────────────────────
    # Pour le hero on utilise les données effectives pour ne pas afficher "—"
    render_hero(
        eff_indoor, eff_weather,
        room_labels[selected_room], selected_range,
        freshness=freshness,
    )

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

    # ── Confort par pièce ─────────────────────────────────────────────────────
    st.markdown('<div class="section-label">Confort par pièce</div>', unsafe_allow_html=True)
    fallback_room_summary = build_room_summary(eff_all_indoor) if using_fallback_indoor else pd.DataFrame()
    render_room_compass(build_room_summary(all_indoor), fallback_summary=fallback_room_summary)

    # ── Historique intérieur ──────────────────────────────────────────────────
    st.markdown('<div class="section-label">Historique intérieur</div>', unsafe_allow_html=True)
    if indoor_df.empty:
        has_any = not eff_indoor.empty
        st.markdown(
            f"""
            <div class="grid-card" style="padding:22px;">
                <div class="card-label">Historique intérieur</div>
                <div class="verdict-title" style="font-size:1.1rem;margin-top:8px;">
                    Pas de données sur cette période
                </div>
                <div class="card-note" style="margin-top:10px;">
                    Aucune mesure reçue sur les {selected_range.lower()}.
                    {"Des données existent sur des périodes plus larges — consultez la vue <b>7 jours</b> ou <b>30 jours</b>." if has_any else "Aucune donnée historisée disponible."}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        c1, c2 = st.columns([1.08, 0.92])
        with c1:
            fig = line_chart(
                indoor_df,
                [
                    {"column": "indoor_temp", "name": "Température", "color": "#c97913", "fill": "tozeroy", "fillcolor": "rgba(201,121,19,0.10)"},
                    {"column": "indoor_humidity", "name": "Humidité", "color": "#007f7a", "fill": "tozeroy", "fillcolor": "rgba(0,127,122,0.08)"},
                ],
                "Température et humidité",
                360,
            )
            fig.update_yaxes(title_text="°C / %")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)
        with c2:
            render_motion_chart(indoor_df)

    # ── Intérieur contre extérieur ────────────────────────────────────────────
    st.markdown('<div class="section-label">Intérieur contre extérieur</div>', unsafe_allow_html=True)
    if indoor_df.empty or weather_df.empty:
        # Message amélioré + dernières valeurs connues si disponibles
        last_in = latest_row(eff_indoor)
        last_out = latest_row(eff_weather)
        col_msg, col_in, col_out = st.columns([1.4, 0.8, 0.8])
        with col_msg:
            st.markdown(
                f"""
                <div class="grid-card" style="padding:18px;">
                    <div class="card-label">Comparaison</div>
                    <div class="verdict-title" style="font-size:1rem;margin-top:8px;">
                        Données insuffisantes sur {selected_range.lower()}
                    </div>
                    <div class="card-note" style="margin-top:8px;">
                        Pas assez de données pour comparer intérieur et extérieur sur cette période.
                        Les tendances complètes sont disponibles sur <b>7 jours</b> ou <b>30 jours</b>.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_in:
            render_metric(
                "Dernière temp. intérieure",
                fmt_num(last_in.get("indoor_temp") if last_in is not None else None, "°C"),
                fmt_fallback_note(last_in) if last_in is not None else "Aucune donnée",
            )
        with col_out:
            render_metric(
                "Dernière temp. extérieure",
                fmt_num(last_out.get("outdoor_temp") if last_out is not None else None, "°C"),
                fmt_fallback_note(last_out) if last_out is not None else "Aucune donnée",
            )
    else:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=indoor_df["timestamp"], y=indoor_df["indoor_temp"],
            mode="lines", name="Intérieur",
            line=dict(color="#c97913", width=3, shape="spline", smoothing=0.7),
        ))
        fig.add_trace(go.Scatter(
            x=weather_df["timestamp"], y=weather_df["outdoor_temp"],
            mode="lines", name="Extérieur",
            line=dict(color="#2563eb", width=3, shape="spline", smoothing=0.7),
        ))
        fig.update_layout(**chart_layout("Comment la maison réagit à la météo de Genève", 340))
        fig.update_yaxes(title_text="Température °C")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)

    # ── Prévisions et assistant ───────────────────────────────────────────────
    st.markdown('<div class="section-label">Prévisions et assistant</div>', unsafe_allow_html=True)
    f_col, voice_col = st.columns([1.08, 0.92])
    with f_col:
        render_forecasts(weather_df, fallback_weather_df=fallback_weather)
    with voice_col:
        render_voice_panel()

    # ── Qualité de l'air / Transparence capteur ───────────────────────────────
    if has_air_quality_data(all_indoor):
        st.markdown('<div class="section-label">Qualité de l\'air</div>', unsafe_allow_html=True)
        fig = line_chart(
            all_indoor,
            [
                {"column": "eco2", "name": "eCO2", "color": "#16824c"},
                {"column": "tvoc", "name": "TVOC", "color": "#c24135"},
            ],
            "Mesures de qualité de l'air",
            310,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, theme=None)
    else:
        st.markdown('<div class="section-label">Transparence capteur</div>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="honesty">
                <b>eCO2 / TVOC</b> — Colonnes présentes en base, capteur non connecté.<br>
                Les valeurs <code>0</code> transmises par le M5Stack ne sont pas des mesures réelles
                et ne sont pas affichées dans le dashboard.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ── Données brutes ────────────────────────────────────────────────────────
    with st.expander("Données brutes"):
        tab1, tab2, tab3 = st.tabs(["Sélection", "Toutes les pièces", "Météo"])
        with tab1:
            display_df = indoor_df if not indoor_df.empty else eff_indoor
            st.dataframe(display_df.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        with tab2:
            display_all = all_indoor if not all_indoor.empty else eff_all_indoor
            st.dataframe(display_all.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        with tab3:
            display_w = weather_df if not weather_df.empty else eff_weather
            st.dataframe(display_w.sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)

    render_chatbot(project, dataset)

    st.markdown(
        '<div class="footer-note">Projet Cloud and Advanced Analytics · M5Stack Core2 · BigQuery · OpenWeatherMap · Streamlit · IA vocale</div>',
        unsafe_allow_html=True,
    )
    close_shell()



if __name__ == "__main__":
    main()
