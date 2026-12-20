# Dependencias y licencias

## Dependencia PySide6-Pdf (ETAPA 8: visor electrónico)

La ETAPA 8 incorpora un visor de PDF para esquemas y documentos técnicos.
El visor **no** usa navegador web ni bibliotecas adicionales de rendimiento
pesado: renderiza páginas PDF con `QPdfDocument` (módulo `PySide6.QtPdf`).

### Versión

| Paquete | Versión | Motivo |
|---|---|---|
| PySide6-Pdf | 6.12.1.140 | Provee `PySide6.QtPdf` (QPdfDocument, QPdfView) requerido por la ETAPA 8. Es el cuarto de QtPdf de PySide6 6.12.1, la misma versión que PySide6-Essentials y PySide6_Addons del entorno. |

> Nota: desde PySide6 6.12 los módulos QtPdf y QtPdfWidgets no se incluyen
> en `PySide6_Essentials`; se instalan en el paquete opcional `PySide6-Pdf`.
> `QPdfView` (widget listo para usar) vive en `PySide6.QtPdfWidgets`, que
> también forma parte de `PySide6-Pdf`.

### Verificación

```bash
.venv/bin/python -c "from PySide6.QtPdf import QPdfDocument; from PySide6.QtPdfWidgets import QPdfView; print('PDF OK')"
```

Si este comando no imprime `PDF OK`, el entorno no tiene QtPdf. En ese caso
**no se simula ni se reemplaza el PDF** por datos ficticios: la funcionalidad
de lectura PDF queda disponible solo cuando la dependencia esté instalada y
el visor informa el error explícito de carga. Si se pierde la dependencia
en el futuro, la ETAPA 8 no debería continuar con un reemplazo no verificado.

### Por qué se instala y por qué no PySide6 completo

- **No se instala PySide6 completo (metapaquete)**: arrastraría QtWebEngine
  (peso mayor, dependencias de navegador) y no se usa ningún motor web en
  esta aplicación. El paquete `PySide6-Pdf` es mínimo y solo aporta QtPdf.
- **No se usa PyQt6**: el proyecto ya depende de PySide6; mezclar bindings
  del mismo toolkit provoca conflicto de versiones de Qt.
- **No se usa PyMuPDF (fuente)** para renderizar PDF: el visor necesita
  geometría 2D propia y rasterización vía Qt, que es lo que aporta QtPdf;
  PyMuPDF añadiría una dependencia binaria de terceros no necesaria.

### Licencias

- **PySide6** (y por lo tanto `PySide6-Pdf`, basado en Qt) se distribuye bajo
  **LGPL v3 / GPL v3** (además de excepciones de red en algunos módulos).
  El proyecto `openmobile-suite` es **GPL-3.0-only**, por lo que es
  compatible: el uso de librerías LGPL en una aplicación GPL es admisible,
  manteniendo la licencia del proyecto y respetando los términos LGPL
  (proveer el código de la aplicación y las condiciones de reedición).
- `PySide6-Pdf==6.12.1.140` está declarado en `requirements.txt` junto con
  `PySide6-Essentials`, `PySide6-Addons` y `pyudev`. No se modifica
  PySide6-Essentials ni PySide6_Addons (6.12.1) para evitar cambios no
  relacionados.

### Compatibilidad con Qt

- `QPdfDocument` de `PySide6.QtPdf` (método de instancia `load(path)`,
  `pageCount()`, `render(page, QSize)`, `status()`, `error()`).
- `QPdfView` de `PySide6.QtPdfWidgets` para la vista lista para usar, cuando
  se necesite un visor estándar. El visor propio de la ETAPA 8 utiliza
  `QPdfDocument` para renderizar páginas y un canvas propio (zoom, pan,
  marcadores), no depende de `QPdfView`.