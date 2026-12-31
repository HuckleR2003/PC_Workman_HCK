"""hck_gpt.responses.r_health_center - answers to the Health Center's questions
(2.1.0, 2026-12-23). Routing: hck_gpt/intents/health_center_rules.py.

Every answer comes from the same rules the page follows (core/health_scan.py,
core/health_fix.py, ui/pages/health_center_text.py): what a stage reads, what
a step changes, what is never done, how to undo. Nothing here changes
anything; the links open pages.
"""
from __future__ import annotations

import re

from hck_gpt.responses.common import List, ParseResult, _t

LINK = "[-> Health Report]"


def _fold(text: str) -> str:
    try:
        from hck_gpt.intents.semantic_rules import _fold as f
        return f(text or "")
    except Exception:
        return (text or "").lower()


def activity_answer(raw: str, lang: str = "pl", now: float | None = None) -> List[str]:
    """Why a program was frozen: the log's own lines, counted, for 7 days."""
    import time
    from core import activity_log as al
    from ui.components import activity_log_view as V
    from ui.components.activity_log_text import TX
    now = time.time() if now is None else now
    try:
        al.flush(1.0)
        eps = al.episodes(since=now - 30 * 86400)
    except Exception:
        eps = []
    t = _fold(raw)
    names = sorted({e["tg"] for e in eps if e["tg"]}, key=len, reverse=True)
    name = next((n for n in names if len(n) >= 3 and (_fold(n) in t or _fold(n.rsplit(".", 1)[0]) in t.split())),
                None)
    if name is None:
        return [_t(lang, "hck_GPT: W dzienniku aktywności z ostatnich 30 dni nie widzę tego programu. "
                         "Dziennik zapisuje tylko to, co funkcje PC Workmana zrobiły same.",
                   "hck_GPT: I do not see that program in the activity log of the last 30 days. "
                   "The log records only what PC Workman's features did on their own."),
                "[-> Activity log]"]
    week = [e for e in al.grouped([e for e in eps if e["tg"].lower() == name.lower()])
            if e["start"] >= now - 7 * 86400]
    mine = week or [e for e in al.grouped(eps) if e["tg"].lower() == name.lower()][:5]
    i = 0 if lang == "en" else 1
    f = mine[0]["f"]
    feature = TX.get("f_" + f, (f, f))[i]
    word = TX.get("a_" + mine[0]["a"], (mine[0]["a"], mine[0]["a"]))[i]
    whys = sorted({V.why_word(e["why"]) for e in mine if e["why"]} - {""})
    span = "7 dni" if week else "30 dni"
    out = [_t(lang, f"hck_GPT: {feature}: {name}, {word}, {len(mine)} razy w ostatnich {span}. "
                    f"Zapisany powód: {', '.join(whys) or 'brak'}.",
              f"hck_GPT: {feature}: {name}, {word}, {len(mine)} times in the last {span.replace('dni', 'days')}. "
              f"The reason written down: {', '.join(whys) or 'none'}.")]
    quick = [e for e in mine if V.is_quick(e)]
    crit = next((e["crit"] for e in mine if e["crit"]), "")
    if crit:
        kind = TX["kind_" + crit][i]
        out.append(_t(lang, f"To program typu: {kind}. Takiego nie powinno się wstrzymywać. Prawy klik na jego linii: "
                            f"Nigdy nie ruszaj {name}. A w eksporcie zobaczymy go i dopiszemy do listy chronionej.",
                      f"It is a {kind} program: it should not be paused at all. Right-click its line: Never touch {name}. "
                      f"The export tells us, so it goes on the protected list."))
    elif quick:
        out.append(_t(lang, f"{len(quick)} raz(y) odmrożony w ciągu 2 minut: to znak, że był potrzebny. "
                            f"Prawy klik: Nigdy nie ruszaj {name}, a Process Guard i App Hibernation zostawią go w spokoju.",
                      f"{len(quick)} time(s) woken within 2 minutes: a sign it was needed. "
                      f"Right-click: Never touch {name}, and Process Guard and App Hibernation leave it alone."))
    elif f in V.PROCESS_FEATURES:
        out.append(_t(lang, f"Za każdym razem wrócił, gdy był potrzebny. Jeśli przeszkadza, prawy klik na jego linii: "
                            f"Nigdy nie ruszaj {name}.",
                      f"It came back each time it was needed. If it bothers you, right-click its line: "
                      f"Never touch {name}."))
    out.append("[-> Activity log]")
    return out


