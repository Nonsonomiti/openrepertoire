// ===== ALLENAMENTO SU POSIZIONI (punti deboli, bivi) =====
// Una posizione alla volta, sulla scacchiera del training: arriva la mossa dell'avversario, giochi la tua.
// Vale ogni mossa del tuo repertorio da li' (stesso colore, tutti i corsi). Sbagli: vedi la freccia, la
// rigiochi giusta e la posizione torna in fondo alla coda. L'esito della prima prova entra nella mappa dei
// punti deboli della linea (/api/drill/result); la cadenza delle linee non cambia.
let drill = null;   // { title, items, i, ok, done, seq } mentre l'allenamento e' aperto
let _drillSeq = 0;

function drillActive() { return !!drill && $('#view-train').hasClass('active'); }
function stopDrill() { drill = null; $('#drill-bar').remove(); }

function startDrill(items, title) {
    if (!items || !items.length) { showToast(tr("Nessuna posizione da allenare qui."), 'error'); return; }
    _openSeq++; _stepSeq++;   // una variante che si stava aprendo non arriva piu'
    drill = { title: title, items: items.map(function(x) { return Object.assign({}, x); }), i: 0, ok: 0, done: 0, seq: ++_drillSeq };
    drill.orig = drill.items.map(function(x) { return Object.assign({}, x); });
    currentVariation = null; sessionKind = null; phase = 'NONE'; isPreviewing = false;
    showArea('corsi'); lsSet('area', 'corsi'); setNavActive('ripassa');
    $('#train-sidebar').hide();
    showView('train');
    // la scacchiera si e' spostata (lista a sinistra nascosta): chessground ricalcola le sue misure solo
    // a scroll o resize, e senza i clic cadrebbero sulle case di prima
    setTimeout(function() { window.dispatchEvent(new Event('resize')); }, 30);
    $('#train-chips').empty(); $('#read-controls, #read-note').hide(); $('#btn-hint, #btn-pause').hide();
    $('#title').text(title).attr('title', title);
    drillShow();
}

function drillItem() { return drill && drill.items[drill.i]; }

function drillShow() {
    let it = drillItem();
    if (!it) return drillSummary();
    let seq = drill.seq;
    it.tries = 0;
    $('#annotation-box').hide();
    $('#th-course').text(dn(it.course || 'Varie') + (it.chapter && it.chapter !== 'Generale' ? ' · ' + it.chapter : ''));
    let same = it.chapter === it.title;   // capitolo preso dal titolo: non ripeterlo
    $('#th-sub').text('· ' + (same ? '' : it.title + ' · ') + tr("giochi") + ' ' + (it.perspective === 'black' ? tr("col Nero") : tr("col Bianco")));
    $('#train-head').css('display', 'block');
    $('#move-progress').html((tr("Posizione") + ' <b>') + Math.min(drill.i + 1, drill.items.length) + '</b> / ' + drill.items.length +
        (it.again ? ' · ' + tr("di nuovo") : ''));
    board.set({ orientation: it.perspective === 'black' ? 'black' : 'white' });
    setCtxShapes([]);
    game.load(it.fen);
    // prima la posizione prima della mossa dell'avversario, poi la mossa animata (come nel ripasso)
    if (it.prev_fen && it.last) {
        cgMovable(board, game, null);
        cgPosition(board, new Chess(it.prev_fen), null, false);
        setTimeout(function() { if (drill && drill.seq === seq && drillItem() === it) { cgPosition(board, game, it.last); drillReady(it); } }, 120);
    } else {
        cgPosition(board, game, null, false);
        drillReady(it);
    }
}
function drillReady(it) {
    cgMovable(board, game, it.perspective === 'black' ? 'black' : 'white');
    setStatus(tr("Tocca a te") + ' (' + (it.perspective === 'black' ? tr("Nero") : tr("Bianco")) + ')', null);
}

