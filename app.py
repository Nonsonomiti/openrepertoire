from flask import Flask, render_template, request, jsonify, Response, redirect
import chess
import chess.pgn
import copy
import io
import json
import os
import random
import re
import hashlib
import mimetypes
import platform
import hmac
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import webbrowser
import functools
import zipfile
import http.client
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timedelta

__version__ = '1.3.0'

# --- BLINDATURA DEI PERCORSI ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
mimetypes.add_type('application/manifest+json', '.webmanifest')   # Python 3.9 non lo conosce

# App impacchettata (.app / .exe, PyInstaller): templates e static stanno dentro il pacchetto, i dati
# nella cartella dell'utente (il pacchetto si sposta, si aggiorna, su macOS e' pure di sola lettura).
# Dal codice sorgente i dati restano accanto ad app.py, come sempre. OPENREP_DATA_DIR li sposta ovunque.
FROZEN = getattr(sys, 'frozen', False)
RES_DIR = getattr(sys, '_MEIPASS', BASE_DIR)
if FROZEN and 'LD_LIBRARY_PATH' in os.environ:
    # Linux: PyInstaller mette le sue librerie in LD_LIBRARY_PATH; browser e xdg-open (processi figli) devono
    # usare quelle di sistema. Questo processo non cambia: il linker legge la variabile solo all'avvio.
    _lp = os.environ.pop('LD_LIBRARY_PATH_ORIG', None)
    if _lp is None:
        del os.environ['LD_LIBRARY_PATH']
    else:
        os.environ['LD_LIBRARY_PATH'] = _lp

def _user_data_dir():
    home = os.path.expanduser('~')
    if sys.platform == 'darwin':
        return os.path.join(home, 'Library', 'Application Support', 'OpenRepertoire')
    if os.name == 'nt':
        return os.path.join(os.environ.get('APPDATA') or home, 'OpenRepertoire')
    return os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share'), 'openrepertoire')

DATA_DIR = os.environ.get('OPENREP_DATA_DIR') or (_user_data_dir() if FROZEN else BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)

app = Flask(__name__,
            template_folder=os.path.join(RES_DIR, 'templates'),
            static_folder=os.path.join(RES_DIR, 'static'),
            instance_path=DATA_DIR)   # evita os.getcwd() (avvio robusto da qualsiasi cwd)

DATA_FILE = os.path.join(DATA_DIR, "repertoire.json")       # le linee: mosse e commenti
PROGRESS_FILE = os.path.join(DATA_DIR, "progress.json")     # lo stato di ripasso di ogni linea
# Area "Personale" (partite, avversari, finali) in un file a parte: i corsi restano in repertoire.json
PERSONAL_FILE = os.path.join(DATA_DIR, "personal.json")
GAMES_FILE = os.path.join(DATA_DIR, "games.json")         # partite scaricate e avversari
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")   # piccolo: letto a ogni richiesta (accesso dal telefono)
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024   # tetto upload PGN: 8 MB
app.config['TEMPLATES_AUTO_RELOAD'] = True   # ricarica index.html senza riavvio del server
# -------------------------------

# --- Lingua: italiano sorgente, inglese qui. Cookie orep_lang (lo mette il pulsante IT/EN), poi il browser. ---
def current_lang():
    c = request.cookies.get('orep_lang')
    return c if c in ('it', 'en') else (request.accept_languages.best_match(['it', 'en']) or 'en')

MSG_EN = {
    "PGN mancante o non valido.": "Missing or invalid PGN.",
    "Data non valida.": "Invalid date.",
    "Posizione non valida.": "Invalid position.",
    "Questa mossa non è nel tuo repertorio da qui.": "This move isn't in your repertoire from here.",
    "Scegli un giorno da domani in poi.": "Pick a day from tomorrow on.",
    "Linea": "Line",
    "Variante non trovata.": "Line not found.",
    "Dati non validi.": "Invalid data.",
    "Dati di valutazione non validi.": "Invalid rating data.",
    "Variante non trovata (eliminata?).": "Line not found (deleted?).",
    "Corso mancante.": "Missing course.",
    "Variante non trovata": "Line not found",
    "Nome non valido": "Invalid name",
    "Capitolo di destinazione non valido": "Invalid destination chapter",
    "Capitoli identici": "Same chapter",
    "FEN non valido.": "Invalid FEN.",
    "FEN vuoto.": "Empty FEN.",
    "FEN malformato.": "Malformed FEN.",
    "manca un re": "a king is missing",
    "troppi re": "too many kings",
    "pedoni in prima/ottava traversa": "pawns on the first or eighth rank",
    "posizione di scacco impossibile": "impossible check",
    "diritti di arrocco incoerenti coi pezzi": "castling rights don't match the pieces",
    "Posizione illegale": "Illegal position",
    "Posizione illegale.": "Illegal position.",
    "Titolo mancante.": "Missing title.",
    "Nessuna mossa.": "No moves.",
    "FEN di partenza non valido.": "Invalid starting FEN.",
    "Posizione di partenza illegale.": "Illegal starting position.",
    "Mossa %d non valida (%s).": "Move %d is invalid (%s).",
    "Mossa %d illegale (%s).": "Move %d is illegal (%s).",
    "Esiste già una variante con questa identica sequenza di mosse.": "A line with this exact move sequence already exists.",
    "corso": "course", "%dcapitoli": "%dchapters", "selezione": "selection", "tutto": "all", "albero": "tree",
    "Nome utente non valido.": "Invalid username.",
    "Link o ID dello studio non valido.": "Invalid study link or ID.",
    "Nessuna variante da esportare.": "No lines to export.",
    "Account non trovato.": "Account not found.",
    "Avversario non trovato: rianalizzalo.": "Opponent not found: analyse them again.",
    "Avversario non trovato.": "Opponent not found.",
    "Obiettivo non valido.": "Invalid goal.",
    "Al massimo 7 pezzi (il limite della tablebase).": "7 pieces at most (the tablebase limit).",
    "In questa posizione la partita è già finita.": "The game is already over in this position.",
    "Questa posizione c'è già.": "This position is already there.",
    "Posizione": "Position",
    "Posizione non trovata.": "Position not found.",
    "Valutazione non valida.": "Invalid rating.",
    "Host non ammesso.": "Host not allowed.",
    "Accesso dalla rete disattivato.": "Network access is off.",
    "Troppi tentativi: riprova tra un minuto.": "Too many attempts: try again in a minute.",
    "PIN errato.": "Wrong PIN.",
    "Serve il PIN.": "PIN required.",
    "Solo dal computer.": "Only from the computer.",
    "Inserisci il PIN che vedi sul computer (icona del telefono in alto).": "Enter the PIN shown on the computer (phone icon at the top).",
    "Entra": "Enter",
    "Esiste già una variante con questa identica sequenza di mosse, nel corso «%s».": "A line with this exact move sequence already exists, in the course “%s”.",
    "Elemento non trovato nel cestino.": "Item not found in the bin.",
    "File troppo grande: il limite è %d MB.": "File too large: the limit is %d MB.",
    "Aggiornamento in corso": "Updating",
    "Passo alla versione %s. Alla fine l'app si apre da sola.": "Moving to version %s. The app opens by itself when it's done.",
    "Scarico": "Downloading",
    "Installo e riavvio": "Installing and restarting",
    "Ci sta mettendo troppo. Riapri openrepertoire: i tuoi dati sono al sicuro.": "This is taking too long. Open openrepertoire again: your data is safe.",
    "C'è la versione %s": "Version %s is available",
    "L'app non può aggiornarsi da sola nella cartella in cui si trova. Chiudila, spostala in un'altra cartella (su Mac in Applicazioni) e riaprila, oppure scarica la versione nuova a mano.": "The app can't update itself in the folder it's in. Quit it, move it to another folder (Applications on a Mac) and open it again, or download the new version yourself.",
    "Continua": "Continue",
    "Scarica la versione nuova": "Download the new version",
}

def tr(s):
    return MSG_EN.get(s, s) if current_lang() == 'en' else s

@app.errorhandler(413)
def too_large(_e):
    """Upload oltre MAX_CONTENT_LENGTH (un PGN enorme): messaggio col limite, non "errore di comunicazione"."""
    mb = max(1, -(-app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024)))   # arrotondato in su
    return jsonify({'success': False, 'error': tr("File troppo grande: il limite è %d MB.") % mb}), 413

def _read_json(path):
    # Prova il file principale, poi il backup .bak se corrotto/mancante
    for p in (path, path + ".bak"):
        if os.path.exists(p):
            try:
                with open(p, 'r') as f:
                    return json.load(f)
            except (ValueError, OSError):
                continue
    return {}

def _is_rep(path):
    return path is None or os.path.abspath(path) == os.path.abspath(DATA_FILE)

def load_data(path=None):
    """Senza path: il repertorio intero, linee + stato di ripasso ({id: {course, ..., moves, srs, stats,
       paused}}), da modificare e risalvare con save_data. Con path: un file JSON qualsiasi dei dati.
       Le liste moves sono condivise con la cache delle linee: si sostituiscono, mai modificarle sul posto."""
    if not _is_rep(path):
        return _read_json(path)
    return _merge(lines_view(), progress_view())

# ===== Scritture concorrenti =====
# Il server e' threaded (computer + telefono, due clic rapidi): ogni route che fa load -> modifica -> save
# di repertoire.json, progress.json o personal.json la fa tutta sotto _data_lock, altrimenti una delle due
# modifiche si perde. _save_lock protegge il singolo salvataggio (il .tmp e' uno per file). Ordine dei lock:
# _games_lock -> _data_lock -> _save_lock; mai il contrario (le route sotto _data_lock non leggono games.json).
_data_lock = threading.RLock()
_save_lock = threading.RLock()

def locked(fn):
    """Route che modifica repertoire.json/progress.json/personal.json: una alla volta."""
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        with _data_lock:
            return fn(*a, **kw)
    return wrapper

def _write_json(data, path):
    # Scrittura atomica: tmp + fsync + rename, con backup del precedente in .bak
    with _save_lock:
        _daily_backup(path)
        tmp = path + ".tmp"
        with open(tmp, 'w') as f:
            # dumps + una write: json.dump scrive a pezzi con l'encoder in Python puro, 5-6 volte piu' lento
            f.write(json.dumps(data, separators=(',', ':')))
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            os.replace(path, path + ".bak")
        os.replace(tmp, path)
        if _is_rep(path):
            _lines_gen[0] += 1
        elif os.path.abspath(path) == os.path.abspath(PROGRESS_FILE):
            _progress_gen[0] += 1

def save_data(data, path=None):
    """Senza path: salva il repertorio (come lo da' load_data) nei suoi due file. Con path: quel file."""
    if not _is_rep(path):
        return _write_json(data, path)
    lines, prog = _split(data)
    on_disk = lines_view()   # prima di _save_lock: lines_view puo' prendere _data_lock (ordine dei lock)
    with _save_lock:
        _backup_pair()
        old = _read_json(PROGRESS_FILE)
        # Prima i progressi, poi le linee. Una linea che sparisce (eliminata, o ri-collocata perche'
        # le mosse sono cambiate) tiene il suo stato fino al salvataggio dopo: se l'app si chiude fra
        # le due scritture, repertoire.json e' ancora quello di prima e nessuna linea perde la cadenza.
        keep = {vid: e for vid, e in old.items() if vid in on_disk and vid not in lines} if isinstance(old, dict) else {}
        _write_json({**keep, **prog}, PROGRESS_FILE)
        _write_json(lines, DATA_FILE)

# ===== Il repertorio in due file: linee e progressi =====
# repertoire.json = le LINEE: {id: {course, chapter, title, perspective, startFen, moves}}. E' il file grosso
#   (mosse e commenti) e cambia solo quando importi, modifichi, sposti o elimini.
# progress.json = lo STATO DI RIPASSO: {id: {srs, stats, paused}}. Cambia a ogni ripasso, ed e' piccolo:
#   un ripasso, una pausa o "ripassa adesso" riscrivono solo lui (prima riscrivevano tutto il repertorio,
#   1-2 s a ripasso sui repertori grandi) e l'albero di Esplora resta valido.
# I due file letti restano in memoria finche' non cambiano (lines_view, progress_view). Fino alla 1.1.5
# stava tutto in repertoire.json: la prima lettura lo divide da sola (_migrate_lines), dopo una copia intera.
PROGRESS_KEYS = ('srs', 'stats', 'paused')
_lines_gen = [0]                   # salgono a ogni nostra scrittura: le cache non si fidano solo di mtime
_progress_gen = [0]                # (FAT, HFS+: 1-2 s)
_lines_cache = [(None, None)]      # [(chiave, dati)]: una tupla sola, sostituita in un colpo (thread)
_progress_cache = [(None, None)]

def _lines_key():
    return (_file_sig(DATA_FILE), _lines_gen[0])

def _progress_key():
    return (_file_sig(PROGRESS_FILE), _progress_gen[0])

def lines_view():
    """Le linee di repertoire.json, CONDIVISE fra le richieste: solo da leggere. Per modificarle:
       load_data() / save_data(), o progress.json per lo stato di ripasso."""
    key = _lines_key()   # prima di leggere: se il file cambia intanto, la prossima volta si rilegge
    cached_key, lines = _lines_cache[0]
    if cached_key != key:
        lines = _read_json(DATA_FILE)
        if not isinstance(lines, dict):
            lines = {}
        if _needs_migration(lines):
            lines, key = _migrate_lines()
        _lines_cache[0] = (key, lines)
    return lines

def progress_view():
    """progress.json, CONDIVISO fra le richieste come lines_view: solo da leggere."""
    lines_view()   # repertoire.json del formato vecchio: prima si divide (una volta sola)
    key = _progress_key()
    cached_key, prog = _progress_cache[0]
    if cached_key != key:
        prog = _read_json(PROGRESS_FILE)
        if not isinstance(prog, dict):
            prog = {}
        _progress_cache[0] = (key, prog)
    return prog

def load_progress():
    """progress.json da modificare e risalvare con save_progress. Le schede sono quelle della cache:
       si cambiano con prog[vid] = e = _entry(prog, vid), che ne da' una copia."""
    return dict(progress_view())

def save_progress(prog):
    with _save_lock:
        _backup_pair()
        _write_json(prog, PROGRESS_FILE)
        _progress_cache[0] = (_progress_key(), dict(prog))   # il prossimo ripasso non rilegge il file

def _entry_view(prog, vid):
    """Stato di ripasso di una linea, SOLO DA LEGGERE (puo' mancare tutto: linea nuova)."""
    e = prog.get(vid)
    if not isinstance(e, dict):   # linea senza stato (nuova) o ancora nel formato vecchio
        line = lines_view().get(vid) or {}
        e = {k: line[k] for k in PROGRESS_KEYS if k in line}
    return e

def _entry(prog, vid):
    """Stato di ripasso di una linea (srs, stats, paused): una copia, da modificare e rimettere in prog[vid]."""
    e = copy.deepcopy(_entry_view(prog, vid))
    srs = e.get('srs')
    if not isinstance(srs, dict) or 'next_review' not in srs:
        e['srs'] = new_srs()
    if not isinstance(e.get('stats'), dict):
        e['stats'] = default_stats()
    return e

def _merge(lines, prog):
    """Linee + progressi -> {id: linea con srs, stats (e paused)}. Linee, srs, stats e history sono copie
       (si possono modificare: le cache non cambiano); le mosse no."""
    out = {}
    for vid, line in lines.items():
        if not isinstance(line, dict):
            out[vid] = line
            continue
        e = prog.get(vid)
        v = dict(line)
        if isinstance(e, dict):
            v.pop('paused', None)
            v.update(e)
        # (senza e: formato vecchio, migrazione non riuscita: lo stato sta ancora nella linea)
        for k in ('srs', 'stats'):
            if isinstance(v.get(k), dict):
                v[k] = dict(v[k])
        if isinstance(v.get('stats'), dict) and isinstance(v['stats'].get('history'), list):
            v['stats']['history'] = list(v['stats']['history'])
        srs = v.get('srs')
        if not isinstance(srs, dict) or 'next_review' not in srs:
            v['srs'] = new_srs()
        if not isinstance(v.get('stats'), dict):
            v['stats'] = default_stats()
        out[vid] = v
    return out

def _split(data):
    """L'inverso di _merge: (linee senza stato, {id: stato})."""
    lines, prog = {}, {}
    for vid, v in data.items():
        if not isinstance(v, dict):
            lines[vid] = v
            continue
        lines[vid] = {k: x for k, x in v.items() if k not in PROGRESS_KEYS}
        e = {k: v[k] for k in ('srs', 'stats') if k in v}
        if v.get('paused'):
            e['paused'] = True
        prog[vid] = e
    return lines, prog

def _needs_migration(lines):
    for v in lines.values():
        if not isinstance(v, dict):
            continue
        if 'chapter' not in v or any(k in v for k in PROGRESS_KEYS):
            return True
        for m in v.get('moves') or ():
            if isinstance(m, dict) and ALT_LABEL in (m.get('comment') or ''):
                return True
    return False

def _activity(e):
    """Quanto e' stata usata una scheda: per scegliere fra due copie dello stato della stessa linea."""
    st = e.get('stats') if isinstance(e.get('stats'), dict) else {}
    hist = st.get('history') or [{}]
    last = hist[-1].get('date') if isinstance(hist[-1], dict) else None
    srs = e.get('srs') if isinstance(e.get('srs'), dict) else {}
    return (str(last or ''), st.get('reviews') or 0, srs.get('rep') or 0)

def _migrate_lines():
    """Formato fino alla 1.1.5 -> linee + progress.json, e i rami "Altra opzione: ..." scritti nei commenti
       -> moves[].alts. Sotto lock, idempotente (una linea gia' migrata non cambia) e, prima di dividere,
       con una copia intera del file in backups/ che la rotazione non tocca. Ritorna (linee, chiave cache)."""
    with _data_lock:
        key = _lines_key()
        raw = _read_json(DATA_FILE)
        if not isinstance(raw, dict):
            return {}, key
        lines, embedded, changed = {}, {}, False
        for vid, v in raw.items():
            if not isinstance(v, dict):
                lines[vid] = v
                continue
            line = {k: x for k, x in v.items() if k not in PROGRESS_KEYS}
            if len(line) != len(v):
                e = {k: v[k] for k in ('srs', 'stats') if k in v}
                if v.get('paused'):
                    e['paused'] = True
                embedded[vid] = e
                changed = True
            if 'chapter' not in line:
                line['chapter'] = derive_chapter(line.get('title', ''))
                changed = True
            if _alts_from_comments(line):
                changed = True
            lines[vid] = line
        if not changed:
            return raw, key
        if embedded:
            try:
                _keep_copy(DATA_FILE, 'prima-della-divisione')
            except OSError as err:   # senza la copia non si divide: l'app legge il formato vecchio
                print('[openrepertoire] migrazione rimandata, copia non riuscita: %s' % err)
                return raw, key
            # progress.json c'e' gia' se il file vecchio e' tornato (copia ripristinata, versione
            # precedente dell'app): per ogni linea vince lo stato usato piu' di recente, a pari quello
            # del file vecchio (l'ultimo scritto).
            prog = _read_json(PROGRESS_FILE)
            prog = prog if isinstance(prog, dict) else {}
            for vid, e in embedded.items():
                old = prog.get(vid)
                if not isinstance(old, dict) or _activity(e) >= _activity(old):
                    prog[vid] = e
            _write_json(prog, PROGRESS_FILE)   # prima i progressi: interrotta qui, si rifa' uguale
        _write_json(lines, DATA_FILE)
        return lines, _lines_key()

def _keep_copy(path, tag):
    """Copia intera e permanente (fuori dalla rotazione) prima di un cambio di formato:
       backups/repertoire-<tag>-AAAAMMGG-HHMMSS.json."""
    if not os.path.exists(path):
        return
    folder = _backup_dir(path)
    stem = os.path.splitext(os.path.basename(path))[0]
    dst = os.path.join(folder, '%s-%s-%s.json' % (stem, tag, datetime.now().strftime('%Y%m%d-%H%M%S')))
    os.makedirs(folder, exist_ok=True)
    shutil.copy2(path, dst + '.tmp')
    os.replace(dst + '.tmp', dst)

# ===== Rami dell'autore: moves[i].alts =====
# Import senza "ogni ramo e' una linea": le diramazioni del PGN non diventano linee ma restano attaccate
# alla mossa a cui fanno da alternativa, in moves[i].alts = [[SAN, SAN, ...], ...] dalla posizione PRIMA
# di moves[i]. Fino alla 1.1.5 finivano come testo nel commento ("Altra opzione: 5... Nf6 6. Nc3"):
# quel testo torna mosse alla migrazione e all'import dei PGN esportati allora. Nelle varianti nessun
# testo generato: il commento resta quello del PGN.
ALT_LABEL = 'Altra opzione:'
_ALT_ROW = re.compile(r'^\s*Altra opzione:\s*(.+?)\s*$')
_PGN_RESULTS = ('*', '1-0', '0-1', '1/2-1/2')

def _sans_from_text(text, board):
    """'5... Nf6 6. Nc3' giocate da board -> ['Nf6', 'Nc3']; None se una mossa non si gioca."""
    b = board.copy(stack=False)
    out = []
    for tok in text.split():
        tok = re.sub(r'^\d+\.+', '', tok).rstrip('!?')
        if not tok or tok.startswith('$') or tok in _PGN_RESULTS:
            continue
        try:
            mv = b.parse_san(tok)
        except ValueError:
            return None
        out.append(b.san(mv))
        b.push(mv)
    return out or None

def _split_alt_text(comment, board):
    """Commento -> (testo del PGN, rami). Una riga "Altra opzione:" che non si gioca resta testo."""
    if not comment or ALT_LABEL not in comment:
        return comment, []
    keep, alts = [], []
    for row in comment.split('\n'):
        mt = _ALT_ROW.match(row)
        sans = _sans_from_text(mt.group(1), board) if mt else None
        if sans:
            alts.append(sans)
        else:
            keep.append(row)
    if not alts:
        return comment, []
    return '\n'.join(keep).rstrip(), alts

def _add_alts(m, alts):
    have = m.get('alts') or []
    new = have + [a for a in alts if a and a not in have]
    if new:
        m['alts'] = new

# Testo dei rami dell'autore: moves[i].alt_pgn = le varianti alternative a moves[i] (annidate comprese) e il
# testo che le segue fino alla mossa dopo, copiati dal PGN cosi' come sono: "( 6. Be3 ) ( { and } 6. Be2 {...} )".
# Commenti, ordine e ripetizioni restano quelli del file, mai testo generato; la lettura li mostra in
# quell'ordine. alt_prose al posto di alt_pgn: export chessable-to-pgn, dove ogni mossa citata nel testo
# del corso diventa un ramo, quindi si legge di fila senza parentesi. moves[i].alts restano (le SAN, per
# Esplora, il ripasso e i PGN esportati).
ALT_TEXT_KEYS = ('alt_pgn', 'alt_prose')

class _PgnOrder(chess.pgn.GameBuilder):
    """python-chess attacca un commento scritto dopo una variante chiusa ("13. Qb3 (13. Qc2 ...) {Qui mi
       piace} 13... Rb8") alla mossa prima delle varianti, cioe' prima di loro: qui resta dov'e', come
       commento d'inizio della mossa che segue (o della variante che segue). In fondo a una variante va
       all'ultima mossa della variante; in fondo alla partita in node.after_variations. python-chess 1.x."""
    _closed = False

    def _pending(self):
        return self._closed and isinstance(getattr(self, 'starting_comment', None), str) and self.starting_comment

    def _flush(self):
        if self._pending():
            node = self.variation_stack[-1]
            node.comment = ' '.join(filter(None, [node.comment, self.starting_comment]))
            self.starting_comment = ''

    def begin_variation(self):
        self._closed = False
        super().begin_variation()

    def end_variation(self):
        self._flush()
        super().end_variation()
        self._closed = True

    def visit_move(self, board, move):
        super().visit_move(board, move)
        self._closed = False

    def visit_comment(self, comment):
        if self._closed and isinstance(getattr(self, 'starting_comment', None), str):
            self.starting_comment = ' '.join(filter(None, [self.starting_comment, comment]))
        else:
            super().visit_comment(comment)

    def result(self):
        if self._pending():
            try:
                self.variation_stack[-1].after_variations = self.starting_comment
                self.starting_comment = ''
            except AttributeError:
                pass
        self._flush()
        return super().result()

if hasattr(chess.pgn, '_GameBuilderFrame'):
    class _PgnOrder(chess.pgn.GameBuilder):   # noqa: F811 (stesse regole, python-chess 2.x: un frame per variante)
        _closed = False

        def begin_variation(self):
            top = self.variation_stack[-1]
            pending, self._closed = (top.starting_comments if self._closed else []), False
            super().begin_variation()
            if pending:   # testo fra due varianti: va in testa alla seconda
                top.starting_comments, self.variation_stack[-1].starting_comments = [], pending

        def end_variation(self):
            top = self.variation_stack[-1]
            if self._closed and top.starting_comments:
                top.add_comments(top.starting_comments)
                top.starting_comments = []
            super().end_variation()
            self._closed = True

        def visit_move(self, board, move):
            super().visit_move(board, move)
            self._closed = False

        def visit_comment(self, comment):
            if self._closed:
                top = self.variation_stack[-1]
                top.starting_comments = [c for c in top.starting_comments + (
                    comment if isinstance(comment, list) else [comment]) if c]
            else:
                super().visit_comment(comment)

        def result(self):
            top = self.variation_stack[-1]
            if self._closed and top.starting_comments:
                top.node.after_variations = '\n'.join(top.starting_comments)
                top.starting_comments = []
            return super().result()

def _alt_pgn(variations, after=''):
    """Le varianti (nodi python-chess) come stanno nel PGN, piu' il testo che le segue."""
    parts = ['( %s )' % v.accept(chess.pgn.StringExporter(headers=False, variations=True, comments=True,
                                                          columns=None)).strip() for v in variations]
    if after.strip():
        parts.append('{ %s }' % after.replace('}', ' ').strip())
    return ' '.join(parts)

def _clean_alt_text(m, md):
    """Testo dei rami arrivato dal client (editor): solo se i rami sono arrivati interi."""
    if md.get('alts') and md['alts'] == m.get('alts'):
        for k in ALT_TEXT_KEYS:
            if isinstance(m.get(k), str) and m[k].strip():
                md[k] = m[k][:200000]
                return

def _alts_from_comments(line):
    """Converte sul posto i rami scritti nei commenti di una linea; True se qualcosa e' cambiato."""
    moves = line.get('moves') or []
    if not any(isinstance(m, dict) and ALT_LABEL in (m.get('comment') or '') for m in moves):
        return False
    board, changed = _board_for(line), False
    for m in moves:
        if not isinstance(m, dict):
            break
        if ALT_LABEL in (m.get('comment') or ''):
            text, alts = _split_alt_text(m['comment'], board)
            if alts:
                m['comment'] = text
                _add_alts(m, alts)
                changed = True
        try:
            mv = chess.Move.from_uci(m.get('uci') or '')
        except ValueError:
            break
        if mv and board.piece_at(mv.from_square) is None:   # dati incoerenti: il resto resta com'e'
            break
        board.push(mv)
    return changed

def _clean_alts(alts, board, max_alts=50, max_plies=300):
    """Rami arrivati dal client (editor): solo SAN che si giocano da board, senza doppioni."""
    out = []
    for a in (alts if isinstance(alts, list) else [])[:max_alts]:
        b, sans = board.copy(stack=False), []
        for san in (a if isinstance(a, list) else [])[:max_plies]:
            try:
                mv = b.parse_san(san) if isinstance(san, str) else None
            except ValueError:
                mv = None
            if mv is None:
                break
            sans.append(b.san(mv))
            b.push(mv)
        if sans and sans not in out:
            out.append(sans)
    return out

def _alt_text(board, sans):
    """['Nf6', 'Nc3'] dalla posizione board -> '5... Nf6 6. Nc3' (come lo scrive python-chess)."""
    b, parts = board.copy(stack=False), []
    for j, san in enumerate(sans):
        try:
            mv = b.parse_san(san)
        except ValueError:
            break
        if b.turn == chess.WHITE:
            parts.append('%d. %s' % (b.fullmove_number, b.san(mv)))
        else:
            parts.append(('%d... %s' % (b.fullmove_number, b.san(mv))) if j == 0 else b.san(mv))
        b.push(mv)
    return ' '.join(parts)

def _export_comment(m, board):
    """Commento di una mossa nel PGN esportato. I rami tornano "Altra opzione: ..." come negli export
       fino alla 1.1.5: il file resta uguale e al re-import (anche ad albero) tornano rami, non linee."""
    c = m.get('comment') or ''
    rows = [ALT_LABEL + ' ' + t for t in (_alt_text(board, a) for a in m.get('alts') or []) if t]
    if rows:
        c = (c + "\n\n" if c else "") + "\n".join(rows)
    return c

# ===== Copie giornaliere a rotazione: backups/repertoire-AAAAMMGG.json =====
# Il .bak si sovrascrive a ogni salvataggio: dopo un errore basta un ripasso e la copia buona e' persa.
# Al primo salvataggio di ogni giorno il file com'era (= fine dell'ultimo giorno di studio) va in
# backups/; restano le ultime BACKUP_KEEP copie per file. repertoire.json e progress.json si copiano in
# coppia, prima di scrivere l'uno o l'altro: la copia di un giorno ha le linee e il loro stato di allora.
# games.json no: si riscarica dai siti.
BACKUP_KEEP = 14
BACKUP_FILES = ('repertoire.json', 'progress.json', 'personal.json')

def _backup_dir(path):
    return os.path.join(os.path.dirname(os.path.abspath(path)), 'backups')

def _backup_pair():
    _daily_backup(DATA_FILE)
    _daily_backup(PROGRESS_FILE)

def _daily_backup(path):
    name = os.path.basename(path)
    if name not in BACKUP_FILES or not os.path.exists(path):
        return
    stem = name[:-len('.json')]
    folder = _backup_dir(path)
    dst = os.path.join(folder, '%s-%s.json' % (stem, datetime.now().strftime('%Y%m%d')))
    if os.path.exists(dst):
        return
    try:
        os.makedirs(folder, exist_ok=True)
        shutil.copy2(path, dst + '.tmp')
        os.replace(dst + '.tmp', dst)
        pat = re.compile(re.escape(stem) + r'-\d{8}\.json$')
        old = sorted(f for f in os.listdir(folder) if pat.match(f))
        for f in old[:-BACKUP_KEEP]:
            os.remove(os.path.join(folder, f))
    except OSError:
        pass   # una copia mancata non deve mai bloccare il salvataggio vero

def list_backups():
    folder = _backup_dir(DATA_FILE)
    try:
        names = sorted((f for f in os.listdir(folder) if re.match(r'(repertoire|progress|personal)-\d{8}\.json$', f)), reverse=True)
    except OSError:
        names = []
    return folder, names

def load_personal():
    p = load_data(PERSONAL_FILE)
    for k in ('endgames', 'notes'):
        p.setdefault(k, {})
    return p

GAME_KEYS = ('games', 'accounts', 'opponents')   # stanno in games.json (fino alla 1.1.5 in personal.json)

def save_personal(p):
    if os.path.exists(GAMES_FILE):   # una richiesta partita prima della migrazione non le rimette qui
        p = {k: v for k, v in p.items() if k not in GAME_KEYS}
    save_data(p, PERSONAL_FILE)

