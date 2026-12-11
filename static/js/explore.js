// ===== AREA CORSI: ESPLORA =====
// L'albero del repertorio per posizione, le note sulle posizioni, la miniatura, l'analisi cloud e il
// database Lichess. Usa la base di core.js.

// --- B1/B2: ESPLORATORE DEL REPERTORIO ---
let exploreBoard = null, explorePath = [], exploreOrient = 'white', _exploreInit = false;
let exploreGame = new Chess(), exploreForward = [], _exploreTopChild = null;
let exploreCourse = '', explorePerspective = 'white';
let exploreStart = null;   // FEN di partenza propria (finali, tattiche); null = posizione iniziale

function dominantPerspective() {
    let rep = cachedLists.repertoire || [], w = 0, b = 0;
    rep.forEach(function(v) { if ((v.perspective || 'white') === 'black') b++; else w++; });
    return b > w ? 'black' : 'white';
}
function populateExploreControls() {
    let rep = cachedLists.repertoire || [];
    let courses = Array.from(new Set(rep
        .filter(function(v) { return (v.perspective || 'white') === explorePerspective; })
        .map(function(v) { return v.course || 'Varie'; }))).sort();
    let sel = $('#explore-course'), cur = sel.val();
    sel.html(('<option value="">' + tr("Tutti i corsi") + '</option>') + courses.map(function(c) { return '<option value="' + escHtml(c) + '">' + escHtml(dn(c)) + '</option>'; }).join(''));
    if (courses.indexOf(cur) >= 0) sel.val(cur); else { sel.val(''); exploreCourse = ''; }
    $('#explore-persp').val(explorePerspective);
}
function explorePerspChanged() {
    explorePerspective = $('#explore-persp').val();
    exploreOrient = explorePerspective;
    if (exploreBoard) exploreBoard.set({ orientation: exploreOrient });
    populateExploreControls();
    exploreCourse = $('#explore-course').val() || '';
    exploreReloadAll();
}
function exploreCourseChanged() { exploreCourse = $('#explore-course').val() || ''; exploreReloadAll(); }
function exploreReloadAll() {
    exploreStart = null;   // la posizione propria puo' non esserci nel nuovo filtro
    $('#transp-list').data('loaded', false);
    if ($('#transp-content').is(':visible')) loadTranspositions();
    exploreReset();
}

function initExploreBoard() {
    exploreBoard = makeBoard('explore-board', function(orig, dest) {
        let mv = exploreGame.move({ from: orig, to: dest, promotion: 'q' });
        if (!mv) { cgPosition(exploreBoard, exploreGame, null, false); return; }
        playMoveSound(mv);
        exploreGo(mv.from + mv.to + (mv.promotion || ''));
    });
    exploreBoard.set({ orientation: exploreOrient });
    _exploreInit = true;
}
// Passando su una continuazione (repertorio, database, motore) la sua freccia compare sulla board
function expHover(uci) { if (exploreBoard) exploreBoard.setAutoShapes(uci && uci !== '0000' ? [moveArrow(uci, 'paleBlue')] : []); }
// SAN -> UCI standard nella posizione corrente. Il database Lichess scrive l'arrocco "re prende
// torre" (e1h1) che il server rifiuta: cliccare O-O nel database non faceva nulla.
function sanToUci(g, san) { let mv = g.move(san); if (!mv) return null; g.undo(); return mv.from + mv.to + (mv.promotion || ''); }
function openExplore() {
    showView('explore');
    setTimeout(function() {
        if (!_exploreInit) initExploreBoard();
        let at = _exploreAt; _exploreAt = null;
        explorePerspective = (at && at.persp) || dominantPerspective();
        exploreOrient = explorePerspective;
        populateExploreControls();
        if (at) $('#explore-course').val('');   // la nota vale per tutto il repertorio
        exploreCourse = $('#explore-course').val() || '';
        if (exploreBoard) exploreBoard.set({ orientation: exploreOrient });
        $('#transp-list').data('loaded', false);
        if (localStorage.getItem('dbOpen') === '1') {   // il database resta aperto fra le sessioni
            $('#db-content').show(); $('#explore-compare').addClass('split');
        }
        if (at) { exploreStart = null; explorePath = at.path.slice(); exploreForward = []; exploreLoad(); }
        else exploreReset();
    }, 20);
}
function exploreFlip() { exploreOrient = (exploreOrient === 'white') ? 'black' : 'white'; if (exploreBoard) exploreBoard.set({ orientation: exploreOrient }); }
function exploreReset() { explorePath = []; exploreForward = []; exploreLoad(); }   // "Inizio": la partenza della linea, anche se propria
function exploreFromStart(fen) { exploreStart = fen; exploreReset(); }
function exploreClearStart() { exploreStart = null; exploreReset(); }
function exploreBack() { if (explorePath.length) { exploreForward.push(explorePath.pop()); exploreLoad(); } }
function exploreGo(uci) { explorePath.push(uci); exploreForward = []; exploreLoad(); }   // nuovo ramo: svuota il redo
function exploreForwardStep() {
    if (exploreForward.length) { explorePath.push(exploreForward.pop()); exploreLoad(); }   // redo
    else if (_exploreTopChild) { explorePath.push(_exploreTopChild); exploreForward = []; exploreLoad(); }   // avanti sulla continuazione più comune
}

