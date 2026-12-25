/* Neuroteca — motor.
   Solo dos cosas: el tema y el aviso de entrada. Todo lo demás lo genera el
   constructor como HTML, para que la página funcione sin JavaScript (RT-03). */

(function () {
  'use strict';

  function leer(clave) {
    try { return localStorage.getItem(clave); } catch (e) { return null; }
  }
  function guardar(clave, valor) {
    try { localStorage.setItem(clave, valor); } catch (e) { /* sin almacenamiento, se sigue */ }
  }

  // --- Tema -------------------------------------------------------------
  var btn = document.getElementById('btn-tema');
  if (btn) {
    btn.addEventListener('click', function () {
      var raiz = document.documentElement;
      var actual = raiz.getAttribute('data-tema');
      var oscuro;
      if (actual) {
        oscuro = actual === 'oscuro';
      } else {
        oscuro = window.matchMedia('(prefers-color-scheme: dark)').matches;
      }
      var nuevo = oscuro ? 'claro' : 'oscuro';
      raiz.setAttribute('data-tema', nuevo);
      guardar('neuroteca-tema', nuevo);
    });
  }

  // --- Aviso de entrada (DEC-09) ---------------------------------------
  // Se muestra una vez por navegador. Si el almacenamiento falla, se muestra
  // siempre: el fallo seguro es hacia la honestidad, no hacia ocultarlo.
  var aviso = document.getElementById('aviso-entrada');
  if (aviso) {
    if (leer('neuroteca-aviso-visto') === 'si') {
      aviso.remove();
    } else {
      var cerrar = aviso.querySelector('button');
      if (cerrar) {
        cerrar.addEventListener('click', function () {
          aviso.remove();
          guardar('neuroteca-aviso-visto', 'si');
        });
      }
    }
  }
})();

// --- Filtro del glosario en la portada -----------------------------------
// Sin JavaScript la lista completa está a la vista; con él aparece un campo que la filtra.
(function () {
  'use strict';
  var campo = document.getElementById('glosario-buscar');
  var lista = document.getElementById('glosario-lista');
  if (!campo || !lista) { return; }
  var vacio = document.querySelector('.glosario-vacio');
  var items = Array.prototype.slice.call(lista.querySelectorAll('li'));
  var textos = items.map(function (li) {
    return li.textContent.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  });
  campo.hidden = false;
  campo.addEventListener('input', function () {
    var q = campo.value.trim().toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
    var vistos = 0;
    items.forEach(function (li, i) {
      var ok = !q || textos[i].indexOf(q) !== -1;
      li.hidden = !ok;
      if (ok) { vistos++; }
    });
    if (vacio) { vacio.hidden = vistos > 0; }
  });
  if (location.hash === '#glosario') { campo.focus(); }
})();

// --- Fuentes plegadas ------------------------------------------------------
// Una nota [^n] o un enlace #fuente-n abre la caja de fuentes antes de saltar a ella.
(function () {
  'use strict';
  var caja = document.querySelector('details.fuentes-caja');
  if (!caja) { return; }
  function abrir() { caja.open = true; }
  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a[href^="#fuente-"]') : null;
    if (a) { abrir(); }
  });
  if (location.hash.indexOf('#fuente-') === 0) {
    abrir();
    var destino = document.getElementById(location.hash.slice(1));
    if (destino) { destino.scrollIntoView(); }
  }
})();

