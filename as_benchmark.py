"""
Sterowanie przebiegiem sesji benchmarkowej.
Realizowanie walidacji konfiguracji, uruchamiania programu Blender, monitorowania GPU, obliczania statystyk oraz zapisywania wyników
i wykresów w katalogu sesji.
Rozdzielanie czasu całego procesu Blender od czasu właściwej fazy renderowania wyznaczonej przez zdarzenia Blender API.
"""

# Obsługa plików wynikowych i konfiguracyjnych.
import csv
import json

# Operacje systemowe oraz uruchamianie procesu Blender.
import os
import platform
import subprocess
import sys

# Obliczenia statystyczne, obsługa wątków i pomiar czasu.
import statistics
import threading
import time

# Obsługa dat, ścieżek i plików.
from datetime import datetime
from pathlib import Path

# Monitorowanie telemetrii GPU za pomocą nvidia-smi.
from as_monitor_gpu import (
    as_NvidiaGpuMonitor,
    as_pobierz_sciezke_nvidia_smi
)

# Obliczanie statystyk energetycznych i kosztu renderowania.
from as_analiza import (
    as_oblicz_statystyki_gpu,
    as_oblicz_koszt_renderu,
)

# Tworzenie wykresów pojedynczych i porównawczych.
from as_wykresy import (
    as_utworz_wykres_porownania,
    as_utworz_wykresy_powtorzen,
    as_utworz_wykresy_fazy_renderowania,
    as_utworz_wykresy_porownawcze_fazy_renderowania,
)

# Moduł z pobieraniem i tworzeniem katalogu projektowego
from as_sciezki import (as_pobierz_katalog_zasobow)

#----------------
# Wyznaczenie flagi ukrywajacej okno konsoli
#----------------
def as_pobierz_flage_ukrytego_okna():
    
    if os.name == "nt":
        return subprocess.CREATE_NO_WINDOW

    return 0
#------------------------------------------------------

#--------------------
#Część konfiguracyjna
#--------------------

#Ścieżka rzeczywistej lokalizacji blender.exe
as_BLENDER_PATH = Path(r"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")

#Ścieżka do renderu testowego
as_RENDER_PATH = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_render/as_test.blend")

#Katalog wyników benchmarku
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

#Ścieżka folderu projektowego
as_FOLDER_PROJEKTOWY = (as_pobierz_katalog_zasobow())

#Skrypy działania obserwatora renderu
as_OBSERWATOR_SKRYPT_BLENDER = (
    as_FOLDER_PROJEKTOWY / "as_obserwator_renderowania_blender.py"
)

#Nazwa aplikacji
as_NAZWA_APLIKACJI = "Benchmark karty graficznej NVIDIA za pomocą Blendera"

#Wersja aplikacji
as_WERSJA_APLIKACJI = "0.13.0"
#---------------------------------------------------------------------


#--------
#Zmienne stanu aktualnego statusu benchmarku
#--------
# Zdarzenie wykorzystywane do zgłoszenia przerwania benchmarku.
as_ZATRZYMAJ_EVENT = threading.Event()

# Referencja do aktualnego procesu Blender umożliwiająca jego kontrolowane zakończenie.
as_AKTUALNY_PROCES = None

# Funkcje zwrotne przekazujące postęp i telemetrię do GUI.
as_CALLBACK_POSTEP = None
#Przekazanie aktualnej telemetrii do GUI
as_CALLBACK_TELEMETRIA = None
#---------------------------------------------------------------------

#------
# Rozróżnienie przerwania przez użytkownika od błędu programu.
#------
class as_PrzerwanieBenchmarkError(Exception):
    pass
#--------------------------------------------

#------
# Przywrócenie stanu początkowego przed nową sesją.
#------
def as_reset_stan_sesji():

    global as_AKTUALNY_PROCES

    as_ZATRZYMAJ_EVENT.clear()
    as_AKTUALNY_PROCES=None
#------------------------------

#-------
# Zgłoszenie żądania zatrzymania benchmarku.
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
        # Próba kontrolowanego zakończenia procesu.
        as_proces.terminate()
        as_proces.wait(timeout=5)

    except subprocess.TimeoutExpired:
        print(
            "Proces nie został zakończony po poleceniu terminate."
            f"Następuje wymuszenie zamknięcia..."
        )

        # Wymuszenie zakończenia po przekroczeniu czasu oczekiwania.
        as_proces.kill()
        as_proces.wait(timeout=5)
    except Exception as as_error:
        print(
            "Próba zatrzymania procesu Blender, zakończona niepowodzeniem."
        )
        print(as_error)
#---------------------------------------------

#---------
# Przerwanie aktualnego etapu po zgłoszeniu żądania Stop.
#---------
def as_sprawdz_zadanie_stop():
    """
    Zgłoszenie kontrolowanego wyjatku umozliwiajacego przejscie do obslugi przerwanej sesji
    """

    if as_ZATRZYMAJ_EVENT.is_set():
        raise as_PrzerwanieBenchmarkError(
            "Benchmark został przerwany przez użytkownika."
        )
#-------------------------------------------

#--------
# Przekazanie bieżącego postępu do interfejsu graficznego.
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
# Przekazanie bieżącej próbki GPU do interfejsu graficznego.
#-------
def as_przekaz_telemetria(as_probka):
    if as_CALLBACK_TELEMETRIA is not None:
        as_CALLBACK_TELEMETRIA(as_probka)
#-------------------------------------------------------------------

#--------
# Oczekiwanie z możliwością natychmiastowego przerwania.
#--------
def as_czekaj_jesli_stop(as_sekundy):
    """
    Dzielenie oczekiwania na krótkie odcinki umożliwiająceszybką reakcję na żądanie zatrzymania.
    """

    if (as_sekundy) <= 0:
        return

    as_czas_koncowy = time.perf_counter() + as_sekundy

    while time.perf_counter() < as_czas_koncowy:
        as_sprawdz_zadanie_stop()

        as_pozostaly_czas = as_czas_koncowy - time.perf_counter()

        # Oczekiwanie maksymalniej 0,2 s przed ponownym sprawdzeniem zatrzymania
        as_ZATRZYMAJ_EVENT.wait(
            timeout=min(0.2, as_pozostaly_czas)
        )
    as_sprawdz_zadanie_stop()
#--------------------------------------------------------------------------------

