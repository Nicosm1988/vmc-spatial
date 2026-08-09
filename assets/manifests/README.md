# Asset manifests

Cada asset importado debe tener un manifiesto JSON validable antes de pasar a
`public/assets/approved/`. El manifiesto registra procedencia, licencia,
sensibilidad, autorización de distribución, hash y presupuesto técnico.

`asset-manifest.schema.json` define el mínimo obligatorio. Un estado `pending`
o `restricted` bloquea la promoción a runtime aunque el GLB sea técnicamente
válido.
