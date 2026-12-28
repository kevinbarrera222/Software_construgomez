"""Registrar corte por cuadrilla: el coordinador elige el día, ve a los oficiales de su obra
y anota el corte de cada uno en una ventana."""
from datetime import date, timedelta

import streamlit as st

from lib import db
from lib.formularios import precios_obra
from lib.ui import (UNIDAD_CORTA, campo_cantidad, campo_pesos, campo_texto, cantidad, encabezado, fila_oficial, nombre,
                    pesos, resumen_corte, texto_dia, texto_fecha_larga, texto_periodo)

COORD = db.perfil_actual()["rol"] == "coordinador"
encabezado("Anotar cortes" if COORD else "Registrar corte",
           "Elige el día y toca «Anotar» en el oficial. La app saca la cuenta sola.")

if msg := st.session_state.pop("corte_ok", None):
    st.success(msg, icon=":material/check_circle:")
    st.toast(msg, icon=":material/check_circle:")

try:
    obras = db.obras()
    actividades = {a["id"]: a for a in db.actividades()}
except db.ErrorApp as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.stop()

if not obras:
    st.warning("No hay obras activas. El gerente debe crearlas en **Obras y precios**.")
    st.stop()

hoy = date.today()
puede_cargar = db.perfil_actual()["rol"] in ("gerente", "secretaria")

n = st.session_state.setdefault("corte_n", 0)


PREGUNTA_CANT = {"m2": "¿Cuántos m²?", "ml": "¿Cuántos metros lineales?", "und": "¿Cuántas unidades?"}
DESCUENTOS = {"salud": "Salud", "caspete": "Caspete"}
TEXTO_DESC = {"salud": "Descuento de salud", "caspete": "Descuento de caspete", "retenido": "Retenido (ahorro)"}
NOTA_ESPECIAL = "Precio especial solo en este corte: "


def _txt_pesos(v) -> str:
    return f"{float(v):,.0f}".replace(",", ".")


def _txt_cant(v) -> str:
    v = float(v)
    return str(int(v)) if v == int(v) else f"{v}".replace(".", ",")


def _agregar_ayudante(k: str, obra_id: str):
    """Crea el ayudante nuevo y lo deja marcado en la lista (se ejecuta al tocar el botón del formulario)."""
    datos = {c: st.session_state.get(f"{c}_{k}", "") for c in ("nuevo_nom", "nuevo_ape", "nuevo_ced")}
    try:
        t = db.crear_ayudante_rapido(datos["nuevo_nom"], datos["nuevo_ape"], datos["nuevo_ced"], obra_id)
        st.session_state[f"ayu_{k}"] = list(st.session_state.get(f"ayu_{k}") or []) + [t["id"]]
        st.session_state[f"ayu_msg_{k}"] = ("ok", f"Listo: {t['nombres']} {t['apellidos']} quedó agregado como ayudante.")
    except db.ErrorApp as e:
        st.session_state[f"ayu_msg_{k}"] = ("error", str(e))


