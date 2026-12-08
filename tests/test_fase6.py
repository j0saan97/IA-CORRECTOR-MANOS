"""Fase 6: imagen generada del historial, fecha mínima y subida desde etiquetas de PT4."""
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from config import settings
from core import hand_image, hand_replay, library_uploader, pipeline, pt4_connector, pt4_watcher, state

HH = """PokerStars Zoom Hand #262935585815:  Hold'em No Limit (€0.05/€0.10) - 2026/12/07 21:15:41 CET [2026/12/07 15:15:41 ET]
Table 'Caph' 6-max Seat #1 is the button
Seat 1: villano (€10 in chips)
Seat 2: Vitola13 (€3.52 in chips)
Seat 3: y0saN (€10.15 in chips)
Seat 4: p4 (€13.17 in chips)
Seat 5: p5 (€11.79 in chips)
Seat 6: el_ aguilera (€1.42 in chips)
Vitola13: posts small blind €0.05
y0saN: posts big blind €0.10
*** HOLE CARDS ***
Dealt to y0saN [2d Ad]
p4: folds
p5: folds
el_ aguilera: folds
villano: raises €0.15 to €0.25
Vitola13: calls €0.20
y0saN: calls €0.15
*** FLOP *** [Qd Kh Ac]
Vitola13: checks
y0saN: checks
villano: bets €0.23
Vitola13: calls €0.23
y0saN: raises €0.77 to €1
villano: folds
Vitola13: calls €0.77 and is all-in
*** TURN *** [Qd Kh Ac] [5d]
*** RIVER *** [Qd Kh Ac 5d] [Kd]
*** SHOW DOWN ***
Vitola13: shows [6d Jd] (a flush, King high)
y0saN: shows [2d Ad] (a flush, Ace high)
y0saN collected €3.40 from pot
*** SUMMARY ***
Total pot €3.48 | Rake €0.08
Board [Qd Kh Ac 5d Kd]
Seat 1: villano (button) folded on the Flop
"""

WINAMAX = """Winamax Poker - CashGame - HandId: #23193082-973-1794694246 - Holdem no limit (0.05€/0.10€) - 2026/11/24 22:10:46 UTC
Table: 'Mesa 08' 5-max (real money) Seat #3 is the button
Seat 1: p1 (10€)
Seat 3: p3 (13.28€)
Seat 4: hero2 (14.30€)
Seat 5: p5 (22.95€)
*** ANTE/BLINDS ***
hero2 posts small blind 0.05€
p5 posts big blind 0.10€
Dealt to hero2 [Ah Ad]
*** PRE-FLOP ***
p1 folds
p3 raises 0.20€ to 0.30€
hero2 raises 0.70€ to 1€
p5 folds
p3 calls 0.70€
*** FLOP *** [2c 7h Ts]
hero2 bets 1.50€
p3 folds
hero2 collected 2.10€ from pot
"""


# --- historial -> calles ---
def test_replay_stars():
    rp = hand_replay.parse(HH)
    assert rp.hero.pos == "BB" and rp.hero.cards == ["2d", "Ad"]
    assert [s.name for s in rp.streets] == ["PREFLOP", "FLOP", "TURN", "RIVER"]
    pre = [a.text() for a in rp.streets[0].actions]
    assert pre[3] == "Raise a 2.5 BB" and pre[4] == "Call 2 BB"
    flop = rp.streets[1]
    assert flop.pot_bb == pytest.approx(7.5) and flop.board == ["Qd", "Kh", "Ac"]
    assert flop.actions[2].text() == "Bet 2.3 BB (31%)"
    assert flop.actions[4].text() == "Raise a 10 BB" and flop.actions[4].hero
    assert flop.actions[6].allin                        # SB: "and is all-in"
    assert rp.board == ["Qd", "Kh", "Ac", "5d", "Kd"]
    (pos, hero, won), = rp.winners
    assert (pos, hero) == ("BB", True) and won == pytest.approx(34)
    assert [p.pos for p in rp.players if p.folded] == ["BTN", "UTG", "HJ", "CO"]


def test_replay_winamax_cantidades_con_euro_detras():
    rp = hand_replay.parse(WINAMAX)
    assert rp.hero.pos == "SB"
    assert [a.text() for a in rp.streets[0].actions][1:3] == ["Raise a 3 BB", "Raise a 10 BB"]
    assert rp.streets[1].pot_bb == pytest.approx(21)
    assert rp.streets[1].actions[0].text() == "Bet 15 BB (71%)"


