# Documentación técnica

## Uso

```
python main.py --check                     # comprueba conexiones (PT4, Tesseract, token)
python main.py --file RUTA.png --dry-run   # muestra lo que se subiría, sin subir
python main.py --file RUTA.png             # sube (solo si la mano tiene nota en PT4)
python main.py                             # modo vigilancia: sube solo lo que guardes
python main.py --dry-run                   # vigilancia sin subir (para probar)
python main.py --pt4 --dry-run             # modo PT4: lista qué subiría y genera las imágenes
python main.py --pt4                       # modo PT4: una pasada real (sube)
python main.py --imagen HAND_NO            # dibuja una mano en imagenes_generadas/<HAND_NO>.png
python main.py --correcciones --dry-run    # correcciones LISH nuevas de manos ya subidas (sin enviar)
python -m pytest                           # tests
```               


### Fecha mínima (los dos modos)

Las manos jugadas antes de `FECHA_MINIMA` (por defecto **22/11/2026**, inicio con el coach) no se
suben nunca. Con captura: aviso `Mano X jugada el ..., antes del 22/11/2026: no se sube.`, la
captura se queda donde está y queda como `descartada` en `state.db` (no se reintenta). La fecha
es la de juego en hora local del PC.

### Modo PT4: subida desde etiquetas, sin captura (Fase 6)

Se activa con `PT4_AUTO=1` en `.env` (y reiniciando la tarea de Windows). Entonces, además de
vigilar las carpetas, cada `PT4_POLL_SECONDS` (60 s):

1. Consulta en PT4 las manos de cash con una etiqueta de `PT4_ETIQUETAS` (vacío = todos los
   spots) jugadas desde `FECHA_MINIMA`. Las etiquetas sin categoría en la web se ignoran.
2. Cada pareja mano/etiqueta se procesa una vez (tabla `pt4` de `state.db`). Mismas reglas:
   sin nota espera (aviso una vez, se vuelve a mirar cada minuto); `LISH` = corrección.
3. La imagen se dibuja del historial (`core/hand_replay.py` + `core/hand_image.py`) en
   `imagenes_generadas/<hand_no>.png`: sala, stake, mesa, nº y fecha; mesa con posiciones, stacks
   en BB y cartas del hero y del showdown (también las que se tiran en el resumen); board y bote;
   una columna por calle con las acciones en BB (bets con % del bote, all-in) y el resultado.
   Cartas de 4 colores: picas negro, corazones rojo, diamantes azul, tréboles verde.
   El PNG lleva dentro el nº de mano (metadato `hand_no`); justo antes de subir se comprueba que
   coincide con el `hand_id` y, si no, la mano no se sube (queda como `error`).
   Tests: `test_replay_cuadra.py` (los números cuadran con el resumen del historial) y
   `test_imagen.py` (lo dibujado es igual a esos números y nada se sale ni se pisa).
4. **La categoría es la etiqueta.** Varias etiquetas = una mano con varias categorías (la 2ª
   subida recibe 409 y el servidor añade la categoría).
5. **Las manos que pasan por el modo carpetas no se tocan** (manda la carpeta): quedan como
   `carpeta` en la tabla `pt4`.

Antes de activarlo, `python main.py --pt4 --dry-run` muestra una línea por pareja
(`subiría: SÍ, Pendiente / SÍ, Revisada / NO (sin nota)`) y deja las imágenes en
`imagenes_generadas/` para revisarlas. No sube ni guarda estado.

**Activado el 08/12/2026** (`PT4_AUTO=1`, código en `main`). Primera pasada: 47 manos subidas
(59 parejas mano/etiqueta) y 53 parejas esperando nota. Comprobado en la web por el usuario.

#### Qué se sube y qué no (modo PT4)

