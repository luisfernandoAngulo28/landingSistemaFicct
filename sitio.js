const datos = window.SITIO || {};

// Botones de acceso: sin URL quedan deshabilitados y se explica por qué.
for (const boton of document.querySelectorAll('[data-acceso]')) {
  if (datos.urlSistema) boton.href = datos.urlSistema;
  else boton.setAttribute('aria-disabled', 'true');
}
document.querySelector('[data-nota-acceso]').hidden = Boolean(datos.urlSistema);

for (const campo of document.querySelectorAll('[data-dato]')) {
  const valor = datos[campo.dataset.dato];
  if (valor && campo.dataset.enlace) {
    const enlace = document.createElement('a');
    enlace.href = campo.dataset.enlace + valor.replace(/\s/g, '');
    enlace.textContent = valor;
    campo.replaceChildren(enlace);
  } else if (valor) {
    campo.textContent = valor;
  } else {
    campo.innerHTML = '<span class="pendiente">Por completar</span>';
  }
}

// Menú en pantallas angostas.
const abrir = document.querySelector('.abrir-menu');
const menu = document.getElementById('menu');
function mostrarMenu(visible) {
  menu.classList.toggle('abierto', visible);
  abrir.setAttribute('aria-expanded', String(visible));
}
abrir.addEventListener('click', () => mostrarMenu(!menu.classList.contains('abierto')));
menu.addEventListener('click', (evento) => {
  if (evento.target.closest('a[href]')) mostrarMenu(false);
});
document.addEventListener('keydown', (evento) => {
  if (evento.key === 'Escape') mostrarMenu(false);
});
