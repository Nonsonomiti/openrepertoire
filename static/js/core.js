// ===== AREA CORSI: BASE =====
// Stato globale, navigazione a viste, scacchiera (chessground + chess.js), liste di Impara/Ripassa/
// Repertorio coi gruppi, gestione corsi e capitoli, import/export, statistiche, cerca posizione, cestino.
// Gli altri file dei Corsi (explore.js, editor.js, train.js, main.js) e personal.js usano questi nomi:
// sono script classici, quindi funzioni e variabili qui sotto sono globali. L'ordine di caricamento
// in index.html conta solo per il codice eseguito subito (fuori dalle funzioni).

let board = null;
let game = new Chess();
let previewGame = new Chess(); 
// Set pezzi (selezionabile, persistito). SVG = nitidi a ogni dimensione della scacchiera.
let pieceSet = localStorage.getItem('pieceSet') || 'cburnett';
const PIECE_EXT = { wikipedia: 'png', cburnett: 'svg', staunty: 'svg', merida: 'svg' };
// Durata animazione mossa in ms (0 = istantanea). chessboard.js la legge alla creazione:
// cambiarla ricrea la board (vedi changeAnimSpeed).
let animSpeed = parseInt(localStorage.getItem('animSpeed'));
if (isNaN(animSpeed)) animSpeed = 200;
function pieceThemeFn(piece) { return '/static/img/chesspieces/' + pieceSet + '/' + piece + '.' + (PIECE_EXT[pieceSet] || 'png'); }

let currentVariation = null;
let moveIndex = 0;

// Gestione Stati e Chessable Errors
let phase = 'NONE';
let madeMistake = false;
let mistakeCount = 0;        // mosse distinte sbagliate nella variante: da qui esce la valutazione
let missedPlies = [], askedFrom = 0;   // quali tue mosse hai sbagliato e da dove si interroga: mappa dei punti deboli
let userMovesAsked = 0;      // tue mosse interrogate (senza l'inizio saltato): la valutazione e' in proporzione
let reviewSession = false;   // true solo quando si RIPASSA (rep>0), non quando si impara
let mistakeReviewQueue = []; 
let mistakeReviewRound = 0;        // NUOVO: Conta 0, 1, 2 (i tre cicli)
let currentMistakeIdxInQueue = 0;  // NUOVO: A che errore siamo nel ciclo corrente
let consolidateRound = 0;          // Fase 2: 0 = prima passata, 1 = seconda
let waitingForAck = false;
// Fase 1: la mossa dell'avversario si anima subito, POI viene rianimata (riavvolta e
// rigiocata) quando l'utente conferma il proprio turno, cosi' la rivede prima di muovere.
let pendingOppMove = null, pendingOppFen = null;

let globalVariantsMap = {};
// corsi/capitoli aperti: sopravvivono al ricaricamento della pagina
let expandedCourses = (function() { try { return JSON.parse(localStorage.getItem('expanded')) || {}; } catch (e) { return {}; } })();
let cachedLists = { learn: [], review: [], repertoire: [] };
let currentListMode = '';
let sessionKind = null;   // 'learn' | 'review' | 'read' | 'course' | null — sessione attiva
let sessionList = null, sessionCourse = '', sessionTitle = null, sessionReview = false;   // sessionReview: ripasso casuale, la variante ripassata esce dalla lista   // "Impara" ristretta a un corso o a una scelta (snapshot fuori da cachedLists)
// Gruppi: raccolte annidate ("Attivi/Siciliana") di corsi interi e singoli capitoli, salvate sul
// server. Non spostano nulla: un capitolo resta nel suo corso e puo' stare in piu' gruppi. Il gruppo
// attivo (menu in alto) restringe cachedLists, quindi Impara, Ripassa, Repertorio, Esplora e Statistiche.
let groupPaths = [], courseGroups = {}, chapterGroups = {}, focusGroup = lsGet('focusGroup') || '';
const GROUP_SEP = '\u0001';   // separa gruppo e corso nelle chiavi di renderList
let _allRep = [];   // repertorio completo dell'ultimo /api/due: il filtro si riapplica senza riscaricare
let _chMap = null;   // corso -> capitoli in ordine (da _allRep, ricalcolato quando cambia)
function courseChapters(course) {
    if (!_chMap) {
        _chMap = {};
        let seen = {};
        _allRep.forEach(function(v) {
            let c = v.course || 'Varie', ch = v.chapter || 'Generale', k = c + GROUP_SEP + ch;
            if (!seen[k]) { seen[k] = 1; (_chMap[c] = _chMap[c] || []).push(ch); }
        });
    }
    return _chMap[course] || [];
}
function chaptersIn(course, g) {   // capitoli del corso che stanno nel gruppo g (tutti se c'e' il corso intero)
    let all = courseChapters(course);
    if ((courseGroups[course] || []).indexOf(g) >= 0) return all;
    let m = chapterGroups[course] || {};
    return all.filter(function(ch) { return (m[ch] || []).indexOf(g) >= 0; });
}
function underGroup(g, group) { return !group || g === group || g.indexOf(group + '/') === 0; }
// gruppi di una variante: quelli del suo corso piu' quelli del suo capitolo
function varGroups(v) { let c = v.course || 'Varie', m = chapterGroups[c]; return (courseGroups[c] || []).concat((m && m[v.chapter || 'Generale']) || []); }
function inGroup(v, path) { return !path || varGroups(v).some(function(g) { return underGroup(g, path); }); }
function inFocus(v) { return inGroup(v, focusGroup); }
function groupName(p) { return p.slice(p.lastIndexOf('/') + 1); }
function groupParent(p) { let i = p.lastIndexOf('/'); return i < 0 ? '' : p.slice(0, i); }
function groupLabel(p) { return p.split('/').join(' › '); }   // nei menu il percorso intero: due "Nero" in gruppi diversi restano distinti
function normGroup(s) { return String(s || '').split('/').map(function(x) { return x.trim(); }).filter(Boolean).join('/'); }
function cmpGroup(a, b) {   // per livelli: "Attivi/B" subito sotto "Attivi", non dopo "Attivi 2"
    let x = a.split('/'), y = b.split('/');
    for (let i = 0; i < Math.min(x.length, y.length); i++) { let c = x[i].localeCompare(y[i]); if (c) return c; }
    return x.length - y.length;
}
// Lista attiva per progresso/next: la sessione-corso usa lo snapshot, gli altri modi cachedLists[modo]
function activeList() { return (currentListMode === 'course' ? (sessionList || []) : (cachedLists[currentListMode] || [])); }

// PREVIEW INTELLIGENTE
let isPreviewing = false;

function clearPreview() {
    if (isPreviewing) {
        $('#preview-alert').remove();
        $('.san-link').removeClass('preview-active');
        $('#annotation-box').removeClass('previewing');
        isPreviewing = false;
        cgPosition(board, game, lastPlayedUci(), false);
        board.setAutoShapes(_ctxShapes);
        syncTrainMovable();
    }
}

// ===== TEMI (menu in alto a destra; i colori stanno in app.css) =====
const THEMES = ['light', 'pergamena', 'grafite', 'bosco', 'dark'];
function applyTheme(t) {
    if (THEMES.indexOf(t) < 0) t = 'dark';   // localStorage con un valore vecchio o sporco
    document.documentElement.setAttribute('data-theme', t);
    $('#theme-list [data-set-theme]').each(function() { this.setAttribute('aria-checked', this.dataset.setTheme === t); });
    localStorage.setItem('theme', t);
}
function toggleThemeMenu(open) {
    let list = document.getElementById('theme-list');
    if (open === undefined) open = list.hidden;
    if (list.hidden === !open) return;
    list.hidden = !open;
    $('#theme-btn').attr('aria-expanded', open);
    if (open) $(list).find('[aria-checked="true"]').focus();
}
$(document).on('click', '#theme-list [data-set-theme]', function() { applyTheme(this.dataset.setTheme); toggleThemeMenu(false); $('#theme-btn').focus(); });
$(document).on('mousedown', function(e) { if (!$(e.target).closest('.theme-menu').length) toggleThemeMenu(false); });
function initTheme() {
    let saved = localStorage.getItem('theme');
    if (!saved) saved = (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) ? 'light' : 'dark';
    applyTheme(saved);
}

// Giornata di studio (come DAY_START_HOUR in app.py): finisce alle 4 del mattino. "Da ripassare oggi"
// = scaduta adesso, o a giorni e in scadenza entro fine giornata: la mattina vedi gia' le linee di
// stasera. I passi a ore (le 6 ore dopo la prima volta) restano all'ora esatta.
const DAY_START_HOUR = 4;
let _day = { s: 0, e: 0 };
function studyDay() {   // { s: inizio, e: fine } della giornata in corso, in ms
    let n = Date.now();
    if (n < _day.s || n >= _day.e) {
        let d = new Date(n - DAY_START_HOUR * 3600000); d.setHours(DAY_START_HOUR, 0, 0, 0);
        let e = new Date(d.getTime()); e.setDate(e.getDate() + 1);
        _day = { s: d.getTime(), e: e.getTime() };
    }
    return _day;
}
function isDue(srs) {
    if (!srs || !srs.next_review) return false;
    let t = new Date(srs.next_review).getTime();
    return t <= Date.now() || ((+srs.interval || 0) >= 1 && t < studyDay().e);
}
// Ritardo rispetto all'intervallo (come overdue() in app.py): 3 giorni su una linea a 2 contano piu'
// che su una a 100. La coda di Ripassa parte dalle piu' in ritardo, a blocchi di corso e capitolo
// nell'ordine della loro linea piu' urgente: la lista a sinistra li mostra cosi' e la prossima
// variante la segue.
function overdueOf(v, now) {
    let s = v.srs || {}, t = new Date(s.next_review).getTime();
    return isNaN(t) ? 0 : (now - t) / 86400000 / Math.max(+s.interval || 0, 1);
}
function reviewQueue(list) {
    let now = Date.now(), u = {};
    list.forEach(function(v) { u[v.id] = overdueOf(v, now); });
    let courses = new Map(), out = [];
    list.slice().sort(function(a, b) { return u[b.id] - u[a.id]; }).forEach(function(v) {
        let c = v.course || 'Varie', ch = v.chapter || 'Generale';
        if (!courses.has(c)) courses.set(c, new Map());
        let m = courses.get(c);
        if (!m.has(ch)) m.set(ch, []);
        m.get(ch).push(v);
    });
    courses.forEach(function(m) { m.forEach(function(vs) { out.push.apply(out, vs); }); });
    return out;
}
// Linee nuove al giorno (menu del tema; 0 = nessun limite): Impara si ferma quando ne hai imparate
// tante oggi, per non trovarti una valanga di ripassi nei giorni dopo. "Continua comunque" lo
// supera fino a domani. Imparata oggi = il suo primo ripasso e' di oggi.
let newPerDay = parseInt(lsGet('newPerDay') || '20', 10), _limitOffDay = +lsGet('newLimitOff') || 0, _afterLimit = null;
if (!(newPerDay >= 0)) newPerDay = 20;
function changeNewPerDay() {
    let n = parseInt($('#new-per-day').val(), 10);
    newPerDay = n >= 0 ? Math.min(n, 999) : 20;
    $('#new-per-day').val(newPerDay);
    lsSet('newPerDay', String(newPerDay));
}
function newToday() {
    let s = studyDay().s, n = 0;
    for (let id in globalVariantsMap) {
        let st = globalVariantsMap[id].stats, h = st && st.history;
        if (h && h.length && (st.reviews || 0) <= h.length && new Date(h[0].date).getTime() >= s) n++;
    }
    return n;
}
function newLimitReached(extra) {
    return newPerDay > 0 && _limitOffDay !== studyDay().s && newToday() + (extra || 0) >= newPerDay;
}
function newLimitHtml(n) {
    return `<div class="anno-end">${tr("Oggi hai imparato")} ${n} ${n === 1 ? tr("linea nuova") : tr("linee nuove")} (${tr("limite")} ${newPerDay}${tr(": si cambia dal menu del tema in alto")}). ${tr("Domani ne arrivano altre: intanto ripassa quelle che sai.")}</div>
                <div class="px-save-row"><button class="btn btn-read" id="btn-new-anyway">${tr("Continua comunque")}</button></div>`;
}
$(document).on('click', '#btn-new-anyway', function() {
    _limitOffDay = studyDay().s; lsSet('newLimitOff', String(_limitOffDay));
    let f = _afterLimit; _afterLimit = null;
    if (f) f();
});
// Tue mosse da giocare in una linea a partire dalla mossa `from` (per la valutazione in proporzione)
function userMovesFrom(v, from) {
    let user = v.perspective === 'white' ? 'w' : 'b', t = (v.startFen || '').split(' ')[1] === 'b' ? 'b' : 'w', n = 0;
    for (let i = 0; i < (v.moves || []).length; i++) {
        let turn = i % 2 === 0 ? t : (t === 'w' ? 'b' : 'w');
        if (i >= from && turn === user && v.moves[i].uci !== '0000') n++;
    }
    return n;
}
function intervalLabel(d) {
    if (d < 1 / 24) { let m = Math.max(1, Math.round(d * 1440)); return m === 1 ? tr("1 minuto") : m + (' ' + tr("minuti")); }
    if (d < 1) { let h = Math.max(1, Math.round(d * 24)); return h === 1 ? tr("1 ora") : h + (' ' + tr("ore")); }
    return d === 1 ? tr("1 giorno") : Math.round(d) + (' ' + tr("giorni"));
}

