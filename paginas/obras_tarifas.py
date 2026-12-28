from datetime import date

import pandas as pd
import streamlit as st

from lib import db
from lib.formularios import precios_obra
from lib.ui import titulo_seccion, UNIDAD_CORTA, UNIDADES, encabezado, leer_pesos, nombre, pesos

st.set_page_config(layout="wide")
encabezado("Obras y precios", "Obras activas, precio de cada actividad por obra y precios especiales.")

if msg := st.session_state.pop("obra_ok", None):
    st.success(msg, icon=":material/check_circle:")

try:
    obras = db.obras(solo_activas=False)
    actividades = db.actividades()
    trabajadores = db.trabajadores()
except db.ErrorApp as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.stop()

tab_obras, tab_precios, tab_act = st.tabs(["Obras", "Precios por obra", "Actividades"], key="tabs_obras")

# --- Obras ---------------------------------------------------------------------
with tab_obras:
    if obras:
        st.dataframe(pd.DataFrame([{
            "Obra": o["nombre"], "Municipio": o["municipio"], "Contrato": o["tipo_contrato"],
            "Trabajadores activos": sum(1 for t in trabajadores if t.get("obra_id") == o["id"]),
            "Estado": "Activa" if o["activa"] else "Terminada",
        } for o in obras]), hide_index=True, width="stretch")

    with st.expander("Nueva obra", expanded=not obras, icon=":material/add_business:"):
        with st.form("nueva_obra"):
            nom = st.text_input("Nombre de la obra *")
            mun = st.text_input("Municipio *")
            tipo = st.radio("Tipo de contrato *", ["VIS", "No VIS"], horizontal=True)
            if st.form_submit_button("Crear obra", type="primary", width="stretch"):
                if nom.strip() and mun.strip():
                    try:
                        db.crear_obra({"nombre": nom.strip(), "municipio": mun.strip(), "tipo_contrato": tipo})
                        st.session_state.obra_ok = f"Obra {nom} creada. Ahora carga sus precios."
                        st.rerun()
                    except db.ErrorApp as e:
                        st.error(f"No se guardó: {e}")
                else:
                    st.error("Escribe el nombre y el municipio.")

    if obras:
        with st.expander("Editar una obra", icon=":material/edit:"):
            o = st.selectbox("Obra", obras, format_func=lambda o: o["nombre"], key="obra_editar")
            with st.form(f"editar_obra_{o['id']}"):
                e_nom = st.text_input("Nombre", o["nombre"])
                e_mun = st.text_input("Municipio", o["municipio"])
                e_tipo = st.radio("Tipo de contrato", ["VIS", "No VIS"], horizontal=True,
                                  index=["VIS", "No VIS"].index(o["tipo_contrato"]))
                e_act = st.checkbox("Obra activa", value=o["activa"],
                                    help="Las obras terminadas no aparecen al registrar cortes.")
                if st.form_submit_button("Guardar cambios", icon=":material/save:", type="primary", width="stretch"):
                    if e_nom.strip() and e_mun.strip():
                        try:
                            db.actualizar_obra(o["id"], {"nombre": e_nom.strip(), "municipio": e_mun.strip(),
                                                         "tipo_contrato": e_tipo, "activa": e_act})
                            st.session_state.obra_ok = f"Obra {e_nom.strip()} actualizada."
                            st.rerun()
                        except db.ErrorApp as e:
                            st.error(f"No se guardó: {e}")
                    else:
                        st.error("El nombre y el municipio no pueden quedar vacíos.")

# --- Precios -------------------------------------------------------------------
with tab_precios:
    if not obras:
        st.info("Primero crea una obra.")
    else:
        obra = st.selectbox("Obra", obras, format_func=lambda o: f"{o['nombre']} ({o['tipo_contrato']})", key="obra_precio")
        acts = {a["id"]: a for a in actividades}
        trab = {t["id"]: t for t in db.trabajadores(solo_activos=False)}
        tarifas = db.tarifas_de_obra(obra["id"])

        vigentes = db.tarifas_vigentes(obra["id"], None, date.today())
        titulo_seccion("Precios de la obra")
        if not vigentes:
            st.warning("Esta obra no tiene precios. Los coordinadores no podrán registrar cortes hasta cargarlos.")
        st.caption("Escribe el precio de las actividades que quieras cargar o cambiar y dale **Guardar precios**. "
                   "Los precios anteriores se conservan para los cortes viejos.")
        precios_obra(obra, "precios", "obra_ok")

        titulo_seccion("Precio especial para un trabajador")
        st.caption("Úsalo solo cuando a un oficial se le paga un precio distinto al de la obra.")
        with st.form("nueva_tarifa"):
            act = st.selectbox("Actividad", actividades,
                               format_func=lambda a: f"{a['nombre']} (por {UNIDAD_CORTA[a['unidad']]})")
            valor = leer_pesos(st.text_input("Precio", placeholder="Ej: 3.200", type="phone", autocomplete="off")) or 0.0
            desde = st.date_input("Aplica desde", value=date.today(), format="DD/MM/YYYY")
            SIN = {"id": None, "nombres": "Todos los", "apellidos": "trabajadores (precio de la obra)"}
            quien = st.selectbox("¿Para quién?", db.oficiales(obra_id=obra["id"]) + [SIN],
                                 format_func=nombre,
                                 help="Normalmente un oficial de esta obra.")
            if st.form_submit_button("Guardar precio", type="primary", width="stretch"):
                if valor <= 0:
                    st.error("Escribe un precio mayor que cero.")
                else:
                    try:
                        db.crear_tarifa({"obra_id": obra["id"], "actividad_id": act["id"], "valor_unitario": valor,
                                         "vigente_desde": desde.isoformat(), "trabajador_id": quien["id"]})
                        st.session_state.obra_ok = f"Precio de {act['nombre']} guardado: {pesos(valor)}."
                        st.rerun()
                    except db.ErrorApp as e:
                        st.error("Ya hay un precio para esa actividad con esa fecha." if "duplicate" in str(e)
                                 else f"No se guardó: {e}")

# --- Actividades ----------------------------------------------------------------
with tab_act:
    st.dataframe(pd.DataFrame([{"Actividad": a["nombre"], "Unidad": UNIDADES[a["unidad"]]} for a in actividades]),
                 hide_index=True, width="stretch")
    with st.form("nueva_act"):
        st.markdown("**Nueva actividad**")
        nom = st.text_input("Nombre")
        uni = st.radio("Unidad", list(UNIDADES), format_func=UNIDADES.get, horizontal=True)
        if st.form_submit_button("Crear actividad", width="stretch"):
            if not nom.strip():
                st.error("Escribe el nombre de la actividad.")
            else:
                try:
                    db.crear_actividad(nom.strip(), uni)
                    st.session_state.obra_ok = f"Actividad {nom} creada."
                    st.rerun()
                except db.ErrorApp as e:
                    st.error(f"No se guardó: {e}")