#---------
# Bezpieczne wykonanie polecenia systemowego.
#---------
def as_zbierz_info_srodowiskowe(
        as_komenda,
        as_przerwa_s=10
):
    """
    Zwracanie tekstowego wyniku polecenia albo None w przypadku błędu, przekroczenia czasu lub pustej odpowiedzi.
    """
    try:
        as_komenda_wynik = subprocess.run(
            as_komenda,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=as_przerwa_s,
            creationflags=(
                as_pobierz_flage_ukrytego_okna()
            )
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    if as_komenda_wynik.returncode != 0:
        return None

    as_output_tekst = as_komenda_wynik.stdout.strip()

    if not as_output_tekst:
        return None
    
    return as_output_tekst
#--------------------------------------------------------------------------

#----------
# Pobranie wersji programu Blender z parametru --version.
#----------
def as_get_wersja_blender():
    as_output_tekst = as_zbierz_info_srodowiskowe(
        [str(as_BLENDER_PATH), "--version"]
    )

    if as_output_tekst is None:
        return None

    as_pierwsza_linia_tekstu = as_output_tekst.splitlines()[0].strip()

    return as_pierwsza_linia_tekstu
#--------------------------------------------------------------------

#---------------
# Warunkowa konwersja wartości tekstowej na liczbę całkowitą.
#---------------
def as_parse_na_int_warunkowe(as_wartosc):
    """
    Zwracanie None dla wartości pustych, nieobsługiwanych albo niemożliwych do przekształcenia.
    """

    if as_wartosc is None:
        return None

    as_oczyszczona_wartosc = str(as_wartosc).strip()

    if as_oczyszczona_wartosc in (
        "",
        "N/A",
        "[N/A]",
        "Not Supported"
    ):
        return None

    as_oczyszczona_wartosc = as_oczyszczona_wartosc.replace(
        ",",
        "."
    )

    try:
        return int(float(as_oczyszczona_wartosc))

    except (TypeError, ValueError):
        return None
#--------------------------------------------------------------------

#--------
# Pobranie danych identyfikacyjnych GPU i sterownika.
#--------
def as_get_nvidia_info_gpu():
    """
    Odczytanie nazwy GPU, wersji sterownika, wersji VBIOS i całkowitej pamięci VRAM za pomocą nvidia-smi.
    """
    as_sciezka_nvidia_smi = (as_pobierz_sciezke_nvidia_smi())

    if as_sciezka_nvidia_smi is None:
        return {
            "as_indeks": as_GPU_INDEX,
            "as_nazwa": None,
            "as_wersja_sterownika": None,
            "as_wersja_vbios": None,
            "as_cala_pamiec_mb": None
        }

    as_komenda = [
        str(as_sciezka_nvidia_smi),
        f"--id={as_GPU_INDEX}",
        (
            "--query-gpu="
            "name,"
            "driver_version,"
            "vbios_version,"
            "memory.total"
        ),
        "--format=csv,noheader,nounits"
    ]

    as_output_tekst = as_zbierz_info_srodowiskowe(as_komenda=as_komenda)

    if as_output_tekst is None:
        return{
            "as_indeks": as_GPU_INDEX,
            "as_nazwa": None,
            "as_wersja_sterownika": None,
            "as_wersja_vbios": None,
            "as_cala_pamiec_mb": None
        }

    as_pierwsza_linia_tekstu = as_output_tekst.splitlines()[0]

    as_wartosci = [
        as_wartosc.strip()
        for as_wartosc in as_pierwsza_linia_tekstu.split(",")
    ]

    if len(as_wartosci) != 4:
        return{
            "as_indeks": as_GPU_INDEX,
            "as_nazwa": None,
            "as_wersja_sterownika": None,
            "as_wersja_vbios": None,
            "as_cala_pamiec_mb": None
        }

    return{
        "as_indeks": as_GPU_INDEX,
        "as_nazwa": as_wartosci[0],
        "as_wersja_sterownika": as_wartosci[1],
        "as_wersja_vbios": as_wartosci[2],
        "as_cala_pamiec_mb": as_parse_na_int_warunkowe(as_wartosci[3])
    }
#----------------------------------------------------------------------

#---------
# Zebranie informacji o systemie i środowisku Python.
#---------
def as_get_info_system():
    return{
        "as_system_operacyjny": (
            f"{platform.system()} {platform.release()}"
        ),
        "as_wersja_systemu_operacyjnego": platform.version(),
        "as_architektura": platform.machine(),
        "as_wersja_python": platform.python_version(),
        "as_python_exe": sys.executable
    }
#-------------------------------------------------------------------------

#-----------
# Utworzenie pełnego opisu konfiguracji sesji.
#-----------
def as_utworz_konfiguracje_sesji(
    as_nazwa_gpu,
    as_utworzenie_sesji,
    as_ukonczone_powtorzenia=0,
    as_status_sesji="w_trakcie"
):
    """
    Połączenie informacji o aplikacji, systemie, Blenderze, GPU i parametrach benchmarku w jeden słownik.
    """
    as_info_gpu = as_get_nvidia_info_gpu()

    if not as_info_gpu.get("as_nazwa"):
        as_info_gpu["as_nazwa"] = as_nazwa_gpu

    as_konfiguracja = {
        "as_utworzenie_sesji": as_utworzenie_sesji,
        "as_aktualizacja_sesji": (datetime.now().isoformat(timespec="seconds")),
        "as_status_sesji": as_status_sesji,

        "as_aplikacja":{
            "as_nazwa": as_NAZWA_APLIKACJI,
            "as_wersja": as_WERSJA_APLIKACJI
        },

        "as_system": as_get_info_system(),
        "as_blender": {
            "as_blender_exe": str(as_BLENDER_PATH),
            "as_wersja": as_get_wersja_blender(),
            "as_scena": str(as_RENDER_PATH),
            "as_nazwa_sceny": as_RENDER_PATH.name,
            "as_klatka": as_NUMER_KLATKI,
            "as_skrypt_obserwator": str(as_OBSERWATOR_SKRYPT_BLENDER)
        },

        "as_gpu": as_info_gpu,

        "as_benchmark": {
            "as_liczba_powtorzen": as_LICZBA_WYKONYWANYCH_TESTOW,
            "as_ukonczone_powtorzenia": as_ukonczone_powtorzenia,
            "as_rozgrzewka_enabled": as_ROZGRZEWKA_ENABLED,
            "as_przerwa_miedzy_powtorzeniami_s": as_PRZERWA_POMIEDZY_POMIARAMI,
            "as_interwal_probkowania_s": as_INTERWAL_PROBKI,
            "as_koszt_za_kwh_zl": as_CENA_ZA_KWH
        }
    }

    return as_konfiguracja
#--------------------------------------------------------------------

#---------
# Zachowanie pierwotnego czasu utworzenia sesji.
#---------
def as_pobierz_czas_utworzenia_sesji(as_sciezka_konfiguracji):
    """
    Odczytanie czasu utworzenia z istniejącego pliku. Zastosowanie aktualnego czasu w przypadku braku
    albo uszkodzenia konfiguracji.
    """

    as_aktualny_czas = datetime.now().isoformat(timespec="seconds")
    if not as_sciezka_konfiguracji.is_file():
        return as_aktualny_czas

    try:
        with as_sciezka_konfiguracji.open(
            mode="r",
            encoding="utf-8"
        )as as_plik:
            as_stara_konfiguracja = json.load(
                as_plik
            )
    except (OSError, json.JSONDecodeError):
        return as_aktualny_czas
    if not isinstance(
        as_stara_konfiguracja,
        dict
    ): 
        return as_aktualny_czas

    as_czas_utworzenia = (as_stara_konfiguracja.get("as_utworzenie_sesji"))

    if not isinstance(
        as_czas_utworzenia,
        str
    ):
        return as_aktualny_czas
    as_czas_utworzenia = as_czas_utworzenia.strip()

    if not as_czas_utworzenia:
        return as_aktualny_czas
    return as_czas_utworzenia
#-------------------------------------------------------

#----------
# Atomowy zapis konfiguracji sesji do pliku JSON.
#----------
def as_zapisz_konfiguracje_sesji(
    as_katalog_sesji,
    as_nazwa_gpu,
    as_ukonczone_powtorzenia=0,
    as_status_sesji="w_trakcie"
):
    """
    Zapisanie danych do pliku tymczasowego, a następnie zastąpienie właściwego pliku konfiguracji.
    """
    as_sciezka_konfiguracji =(as_katalog_sesji / "sesja_config.json")

    as_sciezka_temp = (as_katalog_sesji / "sesja_config.tmp")

    as_czas_utworzenia = as_pobierz_czas_utworzenia_sesji(as_sciezka_konfiguracji)

    as_konfiguracja = as_utworz_konfiguracje_sesji(
        as_nazwa_gpu=as_nazwa_gpu,
        as_utworzenie_sesji=as_czas_utworzenia,
        as_ukonczone_powtorzenia=as_ukonczone_powtorzenia,
        as_status_sesji=as_status_sesji
    ) 

    with as_sciezka_temp.open(
        mode="w",
        encoding="utf-8"
    )as as_plik_konfiguracyjny:
        json.dump(
            as_konfiguracja,
            as_plik_konfiguracyjny,
            ensure_ascii=False,
            indent=4
        )
    # Zastąpienie pliku docelowego dopiero po zakonczeniu pelnego zapisu konfiguracji
    as_sciezka_temp.replace(as_sciezka_konfiguracji)

    print(
        f"Sesja konfiguracji została zapisana w\n {as_sciezka_konfiguracji}"
    )

    return as_sciezka_konfiguracji
#------------------------------------------------------------------------

#----------
# Walidacja konfiguracji przed rozpoczęciem benchmarku.
#----------
def as_sprawdzenie_konfiguracji():
    """
    Sprawdzenie ścieżek, parametrów liczbowych oraz dostępu do wskazanej karty NVIDIA."""

    if not as_BLENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku blender.exe w ścieżce: {as_BLENDER_PATH}")
    
    if not as_RENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku renderu testowego w ścieżce: {as_RENDER_PATH}")

    if not as_OBSERWATOR_SKRYPT_BLENDER.is_file():
        raise FileNotFoundError(
            "Nie znaleziono skryptu obserwatora Blender: \n"
        )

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
        raise ValueError("Interwał monitorowania musi być większy niż 0.")

    print("Sprawdzenie dostępu do karty NVIDIA....")

    as_monitor = as_NvidiaGpuMonitor(
        as_gpu_index = as_GPU_INDEX,
        as_interwal_probki=as_INTERWAL_PROBKI,
    )

    as_dane_gpu = as_monitor.as_walidacja()

    print(f"Wykryto: {as_dane_gpu['as_nazwa_gpu']}")

    if as_dane_gpu["as_moc_w"] is not None:
        print(
            f"Aktualna moc GPU: {as_dane_gpu['as_moc_w']:.2f} W"
        )
    else: 
        print(
            "Ostrzeżenie: nie uzyskano infomracji o poborze mocy."
        )

    return as_dane_gpu["as_nazwa_gpu"]
#-------------------------------------------------------------------

#-------
# Odczytanie znaczników właściwej fazy renderowania.
#-------
def as_odczytaj_znaczniki_blender(as_znaczniki_sciezka):
    """
    Odczytanie czasu rozpoczęcia i zakończenia renderowania zapisanego przez obserwator uruchamiany w Blenderze.
    """

    if not as_znaczniki_sciezka.is_file():
        print("Ostrzeżenie: Blender nie utworzył pliku znaczników renderowania.")
        return None

    try:
        with as_znaczniki_sciezka.open(
            mode="r",
            encoding="utf-8"
        ) as as_plik_znacznikow:
            as_znaczniki = json.load(as_plik_znacznikow)

    except Exception as as_error:
        print(
            "Ostrzeżenie: nie udało odczytać się znaczników renderowania"
        )
        print(as_error)
        return None

    as_render_start = as_znaczniki.get(
        "as_render_start_unix_s"
    )

    as_render_koniec = as_znaczniki.get(
        "as_render_ukonczone_unix_s"
    )

    if as_render_start is None or as_render_koniec is None:
        print(
            "Ostrzeżenie: brakuje początku lub końca właściwego etapu renderowania"
        )
        return as_znaczniki

    # Wyznaczenie właściwego renderowania na podstawie zdarzeń render_init i render_complete
    as_znaczniki["as_render_czas_trwania"] = (as_render_koniec - as_render_start)
    
    return as_znaczniki
#----------------------------------------------------------------

#---------
# Wybór telemetrii przypadającej na właściwe renderowanie.
#---------
def as_wybierz_probki_fazy_wlasciwego_renderowania(as_probki, as_znaczniki_renderowania):
    """
    Wybranie próbek, których znaczniki UNIX znajdują się pomiędzy rozpoczęciem i zakończeniem renderowania.
    """

    if not as_znaczniki_renderowania:
        return []

    as_render_start = as_znaczniki_renderowania.get(
        "as_render_start_unix_s"
    )

    as_render_koniec = as_znaczniki_renderowania.get(
        "as_render_ukonczone_unix_s"
    )

    if as_render_start is None or as_render_koniec is None:
        return[]

    return [
        as_probka
        for as_probka in as_probki if (
                # Wspólny czas UNIX pozwala na porównanie probek monitora GPU, ze zdarzeniami zapisyanymi przez proces Blender.
            as_probka.get("as_znacznik_czasu_unix_s") is not None and as_render_start
            <= as_probka["as_znacznik_czasu_unix_s"]
            <= as_render_koniec
        )
    ]
#-------------------------------------------------------

#------------
# Utworzenie oddzielnego katalogu dla każdej sesji.
#------------
def as_utworz_katalog_sesji():
    """
    Zastosowanie daty i czasu w nazwie katalogu zapobiega nadpisywaniu wyników wcześniejszych testów.
    """

    #Utworzenie nazwy sesji na podstawie aktualnej daty i czasu w formacie YYYY-MM-DD_HH-MM-SS
    as_nazwa_sesji = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S"
    )

    #Tworzenie katalogu sesji w katalogu wyników benchmarku
    as_katalog_sesji = as_WYNIKI_PATH_DIR / as_nazwa_sesji

    #Tworzenie katalogu sesji, jeśli nie istnieje
    as_katalog_sesji.mkdir(
        parents=True, 
        # zgłoszenie bledu w przypadku utworzenia dwoch sesji o tej samej nazwie
        exist_ok=False
    )

    return as_katalog_sesji
