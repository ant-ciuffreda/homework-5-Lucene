"""Demo web di MergeList (Streamlit): una barra di ricerca per i valori di una colonna query.

Che cosa fa
    1. l'utente scrive dei valori separati da virgole, per esempio  rome, milan, turin, naples;
    2. ogni valore passa da normalize_value, come nel loader: indice e query sono scritti
       nello stesso modo;
    3. se un valore NON è nell'indice (0 colonne lo contengono) Lucene cerca i valori più
       simili (DirectSpellChecker, al massimo 2 caratteri di differenza) e la pagina mostra
       "Forse stavi cercando: ...": cliccando, il valore nella barra viene sostituito;
    4. MergeList (merge_list_with_stats) conta le colonne con almeno un valore in comune e
       misura il tempo (con k = 10); una seconda chiamata prende i primi 500 risultati, su
       cui si applicano i filtri (tipo di colonna, ordine, valori in comune minimi
       e, in "Altri filtri", parola nel titolo, una colonna per pagina, colonne con nome,
       dimensione, pagine escluse);
    5. ogni risultato è una scheda: pagina Wikipedia, colonna, valori in comune evidenziati,
       colonne che un join aggiungerebbe; in "Come funziona" il costo della query.
    6. ogni ricerca finisce nella cronologia (barra laterale, file demo/cronologia.jsonl, da
       non mettere su GitHub): una riga con i valori cercati, la freccia apre le tabelle
       trovate allora, "Cerca di nuovo" rimette la query nella barra, "Elimina" la toglie
       dalla cronologia.
    I termini tecnici sono solo nella sezione "Come funziona": il resto lo spiega a voce chi
    presenta.

Uso (nel terminale del container, dalla radice del repo):
    streamlit run demo/web_app.py
    poi aprire http://localhost:8501 (VS Code inoltra la porta 8501 da solo).
    Indice: di default indexes/tables (completo); si cambia dalla barra laterale.
    Titoli delle pagine: demo/titoli.tsv, creato una volta con  python -m demo.titoli

Nota su Lucene e Streamlit: Streamlit esegue ogni sessione (ogni scheda del browser) su un
thread diverso; ogni thread deve agganciarsi alla JVM prima di usare Lucene. Per questo lo
script chiama lucene_env.init() a ogni esecuzione e ogni funzione che usa Lucene lo richiama.
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from urllib.parse import quote

# streamlit aggiunge al percorso la cartella dello script (demo/), non la radice del repo
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RADICE not in sys.path:
    sys.path.insert(0, RADICE)

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src import lucene_env  # noqa: E402
from src.indexer import (FIELD_COL_ID, FIELD_COL_NAME, FIELD_N_VALUES,  # noqa: E402
                         FIELD_TABLE_ID, FIELD_VAL)  # noqa: E402
from src.loader import normalize_value  # noqa: E402
from src.mergelist import merge_list_with_stats  # noqa: E402

INDICE_DEFAULT = "indexes/tables"
CARTELLA_INDICI = "indexes"
FILE_TITOLI = "demo/titoli.tsv"
MAX_MODIFICHE = 2      # caratteri diversi ammessi in un suggerimento (massimo di Lucene: 2)
PREFISSO_FISSO = 1     # primi caratteri che devono essere giusti (0 = più lento ma più tollerante)
FILE_CRONOLOGIA = "demo/cronologia.jsonl"  # ricerche fatte (una riga JSON per ricerca)
VOCI_IN_CRONOLOGIA = 30     # ricerche mostrate nella cronologia, dalla più recente
RISULTATI_INIZIALI = 10      # risultati mostrati e k della misura del tempo
PASSO_RISULTATI = 10         # quanti in più con "Mostra altri"
CANDIDATI_PER_FILTRI = 500   # risultati chiesti a MergeList su cui si applicano i filtri
ORDINI = ["Valori in comune", "Quota della colonna coperta"]
SENZA_NOME = "(senza nome)"


# --------------------------------------------------------------------------- formattazione
def numero(n):
    """2122422 -> '2.122.422'."""
    return f"{n:,}".replace(",", ".")


def millisecondi(secondi):
    """0.00123 -> '1,23 ms'."""
    return f"{1000 * secondi:.2f}".replace(".", ",") + " ms"


# --------------------------------------------------------------------------- risorse condivise
def indici_disponibili():
    """Cartelle in indexes/ che contengono un indice Lucene (file segments_*)."""
    if not os.path.isdir(CARTELLA_INDICI):
        return []
    trovati = []
    for nome in sorted(os.listdir(CARTELLA_INDICI)):
        percorso = os.path.join(CARTELLA_INDICI, nome)
        if os.path.isdir(percorso) and any(f.startswith("segments") for f in os.listdir(percorso)):
            trovati.append(percorso)
    return trovati


@st.cache_resource(show_spinner="Apro l'indice Lucene...")
def apri_indice(percorso):
    """Reader aperto UNA volta per tutto il server e condiviso tra le sessioni
    (un IndexReader di Lucene si può usare da più thread insieme)."""
    lucene_env.init()
    from java.nio.file import Paths
    from org.apache.lucene.index import DirectoryReader
    from org.apache.lucene.store import FSDirectory
    return DirectoryReader.open(FSDirectory.open(Paths.get(percorso)))


@st.cache_resource(show_spinner="Carico i titoli delle pagine...")
def carica_titoli(percorso=FILE_TITOLI):
    """identificativo della tabella -> titolo della pagina ({} se il file non c'è)."""
    titoli = {}
    try:
        with open(percorso, encoding="utf-8") as f:
            for riga in f:
                tid, _, titolo = riga.rstrip("\n").partition("\t")
                if titolo:
                    titoli[tid] = titolo
    except FileNotFoundError:
        pass
    return titoli


@st.cache_resource
def correttore():
    """DirectSpellChecker di Lucene: cerca i suggerimenti direttamente tra i termini del campo
    'val' dell'indice, senza un indice a parte. None se il modulo spell non è disponibile."""
    lucene_env.init()
    try:
        from org.apache.lucene.search.spell import DirectSpellChecker
    except ImportError:
        return None
    spell = DirectSpellChecker()
    spell.setMaxEdits(MAX_MODIFICHE)
    spell.setMinPrefix(PREFISSO_FISSO)
    spell.setMinQueryLength(3)   # sotto i 3 caratteri i suggerimenti sono quasi casuali
    return spell


# --------------------------------------------------------------------------- query e refusi
def colonne_con(reader, valore):
    """In quante colonne compare il valore (lunghezza della sua posting list)."""
    lucene_env.init()
    from org.apache.lucene.index import Term
    return reader.docFreq(Term(FIELD_VAL, valore))


def suggerimenti(reader, valore, quanti=3):
    """Valori dell'indice simili a `valore`, dal più probabile: [(valore, colonne), ...]."""
    lucene_env.init()
    spell = correttore()
    if spell is not None:
        from org.apache.lucene.index import Term
        from org.apache.lucene.search.spell import SuggestMode
        parole = spell.suggestSimilar(Term(FIELD_VAL, valore), quanti, reader,
                                      SuggestMode.SUGGEST_WHEN_NOT_IN_INDEX)
        return [(str(p.string), int(p.freq)) for p in parole]
    return _suggerimenti_fuzzy(reader, valore, quanti)


def _suggerimenti_fuzzy(reader, valore, quanti):
    """Ripiego senza il modulo spell: FuzzyTermsEnum (nel core di Lucene) elenca i termini a
    distanza <= MAX_MODIFICHE; si ordinano per distanza e poi per numero di colonne."""
    from org.apache.lucene.index import MultiTerms, Term
    from org.apache.lucene.search import FuzzyTermsEnum
    terms = MultiTerms.getTerms(reader, FIELD_VAL)
    if terms is None or len(valore) < 3:
        return []
    enum = FuzzyTermsEnum(terms, Term(FIELD_VAL, valore), MAX_MODIFICHE, PREFISSO_FISSO, True)
    candidati = []
    termine = enum.next()
    while termine is not None and len(candidati) < 500:
        testo = termine.utf8ToString()
        candidati.append((_distanza(valore, testo), -enum.docFreq(), testo))
        termine = enum.next()
    candidati.sort()
    return [(testo, -meno_freq) for _, meno_freq, testo in candidati[:quanti]]


def _distanza(a, b):
    """Distanza di Levenshtein (numero minimo di caratteri da cambiare, togliere o aggiungere)."""
    riga = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        nuova = [i]
        for j, cb in enumerate(b, start=1):
            nuova.append(min(riga[j] + 1, nuova[j - 1] + 1, riga[j - 1] + (ca != cb)))
        riga = nuova
    return riga[-1]


def analizza_query(reader, testo):
    """Divide la barra di ricerca in valori e controlla ognuno.

    Restituisce una lista di dict, uno per pezzo scritto dall'utente, nell'ordine della barra:
        scritto       il testo come l'ha scritto l'utente
        valore        il valore normalizzato (None se la normalizzazione lo scarta)
        colonne       in quante colonne compare (0 = assente dall'indice)
        suggerimenti  [(valore, colonne)] solo se il valore è assente
    """
    pezzi = []
    for scritto in testo.split(","):
        scritto = scritto.strip()
        if not scritto:
            continue
        valore = normalize_value(scritto)
        pezzo = {"scritto": scritto, "valore": valore, "colonne": 0, "suggerimenti": []}
        if valore is not None:
            pezzo["colonne"] = colonne_con(reader, valore)
            if pezzo["colonne"] == 0:
                pezzo["suggerimenti"] = suggerimenti(reader, valore)
        pezzi.append(pezzo)
    return pezzi


def sostituisci(posizione, nuovo):
    """Callback del pulsante "Forse stavi cercando": cambia il pezzo `posizione` della barra.

    Gira PRIMA che la pagina venga ridisegnata, quindi la barra mostra già il valore corretto."""
    pezzi = [p.strip() for p in st.session_state.query.split(",") if p.strip()]
    if 0 <= posizione < len(pezzi):
        pezzi[posizione] = nuovo
    st.session_state.query = ", ".join(pezzi)


def carica_query(testo):
    """Callback di "Cerca di nuovo" nella cronologia: rimette la query nella barra."""
    st.session_state.query = testo


# --------------------------------------------------------------------------- cronologia
def leggi_cronologia():
    """Ricerche salvate, dalla più recente ([] se il file non c'è)."""
    voci = []
    try:
        with open(FILE_CRONOLOGIA, encoding="utf-8") as f:
            for riga in f:
                try:
                    voci.append(json.loads(riga))
                except json.JSONDecodeError:
                    continue  # riga rovinata: si salta
    except FileNotFoundError:
        pass
    return voci[::-1]


def registra_ricerca(percorso, valori, trovate, secondi, risultati, titoli):
    """Aggiunge una ricerca al file della cronologia (solo se è diversa dall'ultima registrata
    in questa sessione: cambiare un filtro non è una nuova ricerca). Se la stessa ricerca è già
    in cronologia, viene spostata in cima con i risultati e l'ora nuovi."""
    chiave = [percorso, valori]
    if st.session_state.get("ultima_registrata") == chiave:
        return
    st.session_state.ultima_registrata = chiave
    voce = {
        "quando": datetime.now().strftime("%d/%m %H:%M"),
        "indice": percorso,
        "valori": valori,
        "trovate": trovate,
        "ms": round(1000 * secondi, 3),
        "risultati": [{"pagina": titoli.get(r.table_id, r.table_id), "colonna": r.col_name,
                       "overlap": r.overlap} for r in risultati],
    }
    # la stessa ricerca fatta di nuovo sale in cima invece di comparire due volte
    vecchie = [v for v in leggi_cronologia()[::-1]
               if [v.get("indice"), v.get("valori")] != chiave]
    with open(FILE_CRONOLOGIA, "w", encoding="utf-8") as f:
        for v in vecchie + [voce]:
            f.write(json.dumps(v, ensure_ascii=False) + "\n")


def svuota_cronologia():
    """Cancella tutte le ricerche. La ricerca ancora nella barra non viene registrata di nuovo
    finché non la cambi (ultima_registrata resta com'è)."""
    open(FILE_CRONOLOGIA, "w", encoding="utf-8").close()


def elimina_voce(indice, valori):
    """Cancella dalla cronologia una sola ricerca (stesso indice e stessi valori)."""
    rimaste = [v for v in leggi_cronologia()[::-1]
               if [v.get("indice"), v.get("valori")] != [indice, valori]]
    with open(FILE_CRONOLOGIA, "w", encoding="utf-8") as f:
        for v in rimaste:
            f.write(json.dumps(v, ensure_ascii=False) + "\n")


def disegna_cronologia():
    """Una riga per ricerca con i valori cercati; la freccia apre le tabelle trovate allora."""
    st.header("Cronologia")
    voci = leggi_cronologia()
    if not voci:
        st.caption("Le ricerche che fai compariranno qui.")
        return
    for n, voce in enumerate(voci[:VOCI_IN_CRONOLOGIA]):
        valori = voce.get("valori", [])
        with st.expander(", ".join(valori)):
            ms = f"{voce.get('ms', 0):.2f}".replace(".", ",")
            st.caption(f"{voce.get('quando', '')} · {voce.get('indice', '')} · "
                       f"{numero(voce.get('trovate', 0))} colonne in {ms} ms")
            righe = []
            for pos, r in enumerate(voce.get("risultati", []), start=1):
                righe.append(f"{pos}. **{r['pagina']}** · «{r['colonna'] or 'senza nome'}» · "
                             f"{r['overlap']} su {len(valori)}")
            st.markdown("\n".join(righe) if righe else "Nessuna tabella trovata.")
            b1, b2 = st.columns(2)
            b1.button("Cerca di nuovo", key=f"cron-{n}", on_click=carica_query,
                      args=(", ".join(valori),), width="stretch")
            b2.button("Elimina", key=f"elimina-{n}", on_click=elimina_voce,
                      args=(voce.get("indice"), valori), width="stretch")
    st.button("Svuota cronologia", on_click=svuota_cronologia)


# --------------------------------------------------------------------------- dati dei risultati
def info_colonne(reader, risultati, valori):
    """Per ogni risultato: doc id interno, numero di valori della colonna, valori della query che
    contiene. Fuori dal tempo misurato di MergeList: serve solo alla pagina.

    I valori in comune si trovano scorrendo la posting list di ogni valore della query con
    advance() fino ai doc id dei risultati (in ordine crescente, come vuole Lucene)."""
    lucene_env.init()
    from org.apache.lucene.index import MultiTerms
    from org.apache.lucene.util import BytesRef
    from src.mergelist import _doc_ids

    stored = reader.storedFields()
    doc_di = {}
    for r in risultati:
        ids = _doc_ids(reader, FIELD_COL_ID, r.col_id)
        if ids:
            doc_di[r.col_id] = ids[0]
    ordinati = sorted(doc_di.values())
    in_comune = {d: [] for d in ordinati}
    for v in valori:
        postings = MultiTerms.getTermPostingsEnum(reader, FIELD_VAL, BytesRef(v))
        if postings is None:
            continue
        attuale = -1
        for d in ordinati:
            if attuale < d:
                attuale = postings.advance(d)
            if attuale == d:
                in_comune[d].append(v)
    info = {}
    for col_id, d in doc_di.items():
        campo = stored.document(d).get(FIELD_N_VALUES)
        info[col_id] = {"doc": d, "comuni": in_comune.get(d, []),
                        "n_valori": int(campo) if campo is not None else 0}
    return info


def altre_colonne(reader, table_id, col_id, massimo=8):
    """Nomi delle altre colonne della stessa tabella: sono quelle che un join aggiungerebbe."""
    lucene_env.init()
    from src.mergelist import _doc_ids

    stored = reader.storedFields()
    nomi, senza_nome = [], 0
    for d in _doc_ids(reader, FIELD_TABLE_ID, table_id):
        doc = stored.document(d)
        if str(doc.get(FIELD_COL_ID)) == col_id:
            continue
        nome = str(doc.get(FIELD_COL_NAME) or "").strip()
        if nome:
            nomi.append(nome)
        else:
            senza_nome += 1
    return nomi[:massimo], max(0, len(nomi) - massimo) + senza_nome


def link_wikipedia(titolo):
    return "https://en.wikipedia.org/wiki/" + quote(titolo.replace(" ", "_")) if titolo else None


def tipo_colonna(nome):
    """Nome della colonna ripulito, per raggruppare nomi quasi uguali nel filtro "Tipo di
    colonna": minuscole, tolto il testo tra parentesi ("Population (2010)" -> "population"),
    tolta la punteggiatura ai lati, spazi ridotti. Colonna senza nome -> "(senza nome)"."""
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", (nome or "").lower())
    t = " ".join(t.split()).strip(" .,:;-–*")
    return t or SENZA_NOME


def applica_filtri(risultati, info, titoli, filtri):
    """Filtra e ordina i risultati di MergeList secondo le scelte dell'utente."""
    tenuti = []
    for r in risultati:
        dati = info.get(r.col_id)
        if dati is None:
            continue
        titolo = titoli.get(r.table_id, "")
        if r.overlap < filtri["minimo"]:
            continue
        if filtri["parola"] and filtri["parola"].lower() not in titolo.lower():
            continue
        if filtri["tipi"] and tipo_colonna(r.col_name) not in filtri["tipi"]:
            continue
        if filtri["solo_con_nome"] and not (r.col_name or "").strip():
            continue
        if dati["n_valori"] < filtri["dim_min"]:
            continue
        if filtri["dim_max"] and dati["n_valori"] > filtri["dim_max"]:  # 0 = nessun limite
            continue
        if r.table_id in filtri["escluse"]:
            continue
        tenuti.append(r)
    if filtri["ordine"] == ORDINI[1]:  # quota della colonna coperta: premia le colonne piccole
        tenuti.sort(key=lambda r: (-r.overlap / max(1, info[r.col_id]["n_valori"]),
                                   -r.overlap, r.col_id))
    if filtri["una_per_pagina"]:
        visti, unici = set(), []
        for r in tenuti:
            if r.table_id not in visti:
                visti.add(r.table_id)
                unici.append(r)
        tenuti = unici
    return tenuti


def valori_nella_barra():
    """Quanti valori distinti ci sono nella barra dopo la pulizia (anche se assenti
    dall'indice): è il massimo sensato per "Valori in comune: almeno"."""
    valori = {normalize_value(p.strip()) for p in st.session_state.get("query", "").split(",")
              if p.strip()}
    valori.discard(None)
    return len(valori)


def disegna_filtri():
    """Filtri sotto la barra di ricerca, visibili sempre (anche prima di cercare).

    Non dipendono dai risultati, così restano al loro posto e mantengono il valore scelto;
    solo l'elenco "Escludi pagine" dipende dalla ricerca e viene riempito dopo (slot)."""
    f1, f2, f3 = st.columns(3)
    slot_tipi = f1.empty()  # riempito dopo la ricerca: le opzioni vengono dai risultati
    ordine = f2.selectbox("Ordina per", ORDINI, key="f_ordine")
    massimo = max(1, valori_nella_barra())
    if "f_minimo" not in st.session_state:
        st.session_state.f_minimo = 1
    elif st.session_state.f_minimo > massimo:  # nella barra ci sono meno valori di prima
        st.session_state.f_minimo = massimo
    minimo = f3.number_input(f"Valori in comune: almeno (max {massimo})", min_value=1,
                             max_value=massimo, step=1, key="f_minimo")
    with st.expander("Altri filtri"):
        parola = st.text_input("Parola nel titolo della pagina", placeholder="es. cities",
                               key="f_parola")
        una_per_pagina = st.checkbox("Una sola colonna per pagina", key="f_una")
        solo_con_nome = st.checkbox("Solo colonne con un nome", key="f_nome")
        d1, d2 = st.columns(2)
        dim_min = d1.number_input("Valori della colonna: almeno", min_value=0, value=0,
                                  step=1, key="f_dim_min")
        dim_max = d2.number_input("Valori della colonna: al massimo (0 = nessun limite)",
                                  min_value=0, value=0, step=1, key="f_dim_max")
        slot_pagine = st.empty()
    filtri = {"tipi": set(), "parola": parola.strip(), "ordine": ordine,
              "minimo": int(minimo), "una_per_pagina": una_per_pagina,
              "solo_con_nome": solo_con_nome, "dim_min": int(dim_min), "dim_max": int(dim_max),
              "escluse": set()}
    return filtri, {"tipi": slot_tipi, "pagine": slot_pagine}


def escludi_pagine(slot, pagine):
    """Elenco a scelta multipla delle pagine trovate. Le pagine già escluse restano tra le
    opzioni anche se una nuova ricerca non le trova (altrimenti Streamlit dà errore)."""
    if "f_escluse" in st.session_state:
        for tid in st.session_state.f_escluse:
            pagine.setdefault(tid, st.session_state.get("nomi_escluse", {}).get(tid, tid))
    st.session_state.nomi_escluse = dict(pagine)
    return slot.multiselect("Escludi pagine", options=list(pagine),
                            format_func=lambda tid: pagine.get(tid, tid), key="f_escluse",
                            disabled=not pagine, placeholder="Scegli le pagine da togliere")


def scegli_tipi(slot, candidati):
    """Filtro "Tipo di colonna": i nomi (ripuliti) delle colonne trovate, dal più frequente,
    con quante volte compaiono. Si possono scegliere più nomi (es. city e town)."""
    conteggi = {}
    for r in candidati:
        t = tipo_colonna(r.col_name)
        conteggi[t] = conteggi.get(t, 0) + 1
    for t in st.session_state.get("f_tipi", []):  # scelte di una ricerca precedente
        conteggi.setdefault(t, 0)
    opzioni = sorted(conteggi, key=lambda t: (-conteggi[t], t))
    return slot.multiselect("Tipo di colonna", options=opzioni, key="f_tipi",
                            format_func=lambda t: f"{t} ({conteggi[t]})",
                            disabled=not candidati, placeholder="Tutti",
                            help="Il nome della colonna trovata, preso dall'indice. Tra "
                                 "parentesi quante colonne con quel nome ci sono tra i "
                                 "risultati.")


def chiudi_filtri(slot):
    """Disegna i filtri che dipendono dai risultati anche quando non ci sono risultati,
    così la pagina non cambia forma."""
    scegli_tipi(slot["tipi"], [])
    escludi_pagine(slot["pagine"], {})


def mostra_altri():
    st.session_state.da_mostrare += PASSO_RISULTATI


# --------------------------------------------------------------------------- pagina
def scheda_risultato(reader, r, dati, titolo, valori, posizione):
    """Una scheda per risultato: pagina, colonna, valori in comune, colonne da aggiungere."""
    with st.container(border=True):
        nome_pagina = titolo or f"Tabella {r.table_id}"
        link = link_wikipedia(titolo)
        st.markdown(f"**{posizione}. [{nome_pagina}]({link})**" if link
                    else f"**{posizione}. {nome_pagina}**")
        st.caption(f"Colonna «{r.col_name or 'senza nome'}» · {numero(dati['n_valori'])} valori")
        comuni = set(dati["comuni"])
        pezzi = [f":green-background[{v}]" if v in comuni else f":gray[~~{v}~~]" for v in valori]
        intro = ("**Il valore cercato** compare qui:  " if len(valori) == 1
                 else f"**{r.overlap} dei tuoi {len(valori)} valori** compaiono qui:  ")
        st.markdown(intro + "  ".join(pezzi))
        nomi, altri = altre_colonne(reader, r.table_id, r.col_id)
        if nomi:
            testo = ", ".join(f"«{n}»" for n in nomi)
            if altri:
                testo += f" e altre {altri}"
            st.markdown(f"Unendo questa tabella alla tua otterresti anche: {testo}")
        elif altri:
            st.markdown(f"La tabella ha altre {altri} colonne senza nome.")


def main():
    st.set_page_config(page_title="Motore di ricerca per tabelle", page_icon="🔎", layout="centered")
    lucene_env.init()  # aggancia il thread di questa sessione alla JVM

    # ---- barra laterale: impostazioni per chi presenta
    with st.sidebar:
        st.header("Impostazioni")
        indici = indici_disponibili()
        if not indici:
            st.error("Nessun indice in indexes/. Crealo con  python -m src.indexer --input ...")
            st.stop()
        default = indici.index(INDICE_DEFAULT) if INDICE_DEFAULT in indici else 0
        percorso = st.selectbox("Indice", indici, index=default)
        reader = apri_indice(percorso)
        titoli = carica_titoli()
        st.caption(f"{numero(reader.numDocs())} colonne indicizzate")
        if not titoli:
            st.caption("demo/titoli.tsv non trovato: al posto del titolo della pagina compare "
                       "l'identificativo della tabella (python -m demo.titoli).")
        if correttore() is None:
            st.caption("Correzione dei refusi con FuzzyTermsEnum (modulo spell non trovato).")

    cronologia = st.sidebar.container()  # riempita alla fine, con la ricerca appena fatta
    pagina(reader, titoli, percorso)
    with cronologia:
        st.divider()
        disegna_cronologia()


def pagina(reader, titoli, percorso):
    """Barra di ricerca, refusi, risultati e filtri. Esce con return quando non c'è altro da
    mostrare, così la cronologia nella barra laterale viene disegnata comunque."""
    st.title("Motore di ricerca per tabelle: dataset tables progetto Mentor")

    # ---- barra di ricerca
    if "query" not in st.session_state:
        st.session_state.query = ""
    testo = st.text_input("I valori della tua colonna, separati da virgole", key="query",
                          placeholder="per esempio: rome, milan, turin, naples (nomi in inglese)")
    filtri, slot = disegna_filtri()
    if not testo.strip():
        chiudi_filtri(slot)
        return
    if st.session_state.get("ultima_query") != testo:  # nuova ricerca: si riparte dai primi
        st.session_state.ultima_query = testo
        st.session_state.da_mostrare = RISULTATI_INIZIALI

    pezzi = analizza_query(reader, testo)

    # ---- refusi e valori scartati
    for posizione, p in enumerate(pezzi):
        if p["valore"] is None:
            st.warning(f"«{p['scritto']}» è stato ignorato: numeri e valori vuoti non vengono "
                       f"cercati.")
        elif p["colonne"] == 0 and p["suggerimenti"]:
            migliore = p["suggerimenti"][0][0]
            with st.container(border=True):
                st.markdown(f"Non abbiamo trovato «{p['scritto']}». **Forse stavi cercando:**")
                cols = st.columns(len(p["suggerimenti"]))
                for col, (alternativa, n) in zip(cols, p["suggerimenti"]):
                    col.button(alternativa, key=f"sugg-{posizione}-{alternativa}",
                               on_click=sostituisci, args=(posizione, alternativa),
                               type="primary" if alternativa == migliore else "secondary",
                               help=f"compare in {numero(n)} colonne")
        elif p["colonne"] == 0:
            st.info(f"«{p['scritto']}» non compare in nessuna tabella e non ci sono valori "
                    f"simili.")

    valori = list(dict.fromkeys(p["valore"] for p in pezzi if p["valore"]))  # senza doppioni
    if not valori:
        chiudi_filtri(slot)
        return

    # ---- MergeList. Due chiamate: la prima con k = risultati mostrati dà il tempo da
    #      presentare; la seconda prende più candidati, su cui si applicano i filtri.
    _, stats = merge_list_with_stats(reader, valori, RISULTATI_INIZIALI)
    candidati, _ = merge_list_with_stats(reader, valori, CANDIDATI_PER_FILTRI)
    trovate = stats["n_candidates"] - stats["n_excluded"]
    st.markdown(f"### {numero(trovate)} colonne trovate in {millisecondi(stats['seconds_total'])}")
    st.caption(f"Cercate tra {numero(reader.numDocs())} colonne di Wikipedia.")
    registra_ricerca(percorso, valori, trovate, stats["seconds_total"],
                     candidati[:RISULTATI_INIZIALI], titoli)
    if not candidati:
        st.info("Nessuna tabella contiene questi valori.")
        chiudi_filtri(slot)
        return

    # ---- filtri: i widget sono già sotto la barra; qui si riempie l'elenco delle pagine
    info = info_colonne(reader, candidati, valori)
    pagine = {r.table_id: titoli.get(r.table_id, r.table_id) for r in candidati}
    filtri["tipi"] = set(scegli_tipi(slot["tipi"], candidati))
    filtri["escluse"] = set(escludi_pagine(slot["pagine"], pagine))
    filtrati = applica_filtri(candidati, info, titoli, filtri)
    filtri_attivi = (filtri["tipi"] or filtri["parola"] or filtri["minimo"] > 1
                     or filtri["una_per_pagina"] or filtri["solo_con_nome"] or filtri["escluse"] or filtri["dim_min"] > 0
                     or filtri["dim_max"] > 0)
    if filtri_attivi:
        st.caption(f"{numero(len(filtrati))} "
                   f"{'risultato rispetta' if len(filtrati) == 1 else 'risultati rispettano'} i filtri "
                   f"(tra i primi {numero(len(candidati))} trovati).")

    # ---- risultati
    if not filtrati:
        st.info("Nessun risultato con questi filtri.")
    da_mostrare = st.session_state.get("da_mostrare", RISULTATI_INIZIALI)
    for posizione, r in enumerate(filtrati[:da_mostrare], start=1):
        scheda_risultato(reader, r, info[r.col_id], titoli.get(r.table_id, ""), valori, posizione)
    if len(filtrati) > da_mostrare:
        st.button(f"Mostra altri {min(PASSO_RISULTATI, len(filtrati) - da_mostrare)}",
                  on_click=mostra_altri)

    # ---- parte tecnica, per chi presenta
    with st.expander("Come funziona (dettagli tecnici)"):
        st.markdown("Ogni valore cercato ha nell'indice una lista delle colonne che lo "
                    "contengono. MergeList legge tutte queste liste e conta, per ogni colonna, "
                    "quante volte la incontra: è il numero di valori in comune.")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Liste lette", stats["n_lists_read"],
                  help="una per ogni valore presente nell'indice")
        c2.metric("Elementi letti", numero(stats["n_postings_read"]),
                  help="somma delle lunghezze delle liste: è il costo della ricerca")
        c3.metric("Colonne incontrate", numero(stats["n_candidates"]))
        c4.metric("In pareggio", numero(stats["n_tie_candidates"]),
                  help="colonne con lo stesso numero di valori in comune dell'ultima mostrata")
        st.caption(f"Lettura delle liste: {millisecondi(stats['seconds_lists'])} su "
                   f"{millisecondi(stats['seconds_total'])} (k = {RISULTATI_INIZIALI}).")
        per_valore = {p["valore"]: p["colonne"] for p in pezzi if p["valore"]}
        st.bar_chart(pd.DataFrame({"colonne che contengono il valore": list(per_valore.values())},
                                  index=list(per_valore.keys())), horizontal=True)


main()
