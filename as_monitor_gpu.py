"""
Monitortowanie parametrów karty graficznej NVIDIA podczas benchararku.

Pobieranie telemetrii za pomocą programu nvidia-smi w osobnym wątku umożliwia równoległe
wykonywanie renderowania i rejestorwanie parametrów karty graficznej.

Każdej próbce przypisywany jest czas względny od uruchomienia monitorowania praz bezwzględny znacznil
czasu UNIX. 
"""
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path


#------
# Pobranie ustawien ukrytego procesu
#------
def as_pobierz_ustawienia_ukrytego_procesu():
    """
    Przygotowanie ustaawień procesu uruchomianego bez widocznego okna konsoli w systemie Windows.
    """
    if os.name != "nt":
        return 0, None

    as_startupinfo = subprocess.STARTUPINFO()
    as_startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    as_startupinfo.wShowWindow = subprocess.SW_HIDE

    return(
        subprocess.CREATE_NO_WINDOW,
        as_startupinfo
    )   
#----------------------------------

#------
# Pobranie sciezki nvidia-smi
#------
def as_pobierz_sciezke_nvidia_smi():
    """
    Wyszukiwanie programu nvidia-smi w zmiennej PATH oraz w standardowych katalogach sterownika NVIDIA.
    """

    #Pierwsza próba wyszukania programu w zmiennej PATH.
    as_sciezka_z_path = shutil.which("nvidia-smi")

    if as_sciezka_z_path:
        return Path(as_sciezka_z_path)

    # Przygotowanie typowych lokalizacji programu nvidia-smi na Windows.
    as_kandydaci = []

    as_katalog_windows = os.environ.get("WINDIR")

    if as_katalog_windows:
        as_kandydaci.append(
            Path(as_katalog_windows)
            / "System32"
            / "nvidia-smi.exe"
        )

    as_pliki_programow = (
        os.environ.get("ProgramW6432") or
        os.environ.get("ProgramFiles")
    )

    if as_pliki_programow:
        as_kandydaci.append(
            Path(as_pliki_programow)
            / "NVIDIA Corporation"
            / "NVSMI"
            / "nvidia-smi.exe"
        )

    # Zwrócenie pierwszego istniejącego pliku.
    for as_sciezka in as_kandydaci:
        if as_sciezka.is_file():
            return as_sciezka
        
    return None

