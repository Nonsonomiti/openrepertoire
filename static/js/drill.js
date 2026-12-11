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
    drill = { title: title, items: items.map(function(x) { return Object.assign({}, x); }), i: 0, ok: 0, done: 0, seq: ++_drillSeq };
    drill.orig = drill.items.map(function(x) { return Object.assign({}, x); });
    drillPrelude(title);
    drillShow();
}
// La vista del training senza variante: niente lista a sinistra, niente pausa/suggerimento
function drillPrelude(title) {
    _openSeq++; _stepSeq++;   // una variante che si stava aprendo non arriva piu'
    currentVariation = null; sessionKind = null; phase = 'NONE'; isPreviewing = false;
    showArea('corsi'); lsSet('area', 'corsi'); setNavActive('ripassa');
    $('#train-sidebar').hide();
    showView('train');
    // la scacchiera si e' spostata (lista a sinistra nascosta): chessground ricalcola le sue misure solo
    // a scroll o resize, e senza i clic cadrebbero sulle case di prima
    setTimeout(function() { window.dispatchEvent(new Event('resize')); }, 30);
    $('#train-chips').empty(); $('#read-controls, #read-note').hide(); $('#btn-hint, #btn-pause').hide();
    $('#title').text(title).attr('title', title);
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
    if (drill.walk) return walkMove(orig, dest);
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

// ===== RIPASSO AD ALBERO =====
// Il repertorio come lo incontri in partita: si parte dall'inizio, l'avversario sceglie una delle risposte del
// tuo repertorio (con le frequenze del database Lichess online se c'e' il token, altrimenti in proporzione
// alle linee che la giocano), tu rispondi; finche' resti nel repertorio. Solo linee imparate e non in pausa.
// Ogni tua mossa vale per la mappa dei punti deboli; la cadenza delle linee non cambia. Con "salta l'inizio
// gia' giocato bene oggi" le tue mosse gia' giuste oggi si giocano da sole.
function startWalk(opts) {
    if (!opts.perspectives || !opts.perspectives.length) { showToast(tr("Nessuna linea imparata da ripassare qui."), 'error'); return; }
    drill = { title: opts.title || tr("Ripasso ad albero"), walk: { opts: opts, games: 0 }, items: [], i: 0, ok: 0, done: 0, seq: ++_drillSeq };
    drillPrelude(drill.title);
    walkNewGame();
}
function walkFromReview() {   // dalla Ripassa: il gruppo attivo, i colori a turno
    let cols = {};
    (cachedLists.repertoire || []).forEach(function(v) { if (inFocus(v) && isLearned(v) && !v.paused) cols[v.perspective === 'black' ? 'black' : 'white'] = 1; });
    startWalk({ group: focusGroup, perspectives: ['white', 'black'].filter(function(c) { return cols[c]; }) });
}
function walkFromExplore() { startWalk({ course: exploreCourse, group: exploreCourse ? '' : focusGroup, perspectives: [explorePerspective] }); }
function walkNewGame() {
    let w = drill.walk;
    w.persp = w.opts.perspectives[w.games % w.opts.perspectives.length];
    w.games++; w.path = []; w.ok = 0; w.miss = 0; w.node = null;
    let side = w.persp === 'black' ? tr("col Nero") : tr("col Bianco");
    $('#title').text(drill.title).attr('title', drill.title);
    $('#th-course').text(w.opts.course ? dn(w.opts.course) : (w.opts.group ? groupName(w.opts.group) : tr("tutto il repertorio")));
    $('#th-sub').text('· ' + tr("giochi") + ' ' + side);
    $('#train-head').css('display', 'block');
    $('#annotation-box').hide();
    board.set({ orientation: w.persp });
    game.reset();
    cgPosition(board, game, null, false);
    cgMovable(board, game, null);
    setCtxShapes([]);
    walkProgress();
    walkStep();
}
function walkProgress() {
    let w = drill.walk;
    $('#move-progress').html(tr("Giuste") + ' <b>' + w.ok + '</b> · ' + tr("errori") + ' <b>' + w.miss + '</b>');
}
function walkLast() { let p = drill.walk.path; return p.length ? p[p.length - 1] : null; }
function walkStep() {
    let w = drill.walk, seq = drill.seq;
    $.ajax({ url: '/api/walk', type: 'POST', contentType: 'application/json',
             data: JSON.stringify({ path: w.path, perspective: w.persp, course: w.opts.course || '', group: w.opts.group || '' }) })
    .done(function(d) {
        if (!drill || drill.seq !== seq) return;
        w.node = d; w.firstTry = true;
        if (!d.moves.length) return walkEnd();
        if (d.mine) {
            let known = skipKnown && d.moves.find(function(m) { return knownToday().keys.has(knownKey(game.fen(), m.uci)); });
            if (known) return walkPlay(known);
            cgMovable(board, game, w.persp);
            setStatus(tr("Tocca a te") + ' (' + (w.persp === 'black' ? tr("Nero") : tr("Bianco")) + ')', null);
        } else {
            setStatus(tr("Mossa del computer") + '…', 'muted');
            walkPickOpp(d, function(m) { setTimeout(function() { if (drill && drill.seq === seq) walkPlay(m); }, 350); });
        }
    }).fail(function() { setStatus(tr("Errore di comunicazione col server."), 'bad'); });
}
// La risposta dell'avversario, a caso con un peso: partite del database online (stesse cadenze ed Elo del
// pannello Database di Esplora) o, senza token o senza dati, linee del repertorio che la giocano
function walkPickOpp(d, cb) {
    let pick = function(weights) {
        let tot = weights.reduce(function(a, x) { return a + x; }, 0), r = Math.random() * tot;
        for (let i = 0; i < d.moves.length; i++) { r -= weights[i]; if (r < 0) return cb(d.moves[i]); }
        cb(d.moves[d.moves.length - 1]);
    };
    let byLines = function() { pick(d.moves.map(function(m) { return m.lines; })); };
    if (d.moves.length === 1) return cb(d.moves[0]);
    $.get('/api/explorer', { db: 'lichess', fen: d.fen, speeds: $('#db-speeds').val(), ratings: $('#db-ratings').val() }).done(function(x) {
        if (!x || x.error || !x.moves || !x.moves.length) return byLines();
        let games = {};
        x.moves.forEach(function(m) { games[m.uci] = m.games; games[sanKey(m.san)] = m.games; });
        let w = d.moves.map(function(m) { return games[m.uci] || games[sanKey(m.san)] || 0; });
        if (!w.some(Boolean)) return byLines();
        pick(w.map(function(x) { return x || 0.5; }));   // anche una risposta che nel database non c'e' esce, di rado
    }).fail(byLines);
}
function walkPlay(m) {
    let w = drill.walk;
    let mv = playUci(game, m.uci);
    w.path.push(m.uci);
    cgMovable(board, game, null);
    cgPosition(board, game, m.uci);
    playMoveSound(mv);
    walkStep();
}
function walkMove(orig, dest) {
    let w = drill.walk, d = w.node;
    if (!d || !d.mine || !d.moves.length) { cgPosition(board, game, walkLast(), false); return; }
    let good = d.moves.find(function(m) { return m.uci.substring(0, 4) === orig + dest; });
    let fen = game.fen();
    let mv = game.move({ from: orig, to: dest, promotion: (good && good.uci[4]) || 'q' });
    if (!mv) { cgPosition(board, game, walkLast(), false); cgMovable(board, game, w.persp); return; }
    game.undo();
    if (!good) {
        playSound('error');
        cgPosition(board, game, walkLast());
        cgMovable(board, game, w.persp);
        setCtxShapes([moveArrow(d.moves[0].uci)]);
        setStatus(tr("Sbagliato! La mossa era") + ': ' + d.moves.map(function(m) { return m.san; }).join(' / ') + '. ' + tr("Riprova."), 'bad');
        if (w.firstTry) { w.miss++; walkResult(d.moves[0], false); }
        w.firstTry = false;
        walkProgress();
        return;
    }
    setCtxShapes([]);
    if (w.firstTry) { w.ok++; walkResult(good, true); rememberKnown(fen, good.uci); }
    setStatus(tr("Corretto!"), 'good');
    walkProgress();
    walkPlay(good);
}
function walkResult(m, ok) {
    $.ajax({ url: '/api/drill/result', type: 'POST', contentType: 'application/json', data: JSON.stringify({ id: m.id, ply: m.ply, ok: ok }) });
}
function walkEnd() {
    let w = drill.walk;
    cgMovable(board, game, null);
    setStatus(tr("Fine del repertorio"), 'good');
    let g = new Chess(), sans = w.path.map(function(u, i) { let m = playUci(g, u); return (i % 2 === 0 ? (i / 2 + 1) + '. ' : '') + (m ? m.san : u); });
    $('#annotation-box').html(`<div class="summary-title">${tr("Fine del repertorio")}</div>
        <div class="summary-moves">${escHtml(sans.join(' '))}</div>
        <div class="review-recent">${w.ok} ${tr("giuste al primo colpo")} · ${w.miss} ${w.miss === 1 ? tr("errore") : tr("errori")}</div>
        <button class="btn btn-success" id="btn-drill-again">${tr("Un'altra partita")}<span class="kbd">${tr("Spazio")}</span></button>`).show();
    $('#btn-drill-again').click(function() { walkNewGame(); });
}