Una mano se sube sola cuando cumple las tres condiciones: tiene una **etiqueta de spot** en PT4
(3BetPots, 4BetPots, BlindWar, DudaSize, ErrorGrave, ManosTopValue, MultiwayPots, OOP, Review,
vsRECRE), tiene **nota** y se **jugó el 22/11/2026 o después**. La fecha que cuenta es la de juego,
no la de la nota.

| Caso | Qué pasa |
|------|----------|
| Nota y etiqueta de spot, jugada desde el 22/11 | Se sube, y la etiqueta es la categoría |
| Nota pero sin etiqueta | No se sube: el script solo busca manos etiquetadas |
| Etiqueta pero sin nota | Espera; se sube en cuanto escribas la nota |
| Solo una etiqueta que no es de spot (Fish, Tilt, Shark…) | No se sube: esas etiquetas se ignoran |
| Varias etiquetas de spot | Se sube una sola vez, con todas esas categorías |
| Jugada antes del 22/11 | No se sube nunca, tenga lo que tenga |
| Ya la subiste guardándola en una carpeta | El modo PT4 no la toca, porque manda la carpeta |
| Ya está subida y añades o cambias la corrección (`LISH`) | Se envía solo la corrección (ver abajo) |
| Ya está subida y cambias la duda (lo de antes de `LISH`) | La web no se actualiza; ese cambio se hace a mano en la web |

- Lo que activa la subida automática es `PT4_AUTO=1` en el `.env` del PC, no el código de `main`.
- PT4 solo guarda la nota al cerrar la ventana de notas; hasta entonces el script no la ve.
  Escribe la duda entera antes de cerrarla: la mano se sube con la primera nota que encuentra.
- `Review` = manos genéricas para revisar, sin spot concreto.

#### Corrección añadida después de subir la mano (los dos modos)

Cada minuto (`core/correcciones.py`, dentro del modo vigilancia) se lee la nota de PT4 de todas
las manos ya subidas. Si tiene `LISH` y esa corrección es nueva o distinta de la última enviada,
se manda **solo la corrección** a `api_correccion.php` (misma carpeta y token que `api_upload.php`):

- **Manda PT4:** sustituye la corrección que haya en la web, aunque la haya escrito alguien allí,
  y marca la mano como Revisada. No se toca la imagen, la duda ni las categorías.
- Solo se envía cuando la corrección cambia en PT4. Si después alguien la edita en la web, se
  queda así hasta que vuelvas a cambiar el `LISH` en PT4.
- Si borras el `LISH` en PT4, la web no se toca.
- **Corregir en la web sigue funcionando igual:** cualquier usuario logueado abre la mano, escribe
  la corrección y "Guardar corrección" (`comentario.php`); la mano pasa a Revisada y la ve todo el
  mundo. El script solo la pisa si **después** añades o cambias el `LISH` de esa mano en PT4
  (manda PT4). Si corriges solo en la web y no tocas el `LISH` en PT4, se queda como está.
- Si la mano ya no está en la web (borrada), se avisa una vez en el log y no se reintenta.
- La última corrección enviada de cada mano queda en la tabla `correcciones` de `state.db`
  (al subir una mano se apunta la corrección con la que entra).
- `python main.py --correcciones --dry-run` lista lo que enviaría; `--correcciones` lo envía.
- Al activarlo (08/12/2026) las 4 manos que ya habían entrado con corrección se apuntaron como
  enviadas con su texto actual, para no pisar nada de la web.

### Modo vigilancia (watcher)

- **Solo funciona mientras `python main.py` está abierto.** Si lo cierras, las capturas
  nuevas se quedan pendientes y se suben la próxima vez que arranque.
- Mira `Hand_Review/<SPOT>/` cada 5 s. Solo imágenes (`.png .jpg .jpeg .bmp .webp`)
  directamente dentro de una carpeta de spot: ignora `.txt`, subcarpetas y carpetas
  que no son spots (p. ej. `Hand_Review/_archivo/`, donde se guardan las capturas viejas).
