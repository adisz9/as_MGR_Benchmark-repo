#Obsługa plików csv
import csv
#Obliczanie podstawowych statystyk
import statistics
#Pozwala na uruchomienie Blendera
import subprocess
#Pomiar czasu
import time
#Zapis daty i godziny
from datetime import datetime
#Obsługa ścieżek i plików
from pathlib import Path


#--------------------
#Część konfiguracyjna
#--------------------

# Ścieżka rzeczywistej lokalizacji blender.exe
asBLENDER_PATH = Path(r"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")

# Ścieżka do renderu testowego
asRENDER_PATH = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_render/as_test.blend")

# Katalog wyników benchmarku
asWYNIKI_PATH_DIR = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_wyniki")

#Numer klatki do renderowania
asNumer_Klatki = 1

#Ustawienie minimalnego numeru rendoerowanej klatki 
asMinimalny_Numer_Klatki = 1

#Ustawienie maksymalnego numeru renderowanej klatki
asMaksymalny_Numer_Klatki = 100

#Liczba wykonanych pomiarów
asLiczba_Wykonywanych_Testow = 2

#Czy wykonać render rozgrzewkowy przed pomiarem czasu renderowania (True/False)
asRozgrzewka_enabled = True

#Przerwa między kolejnymi pomiarami w sekundach
asPrzerwa_Pomiedzy_Pomiarami = 5
#---------------------------------------------------------------------

#----------
#WALIDACJA KONFIGURACJI (wykrycie błędu zatrzymuje test)
#----------
def as_sprawdzenie_konfiguracji():
    """Sprawdza poprawność konfiguracji benchmarku, w tym ścieżki do plików i katalogów"""

    if not asBLENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku blender.exe w ścieżce: {asBLENDER_PATH}")
    
    if not asRENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku renderu testowego w ścieżce: {asRENDER_PATH}")

    if asLiczba_Wykonywanych_Testow <= 0:
        raise ValueError("Liczba pomiarów musi być liczbą większą od zera.")

    if not (
        asMinimalny_Numer_Klatki
        <= asNumer_Klatki
        <= asMaksymalny_Numer_Klatki
    ):
        raise ValueError(
            "Numer renderowanej klatki musi znajdować "
            f"się w zakresie od "
            f"{asMinimalny_Numer_Klatki} do "
            f"{asMaksymalny_Numer_Klatki}."
        )
    
    if asPrzerwa_Pomiedzy_Pomiarami < 0:
        raise ValueError("Przerwa między pomiarami nie może być liczbą ujemną.")
#-------------------------------------------------------------------


#------------
#Każde uruchomienie benchmarku tworzy osobny katalog, żeby wyniki nie zostały nadpisane
#------------
def as_utworz_katalog_sesji():
    """Tworzy osobne katalogi dla każdej sesji testowej w katalogu wyników benchmarku"""

    #Utworzenie nazwy sesji na podstawie aktualnej daty i czasu w formacie YYYY-MM-DD_HH-MM-SS
    as_nazwa_sesji = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    #Tworzenie katalogu sesji w katalogu wyników benchmarku
    as_katalog_sesji = asWYNIKI_PATH_DIR / as_nazwa_sesji

    #Tworzenie katalogu sesji, jeśli nie istnieje
    as_katalog_sesji.mkdir(parents=True, exist_ok=False)

    return as_katalog_sesji
#------------------------------------------------------------------------------------------

