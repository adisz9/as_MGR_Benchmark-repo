# Moduł głównego interfejsu graficznego aplikacji benchmarkowej.
"""
Odpowiada za utworzenie okna GUI, obsługę zdarzeń, przekazywanie komunikatów z benchmarku 
do interfejsu graficznego oraz aktualizację telemetrii GPU w czasie rzeczywistym, wyświetlanie komunikatów i logów,
zapisywanie ustawień aplikacji do pliku JSON oraz wczytywanie ich przy starcie programu.

Sam benchmark jest wykonywany w osobnym wątku, aby nie blokować głównej pętli Tkinter.
"""

# Obsługa komunikatów przekazywanych między wątkami
import queue
import threading


# Operacje systemowe oraz przekierowanie standardowego wyjścia do kolejki komunikatów
import os
import sys

#Obsługa plików ustawień JSON oraz ścieżek plików
import json
from pathlib import Path

# Bilbioteka interfejsu graficznego
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Moduł z funkcjami benchmarku, który jest uruchamiany w osobnym wątku
import as_benchmark

# Moduł z pobieraniem i tworzeniem katalogu projektowego
from as_sciezki import (as_pobierz_katalog_danych, as_pobierz_sciezke_zasobu)

# Katalog, w którym znajuje się uruchomiony plik mian.py, zastosowanie Path(__file__).resolve().parent 
# pozwala na uruchomienie programu z dowolnego katalogu
as_FOLDER_PROJEKTOWY = Path(__file__).resolve().parent

# Plik przechowuje ostatnio używane ustawienia formularza GUI
as_PLIK_USTAWIEN_PATH = (as_pobierz_katalog_danych() / "ustawienia_app.json")

import ctypes


class as_Przekazanie_Komunikatow_Z_Benchmarku:
    """
    Obiekt zastępujący standardowe wyjście (sys.stdout) w wątku benchmarku, aby przekazywać komunikaty do kolejki.
    Główny wątek GUI cyklicznie sprawdza kolejkę i aktualizuje logi w oknie aplikacji.
    """

    def __init__(self, as_output_queue):
        # Współdzielona kolejka komunikatów między wątkiem benchmarku a głównym wątkiem GUI
        self.as_output_queue = as_output_queue

    def write(self, as_text):
        # Odpowiada za przekazanie tekstu do kolejki komunikatów.
        if as_text:
            self.as_output_queue.put(as_text)

    def flush(self):
        # Metoda flush() jest wymagana, aby sys.stdout mógł być używany w kontekście przekierowania wyjścia.
        pass
#--------------------------------------------------

#Główne okno aplikacji benchmarkowej

