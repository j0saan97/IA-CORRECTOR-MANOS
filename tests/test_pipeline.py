"""Regla principal: una mano sin nota en PT4 no se sube; se sube cuando aparece la nota."""
from datetime import datetime
from pathlib import Path

import pytest

from config import settings
from core import hh_parser, library_uploader, pipeline, pt4_connector, state, watcher


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STATE_DB", tmp_path / "state.db")
    monkeypatch.setattr(settings, "HAND_REVIEW_DIR", tmp_path)
    (tmp_path / "OOP").mkdir()
    img = tmp_path / "OOP" / "123.png"
    img.write_bytes(b"x")

    nota = {"texto": "", "fecha": datetime(2026, 12, 8)}
    calls = {"ocr": 0, "upload": 0, "fields": None}

    def fake_collect(path, hand_no=None):
        if not hand_no:
            calls["ocr"] += 1
            hand_no = "123"
        hand = pt4_connector.PT4Hand(1, hand_no, "PokerStars", nota["fecha"],
                                     "historial", nota["texto"], ["OOP"])
        info = hh_parser.HandInfo("PokerStars", "NoLimitHoldem", "NL25", "hero", "BTN", 6)
        return pipeline.Result(Path(path), "OOP", hand_no, "nombre", hand, info)

    def fake_upload(r):
        calls["upload"] += 1
        calls["fields"] = library_uploader.build_fields(r)
        return library_uploader.UploadResult("success", 7, "")

    monkeypatch.setattr(pipeline, "collect", fake_collect)
    monkeypatch.setattr(library_uploader, "upload", fake_upload)
    return img, nota, calls


def test_sin_nota_no_se_sube(env):
    img, _, calls = env
    with pytest.raises(pipeline.WaitingForNote):
        pipeline.process(img)
    assert calls["upload"] == 0
    assert state.status(img) == "sin_nota"
    assert state.waiting_for_note() == [(img, "123")]


def test_nota_en_blanco_cuenta_como_sin_nota(env):
    img, nota, calls = env
    nota["texto"] = "   \n "
    with pytest.raises(pipeline.WaitingForNote):
        pipeline.process(img)
    assert calls["upload"] == 0


def archived(img: Path) -> Path:
    return settings.HAND_REVIEW_DIR / "_archivo" / img.parent.name / img.name


def test_con_nota_se_sube_y_se_mueve_a_archivo(env):
    img, nota, calls = env
    nota["texto"] = "¿Bet o check en river?"
    pipeline.process(img)
    assert calls["upload"] == 1
    assert calls["fields"]["duda"] == "¿Bet o check en river?"
    assert calls["fields"]["correccion"] == ""
    assert not img.exists()                          # sale de la carpeta del spot
    assert archived(img).exists()
    assert state.is_processed(archived(img))
    assert not watcher.is_capture(archived(img))     # el watcher no mira _archivo


def test_nota_con_lish_envia_duda_y_correccion(env):
    img, nota, calls = env
    nota["texto"] = "SOLO CALL FLOP?\nlish call flop y raise turn"
    pipeline.process(img)
    assert calls["fields"]["duda"] == "SOLO CALL FLOP?"
    assert calls["fields"]["correccion"] == "lish call flop y raise turn"


def test_archivo_no_pisa_otra_captura(env):
    img, nota, _ = env
    nota["texto"] = "duda"
    archived(img).parent.mkdir(parents=True)
    archived(img).write_bytes(b"vieja")
    pipeline.process(img)
    assert archived(img).read_bytes() == b"vieja"
    assert (archived(img).parent / "123_1.png").exists()


def test_misma_mano_en_dos_carpetas_se_sube_por_las_dos(env, monkeypatch):
    img, nota, calls = env
    nota["texto"] = "duda"
    (settings.HAND_REVIEW_DIR / "3BetPots").mkdir()
    img2 = settings.HAND_REVIEW_DIR / "3BetPots" / "123.png"
    img2.write_bytes(b"x")
    real_collect = pipeline.collect

    def collect_por_carpeta(path, hand_no=None):
        r = real_collect(path, hand_no)
        r.spot = Path(path).parent.name                # la categoría la manda la carpeta
        return r

    monkeypatch.setattr(pipeline, "collect", collect_por_carpeta)
    pipeline.process(img)
    cat_oop = calls["fields"]["categorias"]
    pipeline.process(img2)
    assert calls["upload"] == 2
    assert cat_oop == "[11]"
    assert calls["fields"]["categorias"] == "[5]"


def test_recheck_sube_cuando_aparece_la_nota(env):
    img, nota, calls = env
    with pytest.raises(pipeline.WaitingForNote):
        pipeline.process(img)

    watcher.recheck_notes()                  # sigue sin nota: nada
    assert calls["upload"] == 0

    nota["texto"] = "Duda en el turn"
    watcher.recheck_notes()
    assert calls["upload"] == 1
    assert calls["ocr"] == 1                 # el recheck usa el hand_no guardado, sin OCR
    assert state.is_processed(archived(img))
    assert state.waiting_for_note() == []


def test_mano_antes_del_22_11_no_se_sube(env):
    img, nota, calls = env
    nota.update(texto="duda", fecha=datetime(2026, 11, 21, 22, 0))
    with pytest.raises(pipeline.TooOld):
        pipeline.process(img)
    assert calls["upload"] == 0
    assert state.status(img) == "descartada"
    assert watcher.pending() == []               # no se vuelve a intentar al arrancar
    assert img.exists()                          # la captura no se mueve


def test_dry_run_no_marca_estado(env):
    img, _, calls = env
    pipeline.process(img, dry_run=True)
    assert calls["upload"] == 0
    assert state.status(img) is None
