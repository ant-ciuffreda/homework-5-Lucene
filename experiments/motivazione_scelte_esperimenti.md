# Motivazione delle scelte degli esperimenti 

Questo file descrive **cosa misura ogni esperimento, come e perché**. È il riferimento per la
tabella "obiettivo / metrica / risultato" richiesta dalla consegna.

File usati (i comandi per rifare gli esperimenti sono scritti in cima a ciascuno script):

| File | Cosa contiene |
|---|---|
| `experiments/esperimenti.py` | script degli esperimenti di tempo e di correttezza su 10k e 100k |
| `experiments/correttezza_completo.py` | script della correttezza con il brute force a lettura unica (usato su tutti e tre i dataset) |
| `experiments/bruteforce_completo.py` | script del tempo del brute force sul dataset completo |
| `experiments/grafici.py` | script dei grafici |
| `results/query_esperimenti.json` | le 150 query usate in tutti gli esperimenti |
| `results/esperimenti_<10k\|100k\|completo>.csv` | tempi e costi di ogni query, per ogni k |
| `results/bruteforce_completo.csv` | tempo del brute force sul completo, per ogni query |
| `results/correttezza_<10k\|100k\|completo>.csv` | esito del confronto con il brute force a lettura unica |
| `results/figures/esperimenti_*.png` | i grafici |

---

## 1. Gli esperimenti

