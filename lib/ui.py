"""Componentes visuales compartidos por todas las páginas.

Estilo "Corporativo":
  azul marino #0B2545 (menú, encabezados)   azul #2563EB (botones y lo escogido)
  gris claro  #F4F6F9 (fondo)               borde #E2E8F0   texto #0B1F3A
  Logo de la empresa en assets/ (logo_construgomez.png, logo_menu.png, icono.png).
"""
import re
from datetime import date, timedelta
from html import escape

import streamlit as st

UNIDADES = {"m2": "m²", "ml": "metros lineales", "und": "unidades"}
UNIDAD_CORTA = {"m2": "m²", "ml": "metro lineal", "und": "unidad"}
UNIDAD_ABREV = {"m2": "m²", "ml": "ml", "und": "und"}
ROL_TEXTO = {"gerente": "Gerente", "coordinador": "Coordinador de obra", "secretaria": "Secretaria"}

ESTILO = """
<style>
/* =====================================================================
   Estilo Corporativo PRO · mismos colores:
   marino #0B2545 · azul #2563EB/#1D4ED8 · fondo #F4F6F9 · borde #E2E8F0
   texto #0B1F3A · gris #5B6B82
   ===================================================================== */
:root { --cg-marino: #0B2545; --cg-azul: #2563EB; --cg-azul2: #1D4ED8; --cg-claro: #EAF1FE; --cg-fondo: #F4F6F9;
        --cg-borde: #E2E8F0; --cg-borde2: #CBD5E1; --cg-texto: #0B1F3A; --cg-gris: #5B6B82;
        --cg-sombra: 0 1px 2px rgba(15, 23, 42, .04), 0 1px 3px rgba(15, 23, 42, .06); }
html, body { -webkit-font-smoothing: antialiased; }
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; }
@media (min-width: 1100px) { .block-container { max-width: 1280px; padding-left: 2.6rem; padding-right: 2.6rem; } }
@media (max-width: 640px) { .block-container { padding-top: 3.4rem; padding-left: 1rem; padding-right: 1rem; } }
h1, h2, h3, h4, h5 { letter-spacing: -.01em; color: var(--cg-texto); }
[data-testid="stMarkdownContainer"] p, [data-testid="stCaptionContainer"] { line-height: 1.5; }
.cg-num, .cg-kpi .v, .cg-total .valor, .cg-colilla .neto, td.r { font-variant-numeric: tabular-nums; }

/* ---------- Botones ---------- */
div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button, div.stPopover > div > button {
    min-height: 2.75rem; font-size: .98rem; font-weight: 600; border-radius: 8px; padding: .45rem 1.1rem;
    transition: background .15s ease, border-color .15s ease, box-shadow .15s ease; letter-spacing: .005em; }
div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primaryFormSubmit"],
div.stDownloadButton > button[kind="primary"] {
    background: var(--cg-azul); border: 1px solid var(--cg-azul2); color: #FFFFFF; box-shadow: 0 1px 2px rgba(29, 78, 216, .35); }
div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primaryFormSubmit"]:hover,
div.stDownloadButton > button[kind="primary"]:hover { background: var(--cg-azul2); border-color: var(--cg-azul2); color: #FFFFFF; }
div.stButton > button[kind="primary"]:disabled, div.stButton button[kind="primary"]:disabled {
    background: #CBD5E1 !important; border-color: #CBD5E1 !important; color: #FFFFFF !important; box-shadow: none !important;
    cursor: not-allowed; }
div.stButton > button[kind="primary"]:focus-visible, div.stFormSubmitButton > button:focus-visible {
    box-shadow: 0 0 0 3px rgba(37, 99, 235, .25); }
div.stButton > button[kind="secondary"], div.stDownloadButton > button[kind="secondary"],
div.stFormSubmitButton > button[kind="secondaryFormSubmit"] {
    background: #FFFFFF; border: 1px solid var(--cg-borde2); color: var(--cg-texto); box-shadow: 0 1px 2px rgba(15, 23, 42, .05); }
div.stButton > button[kind="secondary"]:hover, div.stDownloadButton > button[kind="secondary"]:hover {
    background: #F8FAFC; border-color: #94A3B8; color: var(--cg-texto); }
div.stButton > button[kind="tertiary"] { color: var(--cg-azul2); font-weight: 600; }

/* ---------- Campos ---------- */
[data-testid="stWidgetLabel"] p { font-size: .93rem; font-weight: 600; color: #334155; }
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"], div[data-baseweb="base-input"] {
    border-radius: 8px !important; }
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"] {
    border-color: var(--cg-borde2) !important; background: #FFFFFF !important; min-height: 2.75rem;
    transition: border-color .15s ease, box-shadow .15s ease; }
div[data-baseweb="input"]:focus-within, div[data-baseweb="select"] > div:focus-within, div[data-baseweb="textarea"]:focus-within {
    border-color: var(--cg-azul) !important; box-shadow: 0 0 0 3px rgba(37, 99, 235, .15); }
div[data-baseweb="select"] > div, input, textarea { font-size: 1rem !important; }
input::placeholder, textarea::placeholder { color: #94A3B8 !important; }
div[data-testid="stNumberInputContainer"] input { font-size: 1.2rem !important; font-weight: 600; }
div[class*="st-key-num_"] input, div[class*="st-key-pesos_"] input { font-size: 1.2rem !important; font-weight: 600; }
/* Las casillas de números usan el teclado del teléfono, pero sin el ícono de llamada */
div[data-testid="stTextInputRootElement"]:has(input[type="tel"]) [data-testid="stTextInputIcon"] { display: none; }
[data-testid="stCheckbox"] label p, [data-testid="stRadio"] label p { font-size: .97rem; }

/* Ya no se pide tocar Enter: cada casilla suelta tiene su botón de guardar */
[data-testid="InputInstructions"] { display: none !important; }
div[class*="st-key-fila_"] { flex-wrap: nowrap !important; }
div[class*="st-key-fila_"] button[kind="secondary"] { min-height: 2.75rem; width: 2.9rem; min-width: 2.9rem; padding: 0;
    color: var(--cg-azul2); border-color: var(--cg-borde2); }
div[class*="st-key-fila_"] button[kind="secondary"]:hover { background: var(--cg-claro); border-color: var(--cg-azul); }
div[class*="st-key-fila_"] button[kind="secondary"] [data-testid="stIconMaterial"] { font-size: 1.35rem; color: var(--cg-azul2); }

/* ---------- Botones de opciones (pills / segmentado) ---------- */
div[data-testid="stButtonGroup"] button { min-height: 2.7rem; font-size: .97rem; border-radius: 8px; font-weight: 500;
    border-color: var(--cg-borde2); background: #FFFFFF; }
div[data-testid="stButtonGroup"] button:hover { border-color: #94A3B8; }
div[data-testid="stButtonGroup"] button[kind$="Active"], div[data-testid="stButtonGroup"] button[data-selected="true"],
div[data-testid="stButtonGroup"] button[aria-checked="true"], div[data-testid="stButtonGroup"] button[aria-pressed="true"] {
    background: var(--cg-claro) !important; color: var(--cg-azul2) !important; border-color: var(--cg-azul) !important;
    font-weight: 600; box-shadow: inset 0 0 0 1px var(--cg-azul); }
div[data-testid="stButtonGroup"] button[kind$="Active"] *, div[data-testid="stButtonGroup"] button[data-selected="true"] *,
div[data-testid="stButtonGroup"] button[aria-checked="true"] *, div[data-testid="stButtonGroup"] button[aria-pressed="true"] * {
    color: var(--cg-azul2) !important; }

/* ---------- Tarjetas (contenedores con borde, formularios, expansores) ---------- */
[data-testid="stForm"], [data-testid="stVerticalBlockBorderWrapper"], [data-testid="stExpander"] details {
    background: #FFFFFF; border: 1px solid var(--cg-borde) !important; border-radius: 12px !important; box-shadow: var(--cg-sombra); }
[data-testid="stForm"] { padding: 1.3rem 1.4rem 1.2rem 1.4rem; }
[data-testid="stExpander"] summary { padding-top: .8rem; padding-bottom: .8rem; }
[data-testid="stExpander"] summary p { font-weight: 600; font-size: .98rem; color: var(--cg-texto); }
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: var(--cg-gris); }
[data-testid="stDialog"] div[role="dialog"] { border-radius: 14px; }
/* Botón general de guardar del corte: siempre visible al final de la ventana (pegado abajo al bajar) */
[data-testid="stDialog"] div:has(> section[role="dialog"]) { overflow: visible !important; }
[data-testid="stDialog"] [data-testid="stLayoutWrapper"]:has(> div[class*="st-key-pie_"]) {
    position: sticky; bottom: 0; z-index: 20; }
[data-testid="stDialog"] div[class*="st-key-pie_"] { background: #FFFFFF; margin: .4rem -1.5rem -1.5rem -1.5rem;
    width: calc(100% + 3rem) !important; max-width: none !important;
    padding: .75rem 1.5rem 1rem 1.5rem; border-top: 1px solid var(--cg-borde); border-radius: 0 0 14px 14px;
    box-shadow: 0 -6px 16px rgba(15, 23, 42, .07); }
[data-testid="stDialog"] div[class*="st-key-pie_"] button { min-height: 3.1rem; font-size: 1.05rem; }

/* ---------- Pestañas ---------- */
div[data-baseweb="tab-list"] { gap: 1.6rem; border-bottom: 1px solid var(--cg-borde); margin-bottom: .6rem; }
button[data-baseweb="tab"] { padding: .7rem 0 .75rem 0; background: transparent; }
button[data-baseweb="tab"] p { font-size: .97rem; font-weight: 600; color: var(--cg-gris); }
button[data-baseweb="tab"]:hover p { color: var(--cg-texto); }
button[data-baseweb="tab"][aria-selected="true"] p { color: var(--cg-texto); }
div[data-baseweb="tab-highlight"] { background: var(--cg-azul) !important; height: 2px; }
div[data-baseweb="tab-border"] { display: none; }

/* ---------- Tablas, avisos y métricas ---------- */
[data-testid="stDataFrame"], [data-testid="stTable"] { border: 1px solid var(--cg-borde); border-radius: 10px; overflow: hidden;
    background: #FFFFFF; box-shadow: var(--cg-sombra); }
[data-testid="stAlertContainer"] { border-radius: 10px; border: 1px solid rgba(15, 23, 42, .06); }
[data-testid="stAlertContainer"] p { font-size: .95rem; }
hr { margin: 1.4rem 0 !important; border-color: var(--cg-borde) !important; }
[data-testid="stToast"] { border-radius: 10px; }

/* ---------- Encabezado de página ---------- */
.cg-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; flex-wrap: wrap;
             padding-bottom: 1.05rem; margin: 0 0 1.5rem 0; border-bottom: 1px solid var(--cg-borde); }
.cg-eyebrow { font-size: .72rem; letter-spacing: .12em; font-weight: 700; color: var(--cg-azul); text-transform: uppercase; }
.cg-titulo { font-size: 1.85rem; font-weight: 700; color: var(--cg-texto); line-height: 1.15; margin: .25rem 0 .3rem 0;
             letter-spacing: -.02em; }
.cg-sub { font-size: .97rem; color: var(--cg-gris); max-width: 46rem; }
.cg-hoy { display: inline-flex; align-items: center; gap: .4rem; font-size: .85rem; color: var(--cg-gris); background: #FFFFFF;
          border: 1px solid var(--cg-borde); border-radius: 8px; padding: .4rem .7rem; white-space: nowrap; box-shadow: var(--cg-sombra); }
.cg-hoy i { width: 7px; height: 7px; border-radius: 50%; background: #16A34A; display: inline-block; }
.cg-sec { margin: 1.6rem 0 .75rem 0; }
.cg-sec .t { font-size: 1.12rem; font-weight: 700; color: var(--cg-texto); letter-spacing: -.01em; }
.cg-sec .d { font-size: .9rem; color: var(--cg-gris); margin-top: .1rem; }
@media (max-width: 640px) { .cg-titulo { font-size: 1.55rem; } .cg-hoy { display: none; } .cg-header { margin-bottom: 1.1rem; } }

/* ---------- Pantalla de entrada ---------- */
.block-container:has(.st-key-login_marca) { max-width: 1120px; padding-top: 3.2rem; }
.st-key-login_marca { background: linear-gradient(160deg, #0B2545 0%, #13315C 100%); border-radius: 16px; padding: 2.2rem 2.2rem 2rem 2.2rem;
                      min-height: 34rem; justify-content: space-between; box-shadow: 0 10px 30px rgba(11, 37, 69, .18); }
.st-key-login_marca img { background: #FFFFFF; border-radius: 12px; padding: .7rem 1rem; }
.cg-lg-t { color: #FFFFFF; font-size: 1.9rem; font-weight: 700; line-height: 1.15; letter-spacing: -.02em; margin-top: 1.6rem; }
.cg-lg-s { color: #A9BCD6; font-size: 1rem; margin-top: .6rem; line-height: 1.5; }
.cg-lg-l { list-style: none; padding: 0; margin: 1.6rem 0 0 0; }
.cg-lg-l li { color: #E6EDF7; font-size: .97rem; padding: .45rem 0; display: flex; gap: .65rem; align-items: flex-start; margin: 0; }
.cg-lg-l li b { flex: none; width: 22px; height: 22px; border-radius: 50%; background: rgba(96, 165, 250, .18); color: #93C5FD;
                display: inline-flex; align-items: center; justify-content: center; font-size: .78rem; margin-top: .1rem; }
.cg-lg-pie { color: #7F97B8; font-size: .8rem; border-top: 1px solid #1E3A63; padding-top: 1rem; margin-top: 1.6rem; }
.cg-bien { font-size: 1.6rem; font-weight: 700; color: var(--cg-texto); letter-spacing: -.02em; margin-top: .4rem; }
.cg-bien-s { color: var(--cg-gris); font-size: .97rem; margin: .2rem 0 1rem 0; }
@media (max-width: 640px) {
  .st-key-login_marca { min-height: 0; padding: 1.3rem 1.3rem 1.1rem 1.3rem; border-radius: 14px; }
  .cg-lg-t { font-size: 1.3rem; margin-top: .8rem; } .cg-lg-s { font-size: .9rem; }
  .cg-lg-l, .cg-lg-pie { display: none; } .st-key-login_marca img { max-width: 130px !important; padding: .45rem .6rem; } }
.cg-lema { text-align: center; color: var(--cg-gris); font-size: 1rem; margin: -.2rem 0 1.2rem 0; }

/* ---------- Barra superior del coordinador (celular) ---------- */
.st-key-barra_coord { background: var(--cg-marino); border-radius: 14px; padding: .65rem .75rem; margin-bottom: .55rem;
                      justify-content: space-between; box-shadow: 0 4px 14px rgba(11, 37, 69, .16); }
.st-key-barra_coord img { border-radius: 9px; background: #FFFFFF; }
.cg-hola { font-size: 1rem; color: #FFFFFF; line-height: 1.2; }
.cg-hola small { display: block; color: #A9BCD6; font-size: .78rem; letter-spacing: .02em; }
.st-key-barra_coord button { background: #13315C !important; border: 1px solid #2B4A75 !important; color: #FFFFFF !important;
                             min-height: 2.5rem !important; box-shadow: none !important; padding: .3rem .75rem !important;
                             font-size: .9rem !important; white-space: nowrap; }
.st-key-barra_coord { flex-wrap: nowrap !important; }
.st-key-barra_coord > div:nth-child(2) { flex: 1 1 auto !important; min-width: 0; }
.st-key-barra_coord button * { color: #FFFFFF !important; }
.st-key-menu_coord { margin-bottom: 1.1rem; flex-wrap: nowrap !important; background: #FFFFFF; padding: .3rem;
                     border-radius: 12px; border: 1px solid var(--cg-borde); box-shadow: var(--cg-sombra); }
.st-key-menu_coord a { background: transparent; border-radius: 9px; min-height: 3.2rem;
                       justify-content: center; flex-direction: column; gap: .1rem; padding: .3rem .2rem; }
.st-key-menu_coord a span { font-size: .88rem !important; font-weight: 600; text-align: center; line-height: 1.1; color: var(--cg-gris); }
.st-key-menu_coord a[disabled] { background: var(--cg-claro); opacity: 1; cursor: default; }
.st-key-menu_coord a[disabled] * { color: var(--cg-azul2) !important; opacity: 1; font-weight: 700; }

/* ---------- Menú lateral ---------- */
[data-testid="stSidebar"] { border-right: 1px solid #0F2D52; }
[data-testid="stSidebarHeader"] { padding: 1.2rem 1rem .9rem 1rem; margin-bottom: .3rem; border-bottom: 1px solid #1A3760; }
[data-testid="stSidebarHeader"] img, [data-testid="stLogo"] { height: 3.4rem !important; max-width: 100% !important; border-radius: 8px; }
[data-testid="stSidebarNav"] { padding-top: .2rem; }
[data-testid="stNavSectionHeader"] { margin-top: 1.15rem; padding-left: .75rem; }
[data-testid="stNavSectionHeader"] p { font-size: .74rem !important; font-weight: 700 !important; color: #6F8AB0 !important;
    text-transform: uppercase; letter-spacing: .12em; }
[data-testid="stNavSectionHeader"] [data-testid="stIconMaterial"] { color: #6F8AB0 !important; }
[data-testid="stSidebarNavLink"] { min-height: 2.75rem; padding: .3rem .75rem; margin: .1rem 0; border-radius: 8px;
    transition: background .15s ease; }
[data-testid="stSidebarNavLink"] p { font-size: 1.06rem !important; font-weight: 500; color: #C9D6E8 !important; }
[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] { font-size: 1.35rem !important; color: #7F97B8 !important; }
[data-testid="stSidebarNavLink"]:hover { background: rgba(255, 255, 255, .05) !important; }
[data-testid="stSidebarNavLink"]:hover p { color: #FFFFFF !important; }
[data-testid="stSidebarNavLink"][aria-current="page"] { background: rgba(96, 165, 250, .16) !important; }
[data-testid="stSidebarNavLink"][aria-current="page"] p { color: #FFFFFF !important; font-weight: 600; }
[data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] { color: #93C5FD !important; }
[data-testid="stSidebarNavSeparator"] { display: none; }
[data-testid="stSidebar"] [data-testid="stExpander"] details { background: transparent; border-color: #1E3A63 !important;
    border-radius: 8px !important; box-shadow: none; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p { font-size: .97rem !important; font-weight: 500; color: #C9D6E8 !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: #7F97B8 !important; }
[data-testid="stSidebar"] div.stButton > button[kind="secondary"] { background: transparent; color: #C9D6E8; border-color: #1E3A63;
    box-shadow: none; font-weight: 500; justify-content: flex-start; }
[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover { background: rgba(255, 255, 255, .05); border-color: #2B4A75; }
[data-testid="stSidebar"] div.stButton > button[kind="secondary"] * { color: #C9D6E8; }
[data-testid="stSidebar"] div.stButton > button p { font-size: .97rem !important; }

/* ---------- Tarjeta de usuario (menú lateral) ---------- */
.cg-user { display: flex; align-items: center; gap: .7rem; padding: .75rem .8rem; border-radius: 10px;
           background: rgba(255, 255, 255, .04); border: 1px solid #1E3A63; margin: 1.1rem 0 .7rem 0; }
.cg-avatar { width: 40px; height: 40px; border-radius: 50%; background: var(--cg-azul); color: #FFFFFF; flex: none;
             display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: .95rem; letter-spacing: .02em; }
.cg-user .n { color: #FFFFFF; font-weight: 600; font-size: 1.02rem; line-height: 1.2; }
.cg-user .r { color: #8FA9CC; font-size: .84rem; margin-top: .1rem; }
.cg-pill { display: inline-block; margin-top: .2rem; padding: .05rem .5rem; border-radius: 999px;
           font-size: .8rem; font-weight: 600; background: var(--cg-claro); color: var(--cg-azul2); }
.cg-demo { font-size: .8rem; color: #C9D6E8; background: rgba(96, 165, 250, .08); border: 1px dashed rgba(96, 165, 250, .45);
           border-radius: 8px; padding: .5rem .7rem; margin: .5rem 0; }

/* ---------- Tarjetas de indicadores ---------- */
.cg-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: .85rem; margin: .2rem 0 1.5rem 0; }
.cg-kpi { background: #FFFFFF; border: 1px solid var(--cg-borde); border-radius: 12px; padding: 1rem 1.15rem;
          box-shadow: var(--cg-sombra); }
.cg-kpi .l { display: flex; align-items: center; gap: .45rem; font-size: .78rem; font-weight: 600; color: var(--cg-gris);
             text-transform: uppercase; letter-spacing: .07em; }
.cg-kpi .l::before { content: ""; width: 8px; height: 8px; border-radius: 2px; background: var(--tono, #2563EB); flex: none; }
.cg-kpi .v { font-size: 1.6rem; font-weight: 700; color: var(--cg-texto); margin-top: .35rem; white-space: nowrap; letter-spacing: -.02em; }
.cg-kpi .n { font-size: .83rem; color: var(--cg-gris); margin-top: .15rem; }

/* ---------- Pasos del formulario ---------- */
.cg-paso { display: flex; align-items: center; gap: .6rem; margin: 1.3rem 0 .5rem 0;
           font-size: 1.1rem; font-weight: 700; color: #0B1F3A; }
.cg-paso .num { width: 26px; height: 26px; border-radius: 50%; background: #0B2545; color: #fff; flex: none;
                display: flex; align-items: center; justify-content: center; font-size: .85rem; font-weight: 700; }
.cg-paso.listo .num { background: #15803D; }

/* ---------- Resumen del corte ---------- */
.cg-total { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 1rem 1.15rem; margin: .8rem 0 1rem 0;
            box-shadow: var(--cg-sombra); }
.cg-total .etq { font-size: .78rem; color: #5B6B82; font-weight: 600; text-transform: uppercase; letter-spacing: .08em; }
.cg-total .valor { font-size: 1.9rem; font-weight: 700; color: #0B1F3A; margin: .1rem 0 .2rem 0; }
.cg-total table { width: 100%; border-collapse: collapse; margin: .4rem 0 0 0; font-size: .9rem; border: none; }
.cg-total tr, .cg-total tr:nth-child(even) { background: transparent; border: none; }
.cg-total td { padding: .35rem 0; border: none; border-top: 1px solid #EEF2F7; color: #334155; background: transparent; }
.cg-total td.c { color: #5B6B82; text-align: center; white-space: nowrap; padding: 0 .5rem; }
.cg-total td.r { text-align: right; font-weight: 600; white-space: nowrap; }
.cg-total .neto { margin-top: .5rem; padding-top: .55rem; border-top: 1px solid #CBD5E1;
                  display: flex; justify-content: space-between; font-weight: 700; font-size: 1.05rem; color: #0B1F3A; }
.cg-total .neto span:last-child { color: #1D4ED8; }
.cg-total .menos { color: #B42318; }

/* ---------- Etiquetas de estado ---------- */
.cg-lista { display: flex; flex-direction: column; gap: .5rem; }
.cg-item { display: flex; align-items: center; justify-content: space-between; gap: .8rem; background: #fff;
           border: 1px solid #E2E8F0; border-radius: 10px; padding: .7rem .95rem; box-shadow: var(--cg-sombra); }
.cg-item .t { font-weight: 600; color: #0B1F3A; }
.cg-item .s { font-size: .82rem; color: #5B6B82; }
.cg-chip { padding: .2rem .6rem; border-radius: 999px; font-size: .78rem; font-weight: 600; white-space: nowrap; }
.cg-chip.rojo { background: #FDE8E8; color: #B42318; }
.cg-chip.ambar { background: #FEF3C7; color: #92400E; }
.cg-chip.gris { background: #EEF2F7; color: #475569; }
.cg-chip.verde { background: #DCFCE7; color: #15803D; }

/* ---------- Cuadrilla (registrar corte) ---------- */
.cg-of { display: flex; align-items: center; gap: .75rem; }
.cg-of .av { width: 42px; height: 42px; border-radius: 50%; flex: none; display: flex; align-items: center;
             justify-content: center; font-weight: 700; font-size: .88rem; background: #EAF1FE; color: #1D4ED8; }
.cg-of .av.ok { background: #DCFCE7; color: #15803D; }
.cg-of .nom { font-weight: 600; color: #0B1F3A; line-height: 1.2; font-size: 1.05rem; }
.cg-of .sub { font-size: .84rem; color: #5B6B82; }
.cg-of .der { margin-left: auto; text-align: right; white-space: nowrap; }
.cg-of .der .v { font-weight: 700; color: #0B1F3A; }
.cg-of .der .e { font-size: .76rem; font-weight: 600; color: #15803D; background: #DCFCE7; padding: .1rem .5rem;
                 border-radius: 999px; display: inline-block; margin-top: .15rem; }
.cg-of .der .f { font-size: .76rem; font-weight: 600; color: #92400E; background: #FEF3C7; padding: .15rem .55rem;
                 border-radius: 999px; }
.cg-avance { background: #0B2545; color: #FFFFFF; border-radius: 12px; padding: .8rem 1rem; margin: .3rem 0 .9rem 0; }
.cg-avance .fila { display: flex; justify-content: space-between; font-size: .92rem; color: #C9D6E8; }
.cg-avance .fila b { color: #FFFFFF; }
.cg-avance .barra { height: 7px; border-radius: 4px; background: #1E3A5F; margin-top: .5rem; overflow: hidden; }
.cg-avance .barra div { height: 7px; border-radius: 4px; background: #60A5FA; }
[class*="st-key-ofi_"] { padding: .85rem 1rem !important; }
[class*="st-key-ofi_"] div.stButton { flex: none; }
@media (max-width: 640px) {
  [class*="st-key-ofi_"] { flex-direction: column !important; align-items: stretch !important; gap: .7rem !important; }
  [class*="st-key-ofi_"] div.stButton, [class*="st-key-ofi_"] div.stButton > button { width: 100% !important; } }
.cg-fecha { font-size: 1.05rem; color: #0B1F3A; margin: .4rem 0 .3rem 0; }
.cg-dlg-nom { font-size: 1.4rem; font-weight: 700; color: #0B1F3A; line-height: 1.15; }
.cg-dlg-sub { font-size: .92rem; color: #5B6B82; margin-bottom: .6rem; }
.cg-preg { display: flex; align-items: center; gap: .6rem; font-size: 1.08rem; color: #0B1F3A;
           margin: 1.1rem 0 .45rem 0; flex-wrap: nowrap; line-height: 1.25; }
.cg-preg span { width: 28px; height: 28px; border-radius: 50%; background: #0B2545; color: #FFFFFF; display: flex;
                align-items: center; justify-content: center; font-size: .85rem; font-weight: 700; flex: none; }
.cg-preg small { font-weight: 400; font-size: .86rem; color: #5B6B82; display: block; }
.cg-preg .t { flex: 1; font-weight: 700; }

/* ---------- Colillas ---------- */
.cg-colillas { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: .8rem; }
.cg-colilla { background: #fff; border: 1px solid #E2E8F0; border-radius: 12px; padding: 1rem 1.1rem;
              box-shadow: var(--cg-sombra); }
.cg-colilla .cab { display: flex; align-items: center; gap: .6rem; margin-bottom: .5rem; }
.cg-colilla .fila { display: flex; justify-content: space-between; font-size: .88rem; padding: .28rem 0;
                    border-bottom: 1px solid #EEF2F7; }
.cg-colilla .fila span:first-child { color: #5B6B82; }
.cg-colilla .fila span:last-child { white-space: nowrap; padding-left: .6rem; }
.cg-colilla .neto { display: flex; justify-content: space-between; align-items: baseline; margin-top: .5rem;
                    padding-top: .45rem; border-top: 1px solid #CBD5E1; font-weight: 700; color: #0B1F3A; }
.cg-colilla .neto span:last-child { font-size: 1.2rem; color: #1D4ED8; }
.cg-colilla .nota { margin-top: .45rem; font-size: .82rem; color: #15803D; background: #F0FDF4; border-radius: 6px;
                    padding: .3rem .5rem; }
</style>
"""


