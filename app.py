"""Construgomez JLK - Control de cortes de obra.

Ejecutar en el computador:  streamlit run app.py

Sin configurar nada, la app arranca con una base de datos de PRUEBA con datos
inventados. Para los datos reales de la empresa, .streamlit/secrets.toml debe
tener MODO = "local" (o los datos de Supabase). Ver README.
"""
from datetime import date

import streamlit as st

from lib import db
from lib.backends.demo_datos import USUARIOS
from lib.ui import ROL_TEXTO, aplicar_estilo, aviso_demo, marca, tarjeta_usuario, titulo_seccion

st.set_page_config(page_title="Construgomez JLK · Cortes", page_icon="assets/icono.png", layout="centered")
aplicar_estilo()
MODO = db.modo()
MODO_DEMO = MODO == "demo"

DESCRIPCION_ROL = {
    "gerente": (":material/monitoring:", "Ve el panel, los pagos y administra obras y precios"),
    "coordinador": (":material/straighten:", "Registra cortes y anticipos desde la obra"),
    "secretaria": (":material/folder_open:", "Consulta pagos y descarga el Excel"),
}




def panel_marca():
    """Columna azul de la entrada, con el logo y lo que hace la app."""
    with st.container(key="login_marca"):
        with st.container():
            st.image("assets/logo_construgomez.png", width=190)
            st.markdown('<div class="cg-lg-t">Control de cortes de obra</div>'
                        '<div class="cg-lg-s">Cortes, anticipos y pagos de las cuadrillas en un solo lugar, '
                        'con el cálculo automático y el historial de cada trabajador.</div>'
                        '<ul class="cg-lg-l">'
                        '<li><b>✓</b>Cortes por cuadrilla con el precio de cada obra</li>'
                        '<li><b>✓</b>Anticipos y descuentos sin olvidos</li>'
                        '<li><b>✓</b>Pagos por quincena y acumulado del año</li>'
                        '<li><b>✓</b>Registros que no se pueden modificar</li></ul>', unsafe_allow_html=True)
        st.markdown(f'<div class="cg-lg-pie">Construgomez JLK S.A.S · {date.today().year}</div>', unsafe_allow_html=True)


def pantalla_login():
    st.set_page_config(layout="wide")
    izq, der = st.columns([1.05, 1], gap="large")
    with izq:
        panel_marca()
    with der:
        formulario_login()


def formulario_login():
    st.markdown('<div class="cg-bien">Bienvenido</div><div class="cg-bien-s">Entra con tu correo y tu contraseña.</div>',
                unsafe_allow_html=True)
    if aviso := st.session_state.pop("aviso_inicio", None):
        st.warning(aviso, icon=":material/lock:")
    if aviso := st.session_state.pop("aviso_inicio_ok", None):
        st.success(aviso, icon=":material/check_circle:")
    with st.form("login"):
        correo = st.text_input("Correo", placeholder="tucorreo@empresa.com")
        clave = st.text_input("Contraseña", type="password")
        entrar = st.form_submit_button("Entrar", type="primary", width="stretch")
    if entrar:
        if not correo or not clave:
            st.error("Escribe tu correo y tu contraseña.")
        else:
            try:
                db.iniciar_sesion(correo, clave)
                st.rerun()
            except db.ErrorApp as e:
                st.error(str(e))
    if not MODO_DEMO:
        st.caption("¿No tienes usuario o olvidaste tu contraseña? Pídeselo al gerente: solo él crea usuarios "
                   "y cambia contraseñas, en la página **Usuarios**.")

    if MODO_DEMO:
        titulo_seccion("Versión de prueba", "Datos inventados. Todos los usuarios usan la contraseña demo1234.")
        orden = sorted(USUARIOS, key=lambda u: ["gerente@", "coordinador@", "secretaria@", "coordinador2@"].index(
            u[0].split("construgomez")[0]))
        for i, (correo_demo, clave_demo, nombre_demo, rol) in enumerate(orden):
            if i % 2 == 0:
                cols = st.columns(2)  # una fila por cada pareja, así el orden se mantiene en el celular
            icono, texto = DESCRIPCION_ROL[rol]
            titulo = {"gerente": "Gerente", "secretaria": "Secretaria"}.get(
                rol, "Coordinador 2" if correo_demo.startswith("coordinador2") else "Coordinador")
            with cols[i % 2].container(border=True):
                st.markdown(f"{icono} **{titulo}**")
                st.caption(texto)
                if st.button("Entrar", key=f"demo_{correo_demo}", width="stretch"):
                    try:
                        db.iniciar_sesion(correo_demo, clave_demo)
                        st.rerun()
                    except db.ErrorApp:
                        st.error("A este usuario de prueba le cambiaron la contraseña. Entra con el formulario "
                                 "de arriba o pide al gerente de prueba «Reiniciar datos de prueba».")