// ===== NAVIGAZIONE A VISTE =====
function showView(v) {
    // cambiando vista si riparte dall'alto: lo scorrimento della vista lunga di prima lasciava
    // quella nuova fuori schermo (pagina vuota)
    if (!$('#view-' + v).hasClass('active')) {
        document.getElementById('views').scrollTop = 0;
        // frecce su una scacchiera nascosta: chessground le ridisegna con misure zero (NaN)
        extraBoards.forEach(function(cg) { cg.setAutoShapes([]); });
    }
    $('.view').removeClass('active');
    $('#view-' + v).addClass('active');
    // dimensioni fissate dopo il cambio vista; poi la mossa corrente (lettura) torna in vista nel box
    if (v === 'train') setTimeout(function() { applyBoardSize(); if (board && !isPreviewing) board.setAutoShapes(_ctxShapes); let c = document.getElementById('read-cur'); if (c) c.scrollIntoView({ block: 'nearest' }); }, 10);
    else if (board) board.setAutoShapes([]);   // le forme del training restano in _ctxShapes
}
function setNavActive(nav) {
    $('.navlink').removeClass('active').removeAttr('aria-current');
    $('.navlink[data-nav="' + nav + '"]').addClass('active').attr('aria-current', 'page');
}
// Due aree: Corsi (i PGN importati: impari, ripassi, gestisci) e Personale (partite, avversari,
// costruzione dal database, sparring, finali). Ognuna ha la sua barra e ricorda l'ultima sezione.
const PERSONAL_NAVS = { partite: 'openGames', avversario: 'openOpponent', costruisci: 'openBuilder', sparring: 'openSparring', finali: 'openEndgames' };
let currentArea = 'corsi';
function areaOf(nav) { return PERSONAL_NAVS[nav] ? 'personale' : 'corsi'; }
function showArea(area) {
    currentArea = area;
    $('#area-switch button').each(function() { this.setAttribute('aria-pressed', this.dataset.area === area); });
    $('#topnav').prop('hidden', area !== 'corsi');
    $('#topnav-p').prop('hidden', area !== 'personale');
    $('#focus-sel').prop('hidden', area !== 'corsi' || !groupPaths.length);
}
function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
function setArea(area) {
    if (area === currentArea) return;
    let last = lsGet('lastNav_' + area) || (area === 'corsi' ? 'repertorio' : 'partite');
    // tornando ai corsi una sessione in corso riprende da dove era, non riparte da capo
    if ((last === 'impara' || last === 'ripassa') && currentVariation) {
        showArea(area); setNavActive(last); showView('train'); lsSet('area', area);
        return;
    }
    navTo(last);
}
function navTo(nav) {
    let area = areaOf(nav);
    if (area !== currentArea) showArea(area);
    lsSet('area', area); lsSet('lastNav_' + area, nav);
    setNavActive(nav);
    stopDrill();
    if (PERSONAL_NAVS[nav]) window[PERSONAL_NAVS[nav]]();
    else if (nav === 'repertorio') { showView('repertoire'); if (_repDirty) renderRepertoire(); }
    else if (nav === 'stats') openStats();
    else if (nav === 'esplora') openExplore();
    else if (nav === 'impara') startQueue('learn');
    else if (nav === 'ripassa') startQueue('review');
}
function startQueue(mode) {   // 'learn' | 'review'
    sessionKind = mode;
    showView('train');
    renderSessionSidebar(mode);
    let none = function(txt) {
        currentVariation = null;
        resetTrainBoard();
        $('#train-head').hide(); $('#train-chips').empty(); $('#read-controls, #read-note').hide();
        $('#annotation-box').hide(); $('#move-progress').empty();
        $('#title').text(mode === 'review' ? tr("Ripasso") : tr("Impara"));
        setStatus(txt, 'good');
    };
    if (mode === 'review') {
        let list = cachedLists.review || [];
        if (!list.length) return none(tr("Niente da ripassare oggi."));
        startTraining(list[0].id, 'review');
    } else {
        let all = cachedLists.repertoire || [];
        if (!all.length) return none(tr("Nessuna variante: importa un corso dal Repertorio."));
        let firstNew = all.find(function(v) { return !isLearned(v); });
        if (firstNew && newLimitReached()) return limitStop(function() { startQueue('learn'); }, none);
        startTraining((firstNew || all[0]).id, 'repertoire');
    }
}
function limitStop(retry, none) {   // limite delle nuove raggiunto: niente linea nuova, solo l'avviso
    none ? none(tr("Basta linee nuove per oggi.")) : setStatus(tr("Basta linee nuove per oggi."), 'good');
    _afterLimit = retry;
    $('#annotation-box').html(newLimitHtml(newToday())).show();
}

// Anticipa a ORA il ripasso di un corso (chapter null) o di un suo capitolo. Non tocca la
// cadenza calcolata: sposta solo la scadenza, le varianti mai imparate restano in "Impara".
function reviewNow(course, chapter, event, group) {
    if (event && event.stopPropagation) event.stopPropagation();
    $.ajax({
        url: '/api/review_now', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ course: course, chapter: chapter || null, group: group || null }),
        success: function(r) {
            showToast(r.count ? r.count + (r.count === 1 ? (' ' + tr("variante da ripassare adesso")) : (' ' + tr("varianti da ripassare adesso")))
                              : tr("Nessuna variante da anticipare (o già tutte in scadenza)."), r.count ? 'success' : null);
            loadDueVariations();
        },
        error: function() { showToast(tr("Errore: ripasso non anticipato."), 'error'); }
    });
}

// "Impara" ristretta a un corso: stessa logica della sezione Impara, sul solo corso selezionato
// (lista nell'ordine del repertorio, si parte dalla prima variante nuova). next/progresso restano nel corso.
function learnCourse(course, event) {
    if (event && event.stopPropagation) event.stopPropagation();
    let all = (cachedLists.repertoire || []).filter(function(v) { return (v.course || 'Varie') === course; });
    if (!all.length) { showToast(tr("Nessuna variante in questo corso."), 'error'); return; }
    learnList(all, course, null);
}
function learnGroup(path, event) {   // come learnCourse, su tutti i corsi del gruppo e dei sottogruppi
    if (event) event.stopPropagation();
    let all = (cachedLists.repertoire || []).filter(function(v) { return inGroup(v, path); });
    if (!all.length) { showToast(tr("Nessuna variante in questo gruppo."), 'error'); return; }
    learnList(all, '', tr("Impara") + ' · ' + groupName(path));
}
function learnList(all, course, title) {
    sessionList = all;
    sessionCourse = course;
    sessionTitle = title;
    sessionKind = 'course'; sessionReview = false;
    setNavActive('impara');   // è una sessione "Impara" (ristretta al corso): evidenzia Impara nella nav
    showView('train');
    renderSessionSidebar('course', true);
    let firstNew = all.find(function(v) { return !isLearned(v); });
    if (firstNew && newLimitReached()) {
        currentVariation = null; resetTrainBoard();
        $('#train-head').hide(); $('#train-chips').empty(); $('#read-controls, #read-note').hide(); $('#move-progress').empty();
        $('#title').text(title || tr("Impara"));
        return limitStop(function() { learnList(all, course, title); });
    }
    startTraining((firstNew || all[0]).id, 'course');
}
// Sessione su varianti scelte da fuori (dall'area Personale: le linee che servono contro un
// avversario). Stesso allenamento della sessione-corso, con un titolo suo.
function startCustomSession(ids, title, review) {
    let all = ids.map(function(id) { return globalVariantsMap[id]; }).filter(Boolean);
    if (!all.length) { showToast(tr("Nessuna variante da allenare."), 'error'); return; }
    sessionList = all; sessionCourse = ''; sessionTitle = title; sessionKind = 'course'; sessionReview = !!review;
    showArea('corsi'); lsSet('area', 'corsi'); lsSet('lastNav_corsi', 'ripassa');
    setNavActive('ripassa');
    showView('train');
    renderSessionSidebar('course', true);
    startTraining(all[0].id, 'course');
}
// Ripasso in ordine casuale delle varianti da ripassare adesso (scadute, non in pausa): tutto il
// gruppo attivo, un gruppo, un corso o un capitolo. Si valutano come un ripasso normale.
function reviewShuffled(course, chapter, group, event) {
    if (event && event.stopPropagation) event.stopPropagation();
    let vs = (cachedLists.repertoire || []).filter(function(v) {
        return srsState(v).cls === 'srs-due' && inGroup(v, group)
            && (!course || (v.course || 'Varie') === course) && (!chapter || (v.chapter || 'Generale') === chapter);
    });
    if (!vs.length) { showToast(tr("Niente da ripassare qui."), 'error'); return; }
    for (let i = vs.length - 1; i > 0; i--) { let j = Math.floor(Math.random() * (i + 1)), t = vs[i]; vs[i] = vs[j]; vs[j] = t; }
    let where = chapter ? dn(chapter) : course ? dn(course) : (group || focusGroup) ? groupName(group || focusGroup) : tr("tutto il repertorio");
    startCustomSession(vs.map(function(v) { return v.id; }), tr("Ripasso casuale") + ' · ' + where, true);
}
function reviewShuffledGroup(path, event) { reviewShuffled(null, null, path, event); }

// Pausa: la variante esce dal ripasso (scadenze, badge, ripasso casuale) finche' non la riprendi;
// cadenza e statistiche restano. Se la stai ripassando, si passa subito alla prossima.
function togglePause(id, event) {
    if (event && event.stopPropagation) event.stopPropagation();
    let v = globalVariantsMap[id || (currentVariation && currentVariation.id)];
    if (!v) return;
    let on = !v.paused, isCur = !!currentVariation && currentVariation.id === v.id;
    let next = (on && isCur && phase !== 'READ' && reviewSession) ? getNextVariation() : null;   // prima che le liste cambino
    $.ajax({
        url: '/api/pause', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ ids: [v.id], paused: on }),
        success: function() {
            v.paused = on;
            if (isCur) currentVariation.paused = on;
            syncPauseBtn();
            showToast(on ? tr("In pausa: la variante esce dal ripasso.") : tr("Ripresa: la variante torna nel ripasso."), 'success');
            loadDueVariations();
            if (next) { clearPreview(); startTraining(next.id, currentListMode); }
        },
        error: function() { showToast(tr("Errore: pausa non salvata."), 'error'); }
    });
}
function syncPauseBtn() {
    let v = currentVariation, on = !!(v && v.paused);
    $('#btn-pause').prop('hidden', !v).toggleClass('is-on', on).attr('aria-pressed', on).text(on ? tr("In pausa") : tr("Pausa"));
}
// Sidebar di sessione: Impara/Repertorio = tutte (✓ se imparate); Ripassa = solo dovute, per capitolo.
// Guard _sidebarKind: rirenderizza solo se cambia tipo (o force), per non ricostruire 569 voci ad ogni mossa.
let _sidebarKind = null;
function renderSessionSidebar(kind, force) {
    $('#train-sidebar').show();
    $('#btn-shuffle-all, #btn-forks, #btn-walk').prop('hidden', kind !== 'review');
    if (force || _sidebarKind !== kind) {
        if (kind === 'review') {
            $('#session-title').text((tr("Da ripassare") + ' · ') + (cachedLists.review || []).length);
            renderList(cachedLists.review || [], 'session-list', 'review');
        } else if (kind === 'course') {
            $('#session-title').text((sessionTitle || (tr("Impara") + ' · ') + (sessionCourse || '')) + ' · ' + (sessionList || []).length);
            renderList(sessionList || [], 'session-list', 'course');
        } else if (kind === 'read') {
            $('#session-title').text((tr("Repertorio") + ' · ✓ = ' + tr("imparata")));
            renderList(cachedLists.repertoire || [], 'session-list', 'read');
        } else {
            $('#session-title').text((tr("Impara") + ' · ✓ = ' + tr("imparata")));
            renderList(cachedLists.repertoire || [], 'session-list', 'repertoire');
        }
        _sidebarKind = kind;
    }
    highlightActiveVar();
}
function updateTrainHead() {
    syncPauseBtn();
    if (!currentVariation) { $('#train-head').hide(); $('#train-chips').empty(); return; }
    let v = currentVariation;
    let side = v.perspective === 'white' ? tr("col Bianco") : tr("col Nero");
    let chap = (v.chapter && v.chapter !== 'Generale') ? ' · ' + v.chapter : '';
    $('#th-course').text(dn(v.course || 'Varie') + chap);
    $('#th-sub').text(('· ' + tr("giochi") + ' ') + side);
    $('#train-head').css('display', 'block');
    let st = v.stats || {};
    let chips = '';
    if (st.reviews) {
        let acc = Math.round(100 * (st.correct || 0) / st.reviews);
        chips += ('<span>' + tr("Precisione") + ' ') + acc + '%</span><span>' + st.reviews + (' ' + tr("ripassi") + '</span>');
    }
    $('#train-chips').html(chips);
}

// ===== TOAST =====
// action: {label, fn} -> pulsante nel toast (es. Annulla); ms: durata (le notizie lunghe restano di piu')
function showToast(msg, type, action, ms) {
    let t = $('<div class="toast"></div>').addClass(type || '').append($('<span></span>').text(msg));
    if (action) t.append($('<button type="button" class="toast-act"></button>').text(action.label).on('click', function() { t.remove(); action.fn(); }));
    $('#toast-wrap').append(t);
    setTimeout(function() { t.fadeOut(200, function() { t.remove(); }); }, ms || (action ? 8000 : 3200));
}

// ===== MODALI IN-APP (rimpiazzano prompt/alert/confirm nativi) =====
// Ritornano una Promise: uiConfirm->bool, uiPrompt->string|null, uiAlert->true.
function uiModal(opts) {
    return new Promise(function(resolve) {
        $('#modal-overlay').remove();
        let isPrompt = opts.kind === 'prompt', isAlert = opts.kind === 'alert';
        let ov = $('<div id="modal-overlay"></div>');
        let card = $('<div class="modal-card" role="dialog" aria-modal="true" aria-label="' + escHtml(opts.title || tr("Dialogo")) + '"></div>');
        if (opts.title) card.append($('<div class="modal-title"></div>').text(opts.title));
        let body = $('<div class="modal-body"></div>');
        if (opts.message) body.append($('<div class="modal-msg"></div>').html(escHtml(opts.message).replace(/\n/g, '<br>')));
        let input = null;
        // checks: [[valore, etichetta, spuntata, fissa], ...] -> spunte sopra il campo; risponde {checked, text}
        let checks = opts.checks ? $('<div class="modal-checks"></div>').html(opts.checks.map(function(c) {
            return '<label class="exp-ch"><input type="checkbox" value="' + escHtml(c[0]) + '"' + (c[2] ? ' checked' : '') + (c[3] ? ' disabled' : '') + '> ' + escHtml(c[1]) + '</label>';
        }).join('')) : null;
        if (checks && opts.checkAll) {   // liste lunghe (capitoli): spunta o togli tutto in un clic
            let all = $('<button type="button" class="btn-delete"></button>').text(tr("tutti")).on('click', function() { checks.find('input:not(:disabled)').prop('checked', true); });
            let none = $('<button type="button" class="btn-delete"></button>').text(tr("nessuno")).on('click', function() { checks.find('input:not(:disabled)').prop('checked', false); });
            body.append($('<div class="exp-ch-head modal-checks-head"></div>').append($('<span></span>').text(opts.checks.length + ' ' + tr("capitoli")), $('<span></span>').append(all, none)));
        }
        if (checks) body.append(checks);
        if (isPrompt) { input = $('<input class="import-select modal-input" autocomplete="off">').attr('type', opts.inputType || 'text').attr('min', opts.min || null).val(opts.defaultValue || '').attr('placeholder', opts.placeholder || null); body.append(input); }
        let hint = null;
        if (opts.requireText) {
            if (!input) { input = $('<input class="import-select modal-input" autocomplete="off">'); body.append(input); }
            hint = $('<div class="modal-hint"></div>').text((tr("Scrivi") + ' "') + opts.requireText + ('" ' + tr("per confermare."))); body.append(hint);
        }
        let actions = $('<div class="modal-actions"></div>');
        let okBtn = $('<button class="btn"></button>').text(opts.okText || (isAlert ? 'OK' : tr("Conferma")));
        if (opts.danger) okBtn.addClass('btn-danger');
        let cancelBtn = isAlert ? null : $('<button class="btn btn-read"></button>').text(opts.cancelText || tr("Annulla"));
        function close(val) { $(document).off('keydown.modal'); ov.remove(); resolve(val); }
        function doOk() {
            if (opts.requireText && (input ? input.val() : '') !== opts.requireText) { hint && hint.removeClass('shake'); void hint[0].offsetWidth; hint && hint.addClass('shake'); return; }
            if (checks) return close({ checked: checks.find('input:checked:not(:disabled)').map(function() { return this.value; }).get(), text: input ? input.val() : '' });
            close(isPrompt ? (input ? input.val() : '') : true);
        }
        okBtn.on('click', doOk);
        if (cancelBtn) { cancelBtn.on('click', function() { close(isPrompt ? null : false); }); actions.append(cancelBtn); }
        actions.append(okBtn);
        card.append(body, actions);
        ov.append(card).on('mousedown', function(e) { if (e.target === ov[0]) close(isPrompt ? null : false); }).appendTo('body');
        $(document).on('keydown.modal', function(e) {
            if (e.key === 'Escape') { e.preventDefault(); close(isPrompt ? null : false); }
            else if (e.key === 'Enter') { e.preventDefault(); doOk(); }
        });
        setTimeout(function() { (input || okBtn).focus(); if (input && input.select) input.select(); }, 30);
    });
}
function uiConfirm(message, opts) { return uiModal(Object.assign({ kind: 'confirm', title: tr("Conferma"), message: message }, opts || {})); }
function uiPrompt(message, defaultValue, opts) { return uiModal(Object.assign({ kind: 'prompt', message: message, defaultValue: defaultValue }, opts || {})); }
function uiAlert(message, opts) { return uiModal(Object.assign({ kind: 'alert', message: message }, opts || {})); }

