# Prova del browser (Playwright): l'interfaccia si carica senza errori JavaScript e il giro principale
# della parte Corsi funziona davvero: corso d'esempio -> Impara -> Consolida (due passate) -> Ripassa.
# In CI gira nel job "e2e"; in locale serve `pip install playwright` e `python -m playwright install
# chromium` (senza Playwright il test si salta). CHROMIUM_PATH = un Chromium gia' installato.
import os
import threading

import pytest

sync_api = pytest.importorskip('playwright.sync_api')
from werkzeug.serving import make_server  # noqa: E402

TIMEOUT = 15000


@pytest.fixture
def server(app):
    srv = make_server('127.0.0.1', 0, app.app, threaded=True)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield 'http://127.0.0.1:%d' % srv.server_port
    srv.shutdown()


@pytest.fixture
def page(server):
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None)
        except sync_api.Error as e:
            if os.environ.get('CI'):   # in CI il browser deve esserci: niente salti silenziosi
                raise
            pytest.skip('Chromium di Playwright non installato: ' + str(e).splitlines()[0])
        ctx = browser.new_context(viewport={'width': 1400, 'height': 1000}, locale='it-IT')
        # niente rete esterna (analisi cloud di Lichess ecc.): la prova resta locale
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(server) else r.abort())
        pg = ctx.new_page()
        pg.set_default_timeout(TIMEOUT)
        pg.errors = []
        pg.on('pageerror', lambda e: pg.errors.append(str(e)))
        pg.goto(server + '/')
        yield pg
        browser.close()


def _square(page, sq):
    """Centro della casa (es. 'e2') sulla scacchiera del training, dal lato di chi la guarda."""
    box = page.locator('#board cg-board').bounding_box()
    white = page.evaluate("board.state.orientation") == 'white'
    f, r = ord(sq[0]) - 97, int(sq[1]) - 1
    col, row = (f, 7 - r) if white else (7 - f, r)
    size = box['width'] / 8
    return box['x'] + (col + .5) * size, box['y'] + (row + .5) * size


def _play(page, uci):
    for sq in (uci[:2], uci[2:4]):
        x, y = _square(page, sq)
        page.mouse.click(x, y)


def _state(page):
    return page.evaluate("""() => ({phase, moveIndex, n: currentVariation && currentVariation.moves ? currentVariation.moves.length : 0,
        can: canUserMove(), uci: currentVariation && currentVariation.moves && currentVariation.moves[moveIndex]
                                 ? currentVariation.moves[moveIndex].uci : null})""")


def _play_line(page, stop_selector):
    """Gioca col mouse le mosse dell'utente finche' compare stop_selector (le altre le fa il computer;
       in Impara il bottone "Avanti" sui commenti dell'avversario si preme)."""
    for _ in range(200):
        if page.locator(stop_selector).is_visible():
            return
        s = _state(page)
        if s['can']:
            before = s['moveIndex']
            _play(page, s['uci'])
            page.wait_for_function('moveIndex > %d || %s' % (before, "document.querySelector('%s') !== null" % stop_selector))
        elif page.locator('#btn-avanti').is_visible() and not s['can']:
            page.locator('#btn-avanti').click()
        else:
            page.wait_for_timeout(100)
    raise AssertionError('linea non finita: %r' % _state(page))


