#Obsługa plików csv
import csv
#Obliczanie podstawowych statystyk
import statistics
#Pozwala na uruchomienie Blendera
import subprocess
#Import wątki
import threading
#Pomiar czasu
import time
#Zapis daty i godziny
from datetime import datetime
#Obsługa ścieżek i plików
from pathlib import Path
#Import klasy asNvidiaGpuMonitor
from as_monitor_gpu import asNvidiaGpuMonitor
#Import funkcji as_oblicz_statystyki_gpu i as_oblicz_koszt_renderu
from as_analiza import(
    as_oblicz_statystyki_gpu,
    as_oblicz_koszt_renderu
)
#Import funkcji as_utworz_wykresy_porowniania i as_utworz_wykresy_powtorzen z as_wykresy
from as_wykresy import(
    as_utworz_wykres_porownania,
    as_utworz_wykresy_powtorzen
)

#--------------------
#Część konfiguracyjna
#--------------------

# Ścieżka rzeczywistej lokalizacji blender.exe
as_BLENDER_PATH = Path(r"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")

# Ścieżka do renderu testowego
as_RENDER_PATH = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_render/as_test.blend")

# Katalog wyników benchmarku
as_WYNIKI_PATH_DIR = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_wyniki")

#Numer klatki do renderowania
as_NUMER_KLATKI = 1

#Ustawienie minimalnego numeru rendoerowanej klatki 
as_MINIMALNY_NUMER_KLATKI = 1

#Ustawienie maksymalnego numeru renderowanej klatki
as_MAKSYMALNY_NUMER_KLATKI = 100

#Liczba wykonanych pomiarów
as_LICZBA_WYKONYWANYCH_TESTOW = 2

#Czy wykonać render rozgrzewkowy przed pomiarem czasu renderowania (True/False)
as_ROZGRZEWKA_ENABLED = True

#Przerwa między kolejnymi pomiarami w sekundach
as_PRZERWA_POMIEDZY_POMIARAMI = 5

#Indeks karty Nvidia. 0 oznacza pierwszą
as_GPU_INDEX = 0

#Czas pomiędzy pobieranymi próbkami GPU
as_INTERWAL_PROBKI = 0.5

#Cena za 1kWh energii
as_CENA_ZA_KWH = 1.5
#----------------------------

#--------
#Zmienne stanu aktualnego statusu benchmarku
#--------
#Przechowuje informacje, że użytkownik chce przerwać test
as_ZATRZYMAJ_EVENT = threading.Event()
#Aktualnie działający proces Blendera
as_AKTUALNY_PROCES = None
#Przekazanie aktualnego postępu Benchmarku do GUI
as_CALLBACK_POSTEP = None
#Przekazanie aktualnej telemetrii do GUI
as_CALLBACK_TELEMETRIA = None
#---------------------------------------------------------------------

#------
#Przerwanie benchmarku przez użytkownika
#------
class as_PrzerwanieBenchmarkError(Exception):
    pass
#--------------------------------------------

#------
#Przywraca stan poprzedzający rozpoczęcie nowej sesji
#------
def as_reset_stan_sesji():

    global as_AKTUALNY_PROCES

    as_ZATRZYMAJ_EVENT.clear()
    as_AKTUALNY_PROCES=None
#------------------------------

#-------
#Zgłasza żądanie przerwania wykonywania benchmarku
#-------
def as_zadanie_stop():

    global as_AKTUALNY_PROCES
    
    as_ZATRZYMAJ_EVENT.set()

    as_proces = as_AKTUALNY_PROCES

    if as_proces is None:
        return

    if as_proces.poll() is not None:
        return

    print()
    print("Zatrzymywanie procesu Blender...")

    try:
        as_proces.terminate()
        as_proces.wait(timeout=5)

    except subprocess.TimeoutExpired:
        print(
            "Proces nie został zakończony po poleceniu terminate."
            f"Następuje wymuszenie zamknięcia..."
        )

        as_proces.kill()
        as_proces.wait(timeout=5)
    except Exception as as_error:
        print(
            "Próba zatrzymania procesu Blender, zakończona niepowodzeniem."
        )
        print(as_error)
#---------------------------------------------

#---------
#Sprawdzenie, czy użytkownik wybrał Stop.
#---------
def as_sprawdz_zadanie_stop():

    if as_ZATRZYMAJ_EVENT.is_set():
        raise as_PrzerwanieBenchmarkError(
            "Benchmark został przerwany przez użytkownika."
        )
