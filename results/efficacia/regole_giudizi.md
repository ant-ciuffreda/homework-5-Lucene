# Efficacia di MergeList – regole dei giudizi

Sono le regole che i giudici hanno seguito per i 120 risultati dell'esperimento di efficacia
(script: `experiments/efficacia.py`).

## Cosa stiamo misurando
MergeList, data una colonna (la **query**), trova le colonne di altre tabelle che hanno più valori in
comune con lei, candidate per un **join**. Avere molti valori in comune però non basta: vogliamo
sapere se i risultati sono **join sensati**. Per questo li guardiamo a mano.

I giudici sono tre:
1. **Elena** e **Antonio** hanno giudicato **tutti** i risultati, **ognuno da solo**, senza guardare i
   giudizi dell'altro. Dopo la prima passata ognuno ha rivisto da solo i propri giudizi.
2. **Claude** (modello linguistico di Anthropic) è il **terzo giudice**, usato per avere una
   maggioranza. Ha visto i giudizi umani e gli sono state fornite queste regole per esprimere i giudizi che si trovano in `giudizi_claude.csv`.

Il giudizio finale è a **maggioranza**: almeno due giudizi uguali su tre; altrimenti **I**. Si misura
anche l'accordo a coppie tra i giudici (percentuale e kappa di Cohen).

## Il file
Ogni giudice ha il suo file `giudizi_<nome>.csv`, da aprire con **Numbers** o **Excel**. Ogni riga è **un risultato**
di MergeList per una query. Le righe della stessa query sono una sotto l'altra (fino a 5): i dati
della query sono scritti solo sulla **prima riga** del gruppo, così si vede dove comincia una query
nuova.

| Colonna | Cosa contiene |
|---|---|
| **`giudizio`** | **da riempire: S, D, C oppure I** |
| `nota` | facoltativa: due parole su un caso strano |
| `query` | pagina Wikipedia della tabella della query e nome della colonna |
| `valori_query` | alcuni valori della query (in ordine alfabetico) |
| `risultato` | pagina Wikipedia della tabella trovata e nome della colonna |
| `valori_in_comune` | i valori che query e risultato hanno in comune (fino a 10) |
| `altri_valori_risultato` | alcuni valori del risultato **che non sono** nella query: dicono cosa elenca davvero |
| `avviso` | "stessa pagina" se le due tabelle vengono dalla stessa pagina; "probabile copia" se le due colonne hanno esattamente gli stessi valori |
| `link_query`, `link_risultato` | link alle pagine Wikipedia, da aprire nei casi dubbi |

Non ci sono la posizione in classifica né il numero di valori in comune: di proposito, per giudicare
solo il significato senza farsi influenzare.

I valori sono quelli **dopo la pulizia** del loader (minuscoli, senza numeri, senza nulli): per
esempio "france" invece di "France".

Il **nome della colonna** è spesso vuoto: succede quando nel dataset l'intestazione della tabella
non è segnata come tale (a volte la si ritrova tra i valori, per esempio "type"). In quei casi si giudica in base
alla pagina e ai valori.

## Le quattro categorie
Domanda da farsi per ogni riga: **se unissi la tabella della query con quella del risultato usando queste due
colonne, otterrei informazioni nuove e corrette sulle stesse cose?**

- **S – sensato.** I valori in comune indicano le **stesse cose concrete** (le stesse città,
  persone, squadre, paesi, specie…), così che il join abbini righe che parlano **della stessa
  cosa**, e le tabelle hanno informazioni diverse da aggiungere l'una all'altra.
  *Esempio:* query "City" (tabella sulle popolazioni) → risultato "Host city" (tabella delle
  olimpiadi): stesse città, informazioni diverse.
- **D – duplicato.** È **la stessa tabella** (o quasi) ripetuta in un'altra pagina: i valori
  coincidono ma il join non aggiunge niente di nuovo. Spesso in `avviso` c'è "probabile copia", oppure i
  valori del risultato sono gli stessi della query più pochi altri.
  *Esempio:* la stessa classifica di un campionato nella pagina del campionato e in quella di una
  squadra.
- **C – casuale.** I valori in comune ci sono, ma le colonne parlano di **cose diverse**, oppure i
  valori sono **troppo generici** per collegare davvero le tabelle: "yes/no", punteggi ("1–1"),
  ruoli ("goalkeeper"), parole come "total", "winner", partiti in contesti che non c'entrano.
  *Esempio:* query "Result" con valori "won", "lost" → risultato di un'altra competizione.
  *Esempio vero dal file:* la colonna del tipo di vittoria (ko, tko, pts, ud) nel record del
  pugile Clifford Etienne → la stessa colonna nel record di Sugar Ray Robinson. Le due colonne
  hanno lo stesso significato, ma il join abbinerebbe incontri diversi: **C**.
- **I – incerto.** Il giudice non riesce a decidere con le informazioni che hai. Meglio "I" che un giudizio
  forzato.

Regole per i casi dubbi:
- Se sono le **stesse cose** ma anche **la stessa tabella**: **D** (prevale su S).
- **Valori-categoria → C.** Se i valori sono categorie che si ripetono in tantissime tabelle
  (ko/tko, yes/no, oro/argento, M/F, ruoli, tipo di risultato, "winner", "total"), è **C** anche se
  le due colonne hanno lo stesso significato: il join non abbinerebbe le stesse cose.
- Se i valori in comune sono **entità concrete** (nomi di città, persone, squadre…) ma pochi,
  bisogna chiedersi se le due colonne elencano davvero lo stesso tipo di entità: sì → **S**; no (per esempio
  "italy" tra le nazioni di un medagliere e tra gli avversari di una partita di calcio) → **C**.
- Di solito basta quello che c'è nel file. Nei casi dubbi si possono aprire i link a Wikipedia
  (`link_query`, `link_risultato`) per vedere le tabelle. Attenzione: la pagina di oggi può essere
  cambiata rispetto a quando è stato raccolto il dataset. Se anche così non si riesce a decidere,
  si mette **I**.

## Come si compila
1. Una sola lettera (S, D, C o I) nella colonna `giudizio` di **ogni** riga.
2. Esportazione come **CSV** (in Numbers: File → Esporta come → CSV) con il nome `giudizi_<nome>.csv`,
   nella cartella `results/efficacia/`.
3. Calcolo: `python experiments/efficacia.py calcola` → `giudizio_finale.csv` e `riepilogo.txt`.
