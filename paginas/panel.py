"""Panel del gerente: todo en una pantalla (indicadores, gráfica, alertas) y, abajo, el detalle
por oficial, las colillas para imprimir, por obra, anticipos, curso de alturas y Excel."""
from datetime import date
from html import escape
from io import BytesIO

import pandas as pd
import streamlit as st

from lib.exportar import armar_excel, periodo_de_quincena

from lib import db
from lib.ui import (ESTILO, colillas_html, encabezado, fin_quincena, inicio_quincena, kpis, leer_pesos, lista_estado, pesos,
                    texto_periodo, texto_quincena)

st.set_page_config(layout="wide")
encabezado("Panel y pagos", "Lo que se paga en mano de obra, por quincena, por obra y en el año.")

hoy = date.today()
if msg := st.session_state.pop("panel_ok", None):
    st.success(msg, icon=":material/check_circle:")
c1, c2 = st.columns([1, 3], vertical_alignment="bottom")
dia = c1.date_input("Quincena del día", value=hoy, format="DD/MM/YYYY")
q = inicio_quincena(dia)
c2.markdown(f"**Quincena del {texto_quincena(q)}**")

try:
    pagos = db.pagos_quincena(q)
    cortes_q = db.cortes(q, fin_quincena(q))
    saldos = [s for s in db.saldos_anticipos() if float(s["saldo"]) > 0]
    alertas = db.alertas_alturas()
    pagos_anio = db.pagos_del_anio(q.year)
    oficiales = db.oficiales()
    pagos_ay = db.pagos_ayudantes(q, fin_quincena(q))
    especiales = db.precios_especiales_recientes(15)
    ahorros_todos = db.ahorros()
    es_gerente = db.perfil_actual()["rol"] == "gerente"
except db.ErrorApp as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.stop()

validos = [c for c in cortes_q if not c["anulado"]]
anulados = len(cortes_q) - len(validos)

# --- Indicadores ---------------------------------------------------------------------
kpis([
    ("Neto a pagar", pesos(sum(float(p["neto"]) for p in pagos)), f"{len(pagos)} oficiales", "#2563EB"),
    ("Para ayudantes", pesos(sum(float(p["pago_ayudantes"] or 0) for p in pagos)),
     f"de {pesos(sum(float(p['total_cortes']) for p in pagos))} en {len(validos)} cortes", "#0B1F3A"),
    ("Descuentos", pesos(sum(float(p["descuentos"]) + float(p["salud"] or 0) + float(p["caspete"] or 0) for p in pagos)),
     "anticipos, salud y caspete", "#F59E0B"),
    ("Retenido (ahorros)", pesos(sum(float(p["retenido"] or 0) for p in pagos)),
     f"guardado en total: {pesos(sum(float(a['saldo']) for a in ahorros_todos))}", "#15803D"),
    ("Anticipos pendientes", pesos(sum(float(s["saldo"]) for s in saldos)), f"{len(saldos)} trabajador(es)",
     "#60A5FA"),
])

# --- Gráfica del año y alertas ---------------------------------------------------------
g1, g2 = st.columns([2, 1], gap="medium")
with g1.container(border=True):
    st.markdown(f"**Neto pagado por quincena · {q.year}**")
    if pagos_anio:
        df = pd.DataFrame(pagos_anio).astype({"neto": float})
        por_q = df.groupby("quincena", as_index=False)["neto"].sum().sort_values("quincena")
        st.bar_chart(por_q.set_index("quincena")["neto"], color="#2563EB", height=250,
                     x_label="Quincena (fecha de inicio)", y_label="Pesos")
    else:
        st.info("Todavía no hay cortes este año.")

