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
    assert s['ease'] == pytest.approx(2.35)


# --- M2: errore grave = intervallo accorciato, non ripartenza da zero ---

def test_errore_grave_su_linea_lunga_accorcia_a_un_terzo(app):
    s = app.update_srs({'rep': 8, 'interval': 180, 'ease': 2.5}, 1)
    assert s['interval'] == 54                     # 180 x 0.3
    assert s['rep'] == 8                           # resta consolidata
    assert _days_until(s) == pytest.approx(54, abs=0.01)
    assert s['ease'] == pytest.approx(2.3)
    # il ripasso dopo riparte da 54 x facilita', non da 6 ore / 1 / 3 / 7 giorni
    s = app.update_srs(s, 4)
    assert s['interval'] == round(54 * 2.3)


def test_errore_grave_minimo_un_giorno(app):
    for srs in ({'rep': 1, 'interval': 0.25, 'ease': 2.5}, {'rep': 0, 'interval': 10 / 1440, 'ease': 2.5}, {}):
        s = app.update_srs(srs, 0)
        assert s['interval'] == 1
        assert 0.99 < _days_until(s) <= 1.0001     # domani, non fra 10 minuti


def test_errore_su_intervallo_breve_riprende_dai_passi(app):
    # 7 giorni -> 2 giorni, poi i passi brevi da li': 3, 7, poi x facilita'
    s = app.update_srs({'rep': 4, 'interval': 7, 'ease': 2.5}, 1)
    assert s['interval'] == 2
    seq = []
    for _ in range(3):
        s = app.update_srs(s, 4)
        seq.append(s['interval'])
    assert seq[:2] == [3, 7]
    assert seq[2] == round(7 * s['ease'])


def test_errore_non_rende_la_linea_di_nuovo_da_imparare(app):
    v = {'srs': app.new_srs(), 'stats': app.default_stats()}
    app.apply_review(v, 5)
    app.apply_review(v, 1)
    assert v['srs']['rep'] > 0
    assert not app.mai_studiata(v)


# --- M2: facilita' che recupera ---

def test_facilita_recupera_dopo_due_errori(app):
    s = {'rep': 8, 'interval': 100, 'ease': 2.5}
    s = app.update_srs(s, 1)
    s = app.update_srs(s, 1)
    assert s['ease'] == pytest.approx(2.1)        # prima: 2.5 - 0.54 - 0.54 = 1.42
    for _ in range(8):
        s = app.update_srs(s, 4)
    assert s['ease'] == pytest.approx(2.5)        # Ricordata: +0.05 fino a 2.5
    s = app.update_srs(s, 4)
    assert s['ease'] == pytest.approx(2.5)        # non oltre col solo "Ricordata"


def test_facilita_bloccata_al_minimo_dai_dati_vecchi_risale(app):
    s = app.update_srs({'rep': 6, 'interval': 20, 'ease': 1.3}, 5)
    assert s['ease'] == pytest.approx(1.4)
    s = app.update_srs({'rep': 6, 'interval': 20, 'ease': 1.3}, 4)
    assert s['ease'] == pytest.approx(1.35)


def test_dati_vecchi_in_riapprendimento_restano_validi(app):
    # linea sbagliata con la 1.1.5: rep 0, intervallo 10 minuti. Il ripasso giusto riparte dai passi.
    s = app.update_srs({'rep': 0, 'interval': 10 / 1440, 'ease': 1.96}, 5)
    assert (s['rep'], s['interval']) == (1, 0.25)


def test_facilita_non_scende_sotto_1_3(app):
    s = {'ease': 1.45}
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
    assert v['srs']['interval'] == 1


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
