"""Web corporativa de SISTEC SOLUTIONS: archivos del sitio, registro, ingreso y correos.

Solo usa la biblioteca estándar. Ejecutar:  python landing/servidor/app.py
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
import threading
import time
from email.message import EmailMessage
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SITIO = AQUI.parent

# Lista cerrada: nada fuera de ella se publica (ni .env, ni la base, ni este código).
ARCHIVOS = {
    "/": "index.html",
    **{f"/{n}": n for n in (
        "index.html", "registro.html", "ingresar.html", "cuenta.html",
        "terminos.html", "privacidad.html", "estilos.css", "config.js",
        "sitio.js", "cuentas.js", "contacto.js", "chatbot.js", "logo.png",
    )},
}
TIPOS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".png": "image/png"}

CORREO_VALIDO = re.compile(r"^[^@\s,;<>()\"]+@[^@\s,;<>()\"]+\.[A-Za-z]{2,}$")
# Solo letras y separadores: el nombre se copia en los correos y no debe llevar enlaces.
NOMBRE_VALIDO = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*\.?$")
VERSION_LEGAL = "2026-12-21"
DURACION_SESION = 8 * 3600
CUERPO_MAXIMO = 4096


def cargar_env(ruta=AQUI / ".env"):
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
            clave, igual, valor = linea.partition("=")
            if igual and not clave.lstrip().startswith("#"):
                os.environ.setdefault(clave.strip(), valor.strip())


def cifrar(contrasena, sal):
    return hashlib.scrypt(contrasena.encode(), salt=sal, n=2**14, r=8, p=1)


def armar_correos(nombre, correo, url_base, remitente):
    """Los tres mensajes que recibe quien se registra."""
    textos = [
        (
            "Gracias por aceptar nuestros Términos y Condiciones",
            f"Hola, {nombre}:\n\nGracias por aceptar nuestros Términos y Condiciones. "
            f"Puede volver a leerlos aquí:\n{url_base}/terminos.html\n",
        ),
        (
            "Gracias por aceptar nuestra Política de Privacidad",
            f"Hola, {nombre}:\n\nGracias por aceptar nuestra Política de Privacidad. "
            "Usamos su nombre y correo para crear su cuenta y atender sus consultas. "
            f"El detalle está aquí:\n{url_base}/privacidad.html\n",
        ),
        (
            "Bienvenido a SISTEC SOLUTIONS",
            f"Hola, {nombre}:\n\nGracias por registrarse en SISTEC SOLUTIONS S.R.L. "
            "Desarrollamos sistemas web de gestión administrativa para instituciones académicas."
            f"\n\nIngrese a su cuenta aquí:\n{url_base}/ingresar.html\n",
        ),
    ]
    correos = []
    for asunto, texto in textos:
        mensaje = EmailMessage()
        mensaje["From"] = remitente
        mensaje["To"] = correo
        mensaje["Subject"] = asunto
        mensaje.set_content(texto + "\nSi usted no creó esta cuenta, ignore este mensaje.\n")
        correos.append(mensaje)
    return correos


def armar_aviso(nombre, correo, texto, destino, remitente):
    """El mensaje del formulario de contacto, dirigido al administrador."""
    mensaje = EmailMessage()
    mensaje["From"] = remitente
    mensaje["To"] = destino
    mensaje["Reply-To"] = correo
    mensaje["Subject"] = "Consulta desde la web de SISTEC SOLUTIONS"
    mensaje.set_content(f"Nombre: {nombre}\nCorreo: {correo}\n\n{texto}\n")
    return mensaje


def enviar_por_smtp(correos):
    servidor = os.environ.get("SMTP_SERVIDOR", "smtp.gmail.com")
    puerto = int(os.environ.get("SMTP_PUERTO", "465"))
    with smtplib.SMTP_SSL(servidor, puerto, context=ssl.create_default_context(), timeout=30) as s:
        s.login(os.environ["SMTP_USUARIO"], os.environ["SMTP_CONTRASENA"])
        for correo in correos:
            s.send_message(correo)


class Aplicacion:
    def __init__(self, ruta_db, url_base, enviar=None, remitente="no-configurado@localhost",
                 destino="admin@localhost"):
        self.ruta_db = str(ruta_db)
        self.url_base = url_base.rstrip("/")
        self.enviar = enviar  # None: sin SMTP configurado
        self.remitente = remitente
        self.destino = destino  # quien recibe las consultas
        self.intentos = {}
        self.candado = threading.Lock()
        self.ejecutar(
            "CREATE TABLE IF NOT EXISTS cliente (id INTEGER PRIMARY KEY, nombre TEXT, "
            "correo TEXT UNIQUE, sal BLOB, clave BLOB, acepto_en INTEGER, version_legal TEXT, "
            "correos TEXT)"
        )
        self.ejecutar(
            "CREATE TABLE IF NOT EXISTS mensaje (id INTEGER PRIMARY KEY, nombre TEXT, correo TEXT, "
            "texto TEXT, creado INTEGER, estado TEXT)"
        )
        self.ejecutar(
            "CREATE TABLE IF NOT EXISTS sesion (huella TEXT PRIMARY KEY, cliente INTEGER, "
            "vence INTEGER)"
        )

    def ejecutar(self, sql, datos=()):
        conexion = sqlite3.connect(self.ruta_db, timeout=10)
        try:
            with conexion:
                cursor = conexion.execute(sql, datos)
                return cursor.fetchone() if cursor.description else cursor.lastrowid
        finally:
            conexion.close()

    def demasiados(self, ip, maximo=20, ventana=600):
        """Frena pruebas de contraseñas y envíos masivos desde una misma dirección."""
        ahora = time.time()
        with self.candado:
            recientes = [t for t in self.intentos.get(ip, []) if ahora - t < ventana]
            recientes.append(ahora)
            self.intentos[ip] = recientes
            return len(recientes) > maximo

    def registrar(self, datos):
        nombre = " ".join(str(datos.get("nombre", "")).split())
        correo = str(datos.get("correo", "")).strip().lower()
        contrasena = str(datos.get("contrasena", ""))
        if not (2 <= len(nombre) <= 80 and NOMBRE_VALIDO.match(nombre)):
            return 400, {"error": "Escriba su nombre usando solo letras."}
        if len(correo) > 120 or not CORREO_VALIDO.match(correo):
            return 400, {"error": "Escriba un correo válido."}
        if not 8 <= len(contrasena) <= 128:
            return 400, {"error": "La contraseña debe tener al menos 8 caracteres."}
        if datos.get("terminos") is not True or datos.get("privacidad") is not True:
            return 400, {"error": "Debe aceptar los Términos y la Política de Privacidad."}
        sal = secrets.token_bytes(16)
        try:
            cliente = self.ejecutar(
                "INSERT INTO cliente (nombre, correo, sal, clave, acepto_en, version_legal, "
                "correos) VALUES (?,?,?,?,?,?,?)",
                (nombre, correo, sal, cifrar(contrasena, sal), int(time.time()),
                 VERSION_LEGAL, "PENDIENTE" if self.enviar else "SIN_CONFIGURAR"),
            )
        except sqlite3.IntegrityError:
            return 409, {"error": "Ya existe una cuenta con ese correo."}
        if self.enviar:
            threading.Thread(target=self.despachar, args=(cliente, nombre, correo), daemon=False).start()
        return 201, {"cliente": cliente}

    def despachar(self, cliente, nombre, correo):
        try:
            self.enviar(armar_correos(nombre, correo, self.url_base, self.remitente))
            estado = "ENVIADOS"
        except Exception as error:  # el registro no se pierde si falla el correo
            print(f"No se pudieron enviar los correos: {type(error).__name__}: {error}")
            estado = "ERROR"
        self.ejecutar("UPDATE cliente SET correos=? WHERE id=?", (estado, cliente))

    def contactar(self, datos):
        nombre = " ".join(str(datos.get("nombre", "")).split())
        correo = str(datos.get("correo", "")).strip().lower()
        texto = str(datos.get("mensaje", "")).strip()
        if not (2 <= len(nombre) <= 80 and NOMBRE_VALIDO.match(nombre)):
            return 400, {"error": "Escriba su nombre usando solo letras."}
        if len(correo) > 120 or not CORREO_VALIDO.match(correo):
            return 400, {"error": "Escriba un correo válido."}
        if not 10 <= len(texto) <= 1000:
            return 400, {"error": "Escriba un mensaje de 10 a 1000 caracteres."}
        numero = self.ejecutar(
            "INSERT INTO mensaje (nombre, correo, texto, creado, estado) VALUES (?,?,?,?,?)",
            (nombre, correo, texto, int(time.time()),
             "PENDIENTE" if self.enviar else "SIN_CONFIGURAR"),
        )
        if self.enviar:
            aviso = armar_aviso(nombre, correo, texto, self.destino, self.remitente)
            threading.Thread(target=self.despachar_aviso, args=(numero, aviso), daemon=False).start()
        return 201, {}

    def despachar_aviso(self, numero, aviso):
        try:
            self.enviar([aviso])
            estado = "ENVIADO"
        except Exception as error:  # el mensaje queda guardado si falla el correo
            print(f"No se pudo enviar el mensaje de contacto: {type(error).__name__}: {error}")
            estado = "ERROR"
        self.ejecutar("UPDATE mensaje SET estado=? WHERE id=?", (estado, numero))

    def ingresar(self, datos):
        correo = str(datos.get("correo", "")).strip().lower()
        contrasena = str(datos.get("contrasena", ""))[:128]
        fila = self.ejecutar("SELECT id, sal, clave FROM cliente WHERE correo=?", (correo,))
        clave = cifrar(contrasena, fila[1] if fila else b"0" * 16)
        if not fila or not hmac.compare_digest(clave, fila[2]):
            return 401, {"error": "Correo o contraseña incorrectos."}
        return 200, {"cliente": fila[0]}

    def abrir_sesion(self, cliente):
        token = secrets.token_urlsafe(32)
        self.ejecutar("DELETE FROM sesion WHERE vence < ?", (int(time.time()),))
        self.ejecutar(
            "INSERT INTO sesion VALUES (?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), cliente, int(time.time()) + DURACION_SESION),
        )
        return token

    def cerrar_sesion(self, token):
        self.ejecutar("DELETE FROM sesion WHERE huella=?", (hashlib.sha256(token.encode()).hexdigest(),))

    def cuenta(self, token):
        fila = self.ejecutar(
            "SELECT c.nombre, c.correo, c.correos FROM sesion s JOIN cliente c ON c.id=s.cliente "
            "WHERE s.huella=? AND s.vence>?",
            (hashlib.sha256(token.encode()).hexdigest(), int(time.time())),
        )
        return dict(zip(("nombre", "correo", "correos"), fila)) if fila else None


def crear_servidor(app, direccion=("127.0.0.1", 5180)):
    class Manejador(BaseHTTPRequestHandler):
        def responder(self, estado, cuerpo=b"", tipo="application/json", cookie=None):
            if isinstance(cuerpo, dict):
                cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
            self.send_response(estado)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cache-Control", "no-store")
            if cookie is not None:
                seguro = "; Secure" if app.url_base.startswith("https://") else ""
                edad = DURACION_SESION if cookie else 0
                self.send_header(
                    "Set-Cookie",
                    f"sesion={cookie}; Path=/; HttpOnly; SameSite=Lax; Max-Age={edad}{seguro}",
                )
            self.end_headers()
            self.wfile.write(cuerpo)

        def token(self):
            galleta = SimpleCookie(self.headers.get("Cookie", "")).get("sesion")
            return galleta.value if galleta else ""

        def do_GET(self):
            ruta = self.path.split("?")[0].split("#")[0]
            if ruta == "/api/cuenta":
                cuenta = app.cuenta(self.token())
                return self.responder(200 if cuenta else 401, cuenta or {"error": "Sin sesión."})
            nombre = ARCHIVOS.get(ruta)
            if not nombre or not (SITIO / nombre).is_file():
                return self.responder(HTTPStatus.NOT_FOUND, b"No encontrado", "text/plain")
            self.responder(200, (SITIO / nombre).read_bytes(), TIPOS[Path(nombre).suffix])

        def do_POST(self):
            # Exigir JSON impide que un formulario de otro sitio envíe peticiones (CSRF).
            if self.headers.get_content_type() != "application/json":
                return self.responder(415, {"error": "Formato no admitido."})
            try:
                largo = int(self.headers.get("Content-Length", "0"))
                if not 0 <= largo <= CUERPO_MAXIMO:
                    return self.responder(413, {"error": "Datos demasiado largos."})
                datos = json.loads(self.rfile.read(largo) or b"{}")
                if not isinstance(datos, dict):
                    raise ValueError
            except ValueError:
                return self.responder(400, {"error": "Datos no válidos."})

            if self.path == "/api/salir":
                app.cerrar_sesion(self.token())
                return self.responder(200, {}, cookie="")
            accion = {
                "/api/registro": app.registrar,
                "/api/ingreso": app.ingresar,
                "/api/contacto": app.contactar,
            }.get(self.path)
            if not accion:
                return self.responder(404, {"error": "No encontrado."})
            # Detrás de Nginx la dirección real llega en X-Real-IP.
            ip = self.client_address[0]
            if ip == "127.0.0.1":
                ip = self.headers.get("X-Real-IP", ip)
            if app.demasiados(ip):
                return self.responder(429, {"error": "Demasiados intentos. Espere unos minutos."})
            estado, respuesta = accion(datos)
            if "cliente" in respuesta:
                return self.responder(estado, {}, cookie=app.abrir_sesion(respuesta["cliente"]))
            self.responder(estado, respuesta)

    return ThreadingHTTPServer(direccion, Manejador)


def principal():
    cargar_env()
    puerto = int(os.environ.get("PUERTO", "5180"))
    usuario = os.environ.get("SMTP_USUARIO")
    listo = bool(usuario and os.environ.get("SMTP_CONTRASENA"))
    app = Aplicacion(
        AQUI / "datos.db",
        os.environ.get("URL_BASE", f"http://localhost:{puerto}"),
        enviar=enviar_por_smtp if listo else None,
        remitente=f"SISTEC SOLUTIONS <{usuario}>" if listo else "no-configurado@localhost",
        destino=os.environ.get("CONTACTO_DESTINO") or usuario or "admin@localhost",
    )
    print(f"Sitio en http://localhost:{puerto}")
    if not listo:
        print("AVISO: falta SMTP en servidor/.env; las cuentas se crean, pero NO se envían correos.")
    crear_servidor(app, ("127.0.0.1", puerto)).serve_forever()


if __name__ == "__main__":
    principal()
