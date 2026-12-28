"""Formularios que se usan en más de una página."""
from datetime import date

import streamlit as st

from lib import db
from lib.ui import UNIDAD_CORTA, leer_pesos, pesos


def precios_obra(obra: dict, clave: str, mensaje_ok: str, solo_sin_precio: bool = False) -> None:
    """Tabla para cargar o cambiar de una vez los precios de las actividades de una obra.

    - obra: la obra a la que se le cargan los precios.
    - clave: prefijo único para los widgets (cambia según la página).
    - mensaje_ok: nombre de la variable de session_state donde se deja el mensaje de éxito.
    - solo_sin_precio: si es True, solo muestra las actividades que todavía no tienen precio.
    """
    actividades = db.actividades()
    acts = {a["id"]: a for a in actividades}
    vigentes = db.tarifas_vigentes(obra["id"], None, date.today())
    primera_vez = not db.tarifas_de_obra(obra["id"])
    filas = [a for a in actividades if not (solo_sin_precio and a["id"] in vigentes)]
    # Versión del formulario: cambia después de guardar para que las casillas queden vacías
    v = st.session_state.setdefault(f"{clave}_v_{obra['id']}", 0)
    if aviso := st.session_state.pop(f"{clave}_aviso_{obra['id']}", None):
        st.error(aviso)

    with st.form(f"{clave}_{obra['id']}", border=True):
        h1, h2, h3 = st.columns([5, 3, 3])
        h1.markdown("**Actividad**")
        h2.markdown("**Precio vigente**")
        h3.markdown("**Nuevo precio**")
        nuevos = {}
        for a in filas:
            c1, c2, c3 = st.columns([5, 3, 3], vertical_alignment="center")
            c1.markdown(f"{a['nombre']}  \n<span style='color:#5B6B82;font-size:.85rem'>por "
                        f"{UNIDAD_CORTA[a['unidad']]}</span>", unsafe_allow_html=True)
            c2.markdown(pesos(vigentes[a["id"]]) if a["id"] in vigentes else
                        "<span style='color:#B42318'>Sin precio</span>", unsafe_allow_html=True)
            nuevos[a["id"]] = c3.text_input(
                f"Nuevo precio de {a['nombre']}", placeholder="Ej: 3.200", type="phone", autocomplete="off",
                label_visibility="collapsed", key=f"{clave}_np_{obra['id']}_{a['id']}_{v}")
        # La primera vez los precios aplican desde el 1 de enero, para que sirvan también
        # en cortes con fecha anterior a hoy. Cuando se cambia un precio, aplica desde hoy.
        desde = st.date_input(
            "Los precios aplican desde", value=date(date.today().year, 1, 1) if primera_vez else date.today(),
            format="DD/MM/YYYY", key=f"{clave}_desde_{obra['id']}_{v}",
            help="Los cortes con fecha anterior a este día usan el precio que había antes.")
        guardar = st.form_submit_button("Guardar precios", icon=":material/save:", type="primary", width="stretch")

    if not guardar:
        return
    malos = [acts[aid]["nombre"] for aid, t in nuevos.items() if (t or "").strip() and not leer_pesos(t)]
    if malos:
        st.error("Escribe solo números en: " + ", ".join(malos) + ". Por ejemplo 3.200")
        return
    cambios = [(aid, leer_pesos(t)) for aid, t in nuevos.items()
               if leer_pesos(t) and leer_pesos(t) != vigentes.get(aid)]
    if not cambios:
        st.warning("Escribe al menos un precio nuevo en la columna «Nuevo precio».")
        return
    guardados, errores, hechos = 0, [], []
    for act_id, valor in cambios:
        try:
            db.crear_tarifa({"obra_id": obra["id"], "actividad_id": act_id, "valor_unitario": valor,
                             "vigente_desde": desde.isoformat(), "trabajador_id": None})
            guardados += 1
            hechos.append(f"{acts[act_id]['nombre']} {pesos(valor)}")
        except db.ErrorApp as e:
            errores.append(acts[act_id]["nombre"] + (": ya tiene un precio con esa fecha" if "duplicate" in str(e)
                                                    else f": {e}"))
    texto_error = ("No se guardaron: " + "; ".join(errores) + ". Usa otra fecha en 'aplican desde'.") if errores else None
    if not guardados:
        st.error(texto_error)
        return
    # Se guardó al menos uno: se recarga para mostrar los precios nuevos (y el aviso de los que fallaron)
    st.session_state[mensaje_ok] = (f"{guardados} precio(s) guardado(s) para {obra['nombre']}: "
                                    + ", ".join(hechos) + ".")
    if texto_error:
        st.session_state[f"{clave}_aviso_{obra['id']}"] = texto_error
    st.session_state[f"{clave}_v_{obra['id']}"] = v + 1
    st.rerun()
