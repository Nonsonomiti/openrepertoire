# Testo dei rami dell'autore (commenti dentro le varianti, rami annidati): all'import si tiene com'e' nel
# PGN, in moves[i].alt_pgn, cosi' la lettura lo mostra nell'ordine del file. Prima si teneva per chiave
# di mosse (alt_notes/alt_nest): rami con le stesse mosse si fondevano e il testo usciva in disordine.

NESTED = ('[Event "Sc"]\n\n'
          '1. e4 e5 2. Nf3 {main} (2. Nc3 {prova} 2... Nf6 {, but then} (2... Nc6 {sotto} 3. Bc4 $1) '
          '({oppure} 2... Bc5 3. Na4) 3. f4 {fine}) (2. f4) {dopo i rami} 2... Nc6 (2... d6 3. d4 -- 4. dxe5) '
          '(2... Nc6 {stesse mosse, altro testo}) {fra i rami} (2... Nf6) {in fondo} *\n')


def _moves(app):
    (v,) = app.load_data().values()
    return v['moves']


def test_import_tiene_i_rami_come_nel_pgn(client, import_pgn, app):
    import_pgn(NESTED, course='C', perspective='black')
    m = _moves(app)
    assert m[2]['comment'] == 'main'
    assert m[2]['alts'] == [['Nc3', 'Nf6', 'f4'], ['Nc3', 'Nc6', 'Bc4'], ['Nc3', 'Bc5', 'Na4'], ['f4']]
    # commenti, annidati e testo dopo i rami (prima di 2...Nc6) al loro posto, non attaccati a "main"
    assert m[2]['alt_pgn'] == ('( 2. Nc3 { prova } 2... Nf6 { , but then } ( 2... Nc6 { sotto } 3. Bc4 $1 ) '
                               '( { oppure } 2... Bc5 3. Na4 ) 3. f4 { fine } ) ( 2. f4 ) { dopo i rami }')
    # due rami con le stesse mosse restano due; il testo in fondo alla partita resta dopo i rami
    assert m[3]['alt_pgn'] == ('( 2... d6 3. d4 -- 4. dxe5 ) ( 2... Nc6 { stesse mosse, altro testo } ) '
                               '( { fra i rami } 2... Nf6 ) { in fondo }')
    assert m[3]['comment'] == ''
    assert 'alt_prose' not in m[2] and 'alt_notes' not in m[2] and 'alt_nest' not in m[2]


def test_chessable_to_pgn_si_legge_come_testo(client, import_pgn, app):
    """Negli export chessable-to-pgn ogni mossa citata nel testo e' un ramo: alt_prose al posto di alt_pgn."""
    pgn = NESTED.replace('[Event "Sc"]', '[Event "Sc"]\n[Source "chessable-to-pgn-1.2.0"]')
    import_pgn(pgn, course='C', perspective='black')
    m = _moves(app)[2]
    assert m['alt_prose'].startswith('( 2. Nc3 { prova }') and 'alt_pgn' not in m


def test_testo_prima_della_prima_mossa(client, import_pgn, app):
    """Presentazioni e partite modello: il testo prima di 1.e4 non si perde (va in testa alla prima mossa)."""
    import_pgn('[Event "A"]\n\n{[%cal Ge2e4] Benvenuto nel corso.} 1. e4 {Il re dei pedoni.} e5 *\n'
               '\n[Event "B"]\n\n{[%mdl 4]} 1. d4 {Solo testo suo.} d5 *\n', course='C', perspective='white')
    first = {v['title']: v['moves'][0]['comment'] for v in app.load_data().values()}
    assert first == {'A': 'Benvenuto nel corso.\n\nIl re dei pedoni.', 'B': 'Solo testo suo.'}


def test_update_porta_il_testo_dei_rami(client, import_pgn, app):
    import_pgn(NESTED.replace(' {sotto}', ''), course='C', perspective='black')
    assert '{ sotto }' not in _moves(app)[2]['alt_pgn']
    res = import_pgn(NESTED, course='C', perspective='black', update=True)
    assert res['annotated'] == 1
    assert '{ sotto }' in _moves(app)[2]['alt_pgn']


def test_editor_conserva_il_testo_dei_rami(client, import_pgn, app):
    import_pgn(NESTED, course='C', perspective='black')
    (vid, v), = app.load_data().items()
    alt_pgn = v['moves'][2]['alt_pgn']

    def save(moves):
        r = client.post('/api/save_variation', json={'id': vid, 'course': 'C', 'title': v['title'],
                                                     'perspective': 'black', 'moves': moves})
        assert r.status_code == 200

    moves = [{'uci': m['uci'], 'comment': m['comment']} for m in v['moves']]   # client vecchio: niente rami
    save(moves)
    assert _moves(app)[2]['alt_pgn'] == alt_pgn
    moves[2].update(alts=v['moves'][2]['alts'], alt_pgn=alt_pgn)                # l'editor li rimanda: restano
    save(moves)
    assert _moves(app)[2]['alt_pgn'] == alt_pgn
    moves[2].update(alts=[['Nc3'], ['Ra3']], alt_pgn=alt_pgn)                   # rami che non si giocano: il testo non e' piu' loro
    save(moves)
    assert _moves(app)[2]['alts'] == [['Nc3']] and 'alt_pgn' not in _moves(app)[2]


def test_un_pgn_rotto_non_blocca_l_import(client, import_pgn, app):
    """Una partita scritta male in un modo che fa cadere python-chess 1.x si salta; le altre entrano.
       (python-chess 2.x la legge fino all'errore.)"""
    res = import_pgn('[Event "Rotto"]\n\n1. e4 e5 2. Qxf7 ) ! *\n\n[Event "Buono"]\n\n1. d4 d5 *\n',
                     course='C', perspective='white')
    assert res['imported'] + res['skipped'] == 2
    assert 'Buono' in {v['title'] for v in app.load_data().values()}