def _precargar(k: str, oficial: dict, obra_d: dict, previo: dict):
    """Edición: llena la ventana con lo que tenía el corte (solo la primera vez que se abre)."""
    ss = st.session_state
    if ss.get(f"pref_{k}"):
        return
    hasta = date.fromisoformat(previo["fecha_corte"])
    ss[f"desde_{k}"] = date.fromisoformat(previo["periodo_desde"])
    ss[f"hasta_{k}"] = hasta
    normales = db.tarifas_vigentes(obra_d["id"], oficial["id"], hasta)
    ss[f"act_{k}"] = [d["actividad_id"] for d in previo["detalle"]]
    for d in previo["detalle"]:
        a = d["actividad_id"]
        if a in normales and abs(float(d["valor_unitario"]) - normales[a]) > 0.01:
            ss[f"pmodo_{k}"] = "especial"
            ss[f"pesos_esp_{a}_{k}"] = _txt_pesos(d["valor_unitario"])
            ss[f"palc_{k}"] = "solo"
        sitios = [x for x in previo["sitios"] if x["actividad_id"] == a] or [{"lugar": "", "cantidad": d["cantidad"]}]
        ss[f"ns_{a}_{k}"] = len(sitios)
        for i, x in enumerate(sitios):
            ss[f"txt_lug_{a}_{i}_{k}"] = "" if x["lugar"] == "Sin especificar" else x["lugar"]
            ss[f"num_c_{a}_{i}_{k}"] = _txt_cant(x["cantidad"])
    ss[f"ayu_{k}"] = [a["id"] for a in previo["ayudantes"]]
    for a in previo["ayudantes"]:
        if float(a["valor"] or 0):
            ss[f"pesos_pago_{a['id']}_{k}"] = _txt_pesos(a["valor"])
    if float(previo["descuento"] or 0):
        ss[f"dop_{k}"] = "otro"
        ss[f"pesos_desc_{k}"] = _txt_pesos(previo["descuento"])
    otros = [c for c in DESCUENTOS if float(previo.get(c) or 0)]
    ss[f"otr_{k}"] = otros
    for c in otros:
        ss[f"pesos_{c}_{k}"] = _txt_pesos(previo[c])
    ss[f"ret_{k}"] = "si" if float(previo.get("retenido") or 0) else "no"
    if float(previo.get("retenido") or 0):
        ss[f"pesos_retenido_{k}"] = _txt_pesos(previo["retenido"])
    obs = previo.get("observaciones") or ""
    if obs.startswith(NOTA_ESPECIAL):  # la nota automática del precio especial se vuelve a escribir al guardar
        obs = obs.split(". ", 1)[1] if ". " in obs else ""
    ss[f"obs_{k}"] = obs
    ss[f"pref_{k}"] = True


def _pie(k: str, previo: dict | None, falta: str):
    """Botón general de guardar, siempre al final de la ventana. Mientras falte algo queda gris y dice qué falta."""
    with st.container(key=f"pie_{k}"):
        st.caption(f":material/info: Para guardar falta: **{falta}**")
        st.button("Guardar corrección" if previo else "Guardar corte", icon=":material/save:", type="primary",
                  width="stretch", disabled=True, key=f"guardar_off_{k}")


def _cerrar_edicion():
    st.session_state.pop("editar_corte", None)


