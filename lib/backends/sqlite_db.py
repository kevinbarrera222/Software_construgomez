"""Base de datos local SQLite. Tiene dos modos:

  - "demo"  -> datos/demo.db         con datos INVENTADOS (para mostrar la app).
  - "local" -> datos/construgomez.db con los datos REALES de la empresa, sin
               nada inventado. Ninguno de los dos archivos se sube a GitHub.

Tiene exactamente las mismas funciones que supabase_db.py y aplica las mismas
reglas del negocio:
  - El valor de cada actividad lo pone la base de datos (precio especial del
    oficial primero; si no hay, el de la obra).
  - Cortes, detalles, anticipos y anulaciones NO se pueden editar ni borrar
    (triggers), igual que en Supabase.
  - Solo gerente y secretaria editan catálogos; solo el gerente anula cortes.

Cada archivo se crea solo la primera vez que se abre la app.
"""
import hashlib
import hmac
import os
import secrets
import sqlite3
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st

from lib.errores import ErrorApp

RAIZ = Path(__file__).resolve().parents[2]
RUTAS = {
    "demo": Path(os.environ.get("CONSTRUGOMEZ_DEMO_DB", RAIZ / "datos" / "demo.db")),
    "local": Path(os.environ.get("CONSTRUGOMEZ_LOCAL_DB", RAIZ / "datos" / "construgomez.db")),
}
MODO = "demo"  # lo cambia lib/db.py con usar()
_lock = threading.Lock()

# Actividades reales (entrevista al coordinador). Se crean en la base real vacía.
ACTIVIDADES_BASE = [
    ("Pega de mampostería - ladrillo común", "m2"), ("Pega de mampostería - bloque", "m2"),
    ("Pega de mampostería - ladrillo fachada", "m2"), ("Vaciado de dovelas", "ml"), ("Anclajes", "und"),
    ("Revoque", "m2"), ("Friso", "m2"), ("Aplicación de Sismoflex (juntas)", "ml"),
    ("Vaciado de lagrimales", "ml"), ("Resane de apartamentos (obra negra)", "m2"),
]


def usar(modo: str):
    global MODO
    MODO = modo


def ruta() -> Path:
    return RUTAS[MODO]

ESQUEMA = """
create table usuarios (
  id text primary key, correo text not null unique, clave_hash text not null,
  nombre text not null, rol text not null check (rol in ('coordinador','gerente','secretaria')),
  activo integer not null default 1
);
create table obras (
  id text primary key, nombre text not null, municipio text not null,
  tipo_contrato text not null check (tipo_contrato in ('VIS','No VIS')),
  activa integer not null default 1, created_at text not null
);
create table trabajadores (
  id text primary key, cedula text not null unique, nombres text not null, apellidos text not null,
  cargo text not null, forma_pago text not null check (forma_pago in ('corte','jornal')),
  telefono text, direccion text, contacto_emergencia_nombre text, contacto_emergencia_tel text,
  eps text, arl text, fondo_pension text, curso_alturas_vence text,
  obra_id text references obras(id), fecha_ingreso text, fecha_retiro text, observaciones text,
  activo integer not null default 1, created_at text not null, creado_por text
);
create table actividades (
  id text primary key, nombre text not null unique,
  unidad text not null check (unidad in ('m2','ml','und'))
);
create table tarifas (
  id text primary key, obra_id text not null references obras(id),
  actividad_id text not null references actividades(id), trabajador_id text references trabajadores(id),
  valor_unitario real not null check (valor_unitario > 0), vigente_desde text not null,
  created_at text not null, creado_por text
);
create unique index tarifas_unica on tarifas (obra_id, actividad_id, ifnull(trabajador_id, ''), vigente_desde);
create table cortes (
  id text primary key, obra_id text not null references obras(id),
  oficial_id text not null references trabajadores(id), ayudante_id text references trabajadores(id),
  fecha_corte text not null, fecha_en_obra text not null, recibido_en text not null,
  registrado_por text not null, observaciones text, periodo_desde text, reemplaza text,
  check (ayudante_id is null or ayudante_id <> oficial_id)
);
create table cortes_detalle (
  id text primary key, corte_id text not null references cortes(id),
  actividad_id text not null references actividades(id),
  cantidad real not null check (cantidad > 0), valor_unitario real not null, total real not null
);
create table cortes_sitios (
  id text primary key, corte_id text not null references cortes(id), actividad_id text not null references actividades(id),
  lugar text not null, cantidad real not null check (cantidad > 0)
);
create table cortes_ayudantes (
  corte_id text not null references cortes(id), ayudante_id text not null references trabajadores(id),
  valor real not null default 0 check (valor >= 0), primary key (corte_id, ayudante_id)
);
create table cortes_descuentos (
  corte_id text not null references cortes(id), concepto text not null check (concepto in ('salud','caspete','retenido')),
  valor real not null check (valor > 0), primary key (corte_id, concepto)
);
create table ahorros_entregas (
  id text primary key, trabajador_id text not null references trabajadores(id), valor real not null check (valor > 0),
  fecha text not null, recibido_en text not null, registrado_por text not null, observaciones text
);
create table cortes_anulados (
  corte_id text primary key references cortes(id), motivo text not null,
  anulado_en text not null, anulado_por text not null
);
create table anticipos (
  id text primary key, trabajador_id text not null references trabajadores(id), obra_id text references obras(id),
  tipo text not null check (tipo in ('anticipo','descuento')), valor real not null check (valor > 0),
  corte_id text references cortes(id), fecha text not null, fecha_en_obra text not null,
  recibido_en text not null, registrado_por text not null, observaciones text
);
"""
# Registros que no se pueden modificar ni borrar (igual que en Supabase)
for _t in ("cortes", "cortes_detalle", "cortes_sitios", "cortes_ayudantes", "cortes_descuentos", "cortes_anulados",
           "anticipos", "ahorros_entregas"):
    for _op in ("update", "delete"):
        ESQUEMA += (f"create trigger no_{_op}_{_t} before {_op} on {_t} begin "
                    f"select raise(abort, 'Los registros de {_t} no se pueden modificar ni borrar'); end;\n")

TABLA_AYUDANTES = """create table cortes_ayudantes (
  corte_id text not null references cortes(id), ayudante_id text not null references trabajadores(id),
  valor real not null default 0 check (valor >= 0), primary key (corte_id, ayudante_id)
);
""" + "".join(
    f"create trigger no_{op}_cortes_ayudantes before {op} on cortes_ayudantes begin "
    f"select raise(abort, 'Los registros de cortes_ayudantes no se pueden modificar ni borrar'); end;\n"
    for op in ("update", "delete"))

TABLA_SITIOS = """create table cortes_sitios (
  id text primary key, corte_id text not null references cortes(id), actividad_id text not null references actividades(id),
  lugar text not null, cantidad real not null check (cantidad > 0)
);
""" + "".join(
    f"create trigger no_{op}_cortes_sitios before {op} on cortes_sitios begin "
    f"select raise(abort, 'Los registros de cortes_sitios no se pueden modificar ni borrar'); end;\n"
    for op in ("update", "delete"))

TABLA_DESCUENTOS = """create table cortes_descuentos (
  corte_id text not null references cortes(id), concepto text not null check (concepto in ('salud','caspete','retenido')),
  valor real not null check (valor > 0), primary key (corte_id, concepto)
);
""" + "".join(
    f"create trigger no_{op}_cortes_descuentos before {op} on cortes_descuentos begin "
    f"select raise(abort, 'Los registros de cortes_descuentos no se pueden modificar ni borrar'); end;\n"
    for op in ("update", "delete"))

TABLA_AHORROS = """create table ahorros_entregas (
  id text primary key, trabajador_id text not null references trabajadores(id), valor real not null check (valor > 0),
  fecha text not null, recibido_en text not null, registrado_por text not null, observaciones text
);
""" + "".join(
    f"create trigger no_{op}_ahorros_entregas before {op} on ahorros_entregas begin "
    f"select raise(abort, 'Los registros de ahorros_entregas no se pueden modificar ni borrar'); end;\n"
    for op in ("update", "delete"))

# Descuentos que se le hacen al oficial en cada corte. El retenido es su ahorro: se le guarda y se le
# entrega después (normalmente a fin de año).
CONCEPTOS = {"salud": "Salud", "caspete": "Caspete", "retenido": "Retenido (ahorro)"}

