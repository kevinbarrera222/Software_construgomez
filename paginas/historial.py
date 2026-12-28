from datetime import date

import pandas as pd
import streamlit as st

from lib import db
from lib.ui import (titulo_seccion, cantidad, encabezado, fin_quincena, inicio_quincena, kpis, nombre, pesos, resumen_corte,
                    texto_periodo, texto_quincena)

hoy = date.today()

if db.perfil_actual()["rol"] == "coordinador":
    # Vista sencilla: los cortes de la semana, día por día, en tarjetas
    from datetime import timedelta
    from lib.ui import texto_fecha_larga

    encabezado("Lo anotado", "Los cortes que se han anotado, día por día.")
    semana = st.pills("Semana", ["esta", "pasada"], default="esta", required=True, label_visibility="collapsed",
                      format_func={"esta": "Esta semana", "pasada": "Semana pasada"}.get, key="lo_semana")
    lunes = hoy - timedelta(days=hoy.weekday()) - (timedelta(days=7) if semana == "pasada" else timedelta(0))
    filas = db.cortes(lunes, lunes + timedelta(days=6))
    if not filas:
        st.info("No hay cortes anotados esa semana.")
        st.stop()
    validos = [f for f in filas if not f["anulado"]]
    corregidos = {f["reemplaza"] for f in filas if f.get("reemplaza")}
    kpis([("Valor de la semana", pesos(sum(float(f["total"]) for f in validos)),
           f"{len(validos)} corte" + ("" if len(validos) == 1 else "s"), "#2563EB")])
    for dia in sorted({f["fecha_corte"] for f in filas}, reverse=True):
        st.markdown(f'<div class="cg-fecha"><b>{texto_fecha_larga(date.fromisoformat(dia)).capitalize()}</b></div>',
                    unsafe_allow_html=True)
        for f in [x for x in filas if x["fecha_corte"] == dia]:
            det = db.detalle_corte(f["id"])
            sit = db.sitios_de_corte(f["id"])
            def _donde(nom, sit=sit):
                lugares = [f"{x['lugar']}: {cantidad(x['cantidad'], x['unidad'])}" for x in sit
                           if x["actividad"] == nom and x["lugar"] != "Sin especificar"]
                return f" ({'; '.join(lugares)})" if lugares else ""
            hecho = ", ".join(f"{d['actividades']['nombre']} {cantidad(d['cantidad'], d['actividades']['unidad'])}"
                              + _donde(d['actividades']['nombre']) for d in det)
            ayud = db.ayudantes_de_corte(f["id"])
            with st.container(border=True):
                estado = ("CORREGIDO (ya no cuenta)" if f["id"] in corregidos else "ANULADO") if f["anulado"] \
                    else pesos(f["total"])
                con = (", ".join(f"{a['nombre']}" + (f" ({pesos(a['valor'])})" if a["valor"] else "") for a in ayud)
                       if ayud else f["ayudante"])
                desc = [f"{n} {pesos(f[c])}" for c, n in (("salud", "salud"), ("caspete", "caspete"),
                                                          ("retenido", "retenido")) if float(f.get(c) or 0)]
                st.markdown(f"**{f['oficial']}** · {estado}  \n"
                            f"{texto_periodo(f['periodo_desde'], f['fecha_corte'])}: {hecho}"
                            + (f"  \nCon {con}" if con else "") + f" · {f['obra']}"
                            + (f"  \nDescuentos: {', '.join(desc)}" if desc else ""))
                if db.puede_editar(f) and st.button("Editar este corte", key=f"ed_lo_{f['id']}",
                                                    icon=":material/edit_note:"):
                    st.session_state.editar_corte = f["id"]
                    st.switch_page(st.session_state.get("pagina_corte") or "paginas/registrar_corte.py")
    st.caption("Puedes editar los cortes que anotaste durante las primeras 24 horas. Después, pídele al gerente "
               "que los corrija.")
    st.stop()

st.set_page_config(layout="wide")
encabezado("Historial de cortes", "Busca cortes por fecha, obra u oficial y revisa su detalle.")

if msg := st.session_state.pop("hist_ok", None):
    st.success(msg, icon=":material/check_circle:")
    st.toast(msg, icon=":material/check_circle:")

filtros = st.container(border=True)
try:
    obras = db.obras(solo_activas=False)
    oficiales = db.oficiales(solo_activos=False)
except db.ErrorApp as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.stop()

c1, c2, c3, c4 = filtros.columns([1, 1, 1.3, 1.5])
desde = c1.date_input("Desde", value=inicio_quincena(hoy), format="DD/MM/YYYY")
hasta = c2.date_input("Hasta", value=fin_quincena(hoy), format="DD/MM/YYYY")
obra = c3.selectbox("Obra", [None] + [o["nombre"] for o in obras], format_func=lambda x: x or "Todas")
oficial = c4.selectbox("Oficial", [None] + oficiales, format_func=lambda t: nombre(t) if t else "Todos")
ver_anulados = filtros.toggle("Mostrar cortes anulados", value=False)

if desde > hasta:
    st.warning("La fecha **Desde** es posterior a la fecha **Hasta**. Corrige las fechas para ver los cortes.",
               icon=":material/event:")
    st.stop()

filas = db.cortes(desde, hasta, obra, oficial["id"] if oficial else None)
if not ver_anulados:
    filas = [f for f in filas if not f["anulado"]]

if not filas:
    st.info("No hay cortes en este periodo.")
    st.stop()