vencidos = [a for a in alertas if a["dias_restantes"] is not None and a["dias_restantes"] < 0]
por_vencer = [a for a in alertas if a["dias_restantes"] is not None and a["dias_restantes"] >= 0]
sin_fecha = [a for a in alertas if a["dias_restantes"] is None]
con_corte = {c["oficial_id"] for c in validos}
sin_corte = [o for o in oficiales if o["id"] not in con_corte]
with g2.container(border=True):
    st.markdown("**Para revisar**")
    lista_estado([
        ("Curso de alturas vencido", "no deben trabajar en altura", str(len(vencidos)), "rojo" if vencidos else "verde"),
        ("Curso por vencer", "en los próximos 30 días", str(len(por_vencer)), "ambar" if por_vencer else "verde"),
        ("Sin fecha de curso", "regístrala en Trabajadores", str(len(sin_fecha)), "gris"),
        ("Oficiales sin corte", "en esta quincena", str(len(sin_corte)), "ambar" if sin_corte else "verde"),
        ("Cortes anulados", "en esta quincena", str(anulados), "gris"),
        ("Precios especiales nuevos", "puestos en los últimos 15 días", str(len(especiales)),
         "ambar" if especiales else "verde"),
    ])
    if especiales:
        with st.expander("Ver precios especiales nuevos"):
            st.dataframe(pd.DataFrame([{
                "Trabajador": e["trabajador"], "Actividad": e["actividad"], "Precio": pesos(e["valor_unitario"]),
                "Desde": pd.to_datetime(e["vigente_desde"]).strftime("%d/%m/%Y"), "Lo puso": e["puesto_por"],
            } for e in especiales]), hide_index=True, width="stretch")

# --- Detalle ---------------------------------------------------------------------------
tab_of, tab_ay, tab_col, tab_obra, tab_ant, tab_aho, tab_alt, tab_excel = st.tabs(
    ["Pago por oficial", "Ayudantes", "Colillas", "Por obra", "Anticipos", "Ahorros (retenido)", "Curso de alturas",
     "Descargar Excel"],
    key="tabs_panel")

with tab_of:
    if not pagos:
        st.info("No hay cortes registrados en esta quincena.")
    else:
        obra_de = {}
        for c in validos:
            obra_de.setdefault(c["oficial_id"], set()).add(c["obra"])
        st.dataframe(pd.DataFrame([{
            "Oficial": p["oficial"], "Obra": ", ".join(sorted(obra_de.get(p["trabajador_id"], []))),
            "Cortes": p["numero_cortes"], "Total cortes": pesos(p["total_cortes"]),
            "Para ayudantes": pesos(p["pago_ayudantes"]) if float(p["pago_ayudantes"] or 0) else "—",
            "Descuento anticipo": pesos(p["descuentos"]) if float(p["descuentos"]) else "—",
            "Salud": pesos(p["salud"]) if float(p["salud"] or 0) else "—",
            "Caspete": pesos(p["caspete"]) if float(p["caspete"] or 0) else "—",
            "Retenido": pesos(p["retenido"]) if float(p["retenido"] or 0) else "—",
            "Le queda al oficial": pesos(p["neto_oficial"]),
        } for p in sorted(pagos, key=lambda p: -float(p["neto"]))]), hide_index=True, width="stretch")
    if sin_corte:
        with st.expander(f"{len(sin_corte)} oficial(es) activos sin corte en esta quincena"):
            st.markdown("\n".join(f"- {o['nombres']} {o['apellidos']} · {o.get('obra_nombre') or 'sin obra'}"
                                  for o in sin_corte))

with tab_ay:
    st.caption("Lo que cada oficial les paga a sus ayudantes de su corte, según lo anotado en cada corte.")
    if not pagos_ay:
        st.info("En esta quincena no hay pagos a ayudantes anotados.")
    else:
        st.dataframe(pd.DataFrame([{
            "Ayudante": a["ayudante"], "Trabajó con": a["oficiales"], "Cortes": a["cortes"],
            "Le pagan": pesos(a["total"]) if float(a["total"]) else "Sin valor anotado",
        } for a in pagos_ay]), hide_index=True, width="stretch")

