# Partite scaricate (Lichess / Chess.com): games.json, download incrementale in background, alberi.
# Nessuna rete: i fetcher e http_get sono finti.
import io
import json
import time
from datetime import datetime

import chess


def wait_job(client, job):
    for _ in range(200):
        j = client.get('/api/jobs/' + job['id']).get_json()
        if j['state'] == 'done':
            return j['result']
        time.sleep(0.01)
    raise AssertionError('job mai finito')


def rec(gid, moves, ts, color='white', result='win', site='lichess', user='io'):
    """Un record come quelli di _lichess_record / _chesscom_record."""
    b, ucis = chess.Board(), []
    for san in moves.split():
        ucis.append(b.push_san(san).uci())
    return {'site': site, 'id': gid, 'url': '', 'user': user, 'color': color, 'opp': 'x', 'rating': 1500,
            'opp_rating': 1500, 'result': result, 'speed': 'blitz', 'rated': True, 'ts': ts, 'opening': '',
            'uci': ' '.join(ucis), 'san': moves}


class FakeFetcher:
    """Sostituisce FETCHERS[site]: registra gli argomenti e restituisce le partite preparate."""
    def __init__(self, games, err=None):
        self.games, self.err, self.calls = games, err, []

    def __call__(self, user, n, since=None, until=None, job=None):
        self.calls.append({'n': n, 'since': since, 'until': until})
        out = [g for g in sorted(self.games, key=lambda g: -g['ts'])
               if (not since or g['ts'] > since) and (not until or g['ts'] < until)][:n]
        return out, self.err


def sync(client, **kw):
    r = client.post('/api/games/sync', json=dict(site='lichess', user='io', **kw)).get_json()
    assert r['success'] and r['job']
    return wait_job(client, r['job'])


# ---------- games.json e migrazione ----------

def test_migrazione_da_personal(app):
    old = {'games': {'lichess:a': rec('a', 'e4 e5', 1)}, 'accounts': {'lichess:io': {'key': 'lichess:io'}},
           'opponents': {}, 'notes': {'k': {'text': 'nota'}}, 'endgames': {}}
    app.save_data(old, app.PERSONAL_FILE)
    gd = app.load_games()
    assert list(gd['games']) == ['lichess:a'] and 'lichess:io' in gd['accounts']
    p = app.load_data(app.PERSONAL_FILE)
    assert 'games' not in p and 'accounts' not in p and p['notes']['k']['text'] == 'nota'
    assert 'games' in app.load_data(app.PERSONAL_FILE + '.bak')   # la copia di prima resta
    # una richiesta che salva personal.json con le partite vecchie non le rimette li'
    app.save_personal(old)
    assert 'games' not in app.load_data(app.PERSONAL_FILE)


def test_senza_partite_niente_migrazione(app):
    app.save_data({'notes': {}}, app.PERSONAL_FILE)
    assert app.load_games()['games'] == {}
    assert not __import__('os').path.exists(app.GAMES_FILE)


# ---------- record dai due siti ----------

def test_record_lichess(app):
    g = {'id': 'abc', 'variant': 'standard', 'status': 'mate', 'rated': True, 'speed': 'blitz', 'createdAt': 5,
         'winner': 'black', 'moves': 'e4 c5 Nf3', 'opening': {'name': 'Sicilian Defense'},
         'players': {'white': {'user': {'id': 'io', 'name': 'Io'}, 'rating': 1500},
                     'black': {'user': {'id': 'tu', 'name': 'Tu'}, 'rating': 1600}}}
    r = app._lichess_record(g, 'Io')
    assert r['color'] == 'white' and r['result'] == 'loss' and r['rated'] is True
    assert r['uci'] == 'e2e4 c7c5 g1f3' and r['opp'] == 'Tu'


def test_record_chesscom(app):
    g = {'rules': 'chess', 'rated': False, 'time_class': 'rapid', 'end_time': 7, 'url': 'https://www.chess.com/game/live/99',
         'white': {'username': 'Tu', 'result': 'checkmated', 'rating': 1400},
         'black': {'username': 'IO', 'result': 'win', 'rating': 1450},
         'pgn': '[Event "x"]\n\n1. d4 d5 2. c4 *'}
    r = app._chesscom_record(g, 'io')
    assert r['color'] == 'black' and r['result'] == 'win' and r['rated'] is False
    assert r['id'] == '99' and r['ts'] == 7000 and r['san'] == 'd4 d5 c4'


