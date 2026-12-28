"""Puerta de entrada a los datos. Las pantallas SOLO usan este archivo.

Decide sola qué base de datos usar, según .streamlit/secrets.toml:
  - SUPABASE_URL = "..."   ->  "supabase": datos reales en la nube.
  - MODO = "local"         ->  "local":    datos reales en datos/construgomez.db
                                           (solo en tu computador, no se sube a GitHub).
  - (nada)                 ->  "demo":     base de PRUEBA con datos inventados.

Las dos bases tienen las mismas funciones, así que las pantallas no cambian
cuando se pase de la prueba a Supabase.
"""
from datetime import date

import os

import streamlit as st

from lib.errores import ErrorApp  # noqa: F401  (las páginas usan db.ErrorApp)

ROLES = ("coordinador", "gerente", "secretaria")


def modo() -> str:
    """'supabase', 'local' o 'demo'."""
    if os.environ.get("CONSTRUGOMEZ_MODO") in ("demo", "local"):
        return os.environ["CONSTRUGOMEZ_MODO"]
    try:
        if st.secrets.get("SUPABASE_URL"):
            return "supabase"
        if str(st.secrets.get("MODO", "")).lower() == "local":
            return "local"
    except Exception:  # no existe secrets.toml
        pass
    return "demo"


def _b():
    m = modo()
    if m == "supabase":
        from lib.backends import supabase_db as backend
    else:
        from lib.backends import sqlite_db as backend
        backend.usar(m)
    return backend


# ---------------------------------------------------------------------------
# Sesión
# ---------------------------------------------------------------------------
def iniciar_sesion(correo: str, clave: str) -> dict:
    perfil = _b().iniciar_sesion(correo, clave)
    st.session_state.perfil = perfil
    return perfil


def cerrar_sesion():
    try:
        _b().cerrar_sesion()
    finally:
        for k in list(st.session_state.keys()):
            del st.session_state[k]


def perfil_actual() -> dict | None:
    return st.session_state.get("perfil")


def hay_usuarios() -> bool:
    return _b().hay_usuarios()


def crear_primer_gerente(nombre: str, correo: str, clave: str) -> dict:
    perfil = _b().crear_primer_gerente(nombre, correo, clave)
    st.session_state.perfil = perfil
    return perfil


def usuarios() -> list[dict]:
    return _b().usuarios()


def crear_usuario(nombre: str, correo: str, clave: str, rol: str):
    return _b().crear_usuario(nombre, correo, clave, rol)


def crear_usuario_autorizado(nombre: str, correo: str, clave: str, rol: str,
                             correo_gerente: str, clave_gerente: str) -> dict:
    """Crea la cuenta (autorizada por un gerente) y entra con ella."""
    perfil = _b().crear_usuario_autorizado(nombre, correo, clave, rol, correo_gerente, clave_gerente)
    st.session_state.perfil = perfil
    return perfil


def cambiar_clave(usuario_id: str, clave: str):
    return _b().cambiar_clave(usuario_id, clave)


def cambiar_mi_clave(actual: str, nueva: str):
    return _b().cambiar_mi_clave(actual, nueva)


def cambiar_estado_usuario(usuario_id: str, activo: bool):
    return _b().cambiar_estado_usuario(usuario_id, activo)


def usuario_vigente(usuario_id: str) -> bool:
    return _b().usuario_vigente(usuario_id)


def buscar_bases_anteriores() -> list[dict]:
    if modo() != "local":
        return []
    return _b().buscar_bases_anteriores()


def traer_base(origen) -> list[str]:
    if modo() != "local":
        raise ErrorApp("Esto solo funciona con los datos reales guardados en el computador.")
    return _b().traer_base(origen)


def copia_de_seguridad() -> bytes:
    return _b().copia_de_seguridad()


def reiniciar_demo():
    """Solo en modo prueba: vuelve a crear la base con los datos inventados."""
    if modo() == "demo":
        _b().reiniciar()


# ---------------------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------------------
def obras(solo_activas=True) -> list[dict]:
    return _b().obras(solo_activas)


