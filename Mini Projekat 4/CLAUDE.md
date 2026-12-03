# Mini Projekat 4: kontekst za Claude Code

Projektni zadatak za predmet Napredno programiranje: spora funkcija u čistom Pythonu se profiliše, ubrzava i skalira. Korisnik uči Python, pa odluke i rezultate treba kratko objasniti.

**Prije nastavka pročitaj `AI_LOG.md`.** Tamo je početni upit u cjelosti (puna specifikacija) i tok rada do sada.

## Trenutno stanje (2026-12-03)

| Faza | Sadržaj | Stanje |
|---|---|---|
| 1 | `data_gen.py`, `baseline.py`, `requirements.txt` | Završena, korisnik je pokrenuo kod i prihvatio odluke |
| 2 | `profile_baseline.py` (timeit, cProfile) | Završena, izlaz je u `results/profile_baseline.txt` (medijana 5,378 s) |
| 3 | `optimized_numpy.py`, `optimized_numba.py`, `optimized_mp.py`, `tests/test_equivalence.py` | Završena, korisnik je prihvatio sve tri verzije (vremena su u koraku 7 u `AI_LOG.md`) |
| 4 | `dask_scale.py` | Završena, korisnik je prihvatio postavku, tabela je u `results/dask_scale.csv` |
| 5 | `benchmark.py`, `plot.py`, `README.md`, završni `AI_LOG.md` | Završena, svi brojevi iz korisnikovog pokretanja su upisani u README |

**Sljedeći korak:** nema ga. Projekat je gotov i sve odluke su upisane u `AI_LOG.md`.

Poslije svake faze ažuriraj ovu tabelu i „Sljedeći korak“.

## Pravila rada

- Radi fazu po fazu. Poslije svake stani i sačekaj da korisnik pokrene kod i pošalje izlaz.
- Ne izmišljaj vremena, ubrzanja ni izlaz profilisanja. U README i tabele idu samo brojevi iz korisnikovog pokretanja. Što nije izmjereno označi sa [ČEKA MJERENJE].
- Kad sam isprobavaš skripte koje pišu u `results/`, radi to na kopiji van projekta. Vremena iz svojih proba ne upisuj u projekat.
- U svakoj fazi odgovor sadrži: kratko objašnjenje (2 do 4 rečenice), kompletan kod svakog fajla u posebnom bloku sa nazivom, pa tačnu PowerShell komandu.
- README, komentari i ispisi su na crnogorskom/srpskom, ijekavica. Nazivi u kodu su na engleskom.
- `AI_LOG.md` je tabela u prvom licu korisnika: datum, upit, sažetak odgovora, moja odluka, način provjere. Odluku upiši tek kad je korisnik donese, do tada stoji [ČEKA ODLUKU].
- Drži strukturu jednostavnom, bez fajlova koje specifikacija ne traži.

## Okruženje

- Windows 11, PowerShell, VS Code. AMD Ryzen 7 7435HS (8 jezgara, 16 niti), 23,7 GB RAM.
- Python 3.13.4. Paketi su u `.venv` u ovom folderu, a verzije su zaključane u `requirements.txt`.
- Uvijek koristi `.\.venv\Scripts\python.exe`. Globalni Python ima druge verzije paketa i nema Dask ni snakeviz, pa mjerenja ne bi bila uporediva.
- Komande se pokreću iz ovog foldera. Greška „.\.venv\Scripts\python.exe is not recognized“ znači da je terminal u pogrešnom folderu.
- Kod sa multiprocessing-om i Dask `LocalCluster`-om mora biti pod `if __name__ == "__main__":`.

## Prihvaćene odluke o funkciji

`compute_demand_features(df)` vraća kopiju ulaza sa kolonama `ma_7`, `ma_30`, `zscore` i `is_anomaly`.

1. Današnji dan ne ulazi u prozor: gleda se samo prethodnih 7, odnosno 30 dana.
2. Bez dovoljno istorije rezultat je NaN: prvih 7 dana serije za `ma_7`, prvih 30 za `ma_30` i `zscore`.
3. Anomalija je `|zscore| > 3`, uz uzoračku standardnu devijaciju (`ddof=1`). Za NaN je `is_anomaly` False.

Ako su sve vrijednosti u prozoru iste (devijacija 0), `zscore` je NaN.

Ulaz mora da prođe `validate_sales`: sortiran po prodavnici, proizvodu i datumu, bez preskočenih i dupliranih dana.

## Kontrolne vrijednosti za osnovni skup

20 prodavnica × 50 proizvoda × 730 dana, seed 42. Potvrđene su i kod korisnika:

- 730.000 redova, ukupna prodaja 7.851.754, otisak `c328a4a856f3a968`
- 30.000 redova sa NaN u `zscore`, 9.201 anomalija

## Napomene za sljedeće faze

**Faza 3**
- Cilj je ubrzanje od najmanje 5 puta uz isti rezultat, sa bar dvije tehnike. Svaka verzija ima funkciju `compute_demand_features(df)` sa istim ulazom i izlazom kao bazna.
- `optimized_mp.py` namjerno pokreće baznu funkciju u više procesa, da se vidi koliko donosi samo paralelizacija. Pokretanje procesa je uračunato u svaki poziv.
- Numba ne koristi `cache=True`, pa se funkcija prevodi pri prvom pozivu u svakom procesu. To vrijeme se prijavljuje odvojeno.
- Devijacija 0 se prepoznaje cjelobrojno (`spread > 0`), prije dijeljenja. Osnovni skup nema takav prozor, pa ga pokrivaju ručno napravljeni podaci u testovima.

**Faza 4**
- `generate_store(store_id, n_products, n_days)` daje iste podatke za prodavnicu bez obzira na ukupan broj prodavnica, pa svaka Dask particija može da se pravi zasebno.
- Dask se poredi sa obradom u jednom procesu na istim podacima: 100 prodavnica × 1.000 proizvoda × 730 dana = 73 miliona redova, u privremenim Parquet fajlovima.
- Pokretanje klastera i kompilacija Numbe su u koloni `priprema_s` i ne ulaze u `ubrzanje`. U README navedi i jedno i drugo.
- Dask DataFrame ima uglavnom fiksan trošak po zadatku, zato su particije velike (730.000 redova).

**Faza 5**
- Mjeri pošteno: isti podaci za sve verzije, više ponavljanja, medijana.
- README mora da sadrži sve sekcije nabrojane u početnom upitu, osim „Upotrijebljeni upiti“. Tu sekciju je korisnik odlučio da ukloni, jer su svi upiti u `AI_LOG.md`.