def find_item(raw: str):
    """("stage" | "step", id) named in the question, or None. The longest
    name that appears wins ("Temporary files, Windows caches" over "Temporary")."""
    try:
        from ui.pages.health_center_text import TX, EXPLAIN
    except Exception:
        return None
    t = _fold(raw)
    best = None
    for key, pair in TX.items():
        if key.startswith("s_"):
            kind, iid = "stage", key[2:]
        elif key.startswith("st_") and not key.endswith("_d"):
            kind, iid = "step", key[3:]
        else:
            continue
        for name in pair:
            # "Switch off {n} heavy startup programs": the number is any word
            stem = _fold(re.sub(r"\{\w+\}", "zzq", name)).strip()
            rx = re.escape(stem).replace("zzq", r"\S+")
            if len(stem) >= 6 and re.search(rx, t) and (best is None or len(stem) > best[0]):
                best = (len(stem), kind, iid)
    if best is None:
        return None
    kind, iid = best[1], best[2]
    if kind == "step" and iid == "wu_leftovers":
        iid = "wu_leftovers_fix"
    if iid not in EXPLAIN and kind == "step" and iid.startswith("look"):
        return None
    return kind, iid


class HealthCenterResponses:

    def _resp_hc_explain(self, r: ParseResult, lang: str = "pl") -> List[str]:
        hit = find_item(getattr(r, "raw_text", "") or "")
        if not hit:
            return self._resp_hc_full_scan(r, lang)
        kind, iid = hit
        from ui.pages.health_center_text import EXPLAIN, TX
        e = EXPLAIN.get(iid)
        if not e:
            return self._resp_hc_full_scan(r, lang)
        i = 0 if lang == "en" else 1
        name = (TX.get("s_" + iid) or TX.get("st_" + iid.replace("_fix", "")) or (iid, iid))[i]
        name = re.sub(r"\{\w+\}\s*", "", name).strip()
        what, src, why, never = (x[i] for x in e)
        head = _t(lang, "Sprawdza" if kind == "stage" else "Zmienia", "It checks" if kind == "stage" else "It changes")
        out = [f"hck_GPT: {name}.",
               f"{head}: {what}",
               _t(lang, f"Skąd: {src}", f"Where from: {src}"),
               _t(lang, f"Po co: {why}", f"Why: {why}"),
               _t(lang, f"Czego nigdy nie robi: {never}", f"What it never does: {never}")]
        if kind == "stage":
            out.append(_t(lang, "Skan tylko czyta: nic się nie zmienia, dopóki nie potwierdzisz kroku.",
                          "The scan only reads: nothing changes until you confirm a step."))
        else:
            out.append(_t(lang, "Nic się nie dzieje przed „Sprawdź i potwierdź”, a zmiany systemowe cofniesz w Zmianach jednym kliknięciem.",
                          "Nothing happens before \"Review and confirm\", and system changes are undone in Changes with one click."))
        out.append(LINK)
        return out

    def _resp_hc_full_scan(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core import health_scan as hs
            n_rec, n_all = len(hs.preset("recommended")), len(hs.STAGES)
        except Exception:
            n_rec, n_all = 12, 16
        return [
            _t(lang, f"hck_GPT: Pełny skan w Centrum zdrowia tylko czyta. Zalecany zestaw to {n_rec} z {n_all} etapów:",
               f"hck_GPT: The Health Center's full scan only reads. The recommended set is {n_rec} of {n_all} stages:"),
            _t(lang, "· SPRAWDŹ: stabilność (dziennik Windows), dyski, temperatury wobec normy tego PC, pamięć, bezpieczeństwo i Windows Update, sterowniki, autostart, programy.",
               "· CHECK: stability (the Windows log), drives, temperatures against this PC's normal, memory, security and Windows Update, drivers, startup, programs."),
            _t(lang, "· SPRZĄTNIJ: pliki tymczasowe, pamięć przeglądarek i aplikacji, Kosz i duże stare pobrane (tylko pokazuje).",
               "· CLEAN: temporary files, browser and app caches, the Recycle Bin and big old downloads (only shown)."),
            _t(lang, "· DODATKOWE (domyślnie wyłączone): pozostałości Windows Update, aktualizacje programów przez winget i najnowszy sterownik grafiki; dwa ostatnie tylko z Twoją zgodą na sieć.",
               "· EXTRA (off by default): Windows Update leftovers, program updates through winget and the newest graphics driver; the last two only with your consent to go online."),
            _t(lang, "Potem pokazuje, co zrobić. Za Ciebie zaznacza tylko pliki, które odbudują się same; zmian systemowych nigdy. Nic się nie dzieje przed „Sprawdź i potwierdź”.",
               "Then it shows what to do. It ticks for you only files that rebuild themselves, never system changes. Nothing happens before \"Review and confirm\"."),
            LINK,
        ]

    def _resp_hc_temp_safe(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, "hck_GPT: Tak, w takim zakresie, w jakim robi to PC Workman. Usuwam tylko pliki starsze niż doba, których nic nie używa, i tylko ze znanych folderów Windows i aplikacji.",
               "hck_GPT: Yes, the way PC Workman does it. Only files older than a day that nothing uses, and only from known Windows and app folders."),
            _t(lang, "Każdy plik sprawdzam jeszcze raz tuż przed usunięciem. Nie wchodzę w linki do innych folderów i nie ruszam otwartych przeglądarek ani programów.",
               "Each file is checked again right before it goes. Links to other folders are never followed, and open browsers and programs are left alone."),
            _t(lang, "Pliki tymczasowe usuwam na stałe, bo Kosz niczego by nie zwolnił. To jest uczciwe: Windows i aplikacje same zrobią je od nowa, gdy będą potrzebne.",
               "Temporary files are deleted for good, because the Recycle Bin would free nothing. That is fair: Windows and the apps make them again when they need them."),
            _t(lang, "Pamięć shaderów gier jest osobno i domyślnie odznaczona: po jej usunięciu pierwsze uruchomienie każdej gry raz przytnie.",
               "Game shader caches are separate and unticked by default: after deleting them each game's first start stutters once."),
            LINK,
        ]

    def _resp_hc_never(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, "hck_GPT: Bo na dzisiejszym Windows to nic nie daje, a może zaszkodzić.",
               "hck_GPT: Because on today's Windows it gives nothing and can do harm."),
            _t(lang, "Nigdy nie czyszczę rejestru, nie usuwam ciasteczek, haseł, historii ani skrótów, starych punktów przywracania, paczek sterowników ani Prefetch, nie odchudzam Windows (/ResetBase) i nie stroję sieci.",
               "I never clean the registry, never delete cookies, passwords, history or shortcuts, old restore points, driver packages or Prefetch, never shrink Windows (/ResetBase) and never tune the network."),
            _t(lang, "Zysku z tych rzeczy nie da się zmierzyć, a gdy coś pójdzie źle, psują programy, wylogowują Cię wszędzie albo zabierają drogę powrotu.",
               "The gain cannot be measured, and when they go wrong they break programs, sign you out everywhere or take away your way back."),
            LINK,
        ]

    def _resp_hc_no_driver_download(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, "hck_GPT: Bo bezpieczny sterownik przychodzi od producenta albo z Windows Update, a nie z obcego serwera.",
               "hck_GPT: Because a safe driver comes from its maker or Windows Update, not from someone else's server."),
            _t(lang, "Skan sprawdza wiek sterowników z tego, co Windows już ma, bez sieci. Sterowniki Microsoftu mają celowo datę z 2006 roku i nie liczę ich jako starych.",
               "The scan checks driver age from what Windows already has, offline. Microsoft's own drivers carry a 2006 date on purpose and are not counted as old."),
            _t(lang, "Jeśli pozwolisz na sieć, mogę zapytać NVIDIA, czy jest nowszy sterownik grafiki. Zainstalujesz go w NVIDIA App albo AMD Adrenalin.",
               "If you allow the network, I can ask NVIDIA whether a newer graphics driver exists. You install it with NVIDIA App or AMD Adrenalin."),
            "[-> Driver Center]",
        ]

    def _resp_hc_restart_waiting(self, r: ParseResult, lang: str = "pl") -> List[str]:
        waiting = None
        try:
            from core.windows_state import restart_waiting
            waiting = restart_waiting()
        except Exception:
            pass
        now = ""
        if waiting is True:
            now = _t(lang, " Na tym komputerze restart właśnie czeka.", " On this PC a restart is waiting right now.")
        elif waiting is False:
            now = _t(lang, " Na tym komputerze teraz żaden restart nie czeka.", " On this PC no restart is waiting right now.")
        return [
            _t(lang, "hck_GPT: Windows podmienia część plików dopiero przy ponownym uruchomieniu, bo działający system ich używa." + now,
               "hck_GPT: Windows swaps some files only at a restart, because the running system is using them." + now),
            _t(lang, "Dopóki restart czeka, aktualizacja nie jest skończona, a następne mogą się wstrzymać. Najlepiej uruchomić ponownie, gdy skończysz pracę.",
               "While it waits, the update is not finished and the next ones can hold back. Best to restart when you are done working."),
        ]

    def _resp_hc_whea(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, "hck_GPT: WHEA to zapis Windows o błędzie sprzętu (Windows Hardware Error Architecture): procesor, pamięć, kontroler PCIe albo zasilanie zgłosiły coś, czego nie powinno być.",
               "hck_GPT: WHEA is Windows' record of a hardware error (Windows Hardware Error Architecture): the processor, memory, a PCIe controller or power reported something that should not happen."),
            _t(lang, "Najczęstsze przyczyny: niestabilne podkręcenie lub XMP, za niskie napięcie, przegrzewanie, słaby zasilacz, rzadziej psujący się podzespół.",
               "Most common causes: an unstable overclock or XMP, too low a voltage, overheating, a weak power supply, less often a failing part."),
            _t(lang, "Dlatego jeden taki błąd ustawia część Stabilność na 30. Jeśli wiesz, skąd był (test, cofnięte podkręcenie), oznacz go jako znany: część liczy się wtedy jako 90.",
               "That is why one such error sets the Stability part to 30. If you know where it came from (a test, an overclock you undid), mark it as known: the part then counts as 90."),
            LINK,
        ]

    def _resp_activity_why(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Read from the activity log (core/activity_log.py), on this PC only."""
        return activity_answer(r.raw_text or "", lang)

    def _resp_hc_auto_cleanup(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """core/auto_cleanup.py: what it touches, when it waits, its switch now."""
        out = [
            _t(lang, "hck_GPT: Automatyczne czyszczenie raz w tygodniu sprząta tylko pliki, które odbudują się same: Twoje pliki tymczasowe, miniatury i pamięć podręczną przeglądarek i aplikacji (Discord, Steam, Spotify, Epic, Battle.net).",
               "hck_GPT: Automatic cleanup, once a week, cleans only files that rebuild themselves: your temporary files, thumbnails and the browser and app caches (Discord, Steam, Spotify, Epic, Battle.net)."),
            _t(lang, "Nigdy: shaderów, raportów awarii, Kosza, Pobranych, Twoich plików ani niczego, co wymaga administratora. Z przeglądarek tylko strony z pamięci, nigdy hasła, historia ani ciasteczka.",
               "Never: shaders, crash reports, the Recycle Bin, Downloads, your files or anything that needs administrator rights. From browsers only the page cache, never passwords, history or cookies."),
            _t(lang, "Czeka, gdy laptop jest na baterii albo działa gra, i pomija otwarte programy. Każde czyszczenie to linia w dzienniku aktywności.",
               "It waits on battery and while a game runs, and skips open programs. Each run is a line in the activity log."),
        ]
        try:
            from core import auto_cleanup as ac
            s = ac.settings()
            if s["on"]:
                out.append(_t(lang, "Teraz: włączone. Wyłączysz je w Centrum zdrowia → Sprzątanie.",
                              "Now: on. Switch it off in Health Center → Cleanup."))
            else:
                out.append(_t(lang, "Teraz: wyłączone (tak jest domyślnie). Włączysz je w Centrum zdrowia → Sprzątanie.",
                              "Now: off (the default). Switch it on in Health Center → Cleanup."))
        except Exception:
            pass
        out.append(LINK)
        return out

    def _resp_activity_log_what(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, "hck_GPT: Dziennik aktywności pokazuje, co funkcje PC Workmana zrobiły same: które programy zamroziły Process Guard i hibernacja i kiedy je obudziły, co wyłączył TURBO, co sprzątnęło automatyczne czyszczenie i co zmieniłeś w Centrum zdrowia.",
               "hck_GPT: The activity log shows what PC Workman's features did on their own: which programs Process Guard and App Hibernation froze and when they woke them, what TURBO switched off, what automatic cleanup cleaned and what you changed in the Health Center."),
            _t(lang, "Jedna linia na zdarzenie, od zamrożenia do obudzenia, z powodem opisanym słowami. Prawy klawisz na linii: zapytaj mnie albo „Nigdy nie ruszaj” dla programu.",
               "One line per event, from freeze to wake, with the reason in words. Right-click a line: ask me, or \"Never touch\" for that program."),
            _t(lang, "Zostaje tylko na tym komputerze przez 90 dni. Eksport nie zawiera nazwy komputera, użytkownika ani ścieżek.",
               "It stays on this PC only, for 90 days. The export has no computer name, user name or paths."),
            "[-> Activity log]",
        ]

    def _resp_hc_startup_safe(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, "hck_GPT: Tak. Wyłączenie z autostartu działa tak jak w Menedżerze zadań: program zostaje zainstalowany i otworzysz go normalnie, tylko nie startuje sam z Windows.",
               "hck_GPT: Yes. Switching it off works the way Task Manager does it: the program stays installed and opens as usual, it just does not start with Windows."),
            _t(lang, "Nie ruszam usług Windows, sterowników ani programów zabezpieczających. Każde wyłączenie jest w Zmianach i cofniesz je jednym kliknięciem.",
               "Windows services, drivers and security programs are never touched. Every switch-off is in Changes and undone with one click."),
            "[-> Startup Manager]",
        ]
