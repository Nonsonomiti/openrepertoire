# Prova dei pacchetti veri (solo libreria standard; gira in CI su Windows, macOS Apple Silicon e Intel, Linux):
#   python packaging/prova_pacchetto.py <pacchetto vecchio> <pacchetto nuovo> <versione nuova>
# L'app "vecchia" si apre, trova la release nuova (finta, servita da qui), la scarica, si sostituisce e
# riparte. Il pacchetto nuovo e' lo stesso file che poi va nella release: se non parte o non si installa da
# solo, la release non esce. Poi i casi storti: impronta sbagliata, versione che non parte, app riaperta.
import hashlib
import http.server
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import zipfile

OLD, NEW, VERSION = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
MAC, WIN = sys.platform == 'darwin', os.name == 'nt'
ASSET = ('OpenRepertoire-macOS-%s.zip' % ('AppleSilicon' if platform.machine() == 'arm64' else 'Intel') if MAC
         else 'OpenRepertoire-Windows.zip' if WIN else 'OpenRepertoire-Linux.tar.gz')
APP = 'OpenRepertoire.app' if MAC else 'OpenRepertoire.exe' if WIN else 'OpenRepertoire'
EXE = os.path.join(APP, 'Contents', 'MacOS', 'OpenRepertoire') if MAC else APP
STAGE = '.openrepertoire-aggiornamento'
PGN = '[Event "Prova"]\n[White "Prova"]\n[Black "Uno"]\n\n1. e4 e5 2. Nf3 Nc6 *\n'


class Release(http.server.BaseHTTPRequestHandler):
    archive = sha = None

    def do_GET(self):
        if self.path == '/latest':
            body = json.dumps({'tag_name': 'v' + VERSION, 'assets': [{
                'name': ASSET, 'size': os.path.getsize(self.archive), 'digest': 'sha256:' + self.sha,
                'browser_download_url': 'http://127.0.0.1:%d/file' % self.server.server_port}]}).encode()
        else:
            with open(self.archive, 'rb') as f:
                body = f.read()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def offer(archive, sha=None):
    with open(archive, 'rb') as f:
        Release.archive, Release.sha = archive, sha or hashlib.sha256(f.read()).hexdigest()


def unpack(archive, folder):
    os.makedirs(folder)
    if MAC:
        subprocess.run(['/usr/bin/ditto', '-x', '-k', archive, folder], check=True)
    elif WIN:
        zipfile.ZipFile(archive).extractall(folder)
    else:
        with tarfile.open(archive) as t:
            t.extractall(folder)


def pack(folder, archive):
    if MAC:
        subprocess.run(['/usr/bin/ditto', '-c', '-k', '--sequesterRsrc', folder, archive], check=True)
    else:
        with tarfile.open(archive, 'w:gz') as t:
            t.add(os.path.join(folder, APP), APP)


class Home:
    """Un computer finto: la cartella dell'app, i dati, una porta."""
    def __init__(self, root, name, archive):
        self.dir, self.data = os.path.join(root, name, 'Le mie app'), os.path.join(root, name, 'dati')
        unpack(archive, self.dir)
        os.makedirs(self.data)
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.port = s.getsockname()[1]
        self.name = name
        print('\n== ' + name, flush=True)

    def open(self, update=True):
        env = dict(os.environ, OPENREP_NO_BROWSER='1', OPENREP_DATA_DIR=self.data, PORT=str(self.port),
                   OPENREP_UPDATE_URL='http://127.0.0.1:%d/latest' % srv.server_port)
        if not update:
            env['OPENREP_NO_UPDATE'] = '1'
        return subprocess.Popen([os.path.join(self.dir, EXE)], env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def call(self, path, body=None):
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path),
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read().decode('utf-8')

    def version(self):
        try:
            return json.loads(self.call('/api/ping'))['version']
        except Exception:
            return None

    def wait(self, what, test, secs=180):
        t0 = time.time()
        while time.time() - t0 < secs:
            try:
                if test():
                    print('   ok  %s (%.1f s)' % (what, time.time() - t0), flush=True)
                    return
            except Exception:
                pass
            time.sleep(0.3)
        log = os.path.join(self.data, 'openrepertoire.log')
        print(open(log, encoding='utf-8', errors='replace').read()[-6000:] if os.path.exists(log) else 'nessun log')
        raise SystemExit('NON RIUSCITO (%s): %s' % (self.name, what))

    def log_has(self, text):
        with open(os.path.join(self.data, 'openrepertoire.log'), encoding='utf-8', errors='replace') as f:
            return text in f.read()

    def quit(self):
        self.call('/api/quit', {})
        self.wait('chiusa', lambda: self.version() is None, 30)

    def lines(self):
        with open(os.path.join(self.data, 'repertoire.json')) as f:
            return json.load(f)


