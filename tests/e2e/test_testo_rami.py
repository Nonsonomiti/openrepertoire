# Lettura: il testo dei rami dell'autore (commenti nelle varianti, rami annidati) esce nell'ordine del
# PGN, con le mosse cliccabili dalla posizione giusta. Le note si rendono nel browser con noteText vero.
# OPENREP_PGN_DIR=cartella: la stessa prova su ogni PGN della cartella (sola lettura, dati temporanei).
import hashlib
import io
import os
import re

import chess
import chess.pgn
import pytest

pytest.importorskip('playwright.sync_api')

MARK = re.compile(r'@@StartFEN@@(.*?)@@EndFEN@@')

CLASSIC = ('[Event "A"]\n\n1. e4 e5 2. Nf3 {main} (2. Nc3 {prova} 2... Nf6 {, but then} (2... Nc6 {sotto} 3. Bc4 $1) '
           '({oppure} 2... Bc5 3. Na4) 3. f4 {fine}) (2. f4) {dopo i rami} 2... Nc6 (2... d6 3. d4 -- 4. dxe5) 3. Bb5 *\n')
PROSE = ('[Event "B"]\n[Source "chessable-to-pgn-1.2.0"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Nf6 {main text,} '
         '( {If White makes a random move like} 3... Bc5 4. c3 {, we can just develop with} '
         '( {but what about} 4. b4 {? Well, we take it with} 4... Bxb4 {.} ) 4... d6 '
         '( {or} 4... Nf6 {. You might also wonder,} ) ) *\n')


def _notes(page, lines):
    """{id: [nota di ogni mossa]} rese da train.js nella pagina."""
    return page.evaluate("""lines => Object.fromEntries(Object.entries(lines).map(([id, v]) => [id, v.moves.map((m, i) => {
        m.text = reflowComment(stripCmds(m.comment)); return noteText(v.startFen, v.moves, i, m).text; })]))""", lines)


def _flat(t):
    return ' '.join(MARK.sub('', t).split())


def _ready(page):
    page.wait_for_function('typeof noteText === "function" && document.querySelector("#board cg-board")')


def test_rami_annidati_in_ordine_di_pgn(page, import_pgn, app):
    _ready(page)
    import_pgn(CLASSIC + '\n' + PROSE, course='C', perspective='black')
    by_title = {v['title']: (vid, v) for vid, v in app.load_data().items()}
    notes = _notes(page, {vid: v for vid, v in by_title.values()})
    a, b = notes[by_title['A'][0]], notes[by_title['B'][0]]
    assert [MARK.sub('', t) for t in a[2].split('\n')] == [
        'main',
        '(2. Nc3 prova 2... Nf6, but then (2... Nc6 sotto 3. Bc4!) (oppure 2... Bc5 3. Na4) 3. f4 fine)',
        '(2. f4) dopo i rami']
    assert MARK.sub('', a[3]) == '(2... d6 3. d4 -- 4. dxe5)'
    # chessable-to-pgn: ogni mossa citata e' un ramo, si legge di fila come il testo del corso
    assert _flat(b[5]) == ('main text, If White makes a random move like 3... Bc5 4. c3, we can just develop with '
                           '4... d6 or 4... Nf6. You might also wonder, but what about 4. b4? Well, we take it with 4... Bxb4.')
    assert page.errors == []


def test_commenti_nei_rami_importati_con_la_1_2_2(page, import_pgn, app):
    """alt_notes (1.2.1 e 1.2.2): aggiornando l'app i commenti dentro i rami restano leggibili."""
    import_pgn('[Event "A"]\n\n1. e4 e5 2. Nf3 (2. Nc3 Nf6) (2. f4) Nc6 *\n', course='C', perspective='white')
    data = app.load_data()
    (vid, v), = data.items()
    m = v['moves'][2] = {k: x for k, x in v['moves'][2].items() if k != 'alt_pgn'}
    m['alt_notes'] = {'Nc3 Nf6': ['oppure', 'la Viennese', '']}
    app.save_data(data)
    page.reload()
    _ready(page)
    page.wait_for_function('globalVariantsMap[%r]' % vid)
    note = page.evaluate('id => loadMoves(id).then(v => v.moves[2].note)', vid)
    assert [_flat(r) for r in note.split('\n')] == ['(oppure 2. Nc3 la Viennese 2... Nf6)', '(2. f4)']
    assert page.errors == []


