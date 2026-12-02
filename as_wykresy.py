"""
Moduł tworzenia wykresów benchmarku.

Odpowiada za tworzenie wykresow porownawczych fazy rendeorwania i zapis jako pliki .png w katalogu sesji.
"""


from pathlib import Path
import matplotlib

# Backend Agg pozwala towrzyć i zapisywać wykresy bez potrzeby otworzenia osobnego okna graficznego Matplotlib. 
# Wykresy powstają automatycznie podczas działania aplikacji.
matplotlib.use("Agg")

# Import musi nastąpić po wybraniu backendu
import matplotlib.pyplot as plt

#--------
#Zwraca czasy oraz inne wartości potrzebne do utworzenia wykresu
#--------
def as_get_dane_wykresu(as_probki, as_nazwa_pola):
    """
    Wybierane są próbki czasu pomiaru i wartości wskazanych parametrów.
    Dodatkowo sprawdzane są wartości bez parametru i pomijane, ponieważ nie powinny być przekazywane bezposrednio do wykresu.
    """
    
    as_prawidlowe_probki = [
        as_probka 
        for as_probka in as_probki 
        if as_probka.get("as_czas_s") is not None 
        and as_probka.get(as_nazwa_pola) is not None
    ]

    # Czas as_czas_s jest liczony od rozpoczecia monitorowania GPU
    as_czasy = [
        as_probka["as_czas_s"]
        for as_probka in as_prawidlowe_probki
    ]

    as_wartosci = [
        as_probka[as_nazwa_pola]
        for as_probka in as_prawidlowe_probki
    ]

    return as_czasy, as_wartosci
#-----------------------------------------------------------------------------

#-----------
#Tworzy pojedynczy wykres liniowy
#-----------
def as_utworz_wykres_liniowy(
        as_probki,
        as_nazwa_pola,
        as_tytul,
        as_nazwa_osi_y,
        as_sciezka_wykresu,
        as_kolor
):
    """
    Tworznie i zapisywanie pojedycznego wykresu liniowego telemetrii.
    Funckja zwraca False w przypadku, gdy nie ma wystarczająco danych do utworzenia wykresu.
    """
    as_czasy, as_wartosci = as_get_dane_wykresu(
        as_probki, as_nazwa_pola
    )

    # Brak danych nie zatrzymuje całego benchmarku, wyłącznie pomija dany wykres.
    if not as_czasy or not as_wartosci:
        print(f"Nie utworzono wykresu '{as_tytul}': brak danych")
        return False

    # Każdy wykres otrzymuje osobną figurę, aby dane z innych wykresów nie nadpisały poprzednich
    plt.figure(figsize=(10, 6))

    plt.plot(
        as_czasy,
        as_wartosci,
        color = as_kolor,
        linewidth=1.5 
    )

    plt.title(as_tytul)

    # Czas jest liczony od rozpoczęcia monitorowania całego procesu, a nie od zdarzenia render_init programu Blender
    plt.xlabel("Czas od rozpoczęcia testu [s]")
    plt.ylabel(as_nazwa_osi_y)

    plt.grid(
        visible=True,
        alpha=0.3
    )

    # Automatyczne dopasowanie marginesów
    plt.tight_layout()

    plt.savefig(
        as_sciezka_wykresu,
        dpi=150,
    )

    # Zamkniecie figury zwalnia pamiec. Co ma znaczenie przy duzej liczbie powtorzen.
    plt.close()

    return True
#-----------------------------------------------

