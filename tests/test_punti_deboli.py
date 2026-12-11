# Mappa dei punti deboli: errori per posizione (stats.pos in progress.json), /api/weak, allenamento su
# posizioni (/api/drill/result). Piu' un controllo che ogni testo dell'interfaccia abbia la traduzione.
import glob
import json
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), '..')

# Due linee col Nero che passano dalla stessa posizione dopo 1. e4 e5 2. Nf3 (tocca al Nero: Nc6)
DUE = ('[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *\n\n'
       '[Event "B"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *\n')


def _ids(app):
    return {v['title']: vid for vid, v in app.load_data().items()}


def _review(client, vid, missed, start=0, errors=None, moves=10):
    r = client.post('/api/review', json={'id': vid, 'errors': len(missed) if errors is None else errors,
                                         'moves': moves, 'missed': missed, 'from': start})
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def test_mosse_dell_utente(app):
    assert app.user_plies({'perspective': 'white', 'moves': [{'uci': 'e2e4'}] * 5}) == [0, 2, 4]
    assert app.user_plies({'perspective': 'black', 'moves': [{'uci': 'e2e4'}] * 5}) == [1, 3]
    assert app.user_plies({'perspective': 'white', 'moves': [{'uci': 'e2e4'}] * 5}, 2) == [2, 4]
    # da un FEN col Nero al tratto, col Nero: la prima mossa e' tua
    nero = {'perspective': 'black', 'startFen': '8/8/8/4k3/8/8/4P3/4K3 b - - 0 1', 'moves': [{'uci': 'e5e4'}] * 3}
    assert app.user_plies(nero) == [0, 2]
    # la mossa nulla non si chiede
    assert app.user_plies({'perspective': 'white', 'moves': [{'uci': '0000'}, {'uci': 'e7e5'}, {'uci': 'g1f3'}]}) == [2]


