from datetime import date

import pandas as pd
import streamlit as st

from lib import db
from lib.ui import encabezado, kpis, nombre

st.set_page_config(layout="wide")
encabezado("Trabajadores", "Hoja de vida, obra, forma de pago y curso de alturas de cada trabajador.")

CARGOS_BASE = ["Oficial", "Ayudante", "Anclador", "Cortador", "Encargado", "SST", "Patio", "Otro"]
FORMAS = {"corte": "Por corte", "jornal": "Por día / salario"}

try:
    todos = db.trabajadores(solo_activos=False)
    obras = db.obras(solo_activas=False)
except db.ErrorApp as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.stop()

CARGOS = CARGOS_BASE + sorted({t["cargo"] for t in todos} - set(CARGOS_BASE))
SIN_OBRA = {"id": None, "nombre": "Sin obra asignada"}


def _f(valor):
    return date.fromisoformat(valor) if valor else None


DESDE_1980 = date(1980, 1, 1)  # sin esto Streamlit solo deja elegir fechas de los últimos 10 años


def formulario(t: dict | None, clave: str):
    t = t or {}
    with st.form(clave):
        c1, c2 = st.columns(2)
        nombres = c1.text_input("Nombres *", t.get("nombres", ""))
        apellidos = c2.text_input("Apellidos *", t.get("apellidos", ""))
        cedula = c1.text_input("Cédula *", t.get("cedula", ""))
        cargo_actual = t.get("cargo", "Oficial")
        cargo = c2.selectbox("Cargo *", CARGOS, index=CARGOS.index(cargo_actual) if cargo_actual in CARGOS else 0)
        opciones_obra = [SIN_OBRA] + obras
        idx_obra = next((i for i, o in enumerate(opciones_obra) if o["id"] == t.get("obra_id")), 0)
        obra = c1.selectbox("Obra", opciones_obra, index=idx_obra, format_func=lambda o: o["nombre"])
        forma = c2.radio("Forma de pago *", list(FORMAS), format_func=FORMAS.get, horizontal=True,
                         index=list(FORMAS).index(t.get("forma_pago", "corte")))
        telefono = c1.text_input("Teléfono", t.get("telefono") or "")
        direccion = c2.text_input("Dirección", t.get("direccion") or "")
        ingreso = c1.date_input("Fecha de ingreso", value=_f(t.get("fecha_ingreso")), format="DD/MM/YYYY",
                                min_value=DESDE_1980, max_value=date(date.today().year + 1, 12, 31))
        retiro = c2.date_input("Fecha de retiro", value=_f(t.get("fecha_retiro")), format="DD/MM/YYYY",
                               min_value=DESDE_1980, max_value=date(date.today().year + 1, 12, 31))
        st.markdown("**Contacto de emergencia**")
        c3, c4 = st.columns(2)
        ce_nombre = c3.text_input("Nombre", t.get("contacto_emergencia_nombre") or "")
        ce_tel = c4.text_input("Teléfono ", t.get("contacto_emergencia_tel") or "")
        st.markdown("**Seguridad social y alturas**")
        c5, c6, c7 = st.columns(3)
        eps = c5.text_input("EPS", t.get("eps") or "")
        arl = c6.text_input("ARL", t.get("arl") or "")
        pension = c7.text_input("Fondo de pensión", t.get("fondo_pension") or "")
        alturas = st.date_input("Vencimiento del curso de alturas", value=_f(t.get("curso_alturas_vence")),
                                format="DD/MM/YYYY")
        obs = st.text_input("Observaciones", t.get("observaciones") or "")
        activo = st.checkbox("Activo (trabaja actualmente en la empresa)", value=t.get("activo", True))
        ok = st.form_submit_button("Guardar", icon=":material/save:", type="primary", width="stretch")
    if not ok:
        return None
    if not (nombres.strip() and apellidos.strip() and cedula.strip()):
        st.error("Nombres, apellidos y cédula son obligatorios.")
        return None
    if ingreso and retiro and retiro < ingreso:
        st.error("La fecha de retiro no puede ser anterior a la fecha de ingreso.")
        return None
    if retiro and retiro <= date.today() and activo:
        activo = False  # ya se retiró: no debe aparecer al registrar cortes
        st.session_state.trab_aviso = (f"{nombres.strip()} quedó como **retirado** porque tiene fecha de retiro. "
                                       "Si volvió a trabajar, borra la fecha de retiro y márcalo como activo.")
    return {
        "nombres": nombres.strip(), "apellidos": apellidos.strip(), "cedula": cedula.strip(),
        "cargo": cargo, "forma_pago": forma, "obra_id": obra["id"], "telefono": telefono or None,
        "direccion": direccion or None, "fecha_ingreso": ingreso.isoformat() if ingreso else None,
        "fecha_retiro": retiro.isoformat() if retiro else None,
        "contacto_emergencia_nombre": ce_nombre or None, "contacto_emergencia_tel": ce_tel or None,
        "eps": eps or None, "arl": arl or None, "fondo_pension": pension or None,
        "curso_alturas_vence": alturas.isoformat() if alturas else None,
        "observaciones": obs or None, "activo": activo,
    }