#-------------------------------------------

#--------
#Przekazanie informacji o aktualnym postępie benchmarku do GUI
#--------
def as_przekaz_postep(as_stan, as_zakonczono, as_calosc):
    if as_CALLBACK_POSTEP is not None:
        as_CALLBACK_POSTEP(
            as_stan,
            as_zakonczono,
            as_calosc
        )
#--------------------------------------------------------------

#-------
#Przekazuje bieżącą próbkę GPU do GUI
#-------
def as_przekaz_telemetria(as_probka):
    if as_CALLBACK_TELEMETRIA is not None:
        as_CALLBACK_TELEMETRIA(as_probka)
#-------------------------------------------------------------------

#--------
#Czeka określony czas, reagujac na żądanie Stop użytkownika.
#--------
def as_czekaj_jesli_stop(as_sekundy):

    if (as_sekundy) <= 0:
        return

    as_czas_koncowy = time.perf_counter() + as_sekundy

    while time.perf_counter() < as_czas_koncowy:
        as_sprawdz_zadanie_stop()

        as_pozostaly_czas = as_czas_koncowy - time.perf_counter()

        as_ZATRZYMAJ_EVENT.wait(
            timeout=min(0.2, as_pozostaly_czas)
        )
    as_sprawdz_zadanie_stop()
#--------------------------------------------------------------------------------

#----------
#WALIDACJA KONFIGURACJI (wykrycie błędu zatrzymuje test)
#----------
def as_sprawdzenie_konfiguracji():
    """Sprawdza poprawność konfiguracji benchmarku, w tym ścieżki do plików i katalogów"""

    if not as_BLENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku blender.exe w ścieżce: {as_BLENDER_PATH}")
    
    if not as_RENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku renderu testowego w ścieżce: {as_RENDER_PATH}")

    if as_LICZBA_WYKONYWANYCH_TESTOW <= 0:
        raise ValueError("Liczba pomiarów musi być liczbą większą od 0.")

    if not (
        as_MINIMALNY_NUMER_KLATKI
        <= as_NUMER_KLATKI
        <= as_MAKSYMALNY_NUMER_KLATKI
    ):
        raise ValueError(
            "Numer renderowanej klatki musi znajdować "
            f"się w zakresie od "
            f"{as_MINIMALNY_NUMER_KLATKI} do "
            f"{as_MAKSYMALNY_NUMER_KLATKI}."
        )
    
    if as_PRZERWA_POMIEDZY_POMIARAMI < 0:
        raise ValueError("Przerwa między pomiarami nie może być liczbą ujemną.")

    if as_INTERWAL_PROBKI <= 0:
        raise ValueError("Inetrwał monitorowania musi być większy niż 0.")

    print("Sprawdzenie dostępu do karty NVIDIA....")

    as_monitor = asNvidiaGpuMonitor(
        as_gpu_index = as_GPU_INDEX,
        as_interwal_probki=as_INTERWAL_PROBKI,
    )

    as_dane_gpu = as_monitor.as_walidacja()

    print(f"Wykryto: {as_dane_gpu['nazwa_gpu']}")

    if as_dane_gpu["moc_w"] is not None:
        print(
            f"Aktualna moc GPU: {as_dane_gpu['moc_w']:.2f} W"
        )
    else: 
        print(
            "Ostrzeżenie: nie uzyskano infomracji o poborze mocy."
        )

    return as_dane_gpu["nazwa_gpu"]
#-------------------------------------------------------------------


#------------
#Każde uruchomienie benchmarku tworzy osobny katalog, żeby wyniki nie zostały nadpisane
#------------
def as_utworz_katalog_sesji():
    """Tworzy osobne katalogi dla każdej sesji testowej w katalogu wyników benchmarku"""

    #Utworzenie nazwy sesji na podstawie aktualnej daty i czasu w formacie YYYY-MM-DD_HH-MM-SS
    as_nazwa_sesji = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S"
    )

    #Tworzenie katalogu sesji w katalogu wyników benchmarku
    as_katalog_sesji = as_WYNIKI_PATH_DIR / as_nazwa_sesji

    #Tworzenie katalogu sesji, jeśli nie istnieje
    as_katalog_sesji.mkdir(
        parents=True, 
        exist_ok=False
    )

    return as_katalog_sesji
#------------------------------------------------------------------------------------------

