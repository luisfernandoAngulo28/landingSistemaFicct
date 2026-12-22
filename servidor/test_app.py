import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import app as servidor

VALIDO = {
    "nombre": "Ana Pérez",
    "correo": "ana@example.com",
    "contrasena": "clave-de-prueba",
    "terminos": True,
    "privacidad": True,
}


class PruebasRegistro(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.enviados = []
        self.app = servidor.Aplicacion(
            Path(self.carpeta.name) / "t.db",
            "http://localhost:0",
            enviar=self.enviados.extend,
            remitente="SISTEC <envios@example.com>",
        )
        self.web = servidor.crear_servidor(self.app, ("127.0.0.1", 0))
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.web.server_address[1]}"

    def tearDown(self):
        self.web.shutdown()
        self.web.server_close()
        for hilo in threading.enumerate():
            if hilo is not threading.current_thread() and not hilo.daemon:
                hilo.join()
        self.carpeta.cleanup()

    def pedir(self, ruta, datos=None, cookie="", tipo="application/json"):
        peticion = urllib.request.Request(
            self.base + ruta,
            data=None if datos is None else json.dumps(datos).encode(),
            headers={"Content-Type": tipo, "Cookie": cookie},
        )
        try:
            with urllib.request.urlopen(peticion) as r:
                return r.status, r.read(), r.headers.get("Set-Cookie", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), ""

    def esperar_correos(self):
        for hilo in threading.enumerate():
            if hilo is not threading.current_thread() and not hilo.daemon:
                hilo.join()

    def test_sin_las_dos_casillas_no_se_registra(self):
        for cambio in ({"terminos": False}, {"privacidad": False}, {"terminos": "si"}):
            self.assertEqual(self.pedir("/api/registro", VALIDO | cambio)[0], 400, cambio)
        self.assertEqual(self.pedir("/api/ingreso", VALIDO)[0], 401)
        self.assertEqual(self.enviados, [])

    def test_registro_envia_tres_correos_y_abre_sesion(self):
        estado, _, cookie = self.pedir("/api/registro", VALIDO)
        self.assertEqual(estado, 201)
        self.assertIn("HttpOnly", cookie)
        self.esperar_correos()
        self.assertEqual([m["To"] for m in self.enviados], ["ana@example.com"] * 3)
        textos = [m.get_content() for m in self.enviados]
        for texto, pagina in zip(textos, ("terminos", "privacidad", "ingresar")):
            self.assertIn(f"/{pagina}.html", texto)
        cuenta = json.loads(self.pedir("/api/cuenta", cookie=cookie.split(";")[0])[1])
        self.assertEqual(cuenta["correos"], "ENVIADOS")

    def test_correo_repetido_ingreso_y_salida(self):
        self.pedir("/api/registro", VALIDO)
        self.assertEqual(self.pedir("/api/registro", VALIDO)[0], 409)
        self.assertEqual(self.pedir("/api/ingreso", VALIDO | {"contrasena": "otra-clave"})[0], 401)
        estado, _, cookie = self.pedir("/api/ingreso", VALIDO)
        self.assertEqual(estado, 200)
        sesion = cookie.split(";")[0]
        self.pedir("/api/salir", {}, cookie=sesion)
        self.assertEqual(self.pedir("/api/cuenta", cookie=sesion)[0], 401)

    def test_rechaza_datos_invalidos_y_otros_formatos(self):
        for cambio in ({"correo": "ana@x"}, {"nombre": "visite www.sitio.com"}, {"contrasena": "1"}):
            self.assertEqual(self.pedir("/api/registro", VALIDO | cambio)[0], 400, cambio)
        self.assertEqual(self.pedir("/api/registro", VALIDO, tipo="text/plain")[0], 415)

    def test_contacto_avisa_al_administrador(self):
        consulta = {"nombre": "Ana Pérez", "correo": "ana@example.com", "mensaje": "Quiero una cotización."}
        for cambio in ({"correo": "x"}, {"mensaje": "corto"}, {"nombre": "a@b.com"}):
            self.assertEqual(self.pedir("/api/contacto", consulta | cambio)[0], 400, cambio)
        self.assertEqual(self.pedir("/api/contacto", consulta)[0], 201)
        self.esperar_correos()
        self.assertEqual([(m["To"], m["Reply-To"]) for m in self.enviados],
                         [("admin@localhost", "ana@example.com")])
        self.assertIn("Quiero una cotización.", self.enviados[0].get_content())

    def test_no_publica_archivos_privados(self):
        for ruta in ("/servidor/.env", "/servidor/app.py", "/servidor/datos.db", "/../servidor/app.py"):
            self.assertEqual(self.pedir(ruta)[0], 404, ruta)
        self.assertEqual(self.pedir("/registro.html")[0], 200)


if __name__ == "__main__":
    unittest.main()
