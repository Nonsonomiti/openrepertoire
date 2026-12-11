# Prepara il torneo (/api/prepare): le linee imparate di un corso o gruppo distribuite sui giorni che mancano.
import ast
import os
import re
from datetime import datetime, timedelta


def _setup(client, import_pgn, app, n=6, course='C', learn=None):
    pgn = ''.join('[Event "L%d"]\n\n1. e4 e5 2. Nf3 %s *\n\n' % (i, san)
                  for i, san in enumerate(['Nc6', 'd6', 'Nf6', 'f5', 'Qe7', 'Bc5', 'f6', 'h6'][:n]))
    import_pgn(pgn, course=course, perspective='white')
    ids = sorted(vid for vid, v in app.load_data().items() if v['course'] == course)
    for vid in ids[:learn if learn is not None else n]:
        client.post('/api/review', json={'id': vid, 'quality': 5})
    # tutte lontane: fra 60 giorni
    prog = app.load_progress()
    for vid in ids:
        e = app._entry(prog, vid)
        e['srs'].update(next_review=(datetime.now() + timedelta(days=60)).isoformat(), interval=30)
        prog[vid] = e
    app.save_progress(prog)
    return ids


def _day(app, k):
    return (app.study_day(datetime.now()) + timedelta(days=k)).isoformat()


def _due_days(app, ids):
    """Giornata di studio (0 = oggi) in cui scade ogni linea."""
    today = app.study_day(datetime.now())
    return sorted((app.study_day(datetime.fromisoformat(app.load_data()[v]['srs']['next_review'])) - today).days for v in ids)


def test_distribuisce_sui_giorni_prima_del_torneo(client, import_pgn, app):
    ids = _setup(client, import_pgn, app, n=6)
    before = {v: dict(app.load_data()[v]['srs']) for v in ids}
    r = client.post('/api/prepare', json={'course': 'C', 'date': _day(app, 3)}).get_json()
    assert r['success'] and r['total'] == 6 and r['moved'] == 6 and r['days'] == 3 and r['per_day'] == 2
    assert _due_days(app, ids) == [0, 0, 1, 1, 2, 2]           # il giorno del torneo (3) resta libero
    for v in ids:                                              # cambia solo la scadenza
        srs = app.load_data()[v]['srs']
        assert {k: srs[k] for k in ('rep', 'interval', 'ease')} == {k: before[v][k] for k in ('rep', 'interval', 'ease')}
    # quelle di oggi sono gia' in Ripassa
    assert len(client.get('/api/due').get_json()['review']) == 2


def test_non_rimanda_le_linee_gia_in_tempo(client, import_pgn, app):
    ids = _setup(client, import_pgn, app, n=4)
    prog = app.load_progress()
    e = app._entry(prog, ids[0])
    e['srs']['next_review'] = (datetime.now() - timedelta(days=2)).isoformat()   # gia' scaduta
    prog[ids[0]] = e
    app.save_progress(prog)
    r = client.post('/api/prepare', json={'course': 'C', 'date': _day(app, 2)}).get_json()
    assert r['total'] == 4 and r['moved'] == 3
    assert app.load_data()[ids[0]]['srs']['next_review'] == e['srs']['next_review']


def test_nuove_e_in_pausa_fuori(client, import_pgn, app):
    ids = _setup(client, import_pgn, app, n=5, learn=3)
    client.post('/api/pause', json={'ids': [ids[0]], 'paused': True})
    r = client.post('/api/prepare', json={'course': 'C', 'date': _day(app, 5)}).get_json()
    assert r['total'] == 2 and r['unlearned'] == 2


def test_gruppo_e_annulla(client, import_pgn, app):
    ids = _setup(client, import_pgn, app, n=3)
    _setup(client, import_pgn, app, n=2, course='Altro')
    client.post('/api/groups', json={'action': 'create', 'path': 'Torneo'})
    client.post('/api/groups', json={'action': 'set', 'course': 'C', 'groups': ['Torneo']})
    old = {v: app.load_data()[v]['srs']['next_review'] for v in ids}
    r = client.post('/api/prepare', json={'group': 'Torneo', 'date': _day(app, 1)}).get_json()
    assert r['total'] == 3 and _due_days(app, ids) == [0, 0, 0]
    u = client.post('/api/prepare', json={'restore': r['restore']}).get_json()
    assert u['count'] == 3
    assert {v: app.load_data()[v]['srs']['next_review'] for v in ids} == old


def test_date_non_valide(client, import_pgn, app):
    _setup(client, import_pgn, app, n=2)
    for date in (_day(app, 0), _day(app, -3), 'domani', None):
        assert client.post('/api/prepare', json={'course': 'C', 'date': date}).status_code == 400
    assert client.post('/api/prepare', json={'date': _day(app, 3)}).status_code == 400   # senza corso ne' gruppo


def test_ogni_messaggio_del_server_ha_la_traduzione():
    src = open(os.path.join(os.path.dirname(__file__), '..', 'app.py')).read()
    start = src.index('MSG_EN = {')
    msg_en = ast.literal_eval(src[start + len('MSG_EN = '):src.index('\n}\n', start) + 2])
    assert sorted(set(m for m in re.findall(r'\btr\("((?:[^"\\]|\\.)*)"\)', src) if m not in msg_en)) == []