#------------------------------------------------------------------------------------------

#---------
# Uruchomienie pojedynczego procesu Blender i monitoringu GPU.
#---------
def as_renderowanie_blender(
        as_nazwa_uruchomienia, 
        as_znaczniki_sciezka, 
        as_monitor_gpu=True 
    ):
    """
    Uruchomienie renderowania w trybie wsadowym, opcjonalne zbieranie telemetrii oraz pomiar całkowitego czasu procesu.
    """

    global as_AKTUALNY_PROCES

    as_sprawdz_zadanie_stop()

    #ruchomienie Blendera bez interfejsu graficznego, załadowanie sceny i obserwatora oraz render wskazanej klatki.
    as_polecenie_blender = [
        str(as_BLENDER_PATH),
        "-b", 
        str(as_RENDER_PATH),
        "--python",
        str(as_OBSERWATOR_SKRYPT_BLENDER),
        "-f", 
        str(as_NUMER_KLATKI)
    ]

    print()
    print("=" * 60)
    print(f"Uruchamianie: {as_nazwa_uruchomienia}")
    print(f"Scena testowa: {as_RENDER_PATH}")
    print(f"Numer renderowanej klatki: {as_NUMER_KLATKI}")
    print(f"Monitoring GPU: {'tak' if as_monitor_gpu else 'nie'}")
    print("=" * 60)

    #Wyczyszczenie monitora
    as_monitor = None
    as_probki_gpu = []
    as_kod_zwrotny = None

    if as_monitor_gpu:
        as_monitor = as_NvidiaGpuMonitor(
            as_gpu_index=as_GPU_INDEX,
            as_interwal_probki=as_INTERWAL_PROBKI,
            as_callback_probka=as_przekaz_telemetria,
        )

    #Pomiar czasu inicjalizacji wykonywania testu
    as_czas_startu = time.perf_counter()

    try:
        # Przekazanie sceizki pliku znacznikow od osobnego procesu Blender za pomoca zmiennej srodowiskowej
        as_proces_srodowisko = os.environ.copy()
        as_proces_srodowisko[
            "as_GPU_BENCHMARK_PATH"
        ] = str(as_znaczniki_sciezka)

        if as_znaczniki_sciezka.exists():
            as_znaczniki_sciezka.unlink()

        # Uruchomienie asynchornicznego procesu umożliwiającego równoległe monitorowanie GPU i obsługę żądania Stop. 
        as_AKTUALNY_PROCES = subprocess.Popen(
            as_polecenie_blender,
            env=as_proces_srodowisko,
            creationflags=(as_pobierz_flage_ukrytego_okna())
        )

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
    
    # Zatrzymanie monitora niezależnie od sposobu zakonczenia procesu Blender.
    finally:
        if as_monitor is not None:
            as_probki_gpu = as_monitor.as_stop()

        # Wyznaczenie całkowitego czasu procesu za pomocą zegara monotonicznego
        as_czas_konca = time.perf_counter()

        as_AKTUALNY_PROCES = None
    
    #Obliczenie czasu renderowania 
    as_calkowity_czas_procesu = as_czas_konca - as_czas_startu

    as_sprawdz_zadanie_stop()

    if as_kod_zwrotny != 0: 
        raise RuntimeError(
            f"Blender zakończył pracę z kodem błędu: {as_kod_zwrotny}"
        )
    
    print()
    print(f"Zakończono: {as_nazwa_uruchomienia}")
    print(f"Czas wykonania: {as_calkowity_czas_procesu:.3f} sekund")

    if as_monitor_gpu:
        print(
            f"Liczba zebranych próbek GPU: {len(as_probki_gpu)}"
        )

        if as_monitor.as_bledy and as_monitor.as_bledy:
            print(
                "Liczba błędów odczytu GPU: "
                f"{len(as_monitor.as_bledy)}"
            )

    as_znaczniki_renderowania = as_odczytaj_znaczniki_blender(
        as_znaczniki_sciezka
    )
    #Zwrócenie czasu renderowania
    return as_calkowity_czas_procesu, as_probki_gpu, as_znaczniki_renderowania