#---------
#Funkcja wykonania pojedyńczego renderu, dodatkowo mierzy cczas działania procesu Blender
#---------
def as_renderowanie_blender(as_run_name):
    """Uruchamia renderowanie sceny testowej oraz zwraca czas wykonywania renderu"""

    #Polecenie Blendera do uruchomienia renderowania sceny testowej w trybie batch (format blender.exe - b -f <numer_klatki> <scena_testowa.blend>)
    command = [
        str(asBLENDER_PATH),
        "-b", 
        str(asRENDER_PATH),
        "-f", 
        str(asNumer_Klatki)
    ]

    print()
    print("=" * 60)
    print(f"Uruchamianie: {as_run_name}")
    print(f"Scena testowa: {asRENDER_PATH}")
    print(f"Numer renderowanej klatki: {asNumer_Klatki}")
    print("=" * 60)

    #Pomiar czasu inicjalizacji wykonywania testu
    as_czas_startu = time.perf_counter()

    #Uruchamia Blender, czeka aż zakończy się render i zwraca obiekt z kodem zakończenia
    as_wyniki_procesu = subprocess.run(
        command,
    )

    #Pomiar czasu zakończenia działania testu
    as_czas_końca = time.perf_counter()

    #Obliczenie czasu renderowania 
    as_calkowity_czas_procesu = as_czas_końca - as_czas_startu

    if as_wyniki_procesu.returncode != 0:
        raise RuntimeError(
            f"Blender zakończył pracę z kodem błędu: "
            f"{as_wyniki_procesu.returncode}"
        )
    
    print()
    print(f"Zakończono: {as_run_name}")
    print(f"Czas wykonania: {as_calkowity_czas_procesu:.3f} sekund")
    
    #Zwrócenie czasu renderowania
    return as_calkowity_czas_procesu
#------------------------------------------------------------------

#-----------
#Rozgrzewka przygotowuje GPU przed właściwą serią pomiarową, która nie jest uwzględniania w statystykach
#-----------
def as_renderowanie_rozgrzewkowe():
    """Wykonuje render rozgrzewkowy bez zapisywania wyników do plisu CSV """

    if not asRozgrzewka_enabled:
        print("Pomijanie renderu rozgrzewkowego.")
        return

    print()
    print("Rozpoczynanie renderu rozgrzewkowego...")

    #Czas trwania renderu rozgrzewkowego
    as_czas_rozgrzewki = as_renderowanie_blender("render rozgrzewkowy")
    print(f"Zakończono render rozgrzewkowy. Czas wykonania: {as_czas_rozgrzewki:.3f} sekund")

    print(
        f"Rozgrzewka zakończona. Przechodzę do właściwego renderowania testowego."
    )

    if asPrzerwa_Pomiedzy_Pomiarami > 0:
        print (
            f"Oczekiwanie {asPrzerwa_Pomiedzy_Pomiarami} sekund przed rozpoczęciem testowego renderowania..."
        )
        time.sleep(asPrzerwa_Pomiedzy_Pomiarami)
#----------------------------------------------------------------


#--------------
#Funkcja, która zapisuje każdy pomiar, jako słownik, a wszystkie pomiary następnie gromadzone są na liscie
#--------------
def as_seria_renderowania():
    """Wykonuje wszystkie właściwe powtórzenia testu."""

    # Lista przechowująca wyniki wszystkich pomiarów.
    as_wyniki = []

    for as_numer_testu in range(
        1,
        asLiczba_Wykonywanych_Testow + 1,
    ):
        as_run_name = (
            f"pomiar {as_numer_testu} "
            f"z {asLiczba_Wykonywanych_Testow}"
        )

        as_czas_renderowania = as_renderowanie_blender(
            as_run_name
        )

        # Słownik opisujący jeden pomiar.
        as_wynik = {
            "as_numer_testu": as_numer_testu,
            "as_data_testu": datetime.now().isoformat(
                timespec="seconds"
            ),
            "as_czas_renderowania_s": (
                as_czas_renderowania
            ),
        }

        # Dodanie pojedynczego wyniku do listy.
        as_wyniki.append(as_wynik)

        if (
            as_numer_testu
            < asLiczba_Wykonywanych_Testow
        ):
            print(
                f"Oczekiwanie "
                f"{asPrzerwa_Pomiedzy_Pomiarami} sekund "
                "przed kolejnym pomiarem..."
            )

            time.sleep(
                asPrzerwa_Pomiedzy_Pomiarami
            )

    return as_wyniki
#------------------------------------------------------------------------------------


#------------------
#Z listy winików wybierane są czasy, na podstawie których obliczane są wyniki serii
#------------------

