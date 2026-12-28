from io import BytesIO

import pandas as pd
import streamlit as st

from lib import db
from lib.importar import _norm, leer_base_general, leer_relacion_obra, preparar_trabajadores, titulo
from lib.ui import encabezado, kpis, paso

st.set_page_config(layout="wide")
encabezado("Importar personal", "Carga la relación de personal de una obra desde el Excel de novedades.")

if msg := st.session_state.pop("import_ok", None):
    st.success(msg, icon=":material/check_circle:")
    st.toast(msg, icon=":material/check_circle:")


@st.cache_data(show_spinner="Leyendo la relación de personal…")
def _relacion(datos: bytes):
    return leer_relacion_obra(BytesIO(datos))


@st.cache_data(show_spinner="Leyendo la base general…")
def _base(datos: bytes):
    return leer_base_general(BytesIO(datos))


# --- 1. Archivos --------------------------------------------------------------------
paso(1, "Sube los archivos")
st.caption("La relación de personal es la hoja de novedades de la obra (cédula, nombre, apellidos, cargo, "
           "ingreso, retiro). La base general es opcional: con ella se completan teléfono, dirección, EPS y pensión.")
arch_rel = st.file_uploader("Relación de personal de la obra (.xlsx)", type=["xlsx"], key="rel")
arch_base = st.file_uploader("Base de datos general de empleados (.xlsx, opcional)", type=["xlsx"], key="base")

if not arch_rel:
    st.info("Sube la relación de personal para continuar.", icon=":material/upload_file:")
    st.stop()

try:
    relacion = _relacion(arch_rel.getvalue())
    base = _base(arch_base.getvalue()) if arch_base else None
except ValueError as e:
    st.error(str(e))
    st.stop()
except Exception as e:  # archivo dañado o con otro formato
    st.error(f"No pude leer el archivo: {e}")
    st.stop()

trabajadores, avisos = preparar_trabajadores(relacion, base)
if not trabajadores:
    st.warning("El archivo no tiene trabajadores con cédula.")
    st.stop()

activos = sum(t["activo"] for t in trabajadores)
kpis([
    ("Trabajadores en el archivo", str(len(trabajadores)), f"hoja(s): {', '.join(relacion['hojas'])}", "#0B1F3A"),
    ("Activos", str(activos), f"{len(trabajadores) - activos} con fecha de retiro", "#15803D"),
    ("Datos completados", str(sum(1 for t in trabajadores if t["telefono"])) if base else "—",
     "con la base general" if base else "sin base general", "#2563EB"),
])
if relacion["responsable"] or relacion["mes"]:
    st.caption(f"Reporte de {titulo(relacion['mes'] or '')} · responsable: {titulo(relacion['responsable'] or '—')}")
if avisos:
    with st.expander(f"{len(avisos)} aviso(s) para revisar", icon=":material/warning:"):
        for a in avisos:
            st.markdown(f"- {a}")

# --- 2. Obra -------------------------------------------------------------------------
paso(2, "¿A qué obra pertenecen?")
obras = db.obras(solo_activas=False)
nombre_archivo = titulo(relacion["obra"]) if relacion["obra"] else ""
NUEVA = {"id": "__nueva__", "nombre": f"+ Crear obra nueva{': ' + nombre_archivo if nombre_archivo else ''}"}
coincide = [o for o in obras if nombre_archivo and _norm(o["nombre"]) == _norm(nombre_archivo)]  # sin tildes
opciones = coincide + [o for o in obras if o not in coincide] + [NUEVA]
obra = st.selectbox("Obra", opciones, index=0 if coincide or not obras else len(opciones) - 1,
                    format_func=lambda o: o["nombre"])
nueva = None
if obra["id"] == "__nueva__":
    c1, c2, c3 = st.columns([3, 2, 2])
    nueva = {
        "nombre": c1.text_input("Nombre de la obra", value=nombre_archivo),
        "municipio": c2.text_input("Municipio"),
        "tipo_contrato": c3.radio("Contrato", ["VIS", "No VIS"], horizontal=True),
    }

# --- 3. Revisar y guardar ------------------------------------------------------------
paso(3, "Revisa y guarda")
existentes = {t["cedula"]: t for t in db.trabajadores(solo_activos=False)}
st.dataframe(pd.DataFrame([{
    "Nombre": f"{t['nombres']} {t['apellidos']}", "Cédula": t["cedula"], "Cargo": t["cargo"],
    "Pago": "Por corte" if t["forma_pago"] == "corte" else "Por día",
    "Estado": "Activo" if t["activo"] else f"Retirado {pd.to_datetime(t['fecha_retiro']).strftime('%d/%m')}"
    if t["fecha_retiro"] else "Retirado",
    "En la app": "Se actualiza" if t["cedula"] in existentes else "Nuevo",
} for t in trabajadores]), hide_index=True, width="stretch", height=320)

nuevos = sum(1 for t in trabajadores if t["cedula"] not in existentes)
if obra["id"] != "__nueva__":
    fuera = [t for t in existentes.values() if t.get("obra_id") == obra["id"] and t["activo"]
             and t["cedula"] not in {x["cedula"] for x in trabajadores}]
    if fuera:
        st.warning(f"{len(fuera)} trabajador(es) activos de esta obra no aparecen en el archivo. No se cambian; "
                   "revísalos en **Trabajadores** por si salieron o se trasladaron.")

st.caption(f"Se crearán {nuevos} trabajador(es) y se actualizarán {len(trabajadores) - nuevos}. "
           "Los datos que ya están en la app y no vienen en el archivo se conservan.")
falta = nueva is not None and not (nueva["nombre"].strip() and nueva["municipio"].strip())
if st.button(f"Importar {len(trabajadores)} trabajadores", icon=":material/upload:", type="primary",
             width="stretch", disabled=falta):
    try:
        obra_id = obra["id"]
        if nueva:
            obra_id = db.crear_obra({k: v.strip() if isinstance(v, str) else v for k, v in nueva.items()})
        r = db.importar_trabajadores(trabajadores, obra_id)
        st.session_state.import_ok = (f"Listo: {r['nuevos']} trabajador(es) nuevo(s) y {r['actualizados']} "
                                      "actualizado(s). Ya aparecen en Trabajadores y en Registrar corte.")
        st.rerun()
    except db.ErrorApp as e:
        st.error(f"No se pudo importar: {e}")
if falta:
    st.caption("Escribe el nombre y el municipio de la obra nueva para poder importar.")