root = tempfile.mkdtemp(prefix='prova-pacchetto-')
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Release)
threading.Thread(target=srv.serve_forever, daemon=True).start()

# 1. Il giro buono: dati creati con la versione vecchia, poi all'apertura si aggiorna da sola
h = Home(root, 'aggiornamento', OLD)
offer(NEW)
h.open(update=False)
h.wait('la vecchia parte', lambda: h.version() not in (None, VERSION))
old_version = h.version()
assert json.loads(h.call('/api/import', {'pgn': PGN, 'course': 'Prova', 'perspective': 'white'}))['imported'] == 1
before = h.lines()
h.quit()
h.open()
h.wait('si aggiorna e riparte', lambda: h.version() == VERSION)
for path in ['/', '/aggiornamento'] + ['/static/js/%s.js' % f for f in ('core', 'explore', 'editor', 'train', 'main', 'personal')]:
    h.call(path)
assert 'Lucena' in h.call('/api/endgames')
assert h.lines() == before, 'dati cambiati'
assert os.path.exists(os.path.join(h.data, 'backups', 'prima-della-' + VERSION, 'repertoire.json'))
h.wait('la versione vecchia e\' stata tolta', lambda: not os.path.exists(os.path.join(h.dir, STAGE)), 60)
# riaperta mentre gira: il secondo avvio si chiude da solo e resta quella
assert h.open().wait(60) == 0 and h.version() == VERSION
# su Mac il secondo avvio continua in un processo suo: se si chiude l'app prima che la trovi aperta, riparte lui
h.wait('il secondo avvio trova quella aperta', lambda: h.log_has('POST /api/update'), 60)
h.quit()
h.open()
h.wait('la nuova si riapre dal suo posto', lambda: h.version() == VERSION)

# 2. Aperta una versione nuova scaricata a mano mentre gira la vecchia: subentra
h.quit()
o = Home(root, 'copia vecchia ancora aperta', OLD)
o.open(update=False)
o.wait('la vecchia gira', lambda: o.version() == old_version)
o.dir = h.dir
o.open(update=False)
o.wait('subentra la nuova', lambda: o.version() == VERSION)
o.quit()

# 3. Pacchetto rovinato durante il download: non si installa, l'app resta quella
h = Home(root, 'impronta sbagliata', OLD)
offer(NEW, sha='0' * 64)
h.open()
h.wait('rifiutato', lambda: h.log_has('impronta del pacchetto sbagliata'))
assert h.version() == old_version
h.quit()

# 4. Versioni nuove che non partono (non su Windows: servirebbe un .exe finto)
if not WIN:
    for name, script, why in (
            ('non passa la prova', '#!/bin/sh\nexit 1\n', 'la prova della versione nuova non passa'),
            ('passa la prova ma poi non parte', '#!/bin/sh\n[ "$1" = --prova ] && exit 0\necho "{}" > "$OPENREP_DATA_DIR/repertoire.json"\nexit 1\n',
             'la versione nuova si e\' chiusa')):
        h = Home(root, name, OLD)
        installed = sorted(os.listdir(h.dir))
        bad = os.path.join(root, 'rotto')
        unpack(NEW, bad)
        with open(os.path.join(bad, EXE), 'w') as f:
            f.write(script)
        pack(bad, bad + '.pkg')
        shutil.rmtree(bad)
        offer(bad + '.pkg')
        with open(os.path.join(h.data, 'repertoire.json'), 'w') as f:
            json.dump(before, f)
        h.open()
        h.wait('scartata', lambda: h.log_has(why))
        h.wait('l\'app di prima continua a funzionare', lambda: h.version() == old_version and h.call('/'))
        assert h.lines() == before, 'dati cambiati'
        assert sorted(os.listdir(h.dir)) == installed, 'resti dell\'aggiornamento'
        h.quit()
        h.open(update=False)
        h.wait('e si riapre', lambda: h.version() == old_version)
        h.quit()

srv.shutdown()
shutil.rmtree(root, ignore_errors=True)
print('\nPacchetto a posto: ' + os.path.basename(NEW))
