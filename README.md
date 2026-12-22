# Laquelana

Web de laquelana.es. La beta está en `beta/`.

## Cambiar lanas, marcas o tiendas

Los datos viven en el Google Sheet «Laquelana · Datos». No hace falta tocar nada aquí: cada madrugada se leen las pestañas publicadas y, si hay cambios, se actualiza `beta/datos.js`.

Para no esperar: **Actions → Actualizar datos desde Google Sheets → Run workflow**.

Si el Sheet tiene un error, la web no cambia y el fallo aparece en Actions con la fila que hay que corregir.

- `tools/fuentes.json`: enlaces CSV de las tres pestañas publicadas.
- `tools/actualizar_datos.py`: comprueba los datos y genera `beta/datos.js`. No edites `datos.js` a mano.

GitHub desactiva las actualizaciones programadas si el repositorio pasa 60 días sin cambios. Se reactivan en Actions.