def test_impara_consolida_ripassa(page, server):
    page.wait_for_function('typeof navTo === "function" && document.querySelector("#board cg-board")')
    assert page.errors == []

    # pagina vuota -> corso d'esempio (due linee)
    page.locator('.btn-sample').click()
    page.wait_for_function('cachedLists.repertoire.length === 2')
    assert page.locator('.course-header').count() == 1

    # Impara: prima linea, Fase 1 (mosse mostrate), poi due passate a memoria
    page.locator('.navlink[data-nav="impara"]').click()
    page.wait_for_function("phase === 'LEARN'")
    first = page.evaluate('currentVariation.id')
    # "Fammi muovere" (Spazio) toglie la freccia della mossa da giocare
    page.wait_for_function("phase === 'LEARN' && checkUserTurn() && $('#btn-avanti').is(':visible')")
    assert page.evaluate('board.state.drawable.autoShapes.length') > 0
    page.keyboard.press('Space')
    page.wait_for_function('board.state.drawable.autoShapes.length === 0')
    _play_line(page, '#btn-start-consolidation')
    page.locator('#btn-start-consolidation').click()
    assert _state(page)['phase'] == 'CONSOLIDATE'
    _play_line(page, '#btn-start-consolidation')      # "Passata 1 di 2 completata"
    page.locator('#btn-start-consolidation').click()
    _play_line(page, '.summary-title')
    page.wait_for_function("document.querySelector('#review-result strong') !== null")   # valutata dal server
    srs = page.evaluate('globalVariantsMap[%r].srs' % first)
    assert srs['rep'] >= 1

    # Ripassa: anticipata a oggi ("Ripassa adesso"), la linea si gioca senza aiuti
    r = page.request.post(server + '/api/review_now', data={'ids': [first]})
    assert r.json()['count'] == 1
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.review.length === 1')
    page.locator('.navlink[data-nav="ripassa"]').click()
    page.wait_for_function("phase === 'REVIEW' && currentVariation.id === %r" % first)
    _play_line(page, '.summary-title')
    page.wait_for_function("document.querySelector('#review-result strong') !== null")
    assert page.evaluate('globalVariantsMap[%r].stats.reviews' % first) == 2
    assert page.errors == []


@pytest.mark.parametrize('nav', ['repertorio', 'esplora', 'stats', 'partite', 'avversario', 'costruisci', 'sparring', 'finali'])
def test_ogni_vista_si_apre_senza_errori(page, nav):
    page.wait_for_function('typeof navTo === "function"')
    page.evaluate('n => navTo(n)', nav)
    page.wait_for_timeout(300)
    assert page.errors == []


def test_impostazioni_nel_menu_del_tema(page):
    """B4: scacchiera, pezzi e suoni stanno nel menu del tema; cambiarli non lo chiude, Esc si'."""
    page.wait_for_function('typeof navTo === "function"')
    page.locator('#theme-btn').click()
    assert page.locator('#theme-list').is_visible()
    page.locator('#piece-set-select').select_option('merida')
    assert page.evaluate("localStorage.getItem('pieceSet')") == 'merida'
    page.locator('#sound-toggle').click()
    assert page.locator('#theme-list').is_visible()        # il menu resta aperto mentre si regola
    page.locator('#sound-toggle').press('Escape')
    assert not page.locator('#theme-list').is_visible()
    assert page.errors == []


def test_esplora_linee_da_fen(page, server):
    """B5: le linee con FEN di partenza compaiono in Esplora in un elenco a parte e si esplorano."""
    pgn = '[Event "Finale"]\n[SetUp "1"]\n[FEN "8/8/8/4k3/8/8/4P3/4K3 w - - 0 1"]\n\n1. Kd2 Kd5 2. Kd3 *\n'
    r = page.request.post(server + '/api/import', data={'pgn': pgn, 'course': 'Finali', 'perspective': 'white'})
    assert r.json()['imported'] == 1
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 1')
    page.evaluate("navTo('esplora')")
    page.locator('#explore-starts-list .exp-end').click()
    page.wait_for_function("exploreStart !== null && document.querySelector('#explore-moves .exp-san')")
    assert page.locator('#explore-moves .exp-san').first.inner_text() == 'Kd2'
    page.locator('#explore-moves .exp-move').first.click()
    page.wait_for_function("document.querySelector('#explore-breadcrumb').textContent.indexOf('1. Kd2') >= 0")
    page.locator('.exp-start-back').click()
    page.wait_for_function("exploreStart === null")
    assert page.errors == []


