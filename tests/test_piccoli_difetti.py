# Piccoli difetti della parte Corsi (audit B4-B9): impostazioni nel menu del tema, linee con FEN in
# Esplora, "aggiorna corso" all'import, messaggio per i PGN troppo grandi, varianti piu' difficili per
# errori recenti, chiave delle note a 4 campi.
import re
from datetime import datetime

import chess

FEN_FINALE = '8/8/8/4k3/8/8/4P3/4K3 w - - 0 1'
PGN_FEN = ('[Event "Finale"]\n[SetUp "1"]\n[FEN "%s"]\n\n1. Kd2 Kd5 2. Kd3 *\n\n'
           '[Event "Finale bis"]\n[SetUp "1"]\n[FEN "%s"]\n\n1. Kf2 Kf4 *\n') % (FEN_FINALE, FEN_FINALE)
PGN_APERTURA = '[Event "Italiana"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 *\n'

V1 = ('[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 *\n\n'
      '[Event "B"]\n\n1. d4 d5 2. c4 *\n\n'
      '[Event "C"]\n\n1. c4 e5 *\n')
# versione 2: A uguale ma con un commento nuovo, B uguale, C tolta, D nuova
V2 = ('[Event "A"]\n\n1. e4 e5 2. Nf3 { Il cavallo attacca e5. } Nc6 *\n\n'
      '[Event "B"]\n\n1. d4 d5 2. c4 *\n\n'
      '[Event "D"]\n\n1. Nf3 d5 *\n')


def titles(app, course):
    return sorted(v['title'] for v in app.load_data().values() if v.get('course') == course)


# ---------- B4: impostazioni grafiche nel menu del tema ----------

def test_impostazioni_nel_menu_del_tema(client):
    html = client.get('/').get_data(as_text=True)
    menu = html[html.index('id="theme-list"'):html.index('</header>')]
    for el in ('board-theme-select', 'piece-set-select', 'board-size-slider', 'anim-speed-slider',
               'sound-toggle', 'skip-toggle', 'new-per-day'):
        assert 'id="%s"' % el in menu, el
        assert html.count('id="%s"' % el) == 1, el     # non piu' anche nel Repertorio
    assert 'theme-content' not in html


# ---------- B5: linee con FEN di partenza in Esplora ----------

def test_esplora_elenca_le_posizioni_proprie(client, import_pgn):
    import_pgn(PGN_FEN, course='Finali', perspective='white')
    import_pgn(PGN_APERTURA, course='Aperture', perspective='white')
    root = client.post('/api/tree', json={'path': [], 'perspective': 'white'}).get_json()
    assert root['start'] is None
    assert [c['san'] for c in root['children']] == ['e4']
    assert root['starts_count'] == 1
    st = root['starts'][0]
    assert st['count'] == 2 and st['course'] == 'Finali' and st['turn'] == 'w'
    assert st['fen'] == chess.Board(FEN_FINALE).fen()

    d = client.post('/api/tree', json={'path': [], 'start': st['fen'], 'perspective': 'white'}).get_json()
    assert d['start'] == st['fen'] and d['fen'] == st['fen']
    assert sorted(c['san'] for c in d['children']) == ['Kd2', 'Kf2']
    assert d['starts'] == []   # l'elenco serve solo alla radice
    d2 = client.post('/api/tree', json={'path': ['e1d2', 'e5d5'], 'start': st['fen'],
                                        'perspective': 'white'}).get_json()
    assert d2['ply'] == 2 and [c['san'] for c in d2['children']] == ['Kd3']


def test_esplora_start_non_valido_torna_alla_posizione_iniziale(client, import_pgn):
    import_pgn(PGN_APERTURA, course='Aperture')
    d = client.post('/api/tree', json={'path': [], 'start': 'non un fen'}).get_json()
    assert d['start'] is None and d['fen'] == chess.STARTING_FEN


def test_esplora_starts_rispetta_il_filtro_del_corso(client, import_pgn):
    import_pgn(PGN_FEN, course='Finali')
    d = client.post('/api/tree', json={'path': [], 'course': 'Altro'}).get_json()
    assert d['starts'] == []


# ---------- B6: aggiorna corso all'import ----------

def test_aggiorna_corso_anteprima_non_salva(client, import_pgn, app):
    import_pgn(V1, course='Corso')
    r = import_pgn(V2, course='Corso', update=True, dry_run=True)
    assert r['dry_run'] is True
    assert (r['imported'], r['removed'], r['already'], r['annotated']) == (1, 1, 2, 1)
    assert r['removed_titles'] == ['C']
    assert titles(app, 'Corso') == ['A', 'B', 'C']   # niente salvato


