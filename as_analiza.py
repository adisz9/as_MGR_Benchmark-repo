"""
Obliczenie statystyk wydajnościowych i energetycznych GPU. 

Przetwarzanie próbek telemetrii zebranych podczas renderowania.
Obliczanie:
- średniej i maksymalnej mocy, temperatury,
- sredniego wykorzystani GPU,
- energii zuzytej przez GPU,
- teoretycznej liczby renderow na godzine oraz na 1 kWh,
- teoretycznego kosztu pojedynczego renderu,
"""

import statistics


#-----------
#Zwraca dostępne wartości określonego pramateru
#-----------
def as_get_dostepne_wartosci(as_probki, as_nazwa_pola):
    """
    Pobieranie wszystkich dostepnych wartosci wskazanego pola.

    Pomijanie wartosci None umozliwa obliczenie statystyk rowniez wtedy, gdy program nvidia-smi nie zwrocil
    wszystkich parametrow
    """
    return[
        as_probka.get(as_nazwa_pola) for as_probka in as_probki 
        if as_probka.get(as_nazwa_pola) is not None
    ]
#---------------------------------------------------------

#---------
#Oblicza energię GPU w Wh metodą trapezów
#---------
def as_oblicz_energie_wh(as_probki):
    """
    Obliczanie energii zuzytej przez GPU na podstawie probek mocy.

    Metoda wykorzystana do obliczenia mocy jest metoda trapezow, ktora pozwala na przyblizenie pola pod wykresem
    mocy. Dla każdej pary sąsiednich próbek obliczana jest śrenia moc, która następnie mnożona jest przez rzeczywisty
    odstęp czasowy między próbkami.

    Energia zwracana jest w watogodzinach, albo w postaci None, jeśli liczba prawidłowych próbek jest nieprawidłowa
    """

    # Wybranie próbek zawierających jednocześnie czas pomiaru oraz pobór mocy. Obie wartości są wymagane do całkowania.
    as_prawidlowe_probki = [
        as_probka 
        for as_probka in as_probki 
        if as_probka.get("as_czas_s") is not None and as_probka.get("as_moc_w") is not None
    ]

    # Uporządkowanie prógbek chronologicznie przed obliczeniem różnic czasu między sąsiednimi pomiarami.
    if len(as_prawidlowe_probki) < 2:
        return None

    # Uporzadkowanie probek chronologicznie przed obliczeniem roznic czasu miedzy sasiednimi pomiarami
    as_prawidlowe_probki = sorted(
        as_prawidlowe_probki,
        key=lambda as_probka: as_probka["as_czas_s"],
    )

    # Energia jest poczatkowwo sumowana w watosekundach. 
    as_energia_ws = 0.0

    for as_indeks in range(len(as_prawidlowe_probki) -1):
        
        as_aktualna_probka = as_prawidlowe_probki[as_indeks]
        as_nastepna_probka = as_prawidlowe_probki[as_indeks +1]

        as_aktualny_czas = as_aktualna_probka["as_czas_s"]
        as_nastepny_czas = as_nastepna_probka["as_czas_s"]

        as_aktualna_moc = as_aktualna_probka["as_moc_w"]
        as_nastepna_moc = as_nastepna_probka["as_moc_w"]

        as_roznica_czasu = as_nastepny_czas - as_aktualny_czas

        # Pomijanie nieprawidlowych przedzialow chroni wynik przed powielanymi lub odwroconymi znacznikami czasu
        if as_roznica_czasu <= 0:
            continue

        # Metoda trapezow wykorzystuje srednia z mocy zarejestorwanej na początku i końcu przedziałów.
        as_srednia_moc_interwalu = (as_aktualna_moc + as_nastepna_moc) / 2

        # obliczenie energii w watosekundach
        as_energia_ws += (as_srednia_moc_interwalu * as_roznica_czasu)

    #Przeliczenie Ws na Wh
    as_energia_wh = as_energia_ws / 3600
    return as_energia_wh
#----------------------------------------------------------------------

