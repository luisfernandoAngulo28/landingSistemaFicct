// Asistente de preguntas frecuentes. Responde con el contenido de la propia página;
// no usa servicios externos ni guarda lo que se escribe.
(() => {
  const sitio = window.SITIO || {};
  const texto = (selector) =>
    document.querySelector(selector)?.textContent.replace(/\s+/g, ' ').trim() || '';
  const planes = [...document.querySelectorAll('.plan')].map((p) => ({
    nombre: p.querySelector('h3').textContent.trim(),
    precio: p.querySelector('.precio').textContent.replace(/\s+/g, ' ').trim(),
    detalle: p.querySelector('h3 ~ p:not(.precio)').textContent.trim(),
    incluye: [...p.querySelectorAll('li')].map((li) => li.textContent.trim()),
  }));
  const contacto = `Puede escribirnos a ${sitio.correo} o al ${sitio.telefono}, o usar el formulario de Contacto.`;

  // El orden importa: la primera coincidencia responde.
  const temas = [
    ...planes.map((p) => ({
      claves: [p.nombre],
      respuesta: () => `Plan ${p.nombre}: ${p.precio}. ${p.detalle} Incluye: ${p.incluye.join('; ')}.`,
    })),
    {
      claves: ['plan', 'precio', 'cuesta', 'costo', 'cotiza'],
      respuesta: () =>
        `${planes.map((p) => `${p.nombre}: ${p.precio}`).join(' · ')}. Pregunte por un plan para ver qué incluye.`,
    },
    { claves: ['mision'], respuesta: () => texto('#mision article:nth-of-type(1) p') },
    { claves: ['vision'], respuesta: () => texto('#mision article:nth-of-type(2) p') },
    {
      claves: ['donde', 'ubica', 'direccion', 'mapa'],
      respuesta: () => `Estamos en ${sitio.direccion}. El mapa está en la sección Contacto.`,
    },
    {
      claves: ['contact', 'correo', 'telefono', 'whatsapp', 'soporte'],
      respuesta: () => contacto,
    },
    {
      claves: ['modulo', 'caracteristica', 'funcion', 'sistema', 'ocr'],
      respuesta: () =>
        'El sistema cubre correspondencia, solicitudes estudiantiles, planificación académica, POA, alertas, reportes y lectura de documentos con OCR.',
    },
    {
      claves: ['registr', 'cuenta', 'ingres', 'acceso', 'entrar'],
      respuesta: () =>
        'Use «Registrarse» para crear su cuenta de cliente o «Ingresar» si ya la tiene. El sistema FICCT usa cuentas creadas por la Dirección.',
    },
    {
      claves: ['hola', 'buenas', 'buenos'],
      respuesta: () => 'Hola. Pregunte por planes, precios, módulos, ubicación o contacto.',
    },
  ];

  const normalizar = (t) => t.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
  const responder = (pregunta) => {
    const limpia = normalizar(pregunta);
    const tema = temas.find((t) => t.claves.some((c) => limpia.includes(normalizar(c))));
    return tema ? tema.respuesta() : `No tengo esa respuesta. ${contacto}`;
  };

  document.body.insertAdjacentHTML(
    'beforeend',
    `<button type="button" class="boton chat-abrir" aria-expanded="false" aria-controls="chat">¿Dudas?</button>
    <section class="chat" id="chat" aria-label="Asistente de preguntas frecuentes" hidden>
      <header><strong>Asistente SISTEC</strong><button type="button" class="chat-cerrar" aria-label="Cerrar">×</button></header>
      <div class="chat-mensajes" role="log" aria-live="polite"></div>
      <div class="chat-rapidas">
        <button type="button">Planes y precios</button>
        <button type="button">Módulos</button>
        <button type="button">Ubicación</button>
        <button type="button">Contacto</button>
      </div>
      <form><input aria-label="Su pregunta" placeholder="Escriba su pregunta" maxlength="200" autocomplete="off" /><button class="boton">Enviar</button></form>
    </section>`,
  );
  const abrir = document.querySelector('.chat-abrir');
  const chat = document.getElementById('chat');
  const lista = chat.querySelector('.chat-mensajes');
  const entrada = chat.querySelector('input');

  const decir = (mensaje, clase) => {
    const p = document.createElement('p');
    p.className = clase;
    p.textContent = mensaje;
    lista.append(p);
    lista.scrollTop = lista.scrollHeight;
  };
  const preguntar = (pregunta) => {
    decir(pregunta, 'mio');
    decir(responder(pregunta), 'bot');
  };
  const mostrar = (visible) => {
    chat.hidden = !visible;
    abrir.hidden = visible;
    abrir.setAttribute('aria-expanded', String(visible));
    (visible ? entrada : abrir).focus();
  };

  decir('Hola. Pregunte por planes, precios, módulos, ubicación o contacto.', 'bot');
  abrir.addEventListener('click', () => mostrar(true));
  chat.querySelector('.chat-cerrar').addEventListener('click', () => mostrar(false));
  chat.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') mostrar(false);
  });
  chat.querySelector('.chat-rapidas').addEventListener('click', (e) => {
    if (e.target.matches('button')) preguntar(e.target.textContent);
  });
  chat.querySelector('form').addEventListener('submit', (e) => {
    e.preventDefault();
    const pregunta = entrada.value.trim();
    if (pregunta) preguntar(pregunta);
    entrada.value = '';
  });
})();
