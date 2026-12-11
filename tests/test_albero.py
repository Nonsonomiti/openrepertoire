# Ripasso ad albero: una partita dentro il repertorio, posizione per posizione (/api/walk).

BIANCO = ('[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 *\n\n'
          '[Event "B"]\n\n1. e4 c5 2. Nf3 d6 3. d4 *\n\n'
          '[Event "C"]\n\n1. e4 c5 2. Nf3 Nc6 3. d4 *\n\n'
          '[Event "D"]\n\n1. e4 e6 *\n')


def _ids(app):
    return {v['title']: vid for vid, v in app.load_data().items()}


def _learn(client, ids):
    for vid in ids:
        client.post('/api/review', json={'id': vid, 'quality': 5})


def _walk(client, path, **kw):
    r = client.post('/api/walk', json=dict(path=path, perspective=kw.pop('perspective', 'white'), **kw))
    assert r.status_code == 200
    return r.get_json()


def test_mosse_tue_e_dell_avversario(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    _learn(client, app.load_data())
    d = _walk(client, [])
    assert d['mine'] is True and d['path'] == []
    assert [(m['san'], m['lines']) for m in d['moves']] == [('e4', 4)]
    d = _walk(client, ['e2e4'])
    assert d['mine'] is False
    # ordinate per numero di linee: c5 (2), poi e5 ed e6 (1 ciascuna)
    assert d['moves'][0]['san'] == 'c5' and d['moves'][0]['lines'] == 2
    assert sorted(m['san'] for m in d['moves'][1:]) == ['e5', 'e6']
    # ogni mossa porta una linea d'esempio (id, ply) che la gioca
    data = app.load_data()
    for m in d['moves']:
        assert data[m['id']]['moves'][m['ply']]['uci'] == m['uci']
    assert d['fen'].split(' ')[1] == 'b'


def test_fine_del_repertorio(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    _learn(client, app.load_data())
    assert _walk(client, ['e2e4', 'e7e6'])['moves'] == []                      # la linea D finisce qui
    assert _walk(client, ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5'])['moves'] == []
    assert _walk(client, ['d2d4'])['moves'] == []                               # fuori dal repertorio
    d = _walk(client, ['e2e4', 'xx', 'e7e5'])                                   # una mossa non valida tronca il percorso
    assert d['path'] == ['e2e4'] and d['mine'] is False


def test_solo_linee_imparate_e_non_in_pausa(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    assert _walk(client, [])['moves'] == []                                     # niente di imparato
    ids = _ids(app)
    _learn(client, [ids['A'], ids['B'], ids['D']])
    client.post('/api/pause', json={'ids': [ids['D']], 'paused': True})
    d = _walk(client, ['e2e4'])
    assert sorted((m['san'], m['lines']) for m in d['moves']) == [('c5', 1), ('e5', 1)]
    assert [m['san'] for m in _walk(client, ['e2e4', 'c7c5', 'g1f3'])['moves']] == ['d6']


def test_colore_e_corso(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    import_pgn('[Event "N1"]\n\n1. e4 c5 *\n\n[Event "N2"]\n\n1. d4 Nf6 *\n', course='N', perspective='black')
    _learn(client, app.load_data())
    d = _walk(client, [], perspective='black')
    assert d['mine'] is False and sorted(m['san'] for m in d['moves']) == ['d4', 'e4']
    assert [m['san'] for m in _walk(client, ['e2e4'], perspective='black')['moves']] == ['c5']
    assert _walk(client, [], perspective='black', course='C')['moves'] == []
    assert [m['san'] for m in _walk(client, [], course='C')['moves']] == ['e4']


def test_esito_nella_mappa_dei_punti_deboli(client, import_pgn, app):
    import_pgn(BIANCO, course='C', perspective='white')
    _learn(client, app.load_data())
    m = _walk(client, ['e2e4', 'e7e5'])['moves'][0]
    assert m['san'] == 'Nf3'
    r = client.post('/api/drill/result', json={'id': m['id'], 'ply': m['ply'], 'ok': False})
    assert r.status_code == 200
    weak = client.get('/api/weak').get_json()
    assert any(i['ply'] == m['ply'] for i in weak.get('items', []))
