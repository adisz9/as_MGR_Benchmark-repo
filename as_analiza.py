import statistics


#-----------
#Zwraca dostępne wartości określonego pramateru
#-----------
def as_get_dostepne_wartosci(as_probki, as_nazwa_pola):
    return[
        as_probka.get(as_nazwa_pola) for as_probka in as_probki 
        if as_probka.get(as_nazwa_pola) is not None
    ]
#---------------------------------------------------------

#---------
#Oblicza energię GPU w Wh metodą trapezów
#---------
def as_oblicz_energie_wh(as_probki):
    
    as_prawidlowe_probki = [
        as_probka 
        for as_probka in as_probki 
        if as_probka.get("as_czas_s") is not None and as_probka.get("as_moc_w") is not None
    ]

    if len(as_prawidlowe_probki) < 2:
        return None

    as_prawidlowe_probki = sorted(
        as_prawidlowe_probki,
        key=lambda as_probka: as_probka["as_czas_s"],
    )

    as_energia_ws = 0.0

    for as_indeks in range(len(as_prawidlowe_probki) -1):
        
        as_aktualna_probka = as_prawidlowe_probki[as_indeks]
        as_nastepna_probka = as_prawidlowe_probki[as_indeks +1]

        as_aktualny_czas = as_aktualna_probka["as_czas_s"]
        as_nastepny_czas = as_nastepna_probka["as_czas_s"]

        as_aktualna_moc = as_aktualna_probka["as_moc_w"]
        as_nastepna_moc = as_nastepna_probka["as_moc_w"]

        as_roznica_czasu = as_nastepny_czas - as_aktualny_czas

        if as_roznica_czasu <= 0:
            continue

        as_srednia_moc_interwal = (as_aktualna_moc + as_nastepna_moc) / 2

        as_energia_ws += (as_srednia_moc_interwal * as_roznica_czasu)

    #Przeliczenie Ws na Wh
    as_energia_wh = as_energia_ws / 3600
    return as_energia_wh
#----------------------------------------------------------------------

#------------
#Obliczenie parametrów energetycznych jednego renderu
#------------
def as_oblicz_statystyki_gpu(as_probki, as_calkowity_czas_procesu_s):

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

    if as_energia_kwh is None:
        return None

    if as_koszt_za_kwh is None:
        return None

    if as_koszt_za_kwh < 0:
        return None

    return as_energia_kwh * as_koszt_za_kwh
#-------------------------------------------------------------------------------
    

        
            

