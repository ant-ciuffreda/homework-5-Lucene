# Motivazione delle scelte degli esperimenti 

Questo file descrive **cosa misura ogni esperimento, come e perché**. È il riferimento per la
tabella "obiettivo / metrica / risultato" richiesta dalla consegna (slide 3: *"una descrizione
chiara e precisa di obiettivi e metriche di ciascun esperimento"*) e per la relazione.

File usati (i comandi per rifare gli esperimenti sono scritti in cima a ciascuno script):

| File | Cosa contiene |
|---|---|
| `experiments/esperimenti.py` | script degli esperimenti di tempo e di correttezza su 10k e 100k |
| `experiments/correttezza_completo.py` | script della correttezza sul dataset completo |
| `results/query_esperimenti.json` | le 150 query usate in tutti gli esperimenti |
| `results/esperimenti_<10k\|100k\|completo>.csv` | tempi e costi di ogni query, per ogni k |
| `results/correttezza_<10k\|completo>.csv` | esito del confronto con il brute force sul completo (e la prova sul 10k) |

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
| 7 | Efficacia | Le colonne trovate sono davvero utili per un join? | % di risultati giudicati sensati | sottoinsieme di query (da fare) |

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
  colonne. Sul completo (2,1 milioni di colonne) la memoria rischia di non bastare, quindi si usa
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
- **Dati:** 10k, 100k, completo (il brute force solo su 10k e 100k).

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
  lunghissima; un valore raro compare in poche. Si registra anche quante colonne pari merito
  MergeList deve leggere per decidere i pareggi (`n_stored_read`), perché anche questo costa tempo.
- **Dati:** 10k, 100k, completo.

### Esperimento 6 – Scalabilità
- **Obiettivo:** capire quanto rallenta MergeList quando il dataset cresce.
- **Come:** **le stesse 150 query** su 10k, 100k e completo. Poiché le query non cambiano, la
  differenza di tempo dipende solo dalla grandezza del dataset (e quindi delle posting list).
- **Metrica:** tempo mediano di MergeList su ciascun dataset, per fascia di |Q|.
- **Dati:** 10k (35.338 colonne), 100k (377.772), completo (2.122.422).

### Esperimento 7 – Efficacia (da fare)
- **Obiettivo:** verificare che le colonne trovate siano davvero utili per un join, e non solo
  colonne con molti valori in comune per caso (per esempio due colonne "sì/no" hanno valori in
  comune, ma unirle non ha senso).
- **Come:** per alcune query per fascia si guardano a mano i primi 5 risultati (nome della
  colonna, pagina Wikipedia della tabella, valori in comune) e si giudica ognuno "sensato",
  "per caso" o "incerto".
- **Metrica:** percentuale di risultati sensati, per fascia di |Q|.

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
- Per MergeList si usa `merge_list_with_stats` (ruolo B), che restituisce anche i **costi**:
  posting list lette, elementi letti, valori della query assenti dall'indice, candidati,
  candidati esclusi, colonne lette per i pareggi.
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
le cerca nell'indice Lucene. Nonostante questo, sul 100k MergeList è da circa 70 a circa 300 volte più
veloce. Il vantaggio dato al brute force rende quindi il risultato più solido, non più debole.
Il prezzo è che il brute force così com'è funziona solo se tutto il dataset sta in memoria.

### Sul dataset completo non c'è il tempo del brute force
Sul completo (2,1 milioni di colonne) caricare tutto in memoria era rischioso. Per la correttezza
abbiamo quindi usato una versione del brute force che legge il dataset una volta sola e calcola le
classifiche di tutte le 150 query insieme: ha confermato 600/600, ma non può dare il tempo di una
singola query. Questa versione ha impiegato in tutto 105 secondi, ma quasi tutto quel tempo serve a
leggere, decomprimere e pulire il file del dataset: diviso per 150 query non darebbe il tempo del
brute force, e quindi non lo usiamo come tale.

MergeList invece è stato misurato su tutti e tre i dataset. Ecco i tempi, come mediana per fascia
di |Q| (fasce 3–5 / 6–10 / 11–25 / 26–100 / oltre 100), con k = 10:

| Dataset | Colonne | Brute force (ms) | MergeList (ms) |
|---|---|---|---|
| 10k | 35.338 | 3,6 / 4,5 / 5,9 / 7,2 / 8,9 | 0,08 / 0,09 / 0,14 / 0,26 / 0,81 |
| 100k | 377.772 | 38,6 / 45,1 / 54,1 / 66,4 / 80,3 | 0,17 / 0,15 / 0,31 / 0,35 / 1,13 |
| completo | 2.122.422 | non misurato (stima: circa 220 / 250 / 300 / 370 / 450) | 0,25 / 0,25 / 0,44 / 0,47 / 1,82 |

Passando da 10k a 100k (circa 10,7 volte le colonne) il brute force è diventato da 9 a 11 volte
più lento: cresce in proporzione al numero di colonne, perché le confronta tutte. La stima per il
completo (circa 5,6 volte le colonne del 100k) è ottenuta proprio così, moltiplicando i tempi del
100k per 5,6: è una **stima**, non una misura. MergeList invece, con un dataset 60 volte più grande
del 10k, passa da 0,08–0,81 ms a 0,25–1,82 ms: resta sotto i 2 ms in tutte le fasce.

### Brute force e MergeList usano la stessa regola per i pareggi
Il brute force di `src/bruteforce.py` ordina i risultati con la stessa funzione di MergeList
(`sort_key`: overlap decrescente, poi `col_id` crescente). Se quella regola fosse sbagliata,
sbaglierebbero tutti e due allo stesso modo e il confronto non se ne accorgerebbe. Per questo
abbiamo due controlli indipendenti: sulle tabelle di prova l'ordine giusto, pareggi compresi, è
stato calcolato a mano; e lo script a lettura unica usato sul completo non usa `sort_key`, ordina per
conto suo, e dà comunque gli stessi risultati.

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

### Un solo computer
Tutte le misure sono fatte sullo stesso computer (MacBook Air, Docker con 8 GiB). Su un'altra
macchina i tempi assoluti sarebbero diversi, e anche sullo stesso computer possono cambiare da un
giorno all'altro (B ha misurato differenze fino a 2× nell'indicizzazione). Per questo i lanci su
10k, 100k e completo sono stati fatti lo stesso giorno, uno dopo l'altro, senza riavviare né il
computer né Docker: i confronti tra i tre dataset sono quindi fatti nelle stesse condizioni.

