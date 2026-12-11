# Import (/api/import) ed export (/api/export) dei PGN, compreso il giro completo export -> import.
import io

import chess.pgn


def _vars(app):
    return list(app.load_data().values())


def _ucis(v):
    return [m['uci'] for m in v['moves']]


def _games(text):
    out, f = [], io.StringIO(text)
    while True:
        g = chess.pgn.read_game(f)
        if g is None:
            return out
        out.append(g)


# ----------------------------------------------------------------------------- import

def test_import_rifiuta_pgn_vuoto(client):
    for body in ({}, {'pgn': ''}, {'pgn': '   '}, {'pgn': 5}):
        r = client.post('/api/import', json=body)
        assert r.status_code == 400
        assert r.get_json()['success'] is False


def test_import_linea_principale_con_commenti(app, import_pgn):
    res = import_pgn('[Event "Italiana"]\n\n1. e4 {centro} e5 2. Nf3 Nc6 3. Bc4 *', course='Aperture')
    assert res == {'success': True, 'imported': 1, 'skipped': 0, 'already': 0, 'elsewhere': []}
    [v] = _vars(app)
    assert v['course'] == 'Aperture'
    assert v['title'] == 'Italiana'
    assert v['perspective'] == 'white'
    assert v['startFen'] is None
    assert _ucis(v) == ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1c4']
    assert [m['san'] for m in v['moves']] == ['e4', 'e5', 'Nf3', 'Nc6', 'Bc4']
    assert v['moves'][0]['comment'] == 'centro'
    assert v['moves'][1]['comment'] == ''
    assert v['srs']['rep'] == 0 and v['stats']['reviews'] == 0


def test_import_senza_tree_mette_i_rami_in_alts(app, import_pgn):
    # niente testo generato nel commento: il ramo sta in alts, sulla mossa a cui fa da alternativa
    import_pgn('1. e4 e5 {aperta} (1... c5 2. Nf3) (1... e6) 2. Nf3 *', course='C')
    [v] = _vars(app)
    assert _ucis(v) == ['e2e4', 'e7e5', 'g1f3']
    assert v['moves'][1]['comment'] == 'aperta'
    assert v['moves'][1]['alts'] == [['c5', 'Nf3'], ['e6']]
    assert 'alts' not in v['moves'][0] and 'alts' not in v['moves'][2]


def test_import_tree_una_linea_per_ramo(app, import_pgn):
    pgn = '[Event "Rep"]\n\n1. e4 e5 ({sicil} 1... c5 2. Nf3 {aperta}) 2. Nf3 Nc6 (2... d6) *'
    res = import_pgn(pgn, course='C', tree=True)
    assert res['imported'] == 3
    by_title = {v['title']: v for v in _vars(app)}
    assert set(by_title) == {'Rep', 'Rep · 1...c5', 'Rep · 2...d6'}
    assert _ucis(by_title['Rep']) == ['e2e4', 'e7e5', 'g1f3', 'b8c6']
    sic = by_title['Rep · 1...c5']
    assert _ucis(sic) == ['e2e4', 'c7c5', 'g1f3']
    assert sic['moves'][1]['comment'] == 'sicil'    # commento prima del ramo
    assert sic['moves'][2]['comment'] == 'aperta'
    assert _ucis(by_title['Rep · 2...d6']) == ['e2e4', 'e7e5', 'g1f3', 'd7d6']


def test_import_non_duplica_le_linee_gia_presenti(app, import_pgn):
    pgn = '1. d4 d5 2. c4 *'
    assert import_pgn(pgn, course='C')['imported'] == 1
    assert import_pgn(pgn, course='Altro')['imported'] == 0
    [v] = _vars(app)
    assert v['course'] == 'C'


