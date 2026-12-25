# Guía de trabajo de Neuroteca

*Atlas vivo del sistema nervioso.* Atlas interactivo de neuroanatomía y neurofisiología juntas,
de acceso libre, en https://neuroteca.github.io. Didáctico y esquemático: no es referencia
clínica ni quirúrgica. No asume formación previa: los fundamentos son fichas del propio atlas.

Esta guía es **la única que hay que leer para trabajar**. Si algo no está escrito aquí ni en el
código, no está decidido: se pregunta en el pull request o se abre un issue, no se rellena.

## Cómo está hecho

| Carpeta | Qué contiene |
|---|---|
| `contenido/` | **El atlas, como datos.** `estructuras/<id>.json` (una ficha por estructura), `glosario/<id>.json` (fichas fundacionales: conceptos), `sistemas/<id>.json` (funciones que atraviesan varias estructuras, con su circuito), `recorridos/<id>.json` (casos guiados en formato tren que enlazan fichas y traen ejercicios), `<id>.<idioma>.json` junto a cada ficha (su traducción), `activos/` (modelos 3D, esquemas SVG y sus metadatos), `paginas/` (páginas sueltas como «Acerca de»). |
| `src/` | **La aplicación.** Plantillas, estilos, JavaScript, Three.js vendorizado, las fuentes tipográficas (`fuentes/`, OFL, servidas desde aquí), el mapa de orientación (`piezas/mapa-sagital.json`: siluetas de las regiones N1 en vista lateral, proyectadas desde las mallas de Z-Anatomy por `herramientas/proyectar-mapa.py`, nunca editadas a mano, con un color fijo por región en `estilos/tokens.css`) y las láminas por ficha (`piezas/laminas/<ficha>-<eje>.json`, del mismo script: las partes con ficha de un eje, cada una en un tono del color de su región, en vista lateral, medial, posterior o en corte; se muestran en la ficha dueña y en la de cada parte) y los textos de la interfaz por idioma (`idiomas/<idioma>.json`). Sin gestor de paquetes. |
| `herramientas/` | `construir.py` valida el contenido y genera el sitio; `recorrido.py` es su módulo para el cuarto tipo de ficha (lo valida y lo dibuja) y no se ejecuta solo. `generar-geometria.py` produce el modelo provisional. `proyectar-mapa.py` regenera el mapa de orientación y las láminas a partir de las mallas de `fuentes-3d/` (fuera de git: Z-Anatomy, todo el sistema nervioso central; BodyParts3D queda como alternativa). `exportar-zanatomy.py` saca esas mallas del archivo de Blender de Z-Anatomy, una carpeta por región con un índice de colecciones, y es el único que necesita algo más que la biblioteca estándar (Blender o el módulo `bpy`); no forma parte de la construcción del sitio. |
| `docs/` | **Salida generada.** Es lo que publica GitHub Pages. No se edita a mano; se regenera y se comitea. |
| `archivo/` | Material retirado. No rige. |

```
python3 herramientas/construir.py --validar   # comprueba las fichas sin escribir nada
python3 herramientas/construir.py             # regenera docs/
python3 -m http.server 8765 --directory docs  # sirve el sitio en local
```

### La ficha

Cada ficha es un JSON con `id` (estable, nunca se cambia ni se reutiliza; es la URL), `tipo`
(`estructura` o `fundacional`), `nombre`, `termino_latin`, `sinonimos`, `nivel_detalle` (`N1`
forma general … `N5` circuito; **siempre visible al lector**), `fuentes` (obligatorio), `autoria`,
`estado` (`borrador` o `revisado`), y la prosa en párrafos: `anatomia` y `fisiologia` para
estructuras, `definicion` y `explicacion` para fundacionales. Las estructuras declaran
`divisiones` por **ejes** (una parte puede estar en varios ejes a la vez) y `activos`. Una ficha
puede llevar además `vistazo`, un objeto opcional con alguna de las claves `que_hace`, `si_falla`,
`conexiones` y `neurotransmisores`: una frase corta cada una, con el mismo marcado que la prosa y
**al menos una referencia `[^n]`**, que la cabecera muestra como «De un vistazo». Una clave que la
fuente no sostiene se omite; no se rellena.

