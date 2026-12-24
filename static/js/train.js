// ===== AREA CORSI: TRAINING =====
// Apertura delle varianti, modalita' lettura, Impara/Consolida/Ripassa (fasi, errori, riepilogo,
// valutazione), anteprima delle mosse secondarie e scorciatoie da tastiera. Usa la base di core.js.

// Porta in vista la variante attiva nella sidebar di sessione con lo scroll minimo (solo la sidebar).
// Una variante puo' stare in piu' gruppi: si usa la copia gia' visibile (quella cliccata), altrimenti
// quella con meno contenitori chiusi. Gruppi/corsi/capitoli aperti qui per mostrarla non si salvano
// e si richiudono quando la linea attiva va altrove (restano aperti solo quelli aperti a mano).
let _autoOpen = [];
function scrollActiveVarIntoView() {
    let sb = document.getElementById('train-sidebar');
    if (!sb || sb.offsetParent === null || !currentVariation) return;
    fillLazyFor('session-list', currentVariation.id);
    let els = Array.from(sb.querySelectorAll(`.var-container[data-var-id="${currentVariation.id}"]`));
    if (!els.length) return;
    let el = els.find(function(e) { return e.offsetParent !== null; });
    _autoOpen.forEach(function(id) { let c = document.getElementById(id); if (c && expandedCourses[id] !== true) c.style.display = 'none'; });
    _autoOpen = [];
    let closed = function(e) { let n = 0; for (let c = e.parentElement; c && c !== sb; c = c.parentElement) if (c.style.display === 'none') n++; return n; };
    if (!el) el = els.reduce(function(b, e) { return closed(e) < closed(b) ? e : b; });
    for (let c = el.parentElement; c && c !== sb; c = c.parentElement) {
        if (c.style.display === 'none') { c.style.display = 'block'; if (c.id) _autoOpen.push(c.id); }
    }
    let sr = sb.getBoundingClientRect(), er = el.getBoundingClientRect();
    if (er.top < sr.top) sb.scrollTop += er.top - sr.top;
    else if (er.bottom > sr.bottom) sb.scrollTop += er.bottom - sr.bottom;
}

// --- APERTURA VARIANTI: mosse e commenti arrivano a richiesta ---
// L'elenco e' leggero (/api/due non manda le mosse): una variante si scarica quando la apri e
// la successiva si pre-carica mentre studi questa, cosi' "Prossima variante" resta istantaneo.
let _movesReq = {}, _openSeq = 0, _stepSeq = 0;
function loadMoves(id) {
    let v = globalVariantsMap[id];
    if (!v) return $.Deferred().reject().promise();
    if (v.moves) return $.Deferred().resolve(v).promise();
    if (!_movesReq[id]) {
        let req = $.getJSON('/api/variation', { id: id }).then(function(full) {
            full.moves.forEach(function(m, i) {
                m.text = reflowComment(stripCmds(m.comment)); m.shapes = commentShapes(m.comment);
                if (m.alt_notes && !m.alt_pgn && !m.alt_prose) m.alt_pgn = altPgnFromNotes(m);
                let n = noteText(full.startFen, full.moves, i, m);
                m.note = n.text; m.branchText = n.notes;   // cio' che si mostra
            });
            v.moves = full.moves;
            return v;
        });
        req.always(function() { delete _movesReq[id]; });
        _movesReq[id] = req;
    }
    return _movesReq[id];
}
// Apre una variante quando le sue mosse ci sono; se intanto ne hai aperta un'altra vince l'ultimo clic
function whenMoves(id, cb) {
    let seq = ++_openSeq;
    loadMoves(id).then(function(v) { if (seq === _openSeq) { _stepSeq++; cb(v); } });
}
function prefetchNext() { let nv = currentVariation && getNextVariation(); if (nv) loadMoves(nv.id); }
// Timer del training legati alla variante corrente: se nel frattempo ne apri un'altra non scattano
// (prima una mossa del computer in coda poteva finire sulla variante nuova).
function later(fn, ms) { let s = _stepSeq; window.setTimeout(function() { if (s === _stepSeq) fn(); }, ms); }
function lastPlayedUci() { return (currentVariation && currentVariation.moves && moveIndex > 0) ? currentVariation.moves[moveIndex - 1].uci : null; }
function resetTrainBoard() { syncPauseBtn(); cgMovable(board, game, null); cgPosition(board, new Chess(), null, false); setCtxShapes([]); $('#btn-hint').hide(); }

// --- READ MODE ---
function startReadMode(id, modeContext, atMove) {
    whenMoves(id, function(v) {
        stopDrill();
        isPreviewing = false;
        currentListMode = modeContext;
        currentVariation = v;
        phase = 'READ'; waitingForAck = false;
        pendingOppMove = null; pendingOppFen = null;
        sessionKind = 'read'; renderSessionSidebar('read');
        showView('train'); updateTrainHead();
        highlightActiveVar();
        board.set({ orientation: currentVariation.perspective });
        $('#title').text((tr("Lettura") + ": ") + currentVariation.title).attr('title', (tr("Lettura") + ": ") + currentVariation.title);
        $('#status').hide(); $('#read-controls').css('display', 'flex');
        jumpToReadMove(atMove || 0);
        prefetchNext();
    });
}

function nextMoveRead() {
    clearPreview();
    if (moveIndex < currentVariation.moves.length) {
        let m = currentVariation.moves[moveIndex];
        let mv = playUci(game, m.uci);
        moveIndex++;
        cgPosition(board, game, m.uci);
        playMoveSound(mv);
        updateReadModeUI();
    }
}

function prevMoveRead() {
    clearPreview();
    if (moveIndex > 0) {
        moveIndex--;
        replayTo(game, moveIndex);   // non undo(): dopo una mossa nulla chess.js non ha storia
        cgPosition(board, game, lastPlayedUci());
        updateReadModeUI();
    }
}

function jumpToReadMove(targetIndex) {
    clearPreview();
    replayTo(game, targetIndex);
    moveIndex = targetIndex;
    cgPosition(board, game, lastPlayedUci(), false);
    updateReadModeUI();
}