# ===== Partite scaricate e avversari: games.json =====
# Sono la parte grossa (migliaia di partite): in un file loro, personal.json resta piccolo e una nota o un
# finale non riscrivono tutte le partite. Le scrivono anche i download in background: sempre sotto _games_lock.
_games_lock = threading.RLock()

def load_games():
    with _games_lock:
        if not os.path.exists(GAMES_FILE) and not os.path.exists(GAMES_FILE + '.bak'):
            p = load_data(PERSONAL_FILE)
            moved = {k: p[k] for k in GAME_KEYS if p.get(k)}
            if moved:   # migrazione: personal.json.bak resta la copia completa di prima
                save_data(moved, GAMES_FILE)
                save_data({k: v for k, v in p.items() if k not in GAME_KEYS}, PERSONAL_FILE)
        g = load_data(GAMES_FILE)
    for k in GAME_KEYS:
        g.setdefault(k, {})
    return g

def save_games(g):
    with _games_lock:
        save_data(g, GAMES_FILE)

def _file_sig(path):
    """Firma di un file per le cache (percorso, mtime, dimensione): cambia a ogni salvataggio."""
    try:
        st = os.stat(path)
        return (path, st.st_mtime_ns, st.st_size)
    except OSError:
        return (path, None, None)

# ===== Gruppi di corsi: percorsi annidati "Attivi/Siciliana", in personal.json =====
# Un gruppo e' una RACCOLTA da studiare a parte: corsi interi e singoli capitoli, anche di corsi
# diversi (es. il repertorio di adesso). Non sposta niente: un capitolo resta nel suo corso e puo'
# stare in piu' gruppi.
# groups = {'paths': [tutti i gruppi, anche vuoti], 'courses': {corso: [percorsi]},
#           'chapters': {corso: {capitolo: [percorsi]}}}
def _norm_group(path):
    return '/'.join(s.strip() for s in str(path or '').split('/') if s.strip())

def _in_group(g, group):   # g dentro group (sottogruppi compresi)
    return g == group or g.startswith(group + '/')

def _glist(x):   # lista di gruppi pulita; una stringa sola = formato della prima versione
    return sorted(set(g for g in (_norm_group(y) for y in ([x] if isinstance(x, str) else x or [])) if g))

def load_groups(p=None):
    g = (p or load_personal()).get('groups') or {}
    return {'paths': list(g.get('paths') or []),
            'courses': {c: _glist(x) for c, x in (g.get('courses') or {}).items()},
            'chapters': {c: {ch: _glist(x) for ch, x in m.items()} for c, m in (g.get('chapters') or {}).items()}}

def save_groups(p, gr):
    courses = {c: _glist(x) for c, x in gr['courses'].items()}
    courses = {c: x for c, x in courses.items() if x}
    chapters = {c: {ch: _glist(x) for ch, x in m.items()} for c, m in gr['chapters'].items()}
    chapters = {c: {ch: x for ch, x in m.items() if x} for c, m in chapters.items()}
    chapters = {c: m for c, m in chapters.items() if m}
    paths = set(gr['paths']) | {g for x in courses.values() for g in x} | {g for m in chapters.values() for x in m.values() for g in x}
    for x in list(paths):   # ogni gruppo porta con se' i suoi antenati: "A/B" senza "A" non si mostra
        parts = x.split('/')
        paths.update('/'.join(parts[:i]) for i in range(1, len(parts)))
    paths.discard('')
    p['groups'] = {'paths': sorted(paths), 'courses': courses, 'chapters': chapters}
    save_personal(p)

def course_scope(course=None, group=None):
    """Cosa filtrare: un corso, un gruppo coi sottogruppi, o tutto (None). Per un gruppo:
       (corsi dentro, capitoli (corso, capitolo) dentro). Hashable: fa da chiave della cache
       dell'albero, e cambia da sola quando cambiano i gruppi."""
    if course:
        return (frozenset([course]), frozenset())
    group = _norm_group(group)
    if not group:
        return None
    gr = load_groups()
    inside = lambda x: any(_in_group(g, group) for g in x)
    return (frozenset(c for c, x in gr['courses'].items() if inside(x)),
            frozenset((c, ch) for c, m in gr['chapters'].items() for ch, x in m.items() if inside(x)))

def in_scope(v, scope):
    if scope is None:
        return True
    courses, chapters = scope
    course = v.get('course') or 'Varie'
    return course in courses or (course, v.get('chapter') or 'Generale') in chapters

def derive_chapter(title):
    # Deduce un sottocapitolo dal titolo grezzo del PGN (Chessable-style)
    t = title or ""
    t = re.sub(r'\s*#\d+\s*$', '', t)          # rimuove numerazione finale "#4"
    if ' vs ' in t:
        t = t.split(' vs ')[0]                  # "A vs B" -> "A"
    t = t.replace('-----', '-')
    t = re.sub(r'\s+', ' ', t).strip(' -')
    return t if t else 'Generale'

HEADER_KEYS = ('Event', 'Site', 'White', 'Black')

def pick_header_roles(headers_list):
    """Decide QUALE header porta il nome della variante e quale il capitolo.

    I PGN dei corsi non sono coerenti: in alcuni la linea sta in Event, in altri (export
    Chessable) Event e' il CORSO ripetuto identico, il capitolo sta in White e la linea in
    Black; certi tool (ChessBase/SCID) svuotano Event/Site a "?" e troncano i valori a ~30
    caratteri, per cui i titoli distinti crollano. Niente soglie assolute, quindi: si
    confrontano gli header FRA LORO su tre segnali misurati sul file intero.

      distinti -> il titolo cambia quasi a ogni partita, il capitolo raggruppa
      contiguita' -> le partite di un capitolo sono consecutive nel file (runs ~= distinti);
                     i nomi dei giocatori di un database di partite sono invece sparsi
      copertura -> un header buono e' valorizzato quasi ovunque ('' e '?' non contano)

    Sotto le 3 partite le statistiche non dicono nulla: si resta su Event.
    """
    n = len(headers_list)
    if n < 3:
        return 'Event', None

    stats = {}
    for k in HEADER_KEYS:
        vals = [(h.get(k) or '').strip() for h in headers_list]
        usable = [v for v in vals if v and v != '?']
        runs = sum(1 for i, v in enumerate(vals) if i == 0 or v != vals[i - 1])
        stats[k] = (len(set(usable)), runs, len(usable))

    title_key = max(HEADER_KEYS, key=lambda k: stats[k][0])
    if stats[title_key][0] < 2:
        return None, None          # tutti gli header costanti: titolo dedotto dalle mosse

    # Database di partite (White/Black = giocatori): anche l'ALTRO dei due e' quasi unico,
    # cosa che un capitolo non e' mai. Nessuno dei due e' il nome di una linea: meglio il
    # fallback "Tizio vs Caio". Il capitolo, se ripetuto, sta in blocchi contigui.
    if title_key in ('White', 'Black'):
        d_o, runs_o, _ = stats['Black' if title_key == 'White' else 'White']
        if d_o >= n * 0.9 or (d_o > n * 0.3 and runs_o > d_o * 1.2):
            title_key = None

    d_title = stats[title_key][0] if title_key else n

    def raggruppa(k):
        d, runs, cov = stats[k]
        return (k != title_key
                and 1 < d < d_title      # piu' di un gruppo, ma piu' grosso del titolo
                and d * 2 <= n           # in media >= 2 partite per capitolo: niente frammentazione
                and runs <= d * 1.5      # blocchi contigui, non valori sparsi per il file
                and cov >= n * 0.5)      # valorizzato su almeno meta' delle partite

    # Fra i candidati validi si prende il piu' fine: e' il capitolo, non la sezione che lo contiene.
    chapter_key = max((k for k in HEADER_KEYS if raggruppa(k)), key=lambda k: stats[k][0], default=None)
    return title_key, chapter_key

def default_stats():
    return {'reviews': 0, 'correct': 0, 'lapses': 0, 'last_quality': None, 'history': []}

def mai_studiata(v):
    """Vera solo se la variante non e' MAI stata ripassata. srs.rep == 0 da solo non basta: fino alla
       1.1.5 un lapse lo riazzerava (SM-2), ma una variante gia' studiata non torna 'da imparare'. rep > 0 senza
       ripassi registrati = dati di prima delle statistiche: e' studiata (come la vede il client)."""
    return not ((v.get('stats') or {}).get('reviews') or (v.get('srs') or {}).get('rep'))

# Calibrazione SRS per un repertorio di aperture (non flashcard di vocaboli):
#  - LEARN_STEPS: i primi ripassi corretti sono ravvicinati, in giorni (frazionari ammessi).
#    Il primo e' a ore, non l'indomani: una linea vista una volta sola va rivista PRIMA di
#    dormirci sopra, e' li' che si consolida (Chessable fa lo stesso).
#  - MAX_INTERVAL: tetto a ~6 mesi. Senza tetto SM-2 arriva a 1 anno dopo 6 ripassi e continua a
#    crescere (2-3 anni): una linea del repertorio va rivista almeno un paio di volte l'anno,
#    anche se la ricordi bene.
#  - Errore grave (qualita' < 3): l'intervallo si accorcia (x LAPSE_FACTOR, minimo 1 giorno) invece
#    di ripartire da zero. Una linea a 180 giorni sbagliata una volta torna fra 54, non fra 6 ore,
#    1, 3 e 7 giorni (quattro ripassi in piu'); il ripasso degli errori a fine linea fa gia' da
#    riapprendimento immediato. Se l'intervallo accorciato e' sotto l'ultimo passo breve, la linea
#    riprende dai passi brevi da li' (es. 7 g -> 2 g -> 3 g -> 7 g).
#  - Facilita' (ease): scende poco (-0.2 errore grave, -0.15 a fatica) e RISALE: +0.1 con Facile e,
#    sotto 2.5, +0.05 con Ricordata. Con SM-2 puro due errori la portavano al minimo 1.3 e ci restava
#    per sempre (intervalli x1.3 a vita); qui recupera dopo qualche ripasso giusto.
# Linea sempre corretta: 6h -> 1g -> 3g -> 7g -> 18g -> 45g -> 112g -> 180g (tetto).
LEARN_STEPS = [0.25, 1, 3, 7]
MAX_INTERVAL = 180
LAPSE_FACTOR = 0.3
EASE_START, EASE_MIN = 2.5, 1.3

def update_srs(srs, quality):
    rep, interval, ease = srs.get('rep', 0), srs.get('interval', 0), srs.get('ease', EASE_START)
    try:
        interval, ease = float(interval or 0), float(ease or EASE_START)
    except (TypeError, ValueError):
        interval, ease = 0.0, EASE_START
    rep = rep if isinstance(rep, int) and not isinstance(rep, bool) and rep > 0 else 0

    if quality < 3:
        interval = max(1, int(round(interval * LAPSE_FACTOR)))
        if interval < LEARN_STEPS[-1]:
            # riprende dai passi brevi: il prossimo e' il primo piu' lungo di quello attuale
            rep = next(i for i, d in enumerate(LEARN_STEPS) if d > interval)
        else:
            rep = max(rep, len(LEARN_STEPS))   # resta "consolidata": il prossimo e' intervallo x facilita'
        ease -= 0.2
    else:
        interval = LEARN_STEPS[rep] if rep < len(LEARN_STEPS) else int(round(interval * ease))
        interval = min(interval, MAX_INTERVAL)
        rep += 1
        if quality == 3:
            ease -= 0.15
        elif quality == 4:
            if ease < EASE_START:
                ease = min(EASE_START, ease + 0.05)   # recupero lento verso il valore di partenza
        else:
            ease += 0.1

    ease = round(max(EASE_MIN, ease), 4)
    next_review = (datetime.now() + timedelta(days=interval)).isoformat()
    return {'rep': rep, 'interval': interval, 'ease': ease, 'next_review': next_review}

def quality_from_errors(errors, moves):
    """Valutazione automatica di un ripasso dagli errori, in proporzione alle TUE mosse interrogate:
       un errore su 25 mosse non vale come uno su 5.
         0 errori                      -> 5 Facile
         1 errore, fino al 10%         -> 4 Ricordata   (1 su 10 o piu')
         1 errore, altrimenti          -> 3 A fatica    (un errore solo non e' mai "dimenticata")
         2+ errori, fino al 25%        -> 3 A fatica    (es. 2 su 8, 3 su 12)
         2+ errori, oltre il 25%       -> 1 Dimenticata"""
    errors = max(0, int(errors))
    moves = max(1, int(moves), errors)
    if errors == 0:
        return 5
    rate = errors / moves
    if errors == 1:
        return 4 if rate <= 0.1 else 3
    return 3 if rate <= 0.25 else 1

# Scadenze a giornata (come Anki): "da ripassare oggi" = tutto cio' che scade entro la fine della
# giornata di studio, che finisce alle 4 del mattino (chi studia dopo mezzanotte e' ancora in "oggi").
# Prima contava l'ora esatta: la mattina mancavano le linee che scadono alle 20, che arrivavano a
# gocce durante il giorno. I passi sotto il giorno (le 6 ore dopo la prima volta) restano all'ora
# esatta: una linea appena imparata non torna subito nella lista di oggi.
DAY_START_HOUR = 4

def day_end(now=None):
    """Fine della giornata di studio in corso (le prossime 4 del mattino)."""
    now = now or datetime.now()
    end = now.replace(hour=DAY_START_HOUR, minute=0, second=0, microsecond=0)
    return end if end > now else end + timedelta(days=1)

def study_day(dt):
    """Giornata di studio di un istante: fra mezzanotte e le 4 conta ancora il giorno prima."""
    return (dt - timedelta(hours=DAY_START_HOUR)).date()

def _srs_due(srs):
    try:
        nr = datetime.fromisoformat(srs['next_review'])
    except (KeyError, TypeError, ValueError):
        return None, 0
    iv = srs.get('interval')
    return nr, (iv if isinstance(iv, (int, float)) and not isinstance(iv, bool) else 0)

def is_due(srs, now=None, end=None):
    """Da ripassare oggi: scaduta adesso, oppure a giorni e in scadenza entro la fine della giornata."""
    now = now or datetime.now()
    nr, iv = _srs_due(srs)
    if nr is None:
        return False
    return nr <= now or (iv >= 1 and nr < (end or day_end(now)))

def overdue(srs, now=None):
    """Quanto e' in ritardo una linea, in proporzione al suo intervallo: 3 giorni di ritardo pesano
       di piu' su una linea a 2 giorni che su una a 100. Valori alti = da ripassare prima."""
    now = now or datetime.now()
    nr, iv = _srs_due(srs)
    if nr is None:
        return 0.0
    return (now - nr).total_seconds() / 86400 / max(iv, 1)

@app.route('/')
def index():
    # local: dal computer (non dal telefono) compaiono anche cartella dei dati e "chiudi l'app"
    return render_template('index.html', local=request.remote_addr in LOCAL_ADDRS, version=__version__, lang=current_lang())

@app.route('/api/import', methods=['POST'])
@locked
def import_pgn():
    req = request.get_json(silent=True) or {}
    pgn_text = req.get('pgn')
    if not isinstance(pgn_text, str) or not pgn_text.strip():
        return jsonify({"success": False, "error": tr("PGN mancante o non valido.")}), 400
    # tree: ogni ramo del PGN = una linea (default: solo la principale)
    # update: "aggiorna il corso" (nuova versione dello stesso corso), con dry_run per l'anteprima
    out = _import_pgn_text(pgn_text, req.get('course', 'Varie'), req.get('perspective', 'white'),
                           bool(req.get('tree')), update=bool(req.get('update')), dry_run=bool(req.get('dry_run')))
    res = {"success": True, "imported": out['imported'], "skipped": out['skipped'], "already": out['already'],
           "elsewhere": out['elsewhere']}
    if req.get('update'):
        res.update({k: out[k] for k in ('removed', 'removed_titles', 'annotated', 'courses', 'trash', 'dry_run')})
    return jsonify(res)

def _import_pgn_text(pgn_text, course_name, perspective, tree, course_override=None, update=False, dry_run=False):
    """Importa un PGN (piu' game) nel repertorio. course_override (studi Lichess importati dall'app)
       vince anche sugli header. -> {imported, skipped, courses: corsi toccati}.
       update: il PGN e' una versione nuova dei corsi che tocca. Le linee uguali restano (cadenza e
       statistiche comprese; commenti e rami dell'autore si aggiornano, titolo e capitolo restano i tuoi),
       quelle nuove si aggiungono, quelle che nel PGN non ci sono piu' vanno nel cestino (si ripristinano).
       dry_run: conta soltanto, non salva niente (anteprima delle differenze)."""
    pgn_io = io.StringIO(pgn_text)
    data = load_data()
    courses = []

    # Passata sui soli header (read_headers salta il parsing delle mosse) per capire dove
    # stanno nome-variante e capitolo in QUESTO file, poi si riavvolge e si importa.
    all_headers = []
    while True:
        h = chess.pgn.read_headers(pgn_io)
        if h is None: break
        all_headers.append(h)
    title_key, chapter_key = pick_header_roles(all_headers)
    pgn_io.seek(0)

    count = 0
    imported = 0
    skipped = 0
    added = set()        # id creati da questo import (un ramo ripetuto nel file non e' un doppione)
    elsewhere = {}       # corso -> linee che c'erano gia' in un ALTRO corso: restano li', qui mancano
    already = 0          # linee che c'erano gia' nello stesso corso (reimport): nessun buco
    seen = set()         # update: linee del PGN gia' presenti nel corso (restano)
    annotated = 0        # update: linee uguali con commenti/rami dell'autore cambiati
    while True:
        try:
            game = chess.pgn.read_game(pgn_io, **({} if tree else {'Visitor': _PgnOrder}))
        except Exception:   # mosse scritte male in un modo che python-chess non regge: si salta, il resto entra
            skipped += 1
            continue
        if game is None: break

        count += 1
        title = (game.headers.get(title_key) or '').strip() if title_key else ''
        if not title or title == "?":
            white = game.headers.get("White", "")
            black = game.headers.get("Black", "")
            title = f"{white} vs {black}" if white or black else f"{tr('Linea')} {count}"

        # Header non-standard dei nostri export PGN: restore fedele di corso/capitolo/colore
        hdr_course = game.headers.get("Course")
        hdr_chapter = game.headers.get("Chapter")
        hdr_persp = game.headers.get("Perspective")
        # Studi Lichess: StudyName = corso, ChapterName = capitolo e titolo (le linee = i suoi rami)
        lc_chapter = (game.headers.get("ChapterName") or '').strip()
        if lc_chapter:
            title = lc_chapter
            hdr_course = hdr_course or (game.headers.get("StudyName") or '').strip() or None
            hdr_chapter = hdr_chapter or lc_chapter
        if course_override:
            hdr_course = course_override

        # Capitolo: header nostro > header che raggruppa in questo file (es. Black nei PGN
        # Chessable) > deduzione dal titolo.
        chapter = (hdr_chapter or '').strip()
        if not chapter and chapter_key:
            chapter = (game.headers.get(chapter_key) or '').strip()
        if not chapter or chapter == '?':
            chapter = derive_chapter(title)

        # Posizione di partenza: se il PGN ha un FEN (tattica/strategia) la salva
        start_fen = None
        if game.headers.get("SetUp") == "1" or "FEN" in game.headers:
            start_fen = game.headers.get("FEN")

        # Colore: header Perspective (nostri export) > 'auto' (dal FEN) > scelta utente
        var_perspective = perspective
        if hdr_persp in ('white', 'black'):
            var_perspective = hdr_persp
        elif perspective == 'auto':
            if game.headers.get("Orientation") in ('white', 'black'):   # scacchiera del capitolo Lichess
                var_perspective = game.headers["Orientation"]
            elif start_fen:
                var_perspective = 'white' if start_fen.split(' ')[1] == 'w' else 'black'
            else:
                var_perspective = 'white'

        # Linea principale (diramazioni ripiegate a testo) oppure, con tree, una linea per ramo.
        # I game con mosse illegali si saltano.
        try:
            lines = _tree_lines(game) if tree else [(_main_line(game), None)]
        except Exception:
            skipped += 1
            continue
        # Testo prima della prima mossa (presentazioni, partite modello): non ha una mossa sua, va in
        # testa al commento della prima. Le sole frecce/comandi [%...] di quel punto restano fuori.
        intro = re.sub(r'\[%[^\]]*\]', '', _node_comment(game)).strip()
        for moves_data, _ in lines if intro else ():
            if moves_data:
                moves_data[0]['comment'] = '\n\n'.join(filter(None, [intro, moves_data[0]['comment']]))

        for moves_data, branch in lines:
            if not moves_data:
                continue
            moves_str = (start_fen or "") + "".join([m["uci"] for m in moves_data])
            moves_hash = hashlib.md5(moves_str.encode()).hexdigest()[:10]
            var_id = f"var_{moves_hash}"

            if (hdr_course or course_name) not in courses:
                courses.append(hdr_course or course_name)
            # L'id non contiene il corso: una linea gia' presente in un altro corso non si duplica
            # (scheda e cadenza sono una sola). Si conta e si dice, invece di saltarla in silenzio.
            if var_id in data and var_id not in added:
                where = data[var_id].get('course') or 'Varie'
                if where != (hdr_course or course_name):
                    elsewhere[where] = elsewhere.get(where, 0) + 1
                else:
                    already += 1
                    if update and var_id not in seen:
                        seen.add(var_id)
                        if _annotations(data[var_id].get('moves')) != _annotations(moves_data):
                            annotated += 1
                            data[var_id] = dict(data[var_id], moves=moves_data)   # stesse mosse: si sostituisce, mai sul posto
            elif var_id not in data:
                added.add(var_id)
                data[var_id] = {
                    "course": hdr_course or course_name,
                    "chapter": chapter,
                    "title": title + (" · " + branch if branch else ""),
                    "moves": moves_data,
                    "perspective": var_perspective,
                    "startFen": start_fen,
                    "stats": default_stats(),
                    "srs": {'rep': 0, 'interval': 0, 'ease': 2.5, 'next_review': datetime.now().isoformat()}
                }
                imported += 1

    removed, trash = {}, None
    if update:
        targets = set(courses)
        removed = {vid: v for vid, v in data.items()
                   if (v.get('course') or 'Varie') in targets and vid not in seen and vid not in added}
        if removed and not dry_run:
            for vid in removed:
                data.pop(vid)
            label = ', '.join(sorted(targets))
            trash = _to_trash('update', label, sorted(targets)[0] if len(targets) == 1 else label, removed)
    if not dry_run and (imported or annotated or removed):
        save_data(data)
    out = {'imported': imported, 'skipped': skipped, 'already': already, 'courses': courses,
           'elsewhere': [{'course': c, 'count': n} for c, n in sorted(elsewhere.items(), key=lambda x: -x[1])]}
    if update:
        out.update({'removed': len(removed), 'annotated': annotated, 'trash': trash, 'dry_run': dry_run,
                    'removed_titles': sorted(v.get('title') or '' for v in removed.values())[:12]})
    return out

def _annotations(moves):
    """Commenti e rami dell'autore di una linea, per capire se una versione nuova li ha cambiati."""
    return [(m.get('comment') or '', m.get('alts') or [], m.get('alt_pgn'), m.get('alt_prose'))
            for m in (moves or [])]

def _node_comment(node):
    """Commento dopo la mossa, compatibile python-chess 1.x (node.comment: str) e 2.x (node.comments: list)."""
    c = getattr(node, 'comments', None)
    if isinstance(c, list):
        return "\n".join(x for x in c if x)
    return getattr(node, 'comment', '') or ''

def _node_starting_comment(node):
    """Commento prima della mossa (inizio ramo). In 2.x esiste solo sui ChildNode, come lista."""
    c = getattr(node, 'starting_comments', None)
    if isinstance(c, list):
        return "\n".join(x for x in c if x)
    return getattr(node, 'starting_comment', '') or ''

def _set_node_comment(node, text):
    if isinstance(getattr(node, 'comments', None), list):
        node.comments = [text] if text else []
    else:
        node.comment = text

def _main_line(game):
    """Solo la linea principale (variations[0]), come servono i corsi in cui i rami sono idee dell'autore,
       non linee: ogni diramazione resta attaccata alla mossa a cui fa da alternativa, in moves[i].alts
       (le SAN) e moves[i].alt_pgn (il testo del PGN). I commenti restano quelli del PGN."""
    moves_data = []
    node, board = game, game.board()
    text_key = ALT_TEXT_KEYS[(game.headers.get('Source') or '').startswith('chessable-to-pgn')]
    while node.variations:
        main_node = node.variations[0]
        comment, alts = _split_alt_text(_node_comment(main_node), board)   # PGN esportati fino alla 1.1.5
        m = {"uci": main_node.move.uci(), "san": board.san(main_node.move), "comment": comment}
        branches = []
        for alt in node.variations[1:]:
            _collect_branches(alt, board, [], branches)
        _add_alts(m, branches + alts)
        after = (_node_starting_comment(main_node.variations[0]) if main_node.variations
                 else getattr(main_node, 'after_variations', ''))
        if len(node.variations) > 1:
            m[text_key] = _alt_pgn(node.variations[1:], after)
        elif after:   # testo dopo varianti finite nel commento: resta in fondo al commento
            m['comment'] = '\n'.join(filter(None, [comment, after]))
        moves_data.append(m)
        board.push(main_node.move)
        node = main_node
    return moves_data

# Rami dentro un ramo ("(20...Qf8 21.Be3 (21.b4 ...) 21...Bxe3)"): anche loro in moves[i].alts, con
# tutte le SAN dalla posizione di moves[i] (prefisso del ramo che li contiene + le loro).
def _collect_branches(start, board, prefix, out):
    """Il ramo che parte da start (board = posizione prima di start, prefix = le SAN fin li') e i rami
       annidati, in ordine di PGN: out += [sans]."""
    b, sans = board.copy(stack=False), list(prefix)
    nested, node = [], start
    while node is not None:
        sans.append(b.san(node.move))
        b.push(node.move)
        if len(node.variations) > 1:
            nested.append((b.copy(stack=False), list(sans), node.variations[1:]))
        node = node.variations[0] if node.variations else None
    out.append(sans)
    for nb, pre, alts in nested:
        for alt in alts:
            _collect_branches(alt, nb, pre, out)

def _tree_lines(game):
    """Import ad albero (repertori propri: ChessBase/SCID/studi con rami): ogni foglia del PGN e' una
       linea dalla radice alla foglia, coi commenti di ogni mossa. Ritorna [(mosse, etichetta)]:
       etichetta = le mosse in cui la linea lascia la principale ("8...Qb6 10.Rb1"), None per la
       principale."""
    leaves = []
    stack = [(game, [], ())]
    while stack:
        node, path, branch = stack.pop()
        if not node.variations:
            if path:
                leaves.append((path, branch))
            continue
        for i in range(len(node.variations) - 1, -1, -1):   # al contrario: la principale esce per prima
            child = node.variations[i]
            stack.append((child, path + [child], branch + (child,) if i else branch))
    lines = []
    for path, branch in leaves:
        board = game.board()
        marks = set(map(id, branch))
        moves, labels = [], []
        for n in path:
            san = board.san(n.move)
            if id(n) in marks:
                labels.append("%d%s%s" % (board.fullmove_number, '.' if board.turn else '...', san))
            # il commento prima di un ramo ("( {perche'} 8...Qb6") spiega proprio quel ramo
            comment = "\n".join(c for c in (_node_starting_comment(n), _node_comment(n)) if c)
            comment, alts = _split_alt_text(comment, board)   # export ad albero fino alla 1.1.5
            m = {"uci": n.move.uci(), "san": san, "comment": comment}
            _add_alts(m, alts)
            moves.append(m)
            board.push(n.move)
        lines.append((moves, " ".join(labels) or None))
    return lines

@app.route('/api/due', methods=['GET'])
def get_due():
    # Sola lettura: linee dalla cache, stato da progress.json. I campi mancanti dei dati vecchi
    # (capitolo, srs, statistiche) li aggiungono la migrazione e _merge, senza scrivere niente qui.
    data = _merge(lines_view(), progress_view())
    now = datetime.now()
    end = day_end(now)

    # Elenco LEGGERO: senza mosse e commenti (il 95% dei byte), che arrivano da /api/variation
    # solo quando una variante si apre. learn/review sono id, non copie: prima la risposta pesava
    # ~80 MB e si riscaricava dopo ogni variante.
    learn = []
    review = []
    repertoire = []

    for vid, vdata in data.items():
        light = {k: v for k, v in vdata.items() if k != 'moves'}
        light['id'] = vid
        if isinstance(light.get('stats'), dict) and 'pos' in light['stats']:   # mappa dei punti deboli: resta sul server
            light['stats'] = {k: x for k, x in light['stats'].items() if k != 'pos'}
        repertoire.append(light)

        # "Mai studiata" != "sbagliata di recente": quando sbagli troppo SM-2 azzera rep, ma la
        # variante resta imparata. Deve tornare in Ripassa (scade subito), non in Impara.
        if mai_studiata(vdata):
            learn.append(vid)
        elif not vdata.get('paused') and is_due(vdata['srs'], now, end):
            review.append(vid)

    # Le piu' in ritardo (rispetto al loro intervallo) per prime: se non finisci la lista, restano
    # indietro quelle che possono aspettare. (Il client riordina allo stesso modo, per blocchi.)
    review.sort(key=lambda vid: -overdue(data[vid]['srs'], now))
    return jsonify({"learn": learn, "review": review, "repertoire": repertoire, "groups": load_groups()})

@app.route('/api/groups', methods=['POST'])
@locked
def api_groups():
    """action: create (path) | set (course, groups: gruppi del corso intero, [chapters: {capitolo: gruppi}
       che sostituisce quelli del corso] | [chapter]: i gruppi di quel solo capitolo) |
       rename (old, new) | delete (path: il gruppo si scioglie, cio' che conteneva sale di un livello)."""
    req = request.get_json(silent=True) or {}
    action = req.get('action')
    p = load_personal()
    gr = load_groups(p)
    if action == 'create':
        path = _norm_group(req.get('path'))
        if not path:
            return jsonify({"success": False, "error": tr("Nome non valido")}), 400
        gr['paths'].append(path)
    elif action == 'set':
        course = req.get('course')
        groups, chapters = req.get('groups'), req.get('chapters')
        if not isinstance(course, str) or not course or not isinstance(groups, list) \
                or not isinstance(chapters, (dict, type(None))):
            return jsonify({"success": False, "error": tr("Corso mancante.")}), 400
        groups = _glist(x for x in groups if isinstance(x, str))
        if req.get('chapter'):
            gr['chapters'].setdefault(course, {})[str(req['chapter'])] = groups
        else:
            gr['courses'][course] = groups
            if chapters is not None:   # tutto il corso in un colpo: es. 80 capitoli in un gruppo e 20 in un altro
                gr['chapters'][course] = {str(ch): _glist(y for y in x if isinstance(y, str))
                                          for ch, x in chapters.items() if isinstance(x, list)}
    elif action in ('rename', 'delete'):
        old = _norm_group(req.get('old') if action == 'rename' else req.get('path'))
        new = _norm_group(req.get('new')) if action == 'rename' else old.rpartition('/')[0]
        if not old or (action == 'rename' and (not new or _in_group(new, old))):
            return jsonify({"success": False, "error": tr("Nome non valido")}), 400
        def move(g):   # sciolto: new = genitore, quindi corsi e sottogruppi salgono di un livello
            if g == old:
                return new
            return _norm_group(new + g[len(old):]) if g.startswith(old + '/') else g
        gr['paths'] = [move(x) for x in gr['paths'] if not (action == 'delete' and x == old)]
        gr['courses'] = {c: [move(g) for g in x] for c, x in gr['courses'].items()}
        gr['chapters'] = {c: {ch: [move(g) for g in x] for ch, x in m.items()} for c, m in gr['chapters'].items()}
    else:
        return jsonify({"success": False, "error": "action?"}), 400
    save_groups(p, gr)
    return jsonify({"success": True, "groups": load_groups(p)})