def _ventana(oficial: dict, obra_d: dict, previo: dict | None = None):
    """Ventana para anotar un corte nuevo o, con `previo`, para corregir uno ya guardado."""
    k = f"ed_{previo['id']}_{n}" if previo else f"{oficial['id']}_{n}"
    ss = st.session_state
    if previo:
        _precargar(k, oficial, obra_d, previo)
    st.markdown(f'<div class="cg-dlg-nom">{nombre(oficial)}</div>'
                f'<div class="cg-dlg-sub">{obra_d["nombre"]}</div>', unsafe_allow_html=True)
    if previo:
        st.info("Estás corrigiendo un corte que ya estaba guardado. Al guardar, el corte anterior queda anulado "
                "como «Corregido» (no se borra) y se guarda este en su lugar.", icon=":material/edit_note:")

    # 1. Días que cubre el corte
    st.markdown('<div class="cg-preg"><span>1</span><b class="t">¿De qué días es este corte?</b></div>', unsafe_allow_html=True)
    ultimo = db.ultimo_corte_hasta(oficial["id"])
    if f"desde_{k}" not in ss:
        desde_def = ultimo + timedelta(days=1) if ultimo and fecha - timedelta(days=31) <= ultimo < fecha \
            else fecha - timedelta(days=fecha.weekday())
        ss[f"desde_{k}"] = min(desde_def, fecha)
        ss[f"hasta_{k}"] = fecha
    c_d, c_h = st.columns(2)
    desde = c_d.date_input("Desde el día", max_value=hoy, format="DD/MM/YYYY", key=f"desde_{k}")
    hasta = c_h.date_input("Hasta el día", max_value=hoy, format="DD/MM/YYYY", key=f"hasta_{k}")
    if desde > hasta:
        st.error("El día «desde» tiene que ser antes del día «hasta».")
        return _pie(k, previo, "corregir las fechas")
    st.caption(f"Corte {texto_periodo(desde, hasta).lower() if desde != hasta else 'del ' + texto_periodo(desde, hasta)}"
               + (f" · su último corte llegó hasta el {ultimo.strftime('%d/%m')}" if ultimo and not previo else ""))
    cruces = [c for c in db.cortes_que_se_cruzan(oficial["id"], desde, hasta) if not previo or c["id"] != previo["id"]]
    if cruces:
        st.warning("Ojo: ya tiene un corte " + ", ".join(texto_periodo(c["desde"], c["hasta"]).lower()
                                                        for c in cruces[:2])
                   + ". Revisa que no estés anotando lo mismo dos veces.", icon=":material/warning:")
    precios = db.tarifas_vigentes(obra_d["id"], oficial["id"], hasta)
    if not precios:
        st.warning("No hay precios vigentes para esa fecha en esta obra.")
        return _pie(k, previo, "que la obra tenga precios")
    orden = sorted(precios, key=lambda a: actividades[a]["nombre"])
    if f"act_{k}" in ss:  # (edición) una actividad que ya no tiene precio no puede quedar marcada
        ss[f"act_{k}"] = [a for a in ss[f"act_{k}"] if a in precios]

    # 2. Qué hizo
    st.markdown('<div class="cg-preg"><span>2</span><b class="t">¿Qué hizo? <small>Toca todo lo que hizo</small></b></div>',
                unsafe_allow_html=True)
    hechas = st.pills("¿Qué hizo?", orden, selection_mode="multi", format_func=lambda a: actividades[a]["nombre"],
                      key=f"act_{k}", label_visibility="collapsed") or []
    if not hechas:
        st.info("Toca una o varias actividades de arriba.", icon=":material/touch_app:")
        return _pie(k, previo, "escoger qué hizo (paso 2)")

    # 3. A qué precio se le paga
    st.markdown('<div class="cg-preg"><span>3</span><b class="t">¿Se le paga al mismo precio que a todos?</b></div>',
                unsafe_allow_html=True)
    de_obra = db.tarifas_vigentes(obra_d["id"], None, hasta)
    ya_especial = [a for a in hechas if a in de_obra and abs(precios[a] - de_obra[a]) > 0.01]
    if ya_especial:
        st.caption(":material/star: Ya tiene precio especial en: " + ", ".join(
            f"{actividades[a]['nombre']} {pesos(precios[a])} (el de la obra es {pesos(de_obra[a])})" for a in ya_especial))
    ss.setdefault(f"pmodo_{k}", "normal")
    modo_precio = st.pills("Precio", ["normal", "especial"], required=True, key=f"pmodo_{k}",
                           label_visibility="collapsed",
                           format_func={"normal": "Sí, precio normal", "especial": "No, precio especial"}.get)
    especiales, solo_este = {}, True
    if modo_precio == "especial":
        primer = nombre(oficial).split()[0]
        st.markdown(f"Escribe el precio que se le paga a **{primer}**. Deja en blanco las actividades que van "
                    "al precio normal.")
        for act_id in hechas:
            act = actividades[act_id]
            unidad = UNIDAD_CORTA[act["unidad"]]
            nuevo = campo_pesos(f"{act['nombre']} · normal {pesos(precios[act_id])} por {unidad}",
                                f"esp_{act_id}_{k}", placeholder=f"Precio por {unidad} para {primer}", ayuda=True)
            if nuevo:
                especiales[act_id] = nuevo
        if especiales:
            ss.setdefault(f"palc_{k}", "solo")
            alcance = st.pills("¿Hasta cuándo?", ["solo", "siempre"], required=True,
                               key=f"palc_{k}", label_visibility="visible",
                               format_func={"solo": "Solo en este corte",
                                            "siempre": "En este y en sus próximos cortes"}.get)
            solo_este = alcance == "solo"

    # 4. Cuánto y dónde (puede trabajar en varios sitios del edificio)
    st.markdown('<div class="cg-preg"><span>4</span><b class="t">¿Dónde trabajó y cuánto hizo?</b></div>', unsafe_allow_html=True)
    st.caption("Escribe la parte del edificio (torre, piso, apartamento, fachada…) y cuánto hizo ahí. "
               "Si trabajó en varios sitios, toca «Otro sitio» y la app suma todo.")
    items, filas, total = [], [], 0.0
    for act_id in hechas:
        act = actividades[act_id]
        valor = especiales.get(act_id, precios[act_id])
        unidad = UNIDAD_CORTA[act["unidad"]]
        clave_n = f"ns_{act_id}_{k}"
        ss.setdefault(clave_n, 1)
        with st.container(border=True):
            st.markdown(f"**{act['nombre']}** · " + (":material/star: precio especial " if act_id in especiales else "")
                        + f"{pesos(valor)} por {unidad}")
            sitios = []
            for i in range(ss[clave_n]):
                lugar = campo_texto(f"Sitio {i + 1}: ¿dónde?", f"lug_{act_id}_{i}_{k}",
                                    placeholder="Ej: Torre 1, piso 5, apto 502")
                cant_i = campo_cantidad(PREGUNTA_CANT[act["unidad"]], f"c_{act_id}_{i}_{k}", act["unidad"]) or 0.0
                if cant_i > 0:
                    sitios.append({"lugar": lugar.strip(), "cantidad": round(cant_i, 2)})
            b1, b2 = st.columns(2)
            b1.button("Otro sitio", icon=":material/add_location_alt:", key=f"mas_{act_id}_{k}", width="stretch",
                      on_click=lambda c=clave_n: ss.__setitem__(c, ss[c] + 1))
            if ss[clave_n] > 1:
                b2.button("Quitar el último", icon=":material/remove:", key=f"menos_{act_id}_{k}", width="stretch",
                          on_click=lambda c=clave_n: ss.__setitem__(c, max(1, ss[c] - 1)))
            cant = round(sum(x["cantidad"] for x in sitios), 2)
            if cant:
                st.markdown(f"Total {act['nombre'].lower()}: **{cantidad(cant, act['unidad'])}** → "
                            f"**{pesos(cant * valor)}**" + (f" ({len(sitios)} sitios)" if len(sitios) > 1 else ""))
        if cant > 0:
            item = {"actividad_id": act_id, "cantidad": cant, "sitios": sitios}
            if act_id in especiales and solo_este:
                item["valor_unitario"] = especiales[act_id]
            items.append(item)
            filas.append((act["nombre"] + (" ★" if act_id in especiales else ""), cantidad(cant, act["unidad"]),
                          cant * valor))
            total += cant * valor

    # 5. Ayudantes y lo que les paga el oficial
    st.markdown('<div class="cg-preg"><span>5</span><b class="t">¿Quiénes le ayudaron? <small>Puedes escoger varios</small></b></div>',
                unsafe_allow_html=True)
    trabajadores = [t for t in db.trabajadores() if t["id"] != oficial["id"]]
    if previo:  # un ayudante que ya se retiró sigue apareciendo en el corte que se corrige
        activos = {t["id"] for t in trabajadores}
        trabajadores += [t for t in db.trabajadores(solo_activos=False)
                         if t["id"] in ss.get(f"ayu_{k}", []) and t["id"] not in activos]
    por_id = {t["id"]: t for t in trabajadores}

    def _orden(t):  # primero los ayudantes de esta obra, luego los demás ayudantes, luego oficiales
        return (t["cargo"] != "Ayudante", t.get("obra_id") != obra_d["id"], nombre(t))
    opciones = [t["id"] for t in sorted(trabajadores, key=_orden)]
    if f"ayu_{k}" not in ss:
        ss[f"ayu_{k}"] = [i for i in db.equipos_habituales().get(oficial["id"], []) if i in por_id]
    elegidos = st.multiselect("Ayudantes", opciones, key=f"ayu_{k}", label_visibility="collapsed", select_all=False,
                              placeholder="Toca aquí y escoge los ayudantes (o déjalo vacío si trabajó solo)",
                              format_func=lambda i: f"{nombre(por_id[i])} · {por_id[i]['cargo'].lower()}")
    if msg := ss.pop(f"ayu_msg_{k}", None):
        (st.success if msg[0] == "ok" else st.error)(msg[1])
    with st.expander("El ayudante no está en la lista: agregarlo", icon=":material/person_add:"):
        with st.form(f"nuevo_ayu_{k}", clear_on_submit=True, border=False):
            st.text_input("Nombres", key=f"nuevo_nom_{k}")
            st.text_input("Apellidos", key=f"nuevo_ape_{k}")
            st.text_input("Cédula", key=f"nuevo_ced_{k}", type="phone", autocomplete="off")
            st.form_submit_button("Agregar ayudante", icon=":material/person_add:", width="stretch",
                                  on_click=_agregar_ayudante, args=(k, obra_d["id"]))
    pagos_ayud = []
    if elegidos:
        st.markdown("**¿Cuánto le paga el oficial a cada uno de este corte?** "
                    "<small style='color:#5B6B82'>Lo decide el oficial. Si aún no se sabe, déjalo en blanco.</small>",
                    unsafe_allow_html=True)
        for i in elegidos:
            v = campo_pesos(f"Para {nombre(por_id[i])}", f"pago_{i}_{k}", placeholder="Ejemplo: 150.000") or 0.0
            pagos_ayud.append({"id": i, "valor": v, "nombre": nombre(por_id[i])})
    suma_ayud = sum(a["valor"] for a in pagos_ayud)

    # 6. Anticipo (al corregir, lo que se descontó en el corte anterior vuelve a estar disponible)
    saldo = db.saldo_anticipo(oficial["id"]) + (float(previo["descuento"] or 0) if previo else 0.0)
    descuento = 0.0
    paso_n = 6
    if saldo > 0:
        st.markdown(f'<div class="cg-preg"><span>{paso_n}</span><b class="t">¿Le descuenta anticipo?</b></div>',
                    unsafe_allow_html=True)
        paso_n += 1
        st.markdown(f"Debe **{pesos(saldo)}** de anticipo.")
        maximo = max(min(saldo, total - suma_ayud), 0)
        ss.setdefault(f"dop_{k}", "no")
        opcion = st.pills("Descuento", ["no", "todo", "otro"], key=f"dop_{k}", label_visibility="collapsed",
                          format_func={"no": "No descontar", "todo": f"Descontar {pesos(maximo)}",
                                       "otro": "Otro valor"}.get) or "no"
        if opcion == "todo":
            descuento = float(maximo)
        elif opcion == "otro":
            descuento = campo_pesos("¿Cuánto le descuenta?", f"desc_{k}", placeholder="Ejemplo: 50.000") or 0.0
            if descuento > saldo:
                st.warning(f"Solo debe {pesos(saldo)}. No se puede descontar más que eso.")

    # 7. Retenido: su ahorro del año. A cada oficial se le pregunta en cada corte.
    st.markdown(f'<div class="cg-preg"><span>{paso_n}</span><b class="t">¿Se le guarda retenido? '
                '<small>Es su ahorro: se le entrega después</small></b></div>', unsafe_allow_html=True)
    paso_n += 1
    ahorrado = db.ahorro_de(oficial["id"]) - (float(previo.get("retenido") or 0) if previo else 0.0)
    ultimo_ret = db.ultimo_retenido(oficial["id"])
    st.caption(f"Lleva ahorrado **{pesos(ahorrado)}**"
               + (f" · la vez pasada se le guardaron {pesos(ultimo_ret)}" if ultimo_ret else ""))
    responde_ret = st.pills("Retenido", ["si", "no"], key=f"ret_{k}", label_visibility="collapsed",
                            format_func={"si": "Sí, guardarle", "no": "No guardarle"}.get)
    otros = {}
    if responde_ret == "si":
        v = campo_pesos("¿Cuánto se le guarda en este corte?", f"retenido_{k}",
                        placeholder=f"Ejemplo: {_txt_pesos(ultimo_ret) if ultimo_ret else '50.000'}") or 0.0
        if v:
            otros["retenido"] = v
            st.caption(f"Con este corte quedaría con **{pesos(ahorrado + v)}** ahorrados.")

    # 8. Otros descuentos: salud y caspete
    st.markdown(f'<div class="cg-preg"><span>{paso_n}</span><b class="t">¿Le descuenta salud o caspete? '
                '<small>Toca los que apliquen</small></b></div>', unsafe_allow_html=True)
    ss.setdefault(f"otr_{k}", [])
    marcados = st.pills("Otros descuentos", list(DESCUENTOS), selection_mode="multi", key=f"otr_{k}",
                        label_visibility="collapsed", format_func=DESCUENTOS.get) or []
    for c in marcados:
        v = campo_pesos(f"¿Cuánto se le descuenta de {DESCUENTOS[c].lower()}?", f"{c}_{k}",
                        placeholder="Ejemplo: 20.000") or 0.0
        if v:
            otros[c] = v
    suma_otros = sum(otros.values())

    # Nota, resumen y botón general de guardar (siempre de último)
    with st.expander("Agregar una nota (opcional)", expanded=bool(ss.get(f"obs_{k}"))):
        obs = st.text_input("Nota", key=f"obs_{k}", label_visibility="collapsed",
                            placeholder="Por ejemplo: trabajó medio día")
    if not items:
        st.info("Escribe cuánto hizo para ver el valor del corte.", icon=":material/edit:")
        return _pie(k, previo, "escribir cuánto hizo (paso 4)")
    pasa = suma_ayud + descuento + suma_otros > total + 0.01
    resumen_corte(filas, total, descuento, [(a["nombre"], a["valor"]) for a in pagos_ayud],
                  periodo=texto_periodo(desde, hasta), otros=[(TEXTO_DESC[c], v) for c, v in otros.items()])
    if pasa:
        st.error("Lo que se descuenta y lo que se les paga a los ayudantes "
                 f"({pesos(suma_ayud + descuento + suma_otros)}) es más que el valor del corte ({pesos(total)}).")
    falta_ret = responde_ret is None or (responde_ret == "si" and "retenido" not in otros)
    if falta_ret:
        st.warning("Falta responder si se le guarda **retenido** (paso de su ahorro)" if responde_ret is None
                   else "Escribe cuánto se le guarda de retenido, o toca «No guardarle».", icon=":material/savings:")
    texto_boton = f"Guardar corrección ({pesos(total)})" if previo else f"Guardar corte de {pesos(total)}"
    pie = st.container(key=f"pie_{k}")
    if pie.button(texto_boton, icon=":material/save:", type="primary", width="stretch",
                  disabled=pasa or falta_ret or descuento > saldo + 0.01, key=f"guardar_{k}"):
        try:
            nota = obs or ""
            if especiales and solo_este:  # queda escrito en el corte para que el gerente lo vea
                nota = (NOTA_ESPECIAL + ", ".join(
                    f"{actividades[a]['nombre']} {pesos(v)}" for a, v in especiales.items())
                        + (f". {obs}" if obs else ""))
            db.registrar_corte(obra_d["id"], oficial["id"], None, hasta, items, descuento, nota or None,
                               ayudantes=[{"id": a["id"], "valor": a["valor"]} for a in pagos_ayud], desde=desde,
                               precios_especiales=None if solo_este else especiales, otros=otros,
                               reemplaza=previo["id"] if previo else None)
            partes = [(f"Listo, quedó corregido el corte de {nombre(oficial)}: ahora es de {pesos(total)} "
                       if previo else f"Listo, quedó guardado el corte de {nombre(oficial)} por {pesos(total)} ")
                      + f"({texto_periodo(desde, hasta).lower()})."]
            if especiales:
                partes.append("Precio especial" + (" (solo este corte)" if solo_este else " (también para sus próximos cortes)")
                              + ": " + ", ".join(f"{actividades[a]['nombre']} {pesos(v)}"
                                                 for a, v in especiales.items()) + ".")
            if pagos_ayud:
                partes.append("Ayudantes: " + ", ".join(f"{a['nombre']} {pesos(a['valor'])}" for a in pagos_ayud) + ".")
            if otros:
                partes.append(", ".join(f"{TEXTO_DESC[c]} {pesos(v)}" for c, v in otros.items()) + ".")
            ss.corte_ok = " ".join(partes)
            ss.corte_n = n + 1
            _cerrar_edicion()
            st.rerun()
        except db.ErrorApp as e:
            st.error(f"No se guardó el corte: {e}")