- Espera a que el archivo deje de cambiar 3 s antes de procesarlo (captura o sync de Drive).
- Al arrancar procesa todo lo que no esté subido. Las capturas con error se reintentan
  en cada arranque (es normal ver el mismo error en el log hasta arreglarlas o apartarlas).
- **Sin nota en PT4 no se sube.** Sale una vez el aviso `Mano X sin nota en PT4: no se sube
  hasta que la escribas` y la captura queda como `sin_nota` en `state.db`. Cada 30 s se
  vuelve a consultar PT4 (usando el nº de mano ya guardado, sin repetir el OCR); en cuanto
  la nota existe (y has cerrado la ventana de notas), se sube sola.
- **Nota con LISH:** lo que hay antes del primer `LISH` (mayúsculas o minúsculas, palabra suelta)
  es la duda; desde `LISH` (incluido) es la corrección del profesor. Con corrección la mano entra
  ya como "✓ Revisada". Sin `LISH`, toda la nota es la duda y entra como "Pendiente".
- **Después de subir, la captura se mueve** a `Hand_Review/_archivo/<SPOT>/` (si ya hay un archivo
  con ese nombre se añade `_1`, `_2`...). El watcher no mira `_archivo`.
- **Misma mano en varias carpetas** (dos spots a la vez): se procesa cada captura. Manda la
  carpeta; los tags de PT4 no cuentan. La primera crea la mano; las siguientes no la duplican:
  el servidor le añade la categoría de su carpeta (y la corrección si aún no tenía).
- Manos ya subidas: si después añades o cambias el `LISH` en PT4, se envía solo la corrección
  (ver "Corrección añadida después de subir la mano"). Los cambios en la duda no se envían.
- Una mano ya subida no se repite: `state.db` por archivo y 409 del servidor por `hand_id`.
- Todo queda en `logs/pipeline.log`.

### Arranque automático con Windows

Tarea programada **IA-Corrector-Manos**: al iniciar sesión (con 1 min de retraso para que
arranquen PT4/PostgreSQL y la red) lanza `pythonw.exe main.py`, **sin ventana**. Si se cae,
Windows lo reintenta 3 veces (cada 1 min). Al no haber ventana, para ver qué hace se mira
`logs/pipeline.log`.

```
powershell -ExecutionPolicy Bypass -File scripts\arranque_windows.ps1           # instalar
powershell -ExecutionPolicy Bypass -File scripts\arranque_windows.ps1 -Quitar   # quitar
Get-ScheduledTask -TaskName IA-Corrector-Manos                                  # estado
Stop-ScheduledTask  -TaskName IA-Corrector-Manos                                # parar ahora
Start-ScheduledTask -TaskName IA-Corrector-Manos                                # arrancar ahora
```

Si quieres usar `python main.py` en una consola (para ver la salida), para antes la tarea.
Si los dos corren a la vez no se duplican manos (el servidor responde 409), pero el log sale doble.

Si una captura falla porque PT4 aún no ha importado la mano o PostgreSQL no estaba
arrancado, se reintenta en el siguiente arranque (o con `Stop`/`Start-ScheduledTask`).

### Cómo preparar una captura

1. Etiqueta la mano en PT4 con el tag del spot y escribe la duda en la nota de mano.
   **Cierra la ventana de notas**: PT4 solo guarda la nota al cerrarla.
2. Abre la mano en el replayer y haz la captura incluyendo el título de la ventana,
   o nombra el archivo con el nº de mano (`262289151822.png`).
3. Guárdala en `Hand_Review/<SPOT>/`.

### Spot: carpeta, tag y nota de PT4

| Dato | ¿Obligatorio? | Para qué se usa |
|------|---------------|-----------------|
| **Carpeta** `Hand_Review/<SPOT>/` | **Sí** | Es lo ÚNICO que decide el spot y la categoría de la web. |
| **Tag de PT4** (mismo nombre que la carpeta) | No, pero recomendado | Solo se compara con la carpeta: si no coincide, sale el aviso `(!) la mano no tiene el tag '<SPOT>' en PT4`. No se envía a la web. |
| **Nota de mano de PT4** | **Sí** | Antes de `LISH` = `duda`; desde `LISH` (incluido) = `correccion`. Sin nota la mano NO se sube: se espera a que la escribas. Una vez subida, la duda no se edita desde la web. |