if msg := st.session_state.pop("trab_ok", None):
    st.success(msg, icon=":material/check_circle:")
if aviso := st.session_state.pop("trab_aviso", None):
    st.info(aviso, icon=":material/info:")

if not todos:
    st.info("Todavía no hay trabajadores. Cárgalos desde **Importar personal** o créalos uno por uno en "
            "**Nuevo trabajador**.", icon=":material/upload_file:")

tab_lista, tab_nuevo, tab_editar = st.tabs(["Lista", "Nuevo trabajador", "Editar"], key="tabs_trab")

with tab_lista:
    c1, c2, c3 = st.columns([2, 2, 3])
    filtro_obra = c1.selectbox("Obra", [None, SIN_OBRA] + obras,
                               format_func=lambda o: "Todas" if o is None else o["nombre"])
    estado = c2.selectbox("Estado", ["Activos", "Retirados", "Todos"])
    buscar = c3.text_input("Buscar por nombre o cédula")
    lista = [t for t in todos
             if (filtro_obra is None or t.get("obra_id") == filtro_obra["id"])
             and (estado == "Todos" or t["activo"] == (estado == "Activos"))
             and buscar.lower() in f"{nombre(t)} {t['cedula']}".lower()]
    por_cargo = pd.Series([t["cargo"] for t in lista]).value_counts()
    kpis([
        ("Trabajadores", str(len(lista)), f"{estado.lower()} · {'todas las obras' if filtro_obra is None else filtro_obra['nombre']}", "#0B1F3A"),
        ("Oficiales", str(int(por_cargo.get("Oficial", 0))), "pagados por corte", "#2563EB"),
        ("Ayudantes", str(int(por_cargo.get("Ayudante", 0))), "trabajan con un oficial", "#F59E0B"),
        ("Otros cargos", str(int(len(lista) - por_cargo.get("Oficial", 0) - por_cargo.get("Ayudante", 0))),
         "anclador, SST, encargado…", "#15803D"),
    ])
    if lista:
        st.dataframe(pd.DataFrame([{
            "Nombre": nombre(t), "Cédula": t["cedula"], "Cargo": t["cargo"], "Obra": t.get("obra_nombre") or "—",
            "Pago": FORMAS[t["forma_pago"]], "Teléfono": t["telefono"] or "—", "EPS": t.get("eps") or "—",
            "Ingreso": pd.to_datetime(t["fecha_ingreso"]).strftime("%d/%m/%Y") if t.get("fecha_ingreso") else "—",
            "Estado": "Activo" if t["activo"] else (
                f"Retirado {pd.to_datetime(t['fecha_retiro']).strftime('%d/%m/%Y')}" if t.get("fecha_retiro") else "Retirado"),
            "Observaciones": t.get("observaciones") or "",
        } for t in lista]), hide_index=True, width="stretch")

with tab_nuevo:
    nuevo = formulario(None, "nuevo_trab")
    if nuevo:
        try:
            db.crear_trabajador(nuevo)
            st.session_state.trab_ok = f"{nuevo['nombres']} {nuevo['apellidos']} quedó registrado."
            st.rerun()
        except db.ErrorApp as e:
            st.error("Ya existe un trabajador con esa cédula." if "duplicate" in str(e) else f"No se guardó: {e}")

with tab_editar:
    t = st.selectbox("Trabajador a editar", todos, format_func=lambda t: f"{nombre(t)} · {t['cedula']}",
                     index=None, placeholder="Busca por nombre…")
    if t:
        cambios = formulario(t, f"editar_{t['id']}")
        if cambios:
            try:
                db.actualizar_trabajador(t["id"], cambios)
                st.session_state.trab_ok = "Cambios guardados."
                st.rerun()
            except db.ErrorApp as e:
                st.error("Ya existe otro trabajador con esa cédula." if "duplicate" in str(e) else f"No se guardó: {e}")