@app.route('/api/variation', methods=['GET'])
def get_variation():
    """Mosse e commenti di UNA variante (caricati quando la apri)."""
    vid = request.args.get('id')
    v = lines_view().get(vid)
    if not isinstance(v, dict):
        return jsonify({"error": tr("Variante non trovata.")}), 404
    return jsonify({"id": vid, "moves": v.get('moves') or [], "startFen": v.get('startFen')})

@app.route('/api/review', methods=['POST'])
@locked
def review():
    req = request.get_json(silent=True) or {}
    vid = req.get('id')
    quality = _review_quality(req)
    if not isinstance(vid, str) or quality is None:
        return jsonify({"success": False, "error": tr("Dati di valutazione non validi.")}), 400
    if vid not in lines_view():
        return jsonify({"success": False, "error": tr("Variante non trovata (eliminata?).")}), 404

    # Solo progress.json: le mosse non cambiano e repertoire.json (il file grosso) resta com'e'
    prog = load_progress()
    prog[vid] = e = _entry(prog, vid)
    apply_review(e, quality)
    # Mappa dei punti deboli: quali TUE mosse hai sbagliato (missed = indici delle mosse, from = prima mossa
    # interrogata: con "salta l'inizio" le prime non si chiedono). Solo nei ripassi, non quando impari.
    missed = req.get('missed')
    if isinstance(missed, list):
        start = _int_field(req.get('from')) or 0
        miss = set(x for x in missed if _int_field(x) is not None)
        line = lines_view()[vid]
        record_positions(e, line, [(i, i in miss) for i in user_plies(line, start)])
    save_progress(prog)

    # Il client aggiorna la variante sul posto invece di riscaricare tutto l'elenco
    return jsonify({"success": True, "quality": quality, "srs": e['srs'], "stats": e['stats']})

def _int_field(x):
    return x if isinstance(x, int) and not isinstance(x, bool) else None

def _review_quality(req):
    """Valutazione di un ripasso: {quality: 0-5} oppure {errors, moves} (errori e mosse tue
       interrogate: la qualita' la calcola quality_from_errors). None se i dati non vanno."""
    q = _int_field(req.get('quality'))
    if q is not None:
        return q if 0 <= q <= 5 else None
    errors, moves = _int_field(req.get('errors')), _int_field(req.get('moves'))
    if errors is None or moves is None or errors < 0 or moves < 0:
        return None
    return quality_from_errors(errors, moves)

HARD_RECENT = 10   # "piu' difficili": conta gli ultimi 10 ripassi, non tutta la storia

def _hardness(st):
    """Quanto e' difficile una linea ADESSO: errori sugli ultimi ripassi (q < 3), non errori totali,
       che premiavano le linee vecchie (10 errori in 200 ripassi battevano 3 su 4). Il punteggio
       errori / (ripassi + 2) smussa i pochi dati: 1 errore su 1 non batte 4 su 6. Senza cronologia
       (dati vecchi) si usano i totali. None se di recente non ci sono errori."""
    hist = [h for h in (st.get('history') or []) if isinstance(h, dict) and isinstance(h.get('q'), (int, float))]
    if hist:
        recent = hist[-HARD_RECENT:]
        n, errors = len(recent), sum(1 for h in recent if h['q'] < 3)
    else:
        n, errors = st.get('reviews', 0) or 0, st.get('lapses', 0) or 0
    if not errors or not n:
        return None
    return {'errors': errors, 'reviews': n, 'rate': round(100 * errors / n),
            'score': round(errors / (n + 2), 4), 'lapses': st.get('lapses', 0), 'reviews_total': st.get('reviews', 0)}

def apply_review(v, quality):
    """Una valutazione (0-5) su una scheda (variante o finale): cadenza SM-2 + statistiche."""
    v['srs'] = update_srs(v.get('srs') or {}, quality)
    st = v.get('stats') or default_stats()
    st['reviews'] = st.get('reviews', 0) + 1
    if quality >= 3:
        st['correct'] = st.get('correct', 0) + 1
    else:
        st['lapses'] = st.get('lapses', 0) + 1
    st['last_quality'] = quality
    hist = st.get('history') or []
    hist.append({'date': datetime.now().isoformat(), 'q': quality})
    st['history'] = hist[-20:]   # mantiene le ultime 20 valutazioni
    v['stats'] = st

# ===== Mappa dei punti deboli: errori per POSIZIONE, non solo per linea =====
# In progress.json, per ogni linea: stats.pos = {"indice della mossa": [uci, "01001"]}, gli ultimi POS_KEEP esiti
# della TUA mossa a quell'indice (1 = sbagliata o chiesto il suggerimento). Niente nelle varianti. La mossa (uci)
# fa da controllo: se modifichi la linea e a quell'indice c'e' un'altra mossa, la storia vecchia non vale piu'.
# Le linee che passano dalla stessa posizione (anche per trasposizione) si sommano: una posizione condivisa da
# 20 linee e sbagliata spesso pesa piu' di una linea sbagliata una volta.
POS_KEEP = 8

def user_plies(v, start=0):
    """Indici delle mosse dell'UTENTE nella linea (dal tratto della posizione di partenza), da start in poi.
       La mossa nulla (--) non si chiede."""
    moves = v.get('moves') or []
    white_first = True
    if v.get('startFen'):
        try:
            white_first = chess.Board(v['startFen']).turn == chess.WHITE
        except ValueError:
            pass
    own_white = (v.get('perspective') or 'white') == 'white'
    return [i for i in range(max(0, start), len(moves))
            if (i % 2 == 0) == (white_first == own_white) and (moves[i].get('uci') or '0000') != '0000']

def record_positions(e, line, outcomes):
    """outcomes = [(indice, sbagliata)]: aggiunge gli esiti a stats.pos della scheda e (copia modificabile)."""
    st = e['stats']
    pos = dict(st['pos']) if isinstance(st.get('pos'), dict) else {}
    moves = line.get('moves') or []
    for i, miss in outcomes:
        if not (0 <= i < len(moves)):
            continue
        uci = moves[i].get('uci')
        old = pos.get(str(i))
        bits = old[1] if isinstance(old, list) and len(old) == 2 and old[0] == uci and isinstance(old[1], str) else ''
        pos[str(i)] = [uci, (bits + ('1' if miss else '0'))[-POS_KEEP:]]
    st['pos'] = pos

def _line_pos(e, line):
    """{indice: esiti} validi di una linea (la mossa salvata e' ancora quella della linea)."""
    pos = (e.get('stats') or {}).get('pos')
    if not isinstance(pos, dict):
        return {}
    moves = line.get('moves') or []
    out = {}
    for k, val in pos.items():
        try:
            i = int(k)
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(moves) and isinstance(val, list) and len(val) == 2 and val[0] == moves[i].get('uci') \
                and isinstance(val[1], str) and val[1]:
            out[i] = val[1]
    return out

def _drill_item(vid, v, ply):
    """Una posizione da allenare: la linea vid fino a prima della mossa ply (tua). prev_fen/last = la mossa
       dell'avversario che ci porta (animata), moves = le mosse giuste (tutte quelle del repertorio, stesso
       colore e tutti i corsi, piu' quella della linea). None se la linea non arriva fin li'."""
    moves = v.get('moves') or []
    board = _board_for(v)
    prev_fen, last = None, None
    for i in range(min(ply, len(moves))):
        try:
            mv = chess.Move.from_uci(moves[i].get('uci') or '')
        except ValueError:
            return None
        if mv and not board.is_legal(mv):
            return None
        prev_fen, last = board.fen(), moves[i].get('uci')
        board.push(mv)
    if ply >= len(moves):
        return None
    persp = v.get('perspective') or 'white'
    idx = _build_index(None, persp)
    key = _pos_key(board)
    kids = idx['children'].get(key, {})
    own = sorted((idx['reach'].get(key) or {}).get('owner_moves', ()))
    good = [{'uci': u, 'san': kids[u]['san']} for u in own if u in kids]
    mine = moves[ply].get('uci')
    if not any(g['uci'] == mine for g in good):
        try:
            good.insert(0, {'uci': mine, 'san': board.san(chess.Move.from_uci(mine))})
        except ValueError:
            return None
    else:   # quella della linea per prima: e' la freccia che si mostra se sbagli
        good.sort(key=lambda g: g['uci'] != mine)
    return {'id': vid, 'ply': ply, 'fen': board.fen(), 'prev_fen': prev_fen, 'last': last, 'moves': good,
            'title': v.get('title', ''), 'course': v.get('course', ''), 'chapter': v.get('chapter', ''),
            'perspective': persp, 'lines': len((idx['reach'].get(key) or {}).get('by_var', ())) or 1}

def _weak_agg(scope=None, perspective=None, only_errors=True):
    """{(posizione, colore): {n, errors, best: (errori, linea, indice)}}: gli esiti di tutte le linee sommati
       per posizione. only_errors: solo le linee con almeno un errore (bastano per la classifica)."""
    lines, prog = lines_view(), progress_view()
    agg = {}
    for vid, e in prog.items():
        v = lines.get(vid)
        if not isinstance(v, dict) or not isinstance(e, dict) or e.get('paused') or not in_scope(v, scope):
            continue
        persp = v.get('perspective') or 'white'
        if perspective and persp != perspective:
            continue
        pos = _line_pos(e, v)
        if not pos or (only_errors and not any('1' in b for b in pos.values())):
            continue
        board, last = _board_for(v), max(pos)
        for i, m in enumerate(v.get('moves') or []):
            if i > last:
                break
            if i in pos:
                bits = pos[i]
                a = agg.setdefault((_pos_key(board), persp), {'n': 0, 'errors': 0, 'best': (-1, None, None)})
                a['n'] += len(bits)
                a['errors'] += bits.count('1')
                if bits.count('1') > a['best'][0]:
                    a['best'] = (bits.count('1'), vid, i)   # la linea dove sbagli di piu' fa da esempio
            try:
                mv = chess.Move.from_uci(m.get('uci') or '')
                if mv and not board.is_legal(mv):
                    break
                board.push(mv)
            except ValueError:
                break
    return agg

def _weak_score(a):
    return a['errors'] / (a['n'] + 2) if a else 0

def weak_positions(scope=None, perspective=None, limit=10):
    """Le posizioni dove sbagli di piu': esiti di tutte le linee sommati per posizione (stesso colore).
       Punteggio errori / (esiti + 2), come le linee piu' difficili; contano solo le posizioni con errori."""
    lines, agg = lines_view(), _weak_agg(scope, perspective)
    ranked = sorted((a for a in agg.values() if a['errors']),
                    key=lambda a: (-a['errors'] / (a['n'] + 2), -a['errors']))
    out = []
    for a in ranked[:limit]:
        _, vid, ply = a['best']
        item = _drill_item(vid, lines[vid], ply)
        if item:
            item.update(errors=a['errors'], n=a['n'], rate=round(100 * a['errors'] / a['n']))
            out.append(item)
    return out

@app.route('/api/weak', methods=['GET'])
def api_weak():
    persp = request.args.get('perspective')
    limit = request.args.get('limit', type=int) or 10
    return jsonify({'items': weak_positions(course_scope(request.args.get('course'), request.args.get('group')),
                                            persp if persp in ('white', 'black') else None, max(1, min(limit, 50)))})

# ===== Allenamento sui bivi: le posizioni dove l'avversario ha due o piu' risposte nel tuo repertorio =====
# Per ogni sua risposta, la posizione che ne esce e la tua mossa: e' li' che si sbaglia davvero (le mosse
# forzate, uguali in tutte le linee, si saltano). Solo linee gia' imparate e non in pausa.
def fork_positions(scope=None, perspective=None):
    lines, prog = lines_view(), progress_view()
    out = []
    for persp in ([perspective] if perspective else ['white', 'black']):
        idx = _build_index(scope, persp)
        own = persp == 'white'
        weak = _weak_agg(scope, persp, only_errors=False)
        for key, kids in idx['children'].items():
            r = idx['reach'].get(key)
            if len(kids) < 2 or not r or (r['turn'] == 'w') == own:
                continue                       # tocca a te, o l'avversario ha una risposta sola
            for ch in kids.values():
                after = ch.get('next')
                ra = idx['reach'].get(after) if after else None
                if not ra or not ra['owner_moves']:
                    continue                   # dopo questa risposta non hai una mossa preparata
                item = None
                for vid, ply in ra['by_var'].items():
                    e = prog.get(vid) or {}
                    v = lines.get(vid) or {}
                    if e.get('paused') or mai_studiata(e) or ply >= len(v.get('moves') or []) \
                            or ply not in user_plies(v, ply):
                        continue
                    item = _drill_item(vid, v, ply)
                    if item:
                        break
                if item:
                    a = weak.get((after, persp))
                    item.update(score=round(_weak_score(a), 4), errors=(a or {}).get('errors', 0), n=(a or {}).get('n', 0),
                                replies=len(kids))
                    out.append(item)
    return out

@app.route('/api/forks', methods=['GET'])
def api_forks():
    """Le posizioni dei bivi, prima quelle dove sbagli di piu', le altre in ordine casuale; limit (20)."""
    persp = request.args.get('perspective')
    limit = max(1, min(request.args.get('limit', type=int) or 20, 200))
    items = fork_positions(course_scope(request.args.get('course'), request.args.get('group')),
                           persp if persp in ('white', 'black') else None)
    random.shuffle(items)
    items.sort(key=lambda x: -x['score'])   # sort stabile: a parita' resta l'ordine casuale
    return jsonify({'items': items[:limit], 'total': len(items)})

# ===== Ripasso ad albero: il repertorio come lo incontri in partita =====
@app.route('/api/walk', methods=['POST'])
def api_walk():
    """Una posizione del ripasso ad albero: {path (uci dalla posizione iniziale), perspective, course?, group?}.
       moves = le mosse del repertorio da qui (tue o dell'avversario) che stanno in almeno una linea gia'
       imparata e non in pausa, con quante linee le giocano e una linea d'esempio (id, ply) per segnare
       l'esito nella mappa dei punti deboli. Niente mosse = fine del repertorio."""
    req = request.get_json(silent=True) or {}
    persp = _color_arg(req.get('perspective'))
    idx = _build_index(course_scope(req.get('course'), req.get('group')), persp)
    board, applied = chess.Board(), []
    for u in (req.get('path') if isinstance(req.get('path'), list) else []):
        try:
            board.push_uci(u)
        except (ValueError, TypeError):
            break
        applied.append(u)
    key = _pos_key(board)
    kids, r = idx['children'].get(key, {}), idx['reach'].get(key)
    prog, data, moves = progress_view(), idx['data'], {}
    for vid, ply in (r['by_var'] if r else {}).items():
        line = data.get(vid) or {}
        mv = line.get('moves') or []
        uci = mv[ply].get('uci') if ply < len(mv) else None
        if uci not in kids or uci == '0000':
            continue
        e = prog.get(vid) or {}
        if e.get('paused') or mai_studiata(e):
            continue
        m = moves.setdefault(uci, {'uci': uci, 'san': kids[uci]['san'], 'lines': 0, 'id': vid, 'ply': ply})
        m['lines'] += 1
    return jsonify({'fen': board.fen(), 'path': applied, 'mine': board.turn == (persp == 'white'),
                    'moves': sorted(moves.values(), key=lambda m: -m['lines'])})

@app.route('/api/drill/result', methods=['POST'])
@locked
def drill_result():
    """Esito di una posizione allenata da sola (punti deboli, bivi): entra nella mappa dei punti deboli
       della linea, la cadenza della linea non cambia."""
    req = request.get_json(silent=True) or {}
    vid, ply, ok = req.get('id'), _int_field(req.get('ply')), req.get('ok')
    line = lines_view().get(vid) if isinstance(vid, str) else None
    if not isinstance(line, dict) or ply is None or not isinstance(ok, bool) or ply not in user_plies(line):
        return jsonify({'success': False, 'error': tr("Dati di valutazione non validi.")}), 400
    prog = load_progress()
    prog[vid] = e = _entry(prog, vid)
    record_positions(e, line, [(ply, not ok)])
    save_progress(prog)
    return jsonify({'success': True})

@app.route('/api/review_now', methods=['POST'])
@locked
def review_now():
    """Anticipa a ORA il ripasso di tutte le varianti gia' imparate di un corso (o di un suo
       capitolo): utile per ripassare una linea prima di un torneo senza aspettare la scadenza.
       Non tocca rep/ease/interval -> la cadenza successiva resta quella dell'algoritmo."""
    req = request.get_json(silent=True) or {}
    course = req.get('course') if isinstance(req.get('course'), str) else None
    chapter = req.get('chapter') or None
    # ids: varianti precise (dalle partite: le linee che hai dimenticato giocando)
    ids = set(x for x in req.get('ids') if isinstance(x, str)) if isinstance(req.get('ids'), list) else None
    scope = course_scope(course, req.get('group'))
    if not ids and scope is None:
        return jsonify({"success": False, "error": tr("Corso mancante.")}), 400

    prog = load_progress()
    now = datetime.now()
    count = 0
    for vid, v in lines_view().items():
        if ids:
            if vid not in ids:
                continue
        elif not in_scope(v, scope):
            continue
        if chapter and (v.get('chapter') or 'Generale') != chapter:
            continue
        e = _entry_view(prog, vid)
        if mai_studiata(e) or e.get('paused'):
            continue                      # mai imparata (sta gia' in "Impara") o in pausa
        if is_due(e.get('srs') or {}, now):
            continue                      # gia' da ripassare oggi
        prog[vid] = e = _entry(prog, vid)
        e['srs']['next_review'] = now.isoformat()
        count += 1

    if count:
        save_progress(prog)
    return jsonify({"success": True, "count": count})

