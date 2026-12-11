# Test automatici (pytest): girano in CI prima dei pacchetti PyInstaller.
# Ogni test usa una cartella dati temporanea: repertoire.json, progress.json e personal.json veri non si
# toccano mai.
import os
import sys
import tempfile

import pytest

# app.py crea DATA_DIR all'import: la cartella temporanea va impostata PRIMA di importarlo
os.environ['OPENREP_DATA_DIR'] = tempfile.mkdtemp(prefix='openrep-test-')
os.environ['OPENREP_NO_BROWSER'] = '1'
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import app as app_module  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Il modulo app.py con file dati vuoti e propri di ogni test."""
    monkeypatch.setattr(app_module, 'DATA_DIR', str(tmp_path))
    monkeypatch.setattr(app_module, 'DATA_FILE', str(tmp_path / 'repertoire.json'))
    monkeypatch.setattr(app_module, 'PROGRESS_FILE', str(tmp_path / 'progress.json'))
    monkeypatch.setattr(app_module, 'PERSONAL_FILE', str(tmp_path / 'personal.json'))
    monkeypatch.setattr(app_module, 'GAMES_FILE', str(tmp_path / 'games.json'))
    monkeypatch.setattr(app_module, 'SETTINGS_FILE', str(tmp_path / 'settings.json'))
    app_module.app.config['TESTING'] = True
    return app_module


@pytest.fixture
def client(app):
    return app.app.test_client()


@pytest.fixture
def import_pgn(client):
    """POST /api/import; ritorna il JSON della risposta (e controlla lo status 200)."""
    def _do(pgn, **kw):
        r = client.post('/api/import', json=dict(pgn=pgn, **kw))
        assert r.status_code == 200, r.get_data(as_text=True)
        return r.get_json()
    return _do
