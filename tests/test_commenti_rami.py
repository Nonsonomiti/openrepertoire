# Commenti dentro i rami dell'autore (export Chessable): il seguito della frase sta nella variante,
# "...blocked that diagonal, (6... Nf6 {seguito} 7. e5 ...)". Prima si tenevano solo le SAN.

PGN = ('[Event "Sc"]\n\n'
       '1. e4 c5 2. Nf3 e6 3. b3 Nc6 4. Bb2 d6 5. d4 cxd4 6. Nxd4 '
       '{blocked that diagonal,} (6. Qe2 {la frase\ncontinua qui} 6... Nf6 {e poi qui}) '
       '(6. Qe2) (6. Nxd4 {stessa mossa, solo testo}) 6... Nf6 *\n')


def _moves(app):
    (v,) = app.load_data().values()
    return v['moves']


def test_import_tiene_i_commenti_dei_rami(client, import_pgn, app):
    import_pgn(PGN, course='C', perspective='black')
    m = _moves(app)[10]   # 6. Nxd4
    assert m['comment'] == 'blocked that diagonal,'
    assert m['alts'] == [['Qe2', 'Nf6'], ['Qe2'], ['Nxd4']]
    assert m['alt_notes'] == {'Qe2 Nf6': ['', 'la frase\ncontinua qui', 'e poi qui'],
                              'Nxd4': ['', 'stessa mossa, solo testo']}


def test_update_porta_i_commenti_dei_rami(client, import_pgn, app):
    import_pgn(PGN.replace(' {la frase\ncontinua qui} 6... Nf6 {e poi qui}', ' 6... Nf6')
               .replace(' {stessa mossa, solo testo}', ''), course='C', perspective='black')
    assert 'alt_notes' not in _moves(app)[10]
    res = import_pgn(PGN, course='C', perspective='black', update=True)
    assert res['annotated'] == 1
    assert _moves(app)[10]['alt_notes']['Qe2 Nf6'][1] == 'la frase\ncontinua qui'


def test_editor_conserva_i_commenti_dei_rami(client, import_pgn, app):
    import_pgn(PGN, course='C', perspective='black')
    (vid, v), = app.load_data().items()
    moves = [{'uci': m['uci'], 'comment': m['comment']} for m in v['moves']]   # client vecchio: niente rami
    r = client.post('/api/save_variation', json={'id': vid, 'course': 'C', 'title': v['title'],
                                                 'perspective': 'black', 'moves': moves})
    assert r.status_code == 200
    assert _moves(app)[10]['alt_notes']['Nxd4'] == ['', 'stessa mossa, solo testo']
    moves[10]['alts'] = [['Qe2']]
    moves[10]['alt_notes'] = {'Qe2': ['', 'nuovo'], 'Bc4': ['x']}   # Bc4 non e' tra i rami: via
    client.post('/api/save_variation', json={'id': vid, 'course': 'C', 'title': v['title'],
                                             'perspective': 'black', 'moves': moves})
    assert _moves(app)[10]['alt_notes'] == {'Qe2': ['', 'nuovo']}


# Rami dentro un ramo: "(20... Qf8 {.} 21. Be3 {, but then} (21. b4 ...) 21... Bxe3 ...)". Prima si
# perdevano: la variante sembrava finire a meta' frase.
NESTED = ('[Event "Sc"]\n\n'
          '1. e4 e5 2. Nf3 {main} (2. Nc3 {prova} 2... Nf6 {, but then} (2... Nc6 {sotto} 3. Bc4) '
          '({oppure} 2... Bc5 3. Na4) 3. f4 {fine}) 2... Nc6 *\n')


def test_import_tiene_i_rami_annidati(client, import_pgn, app):
    import_pgn(NESTED, course='C', perspective='black')
    m = _moves(app)[2]   # 2. Nf3
    assert m['alts'] == [['Nc3', 'Nf6', 'f4'], ['Nc3', 'Nc6', 'Bc4'], ['Nc3', 'Bc5', 'Na4']]
    assert m['alt_notes']['Nc3 Nc6 Bc4'] == ['', '', 'sotto', '']
    assert m['alt_notes']['Nc3 Bc5 Na4'] == ['', 'oppure', '', '']
    assert m['alt_nest'] == {'Nc3 Nc6 Bc4': 'Nc3 Nf6 f4', 'Nc3 Bc5 Na4': 'Nc3 Nf6 f4'}
    (vid, v), = app.load_data().items()   # l'editor li rimanda indietro: restano; un contenitore assente no
    moves = [{'uci': x['uci'], 'comment': x['comment']} for x in v['moves']]
    moves[2].update(alts=m['alts'], alt_notes=m['alt_notes'], alt_nest=dict(m['alt_nest'], x='Nc3 Nf6 f4'))
    client.post('/api/save_variation', json={'id': vid, 'course': 'C', 'title': v['title'],
                                             'perspective': 'black', 'moves': moves})
    assert _moves(app)[2]['alt_nest'] == m['alt_nest']
