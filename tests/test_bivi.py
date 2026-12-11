# Allenamento sui bivi: le posizioni dove l'avversario ha due o piu' risposte nel tuo repertorio (/api/forks).

# Col Bianco: dopo 1. e4 il Nero ha tre risposte (bivio); dopo 1. e4 e5 2. Nf3 una sola (Nc6): niente bivio
BIANCO = ('[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 *\n\n'
          '[Event "B"]\n\n1. e4 c5 2. Nf3 d6 3. d4 *\n\n'
          '[Event "C"]\n\n1. e4 c5 2. Nf3 Nc6 3. d4 *\n\n'
          '[Event "D"]\n\n1. e4 e6 *\n')


def _ids(app):
    return {v['title']: vid for vid, v in app.load_data().items()}


def _learn_all(client, app):
    for vid in app.load_data():
        client.post('/api/review', json={'id': vid, 'quality': 5})


def _forks(client, **q):
    r = client.get('/api/forks', query_string=q)
    assert r.status_code == 200
    return r.get_json()


def test_bivi_dell_avversario(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    _learn_all(client, app)
    d = _forks(client)
    got = sorted((i['last'], i['ply'], tuple(m['san'] for m in i['moves'])) for i in d['items'])
    # dopo 1. e4: e5 -> Nf3, c5 -> Nf3 (e6 finisce li': nessuna tua mossa preparata, si salta);
    # dopo 1. e4 c5 2. Nf3 il Nero ha d6 e Nc6 -> d4 in entrambe
    assert got == [('b8c6', 4, ('d4',)), ('c7c5', 2, ('Nf3',)), ('d7d6', 4, ('d4',)), ('e7e5', 2, ('Nf3',))]
    assert d['total'] == 4
    assert all(i['perspective'] == 'white' and i['fen'].split(' ')[1] == 'w' for i in d['items'])
    e5 = next(i for i in d['items'] if i['last'] == 'e7e5')
    assert e5['replies'] == 3 and e5['prev_fen'].split(' ')[1] == 'b'


def test_solo_linee_imparate_e_non_in_pausa(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    assert _forks(client)['items'] == []           # niente di imparato
    _learn_all(client, app)
    ids = _ids(app)
    client.post('/api/pause', json={'ids': [ids['A']], 'paused': True})
    assert 'e7e5' not in [i['last'] for i in _forks(client)['items']]


def test_filtri_colore_corso_limite(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    import_pgn('[Event "N1"]\n\n1. e4 c5 *\n\n[Event "N2"]\n\n1. d4 Nf6 *\n', course='N', perspective='black')
    _learn_all(client, app)
    black = _forks(client, perspective='black')['items']
    assert sorted(i['last'] for i in black) == ['d2d4', 'e2e4']      # il Bianco apre in due modi
    assert all(i['perspective'] == 'black' for i in black)
    assert {i['course'] for i in _forks(client, course='N')['items']} == {'N'}
    assert len(_forks(client)['items']) == 6
    d = _forks(client, limit=2)
    assert len(d['items']) == 2 and d['total'] == 6


def test_prima_i_bivi_dove_sbagli(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    _learn_all(client, app)
    ids = _ids(app)
    client.post('/api/drill/result', json={'id': ids['B'], 'ply': 4, 'ok': False})
    for _ in range(5):   # l'ordine degli altri e' casuale: quello sbagliato resta sempre primo
        top = _forks(client)['items'][0]
        assert top['last'] == 'd7d6' and top['errors'] == 1 and top['score'] > 0