def aplicar_estilo():
    st.markdown(ESTILO, unsafe_allow_html=True)


def _h(texto) -> str:
    return escape(str(texto))


# ---------------------------------------------------------------------------
# Componentes
# ---------------------------------------------------------------------------
SECCION_DE = {"Panel y pagos": "Consultar", "Historial de cortes": "Consultar", "Lo anotado": "Consultar",
              "Registrar corte": "Registrar", "Anotar cortes": "Registrar", "Anticipos": "Registrar",
              "Registrar anticipo": "Registrar", "Trabajadores": "Administrar", "Obras y precios": "Administrar",
              "Importar personal": "Administrar", "Usuarios": "Administrar"}


def encabezado(titulo: str, subtitulo: str = ""):
    """Encabezado de cada página: sección, título, descripción y la fecha de hoy a la derecha."""
    sub = f'<div class="cg-sub">{_h(subtitulo)}</div>' if subtitulo else ""
    seccion = SECCION_DE.get(titulo)
    ceja = f"Construgomez JLK · {seccion}" if seccion else "Construgomez JLK"
    hoy = texto_fecha_larga(date.today())
    st.markdown(f'<div class="cg-header"><div><div class="cg-eyebrow">{_h(ceja)}</div>'
                f'<div class="cg-titulo">{_h(titulo)}</div>{sub}</div>'
                f'<div class="cg-hoy"><i></i>{_h(hoy[:1].upper() + hoy[1:])}</div></div>', unsafe_allow_html=True)