function updateReadModeUI() {
    waitingForAck = false;
    let moves = currentVariation.moves;
    let atEnd = (moveIndex >= moves.length);
    setCtxShapes(moveIndex > 0 ? moves[moveIndex - 1].shapes : []);   // frecce e cerchi dell'autore
    syncTrainMovable();

    let html = `<div id="read-text" class="read-text">`;
    if (moveIndex === 0) {
        html += `<div class="read-hint">${tr("Inizio variante. Usa lo Spazio o le frecce della tastiera per scorrere. Tasto F per girare.")}</div>`;
    }

    for (let i = 0; i < moves.length; i++) {
        let m = moves[i];
        let moveStr = `${moveLabel(i)} ${m.san}`;
        let isCurrent = (i === moveIndex - 1);
        let isFuture = (i >= moveIndex);

        let moveCls = isCurrent ? 'is-current' : (isFuture ? 'is-future' : 'is-past');

        html += `<div class="rd-move"${isCurrent ? ' id="read-cur"' : ''}>`;
        html += `<span class="san-link ${moveCls}" onclick="jumpToReadMove(${i+1})">${moveStr}</span>`;
        if (m.note) {
            html += ` <span class="rd-comment${isFuture ? ' is-future' : ''}">${parseCommentMoves(m.note, i).replace(/\n/g, '<br>')}</span>`;
        }
        html += `</div>`;
    }
    html += `</div>`;

    if (atEnd && moves.length > 0) {
        html += `<hr class="anno-hr">`;
        let nextVar = getNextVariation();
        if (nextVar) html += `<button class="btn btn-success" id="btn-next-var">${tr("Prossima variante")}<span class="kbd">${tr("Spazio")}</span></button>`;
        else html += `<div class="anno-end">${tr("Hai concluso questo elenco.")}</div>`;
    }

    $('#annotation-box').html(html).show();
    $('#read-note').show(); noteBindRead();

    if (atEnd && moves.length > 0) {
        $('#btn-next-var').click(function() {
            clearPreview();
            let nextVar = getNextVariation();
            if (nextVar) startReadMode(nextVar.id, currentListMode);
        });
    }

    // Porta in vista la mossa corrente nel pannello scrollabile
    let curEl = document.getElementById('read-cur');
    if (curEl) curEl.scrollIntoView({block: 'nearest'});
    updateProgress();
}

// --- RIPASSO: SALTA L'INIZIO GIA' GIOCATO BENE OGGI (opzione nel menu del tema) ---
// Le linee di un corso condividono le prime mosse: ripassandone venti di fila si rigioca venti volte
// lo stesso tronco. Le tue mosse giocate giuste al primo colpo oggi si ricordano per posizione, e una
// linea riparte dalla prima tua mossa non ancora fatta oggi (almeno una tocca sempre a te).
let skipKnown = lsGet('skipKnown') === '1', _known = null;
function toggleSkipKnown(on) { skipKnown = !!on; lsSet('skipKnown', on ? '1' : '0'); }
function knownToday() {
    let day = new Date().toDateString();
    if (!_known || _known.day !== day) {
        let s = null; try { s = JSON.parse(lsGet('knownToday')); } catch (e) {}
        _known = { day: day, keys: new Set(s && s.day === day ? s.keys : []) };
    }
    return _known;
}
function knownKey(fen, uci) { return fen.split(' ').slice(0, 4).join(' ') + '|' + uci; }
function rememberKnown(fen, uci) {
    let k = knownToday();
    k.keys.add(knownKey(fen, uci));
    lsSet('knownToday', JSON.stringify({ day: k.day, keys: Array.from(k.keys) }));
}
function knownPrefix(v) {   // -> { idx: da dove ripartire, skipped: tue mosse saltate }
    let keys = knownToday().keys, g = new Chess(), user = v.perspective === 'white' ? 'w' : 'b';
    if (v.startFen) g.load(v.startFen);
    let skipped = 0, lastUser = -1;
    for (let i = 0; i < v.moves.length; i++) {
        let m = v.moves[i];
        if (g.turn() === user && m.uci !== '0000') {
            if (!keys.has(knownKey(g.fen(), m.uci))) return { idx: i, skipped: skipped };
            skipped++; lastUser = i;
        }
        playUci(g, m.uci);
    }
    return { idx: lastUser, skipped: skipped - 1 };   // tutta nota: si rigioca solo la tua ultima mossa
}

// --- TRAINING (CHESSABLE STYLE) ---
function startTraining(id, modeContext) {
    whenMoves(id, function(v) {
        stopDrill();
        isPreviewing = false;
        currentListMode = modeContext;
        currentVariation = v;
        moveIndex = 0;
        // Una variante gia' studiata si RIPASSA (interrogata), anche dopo un lapse: rivederla
        // mossa per mossa come nuova regalerebbe pure una valutazione piu' generosa.
        phase = isLearned(currentVariation) ? 'REVIEW' : 'LEARN';
        reviewSession = isLearned(currentVariation);
        madeMistake = false;
        mistakeCount = 0; missedPlies = [];
        mistakeReviewQueue = [];
        mistakeReviewRound = 0;
        currentMistakeIdxInQueue = 0;
        consolidateRound = 0;
        pendingOppMove = null; pendingOppFen = null;
        waitingForAck = false;
        showView('train'); updateTrainHead();
        if (!sessionKind) $('#train-sidebar').hide();
        highlightActiveVar();

        replayTo(game, 0);
        board.set({ orientation: currentVariation.perspective });
        let skip = (skipKnown && phase === 'REVIEW') ? knownPrefix(currentVariation) : null;
        if (skip && skip.skipped > 0) {
            moveIndex = skip.idx;
            replayTo(game, moveIndex);
            $('#train-chips').append(('<span>' + tr("Saltate") + ' ') + skip.skipped + (skip.skipped === 1 ? (' ' + tr("mossa già giocata")) : (' ' + tr("mosse già giocate"))) + (' ' + tr("oggi") + '</span>'));
        }
        userMovesAsked = userMovesFrom(currentVariation, moveIndex); askedFrom = moveIndex;
        cgPosition(board, game, lastPlayedUci(), false);
        setStatus("", null); $('#read-controls, #read-note').hide();
        updateTitle(); handleStep();
        prefetchNext();
        loadRepAlternatives(v);
    });
}

// M6: le altre mosse del repertorio (altre linee, trasposizioni, rami dell'autore) per ogni mossa tua di
// questa linea. Giocarne una non e' un errore: si chiede di riprovare. Finche' la risposta non arriva
// vale la regola di prima (conta solo la mossa della linea).
let repAlts = { id: null, alts: {} };
function loadRepAlternatives(v) {
    repAlts = { id: v.id, alts: {} };
    $.ajax({ url: '/api/rep_alternatives', type: 'POST', contentType: 'application/json',
             data: JSON.stringify({ id: v.id }),
             success: function(res) { if (repAlts.id === v.id) repAlts.alts = (res && res.alts) || {}; } });
}
function repAlternativeAt(idx, uci) {
    if (!currentVariation || repAlts.id !== currentVariation.id) return null;
    return (repAlts.alts[idx] || []).find(a => a.uci.substring(0, 4) === uci) || null;
}

function updateTitle() {
    // il lato giocato e' gia' nella riga sotto ("giochi col ..."): qui solo fase + titolo
    let t = (phase === 'CONSOLIDATE') ? (tr("Fase 2") + " (") + (consolidateRound + 1) + "/2): " + currentVariation.title
                                      : (phase === 'LEARN' ? (tr("Fase 1") + ": ") : (tr("Ripasso") + ": ")) + currentVariation.title;
    $('#title').text(t).attr('title', t);   // troncato a 2 righe via CSS: testo intero nel tooltip
}