def test_punti_deboli_e_allenamento(page, server):
    """Mappa dei punti deboli: dalle Statistiche si apre l'allenamento sulle posizioni sbagliate; una mossa
       sbagliata torna in fondo, quella giusta passa alla prossima, a fine giro si ricomincia."""
    pgn = '[Event "A"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *\n\n[Event "B"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *\n'
    page.request.post(server + '/api/import', data={'pgn': pgn, 'course': 'C', 'perspective': 'black'})
    ids = {v['title']: v['id'] for v in page.request.get(server + '/api/due').json()['repertoire']}
    for title, missed in (('A', [3]), ('B', [3, 5])):
        page.request.post(server + '/api/review', data={'id': ids[title], 'errors': len(missed), 'moves': 3, 'missed': missed, 'from': 0})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 2')
    page.evaluate("navTo('stats')")
    page.wait_for_function("document.querySelectorAll('#weak-list .weak-item').length === 2")
    page.locator('#btn-weak-drill').click()
    page.wait_for_function("drill && drill.i === 0 && board.state.movable.color === 'black'")
    assert page.evaluate('drill.items[0].moves[0].san') == 'Nc6'
    _play(page, 'g8f6')                                  # sbagliata: freccia, la posizione torna in fondo
    page.wait_for_function("drill.items.length === 3")
    assert page.locator('#status').get_attribute('class').find('is-bad') >= 0
    _play(page, 'b8c6')
    page.wait_for_function("drill.i === 1 && board.state.movable.color === 'black'")
    _play(page, 'f8c5')
    page.wait_for_function("drill.i === 2 && board.state.movable.color === 'black'")
    _play(page, 'b8c6')
    page.wait_for_function("document.querySelector('#btn-drill-again') !== null")
    assert page.evaluate('[drill.ok, drill.done]') == [1, 2]
    st = {v['id']: v for v in page.request.get(server + '/api/due').json()['repertoire']}
    assert st[ids['A']]['stats']['reviews'] == 1         # gli allenamenti non toccano la cadenza
    page.keyboard.press('Space')
    page.wait_for_function("drill && drill.i === 0 && drill.done === 0")
    page.evaluate("navTo('repertorio')")
    assert page.evaluate('drill') is None
    assert page.errors == []


def test_bivi_da_ripassa_e_da_esplora(page, server):
    pgn = '[Event "A"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "B"]\n\n1. e4 c5 2. Nf3 *\n'
    page.request.post(server + '/api/import', data={'pgn': pgn, 'course': 'C', 'perspective': 'white'})
    for v in page.request.get(server + '/api/due').json()['repertoire']:
        page.request.post(server + '/api/review', data={'id': v['id'], 'quality': 5})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 2')
    page.evaluate("navTo('ripassa')")
    page.locator('#btn-forks').click()
    page.wait_for_function("drill && drill.items.length === 2 && board.state.movable.color === 'white'")
    assert page.locator('#title').inner_text() == 'Bivi'
    _play(page, 'g1f3')
    page.wait_for_function("drill.i === 1 && board.state.movable.color === 'white'")
    _play(page, 'g1f3')
    page.wait_for_function("document.querySelector('#btn-drill-again') !== null")
    page.evaluate("navTo('esplora')")
    page.locator('button', has_text='Allena i bivi').click()
    page.wait_for_function("drill && drill.items.length === 2")
    assert page.errors == []


def test_prepara_il_torneo(page, server):
    pgn = '[Event "A"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "B"]\n\n1. e4 c5 2. Nf3 *\n'
    page.request.post(server + '/api/import', data={'pgn': pgn, 'course': 'C', 'perspective': 'white'})
    for v in page.request.get(server + '/api/due').json()['repertoire']:
        page.request.post(server + '/api/review', data={'id': v['id'], 'quality': 5})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 2')
    page.evaluate("navTo('repertorio')")
    page.locator('.course-header .i-calendar').click()
    inp = page.locator('#modal-overlay input[type=date]')
    assert inp.input_value() == page.evaluate("(() => { let d = new Date(studyDay().s); d.setHours(0,0,0,0); d.setDate(d.getDate() + 7); return isoDay(d); })()")
    inp.fill(page.evaluate("(() => { let d = new Date(studyDay().s); d.setHours(0,0,0,0); d.setDate(d.getDate() + 1); return isoDay(d); })()"))
    page.locator('#modal-overlay .btn', has_text='Distribuisci').click()
    page.wait_for_function("cachedLists.review.length === 2")
    assert 'circa 2 al giorno' in page.locator('#toast-wrap').inner_text()
    page.locator('#toast-wrap .toast-act').click()          # Annulla
    page.wait_for_function("cachedLists.review.length === 0")
    assert page.errors == []