// Stato sotto la board: testo + classe semantica (token-based, niente colori inline)
function setStatus(text, state) {
    $('#status').show().text(text)
        .removeClass('is-good is-bad is-warn is-info is-muted')
        .addClass(state ? 'is-' + state : '');
}

// ===== FLIP & INDICATORE PROGRESSO =====
function flipBoard() { if (board) board.toggleOrientation(); }
// Alla cieca: i pezzi spariscono (case, frecce e ultima mossa restano), la linea si gioca a memoria
function toggleBlind() {
    let on = !$('#board').hasClass('blind');
    $('#board').toggleClass('blind', on);
    $('#btn-blind').attr('aria-pressed', on).toggleClass('is-on', on);
    // alla cieca le mosse si scrivono: il campo compare sotto la scacchiera (trascinare resta possibile)
    $('#move-entry').prop('hidden', !on);
    $('#move-entry-msg').text('');
    if (on) $('#move-input').val('').focus();
}

// Mosse da tastiera: SAN inglese (Nf3, exd5, O-O, e8=Q) o coordinate (g1f3, e7e8q). In italiano valgono anche
// le iniziali italiane (C cavallo, A alfiere, T torre, D donna, R re) quando la mossa inglese non c'e'.
const IT_PIECES = { C: 'N', A: 'B', T: 'R', D: 'Q', R: 'K' };
function parseTypedMove(text, fen) {
    let t = String(text || '').trim().replace(/[!?+#]+$/, '').replace(/0/g, 'O').replace(/^o-o/i, function(m) { return m.toUpperCase(); });
    if (!t) return null;
    let tries = [t];
    if (/^[nrqk][a-h1-8x]/.test(t)) tries.push(t[0].toUpperCase() + t.slice(1));   // nf3 -> Nf3 (b resta pedone)
    let m = /^([a-h][1-8])-?([a-h][1-8])=?([qrbn])?$/i.exec(t);
    if (m) tries.push({ from: m[1].toLowerCase(), to: m[2].toLowerCase(), promotion: (m[3] || 'q').toLowerCase() });
    if (I18N_LANG === 'it' && IT_PIECES[t[0].toUpperCase()]) tries.push(IT_PIECES[t[0].toUpperCase()] + t.slice(1).replace(/=([CATD])$/i, function(x, p) { return '=' + IT_PIECES[p.toUpperCase()]; }));
    for (let x of tries) {
        let g = new Chess(fen), mv = null;
        try { mv = g.move(x, { sloppy: true }); } catch (e) { mv = null; }
        if (mv) return mv;
    }
    return null;
}
function submitTypedMove() {
    let inp = $('#move-input'), text = inp.val();
    let mv = parseTypedMove(text, game.fen());
    if (!mv) { $('#move-entry-msg').text(text.trim() ? tr("Mossa non valida qui") + ': ' + text.trim() : ''); inp.select(); return; }
    let can = (typeof drillActive === 'function' && drillActive()) ? board.state.movable.color === turnColor(game) : canUserMove();
    if (!can) { $('#move-entry-msg').text(tr("Non è il tuo turno.")); return; }
    $('#move-entry-msg').text('');
    inp.val('');
    onUserMove(mv.from, mv.to);   // come un trascinamento: stessa valutazione (la promozione e' quella della linea)
}
$(document).on('keydown', '#move-input', function(e) {
    // Spazio a campo vuoto fa quello che fa sempre (avanti, prossima variante); Esc lascia il campo
    if ((e.key === ' ' || e.code === 'Space') && !this.value) { e.preventDefault(); $(document.body).trigger($.Event('keydown', { key: ' ', code: 'Space' })); }
    else if (e.key === 'Escape') this.blur();
});
function updateProgress() {
    let el = $('#move-progress');
    if (!currentVariation) { el.empty(); return; }
    let list = activeList();
    let vi = list.findIndex(function(v) { return v.id === currentVariation.id; });
    let total = currentVariation.moves.length;
    let mv = Math.min(moveIndex, total);
    let parts = [(tr("Mossa") + ' <b>') + mv + '</b> / ' + total];
    if (vi !== -1 && list.length) parts.push((tr("Variante") + ' <b>') + (vi + 1) + '</b> / ' + list.length);
    el.html(parts.join(' &nbsp;·&nbsp; '));
}

// ===== CORSO D'ESEMPIO (onboarding) =====
const SAMPLE_PGN_IT = `[Event "Esempio — Apertura Italiana"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 { L'Italiana: l'alfiere mira al punto debole f7. } Bc5 4. c3 { Prepara d4 per costruire un centro di pedoni. } Nf6 5. d3 d6 6. O-O O-O 7. Re1 a6 *

[Event "Esempio — Difesa Caro-Kann"]

1. e4 c6 2. d4 d5 3. e5 { Variante di Avanzata: il Bianco chiude il centro. } Bf5 { Regola d'oro: sviluppa l'alfiere campochiaro PRIMA di e6. } 4. Nf3 e6 5. Be2 c5 *`;
const SAMPLE_PGN_EN = `[Event "Example: Italian Game"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 { The Italian: the bishop aims at the weak f7 point. } Bc5 4. c3 { Prepares d4 to build a pawn centre. } Nf6 5. d3 d6 6. O-O O-O 7. Re1 a6 *

[Event "Example: Caro-Kann Defence"]

1. e4 c6 2. d4 d5 3. e5 { Advance Variation: White closes the centre. } Bf5 { Golden rule: develop the light-squared bishop BEFORE e6. } 4. Nf3 e6 5. Be2 c5 *`;
const SAMPLE_PGN = I18N_LANG === 'it' ? SAMPLE_PGN_IT : SAMPLE_PGN_EN;
function loadSampleCourse(btn) {
    if (btn) { btn.disabled = true; btn.textContent = tr("Carico..."); }
    $.ajax({
        url: '/api/import', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ pgn: SAMPLE_PGN, course: tr("Esempio"), perspective: 'white' }),
        success: function(res) { showToast((tr("Corso d'esempio caricato") + ": ") + res.imported + (" " + tr("varianti")), 'success'); loadDueVariations(); },
        complete: function() { if (btn) { btn.disabled = false; btn.textContent = tr("Carica un corso d'esempio"); } }
    });
}

// --- SUPPORTO POSIZIONE DI PARTENZA FLESSIBILE (FEN: tattica/strategia) ---
function getStartTurn() {
    if (currentVariation && currentVariation.startFen) {
        let t = currentVariation.startFen.split(' ')[1];
        if (t === 'w' || t === 'b') return t;
    }
    return 'w';
}

// Riporta un oggetto Chess alla posizione iniziale della variante e replica n mosse
function replayTo(g, n) {
    g.reset();
    if (currentVariation && currentVariation.startFen) g.load(currentVariation.startFen);
    for (let i = 0; i < n; i++) playUci(g, currentVariation.moves[i].uci);
}
// Gioca una mossa UCI su chess.js. "0000" e' la mossa nulla ("--") che alcuni corsi usano per
// l'ultimo commento: chess.js non la conosce, quindi si passa il tratto a mano.
function playUci(g, uci) {
    if (uci === '0000') {
        let f = g.fen().split(' '); f[1] = (f[1] === 'w') ? 'b' : 'w'; f[3] = '-';
        g.load(f.join(' '));
        return { san: '--', flags: 'n' };
    }
    return g.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci.length > 4 ? uci[4] : 'q' });
}

// Etichetta numero mossa coerente col FEN (tratto + fullmove di partenza)
function moveLabel(i) {
    let startTurn = getStartTurn();
    let startFull = 1;
    if (currentVariation && currentVariation.startFen) {
        let f = parseInt(currentVariation.startFen.split(' ')[5]);
        if (!isNaN(f)) startFull = f;
    }
    let baseHalf = (startFull - 1) * 2 + (startTurn === 'w' ? 0 : 1);
    let abs = baseHalf + i;
    let fullmove = Math.floor(abs / 2) + 1;
    return (abs % 2 === 0) ? `${fullmove}.` : `${fullmove}...`;
}

// Etichette/colori dell'autovalutazione (Opzione A: incentrata sul ricordo)
function qualityLabel(q) {
    return {1:tr("Dimenticata"), 2:tr("Dimenticata"), 3:tr("A fatica"), 4:tr("Ricordata"), 5:tr("Facile")}[q] || '—';
}
function qualityColor(q) {
    return {1:'var(--q-again)', 2:'var(--q-again)', 3:'var(--q-hard)', 4:'var(--q-good)', 5:'var(--q-easy)'}[q] || 'var(--text-faint)';
}

function applyBoardSize() {
    let lc = document.getElementById('left-col');
    if (!lc) return;
    let slider = document.getElementById('board-size-slider');
    let want = slider ? parseInt(slider.value) : 600;
    let active = document.getElementById('view-train').classList.contains('active');
    if (window.innerWidth <= 820) {            // mobile: board a tutta larghezza (CSS)
        lc.style.width = ''; lc.style.maxWidth = ''; lc.style.flex = '';
        let rcM = document.getElementById('right-col'); if (rcM) { rcM.style.minHeight = ''; rcM.style.maxHeight = ''; }
        return;
    }
    let ws = document.getElementById('workspace');
    let wsW = ws ? ws.clientWidth : window.innerWidth;
    let sb = document.getElementById('train-sidebar');
    let sbW = (sb && sb.offsetParent !== null) ? sb.offsetWidth + 20 : 0;   // larghezza lista + gap
    let maxH = window.innerHeight - 172;       // topbar + azioni + progress + padding
    let maxW = wsW - sbW - 280 - 20;           // riserva chat (min) + gap
    let px = Math.max(320, Math.min(want, maxH, maxW));
    lc.style.flex = '0 0 auto';
    lc.style.width = px + 'px';
    lc.style.maxWidth = px + 'px';
    // Colonna destra: alta almeno quanto la board, MAI piu' della finestra. Senza il tetto
    // il box del testo cresce con le mosse, la colonna lo segue e a scorrere e' la pagina:
    // la scacchiera esce di scena invece di far scorrere il testo dentro al box. Capitava a
    // chiunque non avesse mai ridimensionato il box a mano (quello salva un'altezza fissa).
    let rc = document.getElementById('right-col');
    if (rc) {
        rc.style.minHeight = (active && lc.offsetHeight) ? lc.offsetHeight + 'px' : '';
        rc.style.maxHeight = active ? maxH + 'px' : '';
    }
}

function changeBoardSize() {
    localStorage.setItem('boardSize', $('#board-size-slider').val());
    applyBoardSize();
}

// Nudge dimensione board dai bottoni +/- sotto la scacchiera (usa lo slider come stato)
function nudgeBoardSize(delta) {
    let s = document.getElementById('board-size-slider');
    if (!s) return;
    let v = Math.max(parseInt(s.min), Math.min(parseInt(s.max), (parseInt(s.value) || 600) + delta));
    s.value = v;
    changeBoardSize();
}

function initBoardSize() {
    let saved = localStorage.getItem('boardSize') || 600;
    $('#board-size-slider').val(saved);
    applyBoardSize();
}

// Velocita' animazione mossa (0 = istantanea): chessground la cambia al volo
function animSpeedLabel(v) { return (parseInt(v) === 0 ? tr("istantanea") : v + ' ms'); }
function changeAnimSpeed() {
    animSpeed = parseInt($('#anim-speed-slider').val());
    localStorage.setItem('animSpeed', animSpeed);
    $('#anim-speed-val').text(animSpeedLabel(animSpeed));
    [board, exploreBoard, editBoard].concat(extraBoards).forEach(function(cg) { if (cg) cg.set({ animation: { enabled: animSpeed > 0, duration: animSpeed } }); });
}
function initAnimSpeed() {
    $('#anim-speed-slider').val(animSpeed);
    $('#anim-speed-val').text(animSpeedLabel(animSpeed));
}

// Tema case: una classe sul contenitore di ogni scacchiera (i colori sono variabili CSS)
const BOARD_THEMES = 'theme-wood theme-green theme-dark theme-slate theme-blue';
let extraBoards = [];   // scacchiere dell'area Personale (personal.js): stesse impostazioni delle altre
function changeBoardTheme() {
    let theme = $('#board-theme-select').val();
    $('#board, #explore-board, #edit-board, #setup-board, .px-board, .note-mini').removeClass(BOARD_THEMES).addClass(theme !== 'classic' ? 'theme-' + theme : '');
    localStorage.setItem('boardTheme', theme);
}

function initBoardTheme() {
    let saved = localStorage.getItem('boardTheme') || 'green';   // verde-torneo di default
    $('#board-theme-select').val(saved);
    changeBoardTheme();
}

function initBoard() {
    board = makeBoard('board', onUserMove);
    $('#piece-set-select').val(pieceSet);
    applyPieceCss();
    initBoardTheme();
    // con un'anteprima aperta, toccare la scacchiera riporta alla linea principale
    $('#board').on('mousedown touchstart', function() { if (isPreviewing) clearPreview(); });
}

