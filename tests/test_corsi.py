# Parte Corsi (audit B3): albero di Esplora (/api/tree), trasposizioni e conflitti, "Ripassa adesso"
# (/api/review_now), gruppi di corsi e capitoli, export ad albero (merge / onechapter).
import io
from datetime import datetime, timedelta

import chess.pgn


def _ids(app, course=None, chapter=None):
    return sorted(vid for vid, v in app.load_data().items()
                  if (course is None or v['course'] == course) and (chapter is None or v['chapter'] == chapter))


def _by_moves(app):
    """{'e2e4 e7e5 ...': id}: per ritrovare una linea dalle sue mosse."""
    return {' '.join(m['uci'] for m in v['moves']): vid for vid, v in app.load_data().items()}


def _tree(client, path=(), **kw):
    r = client.post('/api/tree', json=dict(path=list(path), **kw))
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _post(client, url, **body):
    return client.post(url, json=body)


def _games(text):
    out, f = [], io.StringIO(text)
    while True:
        g = chess.pgn.read_game(f)
        if g is None:
            return out
        out.append(g)


def _export(client, **params):
    r = client.get('/api/export', query_string=params)
    assert r.status_code == 200
    return r


def _learn(client, vid, quality=5):
    r = _post(client, '/api/review', id=vid, quality=quality)
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


# ----------------------------------------------------------------------------- /api/tree

