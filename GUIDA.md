# OpenRepertoire: guida all'uso

OpenRepertoire ti aiuta a memorizzare le aperture di scacchi. Carichi un corso o uno studio, l'app ti insegna ogni linea mossa per mossa e poi te la ripropone al momento giusto, così non la dimentichi. Gira sul tuo computer, i dati restano tuoi ed è gratuita.

English version: [GUIDE.md](GUIDE.md)

## Indice

1. [Installazione e avvio](#1-installazione-e-avvio)
2. [Le basi](#2-le-basi)
3. [Importare corsi e studi](#3-importare-corsi-e-studi)
4. [Imparare e ripassare](#4-imparare-e-ripassare)
5. [Gestire il repertorio](#5-gestire-il-repertorio)
6. [Esplora](#6-esplora)
7. [Statistiche](#7-statistiche)
8. [L'area Personale](#8-larea-personale)
9. [Usarla dal telefono](#9-usarla-dal-telefono)
10. [Token Lichess](#10-token-lichess)
11. [Backup e passaggio a un altro computer](#11-backup-e-passaggio-a-un-altro-computer)
12. [Scorciatoie da tastiera](#12-scorciatoie-da-tastiera)
13. [Se qualcosa non va](#13-se-qualcosa-non-va)

## 1. Installazione e avvio

Scarica il file per il tuo sistema dalla [pagina delle release](https://github.com/Nonsonomiti/openrepertoire/releases). Non serve installare altro.

**Windows.** Scarica `OpenRepertoire-Windows.zip`, estrai `OpenRepertoire.exe` e aprilo. La prima volta Windows può dire "Windows ha protetto il PC" perché l'app non è firmata: Ulteriori informazioni, poi Esegui comunque.

**Mac.** Scarica `OpenRepertoire-macOS-AppleSilicon.zip` (chip M1, M2, M3, M4) oppure `OpenRepertoire-macOS-Intel.zip`. Estrai `OpenRepertoire.app` e spostala in Applicazioni. La prima volta macOS la blocca perché non è firmata da Apple: Impostazioni di Sistema → Privacy e sicurezza → Apri comunque.

**Linux.** Scarica `OpenRepertoire-Linux.tar.gz`, estrai `OpenRepertoire` e aprilo con un doppio clic o con `./OpenRepertoire` da terminale.

L'app si apre nel browser e resta attiva in sottofondo. Sul Mac non ha icona nel Dock. Riaprendola si riapre la pagina. Per chiuderla: menu "⋯" in alto → Chiudi l'app.

**Aggiornamenti automatici.** Ogni volta che apri l'app, lei chiede a GitHub se è uscita una versione nuova. Se c'è, la scarica, la controlla, si sostituisce e si riavvia da sola: nel browser vedi "Aggiornamento in corso", poi l'app. Non devi premere niente.

- I tuoi dati non cambiano, e prima di ogni aggiornamento l'app ne tiene una copia in `backups/prima-della-X.Y.Z` (restano le ultime 3).
- La versione nuova viene prima provata su una copia dei dati. Se non parte, torna da sola quella di prima.
- Senza internet l'app si apre come sempre. Se il download è lento, dopo un minuto entri comunque: finisce in sottofondo e si installa alla prossima apertura.
- L'app non si riavvia mai mentre studi, solo quando la apri.
- Su Mac spostala in Applicazioni prima di aprirla: da Download non può aggiornarsi. Se non può farlo, te lo dice.
- La versione che hai è scritta in fondo al menu "⋯". Chi usa il codice si aggiorna da GitHub, non da qui.

Gli aggiornamenti automatici ci sono dalla versione successiva alla 1.2.2: chi ha la 1.2.2 o una precedente deve scaricare a mano un'ultima volta.

**Lingua.** Il pulsante IT/EN in alto passa dall'italiano all'inglese. L'app ricorda la scelta. Al primo avvio segue la lingua del browser.

**Dal codice (facoltativo).** Se preferisci il codice, scaricalo e avvia `MacOS_start_app.command`, `Windows_start_app.bat` o `start.sh`. Serve Python 3; le altre dipendenze si installano da sole.

## 2. Le basi

In alto a sinistra ci sono due aree:

- **Corsi**: i PGN che hai caricato. Sezioni: Impara, Repertorio, Esplora, Ripassa, Statistiche.
- **Personale**: strumenti che non partono da un corso. Sezioni: Partite, Avversario, Costruisci, Sparring, Finali.

Qualche parola che torna spesso:

- **Variante** o **linea**: una sequenza di mosse da memorizzare.
- **Corso** e **capitolo**: come sono raggruppate le linee.
- Il numero in alto a destra indica quante linee sono da ripassare oggi.
- L'icona del tema in alto a destra offre cinque temi di colore e, sotto, le impostazioni: colori della scacchiera, pezzi, dimensione, velocità di animazione, suoni e le opzioni del ripasso.

Non hai ancora file? Nella pagina Repertorio vuota premi "Carica un corso d'esempio" e prova l'app in un minuto.

## 3. Importare corsi e studi

Vai in Repertorio → **Importa corso (PGN)**.

1. Scegli il colore: Bianco, Nero o Automatico.
2. Scegli il file PGN.
3. Premi Carica file.

Il corso prende il nome del file. Se importi due volte le stesse linee, i doppioni vengono saltati e i tuoi progressi restano. Le linee con mosse illegali vengono saltate e l'app ti dice quante sono. Il file può pesare al massimo 8 MB.

**Aggiornare un corso.** Se l'autore pubblica una versione nuova di un corso che hai già, scegli quel corso nel menu sopra il file ("Aggiorna: …") invece di "Corso nuovo". Prima di cambiare qualcosa l'app ti mostra le differenze: linee nuove, linee tolte e linee uguali. Le linee uguali tengono ripassi e statistiche (e il tuo capitolo); se l'autore ha cambiato i commenti, prendono quelli nuovi. Le linee che nella versione nuova non ci sono più vanno nel cestino, da cui puoi ripristinarle.

Una linea identica a una che hai già in un altro corso (stessa posizione di partenza e stesse mosse) non viene copiata: resta nel corso dov'era, con i suoi progressi, e la ripassi una volta sola. L'app ti dice quante sono e in quali corsi stanno, così sai che nel corso nuovo mancano. Anche nell'editor, se salvi una linea che esiste già in un altro corso, il messaggio ti dice in quale.

**Automatico** prende il colore dalla scacchiera dello studio Lichess. Se non c'è e il PGN parte da una posizione impostata, giochi il lato che ha il tratto. Va bene per i corsi di tattica e strategia.

**Studi Lichess.** Scarica il PGN dello studio da Lichess e importalo. L'app usa il nome dello studio come corso, il nome del capitolo come capitolo e l'orientamento della scacchiera come tuo colore (scegli Automatico).

**Da uno studio Lichess, senza file.** In fondo al pannello, scegli uno dei tuoi studi dall'elenco oppure incolla il link di uno studio, poi premi Importa studio. Corso vuoto = il nome dello studio; Automatico prende il colore dalla scacchiera di ogni capitolo; "Ogni ramo è una linea da studiare" è già spuntata. Se lo reimporti dopo averlo cambiato su Lichess arrivano solo le linee nuove e i tuoi progressi restano. Gli studi pubblici si importano dal link anche senza token; per vedere l'elenco dei tuoi studi privati serve un [token con i permessi sugli studi](#10-token-lichess).

**"Ogni ramo è una linea da studiare".** Spuntala per gli studi Lichess e per i repertori fatti da te con ChessBase o SCID: ogni ramo diventa una linea a sé. Lasciala spenta per i corsi acquistati: lì i rami sono idee dell'autore, quindi si studia solo la linea principale e le mosse secondarie compaiono sotto il commento della mossa, col testo dell'autore nello stesso ordine del PGN: ogni ramo tra parentesi, i rami dentro i rami al loro posto. Clicca una mossa per vederla sulla scacchiera dalla sua posizione. Nei PGN convertiti dai corsi Chessable (chessable-to-pgn) ogni mossa citata nel testo è un ramo, quindi lì il testo si legge di fila, senza parentesi, come nel corso. Il testo scritto prima della prima mossa (presentazioni, partite modello) compare con la prima mossa. Un corso importato con una versione precedente riprende il testo dei rami se lo reimporti scegliendolo in "Aggiorna: …".

Le frecce e i cerchi disegnati dall'autore nel PGN compaiono da soli sulla scacchiera.

## 4. Imparare e ripassare

**Impara** sceglie la prima linea che non hai ancora studiato. Una linea nuova passa da queste fasi:

1. **Fase 1**: l'app mostra la mossa da giocare con il commento dell'autore e una freccia. Giocala sulla scacchiera, oppure premi prima "Fammi muovere" (Spazio).
2. **Fase 2**: rigiochi tutta la linea a memoria, due volte.
3. **Revisione errori**: se hai sbagliato, ripeti proprio quelle posizioni per tre cicli.

A quel punto la linea esce da "da imparare" e torna in **Ripassa** quando è il momento.

**Come funziona la cadenza.** Non ti dai un voto: l'app conta gli errori in proporzione alle tue mosse della linea (senza l'inizio saltato). Nessun errore vale Facile. Un errore vale Ricordata se la linea ha almeno 10 tue mosse, altrimenti A fatica. Due o più errori valgono A fatica fino a un errore ogni quattro mosse, oltre valgono Dimenticata. Una linea giocata bene torna dopo 6 ore, 1 giorno, 3 giorni, 7 giorni, poi a intervalli crescenti fino a un massimo di 6 mesi. Una linea dimenticata non riparte da zero: il suo intervallo scende a circa un terzo (almeno 1 giorno), quindi una linea a 6 mesi torna dopo 54 giorni. Gli errori li ripeti subito, a fine linea. Ogni linea ha anche una facilità, che decide quanto crescono gli intervalli: scende un po' con gli errori e risale con i ripassi giusti.

**Da ripassare oggi.** Una linea è da ripassare per tutta la giornata in cui scade, che finisce alle 4 del mattino: la mattina vedi già quelle che scadono stasera, e il contatore in alto le conta tutte. Fa eccezione il primo ripasso dopo averla imparata, che arriva dopo 6 ore esatte.

**Durante l'allenamento:**

- **Suggerimento** (H): mostra prima il pezzo, poi la mossa. Conta come errore.
- **Alla cieca** (B): nasconde i pezzi. Sotto la scacchiera compare un campo dove scrivere la mossa e premere Invio: `Nf3`, `exd5`, `O-O` (anche `0-0`), `e8=Q`, oppure le coordinate `g1f3`. Valgono anche le iniziali italiane (`Cf3`, `Ab5`, `Te1`, `Dd2`, `Rf1`). Una mossa scritta conta come una trascinata; una mossa che dalla posizione non si può giocare non conta come errore. A campo vuoto Spazio va avanti come sempre, Esc esce dal campo. Funziona anche nell'allenamento su posizioni (punti deboli e bivi).
- **Gira** (F): ruota la scacchiera.
- **Analizza su Lichess**: apre la posizione sul sito di Lichess.
- **Pausa**: toglie la linea dal ripasso e passa alla prossima.

**Leggere una linea.** Clicca una linea in Repertorio per scorrerla con i commenti, senza essere interrogato. Usa Spazio o le frecce. Le mosse nei commenti si cliccano per vederle sulla scacchiera; se il commento indica una posizione di partenza (i corsi esportati da Chessable la scrivono come FEN), le mosse che seguono partono da lì. Un FEN scritto per esteso nel testo diventa l'etichetta "posizione, muove il Bianco/Nero": cliccala per vedere la posizione, poi clicca le mosse che seguono.

**La lista a sinistra.** In Impara, Ripassa e nella lettura la lista segue i tuoi gruppi, e la linea successiva viene dall'ordine che vedi: si studia un gruppo alla volta. In Ripassa le linee più in ritardo rispetto al loro intervallo vengono prima: corsi e capitoli sono in ordine di urgenza, e dentro ogni capitolo anche le linee. Se non finisci la lista, restano indietro quelle che possono aspettare.

**Linee nuove al giorno.** Nel menu del tema in alto scegli quante linee nuove imparare al giorno (di serie 20, 0 = nessun limite). Raggiunto il limite, Impara si ferma e te lo dice, così nei giorni dopo non ti arriva una valanga di ripassi. **Continua comunque** toglie il limite fino a domani.

**Ripassare in anticipo.** Prima di un torneo, l'icona dell'orologio su un corso o un capitolo rende le sue linee ripassabili subito. Il resto della cadenza non cambia.

**Prepara il torneo.** L'icona del calendario su un corso o un gruppo chiede il giorno del torneo e distribuisce le sue linee imparate sui giorni che mancano, lo stesso numero al giorno: ognuna la ripassi almeno una volta prima, e il giorno del torneo resta libero. Le più urgenti vengono nei primi giorni; quelle che scadono già prima del loro giorno restano come sono. Cambia solo la scadenza: dopo il ripasso la cadenza riprende normale. Le linee non ancora imparate e quelle in pausa restano fuori. Il messaggio dice quante linee al giorno ti aspettano, e **Annulla** rimette le scadenze di prima.

**Ripasso casuale.** Le frecce incrociate su un gruppo, un corso o un capitolo avviano il ripasso delle sue linee da ripassare oggi, in ordine casuale. In Ripassa, **Ripasso casuale** fa lo stesso con tutto il repertorio (o col gruppo attivo). Le valutazioni contano come in un ripasso normale, e una linea ripassata esce subito dalla lista a sinistra.

**Mettere in pausa.** Una linea in pausa esce dal ripasso: niente scadenze, badge o ripasso casuale finché non la riprendi. La cadenza e le statistiche restano. La metti in pausa col pulsante **Pausa** mentre la ripassi, o con l'icona pausa sulla sua riga in Repertorio, che serve anche a riprenderla.

**Mosse di un'altra linea.** Se nel ripasso giochi una mossa che il tuo repertorio prevede da quella posizione ma in un'altra linea (o in un ramo dell'autore), non conta come errore: l'app te lo dice e ti chiede di riprovare.

**Allenamento sui bivi.** In Ripassa, **Bivi** ti interroga solo sulle posizioni dove l'avversario ha due o più risposte nel tuo repertorio: per ognuna arriva una sua risposta e giochi la tua mossa. Sono i punti dove si sbaglia davvero; le mosse uguali in tutte le linee si saltano. Usa le linee già imparate e non in pausa del gruppo attivo; in Esplora **Allena i bivi** fa lo stesso col corso e il colore scelti. Ogni giro ne prende fino a 20: prima quelle dove sbagli di più, le altre in ordine casuale. Funziona come l'allenamento sui punti deboli (vedi [Statistiche](#7-statistiche)) e la cadenza delle linee non cambia.

**Ripasso ad albero.** In Ripassa, **Albero** ti fa giocare una partita dentro il tuo repertorio, dalla prima mossa: l'avversario sceglie una delle risposte che hai preparato, tu giochi la tua, finché la linea finisce. Le risposte escono in proporzione a quanto si giocano nel database Lichess (stesse cadenze ed Elo del pannello Database di Esplora) se hai collegato il token, altrimenti in proporzione a quante tue linee le contengono. Usa le linee già imparate e non in pausa del gruppo attivo, un colore per partita a turno; in Esplora **Ripasso ad albero** fa lo stesso col corso e il colore scelti. Se sbagli riprovi, e la posizione finisce nella mappa dei punti deboli; la cadenza delle linee non cambia. Alla fine Spazio (o **Un'altra partita**) ne comincia un'altra.

**Saltare quello che sai.** Nel menu del tema in alto, sotto Ripasso, puoi attivare "Salta l'inizio già giocato bene oggi". Le linee che condividono le prime mosse partono da dove cambiano.

## 5. Gestire il repertorio

La pagina Repertorio elenca tutte le linee per corso e capitolo. Il campo filtro cerca in titoli, corsi e capitoli. Il pallino colorato accanto a ogni linea ne indica lo stato: da imparare, da ripassare, programmata o in pausa (due barrette).

Le icone su ogni riga servono a:

- **Corso**: impararlo, ripassarlo in ordine casuale, renderlo ripassabile subito, prepararlo per un torneo, sceglierne i gruppi, rinominarlo, eliminarlo. Per eliminare un corso intero devi scrivere `delete` come conferma.
- **Capitolo**: aggiungere una linea, ripassarlo in ordine casuale, renderlo ripassabile subito, aggiungerlo a uno o più gruppi, rinominarlo, unirlo a un altro capitolo.
- **Linea**: modificare le mosse, duplicarla in una nuova linea, metterla in pausa o riprenderla, esportarla, spostarla in un altro corso o capitolo, eliminarla.

**Cestino.** Un corso o una linea eliminati finiscono nel cestino per 30 giorni, con progressi, statistiche e gruppi. Subito dopo l'eliminazione compare **Ripristina** per qualche secondo; più tardi li ritrovi nel menu "⋯" → **Cestino**, dove puoi ripristinarli o eliminarli per sempre. Se nel frattempo hai reimportato le stesse linee, il ripristino tiene quelle che ci sono e non le sovrascrive.

### Gruppi di corsi

Con **Nuovo gruppo** (accanto al filtro) crei una raccolta da studiare a parte, per esempio il repertorio che giochi adesso. Con la barra crei anche un sottogruppo: `Attivi/Siciliana`. Un gruppo non sposta niente: raccoglie corsi interi e singoli capitoli, anche di corsi diversi, e ogni capitolo resta comunque nel suo corso. L'icona cartella su un corso o su un capitolo apre le spunte dei gruppi: puoi metterlo in più gruppi insieme o toglierlo, e scrivere il nome di un gruppo nuovo. Per un capitolo sono spuntati anche i gruppi dove sta il corso intero: togliendo la spunta esce solo quel capitolo, gli altri restano. Dentro un gruppo, il pulsante **Capitoli in questo gruppo** (la spunta sul corso) elenca tutti i capitoli del corso: scegli quali ci stanno, per esempio 80 capitoli di uno studio nel gruppo della Siciliana e gli altri 20 in quello della Francese, mentre il corso intero resta in Archivio. Accanto al corso compare "80 di 100 capitoli" quando nel gruppo ce n'è solo una parte. Nel Repertorio il corso compare col suo contenuto in ogni gruppo che lo contiene, e fuori dai gruppi se il corso intero non sta in nessuno. Su ogni gruppo puoi impararlo, ripassarlo in ordine casuale, renderlo ripassabile subito, prepararlo per un torneo, aggiungere un sottogruppo, rinominarlo o scioglierlo (corsi, capitoli e sottogruppi salgono di un livello, nessuna linea viene eliminata).

Quando esiste almeno un gruppo, in alto accanto al contatore dei ripassi compare il menu del **gruppo attivo**. Scegliendo un gruppo, Impara, Ripassa, Repertorio, Esplora, Statistiche, ricerca ed esportazione lavorano solo sui suoi corsi, sottogruppi compresi; il contatore conta solo i suoi ripassi. "Tutti i corsi" toglie il filtro. La scelta resta salvata su quel dispositivo; la serie di giorni di studio conta sempre tutto.

**Crea / modifica → Nuova variante** apre l'editor. Gioca le mosse sulla scacchiera, poi scegli titolo, corso, capitolo e colore. Scrivendo un nome nuovo crei quel corso o capitolo. "Imposta posizione" ti fa partire da qualsiasi posizione: trascini i pezzi e imposti tratto, arrocchi ed en passant.

**Cerca posizione** ti dice quali linee arrivano a una posizione: incolla un FEN o usa quello della scacchiera. Conta chi ha il tratto (con la sola disposizione dei pezzi valgono entrambi i lati), non arrocchi ed en passant.

**Esporta / backup** scarica le linee in PGN: tutto, un corso, un capitolo o le linee che spunti a mano. Opzioni:

- **Solo mosse**: senza commenti, per un file pulito.
- **Unisci le varianti in un albero**: su Lichess ottieni un capitolo ramificato invece di tanti quasi uguali.
- **Fondi anche i capitoli**: un capitolo per corso, e puoi scegliere quali capitoli includere.

Senza "solo mosse", reimportando il file tornano corso, capitolo e colore.

**In uno studio Lichess.** Con la stessa scelta (corso, capitoli, linee spuntate, "Solo mosse", "Fondi anche i capitoli") premi **Crea studio Lichess**: l'app crea uno studio nuovo sul tuo account, privato, non in elenco o pubblico, con un capitolo ramificato per ogni capitolo del corso e la scacchiera dal tuo colore. Quando finisce compare il link. Lichess accetta al massimo 64 capitoli per studio e 3000 mosse per capitolo: oltre, l'app divide in più studi ("Corso (1/2)") o in più capitoli ("Capitolo (2)"). Lichess permette 30 studi nuovi al giorno. Serve un [token col permesso di scrivere studi](#10-token-lichess).

## 6. Esplora

Esplora mostra tutto il repertorio come un albero. Scegli colore e corso in alto, poi gioca le mosse sulla scacchiera o cliccale negli elenchi. Le frecce sinistra e destra vanno indietro e avanti.

- **Continuazioni nel repertorio**: le tue mosse da questa posizione e quante linee le usano.
- **Buco di copertura**: un avviso quando tocca a te e non hai una mossa preparata.
- **Linee che finiscono qui**: cliccale per aprirle.
- **Linee da una posizione propria**: finali e tattiche che partono da un FEN non si raggiungono dalla posizione iniziale. Dalla posizione iniziale le trovi in questo elenco: cliccane una per esplorarle da lì; "Torna alla posizione iniziale" ti riporta all'albero delle aperture.
- **Nota**: scrivi le tue note su una posizione e segnale come Posizione chiave, Manca analisi o Idea. La nota appartiene alla posizione, quindi compare anche se ci arrivi con un altro ordine di mosse. La stessa nota compare, e si modifica, anche mentre leggi una variante. L'elenco **Note sulle posizioni** sta nel Repertorio: ogni nota ha la miniatura della posizione, un filtro per tipo, «Apri in Esplora» e un link a Lichess. Le tue note non toccano mai i commenti del corso.
- **Database Lichess**: le mosse giocate davvero, dai maestri o online, con filtri per anno, cadenza ed Elo. Una spunta segna le mosse del tuo repertorio; un segnale di avviso quelle dell'avversario a cui non hai risposta. Mostra quante partite copre il tuo repertorio e, coi maestri, le partite modello. Serve il [token](#10-token-lichess).
- **Copertura del repertorio**: **Trova i buchi** segue il tuo repertorio (colore e corso scelti in alto) con le risposte dell'avversario nelle proporzioni del database Lichess, con le scelte del pannello Database (maestri o online, anni, cadenze, Elo). Dice quante partite arrivano in fondo a una tua linea ed elenca le risposte giocate almeno nel 2% dei casi a cui non hai una mossa preparata, prima quelle che incontrerai più spesso (la percentuale è delle tue partite, non della singola posizione). Clicca un buco per aprire la posizione con il database: → gioca la risposta. Interroga al massimo 30 posizioni, partendo da quelle dove arrivi più spesso; il resto si dice "non esplorato". Serve il [token](#10-token-lichess). Per costruire subito la risposta c'è **Costruisci** nell'area Personale.
- **Analisi Lichess (cloud)**: valutazione del motore e linee migliori, quando Lichess le ha per quella posizione. Il token non serve.
- **Trasposizioni & conflitti**: posizioni raggiunte da più ordini di mosse. "Conflitto" vuol dire che dalla stessa posizione hai due tue mosse diverse. Sotto il conflitto ci sono le tue mosse con quante linee le giocano: clicca quella da tenere e le linee che giocano le altre da quella posizione vanno in pausa. Non si cancella niente: **Annulla** nel messaggio le riprende subito, oppure le riprendi una per una dal Repertorio. Quando resta una sola mossa attiva il conflitto diventa "risolto".

## 7. Statistiche

Totali, precisione, giorni di studio di fila, tasso di richiamo degli ultimi 14 giorni, accuratezza per corso e colore, calendario di studio, ripassi in arrivo nei prossimi 30 giorni e le linee più difficili. Le più difficili sono quelle che sbagli di più negli ultimi 10 ripassi, non quelle con più errori in totale: una linea che sbagliavi mesi fa e ora sai non compare. Cliccane una per rileggerla.

**Calendario di studio.** Una casella per ogni giorno degli ultimi sei mesi, una colonna per settimana: più è scura, più ripassi hai fatto quel giorno (corsi e finali, come la serie). Passa sopra una casella per il numero esatto. Le linee tengono gli ultimi 20 ripassi, quindi i mesi più lontani possono contarne meno di quelli fatti. Sotto, **Ripassi in arrivo** mostra i prossimi 30 giorni con la media al giorno e il giorno più carico: se vedi arrivare una valanga, rallenta con le linee nuove (menu del tema) o distribuisci con **Prepara il torneo**.

**Posizioni dove sbagli di più.** Sotto le linee più difficili ci sono le posizioni dove sbagli più spesso, con la miniatura della scacchiera. Gli errori si contano mossa per mossa e si sommano per posizione: se più linee passano dalla stessa posizione (anche con un altro ordine di mosse), i tuoi errori lì valgono per tutte. Contano gli ultimi 8 tentativi di ogni tua mossa in ripasso: una mossa che ora sai scende in fretta. Clicca la miniatura per aprire la linea a quella posizione. **Allenati su queste** ti interroga solo su quelle posizioni: arriva la mossa dell'avversario e giochi la tua. Vale ogni mossa che il tuo repertorio prevede da lì. Se sbagli vedi la freccia, rigiochi la mossa giusta e la posizione torna in fondo, una volta. L'esito del primo tentativo entra nella mappa; la cadenza delle linee non cambia.

## 8. L'area Personale

Partite, avversari e finali stanno separati dai corsi (`games.json` e `personal.json`). Costruisci e Sparring richiedono il [token](#10-token-lichess).

**Partite.** Scegli il sito, scrivi il tuo nome utente e premi Scarica: le partite sono pubbliche, la password non serve. Puoi aggiungere più account, anche dello stesso sito (per esempio quello principale e uno per il blitz). L'app confronta le partite col repertorio e ti mostra:

- **Dove hai deviato tu**: hai giocato altro dove avevi una mossa preparata. "Ripassa" rimette quelle linee in ripasso.
- **Dove l'avversario è uscito dal repertorio**: una mossa a cui non hai risposta. "Prepara" apre l'editor con la linea già giocata fino a lì.
- **Le tue linee nelle partite**: per ogni linea del repertorio, quante partite ci sono passate, la tua percentuale di punti (+vinte =patte −perse) e quante sono arrivate fino alla fine della preparazione. Un clic porta la linea sulla scacchiera, "Apri" la apre nell'esploratore.

Accanto a ogni deviazione e uscita c'è la percentuale di punti che fai in quelle partite (vinta 1, patta ½). "Ordina → Dove perdi più punti" mette in cima le posizioni che ti costano di più, invece delle più frequenti.

**Filtri.** Cadenza (bullet, blitz, rapid, classica, per corrispondenza; nessuna spuntata = tutte), periodo (ultimi 3, 6, 12 mesi, 2 anni o tutto) e "Solo valutate" valgono per i numeri, gli elenchi e la scacchiera. Con più account, le caselle Account scelgono quali contare (nessuna spuntata = tutti). I filtri restano come li hai lasciati. Le partite scaricate prima che l'app salvasse se erano valutate non contano con "Solo valutate": "completa" le riscarica e le sistema.

Sulla scacchiera scorri cosa hai giocato da ogni posizione, con i risultati.

**Dalle partite al repertorio.** Quello che giochi davvero diventa repertorio con un clic, sempre e solo quando lo decidi tu:

- Nell'albero, quando tocca a te, accanto alle tue mosse fuori repertorio c'è un **+**: aggiunge la linea (dalla posizione iniziale fino a quella mossa) nel corso scritto in "Con + la linea va nel corso", lo stesso di Costruisci ("Il mio repertorio" di base). Se allunga una linea di quel corso la sostituisce invece di lasciare un doppione; se c'è già, te lo dice.
- In **Dove l'avversario è uscito dal repertorio** vedi come hai risposto tu, con i punti; "Aggiungi" salva la risposta che giochi più spesso, "Prepara" apre l'editor come prima.
- **Le tue deviazioni che funzionano**: mosse fuori repertorio giocate almeno 3 volte con cui fai almeno il 50% dei punti e 10 punti percentuali in più della mossa preparata dalla stessa posizione (60% se la mossa preparata non l'hai mai giocata). È solo una segnalazione: "Aggiungi" la mette nel repertorio.
- **Il primo errore dopo la teoria** (solo Lichess): nelle partite analizzate dal computer su Lichess, il primo errore o svarione tuo nelle prime 8 mosse dopo la fine della preparazione, con la mossa migliore e la valutazione prima e dopo. "Aggiungi" mette nel repertorio la mossa migliore. Contano solo le partite che hai fatto analizzare su Lichess (Chess.com non dà le analisi). Se le fai analizzare dopo averle scaricate, "completa le analisi" le riprende.
- **Valutazione del motore**: quando tocca a te, accanto alle mosse dell'albero compare la valutazione di Stockfish dal cloud di Lichess (le prime 5 mosse, quando la posizione è nel cloud). Si spegne con la casella sotto l'albero.

Nelle linee aggiunte non finisce nessun commento: solo le mosse.

Il primo download prende le ultime partite (100, 300, 1000 o 3000). Dopo, Scarica prende solo le partite nuove. "più vecchie", accanto all'account, aggiunge partite precedenti alla più vecchia che hai; quando le hai tutte compare "tutte". Il download continua in background: vedi quante partite sono arrivate e puoi annullarlo, e le partite già arrivate restano salvate. "aggiorna" scarica le nuove di un account, "Aggiorna tutti" quelle di tutti. Con "Aggiorna da solo quando apri questa sezione" (attiva di serie) le partite nuove arrivano da sole, al massimo una volta ogni 15 minuti.

**Avversario.** Scrivi il nome utente di chi stai per affrontare e il tuo colore. L'app scarica le sue partite pubbliche ("riscarica" aggiunge solo quelle nuove) e ti dice cosa gioca, dove esce dal tuo repertorio e quali tue linee contano contro di lui. Accanto a ogni sua uscita c'è la percentuale di punti che fa lui in quelle partite. Gli stessi filtri di cadenza, periodo e "Solo valutate" si applicano anche qui. "Ripassa queste linee" avvia una sessione solo con quelle.

- **Lo stesso giocatore sull'altro sito**: se ha un account anche sull'altro sito (per esempio Lichess e Chess.com), scrivilo qui. Le partite dei due account finiscono in un solo resoconto e in un solo albero; i due account restano collegati, quindi dal pulsante dell'avversario si riaprono insieme e "dimentica" li toglie tutti e due.
- **Fonte: Tutta la storia su Lichess**: invece di scaricare le sue partite, l'app usa l'explorer per giocatore di Lichess, che conosce tutte le sue partite. Il resoconto segue il tuo repertorio nelle sue partite, partendo dalle posizioni dove arriva più spesso (al massimo 40 posizioni, una richiesta ciascuna); l'albero mostra le sue mosse da qualunque posizione. La prima volta Lichess deve leggere le sue partite: per chi ne ha tante può volerci qualche minuto, e l'app mostra quante ne ha già lette. Funziona solo con un account Lichess e serve il [token](#10-token-lichess). I filtri di cadenza, periodo e "Solo valutate" valgono anche qui.

**Costruisci.** Crea un repertorio senza corso. Quando tocca a te scegli la mossa; quando tocca all'avversario l'app mostra le sue risposte più giocate nel database e segna quelle ancora da coprire. La soglia la decidi tu (per esempio le risposte giocate in almeno il 5% delle partite). "Salva questa linea" la memorizza e ti riporta all'ultimo bivio dell'avversario. Le linee finiscono in un tuo corso, "Il mio repertorio" di base, e si studiano da Corsi.

**Sparring.** Giochi contro il database: l'avversario sceglie le mosse come i giocatori veri del livello scelto, in proporzione a quanto sono giocate. Le tue mosse vengono controllate col repertorio. Alla fine vedi le risposte che ti mancano e puoi prepararle o salvare la partita come linea. La partita finisce quando il database non ha più partite.

**Finali.** Lucena, Philidor, re e pedone, i matti di base e altro. Giochi contro la tablebase di Lichess, che difende in modo perfetto, e le posizioni tornano con la stessa ripetizione spaziata delle linee. Puoi aggiungere le tue da "Aggiungi una posizione": un FEN con al massimo 7 pezzi. Giochi il lato che ha il tratto e la tablebase decide se l'obiettivo è vincere o tenere la patta.

## 9. Usarla dal telefono

1. Sul computer, icona del telefono in alto → Attiva.
2. Inquadra il codice QR con la fotocamera del telefono. Telefono e computer devono stare sulla stessa rete Wi-Fi.
3. Inserisci il PIN che vedi sul computer. Viene chiesto una volta sola.

Sul telefono, Condividi → Aggiungi alla schermata Home la apre a tutto schermo come un'app. I dati restano sul computer, che deve essere acceso con l'app aperta. La prima volta il computer può chiederti se consentire le connessioni in arrivo: rispondi Consenti. "Nuovo PIN" scollega i telefoni già collegati.

Fuori casa funziona con una rete privata come Tailscale (gratuita), installata su computer e telefono.

## 10. Token Lichess

Il database Lichess (Esplora, Costruisci, Sparring) richiede un token personale gratuito.

1. Accedi a Lichess e apri [la pagina dei token](https://lichess.org/account/oauth/token/create?description=openrepertoire). Non serve spuntare nessun permesso.
2. Crea il token e copialo.
3. Nell'app vai in Corsi → Esplora → apri "Database Lichess", incollalo e premi Salva.

Il token resta sul tuo computer in `lichess_token.txt`.

**Studi.** Per importare i tuoi studi privati e per creare studi dall'app il token deve avere i permessi "Leggere gli studi privati" (`study:read`) e "Creare, aggiornare, eliminare studi" (`study:write`). Usa [questo link](https://lichess.org/account/oauth/token/create?scopes[]=study:read&scopes[]=study:write&description=openrepertoire), che li spunta già, e incolla il nuovo token in Repertorio → Importa corso → Da uno studio Lichess (o in Esplora: è lo stesso token, vale anche per il database). Gli studi pubblici si importano dal link anche senza.

## 11. Backup e passaggio a un altro computer

Menu "⋯" → **Cartella dei dati** mostra dove sta tutto e la apre. Per un backup o per spostare i dati, copia questi file:

- `repertoire.json`: corsi (linee, mosse e commenti)
- `progress.json`: progressi dei ripassi (cadenza, statistiche, pause)
- `personal.json`: finali, note, gruppi
- `games.json`: partite scaricate e avversari
- `lichess_token.txt`: il token

Le cartelle predefinite sono `Library/Application Support/OpenRepertoire` nella tua cartella Inizio su Mac, `%APPDATA%\OpenRepertoire` su Windows e `~/.local/share/openrepertoire` su Linux. Con la versione col codice, i file stanno accanto ad `app.py`.

**Copie automatiche.** Al primo salvataggio di ogni giorno l'app copia `repertoire.json`, `progress.json` e `personal.json` nella sottocartella `backups` (per esempio `backups/repertoire-20261211.json`) e tiene le ultime 14 copie di ciascuno. Per tornare a un giorno passato, chiudi l'app e copia quel file al posto di `repertoire.json` (o `personal.json`), togliendo la data dal nome; per i corsi copia insieme `repertoire-` e `progress-` dello stesso giorno. `trash.json` contiene il cestino.

Fino alla versione 1.1.5 i progressi stavano dentro `repertoire.json`: al primo avvio l'app li sposta da sola in `progress.json`, così un ripasso salva solo quelli ed è immediato anche con migliaia di linee. Prima tiene una copia intera del file com'era, `backups/repertoire-prima-della-divisione-….json`, che non viene mai cancellata.

Puoi anche tenere una copia in PGN con Esporta / backup, che però non contiene i progressi.

## 12. Scorciatoie da tastiera

| Tasto | Azione |
| --- | --- |
| Spazio | Avanti / conferma |
| ← → | Mossa precedente / successiva (lettura, Esplora, Partite, Avversario, Costruisci) |
| F | Gira la scacchiera |
| H | Suggerimento (ripasso e finali) |
| B | Alla cieca |
| ? | Mostra le scorciatoie |
| Esc | Chiude menu e finestre |
| Tasto destro sulla scacchiera | Disegna frecce e cerchi (un clic li cancella) |

## 13. Se qualcosa non va

- **L'app non si aggiorna**: chiudila dal menu "⋯" e riaprila. Se la versione in fondo al menu resta vecchia, scarica l'ultima dalla [pagina delle release](https://github.com/Nonsonomiti/openrepertoire/releases): i dati restano. Il motivo è scritto in `openrepertoire.log`, nella cartella dei dati.
- **Cosa funziona senza internet?** Imparare, ripassare e gestire il repertorio. Database Lichess, analisi cloud, tablebase e download delle partite richiedono la connessione.
- **"Lichess non risponde" con un errore di certificato** (solo versione col codice): a Python mancano i certificati. Su Mac apri Applicazioni → Python 3.x → Install Certificates.command e riavvia l'app, oppure esegui `python3 -m pip install --user certifi`.
- **Troppe richieste**: Lichess limita la velocità delle richieste. Aspetta un minuto.
- **Il telefono non si collega**: controlla che siano sulla stessa rete Wi-Fi e che l'app sia aperta sul computer, poi riapri la finestra del telefono sul computer.

Per segnalazioni e suggerimenti: @nonsonomiti su Instagram.
