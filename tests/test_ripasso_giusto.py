# Ripasso piu' giusto (audit M2-M4): valutazione in proporzione alle tue mosse, scadenze a giornata
# (fino alle 4 del mattino), coda ordinata per ritardo.
from datetime import datetime, timedelta

import pytest


# --- M2: qualita' dagli errori diviso le mosse interrogate ---

@pytest.mark.parametrize('errors, moves, q', [
    (0, 1, 5), (0, 30, 5),
    (1, 25, 4), (1, 10, 4),            # un errore in una linea lunga: ricordata
    (1, 9, 3), (1, 5, 3), (1, 1, 3),   # un errore solo non e' mai "dimenticata"
    (2, 25, 3), (2, 8, 3), (3, 12, 3),
    (2, 7, 1), (2, 5, 1), (4, 10, 1),
])
def test_qualita_dagli_errori(app, errors, moves, q):
    assert app.quality_from_errors(errors, moves) == q


def test_qualita_con_mosse_assurde(app):
    assert app.quality_from_errors(3, 0) == 1      # piu' errori che mosse: conta gli errori
    assert app.quality_from_errors(0, 0) == 5


def _line(import_pgn, app, pgn='1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *', course='C'):
    import_pgn(pgn, course=course)
    return next(vid for vid, v in app.load_data().items() if v['course'] == course)


def test_api_review_con_errori_e_mosse(client, import_pgn, app):
    vid = _line(import_pgn, app)
    r = client.post('/api/review', json={'id': vid, 'errors': 1, 'moves': 12})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert r.get_json()['quality'] == 4
    assert app.load_data()[vid]['stats']['last_quality'] == 4
    r = client.post('/api/review', json={'id': vid, 'errors': 3, 'moves': 5})
    assert r.get_json()['quality'] == 1


@pytest.mark.parametrize('body', [
    {}, {'errors': 1}, {'moves': 3}, {'errors': -1, 'moves': 3}, {'errors': True, 'moves': 3},
    {'errors': '1', 'moves': 3}, {'quality': 6}, {'quality': True},
])
def test_api_review_dati_non_validi(client, import_pgn, app, body):
    vid = _line(import_pgn, app)
    r = client.post('/api/review', json=dict(body, id=vid))
    assert r.status_code == 400


def test_api_review_accetta_ancora_quality(client, import_pgn, app):
    vid = _line(import_pgn, app)
    r = client.post('/api/review', json={'id': vid, 'quality': 5})
    assert r.status_code == 200
    assert r.get_json()['quality'] == 5


def test_finali_con_errori_e_mosse(client, app):
    p = app.load_personal()
    p['endgames']['k'] = {'fen': '8/8/8/8/8/8/8/K6k w - - 0 1', 'srs': app.new_srs(), 'stats': app.default_stats()}
    app.save_personal(p)
    r = client.post('/api/endgames/review', json={'id': 'k', 'errors': 1, 'moves': 20})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert r.get_json()['quality'] == 4


# --- M3: scadenza a fine giornata (le 4 del mattino) ---

def test_fine_giornata(app):
    assert app.day_end(datetime(2026, 12, 11, 10, 0)) == datetime(2026, 12, 12, 4, 0)
    assert app.day_end(datetime(2026, 12, 11, 23, 59)) == datetime(2026, 12, 12, 4, 0)
    assert app.day_end(datetime(2026, 12, 12, 1, 30)) == datetime(2026, 12, 12, 4, 0)   # notte: ancora "ieri"
    assert app.day_end(datetime(2026, 12, 12, 4, 0)) == datetime(2026, 12, 13, 4, 0)
    assert app.study_day(datetime(2026, 12, 12, 1, 30)).isoformat() == '2026-12-11'
    assert app.study_day(datetime(2026, 12, 12, 4, 0)).isoformat() == '2026-12-12'


def _srs(when, interval):
    return {'rep': 5, 'interval': interval, 'ease': 2.5, 'next_review': when.isoformat()}


