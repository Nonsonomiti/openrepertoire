# Motore di ripetizione spaziata: update_srs (SM-2 con passi brevi) e apply_review (statistiche).
from datetime import datetime, timedelta

import pytest


def _days_until(srs):
    return (datetime.fromisoformat(srs['next_review']) - datetime.now()).total_seconds() / 86400


def test_prima_volta_corretta_passo_di_6_ore(app):
    s = app.update_srs({}, 5)
    assert s['rep'] == 1
    assert s['interval'] == 0.25
    assert _days_until(s) == pytest.approx(0.25, abs=0.01)


def _sequenza(app, q, n=9):
    s, seq = {}, []
    for _ in range(n):
        s = app.update_srs(s, q)
        seq.append(s['interval'])
    return s, seq


def test_linea_sempre_ricordata_segue_i_passi_e_si_ferma_al_tetto(app):
    # "Ricordata" (4): passi brevi 6h, 1g, 3g, 7g, poi intervallo x facilita' 2.5, tetto a 180 giorni
    s, seq = _sequenza(app, 4)
    assert seq == [0.25, 1, 3, 7, 18, 45, 112, 180, 180]
    assert s['rep'] == 9
    assert s['ease'] == pytest.approx(2.5)   # qualita' 4 non cambia la facilita'


def test_linea_sempre_facile_cresce_piu_in_fretta(app):
    # "Facile" (5): la facilita' sale di 0.1 a ogni ripasso, il tetto arriva prima
    _, seq = _sequenza(app, 5)
    assert seq == [0.25, 1, 3, 7, 20, 60, 180, 180, 180]


def test_qualita_5_aumenta_la_facilita(app):
    assert app.update_srs({'ease': 2.5}, 5)['ease'] == pytest.approx(2.6)


def test_qualita_3_riduce_la_facilita_ma_avanza(app):
    s = app.update_srs({'rep': 2, 'interval': 1, 'ease': 2.5}, 3)
    assert s['rep'] == 3
    assert s['interval'] == 3
    assert s['ease'] == pytest.approx(2.36)


def test_errore_grave_azzera_e_torna_fra_10_minuti(app):
    s = app.update_srs({'rep': 6, 'interval': 141, 'ease': 2.5}, 1)
    assert s['rep'] == 0
    assert s['interval'] == pytest.approx(10 / 1440)
    mins = _days_until(s) * 1440
    assert 9.5 < mins <= 10.01   # non "adesso": esce dalla lista di oggi
    assert s['ease'] < 2.5


def test_dopo_un_errore_si_riparte_dai_passi_brevi(app):
    s = app.update_srs({'rep': 6, 'interval': 141, 'ease': 2.5}, 0)
    s = app.update_srs(s, 4)
    assert (s['rep'], s['interval']) == (1, 0.25)


def test_facilita_non_scende_sotto_1_3(app):
    s = {'ease': 1.35}
    for _ in range(5):
        s = app.update_srs(s, 0)
    assert s['ease'] == pytest.approx(1.3)


def test_intervallo_lungo_cresce_con_la_facilita_e_resta_intero(app):
    s = app.update_srs({'rep': 5, 'interval': 20, 'ease': 2.0}, 4)
    assert s['interval'] == 40
    assert isinstance(s['interval'], int)


def test_update_srs_non_modifica_il_dizionario_passato(app):
    old = {'rep': 2, 'interval': 1, 'ease': 2.5, 'next_review': 'x'}
    app.update_srs(old, 5)
    assert old == {'rep': 2, 'interval': 1, 'ease': 2.5, 'next_review': 'x'}


def test_apply_review_aggiorna_statistiche(app):
    v = {}
    app.apply_review(v, 5)
    app.apply_review(v, 1)
    st = v['stats']
    assert (st['reviews'], st['correct'], st['lapses'], st['last_quality']) == (2, 1, 1, 1)
    assert [h['q'] for h in st['history']] == [5, 1]
    assert v['srs']['rep'] == 0


def test_apply_review_tiene_solo_le_ultime_20(app):
    v = {}
    for q in range(25):
        app.apply_review(v, 5 if q % 2 else 4)
    assert len(v['stats']['history']) == 20
    assert v['stats']['reviews'] == 25


def test_api_review_salva_su_disco(app, client, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 *', course='C')
    vid = next(iter(app.load_data()))
    r = client.post('/api/review', json={'id': vid, 'quality': 5})
    assert r.status_code == 200, r.get_data(as_text=True)
    saved = app.load_data()[vid]
    assert saved['srs']['rep'] == 1
    assert saved['stats']['reviews'] == 1
    assert datetime.fromisoformat(saved['srs']['next_review']) > datetime.now() + timedelta(hours=5)