anotar = st.dialog("Anotar corte", width="medium")(_ventana)
editar = st.dialog("Editar corte", width="medium", on_dismiss=_cerrar_edicion)(_ventana)

# --- Corregir un corte (se llega aquí desde Historial, Lo anotado o el botón «Editar» de la cuadrilla) ---
if eid := st.session_state.get("editar_corte"):
    previo = db.corte_completo(eid)
    if previo and db.puede_editar(previo):
        trab_todos = {t["id"]: t for t in db.trabajadores(solo_activos=False)}
        obra_previo = next(o for o in db.obras(solo_activas=False) if o["id"] == previo["obra_id"])
        fecha = date.fromisoformat(previo["fecha_corte"])
        editar(trab_todos[previo["oficial_id"]], obra_previo, previo)
    else:
        _cerrar_edicion()
        st.warning("Ese corte ya no se puede editar (ya fue corregido o anulado, o pasaron más de 24 horas). "
                   "Pídele al gerente que lo corrija.", icon=":material/lock:")


# --- Obra y día ------------------------------------------------------------------
if len(obras) > 1:
    obra = st.selectbox("Obra", obras, format_func=lambda o: f"{o['nombre']} · {o['tipo_contrato']}", key="cq_obra")
else:
    obra = obras[0]
    st.markdown(f"**{obra['nombre']}** · {obra['tipo_contrato']}")