#---------
#Funkcja wykonania pojedyńczego renderu, dodatkowo mierzy cczas działania procesu Blender
#---------
def as_renderowanie_blender(as_run_name, as_monitor_gpu=True):
    """Uruchamia renderowanie sceny testowej oraz zwraca czas wykonywania renderu"""

    global as_AKTUALNY_PROCES

    as_sprawdz_zadanie_stop()

    #Polecenie Blendera do uruchomienia renderowania sceny testowej w trybie batch (format blender.exe - b -f <numer_klatki> <scena_testowa.blend>)
    as_command = [
        str(as_BLENDER_PATH),
        "-b", 
        str(as_RENDER_PATH),
        "-f", 
        str(as_NUMER_KLATKI)
    ]

    print()
    print("=" * 60)
    print(f"Uruchamianie: {as_run_name}")
    print(f"Scena testowa: {as_RENDER_PATH}")
    print(f"Numer renderowanej klatki: {as_NUMER_KLATKI}")
    print(f"Monitoring GPU: {'tak' if as_monitor_gpu else 'nie'}")
    print("=" * 60)

    #Wyczyszczenie monitora
    as_monitor = None
    as_probki_gpu = []
    as_kod_zwrotny = None

    if as_monitor_gpu:
        as_monitor = asNvidiaGpuMonitor(
            as_gpu_index=as_GPU_INDEX,
            as_interwal_probki=as_INTERWAL_PROBKI,
            as_callback_probka=as_przekaz_telemetria,
        )

    #Pomiar czasu inicjalizacji wykonywania testu
    as_czas_startu = time.perf_counter()

    try:
        as_AKTUALNY_PROCES = subprocess.Popen(as_command)
        if as_monitor is not None:
            as_monitor.as_start()
        
        while as_AKTUALNY_PROCES.poll() is None:

            if as_ZATRZYMAJ_EVENT.is_set():
                as_zadanie_stop()
                break

            as_ZATRZYMAJ_EVENT.wait(timeout=0.2)

        as_kod_zwrotny = (
            as_AKTUALNY_PROCES.wait()
        )
         
    
    finally:
        if as_monitor is not None:
            as_probki_gpu = as_monitor.as_stop()

        #Pomiar czasu zakończenia działania testu
        as_czas_końca = time.perf_counter()

        as_AKTUALNY_PROCES = None
    
    #Obliczenie czasu renderowania 
    as_calkowity_czas_procesu = as_czas_końca - as_czas_startu

    as_sprawdz_zadanie_stop()

    if as_kod_zwrotny != 0: 
        raise RuntimeError(
            f"Blender zakończył pracę z kodem błędu: {as_kod_zwrotny}"
        )
    
    print()
    print(f"Zakończono: {as_run_name}")
    print(f"Czas wykonania: {as_calkowity_czas_procesu:.3f} sekund")

    if as_monitor_gpu:
        print(
            f"Liczba zebranych próbek GPU: {len(as_probki_gpu)}"
        )

        if as_monitor.as_errors:
            print(
                f"Liczba błędów odczytu GPU: {len(as_monitor.as_errors)}"
            )
    #Zwrócenie czasu renderowania
    return as_calkowity_czas_procesu, as_probki_gpu
#------------------------------------------------------------------

#-----------
#Rozgrzewka przygotowuje GPU przed właściwą serią pomiarową, która nie jest uwzględniania w statystykach
#-----------
def as_renderowanie_rozgrzewkowe():
    """Wykonuje render rozgrzewkowy bez zapisywania wyników do plisu CSV """

    if not as_ROZGRZEWKA_ENABLED:
        print("Pomijanie renderu rozgrzewkowego.")
        return

    as_sprawdz_zadanie_stop()

    as_przekaz_postep(
        as_stan="Rozgrzewka",
        as_zakonczono=0,
        as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
    )
        
    

    print()
    print("Rozpoczynanie renderu rozgrzewkowego...")

    #Czas trwania renderu rozgrzewkowego

    as_czas_rozgrzewki, as_nieurzywane_probki = as_renderowanie_blender(
        as_run_name="render rozgrzewkowy",
        as_monitor_gpu=False,
    )
    
    print(f"Zakończono render rozgrzewkowy. Czas wykonania: {as_czas_rozgrzewki:.3f} sekund")

    print(
        f"Rozgrzewka zakończona. Przechodzę do właściwego renderowania testowego."
    )

    if as_PRZERWA_POMIEDZY_POMIARAMI > 0:
        print (
            f"Oczekiwanie {as_PRZERWA_POMIEDZY_POMIARAMI} sekund przed rozpoczęciem testowego renderowania..."
        )
        as_czekaj_jesli_stop(as_PRZERWA_POMIEDZY_POMIARAMI)