with tab_col:
    if not validos:
        st.info("No hay cortes registrados en esta quincena.")
    else:
        colillas = {}
        for c in sorted(validos, key=lambda c: c["fecha_corte"]):
            col = colillas.setdefault(c["oficial_id"], {"oficial": c["oficial"], "obras": set(), "filas": [],
                                                        "ayud": 0.0, "descuento": 0.0, "total": 0.0, "salud": 0.0,
                                                        "caspete": 0.0, "retenido": 0.0, "id": c["oficial_id"]})
            for x in ("salud", "caspete", "retenido"):
                col[x] += float(c.get(x) or 0)
            col["obras"].add(c["obra"])
            col["filas"].append((f"Corte {texto_periodo(c['periodo_desde'], c['fecha_corte']).lower()}",
                                 float(c["total"])))
            col["total"] += float(c["total"])
            col["ayud"] += float(c["pago_ayudantes"] or 0)
            col["descuento"] += db.descuento_de_corte(c["id"])
        saldo_ahorro = {a["trabajador_id"]: float(a["saldo"]) for a in ahorros_todos}
        lista = [{"oficial": v["oficial"], "obra": ", ".join(sorted(v["obras"])), "filas": v["filas"],
                  "restas": [("Pagado a sus ayudantes", v["ayud"]), ("Descuento anticipo", v["descuento"]),
                             ("Descuento de salud", v["salud"]), ("Descuento de caspete", v["caspete"]),
                             ("Retenido (ahorro)", v["retenido"])],
                  "neto": v["total"] - v["descuento"] - v["ayud"] - v["salud"] - v["caspete"] - v["retenido"],
                  "titulo_neto": "Recibe el oficial",
                  "nota": (f"Ahorro guardado hasta hoy: {pesos(saldo_ahorro[v['id']])}"
                           if saldo_ahorro.get(v["id"]) else None)}
                 for v in sorted(colillas.values(), key=lambda v: v["oficial"])]
        # Colillas de los ayudantes: lo que les paga cada oficial, corte por corte
        por_ayud = {}
        for c in validos:
            for a in db.ayudantes_de_corte(c["id"]):
                col = por_ayud.setdefault(a["id"], {"oficial": a["nombre"], "obras": set(), "filas": [], "neto": 0.0})
                col["obras"].add(c["obra"])
                col["filas"].append((f"Con {c['oficial'].split()[0]} · "
                                     f"{texto_periodo(c['periodo_desde'], c['fecha_corte']).lower()}", float(a["valor"])))
                col["neto"] += float(a["valor"])
        lista += [{"oficial": v["oficial"], "obra": "Ayudante · " + ", ".join(sorted(v["obras"])), "filas": v["filas"],
                   "neto": v["neto"], "titulo_neto": "Recibe el ayudante"}
                  for v in sorted(por_ayud.values(), key=lambda v: v["oficial"])]
        cuerpo = colillas_html(lista)
        st.caption("Una colilla por oficial con sus cortes de la quincena. Descárgalas, ábrelas y dale Imprimir.")
        pagina = (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Colillas "
                  f"{escape(texto_quincena(q))}</title>{ESTILO}<style>body{{font-family:Arial,sans-serif;"
                  "margin:24px;color:#0B1F3A}.cg-avatar{width:34px;height:34px;border-radius:50%;background:#2563EB;"
                  "color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:.8rem}"
                  ".cg-colilla{break-inside:avoid}</style></head><body>"
                  f"<h2>Construgomez JLK · Colillas de pago · quincena del {escape(texto_quincena(q))}</h2>"
                  f"{cuerpo}</body></html>")
        st.download_button("Descargar colillas para imprimir", pagina.encode("utf-8"), icon=":material/print:",
                           file_name=f"colillas_{q.isoformat()}.html", mime="text/html", on_click="ignore")
        st.markdown(cuerpo, unsafe_allow_html=True)

