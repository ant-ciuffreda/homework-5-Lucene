# Immagine con PyLucene già compilato (Lucene 10). Versione fissata: tutti usano la stessa.
FROM coady/pylucene:10

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