function checkUserTurn() {
    let userColor = currentVariation.perspective === 'white' ? 'w' : 'b';
    let startTurn = getStartTurn();
    let turnAtIndex = (moveIndex % 2 === 0) ? startTurn : (startTurn === 'w' ? 'b' : 'w');
    return turnAtIndex === userColor;
}

// Commento "vero" = testo dal PGN: m.text o il testo dentro i rami dell'autore (nei Chessable spesso
// tutto il commento sta li': "6. Bc4 (6. Bc4 {is always a typical setup...})").
// I rami fatti di sole mosse NON contano: sulla mossa del computer il Learn non si ferma per loro.
function hasRealAnnotation(m) { return !!(m && (m.text || m.branchText)); }

// I PGN vanno a capo ogni ~80 caratteri anche a meta' frase (lo standard tratta quegli a capo come
// spazi): un a capo che non chiude una frase, o seguito da minuscola, torna spazio. Le righe vuote
// e gli a capo dopo . ! ? : restano.
function reflowComment(text) {
    return String(text || '').replace(/\r\n?/g, '\n')
        .replace(/([^\n])[ \t]*\n[ \t]*(?=[^\n])/g, function(all, prev, off, str) {
            let next = str.charAt(off + all.length);
            return (/[.!?:]/.test(prev) && !/[a-z]/.test(next)) ? prev + '\n' : prev + ' ';
        });
}

// Commento della mossa + rami dell'autore. moves[i].alt_pgn (vedi app.py) = "( 6. Be3 ) ( { and } 6. Be2 {...} )":
// commenti, mosse e rami annidati come stanno nel file, ogni ramo principale su una riga sua.
// alt_prose = export chessable-to-pgn: li' ogni mossa citata nel testo del corso diventa un ramo, e il
// testo dell'autore torna leggendo di fila, senza parentesi, ogni ramo fino in fondo e poi le sue
// alternative, dall'ultima alla prima ("13. Kh1, we can develop with 13... Bb7 or 13... Nbd7. You might
// also wonder, but what about 13. Qg3?"). Linee importate prima: solo moves[i].alts (le mosse dei rami).
// Un ramo senza testo che ripete la linea stessa non si mostra (nei Chessable si apre per niente).
// Davanti a ogni mossa e a ogni commento un @@StartFEN@@ fa giocare le SAN cliccate dalla posizione
// giusta. -> { text, notes: c'e' testo nei rami }
// Linee importate con la 1.2.1 e la 1.2.2: i commenti dentro i rami stavano in alt_notes = {"Nf6 e5":
// [prima della 1a mossa, dopo la 1a, dopo la 2a]}. Qui tornano PGN, cosi' si leggono (e si risalvano) come gli altri.
function altPgnFromNotes(m) {
    return (m.alts || []).map(function(a) {
        let n = (m.alt_notes[a.join(' ')] || []).map(function(t) { return t ? '{ ' + t.replace(/}/g, ' ') + ' }' : ''; });
        return ['(', n[0]].concat(...a.map(function(san, j) { return [san, n[j + 1]]; }), ')').filter(Boolean).join(' ');
    }).join(' ');
}
const NAG_SYMBOLS = { 1: '!', 2: '?', 3: '!!', 4: '??', 5: '!?', 6: '?!', 7: '□', 10: '=', 13: '∞', 14: '⩲', 15: '⩱',
                      16: '±', 17: '∓', 18: '+−', 19: '−+', 146: 'N' };
function noteText(startFen, moves, i, m) {
    let prose = !!m.alt_prose, out = m.text || '';
    let src = m.alt_prose || m.alt_pgn || (m.alts || []).map(function(a) { return '( ' + a.join(' ') + ' )'; }).join(' ');
    if (!src) return { text: out, notes: false };

    // 1) Il PGN diventa un albero. Ramo = [mossa...]; mossa = { san, fen prima e dopo (null = non si gioca),
    //    pre/post: commenti prima e dopo, nags, vars: i rami alternativi a lei }. root = moves[i].
    let g = new Chess();
    if (startFen) g.load(startFen);
    for (let k = 0; k < i; k++) playUci(g, moves[k].uci);
    let root = { fen: g.fen(), pre: [], post: [], nags: [], vars: [] };
    root.next = playUci(g, moves[i].uci) ? g.fen() : null;
    let line = [root], stack = [], pre = [], after = false, notes = false;
    (src.match(/\{[^}]*\}|\$\d+|[()]|[^\s(){}$]+/g) || []).forEach(function(tok) {
        let last = line[line.length - 1];
        if (tok === '(') {
            if (!last) return;
            let v = []; v.start = last.fen; v.tail = [];   // un ramo parte da dove partiva la mossa che sostituisce
            last.vars.push(v); stack.push([line, pre]); line = v; pre = []; after = false;
        } else if (tok === ')') {
            if (!stack.length) return;
            line.tail = pre; [line, pre] = stack.pop(); after = false;
        } else if (tok[0] === '{') {
            let t = reflowComment(stripCmds(tok.slice(1, -1)));
            if (t) { notes = true; (after ? last.post : pre).push(t); }
        } else if (tok[0] === '$') {
            if (after) last.nags.push(parseInt(tok.slice(1), 10));
        } else if (!/^(\d+\.*|\*|1-0|0-1|1\/2-1\/2)$/.test(tok)) {   // una mossa (i numeri si riscrivono)
            let fen = last ? last.next : line.start, mv = null, next = null;
            if (fen && tok === '--') {   // mossa nulla ("13... -- 14. Nh4": la minaccia): passa solo il tratto
                let f = fen.split(' ');
                if (f[1] === 'b') f[5] = String(parseInt(f[5], 10) + 1);
                f[1] = f[1] === 'w' ? 'b' : 'w'; f[3] = '-';
                mv = { san: '--' }; next = f.join(' ');
            } else if (fen && g.load(fen) && (mv = g.move(tok))) next = g.fen();
            line.push({ san: mv ? mv.san : tok, raw: tok, fen: mv ? fen : null, next: next,
                        pre: pre, post: [], nags: [], vars: [] });
            pre = []; after = true;
        }
    });
    let trailing = stack.length ? [] : pre;   // testo dopo i rami, prima della mossa seguente

    // 2) Il testo
    let piece = out, mark = null;
    function put(t, glue) {   // glue: niente spazio prima (punteggiatura che chiude, parentesi)
        if (piece && !glue && !/[\s(]$/.test(piece)) out += ' ';
        out += t; piece = t;
    }
    function at(fen) { if (fen !== mark) { out += '@@StartFEN@@' + (fen || '') + '@@EndFEN@@'; mark = fen; } }
    function say(list, fen) { list.forEach(function(t) { at(fen); put(t, /^[,.;:!?)]/.test(t)); if (RAW_FEN.test(t)) mark = undefined; }); }   // dopo un FEN scritto nel testo il marcatore va rimesso
    function move(it, numbered) {
        say(it.pre, it.fen);
        let label = it.san;
        if (it.fen) {   // dopo un commento o un ramo il nero riprende col numero, come nel PGN
            let f = it.fen.split(' ');
            label = f[1] === 'w' ? f[5] + '. ' + it.san : (numbered || it.pre.length ? f[5] + '... ' + it.san : it.san);
        }
        at(it.fen); put(label);
        it.nags.forEach(function(n) { if (NAG_SYMBOLS[n]) put(NAG_SYMBOLS[n], n <= 6); });
        say(it.post, it.next);
    }
    function end(v) { return v.length ? v[v.length - 1].next : v.start; }
    function asPgn(v) {   // come nel PGN: (mossa commento (alternativa) mossa ...)
        put('(');
        v.forEach(function(it, k) {
            move(it, k === 0 || v[k - 1].post.length || v[k - 1].vars.length);
            it.vars.forEach(asPgn);
        });
        say(v.tail, end(v));
        put(')', true);
    }
    function asProse(v) {   // il ramo fino in fondo, poi le alternative dall'ultima alla prima
        v.forEach(function(it, k) { move(it, k === 0 || v[k - 1].post.length); });
        say(v.tail, end(v));
        for (let k = v.length - 1; k >= 0; k--) v[k].vars.forEach(asProse);
    }
    function bare(v) { return !v.tail.length && v.every(function(it, j) { return !it.pre.length && !it.post.length && !it.vars.length && moves[i + j] && moves[i + j].san === it.raw; }); }
    root.vars.forEach(function(v) {
        if (prose) return asProse(v);
        if (bare(v)) return;
        if (piece) { out += '\n'; piece = '\n'; }
        asPgn(v);
    });
    say(trailing, root.next);
    return { text: out, notes: notes };
}

