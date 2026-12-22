"""Ventana para guardar en .env la contraseña de aplicación de Gmail y probar el envío.

La contraseña solo se guarda si Gmail la acepta. Al guardarla envía a la propia cuenta
los tres correos de registro y un mensaje de contacto de prueba.
"""

import os
import re
import smtplib
import tkinter as tk

import app

RUTA = app.AQUI / ".env"


def guardar(clave):
    texto = RUTA.read_text(encoding="utf-8-sig")
    linea = "SMTP_CONTRASENA=" + clave
    texto, cambios = re.subn(r"(?m)^SMTP_CONTRASENA=.*$", lambda _: linea, texto)
    RUTA.write_text(texto if cambios else texto.rstrip("\n") + "\n" + linea + "\n", encoding="utf-8")


def activar(clave):
    """Envía las pruebas con la clave indicada y, si Gmail la acepta, la guarda."""
    usuario = os.environ["SMTP_USUARIO"]
    remitente = f"SISTEC SOLUTIONS <{usuario}>"
    url = os.environ.get("URL_BASE", "http://localhost:5180")
    correos = app.armar_correos("Prueba", usuario, url, remitente)
    correos.append(app.armar_aviso("Prueba", usuario, "Mensaje de prueba.", usuario, remitente))
    os.environ["SMTP_CONTRASENA"] = clave
    app.enviar_por_smtp(correos)
    guardar(clave)
    return f"Listo: clave guardada y {len(correos)} correos enviados a {usuario}."


def principal():
    app.cargar_env()
    usuario = os.environ.get("SMTP_USUARIO")
    if not usuario:
        raise SystemExit("Falta SMTP_USUARIO en servidor/.env")

    ventana = tk.Tk()
    ventana.title("Correo de la web SISTEC")
    ventana.attributes("-topmost", True)
    marco = tk.Frame(ventana, padx=20, pady=16)
    marco.pack()
    tk.Label(
        marco,
        justify="left",
        text=f"Pegue la contraseña de aplicación (16 letras) de\n{usuario}\n\n"
        "Se enviarán 4 correos de prueba a esa misma cuenta.",
    ).pack(anchor="w")
    campo = tk.Entry(marco, show="•", width=34)
    campo.pack(fill="x", pady=8)
    campo.focus()
    aviso = tk.Label(marco, wraplength=320, justify="left")

    def pulsar(_evento=None):
        clave = "".join(campo.get().split())
        if len(clave) != 16:
            aviso.config(text=f"Deben ser 16 letras; hay {len(clave)}.", fg="#b3261e")
            return
        aviso.config(text="Probando con Gmail…", fg="black")
        ventana.update()
        try:
            resultado = activar(clave)
        except smtplib.SMTPAuthenticationError:
            aviso.config(text="Gmail rechazó la clave. Revise que sea de esa cuenta.", fg="#b3261e")
        except (OSError, smtplib.SMTPException) as error:
            aviso.config(text=f"No se pudo enviar: {type(error).__name__}", fg="#b3261e")
        else:
            print(resultado)
            campo.delete(0, "end")
            aviso.config(text=resultado + "\nYa puede cerrar esta ventana.", fg="#146c2e")
            boton.config(state="disabled")

    boton = tk.Button(marco, text="Guardar y probar", command=pulsar)
    boton.pack(anchor="e")
    aviso.pack(anchor="w", pady=(8, 0))
    ventana.bind("<Return>", pulsar)
    ventana.mainloop()


if __name__ == "__main__":
    principal()