with tab_obra:
    if not validos:
        st.info("No hay cortes registrados en esta quincena.")
    else:
        df = pd.DataFrame(validos)
        df["total"] = df["total"].astype(float)
        por_obra = (df.groupby(["obra", "tipo_contrato"], as_index=False)
                    .agg(cortes=("id", "count"), total=("total", "sum")).sort_values("total", ascending=False))
        st.bar_chart(por_obra.set_index("obra")["total"], color="#2563EB", horizontal=True, height=220,
                     x_label="", y_label="Valor de mano de obra (pesos)")
        st.dataframe(pd.DataFrame({
            "Obra": por_obra["obra"], "Contrato": por_obra["tipo_contrato"], "Cortes": por_obra["cortes"],
            "Valor de mano de obra": por_obra["total"].map(pesos),
        }), hide_index=True, width="stretch")

with tab_ant:
    if not saldos:
        st.info("Nadie tiene anticipos pendientes por descontar.")
    else:
        lista_estado([(s["trabajador"], "Se descuenta en su próximo corte", pesos(s["saldo"]), "ambar")
                      for s in sorted(saldos, key=lambda s: -float(s["saldo"]))])

with tab_aho:
    st.caption("El retenido es el ahorro del oficial: se le guarda una parte de cada corte y se le entrega después "
               "(normalmente a fin de año). Lo entregado se resta de lo que se le debe.")
    aho_anio = {a["trabajador_id"]: a for a in db.ahorros(q.year)}
    con_saldo = [a for a in ahorros_todos if float(a["saldo"]) > 0.005]
    if not ahorros_todos:
        st.info("Todavía no se le ha guardado retenido a nadie.")
    else:
        kpis([
            ("Se les debe", pesos(sum(float(a["saldo"]) for a in ahorros_todos)), f"{len(con_saldo)} oficial(es)", "#15803D"),
            (f"Retenido en {q.year}", pesos(sum(float(a["retenido"]) for a in aho_anio.values())), "guardado este año", "#2563EB"),
            ("Ya entregado", pesos(sum(float(a["entregado"]) for a in ahorros_todos)), "desde el inicio", "#5B6B82"),
        ])
        st.dataframe(pd.DataFrame([{
            "Oficial": a["trabajador"],
            f"Retenido {q.year}": pesos(aho_anio[a["trabajador_id"]]["retenido"]) if a["trabajador_id"] in aho_anio else "—",
            "Veces": int(aho_anio[a["trabajador_id"]]["veces"]) if a["trabajador_id"] in aho_anio else 0,
            "Entregado": pesos(a["entregado"]) if float(a["entregado"]) else "—",
            "Se le debe": pesos(a["saldo"]),
        } for a in sorted(ahorros_todos, key=lambda a: -float(a["saldo"]))]), hide_index=True, width="stretch")
        if es_gerente and con_saldo:
            with st.expander("Registrar entrega de ahorro", icon=":material/savings:"):
                with st.form("entregar_ahorro", clear_on_submit=True):
                    quien = st.selectbox("¿A quién se le entrega?", con_saldo,
                                         format_func=lambda a: f"{a['trabajador']} · se le deben {pesos(a['saldo'])}")
                    cuanto = leer_pesos(st.text_input("¿Cuánto se le entrega?", placeholder="Ejemplo: 1.200.000",
                                                      type="phone", autocomplete="off")) or 0.0
                    cuando = st.date_input("Fecha de entrega", value=hoy, max_value=hoy, format="DD/MM/YYYY")
                    nota = st.text_input("Nota (opcional)", placeholder="Por ejemplo: ahorro de fin de año")
                    entregar = st.form_submit_button("Guardar entrega", icon=":material/save:", type="primary",
                                                     width="stretch")
                if entregar:
                    try:
                        db.entregar_ahorro(quien["trabajador_id"], cuanto, cuando, nota or None)
                        st.session_state.panel_ok = (f"Entrega de {pesos(cuanto)} a {quien['trabajador']} guardada. "
                                                     f"Le quedan {pesos(float(quien['saldo']) - cuanto)} ahorrados.")
                        st.rerun()
                    except db.ErrorApp as e:
                        st.error(str(e))

