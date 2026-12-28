"""Excel con toda la información de los cortes, organizada por quincena.

Se arma en memoria (no queda ningún archivo en el computador) y se descarga desde el Panel.
"""
from __future__ import annotations

import io
from datetime import date, datetime

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from lib.ui import fin_quincena, texto_quincena

MARINO = "0B2545"
DINERO = '"$" #,##0'
FECHA = "DD/MM/YYYY"
UNIDADES = {"m2": "m²", "ml": "ml", "und": "und"}
TIPO_ANTICIPO = {"anticipo": "Anticipo entregado", "descuento": "Descontado en un corte"}
COLS_PLATA = ["Valor del corte", "Para ayudantes", "Descuento anticipo", "Salud", "Caspete", "Retenido (ahorro)",
              "Recibe el oficial"]


def _f(texto):
    """'2026-12-01' -> date (para que Excel la trate como fecha)."""
    if texto is None or (not isinstance(texto, str) and pd.isna(texto)) or not str(texto).strip():
        return None
    try:
        return date.fromisoformat(str(texto)[:10])
    except ValueError:  # una fecha mal escrita no debe dañar la descarga
        return None


def _q(texto) -> str:
    d = _f(texto)
    return texto_quincena(d) if d else ""


def _num(v) -> float:
    return float(v or 0)


def _cortes(datos: dict) -> pd.DataFrame:
    filas = []
    for c in datos["cortes"]:
        total, ayud = _num(c["total"]), _num(c["pago_ayudantes"])
        desc, salud, caspete, ret = (_num(c["descuento_anticipo"]), _num(c["salud"]), _num(c["caspete"]),
                                     _num(c["retenido"]))
        filas.append({
            "_q": c["quincena"],
            "Quincena": _q(c["quincena"]),
            "Desde": _f(c["periodo_desde"]), "Hasta": _f(c["fecha_corte"]),
            "Obra": c["obra"], "Contrato": c["tipo_contrato"],
            "Oficial": c["oficial"], "Cédula": c["cedula"],
            "Actividades (cantidad y precio)": (c["actividades_texto"] or "").replace(" m2 ", " m² "),
            "Valor del corte": total,
            "Ayudantes (lo que les pagó)": c["ayudantes_texto"] or "",
            "Para ayudantes": ayud, "Descuento anticipo": desc, "Salud": salud, "Caspete": caspete,
            "Retenido (ahorro)": ret,
            "Recibe el oficial": total - ayud - desc - salud - caspete - ret,
            "Estado": c["estado"],
            "Motivo de anulación": c["motivo_anulacion"] or "",
            "Nota": c["observaciones"] or "",
            "Anotado por": c["anotado_por"] or "",
            "Anotado el": datetime.fromisoformat(c["recibido_en"]) if c.get("recibido_en") else None,
        })
    return pd.DataFrame(filas)


