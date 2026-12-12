# Archivio del repertorio: linee in repertoire.json, stato di ripasso in progress.json (A2), rami
# dell'autore in moves[].alts invece che come testo nei commenti (M1), migrazione dal formato della 1.1.5.
import io
import json
import os

import chess.pgn

PGN_RAMI = '[Event "Aperte"]\n\n1. e4 e5 {aperta} (1... c5 2. Nf3) (1... e6) 2. Nf3 Nc6 *\n'
STATO = {'rep': 3, 'interval': 7, 'ease': 2.36, 'next_review': '2000-01-01T10:00:00'}


def _read(path):
    with open(path) as f:
        return json.load(f)


def _stat(path):
    st = os.stat(path)
    return (st.st_mtime_ns, st.st_size, st.st_ino)


def _vecchio(app, data):
    """Scrive repertoire.json nel formato fino alla 1.1.5 (stato dentro le linee), come lo trova l'app."""
    with open(app.DATA_FILE, 'w') as f:
        json.dump(data, f)


def _linea_vecchia(moves, **kw):
    v = {'course': 'C', 'chapter': 'Cap', 'title': 'T', 'perspective': 'white', 'startFen': None,
         'moves': moves, 'stats': {'reviews': 4, 'correct': 3, 'lapses': 1, 'last_quality': 5,
                                   'history': [{'date': '2026-12-01T10:00:00', 'q': 5}]},
         'srs': dict(STATO)}
    v.update(kw)
    return v


def _games(text):
    out, f = [], io.StringIO(text)
    while True:
        g = chess.pgn.read_game(f)
        if g is None:
            return out
        out.append(g)


# ---------- A2: un ripasso scrive solo progress.json ----------