# ---------- download incrementale ----------

def test_sync_incrementale(app, client, monkeypatch):
    f = FakeFetcher([rec('a', 'e4 e5', 100), rec('b', 'd4 d5', 200)])
    monkeypatch.setitem(app.FETCHERS, 'lichess', f)
    r = sync(client, max=300)
    assert r['added'] == 2 and f.calls[-1] == {'n': 300, 'since': None, 'until': None}
    acc = app.load_games()['accounts']['lichess:io']
    assert acc['last_ts'] == 200 and acc['first_ts'] == 100 and acc['all']   # meno di 300: c'e' tutto
    f.games.append(rec('c', 'c4 e5', 300))
    r = sync(client, max=300)   # il secondo prende solo le nuove, senza il limite basso dell'utente
    assert r['added'] == 1 and f.calls[-1]['since'] == 200 and f.calls[-1]['n'] == app.SYNC_NEW_CAP
    assert app.load_games()['accounts']['lichess:io']['last_ts'] == 300


def test_sync_interrotto_non_salta_partite(app, client, monkeypatch):
    f = FakeFetcher([rec('a', 'e4 e5', 100)])
    monkeypatch.setitem(app.FETCHERS, 'lichess', f)
    sync(client)
    # due partite nuove, ma il download si interrompe dopo la piu' recente
    f.games += [rec('b', 'd4 d5', 200), rec('c', 'c4 e5', 300)]
    monkeypatch.setitem(app.FETCHERS, 'lichess', lambda user, n, since=None, until=None, job=None: ([f.games[-1]], 'rate_limit'))
    r = sync(client)
    assert r['added'] == 1 and r['error'] == 'rate_limit'
    assert app.load_games()['accounts']['lichess:io']['last_ts'] == 100   # non avanza: 'b' non va persa
    monkeypatch.setitem(app.FETCHERS, 'lichess', f)
    r = sync(client)
    assert f.calls[-1]['since'] == 100 and r['added'] == 1 and r['count'] == 3


def test_sync_piu_vecchie(app, client, monkeypatch):
    f = FakeFetcher([rec(str(i), 'e4 e5', i) for i in range(1, 11)])
    monkeypatch.setitem(app.FETCHERS, 'lichess', f)
    sync(client, max=3)
    acc = app.load_games()['accounts']['lichess:io']
    assert acc['first_ts'] == 8 and not acc['all']
    r = sync(client, max=3, mode='older')
    assert f.calls[-1]['until'] == 8 and r['added'] == 3 and r['count'] == 6
    acc = app.load_games()['accounts']['lichess:io']
    assert acc['first_ts'] == 5 and acc['last_ts'] == 10
    r = sync(client, max=100, mode='older')
    assert r['added'] == 4 and r['all']


def test_annulla(app, client, monkeypatch):
    def slow(user, n, since=None, until=None, job=None):
        out = []
        try:
            for i in range(1000):
                out.append(rec(str(i), 'e4', 1000 - i))
                app._tick(job, len(out))
                time.sleep(0.002)
        except app.Cancelled:
            return out, 'cancelled'
        return out, None
    monkeypatch.setitem(app.FETCHERS, 'lichess', slow)
    r = client.post('/api/games/sync', json={'site': 'lichess', 'user': 'io'}).get_json()
    time.sleep(0.05)
    assert client.post('/api/jobs/%s/cancel' % r['job']['id']).get_json()['success']
    res = wait_job(client, r['job'])
    assert res['error'] == 'cancelled' and 0 < res['count'] < 1000


def test_chesscom_salta_i_mesi_gia_scaricati(app, monkeypatch):
    def month_ts(y, m, d=15):
        return int(datetime(y, m, d).timestamp())
    base = 'https://api.chess.com/pub/player/io/games/'
    months = {'2026/10': [month_ts(2026, 10)], '2026/11': [month_ts(2026, 11)], '2026/12': [month_ts(2026, 12, 1), month_ts(2026, 12, 9)]}
    asked = []

    def fake_get(url, headers=None, timeout=20):
        asked.append(url)
        if url.endswith('archives'):
            body = {'archives': [base + k for k in sorted(months)]}
        else:
            k = '/'.join(url.split('/')[-2:])
            body = {'games': [{'rules': 'chess', 'end_time': t, 'url': 'https://www.chess.com/game/live/%d' % t,
                               'white': {'username': 'io', 'result': 'win'}, 'black': {'username': 'x', 'result': 'resigned'},
                               'pgn': '1. e4 e5 *'} for t in months[k]]}
        return io.BytesIO(json.dumps(body).encode())
    monkeypatch.setattr(app, 'http_get', fake_get)
    out, err = app.fetch_chesscom_games('io', 100, since=month_ts(2026, 12, 1) * 1000)
    assert err is None and len(out) == 1 and asked[1:] == [base + '2026/12']   # solo il mese in corso
    asked.clear()
    out, err = app.fetch_chesscom_games('io', 100, until=month_ts(2026, 11) * 1000)
    assert len(out) == 1 and asked[1:] == [base + '2026/11', base + '2026/10']   # dicembre saltato