// Ogni passo del training finisce riallineando chi puo' muovere (e il bottone suggerimento)
function handleStep() { _handleStep(); syncTrainMovable(); }
function _handleStep() {
    hintLevel = 0;
    updateProgress();

    if (phase === 'REVIEW_ERRORS') {
        if (mistakeReviewQueue.length === 0) { showSummary(); return; }
        let missedIdx = mistakeReviewQueue[currentMistakeIdxInQueue];
        moveIndex = missedIdx;

        replayTo(game, missedIdx);
        cgPosition(board, game, lastPlayedUci(), false);
        setCtxShapes([]);
        setStatus(`${tr("Errore")} ${currentMistakeIdxInQueue + 1}/${mistakeReviewQueue.length} (${tr("Ciclo")} ${mistakeReviewRound + 1}/3): tocca a te`, 'warn');
        $('#annotation-box').hide();
        return;
    }

    if (moveIndex >= currentVariation.moves.length) {
        setCtxShapes([]);
        if (phase === 'LEARN') {
            setStatus(tr("Spiegazione terminata!"), 'info');
            phase = 'CONSOLIDATE'; waitingForAck = true;
            $('#annotation-box').html(`
                    <strong class="anno-strong">${tr("Ottimo lavoro!")}</strong><br><br>
                    ${tr("Hai letto le idee dietro questa linea.")}<br>${tr("Ora giocala di fila a memoria.")}<br>
                    <button class="btn btn-success" id="btn-start-consolidation">${tr("Inizia consolidamento")}<span class="kbd">${tr("Spazio")}</span></button>
                `).show();
            $('#btn-start-consolidation').click(restartLine);
            return;
        } else if (phase === 'CONSOLIDATE' || phase === 'REVIEW') {
            // Fase 2 si rigioca DUE volte: gli errori delle due passate si accumulano
            // e vengono presentati (3 cicli) solo alla fine della seconda.
            if (phase === 'CONSOLIDATE' && consolidateRound === 0) {
                consolidateRound = 1; waitingForAck = true;
                setStatus(tr("Prima passata completata!"), 'good');
                $('#annotation-box').html(`
                        <strong class="anno-strong">${tr("Passata 1 di 2 completata.")}</strong><br><br>
                        ${tr("Rigiocala un'altra volta per fissarla.")}<br>
                        <button class="btn btn-success" id="btn-start-consolidation">${tr("Seconda passata")}<span class="kbd">${tr("Spazio")}</span></button>
                    `).show();
                $('#btn-start-consolidation').click(restartLine);
                return;
            }
            if (mistakeReviewQueue.length > 0) {
                phase = 'REVIEW_ERRORS';
                // Assicura l'ordine cronologico degli errori nella variante
                mistakeReviewQueue.sort((a, b) => a - b);
                mistakeReviewRound = 0;
                currentMistakeIdxInQueue = 0;
                setStatus(tr("Fase di revisione errori in avvio..."), 'warn');
                later(handleStep, 1000);
                return;
            } else { showSummary(); return; }
        }
    }

    let expectedMove = currentVariation.moves[moveIndex];
    let isUserTurn = checkUserTurn() && expectedMove.uci !== '0000';   // la mossa nulla si gioca da sola
    let myColorName = currentVariation.perspective === 'white' ? tr("Bianco") : tr("Nero");
    let oppColorName = currentVariation.perspective === 'white' ? tr("Nero") : tr("Bianco");

    if (isUserTurn) {
        setStatus(`${tr("Tocca a te")} (${myColorName})`, null);
        if (phase === 'LEARN') {
            waitingForAck = true;
            let targetMoveHTML = `<div class="learn-prompt">${tr("Cosa giocare ora")}: <strong>${expectedMove.san}</strong></div>`;
            let commentHTML = expectedMove.note ? `<div class="learn-comment">${parseCommentMoves(expectedMove.note, moveIndex).replace(/\n/g, '<br>')}</div>` : '';
            $('#annotation-box').html(`${targetMoveHTML}${commentHTML}<button class="btn" id="btn-avanti">${tr("Fammi muovere")}<span class="kbd">${tr("Spazio")}</span></button>`).show();
            // la mossa da imparare come freccia, piu' le frecce dell'autore
            setCtxShapes(expectedMove.shapes.concat([moveArrow(expectedMove.uci)]));

            $('#btn-avanti').click(function() {
                clearPreview();
                $('#annotation-box').hide();
                setCtxShapes([]);   // via le frecce: la mossa ora si gioca a memoria
                // Prima di lasciarti muovere, la mossa dell'avversario viene rianimata
                // (input bloccato per la durata dell'animazione).
                if (pendingOppMove) { playPendingOppMove(); later(function() { waitingForAck = false; syncTrainMovable(); }, animSpeed + 100); }
                else { waitingForAck = false; syncTrainMovable(); }
            });
        } else { waitingForAck = false; $('#annotation-box').hide(); setCtxShapes([]); }
    } else {
        setStatus(`${tr("Mossa del computer")} (${oppColorName})...`, 'muted');
        if (phase === 'LEARN' && hasRealAnnotation(expectedMove)) {
            waitingForAck = true;
            $('#annotation-box').html(`
                    <div class="learn-prompt is-opp">${expectedMove.uci === '0000' ? tr("Nota finale") : (tr("Il computer gioca") + ': <strong>') + expectedMove.san + '</strong>'}</div>
                    <div class="learn-comment">${parseCommentMoves(expectedMove.note, moveIndex).replace(/\n/g, '<br>')}</div>
                    <button class="btn" id="btn-avanti">${tr("Avanti")}<span class="kbd">${tr("Spazio")}</span></button>
                `).show();
            setCtxShapes(expectedMove.shapes);

            $('#btn-avanti').click(function() {
                clearPreview();
                waitingForAck = false;
                $('#annotation-box').hide();
                executeComputerMove();
            });
        } else {
            waitingForAck = false; $('#annotation-box').hide(); setCtxShapes([]);
            later(executeComputerMove, 400);
        }
    }
}

