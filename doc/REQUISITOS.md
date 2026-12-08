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