#------------------------------------------------------------------

#-----------
# Wykonanie renderu rozgrzewkowego poza statystykami.
#-----------
def as_renderowanie_rozgrzewkowe(as_katalog_sesji):
    """
    Wstępne obciążenie GPU i przygotowanie środowiska przed rozpoczęciem właściwej serii pomiarowej. 
    """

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

    as_znaczniki_sciezka = (
        as_katalog_sesji / "znaczniki_renderowanie_rozgrzewkowe.json"
    )

    # Pominięcie telemetrii, ponieważ rozgrzewka, ponieważ rozgrzewka nie jest uwzgledniona w wynikach
    as_czas_rozgrzewki, as_nieuzwane_probki, as_nieuzywane_znaczniki = as_renderowanie_blender(
        as_nazwa_uruchomienia="render rozgrzewkowy",
        as_znaczniki_sciezka=as_znaczniki_sciezka,
        as_monitor_gpu=False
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
# Zapisanie nieprzetworzonych próbek GPU do pliku CSV.
#------------
def as_zapisz_probki_gpu(
        as_probki,
        as_numer_pomiaru,
        as_katalog_sesji

):
    """
    Zapisanie pełnej telemetrii pojedynczego procesu Blender w osobnych wierszach pliku CSV.
    """
    as_nazwa_pliku = f"run_{as_numer_pomiaru:02d}_probki_gpu.csv"
    as_csv_path = as_katalog_sesji / as_nazwa_pliku

    with as_csv_path.open(
        mode="w",
        newline="",
        # astosowanie UTF-8 z BOM ułatwia prawidłowe otwieranie polskich znakow w programie Ms Excel
        encoding="utf-8-sig",
    ) as as_plik_csv:
        as_writer = csv.writer(
            as_plik_csv,
            # Zastosowanie średnika jako separatora
            delimiter=";"
        )

        as_writer.writerow([
            "czas_s",
            "znacznik_czasu_unix_s",
            "nazwa_gpu",
            "moc_w",
            "temperatura_c",
            "uzycie_gpu_proc",
            "pamiec_gpu_mb"
        ])

        for as_probka in as_probki:
            as_writer.writerow([
                f"{as_probka['as_czas_s']:.3f}",

                as_formatowanie_warunkowe(
                    as_probka.get("as_znacznik_czasu_unix_s"), 6
                ),

                as_probka["as_nazwa_gpu"],

                as_formatowanie_warunkowe(
                    as_probka["as_moc_w"], 3
                ),

                as_formatowanie_warunkowe(
                    as_probka["as_temperatura_c"], 1
                ),

                as_formatowanie_warunkowe(
                    as_probka["as_wykorzystanie_gpu_procent"], 1
                ),

                as_formatowanie_warunkowe(
                    as_probka["as_wykorzystanie_pamieci_mb"], 1
                ),

            ])
    print(f"Próbki GPU zapisano w :\n{as_csv_path}")
#----------------------------------------------------------------------------------------


#--------------
# Wykonanie pełnej serii właściwych pomiarów.
#--------------
def as_seria_renderowania(as_katalog_sesji):
    """
    Uruchomienie kolejnych renderów, obliczenie wyników oraz zapis próbek i wykresów każdego powtórzenia.
    """
   
    # Lista wszystkich ukończonych pomiarów.
    as_wyniki = []

    for as_numer_testu in range(1, as_LICZBA_WYKONYWANYCH_TESTOW + 1 ):
        # Sprawdzenie żądania zatrzymania przed rozpoczęciem każdego kolejnego pomiaru.
        as_sprawdz_zadanie_stop()

        as_przekaz_postep(
            as_stan=(f"Pomiar {as_numer_testu} z {as_LICZBA_WYKONYWANYCH_TESTOW}"),
            as_zakonczono=as_numer_testu - 1,
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )

        as_nazwa_uruchomienia = (f"pomiar {as_numer_testu} z {as_LICZBA_WYKONYWANYCH_TESTOW}")

        # Utworzenie osobnego pliku znaczników dla każdego renderu.
        as_znaczniki_sciezka = (
            as_katalog_sesji / (f"test_{as_numer_testu:02d}_render_markers.json")
        )

        (as_czas_procesu_s, as_probki_gpu, as_znaczniki_renderowania) = as_renderowanie_blender(
            as_nazwa_uruchomienia=as_nazwa_uruchomienia,
            as_znaczniki_sciezka=(as_znaczniki_sciezka),
            as_monitor_gpu=True
        )

        # Ograniczenie telemetrii do przedziału wyznaczonego przez render_init i render_complete.
        as_probki_wlasciwego_renderowania = (
            as_wybierz_probki_fazy_wlasciwego_renderowania(as_probki=as_probki_gpu, as_znaczniki_renderowania= (
                    as_znaczniki_renderowania
                ),
            )
        )

        # Czas właściwego renderowania odczytany ze znaczników zapisanych przez Blender.
        as_czas_wlasciwego_renderowania_s = None

        if as_znaczniki_renderowania:
            as_czas_wlasciwego_renderowania_s = (as_znaczniki_renderowania.get("as_render_czas_trwania"))

        # Obliczenie statystyk całego procesu obejmującego uruchomienie, renderowanie i zamknięcie Blendera.
        as_statystyki_gpu_procesu = (
            as_oblicz_statystyki_gpu(as_probki=as_probki_gpu, as_calkowity_czas_procesu_s= (
                    as_czas_procesu_s
                )
            )
        )

        # Obliczenie osobnych statystyk dla właściwej fazy renderowania raportowanej przez Blender.
        if (
            as_czas_wlasciwego_renderowania_s is not None and as_czas_wlasciwego_renderowania_s > 0 and len(
                as_probki_wlasciwego_renderowania ) >= 2
        ):
            as_statystyki_gpu_renderu = (
                as_oblicz_statystyki_gpu(
                    as_probki=( as_probki_wlasciwego_renderowania ),
                    as_calkowity_czas_procesu_s=( as_czas_wlasciwego_renderowania_s )
                )
            )

        else:
            # Utworzenie pustej struktury wynikowej przy braku znaczników lub niewystarczającej liczbie próbek.
            as_statystyki_gpu_renderu = {
                "as_liczba_probek": 0,
                "as_sredni_pobor_mocy_w": None,
                "as_maksymalny_pobor_mocy_w": None,
                "as_srednia_temperatura_c": None,
                "as_maksymalna_temperatura_c": None,
                "as_srednie_zuzycie_procent": None,
                "as_maksymalne_wykorzystanie_vram_mb": None,
                "as_energia_wh": None,
                "as_energia_kwh": None,
                "as_rendery_na_godzine": None,
                "as_rendery_na_kwh": None,
            }

        # Koszt energii całego procesu Blender.
        as_koszt_energii_procesu = (as_oblicz_koszt_renderu(as_energia_kwh=(as_statystyki_gpu_procesu["as_energia_kwh"]),
                as_koszt_za_kwh=as_CENA_ZA_KWH
            )
        )

        # Koszt energii właściwego renderowania.
        as_koszt_energii_renderu = (as_oblicz_koszt_renderu(as_energia_kwh=(as_statystyki_gpu_renderu["as_energia_kwh"]),
                as_koszt_za_kwh=as_CENA_ZA_KWH,
            )
        )

        # Wyznaczenie czasu poza właściwą fazą renderowania, obejmującego między innymi uruchamianie i zamykanie Blendera.
        as_narzut_procesu_s = None

        if (as_czas_wlasciwego_renderowania_s is not None):
            as_narzut_procesu_s = max(0.0,(as_czas_procesu_s - as_czas_wlasciwego_renderowania_s))

        # Wynik pojedynczego pomiaru.
        as_wynik = {
            "as_numer_testu": as_numer_testu,

            "as_data_testu": (datetime.now().isoformat(timespec="seconds")),
            # Czasy
            "as_czas_renderowania_s": (as_czas_procesu_s),

            "as_czas_procesu_s": (as_czas_procesu_s),

            "as_wlasciwy_czas_renderowania_s": (as_czas_wlasciwego_renderowania_s),

            "as_narzut_procesu_s": (as_narzut_procesu_s),

            # Rozwinięcie statystyk całego procesu bezpośrednio do słownika wyniku pojedynczego pomiaru.
            **as_statystyki_gpu_procesu,

            "as_koszt_energii": (as_koszt_energii_procesu),

            # Statystyki właściwego renderowania
            "as_render_liczba_probek": (as_statystyki_gpu_renderu["as_liczba_probek"]),

            "as_render_sredni_pobor_mocy_w": (as_statystyki_gpu_renderu["as_sredni_pobor_mocy_w"]),

            "as_render_maksymalny_pobor_mocy_w": (as_statystyki_gpu_renderu["as_maksymalny_pobor_mocy_w"]),

            "as_render_srednia_temperatura_c": (as_statystyki_gpu_renderu["as_srednia_temperatura_c"]),

            "as_render_maksymalna_temperatura_c": (as_statystyki_gpu_renderu["as_maksymalna_temperatura_c"]),

            "as_render_srednie_zuzycie_procent": (as_statystyki_gpu_renderu["as_srednie_zuzycie_procent"]),

            "as_render_maksymalne_wykorzystanie_vram_mb": (as_statystyki_gpu_renderu["as_maksymalne_wykorzystanie_vram_mb"]),

            "as_render_energia_wh": (as_statystyki_gpu_renderu["as_energia_wh"]),

            "as_render_energia_kwh": (as_statystyki_gpu_renderu["as_energia_kwh"]),

            "as_render_rendery_na_godzine": (as_statystyki_gpu_renderu["as_rendery_na_godzine"]),

            "as_render_rendery_na_kwh": (as_statystyki_gpu_renderu["as_rendery_na_kwh"]),

            "as_render_koszt_energii": (as_koszt_energii_renderu),
        }

        #Dodanie wyniku do listy całej sesji.
        as_wyniki.append(as_wynik)

        #Zapis wszystkich próbek procesu Blender.
        as_zapisz_probki_gpu(
            as_probki=as_probki_gpu,
            as_numer_pomiaru=as_numer_testu,
            as_katalog_sesji=as_katalog_sesji,
        )

        #Dotychczasowe wykresy całego procesu.
        as_utworz_wykresy_powtorzen(
            as_probki=as_probki_gpu,
            as_numer_testu=as_numer_testu,
            as_katalog_sesji=as_katalog_sesji,
        )

        #Wykresy faktycznego procesu renderowania
        as_utworz_wykresy_fazy_renderowania(
            as_probki=as_probki_wlasciwego_renderowania,
            as_numer_testu=as_numer_testu,
            as_katalog_sesji=as_katalog_sesji
        )

        #Dotychczasowe podsumowanie dotyczy statystyk całego procesu Blender.
        as_podsumowanie_gpu_pojedynczego_renderu(as_wynik)

        #Dodatkowe informacje o właściwym renderze.
        print()
        print(
            "Właściwa faza renderowania:"
        )

        as_wyswietlanie_warunkowe(
            "   Czas właściwego renderowania",
            as_czas_wlasciwego_renderowania_s,
            "s",
        )

        print(
            "   Liczba próbek właściwego renderu: "
            f"{as_wynik['as_render_liczba_probek']}"
        )

        as_wyswietlanie_warunkowe(
            "   Energia właściwego renderu",
            as_wynik["as_render_energia_wh"],
            "Wh",
        )

        as_wyswietlanie_warunkowe(
            "   Narzut procesu",
            as_narzut_procesu_s,
            "s",
        )

        as_przekaz_postep(
            as_stan=(
                f"Ukończono pomiar {as_numer_testu} z {as_LICZBA_WYKONYWANYCH_TESTOW}"
            ),
            as_zakonczono=as_numer_testu,
            as_calosc=(as_LICZBA_WYKONYWANYCH_TESTOW),
        )

        if (as_numer_testu < as_LICZBA_WYKONYWANYCH_TESTOW):
            print(
                f"Oczekiwanie {as_PRZERWA_POMIEDZY_POMIARAMI} sekund przed kolejnym pomiarem"
            )

            as_czekaj_jesli_stop(
                as_PRZERWA_POMIEDZY_POMIARAMI
            )

    return as_wyniki
#------------------------------------------------------------------------------------

#------------
# Wyświetlenie telemetrii całego procesu Blender
#------------
def as_podsumowanie_gpu_pojedynczego_renderu(as_wynik):

    print()
    print("Podsumowanie telemetrii GPU:")

    print(f"Liczba próbek: {as_wynik['as_liczba_probek']}")

    as_wyswietlanie_warunkowe(
        "   Średnia moc",
        as_wynik["as_sredni_pobor_mocy_w"],
        "W"
    )

    as_wyswietlanie_warunkowe(
        "   Maksymalna moc",
        as_wynik["as_maksymalny_pobor_mocy_w"],
        "W"
    )

    as_wyswietlanie_warunkowe(
        "   Średnia temperatura",
        as_wynik["as_srednia_temperatura_c"],
        "°C"
    )

    as_wyswietlanie_warunkowe(
        "   Maksymalna temperatura",
        as_wynik["as_maksymalna_temperatura_c"],
        "°C"
    )

    as_wyswietlanie_warunkowe(
        "   Średnie wykorzystanie GPU",
        as_wynik["as_srednie_zuzycie_procent"],
        "%"
    )

    as_wyswietlanie_warunkowe(
        "   Maksymalne użycie VRAM",
        as_wynik["as_maksymalne_wykorzystanie_vram_mb"],
        "MB"
    )

#-------------------------------------------------------------------------------

#------------------
# Obliczenie statystyk czasu dla całej serii pomiarów.
#------------------
def as_oblicz_statystyki(as_wyniki):
    """ 
    Obliczenie średniej, mediany, wartości skrajnych i odchylenia standardowego czasu procesu Blender.
    """

    as_czasy_renderowania = [as_wynik["as_czas_renderowania_s"] for as_wynik in as_wyniki]

    # Odchylenie standardowe wymaga co najmniej dwoch pomiarów
    if len(as_czasy_renderowania) >= 2:
        as_odchylenie_standardowe = statistics.stdev(as_czasy_renderowania)
    else:
        as_odchylenie_standardowe = 0.0

    if not as_czasy_renderowania:
        raise ValueError("Brak wyników do obliczenia statystyk.")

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
# Zapisanie wszystkich pomiarów sesji do jednego pliku CSV.
#-------------
def as_zapis_pomiarow(
    as_wyniki,
    as_katalog_sesji,
):
    """
    Rozdzielenie wyników całego procesu Blender i właściwej fazy renderowania na osobne kolumny.
    """

    as_csv_path = (
        as_katalog_sesji / "as_wyniki.csv"
    )

    with as_csv_path.open(
        mode="w",
        newline="",
        encoding="utf-8-sig",
    ) as as_csv_file:

        as_writer = csv.writer(
            as_csv_file,
            delimiter=";",
        )

        # Nagłówki kolumn.
        as_writer.writerow([
            # Informacje podstawowe
            "numer_pomiaru",
            "data_testu",
            "scena",
            "numer_klatki",

            # Czasy
            "calkowity_czas_procesu_s",
            "czas_wlasciwego_renderowania_s",
            "narzut_procesu_s",

            # Telemetria całego procesu Blender
            "liczba_probek_procesu",
            "srednia_moc_procesu_w",
            "maksymalna_moc_procesu_w",
            "srednia_temperatura_procesu_c",
            "maksymalna_temperatura_procesu_c",
            "srednie_uzycie_gpu_procesu_proc",
            "maksymalne_uzycie_vram_procesu_mb",

            # Energia całego procesu Blender
            "energia_procesu_wh",
            "energia_procesu_kwh",
            "rendery_na_godzine_proces",
            "rendery_na_kwh_proces",
            "koszt_energii_procesu_zl",

            # Telemetria właściwego renderowania
            "liczba_probek_renderu",
            "srednia_moc_renderu_w",
            "maksymalna_moc_renderu_w",
            "srednia_temperatura_renderu_c",
            "maksymalna_temperatura_renderu_c",
            "srednie_uzycie_gpu_renderu_proc",
            "maksymalne_uzycie_vram_renderu_mb",

            # Energia właściwego renderowania
            "energia_renderu_wh",
            "energia_renderu_kwh",
            "rendery_na_godzine_render",
            "rendery_na_kwh_render",
            "koszt_energii_renderu_zl",
        ])

        for as_wynik in as_wyniki:
            as_writer.writerow([
                # Informacje podstawowe
                as_wynik["as_numer_testu"],
                as_wynik["as_data_testu"],
                as_RENDER_PATH.name,
                as_NUMER_KLATKI,

                # Czasy
                as_formatowanie_warunkowe(
                    as_wynik.get("as_czas_procesu_s"),
                    6
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_wlasciwy_czas_renderowania_s"),
                    6
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_narzut_procesu_s"),
                    6
                ),

                # Telemetria całego procesu
                as_wynik.get("as_liczba_probek",
                    0
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_sredni_pobor_mocy_w"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_maksymalny_pobor_mocy_w"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_srednia_temperatura_c"),
                    2
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_maksymalna_temperatura_c"),
                    0
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_srednie_zuzycie_procent"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_maksymalne_wykorzystanie_vram_mb"),
                    1
                ),

                # Energia całego procesu
                as_formatowanie_warunkowe(as_wynik.get("as_energia_wh"),
                    9
                ),

                as_formatowanie_warunkowe(as_wynik.get("as_energia_kwh"),
                    12
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_rendery_na_godzine"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_rendery_na_kwh"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_koszt_energii"),
                    9
                ),

                # Telemetria właściwego renderu
                as_wynik.get("as_render_liczba_probek", 0 ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_sredni_pobor_mocy_w"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_maksymalny_pobor_mocy_w"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_srednia_temperatura_c"),
                    2
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_maksymalna_temperatura_c"),
                    0
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_srednie_zuzycie_procent"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_maksymalne_wykorzystanie_vram_mb"),
                    1
                ),

                # Energia właściwego renderu
                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_energia_wh"),
                    9
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_energia_kwh"),
                    12
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_rendery_na_godzine"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_rendery_na_kwh"),
                    3
                ),

                as_formatowanie_warunkowe(
                    as_wynik.get("as_render_koszt_energii"),
                    9
                )
            ])

    print(
        f"Zapisano pomiary:\n{as_csv_path}"
    )
