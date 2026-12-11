# Protezione dei dati: copie giornaliere a rotazione, cestino per corsi e varianti eliminati,
# lock sulle scritture concorrenti, avviso per le linee gia' presenti in altri corsi all'import.
import json
import os
import threading
from datetime import datetime, timedelta

PGN_A = '[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 *\n\n[Event "B"]\n\n1. d4 d5 2. c4 *\n'
PGN_B = '[Event "B"]\n\n1. d4 d5 2. c4 *\n\n[Event "C"]\n\n1. c4 e5 *\n'


def courses(app):
    return sorted((v['course'], v['title']) for v in app.load_data().values())


# ---------- A4: linee gia' presenti in altri corsi ----------

def test_import_dice_le_linee_gia_in_altri_corsi(import_pgn, app):
    assert import_pgn(PGN_A, course='Primo')['imported'] == 2
    r = import_pgn(PGN_B, course='Secondo')
    assert r['imported'] == 1
    assert r['elsewhere'] == [{'course': 'Primo', 'count': 1}]
    assert r['already'] == 0
    # la linea comune resta nel primo corso, una sola scheda
    assert [c for c, _ in courses(app)].count('Primo') == 2


def test_reimport_stesso_corso_non_e_altrove(import_pgn):
    import_pgn(PGN_A, course='Primo')
    r = import_pgn(PGN_A, course='Primo')
    assert r['imported'] == 0 and r['already'] == 2 and r['elsewhere'] == []


def test_ramo_ripetuto_nello_stesso_file_non_conta(import_pgn):
    r = import_pgn(PGN_A + '\n' + '[Event "A2"]\n\n1. e4 e5 2. Nf3 Nc6 *\n', course='Primo')
    assert r['imported'] == 2 and r['already'] == 0 and r['elsewhere'] == []


def test_salva_variante_doppione_dice_il_corso(client, import_pgn):
    import_pgn(PGN_A, course='Primo')
    r = client.post('/api/save_variation', json={'title': 'x', 'course': 'Altro',
                                                  'moves': ['d2d4', 'd7d5', 'c2c4']})
    assert r.status_code == 409
    j = r.get_json()
    assert j['existingCourse'] == 'Primo' and 'Primo' in j['error']


# ---------- A1: cestino ----------

def test_elimina_corso_va_nel_cestino_e_si_ripristina(client, import_pgn, app):
    import_pgn(PGN_A, course='Primo')
    vid = next(iter(app.load_data()))
    client.post('/api/review', json={'id': vid, 'quality': 5})
    srs = app.load_data()[vid]['srs']
    client.post('/api/groups', json={'action': 'set', 'course': 'Primo', 'groups': ['Torneo'],
                                     'chapters': {'Generale': ['Torneo/Siciliana']}})
    before = app.load_groups()
    assert before['courses']['Primo'] == ['Torneo']

    r = client.post('/api/delete_course', json={'course': 'Primo'}).get_json()
    assert r['deleted'] == 2 and r['trash']
    assert app.load_data() == {} and 'Primo' not in app.load_groups()['courses']
    items = client.get('/api/trash').get_json()['items']
    assert items[0]['kind'] == 'course' and items[0]['count'] == 2 and items[0]['label'] == 'Primo'

    r = client.post('/api/trash/restore', json={'id': items[0]['id']}).get_json()
    assert r['restored'] == 2 and r['existing'] == 0
    data = app.load_data()
    assert data[vid]['srs'] == srs                      # cadenza e statistiche tornano com'erano
    after = app.load_groups()
    assert after['courses'] == before['courses'] and after['chapters'] == before['chapters']
    assert client.get('/api/trash').get_json()['items'] == []


def test_elimina_variante_annulla(client, import_pgn, app):
    import_pgn(PGN_A, course='Primo')
    vid = next(iter(app.load_data()))
    tid = client.post('/api/delete', json={'id': vid}).get_json()['trash']
    assert vid not in app.load_data()
    client.post('/api/trash/restore', json={'id': tid})
    assert vid in app.load_data()


def test_ripristino_non_sovrascrive_linea_tornata(client, import_pgn, app):
    import_pgn(PGN_A, course='Primo')
    tid = client.post('/api/delete_course', json={'course': 'Primo'}).get_json()['trash']
    import_pgn(PGN_A, course='Nuovo')
    r = client.post('/api/trash/restore', json={'id': tid}).get_json()
    assert r['restored'] == 0 and r['existing'] == 2
    assert {c for c, _ in courses(app)} == {'Nuovo'}