QUINCENA = ("case when cast(strftime('%d', c.fecha_corte) as integer) <= 15 "
            "then date(c.fecha_corte, 'start of month') "
            "else date(c.fecha_corte, 'start of month', '+15 days') end")

V_CORTES = f"""
select c.id, c.fecha_corte, coalesce(c.periodo_desde, c.fecha_corte) as periodo_desde, {QUINCENA} as quincena, o.nombre as obra, o.tipo_contrato,
       c.oficial_id, tof.nombres || ' ' || tof.apellidos as oficial,
       coalesce((select group_concat(t2.nombres || ' ' || t2.apellidos, ', ') from cortes_ayudantes ca
                 join trabajadores t2 on t2.id = ca.ayudante_id where ca.corte_id = c.id),
                case when tay.id is null then null else tay.nombres || ' ' || tay.apellidos end) as ayudante,
       coalesce((select sum(d.total) from cortes_detalle d where d.corte_id = c.id), 0) as total,
       coalesce((select sum(ca.valor) from cortes_ayudantes ca where ca.corte_id = c.id), 0) as pago_ayudantes,
       coalesce((select valor from cortes_descuentos cd where cd.corte_id = c.id and cd.concepto = 'salud'), 0) as salud,
       coalesce((select valor from cortes_descuentos cd where cd.corte_id = c.id and cd.concepto = 'caspete'), 0) as caspete,
       coalesce((select valor from cortes_descuentos cd where cd.corte_id = c.id and cd.concepto = 'retenido'), 0) as retenido,
       exists (select 1 from cortes_anulados a where a.corte_id = c.id) as anulado,
       c.recibido_en, c.registrado_por, c.reemplaza, c.obra_id, c.observaciones
from cortes c
join obras o on o.id = c.obra_id
join trabajadores tof on tof.id = c.oficial_id
left join trabajadores tay on tay.id = c.ayudante_id
"""

BOOLEANOS = {"activo", "activa", "anulado"}


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------
def nuevo_id() -> str:
    return str(uuid.uuid4())


def ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


ITERACIONES = 200_000


def hash_clave(clave: str) -> str:
    """Contraseña cifrada con PBKDF2-SHA256 y sal aleatoria (nunca se guarda la clave)."""
    sal = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), ITERACIONES).hex()
    return f"pbkdf2_sha256${ITERACIONES}${sal}${h}"


def verificar_clave(clave: str, guardado: str) -> bool:
    try:
        _, it, sal, h = guardado.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), int(it)).hex()
        return hmac.compare_digest(calc, h)
    except (ValueError, AttributeError):
        return False


def _dict(fila: sqlite3.Row) -> dict:
    d = dict(fila)
    for k in BOOLEANOS & d.keys():
        d[k] = bool(d[k])
    return d


