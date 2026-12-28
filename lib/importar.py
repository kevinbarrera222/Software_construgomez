"""Lectura de los Excel de personal de Construgomez JLK.

1. Relación de personal por obra ("NOVEDADES DE OBRA"): una fila por trabajador
   con cédula, nombres, apellidos, cargo, fecha de ingreso, activo, traslado,
   fecha de retiro y novedades. Puede tener varias hojas (una por frente).
2. Base de datos general de empleados (opcional): se usa para completar
   teléfono, dirección, EPS y fondo de pensión, cruzando por cédula.

Solo se toman los datos que la app necesita. No se importan salarios, fechas de
nacimiento ni liquidaciones (principio de minimización de la Ley 1581 de 2012).
"""
import re
import unicodedata
from datetime import date, datetime

import openpyxl

# Cargo en el Excel -> (cargo en la app, forma de pago)
CARGOS_CORTE = {"OFICIAL": "Oficial", "AYUDANTE": "Ayudante", "ANCLADOR": "Anclador", "CORTADOR": "Cortador"}
MINUSCULAS = {"de", "del", "la", "las", "los", "y", "e"}


def _norm(texto) -> str:
    """'  Fecha de Ingreso ' -> 'FECHA DE INGRESO' (sin tildes ni espacios dobles)."""
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().upper()


def cedula(valor) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, float):
        valor = int(valor)
    digitos = re.sub(r"\D", "", str(valor))
    return digitos if 5 <= len(digitos) <= 12 else None


def titulo(texto) -> str:
    """'JUAN DE DIOS' -> 'Juan de Dios'."""
    palabras = str(texto or "").strip().lower().split()
    return " ".join(p if (i and p in MINUSCULAS) else p.capitalize() for i, p in enumerate(palabras))


def fecha(valor) -> str | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    m = re.match(r"^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})", str(valor))
    if m:
        d, mth, y = map(int, m.groups())
        try:
            return date(y, mth, d).isoformat()
        except ValueError:
            return None
    return None


def _texto(valor) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, float) and valor == int(valor):
        valor = int(valor)
    t = re.sub(r"\s+", " ", str(valor)).strip()
    return t or None


def _buscar_encabezado(ws, requeridas: list[str], max_filas=20):
    """Devuelve (fila, {NOMBRE_COLUMNA: índice}) de la primera fila que tenga todas las columnas."""
    for i, fila in enumerate(ws.iter_rows(min_row=1, max_row=max_filas, values_only=True), start=1):
        cols = {}
        for j, v in enumerate(fila):
            n = _norm(v)
            if n and n not in cols:  # se queda con la primera vez que aparece
                cols[n] = j
        if all(any(r in c for c in cols) for r in requeridas):
            return i, cols
    return None, None


def _col(cols: dict, *claves) -> int | None:
    for clave in claves:
        for nombre, j in cols.items():
            if clave in nombre:
                return j
    return None


def _dato_junto_a(ws, etiqueta: str, max_filas=10) -> str | None:
    """Valor escrito a la derecha de una etiqueta como 'NOMBRE DE LA OBRA:'."""
    for fila in ws.iter_rows(min_row=1, max_row=max_filas, values_only=True):
        for j, v in enumerate(fila):
            if etiqueta in _norm(v):
                for w in fila[j + 1:]:
                    if _texto(w):
                        return _texto(w)
    return None


# ---------------------------------------------------------------------------
# 1. Relación de personal por obra
# ---------------------------------------------------------------------------
def leer_relacion_obra(archivo) -> dict:
    wb = openpyxl.load_workbook(archivo, data_only=True, read_only=False)
    resultado = {"obra": None, "mes": None, "responsable": None, "filas": [], "hojas": []}
    for ws in wb.worksheets:
        fila_enc, cols = _buscar_encabezado(ws, ["CEDULA", "CARGO"])
        if not fila_enc:
            continue
        resultado["hojas"].append(ws.title)
        resultado["obra"] = resultado["obra"] or _dato_junto_a(ws, "NOMBRE DE LA OBRA")
        resultado["mes"] = resultado["mes"] or _dato_junto_a(ws, "MES")
        resultado["responsable"] = resultado["responsable"] or _dato_junto_a(ws, "RESPONSABLE")
        c = {
            "cedula": _col(cols, "CEDULA"), "nombres": _col(cols, "NOMBRE"), "apellidos": _col(cols, "APELLIDO"),
            "cargo": _col(cols, "CARGO"), "ingreso": _col(cols, "INGRESO"), "activo": _col(cols, "ACTIVO"),
            "traslado": _col(cols, "TRASLADO"), "retiro": _col(cols, "RETIRO"), "novedad": _col(cols, "NOVEDAD"),
        }
        val = lambda fila, k: fila[c[k]] if c[k] is not None and c[k] < len(fila) else None  # noqa: E731
        for fila in ws.iter_rows(min_row=fila_enc + 1, values_only=True):
            ced = cedula(val(fila, "cedula"))
            if not ced or not _texto(val(fila, "nombres")):
                continue
            resultado["filas"].append({
                "cedula": ced, "nombres": _texto(val(fila, "nombres")), "apellidos": _texto(val(fila, "apellidos")),
                "cargo": _texto(val(fila, "cargo")), "fecha_ingreso": fecha(val(fila, "ingreso")),
                "activo_excel": _texto(val(fila, "activo")), "traslado": _texto(val(fila, "traslado")),
                "fecha_retiro": fecha(val(fila, "retiro")), "novedad": _texto(val(fila, "novedad")),
                "hoja": ws.title,
            })
    if not resultado["hojas"]:
        raise ValueError("No encontré una tabla con las columnas CÉDULA y CARGO. "
                         "¿Es la relación de personal de la obra?")
    return resultado


