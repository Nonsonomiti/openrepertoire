# Browser per le prove e2e (Playwright): il server dell'app su una porta libera, coi dati temporanei di
# tests/conftest.py, e una pagina che lo apre senza rete esterna.
import os
import threading

import pytest
from werkzeug.serving import make_server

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
    sync_api = pytest.importorskip('playwright.sync_api')   # qui, non in cima: senza Playwright si saltano i test, non la raccolta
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