Due termini usati in tutto il documento:
- **MergeList** è l'algoritmo che valutiamo. Per ogni valore della query legge nell'indice Lucene
  l'elenco delle colonne che contengono quel valore (la *posting list*) e conta, per ogni
  colonna, quanti valori ha in comune con la query (l'*overlap*). Restituisce le k colonne con
  overlap più alto.
- Il **brute force** fa lo stesso calcolo nel modo più semplice: confronta la query con **tutte**
  le colonne, una per una, senza usare l'indice. È lento, ma è così semplice che è difficile
  sbagliarlo: per questo lo usiamo come riferimento della risposta giusta.

Riepilogo (il dettaglio di ogni esperimento è sotto):

| # | Esperimento | Domanda | Metrica | Dati usati |
|---|---|---|---|---|
| 1 | Correttezza sul dataset di prova | MergeList dà la classifica giusta nei casi difficili? | classifiche uguali a quelle calcolate a mano | 11 tabelle costruite da noi |
| 2 | Correttezza sul dataset vero | Sui dati reali MergeList dà la stessa top-k del brute force? | top-k identiche / totale | 10k, 100k, completo |
| 3 | Efficienza al variare di \|Q\| | Il tempo cresce se la query ha più valori? | tempo mediano per fascia di \|Q\| | 10k, 100k, completo |
| 4 | Efficienza al variare di k | Chiedere più risultati costa di più? | tempo mediano per k = 1, 5, 10, 20 | 10k, 100k, completo |
| 5 | Costo di lettura | Il tempo dipende da quanti elementi si leggono nell'indice? | tempo rispetto agli elementi letti | 10k, 100k, completo |
| 6 | Scalabilità | Quanto rallenta MergeList se il dataset diventa più grande? | tempo mediano sui tre dataset, stesse query | 10k, 100k, completo |
| 7 | Efficacia | Le colonne trovate sono davvero utili per un join? | % di risultati giudicati sensati | 25 query × primi 5 risultati sul completo |

10k e 100k sono le prime 10.000 e 100.000 tabelle del dataset; "completo" sono tutte le
550.271 tabelle. In tutti gli esperimenti di tempo, ogni query è eseguita 3 volte e si tiene il
**tempo mediano** delle 3 ripetizioni (sezione 3).

### Esperimento 1 – Correttezza sul dataset di prova
- **Obiettivo:** verificare che MergeList dia la classifica giusta nei casi che possono metterlo
  in difficoltà: maiuscole e spazi diversi, valori ripetuti, celle vuote o nulle, numeri,
  pareggi, la colonna che trova sé stessa, query vuota (17 casi, descritti in `data/test/casi.md`).
- **Come:** abbiamo costruito 11 piccole tabelle che contengono questi casi e calcolato **a mano**
  la classifica giusta di 13 query. Poi si confrontano con le risposte giuste sia MergeList sia
  il brute force.
- **Perché anche il brute force:** nell'esperimento 2 il brute force fa da riferimento sui dati
  veri, dove non si può calcolare a mano. Prima di fidarci dobbiamo sapere che **lui stesso** è
  corretto: lo verifichiamo qui, contro le risposte a mano. In più confrontiamo MergeList e brute
  force su 136 combinazioni (ogni colonna come query, k = 1, 3, 5, 10, con e senza esclusione
  della sua tabella).
- **Metrica:** numero di classifiche uguali a quelle attese.
- **Risultato:** tutte uguali (206 controlli superati). File: `tests/test_correctness.py`,
  `data/test/`.

### Esperimento 2 – Correttezza sul dataset vero
- **Obiettivo:** verificare che MergeList resti corretto su dati reali, molto più grandi e
  disordinati delle tabelle di prova.
- **Come:** 150 colonne vere come query (sezione 2), ognuna con k = 1, 5, 10, 20: in tutto 600
  confronti tra la top-k di MergeList e quella del brute force.
- **Metrica:** numero di top-k identiche su 600 (stesse colonne, nello stesso ordine, con lo
  stesso overlap).
- **Dati:** 10k e 100k con il brute force di `src/bruteforce.py`, che tiene in memoria tutte le
  colonne. Sul completo (2,1 milioni di colonne), dove insieme a Lucene la memoria rischiava di non
  bastare, si usa
  una versione **a lettura unica** (in inglese *streaming*: `experiments/correttezza_completo.py`): legge il dataset una volta
  sola, colonna per colonna, e per ogni query tiene solo le 20 colonne migliori. Fa lo stesso
  calcolo con le stesse regole; sul 10k dà gli stessi risultati (600/600).
- **Risultato:** 600/600 su 10k, 100k e completo.

### Esperimento 3 – Efficienza al variare di |Q|
- **Obiettivo:** capire se il tempo di MergeList cresce con il numero di valori della query |Q|.
- **Come:** le 150 query sono divise in 5 fasce di |Q| (3–5, 6–10, 11–25, 26–100, oltre 100), 30
  per fascia. Per ogni query si prende il tempo mediano delle 3 ripetizioni; poi per ogni fascia
  si calcola la mediana dei tempi delle sue 30 query.
- **Metrica:** tempo mediano di MergeList per fascia, in millisecondi. Su 10k e 100k anche il
  tempo del brute force, per confronto.
- **Dati:** 10k, 100k, completo (sul completo il brute force è misurato a parte, vedi sezione 4).

### Esperimento 4 – Efficienza al variare di k
- **Obiettivo:** capire quanto costa chiedere più risultati (k più grande).
- **Come:** le stesse 150 query eseguite con k = 1, 5, 10, 20; tempo mediano delle 3 ripetizioni.
- **Metrica:** tempo mediano di MergeList per ogni valore di k.
- **Cosa ci aspettiamo:** poca differenza, perché le posting list si leggono tutte comunque;
  k decide solo quanti risultati tenere alla fine. Da verificare nei dati.

### Esperimento 5 – Costo di lettura
- **Obiettivo:** capire da cosa dipende davvero il tempo di una query.
- **Come:** per ogni query si conta quanti **elementi** MergeList legge dalle posting list
  (`n_postings_read`, la somma delle lunghezze delle posting list dei valori della query) e lo si
  mette in un grafico contro il tempo.
- **Metrica:** tempo di MergeList rispetto agli elementi letti.
- **Perché:** due query con lo stesso |Q| possono avere costi molto diversi. Un valore comune
  (es. un nome di nazione) compare in decine di migliaia di colonne e ha una posting list
  lunghissima; un valore raro compare in poche. Si registrano anche quante colonne sono a pari
  merito al confine della top-k (`n_tie_candidates`) e di quante colonne MergeList legge i campi
  memorizzati (`n_stored_read`), perché anche i pareggi costano tempo (sezione 5).
- **Dati:** 10k, 100k, completo.

### Esperimento 6 – Scalabilità
- **Obiettivo:** capire quanto rallenta MergeList quando il dataset cresce.
- **Come:** **le stesse 150 query** su 10k, 100k e completo. Poiché le query non cambiano, la
  differenza di tempo dipende solo dalla grandezza del dataset (e quindi delle posting list).
- **Metrica:** tempo mediano di MergeList su ciascun dataset, per fascia di |Q|.
- **Dati:** 10k (35.338 colonne), 100k (377.772), completo (2.122.422).

### Esperimento 7 – Efficacia
- **Obiettivo:** verificare che le colonne trovate siano davvero utili per un join, e non solo
  colonne con molti valori in comune per caso (per esempio due colonne "sì/no" hanno valori in
  comune, ma unirle non ha senso).
- **Come:** 25 query (5 per fascia, seme 42, tra le 150 degli altri esperimenti che sul completo
  hanno almeno un risultato) e, per ognuna, i primi 5 risultati di MergeList sul completo: 120
  risultati (alcune query ne hanno meno di 5). Ogni risultato è giudicato a mano in una di quattro
  categorie: **S** sensato, **D** duplicato (copia della stessa tabella), **C** casuale (valori
  uguali ma significato diverso: omonimi, etichette come ko/tko o yes/no), **I** incerto. Le
  regole sono in `results/efficacia/regole_giudizi.md`.
- **Giudici:** Elena e Antonio, ognuno da solo su tutti i 120 risultati e poi con una revisione
  individuale dei propri giudizi; come terzo giudice, per avere una maggioranza, il modello
  linguistico Claude, che ha visto i giudizi umani e applica le stesse regole. Ai giudici non sono
  mostrati né la posizione in classifica né il numero di valori in comune, per non influenzarli.
- **Metrica:** giudizio finale a maggioranza (almeno 2 su 3, altrimenti I); percentuale di
  risultati per categoria e per fascia di |Q|; risultati sensati tra i primi 1, 3, 5; accordo tra i
  giudici (percentuale e kappa di Cohen).
- **Script:** `experiments/efficacia.py` (`prepara` e `calcola`).

---

## 2. Come sono scelte le query

- **Colonne vere del dataset** usate come query, con **esclusione della loro tabella**
  (scenario reale: "ho questa colonna, con quali tabelle posso fare join?").
- **Scartate le colonne con meno di 3 valori distinti**: colonne tipo "Italia Italia Italia"
  o Sì/No trovano migliaia di colonne a pari merito, e la classifica la decidono solo i pareggi.
  Nel dataset completo circa 280.000 colonne indicizzate hanno un solo valore (statistiche di A).
- **Fasce di \|Q\|** (numero di valori distinti della query): 3–5, 6–10, 11–25, 26–100, oltre 100.
  Scelte guardando la distribuzione dei valori distinti per colonna (mediana 5, media 8,7 sulle
  colonne indicizzate). Senza fasce, un campione casuale sarebbe fatto quasi solo di query piccole.
- **30 query per fascia, 150 in tutto**, estratte **a caso** (per non scegliere senza volerlo
  colonne "belle") con un **seme fisso = 42** (valore arbitrario): chi rilancia lo script ottiene
  le stesse query.
- **Stesse query su tutti e tre i dataset**: le query sono estratte **una volta sola dal campione
  10k** e riusate su 100k e completo. I campioni sono le *prime* N tabelle, quindi ogni colonna del
  10k esiste anche negli indici più grandi. Così, nella scalabilità, cambia solo la dimensione del
  dataset e non le domande.

Candidate per fascia nel 10k: 9.453 / 8.885 / 7.762 / 4.081 / 387.

---

## 3. Parametri e misure

- **k = 1, 5, 10, 20** (README).
- Per MergeList si usa `merge_list_with_stats` (src/mergelist.py), che restituisce anche i **costi**:
  posting list lette, elementi letti, valori della query assenti dall'indice, candidati,
  candidati esclusi, candidati a pari merito al confine della top-k, colonne di cui si leggono i
  campi memorizzati.
- I risultati sono misurati con la versione di MergeList che ordina i pareggi con i **doc values**
  di `col_id` (correzione di B del 9/12, sezione 5), su indici ricostruiti con quella versione.
- Ogni misura è ripetuta **3 volte** e si tiene la **mediana**.
- Prima delle misure, **5 query di riscaldamento** non misurate (le prime chiamate a Java sono
  più lente).
- L'indice si apre **una volta sola** per tutte le query.
- Il **brute force** non dipende da k: si misura una volta per query con k = 20; la top-k per i k
  più piccoli è l'inizio della stessa lista (stesso ordinamento `sort_key`).

---

## 4. Limiti delle misure e come leggerli

Ogni esperimento richiede delle scelte, e ogni scelta ha un prezzo. Qui spieghiamo i limiti di
quello che abbiamo misurato: per ognuno diciamo perché c'è, se avremmo potuto evitarlo e che
effetto ha sui risultati. Nessuno di questi limiti cambia le conclusioni principali (MergeList è
corretto ed è molto più veloce del brute force); servono a leggere i numeri nel modo giusto.

### I tempi sono "a caldo"
Dopo la prima esecuzione, le parti dell'indice usate da una query restano nella memoria veloce del
computer (RAM) e le ripetizioni successive non devono rileggerle dal disco. In più, prima di
misurare facciamo girare 5 query di riscaldamento. I nostri tempi sono quindi quelli di un sistema
già in funzione da un po', che è il caso normale per un motore di ricerca. La primissima ricerca
dopo l'accensione sarebbe più lenta: non l'abbiamo misurata perché dipende soprattutto dal disco
del computer, non da MergeList.

### Il confronto con il brute force è a favore del brute force
Al brute force abbiamo dato un vantaggio: lavora su colonne già caricate in memoria, mentre MergeList
le cerca nell'indice Lucene. Nonostante questo, MergeList è più veloce da circa 12 a 41 volte sul
10k, da circa 80 a 300 volte sul 100k e da circa 370 a 1.450 volte sul completo. Il vantaggio dato al
brute force rende quindi il risultato più solido, non più debole. Il prezzo è che il brute force così
com'è funziona solo se tutto il dataset sta in memoria: sul completo le colonne occupano circa 3 GB.

### Il brute force sul completo è misurato in un programma a parte
Su 10k e 100k brute force e MergeList sono misurati nello stesso programma (`esperimenti.py`). Sul
completo questo avrebbe voluto dire tenere in memoria insieme le 2,1 milioni di colonne e Java
(Lucene), con il rischio di esaurire la memoria. Il brute force sul completo è quindi misurato da
solo, senza avviare Java, con `experiments/bruteforce_completo.py`: stesso `src/bruteforce.py`,
stesse 150 query, stessa esclusione della tabella, mediana di 3 ripetizioni. Per risparmiare
memoria ogni valore uguale è tenuto una volta sola (`sys.intern`): le stringhe sono le stesse, quindi
il risultato non cambia. Le colonne hanno occupato 3,0 GB, con circa 1,5 GB ancora liberi. La
differenza da dichiarare è solo che i due tempi del completo vengono da due programmi diversi, lanciati
uno dopo l'altro lo stesso giorno sullo stesso computer.

La correttezza sul completo è verificata invece con la versione a lettura unica (esperimento 2), che
dà le classifiche ma non il tempo di una singola query: impiega in tutto circa 105 secondi, quasi
tutti per leggere, decomprimere e pulire il file del dataset.

Ecco i tempi, come mediana per fascia di |Q| (fasce 3–5 / 6–10 / 11–25 / 26–100 / oltre 100). Il
brute force non dipende da k; MergeList è con k = 10:

| Dataset | Colonne | Brute force (ms) | MergeList (ms) |
|---|---|---|---|
| 10k | 35.338 | 3,5 / 4,5 / 5,7 / 7,4 / 9,0 | 0,10 / 0,11 / 0,16 / 0,24 / 0,73 |
| 100k | 377.772 | 38,9 / 45,1 / 54,1 / 66,2 / 79,6 | 0,14 / 0,15 / 0,20 / 0,28 / 0,95 |
| completo | 2.122.422 | 211,5 / 266,9 / 326,9 / 412,0 / 491,6 | 0,17 / 0,18 / 0,25 / 0,35 / 1,34 |

Il brute force cresce in proporzione al numero di colonne, perché le confronta tutte: da 10k a 100k
(circa 10,7 volte le colonne) diventa da 9 a 11 volte più lento, da 100k al completo (circa 5,6
volte le colonne) da 5,4 a 6,2 volte più lento. MergeList invece, con un dataset 60 volte più grande
del 10k, passa da 0,10–0,73 ms a 0,17–1,34 ms: resta sotto i 2 ms in tutte le fasce.

### Brute force e MergeList seguono la stessa regola per i pareggi
La regola (overlap decrescente, poi `col_id` crescente) è scritta una volta sola, nella funzione
`sort_key` di `src/mergelist.py`, e il brute force di `src/bruteforce.py` usa proprio quella. Se la
regola fosse sbagliata, sbaglierebbero tutti e due allo stesso modo e il confronto non se ne
accorgerebbe. Per questo abbiamo due controlli indipendenti: sulle tabelle di prova l'ordine
giusto, pareggi compresi, è stato calcolato a mano; e lo script a lettura unica usato sul completo
non usa `sort_key`, ordina per conto suo, e dà comunque gli stessi risultati. In più MergeList, dopo
la correzione dei pareggi, non usa più `sort_key` per ordinare ma l'ordine dei doc values: anche
qui due codici diversi danno le stesse classifiche.

### Le query vengono dalle prime 10.000 tabelle
Le stesse 150 query servono su tutti e tre i dataset, quindi dovevano esistere anche nel più
piccolo: per questo sono state scelte dal 10k. Le statistiche di A mostrano però che le prime
10.000 tabelle sono un po' diverse dal resto (per esempio hanno meno celle vuote). Le nostre
query sono quindi un buon campione per confrontare i tre dataset tra loro, ma non un campione
perfetto di tutto il dataset. Era un compromesso voluto: scegliere le query dal completo avrebbe
reso impossibile il confronto di scalabilità a parità di query.

### Le fasce hanno tutte 30 query, ma non sono ugualmente frequenti
Abbiamo preso 30 query per ogni fascia di |Q| per poter dire qualcosa anche sulle query grandi.
Nel dataset però le colonne grandi sono rare (nel 10k 387 colonne con più di 100 valori, contro
9.453 con 3–5 valori). Le query grandi sono quindi sovra-rappresentate: va bene per confrontare
le fasce tra loro, ma un tempo medio su tutte le 150 query insieme non sarebbe il tempo di una
query tipica. Per questo presentiamo i tempi sempre fascia per fascia.

### La soglia di 3 valori
Abbiamo escluso dalle query le colonne con 1 o 2 valori diversi, perché trovano migliaia di
colonne a pari merito e la classifica la decidono solo i pareggi (l'abbiamo visto anche con
colonne da 3 valori: q017 ha 1.427 candidate su 1.428 a pari merito). Colonne con pochi valori
molto generici (per esempio maschio/femmina con qualche variante) superano comunque il filtro e
possono dare join poco sensati: lo verifichiamo nell'esperimento di efficacia.

### L'efficacia è un giudizio soggettivo
Decidere se un join "ha senso" non ha una risposta unica: l'accordo tra i due giudici umani, dopo
la revisione, è del 64% (kappa di Cohen 0,38, accordo discreto). Il disaccordo più frequente è su
liste che contengono le stesse entità (per esempio gli stessi attori o le stesse case di
videogiochi in tabelle di argomento diverso): per uno è sensato, per l'altro casuale. Inoltre il
risultato finale dipende molto dal terzo giudice: con i soli due giudici umani, mettendo "incerto"
dove non sono d'accordo, i sensati sarebbero il 22% e gli incerti il 36% (invece di 54% e 2%). Il
campione è piccolo (120 risultati) e le percentuali per fascia si basano su 21–25 risultati
ciascuna: vanno lette come indicazioni, non come misure precise.

### Un solo computer
Tutte le misure sono fatte sullo stesso computer (MacBook Air, Docker con 8 GiB). Su un'altra
macchina i tempi assoluti sarebbero diversi, e anche sullo stesso computer possono cambiare da un
giorno all'altro (B ha misurato differenze fino a 2× nell'indicizzazione). Per questo i lanci su
10k, 100k e completo sono stati fatti lo stesso giorno, uno dopo l'altro, senza riavviare né il
computer né Docker: i confronti tra i tre dataset sono quindi fatti nelle stesse condizioni.

