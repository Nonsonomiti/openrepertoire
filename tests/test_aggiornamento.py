# Aggiornamento automatico: quale release si accetta, il download controllato, lo stato per la pagina.
# Lo scambio vero, coi pacchetti, lo prova packaging/prova_pacchetto.py.
import hashlib
import io

import pytest

SHA = 'a' * 64


@pytest.fixture
def upd(app, tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'UPDATE_DIR', str(tmp_path / 'aggiornamento'))
    monkeypatch.setattr(app, '__version__', '1.2.2')
    monkeypatch.setattr(app, '_upd', dict(app._upd, state='idle', done=0, later=False, thread=None))
    return app


def release(app, tag='v1.10.0', **kw):
    a = {'name': app._update_asset(), 'size': 5, 'digest': 'sha256:' + SHA,
         'browser_download_url': app.UPDATE_PAGE + '/download/%s/%s' % (tag, app._update_asset())}
    a.update(kw)
    return {'tag_name': tag, 'assets': [a]}


def test_sceglie_solo_una_release_piu_nuova_e_completa(upd):
    assert upd._pick_update(release(upd))['version'] == '1.10.0'      # 1.10 > 1.2: numeri, non testo
    for tag in ('v1.2.2', 'v1.2.1', 'v0.9.9', 'v1.3', 'v1.3.0-beta', 'prova', ''):
        assert upd._pick_update(release(upd, tag)) is None, tag
    assert upd._pick_update(dict(release(upd), prerelease=True)) is None
    assert upd._pick_update({'tag_name': 'v2.0.0', 'assets': []}) is None
    assert upd._pick_update({'message': 'rate limit'}) is None
    assert upd._pick_update(release(upd, digest=None)) is None         # senza impronta non si installa
    assert upd._pick_update(release(upd, name='Altro.zip')) is None
    assert upd._pick_update(release(upd, browser_download_url='https://example.com/x.zip')) is None


def test_download_controllato_e_non_rifatto(upd, monkeypatch):
    calls = []
    monkeypatch.setattr(upd, 'http_get', lambda *a, **kw: calls.append(1) or io.BytesIO(b'12345'))
    u = {'version': '1.10.0', 'url': 'x', 'size': 5, 'sha': SHA}
    with pytest.raises(OSError, match='impronta'):
        upd._download_update(u)
    upd._upd['done'] = 0
    u['sha'] = hashlib.sha256(b'12345').hexdigest()
    path = upd._download_update(u)
    assert open(path, 'rb').read() == b'12345'
    assert upd._download_update(u) == path and len(calls) == 2         # gia' scaricato e buono
    with pytest.raises(OSError, match='grande'):                       # piu' lungo di quanto dichiarato
        upd._upd['done'] = 0
        upd._download_update({'version': '1.11.0', 'url': 'x', 'size': 4, 'sha': SHA})


def test_download_lento_si_rimanda(upd, monkeypatch):
    monkeypatch.setattr(upd, 'UPDATE_WAIT', -1)
    monkeypatch.setattr(upd, 'http_get', lambda *a, **kw: io.BytesIO(b'12345'))
    upd._download_update({'version': '1.10.0', 'url': 'x', 'size': 5, 'sha': hashlib.sha256(b'12345').hexdigest()})
    assert upd._upd['later'] is True


def test_senza_rete_si_entra_nell_app(upd, monkeypatch):
    def giu(*a, **kw):
        raise OSError('niente rete')
    monkeypatch.setattr(upd, 'http_get', giu)
    upd._upd['state'] = 'checking'
    upd._update_run()
    assert upd._upd['state'] == 'idle'


def test_versione_che_non_parte_si_riprova_tre_volte(upd, monkeypatch):
    monkeypatch.setattr(upd, 'http_get', lambda *a, **kw: io.BytesIO(__import__('json').dumps(release(upd)).encode()))
    for _ in range(upd.UPDATE_TRIES):
        upd._update_failed('1.10.0', 'prova')
    monkeypatch.setattr(upd, '_app_target', lambda: pytest.fail('non doveva riprovare'))
    upd._update_run()
    assert upd._upd['state'] == 'idle'
    upd._update_failed('1.11.0', 'prova')                              # una versione dopo riparte da capo
    assert upd._update_notes()['fails'] == 1


def test_dal_codice_non_si_aggiorna(client):
    assert client.post('/api/update').get_json() == {'open': '/'}
    assert client.get('/api/update').get_json()['state'] == 'idle'
    assert client.get('/api/update', environ_base={'REMOTE_ADDR': '192.168.1.9'}).status_code in (401, 403)


def test_pagina(upd, client):
    upd._upd.update(state='downloading', version='1.10.0')
    r = client.get('/aggiornamento', headers={'Accept-Language': 'it'}).get_data(as_text=True)
    assert 'Aggiornamento in corso' in r and '1.10.0' in r
    upd._upd['state'] = 'blocked'
    r = client.get('/aggiornamento', headers={'Accept-Language': 'en'}).get_data(as_text=True)
    assert 'Version 1.10.0 is available' in r and '/releases/latest' in r
    assert upd._update_notes()['told'] == '1.10.0'


def test_copie_prima_degli_aggiornamenti(upd, tmp_path):
    for v in ('1.2.0', '1.9.0', '1.10.0', '1.11.0'):
        (tmp_path / 'backups' / ('prima-della-' + v)).mkdir(parents=True)
    (tmp_path / 'backups' / 'repertoire-prima-della-divisione-1.json').write_text('{}')
    upd._prune_saved()
    assert sorted(p.name for p in (tmp_path / 'backups').iterdir()) == [
        'prima-della-1.10.0', 'prima-della-1.11.0', 'prima-della-1.9.0', 'repertoire-prima-della-divisione-1.json']
