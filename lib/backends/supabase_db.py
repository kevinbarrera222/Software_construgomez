"""Base de datos REAL: Supabase (PostgreSQL en la nube).

Se usa cuando existe .streamlit/secrets.toml con SUPABASE_URL y SUPABASE_ANON_KEY.
Tiene exactamente las mismas funciones que sqlite_db.py.
"""
from datetime import date

import streamlit as st

from lib.errores import ErrorApp


# ---------------------------------------------------------------------------
# Conexión y sesión
# ---------------------------------------------------------------------------
def cliente():
    from supabase import create_client  # se importa solo si se usa Supabase

    # Cada usuario tiene SU propio cliente guardado en su sesión.
    # (No usar st.cache_resource aquí: se compartiría la sesión entre usuarios.)
    if "sb" not in st.session_state:
        st.session_state.sb = create_client(
            st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"]
        )
    return st.session_state.sb


def _ejecutar(consulta):
    try:
        return consulta.execute().data
    except Exception as e:  # errores de PostgREST / red
        msg = getattr(e, "message", None) or str(e)
        raise ErrorApp(msg) from e


def iniciar_sesion(correo: str, clave: str) -> dict:
    sb = cliente()
    try:
        r = sb.auth.sign_in_with_password({"email": correo.strip(), "password": clave})
    except Exception as e:
        raise ErrorApp("Correo o contraseña incorrectos.") from e
    perfil = _ejecutar(sb.table("perfiles").select("*").eq("id", r.user.id))
    if not perfil:
        sb.auth.sign_out()
        raise ErrorApp("Tu usuario no tiene un rol asignado. Pídele al gerente que te lo asigne.")
    return perfil[0]


def cerrar_sesion():
    try:
        cliente().auth.sign_out()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------------------
def obras(solo_activas=True) -> list[dict]:
    q = cliente().table("obras").select("*").order("nombre")
    if solo_activas:
        q = q.eq("activa", True)
    return _ejecutar(q)


def crear_obra(datos: dict) -> str:
    return _ejecutar(cliente().table("obras").insert(datos))[0]["id"]


def actualizar_obra(obra_id: str, datos: dict):
    return _ejecutar(cliente().table("obras").update(datos).eq("id", obra_id))


def trabajadores(solo_activos=True, forma_pago: str | None = None) -> list[dict]:
    q = cliente().table("trabajadores").select("*, obras(nombre)").order("nombres")
    if solo_activos:
        q = q.eq("activo", True)
    if forma_pago:
        q = q.eq("forma_pago", forma_pago)
    filas = _ejecutar(q)
    for f in filas:
        f["obra_nombre"] = (f.pop("obras", None) or {}).get("nombre")
    return filas


def importar_trabajadores(filas: list[dict], obra_id: str | None) -> dict:
    """Crea o actualiza por cédula (upsert) y asigna la obra."""
    existentes = {t["cedula"] for t in _ejecutar(cliente().table("trabajadores").select("cedula"))}
    registros = []
    for f in filas:
        r = {k: v for k, v in f.items() if v is not None and v != ""}
        if obra_id:
            r["obra_id"] = obra_id
        registros.append(r)
    if registros:
        _ejecutar(cliente().table("trabajadores").upsert(registros, on_conflict="cedula"))
    nuevos = sum(1 for f in filas if f["cedula"] not in existentes)
    return {"nuevos": nuevos, "actualizados": len(filas) - nuevos}


# Los usuarios de Supabase se crean en Authentication (ver sql/03_usuarios.sql)
def hay_usuarios() -> bool:
    return True


def usuarios() -> list[dict]:
    return _ejecutar(cliente().table("perfiles").select("id, nombre, rol").order("rol"))


def crear_primer_gerente(nombre, correo, clave):
    raise ErrorApp("En Supabase los usuarios se crean en Authentication > Users.")


def crear_usuario(nombre, correo, clave, rol):
    raise ErrorApp("En Supabase los usuarios se crean en Authentication > Users y el rol con sql/03_usuarios.sql.")


def crear_usuario_autorizado(nombre, correo, clave, rol, correo_gerente, clave_gerente):
    raise ErrorApp("En Supabase los usuarios se crean en Authentication > Users.")


def usuario_vigente(usuario_id) -> bool:
    return True  # en Supabase el acceso se controla en Authentication


def cambiar_mi_clave(actual, nueva):
    raise ErrorApp("En Supabase la contraseña se cambia en Authentication > Users.")


def cambiar_estado_usuario(usuario_id, activo):
    raise ErrorApp("En Supabase los usuarios se desactivan en Authentication > Users.")


def copia_de_seguridad() -> bytes:
    raise ErrorApp("En Supabase las copias de seguridad se hacen desde el panel de Supabase.")


def cambiar_clave(usuario_id, clave):
    raise ErrorApp("En Supabase la contraseña se cambia en Authentication > Users.")


def crear_trabajador(datos: dict):
    return _ejecutar(cliente().table("trabajadores").insert(datos))


def actualizar_trabajador(trabajador_id: str, datos: dict):
    return _ejecutar(cliente().table("trabajadores").update(datos).eq("id", trabajador_id))


def actividades() -> list[dict]:
    return _ejecutar(cliente().table("actividades").select("*").order("nombre"))


def crear_actividad(nombre: str, unidad: str):
    return _ejecutar(cliente().table("actividades").insert({"nombre": nombre, "unidad": unidad}))


def tarifas_de_obra(obra_id: str) -> list[dict]:
    return _ejecutar(
        cliente().table("tarifas").select("*").eq("obra_id", obra_id).order("vigente_desde", desc=True)
    )


def crear_tarifa(datos: dict):
    return _ejecutar(cliente().table("tarifas").insert(datos))


