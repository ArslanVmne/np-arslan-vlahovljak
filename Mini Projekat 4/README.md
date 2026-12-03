# Mini projekat 4: ubrzavanje i skaliranje spore Python funkcije

Projekat iz predmeta Napredno programiranje. Spora funkcija u čistom Pythonu je profilisana, zatim ubrzana pomoću NumPy-ja, Numbe i multiprocessing-a, pa pokrenuta na 100 puta većem skupu pomoću Dask-a.

Sva vremena su izmjerena na mom računaru.

## Problem i funkcija

Sistem za prognozu potražnje u maloprodaji iz dnevne prodaje računa obilježja za model i traži neuobičajene dane, na primjer nagli skok prodaje ili dan bez robe. Podaci su sintetički: jedan red je prodaja jednog proizvoda u jednoj prodavnici jednog dana.

Funkcija `compute_demand_features(df)` svakom redu dodaje četiri kolone:

| Kolona | Značenje |
|---|---|
| `ma_7` | prosjek prodaje za prethodnih 7 dana |
| `ma_30` | prosjek prodaje za prethodnih 30 dana |
| `zscore` | (prodaja danas − `ma_30`) / standardna devijacija prethodnih 30 dana |
| `is_anomaly` | tačno ako je \|`zscore`\| > 3 |

Pravila koja važe za sve verzije:

- Današnji dan ne ulazi u prozor. Model ne smije da vidi vrijednost koju predviđa, a skok prodaje ne smije da poveća prosjek sa kojim ga poredimo.
- Dok nema dovoljno istorije, rezultat je NaN: prvih 7 dana serije za `ma_7`, a prvih 30 za `ma_30` i `zscore`.
- Devijacija je uzoračka (`ddof=1`). Ako su sve vrijednosti u prozoru iste, `zscore` je NaN.

Osnovni skup ima 20 prodavnica × 50 proizvoda × 730 dana = 730.000 redova. Seed je 42, pa svako pokretanje daje iste podatke.

## Struktura

| Fajl | Sadržaj |
|---|---|
| `data_gen.py` | generator podataka i provjera ulaza |
| `baseline.py` | spora bazna verzija u čistom Pythonu |
| `profile_baseline.py` | profilisanje: `timeit` i `cProfile` |
| `optimized_numpy.py` | NumPy, kumulativne sume |
| `optimized_numba.py` | Numba, klizni prozor u jednoj petlji |
| `optimized_mp.py` | bazna verzija u više procesa, po prodavnici |
| `tests/test_equivalence.py` | poređenje svake verzije sa baznom |
| `dask_scale.py` | Dask na 73 miliona redova |
| `benchmark.py`, `plot.py` | tabela rezultata i grafici |
| `results/` | izlaz mjerenja i grafici |
| `AI_LOG.md` | dnevnik rada s AI alatom |

## Pokretanje

Potreban je Python 3.13 na Windowsu. Komande se pokreću u PowerShell-u, iz foldera projekta.

Priprema okruženja:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Testovi i mjerenja, ovim redom:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe profile_baseline.py
.\.venv\Scripts\python.exe dask_scale.py
.\.venv\Scripts\python.exe benchmark.py
.\.venv\Scripts\python.exe plot.py
```

`dask_scale.py` i `benchmark.py` traju po nekoliko minuta. Profil se može pregledati i grafički:

```powershell
.\.venv\Scripts\python.exe -m snakeviz results\profile_baseline.prof
```

Administratorska prava nisu potrebna.

## Kako je mjereno

- Računar: AMD Ryzen 7 7435HS (8 jezgara, 16 niti), 23,7 GB RAM, Windows 11, Python 3.13.4. Verzije paketa su u `requirements.txt`.
- Sve verzije dobijaju iste podatke. Svako mjerenje se ponavlja 5 puta i uzima se medijana.
- Numba prevodi funkciju pri prvom pozivu. Taj poziv je izmjeren odvojeno i ne ulazi u medijanu.
- Kod multiprocessing-a je pokretanje procesa uračunato u svako mjerenje.
- Kod Dask-a su pokretanje klastera i kompilacija u posebnoj koloni i ne ulaze u ubrzanje.

Isti rezultat znači da `pandas.testing.assert_frame_equal` prolazi uz toleranciju 1e-9: iste kolone i tipovi, NaN na istim mjestima i iste anomalije. Testovi pored osnovnog skupa pokrivaju i slučajeve kojih u njemu nema: prozor sa devijacijom 0, serije kraće od prozora i prelaz sa jedne serije na drugu. Dio očekivanih vrijednosti je izračunat ručno, pa se provjerava i sama bazna verzija. Svih 14 testova prolazi.

## Rezultati profilisanja

Bazna funkcija na 730.000 redova traje **5,378 s** (medijana, raspon od 5,303 do 5,470 s). Izvod iz `cProfile`-a, sortiran po vremenu u samoj funkciji (`tottime`):

```text
9461479 function calls (9461447 primitive calls) in 9.404 seconds

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
   730000    3.059    0.000    3.215    0.000 baseline.py:37(trailing_std)
        1    2.447    2.447    9.404    9.404 baseline.py:55(compute_demand_features)
  1460000    1.970    0.000    1.970    0.000 baseline.py:27(trailing_mean)
  3650003    0.744    0.000    0.744    0.000 {method 'append' of 'list' objects}
   730000    0.328    0.000    0.441    0.000 baseline.py:48(z_score)
