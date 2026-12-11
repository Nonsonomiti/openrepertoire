# Copertura del repertorio (/api/coverage, in background): risposte frequenti dell'avversario non coperte,
# pesate da quanto spesso ci arrivi. L'explorer di Lichess e' finto: niente rete nei test.
import time

import pytest

# Col Bianco: 1. e4 e poi 1...e5 2. Nf3 e 1...c5 2. Nf3; manca 1...e6
REP = '[Event "A"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "B"]\n\n1. e4 c5 2. Nf3 d6 3. d4 *\n'

# risposte del database per posizione (FEN senza contatori -> [(san, partite)])
DB = {
    'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -': [('e5', 400), ('c5', 300), ('e6', 200), ('c6', 90), ('a6', 10)],
    'rnbqkbnr/pp1ppppp/8/2p5/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq -': [('d6', 50), ('Nc6', 50)],
}


@pytest.fixture
def fake_explorer(app, monkeypatch):
    calls = []

    def fake(db, params, token):
        calls.append((db, params))
        fen = ' '.join(params['fen'].split()[:4])
        return {'moves': [{'san': s, 'uci': '', 'white': n, 'draws': 0, 'black': 0} for s, n in DB.get(fen, [])]}, None
    monkeypatch.setattr(app, 'explorer_get', fake)
    monkeypatch.setattr(app, 'lichess_token', lambda: 'lip_test')
    return calls


def _run(client, **body):
    j = client.post('/api/coverage', json=dict(perspective='white', **body)).get_json()
    for _ in range(200):
        j = client.get('/api/jobs/' + j['id']).get_json()
        if j['state'] == 'done':
            return j['result']
        time.sleep(0.01)
    raise AssertionError('job non finito')


def test_buchi_pesati(client, import_pgn, fake_explorer):
    import_pgn(REP, course='C', perspective='white')
    r = _run(client, db='lichess', speeds='blitz', ratings='2000')
    assert r['success'] and r['asked'] == 2
    got = [(g['san'], g['share'], g['weight'], g['line']) for g in r['gaps']]
    # dopo 1. e4: e6 (20%) e c6 (9%); a6 (1%) sotto la soglia del 2%. Dopo 2...Nc6 (50% di 1...c5 = 30%): 15%
    assert got == [('e6', 20.0, 20.0, '1. e4'), ('Nc6', 50.0, 15.0, '1. e4 c5 2. Nf3'), ('c6', 9.0, 9.0, '1. e4')]
    assert r['gaps'][0]['path'] == ['e2e4'] and r['gaps'][0]['uci'] == 'e7e6'
    # coperto: 1...e5 (40%) e 1...c5 2. Nf3 d6 (15%); scoperto: 20 + 9 + 1 + 15
    assert (r['covered'], r['uncovered'], r['rest']) == (55, 45, 0)
    assert fake_explorer[0][0] == 'lichess' and fake_explorer[0][1]['speeds'] == 'blitz'


def test_maestri_senza_filtri_online(client, import_pgn, fake_explorer):
    import_pgn(REP, course='C', perspective='white')
    _run(client, db='masters', speeds='blitz', ratings='2000', since='2015')
    params = fake_explorer[0][1]
    assert fake_explorer[0][0] == 'masters' and 'speeds' not in params and 'ratings' not in params and params['since'] == '2015'


def test_limite_di_richieste(client, import_pgn, fake_explorer, app, monkeypatch):
    import_pgn(REP, course='C', perspective='white')
    monkeypatch.setattr(app, 'COVERAGE_MAX', 1)
    r = _run(client, db='lichess')
    assert r['asked'] == 1 and r['rest'] == 30        # la posizione dopo 1...c5 non e' stata interrogata


def test_senza_token(client, app, monkeypatch):
    monkeypatch.setattr(app, 'lichess_token', lambda: '')
    assert client.post('/api/coverage', json={'perspective': 'white'}).get_json() == {'error': 'no_token'}


def test_errore_dell_explorer(client, import_pgn, app, monkeypatch):
    import_pgn(REP, course='C', perspective='white')
    monkeypatch.setattr(app, 'lichess_token', lambda: 'lip_test')
    monkeypatch.setattr(app, 'explorer_get', lambda db, params, token: (None, 'rate_limit'))
    assert _run(client, db='lichess') == {'success': False, 'error': 'rate_limit'}
