// Mapa de Google y envío del formulario de contacto.
(() => {
  const sitio = window.SITIO || {};
  const lugar = encodeURIComponent(sitio.direccion || 'Santa Cruz de la Sierra, Bolivia');
  document.getElementById('mapa').src = sitio.claveMapas
    ? `https://www.google.com/maps/embed/v1/place?key=${encodeURIComponent(sitio.claveMapas)}&q=${lugar}`
    : `https://www.google.com/maps?q=${lugar}&output=embed`;

  const formulario = document.getElementById('form-contacto');
  const error = formulario.querySelector('.error');
  const exito = formulario.querySelector('.exito');
  const boton = formulario.querySelector('button');
  formulario.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    error.hidden = exito.hidden = true;
    boton.disabled = true;
    boton.textContent = 'Enviando…';
    try {
      const respuesta = await fetch('/api/contacto', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.fromEntries(new FormData(formulario))),
      });
      const datos = await respuesta.json();
      if (!respuesta.ok) throw new Error(datos.error);
      formulario.reset();
      exito.textContent = 'Recibimos su mensaje. Le responderemos al correo indicado.';
      exito.hidden = false;
    } catch (fallo) {
      error.textContent =
        fallo instanceof TypeError || fallo instanceof SyntaxError
          ? 'No se pudo enviar. Escríbanos al correo indicado.'
          : fallo.message;
      error.hidden = false;
    } finally {
      boton.disabled = false;
      boton.textContent = 'Enviar mensaje';
    }
  });
})();
