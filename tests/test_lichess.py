# Collegamento con Lichess: studi (importa come corso, esporta in uno studio nuovo), explorer per
# giocatore per l'avversario, avversario con due account. Nessuna rete: http_get e i fetcher sono finti.
import io
import json
import urllib.error
import urllib.parse

import chess
import chess.pgn

from test_games import FakeFetcher, rec, wait_job

TOK = 'lip_prova'


class Resp(io.BytesIO):
    """Risposta finta: si legge, si itera per righe, si usa con `with`."""


class FakeLichess:
    """Sostituisce http_get: risponde per URL (prefisso), registra le chiamate."""
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url, headers=None, timeout=20, data=None, method=None):
        self.calls.append({'url': url, 'headers': headers or {}, 'data': data, 'method': method})
        for prefix, answer in self.routes:
            if url.startswith(prefix):
                if callable(answer):
                    answer = answer(url, data)
                if isinstance(answer, Exception):
                    raise answer
                if not isinstance(answer, (str, bytes)):
                    answer = json.dumps(answer)
                return Resp(answer.encode() if isinstance(answer, str) else answer)
        raise AssertionError('URL non prevista: ' + url)

    def to(self, prefix):
        return [c for c in self.calls if c['url'].startswith(prefix)]


def token_test(scopes):
    return ('https://lichess.org/api/token/test', {TOK: {'userId': 'io', 'scopes': scopes, 'expires': None}})


def setup(app, monkeypatch, routes, scopes='study:read,study:write'):
    fake = FakeLichess([token_test(scopes)] + routes)
    monkeypatch.setattr(app, 'http_get', fake)
    monkeypatch.setattr(app, 'lichess_token', lambda: TOK)
    app._token_info_cache.clear()
    app._player_cache.clear()
    return fake


def http_error(code):
    return urllib.error.HTTPError('https://lichess.org', code, 'x', {}, None)


def _vars(app):
    return list(app.load_data().values())


def _ucis(v):
    return [m['uci'] for m in v['moves']]


# ---------------------------------------------------------------------------- token e studi

def test_id_dello_studio_da_link():
    f = __import__('app').study_id_from
    assert f('https://lichess.org/study/AbCd1234') == 'AbCd1234'
    assert f('lichess.org/study/AbCd1234/Xy987654#3') == 'AbCd1234'
    assert f('AbCd1234') == 'AbCd1234'
    assert f('https://lichess.org/study/corto') is None and f('') is None and f(None) is None


def test_account_dice_i_permessi(app, client, monkeypatch):
    setup(app, monkeypatch, [], scopes='study:read')
    r = client.get('/api/lichess/account').get_json()
    assert r['present'] and r['valid'] and r['user'] == 'io' and r['read'] and not r['write']
    assert 'study:write' in r['scope_url']
    monkeypatch.setattr(app, 'lichess_token', lambda: '')
    assert client.get('/api/lichess/account').get_json()['present'] is False


def test_elenco_studi(app, client, monkeypatch):
    nd = '\n'.join(json.dumps(s) for s in [{'id': 'aaaaaaaa', 'name': 'Vecchio', 'updatedAt': 1},
                                           {'id': 'bbbbbbbb', 'name': 'Nuovo', 'updatedAt': 9}]) + '\n'
    fake = setup(app, monkeypatch, [('https://lichess.org/api/study/by/io', nd)])
    r = client.get('/api/lichess/studies').get_json()
    assert r['success'] and r['private'] and [s['name'] for s in r['studies']] == ['Nuovo', 'Vecchio']
    assert fake.to('https://lichess.org/api/study/by/')[0]['headers']['Authorization'] == 'Bearer ' + TOK


def test_elenco_studi_senza_permesso_chiede_da_anonimo(app, client, monkeypatch):
    # un token senza study:read farebbe rispondere 403: si chiedono solo i pubblici, senza token
    fake = setup(app, monkeypatch, [('https://lichess.org/api/study/by/io', '')], scopes='')
    r = client.get('/api/lichess/studies').get_json()
    assert r['success'] and not r['private']
    assert 'Authorization' not in fake.to('https://lichess.org/api/study/by/')[0]['headers']


