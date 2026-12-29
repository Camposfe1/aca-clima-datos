# aca-clima-datos

Pronóstico municipal del Servicio Meteorológico Nacional (SMN-CONAGUA), reducido a un archivo
pequeño por estado para la app ACA Vademécum.

- Fuente: https://smn.conagua.gob.mx/es/web-service-api (métodos 1 y 3)
- Se actualiza cada 3 horas con GitHub Actions y se publica en GitHub Pages.
- Archivos: `indice.json` y `estado_NN.json` (NN = clave INEGI del estado).

Claves cortas — día: `n` núm. de día, `f` fecha local, `tx`/`tn` temp. máx/mín (°C), `c` cielo,
`pp` prob. de lluvia (%), `p` lluvia (l/m²), `v` viento (km/h), `d` dirección, `cn` nubes (%).
Hora: `n` núm. de hora, `h` fecha-hora local, `t` temp., `hr` humedad relativa (%), `pr` punto de
rocío, `pp`, `p`, `v`, `rf` ráfaga (km/h), `d`.

Datos públicos del SMN. Citar la fuente: Servicio Meteorológico Nacional (CONAGUA).
