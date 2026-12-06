# AS GPU Benchmark
### Aplikacja do badania wydajności i efektywności energetycznej kart graficznych NVIDIA podczas renderowania scen w programie Blender.

**Funkcjonalności:**
- automatyczne uruchamianie renderowania w Blenderze,
- wykonywanie opcjonalnego renderu rozgrzewkowego,
- monitorowanie mocy, temperatury, wykorzystania GPU i pamięci VRAM,
- pomiar czasu całego procesu Blender,
- pomiar właściwej fazy renderowania,
- obliczanie zużycia i kosztu energii,
- wykonywanie wielu powtórzeń testu,
- zapis wyników do CSV i JSON,
- generowanie wykresów PNG,
- podgląd telemetrii GPU w interfejsie graficznym.

**Wymagania:**
- Windows 11 (ewentualnie Windows 10, ale brak przetestowania),
- karta graficzna NVIDIA,
- sterownik NVIDIA udostępniający nvidia-smi,
- zainstalowany Blender,
- scena testowa w formacie .blend.
- Wersja EXE nie wymaga osobnej instalacji Pythona.

**Uruchomienie wersji EXE:**
- Pobrać archiwum z sekcji Releases.
- Rozpakować całe archiwum ZIP.
- Uruchomić AS_GPU_Benchmark.exe.
- Wskazać plik blender.exe.
- Wskazać scenę w formacie .blend.
- Wybrać katalog wyników.
- Ustawić parametry i uruchomić benchmark.
- W przypadku wersji onedir nie należy przenosić samego pliku EXE poza katalog aplikacji.

**Uruchomienie z kodu źródłowego:**

- Utworzenie i aktywowanie środowiska:
- py -m venv .venv
.\.venv\Scripts\Activate.ps1

**Instalacja zależności:**
- python -m pip install -r requirements.txt

**Uruchomienie programu:**
- python main.py

**Pliki wynikowe:**
- Dla każdej sesji tworzony jest osobny katalog zawierający:
- sesja_config.json – konfigurację i status sesji,
- as_wyniki.csv – wyniki poszczególnych pomiarów,
- as_podsumowanie.csv – podsumowanie całej serii,
- run_XX_probki_gpu.csv – surowe próbki GPU,
- pliki JSON ze znacznikami renderowania,
- wykresy mocy, temperatury, wykorzystania GPU, czasu i energii.

**Metodyka:**
Czas całego procesu obejmuje uruchomienie Blendera, wczytanie sceny, renderowanie oraz zakończenie procesu.
Czas właściwego renderowania jest wyznaczany pomiędzy zdarzeniami render_init i render_complete Blender API.
Energia GPU jest obliczana metodą trapezów na podstawie próbek poboru mocy i odstępów czasowych między próbkami.

**Ograniczenia:**
- Obsługiwane są karty NVIDIA dostępne przez nvidia-smi.
- Pomiar energii dotyczy GPU, a nie całego komputera.
- Dokładność wyników zależy od danych sterownika i ustawionego interwału próbkowania.

Autor:
**Adrian Szymala**

Wersja
1.0
