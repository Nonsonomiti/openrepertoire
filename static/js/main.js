// ===== AREA CORSI: AVVIO =====
// Gestori globali (errori AJAX, tastiera sui role=button, ridimensionamento) e avvio della pagina.
// Va caricato dopo gli altri file dei Corsi.

// I bottoni cliccati col mouse non tengono il focus: Spazio (avanti nel training) non deve
// riattivare l'ultimo bottone premuto. Da tastiera restano raggiungibili col Tab.
$(document).on('mousedown', '.navlink, .lichess-btn, .btn-delete, .btn-read, .icon-btn', function(e) { e.preventDefault(); });

function showShortcuts() {
    uiAlert(tr("Spazio: avanti / conferma\n← →: mossa precedente / successiva (lettura, Esplora, Partite, Avversario, Costruisci)\nF: gira la scacchiera\nH: suggerimento (ripasso e finali)\nB: alla cieca (pezzi nascosti)\nTasto destro sulla scacchiera: frecce e cerchi (un clic li cancella)\nEsc: chiude menu e finestre"), { title: tr("Scorciatoie da tastiera") });
}

// Errori AJAX visibili (niente fallimenti silenziosi)
$(document).ajaxError(function(ev, xhr) {
    let m = (xhr.responseJSON && xhr.responseJSON.error) || tr("Errore di comunicazione col server.");
    showToast(m, 'error');
});

// A11y: Invio attiva i div con role=button (header/pannelli/varianti non-nativi).
// Solo Invio (lo Spazio è riservato al flusso di training).
$(document).on('keydown', '[role="button"]', function(e) {
    if (e.key === 'Enter') { e.preventDefault(); this.click(); }
});

// Adatta la scacchiera al ridimensionamento finestra (responsive)
let _rszTimer;
$(window).on('resize', function() { clearTimeout(_rszTimer); _rszTimer = setTimeout(function() { applyBoardSize(); }, 150); });
// Box ridimensionati a mano (resize nativo): la sidebar ricalcola anche la board.
// Si persiste SOLO lo stile inline scritto dalla maniglia: le variazioni dovute al flex
// (board piu' grande, box che riempie la colonna) non toccano style.width/height e quindi
// non sporcano il valore salvato.
let _sbEl = document.getElementById('train-sidebar'), _abEl = document.getElementById('annotation-box');
new ResizeObserver(function() {
    applyBoardSize();
    if (_sbEl.style.width) localStorage.setItem('sidebarWidth', _sbEl.style.width);
}).observe(_sbEl);
new ResizeObserver(function() {
    if (_abEl.style.height) localStorage.setItem('annoHeight', _abEl.style.height);
}).observe(_abEl);

// Stessa idea per i box dell'esploratore, ma generica: ripristina e risalva la misura
// trascinata dalla maniglia d'angolo.
function persistSize(id, prop) {
    let el = document.getElementById(id);
    if (!el) return;
    let saved = localStorage.getItem('size_' + id);
    if (saved) el.style[prop] = saved;
    new ResizeObserver(function() {
        if (el.style[prop]) localStorage.setItem('size_' + id, el.style[prop]);
    }).observe(el);
}

function initPanelSizes() {
    let w = localStorage.getItem('sidebarWidth'), h = localStorage.getItem('annoHeight');
    if (w) _sbEl.style.width = w;
    if (h) _abEl.style.height = h;
    persistSize('explore-repbox', 'width');    // larghezza della colonna repertorio
}

$(document).ready(function() {
    i18nApply(); initTheme(); initBoard(); initBoardSize(); initAnimSpeed(); initPanelSizes();
    $('#sound-toggle').prop('checked', soundOn);
    $('#skip-toggle').prop('checked', skipKnown);
    $('#new-per-day').val(newPerDay);
    $('#explore-note, #read-note').html(noteEditorHtml());
    loadNotes();
    loadDueVariations();
    // vista iniziale: il Repertorio, o l'ultima sezione dell'area Personale se eri li'
    navTo(lsGet('area') === 'personale' ? (lsGet('lastNav_personale') || 'partite') : 'repertorio');
});
