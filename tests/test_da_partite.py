# Pacchetto 3: dalle partite al repertorio. Aggiungi con un clic (albero, risposte alle uscite),
# deviazioni che rendono, primo errore dopo la teoria (analisi del computer di Lichess).
# Nessuna rete: http_get e i fetcher sono finti.
import io
import json

import chess

from test_games import FakeFetcher, rec, sync, wait_job

REP = '1. e4 e5 2. Nf3 Nc6 3. Bb5 *'


def put(app, games):
    app.save_games({'games': {g['site'] + ':' + g['id']: g for g in games}, 'accounts': {}, 'opponents': {}})


def report(client, **q):
    return client.get('/api/games/report', query_string=dict({'color': 'white'}, **q)).get_json()


def ucis(moves):
    b = chess.Board()
    return [b.push_san(s).uci() for s in moves.split()]


def add_line(client, moves, **kw):
    return client.post('/api/games/add_line', json=dict({'color': 'white', 'path': ucis(moves)}, **kw))


# ---------- analisi Lichess nel record ----------

def lichess_game(moves, analysis=None, color='white'):
    g = {'id': 'g1', 'variant': 'standard', 'status': 'mate', 'rated': True, 'speed': 'blitz', 'createdAt': 5,
         'winner': color, 'moves': moves,
         'players': {'white': {'user': {'id': 'io' if color == 'white' else 'tu'}},
                     'black': {'user': {'id': 'tu' if color == 'white' else 'io'}}}}
    if analysis is not None:
        g['analysis'] = analysis
    return g


def test_record_con_analisi(app):
    an = [{'eval': 20}, {'eval': 25},
          {'eval': -150, 'best': 'g1f3', 'judgment': {'name': 'Mistake'}},        # 2.Qh5? mia
          {'eval': 300, 'best': 'g8f6', 'judgment': {'name': 'Blunder'}},         # sua: non conta
          {'eval': 290, 'best': 'f1c4', 'judgment': {'name': 'Inaccuracy'}},      # imprecisione: non conta
          {'mate': -2, 'best': 'h5f7', 'judgment': {'name': 'Blunder'}}]
    r = app._lichess_record(lichess_game('e4 e5 Qh5 Nc6 Bc4 Nf6', an), 'io')
    assert r['an'] == [[2, 'm', 'g1f3', 25, -150]]
    assert 'an' not in app._lichess_record(lichess_game('e4 e5'), 'io')        # non analizzata
    assert app._lichess_record(lichess_game('e4 e5', [{'eval': 10}, {'eval': 15}]), 'io')['an'] == []
    # col Nero contano le semimosse dispari; matto = +-1000
    r = app._lichess_record(lichess_game('e4 e5 Qh5 Nc6 Bc4 Nf6', an, color='black'), 'io')
    assert r['an'] == [[3, 'b', 'g8f6', -150, 300], [5, 'b', 'h5f7', 290, -1000]]


def test_fetch_lichess_chiede_le_valutazioni(app, monkeypatch):
    asked = []

    def fake_get(url, headers=None, timeout=20):
        asked.append(url)
        return io.BytesIO((json.dumps(lichess_game('e4 e5', [{'eval': 10}, {'eval': 15}])) + '\n').encode())
    monkeypatch.setattr(app, 'http_get', fake_get)
    monkeypatch.setattr(app, 'lichess_token', lambda: '')
    out, err = app.fetch_lichess_games('io', 10)
    assert err is None and out[0]['an'] == [] and 'evals=true' in asked[0] and 'analysed' not in asked[0]
    app.fetch_lichess_games('io', 10, analysed=True)
    assert 'analysed=true' in asked[1]


def test_completa_le_analisi(app, client, monkeypatch):
    put(app, [rec('a', 'e4 e5', 1), rec('b', 'd4 d5', 2)])
    done = dict(rec('a', 'e4 e5', 1), an=[[0, 'm', 'd2d4', 20, -100]])
    nuova = dict(rec('z', 'c4 e5', 3), an=[])
    calls = []

    def fake(user, n, since=None, until=None, job=None, analysed=False):
        calls.append(analysed)
        return [done, nuova], None
    monkeypatch.setitem(app.FETCHERS, 'lichess', fake)
    r = sync(client, mode='analysed')
    assert r['success'] and r['updated'] == 1 and r['added'] == 0 and calls == [True]
    gd = app.load_games()['games']
    assert gd['lichess:a']['an'] == [[0, 'm', 'd2d4', 20, -100]]
    assert 'lichess:z' not in gd and 'an' not in gd['lichess:b']   # niente buchi: le nuove no
    # un download normale completa l'analisi di una partita gia' scaricata
    monkeypatch.setitem(app.FETCHERS, 'lichess', FakeFetcher([dict(rec('b', 'd4 d5', 2), an=[])]))
    sync(client, mode='full')
    assert app.load_games()['games']['lichess:b']['an'] == []
    # Chess.com non ha l'analisi: si torna al download normale
    f = FakeFetcher([])
    monkeypatch.setitem(app.FETCHERS, 'chesscom', f)
    r = client.post('/api/games/sync', json={'site': 'chesscom', 'user': 'io', 'mode': 'analysed'}).get_json()
    assert wait_job(client, r['job'])['success'] and len(f.calls) == 1