#--------
#Odpowiada za tworzenie wykresów dla jednego powtórzenia renderu
#--------
def as_utworz_wykresy_powtorzen(
        as_probki,
        as_numer_testu,
        as_katalog_sesji
):
    """
    Tworzone są trzy wykresy telemetrii całego procesu Blender: mocy, temperatury i wykorzystania GPU.

    Każda nazwa pliku z wykresem zawiera numer pomiaru, dzięki czemu może powstać wiele wykresów bez nadpisywania poprzednich.
    """
    # Konwersja, która zapewnia obsługę obiektu Path, jak i ścieżki w formie tekstu.
    as_katalog_sesji = Path(as_katalog_sesji)

    as_katalog_moc = (
        as_katalog_sesji / f"powtorzenie_{as_numer_testu:02d}_moc.png"
    )

    as_katalog_temperatura = (
        as_katalog_sesji / f"powtorzenie_{as_numer_testu:02d}_temperatura.png"
    )

    as_katalog_zuzycie = (
        as_katalog_sesji / f"powtorzenie_{as_numer_testu:02d}_wykorzystanie.png"
    )

    as_wykres_moc = as_utworz_wykres_liniowy(
        as_probki=as_probki,
        as_nazwa_pola="as_moc_w",
        as_tytul=f"Moc GPU podczas pomiaru nr. {as_numer_testu}",
        as_nazwa_osi_y="Moc GPU [W]",
        as_sciezka_wykresu=as_katalog_moc,
        as_kolor="tab:blue"
    )

    as_wykres_temperatura = as_utworz_wykres_liniowy(
        as_probki=as_probki,
        as_nazwa_pola="as_temperatura_c",
        as_tytul=f"Temperatura GPU podczas pomiaru nr. {as_numer_testu}",
        as_nazwa_osi_y="Temperatura GPU [°C]",
        as_sciezka_wykresu=as_katalog_temperatura,
        as_kolor="tab:red"
    )

    as_wykres_zuzycie = as_utworz_wykres_liniowy(
        as_probki=as_probki,
        as_nazwa_pola="as_wykorzystanie_gpu_procent",
        as_tytul=f"Wykorzystanie GPU podczas pomiaru nr. {as_numer_testu}",
        as_nazwa_osi_y="Wykorzystanie GPU [%]",
        as_sciezka_wykresu=as_katalog_zuzycie,
        as_kolor="tab:green"
    )

    if as_wykres_moc:
        print(f"Utworzono wykres:\n{as_katalog_moc}")

    if as_wykres_temperatura:
        print(f"Utworzono wykres:\n{as_katalog_temperatura}")

    if as_wykres_zuzycie:
        print(f"Utworzono wykres:\n{as_katalog_zuzycie}")
#----------------------------------------------------------------------------------

#-------
#Wykres porownujacy wszyskie powtorzenia
#-------
def as_utworz_wykres_porownania(
        as_wyniki,
        as_katalog_sesji
):
    """
    Porównywanie czasu całego procesu Blender i energii pobranej przez GPU dla wszystkich prawidłowo ukończonych pomiarów.

    Każdy słupek odpowiada jednemu powtórzeniu benchmarku.
    """
    if not as_wyniki:
        return

    as_numery_testow = [
        as_wynik["as_numer_testu"]
        for as_wynik in as_wyniki
    ]

    as_czasy_renderowania = [
        as_wynik["as_czas_renderowania_s"]
        for as_wynik in as_wyniki
    ]

    # W przypadku braku energii jej wartość jest przedstawiana, jako 0.
    # Umożliwia to zachować zgodność liczby słupków z liczbą pomiarów. 
    as_wartosci_energii = [
        (
            as_wynik.get("as_energia_wh") if as_wynik.get("as_energia_wh") is not None
            else 0
        )
        for as_wynik in as_wyniki
    ]

    as_katalog_sesji = Path(as_katalog_sesji)

    as_wykres_czasu_path = (
        as_katalog_sesji / "porownanie_czasu_renderowania.png"
    )

    plt.figure(figsize=(9, 6))

    plt.bar(
        as_numery_testow,
        as_czasy_renderowania,
        color="tab:blue"
    )

    plt.title("Czas wykonywania kolejnych pomiarów")
    plt.xlabel("Numer pomiaru")
    plt.ylabel("Całkowity czas [s]")
    plt.xticks(as_numery_testow)
    plt.grid(
        axis="y",
        alpha=0.3
    )

    plt.tight_layout()
    plt.savefig(
        as_wykres_czasu_path,
        dpi=150
    )

    plt.close()

    print(f"Wykres utworzono:\n{as_wykres_czasu_path}")

    
    as_wykres_energia_path = (
        as_katalog_sesji / "porownanie_energii_calego_procesu.png"
    )

    plt.figure(figsize=(9, 6))

    plt.bar(
        as_numery_testow,
        as_wartosci_energii,
        color="tab:orange"
    )

    plt.title("Energia GPU dla kolejnych pomiarów")
    plt.xlabel("Numer pomiaru")
    plt.ylabel("Energia GPU [Wh]")
    plt.xticks(as_numery_testow)
    plt.grid(
        axis="y",
        alpha=0.3
    )

    plt.tight_layout()
    plt.savefig(
        as_wykres_energia_path,
        dpi=150
    )

    plt.close()

    print(f"Wykres utworzono:\n{as_wykres_energia_path}")
#-----------------------------------------------------------------