fecha_base = st.session_state.get("cq_fecha", hoy)
lunes = fecha_base - timedelta(days=fecha_base.weekday())
dias = [lunes + timedelta(days=i) for i in range(7)]
dias = [d for d in dias if d <= hoy and (d.weekday() < 6 or d == fecha_base)]  # domingo solo si se eligió
c_dias, c_otra = st.columns([5, 1], vertical_alignment="bottom")
def _dia(d):
    return "Hoy" if d == hoy else "Ayer" if d == hoy - timedelta(days=1) else texto_dia(d)


fecha = c_dias.segmented_control("¿De qué día es el corte?", dias, format_func=_dia, default=fecha_base,
                                 required=True, key=f"cq_dia_{lunes.isoformat()}", width="stretch")
with c_otra.popover("Otro día", icon=":material/calendar_month:", width="stretch"):
    otra = st.date_input("Fecha del corte", value=fecha, max_value=hoy, format="DD/MM/YYYY", key="cq_otra")
    if st.button("Ir a esa fecha", width="stretch"):
        st.session_state.cq_fecha = otra
        st.rerun()
fecha = fecha or fecha_base
st.markdown(f'<div class="cg-fecha">Cortes del <b>{texto_fecha_larga(fecha)}</b></div>', unsafe_allow_html=True)