def test_import_salta_le_partite_con_mosse_illegali(app, import_pgn):
    pgn = '[Event "ok"]\n\n1. e4 e5 *\n\n[Event "rotta"]\n\n1. e4 e5 2. Ke3 *\n'
    res = import_pgn(pgn, course='C')
    # python-chess segnala la mossa illegale e si ferma prima: la partita resta valida fino a li'
    # oppure viene scartata; in ogni caso nessuna mossa illegale finisce nel repertorio
    for v in _vars(app):
        board = chess.Board()
        for u in _ucis(v):
            mv = chess.Move.from_uci(u)
            assert mv in board.legal_moves
            board.push(mv)
    assert res['imported'] >= 1


def test_import_con_fen_e_colore_automatico(app, import_pgn):
    fen = '6k1/5ppp/8/8/8/8/5PPP/3R2K1 b - - 0 1'
    pgn = '[Event "Tattica"]\n[SetUp "1"]\n[FEN "%s"]\n\n1... g6 2. Rd8+ Kg7 *' % fen
    import_pgn(pgn, course='T', perspective='auto')
    [v] = _vars(app)
    assert v['startFen'] == fen
    assert v['perspective'] == 'black'
    assert _ucis(v) == ['g7g6', 'd1d8', 'g8g7']


def test_import_header_nostri_ripristinano_corso_capitolo_colore(app, import_pgn):
    pgn = ('[Event "Linea 1"]\n[Course "Caro-Kann"]\n[Chapter "Avanzata"]\n[Perspective "black"]\n\n'
           '1. e4 c6 2. d4 d5 3. e5 *')
    import_pgn(pgn, course='Ignorato', perspective='white')
    [v] = _vars(app)
    assert (v['course'], v['chapter'], v['perspective']) == ('Caro-Kann', 'Avanzata', 'black')


def test_import_studio_lichess(app, import_pgn):
    pgn = ('[Event "Studio: Cap 1"]\n[StudyName "Mio studio"]\n[ChapterName "Cap 1"]\n'
           '[Orientation "black"]\n\n1. e4 c5 *')
    import_pgn(pgn, course='Varie', perspective='auto')
    [v] = _vars(app)
    assert (v['course'], v['chapter'], v['title'], v['perspective']) == ('Mio studio', 'Cap 1', 'Cap 1', 'black')


def test_import_capitolo_dai_blocchi_di_header(app, import_pgn):
    # stile Chessable: Event = corso ripetuto, White = capitolo (blocchi contigui), Black = linea
    games = []
    for chap, lines in (('Cap A', ('a1', 'a2')), ('Cap B', ('b1', 'b2'))):
        for i, name in enumerate(lines):
            mv = ['1. e4 e5 2. Nf3', '1. e4 e5 2. Bc4', '1. d4 d5 2. c4', '1. d4 d5 2. Nf3'][len(games)]
            games.append('[Event "Corso"]\n[White "%s"]\n[Black "%s"]\n\n%s *' % (chap, name, mv))
    import_pgn('\n\n'.join(games), course='C')
    got = sorted((v['chapter'], v['title']) for v in _vars(app))
    assert got == [('Cap A', 'a1'), ('Cap A', 'a2'), ('Cap B', 'b1'), ('Cap B', 'b2')]


# ----------------------------------------------------------------------------- export

def _export(client, **params):
    r = client.get('/api/export', query_string=params)
    assert r.status_code == 200
    return r


def test_export_vuoto(client):
    r = _export(client)
    assert r.get_data(as_text=True) == ''
    assert r.headers['X-Export-Count'] == '0'
    assert r.headers['Content-Disposition'].startswith('attachment; filename="openrepertoire_')


def test_export_header_e_commenti(client, import_pgn):
    import_pgn('[Event "Italiana"]\n[Chapter "Giuoco"]\n\n1. e4 {centro} e5 2. Nf3 *', course='Aperture')
    r = _export(client)
    assert r.headers['X-Export-Count'] == '1'
    [g] = _games(r.get_data(as_text=True))
    h = g.headers
    assert (h['Event'], h['White'], h['Black']) == ('Italiana', 'Aperture', 'Giuoco')
    assert (h['Course'], h['Chapter'], h['Perspective']) == ('Aperture', 'Giuoco', 'white')
    assert [m.uci() for m in g.mainline_moves()] == ['e2e4', 'e7e5', 'g1f3']
    assert 'centro' in r.get_data(as_text=True)