Marcado permitido en la prosa: `[[id]]` o `[[id|texto]]` para enlazar al glosario, `**negrita**`,
`*cursiva*`, `[texto](https://…)` para un enlace externo (fuentes abiertas, ORCID), `[texto](/ruta/)` para
otra página del sitio, `` `código` `` y `[^n]` al final de una frase para decir en qué fuente de la ficha (la número *n*) se apoya.
Nada más. **La construcción falla** si un enlace no tiene destino, una referencia apunta a una
fuente que no existe o falta un campo.

Cada fuente es `{obra, edicion, paginas}` y, cuando lo tiene, `doi` o `url`, que el sitio
muestra como enlace. Una fuente abierta (libro de texto libre, terminología oficial, artículo
con DOI) vale tanto como una de pago: lo que importa es que cualquiera pueda ir y comprobar.

Para empezar una ficha sin consultar el esquema, copia `contenido/PLANTILLA-estructura.json`,
`PLANTILLA-fundacional.json`, `PLANTILLA-sistema.json` o `PLANTILLA-recorrido.json`: cada valor explica su campo. Viven fuera
de las carpetas de contenido, así que el generador no las lee.

El esquema completo, con la razón de cada campo, está en
`archivo/atlas-desarrollo/motor/esquema-contenido.md` (v0.3) más la decisión DC-01 de
`archivo/atlas-desarrollo/motor/hitos/v0.1-cerebelo/03-bitacora-construccion.md`, que aquí queda
formalizada: las fichas fundacionales usan `definicion` y `explicacion` en vez de `anatomia` y
`fisiologia`. El generador es la referencia operativa: lo que `construir.py` valida es lo que vale.

### La ficha de sistema

Una función real atraviesa varias estructuras. El tercer tipo, `sistema`, vive en
`contenido/sistemas/<id>.json` y se publica en `/sistema/<id>/`. Lleva los campos comunes más
`funcion` y `circuito` (prosa, con el mismo marcado), `estructuras` (lista ordenada de ids de
estructuras implicadas; cada una muestra a cambio «Sistemas en los que participa») y `esquema`:
`columnas` (cada una con `titulo` y `nodos` `{id, nombre}`) y `flechas` (`{de, a, texto}`). El
generador dibuja el diagrama desde ahí; un nodo cuyo `id` es una ficha se convierte en enlace, y
los demás se marcan como «sin ficha todavía». La prosa de `circuito` es el equivalente textual
del diagrama: tiene que contar lo mismo. La pieza `esquema` (JavaScript) solo añade el resaltado.

### El recorrido

El atlas por fichas responde «qué es»; el **recorrido** enseña «cómo funciona» con un ejemplo
concreto, en el orden en que una persona lo vive, y enlaza las fichas sin convertirlas en
presentación. Es el cuarto tipo, `recorrido`, vive en `contenido/recorridos/<id>.json`, se
publica en `/recorrido/<id>/` y aparece en la portada antes que las regiones. Su esquema está
explicado campo por campo en `contenido/PLANTILLA-recorrido.json`; `herramientas/recorrido.py`
lo valida y lo dibuja. El primero es «Cómo funciona el miedo» (`miedo`), que fija la forma:

- **Orden fijo de la página:** `resumen` → `escena` (una situación concreta, con una pregunta
  que el lector responde *antes* de la explicación) → `fundamentos` (opcional; normalmente los
  tres verbos) → el tren (`diagrama` + `paradas`) → `caso` (opcional) → `si_falla` (opcional) →
  `vuelta` (los mismos momentos de la escena, ahora con nombre: la síntesis) → `ejercicios` →
  fuentes.
- **El tren.** Un diagrama fijo de **piezas** (estructuras, cada una con su color propio y, si la
  tiene, su `ficha`) y **vías** (flechas con el glifo de su verbo). Las **paradas** alternan
  `inicio` → `via` → `estructura` → `via` → … Una parada de estructura ilumina su pieza y muestra
  el chip «Abrir la ficha»; una de vía hace circular un pulso por sus flechas e ilumina solo el
  origen. Cada parada mantiene enfocado lo de la anterior. Con JavaScript se ve una parada por
  pantalla; sin él, todas seguidas con el diagrama arriba.
- **La base.** Cuando varias estructuras actúan sobre una (la amígdala en el miedo), esa es la
  base: primero sola, con sus tarjetas de `estado`; después, cada parada que la modifica declara
  `efecto` (cambia una tarjeta) o `nuevas` (añade), y el generador recompone el estado acumulado
  y marca lo que cambia con la franja bicolor «quien → base».
