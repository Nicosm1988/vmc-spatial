# Exterior Reference

Fuentes públicas para proporción y lectura arquitectónica; no son licencia para copiar imágenes, marca ni assets.

## Hechos corroborados

- Sede corporativa en Dique 3, esquina Macacha Güemes y Juana Manso; proyecto de César Pelli, 160 m de altura y aproximadamente 75.000 m². Fuentes: [CRIBA](https://www.criba.com.ar/en/emblematic-works/7-sede-corporativa-ypf), [LA NACION](https://www.lanacion.com.ar/propiedades/construccion-y-diseno/torre-ypf-como-es-el-edificio-que-construyo-cesar-pelli-y-ahora-esta-en-venta-nid06012021/).
- 36 niveles informados, 33 de oficinas y tres subsuelos; plantas de unos 1.600 m². Fuente: LA NACION.
- Composición de dos prismas yuxtapuestos y girados 45° respecto de la trama: base triangular/proa hacia el río y base cuadrada hacia la ciudad, con remates que se abrazan. Fuente: LA NACION.
- Curtain wall, acero inoxidable en una fachada, jardín de invierno visible entre pisos 26–31 y pérgola verde de acceso. Fuentes: CRIBA y LA NACION.
- La fuente oficial `Tejido Urbano` de GCBA identifica dos features contiguas de la torre: `1841514` / SMP `98-005L-001` con altura `142,6 m` y `1841515` / SMP `98-005L-002` con altura `159,5 m`. El extracto reproducible se conserva en `references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson`; fue reproyectado de EPSG:4326 a EPSG:32721 y mantiene ambos footprints separados.

## Geometría pública y atribución

Fuente: [Tejido Urbano · Gobierno de la Ciudad Autónoma de Buenos Aires](https://data.buenosaires.gob.ar/es/dataset/tejido-urbano), licenciada bajo [CC BY 2.5 Argentina](https://creativecommons.org/licenses/by/2.5/ar/).

> Geometría base de huella y altura derivada de “Tejido Urbano”, DG Antropología Urbana · Subsecretaría de Planeamiento · Ministerio de Infraestructura, Gobierno de la Ciudad Autónoma de Buenos Aires, CC BY 2.5 AR. Recortada, reproyectada, adaptada y extruida por VMC Spatial. Sin respaldo ni aprobación de GCBA.

El dataset completo se descarga sólo a un directorio temporal. El repositorio versiona el extracto mínimo de dos features, su procedimiento reproducible y hashes; no mezcla OSM ni geometría extraída de Google Maps/Earth.

## Control multivista público

El set `references/public/torre-ypf/control4/` contiene nueve previews de
Wikimedia Commons con licencia individual y atribución verificadas en
`ATTRIBUTION.md`. Cubre fachada ciudad, fachada río, dos oblicuas, jardín alto,
base/pérgola y una vista elevada. Es evidencia visual pública para contraste y
camera-match; no se usa como textura, no entra en `public/` ni en el bundle y no
autoriza a inferir dimensiones ocultas desde una sola perspectiva.

La descripción arquitectónica de
[CTBUH](https://www.skyscrapercenter.com/building/id/3358) confirma dos
volúmenes interpenetrados, plantas que presionan hacia afuera con curva suave,
proa triangular hacia el río, volumen cuadrado hacia la ciudad, pieles
diferenciadas y jardín de invierno de seis niveles. Las fotos licenciadas se
usan para contrastar esos rasgos; las únicas cotas geométricas de control
siguen siendo las huellas y alturas GCBA.

## Auditoría LiDAR Dique 3

El recurso oficial
[Dique 3 - Puerto Madero](https://cdn.buenosaires.gob.ar/datosabiertos/datasets/secretaria-de-desarrollo-urbano/edificios-publicos-3d/dique-3-puerto-madero.zip),
CC BY 2.5 AR, fue descargado únicamente a `/tmp` y verificado antes de usarlo.
El ZIP pesa `599.303.385` bytes, tiene SHA-256
`d630f99b2a16ade00d3162566e857b602327ab5e8cee8115e56a94f0b57a4655`
y contiene dos recorridos móviles LAS/CSV del lado oeste del dique. La nube más
cercana termina a `278,5 m` de la huella GCBA de Torre YPF y su altura máxima es
`51,57 m`; por lo tanto el recurso es **NO-GO** para modelar, ajustar o validar
la torre. No se conserva ninguna copia en el repositorio.

## Implicancias de modelado

- Conservar las alturas oficiales separadas `142,6/159,5 m`, 36 bandas visuales, dos volúmenes legibles, proa Este, volumen urbano Oeste y remates opuestos.
- El jardín alto debe leerse como vacío verde de cinco/seis niveles, no como ventanas verdes repetidas.
- El curtain wall es dieléctrico: `metalness = 0`; acero sólo en mullions/malla/paneles.
- El entorno inmediato puede ser conceptual y sin edificios vecinos por pedido del usuario, pero debe conservar acceso, suelo, borde urbano y relación con el agua.
- El cartel actual es una aproximación procedural `DEMO / NO VERIFICADO`. Incorporar el logo oficial requiere archivo y autorización explícita.

## Pendiente de evidencia

Orientación exacta del cartel, curvaturas tridimensionales, modulación de fachada, nivel del piso 16 y geometría del acceso continúan como estimaciones hasta disponer de planos o mediciones autorizadas. Huella y alturas base ya no dependen de estimación: provienen del extracto oficial GCBA citado arriba.

## Historial de métodos cerrados

Los resultados Control3–Control8 son evidencia reproducible de métodos ya
cerrados; no constituyen una instrucción para seguir iterando sus parámetros.

### Resultado de Control 3 local

`VMC_TOWER_GCBA_PBR_CONTROL3_01` extruye las dos huellas oficiales y conserva
sus máximos separados. La revisión WebGL local agregó materiales PBR y una
retícula proyectada en espacio mundo porque el GLB no contiene UV. En toma
lejana balanceada midió 50 calls / 7.284 tris, sin edificios circundantes.

Este resultado **no pasa el gate visual**: la silueta general mejora respecto de
un volumen arbitrario, pero fachada, abrazo entre masas, jardín alto,
coronamiento y relación de materiales siguen por debajo de las referencias
públicas. Se mantiene en `blender/exports/*.working.glb`, opt-in sólo en
desarrollo, y no reemplaza al exterior default ni autoriza publicación.

### Resultado de Control 4

Control 4 probó tres iteraciones clay reproducibles con dos lofts completos
solapados. La tercera conserva `159,5/142,6 m`, cara urbana plana de `39,486 m`,
jardín de seis niveles al `54,477%` del frente y proa DEMO con sagitta
`2/37,6 m`; también pasa integridad topológica. Aun así, las oblicuas muestran
dos placas adosadas, una costura vertical y dos cuñas opacas en lugar del abrazo
real. El método queda congelado en `VMC_TOWER_CONTROL4_CLAY_03`, sin PBR, GLB,
runtime ni aprobación visual.

### Método Control 5 · cerrado

Control 3 continúa como envolvente catastral/proxy y Control 4 como evidencia
de un método descartado. Control 5 cambia la topología, no sus parámetros:

1. construir una sola envolvente exterior manifold desde el sobre GCBA, con cara
   urbana plana, proa convexa y laterales continuos en la misma piel;
2. resolver las dos masas mediante split superior, coronamientos y sistemas de
   fachada, no mediante dos sólidos completos que se atraviesan;
3. sustraer físicamente el jardín de una única cara y conservar jambas, fondo y
   losas interrumpidas;
4. ajustar el cage contra landmarks públicos con similitud 2D puntuable; la
   homografía queda sólo como diagnóstico de cámara;
5. aprobar primero cuatro vistas clay contra el set público, con especial
   atención a interpenetración, presión curva, remates opuestos, jardín y base;
6. exigir silueta y proporciones `>=4/5` antes de construir kits de curtain wall
   con UV/espesor reales;
7. conservar `DEMO / NO VERIFICADO`, las cotas GCBA y un manifiesto separado
   hasta contar con relevamiento o BIM autorizado;
8. no incorporar modelos de 3D Warehouse, Cults, Sketchfab, Google 3D Tiles ni
   otros visores cuya licencia o redistribución WebGL no esté expresamente
   habilitada.

## Cierre métrico Control7/8

Control7 incorporó un preflight que congela datum, cámaras, escalado y máscaras
semánticas para impedir que cada candidato mejore artificialmente su propio fit.
Su última envolvente analítica fue manifold y físicamente coherente, pero falló
el límite `P95 ≤3% / máximo ≤6%` en las cuatro vistas. No se exportó a GLB.

Control8 cambió de método: ajustó simultáneamente una envolvente paramétrica con
un optimizador numérico determinista, priorizando las peores colas, y luego
volvió a medir tres renders Blender reales con el contrato congelado. El mejor
diagnóstico fue I1:

| Vista   |         P95 |       Máximo |
| ------- | ----------: | -----------: |
| Ciudad  | `5,394792%` |  `8,100198%` |
| Río     | `3,664192%` | `10,363487%` |
| Oblicua | `6,288595%` |  `8,530121%` |
| Elevada | `3,992077%` |  `8,752841%` |

El resultado terminal es
`FINAL_ITERATION_FAIL_CLOSE_CONTROL8_REQUIRE_CAD_BIM_SURVEY_NO_STAGE2_PBR_GLB_RUNTIME`.
Las fotografías públicas y las huellas/alturas oficiales alcanzan para una
aproximación conceptual, pero no resuelven las superficies ocultas, cubiertas y
curvaturas necesarias para pasar el gate multivista. Una nueva iteración exige
CAD/BIM con permiso de uso, relevamiento autorizado que cubra la torre o
metadatos de cámara/contornos formalmente recalibrados; no corresponde seguir
deformando la masa ni relajar los umbrales.