STUDY_PGN = '''[Event "Studio: Caro-Kann"]
[StudyName "Caro-Kann"]
[ChapterName "Avanzata"]
[Orientation "black"]
[ChapterURL "https://lichess.org/study/AbCd1234/Ch000001"]

1. e4 c6 2. d4 d5 3. e5 { [%csl Gf5] } Bf5 (3... c5) 4. Nf3 e6 *


[Event "Studio: Caro-Kann"]
[StudyName "Caro-Kann"]
[ChapterName "Scambio"]
[Orientation "black"]

1. e4 c6 2. d4 d5 3. exd5 cxd5 *
'''


def test_importa_studio_come_corso(app, client, monkeypatch):
    fake = setup(app, monkeypatch, [('https://lichess.org/api/study/AbCd1234.pgn', STUDY_PGN)])
    r = client.post('/api/lichess/study_import', json={'study': 'https://lichess.org/study/AbCd1234'}).get_json()
    res = wait_job(client, r['job'])
    assert res['success'] and res['imported'] == 3 and res['courses'] == ['Caro-Kann']
    by_title = {v['title']: v for v in _vars(app)}
    assert set(by_title) == {'Avanzata', 'Avanzata · 3...c5', 'Scambio'}
    assert all(v['course'] == 'Caro-Kann' and v['perspective'] == 'black' for v in by_title.values())
    assert by_title['Avanzata']['chapter'] == 'Avanzata'
    assert by_title['Avanzata']['moves'][4]['comment'] == '[%csl Gf5]'   # le forme restano, per la scacchiera
    call = fake.to('https://lichess.org/api/study/AbCd1234.pgn')[0]
    assert 'clocks=false' in call['url'] and call['headers']['Authorization'] == 'Bearer ' + TOK
    # di nuovo: niente doppioni; col nome del corso scelto vince quello
    r = client.post('/api/lichess/study_import', json={'study': 'AbCd1234', 'course': 'CK'}).get_json()
    res = wait_job(client, r['job'])
    assert res['imported'] == 0 and res['elsewhere'] == [{'course': 'Caro-Kann', 'count': 3}]
    r = client.post('/api/lichess/study_import', json={'study': 'AbCd1234'}).get_json()
    assert wait_job(client, r['job'])['already'] == 3


def test_importa_studio_con_nome_corso_e_colore(app, client, monkeypatch):
    setup(app, monkeypatch, [('https://lichess.org/api/study/AbCd1234.pgn', STUDY_PGN)])
    r = client.post('/api/lichess/study_import', json={'study': 'AbCd1234', 'course': 'Mio', 'perspective': 'white',
                                                       'tree': False}).get_json()
    res = wait_job(client, r['job'])
    assert res['imported'] == 2 and res['courses'] == ['Mio']
    assert all(v['course'] == 'Mio' and v['perspective'] == 'white' for v in _vars(app))


def test_importa_studio_errori(app, client, monkeypatch):
    assert client.post('/api/lichess/study_import', json={'study': 'non va'}).status_code == 400
    setup(app, monkeypatch, [('https://lichess.org/api/study/AbCd1234.pgn', http_error(404))])
    r = client.post('/api/lichess/study_import', json={'study': 'AbCd1234'}).get_json()
    assert wait_job(client, r['job']) == {'success': False, 'error': 'not_found'}
    assert _vars(app) == []


# ---------------------------------------------------------------------------- export in uno studio

def _rep(import_pgn):
    import_pgn('[Event "a"]\n[Chapter "Aperta"]\n\n1. e4 c5 2. Nf3 {sviluppo} d6 *\n\n'
               '[Event "b"]\n[Chapter "Aperta"]\n\n1. e4 c5 2. Nf3 Nc6 *\n\n'
               '[Event "c"]\n[Chapter "Chiusa"]\n\n1. e4 c5 2. Nc3 *', course='Siciliana', perspective='black')