# ---------------------------------------------------------------------------
# Registros del día a día
# ---------------------------------------------------------------------------
def registrar_corte(obra_id, oficial_id, ayudante_id, fecha: date, items: list[dict],
                    descuento: float = 0, observaciones: str | None = None,
                    ayudantes: list[dict] | None = None, desde: date | None = None,
                    precios_especiales: dict | None = None, otros: dict | None = None,
                    reemplaza: str | None = None) -> str:
    # Pendiente en Supabase: varios ayudantes con su pago, el periodo y precios especiales desde el corte.
    if precios_especiales:
        raise ErrorApp("En Supabase los precios especiales se cargan en Obras y precios.")
    if ayudantes:
        ayudante_id = ayudantes[0]["id"]
    return _ejecutar(cliente().rpc("registrar_corte", {
        "p_obra": obra_id,
        "p_oficial": oficial_id,
        "p_ayudante": ayudante_id,
        "p_fecha": fecha.isoformat(),
        "p_items": items,
        "p_descuento": descuento,
        "p_obs": observaciones or None,
    }))


def registrar_anticipo(datos: dict):
    return _ejecutar(cliente().table("anticipos").insert(datos))


def anular_corte(corte_id: str, motivo: str):
    return _ejecutar(cliente().table("cortes_anulados").insert({"corte_id": corte_id, "motivo": motivo}))


# ---------------------------------------------------------------------------
# Consultas para historial y panel
# ---------------------------------------------------------------------------
def cortes(desde: date | None = None, hasta: date | None = None,
           obra: str | None = None, oficial_id: str | None = None) -> list[dict]:
    q = cliente().table("v_cortes").select("*").order("fecha_corte", desc=True).order("recibido_en", desc=True)
    if desde:
        q = q.gte("fecha_corte", desde.isoformat())
    if hasta:
        q = q.lte("fecha_corte", hasta.isoformat())
    if obra:
        q = q.eq("obra", obra)
    if oficial_id:
        q = q.eq("oficial_id", oficial_id)
    return _ejecutar(q)


def ayudantes_habituales() -> dict:
    filas = _ejecutar(cliente().table("v_cortes").select("oficial_id, ayudante_id, anulado")
                      .order("recibido_en", desc=True).limit(3000))
    habituales = {}
    for f in filas:
        if not f.get("anulado"):
            habituales.setdefault(f["oficial_id"], f.get("ayudante_id"))
    return habituales


def detalle_corte(corte_id: str) -> list[dict]:
    return _ejecutar(
        cliente().table("cortes_detalle").select("cantidad, valor_unitario, total, actividades(nombre, unidad)")
        .eq("corte_id", corte_id)
    )


def descuento_de_corte(corte_id: str) -> float:
    filas = _ejecutar(cliente().table("anticipos").select("valor").eq("corte_id", corte_id).eq("tipo", "descuento"))
    return sum(float(f["valor"]) for f in filas)


def pagos_quincena(quincena: date | None = None) -> list[dict]:
    q = cliente().table("v_pagos_quincena_neto").select("*").order("quincena", desc=True).order("oficial")
    if quincena:
        q = q.eq("quincena", quincena.isoformat())
    return _ejecutar(q)


def pagos_del_anio(anio: int) -> list[dict]:
    return _ejecutar(
        cliente().table("v_pagos_quincena_neto").select("*")
        .gte("quincena", f"{anio}-01-01").lte("quincena", f"{anio}-12-31")
    )


def saldos_anticipos() -> list[dict]:
    return _ejecutar(cliente().table("v_saldo_anticipos").select("*").neq("saldo", 0).order("trabajador"))


def saldo_anticipo(trabajador_id: str) -> float:
    filas = _ejecutar(cliente().table("v_saldo_anticipos").select("saldo").eq("trabajador_id", trabajador_id))
    return float(filas[0]["saldo"]) if filas else 0.0


def alertas_alturas() -> list[dict]:
    return _ejecutar(cliente().table("v_alertas_alturas").select("*"))


def crear_ayudante_rapido(nombres, apellidos, cedula, obra_id):
    raise ErrorApp("En Supabase los ayudantes nuevos se crean en Trabajadores.")


def equipos_habituales() -> dict:
    return {k: [v] if v else [] for k, v in ayudantes_habituales().items()}


def ayudantes_de_corte(corte_id) -> list[dict]:
    return []


def pagos_ayudantes(desde, hasta) -> list[dict]:
    return []


def ultimo_corte_hasta(oficial_id):
    return None


def cortes_que_se_cruzan(oficial_id, desde, hasta) -> list[dict]:
    return []


def precios_especiales_recientes(dias: int = 15) -> list[dict]:
    return []


def sitios_de_corte(corte_id) -> list[dict]:
    return []


def sitios_entre(desde, hasta) -> list[dict]:
    return []


def lugares_usados(obra_id) -> list[str]:
    return []


def puede_editar(corte) -> bool:  # pendiente en Supabase
    return False


def corte_completo(corte_id):
    return None


def otros_descuentos_de_corte(corte_id) -> dict:
    return {}


def ahorros(anio=None) -> list[dict]:  # pendiente en Supabase
    return []


def ahorro_de(trabajador_id) -> float:
    return 0.0


def ultimo_retenido(oficial_id) -> float:
    return 0.0


def entregar_ahorro(trabajador_id, valor, fecha, observaciones=None):
    raise ErrorApp("Los ahorros todavía no están disponibles en la versión en la nube.")


def datos_para_excel(desde=None, hasta=None) -> dict:
    raise ErrorApp("La descarga en Excel todavía no está disponible en la versión en la nube.")


def quincenas_con_cortes() -> list[str]:
    return []