#---------------------------------------------------------------

#-------------
# Zapisanie zbiorczych statystyk sesji do pliku CSV.
#-------------

def as_zapisz_podsumowanie(as_statystyki_wyniki, as_nazwa_gpu, as_katalog_sesji):
    """     
    Zapisanie konfiguracji testu oraz statystyk czasu.
    """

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
# Wyświetlenie wyników całej sesji w terminalu lub GUI.
#---------------

def as_wyswietl_podsumowanie(
    as_statystyki_wyniki,
    as_wyniki,
):
    """
    Wyświetlenie statystyk zbiorczych oraz szczegółowych wyników każdego pomiaru.
    """

    print()
    print("=" * 70)
    print("PODSUMOWANIE BENCHMARKU")
    print("=" * 70)

    print(
        "Liczba pomiarów: "
        f"{as_statystyki_wyniki['as_liczba_powtorzen']}"
    )

    print(
        "Średni czas całego procesu: "
        f"{as_statystyki_wyniki['as_sredni_czas_s']:.3f} s"
    )

    print(
        "Mediana czasu całego procesu: "
        f"{as_statystyki_wyniki['as_mediana_czasu_s']:.3f} s"
    )

    print(
        "Najkrótszy czas całego procesu: "
        f"{as_statystyki_wyniki['as_minimalny_czas_s']:.3f} s"
    )

    print(
        "Najdłuższy czas całego procesu: "
        f"{as_statystyki_wyniki['as_maksymalny_czas_s']:.3f} s"
    )

    print(
        "Odchylenie standardowe czasu procesu: "
        f"{as_statystyki_wyniki['as_odchylenie_standardowe_s']:.3f} s"
    )

    print()
    print("-" * 70)
    print("WYNIKI POSZCZEGÓLNYCH POMIARÓW")
    print("-" * 70)

    for as_wynik in as_wyniki:
        as_numer_testu = as_wynik.get("as_numer_testu")

        print()
        print(f"POMIAR {as_numer_testu}")

        print("-" * 40)

        # ------------------------------------------
        # Czasy
        # ------------------------------------------

        as_wyswietlanie_warunkowe(
            "   Całkowity czas procesu",
            as_wynik.get("as_czas_procesu_s"),
            "s",
        )

        as_wyswietlanie_warunkowe(
            "   Czas właściwego renderowania",
            as_wynik.get("as_wlasciwy_czas_renderowania_s"),
            "s",
        )

        as_wyswietlanie_warunkowe(
            "   Narzut procesu Blender",
            as_wynik.get("as_narzut_procesu_s"),
            "s",
        )

        # ------------------------------------------
        # Cały proces Blender
        # ------------------------------------------

        print()
        print("   Telemetria całego procesu:")

        print(
            "      Liczba próbek: "
            f"{as_wynik.get('as_liczba_probek', 0)}"
        )

        as_wyswietlanie_warunkowe(
            "      Średnia moc",
            as_wynik.get("as_sredni_pobor_mocy_w"),
            "W",
        )

        as_wyswietlanie_warunkowe(
            "      Maksymalna moc",
            as_wynik.get("as_maksymalny_pobor_mocy_w"),
            "W",
        )

        as_wyswietlanie_warunkowe(
            "      Średnia temperatura",
            as_wynik.get("as_srednia_temperatura_c"),
            "°C",
        )

        as_wyswietlanie_warunkowe(
            "      Maksymalna temperatura",
            as_wynik.get("as_maksymalna_temperatura_c"),
            "°C",
        )

        as_wyswietlanie_warunkowe(
            "      Średnie wykorzystanie GPU",
            as_wynik.get("as_srednie_zuzycie_procent"),
            "%",
        )

        as_wyswietlanie_warunkowe(
            "      Maksymalne użycie VRAM",
            as_wynik.get("as_maksymalne_wykorzystanie_vram_mb"),
            "MB",
        )

        as_wyswietlanie_warunkowe(
            "      Energia GPU",
            as_wynik.get("as_energia_wh"),
            "Wh",
        )

        as_wyswietlanie_warunkowe(
            "      Koszt energii GPU",
            as_wynik.get("as_koszt_energii"),
            "zł",
        )

        as_wyswietlanie_warunkowe(
            "      Rendery na godzinę",
            as_wynik.get("as_rendery_na_godzine"),
            "renderów/h",
        )

        as_wyswietlanie_warunkowe(
            "      Rendery na 1 kWh",
            as_wynik.get("as_rendery_na_kwh"),
            "renderów/kWh",
        )

        # ------------------------------------------
        # Właściwa faza renderowania
        # ------------------------------------------

        print()
        print("   Telemetria właściwego renderowania:")

        print(
            "      Liczba próbek: "
            f"{as_wynik.get('as_render_liczba_probek',0)}"
        )

        as_wyswietlanie_warunkowe(
            "      Średnia moc",
            as_wynik.get("as_render_sredni_pobor_mocy_w"),
            "W",
        )

        as_wyswietlanie_warunkowe(
            "      Maksymalna moc",
            as_wynik.get("as_render_maksymalny_pobor_mocy_w"),
            "W",
        )

        as_wyswietlanie_warunkowe(
            "      Średnia temperatura",
            as_wynik.get("as_render_srednia_temperatura_c"),
            "°C",
        )

        as_wyswietlanie_warunkowe(
            "      Maksymalna temperatura",
            as_wynik.get("as_render_maksymalna_temperatura_c"),
            "°C",
        )

        as_wyswietlanie_warunkowe(
            "      Średnie wykorzystanie GPU",
            as_wynik.get("as_render_srednie_zuzycie_procent"),
            "%",
        )

        as_wyswietlanie_warunkowe(
            "      Maksymalne użycie VRAM",
            as_wynik.get("as_render_maksymalne_wykorzystanie_vram_mb"),
            "MB",
        )

        as_wyswietlanie_warunkowe(
            "      Energia GPU",
            as_wynik.get("as_render_energia_wh"),
            "Wh",
        )

        as_wyswietlanie_warunkowe(
            "      Koszt energii GPU",
            as_wynik.get("as_render_koszt_energii"),
            "zł",
        )

        as_wyswietlanie_warunkowe(
            "      Rendery na godzinę",
            as_wynik.get("as_render_rendery_na_godzine"),
            "renderów/h",
        )

        as_wyswietlanie_warunkowe(
            "      Rendery na 1 kWh",
            as_wynik.get("as_render_rendery_na_kwh"),
            "renderów/kWh",
        )

    print()
    print("=" * 70)