def _games(text):
    out, f = [], io.StringIO(text)
    while True:
        g = chess.pgn.read_game(f)
        if g is None:
            return out
        out.append(g)


def export_routes(created):
    def create(url, data):
        created.append(data)
        return {'id': 'Stud%04d' % len(created)}

    def imp(url, data):
        n = len(_games(data['pgn']))
        return {'chapters': [{'id': 'c%d' % i, 'name': 'x'} for i in range(n)], 'error': None}
    return [('https://lichess.org/api/study/Stud', imp), ('https://lichess.org/api/study', create)]


def test_esporta_corso_in_uno_studio(app, client, monkeypatch, import_pgn):
    _rep(import_pgn)
    created = []
    fake = setup(app, monkeypatch, export_routes(created))
    r = client.post('/api/lichess/study_export', json={'course': 'Siciliana', 'visibility': 'unlisted'}).get_json()
    assert r['success'] and r['chapters'] == 2
    res = wait_job(client, r['job'])
    assert res['success'] and res['chapters'] == 2 and len(res['studies']) == 1
    assert res['studies'][0]['url'] == 'https://lichess.org/study/Stud0001'
    assert created[0]['name'] == 'Siciliana' and created[0]['visibility'] == 'unlisted'
    [call] = fake.to('https://lichess.org/api/study/Stud0001/import-pgn')
    assert call['method'] == 'POST' and call['data']['initial'] == 'true'   # toglie il capitolo vuoto
    assert call['headers']['Authorization'] == 'Bearer ' + TOK
    gs = _games(call['data']['pgn'])
    assert [g.headers['ChapterName'] for g in gs] == ['Aperta', 'Chiusa']
    assert all(g.headers['Orientation'] == 'black' for g in gs)
    aperta = gs[0]
    assert [n.move.uci() for n in aperta.mainline()][:3] == ['e2e4', 'c7c5', 'g1f3']
    assert len(aperta.variations[0].variations[0].variations[0].variations) == 2   # 2...d6 e 2...Nc6
    assert 'sviluppo' in str(aperta)


def test_esporta_solo_mosse_e_capitoli_scelti(app, client, monkeypatch, import_pgn):
    _rep(import_pgn)
    fake = setup(app, monkeypatch, export_routes([]))
    r = client.post('/api/lichess/study_export', json={'course': 'Siciliana', 'chapters': ['Aperta'], 'strip': True}).get_json()
    assert r['chapters'] == 1
    wait_job(client, r['job'])
    [call] = fake.to('https://lichess.org/api/study/Stud0001/import-pgn')
    assert 'sviluppo' not in call['data']['pgn']


def test_esporta_senza_permesso_di_scrittura(app, client, monkeypatch, import_pgn):
    _rep(import_pgn)
    fake = setup(app, monkeypatch, export_routes([]), scopes='study:read')
    r = client.post('/api/lichess/study_export', json={'course': 'Siciliana'}).get_json()
    assert r['success'] is False and r['error'] == 'no_scope' and 'study:write' in r['scope_url']
    assert fake.to('https://lichess.org/api/study') == []
    r = client.post('/api/lichess/study_export', json={'course': 'Nessuno'}).get_json()
    assert r['success'] is False


def test_esporta_piu_di_64_capitoli_in_piu_studi(app, client, monkeypatch, import_pgn):
    _rep(import_pgn)
    monkeypatch.setattr(app, 'STUDY_MAX_CHAPTERS', 1)
    created = []
    setup(app, monkeypatch, export_routes(created))
    r = client.post('/api/lichess/study_export', json={'course': 'Siciliana'}).get_json()
    res = wait_job(client, r['job'])
    assert [s['name'] for s in res['studies']] == ['Siciliana (1/2)', 'Siciliana (2/2)'] and res['chapters'] == 2