```

Cijeli izlaz je u `results/profile_baseline.txt`.

**Usko grlo su petlje kroz prozor**, u funkcijama `trailing_std` i `trailing_mean`. One uzimaju 5,2 od 9,4 s. Za svaki red se iznova čita svih 30 vrijednosti, iako se prozor od juče do danas promijeni za samo jednu.

Cijena zato raste sa dužinom prozora:

| Poziv | Vrijeme po pozivu |
|---|---|
| `trailing_mean`, 7 dana | 0,550 µs |
| `trailing_mean`, 30 dana | 1,529 µs |
| `trailing_std`, 30 dana | 3,582 µs |

`cProfile` pokazuje 9,4 s umjesto 5,4 s jer bilježi svaki od 9,5 miliona poziva. Iz njega se čita raspodjela vremena, a stvarno trajanje se uzima iz `timeit`-a.

## Ubrzanje

- **NumPy:** zbir prozora je razlika dvije kumulativne sume, dakle jedno oduzimanje bez obzira na dužinu prozora. Za devijaciju se na isti način koristi zbir kvadrata.
- **Numba:** jedna petlja prevedena u mašinski kod. Zbiru se doda novi dan i oduzme onaj koji ispada iz prozora.
- **Multiprocessing:** neizmijenjena bazna funkcija u 8 procesa, po jedna prodavnica u zadatku. Tako se vidi koliko donosi samo paralelizacija, bez boljeg algoritma.

| Verzija | Broj redova | Vrijeme (s) | Ubrzanje | Isti rezultat |
|---|---:|---:|---:|---|
| Čisti Python (bazna) | 73.000 | 0,5315 | 1,00 | – |
| Multiprocessing | 73.000 | 2,3713 | 0,22 | da |
| NumPy | 73.000 | 0,0088 | 60,13 | da |
| Numba | 73.000 | 0,0037 | 145,00 | da |
| Čisti Python (bazna) | 730.000 | 5,4465 | 1,00 | – |
| Multiprocessing | 730.000 | 3,6357 | 1,50 | da |
| NumPy | 730.000 | 0,0877 | 62,12 | da |
| Numba | 730.000 | 0,0250 | 218,28 | da |
| Čisti Python (bazna) | 2.920.000 | 22,0588 | 1,00 | – |
| Multiprocessing | 2.920.000 | 6,3702 | 3,46 | da |
| NumPy | 2.920.000 | 0,3710 | 59,46 | da |
| Numba | 2.920.000 | 0,0840 | 262,68 | da |

Vrijeme je medijana 5 ponavljanja. Prvi poziv Numbe na 730.000 redova, sa kompilacijom, traje 1,2399 s. Bazna verzija je ovdje izmjerena ponovo, pa se malo razlikuje od vremena iz profilisanja (5,4465 prema 5,378 s).

![Ubrzanje svake verzije u odnosu na čisti Python](results/speedup.png)

## Skaliranje pomoću Dask-a

Skup ima 100 prodavnica × 1.000 proizvoda × 730 dana = **73 miliona redova**, 100 puta više od osnovnog. Svaka prodavnica je jedan Parquet fajl i jedna Dask particija. Posao je u svim redovima tabele isti: pročitaj prodavnicu, izračunaj obilježja Numba verzijom i svedi rezultat na zbirove. Prvi red je obična petlja u jednom procesu, bez Dask-a, i prema njoj se računa ubrzanje.

| Verzija | Procesa | Priprema (s) | Vrijeme (s) | Ubrzanje | Isti rezultat |
|---|---:|---:|---:|---:|---|
| Jedan proces, bez Dask-a | 1 | 1,29 | 4,87 | 1,00 | – |
| Dask | 1 | 5,78 | 7,06 | 0,69 | da |
| Dask | 2 | 5,02 | 3,82 | 1,28 | da |
| Dask | 4 | 5,64 | 2,53 | 1,92 | da |
| Dask | 8 | 7,29 | 2,27 | 2,15 | da |

Priprema je pokretanje klastera i kompilacija Numbe u svakom procesu, a kod prvog reda samo kompilacija i obrada jedne prodavnice. Mjeri se jednom, pa nije medijana. Isti rezultat se ovdje provjerava na zbirovima po prodavnici (broj redova, prodaja, `ma_7`, `ma_30`, `zscore` i broj anomalija).

![Ubrzanje Dask-a po broju procesa](results/dask_speedup.png)

- **Dask ima svoj trošak.** Sa jednim procesom je sporiji od obične petlje: 7,06 prema 4,87 s, oko 22 ms po particiji. Numba je toliko brza da se taj trošak vidi.
- **Ubrzanje se zasićuje.** Sa 4 na 8 procesa vrijeme pada samo sa 2,53 na 2,27 s. Mogući razlozi su dijeljenje memorije među jezgrima i trošak samog Dask-a, ali ih nisam posebno mjerio.
- **Za jednu obradu ovog skupa Dask se ne isplati.** Priprema i obrada sa 8 procesa zajedno traju 9,56 s, a u jednom procesu 6,16 s. Dask postaje brži tek od treće obrade na istom klasteru.

## Zaključak

**Najviše je pomogao bolji algoritam.** Profilisanje je pokazalo da se isti prozor čita iznova za svaki red. NumPy i Numba to uklanjaju, a uz to petlju izvršavaju u mašinskom kodu umjesto u Python interpreteru. Na osnovnom skupu je NumPy oko 62 puta brži od bazne verzije, a Numba oko 218 puta, uz isti rezultat. Cilj od 5 puta je time ispunjen sa dvije tehnike.

**Sama paralelizacija je pomogla mnogo manje.** Multiprocessing zadržava spori račun i samo ga dijeli na 8 procesa. Na 73.000 redova je oko 4,5 puta sporiji od bazne verzije, jer pokretanje procesa traje duže od računa. Sa više podataka postaje isplativiji: 1,5 puta brži na 730.000 redova i 3,46 puta na 2.920.000, što je i dalje ispod cilja.

**Numba je najbrža, ali se prvi poziv plaća.** Sa kompilacijom (1,24 s) je na osnovnom skupu samo oko 4,4 puta brža od bazne verzije. Ako se uračuna i kompilacija, NumPy pretekne tek na 20. pozivu.

**Kada se koja tehnika isplati**

| Tehnika | Isplati se | Ne isplati se |
|---|---|---|
| NumPy | kad se račun može zapisati operacijama nad cijelim nizovima | kad svaki korak zavisi od prethodnog na složen način |
| Numba | kad je petlja prirodan zapis, a funkcija se poziva više puta ili na mnogo podataka | za jedan kratak poziv, jer se čeka kompilacija |
| Multiprocessing | kad je posao po procesu dug, a kod se ne može lako prepraviti | na malim podacima, jer pokretanje procesa i kopiranje podataka koštaju više od računa |
| Dask | kad podaci ne staju u memoriju ili obrada traje mnogo duže od pokretanja klastera | kad jedan proces sa brzom funkcijom završi za nekoliko sekundi |

**Ograničenja**

- Podaci su sintetički i uredni: sortirani, bez preskočenih dana. Stvarne podatke bi prvo trebalo dopuniti i sortirati.
- `units_sold` mora biti cijeli broj. Na tome počiva tačnost kumulativnih suma i prepoznavanje devijacije 0.
- Mjerenja su sa jednog računara. Na drugom procesoru bi se odnosi promijenili, naročito kod multiprocessing-a i Dask-a.
- Dask je isproban samo na jednom računaru, a 73 miliona redova se obrađuju prodavnicu po prodavnicu, pa memorija nije bila ograničenje. Njegova glavna prednost, rad na više računara, ovdje nije mjerena.
- Parquet fajlovi su čitani odmah poslije pisanja, pa su vjerovatno bili u keš memoriji sistema. Sa sporijim diskom bi čitanje uzelo veći dio vremena.