def titulo_seccion(titulo: str, detalle: str = ""):
    """Título de una parte de la página (reemplaza los ### de markdown)."""
    det = f'<div class="d">{_h(detalle)}</div>' if detalle else ""
    st.markdown(f'<div class="cg-sec"><div class="t">{_h(titulo)}</div>{det}</div>', unsafe_allow_html=True)


def marca(lema: str = "Control de cortes de obra"):
    """Logo de la empresa centrado (pantalla de inicio)."""
    with st.container(horizontal_alignment="center", key="logo_inicio"):
        st.image("assets/logo_construgomez.png", width=210)
    st.markdown(f'<div class="cg-lema">{_h(lema)}</div>', unsafe_allow_html=True)


def marca_lateral():
    st.markdown('<div class="cg-side-brand"><div class="cg-logo sm">CG</div><div><div class="nombre">Construgomez JLK'
                '</div><div class="lema">Cortes de obra</div></div></div>', unsafe_allow_html=True)


def iniciales(nombre_completo: str) -> str:
    partes = [p for p in nombre_completo.replace("(demo)", "").split() if p[:1].isalpha()]
    return (partes[0][0] + (partes[-1][0] if len(partes) > 1 else "")).upper() if partes else "?"


def tarjeta_usuario(perfil: dict):
    nom = perfil["nombre"].replace(" (demo)", "")
    st.markdown(f'<div class="cg-user"><div class="cg-avatar">{_h(iniciales(nom))}</div><div>'
                f'<div class="n">{_h(nom)}</div><div class="r">{_h(ROL_TEXTO.get(perfil["rol"], perfil["rol"]))}'
                f'</div></div></div>', unsafe_allow_html=True)