let _treeReq = 0;
function exploreLoad() {
    let myReq = ++_treeReq;
    $.ajax({
        url: '/api/tree', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ path: explorePath, start: exploreStart, course: exploreCourse || null, group: focusGroup || null, perspective: explorePerspective }),
        success: function(d) { if (myReq === _treeReq) renderExplore(d); }   // scarta risposte obsolete
    });
}

function renderExplore(d) {
    try { exploreGame.load(d.fen); } catch (e) {}   // verità lato server
    _exploreTopChild = (d.children && d.children.length) ? d.children[0].uci : null;
    // chessground anima solo cio' che cambia: dopo una mossa giocata a mano il pezzo e' gia' li'
    cgPosition(exploreBoard, exploreGame, d.path.length ? d.path[d.path.length - 1] : null);
    cgMovable(exploreBoard, exploreGame, turnColor(exploreGame));
    expHover();
    _lxFen = d.fen;
    if ($('#lx-content').is(':visible')) lxLoad();
    _dbFen = d.fen; _dbChildren = d.children || []; _dbTurn = d.turn;
    if ($('#db-content').is(':visible')) dbLoad();

    // breadcrumb (SAN ricostruiti dal path); da una posizione propria la numerazione parte dal suo FEN
    exploreStart = d.start || null;
    let g = new Chess(), sans = [];
    if (d.start) g.load(d.start);
    let f0 = (d.start || 'w 1').split(' '), base = d.start ? ((parseInt(f0[5], 10) || 1) - 1) * 2 + (f0[1] === 'b' ? 1 : 0) : 0;
    for (let u of d.path) {
        let mv = playUci(g, u);
        if (mv) sans.push(mv.san);
    }
    let bc = sans.map((s, i) => { let a = base + i, n = Math.floor(a / 2) + 1; return (a % 2 === 0 ? n + '. ' : (i === 0 ? n + '... ' : '')) + s; }).join(' ');
    if (!bc) bc = d.start ? tr("Posizione di partenza propria") : tr("Posizione iniziale");
    $('#explore-breadcrumb').text(bc);
    if (d.start) $('#explore-breadcrumb').append(' <button class="btn-delete exp-start-back" onclick="exploreClearStart()">' + tr("Torna alla posizione iniziale") + '</button>');
    // le note da una posizione propria non hanno un percorso dalla posizione iniziale
    noteBind($('#explore-note'), { fen: d.fen, path: d.start ? null : d.path.slice(), persp: explorePerspective, course: exploreCourse || '' }, d.note);
    $('#explore-meta').html(`${tr("Tratto")}: <b>${d.turn === 'w' ? tr("Bianco") : tr("Nero")}</b> · ${tr("raggiunta da")} <b>${d.reached_by}</b> ${d.reached_by === 1 ? tr("variante") : tr("varianti")}` + (d.transposition ? (' · <span class="exp-transp">' + tr("trasposizione") + '</span>') : '')
        + (d.is_hole ? ('<div class="hole-banner">⚠ ' + tr("Buco di copertura: tocca a te ma nessuna mossa preparata. Aggiungine una con l'editor.") + '</div>') : ''));

    // continuazioni nel repertorio (ordinate per frequenza); la barra e' la quota, come il numero
    $('#explore-moves').html(d.children.length ? d.children.map(c => `
            <div class="exp-move" onclick="exploreGo('${c.uci}')" onmouseenter="expHover('${c.uci}')" onmouseleave="expHover()">
                <span class="exp-san">${escHtml(c.san)}</span>
                <span class="exp-bar-wrap"><span class="exp-bar" style="width:${c.pct}%"></span></span>
                <span class="exp-count">${c.count} · ${c.pct}%</span>
                <span class="exp-flag">${stripCmds(c.comment) ? ('<i class="ico i-edit exp-cmt" title="' + tr("Mossa commentata") + '" aria-label="' + tr("Mossa commentata") + '"></i>') : ''}</span>
            </div>`).join('') : ('<div class="empty-msg">' + tr("Foglia: nessuna continuazione nel repertorio.") + '</div>'));

    // linee che terminano qui
    if (d.ends && d.ends.length) {
        $('#explore-ends-box').show();
        let ply = d.ply;
        $('#explore-ends-list').html(d.ends.map(e => `<div class="exp-end" onclick="openExploreLine('${e.id}', ${ply})">${escHtml(e.title)} <span class="exp-end-course">· ${escHtml(dn(e.course || ''))}</span></div>`).join('')
            + (d.ends_count > d.ends.length ? `<div class="empty-msg">+${d.ends_count - d.ends.length} ${tr("altre")}…</div>` : ''));
    } else { $('#explore-ends-box').hide(); }

    // linee che partono da un FEN proprio (finali, tattiche): dalla posizione iniziale non si raggiungono
    let st = d.starts || [];
    $('#explore-starts-box').toggle(st.length > 0);
    if (st.length) {
        $('#explore-starts-list').html(st.map(x => `<div class="exp-end" role="button" tabindex="0" data-fen="${escHtml(x.fen)}" onclick="exploreFromStart(this.dataset.fen)">${escHtml(x.title)} <span class="exp-end-course">· ${escHtml(dn(x.course || ''))} · ${x.count} ${x.count === 1 ? tr("variante") : tr("varianti")} · ${tr("tratto al")} ${x.turn === 'w' ? tr("Bianco") : tr("Nero")}</span></div>`).join('')
            + (d.starts_count > st.length ? `<div class="empty-msg">+${d.starts_count - st.length} ${tr("altre")}…</div>` : ''));
    }
}

