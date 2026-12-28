from datetime import date

import pandas as pd
import streamlit as st

from lib import db
from lib.ui import ROL_TEXTO, encabezado

st.set_page_config(layout="wide")
encabezado("Usuarios", "Cuentas de las personas que entran a la app, su rol y la copia de seguridad.")

if msg := st.session_state.pop("usu_ok", None):
    st.success(msg, icon=":material/check_circle:")

try:
    lista = db.usuarios()
except db.ErrorApp as e:
    st.error(str(e))
    st.stop()

st.dataframe(pd.DataFrame([{"Nombre": u["nombre"], "Correo": u.get("correo", "—"),
                            "Rol": ROL_TEXTO.get(u["rol"], u["rol"]),
                            "Estado": "Activo" if u.get("activo", True) else "Desactivado"} for u in lista]),
             hide_index=True, width="stretch")

tab_nuevo, tab_clave, tab_estado, tab_copia = st.tabs(
    ["Nuevo usuario", "Cambiar contraseña", "Activar o desactivar", "Copia de seguridad"], key="tabs_usu")
with tab_nuevo:
    with st.form("nuevo_usuario", clear_on_submit=True):
        nombre = st.text_input("Nombre completo")
        correo = st.text_input("Correo (con este entra a la app)")
        rol = st.radio("Rol", ["coordinador", "secretaria", "gerente"], format_func=ROL_TEXTO.get, horizontal=True)
        clave = st.text_input("Contraseña inicial (mínimo 8 caracteres)", type="password")
        crear = st.form_submit_button("Crear usuario", icon=":material/person_add:", type="primary", width="stretch")
    if crear:
        try:
            db.crear_usuario(nombre, correo, clave, rol)
            st.session_state.usu_ok = (f"Usuario de {nombre} creado. Entrégale su correo y su contraseña; "
                                       "puede cambiarla en el menú, en «Cambiar mi contraseña».")
            st.rerun()
        except db.ErrorApp as e:
            st.error("Ya existe un usuario con ese correo." if "duplicate" in str(e) else str(e))

with tab_clave:
    with st.form("cambiar_clave", clear_on_submit=True):
        u = st.selectbox("Usuario", lista, format_func=lambda u: f"{u['nombre']} · {ROL_TEXTO.get(u['rol'])}")
        nueva = st.text_input("Nueva contraseña (mínimo 8 caracteres)", type="password")
        cambiar = st.form_submit_button("Cambiar contraseña", icon=":material/key:", width="stretch")
    if cambiar and u:
        try:
            db.cambiar_clave(u["id"], nueva)
            st.session_state.usu_ok = f"Contraseña de {u['nombre']} actualizada."
            st.rerun()
        except db.ErrorApp as e:
            st.error(str(e))

with tab_estado:
    st.caption("Cuando alguien sale de la empresa, desactiva su usuario: ya no podrá entrar, "
               "pero los cortes que registró se conservan.")
    yo = db.perfil_actual()["id"]
    otros = [u for u in lista if u["id"] != yo]
    if not otros:
        st.info("Por ahora eres el único usuario.")
    else:
        u2 = st.selectbox("Usuario", otros, key="usu_estado",
                          format_func=lambda u: f"{u['nombre']} · {ROL_TEXTO.get(u['rol'])} · "
                                                f"{'Activo' if u.get('activo', True) else 'Desactivado'}")
        activo = u2.get("activo", True)
        if st.button("Desactivar usuario" if activo else "Activar usuario",
                     icon=":material/person_off:" if activo else ":material/person_check:",
                     type="primary" if activo else "secondary", width="stretch"):
            try:
                db.cambiar_estado_usuario(u2["id"], not activo)
                st.session_state.usu_ok = (f"Usuario de {u2['nombre']} {'desactivado' if activo else 'activado'}.")
                st.rerun()
            except db.ErrorApp as e:
                st.error(str(e))

with tab_copia:
    st.markdown("La app guarda sola una copia de la base de datos **cada día** en la carpeta "
                "`datos/respaldos` (se conservan las últimas 30).")
    st.markdown("Esas copias están en el mismo computador: si se daña o se pierde, se pierden también. "
                "Por eso, **una vez por semana** descarga una copia y guárdala en una **memoria USB**.")
    st.caption("El archivo tiene los datos personales de los trabajadores: no lo subas a internet ni lo "
               "envíes por WhatsApp o correo.")
    try:
        datos = db.copia_de_seguridad()
        st.download_button("Descargar copia de seguridad", datos, icon=":material/download:",
                           file_name=f"construgomez_copia_{date.today().isoformat()}.db",
                           mime="application/octet-stream", type="primary", width="stretch", on_click="ignore")
        st.caption("Para recuperar una copia: cierra la app, cambia el nombre del archivo a **construgomez.db** "
                   "y ponlo en la carpeta **datos** (reemplazando el que está).")
    except db.ErrorApp as e:
        st.info(str(e))
