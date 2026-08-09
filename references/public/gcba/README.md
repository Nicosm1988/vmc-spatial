# GCBA Tejido Urbano · extracto torre

Este directorio conserva únicamente dos entidades del dataset oficial
[`Tejido Urbano`](https://data.buenosaires.gob.ar/es/dataset/tejido-urbano),
IDs `1841514` y `1841515`. El ZIP completo no se versiona y debe descargarse a
un directorio temporal.

Fuente: DG Antropología Urbana · Subsecretaría de Planeamiento · Ministerio de
Infraestructura, Gobierno de la Ciudad Autónoma de Buenos Aires. Licencia
[`CC BY 2.5 AR`](https://creativecommons.org/licenses/by/2.5/ar/).

Cambios de VMC Spatial: selección de dos entidades, reproyección de EPSG:4326 a
EPSG:32721 y redondeo de coordenadas proyectadas a seis decimales. La posterior
extrusión y lectura de coronas/jardín se mantiene `DEMO / NO VERIFICADO`. Este
uso no implica respaldo ni aprobación de GCBA.

Regeneración desde un ZIP temporal verificado:

```bash
python3 tools/extract-gcba-tower-footprints.py /tmp/ruta/tejido.zip
```

SHA-256 esperado del recurso ZIP: `236b942949f38be196af2d48c8e8c2666504238e8135b74a8f4f0a89d92acbd2`.

SHA-256 del extracto EPSG:32721 versionado: `4cde999474319fd7bd1efddaf76c1a8abe3adb52b2bd20b822ac98657b9ae80a`.

## Recurso LiDAR descartado

El ZIP oficial `Edificios Públicos en 3D / Dique 3 - Puerto Madero` fue
auditado temporalmente y **no cubre Torre YPF**. Su nube más cercana termina a
`278,5 m` de estas huellas y alcanza sólo `51,57 m`; corresponde al frente
oeste sobre Alicia Moreau de Justo. No se versiona ni debe usarse como control
de silueta o fachada. URL y hashes de auditoría quedan documentados en
`docs/EXTERIOR_REFERENCE.md`.