#-------
#Tworzenie wykresów fazy renderowania
#-------
def as_utworz_wykresy_fazy_renderowania(
        as_probki,
        as_numer_testu,
        as_katalog_sesji
):
    """
    Utworzenie wykresów telemetrii ograniczonych do właściwej fazy rendeorwania wyznaczonej przez znaczniki programu Blender.
    """

    if not as_probki:
        print("Nie utworzono próbek właściwego renderu: brak próbek.")
        return

    as_katalog_sesji = Path(as_katalog_sesji)

    as_moc_path = (
        as_katalog_sesji / f"powtorzenie_{as_numer_testu:02d}_moc_render.png"
    )

    as_temperatura_path = (
        as_katalog_sesji / f"powtorzenie_{as_numer_testu:02d}_temperatura_render.png"
    )

    as_zuzycie_path = (
         as_katalog_sesji / f"powtorzenie_{as_numer_testu:02d}_wykorzystanie_render.png"
    )

    as_wykres_moc = as_utworz_wykres_liniowy_fazy_renderowania(
        as_probki = as_probki,
        as_nazwa_pola = "as_moc_w",
        as_tytul = (
            "Moc GPU podczas właściwego renderu " f"— pomiar {as_numer_testu}"
        ),
        as_nazwa_osi_y = "Moc GPU [W]",
        as_sciezka_wykresu = as_moc_path,
        as_kolor="tab:blue"
    )

    as_wykres_temperatura = as_utworz_wykres_liniowy_fazy_renderowania(
        as_probki = as_probki,
        as_nazwa_pola = "as_temperatura_c",
        as_tytul = (
            f"Temperatura GPU podczas właściwego renderu - pomiar " f"{as_numer_testu}"
        ),
        as_nazwa_osi_y = "Temperatura GPU [°C]",
        as_sciezka_wykresu = as_temperatura_path,
        as_kolor="tab:red"
    )

    as_wykres_zuzycie = as_utworz_wykres_liniowy_fazy_renderowania(
        as_probki = as_probki,
        as_nazwa_pola = "as_wykorzystanie_gpu_procent",
        as_tytul = (
            "Wykorzystanie GPU podczas właściwego renderu - pomiar " f"{as_numer_testu}"
        ),
        as_nazwa_osi_y = "Wykorzystanie GPU [%]",
        as_sciezka_wykresu = as_zuzycie_path,
        as_kolor="tab:green"
    )

    if as_wykres_moc:
        print(
            "Utworzono wykres mocy właściwego renderu:\n"
            f"{as_moc_path}"
        )

    if as_wykres_temperatura:
        print(
            "Utworzono wykres temperatura właściwego renderu:\n"
            f"{as_temperatura_path}"
        )

    if as_wykres_zuzycie:
        print(
            "Utworzono wykres wykorzystania GPU właściwego renderu:\n"
            f"{as_zuzycie_path}"
        )
#---------------------------------------------------------------------------------

#---------
#Wykresy właściwego renderowania, czas niezależny od momentu uruchomienia procesu Blender
#---------
def as_utworz_wykres_liniowy_fazy_renderowania(
    as_probki,
    as_nazwa_pola,
    as_tytul,
    as_nazwa_osi_y,
    as_sciezka_wykresu,
    as_kolor,
):
    """
    Tworzy wykres parametru GPU dla właściwej fazy renderowania. 
    Bezwzględne znaczniki UNIX są przeliczane na czas względny liczony od pierwszej próbki tej fazy.
    Zapewnia to, że wykres rozpoczyna się w pobliżu 0, niezależnie od czasu uruchomienia programu Blender i wczytywania sceny
    """

    # Próbka musi zawierać znacznik UNIX, jak i wartość parametru, który ma zostać przedstawiony na wykresie
    as_prawidlowe_probki = [
        as_probka
        for as_probka in as_probki
        if (
            as_probka.get("as_znacznik_czasu_unix_s") is not None
            and as_probka.get(as_nazwa_pola) is not None
        )
    ]

    if not as_prawidlowe_probki:
        return False

    as_prawidlowe_probki = sorted(
        as_prawidlowe_probki,
        key=lambda as_probka: (as_probka["as_znacznik_czasu_unix_s"])
    )

    as_pierwszy_znacznik_czasu = (
        as_prawidlowe_probki[0]["as_znacznik_czasu_unix_s"]
    )

    as_czasy_renderowania = [
        (as_probka["as_znacznik_czasu_unix_s"]- as_pierwszy_znacznik_czasu)
        for as_probka in as_prawidlowe_probki
    ]

    as_wartosci = [
        as_probka[as_nazwa_pola]
        for as_probka in as_prawidlowe_probki
    ]

    # Utworzenie osobnej figury dla każdego wykresu.
    plt.figure(
        figsize=(10, 6)
    )

    plt.plot(
        as_czasy_renderowania,
        as_wartosci,
        color=as_kolor,
        linewidth=1.5,
    )

    plt.title(as_tytul)
    plt.xlabel( "Czas od rozpoczęcia właściwego renderu [s]")

    plt.ylabel( as_nazwa_osi_y)

    plt.grid(
        visible=True,
        alpha=0.3,
    )

    plt.tight_layout()

    plt.savefig(
        as_sciezka_wykresu,
        dpi=150,
    )

    plt.close()

    return True