def test_aggiorna_corso_tiene_i_ripassi_e_mette_nel_cestino(client, import_pgn, app):
    import_pgn(V1, course='Corso')
    data = app.load_data()
    vid_a = next(k for k, v in data.items() if v['title'] == 'A')
    client.post('/api/review', json={'id': vid_a, 'quality': 5})
    client.post('/api/set_chapter', json={'id': vid_a, 'chapter': 'Il mio capitolo'})
    srs_a = app.load_data()[vid_a]['srs']

    r = import_pgn(V2, course='Corso', update=True)
    assert (r['imported'], r['removed'], r['annotated']) == (1, 1, 1)
    assert r['trash']
    data = app.load_data()
    assert data[vid_a]['srs'] == srs_a                          # la cadenza resta
    assert data[vid_a]['stats']['reviews'] == 1
    assert any('cavallo' in (m.get('comment') or '') for m in data[vid_a]['moves'])   # commento nuovo
    assert data[vid_a]['chapter'] == 'Il mio capitolo'           # il capitolo scelto da te resta
    assert titles(app, 'Corso') == ['A', 'B', 'D']

    # la linea tolta e' nel cestino e si ripristina
    items = client.get('/api/trash').get_json()['items']
    assert items[0]['kind'] == 'update' and items[0]['count'] == 1
    client.post('/api/trash/restore', json={'id': r['trash']})
    assert 'C' in titles(app, 'Corso')


def test_aggiorna_corso_senza_differenze(import_pgn, app):
    import_pgn(V1, course='Corso')
    r = import_pgn(V1, course='Corso', update=True, dry_run=True)
    assert (r['imported'], r['removed'], r['annotated']) == (0, 0, 0)


def test_aggiorna_corso_non_tocca_gli_altri_corsi(import_pgn, app):
    import_pgn(V1, course='Corso')
    import_pgn(PGN_APERTURA, course='Altro')
    import_pgn(V2, course='Corso', update=True)
    assert titles(app, 'Altro') == ['Italiana']


def test_import_normale_non_toglie_niente(import_pgn, app):
    import_pgn(V1, course='Corso')
    r = import_pgn(V2, course='Corso')
    assert 'removed' not in r
    assert titles(app, 'Corso') == ['A', 'B', 'C', 'D']


# ---------- B7: PGN oltre il limite ----------

def test_pgn_troppo_grande_dice_il_limite(client, app, monkeypatch):
    monkeypatch.setitem(app.app.config, 'MAX_CONTENT_LENGTH', 1024)
    r = client.post('/api/import', json={'pgn': 'x' * 5000, 'course': 'Grosso'})
    assert r.status_code == 413
    j = r.get_json()
    assert j['success'] is False and ('troppo grande' in j['error'] or 'too large' in j['error'])


# ---------- B8: varianti piu' difficili per errori recenti ----------

def _hist(qs):
    return [{'date': datetime.now().isoformat(), 'q': q} for q in qs]


def test_hardness_conta_gli_errori_recenti(app):
    vecchia = {'reviews': 200, 'lapses': 10, 'history': _hist([5] * 20)}   # errori lontani, ora la sa
    nuova = {'reviews': 4, 'lapses': 3, 'history': _hist([1, 1, 5, 1])}
    assert app._hardness(vecchia) is None
    h = app._hardness(nuova)
    assert h['errors'] == 3 and h['reviews'] == 4 and h['rate'] == 75
    # pochi dati pesano meno: 1 su 1 non batte 4 su 6
    assert app._hardness({'history': _hist([1])})['score'] < app._hardness({'history': _hist([1, 1, 5, 1, 1, 5])})['score']
    # dati senza cronologia: i totali
    assert app._hardness({'reviews': 5, 'lapses': 2})['errors'] == 2


def test_stats_ordina_per_errori_recenti(client, import_pgn, app):
    import_pgn(V1, course='Corso')
    ids = {v['title']: k for k, v in app.load_data().items()}
    for q in [1, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5]:   # A: un errore lontano, poi sempre giusta
        client.post('/api/review', json={'id': ids['A'], 'quality': q})
    for q in [5, 1, 1]:                              # B: due errori adesso
        client.post('/api/review', json={'id': ids['B'], 'quality': q})
    hard = client.get('/api/stats').get_json()['hardest']
    assert [h['title'] for h in hard] == ['B']
    assert hard[0]['id'] == ids['B'] and hard[0]['rate'] == 67


# ---------- B9: chiave delle note a 4 campi, come nel client ----------

def test_chiave_note_quattro_campi(client):
    b = chess.Board()
    b.push_uci('e2e4')   # en passant non possibile: niente e3 nella chiave
    r = client.post('/api/notes', json={'fen': b.fen(), 'tags': ['idea'], 'text': 'x'}).get_json()
    notes = client.get('/api/notes').get_json()['notes']
    assert notes[0]['key'] == 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -'
    # stessa posizione scritta da chess.js (che mette e3): la stessa nota
    r = client.post('/api/notes', json={'fen': 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1',
                                        'tags': ['idea'], 'text': 'y'}).get_json()
    notes = client.get('/api/notes').get_json()['notes']
    assert len(notes) == 1 and notes[0]['text'] == 'y'


def test_note_key_del_client_usa_quattro_campi():
    import os
    js = open(os.path.join(os.path.dirname(__file__), '..', 'static', 'js', 'explore.js')).read()
    body = js[js.index('function noteKey'):]
    body = body[:body.index('\n}\n')]
    assert re.search(r'slice\(0, 4\)', body)