validos = [f for f in filas if not f["anulado"]]
anulados = len(filas) - len(validos)
corregidos = {f["reemplaza"] for f in db.cortes(desde, hasta) if f.get("reemplaza")}
kpis([
    ("Total del periodo", pesos(sum(float(f["total"]) for f in validos)), "sin contar anulados", "#2563EB"),
    ("Cortes válidos", str(len(validos)), f"{len({f['oficial_id'] for f in validos})} oficiales", "#0B1F3A"),
] + ([("Anulados", str(anulados), "se muestran en la tabla", "#B42318")] if anulados else []))

tabla = pd.DataFrame([{
    "Desde": pd.to_datetime(f["periodo_desde"]).strftime("%d/%m/%Y"),
    "Hasta": pd.to_datetime(f["fecha_corte"]).strftime("%d/%m/%Y"),
    "Obra": f["obra"],
    "Oficial": f["oficial"],
    "Ayudantes": f["ayudante"] or "—",
    "Valor": pesos(f["total"]),
    "Para ayudantes": pesos(f["pago_ayudantes"]) if float(f["pago_ayudantes"] or 0) else "—",
    "Salud + caspete": pesos(float(f["salud"] or 0) + float(f["caspete"] or 0))
    if float(f["salud"] or 0) + float(f["caspete"] or 0) else "—",
    "Retenido": pesos(f["retenido"]) if float(f["retenido"] or 0) else "—",
    **({"Estado": ("Corregido" if f["id"] in corregidos else "ANULADO") if f["anulado"] else "Válido"}
       if ver_anulados else {}),
} for f in filas])
st.caption(":material/touch_app: **Toca la casilla a la izquierda de un corte** para verlo completo y editarlo "
           "si te equivocaste en algo.")
evento = st.dataframe(tabla, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                      key="tabla_historial")
fila_sel = evento.selection.rows[0] if evento.selection.rows else None
elegido = filas[fila_sel] if fila_sel is not None and fila_sel < len(filas) else None

# --- Ver el detalle de un corte (y editarlo) ---------------------------------
if not elegido:
    titulo_seccion("Detalle de un corte", "Escoge un corte en la tabla de arriba.")
if elegido:
    titulo_seccion(f"Corte de {elegido['oficial']}",
                   f"{texto_periodo(elegido['periodo_desde'], elegido['fecha_corte'])} · {elegido['obra']}")
    if db.puede_editar(elegido):
        if st.button("Editar este corte", icon=":material/edit_note:", type="primary",
                     help="Abre el corte con todo lo que tiene para corregirlo. El corte anterior queda anulado "
                          "como «Corregido» y no se borra."):
            st.session_state.editar_corte = elegido["id"]
            st.switch_page(st.session_state.get("pagina_corte") or "paginas/registrar_corte.py")
    det = db.detalle_corte(elegido["id"])
    if elegido["anulado"]:
        st.error("Este corte está ANULADO y no se cuenta en los pagos.", icon=":material/block:")
    col_res, col_sit = st.columns([1, 1], gap="large")
    with col_res:
        resumen_corte(
            [(f"{d['actividades']['nombre']} · {pesos(d['valor_unitario'])}",
              cantidad(d["cantidad"], d["actividades"]["unidad"]), d["total"]) for d in det],
            float(elegido["total"]), db.descuento_de_corte(elegido["id"]),
            [(a["nombre"], float(a["valor"])) for a in db.ayudantes_de_corte(elegido["id"])],
            periodo=texto_periodo(elegido["periodo_desde"], elegido["fecha_corte"]),
            otros=[(t, float(elegido[c] or 0)) for c, t in (("salud", "Descuento de salud"),
                                                           ("caspete", "Descuento de caspete"),
                                                           ("retenido", "Retenido (ahorro)"))])
        if elegido.get("reemplaza"):
            st.caption("Este corte es la corrección de uno anterior.")
    sitios = db.sitios_de_corte(elegido["id"])
    with col_sit:
        titulo_seccion("Dónde trabajó")
        if not sitios:
            st.caption("Este corte no tiene sitios anotados.")
    if sitios:
        col_sit.dataframe(pd.DataFrame([{"Actividad": x["actividad"], "Sitio": x["lugar"],
                                    "Cantidad": cantidad(x["cantidad"], x["unidad"])} for x in sitios]),
                     hide_index=True, width="stretch")
    ayud = f" con {elegido['ayudante']}" if elegido["ayudante"] else " sin ayudante"
    st.caption(f"{elegido['oficial']}{ayud} · {elegido['obra']} ({elegido['tipo_contrato']}) · "
               f"quincena del {texto_quincena(date.fromisoformat(elegido['quincena']))}")

    # Solo el gerente puede anular
    if db.perfil_actual()["rol"] == "gerente" and not elegido["anulado"]:
        with st.expander("Anular este corte"):
            st.caption("El corte no se borra: queda marcado como anulado con el motivo. "
                       "Después registra el corte correcto.")
            motivo = st.text_input("Motivo de la anulación", key=f"motivo_{elegido['id']}")
            if st.button("Anular corte", icon=":material/block:", type="primary", disabled=not motivo.strip()):
                try:
                    db.anular_corte(elegido["id"], motivo.strip())
                    st.session_state.hist_ok = (f"Corte de {elegido['oficial']} anulado. Ya no se cuenta en los pagos"
                                                " y, si tenía descuento de anticipo, ese valor vuelve al saldo.")
                    st.rerun()
                except db.ErrorApp as e:
                    st.error("Este corte ya estaba anulado." if "duplicate" in str(e) else f"No se pudo anular: {e}")