# ===== Prepara il torneo: le linee di un gruppo (o corso) distribuite sui giorni che mancano =====
@app.route('/api/prepare', methods=['POST'])
@locked
def prepare_tournament():
    """{group | course [, chapter], date: 'AAAA-MM-GG'}: ogni linea imparata e non in pausa viene ripassata
       almeno una volta prima del giorno del torneo (che resta libero), lo stesso numero di linee al giorno.
       Le piu' urgenti nei primi giorni; una linea che scade gia' prima del suo giorno resta com'e', le altre
       vengono anticipate. Come "Ripassa adesso" sposta solo la scadenza: rep, intervallo e facilita' restano.
       Risponde col vecchio next_review delle linee spostate (undo): {restore: {...}} lo rimette."""
    req = request.get_json(silent=True) or {}
    prog = load_progress()
    if isinstance(req.get('restore'), dict):   # Annulla
        n = 0
        for vid, nr in req['restore'].items():
            if not isinstance(nr, str) or vid not in lines_view():
                continue
            try:
                datetime.fromisoformat(nr)
            except ValueError:
                continue
            prog[vid] = e = _entry(prog, vid)
            e['srs']['next_review'] = nr
            n += 1
        if n:
            save_progress(prog)
        return jsonify({'success': True, 'count': n})

    course = req.get('course') if isinstance(req.get('course'), str) else None
    chapter = req.get('chapter') if isinstance(req.get('chapter'), str) else None
    scope = course_scope(course, req.get('group'))
    try:
        when = datetime.strptime(str(req.get('date')), '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'success': False, 'error': tr("Data non valida.")}), 400
    if scope is None:
        return jsonify({'success': False, 'error': tr("Corso mancante.")}), 400
    now = datetime.now()
    today = study_day(now)
    days = (when - today).days
    if days < 1:
        return jsonify({'success': False, 'error': tr("Scegli un giorno da domani in poi.")}), 400

    todo, unlearned = [], 0
    for vid, v in lines_view().items():
        if not in_scope(v, scope) or (chapter and (v.get('chapter') or 'Generale') != chapter):
            continue
        e = _entry_view(prog, vid)
        if e.get('paused'):
            continue
        if mai_studiata(e):
            unlearned += 1
            continue
        nr, _ = _srs_due(e.get('srs') or {})
        todo.append((nr or now, vid))
    todo.sort()
    n = len(todo)
    moved, restore = 0, {}
    for k, (nr, vid) in enumerate(todo):
        d = today + timedelta(days=k * days // n)          # 0 = oggi ... days-1 = la vigilia
        start = now if d == today else datetime.combine(d, datetime.min.time()) + timedelta(hours=DAY_START_HOUR)
        end = datetime.combine(d + timedelta(days=1), datetime.min.time()) + timedelta(hours=DAY_START_HOUR)
        e = _entry_view(prog, vid)
        if is_due(e.get('srs') or {}, start, end):
            continue                                       # scade gia' entro il suo giorno
        prog[vid] = e = _entry(prog, vid)
        restore[vid] = e['srs']['next_review']
        e['srs']['next_review'] = start.isoformat()
        moved += 1
    if moved:
        save_progress(prog)
    return jsonify({'success': True, 'total': n, 'moved': moved, 'days': days, 'per_day': -(-n // days) if n else 0,
                    'unlearned': unlearned, 'restore': restore})

@app.route('/api/pause', methods=['POST'])
@locked
def pause():
    """Mette in pausa (o riprende) varianti: in pausa escono dal ripasso, cadenza e statistiche restano."""
    req = request.get_json(silent=True) or {}
    ids = req.get('ids')
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids) or not isinstance(req.get('paused'), bool):
        return jsonify({"success": False, "error": tr("Dati non validi.")}), 400
    lines, prog = lines_view(), load_progress()
    count = 0
    for vid in ids:
        if vid not in lines:
            continue
        prog[vid] = e = _entry(prog, vid)
        if req['paused']:
            e['paused'] = True
        else:
            e.pop('paused', None)
        count += 1
    if count:
        save_progress(prog)
    return jsonify({"success": True, "count": count})

@app.route('/api/delete', methods=['POST'])
@locked
def delete_variation():
    req = request.get_json(silent=True) or {}
    data = load_data()
    vid = req.get('id')
    
    if vid in data:
        v = data.pop(vid)
        tid = _to_trash('line', v.get('title') or '', v.get('course') or 'Varie', {vid: v})
        save_data(data)
        return jsonify({"success": True, "trash": tid})
    return jsonify({"success": False, "error": tr("Variante non trovata")})

@app.route('/api/delete_course', methods=['POST'])
@locked
def delete_course():
    req = request.get_json(silent=True) or {}
    data = load_data()
    course = req.get('course')

    to_del = [vid for vid, vdata in data.items() if (vdata.get('course') or 'Varie') == course]
    if not to_del:
        return jsonify({"success": True, "deleted": 0})
    lines = {vid: data.pop(vid) for vid in to_del}
    p = load_personal(); gr = load_groups(p)
    in_groups = {'courses': gr['courses'].pop(course, None), 'chapters': gr['chapters'].pop(course, None)}
    # prima nel cestino, poi via dal repertorio: se il cestino non si scrive il corso resta dov'e'
    tid = _to_trash('course', course, course, lines, {k: x for k, x in in_groups.items() if x})
    save_data(data)
    if in_groups['courses'] is not None or in_groups['chapters'] is not None:
        save_groups(p, gr)
    return jsonify({"success": True, "deleted": len(to_del), "trash": tid})

# ===== Cestino: corsi e varianti eliminati, in trash.json =====
# "Elimina" non cancella subito: le linee (con cadenza e statistiche) e i gruppi del corso vanno nel
# cestino per TRASH_DAYS giorni e si ripristinano con un clic. Ultime TRASH_MAX eliminazioni.
TRASH_DAYS = 30
TRASH_MAX = 50

def _trash_file():
    return os.path.join(DATA_DIR, 'trash.json')

def load_trash():
    items = load_data(_trash_file()).get('items')
    items = [x for x in items if isinstance(x, dict) and x.get('id')] if isinstance(items, list) else []
    limit = (datetime.now() - timedelta(days=TRASH_DAYS)).isoformat()
    return [x for x in items if (x.get('deleted_at') or '') >= limit][:TRASH_MAX]

def _to_trash(kind, label, course, lines, groups=None):
    item = {'id': 't_' + secrets.token_hex(6), 'kind': kind, 'label': label, 'course': course,
            'deleted_at': datetime.now().isoformat(timespec='seconds'), 'lines': lines}
    if groups:
        item['groups'] = groups
    save_data({'items': ([item] + load_trash())[:TRASH_MAX]}, _trash_file())
    return item['id']

@app.route('/api/trash', methods=['GET'])
@locked
def trash_list():
    return jsonify({'items': [{'id': x['id'], 'kind': x.get('kind'), 'label': x.get('label') or '',
                               'course': x.get('course') or 'Varie', 'deleted_at': x.get('deleted_at'),
                               'count': len(x.get('lines') or {})} for x in load_trash()],
                    'days': TRASH_DAYS})

@app.route('/api/trash/restore', methods=['POST'])
@locked
def trash_restore():
    """Rimette nel repertorio le linee di un'eliminazione (e i gruppi del corso). Una linea che nel
       frattempo e' tornata (stesse mosse, reimport) resta com'e': quella del cestino non la sovrascrive."""
    tid = (request.get_json(silent=True) or {}).get('id')
    items = load_trash()
    item = next((x for x in items if x['id'] == tid), None)
    if item is None:
        return jsonify({'success': False, 'error': tr("Elemento non trovato nel cestino.")}), 404
    data = load_data()
    restored = existing = 0
    for vid, v in (item.get('lines') or {}).items():
        if vid in data:
            existing += 1
        else:
            data[vid] = v
            restored += 1
    if restored:
        save_data(data)
    grp = item.get('groups') or {}
    if grp:
        course = item.get('course') or 'Varie'
        p = load_personal(); gr = load_groups(p)
        if grp.get('courses'):
            gr['courses'][course] = sorted(set(gr['courses'].get(course) or []) | set(grp['courses']))
        for ch, gs in (grp.get('chapters') or {}).items():
            m = gr['chapters'].setdefault(course, {})
            m[ch] = sorted(set(m.get(ch) or []) | set(gs))
        save_groups(p, gr)
    save_data({'items': [x for x in items if x['id'] != tid]}, _trash_file())
    return jsonify({'success': True, 'restored': restored, 'existing': existing, 'course': item.get('course')})

@app.route('/api/trash/delete', methods=['POST'])
@locked
def trash_delete():
    """Elimina per sempre un elemento del cestino, o tutto con all: true."""
    req = request.get_json(silent=True) or {}
    items = load_trash()
    keep = [] if req.get('all') is True else [x for x in items if x['id'] != req.get('id')]
    save_data({'items': keep}, _trash_file())
    return jsonify({'success': True, 'removed': len(items) - len(keep)})

ACTIVITY_WEEKS = 26   # calendario di studio nelle Statistiche: circa sei mesi

@app.route('/api/stats', methods=['GET'])
def stats():
    everything = load_data()
    scope = course_scope(None, request.args.get('group'))   # statistiche di un solo gruppo
    data = {k: v for k, v in everything.items() if in_scope(v, scope)}
    now = datetime.now()
    today = now.date()
    end, sday = day_end(now), study_day(now)

    total = len(data)
    learn = 0
    due_today = 0
    reviews_total = 0
    correct_total = 0
    lapses_total = 0
    upcoming = {}      # 'YYYY-MM-DD' -> conteggio (prossimi 30 gg)
    hardest = []

    for vid, v in data.items():
        srs = v.get('srs', {})
        st = v.get('stats') or {}
        reviews_total += st.get('reviews', 0)
        correct_total += st.get('correct', 0)
        lapses_total += st.get('lapses', 0)
        h = _hardness(st)
        if h:
            hardest.append(dict(h, id=vid, title=v.get('title', ''), course=v.get('course', '')))

        if mai_studiata(v):
            learn += 1
            continue
        if v.get('paused'):
            continue                      # in pausa: fuori da scadenze e calendario
        try:
            nr = datetime.fromisoformat(srs['next_review'])
        except Exception:
            continue
        if is_due(srs, now, end):
            due_today += 1
        else:
            d = study_day(nr)          # le 2 di notte contano nel giorno prima, come le scadenze
            delta = (d - sday).days
            if 0 <= delta <= 30:
                key = d.isoformat()
                upcoming[key] = upcoming.get(key, 0) + 1

    hardest.sort(key=lambda x: (-x['score'], -x['errors']))
    accuracy = round(100 * correct_total / reviews_total) if reviews_total else 0

    # A2: breakdown per corso, per colore, e tasso di richiamo (retention) ultimi 14 gg
    by_course = {}
    by_color = {}
    RET_DAYS = 14
    ret_buckets = {}   # 'YYYY-MM-DD' -> [reviews, recalled(q>=3)]
    study_days = set()   # giorni con almeno un ripasso (corsi + finali): da qui la serie

    for v in data.values():
        course = v.get('course') or 'Varie'
        color = v.get('perspective') or 'white'
        st = v.get('stats') or {}
        srs = v.get('srs', {})
        r, c, l = st.get('reviews', 0), st.get('correct', 0), st.get('lapses', 0)

        bc = by_course.setdefault(course, {'course': course, 'total': 0, 'reviews': 0,
                                           'correct': 0, 'lapses': 0, 'learn': 0, 'due': 0})
        bc['total'] += 1; bc['reviews'] += r; bc['correct'] += c; bc['lapses'] += l
        bk = by_color.setdefault(color, {'color': color, 'total': 0, 'reviews': 0,
                                         'correct': 0, 'lapses': 0})
        bk['total'] += 1; bk['reviews'] += r; bk['correct'] += c; bk['lapses'] += l

        if mai_studiata(v):
            bc['learn'] += 1
        elif not v.get('paused') and is_due(srs, now, end):
            bc['due'] += 1

        for h in st.get('history', []):
            try:
                hd = datetime.fromisoformat(h['date']).date()
            except Exception:
                continue
            study_days.add(hd)
            if 0 <= (today - hd).days < RET_DAYS:
                b = ret_buckets.setdefault(hd.isoformat(), [0, 0])
                b[0] += 1
                if h.get('q', 0) >= 3:
                    b[1] += 1

    for bc in by_course.values():
        bc['accuracy'] = round(100 * bc['correct'] / bc['reviews']) if bc['reviews'] else 0
    for bk in by_color.values():
        bk['accuracy'] = round(100 * bk['correct'] / bk['reviews']) if bk['reviews'] else 0

    retention_series = []
    ret_rv = ret_rc = 0
    for i in range(RET_DAYS - 1, -1, -1):
        d = today - timedelta(days=i)
        rv, rc = ret_buckets.get(d.isoformat(), [0, 0])
        ret_rv += rv; ret_rc += rc
        retention_series.append({'date': d.isoformat(), 'reviews': rv, 'recalled': rc,
                                 'rate': round(100 * rc / rv) if rv else None})
    retention_overall = round(100 * ret_rc / ret_rv) if ret_rv else 0

    by_course_list = sorted(by_course.values(), key=lambda x: x['total'], reverse=True)
    by_color_list = [by_color[k] for k in ('white', 'black') if k in by_color]

    # Calendario di studio: ripassi per giornata di studio (fino alle 4 conta il giorno prima) nelle ultime
    # ACTIVITY_WEEKS settimane, di tutto (corsi e finali) come la serie. Dalle cronologie delle schede, che
    # tengono gli ultimi 20 ripassi: le settimane piu' vecchie possono contarne meno di quelli fatti.
    activity, since = {}, sday - timedelta(days=7 * ACTIVITY_WEEKS)
    for e in list(everything.values()) + list(load_personal()['endgames'].values()):
        for h in (e.get('stats') or {}).get('history', []):
            try:
                d = study_day(datetime.fromisoformat(h['date']))
            except Exception:
                continue
            if since < d <= sday:
                activity[d.isoformat()] = activity.get(d.isoformat(), 0) + 1

    # la serie e' tua, non del gruppo: contano anche finali e corsi fuori dal gruppo
    others = [v for v in everything.values() if not in_scope(v, scope)]
    for e in list(load_personal()['endgames'].values()) + others:
        for h in (e.get('stats') or {}).get('history', []):
            try:
                study_days.add(datetime.fromisoformat(h['date']).date())
            except Exception:
                pass
    # Serie: giorni consecutivi di studio fino a oggi. Se oggi non hai ancora studiato conta da ieri
    # (la serie e' ancora viva fino a stasera).
    streak, d = 0, (today if today in study_days else today - timedelta(days=1))
    while d in study_days:
        streak += 1
        d -= timedelta(days=1)

    return jsonify({
        'total': total, 'learn': learn, 'due_today': due_today,
        'reviews_total': reviews_total, 'accuracy': accuracy, 'lapses_total': lapses_total,
        'upcoming': upcoming, 'hardest': hardest[:10],
        'by_course': by_course_list, 'by_color': by_color_list,
        'retention': {'overall': retention_overall, 'series': retention_series},
        'streak': streak, 'studied_today': today in study_days,
        'activity': activity, 'activity_weeks': ACTIVITY_WEEKS, 'study_day': sday.isoformat()
    })

@app.route('/api/set_chapter', methods=['POST'])
@locked
def set_chapter():
    req = request.get_json(silent=True) or {}
    data = load_data()
    vid = req.get('id')
    chapter = (req.get('chapter') or '').strip() or 'Generale'
    if vid in data:
        data[vid]['chapter'] = chapter
        save_data(data)
        return jsonify({"success": True})
    return jsonify({"success": False})

@app.route('/api/rename_chapter', methods=['POST'])
@locked
def rename_chapter():
    req = request.get_json(silent=True) or {}
    data = load_data()
    course = req.get('course')
    old = req.get('old')
    new = (req.get('new') or '').strip()
    if not new:
        return jsonify({"success": False, "error": tr("Nome non valido")})
    n = 0
    for v in data.values():
        if (v.get('course') or 'Varie') == course and (v.get('chapter') or 'Generale') == old:
            v['chapter'] = new
            n += 1
    save_data(data)
    _chapter_group_moved(course, old, new)
    return jsonify({"success": True, "updated": n})

@app.route('/api/set_course', methods=['POST'])
@locked
def set_course():
    req = request.get_json(silent=True) or {}
    data = load_data()
    vid = req.get('id')
    course = (req.get('course') or '').strip() or 'Varie'
    if vid in data:
        data[vid]['course'] = course
        save_data(data)
        return jsonify({"success": True})
    return jsonify({"success": False})

@app.route('/api/rename_course', methods=['POST'])
@locked
def rename_course():
    req = request.get_json(silent=True) or {}
    data = load_data()
    old = req.get('old')
    new = (req.get('new') or '').strip()
    if not new:
        return jsonify({"success": False, "error": tr("Nome non valido")})
    n = 0
    for v in data.values():
        if (v.get('course') or 'Varie') == old:
            v['course'] = new
            n += 1
    save_data(data)
    p = load_personal(); gr = load_groups(p)
    if old in gr['courses'] or old in gr['chapters']:   # il corso rinominato resta nei suoi gruppi
        if old in gr['courses']:
            gr['courses'][new] = gr['courses'].get(new, []) + gr['courses'].pop(old)
        for ch, x in gr['chapters'].pop(old, {}).items():
            m = gr['chapters'].setdefault(new, {})
            m[ch] = m.get(ch, []) + x
        save_groups(p, gr)
    return jsonify({"success": True, "updated": n})

@app.route('/api/merge_chapter', methods=['POST'])
@locked
def merge_chapter():
    req = request.get_json(silent=True) or {}
    data = load_data()
    course = req.get('course')
    src = req.get('from')
    dst = (req.get('to') or '').strip()
    if not dst:
        return jsonify({"success": False, "error": tr("Capitolo di destinazione non valido")})
    if src == dst:
        return jsonify({"success": False, "error": tr("Capitoli identici")})
    n = 0
    for v in data.values():
        if (v.get('course') or 'Varie') == course and (v.get('chapter') or 'Generale') == src:
            v['chapter'] = dst
            n += 1
    save_data(data)
    _chapter_group_moved(course, src, None)   # le sue linee prendono i gruppi del capitolo di arrivo
    return jsonify({"success": True, "updated": n})

def _chapter_group_moved(course, old, new):
    """I gruppi di un capitolo rinominato lo seguono (new); unito a un altro (new None) spariscono."""
    p = load_personal(); gr = load_groups(p)
    m = gr['chapters'].get(course) or {}
    if old in m:
        g = m.pop(old)
        if new:
            m[new] = m.get(new, []) + g
        save_groups(p, gr)

@app.route('/api/search_position', methods=['POST'])
def search_position():
    """M5: le linee che passano per una posizione, dall'indice ad albero (in cache) invece di rigiocare
       ogni linea a ogni ricerca. Conta pezzi + tratto: arrocchi ed en passant del FEN incollato si ignorano
       (un FEN da un altro sito li scrive spesso diversi). Con la sola disposizione dei pezzi (niente tratto)
       valgono entrambi i lati."""
    req = request.get_json(silent=True) or {}
    fen = (req.get('fen') or '').strip()
    if not fen:
        return jsonify({"matches": []})
    parts = fen.split()
    turns = (parts[1],) if len(parts) > 1 and parts[1] in ('w', 'b') else ('w', 'b')
    try:
        boards = [chess.Board(parts[0] + ' ' + t + ' - - 0 1') for t in turns]
    except ValueError:
        return jsonify({"matches": [], "error": tr("FEN non valido.")})
    idx = _build_index(course_scope(req.get('course'), req.get('group')))
    by_pieces = idx.get('by_pieces')
    if by_pieces is None:   # pezzi + tratto -> chiavi complete; costruito alla prima ricerca, poi resta con l'indice
        by_pieces = {}
        for k in idx['reach']:
            by_pieces.setdefault(k[:9], []).append(k)
        for k in idx['ends']:
            by_pieces.setdefault(k[:9], []).append(k)
        idx['by_pieces'] = by_pieces
    data = idx['data']
    hits = {}   # vid -> prima mossa (ply) a cui la linea raggiunge la posizione
    for b in boards:
        for k in by_pieces.get(_pos_key(b)[:9], ()):
            for vid, ply in (idx['reach'].get(k) or {}).get('by_var', {}).items():
                if ply < hits.get(vid, ply + 1):
                    hits[vid] = ply
            for vid in idx['ends'].get(k, ()):
                if vid not in hits:   # la posizione finale: dopo l'ultima mossa
                    hits[vid] = len(data.get(vid, {}).get('moves') or [])
    matches = [{'id': vid, 'title': v.get('title', ''), 'course': v.get('course', ''),
                'chapter': v.get('chapter', ''), 'moveIndex': hits[vid]}
               for vid, v in data.items() if vid in hits]
    return jsonify({"matches": matches})

@app.route('/api/rep_alternatives', methods=['POST'])
def rep_alternatives():
    """M6: per ogni mossa dell'utente di una linea, le ALTRE mosse che il repertorio (stesso colore, tutti
       i corsi) gioca da quella posizione, trasposizioni comprese, piu' i rami dell'autore (moves[].alts).
       Nel ripasso giocarne una non e' un errore: si chiede di riprovare. {ply: [{uci, san}]}"""
    req = request.get_json(silent=True) or {}
    v = lines_view().get(req.get('id') or '')
    if not v:
        return jsonify({'alts': {}})
    persp = v.get('perspective') or 'white'
    idx = _build_index(None, persp)
    board = _board_for(v)
    own = chess.WHITE if persp == 'white' else chess.BLACK
    out = {}
    for i, m in enumerate(v.get('moves') or []):
        uci = m.get('uci')
        try:
            mv = chess.Move.from_uci(uci)
            if not board.is_legal(mv):
                break
        except (ValueError, TypeError):
            break
        if board.turn == own:
            k = _pos_key(board)
            kids = idx['children'].get(k, {})
            found = {}
            for u in (idx['reach'].get(k) or {}).get('owner_moves', ()):
                if u != uci and u in kids:
                    found[u] = kids[u]['san']
            for branch in m.get('alts') or []:
                if not branch:
                    continue
                try:
                    a = board.parse_san(branch[0])
                except ValueError:
                    continue
                if a.uci() != uci:
                    found.setdefault(a.uci(), board.san(a))
            if found:
                out[i] = [{'uci': u, 'san': s} for u, s in sorted(found.items(), key=lambda x: x[1])]
        board.push(mv)
    return jsonify({'alts': out})

# ===== B1/B2: indice ad albero delle posizioni (trie) + trasposizioni, con cache per linee e filtro =====
_index_cache = [(None, {})]   # [(linee, {filtro: indice})]: sostituita in un colpo, ogni indice resta con le sue linee

def _pos_key(board):
    # Chiave di trasposizione = le prime 4 parti del FEN (pezzi, tratto, arrocchi, en passant legale)
    # ma senza costruire la stringa: board.fen() a ogni mossa era il 70% del tempo dell'albero.
    return (board.pawns, board.knights, board.bishops, board.rooks, board.queens, board.kings,
            board.occupied_co[chess.WHITE], board.occupied_co[chess.BLACK], board.turn,
            board.clean_castling_rights(), board.ep_square if board.has_legal_en_passant() else None)

def _board_for(v):
    try:
        return chess.Board(v['startFen']) if v.get('startFen') else chess.Board()
    except Exception:
        return chess.Board()

def _build_index(scope=None, perspective=None):
    """children[key][uci] = {uci,san,count,comment,sample_var_id}; reach[key] = {by_var:{vid:ply},
       paths:set, owner_moves:set, fen, turn}; ends[key] = [vid]. Filtrabile per corsi (course_scope) e colore;
       cache per (linee, corsi, colore) — un albero separato per ogni combinazione. Le linee sono quelle
       di lines_view: cambiano solo con repertoire.json, che un ripasso non tocca piu' (sta in progress.json),
       quindi dopo un ripasso l'albero resta valido senza rileggere niente."""
    data = lines_view()
    lines, by_filter = _index_cache[0]
    if lines is not data:
        by_filter = {}
        _index_cache[0] = (data, by_filter)
    fkey = (scope, perspective or '')
    cached = by_filter.get(fkey)
    if cached is not None:
        return cached

    children, reach, ends, starts = {}, {}, {}, {}
    std = chess.STARTING_FEN
    for vid, v in data.items():
        if not in_scope(v, scope):
            continue
        if perspective and (v.get('perspective') or 'white') != perspective:
            continue
        board = _board_for(v)
        if v.get('startFen'):   # finali, tattiche: dalla posizione iniziale Esplora non le raggiunge mai
            sf = board.fen()
            if sf != std:
                starts.setdefault(sf, []).append(vid)
        persp_white = (v.get('perspective', 'white') == 'white')
        path = []
        prev = None   # la mossa di prima: le si segna la posizione a cui porta ('next', per i bivi)
        for m in v.get('moves', []):
            uci = m.get('uci')
            if not uci:
                break
            k = _pos_key(board)
            if prev is not None and 'next' not in prev:
                prev['next'] = k
            try:
                mv = chess.Move.from_uci(uci)
            except ValueError:
                break
            if mv and board.piece_at(mv.from_square) is None:   # (mv falso = mossa nulla "--", valida)
                break                    # dati incoerenti: la linea si ferma qui
            san = m.get('san') or board.san(mv)   # la SAN salvata all'import: ricalcolarla costava
            node = children.setdefault(k, {})
            ch = node.get(uci)
            if ch is None:
                ch = {'uci': uci, 'san': san, 'count': 0, 'comment': '', 'sample_var_id': vid}
                node[uci] = ch
            ch['count'] += 1
            prev = ch
            if not ch['comment'] and m.get('comment'):
                ch['comment'] = m['comment']
            r = reach.get(k)
            if r is None:
                r = {'by_var': {}, 'paths': set(), 'owner_moves': set(),
                     'turn': ('w' if board.turn else 'b')}
                reach[k] = r
            if vid not in r['by_var']:
                r['by_var'][vid] = len(path)
            r['paths'].add(tuple(path))
            if board.turn == persp_white:   # mossa del LATO dell'utente da questa posizione
                r['owner_moves'].add(uci)
            board.push(mv)           # mosse gia' validate all'import/salvataggio
            path.append(uci)
        ends.setdefault(_pos_key(board), []).append(vid)

    result = {'children': children, 'reach': reach, 'ends': ends, 'starts': starts, 'data': data}
    by_filter[fkey] = result
    return result

@app.route('/api/tree', methods=['POST'])
def api_tree():
    req = request.get_json(silent=True) or {}
    path = req.get('path') if isinstance(req.get('path'), list) else []
    perspective = req.get('perspective') if req.get('perspective') in ('white', 'black') else None
    idx = _build_index(course_scope(req.get('course'), req.get('group')), perspective)

    # start: FEN di partenza delle linee che non partono dalla posizione iniziale (vedi 'starts')
    start = req.get('start') if isinstance(req.get('start'), str) and req.get('start').strip() else None
    try:
        board = chess.Board(start) if start else chess.Board()
    except ValueError:
        board, start = chess.Board(), None
    if start:
        start = board.fen()
    applied = []
    for uci in path:
        try:
            board.push_uci(uci)
            applied.append(uci)
        except Exception:
            break
    key = _pos_key(board)

    kids = sorted(idx['children'].get(key, {}).values(), key=lambda c: -c['count'])
    total = sum(c['count'] for c in kids) or 1
    children = [{'uci': c['uci'], 'san': c['san'], 'count': c['count'],
                 'pct': round(100 * c['count'] / total),
                 'comment': c['comment'], 'sample_var_id': c['sample_var_id']} for c in kids]

    data = idx['data']
    ends = idx['ends'].get(key, [])
    ends_info = [{'id': vid, 'title': data.get(vid, {}).get('title', ''),
                  'course': data.get(vid, {}).get('course', '')} for vid in ends[:30]]
    r = idx['reach'].get(key, {})
    owner = ('w' if perspective == 'white' else 'b') if perspective else None
    turn = 'w' if board.turn else 'b'
    is_hole = bool(owner and turn == owner and not children and ends)
    note = load_personal()['notes'].get(_note_key(board))
    starts = []
    if not start and not applied:   # alla radice: le posizioni di partenza proprie, elencate a parte
        for sf, vids in idx['starts'].items():
            first = data.get(vids[0], {})
            starts.append({'fen': sf, 'count': len(vids), 'title': first.get('title', ''),
                           'course': first.get('course', ''), 'turn': sf.split(' ')[1]})
        starts.sort(key=lambda x: (-x['count'], x['course'], x['title']))
    return jsonify({
        'note': note, 'start': start, 'starts': starts[:60], 'starts_count': len(starts),
        'fen': board.fen(), 'turn': turn,
        'ply': len(applied), 'path': applied, 'children': children,
        'ends': ends_info, 'ends_count': len(ends), 'is_hole': is_hole,
        'reached_by': len(r.get('by_var', {})), 'transposition': len(r.get('paths', ())) >= 2
    })

@app.route('/api/transpositions', methods=['GET'])
def api_transpositions():
    perspective = request.args.get('perspective')
    if perspective not in ('white', 'black'):
        perspective = None
    idx = _build_index(course_scope(request.args.get('course'), request.args.get('group')), perspective)
    data = idx['data']
    prog = progress_view()
    items = []
    for key, r in idx['reach'].items():
        if len(r['paths']) < 2:
            continue
        by_var = r['by_var']
        reached_by = [{'id': vid, 'title': data.get(vid, {}).get('title', ''), 'ply': ply,
                       'course': data.get(vid, {}).get('course', '')}
                      for vid, ply in list(by_var.items())[:12]]
        sans = [c['san'] for c in idx['children'].get(key, {}).values()]
        item = {'turn': r['turn'], 'reached_by': reached_by, 'reached_count': len(by_var),
                'conflict': len(r['owner_moves']) >= 2, 'continuations': sans}
        if perspective and len(r['owner_moves']) >= 2:
            # Risolvi i conflitti: le tue mosse da qui, con quante linee le giocano (attive e in pausa).
            # Conflitto = due mosse ancora attive; quando le altre sono in pausa il conflitto e' risolto.
            own = _own_moves_at(r, data, prog, idx['children'].get(key, {}))
            item.update(own=own, fen=_fen_at(data, next(iter(by_var)), by_var[next(iter(by_var))]),
                        conflict=sum(1 for o in own if o['lines']) >= 2,
                        resolved=sum(1 for o in own if o['lines']) < 2)
        items.append(item)
    items.sort(key=lambda x: (-int(x['conflict']), -x['reached_count']))
    return jsonify({'transpositions': items[:80], 'total': len(items)})

def _own_moves_at(r, data, prog, kids):
    """[{uci, san, lines, paused}]: le mosse del lato dell'utente da una posizione (r = reach) e quante linee
       le giocano, attive e in pausa."""
    own = {}
    for vid, ply in r['by_var'].items():
        moves = (data.get(vid) or {}).get('moves') or []
        uci = moves[ply].get('uci') if ply < len(moves) else None
        if uci not in r['owner_moves']:
            continue
        o = own.setdefault(uci, {'uci': uci, 'san': (kids.get(uci) or {}).get('san') or uci, 'lines': 0, 'paused': 0})
        o['paused' if (prog.get(vid) or {}).get('paused') else 'lines'] += 1
    return sorted(own.values(), key=lambda o: (-o['lines'], -o['paused'], o['san']))

def _fen_at(data, vid, ply):
    board = _board_for(data.get(vid) or {})
    for m in ((data.get(vid) or {}).get('moves') or [])[:ply]:
        try:
            board.push_uci(m.get('uci'))
        except (ValueError, TypeError):
            break
    return board.fen()

@app.route('/api/resolve_conflict', methods=['POST'])
@locked
def resolve_conflict():
    """Risolvi un conflitto: {fen, keep (uci), perspective, course?, group?}. Tutte le linee (del filtro) che da
       quella posizione giocano un'altra tua mossa vanno in pausa: niente si cancella, si riprendono quando vuoi.
       Risponde con gli id messi in pausa (per Annulla, /api/pause)."""
    req = request.get_json(silent=True) or {}
    persp, keep = req.get('perspective'), req.get('keep')
    try:
        board = chess.Board(req.get('fen'))
    except (ValueError, TypeError):
        return jsonify({'success': False, 'error': tr("Posizione non valida.")}), 400
    if persp not in ('white', 'black') or not isinstance(keep, str):
        return jsonify({'success': False, 'error': tr("Dati non validi.")}), 400
    idx = _build_index(course_scope(req.get('course'), req.get('group')), persp)
    r = idx['reach'].get(_pos_key(board))
    if not r or keep not in r['owner_moves']:
        return jsonify({'success': False, 'error': tr("Questa mossa non è nel tuo repertorio da qui.")}), 400
    prog = load_progress()
    ids = []
    for vid, ply in r['by_var'].items():
        moves = (idx['data'].get(vid) or {}).get('moves') or []
        uci = moves[ply].get('uci') if ply < len(moves) else None
        if uci is None or uci == keep or uci not in r['owner_moves'] or _entry_view(prog, vid).get('paused'):
            continue
        prog[vid] = e = _entry(prog, vid)
        e['paused'] = True
        ids.append(vid)
    if ids:
        save_progress(prog)
    return jsonify({'success': True, 'ids': ids})

# ===== Note dell'utente sulle posizioni (personal.json, chiave = posizione: valgono anche per trasposizione) =====
NOTE_TAGS = ('chiave', 'analisi', 'idea')   # posizione chiave / manca analisi / idea interessante

def _note_key(board):
    return ' '.join(board.fen().split()[:4])   # python-chess scrive l'en passant solo se legale

@app.route('/api/notes', methods=['GET'])
def notes_list():
    notes = load_personal()['notes']
    reach = _build_index()['reach'] if any(n.get('path') is None for n in notes.values()) else {}
    out = []
    for key, n in notes.items():
        n = dict(n, key=key)
        if n.get('path') is None:   # arrivata dall'estensione: se il repertorio la raggiunge, ecco come
            r = reach.get(_pos_key(chess.Board(n['fen'])))
            n['path'] = list(min(r['paths'], key=len)) if r else None
        out.append(n)
    out.sort(key=lambda n: -n.get('updated', 0))
    return jsonify({'notes': out, 'tags': NOTE_TAGS})

@app.route('/api/notes', methods=['POST'])
@locked
def notes_save():
    """Upsert della nota sulla posizione; senza tag ne' testo la nota si cancella."""
    req = request.get_json(silent=True) or {}
    try:
        board = chess.Board((req.get('fen') or '').strip())
    except ValueError:
        return jsonify({'success': False, 'error': tr('FEN non valido.')}), 400
    tags = [t for t in NOTE_TAGS if t in (req.get('tags') or [])]
    text = (req.get('text') or '').strip()[:4000]
    url = str(req.get('url') or '')[:500]
    path = req.get('path')
    if not (isinstance(path, list) and all(isinstance(u, str) for u in path)):
        path = None
    p = load_personal()
    key = _note_key(board)
    if not tags and not text:
        p['notes'].pop(key, None)
        save_personal(p)
        return jsonify({'success': True, 'note': None})
    old = p['notes'].get(key, {})
    p['notes'][key] = note = {
        'fen': board.fen(), 'tags': tags, 'text': text,
        'path': path if path is not None else old.get('path'),
        'course': req.get('course') or old.get('course') or '',
        'perspective': req.get('perspective') if req.get('perspective') in ('white', 'black') else old.get('perspective', ''),
        'source': req.get('source') or old.get('source') or 'app',
        'url': url if url.startswith('https://lichess.org/') else old.get('url', ''),
        'created': old.get('created') or time.time(), 'updated': time.time()}
    save_personal(p)
    return jsonify({'success': True, 'note': note})

# ===== Opening explorer di Lichess (proxy) =====
# Gli endpoint explorer.lichess.org non sono piu' anonimi (401 nginx): vogliono un token OAuth
# personale, gratuito e senza scope. Il token vive sul server, mai nel browser e mai in git:
#   1) variabile d'ambiente LICHESS_TOKEN, oppure
#   2) lichess_token.txt accanto ad app.py, scritto dall'app quando lo incolli nel pannello.
# Chi clona la repo trova tutto cablato: incolla il token una volta e la feature va.
TOKEN_FILE = os.path.join(DATA_DIR, "lichess_token.txt")
EXPLORER_HOST = "https://explorer.lichess.org/"
# Le stesse posizioni si rivisitano in continuazione (avanti/indietro sull'albero): senza cache
# si martella l'API per niente. Chiave = URL completo, quindi i filtri fanno parte della chiave.
_explorer_cache = {}
EXPLORER_PARAMS = ('fen', 'play', 'speeds', 'ratings', 'since', 'until', 'moves')

def lichess_token():
    tok = (os.environ.get('LICHESS_TOKEN') or '').strip()
    if not tok and os.path.exists(TOKEN_FILE):
        try:
            with open(TOKEN_FILE) as f:
                tok = f.read().strip()
        except OSError:
            pass
    return tok

def _ssl_context():
    """I Python presi da python.org (macOS in testa) arrivano SENZA certificati installati:
       urllib fallisce la verifica anche dove il browser va liscio, ed e' la causa numero uno
       di "non raggiungibile" su una macchina nuova. certifi porta il suo bundle; se manca si
       usa quello di sistema."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()

_SSL_CTX = _ssl_context()
USER_AGENT = 'openrepertoire (+https://github.com/Nonsonomiti/openrepertoire)'   # Chess.com lo chiede

class _IPv4HTTPS(urllib.request.HTTPSHandler):
    """Connessione solo IPv4: legando il socket a 0.0.0.0 gli indirizzi IPv6 falliscono subito e si passa
       ai v4."""
    def https_open(self, req):
        return self.do_open(lambda host, **kw: http.client.HTTPSConnection(host, source_address=('0.0.0.0', 0), **kw),
                            req, context=self._context)

def http_get(url, headers=None, timeout=20, data=None, method=None):
    """Richiesta verso i siti esterni (GET; POST/DELETE con data/method), prima in IPv4. Su reti con
       l'IPv6 rotto (hotspot del telefono, certi router) Python, che non ha il "happy eyeballs" di
       browser e curl, resterebbe appeso minuti sui tentativi IPv6; e Lichess limita certi indirizzi
       IPv6 ("una richiesta alla volta"). Senza IPv4 (reti solo IPv6) si riprova normale.
       data: dict -> form urlencoded; stringa -> corpo cosi' com'e'."""
    if data is None:
        body = None
    else:
        body = (urllib.parse.urlencode(data) if isinstance(data, dict) else data).encode('utf-8')
    req = urllib.request.Request(url, data=body, method=method,
                                 headers=dict({'User-Agent': USER_AGENT}, **(headers or {})))
    try:
        return urllib.request.build_opener(_IPv4HTTPS(context=_SSL_CTX)).open(req, timeout=timeout)
    except urllib.error.HTTPError:
        raise                                  # il server ha risposto: l'errore e' suo, non della rete
    except (urllib.error.URLError, OSError):
        return urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX)

def _net_error(e):
    """Errore di rete -> codice per il client (che lo traduce). Va riportato TESTUALE: "non
       raggiungibile" e basta non si debugga."""
    if isinstance(e, urllib.error.HTTPError):
        return {401: 'bad_token', 403: 'bad_token', 404: 'not_found', 429: 'rate_limit'}.get(e.code, 'http_%d' % e.code)
    if isinstance(e, urllib.error.URLError):
        if isinstance(e.reason, ssl.SSLCertVerificationError):
            return 'ssl_cert'
        return 'network: %s' % str(e.reason)[:120]
    return '%s: %s' % (type(e).__name__, str(e)[:120])

def explorer_get(db, params, token):
    """Chiama l'explorer. Ritorna (json, None) oppure (None, codice_errore)."""
    url = EXPLORER_HOST + db + '?' + urllib.parse.urlencode(params)
    if url in _explorer_cache:
        return _explorer_cache[url], None
    try:
        with http_get(url, {'Authorization': 'Bearer ' + token, 'Accept': 'application/json'}, timeout=10) as r:
            body = json.loads(r.read().decode('utf-8'))
    except Exception as e:
        return None, _net_error(e)
    if len(_explorer_cache) > 400:
        _explorer_cache.clear()
    _explorer_cache[url] = body
    return body, None

@app.route('/api/explorer', methods=['GET'])
def api_explorer():
    db = request.args.get('db')
    if db not in ('masters', 'lichess'):
        return jsonify({'error': 'db_invalido'}), 400
    fen = request.args.get('fen', '')
    try:
        chess.Board(fen)
    except ValueError:
        return jsonify({'error': 'fen_invalido'}), 400
    token = lichess_token()
    if not token:
        return jsonify({'error': 'no_token'})
    params = {k: request.args[k] for k in EXPLORER_PARAMS if request.args.get(k)}
    # Maestri: anche le partite modello (le migliori che passano di qui), da aprire su Lichess
    params.update({'fen': fen, 'topGames': 4 if db == 'masters' else 0, 'recentGames': 0, 'moves': params.get('moves', 12)})
    if db == 'masters':
        params.pop('speeds', None); params.pop('ratings', None)   # filtri validi solo per il db online
    body, err = explorer_get(db, params, token)
    if err:
        return jsonify({'error': err})
    tot = (body.get('white', 0) + body.get('draws', 0) + body.get('black', 0))
    return jsonify({
        'total': tot,
        'opening': (body.get('opening') or {}).get('name'),
        'games': [{'id': g.get('id'), 'uci': g.get('uci'), 'year': g.get('year'), 'winner': g.get('winner'),
                   'white': (g.get('white') or {}).get('name'), 'wr': (g.get('white') or {}).get('rating'),
                   'black': (g.get('black') or {}).get('name'), 'br': (g.get('black') or {}).get('rating')}
                  for g in (body.get('topGames') or [])],
        'moves': [{'uci': m.get('uci'), 'san': m.get('san'),
                   'games': m.get('white', 0) + m.get('draws', 0) + m.get('black', 0),
                   'white': m.get('white', 0), 'draws': m.get('draws', 0), 'black': m.get('black', 0),
                   'rating': m.get('averageRating')} for m in body.get('moves', [])]
    })

@app.route('/api/lichess_token', methods=['GET', 'POST'])
def api_lichess_token():
    """GET: c'e' un token? POST {token}: salvalo (stringa vuota = rimuovilo) e provalo subito.
       Il token non viene mai rimandato al client."""
    if request.method == 'GET':
        return jsonify({'present': bool(lichess_token()), 'from_env': bool(os.environ.get('LICHESS_TOKEN'))})
    token = ((request.get_json(silent=True) or {}).get('token') or '').strip().strip('"\'')
    if not token:
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
        return jsonify({'success': True, 'present': False})
    # Un token incollato male (a capo, spazi, virgolette smart) romperebbe l'header HTTP con
    # un errore incomprensibile: meglio dirlo subito.
    if not re.fullmatch(r'[A-Za-z0-9_\-\.]+', token):
        return jsonify({'success': False, 'error': 'token_formato'})
    _, err = explorer_get('masters', {'fen': chess.STARTING_FEN, 'moves': 1, 'topGames': 0}, token)
    if err:
        return jsonify({'success': False, 'error': err})
    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)   # leggibile solo dall'utente
    with os.fdopen(fd, 'w') as f:
        f.write(token + '\n')
    return jsonify({'success': True, 'present': True})

# ===== B5: validazione FEN per il board-editor (posizione di partenza) =====
def _status_flags(*names):
    """Maschera dei flag di Board.status() per nome: python-chess 1.x ha chess.STATUS_*, la 2.x
       ha rinominato/unito alcuni flag in chess.Status (es. MISSING_KING, INVALID_CASTLING_RIGHTS)."""
    mask = 0
    for n in names:
        mask |= int(getattr(chess, 'STATUS_' + n, 0) or 0)
        mask |= int(getattr(getattr(chess, 'Status', None), n, 0) or 0)
    return mask