Por qué conviene poner el tag aunque no sea obligatorio:

- **Filtros en PT4:** permite sacar todas las manos de un spot en PT4 y ver sus stats sin depender de las capturas.
- **Control de errores:** si la captura acaba en la carpeta equivocada, el aviso lo detecta. Sin tag no hay con qué comparar.
- **Futuro:** si algún día se procesan manos directamente desde PT4 (sin captura), el tag será lo único que indique el spot.

## Configuración (`.env`)

Copiar [../.env.example](../.env.example) como `.env`. Nunca subir `.env` a GitHub.

| Variable | Uso |
|----------|-----|
| `HAND_REVIEW_DIR` | Carpeta raíz con una subcarpeta por spot |
| `TESSERACT_CMD` | Ruta a `tesseract.exe` |
| `PT4_DB_HOST`, `PT4_DB_PORT`, `PT4_DB_NAME`, `PT4_DB_USER`, `PT4_DB_PASSWORD` | PostgreSQL de PT4 |
| `PT4_HAND_ENUM_TYPE` | `enum_type` de notas/tags de mano (`H`) |
| `API_UPLOAD_URL` | Endpoint `api_upload.php` (producción: `https://poker-library.com/api_upload.php`) |
| `API_TOKEN` | Token, igual que en `config_api.php` del servidor |
| `HERO_ALIAS` | Nick con el que apareces en la web (`users_hand_review`) |
| `DEFAULT_TIPO_RIVAL` | `Desconocido (Default)`, `Fish`, `Reg Agresivo`, `Nit`, `Whale / Ballena`, `Loco-Maniatico`, `Pagón` |
| `FECHA_MINIMA` | `AAAA-MM-DD`; manos jugadas antes no se suben (por defecto `2026-11-22`) |
| `PT4_AUTO` | `1` = el modo vigilancia también sube desde etiquetas de PT4 (por defecto `0`) |
| `PT4_POLL_SECONDS` | Cada cuánto se consulta PT4 en modo PT4 (por defecto `60`) |
| `PT4_ETIQUETAS` | Etiquetas que se suben en modo PT4, separadas por comas (vacío = todos los spots) |

## Mapeo de datos (PT4 / local → MySQL `manos_review`)

| Origen | Columna MySQL |
|--------|---------------|
| nº de mano (OCR / nombre de archivo) | `hand_id` (NUEVA, UNIQUE) |
| carpeta del archivo (= spot) | `mano_categorias` (por id, ver tabla abajo) |
| fijo `NoLimitHoldem` (ENUM) | `modalidad` |
| fijo `CASH_GAME` | `variedad_id` (se busca por nombre) |
| historial: Zoom/Fast → `ZOOM`; si no `6Max - SIN ANTE` / `9max - SIN ANTE` (CON ANTE si hay ante) | `subtipo_id` (se busca por nombre) |
| historial → `parse_stake` (NL20, NL25) | `nivel_stake` |
| historial → `parse_position` | `posicion` (SB BB UTG MP HJ CO BTN, igual que la web) |
| `.env` `DEFAULT_TIPO_RIVAL` | `tipo_rival` |
| `.env` `HERO_ALIAS` | `jugador_alias` |
| nota de mano PT4, antes de `LISH` | `duda` |
| nota de mano PT4, desde `LISH` (incluido) | `correccion` (y `estado_revision = 'revisada'`); en una mano ya existente solo si estaba vacía |
| no se envía (es el "Describe la mano" de drag&drop) | `narracionMano` (queda NULL) |
| historial completo | solo local: parseo (no se envía) |
| no se envía (no hay IA) | `analisis_ia` (queda NULL) |
| imagen | `ruta_imagen` (solo el nombre; la web antepone `uploads/`) |
| el profesor en el buscador (cualquier usuario logueado, `comentario.php`) | `correccion` y `estado_revision = 'revisada'` |
| `'pendiente'` | `estado_revision` |
| automático | `fecha_registro` |