// Set pezzi: per chessground basta il CSS; l'editor di posizione (chessboard.js) va ricreato
function changePieceSet() {
    pieceSet = $('#piece-set-select').val();
    localStorage.setItem('pieceSet', pieceSet);
    applyPieceCss();
    if (setupBoard && $('#edit-setup').is(':visible')) setupBoardInit(setupBoard.fen());
}
function applyPieceCss() {
    let roles = { pawn: 'P', knight: 'N', bishop: 'B', rook: 'R', queen: 'Q', king: 'K' }, css = '';
    for (let r in roles) ['white', 'black'].forEach(function(c) {
        css += '.cg-wrap piece.' + r + '.' + c + ',.note-mini piece.' + r + '.' + c + '{background-image:url("' + pieceThemeFn(c[0] + roles[r]) + '")}';
    });
    let el = document.getElementById('piece-css');
    if (!el) { el = document.createElement('style'); el.id = 'piece-css'; document.head.appendChild(el); }
    el.textContent = css;
}

// Righe di corsi e capitoli chiusi: si scrivono solo quando li apri (vedi renderList)
let _lazy = {};
function lazyBox(id, html, vs) { _lazy[id] = { html: html, vs: vs }; return ''; }
function fillLazy(id) {
    let z = _lazy[id], el = document.getElementById(id);
    if (!z || !el) return;
    delete _lazy[id];
    el.innerHTML = z.html();
}
function fillLazyFor(listId, id) {   // scrive i contenitori chiusi della lista che contengono la variante
    for (let k in _lazy) if (k.endsWith('_' + listId) && document.getElementById(k) && _lazy[k].vs.some(function(v) { return v.id === id; })) { fillLazy(k); return fillLazyFor(listId, id); }
}
function toggleCourse(id) {
    fillLazy(id);
    $('#' + id).slideToggle(200, function() {
        expandedCourses[id] = $(this).is(':visible');
        try { localStorage.setItem('expanded', JSON.stringify(expandedCourses)); } catch (e) {}
    });
}

// ===== SCACCHIERA: chessground (la board di Lichess) disegna, chess.js tiene le regole =====
function legalDests(g) {   // mosse legali nel formato di chessground: Map(casa -> [arrivi])
    let d = new Map();
    g.moves({ verbose: true }).forEach(function(m) { if (!d.has(m.from)) d.set(m.from, []); d.get(m.from).push(m.to); });
    return d;
}
function turnColor(g) { return g.turn() === 'w' ? 'white' : 'black'; }
// Posizione + tratto + scacco + ultima mossa. animate=false per i salti (inizio variante,
// anteprime); le singole mosse invece scorrono.
function cgPosition(cg, g, lastUci, animate) {
    if (!cg) return;
    if (animate === false) cg.set({ animation: { enabled: false } });
    cg.set({ fen: g.fen(), turnColor: turnColor(g), check: g.in_check() ? turnColor(g) : false,
             lastMove: (lastUci && lastUci !== '0000') ? [lastUci.slice(0, 2), lastUci.slice(2, 4)] : undefined });
    if (animate === false) cg.set({ animation: { enabled: animSpeed > 0 } });
}
// Chi puo' muovere: un colore (solo mosse legali) oppure nessuno (color null)
function cgMovable(cg, g, color) {
    if (!cg) return;
    cg.selectSquare(null);
    cg.set({ movable: { color: color || undefined, dests: color ? legalDests(g) : new Map() } });
}
function makeBoard(id, onMove) {
    let el = document.getElementById(id);
    let cg = Chessground(el, {
        coordinates: true,
        animation: { enabled: animSpeed > 0, duration: animSpeed },
        highlight: { lastMove: true, check: true },
        movable: { free: false, showDests: true, color: undefined, events: { after: onMove } },
        premovable: { enabled: false },
        draggable: { showGhost: true },
        drawable: { enabled: true, eraseOnClick: true }   // tasto destro: frecce e cerchi come su Lichess
    });
    // Quando la board cambia misura chessground riallinea i pezzi ma non frecce e cerchi: messi
    // mentre la vista diventava visibile restavano schiacciati al centro. set({}) li ridisegna.
    new ResizeObserver(function() { if (el.offsetWidth) cg.set({}); }).observe(el);   // nascosta: niente da ridisegnare
    return cg;
}

// Comandi nei commenti PGN: [%cal Ge2e4,Rd7d5] (frecce) e [%csl Gb4] (cerchi) diventano forme
// sulla scacchiera; gli altri ([%mdl], [%emt], [%clk]...) non sono testo da mostrare. Il commento
// originale resta intatto nei dati: export e editor lo conservano.
const BRUSH = { G: 'green', R: 'red', Y: 'yellow', B: 'blue' };
function commentShapes(comment) {
    let shapes = [];
    String(comment || '').replace(/\[%(cal|csl)\s+([^\]]*)\]/gi, function(_, cmd, args) {
        args.split(',').forEach(function(a) {
            let m = a.trim().match(/^([GRYB])([a-h][1-8])([a-h][1-8])?$/i);
            if (m) shapes.push({ orig: m[2].toLowerCase(), dest: (m[3] && cmd.toLowerCase() === 'cal') ? m[3].toLowerCase() : undefined, brush: BRUSH[m[1].toUpperCase()] });
        });
        return '';
    });
    return shapes;
}
function stripCmds(comment) { return String(comment || '').replace(/\[%[^\]]*\]/g, '').replace(/[ \t]{2,}/g, ' ').trim(); }

// Forme "di contesto" della board di training (frecce dell'autore, mossa da imparare...):
// un'anteprima le nasconde, chiusa l'anteprima tornano.
let _ctxShapes = [];
// Su una board nascosta (vista non attiva) chessground calcolerebbe le forme con misure zero (NaN):
// si tengono da parte e le mette showView quando la vista torna visibile.
function setCtxShapes(shapes) { _ctxShapes = shapes || []; if (board && !isPreviewing && document.getElementById('board').offsetWidth) board.setAutoShapes(_ctxShapes); }
function moveArrow(uci, brush) { return { orig: uci.slice(0, 2), dest: uci.slice(2, 4), brush: brush || 'paleGreen' }; }

// ===== SUONI (sintetizzati con WebAudio: nessun file) =====
let soundOn = localStorage.getItem('sound') !== '0', _actx = null;
function playSound(kind) {   // 'move' | 'capture' | 'error'
    if (!soundOn) return;
    try {
        let ac = _actx || (_actx = new (window.AudioContext || window.webkitAudioContext)());
        if (ac.state === 'suspended') ac.resume();
        let t = ac.currentTime, out = ac.createGain();
        out.gain.value = 0.6;
        out.connect(ac.destination);
        if (kind === 'error') {   // due toni bassi e smorzati
            [0, 0.09].forEach(function(dt, i) {
                let o = ac.createOscillator(), g = ac.createGain();
                o.type = 'sine'; o.frequency.value = i ? 196 : 247;
                g.gain.setValueAtTime(0.0001, t + dt);
                g.gain.exponentialRampToValueAtTime(0.25, t + dt + 0.01);
                g.gain.exponentialRampToValueAtTime(0.0001, t + dt + 0.16);
                o.connect(g).connect(out); o.start(t + dt); o.stop(t + dt + 0.18);
            });
            return;
        }
        // "toc" di legno: rumore breve filtrato, piu' grave e con un colpo sordo sulle catture
        let cap = kind === 'capture', n = Math.floor(ac.sampleRate * (cap ? 0.09 : 0.06));
        let buf = ac.createBuffer(1, n, ac.sampleRate), d = buf.getChannelData(0);
        for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 5);
        let src = ac.createBufferSource(), bp = ac.createBiquadFilter();
        src.buffer = buf; bp.type = 'bandpass'; bp.frequency.value = cap ? 1100 : 1700; bp.Q.value = 1.4;
        src.connect(bp).connect(out); src.start(t);
        if (cap) {
            let o = ac.createOscillator(), og = ac.createGain();
            o.frequency.setValueAtTime(160, t); o.frequency.exponentialRampToValueAtTime(70, t + 0.08);
            og.gain.setValueAtTime(0.4, t); og.gain.exponentialRampToValueAtTime(0.0001, t + 0.1);
            o.connect(og).connect(out); o.start(t); o.stop(t + 0.11);
        }
    } catch (e) {}
}
function playMoveSound(mv) { playSound(mv && mv.captured ? 'capture' : 'move'); }
function toggleSound(on) { soundOn = !!on; localStorage.setItem('sound', on ? '1' : '0'); if (on) playSound('move'); }