# --- Precios: sin ellos no se puede calcular el corte -------------------------------
precios_obra_hoy = db.tarifas_vigentes(obra["id"], None, fecha)
if not precios_obra_hoy:
    tarifas = db.tarifas_de_obra(obra["id"])
    if tarifas:
        inicio = min(t["vigente_desde"] for t in tarifas)
        st.warning(f"Los precios de esta obra aplican desde el **{date.fromisoformat(inicio).strftime('%d/%m/%Y')}** "
                   f"y elegiste el **{fecha.strftime('%d/%m/%Y')}**. Elige otro día"
                   + (" o carga precios desde una fecha anterior en **Obras y precios**." if puede_cargar
                      else " o pídele al gerente que revise los precios."), icon=":material/event:")
    elif puede_cargar:
        st.info("Para anotar qué hizo cada oficial y cuánto, primero se necesitan los **precios de esta obra**: "
                "con ellos la app calcula el valor del corte. Cárgalos aquí mismo; solo se hace una vez.", icon=":material/sell:")
        precios_obra(obra, "corte_precios", "corte_ok")
    else:
        st.warning("Esta obra todavía no tiene precios. Pídele al gerente que los cargue en **Obras y precios**; "
                   "sin ellos la app no puede calcular el valor del corte.", icon=":material/sell:")
    st.stop()

