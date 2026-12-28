"""Datos INVENTADOS para la base de prueba.

Nombres, cédulas, obras y precios son ficticios: sirven para mostrar y probar
la app. Se generan con una semilla fija, así que siempre salen iguales.
"""
import random
from datetime import date, datetime, timedelta

from lib.backends.sqlite_db import hash_clave, insertar_corte, nuevo_id

USUARIOS = [
    # correo, contraseña, nombre, rol
    ("gerente@construgomez.demo", "demo1234", "Jorge Gómez (demo)", "gerente"),
    ("coordinador@construgomez.demo", "demo1234", "Luis Fernando Arango (demo)", "coordinador"),
    ("coordinador2@construgomez.demo", "demo1234", "Andrés Felipe Ruiz (demo)", "coordinador"),
    ("secretaria@construgomez.demo", "demo1234", "Paula Andrea Zapata (demo)", "secretaria"),
]

OBRAS = [
    # nombre, municipio, contrato, activa
    ("Torres de San Antonio", "Rionegro", "VIS", True),
    ("Mirador del Lago", "La Ceja", "No VIS", True),
    ("Reserva de Niquía", "Bello", "VIS", True),
    ("Altos de la Loma", "Envigado", "No VIS", True),
    ("Parque Residencial El Carmen", "El Carmen de Viboral", "VIS", False),
]

# nombre, unidad, precio No VIS (pesos). VIS = 85 % del precio No VIS.
ACTIVIDADES = [
    ("Pega de mampostería - ladrillo común", "m2", 22000),
    ("Pega de mampostería - bloque", "m2", 19000),
    ("Pega de mampostería - ladrillo fachada", "m2", 30000),
    ("Vaciado de dovelas", "ml", 6500),
    ("Anclajes", "und", 3500),
    ("Revoque", "m2", 13000),
    ("Friso", "m2", 8500),
    ("Aplicación de Sismoflex (juntas)", "ml", 5500),
    ("Vaciado de lagrimales", "ml", 7500),
    ("Resane de apartamentos (obra negra)", "m2", 4500),
]
# Cantidad semanal típica (mínimo, máximo) por actividad
RANGOS = {
    "Pega de mampostería - ladrillo común": (20, 45), "Pega de mampostería - bloque": (25, 60),
    "Pega de mampostería - ladrillo fachada": (12, 30), "Vaciado de dovelas": (20, 60), "Anclajes": (20, 80),
    "Revoque": (30, 70), "Friso": (40, 90), "Aplicación de Sismoflex (juntas)": (30, 80),
    "Vaciado de lagrimales": (10, 30), "Resane de apartamentos (obra negra)": (40, 100),
}
# Qué actividades se están haciendo en cada obra (según su etapa)
ETAPA = {
    "Torres de San Antonio": ["Pega de mampostería - bloque", "Vaciado de dovelas", "Anclajes"],
    "Mirador del Lago": ["Pega de mampostería - ladrillo fachada", "Revoque", "Aplicación de Sismoflex (juntas)",
                         "Vaciado de lagrimales"],
    "Reserva de Niquía": ["Revoque", "Friso", "Resane de apartamentos (obra negra)"],
    "Altos de la Loma": ["Pega de mampostería - ladrillo común", "Pega de mampostería - bloque", "Vaciado de dovelas",
                         "Anclajes"],
}

NOMBRES = ["Juan Carlos", "José Luis", "Wilson", "Jhon Jairo", "Diego Alejandro", "Fabio", "Hernán", "Óscar Darío",
           "Albeiro", "Edwin", "Rubén Darío", "Gustavo", "Sebastián", "Yeison", "Brayan", "Duván", "Kevin Andrés",
           "Elkin", "Jairo", "Alexander", "Mauricio", "Wilmar", "Cristian", "Luis Alberto", "Héctor", "Néstor",
           "Fredy", "Robinson"]
APELLIDOS = ["Restrepo", "Ospina", "Valencia", "Cardona", "Muñoz", "Giraldo", "Mesa", "Agudelo", "Londoño",
             "Henao", "Montoya", "Castaño", "Patiño", "Quintero", "Rendón", "Tobón", "Zuluaga", "Correa", "Mejía",
             "Sánchez", "Álvarez", "Vélez", "Arboleda", "Hincapié"]
EPS = ["Sura", "Nueva EPS", "Sanitas", "Salud Total", "Coosalud"]
FONDOS = ["Porvenir", "Protección", "Colfondos", "Colpensiones"]