with tab_alt:
    if not alertas:
        st.success("Todos los trabajadores activos tienen el curso de alturas vigente.")
    urgentes = vencidos + por_vencer
    if urgentes:
        def estado(a):
            d = a["dias_restantes"]
            if d < 0:
                return f"Vencido hace {-d} días", "rojo"
            return ("Vence hoy" if d == 0 else f"Vence en {d} días"), "ambar"
        lista_estado([(a["trabajador"], a["cargo"], *estado(a)) for a in urgentes])
    elif alertas:
        st.success("Nadie tiene el curso vencido o por vencer entre los que tienen la fecha registrada.")
    if sin_fecha:
        with st.expander(f"{len(sin_fecha)} trabajador(es) sin fecha de curso registrada"):
            st.caption("Registra la fecha de vencimiento en **Trabajadores › Editar** para que la app pueda avisar.")
            lista_estado([(a["trabajador"], a["cargo"], "Sin registrar", "gris") for a in sin_fecha])

with tab_excel:
    st.markdown("**Descarga la base de datos en Excel** con toda la información de cada corte, organizada por quincena: "
                "lo que hizo cada oficial, sitios, ayudantes, descuentos (anticipo, salud, caspete y retenido), "
                "anticipos, ahorros, trabajadores y precios.")
    quincenas = db.quincenas_con_cortes()
    alcance = st.segmented_control("¿Qué quieres descargar?", ["todo", "anio", "quincena"], default="todo",
                                   required=True, key="ex_alcance",
                                   format_func={"todo": "Toda la base de datos", "anio": "Un año",
                                                "quincena": "Una quincena"}.get)
    desde_x = hasta_x = None
    titulo_x, nombre_x = "toda la base de datos", "construgomez_base_completa"
    if alcance == "anio":
        anios = sorted({int(q[:4]) for q in quincenas} | {hoy.year}, reverse=True)
        anio_x = st.selectbox("Año", anios, key="ex_anio")
        desde_x, hasta_x = date(anio_x, 1, 1), date(anio_x, 12, 31)
        titulo_x, nombre_x = f"año {anio_x}", f"construgomez_{anio_x}"
    elif alcance == "quincena":
        if not quincenas:
            st.info("Todavía no hay cortes anotados.")
            st.stop()
        q_x = st.selectbox("Quincena", quincenas, key="ex_quincena",
                           format_func=lambda q: texto_quincena(date.fromisoformat(q)))
        desde_x, hasta_x = periodo_de_quincena(q_x)
        titulo_x, nombre_x = f"quincena del {texto_quincena(desde_x)}", f"construgomez_quincena_{q_x}"
    st.caption("Hojas: Resumen por quincena · Quincena por oficial · Cortes · Actividades · Sitios · Pagos a ayudantes · "
               "Anticipos · Saldos de anticipos · Ahorros · Entregas de ahorro · Trabajadores · Precios.")
    if st.button("Preparar el Excel", icon=":material/table_view:", width="stretch", key="ex_preparar"):
        try:
            with st.spinner("Armando el archivo…"):
                st.session_state.ex_archivo = (
                    armar_excel(db.datos_para_excel(desde_x, hasta_x), titulo_x, db.perfil_actual()["nombre"]),
                    f"{nombre_x}_{hoy.isoformat()}.xlsx", titulo_x)
        except db.ErrorApp as e:
            st.error(str(e))
    if (arch := st.session_state.get("ex_archivo")) and arch[2] == titulo_x:
        st.download_button(f"Descargar Excel ({arch[2]})", arch[0], file_name=arch[1],
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/download:", type="primary", width="stretch", on_click="ignore")
        st.caption("El archivo tiene datos de los trabajadores: guárdalo en un lugar seguro y no lo subas a internet.")