def _resumenes(cortes: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if cortes.empty:
        return pd.DataFrame(), pd.DataFrame()
    v = cortes[cortes["Estado"] == "Válido"]
    plata = COLS_PLATA
    por_q = (v.groupby(["_q", "Quincena"], as_index=False)
             .agg(**{"Cortes": ("Oficial", "size"), "Oficiales": ("Cédula", "nunique")}, **{c: (c, "sum") for c in plata})
             .sort_values("_q"))
    por_q = por_q.rename(columns={"Valor del corte": "Valor de los cortes", "Recibe el oficial": "Recibieron los oficiales"})
    por_of = (v.groupby(["_q", "Quincena", "Oficial", "Cédula"], as_index=False)
              .agg(**{"Obras": ("Obra", lambda s: ", ".join(sorted(set(s)))), "Cortes": ("Obra", "size")},
                   **{c: (c, "sum") for c in plata})
              .sort_values(["_q", "Oficial"]))
    por_of = por_of.rename(columns={"Valor del corte": "Valor de los cortes"})
    return por_q.drop(columns="_q"), por_of.drop(columns="_q")


def _tabla(filas: list[dict], columnas: dict, fechas=(), quincena=False) -> pd.DataFrame:
    """columnas: {campo: título}. Convierte fechas y agrega el texto de la quincena."""
    df = pd.DataFrame([{t: f.get(c) for c, t in columnas.items()} for f in filas], columns=list(columnas.values()))
    for col in fechas:
        if col in df:
            df[col] = df[col].map(_f)
    if quincena and "Quincena" in df:
        df["Quincena"] = df["Quincena"].map(_q)
    if "Unidad" in df:
        df["Unidad"] = df["Unidad"].map(lambda u: UNIDADES.get(u, u))
    return df


def _formato(hoja, df: pd.DataFrame):
    """Encabezado azul, filtros, primera fila fija, anchos, plata en pesos y fechas dd/mm/aaaa."""
    hoja.freeze_panes = "A2"
    if df.empty:
        return
    hoja.auto_filter.ref = hoja.dimensions
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=MARINO)
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    hoja.row_dimensions[1].height = 32
    for i, col in enumerate(df.columns, start=1):
        letra = get_column_letter(i)
        largo = max([len(str(col))] + [len(str(x)) for x in df[col].head(300).tolist() if x is not None])
        hoja.column_dimensions[letra].width = min(max(10, largo + 2), 48)
        nombre = str(col).lower()
        es_plata = any(p in nombre for p in ("valor", "ayudantes", "descuento", "salud", "caspete", "retenido",
                                             "recibe", "recibieron", "precio", "subtotal", "saldo", "entregado",
                                             "se le debe", "pagó")) and "(" not in nombre[:1]
        if col in ("Ayudantes (lo que les pagó)", "Actividades (cantidad y precio)"):
            es_plata = False
        for celda in hoja[letra][1:]:
            if isinstance(celda.value, (int, float)) and es_plata:
                celda.number_format = DINERO
            elif isinstance(celda.value, datetime):
                celda.number_format = "DD/MM/YYYY HH:MM"
            elif isinstance(celda.value, date):
                celda.number_format = FECHA