def test_albero_figli_conteggi_e_percentuali(client, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 *\n\n1. e4 c5 2. Nf3 *\n\n1. e4 e6 *\n\n1. d4 d5 *', course='A', perspective='white')
    root = _tree(client)
    assert root['ply'] == 0 and root['turn'] == 'w'
    assert [(c['san'], c['count'], c['pct']) for c in root['children']] == [('e4', 3, 75), ('d4', 1, 25)]
    after = _tree(client, ['e2e4'])
    assert after['ply'] == 1 and after['turn'] == 'b' and after['path'] == ['e2e4']
    assert sorted(c['san'] for c in after['children']) == ['c5', 'e5', 'e6']
    assert all(c['count'] == 1 for c in after['children'])
    # la linea 1.e4 e6 finisce qui sotto
    ends = _tree(client, ['e2e4', 'e7e6'])
    assert ends['children'] == [] and ends['ends_count'] == 1 and ends['ends'][0]['course'] == 'A'


def test_albero_percorso_illegale_si_ferma(client, import_pgn):
    import_pgn('1. e4 e5 *', course='A')
    d = _tree(client, ['e2e4', 'e2e4', 'g1f3'])
    assert d['path'] == ['e2e4'] and d['ply'] == 1
    assert [c['san'] for c in d['children']] == ['e5']


def test_albero_buco_quando_tocca_a_te(client, import_pgn):
    # Bianco: dopo 1.e4 c5 la linea finisce e tocca al Bianco: e' un buco del repertorio
    import_pgn('1. e4 e5 2. Nf3 *\n\n1. e4 c5 *', course='A', perspective='white')
    hole = _tree(client, ['e2e4', 'c7c5'], perspective='white')
    assert hole['is_hole'] is True
    # dove la linea continua non e' un buco; senza colore non si dice mai
    assert _tree(client, ['e2e4', 'e7e5'], perspective='white')['is_hole'] is False
    assert _tree(client, ['e2e4', 'c7c5'])['is_hole'] is False


def test_albero_filtra_per_corso_e_colore(client, import_pgn):
    import_pgn('1. e4 e5 *', course='Bianco', perspective='white')
    import_pgn('1. d4 Nf6 *', course='Nero', perspective='black')
    assert [c['san'] for c in _tree(client)['children']] == ['e4', 'd4']
    assert [c['san'] for c in _tree(client, course='Nero')['children']] == ['d4']
    assert [c['san'] for c in _tree(client, perspective='white')['children']] == ['e4']
    assert [c['san'] for c in _tree(client, perspective='black')['children']] == ['d4']


def test_albero_trasposizione_e_raggiunta_da(client, import_pgn):
    import_pgn('1. d4 Nf6 2. c4 e6 3. Nc3 *\n\n1. c4 e6 2. d4 Nf6 3. Nf3 *', course='A', perspective='white')
    d = _tree(client, ['d2d4', 'g8f6', 'c2c4', 'e7e6'])
    assert d['reached_by'] == 2 and d['transposition'] is True
    assert sorted(c['san'] for c in d['children']) == ['Nc3', 'Nf3']
    # stessa posizione raggiunta dall'altro ordine di mosse: stessi figli
    d2 = _tree(client, ['c2c4', 'e7e6', 'd2d4', 'g8f6'])
    assert sorted(c['san'] for c in d2['children']) == ['Nc3', 'Nf3']
    # una posizione raggiunta in un solo modo non e' una trasposizione
    one = _tree(client, ['d2d4'])
    assert one['reached_by'] == 1 and one['transposition'] is False


def test_albero_si_aggiorna_dopo_un_import(client, import_pgn):
    import_pgn('1. e4 e5 *', course='A')
    assert [c['san'] for c in _tree(client)['children']] == ['e4']   # ora l'indice e' in cache
    import_pgn('1. d4 d5 *', course='A')
    assert sorted(c['san'] for c in _tree(client)['children']) == ['d4', 'e4']


# ----------------------------------------------------------------------------- /api/transpositions

def test_trasposizioni_e_conflitti(client, import_pgn):
    # stessa posizione da due ordini di mosse; il Bianco ci gioca due mosse diverse -> conflitto
    import_pgn('1. d4 Nf6 2. c4 e6 3. Nc3 *\n\n1. c4 e6 2. d4 Nf6 3. Nf3 *\n\n1. e4 e5 *', course='A', perspective='white')
    d = client.get('/api/transpositions').get_json()
    assert d['total'] == 1
    [t] = d['transpositions']
    assert t['turn'] == 'w' and t['reached_count'] == 2 and t['conflict'] is True
    assert sorted(t['continuations']) == ['Nc3', 'Nf3']
    assert sorted(x['ply'] for x in t['reached_by']) == [4, 4]


def test_trasposizione_senza_conflitto(client, import_pgn):
    import_pgn('1. d4 Nf6 2. c4 e6 3. Nc3 *\n\n1. c4 e6 2. d4 Nf6 3. Nc3 *', course='A', perspective='white')
    [t] = client.get('/api/transpositions').get_json()['transpositions']
    assert t['conflict'] is False and t['continuations'] == ['Nc3']


def test_trasposizioni_prima_i_conflitti_e_filtro_colore(client, import_pgn):
    import_pgn('1. d4 Nf6 2. c4 e6 3. Nc3 *\n\n1. c4 e6 2. d4 Nf6 3. Nc3 *', course='W1', perspective='white')
    import_pgn('1. e4 c5 2. Nf3 d6 3. d4 *\n\n1. Nf3 d6 2. e4 c5 3. c3 *', course='W2', perspective='white')
    import_pgn('1. d4 d5 2. c4 e6 3. Nc3 Nf6 *\n\n1. c4 e6 2. d4 d5 3. Nc3 Be7 *', course='N', perspective='black')
    items = client.get('/api/transpositions').get_json()['transpositions']
    assert [x['conflict'] for x in items] == sorted((x['conflict'] for x in items), reverse=True)
    assert items[0]['conflict'] is True
    white = client.get('/api/transpositions', query_string={'perspective': 'white'}).get_json()['transpositions']
    black = client.get('/api/transpositions', query_string={'perspective': 'black'}).get_json()['transpositions']
    assert len(white) == 2 and len(black) == 2
    assert all(x['reached_by'][0]['course'] in ('W1', 'W2') for x in white)
    # Nero: dopo 2...e6 / 2...d5 tocca al Bianco (una sola mossa, 3.Nc3); dopo 3.Nc3 il Nero gioca
    # due mosse diverse (Nf6 e Be7): il conflitto e' suo e viene per primo
    assert [(x['turn'], x['conflict']) for x in black] == [('b', True), ('w', False)]
    assert sorted(black[0]['continuations']) == ['Be7', 'Nf6']
    only_w1 = client.get('/api/transpositions', query_string={'course': 'W1'}).get_json()
    assert only_w1['total'] == 1 and only_w1['transpositions'][0]['reached_by'][0]['course'] == 'W1'


# ----------------------------------------------------------------------------- /api/review_now

def test_ripassa_adesso_solo_linee_imparate_del_corso(client, import_pgn, app):
    import_pgn('1. e4 e5 *\n\n1. e4 c5 *\n\n1. e4 e6 *', course='A')
    import_pgn('1. d4 d5 *', course='B')
    a1, a2, a3 = _ids(app, 'A')
    [b1] = _ids(app, 'B')
    for vid in (a1, a2, b1):
        _learn(client, vid)               # imparate, prossimo ripasso tra giorni
    _post(client, '/api/pause', ids=[a2], paused=True)
    before = app.load_data()
    r = _post(client, '/api/review_now', course='A').get_json()
    assert r == {'success': True, 'count': 1}   # a1: a2 e' in pausa, a3 mai studiata, b1 in un altro corso
    after = app.load_data()
    assert datetime.fromisoformat(after[a1]['srs']['next_review']) <= datetime.now()
    # la cadenza non cambia: solo la data
    for k in ('rep', 'ease', 'interval'):
        assert after[a1]['srs'].get(k) == before[a1]['srs'].get(k)
    assert after[a2]['srs'] == before[a2]['srs'] and after[b1]['srs'] == before[b1]['srs']
    assert after[a3]['srs'] == before[a3]['srs']
    due = client.get('/api/due').get_json()
    assert a1 in due['review'] and b1 not in due['review'] and a3 in due['learn']
    # gia' da ripassare: la seconda volta non conta niente
    assert _post(client, '/api/review_now', course='A').get_json()['count'] == 0


def test_ripassa_adesso_un_capitolo_e_ids(client, import_pgn, app):
    import_pgn('[Chapter "Uno"]\n\n1. e4 e5 *\n\n[Chapter "Due"]\n\n1. d4 d5 *', course='A')
    [uno] = _ids(app, 'A', 'Uno')
    [due] = _ids(app, 'A', 'Due')
    _learn(client, uno)
    _learn(client, due)
    assert _post(client, '/api/review_now', course='A', chapter='Due').get_json()['count'] == 1
    review = client.get('/api/due').get_json()['review']
    assert due in review and uno not in review
    assert _post(client, '/api/review_now', ids=[uno, 'non-esiste']).get_json()['count'] == 1
    assert uno in client.get('/api/due').get_json()['review']


def test_ripassa_adesso_senza_corso_400(client):
    r = _post(client, '/api/review_now')
    assert r.status_code == 400 and r.get_json()['success'] is False


def test_ripassa_adesso_un_gruppo(client, import_pgn, app):
    import_pgn('1. e4 e5 *', course='A')
    import_pgn('1. d4 d5 *', course='B')
    import_pgn('1. c4 e5 *', course='C')
    for vid in _ids(app):
        _learn(client, vid)
    _post(client, '/api/groups', action='set', course='A', groups=['Torneo'])
    _post(client, '/api/groups', action='set', course='B', groups=['Torneo/Nero'])
    assert _post(client, '/api/review_now', group='Torneo').get_json()['count'] == 2   # sottogruppi compresi
    review = client.get('/api/due').get_json()['review']
    assert set(review) == set(_ids(app, 'A') + _ids(app, 'B'))


# ----------------------------------------------------------------------------- gruppi

def _groups(client):
    return client.get('/api/due').get_json()['groups']


def test_gruppi_crea_assegna_rinomina_sciogli(client, import_pgn):
    import_pgn('1. e4 e5 *', course='A')
    import_pgn('1. d4 d5 *', course='B')
    g = _post(client, '/api/groups', action='create', path=' Attivi / Siciliana ').get_json()['groups']
    assert 'Attivi/Siciliana' in g['paths']
    _post(client, '/api/groups', action='set', course='A', groups=['Attivi/Siciliana', 'Bianco'])
    _post(client, '/api/groups', action='set', course='B', groups=['Attivi'])
    g = _groups(client)
    assert g['courses'] == {'A': ['Attivi/Siciliana', 'Bianco'], 'B': ['Attivi']}
    # rinomina: si spostano anche i sottogruppi
    g = _post(client, '/api/groups', action='rename', old='Attivi', new='Torneo').get_json()['groups']
    assert g['courses'] == {'A': ['Bianco', 'Torneo/Siciliana'], 'B': ['Torneo']}
    assert not any(p.startswith('Attivi') for p in g['paths'])
    # sciogli: quello che c'era dentro sale di un livello
    g = _post(client, '/api/groups', action='delete', path='Torneo').get_json()['groups']
    assert g['courses'] == {'A': ['Bianco', 'Siciliana']}   # B era nel gruppo sciolto: ora fuori dai gruppi
    assert 'Torneo' not in g['paths']


def test_gruppi_nomi_non_validi(client):
    assert _post(client, '/api/groups', action='create', path=' / ').status_code == 400
    _post(client, '/api/groups', action='create', path='A')
    # un gruppo non si sposta dentro se stesso
    assert _post(client, '/api/groups', action='rename', old='A', new='A/B').status_code == 400
    assert _post(client, '/api/groups', action='boh').status_code == 400
    assert _post(client, '/api/groups', action='set', groups=['A']).status_code == 400


def test_gruppi_di_capitoli_filtrano_albero_ed_export(client, import_pgn):
    import_pgn('[Chapter "Aperte"]\n\n1. e4 e5 *\n\n[Chapter "Siciliana"]\n\n1. e4 c5 *', course='A')
    import_pgn('1. d4 d5 *', course='B')
    _post(client, '/api/groups', action='set', course='A', chapter='Siciliana', groups=['Sic'])
    _post(client, '/api/groups', action='set', course='B', groups=['Sic'])
    assert _groups(client)['chapters'] == {'A': {'Siciliana': ['Sic']}}
    # albero del gruppo: il capitolo Siciliana di A e tutto B, non le Aperte
    root = _tree(client, group='Sic')
    assert sorted(c['san'] for c in root['children']) == ['d4', 'e4']
    assert [c['san'] for c in _tree(client, ['e2e4'], group='Sic')['children']] == ['c5']
    r = _export(client, group='Sic')
    assert r.headers['X-Export-Count'] == '2'
    firsts = sorted(next(iter(g.mainline_moves())).uci() for g in _games(r.get_data(as_text=True)))
    assert firsts == ['d2d4', 'e2e4']


def test_gruppi_set_corso_con_capitoli_sostituisce(client, import_pgn):
    import_pgn('[Chapter "Uno"]\n\n1. e4 e5 *\n\n[Chapter "Due"]\n\n1. d4 d5 *', course='A')
    _post(client, '/api/groups', action='set', course='A', chapter='Uno', groups=['X'])
    _post(client, '/api/groups', action='set', course='A', groups=[], chapters={'Due': ['Y']})
    g = _groups(client)
    assert g['chapters'] == {'A': {'Due': ['Y']}} and 'A' not in g['courses']


# ----------------------------------------------------------------------------- export ad albero

def test_export_albero_rami_e_linea_principale(client, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *\n\n1. e4 e5 2. Nf3 Nf6 *\n\n1. e4 c5 *', course='A')
    r = _export(client, merge=1)
    assert r.headers['X-Export-Count'] == '1'
    [g] = _games(r.get_data(as_text=True))
    # la linea piu' lunga e' la principale
    assert [m.uci() for m in g.mainline_moves()] == ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6']
    after_e4 = g.variations[0]
    assert [n.move.uci() for n in after_e4.variations] == ['e7e5', 'c7c5']
    after_nf3 = after_e4.variations[0].variations[0]
    assert [n.move.uci() for n in after_nf3.variations] == ['b8c6', 'g8f6']
    assert g.headers['Course'] == 'A' and g.headers['Perspective'] == 'white'


def test_export_albero_un_game_per_capitolo_o_uno_per_corso(client, import_pgn):
    import_pgn('[Chapter "Uno"]\n\n1. e4 e5 *\n\n[Chapter "Due"]\n\n1. d4 d5 *', course='A')
    per_chap = _games(_export(client, merge=1).get_data(as_text=True))
    assert sorted(g.headers['Chapter'] for g in per_chap) == ['Due', 'Uno']
    r = _export(client, onechapter=1)          # implica merge
    [g] = _games(r.get_data(as_text=True))
    assert g.headers['Event'] == 'A' and g.headers['Chapter'] == 'A'
    assert sorted(n.move.uci() for n in g.variations) == ['d2d4', 'e2e4']


def test_export_albero_posizioni_di_partenza_diverse_separate(client, import_pgn):
    fen = '6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1'
    import_pgn('1. e4 e5 *', course='A')
    import_pgn('[SetUp "1"]\n[FEN "%s"]\n[Chapter "Generale"]\n\n1. Rd8# *' % fen, course='A')
    games = _games(_export(client, merge=1).get_data(as_text=True))
    assert len(games) == 2
    by_fen = {g.headers.get('FEN', ''): g for g in games}
    assert [m.uci() for m in by_fen[fen].mainline_moves()] == ['d1d8']
    assert [m.uci() for m in by_fen[''].mainline_moves()] == ['e2e4', 'e7e5']


def test_export_albero_strip_e_commenti(client, import_pgn):
    import_pgn('1. e4 {centro} e5 2. Nf3 *\n\n1. e4 {altro commento} e5 2. Bc4 *', course='A')
    text = _export(client, merge=1).get_data(as_text=True)
    assert 'centro' in text and 'altro commento' not in text   # sulla mossa condivisa il primo commento
    clean = _export(client, merge=1, strip=1).get_data(as_text=True)
    assert '{' not in clean and 'Course' not in clean
    [g] = _games(clean)
    assert len(g.variations[0].variations[0].variations) == 2   # i rami restano anche senza commenti


def test_export_albero_reimport_ricrea_le_linee(app, client, import_pgn, tmp_path, monkeypatch):
    import_pgn('1. e4 e5 2. Nf3 Nc6 *\n\n1. e4 e5 2. Bc4 *\n\n1. e4 c5 *', course='A')
    lines = set(_by_moves(app))
    text = _export(client, merge=1).get_data(as_text=True)
    for name in ('DATA_FILE', 'PROGRESS_FILE'):
        monkeypatch.setattr(app, name, str(tmp_path / ('nuovo_' + name.lower())))
    res = import_pgn(text, tree=True)
    assert res['imported'] == 3
    assert set(_by_moves(app)) == lines
    assert {v['course'] for v in app.load_data().values()} == {'A'}