@app.route('/api/validate_fen', methods=['POST'])
def validate_fen():
    req = request.get_json(silent=True) or {}
    fen = (req.get('fen') or '').strip()
    if not fen:
        return jsonify({"valid": False, "error": tr("FEN vuoto.")})
    try:
        board = chess.Board(fen)
    except Exception:
        return jsonify({"valid": False, "error": tr("FEN malformato.")})
    if not board.is_valid():
        status = board.status()
        reasons = []
        if status & _status_flags('NO_WHITE_KING', 'NO_BLACK_KING', 'MISSING_KING'):
            reasons.append(tr("manca un re"))
        if status & _status_flags('TOO_MANY_KINGS'):
            reasons.append(tr("troppi re"))
        if status & _status_flags('PAWNS_ON_BACKRANK'):
            reasons.append(tr("pedoni in prima/ottava traversa"))
        if status & _status_flags('OPPOSITE_CHECK', 'TOO_MANY_CHECKERS', 'IMPOSSIBLE_CHECK'):
            reasons.append(tr("posizione di scacco impossibile"))
        if status & _status_flags('BAD_CASTLING_RIGHTS', 'INVALID_CASTLING_RIGHTS'):
            reasons.append(tr("diritti di arrocco incoerenti coi pezzi"))
        msg = tr("Posizione illegale") + (": " + ", ".join(reasons) if reasons else ".")
        return jsonify({"valid": False, "error": msg})
    # normalizza azzerando i contatori (la variante riparte da qui)
    board.halfmove_clock = 0
    return jsonify({"valid": True, "fen": board.fen()})

# ===== B4: creazione/modifica variante dall'editor (unico endpoint di scrittura mosse) =====
@app.route('/api/save_variation', methods=['POST'])
def save_variation():
    with _data_lock:
        out, code = _save_line(request.get_json(silent=True) or {})
    return jsonify(out), code

def _save_line(req):
    """Crea o modifica una variante (editor, Costruisci, Partite) -> (risposta, status HTTP)."""
    title = (req.get('title') or '').strip()
    if not title:
        return {"success": False, "error": tr("Titolo mancante.")}, 400
    moves_in = req.get('moves')
    if not isinstance(moves_in, list) or not moves_in:
        return {"success": False, "error": tr("Nessuna mossa.")}, 400

    course = (req.get('course') or 'Varie').strip() or 'Varie'
    chapter = (req.get('chapter') or '').strip() or derive_chapter(title)
    perspective = req.get('perspective', 'white')
    if perspective not in ('white', 'black'):
        perspective = 'white'
    start_fen = req.get('startFen') or None

    # Ricostruisce e VALIDA ogni mossa lato server (verità python-chess); ricalcola i SAN
    try:
        board = chess.Board(start_fen) if start_fen else chess.Board()
    except Exception:
        return {"success": False, "error": tr("FEN di partenza non valido.")}, 400
    if start_fen and not board.is_valid():
        return {"success": False, "error": tr("Posizione di partenza illegale.")}, 400

    moves_data = []
    sent_alts = set()   # mosse di cui il client ha mandato i rami (editor, fork)
    for i, m in enumerate(moves_in):
        uci = (m.get('uci') if isinstance(m, dict) else m) or ''
        try:
            mv = chess.Move.from_uci(uci)
        except Exception:
            return {"success": False, "error": tr("Mossa %d non valida (%s).") % (i + 1, uci)}, 400
        if mv and mv not in board.legal_moves:   # mv falso = mossa nulla "--" dei corsi: ammessa
            return {"success": False, "error": tr("Mossa %d illegale (%s).") % (i + 1, uci)}, 400
        comment = (m.get('comment') if isinstance(m, dict) else '') or ''
        md = {"uci": uci, "san": board.san(mv), "comment": comment}
        if isinstance(m, dict) and m.get('alts'):
            sent_alts.add(i)
            _add_alts(md, _clean_alts(m.get('alts'), board))
            _clean_alt_text(m, md)
        moves_data.append(md)
        board.push(mv)

    data = load_data()
    moves_str = (start_fen or "") + "".join(m["uci"] for m in moves_data)
    new_id = "var_" + hashlib.md5(moves_str.encode()).hexdigest()[:10]
    old_id = req.get('id')
    extended = None
    # extend (dal costruttore): la linea che allunga una linea dello STESSO corso la sostituisce
    # (stessa scheda: srs e statistiche passano) invece di lasciare la vecchia come doppione troncato.
    # Mai su un altro corso: i corsi importati non si toccano.
    if not old_id and req.get('extend'):
        for vid, v in data.items():
            ms = v.get('moves') or []
            if ((v.get('course') or 'Varie') == course and (v.get('perspective') or 'white') == perspective
                    and (v.get('startFen') or None) == start_fen and 0 < len(ms) < len(moves_data)
                    and all(ms[i].get('uci') == moves_data[i]['uci'] for i in range(len(ms)))
                    and (extended is None or len(ms) > len(data[extended]['moves']))):
                extended = vid
        if extended:
            old_id = extended
            for i, m in enumerate(data[extended]['moves']):   # i commenti della linea vecchia restano
                if m.get('comment') and not moves_data[i]['comment']:
                    moves_data[i]['comment'] = m['comment']
    editing = bool(old_id) and old_id in data
    if editing:
        # I rami dell'autore non si perdono se il client non li manda (Costruisci, Partite, una mossa
        # annullata e rigiocata nell'editor, una pagina aperta prima dell'aggiornamento): restano sulle
        # mosse ancora uguali a quelle della linea vecchia.
        for i, m in enumerate(data[old_id].get('moves') or []):
            if i >= len(moves_data) or m.get('uci') != moves_data[i]['uci']:
                break
            if i not in sent_alts and m.get('alts'):
                moves_data[i]['alts'] = list(m['alts'])
                moves_data[i].update((k, m[k]) for k in ALT_TEXT_KEYS if m.get(k))

    # Re-keying: l'identità (var_id) dipende da startFen+mosse. Collisione con ALTRA variante -> rifiuta.
    if new_id in data and new_id != old_id:
        where = data[new_id].get('course') or 'Varie'
        err = (tr("Esiste già una variante con questa identica sequenza di mosse.") if where == course else
               tr("Esiste già una variante con questa identica sequenza di mosse, nel corso «%s».") % where)
        return {"success": False, "error": err, "existingId": new_id, "existingCourse": where}, 409

    if editing:
        old = data[old_id]
        srs = old.get('srs') or {'rep': 0, 'interval': 0, 'ease': 2.5, 'next_review': datetime.now().isoformat()}
        stats = old.get('stats') or default_stats()
        if new_id != old_id:
            del data[old_id]   # le mosse sono cambiate -> nuova chiave, trasferisco srs/stats
    else:
        srs = {'rep': 0, 'interval': 0, 'ease': 2.5, 'next_review': datetime.now().isoformat()}
        stats = default_stats()

    data[new_id] = {
        "course": course, "chapter": chapter, "title": title,
        "moves": moves_data, "perspective": perspective, "startFen": start_fen,
        "stats": stats, "srs": srs
    }
    if editing and old.get('paused'):
        data[new_id]['paused'] = True
    save_data(data)
    return {"success": True, "id": new_id, "rekeyed": bool(editing and new_id != old_id and not extended),
            "extended": extended}, 200

# ===== Export PGN (backup / condivisione): ricostruisce il PGN da moves+comment(+alts) =====
def _export_selected(course=None, group=None, chapters=(), ids=()):
    """Le varianti (con mosse) da esportare: corso o gruppo, capitoli, oppure id scelti a mano."""
    sel = course_scope(course, group)
    out = []
    for vid, v in lines_view().items():
        if ids and vid not in ids:
            continue
        if not in_scope(v, sel):
            continue
        if chapters and (v.get('chapter') or 'Generale') not in chapters:
            continue
        if v.get('moves'):
            out.append(v)
    return out

def _start_board(fen):
    try:
        return chess.Board(fen) if fen else chess.Board()
    except Exception:
        return None

def _export_groups(selected, one_chapter=False):
    """Varianti raggruppate per (corso, capitolo, startFen): un albero PGN ha UNA sola posizione
       iniziale, quindi start diversi restano game separati. Con one_chapter il capitolo esce dalla
       chiave: un solo albero per corso. -> [((corso, capitolo, fen), [varianti])], in ordine."""
    groups = {}
    for v in selected:
        key = ((v.get('course') or 'Varie'),
               (v.get('course') or 'Varie') if one_chapter else (v.get('chapter') or 'Generale'),
               v.get('startFen') or '')
        groups.setdefault(key, []).append(v)
    return list(groups.items())

def _tree_game(vs, start_fen, strip):
    """Le varianti fuse in UN game ad albero (prefissi condivisi, rami sulle mosse diverse); la linea
       piu' lunga e' la principale. Senza strip, su ogni mossa il primo commento non vuoto."""
    root = _start_board(start_fen)
    if root is None:
        start_fen, root = None, chess.Board()
    game = chess.pgn.Game()
    if start_fen:
        game.setup(root)
    for v in sorted(vs, key=lambda x: -len(x.get('moves') or [])):
        node = game
        board = root.copy()
        for m in (v.get('moves') or []):
            try:
                mv = chess.Move.from_uci(m.get('uci', ''))
            except Exception:
                break
            if mv and mv not in board.legal_moves:   # le mosse nulle "--" passano
                break
            node = node.variation(mv) if node.has_variation(mv) else node.add_variation(mv)
            comment = '' if strip else _export_comment(m, board)
            if comment and not _node_comment(node):
                _set_node_comment(node, comment)   # 1o commento non vuoto sulla mossa condivisa
            board.push(mv)
    return game

@app.route('/api/export', methods=['GET'])
def export_pgn():
    """Esporta repertorio / corso / capitolo / varianti scelte come PGN scaricabile.
       Filtri: course, chapter (ripetibile: piu' capitoli), ids (id separati da virgola).
       strip=1 -> rimuove commenti e header non-standard (PGN pulito, solo mosse,
       per studi Lichess/analisi personali). Senza strip include Course/Chapter/
       Perspective per un re-import fedele (i lettori standard li ignorano).
       merge=1 -> fonde le varianti di uno stesso (corso, capitolo, posizione di
       partenza) in UN SOLO game ad albero (prefissi condivisi, rami sulle mosse
       diverse): Lichess importa 1 capitolo ramificato invece di N quasi-uguali.
       onechapter=1 (implica merge) -> ignora anche il capitolo nel raggruppamento:
       tutto il corso finisce in UN unico albero/capitolo."""
    course = request.args.get('course') or None
    group = _norm_group(request.args.get('group'))
    chapters = set(x for x in request.args.getlist('chapter') if x)   # ripetibile: piu' capitoli
    ids = set(x for x in (request.args.get('ids') or '').split(',') if x)
    strip = request.args.get('strip') in ('1', 'true', 'yes')
    one_chapter = request.args.get('onechapter') in ('1', 'true', 'yes')
    merge = one_chapter or request.args.get('merge') in ('1', 'true', 'yes')
    selected = _export_selected(course, group, chapters, ids)

    games = []
    if merge:
        for (gcourse, gchap, gfen), vs in _export_groups(selected, one_chapter):
            game = _tree_game(vs, gfen or None, strip)
            game.headers['Event'] = gchap        # il capitolo nomina il capitolo-studio Lichess
            game.headers['Site'] = 'openrepertoire'
            game.headers['White'] = gcourse
            game.headers['Black'] = gchap
            game.headers['Result'] = '*'
            if not strip:
                game.headers['Course'] = gcourse
                game.headers['Chapter'] = gchap
                game.headers['Perspective'] = vs[0].get('perspective') or 'white'
            games.append(str(game))
    else:
        for v in selected:
            game = chess.pgn.Game()
            game.headers['Event'] = v.get('title') or tr('Linea')
            game.headers['Site'] = 'openrepertoire'
            game.headers['White'] = v.get('course') or 'Varie'
            game.headers['Black'] = v.get('chapter') or 'Generale'
            game.headers['Result'] = '*'
            if not strip:
                game.headers['Course'] = v.get('course') or 'Varie'
                game.headers['Chapter'] = v.get('chapter') or 'Generale'
                game.headers['Perspective'] = v.get('perspective') or 'white'
            start_fen = v.get('startFen')
            board = _start_board(start_fen) or chess.Board()
            if start_fen:
                game.setup(board)
            node, ok = game, True
            for m in (v.get('moves') or []):
                try:
                    mv = chess.Move.from_uci(m.get('uci', ''))
                    if mv and mv not in board.legal_moves:   # le mosse nulle "--" passano (prima la variante spariva dall'export)
                        ok = False; break
                    node = node.add_variation(mv)
                    comment = '' if strip else _export_comment(m, board)   # i rami partono da prima della mossa
                    board.push(mv)
                    if comment:
                        _set_node_comment(node, comment)
                except Exception:
                    ok = False; break
            if ok:
                games.append(str(game))

    pgn_text = "\n\n".join(games) + ("\n" if games else "")
    if chapters:
        scope = (course or tr('corso')) + '_' + (sorted(chapters)[0] if len(chapters) == 1 else tr('%dcapitoli') % len(chapters))
    else:
        scope = course or group or (tr('selezione') if ids else tr('tutto'))
    if merge:
        scope += '_' + tr('albero')
    safe = re.sub(r'[^A-Za-z0-9._-]+', '_', scope)[:60]
    fname = "openrepertoire_%s_%s.pgn" % (safe, datetime.now().strftime('%Y%m%d'))
    return Response(pgn_text, mimetype='application/x-chess-pgn',
                    headers={'Content-Disposition': 'attachment; filename="%s"' % fname,
                             'X-Export-Count': str(len(games))})

# ===== Studi Lichess: importa i tuoi studi come corsi, esporta un corso in uno studio nuovo =====
# API di Lichess (verificate sul sorgente di lila): POST /api/study crea lo studio (con un capitolo vuoto),
# POST /api/study/{id}/import-pgn aggiunge un capitolo per game (initial=true toglie quello vuoto), GET
# /api/study/by/{utente} elenca gli studi (NDJSON), GET /api/study/{id}.pgn li esporta. Gli studi privati
# vogliono un token col permesso study:read, scriverli study:write; un token SENZA quel permesso fa
# rifiutare la richiesta (403), quindi senza study:read si chiede da anonimi (solo studi pubblici).
# Limiti di Lichess: 64 capitoli per studio, 3000 mosse e 100 kB di PGN per capitolo, 30 studi al giorno.
LICHESS_HOST = 'https://lichess.org'
STUDY_MAX_CHAPTERS = 64
STUDY_MAX_NODES = 2900      # mosse per capitolo (Lichess: 3000)
STUDY_MAX_PGN = 90000       # caratteri per capitolo (Lichess: 100 000)
STUDY_BATCH_PGN = 300000    # caratteri per richiesta di import (Lichess accetta corpi fino a 512 KiB)
STUDY_ID_RE = re.compile(r'^(?:https?://)?(?:[a-z]+\.)?(?:lichess\.org/study/)?([A-Za-z0-9]{8})(?:[/?#].*)?$')
STUDY_SCOPE_URL = (LICHESS_HOST + '/account/oauth/token/create?scopes[]=study:read&scopes[]=study:write'
                   '&description=openrepertoire')
_token_info_cache = {}

def lichess_api(path, token=None, data=None, method=None, accept='application/json', timeout=30):
    """Chiamata a lichess.org -> risposta (da usare con `with`). Gli errori HTTP salgono."""
    headers = {'Accept': accept}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    return http_get(LICHESS_HOST + path, headers, timeout=timeout, data=data, method=method)

def _study_error(e):
    """Come _net_error, ma 403 qui vuol dire che al token manca il permesso sugli studi."""
    if isinstance(e, urllib.error.HTTPError) and e.code == 403:
        return 'no_scope'
    return _net_error(e)

def lichess_token_info(token):
    """-> ({user, scopes}, None) per il token, ({}, None) se Lichess non lo riconosce, (None, errore) se
       non risponde. POST /api/token/test (corpo: il token) non vuole autenticazione. In cache."""
    if not token:
        return {}, None
    if token in _token_info_cache:
        return _token_info_cache[token], None
    try:
        with http_get(LICHESS_HOST + '/api/token/test', {'Content-Type': 'text/plain', 'Accept': 'application/json'},
                      timeout=15, data=token, method='POST') as r:
            body = json.loads(r.read().decode('utf-8'))
    except Exception as e:
        return None, _net_error(e)
    t = body.get(token) if isinstance(body, dict) else None
    info = {}
    if isinstance(t, dict):
        sc = t.get('scopes') or ''
        sc = sc.split(',') if isinstance(sc, str) else sc
        info = {'user': t.get('userId') or '', 'scopes': sorted(x.strip() for x in sc if x and x.strip())}
    _token_info_cache[token] = info
    return info, None

def _study_token(scope):
    """(token, info, errore): il token solo se ha il permesso `scope`, altrimenti None (richiesta anonima)."""
    tok = lichess_token()
    info, err = lichess_token_info(tok)
    if info is None:
        return None, {}, err
    return (tok if scope in (info.get('scopes') or []) else None), info, None

def study_id_from(s):
    m = STUDY_ID_RE.match((s or '').strip())
    return m.group(1) if m else None

@app.route('/api/lichess/account', methods=['GET'])
def lichess_account():
    """Il token salvato: di chi e', e se puo' leggere/scrivere gli studi (il token resta sul server)."""
    tok = lichess_token()
    if not tok:
        return jsonify({'present': False, 'scope_url': STUDY_SCOPE_URL})
    info, err = lichess_token_info(tok)
    if info is None:
        return jsonify({'present': True, 'error': err, 'scope_url': STUDY_SCOPE_URL})
    sc = info.get('scopes') or []
    return jsonify({'present': True, 'valid': bool(info), 'user': info.get('user') or '',
                    'read': 'study:read' in sc, 'write': 'study:write' in sc, 'scope_url': STUDY_SCOPE_URL})

@app.route('/api/lichess/studies', methods=['GET'])
def lichess_studies():
    """Gli studi dell'utente del token (o di ?user=), i piu' recenti prima. Senza study:read solo i pubblici."""
    tok, info, err = _study_token('study:read')
    if err:
        return jsonify({'success': False, 'error': err})
    user = (request.args.get('user') or info.get('user') or '').strip()
    if not USER_RE.fullmatch(user):
        return jsonify({'success': False, 'error': 'no_token' if not info else tr('Nome utente non valido.')})
    out = []
    try:
        with lichess_api('/api/study/by/%s' % urllib.parse.quote(user), tok, accept='application/x-ndjson') as r:
            for raw in r:
                raw = raw.strip()
                if raw:
                    s = json.loads(raw)
                    out.append({'id': s.get('id'), 'name': s.get('name') or '', 'updated': s.get('updatedAt') or 0})
                    if len(out) >= 300:
                        break
    except Exception as e:
        return jsonify({'success': False, 'error': _study_error(e)})
    out.sort(key=lambda s: -(s['updated'] or 0))
    return jsonify({'success': True, 'user': user, 'private': bool(tok), 'studies': out})

def _fetch_study_pgn(sid, tok, job=None):
    """Il PGN di tutto lo studio (un game per capitolo). Lichess lo manda a pezzi, un capitolo alla volta."""
    q = urllib.parse.urlencode({'clocks': 'false', 'comments': 'true', 'variations': 'true', 'orientation': 'true'})
    parts, n = [], 0
    with lichess_api('/api/study/%s.pgn?%s' % (sid, q), tok, accept='application/x-chess-pgn', timeout=60) as r:
        for raw in r:
            line = raw.decode('utf-8', 'replace')
            parts.append(line)
            if line.startswith('[Event '):
                n += 1
                _tick(job, n)
    return ''.join(parts)

@app.route('/api/lichess/study_import', methods=['POST'])
def lichess_study_import():
    """Uno studio Lichess (link o id) diventa un corso, in background: risponde col job da seguire.
       course vuoto = il nome dello studio; perspective 'auto' = l'orientamento di ogni capitolo;
       tree (di serie) = ogni ramo e' una linea. Le linee gia' presenti non si duplicano."""
    req = request.get_json(silent=True) or {}
    sid = study_id_from(req.get('study'))
    if not sid:
        return jsonify({'success': False, 'error': tr('Link o ID dello studio non valido.')}), 400
    course = (req.get('course') or '').strip()[:120] or None
    perspective = req.get('perspective') if req.get('perspective') in ('white', 'black', 'auto') else 'auto'
    tree = req.get('tree') is not False

    def run(job):
        tok, _, err = _study_token('study:read')
        if err:
            return {'success': False, 'error': err}
        try:
            text = _fetch_study_pgn(sid, tok, job)
        except Cancelled:
            return {'success': False, 'error': 'cancelled'}
        except Exception as e:
            return {'success': False, 'error': _study_error(e)}
        if not text.strip():
            return {'success': False, 'error': 'not_found'}
        with _data_lock:   # job in background: come le route @locked che scrivono repertoire.json
            out = _import_pgn_text(text, course or 'Varie', perspective, tree, course_override=course)
        out.update({'success': True, 'study': sid})
        return out
    job = _start_job('study_import', sid, run)
    return jsonify({'success': True, 'job': _job_view(job)})

def _study_parts(vs):
    """Divide le varianti di un capitolo in pezzi che stanno in un capitolo di studio (mosse e
       dimensione). Ordinate per mosse: le linee vicine condividono l'inizio e restano insieme."""
    parts, cur, nodes, size = [], [], set(), 0
    for v in sorted(vs, key=lambda x: [m.get('uci') or '' for m in x.get('moves') or []]):
        moves = v.get('moves') or []
        ucis = tuple(m.get('uci') or '' for m in moves)

        def cost(have):
            new = [i for i in range(len(ucis)) if ucis[:i + 1] not in have]
            # commento + rami, che nel PGN diventano righe "Altra opzione: ..." del commento (_export_comment)
            return new, sum(12 + len(moves[i].get('comment') or '')
                            + sum(24 + 6 * len(a) for a in moves[i].get('alts') or ()) for i in new)
        new, add = cost(nodes)
        if cur and (len(nodes) + len(new) > STUDY_MAX_NODES or size + add > STUDY_MAX_PGN):
            parts.append(cur)
            cur, nodes, size = [], set(), 0
            new, add = cost(nodes)
        cur.append(v)
        nodes.update(ucis[:i + 1] for i in new)
        size += add
    if cur:
        parts.append(cur)
    return parts

def _study_chapters(selected, one_chapter, strip):
    """[(nome capitolo, PGN)]: un capitolo per capitolo del corso (o per corso, con one_chapter), ad
       albero come l'export "unisci"; ChapterName e Orientation dicono a Lichess nome e scacchiera."""
    out = []
    for (gcourse, gchap, gfen), vs in _export_groups(selected, one_chapter):
        parts = _study_parts(vs)
        for i, part in enumerate(parts):
            name = (gchap if len(parts) == 1 else '%s (%d)' % (gchap, i + 1))[:100]
            game = _tree_game(part, gfen or None, strip)
            game.headers['Event'] = name
            game.headers['Site'] = 'openrepertoire'
            game.headers['White'] = gcourse
            game.headers['Black'] = name
            game.headers['Result'] = '*'
            game.headers['ChapterName'] = name
            game.headers['Orientation'] = part[0].get('perspective') or 'white'
            out.append((name, str(game)))
    return out

def _study_batches(chapters):
    """Capitoli -> richieste di import non troppo grosse."""
    batch, size = [], 0
    for name, text in chapters:
        if batch and size + len(text) > STUDY_BATCH_PGN:
            yield batch
            batch, size = [], 0
        batch.append(text)
        size += len(text)
    if batch:
        yield batch

def _export_study(chapters, base, visibility, tok, job=None):
    """Crea gli studi (piu' di uno se i capitoli superano i 64) e ci carica i capitoli."""
    chunks = [chapters[i:i + STUDY_MAX_CHAPTERS] for i in range(0, len(chapters), STUDY_MAX_CHAPTERS)]
    studies, done = [], 0
    try:
        for n, chunk in enumerate(chunks):
            name = base if len(chunks) == 1 else '%s (%d/%d)' % (base[:90], n + 1, len(chunks))
            form = {'name': name[:100], 'visibility': visibility, 'computer': 'everyone', 'explorer': 'everyone',
                    'cloneable': 'everyone', 'shareable': 'everyone', 'chat': 'member', 'sticky': 'false'}
            with lichess_api('/api/study', tok, data=form, method='POST') as r:
                sid = json.loads(r.read().decode('utf-8'))['id']
            studies.append({'id': sid, 'name': name[:100], 'url': LICHESS_HOST + '/study/' + sid})
            for i, batch in enumerate(_study_batches(chunk)):
                form = {'pgn': '\n\n\n'.join(batch), 'initial': 'true' if i == 0 else 'false', 'sticky': 'false'}
                with lichess_api('/api/study/%s/import-pgn' % sid, tok, data=form, method='POST', timeout=120) as r:
                    res = json.loads(r.read().decode('utf-8'))
                done += len(res.get('chapters') or [])
                _tick(job, done)
                if res.get('error'):
                    return {'success': bool(done), 'studies': studies, 'chapters': done, 'total': len(chapters),
                            'error': str(res['error'])[:200]}
    except Cancelled:
        return {'success': bool(done), 'studies': studies, 'chapters': done, 'total': len(chapters), 'error': 'cancelled'}
    except Exception as e:
        return {'success': bool(done), 'studies': studies, 'chapters': done, 'total': len(chapters), 'error': _study_error(e)}
    return {'success': True, 'studies': studies, 'chapters': done, 'total': len(chapters)}

@app.route('/api/lichess/study_export', methods=['POST'])
def lichess_study_export():
    """Corso / capitoli / varianti scelte (stessa selezione dell'export PGN) -> uno studio Lichess nuovo,
       in background. visibility: private (di serie), unlisted, public. strip: senza commenti."""
    req = request.get_json(silent=True) or {}
    course = (req.get('course') or '').strip() or None
    group = _norm_group(req.get('group'))
    chapters = req.get('chapters') if isinstance(req.get('chapters'), list) else []
    chapters = set(x for x in chapters if isinstance(x, str) and x)
    ids = set(x for x in str(req.get('ids') or '').split(',') if x)
    visibility = req.get('visibility') if req.get('visibility') in ('private', 'unlisted', 'public') else 'private'
    selected = _export_selected(course, group, chapters, ids)
    if not selected:
        return jsonify({'success': False, 'error': tr('Nessuna variante da esportare.')})
    tok, info, err = _study_token('study:write')
    if err:
        return jsonify({'success': False, 'error': err})
    if not tok:
        return jsonify({'success': False, 'error': 'no_scope' if info else 'no_token', 'scope_url': STUDY_SCOPE_URL})
    chs = _study_chapters(selected, bool(req.get('onechapter')), bool(req.get('strip')))
    base = (req.get('name') or '').strip() or course or (group or '').split('/')[-1] or 'OpenRepertoire'
    job = _start_job('study_export', base, lambda j: _export_study(chs, base[:100], visibility, tok, j))
    return jsonify({'success': True, 'job': _job_view(job), 'chapters': len(chs)})

# =====================================================================================
# ===== AREA PERSONALE: le tue partite, l'avversario, i finali (dati in personal.json) =====
# I corsi non si toccano: qui il repertorio si LEGGE (indice _build_index) per confrontarlo con le
# partite giocate davvero. Nelle varianti non finisce nessun testo.

GAME_PLIES = 60          # dell'apertura basta l'inizio: personal.json resta piccolo
MAX_OPPONENTS = 8        # avversari preparati che restano salvati (i piu' recenti)
USER_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_\-]{1,29}')
CC_DRAWS = {'agreed', 'repetition', 'stalemate', 'insufficient', '50move', 'timevsinsufficient'}

def new_srs():
    return {'rep': 0, 'interval': 0, 'ease': 2.5, 'next_review': datetime.now().isoformat()}

def _lichess_record(g, user):
    """Partita dell'export Lichess (NDJSON) -> record compatto dal punto di vista di `user`."""
    if g.get('variant') != 'standard' or g.get('initialFen') or g.get('status') in ('created', 'started', 'aborted', 'noStart'):
        return None
    players, me, color = g.get('players') or {}, user.lower(), None
    for c in ('white', 'black'):
        u = (players.get(c) or {}).get('user') or {}
        if (u.get('id') or (u.get('name') or '').lower()) == me:
            color = c
    if not color:
        return None
    opp = players.get('black' if color == 'white' else 'white') or {}
    sans, ucis, board = [], [], chess.Board()
    for s in (g.get('moves') or '').split()[:GAME_PLIES]:
        try:
            mv = board.parse_san(s)
        except ValueError:
            break
        sans.append(s); ucis.append(mv.uci()); board.push(mv)
    if not ucis:
        return None
    winner = g.get('winner')
    rec = {'site': 'lichess', 'id': g.get('id'), 'url': 'https://lichess.org/%s%s' % (g.get('id'), '/black' if color == 'black' else ''),
            'user': me, 'color': color,
            'opp': (opp.get('user') or {}).get('name') or ('Stockfish %s' % opp['aiLevel'] if opp.get('aiLevel') else '?'),
            'rating': (players.get(color) or {}).get('rating'), 'opp_rating': opp.get('rating'),
            'result': 'draw' if not winner else ('win' if winner == color else 'loss'),
            'speed': g.get('speed') or '', 'rated': bool(g.get('rated')), 'ts': g.get('createdAt') or 0,
            'opening': (g.get('opening') or {}).get('name') or '',
            'uci': ' '.join(ucis), 'san': ' '.join(sans)}
    an = _lichess_analysis(g.get('analysis'), len(ucis), color)
    if an is not None:
        rec['an'] = an
    return rec

AN_KINDS = {'Mistake': 'm', 'Blunder': 'b'}   # le imprecisioni non contano: "dove hai sbagliato davvero"

def _an_cp(e):
    """Valutazione Lichess (centipedoni, punto di vista del Bianco) limitata a +-1000; un matto = +-1000."""
    if not isinstance(e, dict):
        return None
    if isinstance(e.get('eval'), int):
        return max(-1000, min(1000, e['eval']))
    if isinstance(e.get('mate'), int) and e['mate']:
        return 1000 if e['mate'] > 0 else -1000
    return None

def _lichess_analysis(analysis, plies, color):
    """L'analisi del computer di una partita Lichess (campo `analysis` dell'export con evals=true: un
       elemento per semimossa, la valutazione DOPO la mossa; `best` e `judgment` solo sulle mosse
       sbagliate) -> errori e svarioni delle MIE mosse nelle semimosse salvate:
       [[semimossa, 'm'|'b', mossa migliore UCI, valutazione prima, valutazione dopo]].
       None = partita non analizzata; [] = analizzata e senza errori."""
    if not isinstance(analysis, list) or not analysis:
        return None
    mine = 0 if color == 'white' else 1
    out = []
    for i, e in enumerate(analysis[:plies]):
        kind = AN_KINDS.get(((e or {}).get('judgment') or {}).get('name'))
        if kind and i % 2 == mine:
            out.append([i, kind, e.get('best') or '', _an_cp(analysis[i - 1]) if i else 20, _an_cp(e)])
    return out

