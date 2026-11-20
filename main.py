import csv
import subprocess
import time
from datetime import datetime
from pathlib import Path


# Ścieżka rzeczywistej lokalizacji blender.exe
asBLENDER_PATH = Path(r"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")

# Ścieżka do renderu testowego
asRENDER_PATH = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_render/as_test.blend")

# Katalog wyników benchmarku
asWYNIKI_PATH_DIR = Path(r"C:/as_MGR_projekt/as_MGR_Benchmark-repo/as_wyniki")

#Ustawienie numeru rendoerowanej klatki 
asNumer_Klatki = 1

def as_sprawdzenie_sciezki():
    """Sprawdza, czy plik blender.exe i scena testowa istnieją, jeśli nie, to wyświetla komunikat o błędzie i kończy
    działanie programu"""
    if not asBLENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku blender.exe w ścieżce: {asBLENDER_PATH}")
    if not asRENDER_PATH.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku renderu testowego w ścieżce: {asRENDER_PATH}")

def as_uruchomienie_benchmarku():
    """Uruchamia renderowanie sceny testowej oraz zwraca czas wykonywania renderu"""

    command = [
        str(asBLENDER_PATH),
        "-b", 
        str(asRENDER_PATH),
        "-f", 
        str(asNumer_Klatki)
    ]

    print("Uruchamianie benchmarku...")
    print("Polecenie:", " ".join(command))

    as_czas_startu = time.perf_counter()

    as_wyniki_procesu = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace'
    )

    as_czas_końca = time.perf_counter()

    #Obliczenie czasu renderowania 
    as_czas_renderowania = as_czas_końca - as_czas_startu

    if as_wyniki_procesu.returncode != 0:
        print("Wystąpił błąd podczas renderowania:")
        print(as_wyniki_procesu.stderr)
        raise RuntimeError(f"Kod błędu programu Blender: {as_wyniki_procesu.returncode}")

    print("\nRenderowanie zakończone pomyślnie.")
    print(f"Czas wykonania: {as_czas_renderowania:.2f} sekund")
    
    #Zwrócenie czasu renderowania
    return as_czas_renderowania

def as_zapis_wynikow(as_czas_renderowania):
    """Zapisuje wyniki przeprowadzonego testu do pliku CSV w katalogu wyników benchmarku"""
    #Tworzenie katalogu wyników, jeśli nie istnieje
    asWYNIKI_PATH_DIR.mkdir(parents=True, exist_ok=True)

    #Tworzenie pliku CSV z wynikami benchmarku
    as_plik_wynikow = asWYNIKI_PATH_DIR / "wyniki_benchmarku.csv"

    #Sprawdzenie, czy plik wyników już istnieje
    as_plik_wynikow_exists = as_plik_wynikow.exists()

    with as_plik_wynikow.open(
        mode="a",
        newline="",
        encoding="utf-8-sig",
    ) as csv_file:
        as_writer = csv.writer(csv_file, delimiter=";")

        #Jeśli plik nie istnieje, dodaj nagłówki kolumn
        if not as_plik_wynikow_exists:
            as_writer.writerow([
                "data_testu",
                "renderowana_scena",
                "numer_renderowanej_klatki",
                "czas_renderowania_sekundy"
            ])

        as_writer.writerow([
            datetime.now().isoformat(timespec='seconds'),
            asRENDER_PATH.name,
            asNumer_Klatki,
            f"{as_czas_renderowania:.3f}"
        ])
    print(f"Wyniki zostały zapisane do pliku: {as_plik_wynikow}")

def main():
    try:
        as_sprawdzenie_sciezki()
        as_czas_renderowania = as_uruchomienie_benchmarku()
        as_zapis_wynikow(as_czas_renderowania)
    except Exception as asError:
        print("\nNie udało się wykonać testu.")
        print(f"Powód: {asError}")

if __name__ == "__main__":
    main()