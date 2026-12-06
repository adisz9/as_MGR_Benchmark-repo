"""
Moduł odpowiedzalny za wyznaczanie lokalizacji zasobów aplikacji oraz danych użytwkonika
"""

import os
import sys
from pathlib import Path

#-------------
# Katalog zasobow aplikacji
#-------------
def as_pobierz_katalog_zasobow():
    """
    Wyznacznie lokalizacji zasobów aplikacji
    """
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)

    return Path(__file__).resolve().parent
#-------------------------------------------

#-------
# Katalog danuch uzytkownika
#-------
def as_pobierz_katalog_danych():
    """
    Wyznaczenie trwałego katalogu danych użytkownika
    """

    as_appdata = os.environ.get("LOCALAPPDATA")

    if as_appdata: 
        as_katalog = (Path(as_appdata) / "AS_GPU_BENCHMARK")
    else:
        as_katalog = (Path.home() / "AS_GPU_BENCHMARK")

    as_katalog.mkdir(parents=True, exist_ok=True)

    return as_katalog
#---------------------------------------------------------

#----
# Sciezka wybranego zasobu
#----
def as_pobierz_sciezke_zasobu(as_sciezka_wzgledna):
    """
    Wyznaczenie pełnej ścieżki wybranego zasobu.
    """

    return (
        as_pobierz_katalog_zasobow() / as_sciezka_wzgledna
    )
#---------------------------------------------