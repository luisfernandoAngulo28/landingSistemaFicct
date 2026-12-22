async function enviar(ruta, datos) {
  const respuesta = await fetch(ruta, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(datos),
  });
  const cuerpo = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) throw new Error(cuerpo.error || 'No se pudo completar la operación.');
}

function formulario(id, ruta, leer, listo) {
  const form = document.getElementById(id);
  if (!form) return;
  const boton = form.querySelector('button');
  const error = form.querySelector('.error');
  // El botón de registro solo se habilita con las dos casillas marcadas.
  const habilitado = () => !form.terminos || (form.terminos.checked && form.privacidad.checked);
  const revisar = () => (boton.disabled = !habilitado());
  form.addEventListener('change', revisar);
  window.addEventListener('pageshow', revisar);
  form.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    if (!habilitado()) return;
    boton.disabled = true;
    error.hidden = true;
    try {
      await enviar(ruta, leer(form));
      location.href = listo;
    } catch (fallo) {
      error.textContent =
        fallo instanceof TypeError ? 'No hay conexión con el servidor.' : fallo.message;
      error.hidden = false;
      revisar();
    }
  });
}

formulario(
  'registro',
  '/api/registro',
  (f) => ({
    nombre: f.nombre.value,
    correo: f.correo.value,
    contrasena: f.contrasena.value,
    terminos: f.terminos.checked,
    privacidad: f.privacidad.checked,
  }),
  'cuenta.html',
);
formulario(
  'ingreso',
  '/api/ingreso',
  (f) => ({ correo: f.correo.value, contrasena: f.contrasena.value }),
  'cuenta.html',
);

const panel = document.getElementById('cuenta');
if (panel) {
  const avisos = {
    ENVIADOS: 'Le enviamos tres correos. Revise también la carpeta de spam.',
    PENDIENTE: 'Estamos enviando sus correos de confirmación.',
    ERROR: 'Su cuenta está creada, pero no pudimos enviarle los correos.',
    SIN_CONFIGURAR: 'Su cuenta está creada. El envío de correos aún no está activado.',
  };
  fetch('/api/cuenta')
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((cuenta) => {
      panel.querySelector('[data-nombre]').textContent = cuenta.nombre;
      panel.querySelector('[data-correo]').textContent = cuenta.correo;
      panel.querySelector('[data-aviso]').textContent = avisos[cuenta.correos] || '';
      panel.hidden = false;
    })
    .catch(() => location.replace('ingresar.html'));
  document.getElementById('salir').addEventListener('click', async () => {
    await enviar('/api/salir', {});
    location.href = 'index.html';
  });
}