def _chesscom_record(g, user):
    """Partita dell'archivio mensile Chess.com -> stesso record di _lichess_record."""
    if g.get('rules') != 'chess':
        return None
    setup = g.get('initial_setup') or ''
    if setup and setup.split(' ')[0] != chess.STARTING_BOARD_FEN:
        return None
    me = user.lower()
    w, b = g.get('white') or {}, g.get('black') or {}
    if (w.get('username') or '').lower() == me:
        color, mine, opp = 'white', w, b
    elif (b.get('username') or '').lower() == me:
        color, mine, opp = 'black', b, w
    else:
        return None
    try:
        game = chess.pgn.read_game(io.StringIO(g.get('pgn') or ''))
    except Exception:
        game = None
    if game is None:
        return None
    sans, ucis, board = [], [], game.board()
    for mv in game.mainline_moves():
        if len(ucis) >= GAME_PLIES:
            break
        sans.append(board.san(mv)); ucis.append(mv.uci()); board.push(mv)
    if not ucis:
        return None
    res = mine.get('result')
    # ECOUrl: ".../openings/Sicilian-Defense-Open-Dragon-6...a6-7.Be3" -> "Sicilian Defense Open Dragon"
    eco = re.sub(r'-+', ' ', (game.headers.get('ECOUrl') or '').rstrip('/').split('/')[-1])
    eco = re.split(r'\.\.\.|\s\d+\.', eco)[0].strip()
    return {'site': 'chesscom', 'id': (g.get('url') or '').rstrip('/').split('/')[-1] or g.get('uuid') or '',
            'url': g.get('url') or '', 'user': me, 'color': color,
            'opp': opp.get('username') or '?', 'rating': mine.get('rating'), 'opp_rating': opp.get('rating'),
            'result': 'win' if res == 'win' else ('draw' if res in CC_DRAWS else 'loss'),
            'speed': g.get('time_class') or '', 'rated': bool(g.get('rated')), 'ts': (g.get('end_time') or 0) * 1000,
            'opening': eco, 'uci': ' '.join(ucis), 'san': ' '.join(sans)}

def _opening_family(name):
    """La famiglia di un'apertura: "Sicilian Defense: Alapin" (Lichess) o "Sicilian Defense French
       Variation" (Chess.com, senza i due punti) -> "Sicilian Defense"."""
    name = (name or '').split(':')[0]
    m = re.match(r'(.*?\b(?:Defense|Defence|Opening|Game|Attack|Gambit|System))\b', name)
    return (m.group(1) if m else name).strip()

# ----- Filtri del resoconto: cadenza, periodo, solo valutate -----
SPEEDS = ('bullet', 'blitz', 'rapid', 'classical', 'correspondence')
_SPEED_ALIAS = {'ultraBullet': 'bullet', 'daily': 'correspondence'}   # Lichess / Chess.com -> le 5 classi

def _speed_class(s):
    return _SPEED_ALIAS.get(s, s or '')

def _filter_args(src):
    """speeds ('blitz,rapid' o lista; vuoto = tutte), period (mesi; 0 = tutto), rated (solo valutate)
       -> tupla ordinata, buona come pezzo di chiave di cache."""
    sp = src.get('speeds') or ''
    if isinstance(sp, str):
        sp = sp.split(',')
    speeds = tuple(sorted(set(x for x in sp if x in SPEEDS))) if isinstance(sp, (list, tuple)) else ()
    try:
        months = max(0, min(int(src.get('period') or 0), 240))
    except (TypeError, ValueError):
        months = 0
    rated = src.get('rated') in (True, 1, '1', 'true', 'on')
    if len(speeds) == len(SPEEDS):
        speeds = ()
    return (speeds, months, rated)

def _filter_key(f):
    """Il periodo e' relativo a oggi: la data entra nella chiave di cache."""
    return f + ((datetime.now().strftime('%Y-%m-%d'),) if f[1] else ())

def _apply_filters(games, f):
    """-> (partite che passano i filtri, quante escluse solo perche' non si sa se erano valutate:
       quelle scaricate prima che l'app lo salvasse)."""
    speeds, months, rated = f
    cutoff = (time.time() - months * 30.44 * 86400) * 1000 if months else 0
    out, unknown = [], 0
    for g in games:
        if speeds and _speed_class(g.get('speed')) not in speeds:
            continue
        if cutoff and (g.get('ts') or 0) < cutoff:
            continue
        if rated and not g.get('rated'):
            if 'rated' not in g:
                unknown += 1
            continue
        out.append(g)
    return out, unknown

def _points(result):
    return 1.0 if result == 'win' else (0.5 if result == 'draw' else 0.0)

def _score_fields(b):
    """Punteggio di un gruppo di partite: percentuale dei punti e punti persi (per l'ordinamento)."""
    n = b.get('count') or b.get('games') or 0
    b['score'] = round(100 * b['pts'] / n) if n else None
    b['lost'] = round(n - b['pts'], 1)
    return b

class Cancelled(Exception):
    pass

def _tick(job, n):
    """Avanzamento di un download in background (job puo' essere None); Cancelled se l'utente annulla."""
    if job is not None:
        job['count'] = n
        if job.get('cancel'):
            raise Cancelled()

def fetch_lichess_games(user, max_games, since=None, until=None, job=None, analysed=False):
    """Partite di un utente Lichess, dalla piu' recente. Sono pubbliche: il token, se c'e', alza solo il
       limite di velocita'. since/until (ms, esclusi) = solo le piu' nuove / solo le piu' vecchie.
       evals: l'analisi del computer, solo per le partite analizzate su Lichess (le altre non ce l'hanno);
       analysed=True: solo quelle. Ritorna (record, errore)."""
    params = {'max': max_games, 'moves': 'true', 'opening': 'true', 'clocks': 'false', 'evals': 'true'}
    if analysed:
        params['analysed'] = 'true'
    if since:
        params['since'] = int(since) + 1
    if until:
        params['until'] = int(until) - 1
    url = 'https://lichess.org/api/games/user/%s?%s' % (urllib.parse.quote(user), urllib.parse.urlencode(params))
    tok = lichess_token()
    # Poi senza token: un token scaduto (401) o il limite di Lichess ("una richiesta alla volta",
    # 429) non devono bloccare la funzione.
    attempts = [bool(tok), False]
    err = None
    for i, auth in enumerate(attempts):
        headers = {'Accept': 'application/x-ndjson'}
        if auth:
            headers['Authorization'] = 'Bearer ' + tok
        out = []
        try:
            with http_get(url, headers, timeout=60) as r:
                for raw in r:
                    raw = raw.strip()
                    rec = _lichess_record(json.loads(raw), user) if raw else None
                    if rec:
                        out.append(rec)
                        _tick(job, len(out))
            return out, None
        except Cancelled:
            return out, 'cancelled'
        except urllib.error.HTTPError as e:
            err = _net_error(e)
            if e.code not in (401, 429) or i == len(attempts) - 1:
                return out, err
            if e.code == 429:
                time.sleep(1.5)
        except Exception as e:
            return out, _net_error(e)
    return [], err

def _archive_month(url):   # ".../games/2026/09" -> (2026, 9)
    try:
        y, m = url.rstrip('/').split('/')[-2:]
        return int(y), int(m)
    except ValueError:
        return None

def _ts_month(ts):
    d = datetime.fromtimestamp(ts / 1000)
    return d.year, d.month

def fetch_chesscom_games(user, max_games, since=None, until=None, job=None):
    """Partite Chess.com dagli archivi mensili pubblici, dal mese piu' recente. Con since si leggono solo
       i mesi da quello di since in poi, con until solo da quello di until all'indietro: i mesi gia'
       scaricati non si riscaricano."""
    base = 'https://api.chess.com/pub/player/%s/games/' % urllib.parse.quote(user.lower())
    try:
        with http_get(base + 'archives', timeout=20) as r:
            archives = json.load(r).get('archives') or []
    except Exception as e:
        return [], _net_error(e)
    out = []
    try:
        for aurl in reversed(archives):
            ym = _archive_month(aurl)
            if ym and until and ym > _ts_month(until):
                continue
            if ym and since and ym < _ts_month(since):
                break
            try:
                with http_get(aurl, timeout=30) as r:
                    month = json.load(r).get('games') or []
            except Exception as e:
                return out, _net_error(e)
            for g in reversed(month):
                ts = (g.get('end_time') or 0) * 1000
                if until and ts >= until:
                    continue
                if since and ts <= since:
                    return out, None
                rec = _chesscom_record(g, user)
                if rec:
                    out.append(rec)
                    _tick(job, len(out))
                    if len(out) >= max_games:
                        return out, None
    except Cancelled:
        return out, 'cancelled'
    return out, None

FETCHERS = {'lichess': fetch_lichess_games, 'chesscom': fetch_chesscom_games}

def _fetch_args(req):
    site, user = req.get('site'), (req.get('user') or '').strip()
    if site not in FETCHERS or not USER_RE.fullmatch(user):
        return None
    try:
        n = max(1, min(int(req.get('max') or 300), 3000))
    except (TypeError, ValueError):
        n = 300
    return site, user, n