#----------------------------------------------------------------

#------------
#Funkcja odpowiada za zapis nieprzetowrzonych probkek gpu
#------------
def as_zapisz_probki_gpu(
        as_probki,
        as_run_number,
        as_katalog_sesji

):
    as_nazwa_pliku = f"run_{as_run_number:02d}_probki_gpu.csv"
    as_csv_path = as_katalog_sesji / as_nazwa_pliku

    with as_csv_path.open(
        mode="w",
        newline="",
        encoding="utf-8-sig",
    ) as as_plik_csv:
        as_writer = csv.writer(
            as_plik_csv,
            delimiter=";"
        )

        as_writer.writerow([
            "czas_s",
            "nazwa_gpu",
            "moc_w",
            "temperatura_c",
            "uzycie_gpu_proc",
            "pamiec_gpu_mb"
        ])

        for as_probka in as_probki:
            as_writer.writerow([
                f"{as_probka['czas_s']:.3f}",
                as_probka["nazwa_gpu"],
                as_formatowanie_warunkowe(
                    as_probka["moc_w"], 3
                ),
                as_formatowanie_warunkowe(
                    as_probka["temperatura_c"], 1
                ),
                as_formatowanie_warunkowe(
                    as_probka["wykorzystanie_gpu_procent"], 1
                ),
                as_formatowanie_warunkowe(
                    as_probka["wykorzystanie_pamieci_mb"], 1
                ),
            ])
    print(f"Próbki GPU zapisano w :\n{as_csv_path}")
#----------------------------------------------------------------------------------------


#--------------
#Funkcja, która zapisuje każdy pomiar, jako słownik, a wszystkie pomiary następnie gromadzone są na liscie
#--------------
def as_seria_renderowania(as_katalog_sesji):
    """Wykonuje wszystkie właściwe powtórzenia testu."""

    # Lista przechowująca wyniki wszystkich pomiarów.
    as_wyniki = []

    for as_numer_testu in range(1, as_LICZBA_WYKONYWANYCH_TESTOW + 1):

        as_sprawdz_zadanie_stop()

        as_przekaz_postep(
            as_stan=(
                f"Pomiar {as_numer_testu} z {as_LICZBA_WYKONYWANYCH_TESTOW}"
            ),
            as_zakonczono=as_numer_testu - 1,
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )

        as_run_name = (
            f"pomiar {as_numer_testu} z {as_LICZBA_WYKONYWANYCH_TESTOW}"
        )

        as_czas_renderowania, as_probki_gpu = as_renderowanie_blender(
            as_run_name,
            as_monitor_gpu=True,
        )

        as_statystyki_gpu = as_oblicz_statystyki_gpu(
            as_probki=as_probki_gpu,
            as_calkowity_czas_procesu_s=as_czas_renderowania
        )

        as_koszt_energii = as_oblicz_koszt_renderu(
            as_energia_kwh=as_statystyki_gpu["energia_kwh"],
            as_koszt_za_kwh=as_CENA_ZA_KWH
        )

        as_statystyki_gpu["koszt_energii"] = as_koszt_energii

        # Słownik opisujący jeden pomiar.
        as_wynik = {
            "as_numer_testu": as_numer_testu,
            "as_data_testu": datetime.now().isoformat(
                timespec="seconds"
            ),
            "as_czas_renderowania_s": as_czas_renderowania,
            **as_statystyki_gpu
        }

        # Dodanie pojedynczego wyniku do listy.
        as_wyniki.append(as_wynik)

        as_zapisz_probki_gpu(
            as_probki=as_probki_gpu,
            as_run_number=as_numer_testu,
            as_katalog_sesji=as_katalog_sesji
        )

        as_utworz_wykresy_powtorzen(
            as_probki=as_probki_gpu,
            as_numer_testu=as_numer_testu,
            as_katalog_sesji=as_katalog_sesji,
        )

        as_podsumowanie_gpu_pojedynczego_renderu(as_wynik)

        as_przekaz_postep(
            as_stan=(
                f"Ukończono pomiar {as_numer_testu} z {as_LICZBA_WYKONYWANYCH_TESTOW}"
            ),
            as_zakonczono=as_numer_testu,
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )

        if as_numer_testu < as_LICZBA_WYKONYWANYCH_TESTOW:  
            print(
                f"Oczekiwanie {as_PRZERWA_POMIEDZY_POMIARAMI} sekund przed kolejnym pomiarem..."
            )
            as_czekaj_jesli_stop(as_PRZERWA_POMIEDZY_POMIARAMI)

    

    return as_wyniki
