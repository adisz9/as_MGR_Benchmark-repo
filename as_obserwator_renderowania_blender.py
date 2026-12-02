"""
Rejestrowanie znaczników czasu właściwej fazy renderowania wykonywanej przez Blender.

Pobieranie ścieżki pliku znaczników ze zmiennej środowiskowej przekazanej przez główny proces aplikacji. Rejestrowanie początku,
zakończenia i anulowania renderowania za pomocą handlerów Blender API.

Zapisywanie znaczników w pliku JSON umożliwia późniejsze oddzielenie właściwej fazy renderowania od całkowitego czasu działania procesu Blender.
"""

import json
import os
import time
from pathlib import Path

import bpy

# Nazwa zmiennej środowiskowej przekazującej ścieżkę pliku znaczników.
# Zastosowanie zmiennej środowiskowej umożliwia przekazanie ścieżki z procesu benchmarku do osobnego procesu Blender.
as_ZMIENNA_SRODOWISKOWA_BENCHMARK = (
    "as_GPU_BENCHMARK_PATH"
)

#----
#Pobiera ścieżkę pliku znacnzików ze zmiennej środowiskowej
#----
def as_pobierz_sciezke_znacznikow():
    """
    Pobieranie ścieżki pliku wymiany danych między procesem benchmarku a procesem Blender.
    Zwracane jest none w przypadku braku zmiennej środowiskowej.
    """
    
    as_sciezka_markerow_text = os.environ.get(
        as_ZMIENNA_SRODOWISKOWA_BENCHMARK
    )

    if not as_sciezka_markerow_text:
        print(
            "GPU BENCHMARK: nie ustawiono ścieżki pliku znaczników"
        )
        return None

    # Utworznie obiektu Path uproszczającego dalsze operacje związane z odczytem i zapisem pliku.
    return Path(as_sciezka_markerow_text)
#----------------------------------------------------------

#-----
#Odczytuje dotychczasowe znaczniki
#-----
def as_odczytaj_znaczniki():
    """
    Odczytanie aktualnej zawartości pliku znaczników JSON.

    Zwrocenie pustego słownika w przypadku braku pliku lub błędu odczytu.
    """

    as_sciezka_znacznik = as_pobierz_sciezke_znacznikow()

    if as_sciezka_znacznik is None:
        return {}

    if not as_sciezka_znacznik.exists():
        return {}

    try:
        with as_sciezka_znacznik.open(
            mode="r",
            encoding="utf-8"
        ) as as_plik_znacznikow:
            as_znaczniki = json.load(as_plik_znacznikow)
    
    except (OSError, json.JSONDecodeError):
        #Uszkodzony lub niekompletny plik nie zatrzymuje procesu renderowania
        return {}

    if not isinstance(as_znaczniki, dict):
        #Zabezpieczenie przed prawidłowym plikiem JSON zawierającym inną strukturę niż oczekiwany słownik.
        return {}

    return as_znaczniki
#-------------------------------------------------------------

#------
#Zapisuje znaczniki czasowe do pliku JSON
#------
def as_zapisz_znaczniki(as_znaczniki):
    """
    Zapisywanie bieżącego stanu renderowania do pliku JSON.

    
    Wykorzystanie pliku tymczasowego ogranicza ryzyko odczytania częściowo zapisanego pliku przez główny proces benchmarku.
    """

    as_sciezka_znacznik = as_pobierz_sciezke_znacznikow()

    if as_sciezka_znacznik is None:
        return

    # Utworzenie katalogu nadrzędnego w przyupadku jego braku.
    as_sciezka_znacznik.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Zapisanie danych najpierw do pliku tymczasowego
    as_temp_path = as_sciezka_znacznik.with_suffix(
        ".tmp"
    )

    with as_temp_path.open(
        mode="w",
        encoding="utf-8"
    )as as_plik_znacznikow:
        json.dump(
            as_znaczniki,
            as_plik_znacznikow,
            ensure_ascii=False,
            indent=4
        )

    # Zastąpienie pliku docelowego dopiero po zakończeniu pełnego zapisu danych
    as_temp_path.replace(as_sciezka_znacznik) 
#--------------------------------------------------------------

