from pathlib import Path

import matplotlib.pyplot as plt

#--------
#Zwraca czasy oraz inne wartości potrzebne do utworzenia wykresu
#--------
def as_get_dane_wykresu(as_probki, as_nazwa_pola):
    
    as_prawidlowe_probki = [
        as_probka 
        for as_probka in as_probki 
        if as_probka.get("czas_s") is not None 
        and as_probka.get(as_nazwa_pola) is not None
    ]

    as_czasy = [
        as_probka["czas_s"]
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
    as_czasy, as_wartosci = as_get_dane_wykresu(
        as_probki, as_nazwa_pola
    )

    if not as_czasy or not as_wartosci:
        print(f"Nie utworzono wykresu '{as_tytul}': brak danych")
        return False

    plt.figure(figsize=(10, 6))

    plt.plot(
        as_czasy,
        as_wartosci,
        color = as_kolor,
        linewidth=1.5 
    )

    plt.title(as_tytul)
    plt.xlabel("Czas rozpoczęcia testu [s]")
    plt.ylabel(as_nazwa_osi_y)

    plt.grid(
        visible=True,
        alpha=0.3
    )

    plt.tight_layout()

    plt.savefig(
        as_sciezka_wykresu,
        dpi=150,
    )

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
    as_katalog_sesji = Path(as_katalog_sesji)

    as_katalog_moc = (
        as_katalog_sesji / f"run_{as_numer_testu:02d}_moc.png"
    )

    as_katalog_temperatura = (
        as_katalog_sesji / f"run_{as_numer_testu:02d}_temperatura.png"
    )

    as_katalog_zuzycie = (
        as_katalog_sesji / f"run_{as_numer_testu:02d}_wykorzystanie.png"
    )

    as_wykres_moc = as_utworz_wykres_liniowy(
        as_probki=as_probki,
        as_nazwa_pola="moc_w",
        as_tytul=f"Moc GPU podczas pomiaru nr. {as_numer_testu}",
        as_nazwa_osi_y="Moc GPU [W]",
        as_folder_wynikow=as_katalog_moc,
        as_kolor="tab:blue"
    )

    as_wykres_temperatura = as_utworz_wykres_liniowy(
        as_probki=as_probki,
        as_nazwa_pola="temperatura_c",
        as_tytul=f"Temperatura GPU podczas pomiaru nr. {as_numer_testu}",
        as_nazwa_osi_y="Temperatura GPU [°C]",
        as_folder_wynikow=as_katalog_temperatura,
        as_kolor="tab:red"
    )

    as_wykres_zuzycie = as_utworz_wykres_liniowy(
        as_probki=as_probki,
        as_nazwa_pola="wykorzystanie_gpu_procent",
        as_tytul=f"Wykorzystanie GPU podczas pomiaru nr. {as_numer_testu}",
        as_nazwa_osi_y="Wykorzystanie GPU [%]",
        as_folder_wynikow=as_katalog_zuzycie,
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
    if not as_wyniki:
        return

    as_numery_testow = [
        as_wynik["as_numer_testu"]
        for as_wynik in as_wyniki
    ]

    as_czasy_renderowania = [
        as_wynik["as_czasy_renderowania_s"]
        for as_wynik in as_wyniki
    ]

    as_wartosci_energii = [
        as_wynik.get("as_energia_wh") if as_wynik["as_energia_wh"] is not None
        else 0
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
        as_katalog_sesji / "porownanie_energi_renderow.png"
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