function openExploreLine(id, ply) {
    if (!globalVariantsMap[id]) { navTo('repertorio'); return; }
    startReadMode(id, 'repertoire', ply);
}

// --- NOTE SULLE POSIZIONI (testo dell'utente, in personal.json: mai nei commenti del repertorio) ---
// Un solo editor, montato in Esplora e nella lettura; l'elenco sta nel Repertorio.
const NOTE_LABELS = { chiave: tr("Posizione chiave"), analisi: tr("Manca analisi"), idea: tr("Idea") };
let _noteAt = null, _noteBox = null, _noteDirty = false, _notes = [], _noteByKey = {}, _exploreAt = null;
// Chiave della nota = i primi 4 campi del FEN, come _note_key nel server. L'en passant resta solo se
// la presa e' davvero possibile: chess.js lo scrive dopo ogni spinta doppia, python-chess solo se legale.
function noteKey(fen) {
    let f = (fen || '').split(' ');
    if (f[3] && f[3] !== '-') {
        let g = new Chess(), legal = false;
        try { legal = g.load(fen) && g.moves({ verbose: true }).some(function(m) { return m.flags.indexOf('e') >= 0; }); } catch (e) {}
        if (!legal) f[3] = '-';
    }
    return f.slice(0, 4).join(' ');
}
function noteEditorHtml() {
    return `<div class="note-tags"><span class="panel-title">${tr("Nota")}</span>`
        + ['chiave', 'analisi', 'idea'].map(t => `<button class="note-tag" data-tag="${t}" aria-pressed="false" onclick="noteToggleTag(this)">${NOTE_LABELS[t]}</button>`).join('')
        + `<button class="lichess-btn note-save" onclick="noteSave()" disabled>${tr("Salva")}</button></div>`
        + `<textarea class="import-select note-text" rows="1" placeholder="${escHtml(tr("Idee, piani, cosa approfondire") + '…')}" aria-label="${escHtml(tr("Nota"))}" oninput="noteDirty(); noteFit(this)"></textarea>`;
}
function noteFit(el) {   // il riquadro cresce col testo (bordi compresi: box-sizing border-box)
    el.style.height = 'auto';
    el.style.height = (el.scrollHeight + el.offsetHeight - el.clientHeight) + 'px';
}
function noteDirty() { _noteDirty = true; if (_noteBox) _noteBox.find('.note-save').prop('disabled', false); }
function noteToggleTag(el) { $(el).toggleClass('on').attr('aria-pressed', $(el).hasClass('on')); noteDirty(); }
// Lega l'editor alla posizione; cambiando posizione la nota lasciata a meta' si salva
function noteBind(box, at, note) {
    if (_noteDirty && _noteAt) {
        if (_noteAt.fen === at.fen && _noteBox && _noteBox.is(box)) return;   // stessa posizione: non pestare cio' che stai scrivendo
        noteSave();
    }
    _noteBox = box; _noteAt = at;
    let tags = (note && note.tags) || [];
    box.find('.note-tag').each(function() { let on = tags.indexOf($(this).data('tag')) >= 0; $(this).toggleClass('on', on).attr('aria-pressed', on); });
    box.find('.note-text').val((note && note.text) || '').each(function() { noteFit(this); });
    _noteDirty = false; box.find('.note-save').prop('disabled', true);
}
function noteBindRead() {
    let v = currentVariation, fen = game.fen();
    noteBind($('#read-note'), { fen: fen, persp: v.perspective, course: v.course || '',
        path: v.startFen ? null : v.moves.slice(0, moveIndex).map(m => m.uci) }, _noteByKey[noteKey(fen)]);
}
function noteSave() {
    if (!_noteAt || !_noteBox) return;
    let box = _noteBox;
    let body = { fen: _noteAt.fen, path: _noteAt.path, perspective: _noteAt.persp, course: _noteAt.course,
        tags: box.find('.note-tag.on').map(function() { return $(this).data('tag'); }).get(), text: box.find('.note-text').val() };
    _noteDirty = false; box.find('.note-save').prop('disabled', true);
    $.ajax({ url: '/api/notes', type: 'POST', contentType: 'application/json', data: JSON.stringify(body),
        success: function(r) { showToast(r.note ? tr("Nota salvata") : tr("Nota eliminata"), 'success'); loadNotes(); },
        error: function() { showToast(tr("Nota non salvata"), 'error'); } });
}
function loadNotes() {
    $.get('/api/notes', function(d) {
        _notes = d.notes; _noteByKey = {};
        _notes.forEach(function(n) { _noteByKey[n.key || noteKey(n.fen)] = n; });   // chiave del server
        renderNotes();
        if (phase === 'READ' && currentVariation && $('#read-note').is(':visible') && !_noteDirty) noteBindRead();
    });
}
function toggleNotesPanel() {
    $('#notes-content').slideToggle(200);   // sempre chiuso all'avvio: si apre solo a richiesta
}
function notePathText(path) {
    let g = new Chess(), out = [];
    path.forEach(function(u, i) { let mv = playUci(g, u); if (mv) out.push((i % 2 === 0 ? (Math.floor(i / 2) + 1) + '. ' : '') + mv.san); });
    return out.join(' ') || tr("Posizione iniziale");
}
function boardThemeClass() { let t = lsGet('boardTheme') || 'green'; return t !== 'classic' ? 'theme-' + t : ''; }
// Scacchiera statica in miniatura: stessi pezzi e colori della scacchiera grande
const MINI_ROLES = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' };
function miniBoardHtml(fen, flip) {
    let out = '';
    fen.split(' ')[0].split('/').forEach(function(row, r) {
        let c = 0;
        for (let ch of row) {
            if (ch >= '1' && ch <= '8') { c += +ch; continue; }
            let x = flip ? 7 - c : c, y = flip ? 7 - r : r;
            out += `<piece class="${MINI_ROLES[ch.toLowerCase()]} ${ch < 'a' ? 'white' : 'black'}" style="left:${x * 12.5}%;top:${y * 12.5}%"></piece>`;
            c++;
        }
    });
    return `<span class="note-mini ${boardThemeClass()}">${out}</span>`;
}
function renderNotes() {
    let f = $('#notes-filter').val();
    let list = _notes.filter(function(n) { return !f || n.tags.indexOf(f) >= 0; });
    $('#notes-count').text(_notes.length || '');
    $('#notes-list').html(list.length ? list.map(function(n) {
        let i = _notes.indexOf(n), open = n.path ? tr("Apri in Esplora") : tr("Apri su Lichess");
        return `<div class="note-item">
                <button class="note-mini-btn" onclick="noteOpen(${i})" title="${escHtml(open)}" aria-label="${escHtml(open)}">${miniBoardHtml(n.fen, n.perspective === 'black')}</button>
                <div class="n-body">
                    ${n.tags.length ? `<div class="n-chips">${n.tags.map(t => `<span class="note-chip ${t}">${NOTE_LABELS[t]}</span>`).join('')}</div>` : ''}
                    <div class="n-line">${n.path ? escHtml(notePathText(n.path)) : tr("Fuori dal repertorio")}</div>
                    ${n.text ? `<div class="n-text" title="${escHtml(n.text)}">${escHtml(n.text)}</div>` : ''}
                    <div class="n-actions">
                        ${n.path ? `<button class="n-act" onclick="noteOpen(${i})">${tr("Apri in Esplora")}</button>` : ''}
                        <a class="n-act" href="${escHtml(noteLichessUrl(n))}" target="_blank" rel="noopener">Lichess ↗</a>
                    </div>
                </div>
            </div>`; }).join('') : ('<div class="empty-msg">' + (f ? tr("Nessuna nota di questo tipo.") : tr("Nessuna nota. Scrivine una in Esplora o mentre leggi una variante.")) + '</div>'));
}
// Studio o partita d'origine se c'e'; altrimenti la posizione esatta (l'URL di /analysis non segue le mosse)
function noteLichessUrl(n) {
    return n.url && !/^https:\/\/lichess\.org\/analysis/.test(n.url) ? n.url
        : 'https://lichess.org/analysis/standard/' + n.fen.replace(/ /g, '_');
}
function noteOpen(i) {
    let n = _notes[i];
    if (!n) return;
    if (!n.path) { window.open(noteLichessUrl(n), '_blank', 'noopener'); return; }
    _exploreAt = { path: n.path, persp: n.perspective };
    navTo('esplora');
}

