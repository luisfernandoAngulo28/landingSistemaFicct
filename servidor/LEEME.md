# Servidor de la web corporativa

Iniciar (desde la carpeta del proyecto):

    python landing/servidor/app.py

Abrir http://localhost:5180.

## Activar los correos (Gmail)
1. En la cuenta de Google, activar la verificación en dos pasos.
2. Crear una contraseña de aplicación en https://myaccount.google.com/apppasswords
3. Copiar `.env.example` como `.env` y escribir el correo y esa contraseña.
4. Reiniciar el servidor.

## Publicar en el servidor
Ejecutarlo como servicio y poner Nginx delante con HTTPS, enviando la cabecera `X-Real-IP`.
Definir `URL_BASE` con la dirección pública. Los clientes quedan en `datos.db`: respaldarlo.

## Pruebas
    python -m unittest discover -s landing/servidor
