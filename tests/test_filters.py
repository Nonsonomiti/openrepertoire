# Pacchetto 2: filtri (cadenza, periodo, valutate), punteggio per riga, piu' account, statistiche per linea.
import time

from test_games import FakeFetcher, rec, sync

DAY = 86400 * 1000


def now_ms(days_ago=0):
    return int(time.time() * 1000) - days_ago * DAY


def put(app, games, accounts=None):
    app.save_games({'games': {g['site'] + ':' + g['id']: g for g in games}, 'accounts': accounts or {}, 'opponents': {}})


def report(client, **q):
    return client.get('/api/games/report', query_string=dict({'color': 'white'}, **q)).get_json()


def test_filter_args(app):
    f = app._filter_args({'speeds': 'blitz,rapid,boh', 'period': '6', 'rated': '1'})
    assert f == (('blitz', 'rapid'), 6, True)
    assert app._filter_args({}) == ((), 0, False)
    assert app._filter_args({'speeds': ','.join(app.SPEEDS)})[0] == ()   # tutte = nessun filtro
    assert app._filter_args({'period': 'x'})[1] == 0
    assert app._speed_class('ultraBullet') == 'bullet' and app._speed_class('daily') == 'correspondence'


def test_filtri_cadenza_periodo_valutate(app, client):
    a = dict(rec('a', 'e4 e5', now_ms(10)), speed='blitz', rated=True)
    b = dict(rec('b', 'e4 c5', now_ms(10)), speed='bullet', rated=False)
    c = dict(rec('c', 'e4 e6', now_ms(400)), speed='daily', rated=True)
    d = rec('d', 'd4 d5', now_ms(5))
    d['speed'] = 'rapid'
    del d['rated']   # scaricata prima che l'app salvasse "valutata"
    put(app, [a, b, c, d])
    assert report(client)['tally']['games'] == 4
    assert report(client, speeds='blitz')['tally']['games'] == 1
    assert report(client, speeds='correspondence')['tally']['games'] == 1   # daily di Chess.com
    assert report(client, speeds='blitz,bullet')['tally']['games'] == 2
    assert report(client, period=12)['tally']['games'] == 3
    t = report(client, rated=1)['tally']
    assert t['games'] == 2 and t['rated_unknown'] == 1
    # il filtro vale anche per l'albero
    tree = client.post('/api/games/tree', json={'color': 'white', 'path': [], 'speeds': 'blitz'}).get_json()
    assert [m['san'] for m in tree['moves']] == ['e4'] and tree['moves'][0]['games'] == 1
    tree = client.post('/api/games/tree', json={'color': 'white', 'path': []}).get_json()
    assert {m['san']: m['games'] for m in tree['moves']} == {'e4': 3, 'd4': 1}


def test_piu_account_per_sito(app, client):
    g1 = rec('a', 'e4 e5', 1, user='io')
    g2 = rec('b', 'e4 c5', 2, user='blitzer')
    g3 = rec('c', 'd4 d5', 3, site='chesscom', user='io')
    put(app, [g1, g2, g3])
    assert report(client, account='lichess:io')['tally']['games'] == 1
    assert report(client, account='lichess:io,lichess:blitzer')['tally']['games'] == 2
    assert report(client, account='')['tally']['games'] == 3
    tree = client.post('/api/games/tree', json={'color': 'white', 'path': [],
                                                'account': ['lichess:blitzer', 'chesscom:io']}).get_json()
    assert {m['san'] for m in tree['moves']} == {'e4', 'd4'}


def test_due_account_lichess_scaricati(app, client, monkeypatch):
    monkeypatch.setitem(app.FETCHERS, 'lichess', FakeFetcher([rec('a', 'e4 e5', 100, user='io')]))
    sync(client, max=100)
    f2 = FakeFetcher([rec('z', 'd4 d5', 100, user='altro')])
    monkeypatch.setitem(app.FETCHERS, 'lichess', f2)
    r = client.post('/api/games/sync', json={'site': 'lichess', 'user': 'altro', 'max': 100}).get_json()
    from test_games import wait_job
    wait_job(client, r['job'])
    s = client.get('/api/personal/state').get_json()
    assert sorted(a['key'] for a in s['accounts']) == ['lichess:altro', 'lichess:io']
    assert s['by_speed'] == {'blitz': 2}