def as_oblicz_statystyki(as_wyniki):
    """ Oblicza statystyki czasu wykonania renderowania dla wszystkich powtórzeń testu"""

    as_czasy_renderowania = [as_wynik["as_czas_renderowania_s"] for as_wynik in as_wyniki]

    as_sredni_czas = statistics.mean(as_czasy_renderowania)
    as_mediana_czasu = statistics.median(as_czasy_renderowania)
    as_min_czas = min(as_czasy_renderowania)
    as_max_czas = max(as_czasy_renderowania)

    if len(as_czasy_renderowania) >= 2:
        as_odchylenie_standardowe = statistics.stdev(as_czasy_renderowania)
    else:
        as_odchylenie_standardowe = 0.0

    as_statystyki = {
        "as_liczba_powtorzen": len(as_czasy_renderowania),
        "as_sredni_czas_s": as_sredni_czas,
        "as_mediana_czasu_s": as_mediana_czasu,
        "as_minimalny_czas_s": as_min_czas,
        "as_maksymalny_czas_s": as_max_czas,
        "as_odchylenie_standardowe_s": as_odchylenie_standardowe
    }

    return as_statystyki
#-------------------------------------------------------

#-------------
#Utworzony plik zawiera wszystkie wyniki właściwych prób, zapisywane w osobnych wierszach
#-------------
def as_zapis_pomiarow(
    as_wyniki,
    as_katalog_sesji,
):
    """Zapisuje wszystkie pomiary do pliku CSV."""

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

        as_writer.writerow([
            "numer_pomiaru",
            "data_testu",
            "scena",
            "numer_klatki",
            "calkowity_czas_s",
        ])

        for as_wynik in as_wyniki:
            as_writer.writerow([
                as_wynik["as_numer_testu"],
                as_wynik["as_data_testu"],
                asRENDER_PATH.name,
                asNumer_Klatki,
                (
                    f"{as_wynik[
                        'as_czas_renderowania_s'
                    ]:.3f}"
                ),
            ])

    print(
        f"Zapisano pomiary:\n{as_csv_path}"
    )
#---------------------------------------------------------------

#-------------
#Zawiera parametry scen oraz statystyki, obliczone na podstawie właściwych pomiarów
#-------------

def as_zapis_podsumowanie(as_statystyki_wyniki, as_katalog_sesji):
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

        as_writer.writerow([
            "scena",
            asRENDER_PATH.name,
        ])

        as_writer.writerow([
            "numer_klatki",
            asNumer_Klatki
        ])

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


def main():
    try:
        as_sprawdzenie_konfiguracji()

        as_katalog_sesji = (
            as_utworz_katalog_sesji()
        )

        print("Rozpoczynanie sesji benchmarkowej.")
        print(f"Blender: {asBLENDER_PATH}")
        print(f"Scena: {asRENDER_PATH}")
        print(
            "Liczba pomiarów: "
            f"{asLiczba_Wykonywanych_Testow}"
        )
        print(
            f"Katalog sesji: {as_katalog_sesji}"
        )

        as_renderowanie_rozgrzewkowe()

        as_wyniki = as_seria_renderowania()

        as_statystyki_wyniki = (
            as_oblicz_statystyki(
                as_wyniki
            )
        )

        as_zapis_pomiarow(
            as_wyniki,
            as_katalog_sesji,
        )

        as_zapis_podsumowanie(
            as_statystyki_wyniki,
            as_katalog_sesji,
        )

        as_wyswietl_podsumowanie(
            as_statystyki_wyniki
        )

        print()
        print(
            "Benchmark zakończony powodzeniem."
        )
        print(
            f"Wyniki znajdują się w:\n"
            f"{as_katalog_sesji}"
        )

    except KeyboardInterrupt:
        print()
        print(
            "Test zakończony przez użytkownika."
        )

    except Exception as error:
        print()
        print(
            "Nie udało się wykonać testu."
        )
        print(
            f"Rodzaj błędu: "
            f"{type(error).__name__}"
        )
        print(
            f"Szczegóły: {error}"
        )


if __name__ == "__main__":
    main()