def _move_label(ply, san):   # partite: sempre dalla posizione iniziale
    return '%d%s%s' % (ply // 2 + 1, '.' if ply % 2 == 0 else '...', san)

def _game_brief(g):
    return {'url': g.get('url'), 'opp': g.get('opp'), 'opp_rating': g.get('opp_rating'), 'result': g.get('result'),
            'speed': g.get('speed'), 'date': datetime.fromtimestamp(g['ts'] / 1000).strftime('%Y-%m-%d') if g.get('ts') else ''}

def _follow(ucis, idx, my_white, keys=None):
    """Segue una partita (mosse UCI dalla posizione iniziale) nell'albero del repertorio.
       -> (esito, ply, chiave, board): 'end' = restando nel repertorio la preparazione e' finita (o la
       partita); 'dev' = qui ho giocato io una mossa fuori repertorio; 'exit' = qui l'avversario ha
       giocato una mossa che il repertorio non copre. board = la posizione a quel ply.
       keys (lista): ci finiscono le chiavi delle posizioni attraversate, keys[i] = prima della mossa i."""
    board = chess.Board()
    children = idx['children']
    for ply, u in enumerate(ucis):
        k = _pos_key(board)
        if keys is not None:
            keys.append(k)
        kids = [x for x in (children.get(k) or ()) if x != '0000']   # la mossa nulla chiude la linea
        if not kids:
            return 'end', ply, k, board
        if u not in kids:
            return ('dev' if board.turn == my_white else 'exit'), ply, k, board
        board.push_uci(u)
    return 'end', len(ucis), None, board

def _lines_through(idx, key, limit=5):
    """Varianti del repertorio che passano dalla posizione: le piu' corte, il cuore della linea."""
    by_var = (idx['reach'].get(key) or {}).get('by_var') or {}
    data = idx['data']
    return sorted(by_var, key=lambda vid: len(data.get(vid, {}).get('moves') or []))[:limit]

def _exit_bucket(exits, idx, k, ucis, sans, ply, board):
    """Un'uscita dal repertorio raggruppata per (posizione, mossa): da qui si prepara la risposta."""
    b = exits.get((k, ucis[ply]))
    if b is None:
        vids = _lines_through(idx, k, 1)
        sample = idx['data'].get(vids[0], {}) if vids else {}
        b = exits[(k, ucis[ply])] = {'ply': ply, 'path': ucis[:ply + 1], 'fen': board.fen(), 'count': 0,
                                     'move': _move_label(ply, sans[ply]), 'games': [],
                                     'course': sample.get('course') or '', 'chapter': sample.get('chapter') or ''}
    return b

def _games_report(games, color):
    """Le partite (giocate col colore `color`) contro il repertorio di quel colore: dove hai deviato tu
       (linee da ripassare) e dove e' uscito l'avversario (risposte da preparare)."""
    idx = _build_index(None, color)
    my_white = (color == 'white')
    devs, exits, depth, other, lines = {}, {}, [], {}, {}
    mine_at, mistakes = {}, {}
    data = idx['data']
    tally = {'games': len(games), 'in_rep': 0, 'covered': 0, 'dev': 0, 'exit': 0,
             'pts': sum(_points(g.get('result')) for g in games), 'analysed': 0, 'mistakes': 0}
    for g in sorted(games, key=lambda x: -(x.get('ts') or 0)):   # i campioni mostrati = i piu' recenti
        ucis, sans = g['uci'].split(), g['san'].split()
        keys = []
        st, ply, k, board = _follow(ucis, idx, my_white, keys)
        pts = _points(g.get('result'))
        if st == 'end' and ply == 0:
            continue                       # mai entrata nel repertorio di questo colore
        if st == 'dev' and ply == 0:       # un'altra prima mossa: un'altra apertura, non una linea dimenticata
            lab = _move_label(0, sans[0])
            other[lab] = other.get(lab, 0) + 1
            continue
        tally['in_rep'] += 1
        depth.append(ply)
        _tally_my_moves(mine_at, idx, keys, ucis, sans, my_white, g, pts)
        if 'an' in g and not (st == 'end' and k is None):   # finita dentro la preparazione: niente "dopo"
            tally['analysed'] += 1
            if _first_mistake(mistakes, g, ucis, sans, ply):
                tally['mistakes'] += 1
        # la linea del repertorio giocata: quella che finisce nell'ultima posizione in repertorio,
        # altrimenti la piu' corta che ci passa
        lk = k if k is not None else _pos_key(board)
        vids = (idx['ends'].get(lk) or [])[:1] or _lines_through(idx, lk, 1)
        if vids:
            ln = lines.get(vids[0])
            if ln is None:
                v = data.get(vids[0], {})
                ln = lines[vids[0]] = {'id': vids[0], 'title': v.get('title', ''), 'course': v.get('course', ''),
                                       'chapter': v.get('chapter', ''), 'games': 0, 'win': 0, 'draw': 0, 'loss': 0,
                                       'pts': 0.0, 'full': 0, 'plies': len(v.get('moves') or []),
                                       'path': None if v.get('startFen') else [m.get('uci') for m in v.get('moves') or []]}
            ln['games'] += 1
            ln[g.get('result') if g.get('result') in ('win', 'draw', 'loss') else 'loss'] += 1
            ln['pts'] += pts
            if st == 'end' and k is not None:   # arrivata fino alla fine della preparazione
                ln['full'] += 1
        if st == 'end':
            tally['covered'] += 1
            continue
        tally[st] += 1
        if st == 'dev':
            b = devs.get(k)
            if b is None:
                kids = idx['children'].get(k) or {}
                b = devs[k] = {'ply': ply, 'path': ucis[:ply], 'fen': board.fen(), 'count': 0, 'played': {},
                               'expected': [_move_label(ply, c['san']) for x, c in kids.items() if x != '0000'],
                               'games': [], 'var_ids': _lines_through(idx, k)}
            lab = _move_label(ply, sans[ply])
            b['played'][lab] = b['played'].get(lab, 0) + 1
        else:
            b = _exit_bucket(exits, idx, k, ucis, sans, ply, board)
            if ply + 1 < len(ucis):        # la tua risposta nella partita: da aggiungere con un clic
                rp = b.setdefault('replies', {}).setdefault(ucis[ply + 1], {
                    'uci': ucis[ply + 1], 'move': _move_label(ply + 1, sans[ply + 1]), 'count': 0, 'pts': 0.0})
                rp['count'] += 1
                rp['pts'] += pts
        b['count'] += 1
        b['pts'] = b.get('pts', 0.0) + pts
        if len(b['games']) < 5:
            b['games'].append(_game_brief(g))
    for b in devs.values():
        b['played'] = [{'move': m, 'count': n} for m, n in sorted(b['played'].items(), key=lambda kv: -kv[1])]
        _score_fields(b)
    for b in exits.values():
        _score_fields(b)
        b['replies'] = [_score_fields(rp) for rp in sorted((b.get('replies') or {}).values(),
                                                           key=lambda x: (-x['count'], -x['pts']))[:3]]
    for ln in lines.values():
        _score_fields(ln)
    tally['avg_ply'] = round(sum(depth) / len(depth), 1) if depth else 0
    tally['score'] = round(100 * tally['pts'] / len(games)) if games else None
    # liste complete: l'ordinamento (frequenza o punti persi) e il taglio li fa _report_view
    return {'tally': tally, 'devs': list(devs.values()), 'exits': list(exits.values()),
            'lines': sorted(lines.values(), key=lambda x: (-x['games'], x['title']))[:60],
            'other': [{'move': m, 'count': n} for m, n in sorted(other.items(), key=lambda kv: -kv[1])],
            'good_devs': _good_devs(mine_at, idx),
            'mistakes': sorted(mistakes.values(), key=lambda b: (-b['count'], -b['drop'], b['ply']))[:40]}

# ----- Dalle partite al repertorio: deviazioni che rendono, primo errore dopo la teoria -----
GOOD_DEV_MIN = 3        # partite minime con la tua mossa fuori repertorio prima di proporla
GOOD_DEV_MARGIN = 10    # punti percentuali in piu' della mossa del repertorio, dalla stessa posizione
MISTAKE_WINDOW = 16     # semimosse dopo la fine della preparazione in cui si cerca il primo errore

def _tally_my_moves(mine_at, idx, keys, ucis, sans, my_white, g, pts):
    """Per ogni posizione del repertorio in cui toccava a me: quale mossa ho giocato e con che risultato
       (mossa del repertorio o no). Serve a confrontare una deviazione con la linea "ufficiale"."""
    children = idx['children']
    for i, k in enumerate(keys):
        if i >= len(ucis) or (i % 2 == 0) != my_white:
            continue
        kids = [x for x in (children.get(k) or ()) if x != '0000']
        if not kids:
            continue
        pos = mine_at.get(k)
        if pos is None:
            pos = mine_at[k] = {'ply': i, 'path': ucis[:i], 'moves': {}}
        m = pos['moves'].get(ucis[i])
        if m is None:
            m = pos['moves'][ucis[i]] = {'uci': ucis[i], 'move': _move_label(i, sans[i]), 'count': 0, 'pts': 0.0,
                                         'games': []}
        m['count'] += 1
        m['pts'] += pts
        if ucis[i] not in kids and len(m['games']) < 5:
            m['games'].append(_game_brief(g))

def _good_devs(mine_at, idx):
    """Le tue mosse fuori repertorio giocate almeno GOOD_DEV_MIN volte che fanno almeno il 50% e
       GOOD_DEV_MARGIN punti percentuali in piu' della mossa del repertorio (60% se quella non l'hai mai
       giocata): candidate da aggiungere. Solo una segnalazione, il repertorio non cambia."""
    out = []
    for k, pos in mine_at.items():
        kids = {u: c for u, c in (idx['children'].get(k) or {}).items() if u != '0000'}
        rep = [m for u, m in pos['moves'].items() if u in kids]
        rep_n = sum(m['count'] for m in rep)
        rep_score = 100 * sum(m['pts'] for m in rep) / rep_n if rep_n else None
        for u, m in pos['moves'].items():
            if u in kids or m['count'] < GOOD_DEV_MIN:
                continue
            score = 100 * m['pts'] / m['count']
            if score < (60 if rep_score is None else max(50, rep_score + GOOD_DEV_MARGIN)):
                continue
            board = chess.Board()
            for x in pos['path']:
                board.push_uci(x)
            ply = pos['ply']
            out.append({'ply': ply, 'path': pos['path'], 'fen': board.fen(), 'uci': u, 'move': m['move'],
                        'count': m['count'], 'score': round(score), 'games': m['games'],
                        'gain': round(m['count'] * (score - (50 if rep_score is None else rep_score)) / 100, 1),
                        'rep_count': rep_n, 'rep_score': None if rep_score is None else round(rep_score),
                        'expected': [_move_label(ply, c['san']) for c in kids.values()]})
    return sorted(out, key=lambda x: (-x['gain'], -x['count'], x['ply']))[:20]

def _first_mistake(mistakes, g, ucis, sans, left):
    """Il primo errore o svarione (analisi Lichess) delle tue mosse entro MISTAKE_WINDOW semimosse da
       `left`, dove la partita e' uscita dalla preparazione; raggruppato per (posizione, mossa).
       -> True se c'e'."""
    a = next((x for x in g.get('an') or () if left <= x[0] < left + MISTAKE_WINDOW and x[0] < len(ucis)), None)
    if a is None:
        return False
    ply, kind, best, before, after = (list(a) + [None] * 5)[:5]
    board = chess.Board()
    for x in ucis[:ply]:
        board.push_uci(x)
    key = (_pos_key(board), ucis[ply])
    b = mistakes.get(key)
    if b is None:
        best_lab, best_uci = '', ''
        try:
            mv = chess.Move.from_uci(best) if best else None
            if mv and mv in board.legal_moves:
                best_lab, best_uci = _move_label(ply, board.san(mv)), best
        except ValueError:
            pass
        b = mistakes[key] = {'ply': ply, 'path': ucis[:ply], 'fen': board.fen(), 'uci': ucis[ply],
                             'move': _move_label(ply, sans[ply]), 'best': best_lab, 'best_uci': best_uci,
                             'theory': ucis[:left], 'after': (ply - left) // 2 + 1,
                             'before': before, 'after_eval': after, 'count': 0, 'blunders': 0,
                             'drop': 0, 'games': []}
    b['count'] += 1
    b['blunders'] += kind == 'b'
    if isinstance(before, int) and isinstance(after, int):   # quanto hai perso, dal tuo punto di vista
        b['drop'] = max(b['drop'], (before - after) * (1 if g.get('color') == 'white' else -1))
    if len(b['games']) < 5:
        b['games'].append(_game_brief(g))
    return True

def _report_view(r, sort):
    """Ordina e taglia deviazioni e uscite: 'freq' = le piu' frequenti, 'loss' = dove perdi piu' punti."""
    if sort == 'loss':
        key = lambda b: (-b['lost'], -b['count'], b['ply'])
    else:
        key = lambda b: (-b['count'], b['ply'])
    out = dict(r)
    out['devs'] = sorted(r['devs'], key=key)[:60]
    out['exits'] = sorted(r['exits'], key=key)[:60]
    return out

_gidx_cache = {}   # (firma del file, chi, colore, account) -> indice delle posizioni di quelle partite

def _games_index(games, ckey):   # games: lista, o funzione che la carica (solo se serve)
    """(ply, posizione) -> {uci: mosse giocate con i risultati}. Ogni partita si rigioca UNA volta sola,
       poi ogni clic sull'albero e' una lettura (prima a ogni clic si rigiocavano tutte le partite).
       ckey = chiave di cache, con la firma di games.json: un download nuovo la cambia."""
    idx = _gidx_cache.get(ckey) if ckey else None
    if idx is not None:
        return idx
    idx = {}
    for g in (games() if callable(games) else games):
        ucis, sans = g['uci'].split(), g['san'].split()
        if g['result'] == 'draw':
            col = 'draws'
        else:
            col = 'white' if (g['result'] == 'win') == (g['color'] == 'white') else 'black'
        b = chess.Board()
        for n, (u, san) in enumerate(zip(ucis, sans)):
            moves = idx.setdefault((n, _pos_key(b)), {})
            m = moves.get(u)
            if m is None:
                m = moves[u] = {'uci': u, 'san': san, 'games': 0, 'white': 0, 'draws': 0, 'black': 0}
            m['games'] += 1
            m[col] += 1
            try:
                b.push(chess.Move.from_uci(u))
            except ValueError:
                break
    if ckey:
        if len(_gidx_cache) >= 12:
            _gidx_cache.clear()
        _gidx_cache[ckey] = idx
    return idx

def _games_tree(games, path, rep_color, ckey=None):
    """Mosse giocate nelle partite dalla posizione dopo `path` (anche per trasposizione, a parita' di
       mosse), con i risultati, piu' le mosse del repertorio `rep_color` da quella posizione."""
    board, applied = chess.Board(), []
    for u in path:
        try:
            board.push_uci(u)
        except ValueError:
            break
        applied.append(u)
    moves = _games_index(games, ckey).get((len(applied), _pos_key(board))) or {}
    return {'fen': board.fen(), 'path': applied, 'turn': 'w' if board.turn else 'b',
            'mine': board.turn == (rep_color == 'white'),
            'moves': sorted((dict(m) for m in moves.values()), key=lambda m: -m['games']),
            'rep': _rep_moves(board, rep_color)}

def _opponent_report(games, my_color):
    """L'avversario col colore opposto al mio: dove le sue partite escono dal MIO repertorio
       (risposte da preparare) e quali mie linee servono davvero contro di lui."""
    opp_color = 'black' if my_color == 'white' else 'white'
    gs = [g for g in games if g.get('color') == opp_color]
    score, openings = {'win': 0, 'draw': 0, 'loss': 0}, {}
    for g in gs:
        score[g['result']] += 1
        fam = _opening_family(g.get('opening'))
        if fam:
            openings[fam] = openings.get(fam, 0) + 1
    idx = _build_index(None, my_color)
    cov = {'covered': 0, 'exit': 0, 'dev': 0, 'out': 0}
    exits, reached = {}, {}
    for g in sorted(gs, key=lambda x: -(x.get('ts') or 0)):
        ucis, sans = g['uci'].split(), g['san'].split()
        st, ply, k, board = _follow(ucis, idx, my_color == 'white')
        if ply == 0 and st != 'exit':      # i suoi avversari hanno aperto in un altro modo: non dice nulla
            cov['out'] += 1
            continue
        cov['covered' if st == 'end' else st] += 1
        if k is not None:
            reached.setdefault(k, [0, ply])[0] += 1
        if st == 'exit':
            b = _exit_bucket(exits, idx, k, ucis, sans, ply, board)
            b['count'] += 1
            b['pts'] = b.get('pts', 0.0) + _points(g.get('result'))   # i punti sono suoi
            if len(b['games']) < 5:
                b['games'].append(_game_brief(g))
    for b in exits.values():
        _score_fields(b)
    return {'games': len(gs), 'score': score, 'coverage': cov,
            'openings': [{'name': n, 'count': c} for n, c in sorted(openings.items(), key=lambda kv: -kv[1])[:6]],
            'exits': sorted(exits.values(), key=lambda b: (-b['count'], b['ply']))[:40], 'lines': _review_lines(idx, reached)}

def _review_lines(idx, reached):
    """Linee da ripassare: dalle posizioni del mio repertorio dove le sue partite arrivano piu' spesso e
       piu' a fondo. Dove la mia preparazione finisce, le linee che finiscono li'; altrove le piu' corte."""
    data, lines, seen = idx['data'], [], set()
    for k, (cnt, ply) in sorted(reached.items(), key=lambda kv: -(kv[1][0] * (kv[1][1] + 1))):
        for vid in ((idx['ends'].get(k) or [])[:3] or _lines_through(idx, k, 2)):
            if vid in seen or vid not in data:
                continue
            seen.add(vid)
            lines.append({'id': vid, 'title': data[vid].get('title', ''), 'course': data[vid].get('course', ''),
                          'count': cnt, 'ply': ply})
        if len(lines) >= 25:
            break
    return lines[:25]

def _accounts_arg(v):
    """account: una chiave 'sito:utente', piu' chiavi separate da virgola o una lista; vuoto = tutti."""
    if isinstance(v, str):
        v = v.split(',')
    return tuple(sorted(set(x for x in v if isinstance(x, str) and ':' in x))) if isinstance(v, (list, tuple)) else ()

def _games_of(gd, color, accounts=(), f=None):
    """Le tue partite di un colore, degli account scelti, filtrate -> (partite, escluse per 'rated' ignoto)."""
    if isinstance(accounts, str):
        accounts = _accounts_arg(accounts)
    gs = [g for g in gd['games'].values()
          if g.get('color') == color and (not accounts or g['site'] + ':' + g['user'] in accounts)]
    return _apply_filters(gs, f) if f else (gs, 0)

def _color_arg(v):
    return v if v in ('white', 'black') else 'white'

_report_cache = {}

def _cached_report(ckey, fn):
    """Resoconti (partite contro repertorio): si ricalcolano solo se cambiano le partite (firma di
       games.json) o il repertorio (firma di repertoire.json), entrambe dentro ckey."""
    r = _report_cache.get(ckey)
    if r is None:
        r = fn()
        if len(_report_cache) >= 24:
            _report_cache.clear()
        _report_cache[ckey] = r
    return r

# ----- Download in background: la richiesta torna subito, il client chiede l'avanzamento -----
_jobs = {}

def _start_job(kind, key, fn):
    """Avvia fn(job) in un thread. Un solo download alla volta per (tipo, account): se c'e' gia', e' quello."""
    for j in _jobs.values():
        if j['kind'] == kind and j['key'] == key and j['state'] == 'running':
            return j
    for jid in [k for k, j in _jobs.items() if j['state'] != 'running'][:-20]:
        del _jobs[jid]   # i finiti restano un po', per l'ultima lettura del client
    job = {'id': secrets.token_hex(8), 'kind': kind, 'key': key, 'state': 'running', 'count': 0,
           'cancel': False, 'result': None}
    _jobs[job['id']] = job

    def run():
        try:
            job['result'] = fn(job)
        except Exception as e:   # mai un job "running" per sempre
            job['result'] = {'success': False, 'error': _net_error(e)}
        job['state'] = 'done'
    threading.Thread(target=run, daemon=True).start()
    return job

def _job_view(job):
    return {'id': job['id'], 'state': job['state'], 'count': job['count'], 'phase': job.get('phase'),
            'result': job['result']}

# ----- Copertura del repertorio: dove studiare dopo -----
# Si segue il TUO repertorio con le risposte dell'avversario nelle proporzioni del database Lichess (maestri
# o online): partendo dalle posizioni dove arrivi piu' spesso, una richiesta all'explorer per ognuna dove
# tocca all'avversario. Una sua risposta giocata spesso a cui non hai una mossa preparata e' un buco; il
# peso di un buco e' quante delle tue partite ci passano (probabilita' di arrivarci x frequenza della mossa).
COVERAGE_MAX = 30          # posizioni interrogate (una richiesta ciascuna)
COVERAGE_MIN_SHARE = 0.02  # risposte giocate meno del 2% in quella posizione: non sono buchi da elencare

def coverage_report(scope, persp, db, params, token, job=None):
    import heapq
    idx = _build_index(scope, persp)
    children, own = idx['children'], persp == 'white'
    gaps, seen, asked = [], set(), 0
    mass = {'ends': 0.0, 'gaps': 0.0, 'rest': 0.0, 'minor': 0.0}
    heap, tie = [(-1.0, 0, [], chess.Board())], 0
    while heap:
        negp, _, path, board = heapq.heappop(heap)
        prob, k = -negp, _pos_key(board)
        if k in seen:            # trasposizione: gia' contata dall'altra strada (la piu' frequente)
            continue
        seen.add(k)
        kids = {u: c for u, c in (children.get(k) or {}).items() if u != '0000'}
        if not kids:
            mass['ends'] += prob   # fine delle tue linee: fin qui sei coperto
            continue
        if board.turn == own:      # tocca a te: segui le tue mosse (se ne hai due, meta' e meta')
            for u in kids:
                nb = board.copy(stack=False)
                nb.push_uci(u)
                tie += 1
                heapq.heappush(heap, (-prob / len(kids), tie, path + [u], nb))
            continue
        if asked >= COVERAGE_MAX:
            mass['rest'] += prob
            continue
        body, err = explorer_get(db, dict(params, fen=board.fen(), moves=20, topGames=0, recentGames=0), token)
        asked += 1
        _tick(job, asked)
        if err:
            if asked == 1:
                return {'success': False, 'error': err}
            mass['rest'] += prob
            continue
        moves = _explorer_moves(board, body)
        total = sum(m['games'] for m in moves)
        if not total:              # nel database nessuno arriva qui: niente da coprire
            mass['ends'] += prob
            continue
        for m in moves:
            share = m['games'] / total
            if m['uci'] in kids:
                nb = board.copy(stack=False)
                nb.push_uci(m['uci'])
                tie += 1
                heapq.heappush(heap, (-prob * share, tie, path + [m['uci']], nb))
            elif share >= COVERAGE_MIN_SHARE:
                mass['gaps'] += prob * share
                gaps.append({'path': path, 'fen': board.fen(), 'uci': m['uci'], 'san': m['san'], 'share': round(100 * share, 1),
                             'weight': round(100 * prob * share, 2), 'games': m['games']})
            else:
                mass['minor'] += prob * share
    for g in gaps:
        g['line'] = _san_line(g['path'])
    gaps.sort(key=lambda g: -g['weight'])
    return {'success': True, 'gaps': gaps[:25], 'gaps_total': len(gaps), 'asked': asked, 'max': COVERAGE_MAX,
            'covered': round(100 * mass['ends']), 'uncovered': round(100 * (mass['gaps'] + mass['minor'])),
            'rest': round(100 * mass['rest'])}

def _san_line(path):
    """'1. e4 c5 2. Nf3' dalle mosse UCI dalla posizione iniziale."""
    board, out = chess.Board(), []
    for u in path:
        mv = chess.Move.from_uci(u)
        if board.turn == chess.WHITE:
            out.append('%d.' % board.fullmove_number)
        out.append(board.san(mv))
        board.push(mv)
    return ' '.join(out)

@app.route('/api/coverage', methods=['POST'])
def api_coverage():
    """Avvia il calcolo della copertura (in background: /api/jobs/<id>). {perspective, course?, group?,
       db: masters|lichess, speeds?, ratings?, since?}"""
    req = request.get_json(silent=True) or {}
    token = lichess_token()
    if not token:
        return jsonify({'error': 'no_token'})
    persp = _color_arg(req.get('perspective'))
    db = req.get('db') if req.get('db') in ('masters', 'lichess') else 'lichess'
    params = {'since': str(req['since'])} if req.get('since') else {}
    if db == 'lichess':   # cadenze ed Elo valgono solo per il database online
        params.update({k: str(req[k]) for k in ('speeds', 'ratings') if req.get(k)})
    scope = course_scope(req.get('course'), req.get('group'))
    key = (persp, db, tuple(sorted(params.items())), req.get('course') or '', req.get('group') or '')
    job = _start_job('coverage', key, lambda job: coverage_report(scope, persp, db, params, token, job))
    return jsonify(_job_view(job))

@app.route('/api/jobs/<jid>', methods=['GET'])
def job_status(jid):
    job = _jobs.get(jid)
    if not job:
        return jsonify({'error': 'not_found'}), 404
    return jsonify(_job_view(job))

@app.route('/api/jobs/<jid>/cancel', methods=['POST'])
def job_cancel(jid):
    job = _jobs.get(jid)
    if not job:
        return jsonify({'error': 'not_found'}), 404
    job['cancel'] = True
    return jsonify({'success': True})

@app.route('/api/personal/state', methods=['GET'])
def personal_state():
    gd = load_games()
    by_color, by_speed = {'white': 0, 'black': 0}, {}
    for g in gd['games'].values():
        by_color[g['color']] = by_color.get(g['color'], 0) + 1
        sp = _speed_class(g.get('speed'))
        by_speed[sp] = by_speed.get(sp, 0) + 1
    opps = sorted(gd['opponents'].items(), key=lambda kv: kv[1].get('fetched') or '', reverse=True)
    running = [_job_view(j) for j in _jobs.values() if j['state'] == 'running']
    return jsonify({'accounts': sorted(gd['accounts'].values(), key=lambda a: (a['site'], a['user'])),
                    'games': len(gd['games']), 'by_color': by_color, 'by_speed': by_speed, 'jobs': running,
                    'opponents': [{'key': k, 'name': o.get('name'), 'site': o.get('site'), 'n': len(o.get('games') or []),
                                   'fetched': o.get('fetched'), 'also': o.get('also')} for k, o in opps]})

SYNC_NEW_CAP = 3000   # partite nuove in un aggiornamento: oltre, last_ts non avanza e il prossimo continua

def _sync_account(site, user, n, mode, job=None):
    """Scarica le partite di un tuo account in games.json.
       mode 'new' (di serie): solo quelle dopo l'ultima scaricata; al primo download le ultime n.
       mode 'older': n partite prima della piu' vecchia gia' scaricata.
       mode 'full': le ultime n, come prima (doppioni scartati).
       mode 'analysed' (solo Lichess): le ultime n partite analizzate dal computer, per completare
       l'analisi di quelle gia' scaricate (fatta analizzare dopo il download); non ne aggiunge.
       last_ts (da dove riparte 'new') avanza solo se il download e' arrivato fino in fondo: se si
       interrompe (errore, annullato, troppe partite) il prossimo aggiornamento riprende il buco."""
    key = site + ':' + user.lower()
    acc = load_games()['accounts'].get(key) or {}
    since = until = None
    if mode == 'older' and acc.get('first_ts'):
        until = acc['first_ts']
    elif mode == 'new' and acc.get('last_ts'):
        since, n = acc['last_ts'], SYNC_NEW_CAP
    if mode == 'analysed':
        recs, err = FETCHERS[site](user, n, job=job, analysed=True)
    else:
        recs, err = FETCHERS[site](user, n, since=since, until=until, job=job)
    if err and not recs:
        return {'success': False, 'error': err}
    with _games_lock:
        gd = load_games()
        added = updated = 0
        for r in recs:
            gid = site + ':' + r['id']
            old_g = gd['games'].get(gid)
            if old_g is None:
                if mode != 'analysed':   # nessun buco tra first_ts e last_ts: le nuove solo dai download normali
                    gd['games'][gid] = r
                    added += 1
                continue
            if 'rated' not in old_g and 'rated' in r:   # scaricata prima che si salvasse: si completa
                old_g['rated'] = r['rated']
            if 'an' in r and old_g.get('an') != r['an']:   # analizzata su Lichess dopo il download
                old_g['an'] = r['an']
                updated += 1
        if mode == 'analysed':
            save_games(gd)
            return {'success': True, 'added': 0, 'updated': updated, 'count': len(recs), 'error': err}
        mine = [g['ts'] for g in gd['games'].values() if g['site'] == site and g['user'] == user.lower()]
        old = gd['accounts'].get(key) or {}
        complete = not err and len(recs) < n
        last_ts = old.get('last_ts')
        if mode == 'new' and not err and (since is None or complete):
            last_ts = max(mine, default=None)   # al primo download: la piu' recente delle n
        elif mode == 'full' and not err:
            last_ts = max([last_ts or 0] + [r['ts'] for r in recs]) or None
        new = {'key': key, 'site': site, 'user': user.lower(), 'name': user, 'count': len(mine),
               'last_ts': last_ts, 'first_ts': min(mine, default=None),
               'all': old.get('all', False) or (mode == 'older' and complete) or (not since and not until and complete),
               'synced': datetime.now().isoformat(timespec='seconds')}
        gd['accounts'][key] = new
        save_games(gd)
    return {'success': True, 'added': added, 'updated': updated, 'count': len(mine), 'all': new['all'], 'error': err}

@app.route('/api/games/sync', methods=['POST'])
def games_sync():
    """Scarica le TUE partite (Lichess o Chess.com) in background: risponde subito con il job da
       seguire su /api/jobs/<id>. mode: new (solo le nuove, di serie), older (piu' vecchie), full."""
    req = request.get_json(silent=True) or {}
    args = _fetch_args(req)
    if not args:
        return jsonify({'success': False, 'error': tr('Nome utente non valido.')}), 400
    site, user, n = args
    mode = req.get('mode') or ('full' if req.get('full') else 'new')
    if mode not in ('new', 'older', 'full', 'analysed') or (mode == 'analysed' and site != 'lichess'):
        mode = 'new'
    job = _start_job('sync', site + ':' + user.lower(), lambda j: _sync_account(site, user, n, mode, j))
    return jsonify({'success': True, 'job': _job_view(job)})

@app.route('/api/games/remove', methods=['POST'])
def games_remove():
    key = (request.get_json(silent=True) or {}).get('key')
    with _games_lock:
        gd = load_games()
        if key not in gd['accounts']:
            return jsonify({'success': False, 'error': tr('Account non trovato.')}), 404
        site, user = key.split(':', 1)
        gd['games'] = {k: g for k, g in gd['games'].items() if not (g['site'] == site and g['user'] == user)}
        del gd['accounts'][key]
        save_games(gd)
    return jsonify({'success': True})

@app.route('/api/games/report', methods=['GET'])
def games_report():
    """Resoconto delle tue partite. Filtri: account (uno o piu'), speeds, period, rated; sort freq|loss."""
    a = request.args
    color, accounts, f = _color_arg(a.get('color')), _accounts_arg(a.get('account') or ''), _filter_args(a)
    ckey = ('mine', _file_sig(GAMES_FILE), _file_sig(DATA_FILE), color, accounts, _filter_key(f))

    def build():
        gs, unknown = _games_of(load_games(), color, accounts, f)
        r = _games_report(gs, color)
        r['tally']['rated_unknown'] = unknown
        return r
    return jsonify(_report_view(_cached_report(ckey, build), a.get('sort')))

@app.route('/api/games/tree', methods=['POST'])
def games_tree():
    req = request.get_json(silent=True) or {}
    color, accounts, f = _color_arg(req.get('color')), _accounts_arg(req.get('account') or ''), _filter_args(req)
    path = req.get('path') if isinstance(req.get('path'), list) else []
    ckey = ('mine', _file_sig(GAMES_FILE), color, accounts, _filter_key(f))
    return jsonify(_games_tree(lambda: _games_of(load_games(), color, accounts, f)[0], path, color, ckey))

def _tail_label(sans):   # le ultime due mosse col numero, come pxTail: "5.Nf3 Nc6" / "5...Nc6 6.O-O"
    out = []
    for i in range(max(0, len(sans) - 2), len(sans)):
        out.append(_move_label(i, sans[i]) if (i % 2 == 0 or not out) else sans[i])
    return ' '.join(out)

@app.route('/api/games/add_line', methods=['POST'])
def games_add_line():
    """Dalle tue partite al repertorio con un clic: la linea `path` (dalla posizione iniziale, l'ultima
       mossa e' tua) finisce nel corso scelto, come in Costruisci (extend: allunga una linea dello
       stesso corso invece di lasciarla come doppione). Titolo e capitolo vengono dall'apertura delle
       partite e dal repertorio; nelle mosse nessun commento."""
    req = request.get_json(silent=True) or {}
    color = _color_arg(req.get('color'))
    path = req.get('path') if isinstance(req.get('path'), list) else []
    course = (req.get('course') or '').strip()[:120] or 'Il mio repertorio'
    board, sans = chess.Board(), []
    for u in path:
        try:
            mv = chess.Move.from_uci(u if isinstance(u, str) else '')
        except ValueError:
            mv = None
        if not mv or mv not in board.legal_moves:
            return jsonify({'success': False, 'error': tr('Dati non validi.')}), 400
        sans.append(board.san(mv))
        board.push(mv)
    if not path or (len(path) % 2 == 1) != (color == 'white'):   # la linea finisce con una tua mossa
        return jsonify({'success': False, 'error': tr('Dati non validi.')}), 400
    # apertura: il nome piu' frequente tra le tue partite che passano di qui
    prefix, names = ' '.join(path), {}
    for g in load_games()['games'].values():
        if g.get('color') == color and g.get('opening') and (g['uci'] + ' ').startswith(prefix + ' '):
            names[g['opening']] = names.get(g['opening'], 0) + 1
    opening = max(names, key=names.get) if names else ''
    # capitolo: quello della linea del repertorio da cui esci (il suo corso, se finisce in un altro corso)
    # (un'altra prima mossa = un'altra apertura: niente capitolo dal repertorio)
    idx, b2, last = _build_index(None, color), chess.Board(), None
    for i, u in enumerate(path):
        k = _pos_key(b2)
        if u not in (idx['children'].get(k) or {}):
            last = k if (i and idx['children'].get(k)) else last
            break
        last = k
        b2.push_uci(u)
    chapter = ''
    vids = _lines_through(idx, last, 1) if last is not None else []
    if vids:
        v = idx['data'].get(vids[0], {})
        chapter = v.get('chapter', '') if (v.get('course') or 'Varie') == course else v.get('course', '')
    chapter = chapter or _opening_family(opening) or 'Generale'
    with _data_lock:
        out, code = _save_line({'title': (opening or 'Linea') + ' · ' + _tail_label(sans), 'course': course,
                                'chapter': chapter, 'perspective': color, 'extend': True,
                                'moves': [{'uci': u, 'comment': ''} for u in path]})
    if code == 409:   # c'e' gia', identica: per chi la aggiunge da qui non e' un errore
        out = {'success': True, 'id': out.get('existingId'), 'existing': True}
        code = 200
    out['course'] = course
    return jsonify(out), code

OPP_CAP = 3000   # partite tenute per avversario (le piu' recenti)

def _fetch_opponent(site, user, n, refresh, job=None):
    """Scarica le partite pubbliche dell'avversario. Se e' gia' salvato, "riscarica" prende solo le
       partite nuove e le aggiunge (prima ripartiva da zero)."""
    key = site + ':' + user.lower()
    o = load_games()['opponents'].get(key)
    since = max((g.get('ts') or 0 for g in o['games']), default=None) if (o and refresh and o.get('games')) else None
    recs, err = FETCHERS[site](user, SYNC_NEW_CAP if since else n, since=since, job=job)
    if err and not recs:
        return {'success': False, 'error': err}
    with _games_lock:
        gd = load_games()
        old = gd['opponents'].get(key) if since else None
        games = recs
        if old:
            have = set(g.get('id') for g in recs)
            games = sorted(recs + [g for g in old.get('games') or [] if g.get('id') not in have],
                           key=lambda g: -(g.get('ts') or 0))[:OPP_CAP]
        also = (gd['opponents'].get(key) or {}).get('also')
        gd['opponents'][key] = {'site': site, 'user': user.lower(), 'name': user, 'games': games,
                                'fetched': datetime.now().isoformat(timespec='seconds')}
        if also:
            gd['opponents'][key]['also'] = also
        for k in sorted(gd['opponents'], key=lambda k: gd['opponents'][k].get('fetched') or '')[:-MAX_OPPONENTS]:
            del gd['opponents'][k]
        save_games(gd)
    return {'success': True, 'added': len(recs), 'count': len(games), 'error': err}

def _opp_accounts(req):
    """L'avversario: un account, o due (lo stesso giocatore su Lichess e Chess.com) -> [(sito, utente, n)].
       None se un nome non e' valido."""
    a = _fetch_args(req)
    if not a:
        return None
    out = [a]
    if (req.get('user2') or '').strip():
        b = _fetch_args({'site': req.get('site2'), 'user': req.get('user2'), 'max': req.get('max')})
        if not b:
            return None
        if (b[0], b[1].lower()) != (a[0], a[1].lower()):
            out.append(b)
    return out

def _opp_keys(v):
    """'lichess:rossi' o 'lichess:rossi,chesscom:rossi78' -> tupla di chiavi."""
    return tuple(x for x in str(v or '').split(',') if ':' in x)[:2]

def _link_opponents(keys):
    """Due account dello stesso avversario restano collegati: si riaprono e si dimenticano insieme."""
    if len(keys) != 2:
        return
    with _games_lock:
        gd = load_games()
        a, b = (gd['opponents'].get(k) for k in keys)
        if a and b and (a.get('also') != keys[1] or b.get('also') != keys[0]):
            for k, other in ((keys[0], keys[1]), (keys[1], keys[0])):
                old = gd['opponents'][k].get('also')
                if old and old != other and old in gd['opponents']:
                    gd['opponents'][old].pop('also', None)   # un account ha un solo gemello
                gd['opponents'][k]['also'] = other
            save_games(gd)

@app.route('/api/opponent/scan', methods=['POST'])
def opponent_scan():
    """L'avversario contro il mio repertorio, anche con due account (site2/user2: lo stesso giocatore
       sull'altro sito, un resoconto solo). Se mancano partite (o refresh) partono i download in
       background e la risposta sono i job: finiti quelli, il client richiama senza refresh."""
    req = request.get_json(silent=True) or {}
    accs = _opp_accounts(req)
    if not accs:
        return jsonify({'success': False, 'error': tr('Nome utente non valido.')}), 400
    my_color = _color_arg(req.get('color'))
    keys = tuple(site + ':' + user.lower() for site, user, _ in accs)
    opps = load_games()['opponents']
    todo = [a for a, k in zip(accs, keys) if req.get('refresh') or k not in opps]
    if todo:
        jobs = []
        for site, user, n in todo:
            k = site + ':' + user.lower()
            jobs.append(_job_view(_start_job('opponent', k, lambda j, s=site, u=user, n=n, r=k in opps:
                                                    _fetch_opponent(s, u, n, r, j))))
        return jsonify({'success': True, 'job': jobs[0], 'jobs': jobs})
    _link_opponents(keys)
    os_ = [load_games()['opponents'][k] for k in keys]
    f = _filter_args(req)
    ckey = ('opp', _file_sig(GAMES_FILE), _file_sig(DATA_FILE), keys, my_color, _filter_key(f))

    def build():
        gs, unknown = _apply_filters([g for o in os_ for g in o.get('games') or []], f)
        r = _opponent_report(gs, my_color)
        r['rated_unknown'] = unknown
        return r
    rep = dict(_cached_report(ckey, build))
    rep.update({'success': True, 'key': ','.join(keys), 'name': ' / '.join(o.get('name') or '' for o in os_),
                'site': os_[0].get('site'), 'fetched': min(o.get('fetched') or '' for o in os_),
                'accounts': [{'key': k, 'site': o.get('site'), 'name': o.get('name'), 'n': len(o.get('games') or [])}
                             for k, o in zip(keys, os_)],
                'total': sum(len(o.get('games') or []) for o in os_)})
    return jsonify(rep)

@app.route('/api/opponent/tree', methods=['POST'])
def opponent_tree():
    req = request.get_json(silent=True) or {}
    keys = _opp_keys(req.get('key'))
    my_color = _color_arg(req.get('color'))
    f = _filter_args(req)
    ckey = ('opp', _file_sig(GAMES_FILE), keys, my_color, _filter_key(f))
    path = req.get('path') if isinstance(req.get('path'), list) else []
    opps = load_games()['opponents'] if ckey not in _gidx_cache else None
    if not keys or (opps is not None and any(k not in opps for k in keys)):
        return jsonify({'error': tr('Avversario non trovato: rianalizzalo.')}), 404
    opp_color = 'black' if my_color == 'white' else 'white'

    def games():
        od = load_games()['opponents']
        return _apply_filters([g for k in keys for g in (od.get(k) or {}).get('games') or []
                               if g.get('color') == opp_color], f)[0]
    return jsonify(_games_tree(games, path, my_color, ckey))

@app.route('/api/opponent/remove', methods=['POST'])
def opponent_remove():
    keys = _opp_keys((request.get_json(silent=True) or {}).get('key'))
    with _games_lock:
        gd = load_games()
        gone = [k for k in keys if gd['opponents'].pop(k, None) is not None]
        if not gone:
            return jsonify({'success': False, 'error': tr('Avversario non trovato.')}), 404
        for o in gd['opponents'].values():
            if o.get('also') in gone:
                o.pop('also', None)
        save_games(gd)
    return jsonify({'success': True})

# ----- Avversario su Lichess con l'explorer per giocatore: tutta la sua storia, senza scaricare -----
# explorer.lichess.org/player (lila-openingexplorer) risponde in NDJSON: indicizza le partite del giocatore
# su richiesta, manda subito quello che ha e poi aggiornamenti finche' non ha finito (righe vuote per
# tenere viva la connessione). Vuole il token, come il resto dell'explorer. L'ultima riga e' la piu'
# completa; i risultati completi vanno in cache, quelli parziali no.
PLAYER_WALK_MAX = 40     # posizioni interrogate per il resoconto (una richiesta ciascuna)
_player_cache = {}

def _explorer_filters(f):
    """Filtri del resoconto -> parametri dell'explorer per giocatore (speeds, modes, since)."""
    speeds, months, rated = f
    p = {}
    if speeds:
        p['speeds'] = ','.join(('ultraBullet,bullet' if s == 'bullet' else s) for s in speeds)
    if rated:
        p['modes'] = 'rated'
    if months:
        p['since'] = (datetime.now() - timedelta(days=months * 30.44)).strftime('%Y-%m')
    return p

def player_explorer(user, color, play, f, token, budget=10.0, job=None):
    """Le partite di `user` col colore `color` dalla posizione dopo `play` (UCI dall'inizio).
       -> (json, completo, errore). Legge lo stream al massimo `budget` secondi: se Lichess sta ancora
       indicizzando torna il parziale (completo=False). job: avanzamento = partite viste finora."""
    params = dict({'player': user, 'color': color, 'play': ','.join(play), 'recentGames': 0, 'moves': 30},
                  **_explorer_filters(f))
    url = EXPLORER_HOST + 'player?' + urllib.parse.urlencode(params)
    if url in _player_cache:
        return _player_cache[url], True, None
    last, done, t0 = None, False, time.time()
    try:
        with http_get(url, {'Authorization': 'Bearer ' + token, 'Accept': 'application/x-ndjson'},
                      timeout=max(5, min(budget, 30))) as r:
            for raw in r:
                raw = raw.strip()
                if raw:
                    last = json.loads(raw)
                    _tick(job, last.get('white', 0) + last.get('draws', 0) + last.get('black', 0))
                if time.time() - t0 > budget:
                    break
            else:
                done = True
    except Cancelled:
        raise
    except Exception as e:
        if last is None:
            return None, False, _net_error(e)
    if last is None:
        last = {'white': 0, 'draws': 0, 'black': 0, 'moves': []}
    if done:
        if len(_player_cache) > 600:
            _player_cache.clear()
        _player_cache[url] = last
    return last, done, None

def _explorer_moves(board, body):
    """Mosse dell'explorer con l'UCI standard (l'explorer scrive l'arrocco re->torre, e1h1)."""
    out = []
    for m in (body or {}).get('moves') or []:
        try:
            u = board.parse_san(m.get('san') or '').uci()
        except ValueError:
            u = m.get('uci')
        n = m.get('white', 0) + m.get('draws', 0) + m.get('black', 0)
        out.append({'uci': u, 'san': m.get('san') or u, 'games': n, 'white': m.get('white', 0),
                    'draws': m.get('draws', 0), 'black': m.get('black', 0), 'perf': m.get('performance')})
    return sorted(out, key=lambda m: -m['games'])

def _rep_moves(board, rep_color):
    kids = _build_index(None, rep_color)['children'].get(_pos_key(board)) or {}
    return [{'uci': x, 'san': c['san']} for x, c in kids.items() if x != '0000']

def _player_arg(req):
    """L'account Lichess dell'avversario tra i due possibili (site/user, site2/user2)."""
    for s, u in ((req.get('site'), req.get('user')), (req.get('site2'), req.get('user2'))):
        u = (u or '').strip()
        if s == 'lichess' and USER_RE.fullmatch(u):
            return u
    return None

@app.route('/api/opponent/explorer_tree', methods=['POST'])
def opponent_explorer_tree():
    """Albero dell'avversario dall'explorer per giocatore di Lichess: tutte le sue partite, non solo
       quelle scaricate. indexing=True: Lichess sta ancora leggendo le sue partite, richiedere dopo."""
    req = request.get_json(silent=True) or {}
    user = _player_arg(req)
    if not user:
        return jsonify({'error': 'no_lichess'})
    tok = lichess_token()
    if not tok:
        return jsonify({'error': 'no_token'})
    my_color = _color_arg(req.get('color'))
    opp_color = 'black' if my_color == 'white' else 'white'
    board, applied = chess.Board(), []
    for u in (req.get('path') if isinstance(req.get('path'), list) else []):
        try:
            board.push_uci(u)
        except ValueError:
            break
        applied.append(u)
    body, done, err = player_explorer(user, opp_color, applied, _filter_args(req), tok, budget=6)
    if err:
        return jsonify({'error': err})
    return jsonify({'fen': board.fen(), 'path': applied, 'turn': 'w' if board.turn else 'b',
                    'mine': board.turn == (my_color == 'white'), 'moves': _explorer_moves(board, body),
                    'rep': _rep_moves(board, my_color), 'indexing': not done, 'queue': body.get('queuePosition')})

def _player_report(user, my_color, f, tok, job=None):
    """Il resoconto dell'avversario (stessa forma di _opponent_report) dall'explorer per giocatore:
       si segue il MIO repertorio nelle sue partite, una richiesta per posizione, partendo da quelle
       dove arriva piu' spesso. Prima si aspetta che Lichess finisca di indicizzarlo (fino a 4 minuti)."""
    import heapq
    opp_color = 'black' if my_color == 'white' else 'white'
    if job is not None:
        job['phase'] = 'index'
    root, done, err = player_explorer(user, opp_color, [], f, tok, budget=240, job=job)
    if err:
        return {'success': False, 'error': err}
    tot = root.get('white', 0) + root.get('draws', 0) + root.get('black', 0)
    his, theirs = ('white', 'black') if opp_color == 'white' else ('black', 'white')
    score = {'win': root.get(his, 0), 'draw': root.get('draws', 0), 'loss': root.get(theirs, 0)}
    idx = _build_index(None, my_color)
    children = idx['children']
    cov = {'covered': 0, 'exit': 0, 'dev': 0, 'out': 0, 'rest': 0}
    exits, reached, seen, asked = {}, {}, set(), 0
    heap, tie = [(-tot, 0, [], chess.Board())], 0
    if job is not None:
        job['phase'] = 'walk'
    while heap:
        negc, _, path, board = heapq.heappop(heap)
        cnt, k = -negc, _pos_key(board)
        if k in seen:      # trasposizione: le sue partite qui sono gia' contate
            continue
        seen.add(k)
        kids = [x for x in (children.get(k) or ()) if x != '0000']
        if not kids:
            cov['covered'] += cnt
            reached.setdefault(k, [0, len(path)])[0] += cnt
            continue
        if path:
            reached.setdefault(k, [0, len(path)])[0] += cnt
        if asked >= PLAYER_WALK_MAX:
            cov['rest'] += cnt
            continue
        if path:
            body, _, err = player_explorer(user, opp_color, path, f, tok, budget=20)
            asked += 1
            _tick(job, asked)
            if err:
                cov['rest'] += cnt
                if err == 'rate_limit':
                    asked = PLAYER_WALK_MAX
                continue
        else:
            body = root
        his_turn = board.turn == (opp_color == 'white')
        for m in _explorer_moves(board, body):
            n = m['games']
            if not n:
                continue
            if m['uci'] in kids:
                b2 = board.copy()
                b2.push_uci(m['uci'])
                tie += 1
                heapq.heappush(heap, (-n, tie, path + [m['uci']], b2))
            elif his_turn:
                cov['exit'] += n
                b = _exit_bucket(exits, idx, k, path + [m['uci']], [''] * len(path) + [m['san']], len(path), board)
                b['count'] += n
                b['pts'] = b.get('pts', 0.0) + m[his] + 0.5 * m['draws']
            elif not path:
                cov['out'] += n    # i suoi avversari hanno aperto in un altro modo: non dice nulla
            else:
                cov['dev'] += n
    for b in exits.values():
        _score_fields(b)
    lines = _review_lines(idx, reached)
    return {'success': True, 'source': 'explorer', 'games': tot, 'score': score, 'coverage': cov,
            'positions': asked + 1, 'complete': done, 'openings': [],
            'exits': sorted(exits.values(), key=lambda b: (-b['count'], b['ply']))[:40], 'lines': lines}

@app.route('/api/opponent/explore', methods=['POST'])
def opponent_explore():
    """Il resoconto dell'avversario da tutta la sua storia su Lichess (explorer per giocatore), in
       background: risponde col job; il risultato e' il resoconto."""
    req = request.get_json(silent=True) or {}
    user = _player_arg(req)
    if not user:
        return jsonify({'success': False, 'error': 'no_lichess'})
    tok = lichess_token()
    if not tok:
        return jsonify({'success': False, 'error': 'no_token'})
    my_color, f = _color_arg(req.get('color')), _filter_args(req)
    ckey = ('player', _file_sig(DATA_FILE), user.lower(), my_color, _filter_key(f))
    cached = _report_cache.get(ckey)
    if cached is not None:
        return jsonify(dict(cached, name=user, key='lichess:' + user.lower()))

    def run(job):
        try:
            r = _player_report(user, my_color, f, tok, job)
        except Cancelled:
            return {'success': False, 'error': 'cancelled'}
        if r.get('success') and r.get('complete'):
            _cached_report(ckey, lambda: r)
        return dict(r, name=user, key='lichess:' + user.lower())
    job = _start_job('player', user.lower() + ':' + my_color, run)
    return jsonify({'success': True, 'job': _job_view(job)})

# ----- Finali contro la tablebase (la tablebase la interroga il browser: tablebase.lichess.ovh) -----
# Posizioni classiche verificate con la tablebase (chi muove vince / tiene la patta). Solo FEN e nome.
ENDGAME_CATALOG = [
    ("Matto di donna", "8/8/8/4k3/8/8/8/3QK3 w - - 0 1", "win"),
    ("Matto di torre", "8/8/8/4k3/8/8/8/4K2R w - - 0 1", "win"),
    ("Re e pedone: l'opposizione", "8/8/4k3/8/4K3/8/4P3/8 w - - 0 1", "win"),
    ("Re e pedone: la difesa", "4k3/8/8/4K3/4P3/8/8/8 b - - 0 1", "draw"),
    ("Donna contro pedone in settima", "8/8/8/8/8/8/1kp5/3K3Q w - - 0 1", "win"),
    ("Posizione di Lucena", "1K1k4/1P6/8/8/8/8/r7/2R5 w - - 0 1", "win"),
    ("Posizione di Philidor", "4k3/8/r7/4PK2/8/8/8/7R b - - 0 1", "draw"),
    ("Posizione di Vancura", "R7/6k1/P4r2/8/8/8/8/6K1 b - - 0 1", "draw"),
    ("Matto con i due alfieri", "8/8/8/4k3/8/8/8/2B1KB2 w - - 0 1", "win"),
    ("Matto di alfiere e cavallo", "8/8/8/4k3/8/8/8/2B1K1N1 w - - 0 1", "win"),
    ("Donna contro torre", "8/8/8/3rk3/8/8/8/3QK3 w - - 0 1", "win"),
]

def _eg_id(fen):
    return 'eg_' + hashlib.md5(' '.join(fen.split()[:4]).encode()).hexdigest()[:10]

@app.route('/api/endgames', methods=['GET'])
@locked
def endgames_list():
    p = load_personal()
    if not p.get('endgames_seeded'):    # le classiche arrivano una volta sola: se ne elimini una non torna
        for title, fen, goal in ENDGAME_CATALOG:
            p['endgames'].setdefault(_eg_id(fen), {'fen': fen, 'title': title, 'goal': goal, 'builtin': True,
                                                   'srs': new_srs(), 'stats': default_stats()})
        p['endgames_seeded'] = True
        save_personal(p)
    return jsonify({'endgames': [dict(e, id=eid) for eid, e in p['endgames'].items()]})

@app.route('/api/endgames/add', methods=['POST'])
@locked
def endgames_add():
    req = request.get_json(silent=True) or {}
    goal = req.get('goal')
    if goal not in ('win', 'draw'):
        return jsonify({'success': False, 'error': tr('Obiettivo non valido.')}), 400
    try:
        board = chess.Board((req.get('fen') or '').strip())
    except ValueError:
        return jsonify({'success': False, 'error': tr('FEN non valido.')}), 400
    if not board.is_valid():
        return jsonify({'success': False, 'error': tr('Posizione illegale.')}), 400
    if chess.popcount(board.occupied) > 7:
        return jsonify({'success': False, 'error': tr('Al massimo 7 pezzi (il limite della tablebase).')}), 400
    if board.is_game_over():
        return jsonify({'success': False, 'error': tr('In questa posizione la partita è già finita.')}), 400
    board.halfmove_clock = 0
    fen = board.fen()
    p = load_personal()
    eid = _eg_id(fen)
    if eid in p['endgames']:
        return jsonify({'success': False, 'error': tr('Questa posizione c\'è già.')}), 409
    p['endgames'][eid] = {'fen': fen, 'title': (req.get('title') or '').strip()[:120] or tr('Posizione'), 'goal': goal,
                          'builtin': False, 'srs': new_srs(), 'stats': default_stats()}
    save_personal(p)
    return jsonify({'success': True, 'id': eid})

@app.route('/api/endgames/delete', methods=['POST'])
@locked
def endgames_delete():
    eid = (request.get_json(silent=True) or {}).get('id')
    p = load_personal()
    if p['endgames'].pop(eid, None) is None:
        return jsonify({'success': False, 'error': tr('Posizione non trovata.')}), 404
    save_personal(p)
    return jsonify({'success': True})

@app.route('/api/endgames/review', methods=['POST'])
@locked
def endgames_review():
    req = request.get_json(silent=True) or {}
    q = _review_quality(req)
    if q is None:
        return jsonify({'success': False, 'error': tr('Valutazione non valida.')}), 400
    p = load_personal()
    e = p['endgames'].get(req.get('id'))
    if not e:
        return jsonify({'success': False, 'error': tr('Posizione non trovata.')}), 404
    apply_review(e, q)
    save_personal(p)
    return jsonify({'success': True, 'quality': q, 'srs': e['srs'], 'stats': e['stats']})

# ----- Accesso dal telefono (stessa rete Wi-Fi) -----
# Di serie il server ascolta solo su 127.0.0.1. Con l'accesso attivo (settings.json) si accende anche un
# server sulla rete locale (lan_start, piu' sotto): chi non e' il computer stesso deve inserire un PIN,
# poi un cookie lo ricorda.
LOCAL_ADDRS = ('127.0.0.1', '::1', '::ffff:127.0.0.1')
LOCAL_HOSTS = ('127.0.0.1', 'localhost', '[::1]')
_settings_cache = {'mtime': None, 'data': {}}
_pin_fails = {}              # ip -> (tentativi falliti, bloccato fino a)

def load_settings():
    try:
        m = os.path.getmtime(SETTINGS_FILE)
    except OSError:
        return {}
    if _settings_cache['mtime'] != m:
        _settings_cache['data'] = load_data(SETTINGS_FILE)
        _settings_cache['mtime'] = m
    return _settings_cache['data']

def save_settings(s):
    save_data(s, SETTINGS_FILE)
    for f in (SETTINGS_FILE, SETTINGS_FILE + '.bak'):   # contiene il PIN
        try:
            os.chmod(f, 0o600)
        except OSError:
            pass

LOGIN_PAGE = '''<!DOCTYPE html><html lang="{{lang}}"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>openrepertoire</title>
<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#161615;color:#cfccc5;font:15px -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
form{box-sizing:border-box;width:min(340px,calc(100vw - 32px));padding:24px;background:#1f1f1d;border:1px solid #2c2b28;border-radius:14px}
h1{margin:0 0 6px;font-size:18px;color:#edebe6}p{margin:0 0 18px;font-size:13px;line-height:1.5;color:#a29f97}
input{box-sizing:border-box;width:100%;padding:12px;font-size:22px;letter-spacing:.3em;text-align:center;color:#edebe6;background:#1a1a19;border:1px solid #3b3a36;border-radius:8px}
button{width:100%;margin-top:12px;padding:12px;font-size:15px;font-weight:600;color:#fff;background:#557a3e;border:0;border-radius:8px}
.m{margin-top:12px;min-height:18px;font-size:13px;color:#e5806f}</style></head><body>
<form method="post" action="/login"><h1>openrepertoire</h1><p>{{pin_help}}</p>
<input name="pin" inputmode="numeric" autocomplete="one-time-code" maxlength="6" autofocus>
<button type="submit">{{enter}}</button><div class="m">{{msg}}</div></form></body></html>'''

@app.before_request
def lan_gate():
    if request.remote_addr in LOCAL_ADDRS:
        # Dal Mac stesso si entra senza PIN, ma solo coi nomi locali: un sito ostile non puo' farsi
        # passare per l'app ridirigendo il suo dominio su 127.0.0.1 (DNS rebinding).
        host = request.host if request.host.endswith(']') else request.host.rsplit(':', 1)[0]
        if host.lower() in LOCAL_HOSTS:
            return None
        return Response(tr('Host non ammesso.'), 403, mimetype='text/plain')
    s = load_settings()
    if not (s.get('lan') and s.get('pin') and s.get('secret')):
        return Response(tr('Accesso dalla rete disattivato.'), 403, mimetype='text/plain')
    if hmac.compare_digest(request.cookies.get('orep_auth', ''), s['secret']):
        return None
    ip, msg = request.remote_addr, ''
    fails, until = _pin_fails.get(ip, (0, 0))
    if request.method == 'POST' and request.path == '/login':
        if time.time() < until:
            msg = tr('Troppi tentativi: riprova tra un minuto.')
        elif hmac.compare_digest((request.form.get('pin') or '').strip(), s['pin']):
            _pin_fails.pop(ip, None)
            resp = redirect('/')
            resp.set_cookie('orep_auth', s['secret'], max_age=365 * 86400, httponly=True, samesite='Lax')
            return resp
        else:
            fails += 1
            _pin_fails[ip] = (fails, time.time() + 60 if fails >= 5 else 0)
            msg = tr('PIN errato.')
    if request.path.startswith('/api/'):
        return jsonify({'error': tr('Serve il PIN.')}), 401
    return Response(LOGIN_PAGE.replace('{{msg}}', msg).replace('{{lang}}', current_lang()).replace('{{pin_help}}', tr('Inserisci il PIN che vedi sul computer (icona del telefono in alto).')).replace('{{enter}}', tr('Entra')), 401, mimetype='text/html')

def lan_ip():
    """L'indirizzo del computer sulla rete locale (connect su UDP non manda pacchetti)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('192.0.2.1', 80))
        ip = s.getsockname()[0]
        s.close()
        return None if ip.startswith('127.') else ip
    except OSError:
        return None

def lan_urls(ip, port):
    urls = ['http://%s:%s' % (ip, port)] if ip else []
    host = socket.gethostname()
    if host.endswith('.local'):
        urls.append('http://%s:%s' % (host, port))
    return urls

# Il server di sempre resta su 127.0.0.1. Per il telefono se ne accende un SECONDO, legato
# all'indirizzo di rete del computer e sulla stessa porta (indirizzi diversi: nessun conflitto):
# l'accesso si accende e si spegne al volo, senza riavviare l'app.
_lan = {'srv': None, 'ip': None, 'port': None, 'error': None}
_lan_lock = threading.Lock()

def _lan_stop_locked():
    if _lan['srv']:
        _lan['srv'].shutdown()
        _lan['srv'].server_close()
    _lan.update(srv=None, ip=None, port=None)

def lan_stop():
    with _lan_lock:
        _lan_stop_locked()

def lan_start(port):
    """Accende (o riallinea, se il computer ha cambiato rete) il server per il telefono."""
    with _lan_lock:
        ip = lan_ip()
        if _lan['srv'] and _lan['ip'] == ip and _lan['port'] == port:
            return True
        _lan_stop_locked()
        if not ip:
            _lan['error'] = 'no_network'
            return False
        try:
            from werkzeug.serving import make_server
            srv = make_server(ip, int(port), app, threaded=True)
        except (OSError, SystemExit) as e:   # porta occupata: werkzeug fa sys.exit, l'app non deve chiudersi
            _lan['error'] = str(e)[:120]
            return False
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        _lan.update(srv=srv, ip=ip, port=port, error=None)
        return True

@app.route('/api/lan', methods=['GET', 'POST'])
def api_lan():
    if request.remote_addr not in LOCAL_ADDRS:   # il PIN si legge solo dal computer
        return jsonify({'error': tr('Solo dal computer.')}), 403
    s = dict(load_settings())
    if request.method == 'POST':
        req = request.get_json(silent=True) or {}
        if 'enabled' in req:
            s['lan'] = bool(req['enabled'])
        if req.get('new_pin') or (s.get('lan') and not s.get('pin')):
            s['pin'] = '%06d' % secrets.randbelow(10 ** 6)
            s['secret'] = secrets.token_hex(16)   # PIN nuovo = i telefoni gia' collegati rientrano col nuovo
        save_settings(s)
    port = int(request.host.rsplit(':', 1)[-1]) if ':' in request.host.split(']')[-1] else 80
    on = bool(s.get('lan'))
    # Il debugger di Werkzeug (OPENREP_DEBUG) non va mai in rete: in quel caso niente server per il telefono
    if on and not app.debug:
        lan_start(port)
    elif not on:
        lan_stop()
    return jsonify({'enabled': on, 'running': bool(_lan['srv']), 'error': _lan['error'] if on else None,
                    'pin': s.get('pin') if on else None, 'urls': lan_urls(_lan['ip'] or lan_ip(), port) if on else []})

# ----- Servizio: c'e' gia' un'istanza? chiudi l'app, apri la cartella dei dati -----
@app.route('/api/ping')
def api_ping():
    return jsonify({'app': 'openrepertoire', 'version': __version__, 'frozen': bool(FROZEN)})

@app.route('/api/quit', methods=['POST'])
def api_quit():
    """Chiude l'app (solo dal computer): prima parte la risposta, poi il processo esce."""
    if request.remote_addr not in LOCAL_ADDRS:
        return jsonify({'error': tr('Solo dal computer.')}), 403
    threading.Timer(0.4, lambda: os._exit(0)).start()
    return jsonify({'success': True})

@app.route('/api/data_dir', methods=['GET', 'POST'])
def api_data_dir():
    """Dove stanno i dati; POST apre la cartella nel Finder / Esplora risorse (solo dal computer)."""
    if request.remote_addr not in LOCAL_ADDRS:
        return jsonify({'error': tr('Solo dal computer.')}), 403
    if request.method == 'POST':
        try:
            if sys.platform == 'darwin':
                subprocess.Popen(['open', DATA_DIR])
            elif os.name == 'nt':
                os.startfile(DATA_DIR)
            else:
                subprocess.Popen(['xdg-open', DATA_DIR])
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)[:120], 'path': DATA_DIR})
    folder, names = list_backups()
    return jsonify({'success': True, 'path': DATA_DIR, 'backups': names, 'backup_dir': folder, 'keep': BACKUP_KEEP})