class as_Aplikacja_Benchmark:
    """
    Klasa zarządza interfejsem graficznym aplikacji benchmarkowej oraz komunikacją z modułem benchmarku.
    """

    def __init__(self, as_root):
        """
        Inicjalizacja aplikacji, wczytanie ustawień, utworzenie interfejsu graficznego, uruchomienie kolejki logów."""
        self.as_root = as_root

        self.as_root.title(
            "Benchmark karty graficznej NVIDIA za pomocą Blendera"
        )

        self.as_root.geometry("980x800")
        self.as_root.minsize(800, 680)

        # Kolejka oddziela wątek wykonujący benchmark od głównego wątku GUI, aby uniknąć blokowania interfejsu.
        self.as_output_queue = queue.Queue()

        # Sprawdzenie, czy benchmark jest aktywny.
        self.as_benchmark_watek = None
        self.as_benchmark_dziala = False

        # Referencja do okna logów. Wartość None oznacza, że okno logów nie jest aktualnie otwarte.
        self.as_logi_popup = None
        self.as_logi_popup_text = None

        # Lista kontrolek konfiguracji, które mogą być włączane lub wyłączane w zależności od stanu benchmarku.
        self.as_kontrolki_konfiguracji = []

        # Flaga informująca, czy aplikacja jest w trakcie zamykania. Używana do bezpiecznego zakończenia benchmarku przed zamknięciem.
        self.as_zamykanie_aplikacji = False

        # Wczytanie zapisanych ustawień aplikacji z pliku JSON. Jeśli plik nie istnieje lub jest uszkodzony, zostaną użyte wartości domyślne.
        self.as_zapisane_ustawienia = self.as_wczytaj_ustawienia_aplikacji()

        self.as_utworz_zmienne()

        # Jeśli plik został usunięty lub nie istnieje, zostanie utworzony nowy plik ustawień z wartościami domyślnymi.
        self.as_utworz_plik_ustawien_jesli_brak()

        self.as_utworz_interfejs()

        # Rozpoczęcie cyklicznego odczytywania kolejki logów
        self.as_kolejka_wyjsciowa_procesu()

        # Przechwytuje zdarzenie zamknięcia okna, aby bezpiecznie zakończyć benchmark przed zamknięciem aplikacji.
        self.as_root.protocol(
            "WM_DELETE_WINDOW",
            self.as_zamknij_aplikacje,
        )


    #--------------------
    #Przypisuje zmienne do benchmarku dodane przez okno formularza
    #--------------------
    def as_utworz_zmienne(self):

        """
        Tworzy zmienny Tkinter powiązane z interfejsem graficznym.

        Dla każdej zmiennej odczytywane są dane z ustawienia_app.json. W przypadku braku ustawienia, 
        używane są wartości domyślne z modułu as_benchmark.
        """


        as_ustawienia = self.as_zapisane_ustawienia

        # Zmienne konfiguracyjne przekazywane później do benchmarku
        self.as_zmienna_blender_path = tk.StringVar(
            value=as_ustawienia.get(
                "as_blender_exe", str(as_benchmark.as_BLENDER_PATH)
            )
        )

        self.as_zmienna_render_path = tk.StringVar(
            value=as_ustawienia.get(
                "as_scena",
                str(as_benchmark.as_RENDER_PATH)
            )
        )

        self.as_zmienna_wyniki_path = tk.StringVar(
            value=as_ustawienia.get(
                "as_wyniki_path",
                str(as_benchmark.as_WYNIKI_PATH_DIR)
            )
        )

        self.as_zmienna_numer_klatki = tk.IntVar(
            value=as_ustawienia.get(
                "as_klatka",
                as_benchmark.as_NUMER_KLATKI
            )
        )

        self.as_zmienna_liczba_testow = tk.IntVar(
            value=as_ustawienia.get(
                "as_liczba_powtorzen",
                as_benchmark.as_LICZBA_WYKONYWANYCH_TESTOW
            )
        )

        self.as_zmienna_rozgrzewka = tk.BooleanVar(
            value=as_ustawienia.get(
                "as_rozgrzewka_enabled",
                as_benchmark.as_ROZGRZEWKA_ENABLED
            )
        )

        self.as_zmienna_przerwa = tk.DoubleVar(
            value=as_ustawienia.get(
                "as_przerwa_miedzy_powtorzeniami_s",
                as_benchmark.as_PRZERWA_POMIEDZY_POMIARAMI
            )
        )

        self.as_zmienna_gpu_index = tk.IntVar(
            value=as_ustawienia.get(
                "as_indeks",
                as_benchmark.as_GPU_INDEX
            )
        )

        self.as_zmienna_interwal_probki = tk.DoubleVar(
            value=as_ustawienia.get(
                "as_interwal_probkowania_s",
                as_benchmark.as_INTERWAL_PROBKI
            )
        )

        self.as_zmienna_cena_za_kwh = tk.DoubleVar(
            value=as_ustawienia.get(
                "as_koszt_za_kwh_zl",
                as_benchmark.as_CENA_ZA_KWH
            )
        )

        self.as_zmienna_status = tk.StringVar(
            value="Program jest gotowy."
        )

        self.as_zmienna_moc_live = tk.StringVar(
            value="== W"
        )

        self.as_zmienna_temperatura_live = tk.StringVar(
            value="== °C"
        )

        self.as_zmienna_zuzycie_live = tk.StringVar(
            value="== %"
        )

        self.as_zmienna_pamiec_live = tk.StringVar(
            value="== MB"
        )

        self.as_zmienna_liczba_probki_live = tk.StringVar(
            value="0"
        )

        self.as_zmienna_nazwa_gpu_live = tk.StringVar(
            value="Brak aktywnego pomiaru"
        )

        self.as_aktualna_liczba_probki = 0
    #--------------------------------------------------------------------

    #--------------
    #Tworzy plik ustawień aplikacji przy pierwszym uruchomieniu, jeśli plik nie istnieje.
    #--------------
    def as_utworz_plik_ustawien_jesli_brak(self):
        if as_PLIK_USTAWIEN_PATH.is_file():
            return

        try:
            # Katalog nadrzędny może nie istnieć po przeniesieniu programu do innego katalogu.
            as_PLIK_USTAWIEN_PATH.parent.mkdir(parents=True, exist_ok=True)
            
            self.as_zapisz_ustawienia_aplikacji()

            print("Utworzono plik ustawień aplikacji:\n"f"{as_PLIK_USTAWIEN_PATH}")

        except (OSError, tk.TclError, ValueError) as as_blad:
            print("Nie udało się utworzyć pliku ustawień aplikacji.")
            print(as_blad)
    #--------------------------------------------------------------------------


    #----------
    #Wczytuje ostatnio używane ustawienia aplikacji 
    #----------
    def as_wczytaj_ustawienia_aplikacji(self):
        """
        Odczytuje ustawienia zapisane przez poprzednie uruchomienie.
        W przypadku braku pliku ustawień lub błędnego formatu, zwraca pusty słownik. 
        """
        if not as_PLIK_USTAWIEN_PATH.is_file():
            return {}

        try:
            with as_PLIK_USTAWIEN_PATH.open(
                mode="r",
                encoding="utf-8"
            )as as_plik_ustawien:
                as_ustawienia = json.load(as_plik_ustawien)

        except (OSError, json.JSONDecodeError) as as_blad:
            # W przypadku błędu odczytu lub niepoprawnego formatu JSON, zwraca pusty słownik.
            print("Nie udało się odczytać zapisanych ustawień aplikacji.")
            print(as_blad)
            return {}

        # Sprawdza, czy odczytane ustawienia są słownikiem. Jeśli nie, zwraca pusty słownik.
        if not isinstance(as_ustawienia, dict):
            return {}

        return as_ustawienia
    #-------------------------------------------------------------------------
    #--------
    #Zapisuje aktualne ustawienia GUI do JSON
    #--------
    def as_zapisz_ustawienia_aplikacji(self):

        """
        Zapisuje bieżące wartości formularza do ustawienia_app.json. Dane najpierw są zapisywane do pliku tymczasowego,
        następnie plik tymaczasowy zastępuje plik docelowy po zakończeniu zapisu. Ogranicza to ryzyko powstania czesciowo zapisanego pliku json.
        """
        as_ustawienia = {
            "as_blender_exe": self.as_zmienna_blender_path.get().strip(),
            "as_scena": self.as_zmienna_render_path.get().strip(),
            "as_wyniki_path": self.as_zmienna_wyniki_path.get().strip(),
            "as_klatka": int(self.as_zmienna_numer_klatki.get()),
            "as_liczba_powtorzen": int(self.as_zmienna_liczba_testow.get()),
            "as_rozgrzewka_enabled": bool(self.as_zmienna_rozgrzewka.get()),
            "as_przerwa_miedzy_powtorzeniami_s": float(self.as_zmienna_przerwa.get()),
            "as_indeks": int(self.as_zmienna_gpu_index.get()),
            "as_interwal_probkowania_s": float(self.as_zmienna_interwal_probki.get()),
            "as_koszt_za_kwh_zl": float(self.as_zmienna_cena_za_kwh.get())
        }

        # Zapis do pliku tymczasowego, który znajduje się w tym samym katalogu, co docelowy.
        # Umożliwia to bezpieczne zastąpienie pliku docelowego po zakończeniu zapisu.
        as_temp_path = as_PLIK_USTAWIEN_PATH.with_suffix(".tmp")

        with as_temp_path.open(
            mode="w",
            encoding="utf-8"
        )as as_ustawienia_plik:
            json.dump(
                as_ustawienia,
                as_ustawienia_plik,
                ensure_ascii=False,
                indent=4
            )

        # Zastępuje plik tymczasowy, dopiero po pełnym zapisaniu danych.
        as_temp_path.replace(as_PLIK_USTAWIEN_PATH)
    #-----------------------------------------------------------------------

    #---------
    #Włącza albo blokuje kontrolki konfiguracji
    #---------
    def as_ustaw_stan_kontrolek_konfiguracji(self, as_wlacz_kontrolki):
        """
        Ustawia stan kontrolek konfiguracji w zależności od tego, czy benchmark jest aktywny.
        """
        as_stan = (
            "normal" if as_wlacz_kontrolki
            else "disabled"
        )

        for as_kontrolka in (self.as_kontrolki_konfiguracji):
            try:
                as_kontrolka.configure(state=as_stan)
            except tk.TclError as as_error:
                print("Nie udało się zmienić stanu kontrolki konfiguracji:")
                print(as_error)
    #------------------------------------------------------------------------------

    #----------
    #Metody pomocnicze do zmieniania stanu kontrolek
    #----------
    def as_zablokuj_kontrolki_konfiguracji(self):
        self.as_ustaw_stan_kontrolek_konfiguracji(False)

    def as_odblokuj_kontrolki_konfiguracji(self):
        self.as_ustaw_stan_kontrolek_konfiguracji(True)
    #------------------------------------------------------------------

    #-----------
    #Czeka na zakończenie wątku benchmarku, nie blokując pętli głównej Tkinter
    #-----------
    def as_oczekuj_na_zakonczenie_przed_zamknieciem(self):
        """
        Czeka na  zakończenie wątku benchmarku bez blokowania głównej pętli Tkinter. 
        """
        if (
            self.as_benchmark_watek is not None and 
            self.as_benchmark_watek.is_alive()
        ):
            # Ponowne sprawdzenie zostanie wykonane przez pętle Tkinter. GUI nadal może przetwarzać zdarzenia.
            self.as_root.after(
                100,
                self.as_oczekuj_na_zakonczenie_przed_zamknieciem
            )
            return
        # Wątek zakończył działanie, więc można bezpiecznie zapisać ustawienia i zamknąć aplikację.
        self.as_benchmark_dziala = False
        self.as_odblokuj_kontrolki_konfiguracji()

        try:
            self.as_zapisz_ustawienia_aplikacji()

        except(ValueError, tk.TclError, OSError) as as_error:
            print("Nie udało się zapisać ustawień aplikacji przy zamykaniu.")
            print(as_error)

        # Zamknięcie głównego okna aplikacji, również wtedy, gdy zapis ustawień zakończy się błędem
        self.as_root.destroy()
    #--------------------------------------------------------

    #------------
    #Utworzenie wszyskich elementów okna interfejsu
    #------------
    def as_utworz_interfejs(self):
        """
        Utworzenie interfejsu aplikacji benchmarkowej. 
        Podzielone jest na: konfigurację ścieżek, ustawienia testu, przyciski sterujące i pasek postępu, panel telemetrii GPU i pole logów.
        """

        # Główny kontener, w którym znajdują się wszystkie elementy interfejsu
        as_glowny_frame = ttk.Frame(
            self.as_root,
            padding=15,
        )

        as_glowny_frame.pack(
            fill="both",
            expand=True
        )

        as_tytul_lbl = ttk.Label(
            as_glowny_frame,
            text="Narzedzie do przeprowadzania benchmarków z pomocą Blender",
            font=("Times New Roman", 24, "bold")
        )

        as_tytul_lbl.pack(
            anchor="w",
            pady=(0, 5)
        )

        as_opis_lbl = ttk.Label(
            as_glowny_frame,
            text=(
                "Automatyczne testowanie wydajności i efektywności energetycznej GPU z pomocą Blendera."
            )
        )

        as_opis_lbl.pack(
            anchor="w",
            pady=(0, 15)
        )


        # Sekcja ścieżek programu Blender, scena i katalogu wyników
        as_konfiguracja_frame = ttk.LabelFrame(
            as_glowny_frame,
            text="Konfiguracja benchmarku",
            padding=12,
        )

        as_konfiguracja_frame.pack(
            fill="x",
            pady=(0, 10)
        )

        as_konfiguracja_frame.columnconfigure(
            1,
            weight=1
        )

        self.as_utworz_pole_sciezki(
            as_rodzic = as_konfiguracja_frame,
            as_rzad=0,
            as_etykieta="Program Blender:",
            as_zmienna=self.as_zmienna_blender_path,
            as_komenda_przycisk=self.as_wybierz_blender
        )

        self.as_utworz_pole_sciezki(
            as_rodzic = as_konfiguracja_frame,
            as_rzad=1,
            as_etykieta="Scena Blendera:",
            as_zmienna = self.as_zmienna_render_path,
            as_komenda_przycisk=self.as_wybierz_render
        )

        self.as_utworz_pole_sciezki(
            as_rodzic=as_konfiguracja_frame,
            as_rzad=2,
            as_etykieta="Katalog wyników:",
            as_zmienna=self.as_zmienna_wyniki_path,
            as_komenda_przycisk=self.as_wybierz_wyniki
        )


        # Sekcja parametrów wykonywanego benchmarku.
        as_ustawienia_frame = ttk.LabelFrame(
            as_glowny_frame,
            text="Ustawienia testu",
            padding=12
        )

        as_ustawienia_frame.pack(
            fill="x",
            padx=(0, 10)
        )

        for as_numer_kolumny in range(4):
            as_ustawienia_frame.columnconfigure(
                as_numer_kolumny,
                weight=1
            )

        ttk.Label(
            as_ustawienia_frame,
            text="Liczba powtórzeń:"
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=(0, 5),
            pady=5
        )

        self.as_powtorzenia_spinbox = ttk.Spinbox(
            as_ustawienia_frame,
            from_=1,
            to=100,
            textvariable=self.as_zmienna_liczba_testow,
            width=10
        )

        self.as_powtorzenia_spinbox.grid(
            row=0,
            column=1,
            sticky="w",
            padx=(0, 20),
            pady=5
        )

        ttk.Label(
            as_ustawienia_frame,
            text="Numer klatki:"
        ).grid(
            row=0,
            column=2,
            sticky="w",
            padx=(0, 5),
            pady=5
        )

        self.as_klatka_spinbox = ttk.Spinbox(
            as_ustawienia_frame,
            from_=1,
            to=100,
            textvariable=self.as_zmienna_numer_klatki,
            width=10
        )

        self.as_klatka_spinbox.grid(
            row=0,
            column=3,
            sticky="w",
            pady=5
        )

        ttk.Label(
            as_ustawienia_frame,
            text="Indeks GPU:"
        ).grid(
            row=1,
            column=0,
            sticky="w",
            padx=(0,5)
        )

        self.as_gpu_spinbox = ttk.Spinbox(
            as_ustawienia_frame,
            from_=0,
            to=16,
            textvariable=self.as_zmienna_gpu_index,
            width=10
        )

        self.as_gpu_spinbox.grid(
            row=1,
            column=1,
            sticky="w",
            padx=(0, 20),
            pady=5
        )

        ttk.Label(
            as_ustawienia_frame,
            text="Interwał GPU"
        ).grid(
            row=1,
            column=2,
            sticky="w",
            padx=(0, 5),
            pady=5
        )

        self.as_interwal_entry = ttk.Entry(
            as_ustawienia_frame,
            textvariable=self.as_zmienna_interwal_probki,
            width=12
        )

        self.as_interwal_entry.grid(
            row=1,
            column=3,
            sticky="w",
            pady=5
        )

        ttk.Label(
            as_ustawienia_frame,
            text="Cena energii [zł/kWh]:"
        ).grid(
            row=2,
            column=0,
            sticky="w",
            padx=(0, 5),
            pady=5
        )

        self.as_cena_entry = ttk.Entry(
            as_ustawienia_frame,
            textvariable=self.as_zmienna_cena_za_kwh,
            width=12
        )

        self.as_cena_entry.grid(
            row=2,
            column=1,
            sticky="w",
            padx=(0, 20),
            pady= 5
        )

        ttk.Label(
            as_ustawienia_frame,
            text="Przerwa między próbami "
        ).grid(
            row=2,
            column=2,
            sticky="w",
            padx=(0, 5),
            pady=5
        )

        self.as_pauza_entry = ttk.Entry(
            as_ustawienia_frame,
            textvariable=self.as_zmienna_przerwa,
            width=12
        )

        self.as_pauza_entry.grid(
            row=2,
            column=3,
            sticky="w",
            pady=5
        )

        self.as_rozgrzewka_checkbox = ttk.Checkbutton(
            as_ustawienia_frame,
            text=("Wykonaj dodatkowy render rozgrzewkowy"),
            variable=self.as_zmienna_rozgrzewka
        )

        self.as_rozgrzewka_checkbox.grid(
            row=3,
            column=0,
            columnspan=4,
            sticky="w",
            pady=(8, 5)
        )

        # Lista kontrolek konfiguracji, które mogą być włączane lub wyłączane w zależności od stanu benchmarku.
        self.as_kontrolki_konfiguracji.extend([
            self.as_powtorzenia_spinbox,
            self.as_klatka_spinbox,
            self.as_gpu_spinbox,
            self.as_interwal_entry,
            self.as_cena_entry,
            self.as_pauza_entry,
            self.as_rozgrzewka_checkbox
        ])


        # Przyciski sterujące oraz pasek postępu
        as_obsluga_frame = ttk.Frame(as_glowny_frame)

        as_obsluga_frame.pack(
            fill="x",
            pady=(0, 10)
        )

        self.as_start_btn = ttk.Button(
            as_obsluga_frame,
            text="Uruchom benchmark",
            command=self.as_rozpocznij_benchmark
        )

        self.as_start_btn.pack(
            side="left"
        )

        self.as_stop_btn = ttk.Button(
            as_obsluga_frame,
            text="Przerwij benchmark",
            command=self.as_zatrzymaj_benchmark,
            state="disabled"
        )

        self.as_stop_btn.pack(
            side="left",
            padx=(10, 0)
        )
            
            
        self.as_wyswietl_katalog_wynikow_btn = ttk.Button(
            as_obsluga_frame,
            text="Otwórz katalog wyników",
            command=self.as_otworz_katalog_wynikow
        )

        self.as_wyswietl_katalog_wynikow_btn.pack(
            side="left",
            padx=(10, 0)
        )

        self.as_progress_pbar = ttk.Progressbar(
            as_obsluga_frame,
            mode="determinate",
            length=220,
            maximum=100,
            value=0
        )

        self.as_progress_pbar.pack(
            side="right",
            padx=(10, 0)
        )

        as_status_frame = ttk.LabelFrame(
            as_glowny_frame,
            text="Status programu",
            padding=10
        )

        as_status_frame.pack(
            fill="x",
            pady=(0, 10)
        )

        self.as_status_lbl = ttk.Label(
            as_status_frame,
            textvariable=self.as_zmienna_status
        )

        self.as_status_lbl.pack(
            anchor="w",
        )

        # Panel telemetrii GPU w czasie rzeczywistym
        as_telemetria_frame = ttk.LabelFrame(
            as_glowny_frame,
            text="Telemetria GPU w czasie rzeczywistym",
            padding=10
        )

        as_telemetria_frame.pack(
            fill="x",
            pady=(0, 10)
        )

        for as_numer_kolumny in range(5):
            as_telemetria_frame.columnconfigure(
                as_numer_kolumny,
                weight=1
            )

        as_nazwa_gpu_lbl = ttk.Label(
            as_telemetria_frame,
            textvariable=self.as_zmienna_nazwa_gpu_live,
            font=("Times New Roman", 10, "bold")
        )

        as_nazwa_gpu_lbl.grid(
            row=0,
            column=0,
            columnspan=5,
            sticky="w",
            pady=(0, 8)
        )

        self.as_utworz_przedmiot_telemetri(
            as_rodzic = as_telemetria_frame,
            as_kolumna = 0,
            as_tytul = "Moc GPU",
            as_zmienna = self.as_zmienna_moc_live
        )

        self.as_utworz_przedmiot_telemetri(
            as_rodzic = as_telemetria_frame,
            as_kolumna = 1,
            as_tytul = "Temperatura",
            as_zmienna = self.as_zmienna_temperatura_live
        )

        self.as_utworz_przedmiot_telemetri(
            as_rodzic = as_telemetria_frame,
            as_kolumna = 2,
            as_tytul = "Wykorzystanie",
            as_zmienna = self.as_zmienna_zuzycie_live
        )

        self.as_utworz_przedmiot_telemetri(
            as_rodzic = as_telemetria_frame,
            as_kolumna = 3,
            as_tytul = "Liczba próbek",
            as_zmienna = self.as_zmienna_liczba_probki_live
        )

        self.as_utworz_przedmiot_telemetri(
            as_rodzic = as_telemetria_frame,
            as_kolumna = 4,
            as_tytul = "Pamięć VRAM",
            as_zmienna = self.as_zmienna_pamiec_live
        )

        # Pole logów benchmarku z możliwością powiększenia w osobnym oknie

        as_logi_frame = ttk.LabelFrame(
            as_glowny_frame,
            text=(
                "Przebieg benchmarku (kliknij dwukrotnie, aby powiększyć)"
            ),
            padding=8
        )

        as_logi_frame.pack(
            fill="both",
            expand=True
        )

        as_logi_obsluga_frame = ttk.Frame(as_logi_frame)

        as_logi_obsluga_frame.pack(fill="x", pady=(0, 6))

        ttk.Label(
            as_logi_obsluga_frame,
            text="Dwukrotnie kliknij, aby powiększyć okno."
        ).pack(side="left")

        ttk.Button(
            as_logi_obsluga_frame,
            text="Powiększ logi",
            command=self.as_otworz_powiekszone_logi
        ).pack(side="right")

        self.as_logi_text = tk.Text(
            as_logi_frame,
            wrap="word",
            height=18,
            font=("Times New Roman", 10),
            state="disabled"
        )

        as_logi_scrollbar = ttk.Scrollbar(
            as_logi_frame,
            orient="vertical",
            command=self.as_logi_text.yview
        )

        self.as_logi_text.configure(
            yscrollcommand=as_logi_scrollbar.set
        )

        self.as_logi_text.bind(
            "<Double-Button-1>",
            self.as_otworz_powiekszone_logi
        )


        self.as_logi_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        as_logi_scrollbar.pack(
            side="right",
            fill="y"
        )
    #---------------------------------------------------------------

    #----------
    #Tworzy pole ścieżki i przycisk wyboru.
    #----------
    def as_utworz_pole_sciezki(
      self,
      as_rodzic,
      as_rzad,
      as_etykieta,
      as_zmienna,
      as_komenda_przycisk      
    ):
        ttk.Label(
            as_rodzic,
            text=as_etykieta
        ).grid(
            row=as_rzad,
            column=0,
            sticky="w",
            padx=(0, 10),
            pady=5
        )

        as_entry = ttk.Entry(
            as_rodzic,
            textvariable=as_zmienna
        )

        as_entry.grid(
            row=as_rzad,
            column=1,
            sticky="ew",
            pady=5
        )

        as_btn = ttk.Button(
            as_rodzic,
            text="Wybierz",
            command=as_komenda_przycisk
        )

        as_btn.grid(
            row=as_rzad,
            column=2,
            padx=(10, 0),
            pady=5
        )

        self.as_kontrolki_konfiguracji.extend([
            as_entry,
            as_btn
        ])
    #-----------------------------------------------------------------------------

    #------------
    #Tworzy element panelu telemetrii
    #------------
    def as_utworz_przedmiot_telemetri(
        self,
        as_rodzic,
        as_kolumna,
        as_tytul,
        as_zmienna
    ): 

        as_przedmiot_frame = ttk.Frame(
            as_rodzic,
            padding=(8, 4)
        )

        as_przedmiot_frame.grid(
            row=1,
            column=as_kolumna,
            sticky="nsew",
            padx=3
        )

        as_tytul_lbl = ttk.Label(
            as_przedmiot_frame,
            text=as_tytul
        )

        as_tytul_lbl.pack(
            anchor="center"
        )

        as_wartosc_lbl = ttk.Label(
            as_przedmiot_frame,
            textvariable=as_zmienna,
            font=("Times New Roman", 14, "bold")
        )

        as_wartosc_lbl.pack(
            anchor="center",
            pady=(3, 0)     
        )
    #-------------------------------------------------


    #----------
    #Wybór pliku blender
    #----------
    def as_wybierz_blender(self):

        as_wybrany_path = filedialog.askopenfilename(
            title="Wybierz program Blender",
            filetypes=[
                ("Program Blender", "blender.exe"),
                ("Pliki wykonywalne", "*.exe"),
                ("Wszystkie pliki", "*.*")
            ]
        )

        if as_wybrany_path:
            self.as_zmienna_blender_path.set(as_wybrany_path)
    #----------------------------------------------------------------------------------

    #----------
    #Wybor sceny do renderowania
    #----------
    def as_wybierz_render(self):
        
        as_wybrany_path = filedialog.askopenfilename(
            title="Wybierz scenę benchmarkową",
            filetypes=[
                ("Scena Blender", "*.blend"),
                ("Wszystkie pliki", "*.*")
            ]
        )

        if as_wybrany_path:
            self.as_zmienna_render_path.set(
                as_wybrany_path
            )
    #-----------------------------------------------------------------

    #----------
    #Wybór katalogu do zapisu wyników
    #----------
    def as_wybierz_wyniki(self):
        
        as_wybrany_path = filedialog.askdirectory(
            title="Wybierz katalog wyników"
        )

        if as_wybrany_path:
            self.as_zmienna_wyniki_path.set(
                as_wybrany_path
            )
    #----------------------------------------------------------------------------

    #-------
    #Odbiera postęp z wątku benchmarku i następnie przekazuje go do wątku głównego GUI
    #-------

    def as_otrzymaj_aktualizacje_postepu(
      self,
      as_stan,
      as_zakonczono,
      as_calosc      
    ):
        """
        Odbiera postęp z wątku benchmarku i przekazuje go do głównego wątku Tkinter, aby zaktualizować pasek postępu i komunikat stanu."""
        self.as_root.after(
            0,
            lambda: self.as_aktualizuj_postep(
                as_stan,
                as_zakonczono,
                as_calosc
            )
        )
    #----------------------------
    
    #--------
    #Aktualizuje pasek postepu i aktualny komunikat stanu
    #--------
    def as_aktualizuj_postep(
      self,
      as_stan,
      as_zakonczono,
      as_calosc      
    ):
        if as_calosc > 0:
            as_postep_procent = (as_zakonczono / as_calosc) * 100

        else: 
            as_postep_procent = 0

        self.as_progress_pbar.configure(
            value=as_postep_procent
        )

        self.as_zmienna_status.set(
            f"{as_stan}. Postęp: {as_zakonczono} z {as_calosc}"
        )

        #W przypadku rozpoczęcia nowego pomiaru liczniki powinny zostać zresetowane
        if as_stan.startswith("Pomiar "):
            self.as_reset_telemetria_live()

        #Po zakończeniu właściwego pomiaru. Telemetria jest zerowana 
        # przed rozpoczęciem przerwy między renderami
        elif as_stan.startswith("Ukończono pomiar "):
            self.as_reset_telemetria_live()

    #----------------------------------------------------------------

    #-----------
    #Odbierz próbkę z wątku monitoringu GPU i przekazuje do głównego wątku Tkinter
    #-----------
    def as_otrzymaj_probke_telemetrii(self, as_probka):
        """
        Przekazuje próbkę GPU z wątku monitoringu do interfejsu aplikacji."""
        self.as_root.after(
            0,
            lambda as_dane_probki = as_probka:(
                self.as_aktualizuj_telemetrie(as_dane_probki)
            )
        )
    #------------------------------------------

    #----------
    #Aktualizuje wartości telemetri wyświetlanie w oknie aplikacji
    #----------
    def as_aktualizuj_telemetrie(self, as_probka):
        
        self.as_aktualna_liczba_probki += 1

        as_nazwa_gpu = as_probka.get("as_nazwa_gpu")
        as_moc_w = as_probka.get("as_moc_w")
        as_temperatura_c = as_probka.get("as_temperatura_c")
        as_uzycie_gpu_proc = as_probka.get("as_wykorzystanie_gpu_procent")
        as_pamiec_gpu_mb = as_probka.get("as_wykorzystanie_pamieci_mb")

        if as_nazwa_gpu:
            self.as_zmienna_nazwa_gpu_live.set(
                as_nazwa_gpu
            )

        self.as_zmienna_moc_live.set(
            self.as_formatuj_wartosc_live(
                as_moc_w,
                "W",
                as_miejsca_dziesietne=1
            )
        )

        self.as_zmienna_temperatura_live.set(
            self.as_formatuj_wartosc_live(
                as_temperatura_c,
                "°C",
                as_miejsca_dziesietne=0
            )
        )

        self.as_zmienna_zuzycie_live.set(
            self.as_formatuj_wartosc_live(
                as_uzycie_gpu_proc,
                "%",
                as_miejsca_dziesietne=0
            )
        )

        self.as_zmienna_pamiec_live.set(
            self.as_formatuj_wartosc_live(
                as_pamiec_gpu_mb,
                "MB",
                as_miejsca_dziesietne=0
            )
        )

        self.as_zmienna_liczba_probki_live.set(
            str(self.as_aktualna_liczba_probki)
        )
    #---------------------------------------------------

    #------
    #Statyczna metoda do formatowania bieżącej wartości telemetrii
    #------
    
    @staticmethod
    def as_formatuj_wartosc_live(
        as_wartosc,
        as_jednostka,
        as_miejsca_dziesietne=1

    ): 
        if as_wartosc is None:
            return f"== {as_jednostka}"

        return f"{as_wartosc:.{as_miejsca_dziesietne}f} {as_jednostka}"


    #-----------
    #Sprawdzenie spójności danych wporwadzanych do formularza
    #-----------
    def as_sprawdzenie_poprawnosci_danych(self):
  
        as_blender_path_text = (
            self.as_zmienna_blender_path.get().strip()
        )

        as_render_path_text = (
            self.as_zmienna_render_path.get().strip()
        )

        as_wyniki_path_text = (
            self.as_zmienna_wyniki_path.get().strip()
        )

        #Sprawdzenie czy pola nie są puste
        if not as_blender_path_text:
            raise ValueError(
                "Wskaż ścieżkę do programu Blender."
            )

        if not as_render_path_text:
            raise ValueError(
                "Wskaż scenę benchmarkową."
            )

        if not as_wyniki_path_text:
            raise ValueError(
                "Wskaż katalog wyników."
            )

        #Utworzenie obiektów Path
        as_blender_path = Path(
            as_blender_path_text
        )

        as_render_path = Path(
            as_render_path_text
        )

        as_wyniki_path = Path(
            as_wyniki_path_text
        )

        #Pozostałe reguły sprawdzające
        if not as_blender_path.is_file():
            raise ValueError(
                "Wskazany plik blender.exe nie istnieje."
            )

        if as_blender_path.name.lower() != "blender.exe":
            raise ValueError(
                "Wskaż prawidłowy plik blender.exe."
            )

        if not as_render_path.is_file():
            raise ValueError(
                "Wskazany plik sceny nie istnieje."
            )

        # suffix zwraca samo rozszerzenie, np. '.blend'.
        if as_render_path.suffix.lower() != ".blend":
            raise ValueError(
                "Scena musi mieć rozszerzenie .blend."
            )

        #W przypadku wyników katalog może zostać uwtorzony później, dlatego na razie nie musi istnieć
        if as_wyniki_path.exists():
            if not as_wyniki_path.is_dir():
                raise ValueError(
                    "Wskazana ścieżka wynikowa nie jest katalogiem."
                )

        as_numer_klatki = (
            self.as_zmienna_numer_klatki.get()
        )

        if not 1 <= as_numer_klatki <= 100:
            raise ValueError(
                "Numer klatki musi mieścić się w przedziale od 1 do 100."
            )

        if self.as_zmienna_liczba_testow.get() < 1:
            raise ValueError(
                "Liczba powtórzeń musi wynosić co najmniej 1."
            )

        if self.as_zmienna_przerwa.get() < 0:
            raise ValueError(
                "Przerwa między pomiarami nie może być ujemna."
            )

        if self.as_zmienna_gpu_index.get() < 0:
            raise ValueError(
                "Indeks GPU nie może być ujemny."
            )

        if self.as_zmienna_interwal_probki.get() <= 0:
         raise ValueError(
                "Interwał monitorowania musi być większy od 0."
            )

        if self.as_zmienna_cena_za_kwh.get() < 0:
            raise ValueError(
                "Cena energii nie może być ujemna."
            )
    #--------------------------------------------------------------------------------------

    #----------
    #Przekazanie wartości z interfejsu graficznego do as_benchmark.py
    #----------
    def as_przekazanie_do_benchmarku(self):
        """
        Kopiuje zweryfikowane wartości z formularza do zmiennych konfiguracyjnych modołu as_benchmark.
        Przekazuje również callback, dzięki którym moduł benchmarku może informować GUI o postępie i aktualnej telemetrii GPU.
        """

        # Ścieżki i parametry testu zastępują wartości domyślne zapisane w modlu as_benchmark.
        as_benchmark.as_BLENDER_PATH = Path(
            self.as_zmienna_blender_path.get().strip()
        )

        as_benchmark.as_RENDER_PATH = Path(
            self.as_zmienna_render_path.get().strip()
        )

        as_benchmark.as_WYNIKI_PATH_DIR = Path(
            self.as_zmienna_wyniki_path.get().strip()
        )

        as_benchmark.as_NUMER_KLATKI = (
            self.as_zmienna_numer_klatki.get()
        )

        as_benchmark.as_LICZBA_WYKONYWANYCH_TESTOW =(
            self.as_zmienna_liczba_testow.get()
        )

        as_benchmark.as_ROZGRZEWKA_ENABLED = (
            self.as_zmienna_rozgrzewka.get()
        )

        as_benchmark.as_PRZERWA_POMIEDZY_POMIARAMI = (
            self.as_zmienna_przerwa.get()
        )

        as_benchmark.as_GPU_INDEX = (
            self.as_zmienna_gpu_index.get()
        )

        as_benchmark.as_INTERWAL_PROBKI = (
            self.as_zmienna_interwal_probki.get()
        )

        as_benchmark.as_CENA_ZA_KWH = (
            self.as_zmienna_cena_za_kwh.get()
        )

        # Callbacki tworzą most między wątkiem benchmarku a wątkiem GUI. Dzięki nim można aktualizować pasek postępu i wyświetlać próbki telemetrii GPU w czasie rzeczywistym.
        as_benchmark.as_CALLBACK_POSTEP = (
            self.as_otrzymaj_aktualizacje_postepu
        )

        as_benchmark.as_CALLBACK_TELEMETRIA = (
            self.as_otrzymaj_probke_telemetrii
        )
    #----------------------------------------------------------------------

    #----------
    #Wyczyszczenie bieżącej wartości telemetrii
    #----------
    def as_reset_telemetria_live(self):

        self.as_aktualna_liczba_probki= 0

        self.as_zmienna_nazwa_gpu_live.set(
            "Oczekiwanie na pomiar GPU..."
        )

        self.as_zmienna_moc_live.set("-- W")
        self.as_zmienna_temperatura_live.set("-- °C")
        self.as_zmienna_zuzycie_live.set("-- %")
        self.as_zmienna_pamiec_live.set("-- MB")
        self.as_zmienna_liczba_probki_live.set("0")
    #-------------------------------------------------------
    #---------
    #Wywołanie funkcji sprawdzającej poprawność formularza oraz uruchomienie testu
    #---------
    def as_rozpocznij_benchmark(self):
        """
        Walidacja formularza, zapisanie ustawień aplikacji i uruchomienie benchmarku w osobnym wątku.
        """
        if self.as_benchmark_dziala:
            messagebox.showwarning(
                "Benchmark jest uruchomiony.",
                "Proszę poczekać na zakończenie bieżącego testu."
            )
            return

        try:
            # Konfiguracja jest przekazywana do modulu bechmarku dopiero po przejsciu wszyskich reguł walidacji.
            self.as_sprawdzenie_poprawnosci_danych()
            self.as_przekazanie_do_benchmarku()
            self.as_zapisz_ustawienia_aplikacji()
        except (ValueError, tk.TclError, OSError) as as_error:
            messagebox.showerror(
                "Nieprawidłowa konfiguracja", str(as_error)
            )
            return

        # Po rozpoczęciu testu konfiguracja nie moze być zmieniana. 
        self.as_zablokuj_kontrolki_konfiguracji()

        self.as_wyczysc_logi()
        self.as_reset_telemetria_live()

        self.as_benchmark_dziala = True

        self.as_start_btn.configure(state="disabled")

        self.as_stop_btn.configure(
            state="normal"
        )

        self.as_progress_pbar.configure(
            value=0
        )

        self.as_zmienna_status.set(
            "Benchmark jest wykonywany"
        )

        self.as_dodaj_logi(
            "Uruchamianie benchmarku...\n"
        )

        # Właściwe rendoerwanie nie może działać w głównym wątku, ponieważ zablokowałby pętlę zdzarzeń Tkinter.
        self.as_benchmark_watek = threading.Thread(
            target=self.as_wykonaj_render,
            name="BenchmarkThread",
            daemon=True
        )

        self.as_benchmark_watek.start()
    #--------------------------------------------------------

    #---------
    #Zgłasza żądanie zatrzymania benchmarku
    #---------
    def as_zatrzymaj_benchmark(self):
        """
        Zgłoszenie ządania zatrzymania benchmarku. Samo zatrzymanie procesu Blendera odbywa się w osobnym wątku, aby nie blokować interfejsu graficznego.
        """

        if not self.as_benchmark_dziala:
            return

        as_czy_przerwac = messagebox.askyesno(
            "Przerwać benchmark?",
            (
                "Czy na pewno chcesz przerwać bieżący test?\n\n"
                "Aktualny proces Blender zostanie zakończony, a wyniki zostaną zapisane w katalogu sesji."
            )
        )

        if not as_czy_przerwac:
            return

        self.as_zmienna_status.set(
            "Zatrzymywanie benchmarku..."
        )

        self.as_stop_btn.configure(
            state="disabled"
        )

        self.as_dodaj_logi(
            "\nUżytkownik zażądał przerwania benchmarku. \n"
        )

        threading.Thread(
            target=as_benchmark.as_zadanie_stop,
            name="StopBenchmarkThread",
            daemon=True
        ).start()
    #--------------------------------------------------------

    #---------
    #Bezpiecznie zamykanie aplikacji
    #---------
    def as_zamknij_aplikacje(self):
        """
        Zapisuje ustawienia i zamyka aplikację. Jeśli benchmark nadal działa, najpierw zatrzymuje proces Blendera, 
        a następnie cyklicznie sprawdza zakończenie wątku benchmarku, aby nie zamknąć aplikacji w trakcie renderowania.
        """

        if self.as_benchmark_dziala:
            as_czy_przerwac = messagebox.askyesno(
                "Benchmark jest uruchomiony",
                (
                    "Benchmark wciąż działa.\n\n"
                    "Czy na pewno chcesz zatrzymać proces i zamknąć aplikację?"
                )
            )

            if not as_czy_przerwac:
                return

            # Flagra informująca, że aplikacja jest w trakcie zamykania. 
            self.as_zamykanie_aplikacji = True

            as_benchmark.as_zadanie_stop()

            self.as_oczekuj_na_zakonczenie_przed_zamknieciem()
            return

        self.as_odblokuj_kontrolki_konfiguracji()

        # Gdy benchark nie działa, zapisywany jest stan formularza.
        try:
            self.as_zapisz_ustawienia_aplikacji()

        except(ValueError, tk.TclError, OSError):
            pass

        self.as_root.destroy()
    #-----------------------------------------------------------------------

    #--------
    #Wykonanie właściwego renderu poza wątkiem GUI.
    #--------
    def as_wykonaj_render(self):
        """
        Wykonywanie bencharku w wątku roboczmy.
        Na czas działania stdout i stderr są przekierowane do obiektu zapisującego komunikaty w kolejce GUI. W bloku finally orginalne strumienie są przywracane.
        """

        as_og_stdout = sys.stdout
        as_og_stderr = sys.stderr

        as_wynik = {
            "as_status": "error",
            "as_wykonane_testy": 0
        }

        as_writer_kolejki = as_Przekazanie_Komunikatow_Z_Benchmarku(
            self.as_output_queue
        )

        try:
            sys.stdout = as_writer_kolejki
            sys.stderr = as_writer_kolejki

            as_wynik = as_benchmark.as_main()

        except Exception as as_error:
            self.as_output_queue.put(
                "\nWystąpił nieoczekiwany błąd interfejsu: \n"
            )

            self.as_output_queue.put(
                f"{type(as_error).__name__}: {as_error}\n"
            )

        finally:
            # Przywrócenie strumieni do stanu oryginalnego
            sys.stdout = as_og_stdout
            sys.stderr = as_og_stderr

            # Zakończenie wątku roboczego jest obsługiwane w głównym wątku, ze względu na modyfikację kontrolek GUI.
            self.as_root.after(
                0,
                lambda: self.as_benchmark_wykonany(as_wynik)
            )
    #-----------------------------------------------------------------------

    #--------
    #Przywrócenie interfejsu po zakończeniu testu
    #--------
    def as_benchmark_wykonany(self, as_wynik):

        """
        Przywrócenie stanu interfejsu na podstawie wyniku benchmarku. Metoda jest wykonywana w głównym wątku Tkinter. 
        Obsługiwane są ukończenie, perzrwanie i zakończenie błędem.
        """
        if self.as_zamykanie_aplikacji:
            # Zamknięcie okna po zakończeniu działania wątku
            self.as_benchmark_dziala = False
            self.as_odblokuj_kontrolki_konfiguracji()
            return

        # Benchmark nie działa, więc można ponownie zmienić ustawienia testu, czy uruchomić go ponownie
        self.as_benchmark_dziala = False

        self.as_odblokuj_kontrolki_konfiguracji()

        self.as_start_btn.configure(state="normal")

        self.as_stop_btn.configure(state="disabled")

        #Przywrócenie początkowych wartości panelu telemetrii
        self.as_reset_telemetria_live()

        as_status = as_wynik.get(
            "as_status",
            "as_error"
        )

        if as_status == "ukonczono":
            self.as_progress_pbar.configure(
                value=100
            )

            self.as_zmienna_status.set(
                "Benchmark zakończony prawidłowo."
            )

        elif as_status == "przerwano":
            self.as_zmienna_status.set(
                "Benchmark został przerwany."
            )

            self.as_dodaj_logi(
                "\nBenchmark został przerwany przez użytkownika. \n"
            )

        else:
            self.as_zmienna_status.set(
                "Benchmark zakończony błędem."
            )

            self.as_dodaj_logi(
                "\nBenchmark zakończył się błędem.\n"
            )
        self.as_dodaj_logi(
            "\nInterfejs zakończył obsługę benchmarku. \n"
        )
    #--------------------------------------------------------------------------------

    #---------------
    #Przeniesienie komunikatów kolejki do pola tekstowego
    #---------------
    def as_kolejka_wyjsciowa_procesu(self):
        """
        Przeniesienie komunikatów z kolejki wątku benchmarku do pola logów.
        Opróżneinie wszystkich dostępnych elementów, a następnie ponowne sprawdzenie po 100ms. 
        """

        try:
            while True:
                # get_nowait() zatrzymuje interfejs, gdy kolejka jest chwilowo pusta
                as_text = self.as_output_queue.get_nowait()
                self.as_dodaj_logi(as_text)

        except queue.Empty:
            # Pusta kolejka określa zwykły stan, a nie błąd.
            pass

        self.as_root.after(
            100,
            self.as_kolejka_wyjsciowa_procesu
        )
    #-----------------------------------------------

    #-------
    #Dodanie tekstu do pola logów
    #-------
    def as_dodaj_logi(self, as_text):
        """
        Dopisanie tekstu do głównego pola logów.
        Kontrolki są chwilowo przełączane ze stanu disabled na normal. Mimo, że pole jest read-only, wciaż musi zostac zmodyfikowane.
        """

        # Aktualizacja podstawowego pola logów
        self.as_logi_text.configure(
            state="normal"
        )

        self.as_logi_text.insert(
            "end",
            as_text
        )

        self.as_logi_text.see("end")

        self.as_logi_text.configure(
            state="disabled"
        )

        # Powiękoszne pole logow istnieje tylko wtedy, gdy użytkownik otworzy dodatkowe okno
        if (
            self.as_logi_popup_text is not None and
            self.as_logi_popup is not None and 
            self.as_logi_popup.winfo_exists()
        ):
            self.as_logi_popup_text.configure(state="normal")
            self.as_logi_popup_text.insert("end", as_text)
            self.as_logi_popup_text.see("end")
            self.as_logi_popup_text.configure(state="disabled")
    #-----------------------------

    #--------
    #Czyści pole komunikatów.
    #--------

    def as_wyczysc_logi(self):
        
        self.as_logi_text.configure(state="normal")

        self.as_logi_text.delete(
            "1.0", "end"
        )

        self.as_logi_text.configure(state="disabled")

        if (
            self.as_logi_popup_text is not None and
            self.as_logi_popup is not None and 
            self.as_logi_popup.winfo_exists()
        ):
            self.as_logi_popup_text.configure(state="normal")
            self.as_logi_popup_text.delete(
                "1.0", "end"
            )
            self.as_logi_popup_text.configure(state="disabled")
    #-------------------------------------------

    #----------
    #Otwarcie katalogu wyniku w Windows
    #----------
    def as_otworz_katalog_wynikow(self):

        as_wyniki_dir = Path(
            self.as_zmienna_wyniki_path.get().strip()
        )

        try:
            as_wyniki_dir.mkdir(
                parents=True,
                exist_ok=True,
            )
            os.startfile(as_wyniki_dir)
        
        except Exception as as_error:
            messagebox.showerror(
                "Nie można otworzyć katalogu", str(as_error)
            )
    #------------------------------------------------------------------------

    #----------
    #Otwierzanie logów benchmarka w powiękosznym oknie
    #----------
    def as_otworz_powiekszone_logi(self, as_event = None):

        if (
            self.as_logi_popup is not None and
            self.as_logi_popup.winfo_exists()
        ):
            self.as_logi_popup.deiconify()
            self.as_logi_popup.lift()
            self.as_logi_popup.focus_force()
            return "break"
        self.as_logi_popup = tk.Toplevel(self.as_root)
        self.as_logi_popup.title("Przebieg benchmarku - logi")
        self.as_logi_popup.geometry("1280x768")
        self.as_logi_popup.minsize(640, 384)
        self.as_logi_popup.protocol(
            "WM_DELETE_WINDOW", self.as_zamknij_powiekszone_logi
        )
        as_popup_frame = ttk.Frame(
            self.as_logi_popup,
            padding=10
        )
        as_popup_frame.pack(
            fill="both",
            expand=True
        )

        as_popup_obsluga_frame = ttk.Frame(as_popup_frame)
        as_popup_obsluga_frame.pack(fill="x", pady=(0, 8))

        ttk.Label(
            as_popup_obsluga_frame,
            text="Logi benchmarku",
            font=("Times New Roman", 12, "bold")
        ).pack(side="left")

        ttk.Button(
            as_popup_obsluga_frame,
            text="Kopiuj wszystko",
            command=self.as_kopiuj_wszystkie_logi
        ).pack(side="right", padx=(8, 0))

        ttk.Button(
            as_popup_obsluga_frame,
            text="Zamknij",
            command=self.as_zamknij_powiekszone_logi
        ).pack(
            side="right"
        )

        as_popup_logi_frame = ttk.Frame(as_popup_frame)
        as_popup_logi_frame.pack(
            fill="both",
            expand=True
        )

        self.as_logi_popup_text = tk.Text(
            as_popup_logi_frame,
            wrap="word",
            font=("Consolas", 11),
            state="normal"
        )

        as_popup_scrollbar = ttk.Scrollbar(
            as_popup_logi_frame,
            orient="vertical",
            command=self.as_logi_popup_text.yview
        )

        self.as_logi_popup_text.configure(yscrollcommand=as_popup_scrollbar.set)

        self.as_logi_popup_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        as_popup_scrollbar.pack(
            side="right",
            fill="y"
        )

        as_dotychczasowe_logi = self.as_logi_text.get(
            "1.0", "end-1c"
        )
        self.as_logi_popup_text.insert(
            "1.0",
            as_dotychczasowe_logi
        )

        self.as_logi_popup_text.see(
            "end"
        )

        self.as_logi_popup_text.configure(state="disabled")

        self.as_logi_popup.focus_force()

        return "break"
    #-------------------------------------------------------------------

    #---------
    #Kopiuje pełną zawartość logów do schowka systemowego
    #---------
    def as_kopiuj_wszystkie_logi(self):

        as_logi = self.as_logi_text.get(
            "1.0", "end-1c"
        )

        self.as_root.clipboard_clear()
        self.as_root.clipboard_append(as_logi)

        self.as_root.update_idletasks()
    #---------------------------------------------------

    #---------
    #Zamkyaknie powiękosznych logów
    #---------
    def as_zamknij_powiekszone_logi(self):
        if (
            self.as_logi_popup is not None and
            self.as_logi_popup.winfo_exists()
        ):
            self.as_logi_popup.destroy()

        self.as_logi_popup = None
        self.as_logi_popup_text = None
    #----------------------------------------