def test_ripasso_registra_gli_esiti_per_mossa(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    a = _ids(app)['A']
    _review(client, a, missed=[3])
    pos = app.load_data()[a]['stats']['pos']
    assert pos == {'1': ['e7e5', '0'], '3': ['b8c6', '1'], '5': ['a7a6', '0']}
    _review(client, a, missed=[], start=2)            # "salta l'inizio": la mossa 1 non e' stata chiesta
    pos = app.load_data()[a]['stats']['pos']
    assert pos['1'][1] == '0' and pos['3'][1] == '10' and pos['5'][1] == '00'


def test_senza_missed_niente_mappa(client, import_pgn, app):
    """Quando impari (valutazione {quality}) gli errori sono attesi: niente esiti per posizione."""
    import_pgn(DUE, course='C', perspective='black')
    a = _ids(app)['A']
    client.post('/api/review', json={'id': a, 'quality': 4})
    assert 'pos' not in app.load_data()[a]['stats']


def test_tiene_solo_gli_ultimi_esiti(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    a = _ids(app)['A']
    for _ in range(app.POS_KEEP + 3):
        _review(client, a, missed=[3])
    assert app.load_data()[a]['stats']['pos']['3'][1] == '1' * app.POS_KEEP


def test_due_non_manda_la_mappa(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    a = _ids(app)['A']
    _review(client, a, missed=[3])
    rep = client.get('/api/due').get_json()['repertoire']
    st = next(v for v in rep if v['id'] == a)['stats']
    assert st['reviews'] == 1 and 'pos' not in st


def test_posizione_condivisa_si_somma(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    ids = _ids(app)
    _review(client, ids['A'], missed=[3])
    _review(client, ids['B'], missed=[3, 5])
    items = client.get('/api/weak').get_json()['items']
    top = items[0]
    # 1. e4 e5 2. Nf3: due errori su due ripassi, in due linee
    assert top['errors'] == 2 and top['n'] == 2 and top['rate'] == 100 and top['lines'] == 2
    assert top['ply'] == 3 and top['last'] == 'g1f3' and top['perspective'] == 'black'
    assert [m['san'] for m in top['moves']] == ['Nc6']
    assert top['fen'] == 'rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2'   # prima di Nc6
    assert top['prev_fen'].split(' ')[1] == 'w'
    # poi Bc5 (una sola linea, un errore)
    assert [i['ply'] for i in items] == [3, 5]
    assert items[1]['moves'][0]['san'] == 'Bc5'


def test_mosse_giuste_sono_tutte_quelle_del_repertorio(client, import_pgn, app):
    """Se da quella posizione il repertorio gioca due mosse (altra linea), valgono entrambe; quella
       della linea per prima (e' la freccia che si mostra)."""
    import_pgn('[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 *\n\n[Event "B"]\n\n1. e4 e5 2. Nf3 d6 *\n',
               course='C', perspective='black')
    ids = _ids(app)
    _review(client, ids['B'], missed=[3])
    top = client.get('/api/weak').get_json()['items'][0]
    assert top['id'] == ids['B'] and [m['san'] for m in top['moves']] == ['d6', 'Nc6']


def test_filtri_colore_corso_e_pausa(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    import_pgn('[Event "W"]\n\n1. d4 d5 2. c4 *\n', course='D', perspective='white')
    ids = _ids(app)
    _review(client, ids['A'], missed=[3])
    _review(client, ids['W'], missed=[2])
    assert len(client.get('/api/weak').get_json()['items']) == 2
    assert [i['id'] for i in client.get('/api/weak?perspective=white').get_json()['items']] == [ids['W']]
    assert [i['id'] for i in client.get('/api/weak?course=C').get_json()['items']] == [ids['A']]
    client.post('/api/pause', json={'ids': [ids['W']], 'paused': True})
    assert [i['id'] for i in client.get('/api/weak').get_json()['items']] == [ids['A']]


def test_niente_errori_niente_posizioni(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    _review(client, _ids(app)['A'], missed=[])
    assert client.get('/api/weak').get_json()['items'] == []


def test_linea_modificata_dimentica_gli_esiti_vecchi(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    a = _ids(app)['A']
    _review(client, a, missed=[5])
    # la storia salvata parla di un'altra mossa a quell'indice: non vale piu'
    prog = app.load_progress()
    e = app._entry(prog, a)
    e['stats']['pos']['5'] = ['h7h6', '1']
    prog[a] = e
    app.save_progress(prog)
    assert client.get('/api/weak').get_json()['items'] == []
    _review(client, a, missed=[])
    assert app.load_data()[a]['stats']['pos']['5'] == ['a7a6', '0']   # riparte da zero


def test_allenamento_su_posizione(client, import_pgn, app):
    import_pgn(DUE, course='C', perspective='black')
    a = _ids(app)['A']
    srs = app.load_data()[a]['srs']
    assert client.post('/api/drill/result', json={'id': a, 'ply': 3, 'ok': False}).status_code == 200
    assert client.post('/api/drill/result', json={'id': a, 'ply': 3, 'ok': True}).status_code == 200
    v = app.load_data()[a]
    assert v['stats']['pos']['3'] == ['b8c6', '10']
    assert v['srs'] == srs and v['stats']['reviews'] == 0      # la cadenza della linea non cambia
    # mossa dell'avversario, linea che non c'e', dati sbagliati
    assert client.post('/api/drill/result', json={'id': a, 'ply': 2, 'ok': True}).status_code == 400
    assert client.post('/api/drill/result', json={'id': 'x', 'ply': 3, 'ok': True}).status_code == 400
    assert client.post('/api/drill/result', json={'id': a, 'ply': 3, 'ok': 1}).status_code == 400


def test_ogni_testo_ha_la_traduzione():
    """Ogni tr("...") dei file dell'interfaccia ha la sua voce in I18N_EN (static/js/i18n.js)."""
    src = open(os.path.join(ROOT, 'static', 'js', 'i18n.js')).read()
    en = json.loads(src.split('/*DICT*/')[1].split('/*END*/')[0])
    missing = []
    files = glob.glob(os.path.join(ROOT, 'static', 'js', '*.js')) + [os.path.join(ROOT, 'templates', 'index.html')]
    for f in files:
        if f.endswith(('.min.js', 'i18n.js', 'qrcode.js')):
            continue
        text = open(f).read()
        for m in re.finditer(r'\btr\("((?:[^"\\]|\\.)*)"\)', text):
            s = json.loads('"' + m.group(1) + '"')
            if s not in en:
                missing.append((os.path.basename(f), s))
    assert missing == []