let _transp = [];
function loadTranspositions() {
    if ($('#transp-list').data('loaded')) return;
    $('#transp-list').html(('<div class="empty-msg">' + tr("Analisi in corso") + '…</div>'));
    $.get('/api/transpositions', { course: exploreCourse || '', group: focusGroup, perspective: explorePerspective }, function(d) {
        $('#transp-list').data('loaded', true);
        _transp = d.transpositions;
        if (!d.transpositions.length) { $('#transp-list').html(('<div class="empty-msg">' + tr("Nessuna trasposizione rilevata.") + '</div>')); return; }
        $('#transp-list').html(
            `<div class="empty-msg">${d.total} ${tr("posizioni raggiunte da più ordini di mosse. In arancio: ≥2 tue mosse diverse dalla stessa posizione (possibile incoerenza).")}</div>` +
            d.transpositions.map((t, i) => `
                <div class="transp-item">
                    <div class="t-head">
                        <span><b>${t.reached_count}</b> ${tr("varianti")} · ${escHtml(t.continuations.slice(0,4).join(', '))}</span>
                        <span class="transp-badge ${t.conflict ? '' : 'ok'}">${t.conflict ? tr("conflitto") : (t.resolved ? tr("risolto") : 'ok')}</span>
                    </div>
                    ${t.own ? transpOwnHtml(t, i) : ''}
                    ${t.reached_by.map(b => `<div class="transp-line" onclick="openExploreLine('${b.id}', ${b.ply})">↳ ${escHtml(b.title)}</div>`).join('')}
                </div>`).join('')
        );
    });
}

