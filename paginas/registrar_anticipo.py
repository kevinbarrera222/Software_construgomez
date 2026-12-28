"""Anticipo en dos preguntas: a quién y cuánto. La obra es la del trabajador y la fecha es hoy."""
from datetime import date, timedelta

import streamlit as st

from lib import db
from lib.ui import campo_pesos, encabezado, kpis, nombre, pesos, texto_fecha_larga

encabezado("Anticipos", "Plata que se le adelanta a un oficial antes del corte. Se le descuenta después, "
           "cuando le anoten un corte.")

n = st.session_state.setdefault("ant_n", 0)
if msg := st.session_state.pop("ant_ok", None):
    st.success(msg, icon=":material/check_circle:")
    st.toast(msg, icon=":material/check_circle:")

try:
    oficiales = db.oficiales()
    obras = {o["id"]: o for o in db.obras()}
except db.ErrorApp as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.stop()

if not oficiales:
    st.warning("No hay oficiales registrados. Pídele al gerente que los agregue.")
    st.stop()

st.markdown('<div class="cg-preg"><span>1</span><b class="t">¿A quién le da el anticipo?</b></div>', unsafe_allow_html=True)
trabajador = st.selectbox("Trabajador", oficiales, format_func=nombre, index=None, label_visibility="collapsed",
                          placeholder="Toca aquí y busca el nombre…", key=f"t{n}")
if not trabajador:
    st.stop()

saldo = db.saldo_anticipo(trabajador["id"])
kpis([("Ya debe de antes", pesos(saldo), "no debe nada" if saldo <= 0 else "se descuenta en sus cortes",
       "#15803D" if saldo <= 0 else "#F59E0B")])

st.markdown('<div class="cg-preg"><span>2</span><b class="t">¿Cuánto le da?</b></div>', unsafe_allow_html=True)
valor = campo_pesos("Valor", f"v{n}", placeholder="Ejemplo: 100.000", ayuda=False,
                    label_visibility="collapsed") or 0.0
if valor:
    st.markdown(f"Le vas a dar **{pesos(valor)}**. Quedaría debiendo **{pesos(max(saldo, 0) + valor)}**.")

hoy = date.today()
with st.expander("Cambiar la fecha o agregar una nota (opcional)"):
    fecha = st.date_input("Fecha del anticipo", value=hoy, min_value=hoy - timedelta(days=60), max_value=hoy,
                          format="DD/MM/YYYY", key=f"f{n}")
    obs = st.text_input("Nota", key=f"o{n}", placeholder="Por ejemplo: proyección hasta el sábado")

if st.button(f"Guardar anticipo de {pesos(valor)}" if valor else "Guardar anticipo", icon=":material/check_circle:",
             type="primary", width="stretch", disabled=not valor):
    try:
        obra = obras.get(trabajador.get("obra_id"))
        db.registrar_anticipo({
            "trabajador_id": trabajador["id"], "obra_id": obra["id"] if obra else None,
            "tipo": "anticipo", "valor": valor, "fecha": fecha.isoformat(), "observaciones": obs or None,
        })
        st.session_state.ant_ok = (f"Listo, quedó guardado el anticipo de {pesos(valor)} a {nombre(trabajador)} "
                                   f"({texto_fecha_larga(fecha)}).")
        st.session_state.ant_n = n + 1
        st.rerun()
    except db.ErrorApp as e:
        st.error(f"No se guardó: {e}")