def aviso_demo():
    st.markdown('<div class="cg-demo"><b>Modo de prueba</b> · los datos son inventados.</div>',
                unsafe_allow_html=True)


def kpis(items: list[tuple]):
    """items: (etiqueta, valor, nota, color)."""
    html = "".join(
        f'<div class="cg-kpi" style="--tono:{c}"><div class="l">{_h(l)}</div><div class="v">{_h(v)}</div>'
        f'<div class="n">{_h(n)}</div></div>' for l, v, n, c in items)
    st.markdown(f'<div class="cg-kpis">{html}</div>', unsafe_allow_html=True)


def paso(numero: int, texto: str, listo: bool = False):
    st.markdown(f'<div class="cg-paso{" listo" if listo else ""}"><span class="num">{"✓" if listo else numero}</span>'
                f'{_h(texto)}</div>', unsafe_allow_html=True)


def resumen_corte(filas: list[tuple], total: float, descuento: float = 0, ayudantes: list[tuple] | None = None,
                  periodo: str | None = None, otros: list[tuple] | None = None):
    """filas: (actividad, cantidad con unidad, subtotal). ayudantes: (nombre, valor que le paga el oficial).
    otros: (texto, valor) de los demás descuentos: salud, caspete y retenido (ahorro)."""
    cuerpo = "".join(f'<tr><td>{_h(a)}</td><td class="c">{_h(c)}</td><td class="r">{pesos(s)}</td></tr>'
                     for a, c, s in filas)
    resta = ""
    pagos = [(n, v) for n, v in (ayudantes or []) if v]
    otros = [(c, v) for c, v in (otros or []) if v]
    if pagos or descuento or otros:
        lineas = "".join(f'<tr><td>Para {_h(n)}</td><td class="r menos">− {pesos(v)}</td></tr>' for n, v in pagos)
        if descuento:
            lineas += f'<tr><td>Descuento de anticipo</td><td class="r menos">− {pesos(descuento)}</td></tr>'
        lineas += "".join(f'<tr><td>{_h(c)}</td><td class="r menos">− {pesos(v)}</td></tr>' for c, v in otros)
        oficial = total - descuento - sum(v for _, v in pagos) - sum(v for _, v in otros)
        resta = (f'<table>{lineas}</table>'
                 f'<div class="neto"><span>{"Le queda al oficial" if pagos else "Neto a pagar"}</span>'
                 f'<span>{pesos(oficial)}</span></div>')
    per = f'<div style="font-size:.85rem;color:#5B6B82;margin:-.2rem 0 .4rem">{_h(periodo)}</div>' if periodo else ""
    st.markdown(f'<div class="cg-total"><div class="etq">Valor del corte</div><div class="valor">{pesos(total)}</div>'
                f'{per}<table>{cuerpo}</table>{resta}</div>', unsafe_allow_html=True)