def test_export_strip_toglie_commenti_e_header_nostri(client, import_pgn):
    import_pgn('[Event "Italiana"]\n\n1. e4 {centro} e5 *', course='Aperture')
    text = _export(client, strip=1).get_data(as_text=True)
    [g] = _games(text)
    assert 'centro' not in text
    assert 'Course' not in g.headers and 'Perspective' not in g.headers


def test_export_filtra_per_corso_capitolo_e_id(app, client, import_pgn):
    import_pgn('[Course "A"]\n[Chapter "x"]\n\n1. e4 e5 *\n\n'
               '[Course "A"]\n[Chapter "y"]\n\n1. d4 d5 *\n\n'
               '[Course "B"]\n[Chapter "x"]\n\n1. c4 e5 *\n', course='C')
    assert _export(client, course='A').headers['X-Export-Count'] == '2'
    assert _export(client, course='A', chapter='y').headers['X-Export-Count'] == '1'
    vid = next(k for k, v in app.load_data().items() if v['course'] == 'B')
    [g] = _games(_export(client, ids=vid).get_data(as_text=True))
    assert g.headers['Course'] == 'B'


def test_export_merge_fonde_un_capitolo_in_un_albero(client, import_pgn):
    pgn = '[Event "Rep"]\n[Chapter "Aperte"]\n\n1. e4 e5 (1... c5 2. Nf3) 2. Nf3 Nc6 *'
    import_pgn(pgn, course='C', tree=True)
    r = _export(client, merge=1)
    assert r.headers['X-Export-Count'] == '1'
    [g] = _games(r.get_data(as_text=True))
    assert [m.uci() for m in g.mainline_moves()] == ['e2e4', 'e7e5', 'g1f3', 'b8c6']
    after_e4 = g.variations[0]
    assert [n.move.uci() for n in after_e4.variations] == ['e7e5', 'c7c5']


def test_export_con_fen(client, import_pgn):
    fen = '6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1'
    import_pgn('[SetUp "1"]\n[FEN "%s"]\n\n1. Rd8# *' % fen, course='T')
    [g] = _games(_export(client).get_data(as_text=True))
    assert g.headers['FEN'] == fen
    assert [m.uci() for m in g.mainline_moves()] == ['d1d8']


def test_export_salta_varianti_con_mosse_illegali(app, client, import_pgn):
    import_pgn('1. e4 e5 *', course='C')
    data = app.load_data()
    vid = next(iter(data))
    data['var_rotta'] = dict(data[vid], moves=[{'uci': 'e2e5', 'san': '?', 'comment': ''}])
    app.save_data(data)
    assert _export(client).headers['X-Export-Count'] == '1'


# ----------------------------------------------------------------------------- giro completo

def test_export_poi_import_ricrea_lo_stesso_repertorio(app, client, import_pgn, tmp_path, monkeypatch):
    pgn = ('[Event "Najdorf"]\n[Course "Siciliana"]\n[Chapter "Najdorf"]\n[Perspective "black"]\n\n'
           '1. e4 c5 2. Nf3 d6 {piano} 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6 *\n\n'
           '[Event "Finale"]\n[Course "Tecnica"]\n[Chapter "Torri"]\n[SetUp "1"]\n'
           '[FEN "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"]\n\n1. Rd8# *\n')
    import_pgn(pgn, course='Varie')
    before = app.load_data()
    exported = _export(client).get_data(as_text=True)

    # nuova cartella dati vuota, poi re-import dell'export
    monkeypatch.setattr(app, 'DATA_FILE', str(tmp_path / 'altro.json'))
    assert import_pgn(exported, course='Ignorato', perspective='white')['imported'] == 2
    after = app.load_data()

    assert set(after) == set(before)   # stesso id = stesse mosse e stessa posizione di partenza
    for vid, v in before.items():
        w = after[vid]
        for k in ('course', 'chapter', 'title', 'perspective', 'startFen', 'moves'):
            assert w[k] == v[k], (vid, k)