- **Tres verbos, tres glifos.** `excita` (flecha llena), `inhibe` (barra), `modula` (círculo),
  iguales en todo el sitio; una vía sin verbo lleva punta hueca y no afirma ninguno. Las
  sinapsis de una vía se declaran por línea (`sinapsis: {de, a, verbo, etiqueta}`) y los
  mecanismos finos van en `mecanismo` (nodos y aristas pequeños, dentro de la parada).
- **Lenguaje llano.** Todo mecanismo con doble negación o con más de dos enlaces lleva
  `llano`: la cadena leída hasta el final en términos del resultado («excitar a un freno,
  frena»). Las flechas se etiquetan con verbos; el neurotransmisor va en segundo plano.
- **Regla de omisiones.** Lo que sí participa y no se explica se nombra en `fuera` con su
  porqué (en la parada, en los fundamentos o en `si_falla`). Lo que no participa no se menciona.
- **Ejercicios.** `opcion` (una sola correcta, cada opción con su `porque`) y `abierta` (con una
  respuesta posible). Funcionan sin JavaScript (cada opción se despliega); con él se cuentan
  los aciertos a la primera. Lo que se evalúa es si el razonamiento usa el circuito.
- **Fuentes.** Como en toda ficha: una lista `fuentes` y `[^n]` al final de cada frase, también
  dentro de las paradas, los mecanismos no (son dibujo del texto que los acompaña), las tarjetas
  de estado y los `porque` de los ejercicios. El recorrido no tiene fuentes por parada.
- **Traducción.** La superposición `<id>.<idioma>.json` traduce bloques enteros (`resumen`,
  `escena`, `paradas`, …) con los mismos ids; `diagrama` se traduce por id
  (`piezas: {id: {nombre, rol}}`, `vias: {id: etiqueta}`). Lo estructural (piezas, vías, base,
  coordenadas) vive solo en el español.

### La traducción de una ficha

`contenido/<carpeta>/<id>.<idioma>.json` con `id`, `idioma` y solo los campos que traduce:
`nombre`, `sinonimos`, `anatomia`, `fisiologia`, `definicion`, `explicacion`, `funcion`,
`circuito`, `vistazo` (solo las claves que la ficha tiene), `ejes` (nombre de cada eje de división), `nodos` (nombre de cada nodo del esquema) y, en un recorrido, sus bloques (ver arriba). Cualquier otro campo hace fallar la construcción: `fuentes`, `estado`,
`nivel_detalle` y `divisiones` son una sola verdad y viven en la ficha en español. Un campo
ausente se muestra en español con la insignia «traducción pendiente».

### El activo

`contenido/activos/<id>.json` describe el modelo de una región: `nivel_detalle`, `origen`
(`propio`, `derivado` o `terceros`), `licencia`, `atribucion` (obligatoria si no es propio),
`estado` (`provisional` o `definitivo`), `peso_bytes`, `equivalente_textual`, `modelo` (el `.glb`),
`esquema` (el `.svg` que se ve sin JavaScript), `eje_visor` (qué eje de división pintan las
piezas) y `colores` (un color por `id` de parte; el generador los convierte en variables CSS
`--c-<id>` que usan el SVG y el 3D). Los archivos nombrados tienen que existir.

### Las páginas sueltas

`contenido/paginas/<id>.json` con un bloque por idioma (`titulo`, `descripcion`, `secciones`).
A diferencia de las fichas, una página suelta **debe** estar en todos los idiomas del sitio.
Una página con `menu` (un entero: su orden) aparece en la cabecera de todo el sitio con el
`titulo_corto` de cada idioma; hoy son «Acerca de», «Metodología» y «Cómo citar». En los
párrafos de una página vale el mismo marcado que en las fichas más `[texto](/ruta/)`, que
enlaza a otra página del sitio en el idioma actual (`/metodologia/`, `/estructura/cerebelo/`);
la construcción falla si la ruta no existe.

## Cómo se trabaja

- **Una rama y un pull request por cambio**: un lote de contenido, o un cambio de software. No
  se mezclan en el mismo PR.
- **Max revisa y aprueba cada PR.** Mezclar en `main` publica. Para contenido, aprobar el PR es
  la **verificación** (antes llamada compuerta V): solo entonces una ficha pasa a `revisado`.
- **Los issues son el backlog.** Toda idea, defecto o duda va a un issue, no a un documento.
- **El historial de git es la bitácora.** Los mensajes de commit y las descripciones de PR
  explican el porqué; no hay diario de sesiones.
