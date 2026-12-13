# Regole del progetto

## Prima di ogni push

Prima di eseguire qualsiasi `git push`, esegui sempre questi passaggi (dentro la cartella del repository, `ricambi-auto` o `ricambi-robot`):

1. Esegui `~/.venvs/impero/bin/python build_site.py`. Usa sempre questo interprete, perché ha `requests` installato; `python3` di sistema non lo ha.
2. Valida con Python che `public/sitemap.xml` sia XML valido, ad esempio:
   `python3 -c "import xml.etree.ElementTree as ET; ET.parse('public/sitemap.xml'); print('sitemap OK')"`
3. Se la build o la validazione falliscono, NON fare il push: correggi l'errore prima.
