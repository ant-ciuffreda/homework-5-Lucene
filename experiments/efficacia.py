"""Efficacia di MergeList, giudicata a mano (esperimento 7).

Domanda: le colonne che MergeList mette in cima sono davvero buone candidate per un join, o
hanno solo valori in comune in modo casuale? Si guarda a mano un campione di risultati sul dataset
completo. Le regole di giudizio sono in results/efficacia/regole_giudizi.md.

Due passi:

1) prepara  →  sceglie le query, lancia MergeList e scrive i file da giudicare
     python experiments/efficacia.py prepara
   - 5 query per fascia di |Q| (25), estratte con seme 42 tra le 150 di results/query_esperimenti.json,
     solo tra quelle che sul completo hanno almeno un risultato;
   - per ognuna i primi 5 risultati di MergeList (k = 5) sull'indice completo;
   - per query e risultati legge dal dataset la pagina di provenienza (con il link a Wikipedia,
     da aprire nei casi dubbi) e i valori, per mostrare i valori in comune (una lettura del
     dataset, circa 2 minuti);
   - scrive results/efficacia/giudizi_<nome>.csv, uno per giudice, uguali e con la colonna
     "giudizio" vuota. Ognuno compila il suo, senza guardare quello dell'altro.

2) calcola  →  dopo che tutti i giudici hanno compilato il proprio file
     python experiments/efficacia.py calcola
   - giudici: elena, antonio e claude. "claude" è il modello linguistico Claude, usato come terzo
     giudice per avere una maggioranza (ha visto i giudizi umani e è a conoscenza delle
     regole); i suoi giudizi, con una motivazione per riga, sono in giudizi_claude.csv;
   - accordo a coppie tra i giudici: percentuale di risultati con lo stesso giudizio e kappa di
     Cohen (accordo al netto di quello dovuto al caso); le righe lasciate vuote contano come
     mancanti;
   - giudizio finale a maggioranza: almeno 2 giudizi uguali, altrimenti I (incerto);
   - metriche sul giudizio finale: % di S (sensato), D (duplicato), C (casuale), I (incerto) per
     fascia; % di sensati tra i primi 1, 3, 5;
   - scrive results/efficacia/giudizio_finale.csv e results/efficacia/riepilogo.txt.
"""
import argparse
import csv
import io
import json
import os
import random
import sys
import urllib.parse
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CATEGORIE = ["S", "D", "C", "I"]
NOMI_CATEGORIE = {"S": "sensato", "D": "duplicato", "C": "casuale", "I": "incerto"}
FASCE = ["3-5", "6-10", "11-25", "26-100", ">100"]
GIUDICI = ["elena", "antonio"]
CARTELLA = "results/efficacia"
COLONNE = ["riga", "query_id", "fascia", "n_valori_query", "query_colonna", "query_pagina",
           "query_link", "query_esempi", "posizione", "overlap", "copertura_query",
           "n_valori_risultato", "risultato_colonna", "risultato_pagina", "risultato_link",
           "risultato_esempi", "stessa_pagina", "probabile_copia", "valori_in_comune"]
# File di chi giudica: solo quello che serve per decidere (niente posizione né overlap, per non
# farsi influenzare). I dati della query sono scritti solo sulla prima riga di ogni query.
COLONNE_GIUDICE = ["riga", "giudizio", "nota", "query", "valori_query", "risultato",
                   "valori_in_comune", "altri_valori_risultato", "avviso", "link_query",
                   "link_risultato"]
SEPARATORE = {"antonio": ";"}   # Excel in italiano su Windows vuole il punto e virgola


# ------------------------------------------------------------------------------------- prepara
def pagina_di(table):
    """Pagina Wikipedia di provenienza: referenceContext, accorciato se lungo."""
    ctx = table.get("referenceContext")
    if isinstance(ctx, (dict, list)):
        ctx = json.dumps(ctx, ensure_ascii=False)
    ctx = " ".join(str(ctx or "").split())
    return ctx if len(ctx) <= 120 else ctx[:117] + "..."


def link_di(table):
    """Link alla pagina Wikipedia (inglese) indicata da referenceContext, se è un nome di pagina."""
    ctx = table.get("referenceContext")
    if not isinstance(ctx, str) or not ctx.strip():
        return ""
    titolo = "_".join(ctx.split())
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(titolo, safe="_()',-.!")


def elenco(valori, n):
    v = sorted(valori)
    testo = " | ".join(v[:n])
    return testo + (f" | … (+{len(v) - n})" if len(v) > n else "")


