"""The 1.9.9, 2.0.0 and 2.1.0 cards of /roadmap/ (EN, PL), from one list.

    py scripts/roadmap_v2.py      RELEASED comes from scripts/feature_v2.py
"""
import json
import os
import re

from feature_v2 import DOCS, RELEASED, STAMP

GH = "https://github.com/HuckleR2003/PC_Workman_HCK/issues/"
# (English, Polish, page or None, issue or None)
V199 = [
    ("hck_GPT talks less: about 20 messages a day, urgent ones always", "hck_GPT mówi mniej: około 20 wiadomości dziennie, pilne zawsze", None, 70),
    ("Memory Integrity: what Windows changed and what it cost in your games", "Integralność pamięci: co zmienił Windows i ile to kosztowało w grach", "/guides/windows-11-memory-integrity-fps/", 104),
    ("High RAM shown as a standing item, not a daily alarm", "Wysoki RAM jako stały element, nie codzienny alarm", "/features/learning/", 105),
    ("Settings always reachable on short windows and small laptops", "Ustawienia zawsze dostępne w niskich oknach i na małych laptopach", None, None),
    ("The page list scrolls with the mouse wheel when it does not fit", "Lista stron przewija się kółkiem, gdy się nie mieści", None, 90),
    ("Sleep is told apart from a freeze", "Uśpienie odróżnione od zawieszenia", None, None),
    ("Windows' own busy processes explained once a day", "Zajęte procesy samego Windows wyjaśniane raz dziennie", "/features/hck-gpt/", None),
]
V200 = [
    ("Why did it turn off: every sudden shutdown of 60 days with a cause and how sure it is", "Dlaczego się wyłączył: każde nagłe wyłączenie z 60 dni z przyczyną i jej pewnością", "/features/why-it-turned-off/", None),
    ("What held the game back: card, processor, VRAM, RAM, heat or a frame limit, in one sentence", "Co hamowało grę: karta, procesor, VRAM, RAM, ciepło albo limit klatek, w jednym zdaniu", "/features/game-verdict/", None),
    ("Can I run it: 778 games against your PC, also with a card you do not own yet", "Czy pójdzie ta gra: 778 gier i Twój komputer, także z kartą, której jeszcze nie masz", "/features/can-i-run-it/", None),
    ("The safety net: one button undoes everything, also after a crash, with safe mode and daily copies of your history", "Siatka bezpieczeństwa: jeden przycisk cofa wszystko, także po awarii, do tego tryb bezpieczny i codzienne kopie historii", "/features/safety-net/", None),
    # ── under "Expand"
    ("My PC: the whole computer on one screen, thirteen places in colour, each with a line that is true now", "Mój PC: cały komputer na jednym ekranie, trzynaście kolorowych miejsc, każde ze zdaniem prawdziwym teraz", "/features/my-pc/", None),
    ("Step-by-step guides: 76 steps for RAM, processor, graphics card, drive and XMP, 56 of them checked by the program", "Poradniki krok po kroku: 76 kroków dla RAM-u, procesora, karty, dysku i XMP, 56 z nich sprawdza sam program", "/features/guides/", None),
    ("Benchmark: this PC against itself, with what changed since the last run", "Benchmark: ten komputer na tle samego siebie, z tym, co się zmieniło od ostatniego razu", "/features/benchmark/", None),
    ("What changed since yesterday: drivers, startup, new programs, heat and space, in one answer", "Co się zmieniło od wczoraj: sterowniki, autostart, nowe programy, temperatury i miejsce, w jednej odpowiedzi", "/features/whats-changed/", None),
    ("What gives the most on this PC: free things first, then the ones you pay for", "Co da najwięcej na tym komputerze: najpierw za darmo, potem to, za co się płaci", "/features/upgrade-readiness/", None),
    ("hck_GPT stays on the subject: \"what about Discord?\", \"why?\", \"can I close it?\"", "hck_GPT trzyma temat: „a Discord?”, „czemu?”, „mogę go zamknąć?”", "/features/hck-gpt/", None),
    ("The chat beside any page, and eight topics with ready questions", "Czat obok dowolnej strony i osiem tematów z gotowymi pytaniami", "/features/hck-gpt/", None),
    ("A clock map from your real use, and Before and after for a change in the BIOS", "Mapa zegara z Twojej prawdziwej pracy i Przed i po dla zmiany w BIOS-ie", "/features/overclock/", None),
    ("Temperature and load on one time axis, with the room left to the limit", "Temperatura i obciążenie na jednej osi czasu, z zapasem do granicy", "/features/learning/", None),
    ("hck_GPT: 495 general answers, 42 Windows error codes, services and folders by name, small repairs in order", "hck_GPT: 495 ogólnych odpowiedzi, 42 kody błędów Windows, usługi i foldery po nazwie, drobne naprawy po kolei", "/features/hck-gpt/", 35),
    ("hck_GPT answers a program by name, a moment in the past, two questions at once and a correction", "hck_GPT odpowiada o programie z nazwy, o chwili z przeszłości, na dwa pytania naraz i po poprawce", "/features/hck-gpt/", None),
    ("hck_GPT says what woke your PC at night and how worn the battery is", "hck_GPT mówi, co obudziło komputer w nocy i jak zużyta jest bateria", "/features/hck-gpt/", None),
    ("CORE or Ollama: your choice, with CORE as the default", "CORE albo Ollama: Ty wybierasz, domyślnie CORE", "/features/hck-gpt/", None),
    ("What can I uninstall: programs untouched for three months, with their real size", "Co mogę odinstalować: programy nietknięte od trzech miesięcy, z prawdziwym rozmiarem", "/features/cleanup/", None),
    ("A report for a forum in one click, without your name or serial numbers", "Raport na forum jednym kliknięciem, bez imienia i numerów seryjnych", "/features/health-report/", None),
    ("1,834 programs described in English and Polish, up from 648, on one card everywhere", "1834 programy opisane po polsku i angielsku, było 648, na jednej karcie w całym programie", "/features/process-center/", 107),
    ("1,300 games in the library, up from 313", "1300 gier w bibliotece, było 313", "/features/games/", None),
    ("Upgrade Readiness: 345 processors, 175 graphics cards, 342 motherboards, 111 memory kits, and two parts in one question", "Gotowość do ulepszeń: 345 procesorów, 175 kart, 342 płyty główne, 111 zestawów pamięci i dwie części w jednym pytaniu", "/features/upgrade-readiness/", None),
    ("TURBO with one PLAY, measured before and after: \"No measurable change\" when nothing moved", "TURBO jednym PLAY, zmierzone przed i po: „Brak mierzalnej zmiany”, gdy nic się nie ruszyło", "/features/turbo/", None),
    ("Background apps slowed down instead of frozen, and left alone while you use them", "Programy w tle spowalniane zamiast zamrażania i zostawiane w spokoju, gdy z nich korzystasz", "/features/turbo/", None),
    ("Driver Center: Windows Update drivers with one PLAY and a restore point that is checked, your NVIDIA driver against the newest", "Centrum sterowników: sterowniki z Windows Update jednym PLAY, ze sprawdzonym punktem przywracania, i Twój sterownik NVIDIA wobec najnowszego", "/features/drivers/", None),
    ("DeepMonitor over days: min, max, average and a graph for 3 days, 7 days or a month", "DeepMonitor na dni: min, maks, średnia i wykres z 3 dni, tygodnia albo miesiąca", "/features/deepmonitor/", None),
    ("Drive health and temperature without admin rights, and what holds a clock back right now", "Zdrowie i temperatura dysków bez uprawnień administratora oraz to, co w tej chwili trzyma zegar w dół", "/features/deepmonitor/", None),
    ("In-game overlay builder: sections in your order, plus disk, Vcore, network and ping", "Kreator nakładki w grze: sekcje w Twojej kolejności, do tego dysk, Vcore, sieć i ping", "/features/overlay/", None),
    ("Fan Dashboard: one tile per fan, every number marked measured or planned", "Fan Dashboard: jeden kafelek na wentylator, każda liczba oznaczona jako zmierzona albo planowana", "/features/fan-dashboard/", 68),
    ("An old LibreHardwareMonitor with the WinRing0 driver is noticed, with four steps to the newer one", "Stary LibreHardwareMonitor ze sterownikiem WinRing0 jest zauważany, z czterema krokami do nowszego", "/features/fan-dashboard/", None),
    ("Administrator rights only when you allow them, until you close the program", "Uprawnienia administratora tylko za Twoją zgodą, do zamknięcia programu", "/features/safety-net/", None),
    ("60% less processor time in the background than 1.9.8", "60% mniej pracy procesora w tle niż w 1.9.8", "/features/pc-workman-2-0/", None),
    ("Dashboard tiles that know what is normal here: \"usually up to 64%\"", "Kafelki, które wiedzą, co jest u Ciebie normalne: „zwykle do 64%”", "/features/learning/", None),
    ("Check for updates after you say yes: one request to GitHub, nothing about your PC, never on a timer", "Sprawdzanie aktualizacji po Twojej zgodzie: jedno zapytanie do GitHuba, nic o Twoim komputerze, nigdy samo z siebie", "/guides/pc-workman-fully-offline/", 14),
    ("A welcome window once per version: where things are, hck_GPT's style, start with Windows, the snapshot switch and the language", "Okno powitania raz na wersję: gdzie co jest, styl hck_GPT, start z Windows, przełącznik migawki i język", None, None),
    ("Every page in full Polish and English, with a search box in Settings and Services", "Każda strona w całości po polsku i angielsku, z wyszukiwarką w Ustawieniach i Usługach", "/features/services-manager/", 82),
    ("The 2.0.0 look: My PC tiles with depth, TURBO as a real switch, numbers that explain themselves", "Wygląd 2.0.0: kafelki Mój PC z głębią, TURBO jak prawdziwy przełącznik, liczby, które same się tłumaczą", "/features/pc-map/", None),
    ("More than 1,900 automated tests and a build from pinned, checked libraries", "Ponad 1900 testów automatycznych i wydanie składane ze sprawdzonych bibliotek w stałych wersjach", "/guides/deep-windows-access-safely/", None),
]
V210 = [
    ("Fan control for more motherboards, after the one-fan option that is off by default", "Sterowanie wentylatorami na większej liczbie płyt, po opcji jednego wentylatora, która jest domyślnie wyłączona", None, 69),
    ("Driver Store cleanup advisor: old driver packages, shown before anything is removed", "Doradca czyszczenia magazynu sterowników: stare paczki pokazane przed usunięciem", None, 95),
    ("Tools & Utils tab on the Dashboard", "Zakładka Narzędzia na Dashboardzie", None, 77),
    ("Sticky Notes pinned to the desktop, with .txt export", "Karteczki przypięte do pulpitu, z eksportem do .txt", None, 78),
    ("A code signing certificate for the ZIP, so Windows stops warning about an unknown publisher", "Certyfikat podpisu kodu dla ZIP-a, żeby Windows przestał ostrzegać przed nieznanym wydawcą", None, None),
    ("A small helper that raises a single action instead of the whole program", "Mały pomocnik, który podnosi uprawnienia jednej czynności zamiast całego programu", "/guides/deep-windows-access-safely/", None),
    ("Unpark CPU cores and priority boost inside TURBO, reversible", "Odparkowanie rdzeni i podbicie priorytetu w TURBO, odwracalne", None, 23),
    ("The monitor stays under 5% CPU on a weak laptop too", "Monitor zostaje poniżej 5% CPU także na słabym laptopie", None, 106),
    ("hck_GPT proposes a fan curve from your own temperatures", "hck_GPT proponuje krzywą wentylatorów z Twoich temperatur", "/features/fan-dashboard/", None),
    ("Heavy-app library: security suites and launchers that slow a PC, flagged", "Biblioteka ciężkich aplikacji: pakiety i launchery, które spowalniają PC", None, None),
    ("German language, after Polish and English", "Język niemiecki, po polskim i angielskim", None, None),
    ("Screenshots and short clips of every feature on pcworkman.dev", "Zrzuty i krótkie nagrania każdej funkcji na pcworkman.dev", None, 72),
    ("More game greetings and hck_GPT easter eggs", "Więcej powitań w grach i easter eggów hck_GPT", "/features/games/", None),
    ("Health warnings for SATA SSDs and hard drives, not only NVMe", "Ostrzeżenia o zdrowiu dysków SSD SATA i HDD, nie tylko NVMe", None, None),
    ("An optional offline AI pack, downloaded only if you want it, that never invents a number", "Opcjonalna paczka AI offline, pobierana tylko na Twoje życzenie, która nigdy nie wymyśla liczb", None, None),
    ("The release ZIP built in GitHub Actions, with an attestation that ties it to the commit it came from", "ZIP wydania budowany w GitHub Actions, z atestacją wiążącą go z commitem, z którego powstał", "/guides/verify-a-windows-app-before-you-run-it/#dev", None),
    ("OpenSSF Scorecard on the repository, and the Best Practices badge past 25%", "OpenSSF Scorecard na repozytorium i odznaka Best Practices powyżej 25%", "/guides/verify-a-windows-app-before-you-run-it/#c7", None),
    ("macOS: early discussion, no promise yet", "macOS: wczesna dyskusja, bez obietnic", None, 46),
]