def armar_excel(datos: dict, titulo_periodo: str, quien: str) -> bytes:
    cortes = _cortes(datos)
    por_q, por_of = _resumenes(cortes)
    hojas = {}
    hojas["Léeme"] = pd.DataFrame({"Construgomez JLK · Cortes de obra": [
        f"Periodo: {titulo_periodo}",
        f"Descargado el {datetime.now().strftime('%d/%m/%Y %H:%M')} por {quien}",
        "",
        "Resumen por quincena: lo pagado en cada quincena (solo cortes válidos).",
        "Quincena por oficial: lo de cada oficial en cada quincena: valor, ayudantes, descuentos y lo que recibió.",
        "Cortes: cada corte con todo su detalle. Incluye los anulados y corregidos (columna Estado).",
        "Actividades, Sitios y Pagos a ayudantes: el detalle de cada corte, una fila por cosa.",
        "Anticipos, Saldos de anticipos, Ahorros y Entregas de ahorro: movimientos y saldos de cada trabajador.",
        "Trabajadores y Precios: datos de referencia (sin teléfonos, direcciones ni afiliaciones).",
        "",
        "Recibe el oficial = valor del corte − ayudantes − anticipo − salud − caspete − retenido.",
    ]})
    hojas["Resumen por quincena"] = por_q
    hojas["Quincena por oficial"] = por_of
    hojas["Cortes"] = cortes.drop(columns="_q") if not cortes.empty else cortes
    hojas["Actividades"] = _tabla(datos["detalle"], {
        "quincena": "Quincena", "periodo_desde": "Desde", "fecha_corte": "Hasta", "obra": "Obra", "oficial": "Oficial",
        "cedula": "Cédula", "actividad": "Actividad", "cantidad": "Cantidad", "unidad": "Unidad",
        "valor_unitario": "Precio unitario", "total": "Subtotal", "estado": "Estado del corte"},
        fechas=("Desde", "Hasta"), quincena=True)
    hojas["Sitios"] = _tabla(datos["sitios"], {
        "quincena": "Quincena", "fecha_corte": "Hasta", "obra": "Obra", "oficial": "Oficial", "actividad": "Actividad",
        "lugar": "Sitio", "cantidad": "Cantidad", "unidad": "Unidad", "estado": "Estado del corte"},
        fechas=("Hasta",), quincena=True)
    hojas["Pagos a ayudantes"] = _tabla(datos["ayudantes"], {
        "quincena": "Quincena", "fecha_corte": "Hasta", "obra": "Obra", "oficial": "Oficial", "ayudante": "Ayudante",
        "cedula_ayudante": "Cédula ayudante", "valor": "Le pagó el oficial", "estado": "Estado del corte"},
        fechas=("Hasta",), quincena=True)
    ant = _tabla(datos["anticipos"], {
        "fecha": "Fecha", "trabajador": "Trabajador", "cedula": "Cédula", "tipo": "Movimiento", "valor": "Valor",
        "obra": "Obra", "estado": "Estado", "observaciones": "Nota", "anotado_por": "Anotado por"}, fechas=("Fecha",))
    if not ant.empty:
        ant["Movimiento"] = ant["Movimiento"].map(lambda t: TIPO_ANTICIPO.get(t, t))
        ant.insert(1, "Quincena", ant["Fecha"].map(
            lambda d: texto_quincena(date(d.year, d.month, 1 if d.day <= 15 else 16)) if d else ""))
    hojas["Anticipos"] = ant
    hojas["Saldos de anticipos"] = _tabla(datos["saldos"], {"trabajador": "Trabajador", "saldo": "Saldo que debe"})
    hojas["Ahorros (retenido)"] = _tabla(datos["ahorros"], {
        "trabajador": "Trabajador", "retenido": "Retenido (total)", "veces": "Veces",
        "entregado": "Entregado", "saldo": "Se le debe"})
    hojas["Entregas de ahorro"] = _tabla(datos["entregas"], {
        "fecha": "Fecha", "trabajador": "Trabajador", "cedula": "Cédula", "valor": "Valor entregado",
        "observaciones": "Nota", "anotado_por": "Anotado por"}, fechas=("Fecha",))
    trab = _tabla(datos["trabajadores"], {
        "cedula": "Cédula", "nombres": "Nombres", "apellidos": "Apellidos", "cargo": "Cargo", "forma_pago": "Forma de pago",
        "obra": "Obra", "fecha_ingreso": "Ingreso", "fecha_retiro": "Retiro", "activo": "Activo"},
        fechas=("Ingreso", "Retiro"))
    if not trab.empty:
        trab["Activo"] = trab["Activo"].map(lambda a: "Sí" if a else "No")
        trab["Forma de pago"] = trab["Forma de pago"].map({"corte": "Por corte", "jornal": "Por día"}).fillna("")
    hojas["Trabajadores"] = trab
    hojas["Precios"] = _tabla(datos["precios"], {
        "obra": "Obra", "actividad": "Actividad", "unidad": "Unidad", "para": "Para", "valor_unitario": "Precio unitario",
        "vigente_desde": "Vigente desde"}, fechas=("Vigente desde",))

    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as xl:
        for nombre, df in hojas.items():
            df = df if not df.empty else pd.DataFrame({"(sin datos en este periodo)": []})
            df.to_excel(xl, sheet_name=nombre[:31], index=False)
            _formato(xl.sheets[nombre[:31]], df)
        lee = xl.sheets["Léeme"]
        lee.column_dimensions["A"].width = 110
        lee["A1"].font = Font(bold=True, color="FFFFFF", size=13)
    return salida.getvalue()


def periodo_de_quincena(inicio_iso: str) -> tuple[date, date]:
    ini = date.fromisoformat(inicio_iso)
    return ini, fin_quincena(ini)