def descrivi(pagina, colonna):
    return f"{pagina.replace('_', ' ')} — colonna: {colonna or '(senza nome)'}"


def riga_per_giudice(r, sempre_query=False):
    prima = sempre_query or str(r["posizione"]) == "1"
    avviso = ", ".join(t for t, v in [("stessa pagina", r["stessa_pagina"]),
                                      ("probabile copia", r["probabile_copia"])] if v)
    return {"riga": r["riga"], "giudizio": "", "nota": "",
            "query": descrivi(r["query_pagina"], r["query_colonna"]) if prima else "",
            "valori_query": r["query_esempi"] if prima else "",
            "risultato": descrivi(r["risultato_pagina"], r["risultato_colonna"]),
            "valori_in_comune": r["valori_in_comune"],
            "altri_valori_risultato": r["risultato_esempi"], "avviso": avviso,
            "link_query": r["query_link"] if prima else "", "link_risultato": r["risultato_link"]}


def scegli(query, per_fascia, seme, ha_risultati):
    rng = random.Random(seme)
    scelte = []
    for f in FASCE:
        della_fascia = [q for q in query if q["fascia"] == f]
        rng.shuffle(della_fascia)
        presi = [q for q in della_fascia if ha_risultati(q)][:per_fascia]
        print(f"  fascia {f:>7}: {len(presi)} query")
        scelte += presi
    return scelte