// Escape per CONTESTO TESTO HTML (contenuto tra i tag)
function escHtml(s) {
    return String(s == null ? '' : s)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
// Escape per onclick (stringa JS dentro un attributo HTML a doppi apici):
// entità HTML per &"<> (evita la rottura dell'attributo) + escape JS per \ e '
function esc(s) {
    return String(s == null ? '' : s)
        .replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/\\/g, '\\\\').replace(/'/g, "\\'");
}

// Imparata = ripassata almeno una volta. NON basta srs.rep > 0: sbagliando piu' volte SM-2
// riazzera rep (lapse), ma una variante gia' studiata non torna "mai vista" — va ripassata,
// non re-imparata da zero.
function isLearned(v) {
    return !!(v && ((v.stats && v.stats.reviews > 0) || (v.srs && v.srs.rep > 0)));
}

// Stato ripasso di una variante: nuova / da ripassare / programmata
function srsState(v) {
    if (v && v.paused) return { cls: 'srs-paused', lab: tr("in pausa") };
    if (!isLearned(v)) return { cls: 'srs-new', lab: tr("da imparare") };
    if (isDue(v.srs)) return { cls: 'srs-due', lab: tr("da ripassare") };
    return { cls: 'srs-ok', lab: tr("programmata") };
}
function countMeta(vs) {   // "42 · 3 da ripassare" sulle intestazioni di corso e capitolo
    let due = 0, paused = 0;
    vs.forEach(function(v) { let c = srsState(v).cls; if (c === 'srs-due') due++; else if (c === 'srs-paused') paused++; });
    return vs.length + (due ? ' · ' + due + (' ' + tr("da ripassare")) : '') + (paused ? ' · ' + paused + (' ' + tr("in pausa")) : '');
}

// L'HTML si costruisce come stringa e si inserisce una volta sola: con migliaia di varianti gli
// append riga per riga costavano centinaia di millisecondi a ogni ridisegno.
function renderList(dataArray, listId, mode) {
    let list = document.getElementById(listId);
    if (!list) return;
    let isRep = (listId === 'repertoire-list'), isSession = (listId === 'session-list');
    if (dataArray.length === 0 && !(isRep && groupPaths.length)) { list.innerHTML = ('<p class="empty-msg">' + tr("Nessuna variante presente.") + '</p>'); return; }

    // Raggruppa: corso -> capitolo -> [varianti]. Nel repertorio coi gruppi la chiave e'
    // "gruppo SEP corso" e una variante sta in piu' posti: col suo corso (nei gruppi del corso, o
    // fuori dai gruppi) e in ogni gruppo del suo capitolo. Col gruppo attivo, solo dentro di lui.
    let grouped = {}, treeMode = groupPaths.length && (isRep || (isSession && mode !== 'course'));
    dataArray.forEach(v => {
        globalVariantsMap[v.id] = v;
        let courseName = v.course || 'Varie', chapterName = v.chapter || 'Generale';
        v.displayTitle = escHtml(v.title);
        let places = [''];
        if (treeMode) {
            let cm = chapterGroups[courseName];
            places = (courseGroups[courseName] || ['']).concat((cm && cm[chapterName]) || [])
                .filter(function(g, i, a) { return a.indexOf(g) === i && (!focusGroup || (g && underGroup(g, focusGroup))); });
        }
        places.forEach(function(g) {
            let key = g ? g + GROUP_SEP + courseName : courseName;
            grouped[key] = grouped[key] || {};
            (grouped[key][chapterName] = grouped[key][chapterName] || []).push(v);
        });
    });

    // Lato giocato: sul corso se tutte le sue varianti hanno lo stesso colore (il caso normale),
    // altrimenti su ogni riga.
    let sideName = p => (p === 'black' ? tr("Nero") : tr("Bianco"));
    let meta = t => t ? '<span class="row-meta">' + t + '</span>' : '';
    let out = [], courseHtml = {}, courseVars = {}, keyOrder = [];
    let eager = isRep && !!($('#rep-filter').val() || '').trim();   // filtro: tutto aperto sui risultati
    let shuffled = isSession && mode === 'course' && sessionReview;    // ripasso casuale: tutte imparate, niente spunta
    for (let k in _lazy) if (k.endsWith('_' + listId)) delete _lazy[k];
    for (let key in grouped) {
        let start = out.length;   // l'HTML del corso si stacca alla fine: nel repertorio va dentro il suo gruppo
        let course = key.slice(key.indexOf(GROUP_SEP) + 1);
        let chapters = grouped[key], chapterKeys = Object.keys(chapters);
        let all = courseVars[key] = [].concat.apply([], chapterKeys.map(k => chapters[k]));
        let sides = new Set(all.map(v => v.perspective === 'black' ? 'black' : 'white'));
        let courseSide = sides.size === 1 ? [...sides][0] : null;
        let safeCourse = key.replace(/[^a-zA-Z0-9]/g, '_') + '_' + listId;
        let cExpanded = expandedCourses[safeCourse];
        // Sidebar di Repertorio/Impara (tutto il repertorio): corsi chiusi, si apre solo quello della linea attiva
        if (cExpanded === undefined) cExpanded = isSession && (mode === 'course' || mode === 'review');
        cExpanded = cExpanded || eager;

        let learnBtn = isRep ? `<button class="btn-delete" onclick="learnCourse('${esc(course)}', event)" title="${tr("Impara questo corso")}" aria-label="${tr("Impara il corso")} ${escHtml(course)}"><i class="ico i-play"></i></button>` : '';
        let cRenameBtn = isRep ? `<button class="btn-delete" onclick="renameCourse('${esc(course)}', event)" title="${tr("Rinomina corso")}" aria-label="${tr("Rinomina il corso")} ${escHtml(course)}"><i class="ico i-edit"></i></button>` : '';
        let grpBtn = isRep ? `<button class="btn-delete" onclick="editGroups('${esc(course)}', null, event)" title="${tr("Gruppi del corso")}" aria-label="${tr("Gruppi del corso")} ${escHtml(course)}"><i class="ico i-folder"></i></button>` : '';
        let delBtn = isRep ? `<button class="btn-delete" onclick="deleteCourse('${esc(course)}', event)" title="${tr("Elimina corso")}" aria-label="${tr("Elimina il corso")} ${escHtml(course)}"><i class="ico i-trash"></i></button>` : '';
        let cNowBtn = isRep ? `<button class="btn-delete" onclick="reviewNow('${esc(course)}', null, event)" title="${tr("Rendi ripassabili adesso tutte le varianti del corso")}" aria-label="${tr("Rendi ripassabile adesso il corso")} ${escHtml(course)}"><i class="ico i-clock"></i></button>` : '';
        let cPrepBtn = isRep ? `<button class="btn-delete" onclick="prepareTournament('${esc(course)}', null, event)" title="${tr("Prepara il torneo: le linee del corso distribuite sui giorni che mancano")}" aria-label="${tr("Prepara il torneo col corso")} ${escHtml(course)}"><i class="ico i-calendar"></i></button>` : '';
        // dentro un gruppo: quanti capitoli del corso ci stanno, e il pulsante per sceglierli
        let gpath = key.indexOf(GROUP_SEP) < 0 ? '' : key.slice(0, key.indexOf(GROUP_SEP));
        let nIn = gpath ? chaptersIn(course, gpath).length : 0, nAll = gpath ? courseChapters(course).length : 0;
        let partial = (gpath && nIn < nAll) ? nIn + ' ' + tr("di") + ' ' + nAll + ' ' + tr("capitoli") : '';
        let chSelBtn = gpath ? `<button class="btn-delete" onclick="editGroupChapters('${esc(course)}', '${esc(gpath)}', event)" title="${tr("Capitoli in questo gruppo")}" aria-label="${tr("Capitoli in questo gruppo")}: ${escHtml(course)}"><i class="ico i-check"></i></button>` : '';
        let cShufBtn = isRep ? `<button class="btn-delete" onclick="reviewShuffled('${esc(course)}', null, null, event)" title="${tr("Ripasso casuale del corso")}" aria-label="${tr("Ripasso casuale del corso")} ${escHtml(course)}"><i class="ico i-shuffle"></i></button>` : '';
        let cMeta = [courseSide ? sideName(courseSide) : '', isRep ? countMeta(all) : '', partial].filter(Boolean).join(' · ');
        out.push(`<div class="course-header" role="button" tabindex="0" onclick="toggleCourse('${safeCourse}')"><span>${escHtml(dn(course))}${meta(cMeta)}</span><span>${learnBtn}${cShufBtn}${cNowBtn}${cPrepBtn}${chSelBtn}${grpBtn}${cRenameBtn}${delBtn}▼</span></div>`);
        // Un contenitore chiuso resta vuoto finche' non lo apri (fillLazy): scrivere tutte le righe
        // di migliaia di varianti faceva 17 MB e 200.000 elementi, e Chrome scattava per secondi.
        let rows = vs => vs.map(v => {
            if (mode === 'review' && srsState(v).cls !== 'srs-due') return '';   // ripassata mentre il capitolo era chiuso
            if (shuffled && sessionList.indexOf(v) < 0) return '';               // idem nel ripasso casuale
            let onClickAction = mode === 'read' ? `startReadMode('${v.id}', 'repertoire')` : `startTraining('${v.id}', '${mode}')`;
            let editLineBtn = isRep ? `<button class="btn-delete" onclick="event.stopPropagation(); openEditor('${v.id}')" title="${tr("Modifica mosse")}" aria-label="${tr("Modifica le mosse della variante")}"><i class="ico i-edit"></i></button>` : '';
            let forkBtn = isRep ? `<button class="btn-delete" onclick="event.stopPropagation(); openEditor('${v.id}', {fork:true})" title="${tr("Duplica in una nuova variante (fork)")}" aria-label="${tr("Duplica la variante")}"><i class="ico i-copy"></i></button>` : '';
            let expBtn = isRep ? `<button class="btn-delete" onclick="event.stopPropagation(); exportPGN({ids:'${v.id}'})" title="${tr("Esporta questa variante (PGN)")}" aria-label="${tr("Esporta la variante in PGN")}"><i class="ico i-download"></i></button>` : '';
            let courseBtn = isRep ? `<button class="btn-delete" onclick="editVarCourse('${v.id}', event)" title="${tr("Sposta in corso")}" aria-label="${tr("Sposta la variante in un altro corso")}"><i class="ico i-book"></i></button>` : '';
            let moveBtn = isRep ? `<button class="btn-delete" onclick="editVarChapter('${v.id}', event)" title="${tr("Sposta in capitolo")}" aria-label="${tr("Sposta la variante in un altro capitolo")}"><i class="ico i-folder"></i></button>` : '';
            let pauseBtn = isRep ? `<button class="btn-delete btn-pause${v.paused ? ' is-on' : ''}" onclick="togglePause('${v.id}', event)" title="${v.paused ? tr("Riprendi nel ripasso") : tr("Metti in pausa (fuori dal ripasso)")}" aria-pressed="${!!v.paused}" aria-label="${tr("Metti in pausa la variante")}"><i class="ico i-pause"></i></button>` : '';
            let vDelBtn = isSession ? '' : `<button class="btn-delete" onclick="deleteVariation('${v.id}', event)" title="${tr("Elimina variante")}" aria-label="${tr("Elimina la variante")}"><i class="ico i-x"></i></button>`;
            let learned = isLearned(v);
            let flair = (isSession && mode !== 'review' && !shuffled) ? `<span class="flair ${learned ? 'done' : 'todo'}">${learned ? '✓' : '•'}</span>` : '';
            // Pallino stato SRS (solo lista repertorio): nuova / da ripassare / programmata
            let st = isRep ? srsState(v) : null;
            let srsDot = st ? `<span class="srs-dot ${st.cls}" title="${st.lab}" aria-label="${tr("Stato ripasso")}: ${st.lab}"></span>` : '';
            // Spunta di selezione: serve a esportare piu' varianti scelte a mano in un
            // unico PGN, con le stesse opzioni di compressione del pannello.
            let selBox = isRep ? `<input type="checkbox" class="var-sel" onclick="event.stopPropagation(); toggleVarSel('${v.id}', this.checked)"${selectedIds.has(v.id) ? ' checked' : ''} title="${tr("Seleziona per l'esportazione")}" aria-label="${tr("Seleziona la variante per l'esportazione")}">` : '';
            return `<div class="var-container${v.paused ? ' is-paused' : ''}${currentVariation && currentVariation.id === v.id ? ' is-active' : ''}" data-var-id="${v.id}">${selBox}${flair}${srsDot}<div class="var-item" ${isRep ? 'role="button" tabindex="0"' : ''} onclick="${onClickAction}">${v.displayTitle}${courseSide ? '' : meta(sideName(v.perspective))}</div>${editLineBtn}${forkBtn}${pauseBtn}${expBtn}${courseBtn}${moveBtn}${vDelBtn}</div>`;
        }).join('');
        let showChapters = isRep || chapterKeys.length > 1;
        let inner = () => chapterKeys.map(chap => {
            if (!showChapters) return rows(chapters[chap]);
            let safeChap = (key + '__' + chap).replace(/[^a-zA-Z0-9]/g, '_') + '_' + listId;   // lo stesso capitolo puo' stare in piu' gruppi
            let chExpanded = expandedCourses[safeChap];
            // Capitoli chiusi di default; aperto solo quello della variante attiva (nella sidebar lo apre scrollActiveVarIntoView)
            if (chExpanded === undefined) chExpanded = !isSession && !!(currentVariation && (currentVariation.course || 'Varie') === course && (currentVariation.chapter || 'Generale') === chap);
            chExpanded = chExpanded || eager;
            let addBtn = isRep ? `<button class="btn-delete" onclick="newVariationIn('${esc(course)}', '${esc(chap)}', event)" title="${tr("Aggiungi una variante a questo capitolo")}" aria-label="${tr("Aggiungi una variante al capitolo")} ${escHtml(chap)}"><i class="ico i-plus"></i></button>` : '';
            let editBtn = isRep ? `<button class="btn-delete" onclick="renameChapter('${esc(course)}', '${esc(chap)}', event)" title="${tr("Rinomina capitolo")}" aria-label="${tr("Rinomina il capitolo")} ${escHtml(chap)}"><i class="ico i-edit"></i></button>` : '';
            let mergeBtn = isRep ? `<button class="btn-delete" onclick="mergeChapter('${esc(course)}', '${esc(chap)}', event)" title="${tr("Unisci a un altro capitolo")}" aria-label="${tr("Unisci il capitolo")} ${escHtml(chap)}"><i class="ico i-link"></i></button>` : '';
            let chGrpBtn = isRep ? `<button class="btn-delete" onclick="editGroups('${esc(course)}', '${esc(chap)}', event)" title="${tr("Aggiungi il capitolo a un gruppo")}" aria-label="${tr("Gruppi del capitolo")} ${escHtml(chap)}"><i class="ico i-folder"></i></button>` : '';
            let nowBtn = isRep ? `<button class="btn-delete" onclick="reviewNow('${esc(course)}', '${esc(chap)}', event)" title="${tr("Rendi ripassabili adesso le varianti del capitolo")}" aria-label="${tr("Rendi ripassabile adesso il capitolo")} ${escHtml(chap)}"><i class="ico i-clock"></i></button>` : '';
            let shufBtn = isRep ? `<button class="btn-delete" onclick="reviewShuffled('${esc(course)}', '${esc(chap)}', null, event)" title="${tr("Ripasso casuale del capitolo")}" aria-label="${tr("Ripasso casuale del capitolo")} ${escHtml(chap)}"><i class="ico i-shuffle"></i></button>` : '';
            return `<div class="chapter-header" role="button" tabindex="0" onclick="toggleCourse('${safeChap}')"><span>${escHtml(dn(chap))}${isRep ? meta(countMeta(chapters[chap])) : ''}</span><span>${addBtn}${shufBtn}${nowBtn}${chGrpBtn}${editBtn}${mergeBtn}▾</span></div>`
                 + `<div id="${safeChap}" class="chapter-content" style="display: ${chExpanded ? 'block' : 'none'};">${chExpanded ? rows(chapters[chap]) : lazyBox(safeChap, () => rows(chapters[chap]), chapters[chap])}</div>`;
        }).join('');
        out.push(`<div id="${safeCourse}" class="course-content" style="display: ${cExpanded ? 'block' : 'none'};">${cExpanded ? inner() : lazyBox(safeCourse, inner, all)}</div>`);
        courseHtml[key] = out.splice(start).join('');
    }
    let html = treeMode ? groupTreeHtml(grouped, courseHtml, listId, isRep, keyOrder, isSession && (mode === 'read' || mode === 'repertoire'))
                                            : Object.keys(grouped).map(function(c) { return courseHtml[c]; }).join('');
    list.innerHTML = html || ('<p class="empty-msg">' + tr("Nessuna variante presente.") + '</p>');
    // Sidebar coi gruppi: la lista della sessione prende l'ordine dell'albero, cosi' "prossima
    // variante" va gruppo per gruppo come la vedi (una variante in due gruppi conta al primo).
    // Senza gruppi, in Ripassa: i blocchi corso/capitolo come li vedi (gia' per ritardo, reviewQueue).
    if (isSession && (treeMode || mode === 'review')) {
        let seen = {}, order = [];
        (treeMode ? keyOrder : Object.keys(grouped)).forEach(function(k) { courseVars[k].forEach(function(v) { if (!seen[v.id]) { seen[v.id] = 1; order.push(v); } }); });
        if (order.length === dataArray.length) order.forEach(function(v, i) { dataArray[i] = v; });
    }
    updateVarSelUI();   // la lista si ridisegna spesso: tiene allineato il contatore
}

// Repertorio coi gruppi: gruppi e sottogruppi sopra i loro corsi e capitoli, poi i corsi fuori dai gruppi.
// Un gruppo vuoto si vede (appena creato va riempito), tranne mentre filtri per testo.
function groupTreeHtml(grouped, courseHtml, listId, tools, order, closedDefault) {   // tools: pulsanti e gruppi vuoti (solo Repertorio); order: chiavi nell'ordine scritto
    let put = function(c) { order.push(c); return courseHtml[c]; };
    let filtering = !tools || !!($('#rep-filter').val() || '').trim();
    let courses = Object.keys(grouped), byGroup = {};
    let keyGroup = function(k) { let i = k.indexOf(GROUP_SEP); return i < 0 ? '' : k.slice(0, i); };
    courses.forEach(function(c) { (byGroup[keyGroup(c)] = byGroup[keyGroup(c)] || []).push(c); });
    // col gruppo attivo: lui, i suoi sottogruppi e i gruppi che lo contengono (la strada per arrivarci)
    let shown = groupPaths.filter(function(p) { return underGroup(p, focusGroup) || focusGroup.indexOf(p + '/') === 0; });
    function node(p) {
        let seen = {}, vs = [];   // una variante in due sottogruppi conta una volta
        courses.forEach(function(c) { if (underGroup(keyGroup(c), p)) for (let ch in grouped[c]) grouped[c][ch].forEach(function(v) { if (!seen[v.id]) { seen[v.id] = 1; vs.push(v); } }); });
        if (filtering && !vs.length) return '';
        let safe = 'grp_' + p.replace(/[^a-zA-Z0-9]/g, '_') + '_' + listId;
        let open = expandedCourses[safe];   // i gruppi partono aperti, tranne nella sidebar di Repertorio/Impara
        if (open === undefined) open = !closedDefault;
        let btn = function(fn, ico, label) { return `<button class="btn-delete" onclick="${fn}('${esc(p)}', event)" title="${label}" aria-label="${label}: ${escHtml(groupName(p))}"><i class="ico ${ico}"></i></button>`; };
        let kids = shown.filter(function(x) { return groupParent(x) === p; });
        return `<div class="group-header" role="button" tabindex="0" onclick="toggleCourse('${safe}')"><span><i class="ico i-folder"></i>${escHtml(groupName(p))}<span class="row-meta">${!tools ? vs.length : vs.length ? countMeta(vs) : tr("vuoto")}</span></span>`
            + `<span>${tools ? btn('learnGroup', 'i-play', tr("Impara il gruppo")) + btn('reviewShuffledGroup', 'i-shuffle', tr("Ripasso casuale del gruppo")) + btn('reviewNowGroup', 'i-clock', tr("Rendi ripassabili adesso le varianti del gruppo")) + btn('prepareTournamentGroup', 'i-calendar', tr("Prepara il torneo: le linee del gruppo distribuite sui giorni che mancano")) + btn('newGroup', 'i-plus', tr("Nuovo sottogruppo")) + btn('renameGroup', 'i-edit', tr("Rinomina il gruppo")) + btn('dissolveGroup', 'i-x', tr("Sciogli il gruppo")) : ''}▼</span></div>`
            + `<div id="${safe}" class="group-content" style="display: ${open ? 'block' : 'none'};">`
            + kids.map(node).join('') + (byGroup[p] || []).map(put).join('') + '</div>';
    }
    return shown.filter(function(p) { return !groupParent(p); }).map(node).join('')
         + (byGroup[''] || []).map(put).join('');
}

function groupsPost(body) {
    return $.ajax({
        url: '/api/groups', type: 'POST', contentType: 'application/json', data: JSON.stringify(body),
        success: function() { loadDueVariations(); },
        error: function(x) { showToast((x.responseJSON && x.responseJSON.error) || tr("Errore: gruppi non aggiornati."), 'error'); }
    });
}
function moveFocus(old, neu) {   // il gruppo attivo segue rinomina e scioglimento
    if (!underGroup(focusGroup, old) || !focusGroup) return;
    focusGroup = normGroup(neu + focusGroup.slice(old.length));
    lsSet('focusGroup', focusGroup);
}
function newGroup(parent, event) {
    if (event) event.stopPropagation();
    uiPrompt(parent ? (tr("Nome del sottogruppo di") + ' "' + groupName(parent) + '":')
                    : tr("Nome del gruppo. Con la barra crei anche un sottogruppo: Attivi/Siciliana."),
             '', { title: parent ? tr("Nuovo sottogruppo") : tr("Nuovo gruppo") }).then(function(name) {
        if (name == null || !normGroup(name)) return;
        groupsPost({ action: 'create', path: (parent ? parent + '/' : '') + name });
    });
}
function renameGroup(path, event) {
    event.stopPropagation();
    uiPrompt(tr("Rinomina il gruppo") + ' "' + groupName(path) + '":', groupName(path), { title: tr("Rinomina il gruppo") }).then(function(name) {
        if (name == null || !normGroup(name)) return;
        let neu = normGroup((groupParent(path) ? groupParent(path) + '/' : '') + name);
        if (neu !== path) groupsPost({ action: 'rename', old: path, new: neu }).done(function() { moveFocus(path, neu); });
    });
}
function dissolveGroup(path, event) {
    event.stopPropagation();
    uiConfirm(tr("Sciogliere il gruppo") + ' "' + groupName(path) + '"? ' + tr("Corsi, capitoli e sottogruppi salgono di un livello: nessuna variante viene eliminata."),
              { title: tr("Sciogli il gruppo"), okText: tr("Sciogli") }).then(function(ok) {
        if (ok) groupsPost({ action: 'delete', path: path }).done(function() { moveFocus(path, groupParent(path)); });
    });
}
function reviewNowGroup(path, event) { reviewNow(null, null, event, path); }
function prepareTournamentGroup(path, event) { prepareTournament(null, path, event); }

// Prepara il torneo: ogni linea imparata del corso o del gruppo almeno una volta prima della data, lo
// stesso numero al giorno; il giorno del torneo resta libero. Si puo' annullare dal toast.
function isoDay(d) { return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
function prepareTournament(course, group, event) {
    if (event && event.stopPropagation) event.stopPropagation();
    let today = new Date(studyDay().s); today.setHours(0, 0, 0, 0);
    let plus = function(n) { let d = new Date(today); d.setDate(d.getDate() + n); return isoDay(d); };
    let where = course ? dn(course) : groupName(group);
    uiPrompt(tr("Quando giochi?") + ' ' + tr("Ogni linea imparata di") + ' «' + where + '» ' + tr("viene ripassata almeno una volta prima, lo stesso numero di linee al giorno. Il giorno del torneo resta libero."),
             plus(7), { title: tr("Prepara il torneo"), inputType: 'date', min: plus(1), okText: tr("Distribuisci") }).then(function(date) {
        if (!date) return;
        $.ajax({
            url: '/api/prepare', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ course: course || null, group: group || null, date: date }),
            success: function(r) {
                let msg = !r.total ? tr("Nessuna linea imparata da distribuire.")
                    : r.total + ' ' + (r.total === 1 ? tr("linea") : tr("linee")) + ' ' + tr("in") + ' ' + r.days + ' ' + (r.days === 1 ? tr("giorno") : tr("giorni")) + ': ' + tr("circa") + ' ' + r.per_day + ' ' + tr("al giorno")
                      + (r.moved < r.total ? ' (' + (r.total - r.moved) + ' ' + tr("già in tempo") + ')' : '');
                if (r.unlearned) msg += '. ' + r.unlearned + ' ' + (r.unlearned === 1 ? tr("linea non ancora imparata resta in Impara") : tr("linee non ancora imparate restano in Impara"));
                let undo = r.moved ? { label: tr("Annulla"), fn: function() {
                    $.ajax({ url: '/api/prepare', type: 'POST', contentType: 'application/json', data: JSON.stringify({ restore: r.restore }),
                             success: function() { showToast(tr("Scadenze ripristinate."), 'success'); loadDueVariations(); } });
                } } : null;
                showToast(msg + '.', r.total ? 'success' : null, undo, 9000);
                loadDueVariations();
            },
            error: function(x) { showToast((x.responseJSON && x.responseJSON.error) || tr("Errore di comunicazione col server."), 'error'); }
        });
    });
}
// Riscrive i gruppi di un corso: in ogni gruppo di `sets` ({gruppo: [capitoli]}) ci vanno
// esattamente quei capitoli. Tutti = il corso intero (vale anche per i capitoli che arriveranno),
// nessuno = fuori dal gruppo. Gli altri gruppi del corso restano come sono.
function saveCourseGroups(course, sets) {
    let all = courseChapters(course), m = chapterGroups[course] || {};
    let keep = function(g) { return !Object.prototype.hasOwnProperty.call(sets, g); };
    let whole = (courseGroups[course] || []).filter(keep), ch = {};
    all.forEach(function(c) { ch[c] = (m[c] || []).filter(keep); });
    Object.keys(sets).forEach(function(g) {
        if (sets[g].length && sets[g].length === all.length) whole.push(g);
        else sets[g].forEach(function(c) { ch[c].push(g); });
    });
    return groupsPost({ action: 'set', course: course, groups: whole, chapters: ch });
}
// In quali gruppi sta un corso, o un solo capitolo (chap). Spunte: piu' gruppi insieme. Il corso
// resta comunque al suo posto; togliere un capitolo da un gruppo dove c'e' il corso intero lascia
// nel gruppo tutti gli altri capitoli.
function editGroups(course, chap, event) {
    event.stopPropagation();
    let all = courseChapters(course), whole = courseGroups[course] || [];
    let was = {}, checks = groupPaths.map(function(p) {
        let inside = chaptersIn(course, p);
        was[p] = chap ? inside.indexOf(chap) >= 0 : inside.length > 0;
        let note = chap ? (whole.indexOf(p) >= 0 ? ' · ' + tr("con tutto il corso") : '')
                        : (inside.length && inside.length < all.length ? ' · ' + inside.length + ' ' + tr("di") + ' ' + all.length + ' ' + tr("capitoli") : '');
        return [p, groupLabel(p) + note, was[p], false];
    });
    let msg = chap ? '"' + dn(chap) + '" · ' + dn(course) + '\n' + tr("Il capitolo resta anche nel suo corso.")
                   : '"' + dn(course) + '"';
    uiModal({ kind: 'prompt', title: chap ? tr("Gruppi del capitolo") : tr("Gruppi del corso"), message: msg, checks: checks,
              placeholder: tr("Nuovo gruppo (facoltativo), es. Attivi/Siciliana") }).then(function(r) {
        if (!r) return;
        let now = {}, sets = {};
        r.checked.forEach(function(p) { now[p] = true; });
        let nuovo = normGroup(r.text);
        if (nuovo) now[nuovo] = true;
        Object.keys(was).concat(nuovo ? [nuovo] : []).forEach(function(p) {
            if (!!was[p] === !!now[p]) return;   // non toccato: un corso a meta' resta a meta'
            let inside = chaptersIn(course, p);
            sets[p] = chap ? (now[p] ? inside.concat([chap]) : inside.filter(function(c) { return c !== chap; }))
                           : (now[p] ? all : []);
        });
        if (Object.keys(sets).length) saveCourseGroups(course, sets);
    });
}
// Dal corso dentro un gruppo: quali dei suoi capitoli ci stanno (es. 80 qui e 20 in un altro gruppo)
function editGroupChapters(course, g, event) {
    event.stopPropagation();
    let inside = chaptersIn(course, g);
    uiModal({ kind: 'confirm', title: tr("Capitoli in questo gruppo"), okText: tr("Salva"), checkAll: true,
              message: '"' + dn(course) + '" · ' + groupLabel(g) + '\n' + tr("Spunta i capitoli che fanno parte del gruppo: il corso resta comunque al suo posto."),
              checks: courseChapters(course).map(function(ch) { return [ch, dn(ch), inside.indexOf(ch) >= 0, false]; }) }).then(function(r) {
        if (!r) return;
        let sets = {};
        sets[g] = r.checked;
        saveCourseGroups(course, sets);
    });
}