#---------------------------------------------------------------------------------------

#-----------
# Formatowanie wartości liczbowej do zapisu w pliku CSV.
#-----------
def as_formatowanie_warunkowe(as_wartosci, as_miejsca_po_przecinku=3):

    if as_wartosci is None:
        return ""

    return f"{as_wartosci:.{as_miejsca_po_przecinku}f}"
#---------------------------------------------

#----------
# Wyświetlenie wartości albo informacji o braku danych.
#----------
def as_wyswietlanie_warunkowe(as_etykieta, as_wartosci, as_jednostka):
    if as_wartosci is None:
        print(f"{as_etykieta}: brak danych")
    else:
        print(f"{as_etykieta}: {as_wartosci:.2f} {as_jednostka}")
#--------------------------------------------------------------------------------

# ---------------------------------------------------------
# Przeprowadzenie pełnej sesji benchmarkowej.
# ---------------------------------------------------------
def as_main():
    """
    Wykonanie walidacji, rozgrzewki, serii pomiarów, analizy oraz zapisu wszystkich wyników sesji.
    """

    as_katalog_sesji = None
    as_nazwa_gpu = None
    as_wyniki = []

    try:
        # Przygotowanie stanu nowej sesji.
        as_reset_stan_sesji()

        # Walidacja konfiguracji i utworzenie katalogu sesji.
        as_nazwa_gpu = as_sprawdzenie_konfiguracji()
        as_katalog_sesji = (as_utworz_katalog_sesji())

        # Zapisanie początkowego stanu sesji.
        as_zapisz_konfiguracje_sesji(
            as_katalog_sesji=as_katalog_sesji,
            as_nazwa_gpu=as_nazwa_gpu,
            as_ukonczone_powtorzenia=0,
            as_status_sesji="w_trakcie"
        )

        print()
        print("Rozpoczynanie sesji benchmarkowej.")
        print(f"Blender: {as_BLENDER_PATH}")
        print(f"Scena: {as_RENDER_PATH}")
        print(f"Liczba pomiarów: {as_LICZBA_WYKONYWANYCH_TESTOW}")
        print(f"Interwał monitorowania: {as_INTERWAL_PROBKI} s")
        print(f"Katalog sesji: {as_katalog_sesji}")

        # Wykonanie opcjonalnej rozgrzewki.
        as_renderowanie_rozgrzewkowe(as_katalog_sesji)

        # Wykonanie właściwej serii pomiarowej.
        as_wyniki = as_seria_renderowania(
            as_katalog_sesji
        )

        as_sprawdz_zadanie_stop()

        # Utworzenie wykresów zbiorczych.
        as_utworz_wykres_porownania(
            as_wyniki=as_wyniki,
            as_katalog_sesji=as_katalog_sesji
        )
        as_utworz_wykresy_porownawcze_fazy_renderowania(
            as_wyniki=as_wyniki,
            as_katalog_sesji=as_katalog_sesji
        )


        # Obliczenie i zapis końcowych wyników.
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
        as_wyswietl_podsumowanie(as_statystyki_wyniki, as_wyniki)

        # Zmiana statusu na ukonczony dopiero po prawidlowym wykonaniu wszystkich operacji koncowych
        as_zapisz_konfiguracje_sesji(
            as_katalog_sesji=as_katalog_sesji,
            as_nazwa_gpu=as_nazwa_gpu,
            as_ukonczone_powtorzenia=len(as_wyniki),
            as_status_sesji="ukonczono"
        )

        # Przekazanie informacji o zakończeniu do GUI.
        as_przekaz_postep(
            as_stan="Benchmark zakończony",
            as_zakonczono=as_LICZBA_WYKONYWANYCH_TESTOW,
            as_calosc=as_LICZBA_WYKONYWANYCH_TESTOW
        )
        print()
        print("Benchmark zakończony powodzeniem.")
        print(
            f"Wyniki znajdują się w:\n"
            f"{as_katalog_sesji}"
        )

        return{
            "as_status": "ukonczono",
            "as_katalog_sesji": as_katalog_sesji,
            "as_wykonane_testy": len(as_wyniki)
        }

    # Oddzielna obsługa kontrolowanego przerwania przez użytkownika.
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

            try:
                as_zapisz_konfiguracje_sesji(
                    as_katalog_sesji=as_katalog_sesji,
                    as_nazwa_gpu=as_nazwa_gpu,
                    as_ukonczone_powtorzenia=len(as_wyniki),
                    as_status_sesji="przerwano"
                )

            except Exception as as_error_konfiguracji:
                print(
                    "Nie Udało się zaktualizować konfiguracji przerwanej sesji"
                )
                print(as_error_konfiguracji)

        return{
            "as_status": "przerwano",
            "as_katalog_sesji": as_katalog_sesji,
            "as_wykonane_testy": len(as_wyniki)
        }

    # Obsługa pozostałych błędów oraz zapisanie statusu sesji.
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

        if as_katalog_sesji is not None:
            try:
                as_zapisz_konfiguracje_sesji(
                    as_katalog_sesji=as_katalog_sesji,
                    as_nazwa_gpu=as_nazwa_gpu,
                    as_ukonczone_powtorzenia=len(as_wyniki),
                    as_status_sesji="blad"
                )

            except Exception as as_error_konfiguracji:
                print("Nie udało sie zaktualizować konfiguracji przerwanej sesji: ")
                print(as_error_konfiguracji)

        return{
            "as_status": "error",
            "as_katalog_sesji": as_katalog_sesji,
            "as_wykonane_testy": len(as_wyniki),
            "as_error": str(as_error)
        }
    finally:
        # Usunięcie referencji do procesu niezależnie od sposobu zakończenia benchmarku.
        global as_AKTUALNY_PROCES
        as_AKTUALNY_PROCES = None


if __name__ == "__main__":
    as_main()