def test_risolvi_un_conflitto(page, server):
    pgn = ('[Event "A"]\n\n1. d4 Nf6 2. c4 e6 3. Nc3 *\n\n[Event "B"]\n\n1. c4 e6 2. d4 Nf6 3. Nc3 *\n\n'
           '[Event "C"]\n\n1. c4 e6 2. d4 Nf6 3. Nf3 *\n')
    page.request.post(server + '/api/import', data={'pgn': pgn, 'course': 'Q', 'perspective': 'white'})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 3')
    page.evaluate("navTo('esplora')")
    page.locator('.panel-title', has_text='Trasposizioni').click()
    page.locator('.transp-pick', has_text='Nc3').click()
    page.locator('#modal-overlay .btn', has_text='Metti in pausa').click()
    page.wait_for_function("document.querySelector('.transp-badge') && document.querySelector('.transp-badge').textContent === 'risolto'")
    page.wait_for_function("Object.values(globalVariantsMap).filter(v => v.paused).length === 1")
    page.locator('#toast-wrap .toast-act').click()          # Annulla: riprese
    page.wait_for_function("Object.values(globalVariantsMap).filter(v => v.paused).length === 0")
    page.wait_for_function("document.querySelector('.transp-badge').textContent === 'conflitto'")
    assert page.errors == []


def test_calendario_di_studio(page, server):
    page.request.post(server + '/api/import', data={'pgn': '1. e4 e5 2. Nf3 *', 'course': 'C', 'perspective': 'white'})
    vid = page.request.get(server + '/api/due').json()['repertoire'][0]['id']
    page.request.post(server + '/api/review', data={'id': vid, 'quality': 5})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 1')
    page.evaluate("navTo('stats')")
    page.wait_for_function("document.querySelectorAll('.cal-week').length === 26")
    assert page.locator('.cal-grid .cal-l4').count() == 1          # oggi, l'unico giorno di studio
    assert page.locator('.bar-chart.dense .bar-col').count() == 30
    assert '1 giorno di studio' in page.locator('.cal-foot').inner_text()
    assert page.errors == []


def test_mosse_da_tastiera_alla_cieca(page, server):
    """Alla cieca compare il campo: le mosse scritte (SAN, coordinate, iniziali italiane) valgono come trascinate."""
    page.request.post(server + '/api/import', data={'pgn': '1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. O-O *', 'course': 'C', 'perspective': 'white'})
    vid = page.request.get(server + '/api/due').json()['repertoire'][0]['id']
    page.request.post(server + '/api/review', data={'id': vid, 'quality': 5})
    page.request.post(server + '/api/review_now', data={'ids': [vid]})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.review.length === 1')
    start = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
    parse = lambda t, fen=start: page.evaluate('([t, f]) => { let m = parseTypedMove(t, f); return m && m.san; }', [t, fen])
    assert parse('Nf3') == 'Nf3' and parse('nf3') == 'Nf3' and parse('g1f3') == 'Nf3' and parse('g1-f3') == 'Nf3'
    assert parse('Cf3') == 'Nf3' and parse('e4!') == 'e4' and parse('Nf6') is None and parse('') is None
    castle = 'r1bqkbnr/1ppp1ppp/p1n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 4'
    assert parse('O-O', castle) == 'O-O' and parse('0-0', castle) == 'O-O' and parse('o-o', castle) == 'O-O'
    assert parse('Ba4', castle) == 'Ba4' and parse('Aa4', castle) == 'Ba4'

    page.locator('.navlink[data-nav="ripassa"]').click()
    page.wait_for_function("phase === 'REVIEW' && canUserMove()")
    assert not page.locator('#move-entry').is_visible()
    page.keyboard.press('b')
    assert page.locator('#move-entry').is_visible()
    inp = page.locator('#move-input')
    assert page.evaluate("document.activeElement.id") == 'move-input'
    inp.fill('Nf6')                                           # non legale qui: nessun errore contato
    inp.press('Enter')
    assert 'Mossa non valida' in page.locator('#move-entry-msg').inner_text()
    assert page.evaluate('mistakeCount') == 0
    for i, mv in enumerate(['e4', 'Cf3', 'f1b5', '0-0']):
        page.wait_for_function('canUserMove() && moveIndex === %d' % (2 * i))
        inp.fill(mv)
        inp.press('Enter')
    page.wait_for_function("document.querySelector('#review-result strong') !== null")
    assert page.evaluate('mistakeCount') == 0
    assert page.errors == []