// Menu del gruppo attivo in alto: compare solo quando esiste almeno un gruppo
function renderFocusSel() {
    let sel = document.getElementById('focus-sel');
    sel.innerHTML = ('<option value="">' + escHtml(tr("Tutti i corsi")) + '</option>')
        + groupPaths.map(function(p) { return '<option value="' + escHtml(p) + '">' + escHtml(groupLabel(p)) + '</option>'; }).join('');
    sel.value = focusGroup;
    sel.hidden = !groupPaths.length || currentArea !== 'corsi';
    sel.classList.toggle('on', !!focusGroup);
}
function setFocus(g) {
    focusGroup = g;
    lsSet('focusGroup', g);
    applyFocus();
    _sidebarKind = null;   // la sidebar di sessione va ricostruita sul nuovo gruppo
    let nav = $('#topnav .navlink.active').data('nav');
    if (nav && nav !== 'repertorio') navTo(nav);   // la sezione aperta riparte sul gruppo scelto
}
function applyFocus() {
    if (groupPaths.indexOf(focusGroup) < 0) focusGroup = '';   // gruppo sciolto o rinominato altrove
    // learn/review ricalcolati dallo stato attuale (come fa /api/due), cosi' valgono anche dopo i ripassi
    let rep = _allRep.filter(inFocus);
    cachedLists = { learn: rep.filter(function(v) { return !isLearned(v); }),
                    review: reviewQueue(rep.filter(function(v) { return srsState(v).cls === 'srs-due'; })), repertoire: rep };
    $('#rep-count').text(rep.length);
    renderFocusSel();
    renderRepertoire();
    populateSearchCourses(rep);
    highlightActiveVar();
    updateDueBadge();
}

function populateSearchCourses(repertoire) {
    let courses = [...new Set(repertoire.map(v => v.course || 'Varie'))].sort();
    let opts = courses.map(c => `<option value="${escHtml(c)}">${escHtml(dn(c))}</option>`).join('');   // escaping (nomi da PGN/utente)
    let sel = $('#search-course'), cur = sel.val();
    sel.html(('<option value="">' + tr("Tutti i corsi") + '</option>') + opts); sel.val(cur);
    let ex = $('#export-course'), curE = ex.val();
    ex.html(('<option value="">' + (focusGroup ? tr("Tutto il gruppo") : tr("Tutto il repertorio")) + '</option>') + opts); ex.val(curE);
    populateExportChapters();
}

// Repertorio filtrabile live (titolo/corso/capitolo). globalVariantsMap resta comunque completo.
let _repDirty = false;   // dopo un ripasso la lista si ridisegna solo quando torni a guardarla
function renderRepertoire() {
    _repDirty = false;
    let all = cachedLists.repertoire || [];
    let q = ($('#rep-filter').val() || '').trim().toLowerCase();
    let list = q ? all.filter(function(v) {
        return ((v.title || '') + ' ' + (v.course || '') + ' ' + (v.chapter || '') + ' ' + varGroups(v).join(' ')).toLowerCase().indexOf(q) !== -1;
    }) : all;
    renderList(list, 'repertoire-list', 'read');
    let meta = $('#rep-filter-meta');
    if (q) {
        meta.text(list.length + (' ' + tr("di") + ' ') + all.length + (' ' + tr("varianti"))).show();
        $('#repertoire-wrapper').show();   // i match sono gia' aperti (renderList col filtro)
    } else { meta.hide(); }
}

// Capitoli del corso selezionato nel pannello export (dipende dal corso scelto)
function populateExportChapters() {
    let c = $('#export-course').val() || '';
    let rep = cachedLists.repertoire || [];
    let chs = [...new Set(rep.filter(function(v) { return !c || (v.course || 'Varie') === c; })
                             .map(function(v) { return v.chapter || 'Generale'; }))].sort();
    let sel = $('#export-chapter'), cur = sel.val();
    sel.html(('<option value="">' + tr("Tutti i capitoli") + '</option>') + chs.map(function(x) { return '<option value="' + escHtml(x) + '">' + escHtml(dn(x)) + '</option>'; }).join(''));
    if (chs.indexOf(cur) >= 0) sel.val(cur); else sel.val('');
    // Lista a spunta per la fusione: si escludono i capitoli non teorici (partite d'esempio,
    // introduzioni) senza doverli esportare a parte.
    $('#export-chapters-list').html(chs.length
        ? chs.map(function(x) { return '<label class="exp-ch"><input type="checkbox" class="exp-ch-cb" value="' + escHtml(x) + '" checked> ' + escHtml(dn(x)) + '</label>'; }).join('')
        : ('<span class="empty-msg">' + tr("Nessun capitolo.") + '</span>'));
}
// La lista a spunta serve solo quando si fondono i capitoli; in quel caso il select singolo
// e' ridondante.
function toggleExportChapters() {
    let on = $('#export-onechapter').is(':checked');
    if (on) $('#export-merge').prop('checked', true);
    $('#export-chapters-box').toggle(on);
    $('#export-chapter').prop('disabled', on);
}
function setAllExportChapters(on) { $('.exp-ch-cb').prop('checked', on); }

// Selezione di varianti sparse (anche di corsi diversi) da esportare insieme: le spunte
// stanno nella lista, le opzioni di compressione restano quelle del pannello. Serve di rado,
// quindi le spunte restano nascoste finche' non attivi la modalita' dal pannello Esporta.
let selectedIds = new Set(), selMode = false;
function toggleSelMode(on) {
    selMode = !!on;
    $('#repertoire-list').toggleClass('sel-mode', selMode);
    if (!selMode) selectedIds.clear();
    $('.var-sel').prop('checked', false);
    updateVarSelUI();
}
function toggleVarSel(id, on) {
    if (on) selectedIds.add(id); else selectedIds.delete(id);
    $('.var-container[data-var-id="' + id + '"] .var-sel').prop('checked', on);   // la stessa linea puo' stare in piu' gruppi
    updateVarSelUI();
}
function clearVarSel() {
    selectedIds.clear();
    $('.var-sel').prop('checked', false);
    updateVarSelUI();
}
function updateVarSelUI() {
    $('#export-sel-n').text(selectedIds.size);
    $('#export-sel-box').toggle(selMode);
}
// Export PGN: download diretto via Content-Disposition. opts.ids -> singola/e variante/i;
// altrimenti usa corso+capitolo del pannello. opts.strip forza "solo mosse" (default: checkbox).
function exportPGN(opts) {
    opts = opts || {};
    let params = [];
    let one = (opts.one != null) ? opts.one : $('#export-onechapter').is(':checked');
    // Varianti spuntate a mano: hanno la precedenza su corso/capitolo, le opzioni no.
    if (!opts.ids && selMode && selectedIds.size) {
        opts = Object.assign({}, opts, { ids: Array.from(selectedIds).join(',') });
    }
    if (opts.ids) params.push('ids=' + encodeURIComponent(opts.ids));
    else {
        let c = $('#export-course').val() || '';
        if (c) params.push('course=' + encodeURIComponent(c));
        else if (focusGroup) params.push('group=' + encodeURIComponent(focusGroup));   // "Tutto il gruppo"
        if (one) {
            // Fusione capitoli: si esporta solo quello che hai spuntato (piu' capitoli ->
            // parametro chapter ripetuto, cosi' le virgole nei nomi non rompono nulla).
            let cbs = $('.exp-ch-cb'), picked = cbs.filter(':checked').map(function() { return this.value; }).get();
            if (!picked.length) { showToast(tr("Seleziona almeno un capitolo da includere."), 'error'); return; }
            if (picked.length < cbs.length) picked.forEach(function(x) { params.push('chapter=' + encodeURIComponent(x)); });
        } else {
            let ch = $('#export-chapter').val() || '';
            if (ch) params.push('chapter=' + encodeURIComponent(ch));
        }
    }
    let strip = (opts.strip != null) ? opts.strip : $('#export-strip').is(':checked');
    if (strip) params.push('strip=1');
    let merge = one || ((opts.merge != null) ? opts.merge : $('#export-merge').is(':checked'));
    if (merge) params.push('merge=1');
    if (one) params.push('onechapter=1');
    let url = '/api/export' + (params.length ? '?' + params.join('&') : '');
    let a = document.createElement('a');
    a.href = url; a.download = '';
    document.body.appendChild(a); a.click(); a.remove();
    let quante = opts.ids ? (opts.ids.split(',').length + (opts.ids.indexOf(',') < 0 ? (' ' + tr("variante")) : (' ' + tr("varianti"))) + ' · ') : '';
    showToast(quante + (one ? (tr("PGN in 1 capitolo") + '…') : (merge ? (tr("PGN ad albero") + '…') : (strip ? (tr("PGN solo mosse") + '…') : (tr("Esportazione PGN avviata") + '…')))), 'success');
}