class as_NvidiaGpuMonitor:
    """
    Monitorowanie parametrów GPU NVIDIA za pomocą programu nvidia-smi.
    Wykonywanie pomiarów w osobnym wątku zapobiega blokowaniu procesu uruchamiającego Blender oraz interfejsu graficznego.
    """

    def __init__(self, as_gpu_index=0, as_interwal_probki=0.5, as_callback_probka=None):

        # Indeks karty przekazywany do parametru --id programu nvidia-smi.
        self.as_gpu_index = as_gpu_index

        # Docelowy odstęp pomiędzy kolejnymi cyklami pomiarowymi.
        self.as_interwal_probki = as_interwal_probki

        # Funkcja umożliwiająca przekazanie próbki do innego modułu.
        self.as_callback_probka = as_callback_probka

        # Przechowywanie wszystkich prawidłowo pobranych próbek GPU.
        self.as_probki = []

        # Przechowywanie błędów odczytu i obsługi callbacku.
        # Pojedynczy błąd nie powoduje zatrzymania monitorowania. 
        self.as_bledy = []

        # Zdarzenie współdzielone między wątkiem głównym i monitorującym.
        self._as_stop_event = threading.Event()

        # Referencja do wątku wykorzystywana do kontroli jego stanu oraz oczekiwania na zakończenie monitorowania.
        self._as_thread = None

        # Czas odniesienia używany do wyznaczania czasu względnego próbki.
        self._as_start_time = None

        # Wyszukanie programu nvidia-smi w katalogach zmiennej PATH.
        self.as_nvidia_smi_path = (as_pobierz_sciezke_nvidia_smi())
    #--------------
    #Sprawdza, czy istnieje nvidia-smi i czy może pobrać próbkę GPU
    #--------------
    def as_walidacja(self):
        """
        Sprawdzanie dostepnosci programu nvidia-smi oraz wykonanie pojedynczego odczytu testowego przed rozpoczeciem benchmarku.

        Zwracanie probki umozliwia jednoczesne potwierdzenie dostepu do wskazanej karty i wysietlenie jej podstawowych danych.
        """

        if self.as_nvidia_smi_path is None:
            raise FileNotFoundError(
                "Nie znaleziono programu nvidia-smi.exe.\n\n"
                "Sprawdzone zostały:\n"
                "- zmienna środowiskowa PATH,\n"
                "- C:\\Windows\\System32\\nvidia-smi.exe,\n"
                "- C:\\Program Files\\NVIDIA Corporation\\"
                "NVSMI\\nvidia-smi.exe.\n\n"
                "Sprawdź, czy sterownik NVIDIA jest prawidłowo zainstalowany."
            )    

        # Odczyt testowy wykonywany przed uruchomieniem renderowania.
        as_sample = self._as_read_gpu_data()

        if as_sample is None:
            raise RuntimeError("Nie udało się odczytać danych GPU.")

        return as_sample
    #---------------------------------------------------------------------

    #--------------
    #Odpowiada za zmianę tekstu zwróconego przed nvidia-smi na float
    #--------------
    @staticmethod
    def _as_parse_number(as_value):
        """
        Konwersja tekstowej wartosci telemetrii do typu float. 
        """

        # Usunięcie białych znaków z początku i końca wartości.
        as_cleaned_value = as_value.strip()

        #  Obsługa oznaczeń zwracanych przez nvidia-smi w przypadku braku wsparcia dla danego parametru.
        if as_cleaned_value in ("N/A", "[N/A]", "Not Supported", "",):
            return None

        # Ujednolicenie separatora dziesiętnego przed konwersją.
        as_cleaned_value = as_cleaned_value.replace(",", ".",)

        try:
            return float(as_cleaned_value)
        except ValueError:
            return None
    #------------------------------------------------------------------------------


    #----------------
    #Odpowiada za wykonanie pojedyńczego odczytu parametrów GPU.
    #----------------
    def _as_read_gpu_data(self):
        """ 
        Pobieranie pojedynczej próbki telemetrii z programu nvidia-smi. 
        Zwracanie słownika zawierającego nazwę GPU, pobór mocy, temperaturę, wykorzystanie GPU i wykorzystanie pamięci VRAM.
        Zwracanie None w przypadku nieudanego odczytu.
        """

        # Wymuszenie formatu CSV bez nagłówka i bez jednostek upraszcza późniejsze przetwarzanie odpiwiedzi.
        as_komenda = [
            str(self.as_nvidia_smi_path),
            f"--id={self.as_gpu_index}",
            (
                "--query-gpu="
                "name,"
                "power.draw,"
                "temperature.gpu,"
                "utilization.gpu,"
                "memory.used"
            ),
            "--format=csv,noheader,nounits",
        ]

        try:

            as_flaga_utworzenia, as_startupinfo = as_pobierz_ustawienia_ukrytego_procesu()
            # Uruchomienie nvidia-smi i pobranie wyniku.
            as_wynik = subprocess.run(
                as_komenda,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                creationflags=as_flaga_utworzenia,
                startupinfo=as_startupinfo
            )


            # Kod inny niż 0 oznacza błąd programu.
            if as_wynik.returncode != 0:
                as_kod_bledu = (as_wynik.stderr.strip())

                if as_kod_bledu:
                    self.as_bledy.append(as_kod_bledu)

                return None

            # Rozdzielenie odpowiedzi na wiersze i wybranie pierwszego wiersza odpowiadającego wskazanej karcie.
            as_linie_wyjscia = (
                as_wynik.stdout
                .strip()
                .splitlines()
            )

            if not as_linie_wyjscia:
                self.as_bledy.append("Program nvidia-smi zwrócił pustą odpowiedź.")
                return None

            as_linia_wyjscia = (as_linie_wyjscia[0])

            # Rozdzielenie odpowiedzi CSV na pięć oczekiwanych pól.
            as_wartosci = [as_wartosc.strip() for as_wartosc in as_linia_wyjscia.split(",")]

            # Wykrywanie niezgodności pomiędzy zapytaniem a struktura odpowiedzi programu nvidia-smi
            if len(as_wartosci) != 5:
                self.as_bledy.append("Nieprawidłowa liczba wartości: "f"{as_linia_wyjscia}")
                return None

            # Utworzenie ujednoliconej struktury próbki w postaci słownika.
            return {
                "as_nazwa_gpu": as_wartosci[0],
                "as_moc_w": self._as_parse_number(as_wartosci[1]),
                "as_temperatura_c": (self._as_parse_number(as_wartosci[2])),
                "as_wykorzystanie_gpu_procent": (self._as_parse_number(as_wartosci[3])),
                "as_wykorzystanie_pamieci_mb": (self._as_parse_number(as_wartosci[4])),
            }

        except subprocess.TimeoutExpired:
            self.as_bledy.append("Przekroczono czas oczekiwania na odpowiedź nvidia-smi.")

            return None

        except Exception as as_blad:
            self.as_bledy.append(str(as_blad))

            return None
    #------------------------------------------------------------------------

    #-------------
    #Pętla monitorowania pobiera próbki w osobnym wątku
    #-------------
    def _as_monitoring_loop(self):
        """
        Wykonywanie kolejnych odczytów GPU do momentu ustawienia zdarzenia zatrzymujacego.
        Kazdej probce przypisywane jest czas wzgledy od uruchomienia monitora oraz bezwzgledny znacznik czasu UNIX.
        """

        while not self._as_stop_event.is_set():
            # Zapisanie początku cyklu umożliwia uwzględnienie czasu
            # wykonywania nvidia-smi w obliczeniu kolejnego opóźnienia.
            as_poczatek_cyklu = time.perf_counter()

            # Znacznik UNIX przed odczytem służący do późniejszego wyznaczenia przybliżonego środka pomiaru.
            as_unix_przed_odczytem = time.time()

            as_dane_gpu = self._as_read_gpu_data()

            # Czas końca odczytu według zegara monotonicznego.
            as_czas_po_odczycie = time.perf_counter()

            # Czas końca odczytu według zegara systemowego UNIX.
            as_unix_po_odczycie = time.time()

            if as_dane_gpu is not None:
                # Przyjęcie środka przedziału odczytu jako przybliżonego momentu, którego dotyczą zwrócone dane GPU.
                as_czas_probkowania = (
                    as_poczatek_cyklu + as_czas_po_odczycie) / 2

                as_znacznik_czasu_unix_s = (
                    as_unix_przed_odczytem + as_unix_po_odczycie) / 2

                # Czas względny wykorzystywany na osi X wykresów całego procesu Blender.
                as_czas_trwania = as_czas_probkowania - self._as_start_time

                as_dane_gpu["as_czas_s"] = as_czas_trwania

                # Znacznik UNIX umożliwiający wybór próbek znajdujących się pomiędzy render_init i render_complete.
                as_dane_gpu["as_znacznik_czasu_unix_s"] = as_znacznik_czasu_unix_s

                self.as_probki.append(as_dane_gpu)

                if self.as_callback_probka is not None:
                    try:
                        # Przekazanie kopii chroni probke zapisana w monitorze przed przypadkowa modyfikacja w module odbierajacym callback.
                        self.as_callback_probka(as_dane_gpu.copy())

                    except Exception as as_blad:
                        # Blad aktualizacji GUI nie zatrzymuje dalszego zbierania probek GPU
                        self.as_bledy.append(
                            f"Wyjątek w callbacku próbki: {as_blad}"
                        )

            # Obliczenie czasu zuzytego przez pelen cykl, w tym uruchomienie i odczyt programu nvidia-smi
            as_czas_cyklu = time.perf_counter() - as_poczatek_cyklu

            # Skrocenie oczekiwania o czas wykonania odczytu pozwala utrzymac odstepy miedzy poczatkami kolejnych cykli
            as_pozostaly_czas = max(0.0, (
                self.as_interwal_probki - as_czas_cyklu
            ))

            # event.wait() umozliwia natychmiastowe przerwanie pauzy po zgloszeniu zadania zatrzymania
            self._as_stop_event.wait(as_pozostaly_czas)
    #-----------------------------------------------------------------------------------

    #-----------------
    #Monitorowania GPU
    #-----------------
    def as_start(self):
        """
        Rozpoczynanie monitorowania GPU w osobnym wątku.
        """

        # Ochrona przed uruchomieniem drugiego wątku monitorującego w tym samym obiekcie.
        if (self._as_thread is not None and self._as_thread.is_alive()):
            raise RuntimeError("Monitoring GPU jest już uruchomiony.")

        # Wyczyszczenie danych z poprzedniego testu.
        self.as_probki = []
        self.as_bledy = []

        # Wyzerowanie sygnału zatrzymania.
        self._as_stop_event.clear()

        # Zapamiętanie czasu rozpoczęcia monitorowania.
        self._as_start_time = time.perf_counter()

        # Uruchomienie watku deamon zapobiega utrzymywaniu procesu Pythona wyłącznie przez aktywny watek monitorujacy
        self._as_thread = threading.Thread(
            target=self._as_monitoring_loop,
            name="as_NvidiaGpuMonitor",
            daemon=True,
        )

        self._as_thread.start()
    #----------------------------------------------------------------------

    #-------------------
    #Zatrzymanie monitoringu i zebranie danych
    #-------------------
    def as_stop(self):
        """
        Zgłaszanie żądania zatrzymania, oczekiwanie na zakończenie wątku oraz zwracanie kopii zebranych próbek.
        """

        # Przekazanie do wątku sygnału zatrzymania.
        self._as_stop_event.set()

        if self._as_thread is not None:
            # Ograniczenie czasu oczekiwania zapobiega zablokowaniu aplikacji przy problemie z watkiem.
            self._as_thread.join(timeout=10)
            if self._as_thread.is_alive():
                self.as_bledy.append("Wątek monitorowania GPU nie zakończył działania w wymaganym czasie.")

        # Zwrocenie kopii listy zapobiega przypadkowej zmianie wewnetrznej kolekcji monitora przez kod wywolujacy
        return self.as_probki.copy()
    #-------------------------------------------------------------------------------