// Consolidamento: si rigioca la linea dall'inizio
function restartLine() {
    clearPreview();
    $('#annotation-box').hide(); waitingForAck = false;
    moveIndex = 0; replayTo(game, 0); cgPosition(board, game, null, false);
    updateTitle(); handleStep();
}

function executeComputerMove() {
    let expectedMove = currentVariation.moves[moveIndex];
    let prevFen = game.fen();
    let mv = playUci(game, expectedMove.uci);
    moveIndex++;
    cgPosition(board, game, expectedMove.uci);   // animata
    playMoveSound(mv);
    // Fase 1, se ora tocca all'utente: la si tiene da parte per rianimarla quando conferma.
    if (phase === 'LEARN' && moveIndex < currentVariation.moves.length && checkUserTurn()) {
        pendingOppMove = expectedMove; pendingOppFen = prevFen;
    } else { pendingOppMove = null; pendingOppFen = null; }
    handleStep();
}

// Riavvolge la scacchiera di una mossa (istantaneo) e rigioca la mossa avversaria animata.
// No-op se non ce n'e' nessuna in sospeso.
function playPendingOppMove() {
    if (!pendingOppMove) return;
    let m = pendingOppMove, fen = pendingOppFen;
    pendingOppMove = null; pendingOppFen = null;
    if (!animSpeed) return;                  // animazione istantanea: rianimarla non si vedrebbe
    cgMovable(board, game, null);            // niente mosse mentre la rivedi (le riabilita il chiamante)
    cgPosition(board, new Chess(fen), null, false);
    later(function() { cgPosition(board, game, m.uci); }, 60);
}

function evaluateUserMove(source, target) {
    clearPreview();
    let expectedMove = currentVariation.moves[moveIndex];
    let fenBefore = game.fen();
    let isExpected = (source + target === expectedMove.uci.substring(0, 4));
    // Promozione: se e' la mossa della linea vale il SUO pezzo (anche una sottopromozione);
    // prima era sempre donna e la partita interna si desincronizzava dalla linea.
    let move = game.move({ from: source, to: target, promotion: (isExpected && expectedMove.uci[4]) || 'q' });
    if (move === null) { cgPosition(board, game, lastPlayedUci(), false); syncTrainMovable(); return false; }

    if (!isExpected && repAlternativeAt(moveIndex, source + target)) {
        // Mossa giusta per il repertorio ma di un'altra linea: nessun errore, si riprova.
        // La mossa della linea non si mostra: e' un ripasso, e con un errore vero la si vede comunque.
        game.undo();
        cgPosition(board, game, lastPlayedUci());
        setStatus(`${move.san}: ${tr("è nel tuo repertorio, ma in un'altra linea. Qui si gioca un'altra mossa: riprova.")}`, 'info');
        syncTrainMovable();
        return false;
    }

    if (!isExpected) {
        game.undo();
        madeMistake = true;
        playSound('error');
        cgPosition(board, game, lastPlayedUci());        // il pezzo torna al suo posto
        setCtxShapes([moveArrow(expectedMove.uci)]);     // e la freccia mostra la mossa giusta

        if (phase === 'REVIEW_ERRORS') {
            setStatus(`${tr("Sbagliato! La mossa era")}: ${expectedMove.san}. ${tr("Riprova.")}`, 'bad');
        } else {
            if (!mistakeReviewQueue.includes(moveIndex)) { mistakeReviewQueue.push(moveIndex); mistakeCount++; missedPlies.push(moveIndex); }

            setStatus(`${tr("Sbagliato!")}`, 'bad');
            let targetMoveHTML = `<div class="miss-prompt">${tr("Devi giocare")}: <strong>${expectedMove.san}</strong></div>`;
            let commentHTML = expectedMove.note ? `<div class="miss-hint"><strong>${tr("Suggerimento")}:</strong><br>${parseCommentMoves(expectedMove.note, moveIndex).replace(/\n/g, '<br>')}</div>` : '';
            $('#annotation-box').html(targetMoveHTML + commentHTML).show();
        }
        syncTrainMovable();
        return false;
    }

    playMoveSound(move);
    cgPosition(board, game, move.from + move.to);   // allinea arrocco, en passant e promozione
    setCtxShapes([]);

    if (phase === 'REVIEW_ERRORS') {
        currentMistakeIdxInQueue++;
        if (currentMistakeIdxInQueue >= mistakeReviewQueue.length) {
            currentMistakeIdxInQueue = 0;
            mistakeReviewRound++;
        }

        if (mistakeReviewRound >= 3) {
            mistakeReviewQueue = []; // Azzera la coda per innescare la fine
            setStatus(tr("Corretto! Revisione errori completata."), 'good');
        } else {
            setStatus(tr("Corretto!"), 'good');
        }

        cgMovable(board, game, null);
        later(handleStep, 600);
        return true;
    } else {
        setStatus(tr("Corretto!"), 'good');
        $('#annotation-box').hide();
        if (phase === 'REVIEW' && !mistakeReviewQueue.includes(moveIndex)) rememberKnown(fenBefore, expectedMove.uci);   // giusta al primo colpo
        moveIndex++;
        handleStep();
        return true;
    }
}