def test_replay_mucked_en_el_resumen():
    hh = HH.replace("Seat 1: villano (button) folded on the Flop",
                    "Seat 1: villano (button) mucked [As 3s]")
    rp = hand_replay.parse(hh)
    assert rp.shows[-1].cards == ["As", "3s"] and rp.shows[-1].description == "muck"


def test_render_png(tmp_path):
    out = hand_image.render(hand_replay.parse(HH), "262935585815", datetime(2026, 12, 7, 21, 15),
                            tmp_path / "x" / "m.png")
    with Image.open(out) as img:
        assert img.format == "PNG" and img.width == hand_image.W and img.height > 600


# --- modo PT4 ---
@pytest.fixture
def pt4(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STATE_DB", tmp_path / "state.db")
    monkeypatch.setattr(settings, "GENERATED_DIR", tmp_path / "gen")
    monkeypatch.setattr(settings, "PT4_ETIQUETAS", list(settings.SPOTS))
    hands = {"1": {"fecha": datetime(2026, 12, 1), "nota": "", "tags": ["OOP"]}}
    uploads = []

    def fake_get_hand(hand_no):
        h = hands[hand_no]
        return pt4_connector.PT4Hand(1, hand_no, "PokerStars", h["fecha"], HH, h["nota"], h["tags"])

    def fake_tagged(tags, desde):
        return [(n, t) for n, h in hands.items() for t in h["tags"]
                if t in tags and h["fecha"].date() >= desde]

    def fake_upload(r):
        uploads.append((library_uploader.build_fields(r), Path(r.path)))
        return library_uploader.UploadResult("success" if len(uploads) == 1 else "duplicate", 9, "")

    monkeypatch.setattr(pt4_connector, "get_hand", fake_get_hand)
    monkeypatch.setattr(pt4_connector, "tagged_hands", fake_tagged)
    monkeypatch.setattr(library_uploader, "upload", fake_upload)
    return hands, uploads


def test_pt4_sin_nota_espera_y_sube_cuando_aparece(pt4):
    hands, uploads = pt4
    assert pt4_watcher.poll() == [("1", "OOP", "sin_nota")]
    assert uploads == [] and state.pt4_get("1", "OOP")[0] == "sin_nota"

    hands["1"]["nota"] = "¿check o bet?\nLISH bet pequeño"
    assert pt4_watcher.poll() == [("1", "OOP", "ok")]
    fields, img = uploads[0]
    assert fields["categorias"] == "[11]"
    assert fields["duda"] == "¿check o bet?" and fields["correccion"] == "LISH bet pequeño"
    assert img.name == "1.png" and img.exists()          # imagen generada, no captura
    assert pt4_watcher.poll() == []                       # ya subida: no se repite


def test_pt4_varias_etiquetas_una_mano_con_varias_categorias(pt4):
    hands, uploads = pt4
    hands["1"].update(nota="duda", tags=["3BetPots", "OOP"])
    pt4_watcher.poll()
    assert [f["categorias"] for f, _ in uploads] == ["[5]", "[11]"]   # 2ª = 409, añade categoría


def test_pt4_ignora_etiquetas_sin_categoria(pt4, monkeypatch):
    hands, uploads = pt4
    hands["1"].update(nota="duda", tags=["Fish", "OOP"])
    monkeypatch.setattr(settings, "PT4_ETIQUETAS", ["Fish", "OOP"])
    pt4_watcher.poll()
    assert [f["categorias"] for f, _ in uploads] == ["[11]"]


def test_pt4_mano_del_modo_carpetas_no_se_toca(pt4):
    hands, uploads = pt4
    hands["1"]["nota"] = "duda"
    state.mark(Path("Hand_Review/OOP/1.png"), "1", "ok")
    pt4_watcher.poll()
    assert uploads == [] and state.pt4_get("1", "OOP")[0] == "carpeta"


def test_pt4_mano_antigua_no_se_sube(pt4):
    hands, uploads = pt4
    hands["1"].update(nota="duda", fecha=datetime(2026, 11, 21, 23, 59))
    with pytest.raises(pipeline.TooOld):
        pipeline.process_pt4("1", "OOP")
    assert uploads == [] and state.pt4_get("1", "OOP")[0] == "descartada"


def test_pt4_dry_run_no_sube_ni_guarda(pt4):
    hands, uploads = pt4
    hands["1"]["nota"] = "duda"
    assert pt4_watcher.poll(dry_run=True) == [("1", "OOP", "dry-run")]
    assert uploads == [] and state.pt4_get("1", "OOP") is None
    assert (settings.GENERATED_DIR / "1.png").exists()
