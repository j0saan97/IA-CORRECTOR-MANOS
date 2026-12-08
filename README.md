# Corrector de Manos (PT4 → poker-library.com)

Guarda una captura de PT4 en `Hand_Review/<SPOT>/`, escribe tu duda en la **nota de mano**
de PT4 y la mano aparece en buscar.poker-library.com con imagen, duda y categoría.
Sin nota no se sube: el script espera a que la escribas. Si la nota tiene `LISH`, lo que va
desde `LISH` es la corrección y la mano sube ya revisada. Tras subirla, la captura se mueve a
`Hand_Review/_archivo/<SPOT>/`. La corrección la hace el profesor
en la web (cualquier usuario logueado, botón "Guardar corrección"); la corrección la ve
todo el mundo y la mano pasa a "✓ Revisada". No hay IA.

Documentación completa en [doc/](doc/README.md): arquitectura, requisitos, fases,
documentación técnica e investigación de problemas.

## Instalación rápida
1. Python 3.11+ y Tesseract OCR.
2. `pip install -r requirements.txt`
3. Copiar `.env.example` a `.env` y rellenar.

## Uso
```
python main.py --check                     # comprueba conexiones
python main.py --file RUTA.png --dry-run   # muestra lo que se subiría, sin subir
python main.py --file RUTA.png             # sube (solo si la mano tiene nota)
python main.py                             # modo vigilancia
```