// --- NUOVO MOTORE PREVIEW INTELLIGENTE ---
// FEN scritto come testo nel commento ("...dopo r1bqkbnr/.../RNBQKB1R w KQkq - 1 5 5.Nc3 Bg7"): contatori facoltativi
const RAW_FEN = /\b[1-8pnbrqkPNBRQK]{1,8}(?:\/[1-8pnbrqkPNBRQK]{1,8}){7} [wb] (?:[KQkq]{1,4}|-) (?:[a-h][36]|-)(?: \d+ \d+)?/;
function parseCommentMoves(comment, baseMoveIndex) {
    // Marcatori degli export Chessable: parentesi vere, titoli e link come testo. @@StartFEN@@ fissa
    // la posizione da cui partono le mosse scritte dopo, fino al FEN successivo o alla fine.
    // Un FEN scritto nel testo fa lo stesso e diventa un'etichetta cliccabile (@@RawFEN@@).
    comment = comment.replace(/@@StartBracket@@/g, '(').replace(/@@EndBracket@@/g, ')').replace(/@@(?:Link|Header)(?:Start|End)@@/g, '');
    comment = comment.replace(new RegExp(RAW_FEN.source, 'g'), function(f, at, all) {
        if (all.slice(Math.max(0, at - 12), at) === '@@StartFEN@@') return f;   // gia' un marcatore
        if (f.split(' ').length === 4) f += ' 0 1';
        return '@@RawFEN@@' + f + '@@EndFEN@@';
    });
    let parts = comment.split(/@@(Start|Raw)FEN@@(.*?)@@EndFEN@@/);   // testo, tipo, fen, testo, tipo, fen, testo...
    let out = '';
    for (let i = 0; i < parts.length; i += 3) {
        let fen = i ? parts[i - 1].trim() : '';
        if (!/^[1-8pnbrqkPNBRQK\/]+ [wb] [KQkq-]+ [a-h1-8-]+ \d+ \d+$/.test(fen)) fen = '';
        if (fen && parts[i - 2] === 'Raw') {
            out += '<span class="san-link fen-link" onclick="previewFen(\'' + fen + '\', event)" title="' + fen + '">' +
                   tr("posizione") + ', ' + (fen.split(' ')[1] === 'w' ? tr("muove il Bianco") : tr("muove il Nero")) + '</span>';
        }
        out += linkSans(parts[i], baseMoveIndex, fen);
    }
    return out;
}
function linkSans(comment, baseMoveIndex, fen) {
    comment = escHtml(comment);   // neutralizza l'HTML del PGN; i SAN restano ASCII -> il match sotto regge
    let ctx = fen ? ", '" + fen + "'" : '';
    let dfen = fen ? ' data-fen="' + fen + '"' : '';   // il FEN ha solo lettere, cifre, / e - : sicuro nell'onclick
    var SAN = "[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[KQRBN])?[+#]?|O-O(?:-O)?";
    var re = new RegExp("(\\d+)(\\.{1,3})\\s*(" + SAN + ")|\\b(" + SAN + ")\\b", "g");
    return comment.replace(re, function(m, num, dots, san1, san2) {
        if (san1) {   // mossa con numero (es. "3." bianco, "3..." nero): porta il contesto del bivio
            var side = (dots.length === 1) ? 'w' : 'b';
            return num + dots + ' <span class="san-link"' + dfen + ' onclick="previewMove(\'' + san1 + '\', event, ' + baseMoveIndex + ', ' + num + ', \'' + side + '\'' + ctx + (')" title="' + tr("Clicca per visualizzare") + '">') + san1 + '</span>';
        }
        return '<span class="san-link"' + dfen + ' onclick="previewMove(\'' + san2 + '\', event, ' + baseMoveIndex + ', null, null' + ctx + (')" title="' + tr("Clicca per visualizzare") + '">') + san2 + '</span>';
    });
}

let _previewFen = null;   // FEN del commento da cui parte l'anteprima in corso (null = dalla linea)
function previewMove(san, event, baseMoveIndex, moveNum, moveSide, fen) {
    if (event) event.stopPropagation();
    if (fen) {   // mossa scritta dopo un @@StartFEN@@: si gioca da quella posizione
        let f = fen.split(' '), move = null;
        let fresh = !isPreviewing || _previewFen !== fen || (moveNum != null && parseInt(moveNum) === parseInt(f[5]) && moveSide === f[1]);
        if (!fresh) move = previewGame.move(san);
        if (!move && previewGame.load(fen)) move = previewGame.move(san);
        if (!move && event && event.currentTarget && previewGame.load(fen)) {   // es. "Bg7" cliccata per prima: si giocano le mosse scritte prima
            let el = event.currentTarget, links = $(el).parent().find('.san-link[data-fen="' + fen + '"]').toArray();
            for (let k = 0; k < links.length && links[k] !== el; k++) previewGame.move(links[k].textContent.trim());
            move = previewGame.move(san);
        }
        _previewFen = fen;
        if (move) return showPreview(move, san, event);
        // non si gioca da quel FEN (es. "2...g6" citata dopo): si prova dalla linea, senza concatenare
    }
    let cont = isPreviewing && !_previewFen;   // dopo un'anteprima da FEN non si concatena: si riparte dalla linea
    _previewFen = null;

    let len = currentVariation.moves.length;
    // Numero/lato del punto di diramazione (la mossa a cui appartiene il commento)
    let baseLabel = moveLabel(baseMoveIndex);
    let baseNum = parseInt(baseLabel);
    let baseSide = baseLabel.indexOf('...') !== -1 ? 'b' : 'w';
    // Se il SAN cliccato ha lo stesso numero/lato del bivio, è una NUOVA alternativa
    // allo stesso punto: riparti dal bivio invece di concatenare alla linea in anteprima.
    let resetToBranch = (moveNum != null && parseInt(moveNum) === baseNum && moveSide === baseSide);

    let move = null;
    if (resetToBranch) {
        replayTo(previewGame, Math.min(baseMoveIndex, len));
        move = previewGame.move(san);
    } else {
        if (cont) move = previewGame.move(san);                                                            // continuazione
        if (!move) { replayTo(previewGame, Math.min(baseMoveIndex, len)); move = previewGame.move(san); }       // sibling
        if (!move) { replayTo(previewGame, Math.min(baseMoveIndex + 1, len)); move = previewGame.move(san); }   // risposta
    }
    showPreview(move, san, event);
}
function previewFen(fen, event) {   // clic sul FEN scritto nel commento: la posizione, senza mossa
    if (event) event.stopPropagation();
    if (!previewGame.load(fen)) return;
    _previewFen = fen;
    showPreview({ from: '', to: '' }, '', event);
}
function showPreview(move, san, event) {
    if (move) {
        isPreviewing = true;
        cgMovable(board, game, null);
        board.setAutoShapes([]);
        cgPosition(board, previewGame, move.from ? move.from + move.to : null);   // l'alternativa scorre sulla board
        if (move.from) playMoveSound(move);
        // Marca il SAN cliccato e smorza l'evidenziazione della mossa principale
        $('.san-link').removeClass('preview-active');
        if (event && event.currentTarget) $(event.currentTarget).addClass('preview-active');
        $('#annotation-box').addClass('previewing');
        if ($('#preview-alert').length === 0) {
            $('#annotation-box').append(`<div id="preview-alert" class="preview-alert" onclick="clearPreview()">${tr("Anteprima di una mossa secondaria")} · ${tr("clicca qui per tornare alla linea principale")}</div>`);
        }
    } else {
        console.log("Preview: mossa (" + san + ") non giocabile.");
    }
}