def test_cestino_scade_e_si_svuota(client, import_pgn, app):
    import_pgn(PGN_A, course='Primo')
    client.post('/api/delete_course', json={'course': 'Primo'})
    import_pgn(PGN_B, course='Secondo')
    client.post('/api/delete_course', json={'course': 'Secondo'})
    path = app._trash_file()
    t = json.load(open(path))
    t['items'][-1]['deleted_at'] = (datetime.now() - timedelta(days=app.TRASH_DAYS + 1)).isoformat()
    json.dump(t, open(path, 'w'))
    assert [x['label'] for x in client.get('/api/trash').get_json()['items']] == ['Secondo']
    assert client.post('/api/trash/delete', json={'all': True}).get_json()['removed'] == 1
    assert client.get('/api/trash').get_json()['items'] == []
    assert client.post('/api/trash/restore', json={'id': 'nessuno'}).status_code == 404


def test_elimina_corso_inesistente_non_crea_cestino(client):
    r = client.post('/api/delete_course', json={'course': 'Fantasma'}).get_json()
    assert r == {'success': True, 'deleted': 0}
    assert client.get('/api/trash').get_json()['items'] == []


# ---------- A1: copie giornaliere ----------

def test_copia_giornaliera_una_al_giorno(app):
    app.save_data({'a': 1})
    folder = app._backup_dir(app.DATA_FILE)
    assert not os.path.exists(folder)                    # niente da copiare: il file non c'era
    app.save_data({'a': 2})
    app.save_data({'a': 3})
    files = sorted(os.listdir(folder))   # linee e stato di ripasso in coppia, una copia al giorno
    assert [f.split('-')[0] for f in files] == ['progress', 'repertoire']
    assert json.load(open(os.path.join(folder, files[1]))) == {'a': 1}   # com'era prima del primo salvataggio di oggi


def test_copie_giornaliere_ruotano(app):
    folder = app._backup_dir(app.DATA_FILE)
    os.makedirs(folder)
    for d in range(20):
        open(os.path.join(folder, 'repertoire-202601%02d.json' % (d + 1)), 'w').write('{}')
    open(os.path.join(folder, 'personal-20260101.json'), 'w').write('{}')
    app.save_data({'a': 1})
    app.save_data({'a': 2})
    rep = sorted(f for f in os.listdir(folder) if f.startswith('repertoire-'))
    assert len(rep) == app.BACKUP_KEEP
    assert rep[-1] == 'repertoire-%s.json' % datetime.now().strftime('%Y%m%d')
    assert 'personal-20260101.json' in os.listdir(folder)   # le copie dell'altro file non si toccano


def test_niente_copie_per_games_e_settings(app):
    for path in (app.GAMES_FILE, app.SETTINGS_FILE):
        app.save_data({'x': 1}, path)
        app.save_data({'x': 2}, path)
    assert not os.path.exists(app._backup_dir(app.DATA_FILE))


# ---------- A3: scritture concorrenti ----------

def test_ripassi_concorrenti_non_si_perdono(client, import_pgn, app):
    import_pgn(PGN_A, course='Primo')
    vids = list(app.load_data())
    n = 10
    errors = []

    def worker(vid):
        c = app.app.test_client()
        for _ in range(n):
            r = c.post('/api/review', json={'id': vid, 'quality': 4})
            if r.status_code != 200:
                errors.append(r.status_code)

    ts = [threading.Thread(target=worker, args=(v,)) for v in vids for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors
    data = app.load_data()
    for v in vids:
        assert data[v]['stats']['reviews'] == 2 * n


def test_note_concorrenti_non_si_perdono(app):
    fens = ['8/8/8/8/8/8/8/K1k5 w - - 0 1', '8/8/8/8/8/8/8/K2k4 w - - 0 1',
            '8/8/8/8/8/8/8/K3k3 w - - 0 1', '8/8/8/8/8/8/8/K4k2 w - - 0 1']

    def worker(fen):
        c = app.app.test_client()
        for i in range(5):
            c.post('/api/notes', json={'fen': fen, 'text': 'nota %d' % i})

    ts = [threading.Thread(target=worker, args=(f,)) for f in fens]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(app.load_personal()['notes']) == len(fens)