def test_copertura_del_repertorio(page, server, app, monkeypatch):
    """Esplora → Copertura: i buchi pesati (explorer finto), clic = la posizione in Esplora."""
    db = {'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -': [('e5', 600), ('c5', 300), ('e6', 100)]}
    monkeypatch.setattr(app, 'lichess_token', lambda: 'lip_test')
    monkeypatch.setattr(app, 'explorer_get', lambda d, p, t: ({'moves': [{'san': s, 'white': n, 'draws': 0, 'black': 0}
                                                                         for s, n in db.get(' '.join(p['fen'].split()[:4]), [])]}, None))
    page.request.post(server + '/api/import', data={'pgn': '[Event "A"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "B"]\n\n1. e4 c5 2. Nf3 *\n',
                                                     'course': 'C', 'perspective': 'white'})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 2')
    page.evaluate("navTo('esplora')")
    page.locator('.panel-title', has_text='Copertura del repertorio').click()
    page.locator('#cov-run').click()
    page.wait_for_function("document.querySelectorAll('#cov-list .cov-gap').length === 1")
    assert '90%' in page.locator('#cov-status').inner_text()
    assert '1. e4 e6' in page.locator('#cov-list').inner_text()
    page.locator('#cov-list .cov-gap').click()
    page.wait_for_function("explorePath.join(' ') === 'e2e4' && exploreForward[0] === 'e7e6'")
    assert page.errors == []


def test_ripasso_ad_albero(page, server):
    pgn = '[Event "A"]\n\n1. e4 e5 2. Nf3 *\n\n[Event "B"]\n\n1. e4 c5 2. Nf3 *\n'
    page.request.post(server + '/api/import', data={'pgn': pgn, 'course': 'C', 'perspective': 'white'})
    for v in page.request.get(server + '/api/due').json()['repertoire']:
        page.request.post(server + '/api/review', data={'id': v['id'], 'quality': 5})
    page.reload()
    page.wait_for_function('typeof navTo === "function" && cachedLists.repertoire.length === 2')
    page.evaluate("navTo('ripassa')")
    page.locator('#btn-walk').click()
    page.wait_for_function("drill && drill.walk && board.state.movable.color === 'white'")
    assert page.locator('#title').inner_text() == 'Ripasso ad albero'
    _play(page, 'd2d4')                                       # fuori repertorio: errore, si riprova
    page.wait_for_function("drill.walk.miss === 1 && board.state.movable.color === 'white'")
    _play(page, 'e2e4')
    page.wait_for_function("drill.walk.path.length === 2 && board.state.movable.color === 'white'")   # l'avversario ha risposto
    assert page.evaluate("drill.walk.path[1]") in ('e7e5', 'c7c5')
    _play(page, 'g1f3')
    page.wait_for_function("document.querySelector('#btn-drill-again') !== null")
    assert 'Fine del repertorio' in page.locator('#annotation-box').inner_text()
    page.keyboard.press('Space')                              # un'altra partita
    page.wait_for_function("drill.walk.games === 2 && drill.walk.path.length === 0 && board.state.movable.color === 'white'")
    page.evaluate("navTo('esplora')")
    page.locator('button', has_text='Ripasso ad albero').click()
    page.wait_for_function("drill && drill.walk && drill.walk.games === 1")
    assert page.errors == []