# ---------- deviazioni che rendono ----------

def test_deviazioni_che_rendono(app, client, import_pgn):
    import_pgn(REP, course='C', perspective='white')
    games = [rec('b%d' % i, 'e4 e5 Nf3 Nc6 Bc4 Bc5', i, result='win') for i in range(3)]       # 3.Bc4: 100%
    games += [rec('r%d' % i, 'e4 e5 Nf3 Nc6 Bb5 a6', 10 + i, result='loss') for i in range(2)]  # 3.Bb5: 0%
    games += [rec('d%d' % i, 'e4 e5 Nf3 Nc6 d4 exd4', 20 + i, result='win') for i in range(2)]  # troppo poche
    put(app, games)
    g = report(client)['good_devs']
    assert len(g) == 1
    x = g[0]
    assert x['move'] == '3.Bc4' and x['count'] == 3 and x['score'] == 100 and x['rep_score'] == 0
    assert x['rep_count'] == 2 and x['expected'] == ['3.Bb5'] and x['path'] == ucis('e4 e5 Nf3 Nc6')
    assert x['gain'] == 3.0 and len(x['games']) == 3
    # se la mossa del repertorio rende quanto la deviazione, niente segnalazione
    put(app, games[:3] + [rec('r%d' % i, 'e4 e5 Nf3 Nc6 Bb5 a6', 10 + i, result='win') for i in range(2)])
    assert report(client)['good_devs'] == []
    # filtri: valgono anche qui (solo bullet = nessuna partita)
    assert report(client, speeds='bullet')['good_devs'] == []


def test_deviazione_mai_giocata_la_mossa_del_repertorio(app, client, import_pgn):
    import_pgn(REP, course='C', perspective='white')
    put(app, [rec('w%d' % i, 'e4 e5 Nf3 Nc6 Bc4', i, result=r) for i, r in enumerate(['win', 'win', 'draw', 'loss'])])
    g = report(client)['good_devs']              # 2.5 su 4 = 62%: sopra il 60%
    assert len(g) == 1 and g[0]['rep_score'] is None and g[0]['rep_count'] == 0 and g[0]['score'] == 62
    put(app, [rec('w%d' % i, 'e4 e5 Nf3 Nc6 Bc4', i, result=r) for i, r in enumerate(['win', 'win', 'loss', 'loss'])])
    assert report(client)['good_devs'] == []     # 50%: sotto il 60% chiesto quando non c'e' confronto


# ---------- risposte alle uscite dell'avversario ----------

def test_risposte_alle_uscite(app, client, import_pgn):
    import_pgn(REP, course='C', perspective='white')
    put(app, [rec('a', 'e4 c5 Nf3 d6', 1, result='win'), rec('b', 'e4 c5 Nf3 Nc6', 2, result='loss'),
              rec('c', 'e4 c5 c3 d5', 3, result='win'), rec('d', 'e4 c5', 4)])
    ex = report(client)['exits']
    assert len(ex) == 1 and ex[0]['move'] == '1...c5' and ex[0]['count'] == 4
    assert [(x['move'], x['count'], x['score']) for x in ex[0]['replies']] == [('2.Nf3', 2, 50), ('2.c3', 1, 100)]


# ---------- primo errore dopo la teoria ----------