// Riepilogo: clic su una mossa = mostra quella posizione (la partita interna resta alla fine)
function jumpToMove(targetIndex) {
    clearPreview();
    let g = new Chess();
    replayTo(g, targetIndex);
    cgPosition(board, g, targetIndex > 0 ? currentVariation.moves[targetIndex - 1].uci : null, false);
    setCtxShapes(targetIndex > 0 ? currentVariation.moves[targetIndex - 1].shapes : []);
}

function showSummary() {
    setStatus(tr("Riepilogo variante"), 'info');
    setCtxShapes([]);

    let html = `<div class="summary-title">${tr("Variante completata!")}</div>`;
    html += `<div class="summary-moves">`;

    for(let i=0; i<currentVariation.moves.length; i++) {
        let m = currentVariation.moves[i];
        let moveStr = `${moveLabel(i)} ${m.san}`;

        html += `<strong class="san-link" onclick="jumpToMove(${i + 1})">${moveStr}</strong> `;
        if (m.note) { html += `<span class="anno-comment">{ ${parseCommentMoves(m.note, i)} }</span> `; }
    }
    html += `</div><hr class="anno-hr">`;

    let isTraining = (phase !== 'READ');

    // Valutazione AUTOMATICA dagli errori commessi: l'autovalutazione stile Anki (submitQuality
    // + tasti 1-4) e' sospesa. Ripasso: la decide il server (quality_from_errors) dagli errori in
    // proporzione alle tue mosse interrogate: 1 errore su 25 non vale come 1 su 5.
    // Apprendimento (prima volta): gli errori sono attesi, non si penalizza la cadenza.
    let learnedNow = false;
    if (isTraining && !currentVariation.reviewedFlag) {
        currentVariation.reviewedFlag = true;
        learnedNow = !reviewSession;
        let errTxt = mistakeCount === 0 ? tr("nessun errore") : mistakeCount + (mistakeCount === 1 ? (' ' + tr("errore")) : (' ' + tr("errori")));
        if (reviewSession && userMovesAsked) errTxt += ' ' + tr("in") + ' ' + userMovesAsked + ' ' + (userMovesAsked === 1 ? tr("mossa") : tr("mosse"));
        html += `<div class="review-recent" id="review-result">${errTxt}</div>`;
        let reviewed = currentVariation;
        // missed/from: quali tue mosse hai sbagliato, per la mappa dei punti deboli (solo nei ripassi)
        let body = reviewSession ? { id: reviewed.id, errors: mistakeCount, moves: userMovesAsked, missed: missedPlies.slice(), from: askedFrom }
                                 : { id: reviewed.id, quality: madeMistake ? 4 : 5 };
        $.ajax({
            url: '/api/review', type: 'POST', contentType: 'application/json',
            data: JSON.stringify(body),
            success: function(r) {
                onReviewed(reviewed, r);
                if (currentVariation === reviewed)
                    $('#review-result').html(`${tr("Valutata")} <strong style="color:${qualityColor(r.quality)}">${qualityLabel(r.quality)}</strong>
                            (${errTxt}) · ${tr("prossimo ripasso")} ${tr("tra")} ${intervalLabel(r.srs.interval)}`);
            },
            error: function() { reviewed.reviewedFlag = false; }
        });
    }

    // READ, fine apprendimento o già valutata: solo navigazione. In Impara la prossima linea
    // NUOVA si ferma al limite giornaliero (la valutazione di questa e' ancora in viaggio: +1).
    let nextVar = getNextVariation();
    let limited = nextVar && isTraining && !isLearned(nextVar) && !(sessionKind === 'course' && sessionReview)
                  && newLimitReached(learnedNow ? 1 : 0);
    if (limited) {
        html += newLimitHtml(newToday() + (learnedNow ? 1 : 0));
        let mode = currentListMode, nextId = nextVar.id;
        _afterLimit = function() { clearPreview(); startTraining(nextId, mode); };
        nextVar = null;
    }
    else if (nextVar) html += `<button class="btn btn-success" id="btn-next-var">${tr("Prossima variante")}<span class="kbd">${tr("Spazio")}</span></button>`;
    else html += `<div class="anno-end">${tr("Hai concluso questo elenco.")}</div>`;

    $('#annotation-box').html(html).show();
    $('#read-controls, #read-note').hide();

    if (nextVar) {
        waitingForAck = true;
        $('#btn-next-var').click(function() {
            clearPreview();
            if (phase === 'READ') startReadMode(nextVar.id, currentListMode);
            else startTraining(nextVar.id, currentListMode);
        });
    } else { waitingForAck = false; }
}

// SOSPESA: autovalutazione stile Anki. Nessuno la chiama piu' (showSummary valuta dagli
// errori); resta qui per quando la riattiveremo insieme ai pulsanti qualità.
function submitQuality(q) {
    if (!currentVariation || currentVariation.reviewedFlag) return;
    currentVariation.reviewedFlag = true;
    let nextVar = getNextVariation();   // catturata prima del reload delle liste
    let reviewed = currentVariation;
    $('#quality-buttons').hide();

    $.ajax({
        url: '/api/review', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ id: reviewed.id, quality: q }),
        success: function(r) { onReviewed(reviewed, r); },
        error: function() { reviewed.reviewedFlag = false; $('#quality-buttons').show(); $('#post-review').empty(); waitingForAck = false; }
    });

    let pr = $('#post-review');
    if (nextVar) {
        pr.html(`<button class="btn btn-success" id="btn-next-var">${tr("Prossima variante")}<span class="kbd">${tr("Spazio")}</span></button>`);
        $('#btn-next-var').click(function() { clearPreview(); startTraining(nextVar.id, currentListMode); });
        waitingForAck = true;
    } else {
        pr.html(`<div class="anno-end">${tr("Hai concluso questo elenco.")}</div>`);
        waitingForAck = false;
    }
}

