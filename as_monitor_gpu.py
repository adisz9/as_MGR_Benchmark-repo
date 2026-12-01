import shutil
import subprocess
import threading
import time


class as_NvidiaGpuMonitor:
    """
    Monitoruje parametry karty graficznej NVIDIA za pomocą programu nvidia-smi.
    Monitoring działa w osobnym wątku, dzięki czemu dane GPU mogą być zbierane równolegle z renderowaniem.
    """

    def __init__(self, as_gpu_index=0, as_interwal_probki=0.5, as_callback_probka=None):
        #
        #Przygotowuje obiekt monitorujący.
        #as_gpu_index:
        #    Indeks monitorowanej karty NVIDIA. Wartość 0 oznacza pierwszą kartę.
        #as_interwal_probki:
        #    Przerwa pomiędzy kolejnymi odczytami GPU.

        # Numer karty GPU odczytywanej przez nvidia-smi.
        self.as_gpu_index = as_gpu_index

        # Odstęp pomiędzy próbkami telemetrii.
        self.as_interwal_probki = as_interwal_probki

        #Call back wywoływany po pobraniu kazdej próbki GPU
        self.as_callback_probka = as_callback_probka

        # Lista wszystkich poprawnie pobranych próbek GPU.
        self.as_probki = []

        # Lista błędów, które wystąpiły podczas monitorowania.
        self.as_bledy = []

        # Event umożliwiający zatrzymanie pętli monitorującej.
        self._as_stop_event = threading.Event()

        # Referencja do wątku monitorującego.
        self._as_thread = None

        # Czas rozpoczęcia monitorowania.
        self._as_start_time = None

        # Wyszukanie programu nvidia-smi w zmiennej PATH.
        self.as_nvidia_smi_path = shutil.which(
            "nvidia-smi"
        )

    #--------------
    #Sprawdza, czy istnieje nvidia-smi i czy może pobrać próbkę GPU
    #--------------
    def as_walidacja(self):
        """ Sprawdza, czy program nvidia-smi jest dostępny i czy możliwe jest pobranie jednej próbki GPU."""

        if self.as_nvidia_smi_path is None:
            raise FileNotFoundError("Nie znaleziono nvidia-smi.")

        # Testowy odczyt wykonywany przed benchmarkiem.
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
        """Jeśli wartość jest niedostępna albo niepoprawna, funkcja zwraca None. """

        # Usunięcie spacji z początku i końca napisu.
        as_cleaned_value = as_value.strip()

        # nvidia-smi może zwracać tekst zamiast liczby,
        # jeśli dany parametr nie jest obsługiwany.
        if as_cleaned_value in ("N/A", "[N/A]", "Not Supported", "",):
            return None

        # Zamiana przecinka dziesiętnego na kropkę.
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
        """ Zwraca słownik zawierający nazwę GPU, moc, temperaturę, wykorzystanie i pamięć VRAM. """

        # Polecenie przekazane do programu nvidia-smi.
        as_command = [
            self.as_nvidia_smi_path,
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
            # Uruchomienie nvidia-smi i pobranie wyniku.
            as_wynik = subprocess.run(
                as_command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
            )

            # Kod inny niż 0 oznacza błąd programu.
            if as_wynik.returncode != 0:
                as_kod_bledu = (as_wynik.stderr.strip())

                if as_kod_bledu:
                    self.as_bledy.append(as_kod_bledu)

                return None

            # Pobranie pierwszego wiersza odpowiedzi.
            as_linie_wyjscia = (
                as_wynik.stdout
                .strip()
                .splitlines()
            )

            # Zabezpieczenie przed pustą odpowiedzią.
            if not as_linie_wyjscia:
                self.as_bledy.append("Program nvidia-smi zwrócił pustą odpowiedź.")
                return None

            as_linia_wyjscia = (as_linie_wyjscia[0])

            # Podział wyniku CSV na osobne wartości.
            as_wartosci = [as_wartosc.strip() for as_wartosc in as_linia_wyjscia.split(",")]

            # Oczekujemy dokładnie pięciu parametrów.
            if len(as_wartosci) != 5:
                self.as_bledy.append("Nieprawidłowa liczba wartości: "f"{as_linia_wyjscia}")
                return None

            # Zwrócenie jednej próbki jako słownika.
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
        #
        #Każda próbka otrzymuje:
        #- czas względny od uruchomienia monitoringu,
        #- bezwzględny znacznik czasu UNIX.

        while not self._as_stop_event.is_set():

            as_poczatek_cyklu = time.perf_counter()

            as_unix_przed_odczytem = time.time()

            as_dane_gpu = self._as_read_gpu_data()

            # Czas względny do mierzenia przebiegu pomiaru.
            as_czas_po_odczycie = time.perf_counter()

            # Czas UNIX pozwalający porównać próbkę ze znacznikami utworzonymi przez Blender.
            as_unix_po_odczycie = time.time()


            if as_dane_gpu is not None:
                as_czas_probkowania = (
                    as_poczatek_cyklu + as_czas_po_odczycie) / 2

                as_znacznik_czasu_unix_s = (
                    as_unix_przed_odczytem + as_unix_po_odczycie) / 2

                as_czas_trwania = as_czas_probkowania - self._as_start_time

                as_dane_gpu["as_czas_s"] = as_czas_trwania
                as_dane_gpu["as_znacznik_czasu_unix_s"] = as_znacznik_czasu_unix_s

                self.as_probki.append(as_dane_gpu)

                if self.as_callback_probka is not None:
                    try:
                        self.as_callback_probka(as_dane_gpu.copy())

                    except Exception as as_blad:
                        self.as_bledy.append(
                            f"Wyjątek w callbacku próbki: {as_blad}"
                        )

            as_czas_cyklu = time.perf_counter() - as_poczatek_cyklu

            as_pozostaly_czas = max(0.0, (
                self.as_interwal_probki - as_czas_cyklu
            ))

            self._as_stop_event.wait(as_pozostaly_czas)
    #-----------------------------------------------------------------------------------

    #-----------------
    #Monitorowania GPU
    #-----------------
    def as_start(self):
        """Rozpoczyna monitorowanie GPU."""

        # Ochrona przed uruchomieniem drugiego
        # wątku monitorującego w tym samym obiekcie.
        if (self._as_thread is not None and self._as_thread.is_alive()):
            raise RuntimeError("Monitoring GPU jest już uruchomiony.")

        # Wyczyszczenie danych z poprzedniego testu.
        self.as_probki = []
        self.as_bledy = []

        # Wyzerowanie sygnału zatrzymania.
        self._as_stop_event.clear()

        # Zapamiętanie czasu rozpoczęcia monitorowania.
        self._as_start_time = time.perf_counter()

        # Utworzenie osobnego wątku monitorującego.
        self._as_thread = threading.Thread(
            target=self._as_monitoring_loop,
            name="as_NvidiaGpuMonitor",
            daemon=True,
        )

        # Uruchomienie wątku.
        self._as_thread.start()
    #----------------------------------------------------------------------

    #-------------------
    #Zatrzymanie monitoringu i zebranie danych
    #-------------------
    def as_stop(self):
        """Zatrzymuje monitoring GPU i zwraca kopię zebranych próbek."""

        # Przekazanie do wątku sygnału zatrzymania.
        self._as_stop_event.set()

        # Oczekiwanie na zakończenie wątku.
        if self._as_thread is not None:
            self._as_thread.join(timeout=10)

        # copy() chroni listę przechowywaną w obiekcie przed przypadkową zmianą poza klasą.
        return self.as_probki.copy()
    #-------------------------------------------------------------------------------