---

## 5. Risultati

| Dataset | Colonne con valori | Top-k identiche al brute force | MergeList, mediana per fascia (k = 10) |
|---|---|---|---|
| 10k | 35.338 | 600 / 600 | 0,08 / 0,09 / 0,14 / 0,26 / 0,81 ms |
| 100k | 377.772 | 600 / 600 | 0,17 / 0,15 / 0,31 / 0,35 / 1,13 ms |
| completo | 2.122.422 | 600 / 600 (brute force a lettura unica, vedi esperimento 2) | 0,25 / 0,25 / 0,44 / 0,47 / 1,82 ms |

Mediane con k = 10 sul 100k: MergeList da 0,15 a 1,13 ms, brute force da 39 a 80 ms
(MergeList da ~70 a ~300 volte più veloce, a seconda della fascia).

Sul completo 12 query su 150 superano i 10 ms (massimo 312 ms), per due motivi diversi:
- **valori molto comuni**: posting list lunghe, quindi tanti elementi letti
  (es. q032: 6 valori, 616.365 elementi letti, 312 ms);
- **migliaia di pareggi al confine della top-k**: per ordinarli per `col_id` MergeList legge
  il campo memorizzato di ogni colonna pari merito (es. q017: 1.446 elementi letti ma 1.427
  letture per i pareggi, 11 ms).

Quindi il tempo dipende da quanti elementi si leggono e dai pareggi, non da |Q| da solo
(esperimento 5).