#-------
# Rejestrowanie początku właściwego renderowania
#-------
def as_handler_rozpoczecie_renderowania(as_scena):
    """
    Rejestrowanie zdarzenia render_init zgłaszanego przez Blender.
    """

    as_znaczniki = as_odczytaj_znaczniki()

    # Zapisanie początku nowego renderowania oraz wyzerowanie znaczników zakończenia i anulowania poprzedniego renderu.
    as_znaczniki["as_render_start_unix_s"] = time.time()
    as_znaczniki["as_render_ukonczone_unix_s"] = None
    as_znaczniki["as_render_anulowane_unix_s"] = None
    as_znaczniki["as_status"] = "w trakcie"

    # Zapisanie numeru klatki i silnika renderujacego w celu indentyfikacji mierzonego renderu.
    as_znaczniki["as_klatka"] = int(
        as_scena.frame_current
    )

    as_znaczniki["as_render_engine"] = str(
        as_scena.render.engine
    )

    as_zapisz_znaczniki(as_znaczniki)

    print(
        "GPU BENCHMARK: rozpoczęto właściwy render"
    )
#------------------------------------------------------------------

#--------
#Rejestruje prawidłowe zakończenie renderowania
#--------
def as_handler_ukonczony_render(as_scena):
    """
    Rejestorwanie zdarzenia render_complete zgłaszanego przez Blender.
    Zapisanie końcowego znacnzika czasu umożliwia obliczenie czasu właściwej fazy rendeorwnaia 
    jako różnicy między zakończeniem a rozpoczęciem renderu
    """
    as_znaczniki = as_odczytaj_znaczniki()

    as_znaczniki["as_render_ukonczone_unix_s"] = time.time()
    as_znaczniki["as_status"] = "ukonczony"

    as_zapisz_znaczniki(as_znaczniki)

    print(
        "GPU BENCHMARK: zakończono właściwy render."
    )
#---------------------------------------------------

#--------
#Rejestracja anulowania renderowania
#--------
def as_handler_anulowany_render(as_scena):

    """
    Rejestrowanie zdarzenia render_cancel zgłaszanego przez Blender. 
    """
    as_znaczniki = as_odczytaj_znaczniki()

    as_znaczniki["as_render_anulowane_unix_s"] = time.time()
    as_znaczniki["as_status"] = "anulowany"

    as_zapisz_znaczniki(as_znaczniki)

    print(
        "GPU BENCHMARK: render został anulowany."
    )
#---------------------------------------------

#-------
#Usunięcie wcześniejszej rejestracji danego handlera
#-------
def as_usun_istniejacy_handler(as_kolekcja_handler, as_handler):

    # Zastosowanie pętli while umożliwia usunięcie wszystkich duplikatów.
    while as_handler in as_kolekcja_handler:
        as_kolekcja_handler.remove(as_handler)
#-----------------------------------------------------------

# Usunięcie handlera początku renderowania.
as_usun_istniejacy_handler(
    bpy.app.handlers.render_init,
    as_handler_rozpoczecie_renderowania
)

# Usunięcie handlera prawidłowego zakończenia renderowania.
as_usun_istniejacy_handler(
    bpy.app.handlers.render_complete,
    as_handler_ukonczony_render
)

# Usunięcie handlera anulowania renderowania.
as_usun_istniejacy_handler(
    bpy.app.handlers.render_cancel,
    as_handler_anulowany_render
)

# Wywołanie funkcji na początku właściwej fazy renderowania.
bpy.app.handlers.render_init.append(
    as_handler_rozpoczecie_renderowania
)

# Wywołanie funkcji po prawidłowym zakończeniu renderowania.
bpy.app.handlers.render_complete.append(
    as_handler_ukonczony_render
)

# Wywołanie funkcji po anulowaniu renderowania.
bpy.app.handlers.render_cancel.append(
    as_handler_anulowany_render
)

# Zapisanie czasu załdowania obserwatora umożliwia późniejsze odrózneinie uruchomienia skryptu od początku renderowania
as_aktualne_znaczniki = {
    "as_obserwator_zaladowany_unix_s": time.time(),
    "as_render_start_unix_s": None,
    "as_render_ukonczone_unix_s": None,
    "as_render_anulowane_unix_s": None,
    "as_status": "obserwator_zaladowany",
}

# Utworzenie początkowego pliku JSON przed rozpoczęciem renderowania
as_zapisz_znaczniki(as_aktualne_znaczniki)

print(
    "GPU BENCHMARK: obserwator renderowania został załadowany"
)