def texto_periodo(desde, hasta) -> str:
    """('2026-11-23', '2026-11-28') -> 'Del 23 al 28 de noviembre'."""
    d = date.fromisoformat(desde) if isinstance(desde, str) else desde
    h = date.fromisoformat(hasta) if isinstance(hasta, str) else hasta
    if d == h:
        return f"{h.day} de {MESES[h.month - 1]}"
    if d.month == h.month:
        return f"Del {d.day} al {h.day} de {MESES[h.month - 1]}"
    return f"Del {d.day} de {MESES[d.month - 1]} al {h.day} de {MESES[h.month - 1]}"


def lista_estado(items: list[tuple]):
    """items: (titulo, subtitulo, texto_chip, color_chip) con color en rojo|ambar|gris|verde."""
    html = "".join(f'<div class="cg-item"><div><div class="t">{_h(t)}</div><div class="s">{_h(s)}</div></div>'
                   f'<span class="cg-chip {c}">{_h(ch)}</span></div>' for t, s, ch, c in items)
    st.markdown(f'<div class="cg-lista">{html}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Formatos
# ---------------------------------------------------------------------------
def pesos(valor) -> str:
    """250000 -> '$ 250.000' (formato colombiano)."""
    try:
        v = float(valor or 0)
    except (TypeError, ValueError):
        v = 0.0
    signo = "-" if v < 0 else ""
    return f"{signo}$ {abs(v):,.0f}".replace(",", ".")


def nombre(t: dict) -> str:
    return f"{t['nombres']} {t['apellidos']}"


def cantidad(valor, unidad: str) -> str:
    v = float(valor)
    num = f"{v:,.0f}" if v == int(v) else f"{v:,.1f}"
    return num.replace(",", "X").replace(".", ",").replace("X", ".") + " " + UNIDAD_ABREV[unidad]


def inicio_quincena(f: date) -> date:
    return f.replace(day=1) if f.day <= 15 else f.replace(day=16)


def fin_quincena(f: date) -> date:
    if f.day <= 15:
        return f.replace(day=15)
    siguiente = (f.replace(day=28) + timedelta(days=4)).replace(day=1)
    return siguiente - timedelta(days=1)


def texto_quincena(inicio: date) -> str:
    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
             "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    fin = fin_quincena(inicio)
    return f"{inicio.day} al {fin.day} de {meses[inicio.month - 1]} de {inicio.year}"


def caja_total(etiqueta: str, valor, detalle: str = ""):
    """Caja simple de un valor (se conserva por compatibilidad)."""
    st.markdown(f'<div class="cg-total"><div class="etq">{_h(etiqueta)}</div><div class="valor">{pesos(valor)}</div>'
                f'<div class="cg-sub">{_h(detalle)}</div></div>', unsafe_allow_html=True)


def fila_oficial(nombre_oficial: str, subtitulo: str, valor: str | None, estado: str):
    """Tarjeta de un oficial en la cuadrilla. valor=None si no tiene corte ese día."""
    clase = " ok" if valor else ""
    der = (f'<div class="v">{_h(valor)}</div><div class="e">{_h(estado)}</div>' if valor
           else f'<div class="f">{_h(estado)}</div>')
    st.markdown(f'<div class="cg-of"><div class="av{clase}">{_h(iniciales(nombre_oficial))}</div>'
                f'<div><div class="nom">{_h(nombre_oficial)}</div><div class="sub">{_h(subtitulo)}</div></div>'
                f'<div class="der">{der}</div></div>', unsafe_allow_html=True)


def colillas_html(colillas: list[dict]) -> str:
    """colillas: [{oficial, obra, filas: [(texto, valor)], restas: [(texto, valor)], neto}] -> HTML."""
    partes = []
    for c in colillas:
        filas = "".join(f'<div class="fila"><span>{_h(t)}</span><span>{pesos(v)}</span></div>' for t, v in c["filas"])
        filas += "".join(f'<div class="fila"><span>{_h(t)}</span><span style="color:#B42318">− {pesos(v)}</span></div>'
                         for t, v in c.get("restas", []) if v)
        partes.append(
            f'<div class="cg-colilla"><div class="cab"><div class="cg-avatar">{_h(iniciales(c["oficial"]))}</div>'
            f'<div><div style="font-weight:700">{_h(c["oficial"])}</div>'
            f'<div style="font-size:.82rem;color:#5B6B82">{_h(c["obra"])}</div></div></div>{filas}'
            f'<div class="neto"><span>{_h(c.get("titulo_neto", "Neto"))}</span><span>{pesos(c["neto"])}</span></div>'
            + (f'<div class="nota">{_h(c["nota"])}</div>' if c.get("nota") else "") + '</div>')
    return f'<div class="cg-colillas">{"".join(partes)}</div>'


DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


DIAS_LARGOS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def texto_fecha_larga(f: date) -> str:
    """date(2026,12,2) -> 'miércoles 2 de diciembre'."""
    return f"{DIAS_LARGOS[f.weekday()]} {f.day} de {MESES[f.month - 1]}"


def texto_dia(f: date) -> str:
    return f"{DIAS[f.weekday()]} {f.day}"


# ---------------- Números como se escriben en Colombia ----------------
# En Colombia el punto separa los miles (3.200) y la coma los decimales (32,5). Las casillas
# numéricas del navegador lo entienden al revés (3.200 -> 3,2 y 32,5 -> 325), por eso los valores
# en plata y las cantidades se escriben en casillas de texto y se leen con estas funciones.

def leer_pesos(texto) -> float | None:
    """'3.200', '$ 3.200', '3200', '3,200' -> 3200.0. Vacío o sin números -> None.
    Los centavos se ignoran: '15.000,00' y '15.000,50' -> 15000.0 (antes daban 1.500.000)."""
    t = str(texto or "").strip()
    t = re.sub(r"[,.]\d{1,2}$", "", t)  # quita ",00", ",5" o ".50" del final (centavos)
    digitos = re.sub(r"[^0-9]", "", t)
    return float(int(digitos)) if digitos else None


def leer_cantidad(texto) -> float | None:
    """'32,5' y '32.5' -> 32.5 ; '1.250,5' -> 1250.5 ; '18' -> 18.0. Texto sin número -> None."""
    t = re.sub(r"[^0-9,.]", "", str(texto or ""))
    if not t:
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".", 1).replace(",", "")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def _casilla(label: str, key: str, **kw) -> str:
    """Casilla de texto con un botón de guardar al lado: en el celular no hace falta tocar Enter;
    al tocar el botón la casilla se confirma y la app hace la cuenta."""
    with st.container(horizontal=True, vertical_alignment="bottom", gap="small", key=f"fila_{key}"):
        texto = st.text_input(label, key=key, **kw)
        st.button("", key=f"g_{key}", icon=":material/save:", help="Guardar lo que escribiste", type="secondary")
    return texto