def test_ripasso_scrive_solo_progress(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    rep_before = _stat(app.DATA_FILE)
    r = client.post('/api/review', json={'id': vid, 'quality': 5}).get_json()
    assert r['success'] and r['stats']['reviews'] == 1 and r['srs']['rep'] == 1
    assert _stat(app.DATA_FILE) == rep_before                 # il file grosso non si tocca
    line = _read(app.DATA_FILE)[vid]
    assert not set(app.PROGRESS_KEYS) & set(line)              # nelle linee niente stato
    assert _read(app.PROGRESS_FILE)[vid]['stats']['reviews'] == 1
    assert app.load_data()[vid]['srs'] == r['srs']             # la vista unita lo vede


def test_pausa_e_ripassa_adesso_scrivono_solo_progress(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    client.post('/api/review', json={'id': vid, 'quality': 5})
    rep_before = _stat(app.DATA_FILE)
    assert client.post('/api/review_now', json={'course': 'C'}).get_json()['count'] == 1
    assert client.get('/api/due').get_json()['review'] == [vid]
    assert client.post('/api/pause', json={'ids': [vid, 'var_nessuna'], 'paused': True}).get_json()['count'] == 1
    due = client.get('/api/due').get_json()
    assert due['review'] == [] and due['repertoire'][0]['paused'] is True
    assert _read(app.PROGRESS_FILE)[vid]['paused'] is True
    client.post('/api/pause', json={'ids': [vid], 'paused': False})
    assert 'paused' not in _read(app.PROGRESS_FILE)[vid]
    assert _stat(app.DATA_FILE) == rep_before


def test_ripasso_variante_inesistente(client):
    r = client.post('/api/review', json={'id': 'var_nessuna', 'quality': 5})
    assert r.status_code == 404


def test_albero_resta_valido_dopo_un_ripasso(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    idx = app._build_index()
    client.post('/api/review', json={'id': vid, 'quality': 5})
    assert app._build_index() is idx                           # nessuna ricostruzione
    client.post('/api/rename_course', json={'old': 'C', 'new': 'D'})
    assert app._build_index() is not idx                       # le linee cambiate si', invece


def test_cache_vede_il_file_cambiato_da_fuori(import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    data = _read(app.DATA_FILE)
    [vid] = list(data)
    data[vid]['title'] = 'Cambiato a mano'
    with open(app.DATA_FILE, 'w') as f:
        json.dump(data, f)
    assert app.lines_view()[vid]['title'] == 'Cambiato a mano'


def test_vista_unita_e_una_copia(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    client.post('/api/review', json={'id': vid, 'quality': 5})
    v = app.load_data()[vid]
    v['srs']['rep'] = 99
    v['stats']['history'].append({'date': 'x', 'q': 0})
    v['title'] = 'x'
    w = app.load_data()[vid]
    assert w['srs']['rep'] == 1 and len(w['stats']['history']) == 1 and w['title'] != 'x'


def test_progress_corrotto_usa_il_bak(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    client.post('/api/review', json={'id': vid, 'quality': 5})
    client.post('/api/review', json={'id': vid, 'quality': 5})   # il .bak ha il primo ripasso
    with open(app.PROGRESS_FILE, 'w') as f:
        f.write('{rotto')
    assert app.load_data()[vid]['stats']['reviews'] == 1


def test_eliminata_tiene_lo_stato_fino_al_salvataggio_dopo(client, import_pgn, app):
    # Se l'app si chiude fra la scrittura di progress.json e quella di repertoire.json, la linea
    # (ancora nel file vecchio) ritrova la sua cadenza. Al salvataggio successivo lo stato se ne va.
    import_pgn(PGN_RAMI + '\n[Event "B"]\n\n1. d4 d5 *\n', course='C')
    vid = next(k for k, v in app.lines_view().items() if v['title'] == 'Aperte')
    client.post('/api/review', json={'id': vid, 'quality': 5})
    client.post('/api/delete', json={'id': vid})
    assert vid not in app.lines_view() and vid in _read(app.PROGRESS_FILE)
    client.post('/api/rename_course', json={'old': 'C', 'new': 'D'})
    assert vid not in _read(app.PROGRESS_FILE)


def test_modifica_che_ricolloca_porta_lo_stato(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    client.post('/api/review', json={'id': vid, 'quality': 5})
    client.post('/api/pause', json={'ids': [vid], 'paused': True})
    r = client.post('/api/save_variation', json={'id': vid, 'title': 'T', 'course': 'C',
                                                  'moves': ['e2e4', 'e7e5', 'g1f3', 'g8f6']}).get_json()
    assert r['rekeyed'] and r['id'] != vid
    v = app.load_data()[r['id']]
    assert v['stats']['reviews'] == 1 and v['paused'] is True


def test_copia_giornaliera_in_coppia_prima_del_primo_ripasso(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    folder = app._backup_dir(app.DATA_FILE)
    assert not os.path.exists(folder)        # all'import i file non c'erano: niente da copiare
    client.post('/api/review', json={'id': vid, 'quality': 5})
    files = sorted(os.listdir(folder))
    assert [f.split('-')[0] for f in files] == ['progress', 'repertoire']
    assert _read(os.path.join(folder, files[0]))[vid]['stats']['reviews'] == 0   # lo stato di prima
    assert vid in _read(os.path.join(folder, files[1]))
    assert app.list_backups()[1] == sorted(files, reverse=True)


# ---------- migrazione dal formato della 1.1.5 ----------

def _dati_vecchi():
    return {
        'var_a': _linea_vecchia([{'uci': 'e2e4', 'san': 'e4', 'comment': ''},
                                 {'uci': 'e7e5', 'san': 'e5',
                                  'comment': 'aperta\n\nAltra opzione: 1... c5 2. Nf3\nAltra opzione: 1... e6'},
                                 {'uci': 'g1f3', 'san': 'Nf3', 'comment': 'Altra opzione: 2. Bc4 Nf6'}],
                                paused=True),
        'var_b': _linea_vecchia([{'uci': 'd2d4', 'san': 'd4', 'comment': ''}], title='Londra 3', chapter=None),
    }


def test_migrazione_dal_formato_vecchio(client, app):
    old = _dati_vecchi()
    del old['var_b']['chapter']                  # dati ancora piu' vecchi: capitolo assente
    _vecchio(app, old)
    with open(app.DATA_FILE) as f:
        before = f.read()

    due = client.get('/api/due').get_json()
    assert due['review'] == ['var_b']            # var_a e' in pausa
    by_id = {v['id']: v for v in due['repertoire']}
    assert by_id['var_a']['paused'] is True and by_id['var_a']['srs'] == STATO
    assert by_id['var_b']['chapter'] == 'Londra 3'

    lines = _read(app.DATA_FILE)
    for v in lines.values():
        assert not set(app.PROGRESS_KEYS) & set(v)
    moves = lines['var_a']['moves']
    assert moves[1]['comment'] == 'aperta' and moves[1]['alts'] == [['c5', 'Nf3'], ['e6']]
    assert moves[2]['comment'] == '' and moves[2]['alts'] == [['Bc4', 'Nf6']]
    assert 'alts' not in moves[0]

    prog = _read(app.PROGRESS_FILE)
    assert prog['var_a'] == {'srs': STATO, 'stats': old['var_a']['stats'], 'paused': True}
    assert prog['var_b'] == {'srs': STATO, 'stats': old['var_b']['stats']}

    # copia intera del file di prima, fuori dalla rotazione
    folder = app._backup_dir(app.DATA_FILE)
    [copia] = [f for f in os.listdir(folder) if 'prima-della-divisione' in f]
    with open(os.path.join(folder, copia)) as f:
        assert f.read() == before
    assert copia not in app.list_backups()[1]


def test_migrazione_idempotente(client, app):
    _vecchio(app, _dati_vecchi())
    client.get('/api/due')
    after = (_read(app.DATA_FILE), _read(app.PROGRESS_FILE), _stat(app.DATA_FILE), _stat(app.PROGRESS_FILE))
    app._lines_cache[0] = (None, None)           # come un riavvio dell'app
    assert app._migrate_lines()[0] == after[0]
    client.get('/api/due')
    assert (_read(app.DATA_FILE), _read(app.PROGRESS_FILE), _stat(app.DATA_FILE), _stat(app.PROGRESS_FILE)) == after
    folder = app._backup_dir(app.DATA_FILE)
    assert len([f for f in os.listdir(folder) if 'prima-della-divisione' in f]) == 1


def test_get_due_non_scrive(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    before = (_stat(app.DATA_FILE), _stat(app.PROGRESS_FILE))
    client.get('/api/due')
    client.get('/api/stats')
    assert (_stat(app.DATA_FILE), _stat(app.PROGRESS_FILE)) == before


def test_ramo_che_non_si_gioca_resta_testo(client, app):
    testo = 'idea\n\nAltra opzione: 1... Qxh7'
    _vecchio(app, {'var_x': _linea_vecchia([{'uci': 'e2e4', 'san': 'e4', 'comment': ''},
                                            {'uci': 'e7e5', 'san': 'e5', 'comment': testo}])})
    client.get('/api/due')
    m = _read(app.DATA_FILE)['var_x']['moves'][1]
    assert m['comment'] == testo and 'alts' not in m           # niente si perde
    rep = _stat(app.DATA_FILE)
    app._lines_cache[0] = (None, None)
    client.get('/api/due')
    assert _stat(app.DATA_FILE) == rep                         # e non si riscrive a ogni lettura


def test_migrazione_con_progress_gia_presente(client, app):
    # Il file vecchio torna dopo la divisione (copia ripristinata, versione precedente dell'app avviata
    # nel frattempo): per ogni linea vince lo stato usato piu' di recente.
    recente = {'srs': {'rep': 5, 'interval': 40, 'ease': 2.6, 'next_review': '2027-01-20T10:00:00'},
               'stats': {'reviews': 9, 'correct': 9, 'lapses': 0, 'last_quality': 5,
                         'history': [{'date': '2026-12-10T10:00:00', 'q': 5}]}}
    with open(app.PROGRESS_FILE, 'w') as f:
        json.dump({'var_a': recente, 'var_b': recente}, f)
    nuova = {'reviews': 0, 'correct': 0, 'lapses': 0, 'last_quality': None, 'history': []}
    piu_nuovo = {'reviews': 10, 'correct': 10, 'lapses': 0, 'last_quality': 5,
                 'history': [{'date': '2026-12-11T09:00:00', 'q': 5}]}
    _vecchio(app, {
        # la versione vecchia ha messo una scheda nuova (niente stato): resta quello di progress.json
        'var_a': _linea_vecchia([{'uci': 'e2e4', 'san': 'e4', 'comment': ''}],
                                stats=nuova, srs={'rep': 0, 'interval': 0, 'ease': 2.5, 'next_review': '2026-12-11T08:00:00'}),
        # ripassata con la versione vecchia dopo: vince quella
        'var_b': _linea_vecchia([{'uci': 'd2d4', 'san': 'd4', 'comment': ''}], stats=piu_nuovo),
    })
    data = app.load_data()
    assert data['var_a']['stats'] == recente['stats'] and data['var_a']['srs'] == recente['srs']
    assert data['var_b']['stats'] == piu_nuovo


def test_migrazione_senza_copia_non_divide(client, app, monkeypatch):
    _vecchio(app, _dati_vecchi())

    def fallisce(*a, **kw):
        raise OSError('disco pieno')
    monkeypatch.setattr(app, '_keep_copy', fallisce)
    data = app.load_data()                        # si legge comunque il formato vecchio
    assert data['var_a']['srs'] == STATO and data['var_a']['paused'] is True
    assert 'srs' in _read(app.DATA_FILE)['var_a'] and not os.path.exists(app.PROGRESS_FILE)
    r = client.post('/api/review', json={'id': 'var_a', 'quality': 5}).get_json()
    assert r['stats']['reviews'] == 5             # il ripasso parte dallo stato vecchio


# ---------- M1: rami in moves[].alts ----------

def test_import_ad_albero_non_crea_alts(import_pgn, app):
    import_pgn(PGN_RAMI, course='C', tree=True)
    assert all('alts' not in m for v in app.lines_view().values() for m in v['moves'])


def test_export_dei_rami_uguale_a_prima_e_reimport(client, import_pgn, app, tmp_path, monkeypatch):
    import_pgn(PGN_RAMI, course='C')
    [before] = app.load_data().values()
    text = client.get('/api/export').get_data(as_text=True)
    [g] = _games(text)
    nodes = list(g.mainline())
    # come gli export fino alla 1.1.5: il file non cambia
    assert app._node_comment(nodes[1]) == 'aperta\n\nAltra opzione: 1... c5 2. Nf3\nAltra opzione: 1... e6'
    assert len(g.variations) == 1 and len(nodes[0].variations) == 1   # nessun ramo nell'albero PGN
    strip = client.get('/api/export?strip=1').get_data(as_text=True)
    assert 'Altra opzione' not in strip and 'aperta' not in strip

    for tree in (False, True):   # al re-import tornano rami, anche con "ogni ramo e' una linea"
        monkeypatch.setattr(app, 'DATA_FILE', str(tmp_path / ('rep-%s.json' % tree)))
        monkeypatch.setattr(app, 'PROGRESS_FILE', str(tmp_path / ('prog-%s.json' % tree)))
        assert import_pgn(text, course='X', tree=tree)['imported'] == 1
        [after] = app.load_data().values()
        # il testo dei rami (alt_pgn) non viaggia nell'export a righe "Altra opzione": tornano le mosse
        assert after['moves'] == [{k: v for k, v in m.items() if k != 'alt_pgn'} for m in before['moves']]


def test_export_ad_albero_porta_i_rami(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [g] = _games(client.get('/api/export?merge=1').get_data(as_text=True))
    e5 = g.variations[0].variations[0]
    assert 'Altra opzione: 1... c5 2. Nf3' in app._node_comment(e5)


def test_editor_conserva_i_rami(client, import_pgn, app):
    import_pgn(PGN_RAMI, course='C')
    [vid] = list(app.lines_view())
    alts = app.lines_view()[vid]['moves'][1]['alts']

    # client che non manda i rami (Costruisci, pagina vecchia): restano sulle mosse uguali
    r = client.post('/api/save_variation', json={'id': vid, 'title': 'T2', 'course': 'C',
                                                  'moves': ['e2e4', 'e7e5', 'g1f3', 'b8c6']}).get_json()
    assert r['id'] == vid and app.lines_view()[vid]['moves'][1]['alts'] == alts

    # rami mandati dall'editor: si validano (via le SAN che non si giocano e i doppioni)
    moves = [{'uci': 'e2e4'}, {'uci': 'e7e5', 'alts': [['c5', 'Nf3'], ['Qxh7'], ['c5', 'Nf3'], ['d5', 'zz']]},
             {'uci': 'g1f3'}, {'uci': 'b8c6'}]
    client.post('/api/save_variation', json={'id': vid, 'title': 'T2', 'course': 'C', 'moves': moves})
    assert app.lines_view()[vid]['moves'][1]['alts'] == [['c5', 'Nf3'], ['d5']]

    # fork: nuova variante (nessun id), i rami arrivano dal client
    r = client.post('/api/save_variation', json={'title': 'F', 'course': 'C', 'moves': [
        {'uci': 'e2e4'}, {'uci': 'e7e5', 'alts': [['e6']]}, {'uci': 'f1c4'}]}).get_json()
    assert app.lines_view()[r['id']]['moves'][1]['alts'] == [['e6']]

    # mosse cambiate prima del ramo: il ramo non e' piu' di quella posizione e se ne va
    r = client.post('/api/save_variation', json={'id': vid, 'title': 'T2', 'course': 'C',
                                                  'moves': ['d2d4', 'e7e5']}).get_json()
    assert all('alts' not in m for m in app.lines_view()[r['id']]['moves'])


def test_estensione_dal_costruttore_conserva_i_rami(client, import_pgn, app):
    import_pgn('[Event "Corta"]\n\n1. e4 e5 (1... c5) *\n', course='C')
    r = client.post('/api/save_variation', json={'title': 'Lunga', 'course': 'C', 'extend': True,
                                                  'moves': [{'uci': u, 'comment': ''} for u in ('e2e4', 'e7e5', 'g1f3')]}).get_json()
    assert r['extended']
    assert app.lines_view()[r['id']]['moves'][1]['alts'] == [['c5']]


def test_rami_con_fen_di_partenza(client, import_pgn, app):
    fen = '6k1/5ppp/8/8/8/8/5PPP/3R2K1 b - - 0 12'
    import_pgn('[SetUp "1"]\n[FEN "%s"]\n\n12... Kf8 (12... h6 13. Rd8+) 13. Rd8# *' % fen, course='T')
    [v] = app.lines_view().values()
    assert v['moves'][0]['alts'] == [['h6', 'Rd8+']]
    [g] = _games(client.get('/api/export').get_data(as_text=True))
    assert 'Altra opzione: 12... h6 13. Rd8+' in app._node_comment(g.variations[0])
