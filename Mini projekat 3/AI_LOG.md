# AI_LOG: dnevnik rada s AI alatom

Alat: Claude Code (VS Code). Za svaki korak: moj prompt, šta je AI predložio ili uradio.

## Tok rada

**1. Prompt** (u cjelosti):

```text
Kreiraj folder Mini projekat 3 u okviru Projekti.
Mini projekat 3: testiran i obezbijeđen API

Predaja: GitHub repozitorijum sa uspješnim CI-em
Format: FastAPI, pytest, GitHub Actions

Zadatak

Koristiti API iz nedjelje 5 ili kreirati novi sa dva endpointa
Napisati najmanje osam pytest testova (uključujući neispravne unose i granične slučajeve)
Dodati GitHub Actions workflow: ruff, mypy, pytest
Pokrenuti bandit i pip-audit, ispraviti ili obrazložiti nalaze
U README-u opisati najmanje tri rizika i mjere njihovog smanjenja

Ocjenjuje se: testovi (2), CI (2), bezbjednosni pregled (1,5), README (0,5)
```

**AI:** Pregledao lokalne foldere i moj GitHub repozitorijum. API iz nedjelje 5 nije našao, pa je predložio novi API i pitao gdje da postavi projekat.

**2. Prompt:** Izabrao sam postojeći repozitorijum `np-arslan-vlahovljak`, uz push.

**AI:** Napravio API za rezervacije soba (nastavak Mini projekta 1) sa dva endpointa (`POST /rezervacije`, `GET /rezervacije/{id}`), API ključem, validacijom unosa i ograničenjem broja zahtjeva. Napisao 18 test funkcija (57 slučajeva) i GitHub Actions workflow (ruff, mypy, pytest, bandit, pip-audit). Pokrenuo bandit (35 nalaza B101 u testovima, obrazloženo u `BEZBJEDNOST.md`) i pip-audit (bez ranjivosti). Ručnim pregledom našao da `NaN` u zahtjevu daje status 500 i to ispravio. Napisao README sa rizicima, push-ovao, CI je prošao.

**3. Prompt:** Objasni mi `main.py` dio po dio šta radi.

**AI:** Objasnio redom: konstante, skladište u memoriji (računanje cijene, lock, provjera preklapanja termina), fabriku `create_app`, middleware za rate limit, handler za greške validacije, provjeru ključa i dva endpointa. Na kraju je opisao put jednog POST zahtjeva kroz sve korake.

**4. Prompt:** Šta konkretno radi `main.py` kad ga pokrenem?

**AI:** Objasnio da `python main.py` tada nije radio ništa vidljivo, jer server pokreće `uvicorn main:app`, koji zatim čeka zahtjeve na `127.0.0.1:8000`.

**5. Prompt:** Može tako (da radi i `python main.py`), jer radim u VS Code-u.

**AI:** Dodao blok `if __name__ == "__main__":` koji pokreće uvicorn i upozori ako `API_KEY` nije postavljen. Ažurirao README, push-ovao, CI je prošao.

**6. Prompt:** Slika ekrana sa `{"detail": "Not Found"}` na `http://127.0.0.1:8000/`.

**AI:** Objasnio da za putanju `/` ne postoji endpoint i da se API isprobava na `/docs`, uz primjer tijela zahtjeva.

**7. Prompt:** Gdje mogu da nađem ključ?

**AI:** Objasnio da ključ nije sačuvan u projektu, nego ga ja postavljam sa `$env:API_KEY` prije pokretanja, i da važi samo u tom terminalu.

**8. Prompt:** Zaustavi ti server.

**AI:** Provjerio koji proces drži port 8000 i zaustavio ga.

**9. Prompt:** Odvojiti AI log od README-a.

**AI:** Premjestio dnevnik rada u ovaj fajl, a u README-u ostavio kratak opis i link.

## Šta sam provjerio sam

- Pokrenuo sam server sa `python main.py` i postavljenim ključem.
- Kroz `/docs` sam napravio rezervaciju i pročitao je preko `GET`, i sve je radilo.
- Tražio sam objašnjenje `main.py` dio po dio, da razumijem kod.
- Tražio sam da server može da se pokrene iz VS Code-a sa `python main.py`.
