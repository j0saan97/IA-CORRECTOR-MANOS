# Arquitectura — PT4 → poker-library.com

v3 — 08/12/2026 (sin IA; subida también desde etiquetas de PT4 sin captura; correcciones LISH
posteriores; sube a producción poker-library.com)

Dos formas de subir una mano (las dos activas):

- **Carpetas** (flujo de la sección 3): captura en `Hand_Review/<SPOT>/`; manda la carpeta.
- **Etiquetas de PT4** (sección 3b, Fase 6): etiqueta de spot + nota en PT4, sin captura; la
  imagen la dibuja el script desde el historial; la categoría es la etiqueta.

Reglas comunes: sin nota no se sube; `LISH` separa duda y corrección; las manos jugadas antes
del 22/11/2026 no se suben nunca; un `LISH` añadido o cambiado después de subir se envía solo
(sección 3c).

![Mapa mental de la arquitectura](img/mapa-mental.jpg)

## Objetivo

Guardar una captura de PT4 en la carpeta del spot y que, sin hacer nada más,
la mano aparezca en buscar.poker-library.com con:

- la imagen
- tu duda (nota de mano de PT4)
- la categoría (= carpeta / tag). La carpeta local y la categoría del drag&drop
  tienen que llamarse igual.

**Sin nota no se sube.** Si guardas la captura antes de escribir la nota, la mano queda
pendiente (`sin_nota`) y el watcher vuelve a mirar PT4 cada 30 s; en cuanto la nota
existe, se sube.

La corrección la escribe el profesor en `BUSCADORV2.html` (cualquier usuario logueado →
`comentario.php` guarda `correccion` y marca la mano como `revisada`). La corrección y el
estado los ve cualquiera, aunque no esté logueado. No hay IA.

Salas: de momento solo se valida **PokerStars**. El código ya soporta Winamax y
Yatahay, que se validarán en versiones posteriores.

## 1. Stack y tecnologías

### Local (PC con Windows)

| Pieza | Tecnología |
|-------|------------|
| Lenguaje | Python 3.11+ |
| Vigilancia de carpetas | watchdog (PollingObserver, fiable en Google Drive G:) |
| OCR | Tesseract OCR + pytesseract + Pillow |
| Base de datos PT4 | PostgreSQL (la de PokerTracker 4) vía psycopg2 |
| Estado local | SQLite (`state.db`) → capturas ya procesadas |
| Configuración | `.env` + python-dotenv |
| Subida | requests (POST multipart con token) |

### Servidor (BanaHosting, sin Node)

| Pieza | Tecnología |
|-------|------------|
| Backend | PHP 8 + mysqli (`getDB()` de `db_connect.php`) |
| Base de datos | MySQL (`nofxdyfx_texas_holdem_cash_table`) |
| Endpoints del script | `api_upload.php` (subir mano) y `api_correccion.php` (solo la corrección), los dos con token `X-Api-Token` |
| Frontend existente | `drag-and_dropV4.html` (subida manual), `BUSCADORV2.html` |
| Deploy | GitHub Actions por FTP (`main` → web real, `dev` → pruebas) |

### Herramientas

VSCode, DBeaver (PT4/PostgreSQL), phpMyAdmin (MySQL BanaHosting), GitHub.

## 2. Estructura del proyecto

```
IA-CORRECTOR-MANOS/
├── .env.example              Plantilla de configuración (copiar como .env)
├── .gitignore                Excluye .env, state.db, logs, config_api.php
├── requirements.txt          Dependencias Python (pip install -r)
├── README.md                 Instalación y uso rápido
├── main.py                   Entrada: watcher / --check / --file / --dry-run / --pt4 /
│                             --imagen / --correcciones
├── imagenes_generadas/       PNG dibujados desde el historial (fuera de git)
│
├── doc/                      Esta documentación
│
├── config/
│   └── settings.py           Lee .env, rutas, lista de SPOTS
│
├── core/
│   ├── watcher.py            Vigila Hand_Review/<SPOT>/, espera a que el archivo
│   │                         termine de sincronizar, procesa pendientes al arrancar
│   ├── ocr.py                Saca el nº de mano: 1º del nombre del archivo,
│   │                         2º por OCR del título "PokerStars Hand #XXXX"
│   ├── pt4_connector.py      Busca la mano en PT4 por hand_no: historial, nota, tags
│   ├── note_parser.py        Convierte la nota XML (richtext) de PT4 a texto
│   ├── hh_parser.py          Del historial: modalidad, stake (NL25), posición hero
│   ├── library_uploader.py   POST a api_upload.php (409 = ya subida) y a api_correccion.php
│   ├── state.py              SQLite: tablas processed (carpetas), pt4 (etiquetas) y
│   │                         correcciones (última corrección enviada por mano)
│   ├── pipeline.py           Orquesta UNA mano: process (captura) y process_pt4 (etiqueta);
│   │                         fecha mínima, sin nota → no sube
│   ├── hand_replay.py        Historial → calles, acciones, stacks y bote en BB
│   ├── hand_image.py         Dibuja el PNG de la mano (nº de mano dentro del archivo)
│   ├── pt4_watcher.py        Hilo cada 60 s: etiquetas de PT4 (si PT4_AUTO) y correcciones
│   └── correcciones.py       LISH nuevo/cambiado en manos ya subidas → solo la corrección
│
├── server/
│   └── config_api.example.php  Plantilla del token (config_api.php va solo al servidor)
│   (api_upload.php y api_correccion.php viven en el repo poker_library, junto a upload.php)
│
├── scripts/
│   └── arranque_windows.ps1  Instala/quita la tarea de Windows que arranca el watcher
│
├── tests/
│   ├── test_parsers.py       Tests de OCR-regex, notas XML e historial
│   ├── test_pipeline.py      Tests de la regla "sin nota no se sube" y del re-chequeo
│   ├── test_watcher.py       Tests del watcher (qué es captura, estabilidad, pendientes)
│   ├── test_fase6.py         Subida desde etiquetas, fecha mínima, historial → calles
│   ├── test_replay_cuadra.py Los números cuadran con el resumen del historial (manos reales)
│   ├── test_imagen.py        Imagen: nº de mano, contenido = datos, nada se sale ni se pisa
│   └── test_correcciones.py  Correcciones LISH posteriores
│
└── logs/
    └── pipeline.log          Registro de cada mano procesada / errores
```