// --- MOSSE DELL'UTENTE SULLA BOARD DI TRAINING (drag o click: chessground gestisce entrambi) ---
function canUserMove() {
    if (!currentVariation || !currentVariation.moves || phase === 'READ' || isPreviewing || game.game_over()) return false;
    if (moveIndex >= currentVariation.moves.length || !checkUserTurn()) return false;
    // in Fase 1 la mossa si puo' giocare direttamente, senza premere "Fammi muovere"
    return !waitingForAck || (phase === 'LEARN' && $('#btn-avanti').is(':visible'));
}
function syncTrainMovable() {
    let can = canUserMove();
    cgMovable(board, game, can ? currentVariation.perspective : null);
    $('#btn-hint').toggle(can && phase !== 'LEARN');
}
function onUserMove(orig, dest) {
    if (drillActive()) { drillMove(orig, dest); return; }
    if (!canUserMove()) { cgPosition(board, game, lastPlayedUci(), false); return; }
    if (waitingForAck) {   // Fase 1: giocata dal prompt, la mossa avversaria non va rianimata
        $('#annotation-box').hide(); waitingForAck = false; pendingOppMove = null; pendingOppFen = null;
    }
    evaluateUserMove(orig, dest);
}

// Suggerimento a due livelli (come Chessable): prima il pezzo, poi la mossa. Conta come errore.
let hintLevel = 0;
function showHint() {
    if (!canUserMove() || phase === 'LEARN') return;
    let m = currentVariation.moves[moveIndex];
    hintLevel = Math.min(hintLevel + 1, 2);
    madeMistake = true;
    if (phase !== 'REVIEW_ERRORS' && !mistakeReviewQueue.includes(moveIndex)) { mistakeReviewQueue.push(moveIndex); mistakeCount++; missedPlies.push(moveIndex); }
    setCtxShapes(hintLevel === 1 ? [{ orig: m.uci.slice(0, 2), brush: 'yellow' }] : [moveArrow(m.uci, 'yellow')]);
    setStatus(hintLevel === 1 ? tr("Suggerimento: muovi il pezzo cerchiato") : (tr("Suggerimento") + ': ') + m.san, 'warn');
}

// Esplora: apre su Lichess la posizione mostrata (anche in anteprima di una mossa secondaria)
function exploreAnalyze() {
    let g = isPreviewing ? previewGame : exploreGame;
    if (g) window.open("https://lichess.org/analysis/standard/" + g.fen().replace(/ /g, '_'), '_blank');
}

function analyzeOnLichess() {
    let g = isPreviewing ? previewGame : game;
    if (g) { window.open("https://lichess.org/analysis/standard/" + g.fen().replace(/ /g, '_'), '_blank'); }
}

// TASTIERA
let _lastSpaceTs = 0;   // debounce Spazio: blocca auto-ripetizione e pressioni ravvicinate (anti-restart variante)
$(document).on('keydown', function(event) {
    // Mai intercettare scorciatoie mentre si digita in un campo o con un modale aperto
    let tag = (event.target && event.target.tagName) || '';
    // Esc chiude il menu del tema anche da un campo delle impostazioni che contiene
    if (event.key === 'Escape' && !document.getElementById('theme-list').hidden && $(event.target).closest('#theme-list').length && tag !== 'SELECT') {
        event.preventDefault(); toggleThemeMenu(false); $('#theme-btn').focus(); return;
    }
    if (/^(INPUT|SELECT|TEXTAREA)$/.test(tag) || (event.target && event.target.isContentEditable) || $('#modal-overlay').length) return;
    // Menu tema aperto: Esc chiude, frecce scorrono le voci; dentro il menu nessun'altra scorciatoia
    if (!document.getElementById('theme-list').hidden) {
        if (event.key === 'Escape') { event.preventDefault(); toggleThemeMenu(false); $('#theme-btn').focus(); return; }
        if ($(event.target).closest('#theme-list').length) {
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault();
                let items = $('#theme-list [data-set-theme]'), i = items.index(event.target);
                items.eq((i + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length).focus();
            }
            return;
        }
    }
    // Esplora: ← indietro, → avanti (redo o continuazione più comune), f gira.
    if ($('#view-explore').hasClass('active')) {
        if (event.code === 'ArrowLeft') { event.preventDefault(); exploreBack(); return; }
        if (event.code === 'ArrowRight') { event.preventDefault(); exploreForwardStep(); return; }
        if (event.key === 'f' || event.key === 'F') { event.preventDefault(); exploreFlip(); return; }
    }
    if (event.key === '?') { event.preventDefault(); showShortcuts(); return; }
    // Le scorciatoie del training valgono solo nella sua vista: prima, dopo una lettura,
    // Spazio e frecce restavano "rubati" anche nel Repertorio (e la pagina non scorreva).
    if (!$('#view-train').hasClass('active')) return;
    if (event.key === 'f' || event.key === 'F') { event.preventDefault(); flipBoard(); return; }
    if (event.key === 'b' || event.key === 'B') { event.preventDefault(); toggleBlind(); return; }
    if (drillActive()) {   // allenamento su posizioni: Spazio = ricomincia a fine giro
        if ((event.code === 'Space' || event.key === ' ') && !event.repeat) { event.preventDefault(); if ($('#btn-drill-again').is(':visible')) $('#btn-drill-again').click(); }
        return;
    }
    if (phase === 'READ') {
        if (event.code === 'ArrowRight') { event.preventDefault(); nextMoveRead(); }
        else if (event.code === 'Space') {
            event.preventDefault();
            let btnNext = $('#btn-next-var');
            if (btnNext.length && btnNext.is(':visible')) { btnNext.click(); }
            else { nextMoveRead(); }
        }
        else if (event.code === 'ArrowLeft') { event.preventDefault(); prevMoveRead(); }
    } else {
        // (tasti 1-4 dell'autovalutazione: sospesi insieme ai pulsanti qualità)
        if ((event.key === 'h' || event.key === 'H') && $('#btn-hint').is(':visible')) { event.preventDefault(); showHint(); return; }
        if (event.code === 'Space' || event.key === ' ') {
            // Spazio appartiene al training: mai l'attivazione nativa del bottone col focus
            // (l'ultima voce di menu cliccata faceva ripartire la sessione).
            event.preventDefault();
            // Una pressione = un'azione: ignora l'auto-ripetizione del tasto tenuto premuto.
            if (event.repeat) return;
            let _now = Date.now();
            let _gap = _now - _lastSpaceTs;   // tempo dall'ULTIMA pressione di Spazio (aggiornato sempre)
            _lastSpaceTs = _now;

            let btnAvanti = $('#btn-avanti');
            let btnConsolidamento = $('#btn-start-consolidation');
            let btnNext = $('#btn-next-var');

            // Avanzamento lettura: risponde a ogni pressione.
            if (btnAvanti.length && btnAvanti.is(':visible')) { btnAvanti.click(); }
            // Consolidamento / prossima variante: SOLO pressione isolata (preceduta da una pausa).
            // Durante uno "spam" i gap restano piccoli -> non riparte mai la variante da mossa 1.
            else if (btnConsolidamento.length && btnConsolidamento.is(':visible')) { if (_gap > 500) btnConsolidamento.click(); }
            else if (btnNext.length && btnNext.is(':visible')) { if (_gap > 500) btnNext.click(); }
        }
    }
});
