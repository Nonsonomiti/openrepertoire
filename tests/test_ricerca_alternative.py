# Ricerca posizione dall'indice (audit M5) e mosse di un'altra linea accettate nel ripasso (audit M6).
import chess


def _ids(app, course):
    return [vid for vid, v in app.load_data().items() if v['course'] == course]


def _fen_after(sans):
    b = chess.Board()
    for s in sans:
        b.push_san(s)
    return b.fen()


def _search(client, fen, **kw):
    r = client.post('/api/search_position', json=dict(fen=fen, **kw))
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


# --- M5 ---

def test_ricerca_trova_posizione_e_mossa(client, import_pgn, app):
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bb5 *', course='A', perspective='white')
    vid = _ids(app, 'A')[0]
    m = _search(client, _fen_after(['e4', 'e5', 'Nf3']))['matches']
    assert [(x['id'], x['moveIndex']) for x in m] == [(vid, 3)]
    # posizione iniziale e finale della linea
    assert _search(client, chess.STARTING_FEN)['matches'][0]['moveIndex'] == 0
    assert _search(client, _fen_after(['e4', 'e5', 'Nf3', 'Nc6', 'Bb5']))['matches'][0]['moveIndex'] == 5


def test_ricerca_conta_il_tratto(client, import_pgn):
    import_pgn('1. Nf3 Nf6 2. Ng1 Ng8 3. e4 *', course='A', perspective='white')
    placement = chess.STARTING_FEN.split()[0]
    # la posizione iniziale col Nero al tratto non c'e' (dopo Nf3 Nf6 Ng1 Ng8 tocca di nuovo al Bianco)
    assert _search(client, placement + ' b KQkq - 0 1')['matches'] == []
    assert _search(client, placement + ' w KQkq - 0 1')['matches'][0]['moveIndex'] == 0
    # sola disposizione dei pezzi: entrambi i lati
    assert len(_search(client, placement)['matches']) == 1


def test_ricerca_ignora_arrocchi_e_trasposizioni(client, import_pgn, app):
    import_pgn('1. d4 Nf6 2. c4 e6 *', course='A', perspective='white')
    import_pgn('1. c4 e6 2. d4 Nf6 *', course='B', perspective='white')
    fen = _fen_after(['d4', 'Nf6', 'c4', 'e6'])
    m = _search(client, fen)['matches']
    assert sorted(x['course'] for x in m) == ['A', 'B']
    parts = fen.split()
    parts[2] = '-'   # FEN da un altro sito senza diritti d'arrocco
    assert len(_search(client, ' '.join(parts))['matches']) == 2
    # filtro per corso
    m = _search(client, fen, course='B')['matches']
    assert [x['id'] for x in m] == _ids(app, 'B')


def test_ricerca_fen_non_valido(client):
    res = _search(client, 'questo non e un fen')
    assert res['matches'] == [] and res.get('error')
    assert _search(client, '')['matches'] == []


def test_ricerca_si_aggiorna_dopo_import(client, import_pgn):
    import_pgn('1. e4 e5 *', course='A', perspective='white')
    fen = _fen_after(['d4'])
    assert _search(client, fen)['matches'] == []
    import_pgn('1. d4 d5 *', course='B', perspective='white')
    assert len(_search(client, fen)['matches']) == 1


# --- M6 ---

def _alts(client, vid):
    r = client.post('/api/rep_alternatives', json={'id': vid})
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()['alts']


def test_alternative_da_altre_linee(client, import_pgn, app):
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bb5 *', course='A', perspective='white')
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bc4 *', course='B', perspective='white')
    a, b = _ids(app, 'A')[0], _ids(app, 'B')[0]
    assert _alts(client, a) == {'4': [{'uci': 'f1c4', 'san': 'Bc4'}]}
    assert _alts(client, b) == {'4': [{'uci': 'f1b5', 'san': 'Bb5'}]}


def test_alternative_solo_mosse_tue_e_stesso_colore(client, import_pgn, app):
    import_pgn('1. e4 e5 2. Nf3 Nc6 *', course='A', perspective='white')
    import_pgn('1. e4 c5 2. Nf3 d6 *', course='B', perspective='white')   # c5 e' dell'avversario
    import_pgn('1. d4 d5 *', course='N', perspective='black')              # col Nero: non conta
    a = _ids(app, 'A')[0]
    assert _alts(client, a) == {}


def test_alternative_con_trasposizione(client, import_pgn, app):
    import_pgn('1. d4 Nf6 2. c4 e6 3. Nc3 *', course='A', perspective='white')
    import_pgn('1. c4 e6 2. d4 Nf6 3. Nf3 *', course='B', perspective='white')
    a = _ids(app, 'A')[0]
    alts = _alts(client, a)
    assert alts['4'] == [{'uci': 'g1f3', 'san': 'Nf3'}]
    assert alts['0'] == [{'uci': 'c2c4', 'san': 'c4'}]


def test_alternative_dai_rami_dell_autore(client, import_pgn, app):
    # ramo laterale su una mossa del Bianco (tuo colore): finisce in moves[].alts
    import_pgn('1. e4 e5 2. Nf3 (2. Nc3 Nf6) 2... Nc6 *', course='A', perspective='white')
    a = _ids(app, 'A')[0]
    assert app.load_data()[a]['moves'][2].get('alts')
    assert _alts(client, a) == {'2': [{'uci': 'b1c3', 'san': 'Nc3'}]}


def test_alternative_linea_sconosciuta(client):
    assert _alts(client, 'non-esiste') == {}