def test_capitolo_troppo_grande_si_divide(app, monkeypatch, import_pgn):
    import_pgn('[Event "a"]\n[Chapter "G"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "b"]\n[Chapter "G"]\n\n1. d4 d5 2. c4 *\n\n'
               '[Event "c"]\n[Chapter "G"]\n\n1. c4 e5 *', course='C')
    monkeypatch.setattr(app, 'STUDY_MAX_NODES', 4)
    chs = app._study_chapters(app._export_selected('C'), False, False)
    assert len(chs) == 3 and [n for n, _ in chs] == ['G (1)', 'G (2)', 'G (3)']
    monkeypatch.setattr(app, 'STUDY_MAX_NODES', 5)
    chs = app._study_chapters(app._export_selected('C'), False, False)
    assert len(chs) == 2   # c4 e5 (2) + d4 d5 c4 (3) insieme, e4 e5 Nf3 da solo


def test_esporta_errore_di_lichess_a_meta(app, client, monkeypatch, import_pgn):
    _rep(import_pgn)
    setup(app, monkeypatch, [('https://lichess.org/api/study/Stud', http_error(429)),
                             ('https://lichess.org/api/study', {'id': 'Stud0001'})])
    r = client.post('/api/lichess/study_export', json={'course': 'Siciliana'}).get_json()
    res = wait_job(client, r['job'])
    assert res['success'] is False and res['error'] == 'rate_limit' and res['studies'][0]['id'] == 'Stud0001'


def test_export_pgn_invariato(client, import_pgn):
    _rep(import_pgn)
    text = client.get('/api/export?course=Siciliana&merge=1').get_data(as_text=True)
    gs = _games(text)
    assert [g.headers['Chapter'] for g in gs] == ['Aperta', 'Chiusa'] and gs[0].headers['Perspective'] == 'black'


# ---------------------------------------------------------------------------- explorer per giocatore

def explorer_answer(moves, white=0, draws=0, black=0, partial=None):
    last = {'opening': None, 'queuePosition': 0, 'white': white, 'draws': draws, 'black': black, 'recentGames': [],
            'moves': [{'uci': u, 'san': s, 'white': w, 'draws': d, 'black': b, 'averageOpponentRating': 1500,
                       'performance': 1600, 'game': None, 'opening': None} for u, s, w, d, b in moves]}
    lines = ([json.dumps(partial)] if partial else []) + ['', json.dumps(last)]
    return '\n'.join(lines) + '\n'


def player_routes(table):
    """table: {'e2e4,e7e5': risposta} sulla chiave play."""
    def answer(url, data):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        return table[q.get('play', [''])[0]]
    return [('https://explorer.lichess.org/player', answer)]


