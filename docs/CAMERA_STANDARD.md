# Camera Standard

- Exterior de presentación: FOV 35–42°.
- Floor specimen: FOV 28–36°, órbita acotada y verticales controladas.
- Interior cinematográfico: FOV 32–42°, altura humana 1,55–1,75 m relativa a la cota del piso.
- Exploración: puede ampliar FOV, pero nunca atravesar geometría de forma guiada.
- Editor: claridad funcional y pose reproducible.

Un solo owner puede escribir posición, target y FOV en cada instante. `CameraDirector` arbitra vuelo guiado, tween manual, input, auto-orbit y controles. GSAP puede conducir progreso/estado; no debe competir con otro `useFrame`. Reduced motion desactiva auto-orbit y aplica poses finales sin recorrido.