// Risolvi i conflitti: dalla stessa posizione giochi due mosse diverse. Scegli quella da tenere: le linee che
// giocano le altre vanno in pausa (niente si cancella; Annulla le riprende, o la pausa sulla loro riga).
function transpOwnHtml(t, i) {
    let lab = function(o) {
        return escHtml(o.san) + ' · ' + o.lines + ' ' + (o.lines === 1 ? tr("linea") : tr("linee")) + (o.paused ? ' · ' + o.paused + ' ' + tr("in pausa") : '');
    };
    if (!t.conflict) return '<div class="transp-own">' + t.own.map(function(o) { return '<span>' + lab(o) + '</span>'; }).join('') + '</div>';
    return '<div class="transp-own"><span class="transp-own-lab">' + tr("Tieni") + ':</span>' + t.own.map(function(o, j) {
        return o.lines ? `<button class="lichess-btn transp-pick" onclick="resolveConflict(${i}, ${j})" title="${tr("Le linee con le altre mosse vanno in pausa")}">${lab(o)}</button>` : '<span>' + lab(o) + '</span>';
    }).join('') + '</div>';
}
function resolveConflict(i, j) {
    let t = _transp[i], keep = t && t.own[j];
    if (!keep) return;
    let n = t.own.reduce(function(a, o, k) { return a + (k === j ? 0 : o.lines); }, 0);
    let others = t.own.filter(function(o, k) { return k !== j && o.lines; }).map(function(o) { return o.san; }).join(', ');
    uiConfirm(tr("Tieni") + ' ' + keep.san + '. ' + tr("In pausa") + ': ' + n + ' ' + (n === 1 ? tr("linea") : tr("linee")) + ' ' + tr("con") + ' ' + others + ' ' + tr("da questa posizione.") + ' ' + tr("Non si cancella niente: le riprendi quando vuoi."),
              { title: tr("Risolvi il conflitto"), okText: tr("Metti in pausa") }).then(function(ok) {
        if (!ok) return;
        $.ajax({
            url: '/api/resolve_conflict', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ fen: t.fen, keep: keep.uci, perspective: explorePerspective, course: exploreCourse || '', group: focusGroup }),
            success: function(r) {
                let ids = r.ids || [];
                let reload = function() { $('#transp-list').data('loaded', false); loadTranspositions(); loadDueVariations(); };
                showToast(ids.length + ' ' + (ids.length === 1 ? tr("linea in pausa") : tr("linee in pausa")) + '.', 'success', ids.length ? { label: tr("Annulla"), fn: function() {
                    $.ajax({ url: '/api/pause', type: 'POST', contentType: 'application/json', data: JSON.stringify({ ids: ids, paused: false }), success: reload });
                } } : null);
                reload();
            },
            error: function(x) { showToast((x.responseJSON && x.responseJSON.error) || tr("Errore di comunicazione col server."), 'error'); }
        });
    });
}

// --- C3: ANALISI CLOUD LICHESS (eval + linee principali per la posizione corrente) ---
// L'opening explorer W/D/L (explorer.lichess.ovh) è stato reso privato da Lichess (401 per
// qualunque client): usiamo il cloud-eval pubblico. Solo numeri/SAN in UI, MAI nel repertorio.
let lxCache = {}, _lxReq = 0, _lxFen = null;
function lxToggle() {
    $('#lx-content').slideToggle(160, function() { if ($(this).is(':visible')) lxLoad(); });
}
function lxLoad() {
    if (!_lxFen || !$('#lx-content').is(':visible')) return;
    let fen = _lxFen, myReq = ++_lxReq;
    if (lxCache[fen]) { lxRender(lxCache[fen], fen); return; }
    $('#lx-list').html(('<div class="empty-msg">' + tr("Interrogo il cloud") + '…</div>'));
    fetch('https://lichess.org/api/cloud-eval?multiPv=3&fen=' + encodeURIComponent(fen))
        .then(function(r) {
            if (r.status === 404) return { notFound: true };
            if (r.status === 429) throw new Error('429');
            if (!r.ok) throw new Error('http');
            return r.json();
        })
        .then(function(d) { lxCache[fen] = d; if (myReq === _lxReq) lxRender(d, fen); })
        .catch(function(e) {
            if (myReq !== _lxReq) return;
            $('#lx-list').html('<div class="empty-msg">' + (e.message === '429'
                ? tr("Limite richieste raggiunto: attendi qualche secondo.")
                : tr("Cloud Lichess non raggiungibile (sei offline?).")) + '</div>');
        });
}
function lxGoUci(uci) { if (uci) exploreGo(uci); }
function lxRender(d, fen) {
    if (d.notFound || !d.pvs || !d.pvs.length) {
        $('#lx-list').html(('<div class="empty-msg">' + tr("Posizione non presente nel cloud Lichess (capita nelle linee meno comuni).") + '</div>'));
        return;
    }
    let rows = d.pvs.map(function(pv) {
        let g;
        try { g = new Chess(fen); } catch (e) { return ''; }
        let sans = [];
        (pv.moves || '').split(' ').forEach(function(u) {
            if (!u) return;
            let mv = g.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u.length > 4 ? u[4] : undefined });
            if (mv) sans.push(mv.san);
        });
        let mate = (pv.mate !== undefined && pv.mate !== null);
        let ev = mate ? ((pv.mate > 0 ? '+M' : '−M') + Math.abs(pv.mate))
                      : ((pv.cp >= 0 ? '+' : '−') + Math.abs(pv.cp / 100).toFixed(2));
        let evCls = mate ? (pv.mate > 0 ? 'lx-ev-w' : 'lx-ev-b')
                         : (pv.cp >= 20 ? 'lx-ev-w' : (pv.cp <= -20 ? 'lx-ev-b' : 'lx-ev-eq'));
        let firstUci = (pv.moves || '').split(' ')[0] || '';
        return '<div class="lx-row" onclick="lxGoUci(\'' + firstUci + '\')" onmouseenter="expHover(\'' + firstUci + ('\')" onmouseleave="expHover()" title="' + tr("Gioca la prima mossa della linea") + '">') +
            '<span class="lx-ev ' + evCls + '">' + ev + '</span>' +
            '<span class="lx-pv">' + escHtml(sans.slice(0, 9).join(' ')) + '</span></div>';
    }).join('');
    $('#lx-list').html(rows + ('<div class="lx-meta">Stockfish cloud · ' + tr("profondità") + ' ') + (d.depth || '?') +
        (' · ' + tr("+ = meglio per il Bianco, − = meglio per il Nero") + ' · ' + tr("clic su una linea = gioca la prima mossa") + '</div>'));
}