function drillMove(orig, dest) {
    let it = drillItem();
    if (!it) return;
    let good = it.moves.find(function(m) { return m.uci.substring(0, 4) === orig + dest; });
    let mv = game.move({ from: orig, to: dest, promotion: (good && good.uci[4]) || 'q' });
    if (!mv) { cgPosition(board, game, it.last, false); cgMovable(board, game, it.perspective === 'black' ? 'black' : 'white'); return; }
    let first = it.tries === 0;
    it.tries++;
    if (!good) {
        game.undo();
        playSound('error');
        cgPosition(board, game, it.last);
        cgMovable(board, game, it.perspective === 'black' ? 'black' : 'white');   // si riprova
        setCtxShapes([moveArrow(it.moves[0].uci)]);
        setStatus(tr("Sbagliato! La mossa era") + ': ' + it.moves.map(function(m) { return m.san; }).join(' / ') + '. ' + tr("Riprova."), 'bad');
        if (first) {
            drillResult(it, false);
            drill.items.push(Object.assign({}, it, { again: true }));   // torna in fondo, una volta
        }
        return;
    }
    playMoveSound(mv);
    cgPosition(board, game, mv.from + mv.to);
    cgMovable(board, game, null);
    setCtxShapes([]);
    if (first) drillResult(it, true);
    setStatus(it.moves.length > 1 ? tr("Corretto!") + ' ' + tr("Nel repertorio da qui") + ': ' + it.moves.map(function(m) { return m.san; }).join(', ') : tr("Corretto!"), 'good');
    let seq = drill.seq;
    setTimeout(function() { if (drill && drill.seq === seq && drillItem() === it) { drill.i++; drillShow(); } }, it.moves.length > 1 ? 1400 : 700);
}

function drillResult(it, ok) {
    if (it.again) return;   // la seconda volta hai appena visto la risposta: non conta
    drill.done++; if (ok) drill.ok++;
    $.ajax({ url: '/api/drill/result', type: 'POST', contentType: 'application/json',
             data: JSON.stringify({ id: it.id, ply: it.ply, ok: ok }) });
}

function drillSummary() {
    cgMovable(board, game, null);
    setStatus(tr("Allenamento finito"), 'good');
    $('#move-progress').empty();
    $('#annotation-box').html(`<div class="summary-title">${tr("Allenamento finito")}</div>
        <div class="review-recent">${drill.ok} ${tr("su")} ${drill.done} ${tr("giuste al primo colpo")}</div>
        <button class="btn btn-success" id="btn-drill-again">${tr("Ricomincia")}<span class="kbd">${tr("Spazio")}</span></button>`).show();
    $('#btn-drill-again').click(function() { startDrill(drill.orig, drill.title); });
}

// --- Punti deboli: dalle Statistiche ---
let _weakItems = [];
function loadWeak() {
    $.get('/api/weak', { group: focusGroup }, function(d) {
        _weakItems = d.items || [];
        $('#weak-list').html(_weakItems.length ? _weakItems.map(function(w, i) {
            let tip = w.errors + ' ' + tr("errori negli ultimi") + ' ' + w.n + ' ' + tr("tentativi");
            return `<div class="note-item weak-item">
                <button class="note-mini-btn" onclick="openWeak(${i})" title="${tr("Apri la linea a questa posizione")}" aria-label="${tr("Apri la linea a questa posizione")}">${miniBoardHtml(w.fen, w.perspective === 'black')}</button>
                <div class="n-body">
                    <div class="weak-title">${escHtml(w.title)} <span class="exp-end-course">· ${escHtml(dn(w.course || ''))}</span></div>
                    <div class="n-line">${tr("Mossa")} ${moveNumberLabel(w.fen)} · ${w.lines === 1 ? tr("in 1 linea") : (tr("in") + ' ' + w.lines + ' ' + tr("linee"))}</div>
                    <div class="hard-err" title="${escHtml(tip)}">${w.rate}% · ${w.errors}/${w.n}</div>
                </div>
            </div>`;
        }).join('') : ('<div class="empty-msg">' + tr("Nessun errore registrato per posizione: si riempie con i ripassi.") + '</div>'));
        $('#btn-weak-drill').prop('hidden', !_weakItems.length);
    });
}
function moveNumberLabel(fen) {   // "12." col Bianco al tratto, "12..." col Nero
    let f = fen.split(' ');
    return (parseInt(f[5], 10) || 1) + (f[1] === 'b' ? '...' : '.');
}
function openWeak(i) { let w = _weakItems[i]; if (w) openExploreLine(w.id, w.ply); }
function drillWeak() { startDrill(_weakItems, tr("Punti deboli")); }

// --- Bivi: dalla Ripassa (gruppo attivo) o da Esplora (corso e colore scelti) ---
function drillForks(course, perspective) {
    $.get('/api/forks', { group: course ? '' : focusGroup, course: course || '', perspective: perspective || '' }, function(d) {
        let items = d.items || [];
        if (!items.length) { showToast(tr("Nessun bivio: servono linee imparate dove l'avversario ha più risposte."), 'error'); return; }
        let title = tr("Bivi") + (d.total > items.length ? ' · ' + items.length + ' ' + tr("di") + ' ' + d.total : '');
        startDrill(items, title);
    }).fail(function() { showToast(tr("Errore di comunicazione col server."), 'error'); });
}