# ---------- albero delle partite (indice delle posizioni) ----------

def test_albero_con_trasposizioni(app, client):
    games = {'lichess:' + g['id']: g for g in [
        rec('a', 'e4 e5 Nf3 Nc6', 1, result='win'),
        rec('b', 'Nf3 Nc6 e4 e5', 2, result='loss'),     # stessa posizione dopo 4 semimosse
        rec('c', 'e4 c5', 3, result='draw'),
        rec('d', 'd4 d5', 4, color='black', result='win')]}
    app.save_games({'games': games, 'accounts': {}, 'opponents': {}})
    t = client.post('/api/games/tree', json={'color': 'white', 'path': []}).get_json()
    assert {m['san']: m['games'] for m in t['moves']} == {'e4': 2, 'Nf3': 1}
    e4 = next(m for m in t['moves'] if m['san'] == 'e4')
    assert (e4['white'], e4['draws'], e4['black']) == (1, 1, 0)
    path = [chess.Move.from_uci(u).uci() for u in games['lichess:a']['uci'].split()]
    t = client.post('/api/games/tree', json={'color': 'white', 'path': path}).get_json()
    assert t['moves'] == []   # le partite finiscono li'
    t = client.post('/api/games/tree', json={'color': 'white', 'path': path[:3]}).get_json()
    assert [m['san'] for m in t['moves']] == ['Nc6']
    # un download nuovo cambia games.json: l'indice si ricostruisce
    gd = app.load_games()
    gd['games']['lichess:e'] = rec('e', 'e4 e6', 5)
    app.save_games(gd)
    t = client.post('/api/games/tree', json={'color': 'white', 'path': []}).get_json()
    assert {m['san']: m['games'] for m in t['moves']}['e4'] == 3


def test_report_e_stato(app, client):
    app.save_games({'games': {'lichess:a': rec('a', 'e4 e5', 1)},
                    'accounts': {'lichess:io': {'key': 'lichess:io', 'site': 'lichess', 'user': 'io', 'name': 'io', 'count': 1}},
                    'opponents': {}})
    s = client.get('/api/personal/state').get_json()
    assert s['games'] == 1 and s['by_color']['white'] == 1 and s['jobs'] == []
    r = client.get('/api/games/report?color=white').get_json()
    assert r['tally']['games'] == 1
    assert client.post('/api/games/remove', json={'key': 'lichess:io'}).get_json()['success']
    assert app.load_games()['games'] == {}


# ---------- avversario ----------

def test_avversario_riscarica_solo_le_nuove(app, client, monkeypatch):
    f = FakeFetcher([rec('a', 'e4 e5', 100, color='black', user='tu'), rec('b', 'd4 d5', 200, color='black', user='tu')])
    monkeypatch.setitem(app.FETCHERS, 'lichess', f)
    body = {'site': 'lichess', 'user': 'tu', 'color': 'white', 'max': 300}
    r = client.post('/api/opponent/scan', json=body).get_json()
    assert wait_job(client, r['job'])['count'] == 2
    r = client.post('/api/opponent/scan', json=body).get_json()
    assert r['success'] and r['total'] == 2 and r['games'] == 2
    f.games.append(rec('c', 'c4 e5', 300, color='black', user='tu'))
    r = client.post('/api/opponent/scan', json=dict(body, refresh=True)).get_json()
    res = wait_job(client, r['job'])
    assert f.calls[-1]['since'] == 200 and res['added'] == 1 and res['count'] == 3
    t = client.post('/api/opponent/tree', json={'key': 'lichess:tu', 'color': 'white', 'path': []}).get_json()
    assert {m['san'] for m in t['moves']} == {'e4', 'd4', 'c4'}
