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

    nota = {"texto": ""}
    calls = {"ocr": 0, "upload": 0}

    def fake_collect(path, hand_no=None):
        if not hand_no:
            calls["ocr"] += 1
            hand_no = "123"
        hand = pt4_connector.PT4Hand(1, hand_no, "PokerStars", datetime(2026, 12, 8),
                                     "historial", nota["texto"], ["OOP"])
        info = hh_parser.HandInfo("PokerStars", "NoLimitHoldem", "NL25", "hero", "BTN", 6)
        return pipeline.Result(Path(path), "OOP", hand_no, "nombre", hand, info)

    def fake_upload(r):
        calls["upload"] += 1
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


def test_con_nota_se_sube(env):
    img, nota, calls = env
    nota["texto"] = "¿Bet o check en river?"
    pipeline.process(img)
    assert calls["upload"] == 1
    assert state.is_processed(img)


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
    assert state.is_processed(img)
    assert state.waiting_for_note() == []


def test_dry_run_no_marca_estado(env):
    img, _, calls = env
    pipeline.process(img, dry_run=True)
    assert calls["upload"] == 0
    assert state.status(img) is None