def test_albero_dall_explorer_per_giocatore(app, client, monkeypatch, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bc4 *', course='C', perspective='white')
    play = 'e2e4,e7e5,g1f3,b8c6,f1c4,f8c5'
    fake = setup(app, monkeypatch, player_routes({
        'e2e4,e7e5': explorer_answer([('g1f3', 'Nf3', 3, 1, 2)], 3, 1, 2,
                                     partial={'white': 1, 'draws': 0, 'black': 0, 'moves': []}),
        play: explorer_answer([('e1h1', 'O-O', 1, 0, 0)], 1, 0, 0)}))
    r = client.post('/api/opponent/explorer_tree', json={'user': 'rivale', 'site': 'lichess', 'color': 'white',
                                                         'path': ['e2e4', 'e7e5'], 'speeds': 'blitz', 'rated': True}).get_json()
    assert r['mine'] and r['indexing'] is False and r['rep'] == [{'uci': 'g1f3', 'san': 'Nf3'}]
    assert r['moves'] == [{'uci': 'g1f3', 'san': 'Nf3', 'games': 6, 'white': 3, 'draws': 1, 'black': 2, 'perf': 1600}]
    q = urllib.parse.parse_qs(urllib.parse.urlparse(fake.calls[-1]['url']).query)
    assert q['player'] == ['rivale'] and q['color'] == ['black'] and q['speeds'] == ['blitz'] and q['modes'] == ['rated']
    # l'arrocco dell'explorer (re prende torre) torna standard
    r = client.post('/api/opponent/explorer_tree', json={'user': 'rivale', 'site': 'lichess', 'color': 'white',
                                                         'path': play.split(',')}).get_json()
    assert r['moves'][0]['uci'] == 'e1g1'
    # risposta completa: in cache, niente seconda richiesta
    n = len(fake.calls)
    client.post('/api/opponent/explorer_tree', json={'user': 'rivale', 'site': 'lichess', 'color': 'white',
                                                     'path': play.split(',')})
    assert len(fake.calls) == n


def test_explorer_solo_lichess_e_col_token(app, client, monkeypatch):
    r = client.post('/api/opponent/explorer_tree', json={'user': 'rivale', 'site': 'chesscom'}).get_json()
    assert r['error'] == 'no_lichess'
    monkeypatch.setattr(app, 'lichess_token', lambda: '')
    r = client.post('/api/opponent/explorer_tree', json={'user': 'x', 'site': 'chesscom',
                                                         'user2': 'rivale', 'site2': 'lichess'}).get_json()
    assert r['error'] == 'no_token'


def test_resoconto_dall_explorer(app, client, monkeypatch, import_pgn):
    # io col Bianco: 1.e4 e5 2.Nf3, e contro la Siciliana 1.e4 c5 2.Nf3
    import_pgn('[Event "a"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "b"]\n\n1. e4 c5 2. Nf3 *', course='C', perspective='white')
    fake = setup(app, monkeypatch, player_routes({
        '': explorer_answer([('e2e4', 'e4', 5, 2, 7), ('d2d4', 'd4', 2, 0, 1)], 7, 2, 8),
        'e2e4': explorer_answer([('e7e5', 'e5', 2, 1, 3), ('c7c5', 'c5', 2, 0, 2), ('e7e6', 'e6', 1, 1, 1)], 5, 2, 7),
        'e2e4,e7e5': explorer_answer([('g1f3', 'Nf3', 1, 1, 2), ('f1c4', 'Bc4', 1, 0, 1)], 2, 1, 3),
        'e2e4,c7c5': explorer_answer([('g1f3', 'Nf3', 2, 0, 2)], 2, 0, 2)}))
    r = client.post('/api/opponent/explore', json={'user': 'rivale', 'site': 'lichess', 'color': 'white'}).get_json()
    rep = wait_job(client, r['job'])
    assert rep['success'] and rep['source'] == 'explorer' and rep['complete'] and rep['name'] == 'rivale'
    assert rep['games'] == 17 and rep['score'] == {'win': 8, 'draw': 2, 'loss': 7}   # lui e' il Nero
    assert rep['coverage'] == {'covered': 8, 'exit': 3, 'dev': 2, 'out': 3, 'rest': 0}
    [x] = rep['exits']
    assert x['move'] == '1...e6' and x['path'] == ['e2e4', 'e7e6'] and x['count'] == 3 and x['score'] == 50
    assert x['course'] == 'C' and rep['lines']
    asked = [urllib.parse.parse_qs(urllib.parse.urlparse(c['url']).query).get('play', [''])[0]
             for c in fake.to('https://explorer.lichess.org/player')]
    assert asked == ['', 'e2e4', 'e2e4,e7e5', 'e2e4,c7c5']   # prima dove arriva piu' spesso
    # di nuovo: dalla cache, nessun job
    again = client.post('/api/opponent/explore', json={'user': 'rivale', 'site': 'lichess', 'color': 'white'}).get_json()
    assert 'job' not in again and again['coverage'] == rep['coverage']


def test_resoconto_explorer_limite_di_posizioni(app, client, monkeypatch, import_pgn):
    import_pgn('[Event "a"]\n\n1. e4 e5 2. Nf3 *', course='C', perspective='white')
    setup(app, monkeypatch, player_routes({
        '': explorer_answer([('e2e4', 'e4', 5, 2, 7)], 5, 2, 7),
        'e2e4': explorer_answer([('e7e5', 'e5', 5, 2, 7)], 5, 2, 7)}))
    monkeypatch.setattr(app, 'PLAYER_WALK_MAX', 1)
    r = client.post('/api/opponent/explore', json={'user': 'rivale', 'site': 'lichess', 'color': 'white'}).get_json()
    rep = wait_job(client, r['job'])
    assert rep['coverage']['rest'] == 14 and rep['positions'] == 2


# ---------------------------------------------------------------------------- avversario su due siti

def test_avversario_su_due_siti(app, client, monkeypatch, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 *', course='C', perspective='white')
    li = FakeFetcher([rec('a', 'e4 c5', 2, color='black', result='win', user='rossi')])
    cc = FakeFetcher([rec('b', 'e4 e6', 1, color='black', result='loss', site='chesscom', user='rossi78'),
                      rec('c', 'e4 c5', 3, color='black', result='draw', site='chesscom', user='rossi78')])
    monkeypatch.setitem(app.FETCHERS, 'lichess', li)
    monkeypatch.setitem(app.FETCHERS, 'chesscom', cc)
    body = {'site': 'lichess', 'user': 'Rossi', 'site2': 'chesscom', 'user2': 'rossi78', 'color': 'white'}
    r = client.post('/api/opponent/scan', json=body).get_json()
    assert len(r['jobs']) == 2
    for j in r['jobs']:
        assert wait_job(client, j)['success']
    r = client.post('/api/opponent/scan', json=body).get_json()
    assert r['success'] and r['key'] == 'lichess:rossi,chesscom:rossi78' and r['total'] == 3 and r['games'] == 3
    assert r['name'] == 'Rossi / rossi78' and [a['n'] for a in r['accounts']] == [1, 2]
    assert {x['move']: x['count'] for x in r['exits']} == {'1...c5': 2, '1...e6': 1}
    opps = app.load_games()['opponents']
    assert opps['lichess:rossi']['also'] == 'chesscom:rossi78' and opps['chesscom:rossi78']['also'] == 'lichess:rossi'
    st = client.get('/api/personal/state').get_json()
    assert {o['key']: o['also'] for o in st['opponents']} == {'lichess:rossi': 'chesscom:rossi78',
                                                              'chesscom:rossi78': 'lichess:rossi'}
    t = client.post('/api/opponent/tree', json={'key': r['key'], 'color': 'white', 'path': ['e2e4']}).get_json()
    assert {m['san']: m['games'] for m in t['moves']} == {'c5': 2, 'e6': 1}
    # riscarica: solo le nuove, il collegamento resta
    r2 = client.post('/api/opponent/scan', json=dict(body, refresh=True)).get_json()
    for j in r2['jobs']:
        wait_job(client, j)
    assert app.load_games()['opponents']['lichess:rossi']['also'] == 'chesscom:rossi78'
    assert li.calls[-1]['since'] == 2
    # dimentica: tutti e due
    assert client.post('/api/opponent/remove', json={'key': r['key']}).get_json()['success']
    assert app.load_games()['opponents'] == {}


def test_avversario_un_solo_account_invariato(app, client, monkeypatch, import_pgn):
    import_pgn('1. e4 e5 *', course='C', perspective='white')
    monkeypatch.setitem(app.FETCHERS, 'lichess', FakeFetcher([rec('a', 'e4 c5', 2, color='black', user='rossi')]))
    body = {'site': 'lichess', 'user': 'rossi', 'color': 'white'}
    r = client.post('/api/opponent/scan', json=body).get_json()
    wait_job(client, r['job'])
    r = client.post('/api/opponent/scan', json=body).get_json()
    assert r['key'] == 'lichess:rossi' and r['name'] == 'rossi' and r['total'] == 1
    assert 'also' not in app.load_games()['opponents']['lichess:rossi']
    assert client.post('/api/opponent/scan', json=dict(body, user2='no pe')).status_code == 400