// --- Modo prueba (regla 8 de GUIA.md) -------------------------------------
// Registro de uso voluntario y local, para la prueba con alumnos. Se enciende
// solo con `?prueba=1` en la dirección; desde entonces este navegador anota qué
// páginas del sitio abre el lector (ruta dentro del sitio, ancla o parada de un recorrido) y cuántos
// segundos pasa en cada una. Nada sale del navegador: el lector pulsa «Copiar
// registro» y lo pega él mismo en el formulario. «Terminar» borra todo. Sin
// JavaScript no existe. No hay identificador, ni fecha exacta, ni navegador, ni
// procedencia: solo rutas del propio sitio y duraciones.
(function () {
  'use strict';
  var CLAVE = 'neuroteca-prueba';
  var MAX = 400;
  var barra = document.getElementById('barra-prueba');
  if (!barra) { return; }

  function leer() {
    try {
      var crudo = localStorage.getItem(CLAVE);
      return crudo ? JSON.parse(crudo) : null;
    } catch (e) { return null; }
  }
  function guardar(reg) {
    try { localStorage.setItem(CLAVE, JSON.stringify(reg)); } catch (e) { /* sin almacenamiento, no hay registro */ }
  }
  function borrar() {
    try { localStorage.removeItem(CLAVE); } catch (e) { /* nada que borrar */ }
  }
  function ahora() { return Math.round(Date.now() / 1000); }

  // Ruta dentro del sitio, sin dominio ni parámetros: «en/estructura/amigdala/#fuentes».
  function rutaActual() {
    var ruta = location.pathname.replace(/^\/+/, '');
    return ruta + (location.hash || '');
  }

  var parametros = /(?:\?|&)prueba=([^&#]*)/.exec(location.search);
  var reg = leer();
  if (parametros && !reg) {
    reg = { v: 1, dia: new Date().toISOString().slice(0, 10), paginas: [] };
    guardar(reg);
  }
  if (!reg) { return; }

  // Una entrada por página (o por ancla, cuando cambia). `s` = segundos en ella.
  var actual = null;
  function abrir(ruta) {
    if (actual && actual.r === ruta) { return; }
    cerrar();
    actual = { r: ruta, t0: ahora() };
    if (reg.paginas.length >= MAX) { return; }
    reg.paginas.push({ r: ruta, s: 0 });
    guardar(reg);
    pintarCuenta();
  }
  function cerrar() {
    if (!actual) { return; }
    var ultima = reg.paginas[reg.paginas.length - 1];
    if (ultima && ultima.r === actual.r) {
      ultima.s = Math.max(ultima.s, ahora() - actual.t0);
      guardar(reg);
    }
    actual = null;
  }
  abrir(rutaActual());
  window.addEventListener('hashchange', function () { abrir(rutaActual()); });
  // Las paradas de un recorrido no cambian la URL; el recorrido avisa con un evento.
  document.addEventListener('neuroteca:parada', function (e) {
    var id = e.detail && e.detail.id;
    if (id) { abrir(location.pathname.replace(/^\/+/, '') + '#' + id); }
  });
  window.addEventListener('pagehide', cerrar);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') { cerrar(); }
    else if (!actual) { abrir(rutaActual()); }
  });

  // --- Barra ---
  var cuenta = barra.querySelector('.cuenta');
  var caja = barra.querySelector('textarea.registro');
  var copiado = barra.querySelector('.copiado');
  function pintarCuenta() {
    if (!cuenta) { return; }
    cuenta.textContent = (cuenta.getAttribute('data-plantilla') || '{n}').replace('{n}', reg.paginas.length);
  }
  function texto() {
    cerrar();
    if (!actual) { actual = { r: rutaActual(), t0: ahora() }; }
    return JSON.stringify(reg);
  }
  barra.querySelector('.copiar').addEventListener('click', function () {
    var t = texto();
    caja.value = t;
    caja.hidden = false;
    caja.focus();
    caja.select();
    function listo() { copiado.hidden = false; }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(t).then(listo, listo);
    } else {
      listo();
    }
  });
  barra.querySelector('.terminar').addEventListener('click', function () {
    actual = null;
    borrar();
    barra.remove();
  });
  pintarCuenta();
  barra.hidden = false;
  // La barra tapa el final de la página: se deja sitio debajo según su altura real.
  function hacerSitio() { document.body.style.paddingBottom = (barra.offsetHeight + 16) + 'px'; }
  hacerSitio();
  window.addEventListener('resize', hacerSitio);
  barra.addEventListener('click', function () { setTimeout(hacerSitio, 0); });
})();
