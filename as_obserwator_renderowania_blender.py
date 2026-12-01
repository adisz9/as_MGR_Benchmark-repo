import json
import os
import time
from pathlib import Path

import bpy

as_ZMIENNA_SRODOWISKOWA_BENCHMARK = (
    "as_GPU_BENCHMARK_PATH"
)

#----
#Pobiera ścieżkę pliku znacnzików ze zmiennej środowiskowej
#----
def as_pobierz_sciezke_znacznikow():
    
    as_sciezka_markerow_text = os.environ.get(
        as_ZMIENNA_SRODOWISKOWA_BENCHMARK
    )

    if not as_sciezka_markerow_text:
        print(
            "GPU BENCHMARK: nie ustawiono ścieżki pliku znaczników"
        )
        return None

    return Path(as_sciezka_markerow_text)
#----------------------------------------------------------

#-----
#Odczytuje dotychczasowe znaczniki
#-----
def as_odczytaj_znaczniki():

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
            return json.load(as_plik_znacznikow)
    
    except Exception:
        return {}
#-------------------------------------------------------------

#------
#Zapisuje znaczniki czasowe do pliku JSON
#------
def as_zapisz_znaczniki(as_znaczniki):

    as_sciezka_znacznik = as_pobierz_sciezke_znacznikow()

    if as_sciezka_znacznik is None:
        return

    as_sciezka_znacznik.parent.mkdir(
        parents=True,
        exist_ok=True
    )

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

    as_temp_path.replace(as_sciezka_znacznik) 
#--------------------------------------------------------------

#-------
# Rejestrowanie początku właściwego renderowania
#-------
def as_handler_rozpoczecie_renderowania(as_scena):

    as_znaczniki = as_odczytaj_znaczniki()

    as_znaczniki["as_render_start_unix_s"] = time.time()
    as_znaczniki["as_render_ukonczone_unix_s"] = None
    as_znaczniki["as_render_anulowane_unix_s"] = None
    as_znaczniki["as_status"] = "w trakcie"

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

    while as_handler in as_kolekcja_handler:
        as_kolekcja_handler.remove(as_handler)
#-----------------------------------------------------------

as_usun_istniejacy_handler(
    bpy.app.handlers.render_init,
    as_handler_rozpoczecie_renderowania
)

as_usun_istniejacy_handler(
    bpy.app.handlers.render_complete,
    as_handler_ukonczony_render
)

as_usun_istniejacy_handler(
    bpy.app.handlers.render_cancel,
    as_handler_anulowany_render
)

bpy.app.handlers.render_init.append(
    as_handler_rozpoczecie_renderowania
)

bpy.app.handlers.render_complete.append(
    as_handler_ukonczony_render
)

bpy.app.handlers.render_cancel.append(
    as_handler_anulowany_render
)

as_aktualne_znaczniki = {
    "as_obserwator_zaladowany_unix_s": time.time(),
    "as_render_start_unix_s": None,
    "as_render_ukonczone_unix_s": None,
    "as_render_anulowane_unix_s": None,
    "as_status": "obserwator_zaladowany",
}

as_zapisz_znaczniki(as_aktualne_znaczniki)

print(
    "GPU BENCHMARK: obserwator renderowania został załadowany"
)