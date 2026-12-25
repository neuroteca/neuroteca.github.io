/* Neuroteca — pieza `recorrido`.
 *
 * Mejora progresiva sobre el recorrido que el motor ya dibujó entero: todas las paradas,
 * el diagrama fijo, los esquemas de mecanismo y los ejercicios están en el HTML. Esta
 * pieza (1) muestra una parada por pantalla y la línea del tren, (2) enfoca en el
 * diagrama las piezas y vías de la parada actual (y mantiene lo de la anterior), con un
 * pulso en bucle por las vías en tránsito y letreros que aparecen, (3) anima los esquemas
 * de mecanismo con la convención excita / inhibe / modula, y (4) cuenta aciertos en los
 * ejercicios. Sin ella, la página se lee igual de arriba abajo (regla 6 de GUIA.md).
 * Respeta prefers-reduced-motion: sin pulsos ni apariciones, pero con el mismo foco.
 */
(function () {
  'use strict';
  var tren = document.querySelector('.rec-tren');
  if (!tren) { return; }
  var paradas = Array.prototype.slice.call(tren.querySelectorAll('.rec-parada'));
  var linea = tren.querySelectorAll('.rec-linea li');
  var figura = tren.querySelector('.rec-figura');
  var svg = figura && figura.querySelector('svg.rec-diagrama');
  var pie = tren.querySelector('.rec-pie');
  var num = tren.querySelector('.rec-parada-num');
  var controles = tren.querySelector('.rec-controles');
  var ayuda = tren.querySelector('.rec-ayuda');
  if (!paradas.length || !svg) { return; }

  var REDUCIDO = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var NS = 'http://www.w3.org/2000/svg';
  function mk(t, a, txt) {
    var e = document.createElementNS(NS, t);
    for (var k in a) { e.setAttribute(k, a[k]); }
    if (txt != null) { e.textContent = txt; }
    return e;
  }
  function datos(parada) {
    try { return JSON.parse(parada.getAttribute('data-parada')); } catch (e) { return {}; }
  }
  function pieza(s, id) { return s.querySelector('.pieza[data-pieza="' + id + '"]'); }
  function via(s, id) { return s.querySelector('.via[data-via="' + id + '"]'); }

  // --- Letreros y pulsos (compartidos por el diagrama fijo y los mecanismos) -----------
  function caja(g) {
    var r = g.querySelector('rect');
    return { x: +r.getAttribute('x'), y: +r.getAttribute('y'), w: +r.getAttribute('width'), h: +r.getAttribute('height') };
  }
  function obstaculos(s) {
    if (!s._obs) {
      s._obs = [];
      s.querySelectorAll('.pieza rect, .nodo rect').forEach(function (r) {
        s._obs.push({ x: +r.getAttribute('x'), y: +r.getAttribute('y'), w: +r.getAttribute('width'), h: +r.getAttribute('height') });
      });
    }
    return s._obs;
  }
  function letrero(s, g, texto, corte) {
    if (!g) { return; }
    var b = caja(g), vb = s.viewBox.baseVal, w = texto.length * 6.6 + 16, h = 22, obs = obstaculos(s);
    var cx = Math.max(w / 2 + 3, Math.min(vb.width - w / 2 - 3, b.x + b.w / 2));
    var cands = [
      { x: cx - w / 2, y: b.y - h - 6 }, { x: cx - w / 2, y: b.y + b.h + 6 },
      { x: b.x + b.w + 6, y: b.y + b.h / 2 - h / 2 }, { x: b.x - 6 - w, y: b.y + b.h / 2 - h / 2 },
      { x: cx - w / 2, y: b.y - 2 * h - 12 }, { x: cx - w / 2, y: b.y + b.h + h + 12 }
    ];
    function choca(c) { return obs.some(function (o) { return !(c.x + w < o.x || o.x + o.w < c.x || c.y + h < o.y || o.y + o.h < c.y); }); }
    var sitio = null;
    for (var i = 0; i < cands.length; i++) {
      var c = cands[i];
      if (c.x >= 2 && c.x + w <= vb.width - 2 && c.y >= 2 && c.y + h <= vb.height - 2 && !choca(c)) { sitio = c; break; }
    }
    if (!sitio) { sitio = cands[0].y >= 2 ? cands[0] : cands[1]; sitio.x = Math.max(2, Math.min(vb.width - w - 2, sitio.x)); }
    obs.push({ x: sitio.x, y: sitio.y, w: w, h: h });
    var g2 = mk('g', { 'class': 'letrero' + (corte ? ' corte' : '') });
    g2.appendChild(mk('rect', { x: sitio.x, y: sitio.y, width: w, height: h, rx: 11 }));
    g2.appendChild(mk('text', { x: sitio.x + w / 2, y: sitio.y + 15, 'text-anchor': 'middle' }, texto));
    s.appendChild(g2);
    requestAnimationFrame(function () { g2.classList.add('visible'); });
  }
  function pulso(s, path, dur, fin) {
    if (REDUCIDO || !path) { fin(); return; }
    var color = getComputedStyle(path).stroke;
    var c = mk('circle', { r: 6, fill: color, 'class': 'pulso' });
    c.style.color = color;
    var am = mk('animateMotion', { dur: dur + 'ms', fill: 'freeze', begin: 'indefinite', path: path.getAttribute('d') });
    c.appendChild(am);
    s.appendChild(c);
    var hecho = false;
    function acabar() { if (hecho) { return; } hecho = true; c.remove(); fin(); }
    am.addEventListener('endEvent', acabar);
    setTimeout(acabar, dur + 60);
    try { am.beginElement(); } catch (e) { acabar(); }
  }
  function pararBucle(s) { if (s && s._bucle) { clearInterval(s._bucle); s._bucle = null; } }
  function bucle(s, paths) {
    pararBucle(s);
    if (!paths.length) { return; }
    if (REDUCIDO) {
      paths.forEach(function (p) {
        var L = p.getTotalLength(), pt = p.getPointAtLength(L / 2);
        s.appendChild(mk('circle', { r: 5, cx: pt.x, cy: pt.y, fill: getComputedStyle(p).stroke, 'class': 'pulso' }));
      });
      return;
    }
    function tic() {
      paths.forEach(function (p, j) {
        setTimeout(function () { if (s._bucle) { pulso(s, p, 1100, function () {}); } }, j * 180);
      });
    }
    tic();
    s._bucle = setInterval(tic, 1500);
  }
  function limpiar(s) {
    pararBucle(s);
    s.querySelectorAll('.letrero, .pulso').forEach(function (x) { x.remove(); });
    s._obs = null;
    s.querySelectorAll('.encendida, .frenada, .apagada, .modulada, .cortada').forEach(function (x) {
      x.classList.remove('encendida', 'frenada', 'apagada', 'modulada', 'cortada');
    });
  }
  var enMarcha = new WeakMap();
  function pasos(s, lista) {
    var marca = {};
    enMarcha.set(s, marca);
    var i = 0, espera = REDUCIDO ? 0 : 1;
    function siguiente() {
      if (enMarcha.get(s) !== marca || i >= lista.length) { return; }
      var paso = lista[i++];
      var despues = function () { paso.aplicar(); setTimeout(siguiente, (paso.pausa != null ? paso.pausa : 650) * espera); };
      if (paso.path) { pulso(s, paso.path, paso.dur || 800, despues); } else { setTimeout(despues, 150 * espera); }
    }
    siguiente();
  }

  // --- Esquemas de mecanismo ----------------------------------------------------------
  function animarMecanismo(s) {
    limpiar(s);
    var dichos = {};
    var lista = Array.prototype.map.call(s.querySelectorAll('.arista'), function (ar) {
      var path = ar.querySelector('path'), verbo = ar.getAttribute('data-verbo');
      return { path: path, dur: verbo === 'modula' ? 900 : 700, aplicar: function () {
        var destino = s.querySelector('.nodo[data-nodo="' + ar.getAttribute('data-a') + '"]');
        if (!destino || ar.getAttribute('data-silenciosa')) { return; }
        if (verbo === 'excita') { destino.classList.remove('frenada'); destino.classList.add('encendida'); }
        else if (verbo === 'inhibe') { destino.classList.remove('encendida'); destino.classList.add('frenada'); }
        else { destino.classList.add('modulada'); }
        var texto = destino.getAttribute('data-letrero');
        if (texto && !dichos[ar.getAttribute('data-a')]) { dichos[ar.getAttribute('data-a')] = true; letrero(s, destino, texto, verbo === 'inhibe'); }
      } };
    });
    pasos(s, lista);
  }
  function animarMecanismosDe(raiz) {
    raiz.querySelectorAll('svg.rec-mec').forEach(function (s) { setTimeout(function () { animarMecanismo(s); }, 350); });
  }
  // Los mecanismos fuera del tren (fundamentos) se animan al entrar en pantalla.
  var fuera = Array.prototype.slice.call(document.querySelectorAll('.recorrido svg.rec-mec')).filter(function (s) { return !tren.contains(s); });
  if ('IntersectionObserver' in window && fuera.length) {
    var obs = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) { if (en.isIntersecting && !en.target._visto) { en.target._visto = true; animarMecanismo(en.target); } });
    }, { threshold: 0.6 });
    fuera.forEach(function (s) { obs.observe(s); });
  }

  // --- El tren -------------------------------------------------------------------------
  var actual = 0;
  tren.classList.add('con-tren');
  if (controles) { controles.hidden = false; }
  if (ayuda) { ayuda.hidden = false; }

  function pintar(k, animar) {
    k = Math.max(0, Math.min(paradas.length - 1, k));
    actual = k;
    var p = paradas[k], d = datos(p);
    // Aviso a quien escuche (el modo prueba de sitio.js): qué parada se muestra. No cambia la URL.
    try { document.dispatchEvent(new CustomEvent('neuroteca:parada', { detail: { id: p.id } })); } catch (e) { /* navegador sin CustomEvent: nada */ }
    paradas.forEach(function (x, i) { x.classList.toggle('actual', i === k); });
    Array.prototype.forEach.call(linea, function (li, i) { li.classList.toggle('actual', i === k); li.classList.toggle('hecha', i < k); });
    if (num) { num.textContent = p.querySelector('.tipo') ? p.querySelector('.tipo').textContent.split('·').pop().trim() : ''; }
    if (pie) { pie.textContent = d.pie || ''; }

    // Foco: lo de esta parada, lo de la anterior (y la vía de dos atrás) sigue enfocado.
    limpiar(svg);
    var previas = [];
    if (k > 0) { previas.push(datos(paradas[k - 1])); }
    if (k > 1 && paradas[k - 2].getAttribute('data-tipo') === 'via') { previas.push(datos(paradas[k - 2])); }
    var guardar = {}, encendidas = {}, viasPrevias = [];
    previas.forEach(function (q) {
      (q.piezas || []).concat(q.origen || []).concat(q.mantener || []).forEach(function (n) { guardar['p:' + n] = 1; encendidas[n] = 1; });
      (q.paso || []).forEach(function (n) { guardar['p:' + n] = 1; });
      (q.vias || []).forEach(function (v) { guardar['v:' + v] = 1; viasPrevias.push(v); });
    });
    (d.piezas || []).concat(d.origen || []).concat(d.mantener || []).concat(d.paso || []).forEach(function (n) { guardar['p:' + n] = 1; });
    (d.vias || []).forEach(function (v) { guardar['v:' + v] = 1; });
    (d.mantener || []).forEach(function (n) { encendidas[n] = 1; });
    svg.querySelectorAll('.pieza').forEach(function (g) { g.classList.toggle('atenuada', !guardar['p:' + g.getAttribute('data-pieza')]); });
    svg.querySelectorAll('.via').forEach(function (g) { g.classList.toggle('atenuada', !guardar['v:' + g.getAttribute('data-via')]); });
    var pathsPrevios = viasPrevias.map(function (v) { var g = via(svg, v); return g && g.querySelector('path'); }).filter(Boolean);
    function continuidad() {
      Object.keys(encendidas).forEach(function (n) { var g = pieza(svg, n); if (g) { g.classList.add('encendida'); } });
      if (pathsPrevios.length && !svg._bucle) { bucle(svg, pathsPrevios); }
    }
    continuidad();

    var tipo = p.getAttribute('data-tipo');
    if (tipo === 'via') {
      (d.origen || []).concat(d.piezas || []).forEach(function (n) { var g = pieza(svg, n); if (g) { g.classList.remove('encendida'); void g.getBBox(); g.classList.add('encendida'); } });
      var paths = pathsPrevios.concat((d.vias || []).map(function (v) { var g = via(svg, v); return g && g.querySelector('path'); }).filter(Boolean));
      setTimeout(function () { bucle(svg, paths); }, 250);
    } else {
      var lista = [];
      (d.vias || []).forEach(function (v) {
        var g = via(svg, v);
        if (!g) { return; }
        lista.push({ path: g.querySelector('path'), aplicar: function () {
          var destino = pieza(svg, g.getAttribute('data-a'));
          if (!destino) { return; }
          if ((d.frenar || []).indexOf(g.getAttribute('data-a')) >= 0) { destino.classList.remove('encendida'); destino.classList.add('frenada'); return; }
          destino.classList.remove('encendida'); void destino.getBBox(); destino.classList.add('encendida');
        } });
      });
      (d.piezas || []).forEach(function (n) { lista.push({ pausa: 0, aplicar: function () { var g = pieza(svg, n); if (g) { g.classList.add('encendida'); } } }); });
      (d.letreros || []).forEach(function (l) { lista.push({ aplicar: function () { letrero(svg, pieza(svg, l.pieza), l.texto, !!l.corte); } }); });
      if ((d.cortar || []).length) {
        lista.push({ pausa: 0, aplicar: function () { d.cortar.forEach(function (v) { var g = via(svg, v); if (g) { g.classList.add('cortada'); } }); } });
      }
      if (animar === false) {
        lista.forEach(function (x) { x.aplicar(); });
      } else {
        setTimeout(function () { pasos(svg, lista); continuidad(); }, 200);
      }
    }
    if (animar !== false) { animarMecanismosDe(p); }
    if (history.replaceState) { try { history.replaceState(null, '', '#' + p.id); } catch (e) {} }
  }

  function ir(k) {
    pintar(k);
    var y = tren.getBoundingClientRect().top + window.pageYOffset - 8;
    if (window.pageYOffset > y || tren.getBoundingClientRect().bottom < 0) { window.scrollTo({ top: y, behavior: REDUCIDO ? 'auto' : 'smooth' }); }
  }
  Array.prototype.forEach.call(linea, function (li, i) {
    var a = li.querySelector('a');
    if (a) { a.addEventListener('click', function (e) { e.preventDefault(); ir(i); }); }
  });
  if (controles) {
    controles.querySelector('.rec-prev').addEventListener('click', function () { ir(actual - 1); });
    controles.querySelector('.rec-next').addEventListener('click', function () { ir(actual + 1); });
    controles.querySelector('.rec-otra-vez').addEventListener('click', function () { pintar(actual); });
  }
  document.addEventListener('keydown', function (e) {
    var t = e.target.tagName;
    if (t === 'INPUT' || t === 'TEXTAREA' || t === 'SUMMARY' || t === 'BUTTON' || t === 'A') { return; }
    var r = tren.getBoundingClientRect();
    if (r.bottom < 0 || r.top > window.innerHeight) { return; }
    if (e.key === 'ArrowRight') { e.preventDefault(); ir(actual + 1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); ir(actual - 1); }
  });
  // Los enlaces «Volver a la parada» de los ejercicios abren esa parada en el tren.
  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a[href^="#parada-"]') : null;
    if (!a || tren.querySelector('.rec-linea').contains(a)) { return; }
    var k = paradas.map(function (p) { return p.id; }).indexOf(a.getAttribute('href').slice(1));
    if (k >= 0) { e.preventDefault(); ir(k); }
  });
  var inicial = paradas.map(function (p) { return p.id; }).indexOf(location.hash.slice(1));
  pintar(inicial >= 0 ? inicial : 0, false);
  // La primera animación espera a que el tren entre en pantalla; después, cada parada anima al llegar.
  if ('IntersectionObserver' in window) {
    var primera = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) { if (en.isIntersecting) { primera.disconnect(); pintar(actual); } });
    }, { threshold: 0.4 });
    primera.observe(figura);
  }

  // --- Caso: diagrama con piezas apagadas ----------------------------------------------
  document.querySelectorAll('.rec-apagado').forEach(function (fig) {
    var s = fig.querySelector('svg');
    (fig.getAttribute('data-apagar') || '').split(/\s+/).forEach(function (id) { var g = pieza(s, id); if (g) { g.classList.add('apagada'); } });
  });

  // --- Ejercicios: cuenta de aciertos a la primera ------------------------------------
  var ejercicios = document.querySelectorAll('.rec-ej-opcion');
  var marcador = document.querySelector('.rec-marcador');
  if (ejercicios.length && marcador) {
    var plantilla = marcador.getAttribute('data-plantilla') || '';
    var aciertos = 0, respondidas = 0;
    ejercicios.forEach(function (ej) {
      ej.querySelectorAll('details.opcion').forEach(function (det) {
        det.addEventListener('toggle', function () {
          if (!det.open || ej.classList.contains('respondida')) { return; }
          ej.classList.add('respondida');
          respondidas++;
          if (det.getAttribute('data-correcta') === '1') { aciertos++; }
          marcador.hidden = false;
          marcador.textContent = plantilla.replace('{aciertos}', aciertos).replace('{total}', ejercicios.length);
        });
      });
    });
  }
})();