#------------------------------------------------------------------------------------

#------------
#Wyświetla statystyki GPU dla jednego pomiaru
#------------
def as_podsumowanie_gpu_pojedynczego_renderu(as_wynik):

    print()
    print("Podsumowanie telemtrii GPU:")

    print(f"Liczba próbek: {as_wynik['liczba_probek']}")

    as_wyswietlanie_warunkowe(
        "   Średnia moc",
        as_wynik["sredni_pobor_mocy_w"],
        "w"
    )

    as_wyswietlanie_warunkowe(
        "   Maksymalna moc",
        as_wynik["maksymalny_pobor_mocy_w"],
        "w"
    )

    as_wyswietlanie_warunkowe(
        "   Średnia temperatura",
        as_wynik["srednia_temperatura_c"],
        "°C"
    )

    as_wyswietlanie_warunkowe(
        "   Maksymalna temperatura",
        as_wynik["maksymalna_temperatura_c"],
        "°C"
    )

    as_wyswietlanie_warunkowe(
        "   Średnie wykorzystanie GPU",
        as_wynik["srednie_zuzycie_procent"],
        "%"
    )

    as_wyswietlanie_warunkowe(
        "   Maksymalne użycie VRAM",
        as_wynik["maksymalne_wykorzystanie_vram_mb"],
        "MB"
    )

#-------------------------------------------------------------------------------


#------------------
#Z listy winików wybierane są czasy, na podstawie których obliczane są wyniki serii
#------------------

def as_oblicz_statystyki(as_wyniki):
    """ Oblicza statystyki czasu wykonania renderowania dla wszystkich powtórzeń testu"""

    as_czasy_renderowania = [as_wynik["as_czas_renderowania_s"] for as_wynik in as_wyniki]
    
    if len(as_czasy_renderowania) >= 2:
        as_odchylenie_standardowe = statistics.stdev(as_czasy_renderowania)
    else:
        as_odchylenie_standardowe = 0.0


    return{
        "as_liczba_powtorzen": len(as_czasy_renderowania),
        "as_sredni_czas_s": statistics.mean(as_czasy_renderowania),
        "as_mediana_czasu_s": statistics.median(as_czasy_renderowania),
        "as_minimalny_czas_s": min(as_czasy_renderowania),
        "as_maksymalny_czas_s": max(as_czasy_renderowania),
        "as_odchylenie_standardowe_s": as_odchylenie_standardowe
    }
#-------------------------------------------------------

#-------------
#Utworzony plik zawiera wszystkie wyniki właściwych prób, zapisywane w osobnych wierszach
#-------------
def as_zapis_pomiarow(as_wyniki, as_katalog_sesji):
    """Zapisuje wszystkie pomiary do pliku CSV."""

    as_csv_path = (as_katalog_sesji / "as_wyniki.csv")

    with as_csv_path.open(
        mode="w",
        newline="",
        encoding="utf-8-sig",
    ) as as_csv_file:

        as_writer = csv.writer(
            as_csv_file,
            delimiter=";",
        )

        as_writer.writerow([
            "numer_pomiaru",
            "data_testu",
            "scena",
            "numer_klatki",
            "calkowity_czas_s",
            "liczba_probek_gpu",
            "srednia_moc_w",
            "maksymalna_moc_w",
            "srednia_temperatura_c",
            "maksymalna_temperatura_c",
            "srednie_uzycie_gpu_proc",
            "maksymalne_uzycie_pamieci_mb",
            "energia_gpu_wh",
            "energia_gpu_kwh",
            "rendery_na_godzine",
            "rendery_na_kwh",
            "koszt_energii_renderu_zl"
        ])

        for as_wynik in as_wyniki:
            as_writer.writerow([
                as_wynik["as_numer_testu"],
                as_wynik["as_data_testu"],
                as_RENDER_PATH.name,
                as_NUMER_KLATKI,
                as_wynik["as_czas_renderowania_s"],
                as_wynik["liczba_probek"],
                as_formatowanie_warunkowe(
                    as_wynik["sredni_pobor_mocy_w"]
                ),
                as_formatowanie_warunkowe(
                    as_wynik["maksymalny_pobor_mocy_w"]
                ),
                as_formatowanie_warunkowe(
                    as_wynik["srednia_temperatura_c"],
                    2,
                ),
                as_formatowanie_warunkowe(
                    as_wynik["maksymalna_temperatura_c"],
                    0,
                ),
                as_formatowanie_warunkowe(
                    as_wynik["srednie_zuzycie_procent"]
                ),
                as_formatowanie_warunkowe(
                    as_wynik["maksymalne_wykorzystanie_vram_mb"]
                ),
                as_formatowanie_warunkowe(
                    as_wynik["energia_wh"], 6
                ),
                as_formatowanie_warunkowe(
                    as_wynik["energia_kwh"], 9
                ),
                as_formatowanie_warunkowe(
                    as_wynik["rendery_na_godzine"], 3
                ),
                as_formatowanie_warunkowe(
                    as_wynik["rendery_na_kwh"], 3
                ),
                as_formatowanie_warunkowe(
                    as_wynik["koszt_energii"], 6
                )

            ])

    print(
        f"Zapisano pomiary:\n{as_csv_path}"
    )