# --- Cuadrilla --------------------------------------------------------------------
de_la_obra = db.oficiales(obra_id=obra["id"])
otras = st.session_state.get("cq_todos", not de_la_obra)
lista = db.oficiales() if otras else de_la_obra
if not lista:
    st.warning("No hay oficiales que se paguen por corte. Créalos en **Trabajadores** o impórtalos.")
    st.stop()

trab_por_id = {t["id"]: t for t in db.trabajadores(solo_activos=False)}
equipos = db.equipos_habituales()
cortes_dia = [c for c in db.cortes(fecha, fecha, obra["nombre"]) if not c["anulado"]]
por_oficial: dict[str, list] = {}
for c in cortes_dia:
    por_oficial.setdefault(c["oficial_id"], []).append(c)

con_corte = sum(1 for t in lista if t["id"] in por_oficial)
faltan = len(lista) - con_corte
avance = round(100 * con_corte / len(lista)) if lista else 0
st.markdown(f'<div class="cg-avance"><div class="fila"><span><b>{con_corte} de {len(lista)}</b> oficiales anotados'
            + (f' · faltan {faltan}' if faltan else ' · ¡están todos!') + f'</span><b>{avance} %</b></div>'
            f'<div class="barra"><div style="width:{avance}%"></div></div></div>', unsafe_allow_html=True)