# ===== Aggiornamento automatico (solo l'app impacchettata) =====
# A ogni apertura: c'e' una release piu' nuova su GitHub? Si scarica, si controlla (SHA-256 dato da GitHub),
# si prova su una COPIA dei dati (--prova) e solo allora si scambia con l'app; poi parte la versione nuova.
# Se non risponde entro UPDATE_BOOT secondi torna al suo posto quella di prima, coi dati di prima.
# Il browser intanto sta su /aggiornamento. Senza rete, o a download lento, si entra nell'app e basta: quello
# che e' stato scaricato si installa all'apertura dopo. A lavoro iniziato l'app non si riavvia mai da sola.
# La prova di tutto il giro, coi pacchetti veri: packaging/prova_pacchetto.py (gira in CI sui 4 sistemi).
UPDATE_PAGE = 'https://github.com/Nonsonomiti/openrepertoire/releases'
UPDATE_API = 'https://api.github.com/repos/Nonsonomiti/openrepertoire/releases/latest'
UPDATE_TEST_URL = os.environ.get('OPENREP_UPDATE_URL')   # solo per la prova: una release finta in locale
UPDATE_CHECK = 3      # s: quanto si aspetta la risposta di GitHub prima di aprire il browser
UPDATE_WAIT = 60      # s: oltre, si entra nell'app e il download finisce in sottofondo
UPDATE_BOOT = 90      # s: tempo alla versione nuova per rispondere
UPDATE_TRIES = 3      # una versione che non parte si riprova al massimo cosi' tante volte
UPDATE_DIR = os.path.join(DATA_DIR, 'aggiornamento')
UPDATE_DATA = ('repertoire.json', 'progress.json', 'personal.json', 'games.json', 'settings.json', 'trash.json')
_upd = {'state': 'idle', 'version': None, 'done': 0, 'size': 0, 'later': False, 'swap': None, 'thread': None}
_upd_lock = threading.Lock()
_main_srv = [None]

class _CannotReplace(Exception):
    """La cartella dell'app non si puo' scrivere (o su Mac l'app gira da una copia di sola lettura)."""

def _ver(s):
    m = re.match(r'v?(\d+)\.(\d+)\.(\d+)$', str(s or ''))
    return tuple(int(x) for x in m.groups()) if m else None

def _update_asset():
    if sys.platform == 'darwin':
        return 'OpenRepertoire-macOS-%s.zip' % ('AppleSilicon' if platform.machine() == 'arm64' else 'Intel')
    return 'OpenRepertoire-Windows.zip' if os.name == 'nt' else 'OpenRepertoire-Linux.tar.gz'

def _pick_update(rel):
    """Dal JSON della release -> {version, url, size, sha} se e' piu' nuova di questa e ha il pacchetto
       per questo sistema con la sua impronta; altrimenti None."""
    v = _ver(rel.get('tag_name'))
    if not v or v <= _ver(__version__) or rel.get('draft') or rel.get('prerelease'):
        return None
    for a in rel.get('assets') or []:
        url, digest = str(a.get('browser_download_url')), str(a.get('digest'))
        if (a.get('name') == _update_asset() and re.match(r'sha256:[0-9a-f]{64}$', digest)
                and (UPDATE_TEST_URL or url.startswith(UPDATE_PAGE + '/download/'))):
            return {'version': '%d.%d.%d' % v, 'url': url, 'size': int(a['size']), 'sha': digest[7:]}
    return None

def _update_notes(**kw):
    """Cosa e' andato storto e con che versione (aggiornamento/stato.json); con argomenti, lo riscrive."""
    path = os.path.join(UPDATE_DIR, 'stato.json')
    n = _read_json(path)
    n = n if isinstance(n, dict) else {}
    if kw:
        n.update(kw)
        os.makedirs(UPDATE_DIR, exist_ok=True)
        with open(path + '.tmp', 'w') as f:
            json.dump(n, f)
        os.replace(path + '.tmp', path)
    return n

def _update_failed(version, why):
    print('[openrepertoire] aggiornamento a %s non riuscito: %s' % (version, why))
    n = _update_notes()
    _update_notes(failed=version, fails=(n.get('fails', 0) if n.get('failed') == version else 0) + 1)

def _app_target():
    """Quello che si sostituisce: OpenRepertoire.app su Mac, l'eseguibile altrove."""
    exe = os.path.realpath(sys.executable)
    if sys.platform != 'darwin':
        return exe
    app_dir = os.path.dirname(os.path.dirname(os.path.dirname(exe)))
    # AppTranslocation: app scaricata e mai spostata, macOS la fa girare da una copia di sola lettura
    if not app_dir.endswith('.app') or '/AppTranslocation/' in app_dir:
        raise _CannotReplace(app_dir)
    return app_dir

def _stage_dir(target):
    # Accanto all'app: stesso disco, cosi' lo scambio e' un rename e non una copia che puo' restare a meta'
    return os.path.join(os.path.dirname(target), '.openrepertoire-aggiornamento')

def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def _download_update(u):
    """Scarica il pacchetto in aggiornamento/ (se c'e' gia' ed e' buono, non lo riscarica)."""
    os.makedirs(UPDATE_DIR, exist_ok=True)
    path = os.path.join(UPDATE_DIR, u['version'] + '-' + _update_asset())
    for f in os.listdir(UPDATE_DIR):   # versioni vecchie e download interrotti
        if f != 'stato.json' and os.path.join(UPDATE_DIR, f) != path:
            _rmtree(os.path.join(UPDATE_DIR, f))
    if os.path.exists(path) and _sha256(path) == u['sha']:
        return path
    t0 = time.time()
    with http_get(u['url'], timeout=30) as r, open(path + '.part', 'wb') as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            _upd['done'] += len(chunk)
            if _upd['done'] > u['size']:
                raise OSError('pacchetto piu\' grande del previsto')
            if time.time() - t0 > UPDATE_WAIT:
                _upd['later'] = True
    if _sha256(path + '.part') != u['sha']:
        raise OSError('impronta del pacchetto sbagliata')
    os.replace(path + '.part', path)
    return path

def _rmtree(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, ignore_errors=True)
    else:
        try:
            os.remove(path)
        except OSError:
            pass

def _child_env(**kw):
    """Ambiente per avviare un'altra copia dell'app: senza RESET, PyInstaller la crederebbe un processo
       figlio di questa e le farebbe usare i file temporanei di questa."""
    env = {k: v for k, v in os.environ.items() if not k.startswith('_PYI_')}
    env.update(PYINSTALLER_RESET_ENVIRONMENT='1', **kw)
    return env

def _spawn(exe, args=(), **env):
    kw = {'creationflags': 0x00000208} if os.name == 'nt' else {'start_new_session': True}   # DETACHED | NEW_GROUP
    return subprocess.Popen([exe] + list(args), env=_child_env(**env), cwd=DATA_DIR, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)

def _kill(proc):
    """Chiude il processo e i suoi figli (Windows e Linux: l'eseguibile unico ne fa partire un secondo)."""
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(proc.pid)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        else:
            os.killpg(proc.pid, 9)
        proc.wait(10)
    except (OSError, subprocess.SubprocessError):
        pass

def _exe_of(target):
    if sys.platform == 'darwin':
        return os.path.join(target, 'Contents', 'MacOS', 'OpenRepertoire')
    return target

def _unpack_update(archive, stage):
    """Estrae l'app nuova in stage; ritorna il suo percorso."""
    if sys.platform == 'darwin':   # ditto conserva link, permessi e firma
        subprocess.run(['/usr/bin/ditto', '-x', '-k', archive, stage], check=True, timeout=120,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return os.path.join(stage, 'OpenRepertoire.app')
    name = 'OpenRepertoire.exe' if os.name == 'nt' else 'OpenRepertoire'
    new = os.path.join(stage, name)
    with (zipfile.ZipFile(archive) if os.name == 'nt' else tarfile.open(archive)) as z:
        with (z.open(name) if os.name == 'nt' else z.extractfile(name)) as src, open(new, 'wb') as dst:
            shutil.copyfileobj(src, dst)
    os.chmod(new, 0o755)
    return new

def _try_new(new):
    """La versione nuova parte, su questo computer e con una copia di questi dati?"""
    tmp = tempfile.mkdtemp(prefix='prova-', dir=UPDATE_DIR)
    try:
        with _games_lock, _data_lock:
            _copy_data(DATA_DIR, tmp)
        proc = _spawn(_exe_of(new), ['--prova'], OPENREP_DATA_DIR=tmp)
        try:
            code = proc.wait(120)
        except subprocess.TimeoutExpired:
            _kill(proc)
            code = 'tempo scaduto'
        if code != 0:
            log = os.path.join(tmp, 'openrepertoire.log')
            if os.path.exists(log):
                with open(log, encoding='utf-8', errors='replace') as f:
                    print(f.read()[-2000:])
            raise RuntimeError('la prova della versione nuova non passa (%s)' % code)
    finally:
        _rmtree(tmp)

def _copy_data(src, dst):
    os.makedirs(dst, exist_ok=True)
    for f in UPDATE_DATA:
        if os.path.exists(os.path.join(src, f)):
            shutil.copy2(os.path.join(src, f), os.path.join(dst, f + '.tmp'))
            os.replace(os.path.join(dst, f + '.tmp'), os.path.join(dst, f))

def _prune_saved(keep=3):
    """Copie "prima-della-X.Y.Z" fatte dagli aggiornamenti: restano le ultime."""
    folder = _backup_dir(DATA_FILE)
    old = [d for d in os.listdir(folder) if re.match(r'prima-della-\d+\.\d+\.\d+$', d)]
    for d in sorted(old, key=lambda d: _ver(d[len('prima-della-'):]))[:-keep]:
        _rmtree(os.path.join(folder, d))

def _self_test():
    """--prova: l'app si carica, legge i dati (una copia: vedi _try_new), risponde e sa collegarsi a GitHub."""
    n = len(_read_json(DATA_FILE))
    c = app.test_client()
    for url in ('/', '/aggiornamento', '/static/js/core.js', '/static/css/app.css', '/api/endgames', '/api/ping'):
        assert c.get(url).status_code == 200, url
    assert len(lines_view()) == n, 'linee perse'
    assert _SSL_CTX.cert_store_stats()['x509_ca'] > 0, 'certificati'

def _move(src, dst):
    for i in range(20):
        try:
            return os.rename(src, dst)
        except PermissionError:   # Windows: l'antivirus tiene aperto un file appena scritto
            if os.name != 'nt' or i == 19:
                raise
            time.sleep(0.5)

def _update_run():
    u = None
    try:
        with http_get(UPDATE_TEST_URL or UPDATE_API, {'Accept': 'application/vnd.github+json'}, timeout=5) as r:
            u = _pick_update(json.loads(r.read().decode('utf-8')))
        notes = _update_notes()
        if not u or (notes.get('failed') == u['version'] and notes.get('fails', 0) >= UPDATE_TRIES):
            _upd['state'] = 'idle'
            return
        _upd.update(version=u['version'], size=u['size'], done=0)
        try:   # si puo' scrivere accanto all'app? Meglio saperlo prima di scaricare
            target = _app_target()
            stage = _stage_dir(target)
            _rmtree(stage)
            os.makedirs(os.path.join(stage, 'vecchia'))
        except (_CannotReplace, OSError) as e:
            print('[openrepertoire] aggiornamento: non posso sostituire %s' % e)
            told = notes.get('told') == u['version']   # si dice una volta per versione
            _upd['state'] = 'idle' if told or _upd['later'] else 'blocked'
            return
        _upd['state'] = 'downloading'
        archive = _download_update(u)
        if _upd['later']:   # l'utente e' gia' nell'app: si installa alla prossima apertura
            _rmtree(stage)
            _upd['state'] = 'idle'
            return
        _upd['state'] = 'installing'
        try:
            new = _unpack_update(archive, stage)
            _try_new(new)
        except Exception as e:
            _rmtree(stage)
            _update_failed(u['version'], e)
            _upd['state'] = 'idle'
            return
        _upd['swap'] = (new, target, u['version'])
        _main_srv[0].shutdown()   # il resto lo fa il thread principale: _swap
    except Exception as e:   # rete, disco pieno...: si riprova alla prossima apertura
        print('[openrepertoire] aggiornamento rimandato: %s' % e)
        _upd['state'] = 'idle'

def _start_update():
    """Fa partire il controllo (se non ce n'e' gia' uno) e aspetta al massimo UPDATE_CHECK secondi.
       Ritorna la pagina da aprire nel browser."""
    with _upd_lock:
        if not FROZEN or os.environ.get('OPENREP_NO_UPDATE') or not _main_srv[0]:
            return '/'
        if not (_upd['thread'] and _upd['thread'].is_alive()):
            _upd.update(state='checking', later=False, thread=threading.Thread(target=_update_run, daemon=True))
            _upd['thread'].start()
    t0 = time.time()
    while _upd['state'] == 'checking' and time.time() - t0 < UPDATE_CHECK:
        time.sleep(0.05)
    if _upd['state'] == 'checking':
        _upd['later'] = True
    return '/' if _upd['later'] or _upd['state'] == 'idle' else '/aggiornamento'

def _swap(new, target, version, port):
    """Scambia l'app con la versione nuova e la avvia; se non risponde rimette tutto com'era.
       Gira a server spento e coi lock presi: nessuno scrive i dati. Ritorna solo se e' andata male."""
    old = os.path.join(_stage_dir(target), 'vecchia', os.path.basename(target))
    saved = os.path.join(_backup_dir(DATA_FILE), 'prima-della-' + version)
    proc = None
    with _games_lock, _data_lock, _save_lock:
        try:
            _copy_data(DATA_DIR, saved)
            _prune_saved()
            _move(target, old)
            _move(new, target)
            proc = _spawn(_exe_of(target), PORT=str(port), OPENREP_HANDOVER='1')
            t0 = time.time()
            while time.time() - t0 < UPDATE_BOOT:
                if (_running(port) or {}).get('version') == version:
                    os._exit(0)
                if proc.poll() is not None:
                    raise RuntimeError('la versione nuova si e\' chiusa (%s)' % proc.returncode)
                time.sleep(0.2)
            raise RuntimeError('la versione nuova non risponde')
        except Exception as e:
            if proc:
                _kill(proc)
            if os.path.exists(old):
                if os.path.exists(target):
                    _move(target, os.path.join(_stage_dir(target), 'scartata'))
                _move(old, target)
            if proc:   # e' partita: puo' aver toccato i dati
                _copy_data(saved, DATA_DIR)
            _update_failed(version, e)
            if os.path.exists(target):   # l'app di prima e' al suo posto: via la versione scartata
                _rmtree(_stage_dir(target))

def _clean_stage():
    """Toglie la versione vecchia dopo lo scambio (su Windows resta bloccata finche' non si e' chiusa)."""
    try:
        stage = _stage_dir(_app_target())
    except _CannotReplace:
        return
    for _ in range(30):
        _rmtree(stage)
        if not os.path.exists(stage):
            return
        time.sleep(1)

@app.route('/api/update', methods=['GET', 'POST'])
def api_update():
    """Stato dell'aggiornamento (per /aggiornamento); POST = l'app e' stata riaperta: ricontrolla."""
    if request.remote_addr not in LOCAL_ADDRS:
        return jsonify({'error': tr('Solo dal computer.')}), 403
    if request.method == 'POST':
        return jsonify({'open': _start_update()})
    return jsonify({k: _upd[k] for k in ('state', 'version', 'done', 'size', 'later')})

@app.route('/aggiornamento')
def update_page():
    blocked = _upd['state'] == 'blocked'
    if blocked:
        _update_notes(told=_upd['version'])
    return render_template('aggiornamento.html', lang=current_lang(), tr=tr, version=_upd['version'] or '',
                           blocked=blocked, page=UPDATE_PAGE + '/latest')

def _running(port):
    """openrepertoire gia' aperta su quella porta? {version, frozen}, altrimenti None."""
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/ping' % port, timeout=1.5) as r:
            p = json.loads(r.read().decode('utf-8'))
            return p if p.get('app') == 'openrepertoire' else None
    except Exception:
        return None

def _post_local(port, path):
    with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), data=b'', timeout=15) as r:
        return json.loads(r.read().decode('utf-8'))

def _reopen(port, run):
    """L'app e' stata aperta di nuovo. True = basta il browser su quella che gira (che intanto si aggiorna);
       False = quella che gira era piu' vecchia di questa: e' stata chiusa, si parte da qui."""
    if run.get('frozen', True) and (_ver(run.get('version')) or ()) < _ver(__version__):
        try:
            _post_local(port, '/api/quit')
        except Exception:
            pass
        for _ in range(50):
            if not _running(port):
                return False
            time.sleep(0.1)
    page = '/'
    if run.get('frozen'):
        try:
            page = _post_local(port, '/api/update')['open']
        except Exception:
            pass
    if not os.environ.get('OPENREP_NO_BROWSER'):
        webbrowser.open('http://127.0.0.1:%d%s' % (port, page))
    return True

def _serve_frozen(port, handover):
    """Il server dell'app impacchettata: come app.run, ma si puo' spegnere per lo scambio."""
    from werkzeug.serving import make_server
    while True:
        for i in range(50):
            try:
                _main_srv[0] = make_server('127.0.0.1', port, app, threaded=True)
                break
            except (OSError, SystemExit):   # la versione di prima sta ancora lasciando la porta
                if i == 49:
                    raise
                time.sleep(0.2)
        if not handover:
            threading.Thread(target=_open_browser, args=(port,), daemon=True).start()
        if load_settings().get('lan'):
            lan_start(port)
        _main_srv[0].serve_forever()
        _main_srv[0].server_close()
        lan_stop()
        if _upd['swap']:
            _swap(*_upd['swap'], port=port)
        # Ancora qui: lo scambio non e' riuscito, si riparte con questa versione (la pagina aspetta e rientra)
        _upd.update(state='idle', swap=None)
        handover = True

def _open_browser(port):
    page = _start_update()
    if not os.environ.get('OPENREP_NO_BROWSER'):
        webbrowser.open('http://127.0.0.1:%d%s' % (port, page))

def _free_port(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name != 'nt':   # app chiusa e subito riaperta: la porta in TIME_WAIT e' libera (su Windows l'opzione vuol dire altro)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(('127.0.0.1', port))
        return port
    except OSError:
        s.bind(('127.0.0.1', 0))      # occupata da altro: una libera qualsiasi
        return s.getsockname()[1]
    finally:
        s.close()

def _frozen_logs():
    """L'app impacchettata non ha terminale (su Windows stdout e' None e Flask si pianterebbe):
       i messaggi del server vanno in un file nella cartella dei dati, azzerato oltre i 2 MB."""
    path = os.path.join(DATA_DIR, 'openrepertoire.log')
    big = os.path.exists(path) and os.path.getsize(path) > 2 * 1024 * 1024
    sys.stdout = sys.stderr = open(path, 'w' if big else 'a', buffering=1, encoding='utf-8')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))   # PORT env -> avvio su porta libera (preview/multi-istanza)
    debug = os.environ.get('OPENREP_DEBUG') == '1' and not FROZEN
    handover = os.environ.pop('OPENREP_HANDOVER', None) == '1'   # avviata dalla versione di prima (_swap): stessa porta
    if '--prova' in sys.argv:
        if FROZEN:
            _frozen_logs()
        try:
            _self_test()
        except BaseException:   # un'eccezione non presa aprirebbe una finestra di errore su Windows
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    if FROZEN:
        # .app / .exe: niente lanciatore, il browser lo apre l'app. Gia' aperta: solo il browser.
        _frozen_logs()
        if sys.platform == 'darwin' and not handover and os.environ.pop('OPENREP_DETACHED', None) != '1':
            # Finche' il processo aperto dal Finder e' vivo, un altro doppio clic sull'app non fa niente: il
            # server gira in un processo suo e questo si chiude, cosi' riaprirla riapre la pagina (e aggiorna).
            _spawn(sys.executable, OPENREP_DETACHED='1')
            os._exit(0)
        if not handover:
            run = _running(port)
            if run and _reopen(port, run):
                sys.exit(0)
            port = _free_port(port)
    try:
        lines_view()   # repertoire.json della 1.1.5 o prima: si divide adesso, prima di aprire il browser
    except Exception as e:
        print('[openrepertoire] lettura del repertorio: %s' % e)
    if FROZEN:
        if handover:
            threading.Thread(target=_clean_stage, daemon=True).start()
        try:
            _serve_frozen(port, handover)
        except BaseException:
            traceback.print_exc()
            os._exit(1)
    if load_settings().get('lan') and not debug:   # mai il debugger di Werkzeug sulla rete
        lan_start(port)
    app.run(host='127.0.0.1', port=port, debug=debug, threaded=True)