// --- DATABASE LICHESS (opening explorer, via proxy /api/explorer che tiene il token) ---
// Confronta l'albero del corso con le mosse davvero giocate: ✓ = preparata, ⚠ = giocata
// dall'avversario ma senza risposta nel repertorio.
let _dbFen = null, _dbReq = 0, _dbChildren = [], _dbTurn = 'w';
function dbToggle() {
    let apri = !$('#db-content').is(':visible');
    $('#explore-compare').toggleClass('split', apri);   // aperto = affiancato al repertorio
    localStorage.setItem('dbOpen', apri ? '1' : '0');
    $('#db-content').slideToggle(160, function() { if (apri) dbLoad(); });
}
function dbSourceChanged() {
    $('#db-speeds, #db-ratings').toggle($('#db-source').val() === 'lichess');
    dbLoad();
}
// Scorrere l'albero a raffica non deve tradursi in una richiesta per fotogramma: l'API di
// Lichess risponde 429 e resti fuori un minuto.
let _dbTimer = null;
function dbLoad() { clearTimeout(_dbTimer); _dbTimer = setTimeout(dbFetch, 180); }
function dbFetch() {
    if (!_dbFen || !$('#db-content').is(':visible')) return;
    let db = $('#db-source').val(), p = { db: db, fen: _dbFen };
    let back = parseInt($('#db-since').val(), 10);
    if (back) {
        let y = new Date().getFullYear() - back;
        p.since = (db === 'masters') ? y : (y + '-01');   // masters vuole l'anno, il db online il mese
    }
    if (db === 'lichess') { p.speeds = $('#db-speeds').val(); p.ratings = $('#db-ratings').val(); }
    let myReq = ++_dbReq;
    $('#db-list').html(('<div class="empty-msg">' + tr("Interrogo il database…") + '</div>'));
    $('#db-games').empty();
    $.get('/api/explorer', p, function(d) { if (myReq === _dbReq) dbRender(d); })
        .fail(function() { if (myReq === _dbReq) $('#db-list').html(('<div class="empty-msg">' + tr("Server non raggiungibile.") + '</div>')); });
}
function dbTokenBox(msg) {
    return '<div class="empty-msg">' + msg + (' ' + tr("Serve un token personale Lichess, gratuito e senza permessi") + ': ') +
        ('<a href="https://lichess.org/account/oauth/token/create?description=openrepertoire" target="_blank" rel="noopener">' + tr("creane uno") + '</a>') +
        (' ' + tr("e incollalo qui. Resta sul tuo computer (lichess_token.txt), fuori da git.") + '</div>') +
        '<div class="db-setup"><input id="db-token" type="password" class="import-select" placeholder="lip_…" autocomplete="off">' +
        ('<button class="btn" onclick="dbSaveToken()">' + tr("Salva") + '</button></div>');
}
// Il server manda il motivo vero: qui si traduce, e quello che non si conosce si mostra
// com'e' invece di nasconderlo dietro un generico "non raggiungibile".
function dbErrMsg(err) {
    if (err === 'bad_token') return tr("Token rifiutato da Lichess: ricopialo per intero, o creane un altro.");
    if (err === 'token_formato') return tr("Il token contiene caratteri non validi (spazi, virgolette, a capo): ricopialo.");
    if (err === 'rate_limit') return tr("Limite richieste Lichess raggiunto: aspetta un minuto.");
    if (err === 'ssl_cert') return (tr("Python non riesce a verificare il certificato di Lichess (il browser sì).") + ' ') +
        (tr("Su macOS apri Applicazioni → Python 3.x") + ' → <b>Install Certificates.command</b> ' + tr("e riavvia l'app;") + ' ') +
        (tr("in alternativa installa il pacchetto") + ': <code>python3 -m pip install --user certifi</code>.');
    return (tr("Lichess non risponde. Il server dice") + ': <code>') + escHtml(String(err || '?')) + '</code>';
}
function dbSaveToken() {
    let tok = $('#db-token').val();
    if (!tok || !tok.trim()) return;
    $('#db-list').html(('<div class="empty-msg">' + tr("Verifico il token") + '…</div>'));
    $.ajax({
        url: '/api/lichess_token', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ token: tok }),
        success: function(r) {
            if (r.success) { showToast(tr("Token salvato ✓")); dbLoad(); }
            else $('#db-list').html(dbTokenBox(dbErrMsg(r.error)));
        },
        error: function() { $('#db-list').html(dbTokenBox(tr("Il server dell'app non ha risposto."))); }
    });
}
// Chiave di confronto: SAN senza fronzoli (+ # ! ?), che i due lati decorano diversamente
function sanKey(san) { return 'san:' + String(san || '').replace(/[+#!?]+$/, ''); }
function fmtGames(n) {
    if (n >= 1000000) return (n / 1000000).toFixed(1).replace('.0', '') + 'M';
    if (n >= 1000) return Math.round(n / 1000) + 'k';
    return String(n);
}
function dbRender(d) {
    $('#db-games').html(d.error || !d.moves || !d.moves.length ? '' : modelGamesHtml(d, exploreGame));   // fuori dall'elenco che scorre
    if (d.error === 'no_token') { $('#db-list').html(dbTokenBox('')); return; }
    if (d.error === 'bad_token') { $('#db-list').html(dbTokenBox(tr("Il token salvato non è più valido."))); return; }
    if (d.error) { $('#db-list').html('<div class="empty-msg">' + dbErrMsg(d.error) + '</div>'); return; }
    if (!d.moves.length) { $('#db-list').html(('<div class="empty-msg">' + tr("Nessuna partita in questa posizione: sei fuori dai sentieri battuti.") + '</div>')); return; }

    // Confronto per UCI *e* per SAN. Solo l'UCI non basta: l'arrocco ha due notazioni
    // (e8g8 "re di due case" contro e8h8 "re prende torre") e a seconda di chi la scrive
    // la stessa mossa non si riconosce. Il SAN e' unico per posizione, quindi risolve.
    let mie = {};
    _dbChildren.forEach(function(c) { mie[c.uci] = true; mie[sanKey(c.san)] = true; });
    let inRep = function(m) { return !!(mie[m.uci] || mie[sanKey(m.san)]); };
    let mioTurno = (_dbTurn === (explorePerspective === 'white' ? 'w' : 'b'));
    let tot = d.moves.reduce(function(a, m) { return a + m.games; }, 0) || 1;
    let rows = d.moves.map(function(m) {
        let u = sanToUci(exploreGame, m.san) || m.uci;
        let pct = 100 * m.games / tot;
        let g = m.games || 1;
        let mark = inRep(m) ? ('<span class="db-ok" title="' + tr("Nel repertorio") + '">✓</span>')
                 : (!mioTurno && _dbChildren.length ? ('<span class="db-gap" title="' + tr("Giocata qui, nessuna risposta preparata") + '">⚠</span>') : '');
        return '<div class="exp-move" onclick="exploreGo(\'' + u + '\')" onmouseenter="expHover(\'' + u + '\')" onmouseleave="expHover()" title="' +
            (m.rating ? (tr("Elo medio") + ' ') + m.rating + ' · ' : '') + m.games + ' partite">' +
            '<span class="exp-san">' + escHtml(m.san) + ' ' + mark + '</span>' +
            '<span class="db-bar">' +
                '<i class="db-w" style="width:' + (100 * m.white / g) + '%"></i>' +
                '<i class="db-d" style="width:' + (100 * m.draws / g) + '%"></i>' +
                '<i class="db-b" style="width:' + (100 * m.black / g) + '%"></i>' +
            '</span>' +
            '<span class="exp-count">' + fmtGames(m.games) + ' · ' + pct.toFixed(0) + '%</span></div>';
    }).join('');

    // La domanda vera: quanta della realtà è coperta dal corso quando tocca all'avversario
    let head = '';
    if (!mioTurno && _dbChildren.length) {
        let cov = d.moves.reduce(function(a, m) { return a + (inRep(m) ? m.games : 0); }, 0);
        let p = Math.round(100 * cov / tot);
        head = '<div class="db-cov"><span class="db-cov-n ' + (p >= 90 ? 'cov-hi' : (p >= 70 ? 'cov-mid' : 'cov-lo')) +
            '">' + p + ('%</span> ' + tr("delle partite qui è coperto dal tuo repertorio") + '</div>');
    }
    $('#db-list').html(head + rows + '<div class="lx-meta">' + fmtGames(d.total) + (' ' + tr("partite")) +
        (d.opening ? ' · ' + escHtml(d.opening) : '') + (' · ' + tr("barra: vittorie Bianco / patte / vittorie Nero") + ' · ' + tr("clic = gioca la mossa") + '</div>'));
}
// Partite modello (solo database Maestri): le migliori che passano da qui, si aprono su Lichess
function modelGamesHtml(d, g) {
    if (!d.games || !d.games.length) return '';
    return ('<div class="db-games"><div class="db-games-h">' + tr("Partite modello") + '</div>') + d.games.map(function(m) {
        let res = m.winner === 'white' ? '1-0' : (m.winner === 'black' ? '0-1' : '½-½');
        let mv = null;
        if (m.uci) { try { mv = new Chess(g.fen()).move({ from: m.uci.slice(0, 2), to: m.uci.slice(2, 4), promotion: m.uci[4] }); } catch (e) {} }
        return '<a class="db-game" href="https://lichess.org/' + encodeURIComponent(m.id) + '" target="_blank" rel="noopener">' +
            '<span>' + escHtml(m.white || '?') + (m.wr ? ' ' + m.wr : '') + ' – ' + escHtml(m.black || '?') + (m.br ? ' ' + m.br : '') + '</span>' +
            '<span class="db-game-meta">' + (mv ? escHtml(mv.san) + ' · ' : '') + res + (m.year ? ' · ' + m.year : '') + ' ↗</span></a>';
    }).join('') + '</div>';
}

// --- COPERTURA DEL REPERTORIO: le risposte frequenti dell'avversario che il repertorio non copre ---
// In background sul server (una richiesta all'explorer per posizione, al massimo 30): qui l'avanzamento.
let _covGaps = [];
function covParams() {
    let db = $('#db-source').val() || 'masters', p = { db: db, perspective: explorePerspective, course: exploreCourse || '', group: focusGroup };
    let back = parseInt($('#db-since').val(), 10);
    if (back) { let y = new Date().getFullYear() - back; p.since = db === 'masters' ? y : y + '-01'; }
    if (db === 'lichess') { p.speeds = $('#db-speeds').val(); p.ratings = $('#db-ratings').val(); }
    return p;
}
function covRun() {
    let p = covParams();
    $('#cov-run').prop('disabled', true);
    $('#cov-list').empty();
    $('#cov-status').html(tr("Interrogo il database…"));
    $.ajax({ url: '/api/coverage', type: 'POST', contentType: 'application/json', data: JSON.stringify(p) }).done(function(job) {
        if (job.error) { $('#cov-run').prop('disabled', false); $('#cov-status').empty(); $('#cov-list').html(job.error === 'no_token' ? dbTokenBox('') : '<div class="empty-msg">' + dbErrMsg(job.error) + '</div>'); return; }
        pxJob(job, function(n) { $('#cov-status').html(tr("Posizioni interrogate") + ': ' + n + pxCancelLink()); }).then(function(r) {
            $('#cov-run').prop('disabled', false);
            covRender(r, p);
        });
    }).fail(function() { $('#cov-run').prop('disabled', false); $('#cov-status').html(tr("Server non raggiungibile.")); });
}
function covRender(r, p) {
    if (!r.success) { $('#cov-status').empty(); $('#cov-list').html('<div class="empty-msg">' + (/^Cancelled/.test(String(r.error)) ? tr("Annullato.") : dbErrMsg(r.error)) + '</div>'); return; }
    _covGaps = r.gaps || [];
    let dbName = p.db === 'masters' ? tr("Maestri (OTB)") : tr("Online (Lichess)");
    $('#cov-status').html(`<div class="db-cov"><span class="db-cov-n ${r.covered >= 90 ? 'cov-hi' : (r.covered >= 70 ? 'cov-mid' : 'cov-lo')}">${r.covered}%</span> ${tr("delle partite arriva in fondo a una tua linea")}</div>`
        + `<div>${dbName} · ${r.asked} ${r.asked === 1 ? tr("posizione interrogata") : tr("posizioni interrogate")}${r.rest ? ' · ' + r.rest + '% ' + tr("non esplorato (limite di richieste)") : ''}</div>`);
    $('#cov-list').html(_covGaps.length ? _covGaps.map(function(g, i) {
        let tip = g.share + '% ' + tr("delle partite in questa posizione") + ' · ' + g.games + ' ' + tr("partite");
        return `<div class="exp-move cov-gap" role="button" tabindex="0" onclick="covOpen(${i})" title="${escHtml(tip)}">
            <span class="cov-line">${escHtml(g.line)} <b>${escHtml(g.san)}</b></span>
            <span class="exp-count">${g.weight.toLocaleString(I18N_LOCALE)}% ${tr("delle tue partite")}</span></div>`;
    }).join('') : '<div class="empty-msg">' + tr("Nessun buco sopra il 2% delle partite: il repertorio copre le risposte frequenti.") + '</div>');
}
// Apre in Esplora la posizione del buco (prima della risposta dell'avversario), col database aperto
function covOpen(i) {
    let g = _covGaps[i];
    if (!g) return;
    exploreStart = null; explorePath = g.path.slice(); exploreForward = [g.uci];
    exploreLoad();
    if (!$('#db-content').is(':visible')) dbToggle();
    document.getElementById('views').scrollTop = 0;
}
