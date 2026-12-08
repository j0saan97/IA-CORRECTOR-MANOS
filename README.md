# Corrector de Manos (PT4 → poker-library.com)

Guarda una captura de PT4 en `Hand_Review/<SPOT>/`, escribe tu duda en la **nota de mano**
de PT4 y la mano aparece en buscar.poker-library.com con imagen, duda y categoría.
Sin nota no se sube: el script espera a que la escribas. Si la nota tiene `LISH`, lo que va
desde `LISH` es la corrección y la mano sube ya revisada. Tras subirla, la captura se mueve a
`Hand_Review/_archivo/<SPOT>/`. La corrección la hace el profesor
en la web (cualquier usuario logueado, botón "Guardar corrección"); la corrección la ve
todo el mundo y la mano pasa a "✓ Revisada". No hay IA.
Las manos jugadas antes del 22/11/2026 (inicio con el coach) no se suben nunca.

**Modo PT4 (Fase 6, activo desde el 08/12/2026):** sin captura. Basta con etiquetar la mano en
PT4 con un spot y escribir la nota; el script la lee de la base de PT4, dibuja un PNG con la mano
a partir del historial y la sube. Se activa con `PT4_AUTO=1` en `.env`.
Si después añades o cambias el `LISH` de una mano ya subida, el script envía solo la corrección
(manda PT4). Se sube a producción (poker-library.com). Qué se sube y qué no:
[DOCUMENTACION.md](doc/DOCUMENTACION.md#qué-se-sube-y-qué-no-modo-pt4).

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
python main.py --pt4 --dry-run             # qué subiría desde las etiquetas de PT4 (sin subir)
python main.py --imagen 262935585815       # dibuja una mano en imagenes_generadas/
python main.py --correcciones --dry-run    # correcciones LISH nuevas de manos ya subidas
```
