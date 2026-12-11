# Calendario di studio nelle Statistiche: ripassi per giornata di studio (activity) e carico a 30 giorni.
from datetime import datetime, timedelta


def _line(import_pgn, app, course='C', pgn='1. e4 e5 2. Nf3 Nc6 *'):
    import_pgn(pgn, course=course, perspective='white')
    return next(vid for vid, v in app.load_data().items() if v['course'] == course)


def _history(app, vid, dates):
    prog = app.load_progress()
    e = app._entry(prog, vid)
    e['stats']['history'] = [{'date': d.isoformat(), 'q': 5} for d in dates]
    prog[vid] = e
    app.save_progress(prog)


def test_ripassi_per_giornata_di_studio(client, import_pgn, app):
    vid = _line(import_pgn, app)
    sday = app.study_day(datetime.now())
    noon = datetime.combine(sday, datetime.min.time()) + timedelta(hours=12)
    _history(app, vid, [noon, noon + timedelta(hours=1), noon - timedelta(days=3),
                        # alle 2 di notte conta ancora il giorno prima
                        datetime.combine(sday - timedelta(days=5), datetime.min.time()) + timedelta(hours=26),
                        noon - timedelta(days=7 * app.ACTIVITY_WEEKS + 3)])   # troppo vecchio: fuori
    s = client.get('/api/stats').get_json()
    assert s['study_day'] == sday.isoformat() and s['activity_weeks'] == app.ACTIVITY_WEEKS
    assert s['activity'] == {sday.isoformat(): 2, (sday - timedelta(days=3)).isoformat(): 1,
                             (sday - timedelta(days=5)).isoformat(): 1}


def test_contano_anche_finali_e_altri_gruppi(client, import_pgn, app):
    a = _line(import_pgn, app, 'A')
    b = _line(import_pgn, app, 'B', '1. d4 d5 *')
    sday = app.study_day(datetime.now())
    noon = datetime.combine(sday, datetime.min.time()) + timedelta(hours=12)
    _history(app, a, [noon])
    _history(app, b, [noon - timedelta(days=1)])
    client.post('/api/groups', json={'action': 'create', 'path': 'G'})
    client.post('/api/groups', json={'action': 'set', 'course': 'A', 'groups': ['G']})
    s = client.get('/api/stats', query_string={'group': 'G'}).get_json()
    assert s['total'] == 1                                   # le statistiche sono del gruppo...
    assert sum(s['activity'].values()) == 2                  # ...il calendario e' tuo, come la serie


def test_carico_a_trenta_giorni(client, import_pgn, app):
    vid = _line(import_pgn, app)
    client.post('/api/review', json={'id': vid, 'quality': 5})
    prog = app.load_progress()
    e = app._entry(prog, vid)
    e['srs'].update(next_review=(datetime.now() + timedelta(days=25)).isoformat(), interval=20)
    prog[vid] = e
    app.save_progress(prog)
    up = client.get('/api/stats').get_json()['upcoming']
    assert list(up.values()) == [1]