#---------------------------------------------------------------

#-------------
#Zawiera parametry scen oraz statystyki, obliczone na podstawie właściwych pomiarów
#-------------

def as_zapisz_podsumowanie(as_statystyki_wyniki, as_nazwa_gpu, as_katalog_sesji):
    """Zapisuje podsumowanie statystyk do .csv"""

    as_csv_path = as_katalog_sesji /"as_podsumowanie.csv"

    with as_csv_path.open(
        mode="w",
        newline="",
        encoding="utf-8-sig",
    ) as as_csv_file: 

        as_writer = csv.writer(
            as_csv_file,
            delimiter=";",
        )

        as_writer.writerow([
            "parametr",
            "wartość",
        ])

        as_writer.writerow(["gpu", as_nazwa_gpu])
        as_writer.writerow(["scena", as_RENDER_PATH.name,])
        as_writer.writerow(["numer_klatki", as_NUMER_KLATKI])

        as_writer.writerow(["interwał_monitorowania_s", as_INTERWAL_PROBKI])

        as_writer.writerow([
            "liczba_pomiarów",
            as_statystyki_wyniki["as_liczba_powtorzen"],
        ])

        as_writer.writerow([
            "sredni_czas_s",
            f"{as_statystyki_wyniki['as_sredni_czas_s']:.3f}"
        ])

        as_writer.writerow([
            "mediana_czasu_s",
            f"{as_statystyki_wyniki['as_mediana_czasu_s']:.3f}"
        ])

        as_writer.writerow([
            "minimalny_czas_s",
            f"{as_statystyki_wyniki['as_minimalny_czas_s']:.3f}"
        ])

        as_writer.writerow([
            "maksymalny_czas_s",
            f"{as_statystyki_wyniki['as_maksymalny_czas_s']:.3f}"
        ])

        as_writer.writerow([
            "odchylenie_standardowe_s",
            f"{as_statystyki_wyniki['as_odchylenie_standardowe_s']:.3f}"
        ])

        as_writer.writerow([
            "cena_energii_zl_kwh", as_CENA_ZA_KWH
        ])

    print(f"Podsumowanie zapisano w:\n{as_csv_path}")
#------------------------------------------------------------------------------------------

#---------------
#Pozwala na wyświetlenie podsumowania w terminalu
#---------------

def as_wyswietl_podsumowanie(as_statystyki_wyniki):
    """Wyświetla podsumowanie w terminalu"""

    print()
    print("=" *60)
    print("PODSUMOWANIE BENCHMARKU")
    print("=" * 60)

    print(
        f"Liczba pomiarów: ",
        f"{as_statystyki_wyniki['as_liczba_powtorzen']}"
    )

    print(
        f"Średni czas: ",
        f"{as_statystyki_wyniki['as_sredni_czas_s']:.3f} sekund"
    )

    print(
        f"Mediana: "
        f"{as_statystyki_wyniki['as_mediana_czasu_s']:.3f} sekund"
    )

    print(
        f"Najkrótszy czas",
        f"{as_statystyki_wyniki['as_minimalny_czas_s']:.3f} sekund"
    )

    print(
        f"Najdłuższy czas: "
        f"{as_statystyki_wyniki['as_maksymalny_czas_s']:.3f} sekund"
    )

    print(
        f"Odchylenie standardowe: "
        f"{as_statystyki_wyniki['as_odchylenie_standardowe_s']:.3f} sekund"
    )

    print("=" * 60)
