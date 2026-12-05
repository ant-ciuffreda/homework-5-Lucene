"""Unico punto di avvio della JVM di PyLucene.

Ogni script chiama `init()` PRIMA di importare classi org.apache.lucene.
La JVM si avvia una sola volta per processo; nelle chiamate successive
(o da thread diversi, es. Streamlit) il thread corrente viene solo agganciato.
"""
import lucene


def init(maxheap: str = "4g"):
    env = lucene.getVMEnv()
    if env is None:
        env = lucene.initVM(vmargs=["-Djava.awt.headless=true"], maxheap=maxheap)
    else:
        env.attachCurrentThread()
    return env


def version() -> str:
    return lucene.VERSION