def _conectar() -> sqlite3.Connection:
    con = sqlite3.connect(ruta(), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("pragma foreign_keys = on")
    return con


_preparadas: set = set()


def _migrar(con: sqlite3.Connection):
    """Pone al día una base creada con una versión anterior de la app."""
    cols = {f[1] for f in con.execute("pragma table_info(usuarios)")}
    if "activo" not in cols:
        con.execute("alter table usuarios add column activo integer not null default 1")
    if "periodo_desde" not in {f[1] for f in con.execute("pragma table_info(cortes)")}:
        con.execute("alter table cortes add column periodo_desde text")  # el corte cubre del ... al fecha_corte
    tablas = {f[0] for f in con.execute("select name from sqlite_master where type = 'table'")}
    if "cortes_ayudantes" not in tablas:  # varios ayudantes por corte, con lo que le paga el oficial
        con.executescript(TABLA_AYUDANTES)
    if "cortes_sitios" not in tablas:  # en qué parte del edificio trabajó y cuánto en cada sitio
        con.executescript(TABLA_SITIOS)
    if "cortes_descuentos" not in tablas:  # descuentos de salud y caspete en el corte
        con.executescript(TABLA_DESCUENTOS)
    if "ahorros_entregas" not in tablas:  # entregas del ahorro (retenido) a los oficiales
        con.executescript(TABLA_AHORROS)
    if "reemplaza" not in {f[1] for f in con.execute("pragma table_info(cortes)")}:
        con.execute("alter table cortes add column reemplaza text")  # corte corregido: id del corte que reemplaza
    con.commit()


def _respaldar(destino: Path):
    """Copia de seguridad diaria de la base real en datos/respaldos (se guardan las últimas 30)."""
    carpeta = destino.parent / "respaldos"
    copia = carpeta / f"construgomez_{date.today().isoformat()}.db"
    if copia.exists():
        return
    carpeta.mkdir(parents=True, exist_ok=True)
    tmp = copia.with_suffix(".tmp")
    origen, dest = sqlite3.connect(destino), sqlite3.connect(tmp)
    try:
        origen.backup(dest)  # copia consistente aunque alguien esté guardando
    finally:
        dest.close()
        origen.close()
    tmp.replace(copia)
    for vieja in sorted(carpeta.glob("construgomez_*.db"))[:-30]:
        vieja.unlink(missing_ok=True)


def _asegurar():
    """Crea la base la primera vez (con datos inventados en demo, vacía en local),
    la pone al día y, con los datos reales, saca la copia de seguridad del día."""
    with _lock:
        destino = ruta()
        if destino.exists():
            marca = (str(destino), date.today())
            if marca not in _preparadas:
                con = sqlite3.connect(destino, timeout=10)
                try:
                    _migrar(con)
                finally:
                    con.close()
                if MODO == "local":
                    try:
                        _respaldar(destino)
                    except OSError:
                        pass  # sin espacio o sin permisos: la app sigue funcionando
                _preparadas.add(marca)
            return
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        con = sqlite3.connect(tmp)
        con.row_factory = sqlite3.Row
        con.executescript(ESQUEMA)
        if MODO == "demo":
            from lib.backends.demo_datos import llenar
            llenar(con)
        else:
            for nombre, unidad in ACTIVIDADES_BASE:
                con.execute("insert into actividades (id, nombre, unidad) values (?, ?, ?)", (nuevo_id(), nombre, unidad))
        con.commit()
        con.close()
        tmp.replace(destino)


def _consulta(sql: str, params=()) -> list[dict]:
    _asegurar()
    con = _conectar()
    try:
        return [_dict(f) for f in con.execute(sql, params).fetchall()]
    finally:
        con.close()


def _escribir(fn):
    """Ejecuta fn(con) en una transacción; si algo falla no se guarda nada."""
    _asegurar()
    con = _conectar()
    try:
        with con:
            return fn(con)
    except sqlite3.IntegrityError as e:
        msg = str(e)
        if "UNIQUE" in msg:
            raise ErrorApp("duplicate key: ya existe un registro con esos datos.") from e
        if "CHECK" in msg:
            raise ErrorApp("Hay un valor que no es válido (por ejemplo una cantidad o un precio en cero). "
                           "Revísalo y vuelve a guardar.") from e
        raise ErrorApp(msg) from e
    except sqlite3.DatabaseError as e:
        raise ErrorApp(str(e)) from e
    finally:
        con.close()


def _perfil() -> dict:
    p = st.session_state.get("perfil")
    if not p:
        raise ErrorApp("La sesión se cerró. Vuelve a entrar.")
    return p


def _exigir_rol(*roles):
    if _perfil()["rol"] not in roles:
        raise ErrorApp("Tu rol no tiene permiso para hacer esto.")


def _insertar(con, tabla: str, datos: dict):
    cols = ", ".join(datos)
    marcas = ", ".join("?" * len(datos))
    con.execute(f"insert into {tabla} ({cols}) values ({marcas})", tuple(datos.values()))


def precio_vigente(con, obra_id, actividad_id, oficial_id, fecha: str):
    fila = con.execute(
        """select valor_unitario from tarifas
           where obra_id = ? and actividad_id = ? and (trabajador_id = ? or trabajador_id is null)
             and vigente_desde <= ?
           order by (trabajador_id is not null) desc, vigente_desde desc limit 1""",
        (obra_id, actividad_id, oficial_id, fecha)).fetchone()
    return float(fila[0]) if fila else None


def _pesos(v: float) -> str:
    return f"$ {v:,.0f}".replace(",", ".")


def saldo_en(con, trabajador_id: str) -> float:
    """Anticipo pendiente (los descuentos de cortes anulados vuelven al saldo)."""
    fila = con.execute("""select coalesce(sum(case when a.tipo = 'anticipo' then a.valor else -a.valor end), 0)
                          from anticipos a where a.trabajador_id = ?
                          and not exists (select 1 from cortes_anulados ca where ca.corte_id = a.corte_id)""",
                       (trabajador_id,)).fetchone()
    return float(fila[0])


def _revisar_duplicado(con, obra_id, oficial_id, fecha, items, registrado_por):
    """Evita el corte repetido por tocar dos veces 'Guardar' (mismo corte en los últimos 2 minutos)."""
    hace_poco = (datetime.now() - timedelta(minutes=2)).isoformat(timespec="seconds")
    firma = sorted((it["actividad_id"], round(float(it["cantidad"]), 2)) for it in items)
    recientes = con.execute(
        """select c.id from cortes c where c.obra_id = ? and c.oficial_id = ? and c.fecha_corte = ?
           and c.registrado_por = ? and c.recibido_en >= ?
           and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)""",
        (obra_id, oficial_id, fecha, registrado_por, hace_poco)).fetchall()
    for (cid,) in recientes:
        det = sorted((a, round(float(q), 2)) for a, q in
                     con.execute("select actividad_id, cantidad from cortes_detalle where corte_id = ?", (cid,)))
        if det == firma:
            raise ErrorApp("Este corte ya se guardó hace un momento (parece que se tocó dos veces «Guardar»). "
                           "Revísalo en Historial de cortes.")


def insertar_corte(con, obra_id, oficial_id, ayudante_id, fecha: str, items: list[dict], descuento: float,
                   observaciones, registrado_por: str, recibido_en: str | None = None,
                   ayudantes: list[dict] | None = None, periodo_desde: str | None = None,
                   otros: dict | None = None, reemplaza: str | None = None) -> str:
    """Misma lógica que la función registrar_corte de Supabase (sql/02_funciones.sql).
    ayudantes: [{"id", "valor"}]: quiénes le ayudaron al oficial y cuánto les paga él de su corte."""
    if not items:
        raise ErrorApp("El corte debe tener al menos una actividad.")
    if periodo_desde and periodo_desde > fecha:
        raise ErrorApp("La fecha «desde» no puede ser después de la fecha «hasta».")
    ayudantes = [a for a in (ayudantes or []) if a.get("id")]
    if ayudantes:
        ids = [a["id"] for a in ayudantes]
        if oficial_id in ids:
            raise ErrorApp("El oficial no puede ser su propio ayudante.")
        if len(set(ids)) != len(ids):
            raise ErrorApp("Un ayudante está repetido.")
        ayudante_id = ids[0]
    if recibido_en is None:
        _revisar_duplicado(con, obra_id, oficial_id, fecha, items, registrado_por)
    cid = nuevo_id()
    momento = recibido_en or ahora()
    _insertar(con, "cortes", {
        "id": cid, "obra_id": obra_id, "oficial_id": oficial_id, "ayudante_id": ayudante_id,
        "fecha_corte": fecha, "fecha_en_obra": momento, "recibido_en": momento,
        "registrado_por": registrado_por, "observaciones": observaciones, "periodo_desde": periodo_desde or fecha,
        "reemplaza": reemplaza,
    })
    total = 0.0
    for it in items:
        # "valor_unitario" en el ítem = precio especial solo para este corte (no cambia sus próximos cortes)
        valor = float(it["valor_unitario"]) if it.get("valor_unitario") else \
            precio_vigente(con, obra_id, it["actividad_id"], oficial_id, fecha)
        if it.get("valor_unitario") and valor <= 0:
            raise ErrorApp("El precio especial tiene que ser mayor que cero.")
        if valor is None:
            raise ErrorApp("No hay precio para una de las actividades en esta obra. Pídele al gerente que lo registre.")
        sitios = [x for x in (it.get("sitios") or []) if float(x.get("cantidad") or 0) > 0]
        if sitios:  # la cantidad es la suma de lo hecho en cada sitio
            it = {**it, "cantidad": round(sum(float(x["cantidad"]) for x in sitios), 2)}
        if not any((x.get("lugar") or "").strip() for x in sitios):
            sitios = []  # no escribió ningún sitio: solo se guarda la cantidad
        cant = round(float(it["cantidad"]), 2)
        for x in sitios:
            _insertar(con, "cortes_sitios", {"id": nuevo_id(), "corte_id": cid, "actividad_id": it["actividad_id"],
                                             "lugar": (x.get("lugar") or "").strip() or "Sin especificar",
                                             "cantidad": round(float(x["cantidad"]), 2)})
        _insertar(con, "cortes_detalle", {
            "id": nuevo_id(), "corte_id": cid, "actividad_id": it["actividad_id"],
            "cantidad": cant, "valor_unitario": valor, "total": round(cant * valor, 2),
        })
        total += cant * valor
    pago_ayud = sum(float(a.get("valor") or 0) for a in ayudantes)
    if any(float(a.get("valor") or 0) < 0 for a in ayudantes):
        raise ErrorApp("El pago a un ayudante no puede ser negativo.")
    otros = {k: round(float(v or 0), 2) for k, v in (otros or {}).items() if float(v or 0)}
    if any(k not in CONCEPTOS for k in otros) or any(v < 0 for v in otros.values()):
        raise ErrorApp("Los descuentos de salud, caspete y retenido tienen que ser valores positivos.")
    suma_otros = sum(otros.values())
    if pago_ayud + float(descuento or 0) + suma_otros > total + 0.01:
        raise ErrorApp("Lo que se descuenta"
                       + (f" y lo que se le paga a los ayudantes ({_pesos(pago_ayud)})" if pago_ayud else "")
                       + f" suma {_pesos(pago_ayud + float(descuento or 0) + suma_otros)} y no puede ser mayor que "
                       f"el valor del corte ({_pesos(total)}).")
    for concepto, v in otros.items():
        _insertar(con, "cortes_descuentos", {"corte_id": cid, "concepto": concepto, "valor": v})
    for a in ayudantes:
        _insertar(con, "cortes_ayudantes", {"corte_id": cid, "ayudante_id": a["id"],
                                            "valor": round(float(a.get("valor") or 0), 2)})
    if descuento and descuento > 0:
        if descuento > total + 0.01:
            raise ErrorApp("El descuento del anticipo no puede ser mayor que el valor del corte.")
        pendiente = saldo_en(con, oficial_id)
        if descuento > pendiente + 0.01:
            raise ErrorApp(f"El oficial solo tiene {_pesos(pendiente)} de anticipo por descontar. "
                           "Corrige el descuento y vuelve a guardar.")
        _insertar(con, "anticipos", {
            "id": nuevo_id(), "trabajador_id": oficial_id, "obra_id": obra_id, "tipo": "descuento",
            "valor": float(descuento), "corte_id": cid, "fecha": fecha, "fecha_en_obra": momento,
            "recibido_en": momento, "registrado_por": registrado_por, "observaciones": "Descontado en el corte",
        })
    return cid


# ---------------------------------------------------------------------------
# Sesión
# ---------------------------------------------------------------------------
def iniciar_sesion(correo: str, clave: str) -> dict:
    filas = _consulta("select id, nombre, rol, clave_hash, activo from usuarios where lower(correo) = lower(?)",
                      ((correo or "").strip(),))
    if not filas or not verificar_clave(clave or "", filas[0]["clave_hash"]):
        time.sleep(1)  # frena a quien intente adivinar contraseñas
        raise ErrorApp("Correo o contraseña incorrectos.")
    f = filas[0]
    if not f["activo"]:
        raise ErrorApp("Tu usuario está desactivado. Habla con el gerente.")
    return {"id": f["id"], "nombre": f["nombre"], "rol": f["rol"]}


def usuario_vigente(usuario_id: str) -> bool:
    """False si el usuario fue desactivado mientras tenía la sesión abierta."""
    return bool(_consulta("select 1 from usuarios where id = ? and activo = 1", (usuario_id,)))


def cerrar_sesion():
    pass


def reiniciar():
    """Solo modo demo: borra la base de prueba; se vuelve a crear al usarla."""
    if MODO != "demo":
        raise ErrorApp("Solo se pueden reiniciar los datos de prueba.")
    with _lock:
        ruta().unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Usuarios (solo en las bases locales; en Supabase se manejan en Authentication)
# ---------------------------------------------------------------------------
def hay_usuarios() -> bool:
    return bool(_consulta("select 1 from usuarios limit 1"))


def usuarios() -> list[dict]:
    return _consulta("select id, nombre, correo, rol, activo from usuarios order by activo desc, rol, nombre")


def _validar_usuario(nombre, correo, clave, rol):
    if not nombre.strip() or "@" not in correo:
        raise ErrorApp("Escribe el nombre y un correo válido.")
    if len(clave) < 8:
        raise ErrorApp("La contraseña debe tener al menos 8 caracteres.")
    if rol not in ("coordinador", "gerente", "secretaria"):
        raise ErrorApp("Rol no válido.")


def crear_primer_gerente(nombre: str, correo: str, clave: str) -> dict:
    """Configuración inicial: solo funciona si la base no tiene ningún usuario."""
    _validar_usuario(nombre, correo, clave, "gerente")
    if hay_usuarios():
        raise ErrorApp("La app ya tiene usuarios. Inicia sesión.")
    uid = nuevo_id()
    _escribir(lambda con: _insertar(con, "usuarios", {
        "id": uid, "correo": correo.strip().lower(), "clave_hash": hash_clave(clave),
        "nombre": nombre.strip(), "rol": "gerente"}))
    return {"id": uid, "nombre": nombre.strip(), "rol": "gerente"}


def crear_usuario(nombre: str, correo: str, clave: str, rol: str):
    _exigir_rol("gerente")
    _validar_usuario(nombre, correo, clave, rol)
    return _escribir(lambda con: _insertar(con, "usuarios", {
        "id": nuevo_id(), "correo": correo.strip().lower(), "clave_hash": hash_clave(clave),
        "nombre": nombre.strip(), "rol": rol}))


def crear_usuario_autorizado(nombre: str, correo: str, clave: str, rol: str,
                             correo_gerente: str, clave_gerente: str) -> dict:
    """Cuenta nueva desde la pantalla de inicio. La autoriza un gerente con su correo y su contraseña,
    para que nadie que abra la app pueda crearse una cuenta por su cuenta."""
    _validar_usuario(nombre, correo, clave, rol)
    filas = _consulta("select clave_hash, rol, activo from usuarios where lower(correo) = lower(?)",
                      ((correo_gerente or "").strip(),))
    if not filas or filas[0]["rol"] != "gerente" or not filas[0]["activo"] or not verificar_clave(clave_gerente or "", filas[0]["clave_hash"]):
        time.sleep(1)
        raise ErrorApp("La autorización no es válida: revisa el correo y la contraseña del gerente.")
    uid = nuevo_id()
    try:
        _escribir(lambda con: _insertar(con, "usuarios", {
            "id": uid, "correo": correo.strip().lower(), "clave_hash": hash_clave(clave),
            "nombre": nombre.strip(), "rol": rol}))
    except ErrorApp as e:
        if "duplicate" in str(e):
            raise ErrorApp("Ya existe un usuario con ese correo. Entra con él en «Entrar».") from e
        raise
    return {"id": uid, "nombre": nombre.strip(), "rol": rol}


def cambiar_clave(usuario_id: str, clave: str):
    _exigir_rol("gerente")
    if len(clave) < 8:
        raise ErrorApp("La contraseña debe tener al menos 8 caracteres.")
    return _escribir(lambda con: con.execute("update usuarios set clave_hash = ? where id = ?",
                                             (hash_clave(clave), usuario_id)))


def cambiar_mi_clave(actual: str, nueva: str):
    """Cualquier usuario cambia su propia contraseña (debe saber la actual)."""
    uid = _perfil()["id"]
    filas = _consulta("select clave_hash from usuarios where id = ?", (uid,))
    if not filas or not verificar_clave(actual or "", filas[0]["clave_hash"]):
        time.sleep(1)
        raise ErrorApp("La contraseña actual no es correcta.")
    if len(nueva or "") < 8:
        raise ErrorApp("La contraseña nueva debe tener al menos 8 caracteres.")
    return _escribir(lambda con: con.execute("update usuarios set clave_hash = ? where id = ?",
                                             (hash_clave(nueva), uid)))


def cambiar_estado_usuario(usuario_id: str, activo: bool):
    """El gerente activa o desactiva una cuenta (por ejemplo, cuando alguien sale de la empresa)."""
    _exigir_rol("gerente")
    if not activo:
        if usuario_id == _perfil()["id"]:
            raise ErrorApp("No puedes desactivar tu propio usuario.")
        quedan = _consulta("select count(*) as n from usuarios where rol = 'gerente' and activo = 1 and id <> ?",
                           (usuario_id,))[0]["n"]
        objetivo = _consulta("select rol from usuarios where id = ?", (usuario_id,))
        if objetivo and objetivo[0]["rol"] == "gerente" and quedan == 0:
            raise ErrorApp("Debe quedar al menos un gerente activo.")
    return _escribir(lambda con: con.execute("update usuarios set activo = ? where id = ?",
                                             (1 if activo else 0, usuario_id)))


# ---------------- Traer la base de una instalación anterior ----------------

def _revisar_base(archivo: Path) -> list[str]:
    """Abre una base de la app y devuelve los nombres de sus usuarios activos (error si no sirve)."""
    try:
        con = sqlite3.connect(f"file:{archivo}?mode=ro", uri=True, timeout=5)
        try:
            if con.execute("pragma integrity_check").fetchone()[0] != "ok":
                raise ErrorApp("El archivo está dañado.")
            tablas = {f[0] for f in con.execute("select name from sqlite_master where type = 'table'")}
            if not {"usuarios", "trabajadores", "cortes", "obras"} <= tablas:
                raise ErrorApp("Ese archivo no es una base de datos de esta app.")
            cols = {f[1] for f in con.execute("pragma table_info(usuarios)")}
            filtro = " where activo = 1" if "activo" in cols else ""
            return [f[0] for f in con.execute(f"select nombre from usuarios{filtro} order by nombre")]
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        raise ErrorApp("Ese archivo no es una base de datos de esta app.") from e


def buscar_bases_anteriores() -> list[dict]:
    """Busca, en las carpetas de siempre (Descargas, Escritorio, Documentos), otras copias de la app
    que ya tengan usuarios. Devuelve [{ruta, usuarios, modificado}] de la más reciente a la más vieja."""
    actual = ruta().resolve()
    casa = Path.home()
    raices = {casa / n for n in ("Downloads", "Descargas", "Desktop", "Escritorio", "Documents", "Documentos")}
    raices |= {casa / "OneDrive" / n for n in ("Desktop", "Escritorio", "Documents", "Documentos")}
    app = actual.parent.parent  # .../construgomez-cortes
    raices |= {app.parent, app.parent.parent}
    vistos, encontradas = set(), []
    for raiz in raices:
        if not raiz.is_dir():
            continue
        for nivel in range(1, 5):
            patron = "/".join(["*"] * nivel) + "/datos/construgomez.db"
            try:
                candidatos = list(raiz.glob(patron))
            except OSError:
                continue
            for c in candidatos:
                try:
                    r = c.resolve()
                    if r == actual or r in vistos:
                        continue
                    vistos.add(r)
                    usuarios = _revisar_base(r)
                except (ErrorApp, OSError):
                    continue
                if usuarios:
                    encontradas.append({"ruta": str(r), "usuarios": usuarios,
                                        "modificado": datetime.fromtimestamp(r.stat().st_mtime)})
    return sorted(encontradas, key=lambda b: b["modificado"], reverse=True)


def traer_base(origen) -> list[str]:
    """Pone la base de una instalación anterior (ruta o bytes del archivo) como base de esta copia.
    Solo funciona mientras esta copia no tiene usuarios. Devuelve los usuarios que quedaron."""
    import tempfile
    if hay_usuarios():
        raise ErrorApp("Esta copia de la app ya tiene usuarios.")
    destino = ruta()
    with tempfile.TemporaryDirectory() as carpeta:
        tmp = Path(carpeta) / "traida.db"
        if isinstance(origen, (bytes, bytearray)):
            tmp.write_bytes(origen)
        else:
            fuente, dest = sqlite3.connect(f"file:{origen}?mode=ro", uri=True), sqlite3.connect(tmp)
            try:
                fuente.backup(dest)
            finally:
                dest.close()
                fuente.close()
        usuarios = _revisar_base(tmp)
        if not usuarios:
            raise ErrorApp("Esa base no tiene usuarios activos.")
        con = sqlite3.connect(tmp)
        try:
            _migrar(con)
        finally:
            con.close()
        with _lock:
            if destino.exists():  # se guarda la base vacía por si acaso
                carpeta_r = destino.parent / "respaldos"
                carpeta_r.mkdir(parents=True, exist_ok=True)
                destino.replace(carpeta_r / f"base_vacia_{datetime.now():%Y%m%d_%H%M%S}.db")
            import shutil
            shutil.copyfile(tmp, destino)
    return usuarios


def copia_de_seguridad() -> bytes:
    """Archivo completo de la base para guardarlo en una memoria USB (solo el gerente)."""
    _exigir_rol("gerente")
    _asegurar()
    import tempfile
    with tempfile.TemporaryDirectory() as carpeta:
        tmp = Path(carpeta) / "copia.db"
        origen, dest = sqlite3.connect(ruta()), sqlite3.connect(tmp)
        try:
            origen.backup(dest)
        finally:
            dest.close()
            origen.close()
        return tmp.read_bytes()


# ---------------------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------------------
def obras(solo_activas=True) -> list[dict]:
    sql = "select * from obras" + (" where activa = 1" if solo_activas else "") + " order by nombre"
    return _consulta(sql)


def _revisar_nombre_obra(nombre: str, obra_id: str | None = None):
    """Dos obras con el mismo nombre mezclarían sus cortes en el historial y en la cuadrilla."""
    # Se compara en Python: lower() de SQLite no convierte letras con tilde (Ó, Á)
    clave = " ".join((nombre or "").split()).casefold()
    if any(" ".join(o["nombre"].split()).casefold() == clave
           for o in _consulta("select id, nombre from obras where id <> ?", (obra_id or "",))):
        raise ErrorApp(f"Ya existe una obra llamada «{(nombre or '').strip()}». Usa otro nombre.")


def crear_obra(datos: dict) -> str:
    _exigir_rol("gerente", "secretaria")
    _revisar_nombre_obra(datos.get("nombre"))
    oid = nuevo_id()
    _escribir(lambda con: _insertar(con, "obras", {"id": oid, "activa": 1, "created_at": ahora(), **datos}))
    return oid


def actualizar_obra(obra_id: str, datos: dict):
    _exigir_rol("gerente", "secretaria")
    if "nombre" in datos:
        _revisar_nombre_obra(datos["nombre"], obra_id)
    sets = ", ".join(f"{k} = ?" for k in datos)
    return _escribir(lambda con: con.execute(f"update obras set {sets} where id = ?", (*datos.values(), obra_id)))


def trabajadores(solo_activos=True, forma_pago: str | None = None) -> list[dict]:
    cond, params = [], []
    if solo_activos:
        cond.append("t.activo = 1")
    if forma_pago:
        cond.append("t.forma_pago = ?")
        params.append(forma_pago)
    where = (" where " + " and ".join(cond)) if cond else ""
    return _consulta(f"""select t.*, o.nombre as obra_nombre from trabajadores t
                         left join obras o on o.id = t.obra_id{where} order by t.nombres, t.apellidos""", params)


def crear_trabajador(datos: dict):
    _exigir_rol("gerente", "secretaria")
    return _escribir(lambda con: _insertar(con, "trabajadores", {
        "id": nuevo_id(), "created_at": ahora(), "creado_por": _perfil()["id"], **datos}))


def actualizar_trabajador(trabajador_id: str, datos: dict):
    _exigir_rol("gerente", "secretaria")
    sets = ", ".join(f"{k} = ?" for k in datos)
    return _escribir(lambda con: con.execute(
        f"update trabajadores set {sets} where id = ?", (*datos.values(), trabajador_id)))


def importar_trabajadores(filas: list[dict], obra_id: str | None) -> dict:
    """Crea o actualiza trabajadores por cédula y los asigna a la obra. Devuelve conteos."""
    _exigir_rol("gerente", "secretaria")
    uid = _perfil()["id"]
    return _escribir(lambda con: importar_en(con, filas, obra_id, uid))


def importar_en(con, filas: list[dict], obra_id: str | None, uid: str | None) -> dict:
    nuevos = actualizados = 0
    for f in filas:
        datos = {k: v for k, v in f.items() if k != "cedula"}
        if obra_id:
            datos["obra_id"] = obra_id
        existe = con.execute("select id from trabajadores where cedula = ?", (f["cedula"],)).fetchone()
        if existe:
            # Solo se reemplazan los campos que vienen con dato
            cambios = {k: v for k, v in datos.items() if v is not None and v != ""}
            if cambios:
                sets = ", ".join(f"{k} = ?" for k in cambios)
                con.execute(f"update trabajadores set {sets} where id = ?", (*cambios.values(), existe[0]))
            actualizados += 1
        else:
            _insertar(con, "trabajadores", {"id": nuevo_id(), "cedula": f["cedula"], "created_at": ahora(),
                                            "creado_por": uid, **datos})
            nuevos += 1
    return {"nuevos": nuevos, "actualizados": actualizados}


def actividades() -> list[dict]:
    return _consulta("select * from actividades order by nombre")


def crear_actividad(nombre: str, unidad: str):
    _exigir_rol("gerente", "secretaria")
    clave = " ".join((nombre or "").split()).casefold()
    if any(" ".join(a["nombre"].split()).casefold() == clave for a in _consulta("select nombre from actividades")):
        raise ErrorApp(f"Ya existe la actividad «{(nombre or '').strip()}».")
    return _escribir(lambda con: _insertar(con, "actividades", {"id": nuevo_id(), "nombre": nombre, "unidad": unidad}))


def tarifas_de_obra(obra_id: str) -> list[dict]:
    return _consulta("select * from tarifas where obra_id = ? order by vigente_desde desc, created_at desc", (obra_id,))


def crear_tarifa(datos: dict):
    _exigir_rol("gerente", "secretaria")
    return _escribir(lambda con: _insertar(con, "tarifas", {
        "id": nuevo_id(), "created_at": ahora(), "creado_por": _perfil()["id"], **datos}))


# ---------------------------------------------------------------------------
# Registros del día a día
# ---------------------------------------------------------------------------
def registrar_corte(obra_id, oficial_id, ayudante_id, fecha: date, items: list[dict],
                    descuento: float = 0, observaciones: str | None = None,
                    ayudantes: list[dict] | None = None, desde: date | None = None,
                    precios_especiales: dict | None = None, otros: dict | None = None,
                    reemplaza: str | None = None) -> str:
    """precios_especiales: {actividad_id: valor}: precio distinto al de la obra para este oficial.
    Se guarda como su precio especial desde el primer día del corte (sirve también para los próximos).
    otros: {"salud": valor, "caspete": valor}: descuentos que se le hacen al oficial en este corte.
    reemplaza: id del corte que se está corrigiendo. Ese corte no se borra: queda anulado con el motivo
    «Corregido» y el corte nuevo guarda de cuál viene (todo en la misma transacción)."""
    uid = _perfil()["id"]
    vigente = (desde or fecha).isoformat()
    if reemplaza:
        viejo = _consulta(f"select * from ({V_CORTES}) where id = ?", (reemplaza,))
        if not viejo or not puede_editar(viejo[0]):
            raise ErrorApp("Este corte ya no se puede editar. Pídele al gerente que lo corrija.")

    def guardar(con):
        if reemplaza:
            _insertar(con, "cortes_anulados", {"corte_id": reemplaza, "anulado_en": ahora(), "anulado_por": uid,
                                               "motivo": "Corregido: se reemplazó por un corte nuevo"})
        for act_id, valor in (precios_especiales or {}).items():
            valor = float(valor or 0)
            if valor <= 0:
                raise ErrorApp("El precio especial tiene que ser mayor que cero.")
            existe = con.execute("""select valor_unitario from tarifas where obra_id = ? and actividad_id = ?
                                    and trabajador_id = ? and vigente_desde = ?""",
                                 (obra_id, act_id, oficial_id, vigente)).fetchone()
            if existe:
                if abs(float(existe[0]) - valor) > 0.01:
                    nom = con.execute("select nombre from actividades where id = ?", (act_id,)).fetchone()[0]
                    raise ErrorApp(f"Ya tiene un precio especial de {_pesos(existe[0])} en {nom} desde ese día. "
                                   "Si hay que cambiarlo, el gerente lo hace en Obras y precios.")
                continue
            _insertar(con, "tarifas", {"id": nuevo_id(), "obra_id": obra_id, "actividad_id": act_id,
                                       "trabajador_id": oficial_id, "valor_unitario": valor, "vigente_desde": vigente,
                                       "created_at": ahora(), "creado_por": uid})
        return insertar_corte(con, obra_id, oficial_id, ayudante_id, fecha.isoformat(), items, descuento,
                              observaciones or None, uid, ayudantes=ayudantes,
                              periodo_desde=desde.isoformat() if desde else None, otros=otros, reemplaza=reemplaza)
    return _escribir(guardar)


HORAS_PARA_EDITAR = 24


def puede_editar(corte: dict) -> bool:
    """El gerente edita cualquier corte. Quien lo anotó puede editar el suyo durante las primeras 24 horas."""
    if corte.get("anulado"):
        return False
    p = _perfil()
    if p["rol"] == "gerente":
        return True
    limite = (datetime.now() - timedelta(hours=HORAS_PARA_EDITAR)).isoformat(timespec="seconds")
    return corte.get("registrado_por") == p["id"] and (corte.get("recibido_en") or "") >= limite


def corte_completo(corte_id: str) -> dict | None:
    """Todo lo de un corte, para editarlo: datos, actividades, sitios, ayudantes y descuentos."""
    filas = _consulta(f"select * from ({V_CORTES}) where id = ?", (corte_id,))
    if not filas:
        return None
    c = filas[0]
    c["detalle"] = _consulta("select actividad_id, cantidad, valor_unitario from cortes_detalle where corte_id = ?",
                             (corte_id,))
    c["sitios"] = _consulta("select actividad_id, lugar, cantidad from cortes_sitios where corte_id = ? order by rowid",
                            (corte_id,))
    c["ayudantes"] = ayudantes_de_corte(corte_id)
    c["descuento"] = descuento_de_corte(corte_id)
    return c


def otros_descuentos_de_corte(corte_id: str) -> dict:
    return {f["concepto"]: float(f["valor"]) for f in
            _consulta("select concepto, valor from cortes_descuentos where corte_id = ?", (corte_id,))}


def precios_especiales_recientes(dias: int = 15) -> list[dict]:
    """Precios especiales puestos en los últimos días (para que el gerente los revise)."""
    desde = (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")
    return _consulta("""select t.nombres || ' ' || t.apellidos as trabajador, a.nombre as actividad, o.nombre as obra,
                               ta.valor_unitario, ta.vigente_desde, ta.created_at, coalesce(u.nombre, '') as puesto_por
                        from tarifas ta join trabajadores t on t.id = ta.trabajador_id
                        join actividades a on a.id = ta.actividad_id join obras o on o.id = ta.obra_id
                        left join usuarios u on u.id = ta.creado_por
                        where ta.trabajador_id is not null and ta.created_at >= ?
                        union all
                        select tof.nombres || ' ' || tof.apellidos, a.nombre || ' (solo ese corte)', o.nombre,
                               d.valor_unitario, c.fecha_corte, c.recibido_en, coalesce(u.nombre, '')
                        from cortes_detalle d join cortes c on c.id = d.corte_id
                        join trabajadores tof on tof.id = c.oficial_id join actividades a on a.id = d.actividad_id
                        join obras o on o.id = c.obra_id left join usuarios u on u.id = c.registrado_por
                        where c.recibido_en >= ? and c.observaciones like '%Precio especial solo en este corte%'
                          and instr(c.observaciones, a.nombre) > 0
                          and not exists (select 1 from cortes_anulados x where x.corte_id = c.id)
                        order by 6 desc""", (desde, desde))


def ultimo_corte_hasta(oficial_id: str) -> date | None:
    """Hasta qué día cubría el último corte válido del oficial (para proponer el siguiente 'desde')."""
    f = _consulta("""select max(c.fecha_corte) as f from cortes c where c.oficial_id = ?
                     and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)""", (oficial_id,))
    return date.fromisoformat(f[0]["f"]) if f and f[0]["f"] else None


def cortes_que_se_cruzan(oficial_id: str, desde: date, hasta: date) -> list[dict]:
    return _consulta("""select c.id, coalesce(c.periodo_desde, c.fecha_corte) as desde, c.fecha_corte as hasta from cortes c
                        where c.oficial_id = ? and coalesce(c.periodo_desde, c.fecha_corte) <= ? and c.fecha_corte >= ?
                        and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)""",
                     (oficial_id, hasta.isoformat(), desde.isoformat()))


def crear_ayudante_rapido(nombres: str, apellidos: str, cedula: str, obra_id: str | None) -> dict:
    """El coordinador agrega un ayudante nuevo desde el corte (solo lo básico; el resto lo completa
    la secretaria en Trabajadores)."""
    nombres, apellidos, cedula = (nombres or "").strip(), (apellidos or "").strip(), (cedula or "").strip()
    if not (nombres and apellidos and cedula):
        raise ErrorApp("Escribe nombres, apellidos y cédula del ayudante.")
    if _consulta("select 1 from trabajadores where cedula = ?", (cedula,)):
        raise ErrorApp("Ya hay un trabajador con esa cédula. Búscalo en la lista de ayudantes.")
    datos = {"id": nuevo_id(), "nombres": nombres.title(), "apellidos": apellidos.title(), "cedula": cedula,
             "cargo": "Ayudante", "forma_pago": "corte", "activo": 1, "obra_id": obra_id,
             "fecha_ingreso": date.today().isoformat(), "created_at": ahora(), "creado_por": _perfil()["id"],
             "observaciones": "Agregado desde Registrar corte"}
    _escribir(lambda con: _insertar(con, "trabajadores", datos))
    return datos


def registrar_anticipo(datos: dict):
    uid = _perfil()["id"]
    momento = ahora()
    return _escribir(lambda con: _insertar(con, "anticipos", {
        "id": nuevo_id(), "fecha_en_obra": momento, "recibido_en": momento,
        **datos, "registrado_por": uid}))


def anular_corte(corte_id: str, motivo: str):
    _exigir_rol("gerente")
    return _escribir(lambda con: _insertar(con, "cortes_anulados", {
        "corte_id": corte_id, "motivo": motivo, "anulado_en": ahora(), "anulado_por": _perfil()["id"]}))


# ---------------------------------------------------------------------------
# Consultas para historial y panel
# ---------------------------------------------------------------------------
def cortes(desde: date | None = None, hasta: date | None = None,
           obra: str | None = None, oficial_id: str | None = None) -> list[dict]:
    cond, params = [], []
    if desde:
        cond.append("fecha_corte >= ?"); params.append(desde.isoformat())
    if hasta:
        cond.append("fecha_corte <= ?"); params.append(hasta.isoformat())
    if obra:
        cond.append("obra = ?"); params.append(obra)
    if oficial_id:
        cond.append("oficial_id = ?"); params.append(oficial_id)
    where = (" where " + " and ".join(cond)) if cond else ""
    return _consulta(f"select * from ({V_CORTES}){where} order by fecha_corte desc, recibido_en desc", params)


def ayudantes_habituales() -> dict:
    """{oficial_id: ayudante_id} según el último corte válido de cada oficial."""
    filas = _consulta("""select c.oficial_id, c.ayudante_id from cortes c
                         where not exists (select 1 from cortes_anulados a where a.corte_id = c.id)
                         order by c.recibido_en desc""")
    habituales = {}
    for f in filas:
        habituales.setdefault(f["oficial_id"], f["ayudante_id"])
    return habituales


def equipos_habituales() -> dict:
    """{oficial_id: [ayudante_id, ...]}: los ayudantes de su último corte válido."""
    ultimos = _consulta("""select c.id, c.oficial_id, c.ayudante_id from cortes c
                           where not exists (select 1 from cortes_anulados a where a.corte_id = c.id)
                           order by c.recibido_en desc""")
    por_corte = {}
    for f in _consulta("select corte_id, ayudante_id from cortes_ayudantes"):
        por_corte.setdefault(f["corte_id"], []).append(f["ayudante_id"])
    equipos = {}
    for f in ultimos:
        if f["oficial_id"] not in equipos:
            equipos[f["oficial_id"]] = por_corte.get(f["id"]) or ([f["ayudante_id"]] if f["ayudante_id"] else [])
    return equipos


def sitios_de_corte(corte_id: str) -> list[dict]:
    """[{actividad, unidad, lugar, cantidad}] de un corte."""
    return _consulta("""select a.nombre as actividad, a.unidad, s.lugar, s.cantidad from cortes_sitios s
                        join actividades a on a.id = s.actividad_id where s.corte_id = ?
                        order by a.nombre, s.rowid""", (corte_id,))


def sitios_entre(desde: date, hasta: date) -> list[dict]:
    """Todo lo hecho por sitio en un periodo (para el Excel), sin cortes anulados."""
    return _consulta("""select c.fecha_corte, coalesce(c.periodo_desde, c.fecha_corte) as periodo_desde,
                               o.nombre as obra, t.nombres || ' ' || t.apellidos as oficial,
                               a.nombre as actividad, a.unidad, s.lugar, s.cantidad
                        from cortes_sitios s join cortes c on c.id = s.corte_id
                        join obras o on o.id = c.obra_id join trabajadores t on t.id = c.oficial_id
                        join actividades a on a.id = s.actividad_id
                        where c.fecha_corte between ? and ?
                          and not exists (select 1 from cortes_anulados x where x.corte_id = c.id)
                        order by c.fecha_corte, oficial, a.nombre""", (desde.isoformat(), hasta.isoformat()))


def lugares_usados(obra_id: str) -> list[str]:
    """Sitios ya escritos en esta obra (para sugerirlos y no escribirlos otra vez)."""
    return [f["lugar"] for f in _consulta("""select s.lugar, max(c.recibido_en) as ult from cortes_sitios s
                                             join cortes c on c.id = s.corte_id where c.obra_id = ?
                                             and s.lugar <> 'Sin especificar'
                                             group by s.lugar order by ult desc limit 60""", (obra_id,))]


def ayudantes_de_corte(corte_id: str) -> list[dict]:
    return _consulta("""select t.id, t.nombres || ' ' || t.apellidos as nombre, ca.valor
                        from cortes_ayudantes ca join trabajadores t on t.id = ca.ayudante_id
                        where ca.corte_id = ? order by nombre""", (corte_id,))


def pagos_ayudantes(desde: date, hasta: date) -> list[dict]:
    """Lo que los oficiales les pagan a sus ayudantes en un periodo (sin cortes anulados)."""
    return _consulta("""select t.id as ayudante_id, t.nombres || ' ' || t.apellidos as ayudante,
                               sum(ca.valor) as total, count(*) as cortes,
                               group_concat(distinct tof.nombres || ' ' || tof.apellidos) as oficiales
                        from cortes_ayudantes ca
                        join cortes c on c.id = ca.corte_id
                        join trabajadores t on t.id = ca.ayudante_id
                        join trabajadores tof on tof.id = c.oficial_id
                        where c.fecha_corte between ? and ?
                          and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)
                        group by t.id order by ayudante""", (desde.isoformat(), hasta.isoformat()))


def detalle_corte(corte_id: str) -> list[dict]:
    filas = _consulta("""select d.cantidad, d.valor_unitario, d.total, a.nombre, a.unidad
                         from cortes_detalle d join actividades a on a.id = d.actividad_id
                         where d.corte_id = ? order by a.nombre""", (corte_id,))
    return [{"cantidad": f["cantidad"], "valor_unitario": f["valor_unitario"], "total": f["total"],
             "actividades": {"nombre": f["nombre"], "unidad": f["unidad"]}} for f in filas]


def descuento_de_corte(corte_id: str) -> float:
    f = _consulta("select coalesce(sum(valor), 0) as v from anticipos where corte_id = ? and tipo = 'descuento'",
                  (corte_id,))
    return float(f[0]["v"])


def _pagos(where: str, params) -> list[dict]:
    return _consulta(f"""
        select v.oficial_id as trabajador_id, v.oficial, v.quincena,
               sum(v.total) as total_cortes,
               coalesce(sum(d.descuento), 0) as descuentos,
               sum(v.total) - coalesce(sum(d.descuento), 0) - sum(v.salud) - sum(v.caspete) - sum(v.retenido) as neto,
               sum(v.pago_ayudantes) as pago_ayudantes,
               sum(v.salud) as salud, sum(v.caspete) as caspete, sum(v.retenido) as retenido,
               sum(v.total) - coalesce(sum(d.descuento), 0) - sum(v.salud) - sum(v.caspete) - sum(v.retenido)
                 - sum(v.pago_ayudantes) as neto_oficial,
               count(*) as numero_cortes
        from ({V_CORTES}) v
        left join (select corte_id, sum(valor) as descuento from anticipos
                   where tipo = 'descuento' group by corte_id) d on d.corte_id = v.id
        where not v.anulado {where}
        group by v.oficial_id, v.oficial, v.quincena
        order by v.quincena desc, v.oficial""", params)


def pagos_quincena(quincena: date | None = None) -> list[dict]:
    if quincena:
        return _pagos("and v.quincena = ?", (quincena.isoformat(),))
    return _pagos("", ())


def pagos_del_anio(anio: int) -> list[dict]:
    return _pagos("and v.quincena between ? and ?", (f"{anio}-01-01", f"{anio}-12-31"))


def _saldos(where: str, params) -> list[dict]:  # misma regla que saldo_en()
    return _consulta(f"""
        select t.id as trabajador_id, t.nombres || ' ' || t.apellidos as trabajador,
               coalesce(sum(case when a.tipo = 'anticipo' then a.valor else -a.valor end), 0) as saldo
        from trabajadores t
        left join anticipos a on a.trabajador_id = t.id
             and not exists (select 1 from cortes_anulados ca where ca.corte_id = a.corte_id)
        {where}
        group by t.id order by trabajador""", params)


def saldos_anticipos() -> list[dict]:
    return [s for s in _saldos("", ()) if abs(float(s["saldo"])) > 0.005]


def saldo_anticipo(trabajador_id: str) -> float:
    filas = _saldos("where t.id = ?", (trabajador_id,))
    return float(filas[0]["saldo"]) if filas else 0.0


def alertas_alturas() -> list[dict]:
    hoy = date.today()
    salida = []
    for t in trabajadores():
        vence = t["curso_alturas_vence"]
        dias = (date.fromisoformat(vence) - hoy).days if vence else None
        if dias is None or dias <= 30:
            salida.append({"id": t["id"], "cedula": t["cedula"], "trabajador": f"{t['nombres']} {t['apellidos']}",
                           "cargo": t["cargo"], "curso_alturas_vence": vence, "dias_restantes": dias})
    return sorted(salida, key=lambda a: (a["dias_restantes"] is not None, a["dias_restantes"] or 0))


# ---------------------------------------------------------------------------
# Ahorros (retenido): lo que se le guarda al oficial en cada corte y se le entrega después
# ---------------------------------------------------------------------------
def ahorros(anio: int | None = None) -> list[dict]:
    """Por trabajador: retenido en el año (o en total), lo ya entregado y lo que se le debe (saldo).
    El saldo siempre cuenta todo (no solo el año), para que nunca se pierda un peso."""
    filtro = "and c.fecha_corte between ? and ?" if anio else ""
    params = (f"{anio}-01-01", f"{anio}-12-31") if anio else ()
    filas = _consulta(f"""
        select t.id as trabajador_id, t.nombres || ' ' || t.apellidos as trabajador,
               coalesce((select sum(cd.valor) from cortes_descuentos cd join cortes c on c.id = cd.corte_id
                         where cd.concepto = 'retenido' and c.oficial_id = t.id {filtro}
                         and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)), 0) as retenido,
               coalesce((select count(*) from cortes_descuentos cd join cortes c on c.id = cd.corte_id
                         where cd.concepto = 'retenido' and c.oficial_id = t.id {filtro}
                         and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)), 0) as veces,
               coalesce((select sum(cd.valor) from cortes_descuentos cd join cortes c on c.id = cd.corte_id
                         where cd.concepto = 'retenido' and c.oficial_id = t.id
                         and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)), 0)
               - coalesce((select sum(e.valor) from ahorros_entregas e where e.trabajador_id = t.id), 0) as saldo,
               coalesce((select sum(e.valor) from ahorros_entregas e where e.trabajador_id = t.id), 0) as entregado
        from trabajadores t order by trabajador""", params * 2)
    return [f for f in filas if float(f["retenido"]) or float(f["saldo"]) or float(f["entregado"])]


def ahorro_de(trabajador_id: str) -> float:
    """Lo que se le tiene guardado al trabajador (retenido menos lo ya entregado)."""
    f = [a for a in ahorros() if a["trabajador_id"] == trabajador_id]
    return float(f[0]["saldo"]) if f else 0.0


def ultimo_retenido(oficial_id: str) -> float:
    """Cuánto se le guardó en su último corte (para sugerirlo)."""
    f = _consulta("""select cd.valor from cortes_descuentos cd join cortes c on c.id = cd.corte_id
                     where cd.concepto = 'retenido' and c.oficial_id = ?
                     and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)
                     order by c.recibido_en desc limit 1""", (oficial_id,))
    return float(f[0]["valor"]) if f else 0.0


def entregar_ahorro(trabajador_id: str, valor: float, fecha: date, observaciones: str | None = None):
    """El gerente registra que se le entregó al trabajador su ahorro (todo o una parte)."""
    _exigir_rol("gerente")
    valor = float(valor or 0)
    if valor <= 0:
        raise ErrorApp("Escribe cuánto se le entrega.")

    def guardar(con):
        saldo = con.execute("""select coalesce((select sum(cd.valor) from cortes_descuentos cd join cortes c on c.id = cd.corte_id
                                where cd.concepto = 'retenido' and c.oficial_id = ?
                                and not exists (select 1 from cortes_anulados a where a.corte_id = c.id)), 0)
                               - coalesce((select sum(valor) from ahorros_entregas where trabajador_id = ?), 0)""",
                            (trabajador_id, trabajador_id)).fetchone()[0]
        if valor > float(saldo) + 0.01:
            raise ErrorApp(f"Solo tiene {_pesos(float(saldo))} ahorrados. No se le puede entregar más que eso.")
        _insertar(con, "ahorros_entregas", {"id": nuevo_id(), "trabajador_id": trabajador_id, "valor": valor,
                                            "fecha": fecha.isoformat(), "recibido_en": ahora(),
                                            "registrado_por": _perfil()["id"], "observaciones": observaciones})
    return _escribir(guardar)


# ---------------------------------------------------------------------------
# Base de datos completa para Excel (todas las quincenas o un periodo)
# ---------------------------------------------------------------------------
def datos_para_excel(desde: date | None = None, hasta: date | None = None) -> dict:
    """Todo lo necesario para el Excel: cada corte con su detalle, sitios, ayudantes y descuentos,
    anticipos, ahorros, trabajadores y precios. Sin fechas = toda la base de datos."""
    _exigir_rol("gerente", "secretaria")
    rango_c = "where c.fecha_corte between ? and ?" if desde else ""
    rango_a = "where a.fecha between ? and ?" if desde else ""
    p = (desde.isoformat(), hasta.isoformat()) if desde else ()
    estado = """case when not exists (select 1 from cortes_anulados x where x.corte_id = c.id) then 'Válido'
                     when exists (select 1 from cortes r where r.reemplaza = c.id) then 'Corregido'
                     else 'Anulado' end"""
    cortes = _consulta(f"""
        select v.*, {estado} as estado, tof.cedula as cedula, u.nombre as anotado_por,
               coalesce((select sum(a.valor) from anticipos a where a.corte_id = c.id and a.tipo = 'descuento'), 0)
                 as descuento_anticipo,
               (select motivo from cortes_anulados x where x.corte_id = c.id) as motivo_anulacion,
               (select group_concat(ac.nombre || ' ' || replace(printf('%g', d.cantidad), '.', ',') || ' ' || ac.unidad
                                    || ' a ' || printf('%.0f', d.valor_unitario), '; ')
                from cortes_detalle d join actividades ac on ac.id = d.actividad_id where d.corte_id = c.id)
                 as actividades_texto,
               (select group_concat(t2.nombres || ' ' || t2.apellidos || ' (' || printf('%.0f', ca.valor) || ')', '; ')
                from cortes_ayudantes ca join trabajadores t2 on t2.id = ca.ayudante_id where ca.corte_id = c.id)
                 as ayudantes_texto
        from ({V_CORTES}) v join cortes c on c.id = v.id
        join trabajadores tof on tof.id = c.oficial_id
        left join usuarios u on u.id = c.registrado_por
        {rango_c} order by c.fecha_corte, v.oficial""", p)
    detalle = _consulta(f"""
        select {QUINCENA} as quincena, c.periodo_desde, c.fecha_corte, o.nombre as obra,
               t.nombres || ' ' || t.apellidos as oficial, t.cedula, ac.nombre as actividad, ac.unidad,
               d.cantidad, d.valor_unitario, d.total, {estado} as estado
        from cortes_detalle d join cortes c on c.id = d.corte_id join obras o on o.id = c.obra_id
        join trabajadores t on t.id = c.oficial_id join actividades ac on ac.id = d.actividad_id
        {rango_c} order by c.fecha_corte, oficial, actividad""", p)
    sitios = _consulta(f"""
        select {QUINCENA} as quincena, c.fecha_corte, o.nombre as obra, t.nombres || ' ' || t.apellidos as oficial,
               ac.nombre as actividad, s.lugar, s.cantidad, ac.unidad, {estado} as estado
        from cortes_sitios s join cortes c on c.id = s.corte_id join obras o on o.id = c.obra_id
        join trabajadores t on t.id = c.oficial_id join actividades ac on ac.id = s.actividad_id
        {rango_c} order by c.fecha_corte, oficial, actividad""", p)
    ayudantes = _consulta(f"""
        select {QUINCENA} as quincena, c.fecha_corte, o.nombre as obra, t.nombres || ' ' || t.apellidos as oficial,
               a.nombres || ' ' || a.apellidos as ayudante, a.cedula as cedula_ayudante, ca.valor, {estado} as estado
        from cortes_ayudantes ca join cortes c on c.id = ca.corte_id join obras o on o.id = c.obra_id
        join trabajadores t on t.id = c.oficial_id join trabajadores a on a.id = ca.ayudante_id
        {rango_c} order by c.fecha_corte, oficial""", p)
    anticipos = _consulta(f"""
        select a.fecha, t.nombres || ' ' || t.apellidos as trabajador, t.cedula, a.tipo, a.valor,
               o.nombre as obra, a.observaciones, u.nombre as anotado_por,
               case when a.corte_id is not null and exists (select 1 from cortes_anulados x where x.corte_id = a.corte_id)
                    then 'No cuenta (corte anulado)' else 'Cuenta' end as estado
        from anticipos a join trabajadores t on t.id = a.trabajador_id left join obras o on o.id = a.obra_id
        left join usuarios u on u.id = a.registrado_por {rango_a} order by a.fecha, trabajador""", p)
    entregas = _consulta(f"""
        select e.fecha, t.nombres || ' ' || t.apellidos as trabajador, t.cedula, e.valor, e.observaciones,
               u.nombre as anotado_por
        from ahorros_entregas e join trabajadores t on t.id = e.trabajador_id
        left join usuarios u on u.id = e.registrado_por
        {rango_a.replace('a.fecha', 'e.fecha')} order by e.fecha""", p)
    trabajadores_l = _consulta("""
        select t.cedula, t.nombres, t.apellidos, t.cargo, t.forma_pago, o.nombre as obra, t.fecha_ingreso,
               t.fecha_retiro, t.activo
        from trabajadores t left join obras o on o.id = t.obra_id order by t.apellidos, t.nombres""")
    precios = _consulta("""
        select o.nombre as obra, ac.nombre as actividad, ac.unidad,
               case when tr.id is null then 'Precio de la obra' else tr.nombres || ' ' || tr.apellidos end as para,
               ta.valor_unitario, ta.vigente_desde
        from tarifas ta join obras o on o.id = ta.obra_id join actividades ac on ac.id = ta.actividad_id
        left join trabajadores tr on tr.id = ta.trabajador_id order by obra, actividad, ta.vigente_desde""")
    return {"cortes": cortes, "detalle": detalle, "sitios": sitios, "ayudantes": ayudantes, "anticipos": anticipos,
            "entregas": entregas, "ahorros": ahorros(), "saldos": saldos_anticipos(), "trabajadores": trabajadores_l,
            "precios": precios}


def quincenas_con_cortes() -> list[str]:
    """Fechas de inicio de las quincenas que tienen cortes, de la más reciente a la más vieja."""
    return [f["q"] for f in _consulta(f"select distinct {QUINCENA} as q from cortes c order by q desc")]