def es_computador_local() -> bool:
    """True si la app se abrió en el mismo computador (no por un enlace de internet)."""
    try:
        host = (st.context.headers.get("Host") or "").split(":")[0].lower()
    except Exception:
        host = ""
    return host in ("", "localhost", "127.0.0.1", "[::1]")


def configuracion_inicial():
    """Base real vacía: se crea la cuenta del gerente (la primera de la app)."""
    marca("Configuración inicial")
    if not es_computador_local():
        # Nadie que llegue por el enlace público puede crearse como gerente
        st.error("La app todavía no tiene usuarios. La cuenta del gerente solo se puede crear en el computador "
                 "donde está instalada la app (abriendo http://localhost:8501).", icon=":material/lock:")
        return
    st.info("La app todavía no tiene usuarios. Crea tu cuenta de **gerente** para entrar. "
            "Los trabajadores y la obra ya están cargados.", icon=":material/shield_person:")
    with st.form("primer_gerente"):
        nombre_g = st.text_input("Nombre completo del gerente")
        correo_g = st.text_input("Correo")
        clave_g = st.text_input("Contraseña (mínimo 8 caracteres)", type="password")
        clave_g2 = st.text_input("Repite la contraseña", type="password")
        crear = st.form_submit_button("Crear cuenta y entrar", type="primary", width="stretch")
    if crear:
        if clave_g != clave_g2:
            st.error("Las contraseñas no coinciden.")
        else:
            try:
                db.crear_primer_gerente(nombre_g, correo_g, clave_g)
                st.rerun()
            except db.ErrorApp as e:
                st.error(str(e))

    # Opcional: traer el usuario y los datos de otra copia de la app que ya se usó en este computador
    with st.expander("¿Ya tenías la app en otra carpeta y quieres traer tus datos?"):
        if "bases_anteriores" not in st.session_state:
            try:
                st.session_state.bases_anteriores = db.buscar_bases_anteriores()
            except Exception:
                st.session_state.bases_anteriores = []
        anteriores = st.session_state.bases_anteriores
        for i, b in enumerate(anteriores[:3]):
            with st.container(border=True):
                st.markdown(f"**Usuarios:** {', '.join(b['usuarios'])}  \n"
                            f"Última vez usada: {b['modificado']:%d/%m/%Y %I:%M %p}")
                st.caption(b["ruta"])
                if st.button("Traer esta copia (con su usuario y contraseña)", key=f"traer_{i}", width="stretch",
                             icon=":material/login:"):
                    try:
                        db.traer_base(b["ruta"])
                        st.session_state.pop("bases_anteriores", None)
                        st.session_state.aviso_inicio_ok = "Listo, ya puedes entrar con tu usuario de siempre."
                        st.rerun()
                    except db.ErrorApp as e:
                        st.error(str(e))
        st.markdown("También puedes escoger el archivo a mano: en la carpeta anterior entra a **datos** "
                    "y escoge **construgomez.db**.")
        archivo = st.file_uploader("Archivo construgomez.db", type=["db"], key="subir_base")
        if archivo and st.button("Usar este archivo y entrar", width="stretch"):
            try:
                db.traer_base(archivo.getvalue())
                st.session_state.pop("bases_anteriores", None)
                st.session_state.aviso_inicio_ok = "Listo, ya puedes entrar con tu usuario de siempre."
                st.rerun()
            except db.ErrorApp as e:
                st.error(str(e))


perfil = db.perfil_actual()

if not perfil:
    if MODO == "local" and not db.hay_usuarios():
        configuracion_inicial()
    else:
        pantalla_login()
    st.stop()

if not db.usuario_vigente(perfil["id"]):
    # El gerente desactivó este usuario mientras tenía la sesión abierta
    db.cerrar_sesion()
    st.session_state.aviso_inicio = "Tu usuario fue desactivado. Habla con el gerente."
    st.rerun()

rol = perfil["rol"]