#------------
#Obliczenie parametrów energetycznych jednego renderu
#------------
def as_oblicz_statystyki_gpu(as_probki, as_calkowity_czas_procesu_s):
    """
    Obliczenie zbiorczych statystyk GPU dla przekazanych próbek

    Funkcja wykorzystywana zarowno do obliczania statystyk całego procesu jak i właściwej fazy renderowania.
    """

    # Przygotowanie osobnych list wartosci umozliwia oblczenie statystyk niezaleznie dla kazdego parametru telemtrii
    as_wartosci_mocy = as_get_dostepne_wartosci(
        as_probki, "as_moc_w"
    )

    as_wartosci_temperatury = as_get_dostepne_wartosci(
        as_probki, "as_temperatura_c"
    )

    as_wartosci_wykorzystania = as_get_dostepne_wartosci(
        as_probki, "as_wykorzystanie_gpu_procent"
    )

    as_wartosci_pamieci = as_get_dostepne_wartosci(
        as_probki, "as_wykorzystanie_pamieci_mb"
    )

    # Obliczenie energii z uwzględnieniem rzeczywsitych odstępów czasowych pomiędzy próbkami
    as_energia_wh = as_oblicz_energie_wh(as_probki)
    if as_energia_wh is not None:
        as_energia_kwh = as_energia_wh / 1000
    else:
        as_energia_kwh = None

    if (as_calkowity_czas_procesu_s is not None and as_calkowity_czas_procesu_s > 0):
        as_rendery_na_godzine = (3600 / as_calkowity_czas_procesu_s)
    else:
        as_rendery_na_godzine = None

    if as_energia_wh is not None and as_energia_wh > 0:
        as_rendery_na_kwh = 1000 / as_energia_wh
    else:
        as_rendery_na_kwh = None

    # Utworzenie wspólnej struktury wynikowej wykorzystwanej przez modul bencharmku, wykresy i zapis wynikow do csv.
    return {
        "as_liczba_probek": len(
            [
                as_probka
                for as_probka in as_probki
                if(
                    as_probka.get("as_czas_s") is not None and
                    as_probka.get("as_moc_w") is not None
                )
            ]
        ),

        "as_sredni_pobor_mocy_w": (
            statistics.mean(as_wartosci_mocy) 
            if as_wartosci_mocy
            else None
        ),

        "as_maksymalny_pobor_mocy_w": (
            max(as_wartosci_mocy) 
            if as_wartosci_mocy 
            else None
        ),

        "as_srednia_temperatura_c": (
            statistics.mean(as_wartosci_temperatury)
            if as_wartosci_temperatury
            else None
        ),

        "as_maksymalna_temperatura_c": (
            max(as_wartosci_temperatury)
            if as_wartosci_temperatury
            else None
        ),

        "as_srednie_zuzycie_procent": (
            statistics.mean(as_wartosci_wykorzystania)
            if as_wartosci_wykorzystania
            else None
        ),

        "as_maksymalne_wykorzystanie_vram_mb":(
            max(as_wartosci_pamieci)
            if as_wartosci_pamieci
            else None
        ),

        #Energia GPU zużyta podczas renderu
        "as_energia_wh": as_energia_wh,
        #Energia zużyta podczas renderu wyrażona w kWh
        "as_energia_kwh": as_energia_kwh,
        #Teoretyczna liczba renderów wykonanych w godzinę
        "as_rendery_na_godzine": as_rendery_na_godzine,
        #Teoretyczna liczba renderów wykonanych na 1kWh
        "as_rendery_na_kwh": as_rendery_na_kwh
    }
#------------------------------------------------------------------------------

#----------
#Oblicza koszt energii w khw pojedynczego renderu
#----------
def as_oblicz_koszt_renderu(as_energia_kwh, as_koszt_za_kwh):
    """
    Obliczanie kosztu energii na podstawie zuzycia GPU i ceny jednej kilowatogodziny
    Zwracanie wartosci None w przypadku braku danych lub podania ujemnej ceny energii.
    """

    if as_energia_kwh is None:
        return None

    if as_koszt_za_kwh is None:
        return None

    # Ujemnca cena energii jest traktowana jako nieprawidlowa wartosc wyjsciowa
    if as_koszt_za_kwh < 0:
        return None

    # Iloczyn zuzycia energii w kwh i ceny 1 kwh daje koszt energii pojedynczego renderownia. 
    return as_energia_kwh * as_koszt_za_kwh
#-------------------------------------------------------------------------------