---

## 5. Risultati

Tutti i numeri sono del 10/12, misurati nella stessa sessione con la versione finale di MergeList
(pareggi ordinati con i doc values).

| Dataset | Colonne con valori | Top-k identiche al brute force | MergeList, mediana per fascia (k = 10) |
|---|---|---|---|
| 10k | 35.338 | 600 / 600 | 0,10 / 0,11 / 0,16 / 0,24 / 0,73 ms |
| 100k | 377.772 | 600 / 600 | 0,14 / 0,15 / 0,20 / 0,28 / 0,95 ms |
| completo | 2.122.422 | 600 / 600 (brute force a lettura unica, vedi esperimento 2) | 0,17 / 0,18 / 0,25 / 0,35 / 1,34 ms |

Sul 10k e sul 100k la correttezza è verificata con tutti e due i metodi (brute force in memoria e a
lettura unica), sempre 600/600.

MergeList contro brute force (mediane per fascia; MergeList con k = 10): MergeList è più veloce da
circa 12 a 41 volte sul 10k, da circa 80 a 300 volte sul 100k e da circa 370 a 1.450 volte sul
completo. Il vantaggio cresce con il dataset; è più piccolo per le query con più di 100 valori,
che fanno leggere a MergeList più posting list.

### Le query lente e la correzione dei pareggi
Nella prima misura (9/12) sul completo 12 query su 150 superavano i 10 ms, per due motivi diversi:
- **valori molto comuni**: posting list lunghissime, quindi tanti elementi letti (q032: 6 valori,
  616.365 elementi letti);