function loadDueVariations() {
    $.get('/api/due', function(data) {
        // globalVariantsMap sempre COMPLETO (indipendente dal filtro repertorio attivo). L'elenco
        // arriva senza mosse: quelle gia' scaricate si tengono.
        let prev = globalVariantsMap;
        globalVariantsMap = {};
        data.repertoire.forEach(function(v) { let o = prev[v.id]; if (o && o.moves) v.moves = o.moves; globalVariantsMap[v.id] = v; });
        _allRep = data.repertoire;
        _chMap = null;
        groupPaths = data.groups.paths.slice().sort(cmpGroup);
        courseGroups = data.groups.courses;
        chapterGroups = data.groups.chapters || {};
        // La sessione-corso lavora su uno snapshot: riallinealo ai dati freschi, altrimenti
        // le varianti appena imparate restano "•" invece di "✓" (e le eliminate restano).
        if (sessionList) sessionList = sessionList.map(function(v) { return globalVariantsMap[v.id]; }).filter(Boolean);
        applyFocus();   // liste del gruppo attivo + repertorio, ricerca, badge

        // Empty state / onboarding nella vista Repertorio
        let isEmpty = data.repertoire.length === 0;
        $('#empty-state').css('display', isEmpty ? 'block' : 'none');
        $('#repertoire-lists').css('display', isEmpty ? 'none' : '');

        // Rinfresca la sidebar di sessione se attiva (force: i dati possono essere cambiati)
        if (sessionKind && $('#train-sidebar').is(':visible')) renderSessionSidebar(sessionKind, true);
    });
}
// Badge "N oggi" (ripassi dovuti) sulla barra nav
function updateDueBadge() { let due = (cachedLists.review || []).length; $('#due-badge').html(due + ('<span class="due-lab"> ' + tr("oggi") + '</span>')).attr('title', due + (' ' + tr("da ripassare oggi"))).toggleClass('zero', due === 0); }

// Dopo un ripasso si aggiorna la sola variante (il server rimanda srs e statistiche): prima si
// riscaricava l'intero repertorio a ogni variante finita.
function onReviewed(v, r) {
    [v, globalVariantsMap[v.id]].forEach(function(o) { if (o) { o.srs = r.srs; o.stats = r.stats; } });
    let o = globalVariantsMap[v.id] || v, due = srsState(o).cls === 'srs-due';
    cachedLists.learn = (cachedLists.learn || []).filter(function(x) { return x.id !== o.id; });
    if (!due) cachedLists.review = (cachedLists.review || []).filter(function(x) { return x.id !== o.id; });
    updateDueBadge();
    _repDirty = true;
    let row = '#session-list .var-container[data-var-id="' + o.id + '"]';
    $(row + ' .flair').attr('class', 'flair done').text('✓');
    if (sessionKind === 'review' && !due) {
        $(row).remove();
        $('#session-title').text((tr("Da ripassare") + ' · ') + cachedLists.review.length);
    } else if (sessionKind === 'course' && sessionReview && !due) {   // ripasso casuale: come Ripassa
        sessionList = (sessionList || []).filter(function(x) { return x.id !== o.id; });
        $(row).remove();
        $('#session-title').text(sessionTitle + ' · ' + sessionList.length);
    }
}

// --- GESTIONE CAPITOLI ---
function renameChapter(course, chap, event) {
    event.stopPropagation();
    uiPrompt(`${tr("Rinomina capitolo")} "${chap}":`, chap, { title: tr("Rinomina capitolo") }).then(function(nuovo) {
        if (nuovo == null) return; nuovo = nuovo.trim();
        if (!nuovo || nuovo === chap) return;
        $.ajax({
            url: '/api/rename_chapter', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ course: course, old: chap, new: nuovo }),
            success: function() { loadDueVariations(); }
        });
    });
}

function editVarChapter(id, event) {
    event.stopPropagation();
    let v = globalVariantsMap[id];
    let cur = v ? (v.chapter || 'Generale') : 'Generale';
    uiPrompt((tr("Sposta la variante nel capitolo") + ':'), cur, { title: tr("Sposta in capitolo") }).then(function(nuovo) {
        if (nuovo == null) return; nuovo = nuovo.trim();
        if (!nuovo || nuovo === cur) return;
        $.ajax({
            url: '/api/set_chapter', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ id: id, chapter: nuovo }),
            success: function() { loadDueVariations(); }
        });
    });
}

function editVarCourse(id, event) {
    event.stopPropagation();
    let v = globalVariantsMap[id];
    let cur = v ? (v.course || 'Varie') : 'Varie';
    uiPrompt((tr("Sposta la variante nel corso") + ':'), cur, { title: tr("Sposta in corso") }).then(function(nuovo) {
        if (nuovo == null) return; nuovo = nuovo.trim();
        if (!nuovo || nuovo === cur) return;
        $.ajax({
            url: '/api/set_course', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ id: id, course: nuovo }),
            success: function() { loadDueVariations(); }
        });
    });
}

function renameCourse(course, event) {
    event.stopPropagation();
    uiPrompt(`${tr("Rinomina corso")} "${course}":`, course, { title: tr("Rinomina corso") }).then(function(nuovo) {
        if (nuovo == null) return; nuovo = nuovo.trim();
        if (!nuovo || nuovo === course) return;
        $.ajax({
            url: '/api/rename_course', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ old: course, new: nuovo }),
            success: function() { loadDueVariations(); }
        });
    });
}

function mergeChapter(course, chap, event) {
    event.stopPropagation();
    uiPrompt(`${tr("Unisci il capitolo")} "${chap}" ${tr("in quale altro capitolo?")}\n${tr("Le sue varianti verranno spostate là.")}`, '', { title: tr("Unisci capitolo") }).then(function(dst) {
        if (dst == null) return; dst = dst.trim();
        if (!dst || dst === chap) return;
        $.ajax({
            url: '/api/merge_chapter', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({ course: course, from: chap, to: dst }),
            success: function() { loadDueVariations(); }
        });
    });
}

// --- STATISTICHE & SCADENZE ---
function accClass(acc, reviews) { if (!reviews) return ''; return acc >= 85 ? 'good' : (acc >= 60 ? 'mid' : 'bad'); }

function openStats() {
    setNavActive('stats');
    $.get('/api/stats', { group: focusGroup }, function(s) { renderStats(s); showView('stats'); loadWeak(); });
}

function renderStats(s) {
    let kpis = [
        [tr("Totale varianti"), s.total], [tr("Da imparare"), s.learn], [tr("Da ripassare oggi"), s.due_today],
        [tr("Ripassi totali"), s.reviews_total], [tr("Precisione"), s.accuracy + '%'], [tr("Errori totali"), s.lapses_total]
    ];
    // Serie: giorni consecutivi con almeno un ripasso (corsi o finali)
    let streakHtml = s.streak ? `<div class="stats-streak"><b>${s.streak}</b> ${s.streak === 1 ? tr("giorno") : tr("giorni di fila")} ${tr("di studio")}${s.studied_today ? '' : (' · ' + tr("ripassa qualcosa oggi per non interrompere la serie"))}</div>` : '';
    let kpiHtml = kpis.map(k => `<div class="kpi"><div class="kpi-val">${k[1]}</div><div class="kpi-lab">${k[0]}</div></div>`).join('');

    let today = new Date(studyDay().s); today.setHours(0, 0, 0, 0);   // dopo mezzanotte e' ancora "ieri" fino alle 4
    let days = [], max = 1;
    for (let i = 0; i < 30; i++) {
        let d = new Date(today.getTime() + i * 86400000);
        let key = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
        let cnt = (i === 0 ? s.due_today : 0) + (s.upcoming[key] || 0);
        max = Math.max(max, cnt);
        days.push({ d: d, cnt: cnt, i: i });
    }
    let barsHtml = days.map(o => {
        let h = o.cnt ? Math.round(6 + 96 * o.cnt / max) : 2;
        // 30 colonne: etichetta solo su oggi e sui lunedi'
        let lab = o.i === 0 ? tr("Oggi") : (o.d.getDay() === 1 ? o.d.getDate() + '/' + (o.d.getMonth() + 1) : '');
        let tip = `${o.d.toLocaleDateString(I18N_LOCALE, {weekday:'long', day:'numeric', month:'long'})}: ${o.cnt} ${o.cnt === 1 ? tr("ripasso") : tr("ripassi")}`;
        return `<div class="bar-col" role="img" tabindex="0" aria-label="${tip}" title="${tip}"><div class="bar-val">${o.cnt || ''}</div><div class="bar" style="height:${h}px"></div><div class="bar-lab">${lab}</div></div>`;
    }).join('');

    let hardestHtml = s.hardest.length
        ? s.hardest.map(h => {   // errori sugli ultimi ripassi (non totali): le linee vecchie non vincono per anzianità
            let tip = `${h.errors} ${tr("errori negli ultimi")} ${h.reviews} ${tr("ripassi")}`;
            return `<div class="hard-row" role="button" tabindex="0" onclick="openSearchHit('${escHtml(h.id)}', 0)" title="${escHtml(tip)}"><span>${escHtml(h.title)} <span class="exp-end-course">· ${escHtml(dn(h.course || ''))}</span></span><span class="hard-err">${h.rate}% · ${h.errors}/${h.reviews}</span></div>`;
        }).join('')
        : ('<div class="empty-msg">' + tr("Nessun errore registrato.") + '</div>');

    // Tasso di richiamo (retention) — ultimi 14 giorni
    let ret = s.retention || { overall: 0, series: [] };
    let retBars = (ret.series || []).map(o => {
        let cls = o.rate == null ? 'b-none' : (o.rate >= 85 ? 'b-good' : (o.rate >= 60 ? 'b-mid' : 'b-bad'));
        let h = o.rate == null ? 2 : Math.round(6 + 96 * o.rate / 100);
        let dd = new Date(o.date + 'T00:00:00');
        let lab = dd.getDate() + '/' + (dd.getMonth() + 1);
        let tip = o.reviews
            ? `${dd.toLocaleDateString(I18N_LOCALE, {weekday:'long', day:'numeric', month:'long'})}: ${o.rate}% (${o.recalled}/${o.reviews})`
            : `${dd.toLocaleDateString(I18N_LOCALE, {day:'numeric', month:'long'})}: ${tr("nessun ripasso")}`;
        return `<div class="bar-col" role="img" tabindex="0" aria-label="${tip}" title="${tip}"><div class="bar-val">${o.rate == null ? '' : o.rate}</div><div class="rbar ${cls}" style="height:${h}px"></div><div class="bar-lab">${lab}</div></div>`;
    }).join('');

    // Accuratezza per corso
    let courseRows = (s.by_course || []).map(c => {
        let ac = accClass(c.accuracy, c.reviews);
        return `<div class="stat-row"><span class="s-name">${escHtml(dn(c.course))}</span><span class="s-meta">${c.total} ${tr("var")} · ${c.due} ${tr("oggi")} · ${c.learn} ${tr("nuove")}</span><span class="s-acc ${ac}">${c.reviews ? c.accuracy + '%' : '—'}</span></div>`;
    }).join('') || '<div class="empty-msg">—</div>';

    // Accuratezza per colore
    let colorLabel = { white: tr("Bianco"), black: tr("Nero") };
    let colorRows = (s.by_color || []).map(c => {
        let ac = accClass(c.accuracy, c.reviews);
        return `<div class="stat-row"><span class="s-name">${colorLabel[c.color] || c.color}</span><span class="s-meta">${c.total} ${tr("var")} · ${c.lapses} ${tr("err")}</span><span class="s-acc ${ac}">${c.reviews ? c.accuracy + '%' : '—'}</span></div>`;
    }).join('') || '<div class="empty-msg">—</div>';

    $('#stats-body').html(`
            ${streakHtml}
            <div class="kpi-grid">${kpiHtml}</div>
            <h3 class="stats-h">${tr("Tasso di richiamo")} · ${tr("ultimi 14 giorni")} (${ret.overall}%)</h3>
            <div class="bar-chart retention" role="group" aria-label="${tr("Tasso di richiamo, ultimi 14 giorni")}">${retBars}</div>
            <h3 class="stats-h">${tr("Accuratezza per corso")}</h3>
            <div class="stat-list">${courseRows}</div>
            <h3 class="stats-h">${tr("Accuratezza per colore")}</h3>
            <div class="stat-list">${colorRows}</div>
            <h3 class="stats-h">${tr("Calendario di studio")}</h3>
            ${studyCalendarHtml(s)}
            <h3 class="stats-h">${tr("Ripassi in arrivo (30 giorni)")}</h3>
            <div class="bar-chart dense" role="group" aria-label="${tr("Ripassi in arrivo, prossimi 30 giorni")}">${barsHtml}</div>
            ${upcomingNote(days)}
            <h3 class="stats-h">${tr("Varianti più difficili")} · ${tr("ultimi 10 ripassi")}</h3>
            <div class="hard-list">${hardestHtml}</div>
            <h3 class="stats-h stats-h-act"><span>${tr("Posizioni dove sbagli di più")}</span><button class="btn" id="btn-weak-drill" onclick="drillWeak()" hidden>${tr("Allenati su queste")}</button></h3>
            <p class="panel-hint mt-0">${tr("Errori sommati per posizione: una mossa sbagliata in più linee pesa di più. Contano i ripassi e gli allenamenti su posizioni.")}</p>
            <div class="weak-list" id="weak-list"></div>
        `);
}