def li(item, pl):
    text, page, issue = item[1 if pl else 0].replace("&", "&amp;"), item[2], item[3]
    if page:
        base, _, frag = page.partition("#")
        text = f'<a href="{base}{"index_pl.html" if pl else ""}{"#" + frag if frag else ""}">{text}</a>'
        if issue:
            text += f' <a class="iss" href="{GH}{issue}" target="_blank" rel="noopener" aria-label="GitHub issue #{issue}">#{issue}</a>'
    elif issue:
        text = f'<a href="{GH}{issue}" target="_blank" rel="noopener">{text}</a> <span class="iss">#{issue}</span>'
    return f"          <li>{text}</li>"


def card(cls, vid, name, small, state, items, pl, intro=""):
    rest = items[4:]
    return (f'      <article class="rc {cls}" id="{vid}" aria-labelledby="{vid}-h">\n'
            f'        <header><h3 id="{vid}-h">{name} <small>{small}</small></h3><span class="st">{state}</span></header>\n{intro}'
            f'        <ul>\n' + "\n".join(li(i, pl) for i in items[:4]) + "\n        </ul>\n"
            f'        <details><summary>{"Rozszerz" if pl else "Expand"} <span>+{len(rest)}</span></summary><ul>\n'
            + "\n".join(li(i, pl) for i in rest) + "\n        </ul></details>\n      </article>\n")