#---
# Identyfikator aplikacji
#---
def as_ustaw_id_aplikacji_windows():
    if os.name != "nt":
        return

    as_id_aplikacji = (
        "AdrianSzymala."
        "ASGPUBENCHMARK."
        "1.0"
    )

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            as_id_aplikacji
        )
    except (AttributeError, OSError):
        pass
#-------------------------------------

def as_main():
    # Identyfikator należy ustawić przed utworzeniem
    # głównego okna aplikacji.
    as_ustaw_id_aplikacji_windows()

    as_root = tk.Tk()

    as_sciezka_ikony_png = (
        as_pobierz_sciezke_zasobu(
            "assets/as_gpu_benchmark.png"
        )
    )

    try:
        if not as_sciezka_ikony_png.is_file():
            raise FileNotFoundError(
                "Nie znaleziono pliku ikony:\n"
                f"{as_sciezka_ikony_png}"
            )

        as_ikona_okna = tk.PhotoImage(
            file=str(as_sciezka_ikony_png)
        )

        # True powoduje zastosowanie ikony do okna głównego
        # oraz kolejnych okien Toplevel.
        as_root.iconphoto(
            True,
            as_ikona_okna,
        )

        # Zachowanie referencji zapobiega usunięciu obrazu
        # przez mechanizm zwalniania pamięci Pythona.
        as_root.as_ikona_okna = as_ikona_okna

    except (
        tk.TclError,
        OSError,
    ) as as_blad_ikony:
        messagebox.showwarning(
            "Nie ustawiono ikony",
            (
                "Nie udało się ustawić ikony okna.\n\n"
                f"Ścieżka: {as_sciezka_ikony_png}\n\n"
                f"Błąd: {as_blad_ikony}"
            ),
        )

    as_aplikacja = as_Aplikacja_Benchmark(
        as_root
    )

    as_root.mainloop()


if __name__ == "__main__":
    as_main()