- **Las versiones se etiquetan** (`v0.1`, `v0.2`…) cuando se cierra un conjunto de PRs que vale
  la pena citar. Cada etiqueta se deposita en Zenodo y recibe DOI.
- La plantilla de PR (`.github/pull_request_template.md`) lleva la lista de revisión.

## Reglas que no cambian

1. **Ninguna afirmación sin fuente localizable** (obra, edición y página, o DOI, o sección de un
   libro abierto). **Un agente no es una fuente**; «es sabido que» tampoco.
2. **`revisado` lo pone Max**, nunca el agente. Hasta entonces la ficha dice `borrador` y el
   sitio lo muestra.
3. **El nivel de detalle se declara y se muestra.** Un `N1` correcto no tiene núcleos dentro.
4. **Todo término técnico enlaza al glosario** en su primer uso. Se explica por enlace, no con
   paréntesis. Nada se explica en línea si no cabe en media frase.
5. **El contenido vive como datos**, fuera del código. Una ficha se edita sin tocar la
   aplicación; la aplicación se reescribe sin tocar una ficha.
6. **Cada página funciona sin JavaScript** y se puede abrir por su URL directa. El 3D es una
   mejora encima, nunca un requisito. Si una pieza falla, el resto sigue.
7. **Sin dependencias que caduquen**: nada de gestor de paquetes ni CDN para lo esencial.
8. **Móvil, teclado, contraste AA, `prefers-reduced-motion`, equivalente textual de todo lo
   visual.** Sin analítica ni rastreo. La única excepción es el **modo prueba** para las
   pruebas con alumnos: se enciende solo con `?prueba=1`, anota en el propio navegador qué
   rutas del sitio abre el lector y cuántos segundos pasa en cada una, no envía nada a ningún
   sitio (el lector copia el registro y lo pega en el formulario) y «Terminar y borrar» lo
   elimina. La página «Acerca de» lo explica al lector.
9. **Todo activo visual declara origen, licencia, nivel y estado** (`provisional` o
   `definitivo`), y el lector lo ve. Al repositorio entra solo el export optimizado.
10. **Idiomas.** El español es el archivo canónico de cada ficha. Cada idioma adicional es una
    superposición (`<id>.en.json`) que traduce los campos que quiera; lo que falte se muestra
    en español marcado como sin traducir. Las URL en español no cambian; cada idioma añade su
    prefijo (`/en/…`). Los textos de la interfaz viven en `src/idiomas/`; añadir un idioma es
    añadir un archivo ahí y los bloques correspondientes en `contenido/paginas/`.
11. **Código en inglés, todo lo demás en español**: interfaz, contenido, commits, documentación.

## Qué revisa Max en un PR de contenido

- [ ] Cada afirmación tiene fuente citada y localizable; las páginas o secciones citadas dicen
      lo que la ficha dice.
- [ ] El texto es correcto **al nivel de detalle declarado**, no «a la perfección».
- [ ] Lo establecido y lo discutido están diferenciados donde aplica.
- [ ] Ningún término técnico sin enlace al glosario; ninguna explicación en línea larga.
- [ ] Registro claro y directo, para alguien que está aprendiendo. Latín en la primera mención.
- [ ] Activos nuevos: origen, licencia y atribución registrados; peso medido.
- [ ] `python3 herramientas/construir.py --validar` pasa y `docs/` está regenerado.

## Para agentes

Lee `AGENTS.md` y esta guía; no hace falta nada más para empezar. No hay reporte de orientación
ni ritual de cierre: el PR es el reporte. Si cambias cómo se trabaja, cambia esta guía en el
mismo PR. Si encuentras una contradicción entre esta guía y el código, repórtala en el PR en vez
de resolverla en silencio. `_referencia/` es privado y nunca entra a git.

## Licencias y cita

Código `MIT` (`LICENSE`). Contenido, modelos y diagramas `CC BY-SA 4.0` (`LICENSE-CONTENIDO`),
salvo los activos derivados de terceros, que llevan su propia licencia en sus metadatos. Cómo
citar el proyecto: `CITATION.cff` y la página `/citar/`. Los metadatos que Zenodo lee al depositar
cada etiqueta están en `.zenodo.json`; las tres cosas se actualizan juntas en cada versión
(`version` y `date-released` en `CITATION.cff`; el DOI, cuando exista, en los tres sitios).
Cómo se trabaja, contado para el lector: página `/metodologia/`.