def campo_texto(label: str, key: str, **kw) -> str:
    """Casilla de texto (con botón de guardar)."""
    return _casilla(label, f"txt_{key}", **kw)


def campo_pesos(label: str, key: str, placeholder: str = "Ejemplo: 100.000", ayuda: bool = True,
                **kw) -> float | None:
    """Casilla para escribir plata (abre el teclado de números en el celular). Muestra cómo la entendió."""
    texto = _casilla(label, f"pesos_{key}", placeholder=placeholder, type="phone", autocomplete="off", **kw)
    valor = leer_pesos(texto)
    if ayuda and texto and valor is not None:
        st.caption(f"= **{pesos(valor)}**")
    elif texto and valor is None:
        st.caption(":red[Escribe solo números, por ejemplo 100.000]")
    return valor


def campo_cantidad(label: str, key: str, unidad: str, **kw) -> float | None:
    """Casilla para escribir una cantidad (acepta 32,5 o 32.5). Muestra cómo la entendió."""
    texto = _casilla(label, f"num_{key}", placeholder="Ejemplo: 32,5" if unidad != "und" else "Ejemplo: 40",
                     type="phone", autocomplete="off", **kw)
    valor = leer_cantidad(texto)
    if texto and valor is None:
        st.caption(":red[Escribe solo números, por ejemplo 32,5]")
    return valor