#---------------------------------------------------------------------------------------

#-----------
#Formatuje liczbę albo zwraca pusty tekst
#-----------
def as_formatowanie_warunkowe(as_wartosci, as_miejsca_po_przecinku=3):

    if as_wartosci is None:
        return ""

    return f"{as_wartosci:.{as_miejsca_po_przecinku}f}"
#---------------------------------------------

#----------
#Wyświetla liczbę albo informacje o braku danych
#----------
def as_wyswietlanie_warunkowe(as_etykieta, as_wartosci, as_jednostka):
    if as_wartosci is None:
        print(f"{as_etykieta}: brak danych")
    else:
        print(f"{as_etykieta}: {as_wartosci:.2f} {as_jednostka}")
#--------------------------------------------------------------------------------


def main():

    as_katalog_sesji = None
    as_wyniki = []

    try:
        as_reset_stan_sesji()

        as_nazwa_gpu = as_sprawdzenie_konfiguracji()

        as_katalog_sesji = (as_utworz_katalog_sesji())

        print("Rozpoczynanie sesji benchmarkowej.")
        print(f"Blender: {as_BLENDER_PATH}")
        print(f"Scena: {as_RENDER_PATH}")
        print(f"Liczba pomiarów: {as_LICZBA_WYKONYWANYCH_TESTOW}")
        print(f"Interwał monitorowania: {as_INTERWAL_PROBKI} s")
        print(f"Katalog sesji: {as_katalog_sesji}")

        as_renderowanie_rozgrzewkowe()

        as_wyniki = as_seria_renderowania(
            as_katalog_sesji
        )

        as_sprawdz_zadanie_stop()

        as_utworz_wykres_porownania(
            as_wyniki=as_wyniki,
            as_katalog_sesji=as_katalog_sesji
        )

        as_statystyki_wyniki = (as_oblicz_statystyki(as_wyniki))

        as_zapis_pomiarow(
            as_wyniki,
            as_katalog_sesji,
        )

        as_zapisz_podsumowanie(
            as_statystyki_wyniki,
            as_nazwa_gpu,
            as_katalog_sesji
        )

        as_wyswietl_podsumowanie(as_statystyki_wyniki)

        as_przekaz_postep(
            as_stan="Benchmark zakończony",
            as_zakonczono=as_LICZBA_WYKONYWANYCH_TESTOW,
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )

        print()
        print(
            "Benchmark zakończony powodzeniem."
        )
        print(
            f"Wyniki znajdują się w:\n"
            f"{as_katalog_sesji}"
        )

        return{
            "as_status": "ukonczono",
            "as_katalog_sesji": as_katalog_sesji,
            "as_wykonane_testy": len(as_wyniki)
        }

    except as_PrzerwanieBenchmarkError:
        print()
        print("=" * 60),
        print("BENCHMARK ZOSTAŁ PRZERWANY.")
        print("=" * 60)

        as_przekaz_postep(
            as_stan="Benchmark przerwany",
            as_zakonczono=len(as_wyniki),
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )

        if as_katalog_sesji is not None:
            print("Pliki ukończonych pomiarów znajduja się w:")
            print(as_katalog_sesji)

        return{
            "as_status": "przerwano",
            "as_katalog_sesji": as_katalog_sesji,
            "as_wykonane_testy": len(as_wyniki)
        }

    except Exception as as_error:
        print()
        print("Nie udało się wykonać testu.")
        print(f"Rodzaj błędu: {type(as_error).__name__}" )
        print(f"Szczegóły: {as_error}")

        as_przekaz_postep(
            as_stan="Wystąpił błąd.",
            as_zakonczono=len(as_wyniki),
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )

        return{
            "as_status": "error",
            "as_katalog_sesji": as_katalog_sesji,
            "as_wykonane_testy": len(as_wyniki),
            "as_error": str(as_error)
        }
    finally:

        global as_AKTUALNY_PROCES
        as_AKTUALNY_PROCES = None


if __name__ == "__main__":
    main()