#------------------------------------------------------------------------------------

#-------
#Utworzenie wykresów porównawczych czasu i energii właściwego renderowania między powtórzeniami
#------- 
def as_utworz_wykresy_porownawcze_fazy_renderowania(
        as_wyniki,
        as_katalog_sesji
):
    """
    Porównanie czasu i energii właściwej fazy rendeorwania pomiędzy kojelnymi powtórzeniami.
    Wyniki bez czasu właściwego renderowania lub bez oblicznej energii są pomijane.
    """
    
    as_prawidlowe_wyniki = [
        as_wynik
        for as_wynik in as_wyniki if(
            as_wynik.get("as_wlasciwy_czas_renderowania_s") is not None 
            and as_wynik.get("as_render_energia_wh") is not None
        )
    ]

    if not as_prawidlowe_wyniki:
        print("Nie utworzono porównania właściwych renderów: brak danych")
        return

    as_katalog_sesji = Path(as_katalog_sesji)

    as_numery_pomiarow = [
        as_wynik["as_numer_testu"]
        for as_wynik in as_prawidlowe_wyniki
    ]

    as_wlasciwy_czas_renderu = [
        as_wynik["as_wlasciwy_czas_renderowania_s"]
        for as_wynik in as_prawidlowe_wyniki
    ]

    as_wlasciwa_energia_renderu = [
        as_wynik["as_render_energia_wh"]
        for as_wynik in as_prawidlowe_wyniki
    ]

    #Porównanie czasu właściwego renderowania
    as_path_czasu_renderowania = (
        as_katalog_sesji / "porownanie_czasu_wlasciwego_renderowania.png"
    )

    plt.figure(
        figsize=(9, 6)
    )

    plt.title("Czas właściwego renderowania")
    plt.xlabel("Numer pomiaru")
    plt.ylabel("Czas właściwego renderowania [s]")
    plt.xticks(as_numery_pomiarow)
    plt.grid(
        axis="y",
        alpha=0.3
    )

    as_slupki_czasu = plt.bar(
        as_numery_pomiarow,
        as_wlasciwy_czas_renderu,
        color="tab:blue"
    )

    for as_slupek, as_wartosc in zip(
        as_slupki_czasu,
        as_wlasciwy_czas_renderu
    ):
        plt.text(
            as_slupek.get_x() + as_slupek.get_width() / 2,
            as_slupek.get_height(),
            f"{as_wartosc:.3f}",
            ha="center",
            va="bottom"
        )

    plt.tight_layout()
    plt.savefig(
        as_path_czasu_renderowania,
        dpi=150
    )

    plt.close()
    print(
        "Utworzono porównanie czasu właściwego renderowania:\n"
        f"{as_path_czasu_renderowania}"
    )

    #Porównanie energii właściwego rendeorwania
    as_path_energii_renderowania = (
        as_katalog_sesji /"porownanie_energii_wlasciwego_renderowania.png"
    )

    plt.figure(
        figsize=(9, 6)
    )

    plt.title("Energia GPU właściwego renderowania")
    plt.xlabel("Numer pomiaru")
    plt.ylabel("Energia GPU [Wh]")
    plt.xticks(as_numery_pomiarow)
    plt.grid(
        axis="y",
        alpha=0.3
    )

    as_slupki_energii = plt.bar(
        as_numery_pomiarow,
        as_wlasciwa_energia_renderu,
        color="tab:orange"
    )

    for as_slupek, as_wartosc in zip(
        as_slupki_energii,
        as_wlasciwa_energia_renderu
    ):
        plt.text(
            as_slupek.get_x() + as_slupek.get_width() / 2,
            as_slupek.get_height(),
            f"{as_wartosc:.4f}",
            ha="center",
            va="bottom"
        )

    plt.tight_layout()
    plt.savefig(
        as_path_energii_renderowania,
        dpi=150
    )

    plt.close()
    print(
        "Utworzono porównanie energii właściwego renderowania:\n"
        f"{as_path_energii_renderowania}"
    )