- **migliaia di colonne a pari merito al confine della top-k**: per ordinarle per `col_id`
  MergeList leggeva i campi memorizzati di ognuna, circa 8 microsecondi l'una (q017: 1.446
  elementi letti ma 1.427 colonne lette per i pareggi, 11 ms).

Il secondo problema è stato corretto da B: il `col_id` è salvato anche come **doc values**, un
numero d'ordine che ha lo stesso ordine della stringa e si legge molto più in fretta; i campi
memorizzati si leggono solo per i k risultati finali. Le classifiche non cambiano (600/600 su tutti
e tre i dataset con la nuova versione), l'indice cresce del 3% circa.

| | Prima (9/12) | Dopo (10/12) |
|---|---|---|
| Tempo totale delle 600 misure sul completo | 2.245 ms | 1.387 ms (−38%) |
| Tempo totale sul 100k / sul 10k | 601 / 219 ms | 421 / 197 ms |
| Query sopra i 10 ms sul completo | 12 | 6 |
| q017 (k = 20) | 11,4 ms | 0,9 ms |
| q032 (k = 20) | 312 ms | 93 ms |
| Colonne di cui si leggono i campi memorizzati | fino a 34.330 | al massimo k (20) |

Il guadagno cresce con il dataset (−10% circa sul 10k, −30% sul 100k, −38% sul completo), perché più
colonne ci sono, più sono i pareggi. Le 6 query ancora sopra i 10 ms leggono tutte da 92.000 a
616.000 elementi: è il costo proprio di MergeList, che deve scorrere le posting list intere, e non
dipende dai pareggi. Quindi il tempo dipende soprattutto da quanti elementi si leggono, non da |Q|
da solo (esperimento 5).