def test_punteggio_e_ordinamento(app, client, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bb5 *', course='C', perspective='white')
    games = [
        # l'avversario esce con 1...c5 tre volte: 1 vinta, 2 perse
        rec('a', 'e4 c5', 1, result='win'), rec('b', 'e4 c5', 2, result='loss'), rec('c', 'e4 c5', 3, result='loss'),
        # esce con 1...e6 una volta, persa: meno frequente ma...
        rec('d', 'e4 e6', 4, result='loss'),
        # 2...d6 due volte, patte
        rec('e', 'e4 e5 Nf3 d6', 5, result='draw'), rec('f', 'e4 e5 Nf3 d6', 6, result='draw'),
        # io devio con 2.Bc4 (persa)
        rec('g', 'e4 e5 Bc4 Nc6', 7, result='loss'),
        # linea completa, vinta
        rec('h', 'e4 e5 Nf3 Nc6 Bb5 a6', 8, result='win'),
    ]
    put(app, games)
    r = report(client)
    t = r['tally']
    assert t['games'] == 8 and t['score'] == round(100 * 3 / 8)
    ex = {x['move']: x for x in r['exits']}
    assert ex['1...c5']['count'] == 3 and ex['1...c5']['score'] == 33 and ex['1...c5']['lost'] == 2
    assert ex['2...d6']['score'] == 50 and ex['2...d6']['lost'] == 1
    assert [x['move'] for x in r['exits']][:2] == ['1...c5', '2...d6']        # per frequenza
    r2 = report(client, sort='loss')
    assert [x['move'] for x in r2['exits']] == ['1...c5', '2...d6', '1...e6']   # per punti persi (a pari punti, la piu' frequente)
    assert r['devs'][0]['score'] == 0 and r['devs'][0]['lost'] == 1
    # statistiche per linea: una sola linea nel repertorio, tutte le partite in repertorio ci passano
    (ln,) = r['lines']
    assert ln['games'] == 8 and ln['full'] == 1 and ln['win'] == 2 and ln['loss'] == 4 and ln['draw'] == 2
    assert ln['path'] == ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5'] and ln['score'] == round(100 * 3 / 8)


def test_statistiche_per_linea_sceglie_la_linea_giocata(app, client, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 Nc6 3. Bb5 *', course='C', perspective='white')
    import_pgn('1. e4 c5 2. Nf3 d6 3. d4 *', course='C', perspective='white')
    put(app, [rec('a', 'e4 c5 Nf3 d6 d4 cxd4', 1, result='win'), rec('b', 'e4 c5 Nf3 Nc6', 2, result='draw'),
              rec('c', 'e4 e5 Nf3 Nc6 Bb5', 3, result='loss')])
    r = report(client)
    lines = {ln['path'][1]: ln for ln in r['lines']}
    assert lines['c7c5']['games'] == 2 and lines['c7c5']['full'] == 1 and lines['c7c5']['score'] == 75
    assert lines['e7e5']['games'] == 1 and lines['e7e5']['score'] == 0


def test_sync_completa_rated_mancante(app, client, monkeypatch):
    old = rec('a', 'e4 e5', 100)
    del old['rated']
    put(app, [old], {'lichess:io': {'key': 'lichess:io', 'site': 'lichess', 'user': 'io', 'name': 'io', 'last_ts': None}})
    monkeypatch.setitem(app.FETCHERS, 'lichess', FakeFetcher([rec('a', 'e4 e5', 100)]))
    res = sync(client, max=100, mode='full')
    assert res['added'] == 0
    assert app.load_games()['games']['lichess:a']['rated'] is True


def test_avversario_filtri_e_punteggio(app, client, monkeypatch, import_pgn):
    import_pgn('1. e4 e5 2. Nf3 *', course='C', perspective='white')
    games = [dict(rec('a', 'e4 c5', now_ms(1), color='black', user='tu', result='win'), speed='blitz'),
             dict(rec('b', 'e4 c5', now_ms(2), color='black', user='tu', result='loss'), speed='blitz'),
             dict(rec('c', 'e4 e6', now_ms(3), color='black', user='tu', result='win'), speed='bullet')]
    monkeypatch.setitem(app.FETCHERS, 'lichess', FakeFetcher(games))
    body = {'site': 'lichess', 'user': 'tu', 'color': 'white', 'max': 300}
    from test_games import wait_job
    wait_job(client, client.post('/api/opponent/scan', json=body).get_json()['job'])
    r = client.post('/api/opponent/scan', json=body).get_json()
    assert r['games'] == 3
    assert {x['move']: x['score'] for x in r['exits']} == {'1...c5': 50, '1...e6': 100}
    r = client.post('/api/opponent/scan', json=dict(body, speeds='blitz')).get_json()
    assert r['games'] == 2 and r['total'] == 3
    t = client.post('/api/opponent/tree', json={'key': r['key'], 'color': 'white', 'path': ['e2e4'], 'speeds': 'bullet'}).get_json()
    assert [m['san'] for m in t['moves']] == ['e6']
