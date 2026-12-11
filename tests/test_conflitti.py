# Risolvi i conflitti: da "Trasposizioni & conflitti" scegli la tua mossa, le linee con le altre vanno in pausa.

# Stessa posizione (1. d4 Nf6 2. c4 e6 / 1. c4 e6 2. d4 Nf6): due linee giocano 3. Nc3, una 3. Nf3
PGN = ('[Event "A"]\n\n1. d4 Nf6 2. c4 e6 3. Nc3 Bb4 *\n\n'
       '[Event "B"]\n\n1. c4 e6 2. d4 Nf6 3. Nc3 d5 *\n\n'
       '[Event "C"]\n\n1. c4 e6 2. d4 Nf6 3. Nf3 b6 *\n\n'
       '[Event "D"]\n\n1. e4 e5 *\n')
FEN = 'rnbqkb1r/pppp1ppp/4pn2/8/2PP4/8/PP2PPPP/RNBQKBNR w KQkq - 0 3'


def _ids(app):
    return {v['title']: vid for vid, v in app.load_data().items()}


def _transp(client, **q):
    items = client.get('/api/transpositions', query_string=dict(perspective='white', **q)).get_json()['transpositions']
    return [x for x in items if 'own' in x]   # solo le posizioni dove tocca a te con due mosse (le altre: trasposizioni)


def test_conflitto_con_le_tue_mosse(client, import_pgn):
    import_pgn(PGN, course='Q', perspective='white')
    [t] = _transp(client)
    assert t['conflict'] is True and t['resolved'] is False and t['fen'] == FEN
    assert [(o['san'], o['lines'], o['paused']) for o in t['own']] == [('Nc3', 2, 0), ('Nf3', 1, 0)]


def test_risolvi_mette_in_pausa_le_altre(client, import_pgn, app):
    import_pgn(PGN, course='Q', perspective='white')
    ids = _ids(app)
    r = client.post('/api/resolve_conflict', json={'fen': FEN, 'keep': 'b1c3', 'perspective': 'white'})
    assert r.status_code == 200 and r.get_json()['ids'] == [ids['C']]
    data = app.load_data()
    assert data[ids['C']].get('paused') is True
    assert not any(data[ids[k]].get('paused') for k in 'ABD')
    [t] = _transp(client)
    assert t['conflict'] is False and t['resolved'] is True
    assert [(o['san'], o['lines'], o['paused']) for o in t['own']] == [('Nc3', 2, 0), ('Nf3', 0, 1)]
    # di nuovo: niente da fare
    assert client.post('/api/resolve_conflict', json={'fen': FEN, 'keep': 'b1c3', 'perspective': 'white'}).get_json()['ids'] == []
    # cambio idea: tengo Nf3 -> le due con Nc3 in pausa (Nf3 resta in pausa: la riprendi tu)
    ids2 = client.post('/api/resolve_conflict', json={'fen': FEN, 'keep': 'g1f3', 'perspective': 'white'}).get_json()['ids']
    assert sorted(ids2) == sorted([ids['A'], ids['B']])


def test_risolvi_rispetta_il_filtro(client, import_pgn, app):
    import_pgn(PGN, course='Q', perspective='white')
    import_pgn('[Event "E"]\n\n1. d4 Nf6 2. c4 e6 3. g3 *\n', course='Altro', perspective='white')
    ids = _ids(app)
    r = client.post('/api/resolve_conflict', json={'fen': FEN, 'keep': 'b1c3', 'perspective': 'white', 'course': 'Q'})
    assert r.get_json()['ids'] == [ids['C']]                   # il corso Altro non si tocca
    assert not app.load_data()[ids['E']].get('paused')


def test_risolvi_dati_sbagliati(client, import_pgn):
    import_pgn(PGN, course='Q', perspective='white')
    post = lambda **b: client.post('/api/resolve_conflict', json=b).status_code
    assert post(fen='non un fen', keep='b1c3', perspective='white') == 400
    assert post(fen=FEN, keep='a2a3', perspective='white') == 400          # non e' nel repertorio
    assert post(fen=FEN, keep='b1c3', perspective='black') == 400          # col Nero non c'e'
    assert post(fen=FEN, keep='b1c3') == 400