// Calendario di studio: una casella per giorno (settimane in colonna, dal lunedi'), un solo colore con
// l'intensita' che sale coi ripassi fatti. I giorni dopo oggi restano vuoti.
function studyCalendarHtml(s) {
    let act = s.activity || {}, weeks = s.activity_weeks || 26;
    let end = new Date((s.study_day || isoDay(new Date())) + 'T00:00:00');
    let start = new Date(end); start.setDate(start.getDate() - ((end.getDay() + 6) % 7) - (weeks - 1) * 7);   // lunedi'
    let max = 0, total = 0, studied = 0;
    Object.keys(act).forEach(function(k) { max = Math.max(max, act[k]); total += act[k]; studied++; });
    let cols = [], months = [];
    for (let w = 0; w < weeks; w++) {
        let cells = '';
        for (let d = 0; d < 7; d++) {
            let day = new Date(start); day.setDate(start.getDate() + w * 7 + d);
            if (day > end) { cells += '<i class="cal-cell cal-future"></i>'; continue; }
            if (day.getDate() === 1) months.push([w, day.toLocaleDateString(I18N_LOCALE, { month: 'short' })]);
            let n = act[isoDay(day)] || 0, lv = n ? Math.min(4, Math.ceil(4 * n / max)) : 0;
            let tip = day.toLocaleDateString(I18N_LOCALE, { weekday: 'long', day: 'numeric', month: 'long' }) + ': ' + (n ? n + ' ' + (n === 1 ? tr("ripasso") : tr("ripassi")) : tr("nessun ripasso"));
            cells += `<i class="cal-cell cal-l${lv}" title="${tip}"></i>`;
        }
        cols.push('<div class="cal-week">' + cells + '</div>');
    }
    let monthRow = months.map(function(m) { return `<span style="grid-column:${m[0] + 1}">${escHtml(m[1])}</span>`; }).join('');
    let legend = [0, 1, 2, 3, 4].map(function(l) { return '<i class="cal-cell cal-l' + l + '"></i>'; }).join('');
    return `<div class="cal-wrap" role="img" aria-label="${tr("Calendario di studio")}: ${studied} ${tr("giorni di studio")}">
            <div class="cal-months" style="grid-template-columns:repeat(${weeks}, 13px)">${monthRow}</div>
            <div class="cal-grid">${cols.join('')}</div></div>
        <div class="cal-foot"><span>${studied} ${studied === 1 ? tr("giorno di studio") : tr("giorni di studio")} · ${total} ${total === 1 ? tr("ripasso") : tr("ripassi")} ${tr("in")} ${weeks} ${tr("settimane")}</span>
            <span class="cal-legend">${tr("meno")} ${legend} ${tr("più")}</span></div>`;
}
// Sotto il grafico dei ripassi in arrivo: il giorno piu' carico, per vedere la valanga prima che arrivi
function upcomingNote(days) {
    let top = days.reduce(function(a, o) { return o.cnt > a.cnt ? o : a; }, { cnt: 0 });
    let total = days.reduce(function(a, o) { return a + o.cnt; }, 0);
    if (!total) return '';
    let when = top.i === 0 ? tr("oggi") : top.d.toLocaleDateString(I18N_LOCALE, { weekday: 'long', day: 'numeric', month: 'long' });
    return `<p class="panel-hint mt-0">${total} ${tr("ripassi nei prossimi 30 giorni, in media")} ${(Math.round(10 * total / 30) / 10).toLocaleString(I18N_LOCALE)} ${tr("al giorno")}. ${tr("Il giorno più carico")}: ${when} (${top.cnt}).</p>`;
}

// --- CERCA POSIZIONE ---
function useBoardFen() { $('#search-fen').val(game.fen()); }

function searchPosition() {
    let fen = $('#search-fen').val().trim();
    if (!fen) { showToast(tr("Inserisci un FEN o usa la posizione della scacchiera."), 'error'); return; }
    $.ajax({
        url: '/api/search_position', type: 'POST', contentType: 'application/json',
        data: JSON.stringify({ fen: fen, course: $('#search-course').val() || null, group: focusGroup || null }),
        success: function(res) { renderSearchResults(res.matches); }
    });
}

function renderSearchResults(matches) {
    if (!matches || !matches.length) { $('#search-results').html(('<div class="empty-msg">' + tr("Posizione non coperta nel repertorio.") + '</div>')); return; }
    let html = matches.map(m => `<div class="search-hit" role="button" tabindex="0" onclick="openSearchHit('${m.id}', ${m.moveIndex})">
            <div class="search-hit-title">${escHtml(m.title)}</div>
            <div class="search-hit-sub">${escHtml(dn(m.course || ''))}${m.chapter ? ' › ' + escHtml(dn(m.chapter)) : ''} — ${tr("mossa")} ${m.moveIndex}</div>
        </div>`).join('');
    $('#search-results').html(`<div class="search-count">${matches.length} ${tr("variante/i coprono la posizione")}:</div>` + html);
}

function openSearchHit(id, moveIndex) {
    if (!globalVariantsMap[id]) { showToast(tr("Variante non disponibile."), 'error'); return; }
    startReadMode(id, 'repertoire', moveIndex);
}

const UPLOAD_MAX_MB = 8;   // come MAX_CONTENT_LENGTH in app.py
function populateImportCourses() {
    let courses = Array.from(new Set((cachedLists.repertoire || []).map(function(v) { return v.course || 'Varie'; }))).sort();
    let sel = $('#pgn-course'), cur = sel.val();
    sel.html('<option value="">' + tr("Corso nuovo (nome del file)") + '</option>'
        + courses.map(function(c) { return '<option value="' + escHtml(c) + '">' + escHtml(tr("Aggiorna") + ': ' + dn(c)) + '</option>'; }).join(''));
    if (courses.indexOf(cur) >= 0) sel.val(cur);
}
function importPGNFile() {
    let fileInput = document.getElementById('pgn-file');
    let perspectiveInput = document.getElementById('pgn-perspective');
    if (fileInput.files.length === 0) { showToast(tr("Seleziona un file PGN."), 'error'); return; }
    let file = fileInput.files[0];
    if (file.size > UPLOAD_MAX_MB * 1024 * 1024) { showToast(tr("File troppo grande: il limite è %d MB.").replace('%d', UPLOAD_MAX_MB), 'error'); return; }
    let target = $('#pgn-course').val() || '';
    let reader = new FileReader();
    reader.onload = function(e) {
        let body = { pgn: e.target.result, course: target || file.name.replace(/\.[^/.]+$/, ""), perspective: perspectiveInput.value, tree: $('#pgn-tree').is(':checked') };
        if (target) { importUpdate(body, function() { fileInput.value = ""; }); return; }
        $.ajax({
            url: '/api/import', type: 'POST', contentType: 'application/json',
            data: JSON.stringify(body),
            success: function(res) { let msg = `${res.imported} ${tr("varianti importate")}` + (res.skipped ? ` · ${res.skipped} ${tr("linee saltate (mosse illegali)")}` : '') + (res.already ? ` · ${res.already} ${tr("già presenti in questo corso")}` : ''); showToast(msg, 'success');
                importElsewhereToast(res);
                if (focusGroup) showToast(tr("I corsi nuovi sono fuori dai gruppi: li vedi con «Tutti i corsi» in alto."));   // filtrati dal gruppo attivo: sembrerebbero spariti
                fileInput.value = ""; loadDueVariations(); }
        });
    };
    reader.readAsText(file);
}
// linee identiche gia' in un altro corso: restano li' (una sola scheda), qui mancano
function importElsewhereToast(res) {
    let other = res.elsewhere || [], nOther = other.reduce(function(a, x) { return a + x.count; }, 0);
    if (nOther) showToast(`${nOther} ${tr("linee erano già in altri corsi e restano lì")}: ` + other.map(function(x) { return `${dn(x.course)} (${x.count})`; }).join(', '), '', null, 9000);
}
// Aggiorna un corso con una versione nuova del PGN: prima l'anteprima delle differenze, poi la conferma.
// Le linee uguali tengono ripassi e statistiche; quelle tolte vanno nel cestino.
function importUpdate(body, done) {
    let post = function(extra, ok) {
        $.ajax({ url: '/api/import', type: 'POST', contentType: 'application/json',
                 data: JSON.stringify(Object.assign({}, body, { update: true }, extra)), success: ok });
    };
    post({ dry_run: true }, function(p) {
        if (!p.imported && !p.removed && !p.annotated) {
            showToast(tr("Il corso è già aggiornato: nessuna differenza."), 'success'); importElsewhereToast(p); done(); return;
        }
        let lines = [
            `${tr("Linee nuove")}: ${p.imported}`,
            `${tr("Linee tolte (vanno nel cestino)")}: ${p.removed}`,
            `${tr("Linee uguali (tengono i ripassi)")}: ${p.already}` + (p.annotated ? ` · ${p.annotated} ${tr("con commenti aggiornati")}` : '')
        ];
        if (p.removed_titles && p.removed_titles.length) lines.push('', tr("Tolte") + ': ' + p.removed_titles.join(', ') + (p.removed > p.removed_titles.length ? '…' : ''));
        uiConfirm(lines.join('\n'), { title: `${tr("Aggiorna il corso")} ${(p.courses || []).map(dn).join(', ')}`, okText: tr("Aggiorna") }).then(function(ok) {
            if (!ok) return;
            post({}, function(res) {
                let msg = `${tr("Corso aggiornato")}: +${res.imported} · −${res.removed}` + (res.annotated ? ` · ${res.annotated} ${tr("con commenti aggiornati")}` : '');
                showToast(msg, 'success', res.trash ? { label: tr("Ripristina"), fn: function() { restoreTrash(res.trash); } } : null);
                importElsewhereToast(res);
                done(); loadDueVariations();
            });
        });
    });
}

function deleteVariation(id, event) {
    event.stopPropagation();
    uiConfirm(tr("Eliminare questa variante? Resta nel cestino per 30 giorni."), { danger: true, okText: tr("Elimina") }).then(function(ok) {
        if (!ok) return;
        $.ajax({
            url: '/api/delete', type: 'POST', contentType: 'application/json', data: JSON.stringify({id: id}),
            success: function(res) {
                if (res.success) {
                    loadDueVariations();
                    showToast(tr("Variante nel cestino"), 'success', { label: tr("Ripristina"), fn: function() { restoreTrash(res.trash); } });
                    if (currentVariation && currentVariation.id === id) {
                        currentVariation = null; resetTrainBoard(); $('#title').text(tr("Seleziona una variante"));
                        $('#status').text(""); $('#annotation-box').hide(); $('#read-controls, #read-note').hide(); $('#move-progress').empty();
                    }
                }
            }
        });
    });
}

function deleteCourse(course, event) {
    event.stopPropagation();
    uiConfirm(`${tr("Eliminare TUTTO il corso")} "${course}"? ${tr("Resta nel cestino per 30 giorni.")}`,
              { danger: true, okText: tr("Elimina corso"), requireText: 'delete' }).then(function(ok) {
        if (!ok) return;
        $.ajax({
            url: '/api/delete_course', type: 'POST', contentType: 'application/json',
            data: JSON.stringify({course: course}),
            success: function(res) {
                if (res.success) {
                    loadDueVariations();
                    if (res.trash) showToast(`${tr("Corso nel cestino")}: ${dn(course)}`, 'success', { label: tr("Ripristina"), fn: function() { restoreTrash(res.trash); } });
                    if (currentVariation && (currentVariation.course || 'Varie') === course) {
                        currentVariation = null; resetTrainBoard(); $('#title').text(tr("Seleziona una variante"));
                        $('#status').text(""); $('#annotation-box').hide(); $('#read-controls, #read-note').hide();
                    }
                }
            }
        });
    });
}

// ===== Cestino: corsi e varianti eliminati restano 30 giorni (trash.json) =====
function restoreTrash(tid, after) {
    $.ajax({
        url: '/api/trash/restore', type: 'POST', contentType: 'application/json', data: JSON.stringify({id: tid}),
        success: function(res) {
            if (!res.success) return;
            let msg = `${res.restored} ${tr("varianti ripristinate")}` + (res.existing ? ` · ${res.existing} ${tr("c'erano già")}` : '');
            showToast(msg, 'success'); loadDueVariations(); if (after) after();
        }
    });
}
function trashPost(body) {
    $.ajax({ url: '/api/trash/delete', type: 'POST', contentType: 'application/json', data: JSON.stringify(body), success: function() { showTrash(); } });
}
function showTrash() {
    $.get('/api/trash', function(r) {
        let items = r.items || [];
        let rows = items.length ? items.map(function(x) {
            let when = new Date(x.deleted_at).toLocaleString(I18N_LOCALE, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
            let what = x.kind === 'course' ? `${tr("Corso")} · ${x.count} ${tr("varianti")}`
                : x.kind === 'update' ? `${tr("Tolte dall'aggiornamento")} · ${x.count} ${tr("varianti")}` : `${tr("Variante")} · ${dn(x.course)}`;
            return `<div class="trash-row"><div class="trash-main"><div class="trash-title">${escHtml(x.kind === 'course' ? dn(x.label) : x.label)}</div>
                    <div class="trash-sub">${escHtml(what)} · ${escHtml(when)}</div></div>
                    <button type="button" class="btn-delete trash-restore" data-id="${escHtml(x.id)}">${tr("Ripristina")}</button>
                    <button type="button" class="btn-delete trash-del" data-id="${escHtml(x.id)}" title="${tr("Elimina per sempre")}" aria-label="${tr("Elimina per sempre")}"><i class="ico i-trash"></i></button></div>`;
        }).join('') : `<div class="empty-msg">${tr("Il cestino è vuoto.")}</div>`;
        let buttons = [{ label: tr("Chiudi"), cls: 'btn-read' }];
        if (items.length) buttons.unshift({ label: tr("Svuota il cestino"), cls: 'btn-read', fn: function() {
            uiConfirm(tr("Eliminare per sempre tutto il cestino?"), { danger: true, okText: tr("Svuota il cestino") }).then(function(ok) { if (ok) trashPost({ all: true }); });
        } });
        uiHtmlModal(tr("Cestino"), `<p class="panel-hint">${tr("Corsi e varianti eliminati restano qui 30 giorni, con cadenza e statistiche.")}</p><div class="trash-list">${rows}</div>`, buttons);
    });
}
$(document).on('click', '.trash-restore', function() { restoreTrash($(this).data('id'), showTrash); });
$(document).on('click', '.trash-del', function() { trashPost({ id: $(this).data('id') }); });

function getNextVariation() {
    let list = activeList();
    let idx = list.findIndex(v => v.id === currentVariation.id);
    return (idx !== -1 && idx + 1 < list.length) ? list[idx + 1] : null;
}

function highlightActiveVar() {
    $('.var-container.is-active').removeClass('is-active');
    if (currentVariation) {
        $(`.var-container[data-var-id="${currentVariation.id}"]`).addClass('is-active');
        scrollActiveVarIntoView();
    }
}