def prepara(args):
    # prima di tutto (anche della lettura del dataset): non toccare file di giudizi già compilati
    for nome in args.giudici:
        path = os.path.join(CARTELLA, f"giudizi_{nome}.csv")
        if os.path.exists(path) and not args.sovrascrivi:
            sys.exit(f"{path} esiste già: non lo sovrascrivo, e non riscrivo nemmeno righe.csv "
                     f"(usa --sovrascrivi se vuoi davvero rifare tutto).")
    from src.loader import iter_tables, table_id_of, table_to_columns
    from src.mergelist import merge_list, open_index

    with open(args.query_file, encoding="utf-8") as f:
        query = json.load(f)["query"]

    print(f"MergeList sull'indice {args.index_dir} (k = {args.k}) ...")
    risultati = {}
    with open_index(args.index_dir) as reader:
        def ha_risultati(q):
            if q["query_id"] not in risultati:
                risultati[q["query_id"]] = merge_list(reader, frozenset(q["valori"]), args.k,
                                                      q["table_id"])
            return bool(risultati[q["query_id"]])
        scelte = scegli(query, args.per_fascia, args.seme, ha_risultati)

    servono = {q["table_id"] for q in scelte} | {r.table_id for q in scelte
                                                 for r in risultati[q["query_id"]]}
    print(f"Leggo pagine e valori di {len(servono)} tabelle da {args.input} ...")
    pagine, link, colonne = {}, {}, {}
    for table in iter_tables(args.input):
        tid = table_id_of(table)
        if tid in servono:
            pagine[tid] = pagina_di(table)
            link[tid] = link_di(table)
            for c in table_to_columns(table):
                colonne[c.col_id] = c
            if len(pagine) == len(servono):
                break
    mancano = servono - set(pagine)
    if mancano:
        print(f"  ATTENZIONE: {len(mancano)} tabelle non trovate nel dataset")

    righe = []
    for q in scelte:
        valori_q = frozenset(q["valori"])
        for pos, r in enumerate(risultati[q["query_id"]], start=1):
            col = colonne.get(r.col_id)
            valori_r = col.values if col else frozenset()
            comuni = valori_q & valori_r
            righe.append({
                "riga": len(righe) + 1, "query_id": q["query_id"], "fascia": q["fascia"],
                "n_valori_query": len(valori_q), "query_colonna": q["col_name"],
                "query_pagina": pagine.get(q["table_id"], "?"),
                "query_link": link.get(q["table_id"], ""),
                "query_esempi": elenco(valori_q, 8), "posizione": pos, "overlap": r.overlap,
                "copertura_query": f"{100 * r.overlap / len(valori_q):.0f}%",
                "n_valori_risultato": len(valori_r), "risultato_colonna": r.col_name,
                "risultato_pagina": pagine.get(r.table_id, "?"),
                "risultato_link": link.get(r.table_id, ""),
                "risultato_esempi": elenco(valori_r - comuni, 8),
                "stessa_pagina": "sì" if pagine.get(r.table_id) == pagine.get(q["table_id"]) else "",
                "probabile_copia": "sì" if valori_r and valori_r == valori_q else "",
                "valori_in_comune": elenco(comuni, 10),
            })
            if col is not None and len(comuni) != r.overlap:
                print(f"  ATTENZIONE {q['query_id']} {r.col_id}: overlap {r.overlap}, "
                      f"valori in comune ricalcolati {len(comuni)}")

    os.makedirs(CARTELLA, exist_ok=True)
    # tutte le informazioni, per calcola (non serve aprirlo per giudicare)
    with open(os.path.join(CARTELLA, "righe.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNE, lineterminator="\n")
        w.writeheader()
        w.writerows(righe)
    for nome in args.giudici:
        path = os.path.join(CARTELLA, f"giudizi_{nome}.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: accenti ok in Excel
            w = csv.DictWriter(f, fieldnames=COLONNE_GIUDICE, lineterminator="\n",
                               delimiter=SEPARATORE.get(nome, ","))
            w.writeheader()
            for r in righe:
                w.writerow(riga_per_giudice(r))
        print(f"  {path}")
    print(f"{len(righe)} risultati da giudicare ({len(scelte)} query × fino a {args.k} risultati)")


# ------------------------------------------------------------------------------------- calcola
def num_riga(v):
    """Numero di riga come testo uniforme: "1", "1.0", " 1 " -> "1" (Numbers a volte scrive 1.0)."""
    v = str(v or "").strip()
    try:
        return str(int(float(v)))
    except ValueError:
        return v


def leggi_csv(path):
    """Legge un CSV separato da virgola, punto e virgola o tabulazione (Excel/Numbers li cambiano).

    Del file si guarda solo l'intestazione per capire il separatore; le virgolette doppie
    dentro i valori ("" = ") restano gestite come nel CSV standard. Numbers, quando esporta,
    può mettere in cima una riga con il nome della tabella (es. "giudizi_elena"): si salta.
    """
    with open(path, encoding="utf-8-sig", newline="") as f:
        testo = f.read()
    # salta le righe iniziali finché non trova l'intestazione che comincia con "riga"
    while testo and not testo.lstrip('"').startswith("riga"):
        a_capo = testo.find("\n")
        testo = "" if a_capo < 0 else testo[a_capo + 1:]
    intestazione = testo.split("\n", 1)[0]
    separatore = max([",", ";", "\t"], key=intestazione.count)
    return list(csv.DictReader(io.StringIO(testo, newline=""), delimiter=separatore))


def kappa_cohen(a, b, categorie):
    """Kappa di Cohen tra due elenchi di giudizi della stessa lunghezza."""
    n = len(a)
    p_o = sum(x == y for x, y in zip(a, b)) / n
    p_e = sum((a.count(c) / n) * (b.count(c) / n) for c in categorie)
    return (p_o - p_e) / (1 - p_e) if p_e < 1 else 1.0


def calcola_tre(args, base, ids, giudizi):
    """Tre giudici: accordo a coppie (kappa di Cohen sulle righe giudicate da entrambi) e giudizio
    finale a maggioranza (almeno 2 giudizi uguali); senza maggioranza, I."""
    testo = []
    def p(s=""):
        print(s)
        testo.append(s)
    N = len(ids)
    p(f"Efficacia di MergeList: {N} risultati, giudici: {', '.join(args.giudici)}")
    p("")
    p("ACCORDO A COPPIE (righe giudicate da entrambi)")
    for i, a in enumerate(args.giudici):
        for b in args.giudici[i + 1:]:
            comuni = [r for r in ids if r in giudizi[a] and r in giudizi[b]]
            ga, gb = [giudizi[a][r] for r in comuni], [giudizi[b][r] for r in comuni]
            ug = sum(x == y for x, y in zip(ga, gb))
            p(f"  {a} e {b}: {len(comuni)} righe, stesso giudizio {ug} ({100 * ug / len(comuni):.0f}%), "
              f"kappa di Cohen {kappa_cohen(ga, gb, CATEGORIE):.2f}")
    p("  (kappa: 1 = accordo perfetto, 0 = come tirando a sorte; 0,41-0,60 moderato, 0,61-0,80 buono)")
    p("")
    p("GIUDIZI DI OGNI GIUDICE")
    for n in args.giudici:
        c = Counter(giudizi[n].values())
        p(f"  {n:>8}: " + "  ".join(f"{k} {c.get(k, 0):>3}" for k in CATEGORIE)
          + f"   (senza giudizio: {N - len(giudizi[n])})")
    out = []
    for r in base:
        voti = [giudizi[n][r["riga"]] for n in args.giudici if r["riga"] in giudizi[n]]
        cat, n = Counter(voti).most_common(1)[0]
        finale, come = (cat, "maggioranza") if n >= 2 else ("I", "nessuna maggioranza")
        out.append({**{k: r[k] for k in ["riga", "query_id", "fascia", "posizione", "query_colonna",
                                          "risultato_colonna", "overlap"]},
                    **{f"giudizio_{n}": giudizi[n].get(r["riga"], "") for n in args.giudici},
                    "giudizio_finale": finale, "deciso_da": come})
    return scrivi_metriche(out, testo, p)


def scrivi_metriche(out, testo, p):
    come = Counter(o["deciso_da"] for o in out)
    p(f"  giudizio finale deciso da: " + ", ".join(f"{k} {v}" for k, v in come.items()))
    p("")
    p("GIUDIZIO FINALE PER FASCIA DI |Q| (% dei risultati della fascia)")
    p(f"  {'fascia':>9} {'risultati':>9}  " + "  ".join(f"{NOMI_CATEGORIE[c]:>10}" for c in CATEGORIE))
    for f in FASCE + ["tutte"]:
        sel = [o for o in out if f == "tutte" or o["fascia"] == f]
        if not sel:
            continue
        c = Counter(o["giudizio_finale"] for o in sel)
        p(f"  {f:>9} {len(sel):>9}  " + "  ".join(f"{100 * c.get(k, 0) / len(sel):>9.0f}%"
                                                  for k in CATEGORIE))
    p("")
    p("RISULTATI SENSATI TRA I PRIMI k (sul giudizio finale)")
    for k in (1, 3, 5):
        sel = [o for o in out if int(o["posizione"]) <= k]
        s = sum(o["giudizio_finale"] == "S" for o in sel)
        p(f"  primi {k}: {s}/{len(sel)} sensati ({100 * s / len(sel):.0f}%)")
    with open(os.path.join(CARTELLA, "giudizio_finale.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    with open(os.path.join(CARTELLA, "riepilogo.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(testo) + "\n")
    print(f"\nScritti {CARTELLA}/giudizio_finale.csv e {CARTELLA}/riepilogo.txt")


def calcola(args):
    if len(args.giudici) < 3:
        sys.exit("Servono almeno tre giudici per la maggioranza (es. --giudici elena antonio claude).")
    base = leggi_csv(os.path.join(CARTELLA, "righe.csv"))   # tutte le informazioni di ogni riga
    giudizi = {}
    for nome in args.giudici:
        path = os.path.join(CARTELLA, f"giudizi_{nome}.csv")
        g = {}
        for r in leggi_csv(path):
            v = (r.get("giudizio") or "").strip().upper()[:1]
            if v == "":
                continue                      # riga lasciata vuota: conta come mancante
            if v not in CATEGORIE:
                sys.exit(f"{path}, riga {r.get('riga')}: giudizio '{r.get('giudizio')}' non valido "
                         f"(ammessi: {', '.join(CATEGORIE)})")
            g[num_riga(r.get("riga"))] = v
        if not g:
            sys.exit(f"{path}: nessun giudizio compilato. È il file vuoto creato da prepara? "
                     f"Mettici al suo posto quello compilato (esportato in CSV).")
        giudizi[nome] = g
    for r in base:
        r["riga"] = num_riga(r["riga"])
    ids = [r["riga"] for r in base]
    for nome, g in giudizi.items():
        estranee = set(g) - set(ids)
        if estranee:
            sys.exit(f"giudizi_{nome}.csv ha righe che non sono in righe.csv: "
                     f"{sorted(estranee)[:5]}... I file vengono da preparazioni diverse?")
        print(f"  {nome}: {len(g)} giudizi letti su {len(ids)} righe")
    return calcola_tre(args, base, ids, giudizi)


def main():
    p = argparse.ArgumentParser(description="Efficacia di MergeList giudicata a mano.")
    sub = p.add_subparsers(dest="comando", required=True)
    a = sub.add_parser("prepara")
    a.add_argument("--input", default="data/raw/tables.tar.gz")
    a.add_argument("--index-dir", default="indexes/tables")
    a.add_argument("--query-file", default="results/query_esperimenti.json")
    a.add_argument("--per-fascia", type=int, default=5)
    a.add_argument("--k", type=int, default=5)
    a.add_argument("--seme", type=int, default=42)
    a.add_argument("--giudici", nargs="+", default=GIUDICI)
    a.add_argument("--sovrascrivi", action="store_true")
    b = sub.add_parser("calcola")
    b.add_argument("--giudici", nargs="+", default=GIUDICI + ["claude"])
    args = p.parse_args()
    prepara(args) if args.comando == "prepara" else calcola(args)


if __name__ == "__main__":
    main()