def test_scade_in_giornata(app):
    now = datetime(2026, 12, 11, 8, 0)
    assert app.is_due(_srs(datetime(2026, 12, 11, 20, 0), 3), now)        # stasera: gia' oggi
    assert app.is_due(_srs(datetime(2026, 12, 12, 3, 0), 3), now)         # stanotte: ancora oggi
    assert not app.is_due(_srs(datetime(2026, 12, 12, 9, 0), 3), now)     # domani
    assert app.is_due(_srs(datetime(2026, 12, 10, 9, 0), 3), now)         # in ritardo


def test_passi_sotto_il_giorno_restano_all_ora_esatta(app):
    now = datetime(2026, 12, 11, 8, 0)
    assert not app.is_due(_srs(datetime(2026, 12, 11, 14, 0), 0.25), now)   # appena imparata: fra 6 ore
    assert app.is_due(_srs(datetime(2026, 12, 11, 7, 59), 0.25), now)


def test_dati_rotti_non_scadono(app):
    assert not app.is_due({})
    assert not app.is_due({'next_review': 'boh', 'interval': 3})


def _set_srs(app, vid, srs):
    prog = app.load_progress()
    e = app._entry(prog, vid)
    e['srs'] = srs
    e['stats'] = dict(e['stats'], reviews=3)
    prog[vid] = e
    app.save_progress(prog)


def test_api_due_mostra_le_linee_di_stasera(client, import_pgn, app):
    import_pgn('[Event "A"]\n\n1. e4 e5 *\n\n[Event "B"]\n\n1. d4 d5 *\n\n[Event "C"]\n\n1. c4 c5 *', course='C')
    a, b, c = sorted(app.load_data())
    now = datetime.now()
    end = app.day_end(now)
    _set_srs(app, a, _srs(end - timedelta(minutes=1), 3))     # entro fine giornata
    _set_srs(app, b, _srs(end + timedelta(minutes=1), 3))     # domani
    _set_srs(app, c, _srs(now + timedelta(minutes=5), 0.25))  # passo a ore: non ancora
    due = client.get('/api/due').get_json()['review']
    assert a in due
    assert b not in due and c not in due
    st = client.get('/api/stats').get_json()
    assert st['due_today'] == 1


def test_ripassa_adesso_non_conta_quelle_gia_di_oggi(client, import_pgn, app):
    import_pgn('[Event "A"]\n\n1. e4 e5 *\n\n[Event "B"]\n\n1. d4 d5 *', course='C')
    a, b = sorted(app.load_data())
    end = app.day_end()
    _set_srs(app, a, _srs(end - timedelta(minutes=1), 3))
    _set_srs(app, b, _srs(end + timedelta(days=3), 3))
    r = client.post('/api/review_now', json={'course': 'C'}).get_json()
    assert r['count'] == 1


# --- M4: coda per ritardo ---

def test_ritardo_relativo_all_intervallo(app):
    now = datetime(2026, 12, 11, 8, 0)
    breve = _srs(now - timedelta(days=3), 2)      # 3 giorni di ritardo su 2: 1.5
    lunga = _srs(now - timedelta(days=3), 100)    # 3 giorni su 100: 0.03
    assert app.overdue(breve, now) == pytest.approx(1.5)
    assert app.overdue(lunga, now) == pytest.approx(0.03)
    assert app.overdue(_srs(now + timedelta(hours=6), 3), now) < 0   # stasera: dopo tutte le scadute


def test_api_due_ordina_per_ritardo(client, import_pgn, app):
    import_pgn('[Event "A"]\n\n1. e4 e5 *\n\n[Event "B"]\n\n1. d4 d5 *\n\n[Event "C"]\n\n1. c4 c5 *', course='C')
    ids = sorted(app.load_data())
    now = datetime.now()
    _set_srs(app, ids[0], _srs(now - timedelta(days=1), 50))   # poco in ritardo
    _set_srs(app, ids[1], _srs(now - timedelta(days=4), 2))    # molto in ritardo
    _set_srs(app, ids[2], _srs(now - timedelta(days=2), 4))    # in mezzo
    due = client.get('/api/due').get_json()['review']
    assert due == [ids[1], ids[2], ids[0]]