if len(lista) > 8:  # la búsqueda va después de la barra, para que el avance sea de toda la cuadrilla
    buscar = st.text_input("Buscar oficial", placeholder="Escribe un nombre…", key="cq_buscar")
    lista = [t for t in lista if buscar.lower() in nombre(t).lower()]
    if not lista:
        st.info("Ningún oficial coincide con esa búsqueda.")

for t in lista:
    hechos = por_oficial.get(t["id"], [])
    equipo = [nombre(trab_por_id[i]).split()[0] for i in equipos.get(t["id"], []) if i in trab_por_id]
    sub = ("Con " + ", ".join(equipo)) if equipo else "Sin ayudante habitual"
    if t.get("obra_id") != obra["id"]:
        sub += f" · de {t.get('obra_nombre') or 'otra obra'}"
    # En el computador: nombre a la izquierda y botón a la derecha. En el celular el botón va debajo (ver ESTILO).
    with st.container(border=True, horizontal=True, vertical_alignment="center", gap="medium", key=f"ofi_{t['id']}"):
        with st.container(width="stretch"):
            if hechos:
                total_dia = sum(float(c["total"]) for c in hechos)
                fila_oficial(nombre(t), sub, pesos(total_dia),
                             "✓ Ya anotado" if len(hechos) == 1 else f"✓ {len(hechos)} cortes anotados")
            else:
                fila_oficial(nombre(t), sub, None, "Falta anotar")
        editable = [c for c in hechos if db.puede_editar(c)]
        if editable:  # corrige el último corte que anotó ese día
            if st.button("Editar", key=f"editar_{t['id']}", icon=":material/edit_note:", width=130,
                         help="Corrige el último corte que se le anotó este día"):
                st.session_state.editar_corte = editable[0]["id"]
                st.rerun()
        if st.button("Otro corte" if hechos else "Anotar corte", key=f"anotar_{t['id']}",
                     icon=":material/add:" if hechos else ":material/edit:",
                     type="secondary" if hechos else "primary", width=150 if hechos else 200):
            anotar(t, obra)

with st.expander("¿No aparece el oficial que buscas?"):
    st.toggle("Mostrar también los oficiales de otras obras", value=otras, key="cq_todos",
              help="Para cuando un oficial de otra obra vino a trabajar aquí.")
    st.caption("Si no es de ninguna obra, pídele al gerente que lo agregue en Trabajadores.")