def crear_obra(datos: dict) -> str:
    """Crea la obra y devuelve su id."""
    return _b().crear_obra(datos)


def actualizar_obra(obra_id: str, datos: dict):
    return _b().actualizar_obra(obra_id, datos)


def trabajadores(solo_activos=True, forma_pago: str | None = None) -> list[dict]:
    return _b().trabajadores(solo_activos, forma_pago)


def oficiales(solo_activos=True, obra_id: str | None = None) -> list[dict]:
    """Trabajadores que se pagan por corte y no son ayudantes (de una obra, si se indica)."""
    return [t for t in trabajadores(solo_activos, "corte")
            if t["cargo"] != "Ayudante" and (obra_id is None or t.get("obra_id") == obra_id)]


def ayudantes(solo_activos=True, obra_id: str | None = None) -> list[dict]:
    return [t for t in trabajadores(solo_activos)
            if t["cargo"] == "Ayudante" and (obra_id is None or t.get("obra_id") == obra_id)]


def importar_trabajadores(filas: list[dict], obra_id: str | None) -> dict:
    return _b().importar_trabajadores(filas, obra_id)


def crear_trabajador(datos: dict):
    return _b().crear_trabajador(datos)


def actualizar_trabajador(trabajador_id: str, datos: dict):
    return _b().actualizar_trabajador(trabajador_id, datos)


def actividades() -> list[dict]:
    return _b().actividades()


def crear_actividad(nombre: str, unidad: str):
    return _b().crear_actividad(nombre, unidad)


def tarifas_de_obra(obra_id: str) -> list[dict]:
    return _b().tarifas_de_obra(obra_id)


def crear_tarifa(datos: dict):
    return _b().crear_tarifa(datos)


def tarifas_vigentes(obra_id: str, oficial_id: str | None, fecha: date) -> dict[str, float]:
    """Devuelve {actividad_id: valor} con la misma regla que usa la base de datos:
    primero el precio especial del oficial y, si no hay, el de la obra."""
    filas = [t for t in tarifas_de_obra(obra_id) if t["vigente_desde"] <= fecha.isoformat()]
    resultado: dict[str, float] = {}
    for especial in (True, False):
        for t in filas:  # vienen de la más reciente a la más antigua
            es_especial = t["trabajador_id"] is not None
            if especial and (not es_especial or t["trabajador_id"] != oficial_id):
                continue
            if not especial and es_especial:
                continue
            resultado.setdefault(t["actividad_id"], float(t["valor_unitario"]))
    return resultado


# ---------------------------------------------------------------------------
# Registros del día a día
# ---------------------------------------------------------------------------
def registrar_corte(obra_id, oficial_id, ayudante_id, fecha: date, items: list[dict],
                    descuento: float = 0, observaciones: str | None = None,
                    ayudantes: list[dict] | None = None, desde: date | None = None,
                    precios_especiales: dict | None = None, otros: dict | None = None,
                    reemplaza: str | None = None) -> str:
    """fecha = hasta qué día cubre el corte (define precios y quincena); desde = desde qué día.
    ayudantes = [{"id", "valor"}]: lo que el oficial le paga a cada ayudante de su corte.
    precios_especiales = {actividad_id: valor}: precio distinto al de la obra para este oficial.
    otros = {"salud": valor, "caspete": valor}: descuentos al oficial en este corte.
    reemplaza = id del corte que se corrige (queda anulado como «Corregido»)."""
    return _b().registrar_corte(obra_id, oficial_id, ayudante_id, fecha, items, descuento, observaciones,
                                ayudantes=ayudantes, desde=desde, precios_especiales=precios_especiales,
                                otros=otros, reemplaza=reemplaza)


def puede_editar(corte: dict) -> bool:
    """Gerente: cualquier corte. Los demás: el corte que anotaron, durante las primeras 24 horas."""
    return _b().puede_editar(corte)


def corte_completo(corte_id: str) -> dict | None:
    return _b().corte_completo(corte_id)