### Spot (carpeta) → categoría web (id)

En la BD las categorías ya se llaman como los spots (confirmado 16/11/2026).

| Spot | id |
|------|----|
| ErrorGrave | 1 |
| ManosTopValue | 2 |
| 3BetPots | 5 |
| vsRECRE | 6 |
| DudaSize | 8 |
| BlindWar | 10 (nueva) |
| OOP | 11 (nueva) |
| Review | 12 (nueva) |

## Entornos web (repo poker_library)

| Entorno | Rama | Subir manos (drag & drop) | Buscar manos |
|---------|------|---------------------------|--------------|
| **DEV** (pruebas) | `dev` | https://dev.poker-library.com/drag-and_dropV4.html | https://dev.poker-library.com/BUSCADORV2.html |
| **PRODUCCIÓN** | `main` | https://poker-library.com/drag-and_dropV4.html | https://poker-library.com/BUSCADORV2.html (también https://buscar.poker-library.com/BUSCADORV2.html) |

- Endpoint del script: **PRODUCCIÓN** `https://poker-library.com/api_upload.php` desde el
  08/12/2026 (`API_UPLOAD_URL` en `.env`). Para pruebas: `https://dev.poker-library.com/api_upload.php`.
- DEV y PRODUCCIÓN comparten la base de datos y las imágenes (`uploads/`): una mano subida por
  cualquiera de los dos se ve en los dos buscadores.
- Deploy: cada push a `dev` o `main` del repo poker_library se sube por FTP con GitHub Actions
  (`dev` → carpeta `poker-library-dev/`, `main` → `poker-library/`). Tarda 1-2 min.
- Repo local: `C:\Users\Administrador\Desktop\poker_library` (lista de URLs también en su `urls-dev.txt`).
- **No hay entorno localhost:** el PC no tiene PHP ni MySQL y la base de datos solo existe
  en BanaHosting. Para probar cambios de la web se hace push a `dev` y se mira en DEV.

## Buscador: modal de la mano

Cambios del 08/12/2026 en `BUSCADORV2.html`, `auth.php` y `comentario.php` (repo poker_library,
commits `18975f9`, `64b22f5`, `002497f`; en dev y en producción).

Orden del modal:

1. **Encima de la imagen:** etiqueta de estado (`⚠ Pendiente` naranja / `✓ Revisada` verde),
   modalidad, variedad, subtipo, stake, rival, posición, fecha y `narracionMano` si la hay.
2. **Imagen** (máx. 68 % del alto de pantalla; si no cabe todo, el modal hace scroll).
3. **Debajo de la imagen:** solo la duda (amarillo) y la corrección (verde).
4. Caja de texto y botón "Guardar corrección": solo con login.

| Qué | Antes | Ahora |
|-----|-------|-------|
| Etiqueta Pendiente/Revisada (tarjeta y modal) | Salía "Pendiente" si la mano tenía duda (siempre) | Usa `estado_revision` de la BD |
| Al guardar la corrección | La tarjeta no cambiaba | Tarjeta y modal pasan a "✓ Revisada" sin recargar |
| Ver la corrección sin login | Oculta | Visible para todos |
| Quién puede loguearse y corregir (`auth.php`, `comentario.php`) | Solo `user_type = 'top_reg'` | Cualquier usuario de `users_hand_review` (igual que `upload.php`) |
| Tamaño de texto en ordenador (≥ 992 px) | 0,85 rem | 1,1 rem (en móvil sin cambios) |

### Filtros por defecto