# ---------------------------------------------------------------------------
# 2. Base de datos general de empleados
# ---------------------------------------------------------------------------
def leer_base_general(archivo) -> dict[str, dict]:
    wb = openpyxl.load_workbook(archivo, data_only=True)
    base: dict[str, dict] = {}
    for ws in wb.worksheets:
        fila_enc, cols = _buscar_encabezado(ws, ["IDENTIFICACION", "CARGO"])
        if not fila_enc:
            continue
        c = {
            "cedula": _col(cols, "IDENTIFICACION"), "ape1": _col(cols, "PRIMER APELLIDO"),
            "ape2": _col(cols, "SEGUNDO APELLIDO"), "nom1": _col(cols, "PRIMER NOMBRE"),
            "nom2": _col(cols, "OTROS NOMBRES"), "direccion": _col(cols, "DIRECCION"),
            "celular": _col(cols, "CELULAR"), "fijo": _col(cols, "FIJO"), "salud": _col(cols, "SALUD"),
            "pension": _col(cols, "PENSION"), "cargo": _col(cols, "CARGO"),
        }
        val = lambda fila, k: fila[c[k]] if c[k] is not None and c[k] < len(fila) else None  # noqa: E731
        for fila in ws.iter_rows(min_row=fila_enc + 1, values_only=True):
            ced = cedula(val(fila, "cedula"))
            if not ced:
                continue
            base[ced] = {
                "nombres": " ".join(x for x in (_texto(val(fila, "nom1")), _texto(val(fila, "nom2"))) if x),
                "apellidos": " ".join(x for x in (_texto(val(fila, "ape1")), _texto(val(fila, "ape2"))) if x),
                "telefono": _texto(val(fila, "celular")) or _texto(val(fila, "fijo")),
                "direccion": _texto(val(fila, "direccion")), "eps": _texto(val(fila, "salud")),
                "fondo_pension": _texto(val(fila, "pension")), "cargo": _texto(val(fila, "cargo")),
            }
    if not base:
        raise ValueError("No encontré una tabla con la columna NÚMERO DE IDENTIFICACIÓN en la base general.")
    return base


# ---------------------------------------------------------------------------
# 3. Unir y convertir al formato de la app
# ---------------------------------------------------------------------------
def preparar_trabajadores(relacion: dict, base: dict | None = None, hoy: date | None = None):
    """Devuelve (trabajadores para guardar, avisos)."""
    hoy = hoy or date.today()
    base = base or {}
    trabajadores, avisos, vistos = [], [], set()
    for f in relacion["filas"]:
        if f["cedula"] in vistos:
            avisos.append(f"Cédula {f['cedula']} repetida en el archivo: se usa la primera.")
            continue
        vistos.add(f["cedula"])
        b = base.get(f["cedula"], {})
        cargo_x = _norm(f["cargo"] or b.get("cargo"))
        cargo = CARGOS_CORTE.get(cargo_x) or (cargo_x if len(cargo_x) <= 4 else titulo(cargo_x)) or "Otro"
        forma = "corte" if cargo_x in CARGOS_CORTE else "jornal"
        notas = []
        if f["novedad"]:
            notas.append(f["novedad"])
            if "POR DIAS" in _norm(f["novedad"]):
                forma = "jornal"
        if f["traslado"]:
            notas.append(f"Traslado: {f['traslado']}")
        retirado = (f["fecha_retiro"] is not None and f["fecha_retiro"] <= hoy.isoformat()) \
            or _norm(f["activo_excel"]) in ("NO", "N", "INACTIVO", "RETIRADO")
        if base and not b:
            avisos.append(f"{titulo(f['nombres'])} {titulo(f['apellidos'])} ({f['cedula']}) no está en la base general: "
                          "queda sin teléfono, dirección ni seguridad social.")
        elif b and b.get("nombres") and _norm(f["nombres"]).split()[0] != _norm(b["nombres"]).split()[0]:
            avisos.append(f"Cédula {f['cedula']}: el nombre es '{titulo(f['nombres'])}' en la obra y "
                          f"'{titulo(b['nombres'])}' en la base general. Se usa el de la obra.")
        trabajadores.append({
            "cedula": f["cedula"], "nombres": titulo(f["nombres"]), "apellidos": titulo(f["apellidos"]),
            "cargo": cargo, "forma_pago": forma, "telefono": b.get("telefono"), "direccion": b.get("direccion"),
            "eps": b.get("eps"), "fondo_pension": b.get("fondo_pension"), "fecha_ingreso": f["fecha_ingreso"],
            "fecha_retiro": f["fecha_retiro"], "observaciones": "; ".join(notas) or None, "activo": not retirado,
        })
    return trabajadores, avisos