### Efficacia
Giudizio finale a maggioranza dei tre giudici sui 120 risultati (25 query, primi 5 risultati sul
completo):

| Fascia di \|Q\| | Risultati | Sensati | Duplicati | Casuali | Incerti |
|---|---|---|---|---|---|
| 3-5 | 24 | 58% | 8% | 33% | 0% |
| 6-10 | 21 | 48% | 5% | 48% | 0% |
| 11-25 | 25 | 48% | 4% | 48% | 0% |
| 26-100 | 25 | 56% | 0% | 36% | 8% |
| >100 | 25 | 60% | 4% | 32% | 4% |
| **tutte** | **120** | **54%** | **4%** | **39%** | **2%** |

Risultati sensati tra i primi 1, 3, 5: 13/25 (52%), 40/73 (55%), 65/120 (54%). Solo 3 risultati
su 120 non hanno una maggioranza.

Circa metà dei join trovati ha senso, in tutte le fasce. Il 39% è casuale: colonne che
condividono valori uguali con significato diverso (omonimi, nomi propri comuni, etichette come
ko/tko). È il limite di un metodo che guarda solo l'uguaglianza dei valori e non il loro
significato: MergeList trova esattamente le colonne con più valori in comune (esperimenti 1 e 2),
ma "più valori in comune" non vuol dire sempre "join utile". Accordo tra i giudici: Elena–Antonio
64% (kappa 0,38), Elena–Claude 73% (0,53), Antonio–Claude 62% (0,37).