Al abrir el buscador ya vienen puestos **No Limit Holdem / CASH GAME / 6Max - SIN ANTE + ZOOM**
(nivel, rival, clasificación, estado y posición en "todos"). Se pueden cambiar normalmente.
Se definen en `FILTROS_POR_DEFECTO` dentro de `BUSCADORV2.html`.

"6Max - SIN ANTE + ZOOM" es una opción extra del desplegable de subtipo (solo en NLH / CASH GAME)
con valor `6Max - SIN ANTE,ZOOM`: `get_hands.php` acepta varios subtipos separados por coma
(`s.nombre IN (...)`). Elegir un subtipo suelto sigue funcionando igual.

En la subida manual (`drag-and_dropV4.html`, https://subir-manos.poker-library.com/drag-and_dropV4.html)
vienen puestos **No Limit Holdem / CASH GAME / 6Max - SIN ANTE** (`VALORES_POR_DEFECTO`). Aquí
no hay opción combinada: una mano tiene un solo subtipo; si es ZOOM se cambia a mano.
Tras subir una mano los desplegables no se resetean.

### Borrar manos (solo el dueño)

- Solo el usuario **y0saan** (dueño de la web) puede borrar manos. Con ese login aparece una
  papelera 🗑️ arriba a la derecha del modal (junto a la ×); para el resto no se muestra.
- Al pulsarla pide confirmación: "¿Seguro que quieres borrar esta mano de la librería?" **SI / NO**.
  NO (o Esc, o clic fuera) cancela.
- `borrar_mano.php` (POST JSON `{nick, password, mano_id}`) comprueba en el servidor la contraseña
  y que el nick sea `y0saan` (si no, 403); borra `mano_categorias` + `manos_review` en una
  transacción y después la imagen de `uploads/` si ninguna otra mano la usa.
- **No se puede deshacer.** Si la captura sigue en `Hand_Review/<SPOT>/`, el watcher no la vuelve
  a subir (está como `ok` en `state.db`); para resubirla, borra su fila de `state.db` o usa
  `python main.py --file RUTA.png`.

Nota: `auth.php` también lo usa `drag-and_dropV4.html`, así que su login acepta ya cualquier
usuario registrado (la subida en `upload.php` ya lo hacía). Las copias de
`poker-library-buscar/` no se tocaron: dev y producción usan los archivos de la raíz.

Volver atrás: en poker_library, `git revert 002497f 64b22f5 18975f9` en `dev`, push, y
fast-forward de `main`.

## Servidor

- `api_upload.php` vive en el repo **poker_library**, junto a `upload.php`, y reutiliza `db_connect.php`.
- `config_api.php` (con el token) se sube a mano por cPanel; está excluido de git y del FTP.
  Plantilla: [../server/config_api.example.php](../server/config_api.example.php).
- Respuesta 409 = la mano ya existe (`hand_id` duplicado).

### Migración MySQL

Ya aplicada en dev (el archivo se eliminó del repo; se deja aquí como referencia):

```sql
ALTER TABLE manos_review
    ADD COLUMN hand_id VARCHAR(32) NULL,
    ADD COLUMN analisis_ia TEXT NULL,
    ADD UNIQUE KEY uq_manos_review_hand_id (hand_id);

INSERT IGNORE INTO categorias (id, nombre) VALUES
    (10, 'BlindWar'), (11, 'OOP'), (12, 'Review');

-- 08/12/2026 (ejecutado por el usuario en phpMyAdmin)
INSERT IGNORE INTO categorias (id, nombre) VALUES
    (13, '4BetPots'), (14, 'Multiway Pots');
```

Spots nuevos (08/12/2026): carpeta `Hand_Review/4BetPots/` → categoría 13 y
`Hand_Review/MultiwayPots/` → categoría 14 (`SPOTS` y `SPOT_CATEGORIAS` en `config/settings.py`).
También están en el filtro "Clasificación" del buscador y en las casillas de la subida manual.