def otros_descuentos_de_corte(corte_id: str) -> dict:
    """{"salud": valor, "caspete": valor} del corte (solo los que tiene)."""
    return _b().otros_descuentos_de_corte(corte_id)


def precios_especiales_recientes(dias: int = 15) -> list[dict]:
    return _b().precios_especiales_recientes(dias)


def crear_ayudante_rapido(nombres: str, apellidos: str, cedula: str, obra_id: str | None) -> dict:
    return _b().crear_ayudante_rapido(nombres, apellidos, cedula, obra_id)


def equipos_habituales() -> dict:
    return _b().equipos_habituales()


def ayudantes_de_corte(corte_id: str) -> list[dict]:
    return _b().ayudantes_de_corte(corte_id)


def pagos_ayudantes(desde: date, hasta: date) -> list[dict]:
    return _b().pagos_ayudantes(desde, hasta)


def ultimo_corte_hasta(oficial_id: str):
    return _b().ultimo_corte_hasta(oficial_id)


def cortes_que_se_cruzan(oficial_id: str, desde: date, hasta: date) -> list[dict]:
    return _b().cortes_que_se_cruzan(oficial_id, desde, hasta)


def registrar_anticipo(datos: dict):
    return _b().registrar_anticipo(datos)


def anular_corte(corte_id: str, motivo: str):
    return _b().anular_corte(corte_id, motivo)


# ---------------------------------------------------------------------------
# Consultas para historial y panel
# ---------------------------------------------------------------------------
def cortes(desde: date | None = None, hasta: date | None = None,
           obra: str | None = None, oficial_id: str | None = None) -> list[dict]:
    return _b().cortes(desde, hasta, obra, oficial_id)


def ayudantes_habituales() -> dict:
    """{oficial_id: ayudante_id}: el ayudante con el que se registró su último corte."""
    return _b().ayudantes_habituales()


def detalle_corte(corte_id: str) -> list[dict]:
    return _b().detalle_corte(corte_id)


def descuento_de_corte(corte_id: str) -> float:
    return _b().descuento_de_corte(corte_id)


def pagos_quincena(quincena: date | None = None) -> list[dict]:
    return _b().pagos_quincena(quincena)


def pagos_del_anio(anio: int) -> list[dict]:
    return _b().pagos_del_anio(anio)


def saldos_anticipos() -> list[dict]:
    return _b().saldos_anticipos()


def saldo_anticipo(trabajador_id: str) -> float:
    return _b().saldo_anticipo(trabajador_id)


def alertas_alturas() -> list[dict]:
    return _b().alertas_alturas()


def sitios_de_corte(corte_id: str) -> list[dict]:
    return _b().sitios_de_corte(corte_id)


def sitios_entre(desde: date, hasta: date) -> list[dict]:
    return _b().sitios_entre(desde, hasta)


def lugares_usados(obra_id: str) -> list[str]:
    return _b().lugares_usados(obra_id)


# --- Ahorros (retenido) ------------------------------------------------------------
def ahorros(anio: int | None = None) -> list[dict]:
    """Por trabajador: retenido (en el año si se indica), entregado y saldo que se le debe."""
    return _b().ahorros(anio)


def ahorro_de(trabajador_id: str) -> float:
    return _b().ahorro_de(trabajador_id)


def ultimo_retenido(oficial_id: str) -> float:
    return _b().ultimo_retenido(oficial_id)


def entregar_ahorro(trabajador_id: str, valor: float, fecha: date, observaciones: str | None = None):
    return _b().entregar_ahorro(trabajador_id, valor, fecha, observaciones)


# --- Base de datos en Excel --------------------------------------------------------
def datos_para_excel(desde: date | None = None, hasta: date | None = None) -> dict:
    """Todo para el Excel (cortes, detalle, sitios, ayudantes, anticipos, ahorros, trabajadores, precios)."""
    return _b().datos_para_excel(desde, hasta)


def quincenas_con_cortes() -> list[str]:
    return _b().quincenas_con_cortes()
