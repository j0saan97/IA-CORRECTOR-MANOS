# Fases de implantación

| Fase | Estado |
|------|--------|
| 0 — Preparación | Completada |
| 1 — Lectura local sin subir | Completada |
| 2 — Servidor | Completada (en dev) |
| 3 — Subida real de una mano | Completada |
| 4 — ~~Apuntes + IA~~ → Solo manos con nota | Completada (08/12/2026: IA eliminada) |
| 5 — Automático | Completada (08/12/2026: sube a producción) |
| 6 — Subida desde PT4 sin capturas (objetivo final) | Completada (08/12/2026: activada y en `main`) |

## Pendientes fuera de fase

- [ ] **SEGURIDAD (repo poker_library):** `poker-library-buscar/db_connect.php` está en GitHub
  con la contraseña de MySQL en texto plano (desde el commit `b7dd01e`; el `.gitignore` solo
  excluye el de la raíz). Hacer:
  1. Cambiar la contraseña del usuario MySQL en cPanel (y actualizar `db_connect.php` en el servidor).
  2. `git rm --cached poker-library-buscar/db_connect.php` y añadir `**/db_connect.php` al `.gitignore`.
- [x] URLs de PRODUCCIÓN confirmadas (08/12/2026) en [DOCUMENTACION.md](DOCUMENTACION.md#entornos-web-repo-poker_library).
- [x] Buscador (08/12/2026): estado Pendiente/Revisada real, corrección visible sin login,
  cualquier usuario puede corregir, contexto encima de la imagen y texto más grande en
  ordenador. Ver [DOCUMENTACION.md](DOCUMENTACION.md#buscador-modal-de-la-mano).
- [x] Nota PT4 con `LISH` → corrección (sube ya como Revisada); captura movida a `_archivo/<SPOT>/`
  tras subir; misma mano en varias carpetas → una mano con varias categorías (08/12/2026).
- [x] Probado con mano real con `LISH` (262873246393 → id 45, revisada, 08/12/2026).
- [ ] Probar una mano guardada en dos carpetas.
- [ ] **Añadir las categorías que faltan.** Revisar qué spots usas y no existen aún. Ojo: en PT4
  todavía no existen las etiquetas `4BetPots` ni `MultiwayPots` (sí en la web); hay que crearlas
  en PT4 con el mismo nombre para la Fase 6. Etiquetas de PT4 que existen y no son spots (sin uso):
  Deeprun, Fish, Maniac, PlayedBadly, PlayedWell, Regular, Shark, Tilt.
- [x] Borrar manos desde el modal, solo el dueño `y0saan`, con confirmación SI/NO (`borrar_mano.php`).
  Ver [DOCUMENTACION.md](DOCUMENTACION.md#borrar-manos-solo-el-dueño).
- [ ] (Opcional) Entorno localhost con XAMPP: copia de la BD o Remote MySQL de cPanel.

## Fase 0 — Preparación

- [x] Instalar Python 3.11+ (3.14.2) y Tesseract OCR (5.5.3). (Ollama ya no hace falta.)
- [x] Copiar `.env.example` → `.env` y rellenar.
- [x] `pip install -r requirements.txt`
- [x] Verificar los puntos de [INVESTIGACION.md](INVESTIGACION.md#verificaciones-en-el-equipo).

Comprobado 16/11/2026.

## Fase 1 — Lectura local sin subir (validar datos)

- [x] `python main.py --check` → todo en `[OK]`.
  Carpetas de momento en local: `C:/Users/Administrador/Desktop/Hand_Review/<SPOT>/`.
  Para pasar a Drive basta cambiar `HAND_REVIEW_DIR` en `.env` a `G:/Mi unidad/Hand_Review`.
- [x] Guardar una captura en `Hand_Review/<SPOT>/`.
  Captura real de Winamax en ErrorGrave: nº de mano leído por OCR del título
  `Playback for Winamax Hand #23194209000298` (con dos ventanas lado a lado).
- [x] `python main.py --file RUTA.png --dry-run` (por nombre de archivo y por OCR del título).
- [x] Revisar en consola con una captura real: hand_id, stake, posición, duda e historial
  correctos (Winamax NL20, SB, duda "BET FOLD RIVER", 16/11/2026).

Código hecho: `config/settings.py`, `core/ocr.py`, `note_parser.py`, `hh_parser.py`,
`pt4_connector.py`, `state.py`, `pipeline.py`, `main.py` y tests (12 en verde).

## Fase 2 — Servidor

- [x] Migración en phpMyAdmin (categorías 10, 11 y 12 creadas). SQL en
  [DOCUMENTACION.md](DOCUMENTACION.md#migración-mysql).
- [x] `api_upload.php` en el repo poker_library (misma carpeta que `upload.php`).
  Rama dev de poker_library: `api_upload.php` + NL20 + categorías 10-12 en
  `BUSCADORV2.html` y `drag-and_dropV4.html` + `config_api.php` excluido de git y FTP.
  Push a dev y a main (commit `efe3919`).
- [x] `config_api.php` subido por cPanel (16/11/2026). En dev `--check` da "token válido".
  - [ ] Confirmar que también está en la carpeta de producción antes de cambiar
    `API_UPLOAD_URL` a la web real.
- [x] Token generado y puesto igual en `server/config_api.php` (local, ignorado por git) y en `.env`.
  `API_UPLOAD_URL` apunta de momento a `dev.poker-library.com`.

## Fase 3 — Subida real de una mano

Código hecho: `core/library_uploader.py` (POST + check del token en `--check`),
subtipo desde el historial (ZOOM / 6Max / 9max, CON/SIN ANTE), categoría por spot.

- [x] `python main.py --file RUTA` (sin `--dry-run`): mano Winamax 23194209000298
  (55 en SB, NL20, ErrorGrave) → id 42 en dev.
- [x] Comprobar en `BUSCADORV2.html`: campos, imagen, duda y categoría correctos.
- [x] Repetir la misma → "ya estaba en la biblioteca (id 42)" (409).
- [x] `narracionMano` ya no se envía (ver [INVESTIGACION.md](INVESTIGACION.md#narracionmano)).
- [ ] Limpiar la mano de prueba en phpMyAdmin (dev), subida antes del cambio:
  `UPDATE manos_review SET narracionMano = NULL WHERE id = 42;`

## Fase 4 — Solo manos con nota (antes "Apuntes + IA")

Cambio de enfoque el 08/12/2026: las manos las corrige el profesor en la web, sin IA.

- [x] Eliminados `core/ai_analyzer.py`, `core/hh_summary.py` (+ test), `knowledge_base/`,
  las variables de Ollama y su comprobación en `--check`. Ya no se crea `<SPOT>/<hand_id>.txt`.
- [x] Sin nota en PT4 no se sube: estado `sin_nota` en `state.db`, aviso una vez, y el watcher
  re-consulta PT4 cada 30 s con el `hand_no` guardado (sin OCR). Tests en `tests/test_pipeline.py`.
- [x] Revisado en poker_library: el profesor (cualquier usuario logueado) escribe la corrección en
  `BUSCADORV2.html` → `comentario.php` (`correccion`, `estado_revision = revisada`).
  La `duda` no se edita desde la web.
- [ ] Probar con una mano real: captura sin nota → aviso; escribir la nota (y cerrar la
  ventana de notas) → se sube en menos de 30 s.
- [ ] (Opcional) Quitar `OLLAMA_*` del `.env` local (ya no se leen) y desinstalar Ollama.

## Fase 5 — Automático

- [x] `core/watcher.py` y `python main.py` (modo vigilancia): detecta capturas nuevas
  (sondeo cada 5 s), espera a que terminen de escribirse, procesa pendientes al arrancar,
  no repite (`state.db`) y registra errores en log. Tests en `tests/test_watcher.py`.
  Probado 22/11/2026: captura nueva detectada en 3 s (dry-run) y mano PokerStars
  262442102849 (AQ, UTG, NL25, ErrorGrave) subida sola → id 43 en dev.
- [x] Arranque con Windows: tarea `IA-Corrector-Manos` (`scripts/arranque_windows.ps1`),
  `pythonw.exe` sin ventana al iniciar sesión. Instalada y en marcha 22/11/2026.
- [x] Producción comprobada (08/12/2026): `https://poker-library.com/api_upload.php` existe, tiene
  `config_api.php` y el token del `.env` es válido (`check()` sin subir nada). Las imágenes subidas
  se ven igual desde poker-library.com, buscar y dev (misma BD, `uploads/` accesible en los tres).
- [x] Pasado a producción (08/12/2026): `API_UPLOAD_URL=https://poker-library.com/api_upload.php`
  en `.env`, tarea reiniciada y `--check` en `[OK]`.
- [ ] Opcional: `HAND_REVIEW_DIR` → `G:/Mi unidad/Hand_Review` (Google Drive).

## Fase 6 — Subida desde PT4 sin capturas (objetivo final)

Objetivo: etiquetar la mano en PT4 y escribir la nota (duda y, si la hay, `LISH` + corrección);
el script la detecta en la base de PT4 y la sube sola. Sin guardar capturas en local.
Requisitos RF-13 a RF-19 en [REQUISITOS.md](REQUISITOS.md).

Datos de PT4 comprobados (08/12/2026, solo lectura):

- La tabla `tags` tiene `id_x` (= `id_hand`), `enum_type`, `flg_tournament`, `id_tag`, `flg_auto`.
  **No guarda la fecha en que se etiqueta** → hace falta la "foto inicial" (RF-16).
- Manos etiquetadas ahora: Review 248 (168 con nota), vsRECRE 16, ManosTopValue 15, 3BetPots 7,
  DudaSize 7, ErrorGrave 4, OOP 3, BlindWar 0. Sin la foto inicial se subirían todas de golpe.

Cómo se implementaría:

1. `pt4_connector.tagged_hands()`: consulta `tags` + `lookup_tags` + `cash_hand_summary` filtrando
   por los nombres de spot; devuelve `hand_no`, etiquetas y nota. Solo lectura, como ahora.
2. `core/pt4_watcher.py`: cada 60 s compara con `state.db` (tabla nueva `pt4_seen(hand_no, tag)`) y
   procesa las parejas mano/etiqueta nuevas. Arranca con la tarea de Windows de siempre.
3. Foto inicial: la primera vez marca como vistas todas las parejas que ya existen (no se suben).
   Opción `PT4_DESDE=AAAA-MM-DD` en `.env` para subir también las jugadas desde esa fecha.
4. Reglas iguales que ahora: sin nota → espera; `LISH` → corrección y `revisada`; varias etiquetas
   → una mano con varias categorías (el servidor ya lo hace con el 409).
5. Imagen (decidir):
   - **A) Imagen generada por el script (recomendada):** PNG con Pillow a partir del historial
     (mesa, posiciones, stacks en BB, cartas con colores de palo, acciones por calle). No cambia
     la web. Se recupera la lógica de `hh_summary.py` del historial de git.
   - **B) Sin imagen:** la web acepta manos sin foto y el modal pinta el historial en texto.
     Cambia `api_upload.php`, `get_hands.php` y el buscador.
   - **C) Captura automática del replayer de PT4:** frágil (ventanas, resolución). Descartada.
   - En A y B: si existe captura en `Hand_Review/<SPOT>/` para esa mano, se usa la captura.
6. Convivencia: el modo carpetas sigue activo; si la misma mano llega por los dos lados, el 409
   evita duplicarla.

Decisiones (08/12/2026): **imagen A** (generada); en lugar de la foto inicial, **premisa de fecha:
no se sube ninguna mano jugada antes del 22/11/2026** (inicio con el coach), en los dos modos.
La web no cambia.

Tareas:

- [x] Rama `fase6-subida-pt4-imagen-generada`.
- [x] `FECHA_MINIMA` (22/11/2026) en los dos modos: estado `descartada`, no se reintenta.
- [x] `pt4_connector.tagged_hands()` + tabla `pt4(hand_no, tag, status)` en `state.db`.
- [x] Generador de imagen: `core/hand_replay.py` (historial → calles en BB) y
  `core/hand_image.py` (PNG con Pillow). Probado con las 48 manos reales con nota: ninguna falla.
- [x] `core/pt4_watcher.py` (hilo dentro del modo vigilancia si `PT4_AUTO=1`), `--pt4`,
  `--pt4 --dry-run` e `--imagen HAND_NO`. Tests en `tests/test_fase6.py` (38 en verde en total).
- [x] Dry-run real (08/12/2026): 112 parejas mano/etiqueta desde el 22/11; unas 48 manos con nota
  se subirían al activarlo (la mayoría con `Review` + otra etiqueta).
- [x] `tests/test_replay_cuadra.py`: los números de cada mano (stacks, bote = `Total pot`,
  ganado + rake, all-in, board, cartas, nº de acciones por calle) cuadran con el resumen del
  propio historial. Corre sobre las 86 manos reales etiquetadas desde el 22/11 (0 fallos) y
  detecta errores metidos a propósito en el parser (86/86 y 62/86 manos).
- [x] `tests/test_imagen.py` (las 86 manos reales + ejemplos + mesa de 9):
  1. **Identidad:** el PNG lleva su nº de mano dentro (metadato `hand_no`); antes de subir se
     comprueba que coincide con el `hand_id` y si no, no se sube (`ImageMismatch`).
  2. **Contenido:** todo lo dibujado (posiciones, stacks, cartas y su color, board, bote,
     acciones por calle y en su línea, showdown, ganador) es igual a los datos de la mano.
  3. **Maquetación:** cada texto/carta dentro de su caja y de la imagen, nada se pisa y dos
     textos de la misma línea tienen al menos 6 px entre ellos.
  Detectó dos fallos reales de diseño en mesas de 9 (stack del hero bajo sus cartas y
  "UTG+1Fold" pegado), ya corregidos.
- [x] `Review` entra (08/12/2026): son manos genéricas para revisar, sin spot concreto.
  `PT4_ETIQUETAS` vacío = todos los spots, Review incluido.
- [x] Etiquetas `4BetPots` (id 22) y `MultiwayPots` (id 23) creadas en PT4, nombre exacto.
- [x] Imágenes revisadas y aprobadas por el usuario (diseño nuevo, 85 regeneradas).
- [x] Merge de la rama a `dev` (08/12/2026).
- [x] Merge a `main` (08/12/2026).
- [x] Correcciones posteriores (08/12/2026): `LISH` añadido o cambiado en PT4 en una mano ya
  subida → solo se envía la corrección (`core/correcciones.py` + `api_correccion.php` en dev y
  main de poker_library). Manda PT4. Tests en `tests/test_correcciones.py`.
- [x] Probado con mano real (08/12/2026): `LISH` añadido en PT4 a la 262935585815 (id 88) →
  en la web pasa a Revisada con esa corrección; la duda no cambia.
- [x] Activado (08/12/2026): `PT4_AUTO=1` en `.env`, tarea reiniciada. Primera pasada: 47 manos
  subidas (59 parejas mano/etiqueta), 53 parejas esperando nota. Comprobado en la web por el usuario.
