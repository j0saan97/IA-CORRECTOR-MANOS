"""Corrección (LISH) añadida en PT4 a una mano ya subida: se envía solo la corrección."""
from pathlib import Path

import pytest

from config import settings
from core import correcciones, library_uploader, pipeline, pt4_connector, state
from tests.test_fase6 import pt4  # noqa: F401  (fixture)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STATE_DB", tmp_path / "state.db")
    notas = {}
    enviadas = []
    respuesta = {"status": "success"}

    monkeypatch.setattr(pt4_connector, "notes_for", lambda hs: {h: notas.get(h, "") for h in hs})

    def fake_send(hand_no, corr):
        if respuesta["status"] == "error":
            raise library_uploader.UploadError("HTTP 500: caído")
        enviadas.append((hand_no, corr))
        return library_uploader.UploadResult(respuesta["status"], 7, "cambiada")

    monkeypatch.setattr(library_uploader, "send_correction", fake_send)
    correcciones._last_error.clear()
    # Mano 1 subida por etiqueta de PT4 sin corrección; mano 2 subida por carpeta
    state.pt4_mark("1", "OOP", "ok")
    state.correccion_mark("1", "")
    state.mark(Path("Hand_Review/OOP/2.png"), "2", "ok")
    return notas, enviadas, respuesta


def test_lish_nuevo_en_mano_subida_se_envia_una_vez(env):
    notas, enviadas, _ = env
    notas["1"] = "¿bet o check?"
    assert correcciones.sync() == []                    # sin LISH: nada
    notas["1"] = "¿bet o check?\nLISH check y pagar"
    assert correcciones.sync() == [("1", "ok")]
    assert enviadas == [("1", "LISH check y pagar")]   # solo la corrección, no la duda
    assert correcciones.sync() == []                    # ya enviada: no se repite


def test_mano_del_modo_carpetas_tambien(env):
    notas, enviadas, _ = env
    notas["2"] = "duda LISH fold"
    correcciones.sync()
    assert enviadas == [("2", "LISH fold")]


def test_si_cambias_el_lish_se_envia_el_nuevo(env):
    notas, enviadas, _ = env
    notas["1"] = "duda LISH uno"
    correcciones.sync()
    notas["1"] = "duda LISH uno, mejor dos"
    correcciones.sync()
    assert enviadas == [("1", "LISH uno"), ("1", "LISH uno, mejor dos")]


def test_borrar_el_lish_no_toca_la_web(env):
    notas, enviadas, _ = env
    notas["1"] = "duda LISH uno"
    correcciones.sync()
    notas["1"] = "duda"
    assert correcciones.sync() == [] and len(enviadas) == 1


def test_mano_no_subida_no_se_toca(env):
    notas, enviadas, _ = env
    state.pt4_mark("3", "OOP", "sin_nota")
    notas["3"] = "duda LISH algo"
    correcciones.sync()
    assert enviadas == []                               # esa la sube el flujo normal


def test_subida_con_lish_no_se_reenvia(env):
    notas, enviadas, _ = env
    state.correccion_mark("1", "LISH ya venía")         # entró ya con esa corrección
    notas["1"] = "duda LISH ya venía"
    assert correcciones.sync() == [] and enviadas == []


def test_mano_borrada_de_la_web_no_se_reintenta(env):
    notas, enviadas, respuesta = env
    respuesta["status"] = "not_found"
    notas["1"] = "duda LISH x"
    assert correcciones.sync() == [("1", "not_found")]
    assert correcciones.sync() == []


def test_error_se_reintenta(env):
    notas, enviadas, respuesta = env
    respuesta["status"] = "error"
    notas["1"] = "duda LISH x"
    assert correcciones.sync() == [("1", "error")]
    assert state.correccion_get("1") == ""              # no se marca como enviada
    respuesta["status"] = "success"
    assert correcciones.sync() == [("1", "ok")]


def test_dry_run_no_envia_ni_marca(env):
    notas, enviadas, _ = env
    notas["1"] = "duda LISH x"
    assert correcciones.sync(dry_run=True) == [("1", "dry-run")]
    assert enviadas == [] and state.correccion_get("1") == ""


def test_al_subir_se_apunta_la_correccion_con_la_que_entra(pt4):  # noqa: F811
    hands, uploads = pt4
    hands["1"]["nota"] = "duda\nLISH bet"
    pipeline.process_pt4("1", "OOP")
    assert state.correccion_get("1") == "LISH bet"


def test_url_de_correccion_junto_a_api_upload(monkeypatch):
    monkeypatch.setattr(settings, "API_UPLOAD_URL", "https://poker-library.com/api_upload.php")
    assert library_uploader.correction_url() == "https://poker-library.com/api_correccion.php"
