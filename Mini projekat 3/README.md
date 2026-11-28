# Mini projekat 3: testiran i obezbijeđen API

[![CI](https://github.com/ArslanVmne/np-arslan-vlahovljak/actions/workflows/mini-projekat-3.yml/badge.svg)](https://github.com/ArslanVmne/np-arslan-vlahovljak/actions/workflows/mini-projekat-3.yml)

Mali FastAPI servis za rezervacije soba, nastavak teme iz Mini projekta 1.

## Endpointi

Oba traže zaglavlje `X-API-Key`.

| Metoda i putanja | Šta radi | Statusi |
|---|---|---|
| `POST /rezervacije` | pravi rezervaciju i računa cijenu (popust 10% od 7 noći) | 201, 401, 409, 422, 429, 503 |
| `GET /rezervacije/{id}` | vraća rezervaciju | 200, 401, 404, 422, 429, 503 |

Primjer tijela za `POST`:

```json
{"gost": "Ana Anić", "soba": 5, "dolazak": "2027-03-01", "odlazak": "2027-03-08", "cijena_noci": 50}
```

Pravila: ime 2 do 100 znakova (slova, razmak, apostrof, crtica), soba 1 do 999, cijena veća od 0 i najviše 10 000, boravak 1 do 30 noći, datumi u formatu `YYYY-MM-DD`, nepoznata polja se odbijaju.

## Pokretanje (PowerShell)

```powershell
cd "Mini projekat 3"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

$env:API_KEY = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:API_KEY          # kopiraj ključ
python main.py        # ili: uvicorn main:app
```

U VS Code-u može i dugme ▶ (Run Python File), ali `API_KEY` mora biti postavljen u terminalu u kome se program pokreće.

Dokumentacija i isprobavanje: <http://127.0.0.1:8000/docs> (dugme "Authorize").

Ključ mora imati najmanje 16 znakova.

## Provjere

```
ruff check .
ruff format --check .
mypy .
pytest
bandit -c pyproject.toml -r .
pip-audit -r requirements-dev.txt
```

Iste provjere pokreće GitHub Actions: [mini-projekat-3.yml](../.github/workflows/mini-projekat-3.yml). Rezultati bezbjednosnog pregleda su u [BEZBJEDNOST.md](BEZBJEDNOST.md).

## Rizici i mjere

| Rizik | Mjera u projektu | Šta ostaje |
|---|---|---|
| **1. Neovlašćen pristup** podacima o gostima | API ključ iz promjenljive okruženja (nije u kodu), poređenje u konstantnom vremenu, bez ispravnog ključa na serveru sve se odbija (503) | Jedan zajednički ključ: nema korisnika ni uloga, svako sa ključem vidi sve rezervacije. Za produkciju: nalozi (OAuth2/JWT) i provjera vlasništva. |
| **2. Neispravan ili zlonamjeran unos** | Pydantic model sa granicama i dozvoljenim znakovima, `extra="forbid"`, odbijanje `NaN`/`Infinity`, greške ne ponavljaju unos | Ako se doda baza, potrebni su parametrizovani upiti; ako se doda HTML prikaz, i escaping. |
| **3. Preopterećenje i pogađanje ključa** | Najviše 60 zahtjeva u minuti po IP adresi (broje se i neuspješne prijave), najviše 1000 rezervacija | Brojač je u memoriji jednog procesa, a iza proxy-ja svi klijenti dijele jednu adresu. Veličina tijela zahtjeva nije ograničena: to treba uraditi na reverse proxy-ju. |
| **4. Presretanje saobraćaja** (ključ putuje u zaglavlju) | Server po default-u sluša samo na `127.0.0.1` | Aplikacija sama ne radi HTTPS. Izvan lokalnog računara obavezan je TLS na reverse proxy-ju. |
| **5. Ranjive zavisnosti** | Zaključane verzije, pip-audit u CI-u, CI ima samo pravo čitanja | pip-audit radi samo kad se pokrene CI. Dodati redovno pokretanje ili Dependabot. |
| **6. Dupla rezervacija i gubitak podataka** | Provjera preklapanja i upis pod istim lock-om | Podaci nestaju pri restartu, a više procesa ne dijeli stanje. Za produkciju: baza sa ograničenjima. |

## Struktura

| Fajl | Sadržaj |
|---|---|
| `main.py` | aplikacija, dva endpointa, skladište u memoriji |
| `models.py` | ulazni i izlazni modeli, validacija |
| `security.py` | provjera ključa i rate limit |
| `test_api.py` | pytest testovi (neispravni unosi i granični slučajevi) |

## Korišćenje AI alata

Za izradu je korišćen Claude Code (AI asistent u VS Code-u), koji je napisao kod, testove, CI workflow i dokumentaciju. Ja sam tražio objašnjenja koda, izmjene (pokretanje sa `python main.py`) i sam testirao API kroz `/docs`.

Svi moji promptovi i šta je AI uradio zapisani su u [AI_LOG.md](AI_LOG.md).
