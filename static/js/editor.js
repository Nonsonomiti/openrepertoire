// ===== AREA CORSI: EDITOR =====
// Costruzione e modifica di una variante sulla scacchiera, e l'editor della posizione di partenza (FEN).
// Usa la base di core.js.

// --- B4: EDITOR DI VARIANTE (costruzione mosse sulla scacchiera) ---
let editBoard = null, editGame = new Chess(), editMoves = [], editId = null, editStartFen = null, editOrient = 'white', _editInit = false;
let editStartMeta = { color: 'w', num: 1 }, setupBoard = null;
const STD_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
function fenMeta(fen) {
    if (!fen) return { color: 'w', num: 1 };
    let p = String(fen).split(' ');
    return { color: (p[1] === 'b' ? 'b' : 'w'), num: parseInt(p[5] || '1', 10) || 1 };
}

function initEditBoard() {
    editBoard = makeBoard('edit-board', function(orig, dest) {
        let mv = editGame.move({ from: orig, to: dest, promotion: 'q' });
        if (!mv) { editSync(false); return; }
        playMoveSound(mv);
        editMoves.push({ uci: mv.from + mv.to + (mv.promotion || ''), san: mv.san, comment: '' });
        editSync();
        renderEditMoves();
    });
    _editInit = true;
}
// Board dell'editor allineata alla linea costruita: ultima mossa evidenziata, muove chi ha il tratto
function editSync(animate) {
    if (!editBoard) return;
    cgPosition(editBoard, editGame, editMoves.length ? editMoves[editMoves.length - 1].uci : null, animate);
    cgMovable(editBoard, editGame, turnColor(editGame));
}
// Nuova variante pre-assegnata a un corso/capitolo (dal bottone + sull'header capitolo)
function newVariationIn(course, chapter, event) {
    if (event && event.stopPropagation) event.stopPropagation();
    openEditor(null, { course: course, chapter: chapter });
}
// openEditor(id)                -> modifica variante (le mosse cambiate la ri-collocano, srs/stats trasferiti)
// openEditor(id, {fork:true})   -> "forka": pre-carica da id ma salva come NUOVA variante (originale intatto)
// openEditor(null, {course,chapter}) -> nuova variante pre-assegnata a corso/capitolo
// openEditor(null, {moves:[uci], perspective, title, back}) -> nuova variante gia' avviata (dall'area
//   Personale: la risposta da preparare); back = la sezione in cui tornare dopo il salvataggio
let editBack = 'repertorio';
function openEditor(id, opts) {
    if (id && globalVariantsMap[id] && !globalVariantsMap[id].moves) { whenMoves(id, function() { openEditor(id, opts); }); return; }
    opts = opts || {};
    let fork = !!opts.fork;
    editBack = opts.back || 'repertorio';
    editId = (id && !fork) ? id : null;   // fork o creazione -> nessun id: il server genera una nuova variante
    editMoves = [];
    editGame = new Chess();
    editStartFen = null;
    $('#edit-status').text(fork ? tr("Fork: salvando crei una NUOVA variante (l’originale resta).") : '')
                     .css('color', 'var(--text-faint)');
    // autocomplete dei corsi/capitoli esistenti (per creare/riusare la struttura in-app)
    let cs = {}, chs = {};
    Object.keys(globalVariantsMap).forEach(function(k) { let v = globalVariantsMap[k]; if (v.course) cs[v.course] = 1; if (v.chapter) chs[v.chapter] = 1; });
    $('#dl-courses').html(Object.keys(cs).sort().map(function(c) { return '<option value="' + escHtml(c) + '">'; }).join(''));
    $('#dl-chapters').html(Object.keys(chs).sort().map(function(c) { return '<option value="' + escHtml(c) + '">'; }).join(''));
    if (id && globalVariantsMap[id]) {
        let v = globalVariantsMap[id];
        editStartFen = v.startFen || null;
        if (editStartFen) { try { editGame.load(editStartFen); } catch (e) {} }
        $('#edit-title').val((v.title || '') + (fork ? (' (' + tr("copia") + ')') : ''));
        $('#edit-course').val(v.course || '');
        $('#edit-chapter').val((v.chapter && v.chapter !== 'Generale') ? v.chapter : '');
        $('#edit-perspective').val(v.perspective === 'black' ? 'black' : 'white');
        editOrient = (v.perspective === 'black') ? 'black' : 'white';
        (v.moves || []).forEach(function(m) {
            let mv = playUci(editGame, m.uci);
            if (mv) editMoves.push({ uci: m.uci, san: mv.san, comment: m.comment || '', alts: m.alts || [], alt_notes: m.alt_notes || null, alt_nest: m.alt_nest || null });
        });
    } else {
        $('#edit-title').val(opts.title || '');
        $('#edit-course').val(opts.course || '');
        $('#edit-chapter').val((opts.chapter && opts.chapter !== 'Generale') ? opts.chapter : '');
        editOrient = (opts.perspective === 'black') ? 'black' : 'white';
        $('#edit-perspective').val(editOrient);
        (opts.moves || []).forEach(function(u) {
            let mv = playUci(editGame, u);
            if (mv) editMoves.push({ uci: u, san: mv.san, comment: '' });
        });
    }
    editStartMeta = fenMeta(editStartFen);
    $('#edit-setup').hide(); $('#edit-normal').show();
    renderStartFenNote();
    showView('edit');
    setTimeout(function() {
        if (!_editInit) initEditBoard();
        editBoard.set({ orientation: editOrient });
        editSync(false);
        renderEditMoves();
    }, 20);
}
function editFlip() { editOrient = (editOrient === 'white') ? 'black' : 'white'; if (editBoard) editBoard.set({ orientation: editOrient }); }
function editUndo() {
    if (!editMoves.length) return;
    editMoves.pop();
    editGame = new Chess();   // si rigioca tutto: undo() non attraversa le mosse nulle
    if (editStartFen) { try { editGame.load(editStartFen); } catch (e) {} }
    editMoves.forEach(function(m) { playUci(editGame, m.uci); });
    editSync();
    renderEditMoves();
}
function editClear() {
    editMoves = []; editGame = new Chess();
    if (editStartFen) { try { editGame.load(editStartFen); } catch (e) {} }
    editSync(false);
    renderEditMoves();
}
function editMoveLabel(i) {
    if (editStartMeta.color === 'b') {            // la linea parte da una mossa del Nero
        if (i === 0) return editStartMeta.num + '… ';
        return (i % 2 === 1) ? (editStartMeta.num + Math.floor((i + 1) / 2)) + '. ' : '';
    }
    return (i % 2 === 0) ? (editStartMeta.num + Math.floor(i / 2)) + '. ' : '';
}
function renderEditMoves() {
    if (!editMoves.length) { $('#edit-movelist').html(('<span class="empty-msg">' + tr("Trascina o clicca i pezzi per costruire la linea") + '…</span>')); return; }
    $('#edit-movelist').html(editMoves.map(function(m, i) {
        return '<span class="em-move">' + editMoveLabel(i) + escHtml(m.san) + '</span>';
    }).join(' '));
}
function renderStartFenNote() {
    if (editStartFen) {
        $('#edit-startfen-note').html((tr("Partenza personalizzata") + ' · ' + tr("tratto a") + ' <b>') + (editStartMeta.color === 'b' ? tr("Nero") : tr("Bianco")) +
            ('</b> · <span class="sfn-clear" role="button" tabindex="0" onclick="editResetStart()">' + tr("torna all'iniziale") + '</span>')).show();
    } else { $('#edit-startfen-note').hide().empty(); }
}
function editResetStart() {
    let go = function() {
        editStartFen = null; editStartMeta = fenMeta(null);
        editMoves = []; editGame = new Chess();
        editSync(false);
        renderStartFenNote(); renderEditMoves();
    };
    if (editMoves.length) uiConfirm(tr("Tornare alla posizione iniziale standard? Le mosse correnti verranno rimosse."), { danger: true, okText: tr("Azzera") }).then(function(ok) { if (ok) go(); });
    else go();
}
function editSave() {
    let title = $('#edit-title').val().trim();
    if (!title) { $('#edit-status').text(tr("Inserisci un titolo.")).css('color', 'var(--accent-red)'); return; }
    if (!editMoves.length) { $('#edit-status').text(tr("Aggiungi almeno una mossa.")).css('color', 'var(--accent-red)'); return; }
    $('#edit-status').text((tr("Salvataggio") + '…')).css('color', 'var(--text-faint)');
    $.ajax({
        url: '/api/save_variation', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({
            id: editId, title: title,
            course: $('#edit-course').val().trim(),
            chapter: $('#edit-chapter').val().trim(),
            perspective: $('#edit-perspective').val(),
            startFen: editStartFen,
            // i rami dell'autore viaggiano con la mossa (anche in un fork); una mossa rigiocata uguale li ritrova dal server
            moves: editMoves.map(function(m) { return (m.alts && m.alts.length) ? { uci: m.uci, comment: m.comment, alts: m.alts, alt_notes: m.alt_notes || undefined, alt_nest: m.alt_nest || undefined } : { uci: m.uci, comment: m.comment }; })
        }),
        success: function(res) {
            showToast(res.rekeyed ? tr("Variante salvata (ricollocata per le nuove mosse).") : tr("Variante salvata."), 'success');
            loadDueVariations();
            navTo(editBack);   // le viste personali, riaprendosi, ricaricano i loro elenchi
        }
        // 400/409 mostrati dal gestore $.ajaxError globale (toast)
    });
}