def main():
    for pl in (False, True):
        path = os.path.join(DOCS, "roadmap", "index_pl.html" if pl else "index.html")
        with open(path, encoding="utf-8", newline="") as fh:
            raw = fh.read()
        s = raw.replace("\r\n", "\n")
        ready = ("GOTOWE" if pl else "READY") if not RELEASED else ("WYDANE" if pl else "OUT")
        soon = ("Wkrótce" if pl else "Coming soon") if not RELEASED else ("21 grudnia 2026" if pl else "21 December 2026")
        more = (f'        <p style="margin:.2rem 0 .5rem;font-size:.85rem"><a href="/features/pc-workman-2-0/{"index_pl.html" if pl else ""}">'
                f'{"Wszystkie nowości na jednej stronie" if pl else "Everything new, on one page"} &rarr;</a></p>\n')
        new = (card("done", "v1-9-9", "v1.9.9", "W środku 2.0.0" if pl else "Inside 2.0.0", ready, V199, pl)
               + card("next", "v2-0-0", "v2.0.0", soon, ready, V200, pl, more)
               + card("later", "v2-1-0", "v2.1.0", "Później" if pl else "Later", "PÓŹNIEJ" if pl else "LATER", V210, pl))
        s, n = re.subn(r'      <article class="rc \w+" id="v1-9-9".*?(?=      <article class="rc central" id="vCentral")', lambda _: new, s, flags=re.S)
        assert n == 1, path
        for ver, items in (("1.9.9", V199), ("2.0.0", V200), ("2.1.0", V210)):
            line = json.dumps(f"PC Workman {ver}: " + "; ".join(i[1 if pl else 0] for i in items), ensure_ascii=False)
            s, n = re.subn(r'("name": )"PC Workman ' + re.escape(ver) + r': (?:[^"\\]|\\.)*"', lambda m: m.group(1) + line, s)
            assert n == 1, (path, ver, n)
        if RELEASED:
            desc = ("Roadmapa PC Workmana: 2.0.0 już jest, 2.1 w planach, Central dla sal od 10 do 60 komputerów i każde wydanie od 1.0.0."
                    if pl else "The PC Workman roadmap: 2.0.0 is out, 2.1 is planned, Central for rooms of 10 to 60 PCs, and every release since 1.0.0.")
        else:
            desc = ("Roadmapa PC Workmana: 2.0.0 gotowe i już wkrótce, 2.1 w planach, Central dla sal od 10 do 60 komputerów i każde wydanie od 1.0.0."
                    if pl else "The PC Workman roadmap: 2.0.0 is ready and coming soon, 2.1 is planned, Central for rooms of 10 to 60 PCs, and every release since 1.0.0.")
        s, n = re.subn(r'((?:content|"description")(?:=|: )")(?:Roadmapa PC Workmana: |The PC Workman roadmap: )[^"]*', lambda m: m.group(1) + desc, s)
        assert n >= 3, (path, n)
        sub = ("Oznaczone stanem, nie obiecane datą. 2.0.0 jest zbudowane, razem z pracami z 1.9.9, i przechodzi długie testy na prawdziwych komputerach i maszynach wirtualnych."
               if pl else "Marked by state, not promised by date. 2.0.0 is built, with the 1.9.9 work inside, and goes through long tests on real PCs and virtual machines.")
        if RELEASED:
            sub = ("Oznaczone stanem, nie obiecane datą. 2.0.0 wyszło 21 grudnia 2026, razem z pracami z 1.9.9. Następne jest 2.1."
                   if pl else "Marked by state, not promised by date. 2.0.0 came out on 21 December 2026, with the 1.9.9 work inside. Next comes 2.1.")
        s = re.sub(r'(<section id="next".*?<p class="sub">).*?(</p>)', lambda m: m.group(1) + sub + m.group(2), s, count=1, flags=re.S)
        s = re.sub(r'("dateModified": ")[^"]+', r"\g<1>" + STAMP, s, count=1)
        assert "—" not in new
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(s.replace("\n", "\r\n") if "\r\n" in raw else s)
        print("wrote", path)


if __name__ == "__main__":
    main()