## 3. Flujo (pipeline)

1. Juegas, etiquetas la mano en PT4 y escribes la DUDA en la nota de mano.
2. Abres la mano en el replayer de PT4 y haces una captura que INCLUYA el título
   de la ventana (`Playback for PokerStars Hand #262289151822`).
   Truco infalible: nombrar el archivo con el nº de mano (`262289151822.png`).
3. Guardas la captura en `Hand_Review/<SPOT>/`.
4. `watcher.py` detecta el archivo y espera a que termine de escribirse.
5. `ocr.py` obtiene el nº de mano (nombre del archivo > OCR).
6. `pt4_connector.py` consulta PostgreSQL:
   - `cash_hand_summary.hand_no` → `id_hand`, fecha
   - `cash_hand_histories` → historial en texto
   - `notes` (`id_x = id_hand`) → tu duda (XML → texto)
   - `tags` + `lookup_tags` → tags de PT4
7. `hh_parser.py` calcula modalidad, stake y posición.
8. **Si la nota está vacía no se sube**: se guarda `sin_nota` en `state.db` (con el
   `hand_no`) y se avisa una vez. Cada 30 s el watcher vuelve a consultar PT4 para esas
   manos (sin repetir el OCR); cuando aparece la nota, sigue al paso 9.
9. `note_parser.split_note` parte la nota en el primer `LISH`: antes = duda, desde `LISH` =
   corrección. `library_uploader.py` hace POST a `api_upload.php` con la imagen y los campos
   (`duda`, `correccion`, categoría = carpeta).
10. `api_upload.php` valida el token, guarda la imagen en `uploads/`, inserta en `manos_review`
    (como `revisada` si trae corrección) y enlaza la categoría. Si el `hand_id` ya existe (misma
    mano en otra carpeta) responde 409 y solo añade la categoría (y la corrección si faltaba).
10b. La captura se mueve a `Hand_Review/_archivo/<SPOT>/`.
11. La mano aparece en `BUSCADORV2.html` como "⚠ Pendiente". El profesor entra con su
    usuario (cualquiera de `users_hand_review`) y escribe la CORRECCIÓN
    (`comentario.php` → `correccion`, `estado_revision = revisada`). La mano pasa a
    "✓ Revisada" y la corrección se ve para todos. Ver
    [DOCUMENTACION.md](DOCUMENTACION.md#buscador-modal-de-la-mano).

La duda no se puede editar desde la web una vez subida (`comentario.php` solo toca
`correccion`); por eso se espera a que la nota exista antes de subir.

Antes del paso 8, si la mano se jugó antes de `FECHA_MINIMA` (22/11/2026) no se sube: queda
`descartada` y la captura se queda en su carpeta.

## 3b. Flujo desde etiquetas de PT4 (sin captura)

Hilo `pt4_watcher` dentro del modo vigilancia, cada `PT4_POLL_SECONDS` (60 s), con `PT4_AUTO=1`:

1. `pt4_connector.tagged_hands()` lista las parejas mano/etiqueta (etiquetas de spot con
   categoría en la web) jugadas desde `FECHA_MINIMA`.
2. Se saltan las ya hechas (tabla `pt4`) y las manos que pasan por el modo carpetas (manda la carpeta).
3. `pipeline.process_pt4`: datos de PT4, fecha mínima, sin nota → espera (se re-mira cada minuto).
4. `hand_replay.parse` + `hand_image.render` → `imagenes_generadas/<hand_no>.png` con el nº de
   mano dentro del PNG. `hand_image.check_matches` comprueba ese nº justo antes de subir.
5. `api_upload.php` igual que en la sección 3 (categoría = etiqueta; varias etiquetas → 409 y
   se añade la categoría).

## 3c. Corrección añadida después de subir

En el mismo hilo, siempre: `correcciones.sync()` lee de una vez (`pt4_connector.notes_for`) la nota
de todas las manos subidas. Si el `LISH` es nuevo o distinto del último enviado (tabla
`correcciones`), POST a `api_correccion.php`, que sustituye la corrección (manda PT4) y marca la
mano `revisada`. No se toca imagen, duda ni categorías. Borrar el `LISH` en PT4 no cambia la web.

## 4. Seguridad

- `api_upload.php` y `api_correccion.php` solo aceptan peticiones con `X-Api-Token` correcto
  (`hash_equals`); sin token responden 401.
- La base de PT4 se abre siempre en solo lectura.
- La imagen generada lleva su nº de mano dentro; no se sube si no coincide con el `hand_id`.
- El token vive en `.env` (local) y `config_api.php` (servidor). Ninguno va a GitHub.
- Validación de imagen (extensión + `getimagesize` + máx. 15 MB) y consultas
  preparadas (mysqli, igual que el resto de la web).
- Variedad, subtipo y categorías deben existir; `api_upload.php` NO los crea.
- Transacción: si falla el INSERT se borra la imagen subida.
