"""Punto de entrada: modo vigilancia, --check, --file y --dry-run."""
import argparse
import logging
import shutil
import subprocess
import sys
from pathlib import Path

from config import settings

for _stream in (sys.stdout, sys.stderr):
    if _stream is not None:          # con pythonw.exe (sin consola) no hay stdout/stderr
        _stream.reconfigure(encoding="utf-8")


def setup_logging() -> None:
    settings.LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(settings.LOG_DIR / "pipeline.log", encoding="utf-8")],
    )


def run_checks() -> bool:
    ok = True

    def line(status: str, name: str, msg: str) -> None:
        print(f"[{status}] {name:<12} {msg}")

    # .env
    if (settings.BASE_DIR / ".env").exists():
        line("OK", ".env", "encontrado")
    else:
        line("XX", ".env", "no existe: copia .env.example a .env"); ok = False

    # Carpetas de spots
    d = settings.HAND_REVIEW_DIR
    if d.is_dir():
        missing = [s for s in settings.SPOTS if not (d / s).is_dir()]
        if missing:
            line("!!", "Carpetas", f"{d} existe, faltan: {', '.join(missing)}")
        else:
            line("OK", "Carpetas", f"{d} con los {len(settings.SPOTS)} spots")
    else:
        line("XX", "Carpetas", f"no existe {d}"); ok = False

    # Tesseract
    exe = settings.TESSERACT_CMD
    if Path(exe).exists() or shutil.which(exe):
        v = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.splitlines()
        line("OK", "Tesseract", v[0] if v else exe)
    else:
        line("XX", "Tesseract", f"no encontrado en {exe}"); ok = False

    # PT4
    try:
        from core import pt4_connector
        line("OK", "PT4", pt4_connector.check())
    except Exception as e:
        line("XX", "PT4", str(e).strip().splitlines()[0]); ok = False

    # API
    if not settings.API_TOKEN or not settings.API_UPLOAD_URL:
        line("XX", "API", "falta API_UPLOAD_URL o API_TOKEN en .env"); ok = False
    else:
        try:
            from core import library_uploader
            line("OK", "API", library_uploader.check())
        except Exception as e:
            line("XX", "API", str(e)); ok = False
    if not settings.HERO_ALIAS:
        line("!!", "Alias", "HERO_ALIAS vacío en .env: la mano se subirá sin jugador")

    print("\nTodo listo." if ok else "\nHay puntos en [XX] que corregir.")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sube a poker-library las capturas de Hand_Review/<SPOT>/ que tengan nota en PT4")
    parser.add_argument("--check", action="store_true", help="Comprueba PT4, API, Tesseract y carpetas")
    parser.add_argument("--file", help="Procesa una sola captura")
    parser.add_argument("--dry-run", action="store_true", help="No sube nada a la web")
    parser.add_argument("--pt4", action="store_true",
                        help="Una pasada por las etiquetas de PT4 (con --dry-run: ver qué subiría)")
    parser.add_argument("--imagen", metavar="HAND_NO",
                        help="Genera la imagen de una mano en imagenes_generadas/ sin subirla")
    parser.add_argument("--correcciones", action="store_true",
                        help="Envía las correcciones LISH nuevas de manos ya subidas "
                             "(con --dry-run: solo las lista)")
    args = parser.parse_args()
    setup_logging()

    if args.correcciones:
        from core import correcciones
        hechas = correcciones.sync(dry_run=args.dry_run)
        print(f"\nCorrecciones: {len(hechas)}")
        return 0

    if args.check:
        return 0 if run_checks() else 1

    if args.imagen:
        from core import pipeline, pt4_connector
        try:
            print(pipeline.generate_image(pt4_connector.get_hand(args.imagen)))
        except Exception as e:
            print(f"[ERROR] {e}")
            return 1
        return 0

    if args.pt4:
        from core import pt4_watcher
        hechas = pt4_watcher.poll(dry_run=args.dry_run)
        resumen: dict[str, int] = {}
        for _, _, res in hechas:
            resumen[res] = resumen.get(res, 0) + 1
        print(f"\nParejas mano/etiqueta procesadas: {len(hechas)} "
              f"{resumen or ''}".rstrip())
        return 0

    if args.file:
        from core import pipeline
        try:
            pipeline.process(Path(args.file), dry_run=args.dry_run)
        except (pipeline.WaitingForNote, pipeline.TooOld) as e:
            print(f"[!!] {e}")
            return 0
        except Exception as e:
            print(f"[ERROR] {e}")
            return 1
        return 0

    from core import watcher
    return watcher.run(dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
