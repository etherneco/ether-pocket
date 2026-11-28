Audyt zależności EtherPocket z 28 listopada 2026
================================================

Obraz Mobian ARM64
------------------

Z archiwum ``mobian-arm64-xfce-rootfs.tar.xz`` o sumie SHA-256
``9788204e6b34ccb27f756b7630b3f189595f1d58b3825b999dfffd7d3f1f59c8``
odczytano bazę zainstalowanych pakietów. Wśród 715 pakietów skaner
``debsecan`` wskazał 95 różnych CVE z poprawką dostępną dla Trixie,
powiązanych z 42 pakietami binarnymi. Jeden CVE może dotyczyć kilku pakietów.
Przykładowo obraz zawierał APT 3.0.3, a Debian dostarcza poprawkę
CVE-2026-109518 w wersji 3.0.4.

Receptura XFCE odświeża teraz indeksy podpisanych repozytoriów i aktualizuje
również pakiety z początkowego etapu budowy. Błąd pobrania indeksu przerywa
budowę. Do powtórzenia pomiaru na dowolnym obrazie służą polecenia::

    tar -xJOf mobian-arm64-xfce-rootfs.tar.xz ./var/lib/dpkg/status > image.status
    debsecan --suite trixie --only-fixed --format summary --status image.status
    debsecan --suite trixie --format summary --status image.status

Pierwszy skan wybiera zgłoszenia z dostępną poprawką. Drugi obejmuje również
otwarte zgłoszenia. Baza podatności zmienia się z czasem. Ocena dotyczy
pakietów widocznych w bazie dpkg obrazu. Jądro dostawcy, firmware i stan
zainstalowanego telefonu wymagają odrębnej weryfikacji.

Po przebudowie archiwum miało sumę SHA-256
``f937b40ef161f151081ff3e6e98fb7fa3e576de1cd16f15616d389208e867267``.
Skan bazy 704 pakietów wyjętej z gotowego archiwum zwrócił zero zgłoszeń
z dostępną poprawką dla Trixie. W pełnym wyniku pozostały 722 różne
identyfikatory, w tym 692 CVE. Są to dopasowania na podstawie wersji
pakietów, a ich wpływ na konkretną konfigurację wymaga oceny.

Późniejszy pomiar na działającym telefonie opisuje
`rejestr 692 CVE dla GM1920 <gm1920-cve-2026-11-28.html>`_.
Każdy wpis zawiera ocenę warunków na urządzeniu oraz wersje pakietów.

Nowy obraz jest wynikiem bieżącej receptury XFCE. W porównaniu ze starym
zawiera m.in. ``qbootctl`` i ``xdg-utils``, a pomija klawiaturę
``onboard``. Skrypty instalacyjne telefonu nadal weryfikują sumę
poprzedniego obrazu. Nowe archiwum zachowano osobno. Rozruch i działanie
na sprzęcie pozostają niezweryfikowane.

Klucze SSH i dostęp lokalny
--------------------------

Archiwum testowe zawiera trzy prywatne klucze hosta SSH, wpis
``root/.ssh/authorized_keys`` oraz konfigurację automatycznego logowania
LightDM dla konta ``mobian``. Są to ustawienia obrazu inżynieryjnego dla
konkretnego telefonu. Każda kopia tego samego archiwum dziedziczy tożsamość
serwera SSH i ten sam zestaw uprawnień dostępu. Przed dystrybucją na wiele
urządzeń trzeba zapewnić osobne klucze hosta, indywidualną autoryzację
administratora i odpowiednią politykę logowania. Audyt sprawdzał nazwy
plików i konfigurację bez ujawniania materiału kluczowego.

Pakiety projektu i aktualizator
-------------------------------

Sprawdzono 233 grupy zależności zadeklarowane w głównych manifestach CPack
20 komponentów. Dla każdej grupy znaleziono kandydata ARM64, pakiet niezależny
od architektury lub odpowiednią wersję komponentu lokalnego. Symulacja APT
rozwiązała wspólną instalację 20 lokalnych pakietów na bazie statusu starego
obrazu bez usuwania pakietów.

* EtherLock wymaga teraz pakietu ``procps``, który dostarcza wywoływany przy
  starcie usługi program ``pgrep``. Zależność sprawdzono w metadanych
  zbudowanego pakietu ARM64.
* EtherUpdate sprawdza typ mapy zależności w podpisanym manifeście, stan
  konfiguracji pakietu w dpkg i minimalną wersję według reguł Debiana.
  Testy obejmują pakiet usunięty z pozostawioną konfiguracją, rozpakowany,
  wymagający reinstalacji, wersję wstępną i wersje równoważne.

Klient Windows i CI
-------------------

Plik ``etherpocket-control/requirements-build.txt`` określa wersje i sumy
SHA-256 ośmiu zależności budowy, w tym Pillow i PyInstaller. Czysta
instalacja na Windows z Pythonem 3.12 przeszła kontrolę ``pip check``.
``pip-audit --strict -r etherpocket-control/requirements-build.txt`` nie
zgłosił znanych podatności. Zbudowano klienta i wykonano osiem testów.
Akcje GitHub używane w CI przypięto do identyfikatorów commitów odpowiadających
dotychczasowym tagom.

Wdrożenie na telefonie
----------------------

Zaktualizowano 23 pakiety dystrybucji. Rejestr obejmuje wszystkie 692
identyfikatory z audytu, z osobną kolumną dla stanu po wdrożeniu i zakresu
każdego zabezpieczenia. Wersje pakietów odczytano z telefonu.

`Wyniki wdrożenia i testów GM1920 <gm1920-hardening-2026-11-28.html>`_