def test_primo_errore_dopo_la_teoria(app, client, import_pgn):
    import_pgn(REP, course='C', perspective='white')
    moves = 'e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 Nc3 b5'          # preparazione finita dopo 3.Bb5 (semimossa 5)
    an1 = [[2, 'b', 'f1c4', 20, -400],                     # dentro la preparazione: non conta
           [8, 'm', 'e1g1', 30, -120],                     # 5.Nc3? la prima dopo la teoria
           [10, 'b', 'a2a3', -120, -600]]
    g1 = dict(rec('a', moves, 1, result='loss'), an=an1)
    g2 = dict(rec('b', moves, 2, result='draw'), an=[[8, 'b', 'e1g1', 30, -350]])
    g3 = dict(rec('c', moves, 3), an=[])                   # analizzata, senza errori
    g4 = rec('d', moves, 4)                                # non analizzata
    g5 = dict(rec('e', 'e4 e5 Nf3 Nc6 Bb5', 5), an=[])     # finita dentro la preparazione: non conta
    g6 = dict(rec('f', 'e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 Nc3 Bc5 d3 h6 Nf3 d4 Ne2 b5 Bb3 a5 a4 bxa4 Rxa4 O-O O-O',
                  6), an=[[22, 'b', 'c2c3', 0, -500]])     # errore troppo tardi dopo la deviazione
    put(app, [g1, g2, g3, g4, g5, g6])
    r = report(client)
    t = r['tally']
    assert t['analysed'] == 4 and t['mistakes'] == 2
    assert len(r['mistakes']) == 1
    m = r['mistakes'][0]
    assert m['move'] == '5.Nc3' and m['best'] == '5.O-O' and m['best_uci'] == 'e1g1'
    assert m['count'] == 2 and m['blunders'] == 1 and m['drop'] == 380 and m['after'] == 2
    assert m['path'] == ucis(moves)[:8] and m['theory'] == ucis(moves)[:5]
    # col Nero: la valutazione persa si legge dal punto di vista del Nero
    import_pgn('1. e4 e5 *', course='N', perspective='black')
    put(app, [dict(rec('n', 'e4 e5 Nf3 f6', 1, color='black'), an=[[3, 'm', 'b8c6', 30, 180]])])
    m = report(client, color='black')['mistakes'][0]
    assert m['move'] == '2...f6' and m['best'] == '2...Nc6' and m['drop'] == 150 and m['after'] == 1


# ---------- aggiungi al repertorio ----------

def test_aggiungi_linea(app, client, import_pgn):
    import_pgn(REP, course='Spagnola', perspective='white')
    put(app, [dict(rec('a', 'e4 c5 Nf3 d6', 1), opening='Sicilian Defense: Old Sicilian'),
              dict(rec('b', 'e4 c5 Nf3 Nc6', 2), opening='Sicilian Defense: Old Sicilian'),
              dict(rec('c', 'e4 c5 Nf3', 3), opening='Sicilian Defense')])
    r = add_line(client, 'e4 c5 Nf3').get_json()
    assert r['success'] and r['course'] == 'Il mio repertorio'
    v = app.load_data()[r['id']]
    assert v['course'] == 'Il mio repertorio' and v['perspective'] == 'white'
    assert v['chapter'] == 'Spagnola'                    # esce dal corso Spagnola: il capitolo e' quello
    assert v['title'] == 'Sicilian Defense: Old Sicilian · 1...c5 2.Nf3'
    assert all(m['comment'] == '' for m in v['moves'])
    # di nuovo: c'e' gia'
    r2 = add_line(client, 'e4 c5 Nf3').get_json()
    assert r2['success'] and r2['existing'] and r2['id'] == r['id']
    # allungarla nello stesso corso la sostituisce (extend), non lascia un doppione
    r3 = add_line(client, 'e4 c5 Nf3 d6 d4').get_json()
    assert r3['success'] and r3['extended'] == r['id']
    data = app.load_data()
    assert r['id'] not in data and len(data[r3['id']]['moves']) == 5
    # adesso e' nel repertorio: l'uscita 1...c5 non c'e' piu', resta 2...Nc6 dentro la linea nuova
    assert [x['move'] for x in report(client)['exits']] == ['2...Nc6']
    # nel corso scelto, senza partite ne' repertorio: apertura e capitolo di ripiego
    r4 = add_line(client, 'd4', course='Mio').get_json()
    v = app.load_data()[r4['id']]
    assert v['course'] == 'Mio' and v['chapter'] == 'Generale' and v['title'] == 'Linea · 1.d4'


def test_aggiungi_linea_rifiuta_dati_sbagliati(app, client):
    assert add_line(client, 'e4 e5').status_code == 400           # col Bianco l'ultima mossa dev'essere tua
    assert add_line(client, 'e4 e5', color='black').status_code == 200
    assert client.post('/api/games/add_line', json={'color': 'white', 'path': ['e2e5']}).status_code == 400
    assert client.post('/api/games/add_line', json={'color': 'white', 'path': []}).status_code == 400
    assert client.post('/api/games/add_line', json={'color': 'white', 'path': [7]}).status_code == 400


def test_save_variation_invariato(client):
    r = client.post('/api/save_variation', json={'title': 'X', 'moves': ['e2e4']})
    assert r.status_code == 200 and r.get_json()['success']
    r = client.post('/api/save_variation', json={'title': 'Y', 'moves': ['e2e4']})
    assert r.status_code == 409 and r.get_json()['existingId']
    assert client.post('/api/save_variation', json={'title': 'Z', 'moves': ['e2e5']}).status_code == 400