def test_mossa_del_ramo_si_gioca_dalla_sua_posizione(page, import_pgn, app):
    import_pgn(CLASSIC, course='C', perspective='white')
    (vid, _), = app.load_data().items()
    page.reload()
    _ready(page)
    page.wait_for_function('globalVariantsMap[%r]' % vid)
    page.evaluate('id => startReadMode(id, "all", 3)', vid)
    page.locator('.rd-comment .san-link', has_text='Bc4').click()   # 3.Bc4 dentro 2.Nc3 Nf6 (2...Nc6 ...)
    b = chess.Board()
    for san in ('e4', 'e5', 'Nc3', 'Nc6', 'Bc4'):
        b.push_san(san)
    assert page.evaluate('previewGame.fen()') == b.fen()
    page.locator('.rd-comment .san-link', has_text='dxe5').click()  # dopo la mossa nulla di 3. d4 --
    b = chess.Board()
    for san in ('e4', 'e5', 'Nf3', 'd6', 'd4'):
        b.push_san(san)
    b.push(chess.Move.null())
    b.push_san('dxe5')
    assert page.evaluate('previewGame.fen()').split()[:4] == b.fen().split()[:4]
    assert page.errors == []


def _prose_order(app, game):
    """Ordine atteso in prosa, ricavato dall'albero di python-chess: la continuazione, poi i rami dal piu'
       profondo al meno profondo (come il testo dei corsi Chessable)."""
    out = []

    def walk(start):
        path, n = [], start
        while n is not None:
            path.append(n)
            n = n.variations[0] if n.variations else None
        for n in path:
            out.extend([app._node_starting_comment(n), app._node_comment(n)])
        for n in reversed(path[1:]):
            for v in n.parent.variations[1:]:
                walk(v)
    node = game
    while node.variations:
        mn = node.variations[0]
        out.append(app._node_comment(mn))
        for v in node.variations[1:]:
            walk(v)
        out.append(app._node_starting_comment(mn.variations[0]) if mn.variations else getattr(mn, 'after_variations', ''))
        node = mn
    return out


PGN_DIR = os.environ.get('OPENREP_PGN_DIR')
PGNS = sorted(os.path.join(PGN_DIR, f) for f in os.listdir(PGN_DIR) if f.lower().endswith('.pgn')) if PGN_DIR else []


@pytest.mark.skipif(not PGNS, reason='OPENREP_PGN_DIR non impostata')
@pytest.mark.parametrize('path', PGNS, ids=os.path.basename)
def test_ogni_commento_del_file_in_ordine(page, client, app, path):
    _ready(page)
    text = open(path, encoding='utf-8', errors='replace').read()
    assert client.post('/api/import', json={'pgn': text, 'course': 'C', 'perspective': 'auto'}).status_code == 200
    lines = app.load_data()
    notes = _notes(page, lines)
    norm = lambda c: ' '.join(MARK.sub('', re.sub(r'\[%[^\]]*\]', '', c)).split())   # noqa: E731
    sio, seen, bad, checked = io.StringIO(text), set(), [], 0
    while True:
        start = sio.tell()
        try:
            g = chess.pgn.read_game(sio, Visitor=app._PgnOrder)
        except Exception:   # partita illeggibile: l'import la salta
            continue
        if g is None:
            break
        try:
            moves = app._main_line(g)
        except Exception:   # come all'import: si salta
            continue
        if not moves:
            continue
        fen = g.headers.get('FEN') if (g.headers.get('SetUp') == '1' or 'FEN' in g.headers) else None
        vid = 'var_' + hashlib.md5(((fen or '') + ''.join(m['uci'] for m in moves)).encode()).hexdigest()[:10]
        # stesse mosse di una partita precedente: l'import tiene la prima. PGN scritto male: fuori prova
        # (python-chess 2.x lo legge fino all'errore, e le sue mosse possono coprire quelle di una dopo)
        if vid in seen or vid not in notes or g.errors:
            seen.add(vid)
            continue
        seen.add(vid)
        full = ' '.join(_flat(t) for t in notes[vid])
        if any(m.get('alt_prose') for m in moves):
            expected = _prose_order(app, g)
        else:   # ordine del file: i commenti come stanno nel testo della partita
            raw = text[start:sio.tell()]
            expected = re.findall(r'\{([^}]*)\}', raw[raw.find('\n\n'):])
        pos = 0
        for c in filter(None, map(norm, expected)):
            k = full.find(c, pos)
            if k < 0:
                bad.append((g.headers.get('Event'), 'fuori ordine' if c in full else 'manca', c[:80]))
            else:
                pos = k + len(c)
        checked += 1
    assert not bad, '%d commenti su %d partite: %r' % (len(bad), checked, bad[:5])
    assert page.errors == []