def llenar(con):
    rnd = random.Random(2026)
    hoy = date.today()
    ins = lambda tabla, d: con.execute(  # noqa: E731
        f"insert into {tabla} ({', '.join(d)}) values ({', '.join('?' * len(d))})", tuple(d.values()))

    # --- Usuarios ------------------------------------------------------------
    usuarios = {}
    for correo, clave, nombre, rol in USUARIOS:
        uid = nuevo_id()
        usuarios[correo] = uid
        ins("usuarios", {"id": uid, "correo": correo, "clave_hash": hash_clave(clave), "nombre": nombre, "rol": rol})
    gerente = usuarios["gerente@construgomez.demo"]
    coordinadores = [usuarios["coordinador@construgomez.demo"], usuarios["coordinador2@construgomez.demo"]]

    # --- Obras y actividades ----------------------------------------------------
    obras = {}
    for nombre, municipio, contrato, activa in OBRAS:
        oid = nuevo_id()
        obras[nombre] = {"id": oid, "tipo": contrato, "activa": activa}
        ins("obras", {"id": oid, "nombre": nombre, "municipio": municipio, "tipo_contrato": contrato,
                      "activa": int(activa), "created_at": "2026-06-15T08:00:00"})
    acts = {}
    for nombre, unidad, precio in ACTIVIDADES:
        aid = nuevo_id()
        acts[nombre] = {"id": aid, "precio": precio, "unidad": unidad}
        ins("actividades", {"id": aid, "nombre": nombre, "unidad": unidad})

    # --- Trabajadores ----------------------------------------------------------------
    usados = set()

    def persona():
        while True:
            n, a1, a2 = rnd.choice(NOMBRES), rnd.choice(APELLIDOS), rnd.choice(APELLIDOS)
            if (n, a1) not in usados and a1 != a2:
                usados.add((n, a1))
                return n, f"{a1} {a2}"

    def vencimiento_alturas(i):
        if i == 3:
            return None                                   # sin registrar
        if i == 5:
            return (hoy - timedelta(days=12)).isoformat()  # vencido
        if i in (8, 14):
            return (hoy + timedelta(days=rnd.randint(5, 25))).isoformat()  # por vencer
        return (hoy + timedelta(days=rnd.randint(60, 400))).isoformat()

    trabajadores = {"Oficial": [], "Ayudante": [], "Patio": []}
    plan = [("Oficial", "corte")] * 12 + [("Ayudante", "corte")] * 9 + [("Patio", "jornal")] * 5
    for i, (cargo, pago) in enumerate(plan):
        n, a = persona()
        tid = nuevo_id()
        trabajadores[cargo].append(tid)
        ins("trabajadores", {
            "id": tid, "cedula": str(rnd.randint(70_000_000, 1_152_000_000)), "nombres": n, "apellidos": a,
            "cargo": cargo, "forma_pago": pago, "telefono": f"3{rnd.randint(0, 2)}{rnd.randint(0, 9)}"
            f"{rnd.randint(1_000_000, 9_999_999)}", "direccion": f"Calle {rnd.randint(10, 120)} # "
            f"{rnd.randint(10, 90)}-{rnd.randint(10, 99)}", "contacto_emergencia_nombre": f"{rnd.choice(NOMBRES)} "
            f"{a.split()[0]}", "contacto_emergencia_tel": f"31{rnd.randint(0, 9)}{rnd.randint(1_000_000, 9_999_999)}",
            "eps": rnd.choice(EPS), "arl": "Sura ARL", "fondo_pension": rnd.choice(FONDOS),
            "curso_alturas_vence": vencimiento_alturas(i), "activo": 0 if i == 20 else 1,
            "created_at": "2026-06-20T08:00:00", "creado_por": gerente,
        })

    # --- Precios por obra -------------------------------------------------------------
    for nombre, o in obras.items():
        factor = 0.85 if o["tipo"] == "VIS" else 1.0
        for anombre, a in acts.items():
            ins("tarifas", {"id": nuevo_id(), "obra_id": o["id"], "actividad_id": a["id"], "trabajador_id": None,
                            "valor_unitario": round(a["precio"] * factor, -2), "vigente_desde": "2026-07-01",
                            "created_at": "2026-07-01T08:00:00", "creado_por": gerente})
    # Un aumento de precio a partir del 1 de noviembre (muestra el historial de precios)
    ins("tarifas", {"id": nuevo_id(), "obra_id": obras["Torres de San Antonio"]["id"],
                    "actividad_id": acts["Pega de mampostería - bloque"]["id"], "trabajador_id": None,
                    "valor_unitario": round(19000 * 0.85 * 1.05, -2), "vigente_desde": "2026-11-01",
                    "created_at": "2026-10-30T10:00:00", "creado_por": gerente})
    # Dos oficiales con precio especial (son "muy exigentes con su pago")
    for tid in trabajadores["Oficial"][:2]:
        ins("tarifas", {"id": nuevo_id(), "obra_id": obras["Altos de la Loma"]["id"],
                        "actividad_id": acts["Pega de mampostería - bloque"]["id"], "trabajador_id": tid,
                        "valor_unitario": 20500, "vigente_desde": "2026-07-01",
                        "created_at": "2026-07-01T08:00:00", "creado_por": gerente})

    # --- Cortes semanales y anticipos (últimas ~8 semanas) --------------------------------
    activas = [n for n, o in obras.items() if o["activa"]]
    oficiales = trabajadores["Oficial"]
    ayudantes = trabajadores["Ayudante"][:-1]  # el último está inactivo
    asignacion = {nombre: oficiales[i * 3:(i + 1) * 3] for i, nombre in enumerate(activas)}
    pareja = {of: ayudantes[i % len(ayudantes)] for i, of in enumerate(oficiales)}

    # Cada trabajador queda asignado a la obra donde trabaja
    for obra_nombre, ofs in asignacion.items():
        for of in ofs:
            for tid in (of, pareja[of]):
                con.execute("update trabajadores set obra_id = ?, fecha_ingreso = ? where id = ?",
                            (obras[obra_nombre]["id"], "2026-07-01", tid))
    for i, tid in enumerate(trabajadores["Patio"]):
        con.execute("update trabajadores set obra_id = ?, fecha_ingreso = ? where id = ?",
                    (obras[activas[i % len(activas)]]["id"], "2026-07-01", tid))

    inicio = hoy - timedelta(weeks=8)
    miercoles = inicio + timedelta(days=(2 - inicio.weekday()) % 7)
    pendientes = {}  # oficial -> anticipo por descontar
    anulado_hecho = False
    semana = miercoles
    while semana <= hoy:
        for k, obra in enumerate(activas):
            fecha = semana + timedelta(days=k % 2)  # miércoles o jueves
            if fecha > hoy:
                continue
            coord = coordinadores[k % 2]
            for of in asignacion[obra]:
                if rnd.random() < 0.1:  # a veces un oficial no tiene corte esa semana
                    continue
                elegidas = rnd.sample(ETAPA[obra], k=rnd.randint(1, min(3, len(ETAPA[obra]))))
                items = []
                for a in elegidas:
                    lo, hi = RANGOS[a]
                    cant = rnd.randint(lo, hi) if acts[a]["unidad"] == "und" else round(rnd.uniform(lo, hi) * 2) / 2
                    items.append({"actividad_id": acts[a]["id"], "cantidad": cant})
                momento = datetime.combine(fecha, datetime.min.time()).replace(
                    hour=rnd.randint(14, 17), minute=rnd.randint(0, 59)).isoformat()
                descuento = pendientes.pop(of, 0)
                ayud = pareja[of] if rnd.random() < 0.75 else None
                cid = insertar_corte(con, obras[obra]["id"], of, ayud, fecha.isoformat(), items, 0, None, coord, momento)
                total = con.execute("select sum(total) from cortes_detalle where corte_id = ?", (cid,)).fetchone()[0]
                if descuento:
                    d = min(descuento, total)
                    ins("anticipos", {"id": nuevo_id(), "trabajador_id": of, "obra_id": obras[obra]["id"],
                                      "tipo": "descuento", "valor": d, "corte_id": cid, "fecha": fecha.isoformat(),
                                      "fecha_en_obra": momento, "recibido_en": momento, "registrado_por": coord,
                                      "observaciones": "Descontado en el corte"})
                # Un corte mal registrado que el gerente anuló y se volvió a registrar
                if not anulado_hecho and semana > inicio + timedelta(weeks=3):
                    anulado_hecho = True
                    ins("cortes_anulados", {"corte_id": cid, "motivo": "Cantidad de bloque mal anotada (se registró de nuevo)",
                                            "anulado_en": momento, "anulado_por": gerente})
                    items2 = [dict(it, cantidad=max(1, round(it["cantidad"] * 0.8))) for it in items]
                    insertar_corte(con, obras[obra]["id"], of, ayud, fecha.isoformat(), items2, 0,
                                   "Corrige el corte anulado", coord, momento)
                # Anticipo proyectado hasta el sábado (se descuenta en el corte siguiente)
                if rnd.random() < 0.3:
                    valor = rnd.choice([100000, 150000, 200000, 250000])
                    pendientes[of] = pendientes.get(of, 0) + valor
                    ins("anticipos", {"id": nuevo_id(), "trabajador_id": of, "obra_id": obras[obra]["id"],
                                      "tipo": "anticipo", "valor": valor, "corte_id": None, "fecha": fecha.isoformat(),
                                      "fecha_en_obra": momento, "recibido_en": momento, "registrado_por": coord,
                                      "observaciones": "Proyección hasta el sábado"})
        semana += timedelta(weeks=1)