// --- B5: BOARD-EDITOR FEN (posizione di partenza, spare pieces) ---
function setupBoardInit(placement) {
    if (setupBoard) { try { setupBoard.destroy(); } catch (e) {} }
    setupBoard = Chessboard('setup-board', {
        draggable: true, sparePieces: true, dropOffBoard: 'trash',
        position: placement, pieceTheme: pieceThemeFn, orientation: editOrient
    });
}
function setupPrefillControls(fen) {
    let p = fen ? String(fen).split(' ') : ['', 'w', 'KQkq', '-'];
    $('#setup-turn').val(p[1] === 'b' ? 'b' : 'w');
    let cr = p[2] || '-';
    $('#ck-K').prop('checked', cr.indexOf('K') >= 0);
    $('#ck-Q').prop('checked', cr.indexOf('Q') >= 0);
    $('#ck-k').prop('checked', cr.indexOf('k') >= 0);
    $('#ck-q').prop('checked', cr.indexOf('q') >= 0);
    $('#setup-ep').val(p[3] && p[3] !== '-' ? p[3] : '');
}
function openSetup() {
    $('#setup-status').text('');
    setupPrefillControls(editStartFen || null);
    $('#edit-normal').hide(); $('#edit-setup').show();
    setTimeout(function() {
        setupBoardInit(editStartFen ? editStartFen.split(' ')[0] : 'start');
        setupBoard.resize();
    }, 20);
}
function setupStandard() {
    if (setupBoard) setupBoard.start(false);
    $('#setup-turn').val('w');
    $('#ck-K,#ck-Q,#ck-k,#ck-q').prop('checked', true);
    $('#setup-ep').val(''); $('#setup-status').text('');
}
function setupEmpty() {
    if (setupBoard) setupBoard.clear(false);
    $('#setup-turn').val('w');
    $('#ck-K,#ck-Q,#ck-k,#ck-q').prop('checked', false);
    $('#setup-ep').val(''); $('#setup-status').text('');
}
function setupFlip() { editOrient = (editOrient === 'white') ? 'black' : 'white'; if (setupBoard) setupBoard.orientation(editOrient); }
function setupCancel() { $('#edit-setup').hide(); $('#edit-normal').show(); if (editBoard) editBoard.set({ orientation: editOrient }); }
function setupComposeFen() {
    let placement = setupBoard ? setupBoard.fen() : '8/8/8/8/8/8/8/8';
    let turn = $('#setup-turn').val() === 'b' ? 'b' : 'w';
    let castle = ($('#ck-K').is(':checked') ? 'K' : '') + ($('#ck-Q').is(':checked') ? 'Q' : '') +
                 ($('#ck-k').is(':checked') ? 'k' : '') + ($('#ck-q').is(':checked') ? 'q' : '') || '-';
    let ep = ($('#setup-ep').val() || '').trim().toLowerCase();
    if (!/^[a-h][36]$/.test(ep)) ep = '-';
    return placement + ' ' + turn + ' ' + castle + ' ' + ep + ' 0 1';
}
function setupConfirm() {
    let fen = setupComposeFen();
    $('#setup-status').text((tr("Verifica") + '…')).css('color', 'var(--text-faint)');
    $.ajax({
        url: '/api/validate_fen', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ fen: fen }),
        success: function(res) {
            if (!res.valid) { $('#setup-status').text(res.error || tr("Posizione non valida.")).css('color', 'var(--accent-red)'); return; }
            editStartFen = (res.fen === STD_FEN) ? null : res.fen;
            editStartMeta = fenMeta(editStartFen);
            editMoves = []; editGame = new Chess();
            if (editStartFen) { try { editGame.load(editStartFen); } catch (e) {} }
            $('#edit-setup').hide(); $('#edit-normal').show();
            setTimeout(function() {
                if (editBoard) { editBoard.set({ orientation: editOrient }); editSync(false); }
                renderStartFenNote(); renderEditMoves();
            }, 10);
            showToast(editStartFen ? tr("Posizione di partenza impostata.") : tr("Posizione iniziale standard."), 'success');
        }
    });
}
