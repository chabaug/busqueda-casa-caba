# Búsqueda Casa CABA

Buscador privado de Casas y PH en venta en Capital Federal (USD 150.000–230.000), armado a partir de un relevamiento combinado de MercadoLibre, ZonaProp y ArgenProp.

Sitio estático, sin backend. Vistos y guardados se persisten en `localStorage` del navegador (por dispositivo).

## Actualizar los datos

Este `index.html` se regenera desde una sesión de Claude Code que scrapea los tres portales y arma el archivo final. Para traer una versión nueva, pedile a Claude que actualice `busqueda_caba` y suba el `index.html` resultante a este repo.

## Publicar / actualizar GitHub Pages

```bash
git add index.html
git commit -m "Actualizar datos"
git push
```

GitHub Pages sirve automáticamente desde `main`.

## Datos y herramientas

- `data/registros.json`: un registro por aviso de portal (fuente de verdad).
- `data/dadas_de_baja.json`: avisos archivados (dados de baja, sin verificar o excluidos por descripción).
- `data/duplicados_por_foto.json`: pares de avisos que son la misma propiedad según la comparación de fotos.
- `python tools/generar.py` regenera `index.html` (unifica repetidos y reescribe las estadísticas).