# --- Páginas según el rol ------------------------------------------------------
COORD = rol == "coordinador"
p_corte = st.Page("paginas/registrar_corte.py", title="Anotar cortes" if COORD else "Registrar corte",
                  icon=":material/straighten:", default=COORD)
st.session_state.pagina_corte = p_corte  # para ir a editar un corte desde Historial o Lo anotado
p_anticipo = st.Page("paginas/registrar_anticipo.py", title="Anticipos" if COORD else "Registrar anticipo", icon=":material/payments:")
p_historial = st.Page("paginas/historial.py", title="Lo anotado" if COORD else "Historial de cortes", icon=":material/receipt_long:")
p_panel = st.Page("paginas/panel.py", title="Panel y pagos", icon=":material/monitoring:", default=not COORD)
p_trab = st.Page("paginas/trabajadores.py", title="Trabajadores", icon=":material/engineering:")
p_obras = st.Page("paginas/obras_tarifas.py", title="Obras y precios", icon=":material/apartment:")
p_importar = st.Page("paginas/importar_personal.py", title="Importar personal", icon=":material/upload_file:")
p_usuarios = st.Page("paginas/usuarios.py", title="Usuarios", icon=":material/manage_accounts:")


def mi_cuenta():
    """Cambiar la contraseña propia y salir."""
    if MODO != "supabase":
        with st.expander("Cambiar mi contraseña", icon=":material/key:"):
            with st.form("mi_clave", clear_on_submit=True):
                actual = st.text_input("Contraseña actual", type="password")
                nueva = st.text_input("Contraseña nueva (mínimo 8 caracteres)", type="password")
                nueva2 = st.text_input("Repite la contraseña nueva", type="password")
                cambiar = st.form_submit_button("Cambiar contraseña", type="primary", width="stretch")
            if cambiar:
                if nueva != nueva2:
                    st.error("Las contraseñas nuevas no coinciden.")
                else:
                    try:
                        db.cambiar_mi_clave(actual, nueva)
                        st.success("Contraseña cambiada. Úsala la próxima vez que entres.")
                    except db.ErrorApp as e:
                        st.error(str(e))
    if st.button("Salir de la app", icon=":material/logout:", width="stretch", key="salir"):
        db.cerrar_sesion()
        st.rerun()


if COORD:
    # Coordinador: sin menú lateral escondido. Tres botones grandes siempre a la vista.
    pagina = st.navigation([p_corte, p_anticipo, p_historial], position="hidden")
    nombre_corto = perfil["nombre"].replace(" (demo)", "").split()[0]
    with st.container(horizontal=True, vertical_alignment="center", key="barra_coord"):
        st.image("assets/icono.png", width=44)
        st.markdown(f'<div class="cg-hola">Hola, <b>{nombre_corto}</b><small>Construgomez JLK</small></div>',
                    unsafe_allow_html=True)
        with st.popover("Mi cuenta", icon=":material/person:"):
            if MODO_DEMO:
                st.caption("Modo de prueba: los datos son inventados.")
            mi_cuenta()
    with st.container(horizontal=True, gap="small", key="menu_coord"):
        for pg, icono in ((p_corte, ":material/edit_note:"), (p_anticipo, ":material/payments:"),
                          (p_historial, ":material/list_alt:")):
            # La página abierta va marcada (deshabilitada) y se marca en azul con el estilo cg
            st.page_link(pg, label=pg.title, icon=icono, width="stretch", disabled=pg.url_path == pagina.url_path)
else:
    if rol == "secretaria":
        paginas = {"Consultar": [p_panel, p_historial], "Registrar": [p_corte, p_anticipo],
                   "Administrar": [p_trab, p_obras, p_importar]}
    else:
        administrar = [p_trab, p_obras, p_importar] + ([p_usuarios] if MODO != "supabase" else [])
        paginas = {"Consultar": [p_panel, p_historial], "Registrar": [p_corte, p_anticipo], "Administrar": administrar}
    st.logo("assets/logo_menu.png", size="large", icon_image="assets/icono.png")
    pagina = st.navigation(paginas)
    with st.sidebar:
        tarjeta_usuario(perfil)
        if MODO_DEMO:
            aviso_demo()
        mi_cuenta()
        if MODO_DEMO and rol == "gerente" and st.button(
                "Reiniciar datos de prueba", icon=":material/restart_alt:", width="stretch",
                help="Borra todo lo que registraste y vuelve a cargar los datos inventados."):
            db.reiniciar_demo()
            st.rerun()

pagina.run()
