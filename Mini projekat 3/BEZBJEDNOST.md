# Bezbjednosni pregled

Datum: 28.11.2026. Okruženje: Python 3.13.4, čisto virtuelno okruženje instalirano iz `requirements-dev.txt`.

## bandit 1.9.4

Prvo pokretanje, bez ikakve konfiguracije:

```
bandit -r .
```

| Pravilo | Broj | Ozbiljnost | Gdje |
|---|---|---|---|
| B101 `assert_used` | 35 | Low | samo `test_api.py` |

U kodu aplikacije (`main.py`, `models.py`, `security.py`) nije bilo nalaza.

**Obrazloženje (nalaz nije ispravljan):** B101 upozorava da Python uklanja `assert` kada se pokrene sa `-O`, pa se na njega ne smije oslanjati za provjere u produkciji. U testovima je `assert` standardni način rada pytest-a, testovi se ne pokreću sa `-O` i nisu dio aplikacije.

**Mjera:** B101 je isključen samo za fajlove `test_*.py` (`[tool.bandit.assert_used]` u `pyproject.toml`). Ostala pravila važe i za testove, a B101 i dalje važi za kod aplikacije. Nisu korišćeni `# nosec` komentari.

Drugo pokretanje:

```
bandit -c pyproject.toml -r .
```

Nema nalaza.

## pip-audit 2.10.1

```
pip-audit -r requirements-dev.txt
```

`No known vulnerabilities found`

Verzije direktnih zavisnosti su zaključane (`==`). Rezultat važi za dan pregleda: nova ranjivost može biti objavljena kasnije, zato pip-audit radi i u CI-u.

## Problemi koje alati nisu prijavili

Ovo je nađeno ručnim pregledom i testovima.

| Problem | Posljedica | Ispravka | Test |
|---|---|---|---|
| `NaN` u tijelu zahtjeva: podrazumijevana FastAPI poruka o grešci vraća poslatu vrijednost, a ona se ne može zapisati u JSON | status 500 umjesto 422 | vlastiti handler koji ne vraća unos | `test_non_finite_numbers_are_rejected` |
| Podrazumijevana poruka o grešci ponavlja poslati unos | lični podaci mogu završiti u logovima klijenta ili posrednika | isti handler | `test_error_response_does_not_echo_input` |
| `secrets.compare_digest` nad tekstom puca na ne-ASCII znakovima | status 500 za posebno sastavljen ključ | poređenje bajtova | `test_both_endpoints_require_valid_key` |
| Pydantic broj prihvata kao datum (Unix timestamp) | neočekivan unos prolazi | provjera formata `YYYY-MM-DD` | `test_rejected_input` |

## Upozorenje koje nije bezbjednosni nalaz

pytest ispisuje `StarletteDeprecationWarning` (preporučuje `httpx2` umjesto `httpx` za `TestClient`). Odnosi se samo na testove i ne utiče na rezultat.
