# Requisitos

## Requisitos funcionales

| ID | Requisito | Estado |
|----|-----------|--------|
| RF-01 | Detectar capturas nuevas en `Hand_Review/<SPOT>/` sin intervención del usuario | Hecho (`python main.py`; arranque con Windows pendiente) |
| RF-02 | Obtener el nº de mano del nombre del archivo o, si no, por OCR del título del replayer | Hecho |
| RF-03 | Soportar PokerStars (v1). Winamax y Yatahay ya están en el código, pero se validarán en versiones posteriores | Hecho (PokerStars por validar con mano real) |
| RF-04 | Leer de PT4 el historial, la nota de mano (duda) y los tags | Hecho |
| RF-05 | Calcular modalidad, stake, subtipo (ZOOM / 6Max / 9max, CON/SIN ANTE) y posición del hero | Hecho |
| RF-06 | La categoría de la web es la carpeta del spot | Hecho |
| RF-07 | ~~Pre-análisis con IA local~~ → Sin nota en PT4 la mano no se sube; se vuelve a consultar PT4 cada 30 s y se sube en cuanto hay nota | Hecho (08/12/2026; la IA se quitó: corrige el profesor en la web) |
| RF-08 | Subir la mano a poker-library.com (imagen + campos) con token | Hecho |
| RF-09 | No subir dos veces la misma mano (estado local + `hand_id` UNIQUE / 409) | Hecho |
| RF-10 | ~~Mostrar `analisis_ia` en el modal del buscador~~ | Descartado: el análisis lo pega el usuario a mano |
| RF-11 | Modo `--dry-run` que procesa sin subir y `--check` que valida conexiones | Hecho |
| RF-12 | Registrar cada mano procesada y los errores en `logs/pipeline.log` | Hecho |
| RF-21 | Corrección (`LISH`) añadida o cambiada en PT4 en una mano ya subida → se envía solo la corrección (`api_correccion.php`), sustituye la de la web (manda PT4) y la mano queda Revisada; no se vuelve a subir la mano | Hecho (08/12/2026) |
| RF-20 | Premisa: las manos jugadas antes del 22/11/2026 (inicio con el coach) no se suben nunca, en ningún modo (`FECHA_MINIMA`) | Hecho (rama Fase 6) |

### Objetivo final: subida automática desde PT4, sin capturas (Fase 6)

| ID | Requisito | Estado |
|----|-----------|--------|
| RF-13 | Leer de la base de PT4, cada minuto, las manos con una etiqueta de spot (`tags` + `lookup_tags`, mismo nombre que la categoría) y subirlas sin que el usuario guarde nada en local | Hecho en rama (`core/pt4_watcher.py`, `PT4_AUTO=1`) |
| RF-14 | La categoría la dan las etiquetas de PT4: una mano con varias etiquetas = una mano en la web con varias categorías | Hecho en rama |
| RF-15 | Mismas reglas que ahora: sin nota no se sube (se espera); `LISH` separa duda y corrección | Hecho en rama |
| RF-16 | No subir el histórico: se suben solo las manos jugadas desde `FECHA_MINIMA` (22/11/2026, ver RF-20). Sustituye a la "foto inicial" | Hecho en rama |
| RF-17 | Imagen de la mano sin captura: el script genera un PNG a partir del historial (mesa, posiciones, stacks, cartas con color de palo y acciones por calle) — opción A | Hecho en rama (`core/hand_image.py`) |
| RF-18 | Etiqueta de PT4 sin categoría en la web → aviso en el log y no se sube con esa categoría | Hecho en rama |
| RF-19 | El modo carpetas sigue funcionando a la vez: las manos que pasan por carpetas no se suben desde PT4 (manda la carpeta) y el 409 evita duplicados | Hecho en rama |

## Requisitos no funcionales

- **Privacidad:** no hay IA; las manos solo salen del PC hacia poker-library.com.
- **Tiempo real:** la nota se lee de la base de PT4 en el momento de procesar y, si falta, se vuelve a leer cada 30 s.
- **Seguridad:** token fuera de git (`.env` y `config_api.php`); ver [ARQUITECTURA.md](ARQUITECTURA.md#4-seguridad).
- **Fiabilidad:** el watcher debe esperar a que el archivo termine de sincronizar (Google Drive) y procesar pendientes al arrancar.
- **Compatibilidad web:** los valores enviados deben coincidir con los de la web (posiciones, stakes, subtipos, categorías por id).

## Requisitos de software

| Software | Versión instalada | Notas |
|----------|-------------------|-------|
| Python | 3.14.2 | Mínimo 3.11 |
| Tesseract OCR | 5.5.3 | Instalador UB-Mannheim |
| PokerTracker 4 | — | PostgreSQL local |

Dependencias Python en [../requirements.txt](../requirements.txt) (se queda en la raíz porque
`pip install -r requirements.txt` lo busca ahí):
`watchdog`, `pytesseract`, `Pillow`, `psycopg2-binary`, `requests`, `python-dotenv`, `pytest`.
