#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
El recorrido: cuarto tipo de ficha de Neuroteca.

Un recorrido es un caso guiado que enseña por un ejemplo concreto y enlaza fichas
existentes sin convertirlas en presentación. Su forma es un tren: un diagrama fijo de
piezas (estructuras) y vías (flechas), y una serie de paradas que alternan estructura →
avance por una vía → estructura. El generador dibuja todo como HTML y SVG estáticos: la
página se lee entera sin JavaScript (todas las paradas, una debajo de otra). La pieza
`recorrido` (src/js/recorrido.js) añade encima el tren de una parada por pantalla, el
foco en el diagrama, los pulsos por las vías y la cuenta de aciertos de los ejercicios.

Este módulo lo importa construir.py y usa sus utilidades a través de `H`, que construir.py
asigna al cargar (así no hay importación circular y las reglas de marcado siguen viviendo
en un solo sitio). Solo biblioteca estándar.

El esquema del recorrido está documentado campo por campo en contenido/PLANTILLA-recorrido.json.
"""

import json
import re

H = None  # lo asigna construir.py: el módulo con _esc, _marcado, _t, ruta_de, nombre_de, _region_de

VERBOS = ('excita', 'inhibe', 'modula')
COLORES = ('carmin', 'ocre', 'azul', 'verde', 'violeta', 'pizarra', 'teja', 'gris', 'turquesa', 'oliva')
TIPOS_PARADA = ('inicio', 'via', 'estructura')
TIPOS_EJERCICIO = ('opcion', 'abierta')
# Campos de un recorrido que contienen prosa (con [^n] y [[id]]) en cualquier profundidad.
BLOQUES = ('resumen', 'escena', 'fundamentos', 'diagrama', 'paradas', 'caso', 'si_falla', 'vuelta', 'ejercicios')
OBLIGATORIOS = ('resumen', 'escena', 'diagrama', 'paradas', 'vuelta', 'ejercicios')

RE_REF = re.compile(r'\[\^(\d+)\]')
RE_ENLACE = re.compile(r'\[\[([^\]\|]+)(?:\|([^\]]+))?\]\]')


# ---------------------------------------------------------------- carga

def preparar(ficha):
    """Deriva `estructuras` (las fichas de estructura que las piezas enlazan) para que la
    cabecera sitúe el recorrido en el mapa y cada ficha liste los recorridos en que aparece."""
    piezas = (ficha.get('diagrama') or {}).get('piezas') or []
    vistas = []
    for p in piezas:
        if p.get('ficha') and p['ficha'] not in vistas:
            vistas.append(p['ficha'])
    ficha['estructuras'] = vistas


# ---------------------------------------------------------------- validación

def _cadenas(valor):
    """Todas las cadenas de un bloque, a cualquier profundidad, con su camino."""
    if isinstance(valor, str):
        yield '', valor
    elif isinstance(valor, dict):
        for k, v in valor.items():
            if k.startswith('_'):
                continue
            for camino, s in _cadenas(v):
                yield ('%s.%s' % (k, camino)).rstrip('.'), s
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            for camino, s in _cadenas(v):
                yield ('[%d].%s' % (i, camino)).rstrip('.'), s


def validar(ficha, fichas, problemas):
    """Comprueba la estructura del recorrido. Añade a `problemas` cada fallo encontrado.
    Los enlaces [[id]] y las referencias [^n] de toda cadena se comprueban aquí, no en
    construir.py, porque la prosa del recorrido vive anidada."""
    donde = ficha['_ruta']
    n_fuentes = len(ficha.get('fuentes') or ())

    for campo in OBLIGATORIOS:
        if not ficha.get(campo):
            problemas.append('%s: falta el campo obligatorio `%s`' % (donde, campo))

    for campo in BLOQUES:
        for camino, s in _cadenas(ficha.get(campo)):
            for destino, _t in RE_ENLACE.findall(s):
                if destino not in fichas:
                    problemas.append('%s: el enlace [[%s]] en `%s.%s` no tiene destino' % (donde, destino, campo, camino))
            for n in RE_REF.findall(s):
                if not 1 <= int(n) <= n_fuentes:
                    problemas.append('%s: la referencia [^%s] en `%s.%s` no corresponde a ninguna fuente'
                                     % (donde, n, campo, camino))

    diagrama = ficha.get('diagrama') or {}
    piezas = {}
    for p in diagrama.get('piezas') or []:
        if not p.get('id') or not p.get('nombre'):
            problemas.append('%s: una pieza del diagrama no tiene `id` o `nombre`' % donde)
            continue
        if p['id'] in piezas:
            problemas.append('%s: pieza repetida «%s»' % (donde, p['id']))
        piezas[p['id']] = p
        if p.get('color') not in COLORES:
            problemas.append('%s: la pieza «%s» necesita `color` de entre %s' % (donde, p['id'], ', '.join(COLORES)))
        if 'x' not in p or 'y' not in p:
            problemas.append('%s: la pieza «%s» necesita `x` e `y`' % (donde, p['id']))
        if p.get('ficha') and p['ficha'] not in fichas:
            problemas.append('%s: la pieza «%s» apunta a la ficha «%s», que no existe' % (donde, p['id'], p['ficha']))
    if not piezas:
        problemas.append('%s: el diagrama no tiene piezas' % donde)
    for campo in ('ancho', 'alto'):
        if not isinstance(diagrama.get(campo), (int, float)):
            problemas.append('%s: `diagrama.%s` debe ser un número' % (donde, campo))
    vias = {}
    for v in diagrama.get('vias') or []:
        if not v.get('id'):
            problemas.append('%s: una vía del diagrama no tiene `id`' % donde)
            continue
        if v['id'] in vias:
            problemas.append('%s: vía repetida «%s»' % (donde, v['id']))
        vias[v['id']] = v
        for extremo in ('de', 'a'):
            if v.get(extremo) not in piezas:
                problemas.append('%s: la vía «%s» apunta a la pieza «%s», que no existe' % (donde, v['id'], v.get(extremo)))
        if v.get('verbo') and v['verbo'] not in VERBOS:
            problemas.append('%s: la vía «%s» usa el verbo «%s»; vale uno de %s' % (donde, v['id'], v['verbo'], ', '.join(VERBOS)))

    def mecanismo_ok(mec, camino):
        nodos = {}
        for n in mec.get('nodos') or []:
            if not n.get('id') or not n.get('nombre') or 'x' not in n or 'y' not in n:
                problemas.append('%s: un nodo de `%s` necesita `id`, `nombre`, `x` e `y`' % (donde, camino))
                continue
            nodos[n['id']] = n
            if n.get('color') and n['color'] not in COLORES + VERBOS:
                problemas.append('%s: el nodo «%s» de `%s` usa el color «%s», que no existe' % (donde, n['id'], camino, n['color']))
        for a in mec.get('aristas') or []:
            for extremo in ('de', 'a'):
                if a.get(extremo) not in nodos:
                    problemas.append('%s: una arista de `%s` apunta al nodo «%s», que no existe' % (donde, camino, a.get(extremo)))
            if a.get('verbo') not in VERBOS:
                problemas.append('%s: una arista de `%s` necesita `verbo` de entre %s' % (donde, camino, ', '.join(VERBOS)))
        for campo in ('ancho', 'alto'):
            if not isinstance(mec.get(campo), (int, float)):
                problemas.append('%s: `%s.%s` debe ser un número' % (donde, camino, campo))

    fundamentos = ficha.get('fundamentos')
    if fundamentos:
        for v in fundamentos.get('verbos') or []:
            if v.get('verbo') not in VERBOS:
                problemas.append('%s: `fundamentos.verbos` usa «%s»; vale uno de %s' % (donde, v.get('verbo'), ', '.join(VERBOS)))
        regla = fundamentos.get('regla') or {}
        if regla.get('mecanismo'):
            mecanismo_ok(regla['mecanismo'], 'fundamentos.regla.mecanismo')

    ids_parada = set()
    tarjetas = {}  # base -> ids de tarjeta conocidas
    for i, p in enumerate(ficha.get('paradas') or []):
        camino = 'paradas[%d]' % i
        if not p.get('id') or not p.get('titulo'):
            problemas.append('%s: la parada %d necesita `id` y `titulo`' % (donde, i + 1))
            continue
        if p['id'] in ids_parada:
            problemas.append('%s: parada repetida «%s»' % (donde, p['id']))
        ids_parada.add(p['id'])
        if p.get('tipo') not in TIPOS_PARADA:
            problemas.append('%s: la parada «%s» necesita `tipo` de entre %s' % (donde, p['id'], ', '.join(TIPOS_PARADA)))
        for pz in _piezas_de(p):
            if pz not in piezas:
                problemas.append('%s: la parada «%s» nombra la pieza «%s», que no existe' % (donde, p['id'], pz))
        for v in (p.get('vias') or []) + (p.get('cortar') or []):
            if v not in vias:
                problemas.append('%s: la parada «%s» nombra la vía «%s», que no existe' % (donde, p['id'], v))
        for pz in p.get('frenar') or []:
            if pz not in piezas:
                problemas.append('%s: la parada «%s» frena la pieza «%s», que no existe' % (donde, p['id'], pz))
        if p.get('tipo') == 'estructura' and not p.get('pieza'):
            problemas.append('%s: la parada «%s» es de estructura y necesita `pieza`' % (donde, p['id']))
        if p.get('tipo') == 'via' and not p.get('vias'):
            problemas.append('%s: la parada «%s» es de vía y necesita `vias`' % (donde, p['id']))
        for l in p.get('lineas') or []:
            if isinstance(l, dict):
                if not l.get('texto'):
                    problemas.append('%s: una línea de la parada «%s» no tiene `texto`' % (donde, p['id']))
                sn = l.get('sinapsis')
                if sn:
                    if sn.get('verbo') not in VERBOS:
                        problemas.append('%s: una sinapsis de la parada «%s» necesita `verbo`' % (donde, p['id']))
                    for pz in (sn.get('de') or []) + (sn.get('a') or []):
                        if pz not in piezas:
                            problemas.append('%s: la sinapsis de «%s» nombra la pieza «%s», que no existe' % (donde, p['id'], pz))
        for lt in p.get('letreros') or []:
            if lt.get('pieza') not in piezas or not lt.get('texto'):
                problemas.append('%s: un letrero de la parada «%s» necesita `pieza` existente y `texto`' % (donde, p['id']))
        base = p.get('base')
        if base:
            if base not in piezas:
                problemas.append('%s: la parada «%s» declara la base «%s», que no es una pieza' % (donde, p['id'], base))
            if p.get('estado'):
                conocidas = tarjetas.setdefault(base, set())
                for t in p['estado']:
                    if not t.get('id') or not t.get('texto'):
                        problemas.append('%s: una tarjeta de estado de «%s» necesita `id` y `texto`' % (donde, p['id']))
                    elif t['id'] in conocidas:
                        problemas.append('%s: tarjeta de estado repetida «%s» en la base «%s»' % (donde, t['id'], base))
                    else:
                        conocidas.add(t['id'])
            for t in p.get('efecto') or []:
                if t.get('id') not in tarjetas.get(base, set()):
                    problemas.append('%s: la parada «%s» modifica la tarjeta «%s», que la base «%s» no tiene todavía'
                                     % (donde, p['id'], t.get('id'), base))
            for t in p.get('nuevas') or []:
                if not t.get('id') or not t.get('texto'):
                    problemas.append('%s: una tarjeta nueva de «%s» necesita `id` y `texto`' % (donde, p['id']))
                elif t['id'] in tarjetas.setdefault(base, set()):
                    problemas.append('%s: la parada «%s» añade la tarjeta «%s», que la base «%s» ya tiene' % (donde, p['id'], t['id'], base))
                else:
                    tarjetas[base].add(t['id'])
        elif p.get('estado') or p.get('efecto') or p.get('nuevas'):
            problemas.append('%s: la parada «%s» tiene estado, efecto o nuevas pero no declara `base`' % (donde, p['id']))
        if p.get('mecanismo'):
            mecanismo_ok(p['mecanismo'], camino + '.mecanismo')
    if not ids_parada:
        problemas.append('%s: el recorrido no tiene paradas' % donde)

    for bloque in ('caso', 'si_falla', 'vuelta'):
        b = ficha.get(bloque)
        if not b:
            continue
        if not b.get('titulo'):
            problemas.append('%s: `%s` necesita `titulo`' % (donde, bloque))
        for pz in b.get('apagar') or []:
            if pz not in piezas:
                problemas.append('%s: `%s.apagar` nombra la pieza «%s», que no existe' % (donde, bloque, pz))
        for m in (b.get('sintomas') or []) + (b.get('momentos') or []):
            if m.get('pieza') and m['pieza'] not in piezas:
                problemas.append('%s: `%s` nombra la pieza «%s», que no existe' % (donde, bloque, m['pieza']))
    if ficha.get('escena') and not (ficha['escena'].get('momentos')):
        problemas.append('%s: `escena.momentos` no puede estar vacío' % donde)

    for i, e in enumerate(ficha.get('ejercicios') or []):
        if e.get('tipo') not in TIPOS_EJERCICIO:
            problemas.append('%s: el ejercicio %d necesita `tipo` de entre %s' % (donde, i + 1, ', '.join(TIPOS_EJERCICIO)))
            continue
        if not e.get('pregunta'):
            problemas.append('%s: el ejercicio %d no tiene `pregunta`' % (donde, i + 1))
        if e.get('pieza') and e['pieza'] not in piezas:
            problemas.append('%s: el ejercicio %d nombra la pieza «%s», que no existe' % (donde, i + 1, e['pieza']))
        if e['tipo'] == 'opcion':
            opciones = e.get('opciones') or []
            if len(opciones) < 2:
                problemas.append('%s: el ejercicio %d necesita al menos dos opciones' % (donde, i + 1))
            if sum(1 for o in opciones if o.get('correcta') is True) != 1:
                problemas.append('%s: el ejercicio %d debe tener exactamente una opción `correcta: true`' % (donde, i + 1))
            for o in opciones:
                if not o.get('texto') or not o.get('porque'):
                    problemas.append('%s: cada opción del ejercicio %d necesita `texto` y `porque`' % (donde, i + 1))
        elif not e.get('respuesta'):
            problemas.append('%s: el ejercicio %d (abierta) necesita `respuesta`' % (donde, i + 1))


def validar_traduccion(ficha, trad, problemas):
    """Una superposición de idioma traduce bloques enteros; su estructura (ids, piezas,
    vías, número de paradas y de opciones) tiene que coincidir con la ficha en español."""
    donde = trad['_ruta']
    if 'paradas' in trad:
        ids_es = [p.get('id') for p in ficha.get('paradas') or []]
        ids_tr = [p.get('id') for p in trad['paradas'] or []]
        if ids_es != ids_tr:
            problemas.append('%s: las paradas traducidas deben tener los mismos ids y el mismo orden que la ficha' % donde)
    if 'diagrama' in trad:
        d = trad['diagrama']
        if not isinstance(d, dict) or set(d) - {'piezas', 'vias'}:
            problemas.append('%s: `diagrama` traducido solo admite `piezas` {id: {nombre, rol}} y `vias` {id: etiqueta}' % donde)
        else:
            ids_pz = set(p['id'] for p in (ficha.get('diagrama') or {}).get('piezas') or [])
            ids_v = set(v['id'] for v in (ficha.get('diagrama') or {}).get('vias') or [])
            for idp in (d.get('piezas') or {}):
                if idp not in ids_pz:
                    problemas.append('%s: traduce la pieza «%s», que el diagrama no tiene' % (donde, idp))
            for idv in (d.get('vias') or {}):
                if idv not in ids_v:
                    problemas.append('%s: traduce la vía «%s», que el diagrama no tiene' % (donde, idv))
    if 'ejercicios' in trad and len(trad['ejercicios'] or []) != len(ficha.get('ejercicios') or []):
        problemas.append('%s: los ejercicios traducidos deben ser tantos como los de la ficha' % donde)
    for campo in trad:
        if campo in ('id', 'idioma', '_ruta', 'nombre', 'sinonimos') or campo in BLOQUES:
            continue
        problemas.append('%s: una superposición de recorrido no puede traducir `%s`' % (donde, campo))


def aplicar_traduccion(vista, ficha, trad, pendientes):
    """Superpone los bloques traducidos sobre la vista. El diagrama se traduce por id
    (nombres y roles de las piezas, etiquetas de las vías) sin repetir coordenadas."""
    for campo in BLOQUES:
        if campo not in ficha:
            continue
        if campo not in trad:
            pendientes.append(campo)
            continue
        if campo == 'diagrama':
            d = json.loads(json.dumps(ficha['diagrama']))
            for p in d.get('piezas') or []:
                t = (trad['diagrama'].get('piezas') or {}).get(p['id'])
                if t:
                    p.update(t)
            for v in d.get('vias') or []:
                if v['id'] in (trad['diagrama'].get('vias') or {}):
                    v['etiqueta'] = trad['diagrama']['vias'][v['id']]
            vista['diagrama'] = d
        elif campo == 'paradas':
            # Lo estructural (piezas, vías, base, ids) viene siempre del español.
            nuevas = []
            for es, tr in zip(ficha['paradas'], trad['paradas']):
                p = dict(es)
                for k, v in tr.items():
                    if k in ('titulo', 'rol', 'lineas', 'estado', 'efecto', 'nuevas', 'letreros', 'llano', 'fuera', 'pie', 'mecanismo'):
                        p[k] = v
                nuevas.append(p)
            vista['paradas'] = nuevas
        else:
            vista[campo] = trad[campo]


def _piezas_de(parada):
    piezas = []
    if parada.get('pieza'):
        piezas.append(parada['pieza'])
    for k in ('piezas', 'mantener', 'paso'):
        piezas.extend(parada.get(k) or [])
    return piezas


# ---------------------------------------------------------------- geometría

def _ancho_texto(texto, tam):
    return len(texto) * tam * 0.56 + 18


def _caja(nodo, tam=13, sub_tam=10, minimo=84, altos=(44, 30)):
    ancho = nodo.get('ancho') or max(minimo, _ancho_texto(nodo.get('nombre', ''), tam),
                                     _ancho_texto(nodo.get('rol') or nodo.get('sub') or '', sub_tam))
    alto = altos[0] if (nodo.get('rol') or nodo.get('sub')) else altos[1]
    return float(nodo['x']), float(nodo['y']), float(ancho), float(alto)


def _borde(caja, hacia):
    """Punto del borde de la caja en la dirección del vector `hacia`."""
    x, y, w, h = caja
    dx, dy = hacia
    hx, hy = w / 2, h / 2
    if dx == 0 and dy == 0:
        return x, y
    if abs(dx) * hy > abs(dy) * hx:
        sx = 1 if dx > 0 else -1
        return x + sx * hx, y + dy * (hx / abs(dx))
    sy = 1 if dy > 0 else -1
    return x + dx * (hy / abs(dy)), y + sy * hy


def _ruta(ca, cb, desvio=None):
    """Trazo de A a B entre los bordes de las cajas; con `desvio` [dx, dy] se curva."""
    if desvio:
        cx, cy = (ca[0] + cb[0]) / 2 + desvio[0], (ca[1] + cb[1]) / 2 + desvio[1]
        p1 = _borde(ca, (cx - ca[0], cy - ca[1]))
        p2 = _borde(cb, (cx - cb[0], cy - cb[1]))
        d = 'M%.1f,%.1f Q%.1f,%.1f %.1f,%.1f' % (p1[0], p1[1], cx, cy, p2[0], p2[1])
        # Punto medio de la curva cuadrática (t = 0,5) para la etiqueta.
        mx = 0.25 * p1[0] + 0.5 * cx + 0.25 * p2[0]
        my = 0.25 * p1[1] + 0.5 * cy + 0.25 * p2[1]
        return d, (mx, my), (p2[0] - cx, p2[1] - cy)
    p1 = _borde(ca, (cb[0] - ca[0], cb[1] - ca[1]))
    p2 = _borde(cb, (ca[0] - cb[0], ca[1] - cb[1]))
    d = 'M%.1f,%.1f L%.1f,%.1f' % (p1[0], p1[1], p2[0], p2[1])
    return d, ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2), (p2[0] - p1[0], p2[1] - p1[1])


def _etiqueta_pos(medio, direccion, lado=9):
    """Coloca la etiqueta a un lado de la flecha, perpendicular y hacia arriba."""
    dx, dy = direccion
    largo = (dx * dx + dy * dy) ** 0.5 or 1
    nx, ny = -dy / largo, dx / largo
    if ny > 0:
        nx, ny = -nx, -ny
    vertical = abs(dy) > abs(dx) * 2.5
    if vertical:
        return medio[0] + 7, medio[1] + 3, 'start'
    return medio[0] + nx * lado, medio[1] + ny * lado + 3, 'middle'


def _marcador(idm, verbo, color):
    if verbo == 'inhibe':
        forma = '<path d="M6,0 V10" stroke="%s" stroke-width="2.6" fill="none"/>' % color
        ref = 6
    elif verbo == 'modula':
        forma = '<circle cx="5" cy="5" r="3.2" fill="var(--tarjeta)" stroke="%s" stroke-width="1.8"/>' % color
        ref = 8
    elif verbo == 'excita':
        forma = '<path d="M0,0 L10,5 L0,10 z" fill="%s"/>' % color
        ref = 9
    else:
        # Sin verbo declarado: punta hueca. La vía existe, pero la ficha no afirma si excita o inhibe.
        forma = '<path d="M1,1 L9,5 L1,9 z" fill="var(--tarjeta)" stroke="%s" stroke-width="1.6" stroke-linejoin="round"/>' % color
        ref = 9
    return ('<marker id="%s" viewBox="0 0 10 10" refX="%d" refY="5" markerWidth="7" markerHeight="7" '
            'orient="auto">%s</marker>' % (idm, ref, forma))


def _color_css(nombre):
    if nombre in VERBOS:
        return 'var(--verbo-%s)' % nombre
    return 'var(--pieza-%s)' % nombre


# ---------------------------------------------------------------- diagramas

def diagrama_svg(ficha, vista, fichas, padres, enlace, T, idioma, uid='d'):
    """El diagrama fijo del tren: piezas (cajas) y vías (flechas con el glifo del verbo).
    Cada pieza con ficha es un enlace. Los atributos data-* son el contrato con la pieza JS."""
    d = vista['diagrama']
    piezas = dict((p['id'], p) for p in d['piezas'])
    cajas = dict((idp, _caja(p)) for idp, p in piezas.items())
    alt = H._t(T, 'recorrido_diagrama_alt', nombre=vista['nombre'])
    out = ['<svg class="rec-diagrama" viewBox="0 0 %s %s" role="img" aria-label="%s" xmlns="http://www.w3.org/2000/svg">'
           % (d['ancho'], d['alto'], H._esc(alt)), '<title>%s</title>' % H._esc(alt), '<defs>']
    for v in d.get('vias') or []:
        out.append(_marcador('%s-m-%s' % (uid, v['id']), v.get('verbo'), _color_css(piezas[v['de']]['color'])))
    out.append('</defs>')
    for v in d.get('vias') or []:
        trazo, medio, direccion = _ruta(cajas[v['de']], cajas[v['a']], v.get('desvio'))
        color = _color_css(piezas[v['de']]['color'])
        clase = 'via' + (' via-inhibe' if v.get('verbo') == 'inhibe' else '') + (' via-modula' if v.get('verbo') == 'modula' else '')
        out.append('<g class="%s" data-via="%s" data-de="%s" data-a="%s" data-verbo="%s" style="color:%s">'
                   % (clase, H._esc(v['id']), H._esc(v['de']), H._esc(v['a']), H._esc(v.get('verbo') or ''), color))
        out.append('<path d="%s" marker-end="url(#%s-m-%s)"/>' % (trazo, uid, v['id']))
        if v.get('etiqueta'):
            x, y, ancla = _etiqueta_pos(medio, direccion)
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s">%s</text>' % (x, y, ancla, H._esc(v['etiqueta'])))
        out.append('</g>')
    for idp, p in piezas.items():
        x, y, w, h = cajas[idp]
        color = _color_css(p['color'])
        con_ficha = p.get('ficha') in fichas
        clase = 'pieza' + (' con-ficha' if con_ficha else '') + (' principal' if p.get('principal') else '')
        out.append('<g class="%s" data-pieza="%s" style="color:%s">' % (clase, H._esc(idp), color))
        caja = '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="7"/>' % (x - w / 2, y - h / 2, w, h)
        if p.get('rol'):
            caja += ('<text x="%.1f" y="%.1f" text-anchor="middle">%s</text>'
                     '<text class="sub" x="%.1f" y="%.1f" text-anchor="middle">%s</text>'
                     % (x, y - 3, H._esc(p['nombre']), x, y + 12, H._esc(p['rol'])))
        else:
            caja += '<text x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % (x, y + 4.5, H._esc(p['nombre']))
        if con_ficha:
            out.append('<a href="%s"><title>%s</title>%s</a>'
                       % (enlace(H.ruta_de(fichas, p['ficha'])),
                          H._esc(H._t(T, 'esquema_abrir', nombre=H.nombre_de(fichas, p['ficha'], idioma))), caja))
        else:
            out.append(caja)
        out.append('</g>')
    out.append('</svg>')
    return ''.join(out)


def mecanismo_svg(mec, T, uid):
    """Diagrama pequeño de sinapsis concretas: nodos y aristas con el color del verbo.
    Se dibuja entero en el servidor; la pieza JS solo lo anima."""
    nodos = dict((n['id'], n) for n in mec.get('nodos') or [])
    cajas = dict((idn, _caja(n, tam=12.5, sub_tam=9.5, minimo=78, altos=(34, 26))) for idn, n in nodos.items())
    alt = T['recorrido_mecanismo_alt']
    out = ['<svg class="rec-mec" viewBox="0 0 %s %s" role="img" aria-label="%s" xmlns="http://www.w3.org/2000/svg">'
           % (mec['ancho'], mec['alto'], H._esc(alt)), '<defs>']
    for v in VERBOS:
        out.append(_marcador('%s-%s' % (uid, v), v, 'var(--verbo-%s)' % v))
    out.append('</defs>')
    for i, a in enumerate(mec.get('aristas') or []):
        trazo, medio, direccion = _ruta(cajas[a['de']], cajas[a['a']], a.get('desvio'))
        out.append('<g class="arista arista-%s%s" data-de="%s" data-a="%s" data-verbo="%s"%s>'
                   % (a['verbo'], ' silenciosa' if a.get('silenciosa') else '', H._esc(a['de']), H._esc(a['a']),
                      a['verbo'], ' data-silenciosa="1"' if a.get('silenciosa') else ''))
        out.append('<path d="%s" marker-end="url(#%s-%s)"/>' % (trazo, uid, a['verbo']))
        if a.get('etiqueta'):
            x, y, ancla = _etiqueta_pos(medio, direccion, lado=8)
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s">%s</text>' % (x, y, ancla, H._esc(a['etiqueta'])))
        out.append('</g>')
    for idn, n in nodos.items():
        x, y, w, h = cajas[idn]
        color = _color_css(n['color']) if n.get('color') else 'var(--tinta-3)'
        letrero = ' data-letrero="%s"' % H._esc(n['letrero']) if n.get('letrero') else ''
        out.append('<g class="nodo" data-nodo="%s" style="color:%s"%s>' % (H._esc(idn), color, letrero))
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="6"/>' % (x - w / 2, y - h / 2, w, h))
        if n.get('sub'):
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle">%s</text><text class="sub" x="%.1f" y="%.1f" text-anchor="middle">%s</text>'
                       % (x, y - 2, H._esc(n['nombre']), x, y + 11, H._esc(n['sub'])))
        else:
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % (x, y + 4.5, H._esc(n['nombre'])))
        out.append('</g>')
    out.append('</svg>')
    return ''.join(out)


def _glifo(verbo):
    """Glifo en línea del verbo: flecha, barra o círculo, en el color del verbo."""
    if verbo == 'inhibe':
        g = '<path d="M31,1 V9" stroke="var(--verbo-inhibe)" stroke-width="2.6"/>'
    elif verbo == 'modula':
        g = '<circle cx="30" cy="5" r="3.2" fill="var(--tarjeta)" stroke="var(--verbo-modula)" stroke-width="1.8"/>'
    else:
        g = '<path d="M26,1 L34,5 L26,9 z" fill="var(--verbo-excita)"/>'
    return ('<svg class="glifo" viewBox="0 0 36 10" aria-hidden="true"><line x1="1" y1="5" x2="27" y2="5" '
            'stroke="var(--verbo-%s)" stroke-width="1.8"/>%s</svg>' % (verbo, g))


def _franja(izq, der):
    """Franja superior bicolor: mitad izquierda = origen (o quien cambia), derecha = destino (o base)."""
    paradas = []

    def parte(colores, x0, x1):
        if not colores:
            return
        w = (x1 - x0) / len(colores)
        for i, c in enumerate(colores):
            paradas.append('%s %.1f%% %.1f%%' % (c, x0 + i * w, x0 + (i + 1) * w))
    parte(izq, 0, 50)
    parte(der, 50, 100)
    return '<span class="franja" style="background:linear-gradient(90deg,%s)" aria-hidden="true"></span>' % ','.join(paradas)


# ---------------------------------------------------------------- la página

def _estado_hasta(paradas, base, k):
    """Tarjetas de la base acumuladas hasta la parada k (sin aplicar los cambios de k)."""
    lineas = []
    for i in range(k + 1):
        p = paradas[i]
        if p.get('base') != base:
            continue
        for t in p.get('estado') or []:
            lineas.append({'id': t['id'], 'texto': t['texto']})
        if i < k:
            for m in p.get('efecto') or []:
                for l in lineas:
                    if l['id'] == m['id']:
                        l['texto'] = m['texto']
            for n in p.get('nuevas') or []:
                lineas.append({'id': n['id'], 'texto': n['texto']})
    return lineas


def _prosa(texto, fichas, enlace, idioma):
    return H._marcado(texto, fichas, enlace, idioma)


def _pregunta(texto, T, fichas, enlace, idioma):
    return ('<div class="rec-pregunta"><span class="tag">%s</span><p>%s</p></div>'
            % (H._esc(T['recorrido_para_pensar']), _prosa(texto, fichas, enlace, idioma)))


def _fuera(texto, T, fichas, enlace, idioma):
    if not texto:
        return ''
    return '<div class="rec-fuera"><b>%s</b>%s</div>' % (H._esc(T['recorrido_queda_fuera']), _prosa(texto, fichas, enlace, idioma))


def _llano(texto, T, fichas, enlace, idioma):
    if not texto:
        return ''
    return '<p class="rec-llano"><b>%s</b>%s</p>' % (H._esc(T['recorrido_llano']), _prosa(texto, fichas, enlace, idioma))


def _chip_ficha(idf, fichas, padres, mapa, enlace, T, idioma):
    region = H._region_de(idf, padres) if fichas[idf]['tipo'] == 'estructura' else None
    punto = ('<span class="punto" style="background:var(--region-%s)"></span>' % region
             if region in mapa['regiones'] else '')
    return ('<a class="rec-ficha" href="%s">%s%s %s <span class="nv">%s</span></a>'
            % (enlace(H.ruta_de(fichas, idf)), punto, H._esc(T['recorrido_abrir_ficha']),
               H._esc(H.nombre_de(fichas, idf, idioma)), fichas[idf]['nivel_detalle']))


def cuerpo_html(ficha, vista, pendientes, fichas, padres, mapa, enlace, T, idioma):
    """Todo el recorrido como HTML estático, en el orden fijo de la página."""
    lang = ' lang="%s"' % H.IDIOMA_BASE if pendientes else ''
    d = vista['diagrama']
    piezas = dict((p['id'], p) for p in d['piezas'])
    paradas = vista['paradas']
    h = ['<article class="recorrido"%s>' % lang]

    # Resumen
    for i, parrafo in enumerate(vista.get('resumen') or []):
        h.append('<p class="%s">%s</p>' % ('entradilla' if i == 0 else 'texto', _prosa(parrafo, fichas, enlace, idioma)))

    # Escena
    esc = vista.get('escena')
    if esc:
        h.append('<section class="rec-bloque rec-escena" id="escena"><p class="rec-ojal">%s</p><h2>%s</h2>'
                 % (H._esc(T['recorrido_escena']), H._esc(esc.get('titulo', ''))))
        h.append('<div class="rec-dos"><div>')
        if esc.get('texto'):
            h.append('<p class="rec-escena-texto">%s</p>' % _prosa(esc['texto'], fichas, enlace, idioma))
        if esc.get('pregunta'):
            h.append(_pregunta(esc['pregunta'], T, fichas, enlace, idioma))
        h.append('</div><div><ol class="rec-momentos">')
        for m in esc.get('momentos') or []:
            h.append('<li><span>%s%s</span></li>' % (
                _prosa(m['texto'], fichas, enlace, idioma),
                ('<span class="quien">%s</span>' % H._esc(m['pista'])) if m.get('pista') else ''))
        h.append('</ol>')
        if esc.get('nota'):
            h.append('<p class="rec-nota">%s</p>' % _prosa(esc['nota'], fichas, enlace, idioma))
        h.append('</div></div></section>')

    # Fundamentos: los tres verbos
    fund = vista.get('fundamentos')
    if fund:
        h.append('<section class="rec-bloque rec-fundamentos" id="fundamentos"><p class="rec-ojal">%s</p><h2>%s</h2>'
                 % (H._esc(T['recorrido_fundamentos']), H._esc(fund.get('titulo', ''))))
        if fund.get('intro'):
            h.append('<p>%s</p>' % _prosa(fund['intro'], fichas, enlace, idioma))
        verbos = fund.get('verbos') or []
        if verbos:
            h.append('<div class="rec-verbos">')
            for i, v in enumerate(verbos):
                mec = {'ancho': 220, 'alto': 60,
                       'nodos': [{'id': 'a', 'nombre': 'A', 'x': 30, 'y': 30}, {'id': 'b', 'nombre': 'B', 'x': 190, 'y': 30}],
                       'aristas': [{'de': 'a', 'a': 'b', 'verbo': v['verbo'], 'etiqueta': v.get('etiqueta', '')}]}
                h.append('<div class="rec-verbo rec-verbo-%s"><span class="verbo">%s</span><h3>%s</h3>%s<p>%s</p></div>'
                         % (v['verbo'], H._esc(T['recorrido_verbo_' + v['verbo']]), H._esc(v.get('titulo', '')),
                            mecanismo_svg(mec, T, 'fv%d' % i), _prosa(v.get('texto', ''), fichas, enlace, idioma)))
            h.append('</div>')
        regla = fund.get('regla')
        if regla:
            h.append('<div class="rec-regla"><p><span class="t">%s</span>%s</p>%s</div>'
                     % (H._esc(regla.get('titulo', '')), _prosa(regla.get('texto', ''), fichas, enlace, idioma),
                        mecanismo_svg(regla['mecanismo'], T, 'fr') if regla.get('mecanismo') else ''))
        if fund.get('nota'):
            h.append('<p>%s</p>' % _prosa(fund['nota'], fichas, enlace, idioma))
        h.append(_fuera(fund.get('fuera'), T, fichas, enlace, idioma))
        h.append('</section>')

    # El tren: diagrama fijo + paradas
    h.append('<section class="rec-bloque rec-tren" id="recorrido"><p class="rec-ojal">%s <b class="rec-parada-num"></b></p>'
             % H._esc(T['recorrido_el_recorrido']))
    h.append('<div class="rec-tren-grid"><div class="rec-visual">')
    h.append('<ol class="rec-linea" aria-label="%s">' % H._esc(T['recorrido_paradas_aria']))
    for i, p in enumerate(paradas):
        color = _color_css(piezas[p['pieza']]['color']) if p.get('pieza') else 'var(--tinta-2)'
        h.append('<li class="%s" style="color:%s"><a href="#parada-%s" title="%s" aria-label="%s"></a></li>'
                 % (p['tipo'], color, H._esc(p['id']), H._esc(p['titulo']),
                    H._esc(H._t(T, 'recorrido_parada_aria', n=i + 1, titulo=p['titulo']))))
    h.append('</ol>')
    h.append('<figure class="rec-figura">%s<figcaption class="rec-pie">%s</figcaption></figure>'
             % (diagrama_svg(ficha, vista, fichas, padres, enlace, T, idioma), H._esc(paradas[0].get('pie', '') if paradas else '')))
    h.append('<p class="rec-leyenda">%s%s %s%s %s%s</p>' % (
        _glifo('excita'), H._esc(T['recorrido_verbo_excita']), _glifo('inhibe'), H._esc(T['recorrido_verbo_inhibe']),
        _glifo('modula'), H._esc(T['recorrido_verbo_modula'])))
    h.append('<p class="rec-ayuda" hidden>%s</p>' % H._esc(T['recorrido_ayuda_teclado']))
    h.append('</div>')

    h.append('<ol class="rec-paradas">')
    total = len(paradas)
    for k, p in enumerate(paradas):
        pieza = piezas.get(p.get('pieza'))
        color = _color_css(pieza['color']) if pieza else 'var(--tinta)'
        datos = {
            'piezas': [p['pieza']] if p.get('pieza') else [],
            'origen': p.get('piezas') or [],
            'mantener': p.get('mantener') or [],
            'paso': p.get('paso') or [],
            'vias': p.get('vias') or [],
            'letreros': p.get('letreros') or [],
            'frenar': p.get('frenar') or [],
            'cortar': p.get('cortar') or [],
            'pie': p.get('pie') or '',
        }
        h.append('<li class="rec-parada rec-%s" id="parada-%s" data-tipo="%s" data-parada=\'%s\' style="--pc:%s">'
                 % (p['tipo'], H._esc(p['id']), p['tipo'], json.dumps(datos, ensure_ascii=True).replace("'", '&#39;'), color))
        h.append('<p class="tipo">%s · %s</p>' % (H._esc(T['recorrido_tipo_' + p['tipo']]),
                                                   H._esc(H._t(T, 'recorrido_parada_n', n=k + 1, total=total))))
        h.append('<h3 class="st">%s</h3>' % H._esc(p['titulo']))
        if p.get('rol'):
            h.append('<p class="rol">%s</p>' % H._esc(p['rol']))
        if pieza and pieza.get('ficha') in fichas:
            h.append(_chip_ficha(pieza['ficha'], fichas, padres, mapa, enlace, T, idioma))

        lineas = p.get('lineas') or []
        if not lineas and p.get('estado'):
            lineas = [t['texto'] for t in p['estado']]
        if lineas:
            con_sinapsis = any(isinstance(l, dict) and l.get('sinapsis') for l in lineas)
            h.append('<ul class="rec-lineas%s">' % (' con-sinapsis' if con_sinapsis else ''))
            for l in lineas:
                if isinstance(l, dict):
                    sn = l.get('sinapsis')
                    if sn:
                        izq = [_color_css(piezas[x]['color']) for x in sn.get('de') or []]
                        der = [_color_css(piezas[x]['color']) for x in sn.get('a') or []]
                        h.append('<li class="via">%s<span class="tag tag-%s">%s%s</span><span>%s</span></li>'
                                 % (_franja(izq, der), sn['verbo'], _glifo(sn['verbo']), H._esc(sn.get('etiqueta') or T['recorrido_verbo_' + sn['verbo']]),
                                    _prosa(l['texto'], fichas, enlace, idioma)))
                    else:
                        h.append('<li><span>%s</span></li>' % _prosa(l['texto'], fichas, enlace, idioma))
                else:
                    h.append('<li><span>%s</span></li>' % _prosa(l, fichas, enlace, idioma))
            h.append('</ul>')

        # Estado acumulado de la base, con lo que cambia en esta parada.
        base = p.get('base')
        if base and (p.get('efecto') or p.get('nuevas')):
            previas = _estado_hasta(paradas, base, k)
            cambios = dict((m['id'], m['texto']) for m in p.get('efecto') or [])
            quien = p.get('pieza') or base
            franja = _franja([_color_css(piezas[quien]['color'])], [_color_css(piezas[base]['color'])])
            rotulo = ('<span class="quien" style="color:%s">%s → %s</span>'
                      % (_color_css(piezas[quien]['color']), H._esc(piezas[quien]['nombre']), H._esc(piezas[base]['nombre'])))
            h.append('<div class="rec-estado"><p class="estado-h">%s</p><ul class="rec-lineas" style="--pc:%s">'
                     % (H._esc(H._t(T, 'recorrido_estado_de', nombre=piezas[base]['nombre'])), _color_css(piezas[base]['color'])))
            for l in previas:
                if l['id'] in cambios:
                    h.append('<li class="cambio"><span>%s%s<s>%s</s> <span class="nuevo">%s</span></span></li>'
                             % (franja, rotulo, _prosa(l['texto'], fichas, enlace, idioma), _prosa(cambios[l['id']], fichas, enlace, idioma)))
                else:
                    h.append('<li><span>%s</span></li>' % _prosa(l['texto'], fichas, enlace, idioma))
            for n in p.get('nuevas') or []:
                h.append('<li class="cambio add"><span>%s%s<span class="nuevo">%s</span></span></li>'
                         % (franja, rotulo, _prosa(n['texto'], fichas, enlace, idioma)))
            h.append('</ul></div>')

        if p.get('mecanismo'):
            h.append(mecanismo_svg(p['mecanismo'], T, 'p%d' % k))
        h.append(_llano(p.get('llano'), T, fichas, enlace, idioma))
        h.append(_fuera(p.get('fuera'), T, fichas, enlace, idioma))
        if p.get('pie'):
            h.append('<p class="rec-pie-parada">%s</p>' % H._esc(p['pie']))
        h.append('</li>')
    h.append('</ol>')
    h.append('<div class="rec-controles" hidden><button type="button" class="rec-prev">%s</button>'
             '<button type="button" class="rec-otra-vez">%s</button><button type="button" class="rec-next">%s</button></div>'
             % (H._esc(T['recorrido_anterior']), H._esc(T['recorrido_otra_vez']), H._esc(T['recorrido_siguiente'])))
    h.append('</div></section>')

    # Caso
    caso = vista.get('caso')
    if caso:
        h.append('<section class="rec-bloque rec-caso" id="caso"><p class="rec-ojal">%s%s</p><h2>%s</h2>'
                 % (H._esc(T['recorrido_caso']), (' · <b>%s</b>' % H._esc(caso['subtitulo'])) if caso.get('subtitulo') else '',
                    H._esc(caso.get('titulo', ''))))
        h.append('<div class="rec-dos"><div>')
        for parrafo in caso.get('parrafos') or []:
            h.append('<p>%s</p>' % _prosa(parrafo, fichas, enlace, idioma))
        if caso.get('pregunta'):
            h.append(_pregunta(caso['pregunta'], T, fichas, enlace, idioma))
        h.append('</div><div>')
        giro = caso.get('giro')
        if giro:
            h.append('<details class="rec-giro"><summary>%s</summary>' % H._esc(giro.get('titulo') or T['recorrido_giro']))
            for parrafo in giro.get('parrafos') or []:
                h.append('<p>%s</p>' % _prosa(parrafo, fichas, enlace, idioma))
            h.append('</details>')
        if caso.get('apagar'):
            h.append('<figure class="rec-figura rec-apagado" data-apagar="%s">%s<figcaption class="rec-pie">%s</figcaption></figure>'
                     % (H._esc(' '.join(caso['apagar'])), diagrama_svg(ficha, vista, fichas, padres, enlace, T, idioma, uid='c'),
                        H._esc(H._t(T, 'recorrido_apagado_pie', nombre=', '.join(piezas[x]['nombre'] for x in caso['apagar'])))))
        h.append('</div></div></section>')

    # Si falla
    sf = vista.get('si_falla')
    if sf:
        h.append('<section class="rec-bloque rec-falla" id="si-falla"><p class="rec-ojal">%s%s</p><h2>%s</h2>'
                 % (H._esc(T['recorrido_si_falla']), (' · <b>%s</b>' % H._esc(sf['subtitulo'])) if sf.get('subtitulo') else '',
                    H._esc(sf.get('titulo', ''))))
        h.append('<div class="rec-dos"><div>')
        for parrafo in sf.get('parrafos') or []:
            h.append('<p>%s</p>' % _prosa(parrafo, fichas, enlace, idioma))
        h.append('</div><div>')
        if sf.get('sintomas'):
            h.append('<div class="rec-sintomas"><h3>%s</h3>' % H._esc(T['recorrido_sintomas']))
            for s in sf['sintomas']:
                pz = piezas.get(s.get('pieza'))
                color = _color_css(pz['color']) if pz else 'var(--tinta-2)'
                h.append('<div class="sintoma"><span>%s</span><span class="pieza-et" style="color:%s">%s</span></div>'
                         % (_prosa(s['texto'], fichas, enlace, idioma), color, H._esc(s.get('etiqueta') or (pz['nombre'] if pz else ''))))
            if sf.get('nota'):
                h.append('<p class="rec-nota">%s</p>' % _prosa(sf['nota'], fichas, enlace, idioma))
            h.append('</div>')
        h.append(_fuera(sf.get('fuera'), T, fichas, enlace, idioma))
        h.append('</div></div></section>')

    # Vuelta a la escena
    vu = vista.get('vuelta')
    if vu:
        h.append('<section class="rec-bloque rec-vuelta" id="vuelta"><p class="rec-ojal">%s</p><h2>%s</h2>'
                 % (H._esc(T['recorrido_vuelta']), H._esc(vu.get('titulo', ''))))
        h.append('<div class="rec-dos"><div>')
        if vu.get('texto'):
            h.append('<p>%s</p>' % _prosa(vu['texto'], fichas, enlace, idioma))
        if vu.get('pregunta'):
            h.append(_pregunta(vu['pregunta'], T, fichas, enlace, idioma))
        h.append('</div><div><ol class="rec-momentos">')
        for m in vu.get('momentos') or []:
            pz = piezas.get(m.get('pieza'))
            color = _color_css(pz['color']) if pz else 'var(--tinta-2)'
            h.append('<li><span>%s<span class="quien" style="color:%s">%s</span></span></li>'
                     % (_prosa(m['texto'], fichas, enlace, idioma), color, H._esc(m.get('etiqueta') or (pz['nombre'] if pz else ''))))
        h.append('</ol></div></div></section>')

    # Ejercicios
    ej = vista.get('ejercicios') or []
    if ej:
        h.append('<section class="rec-bloque rec-ejercicios" id="ejercicios"><p class="rec-ojal">%s</p><h2>%s</h2><p class="rec-nota">%s</p>'
                 % (H._esc(T['recorrido_autoevaluacion']), H._esc(T['recorrido_ejercicios']), H._esc(T['recorrido_ejercicios_texto'])))
        h.append('<p class="rec-marcador" hidden aria-live="polite" data-plantilla="%s"></p><ol class="rec-lista-ej">'
                 % H._esc(T['recorrido_marcador']))
        for i, e in enumerate(ej):
            pz = piezas.get(e.get('pieza'))
            enlace_parada = ''
            if pz:
                destino = next((p['id'] for p in paradas if p.get('pieza') == pz['id']), None)
                if destino:
                    enlace_parada = ('<a class="rec-volver" href="#parada-%s" style="color:%s">%s</a>'
                                     % (H._esc(destino), _color_css(pz['color']), H._esc(H._t(T, 'recorrido_ver_parada', nombre=pz['nombre']))))
            h.append('<li class="rec-ej rec-ej-%s" data-tipo="%s"><p class="pregunta">%s</p>' % (e['tipo'], e['tipo'], _prosa(e['pregunta'], fichas, enlace, idioma)))
            if e['tipo'] == 'opcion':
                h.append('<ul class="opciones">')
                for o in e['opciones']:
                    ok = bool(o.get('correcta'))
                    h.append('<li><details class="opcion %s" data-correcta="%s"><summary>%s</summary><p><b>%s</b> %s</p></details></li>'
                             % ('correcta' if ok else 'incorrecta', '1' if ok else '0', _prosa(o['texto'], fichas, enlace, idioma),
                                H._esc(T['recorrido_correcto'] if ok else T['recorrido_incorrecto']), _prosa(o['porque'], fichas, enlace, idioma)))
                h.append('</ul>')
            else:
                h.append('<details class="respuesta"><summary>%s</summary><p>%s</p></details>'
                         % (H._esc(T['recorrido_ver_respuesta']), _prosa(e['respuesta'], fichas, enlace, idioma)))
            h.append(enlace_parada)
            h.append('</li>')
        h.append('</ol></section>')

    h.append('</article>')
    return ''.join(h)


def tarjeta_portada(ficha, vista, fichas, enlace, T):
    """Tarjeta del recorrido en la portada: nombre, piezas en color y número de paradas."""
    piezas = (vista.get('diagrama') or {}).get('piezas') or []
    chips = ''.join('<li style="--pc:%s">%s</li>' % (_color_css(p['color']), H._esc(p['nombre'])) for p in piezas[:8])
    n = len(vista.get('paradas') or [])
    return ('<li><a class="recorrido-tarjeta" href="%s"><strong>%s</strong>'
            '<ol class="piezas-mini" aria-hidden="true">%s</ol>'
            '<span class="meta"><span class="nv">%s</span> · %s · %s</span></a></li>'
            % (enlace('recorrido/%s/' % ficha['id']), H._esc(vista['nombre']), chips, ficha['nivel_detalle'],
               H._esc(H._t(T, 'recorrido_paradas_n', n=n)), H._esc(T['estados'][ficha['estado']])))
