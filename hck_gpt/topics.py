"""hck_gpt.topics - what can I ask? (2026-12-19)

The help used to be forty lines of text with examples to retype. This is the
same knowledge as a list: eight topics, each with questions people really
type. The panel shows them as buttons (ui/components/gpt_bar.py), and while
somebody is typing the closest ones come up as ready answers to pick.

Every question here is checked by tests/test_gpt_panel_2_0.py: it has to get
a real answer, in both languages.
"""
from __future__ import annotations

import unicodedata

# id, icon, accent, (pl, en), [(pl question, en question), ...]
TOPICS = [
    ("speed", "bolt", "#fbbf24", ("Wydajność", "Performance"), [
        ("Dlaczego komputer jest wolny?", "Why is my PC slow?"),
        ("Jak przyspieszyć komputer?", "How do I speed up my PC?"),
        ("Co teraz obciąża komputer?", "What is using my PC right now?"),
        ("Co zwalnia uruchamianie?", "What slows down startup?"),
        ("Co zjada mi RAM?", "What is eating my RAM?"),
        ("Które programy są niepotrzebne?", "Which programs are unnecessary?"),
        ("Co się zmieniło od wczoraj?", "What changed since yesterday?"),
        ("Czy mój komputer jest sprawny?", "Is my PC healthy?")]),
    ("games", "pad", "#a78bfa", ("Gry", "Games"), [
        ("Co ogranicza moje gry?", "What holds back my games?"),
        ("Czy odpalę Cyberpunk 2077?", "Can my PC run Cyberpunk 2077?"),
        ("Jak zwiększyć fps?", "How do I get more fps?"),
        ("Ile RAM-u używam podczas grania?", "How much RAM do I use when gaming?"),
        ("Która gra najbardziej obciąża komputer?", "Which game stresses my PC the most?"),
        ("Dlaczego gra się zacina?", "Why does my game stutter?"),
        ("Jak przygotować komputer do grania?", "How do I get my PC ready for gaming?"),
        ("Ile czasu gram, a ile pracuję?", "Gaming vs work time")]),
    ("heat", "thermo", "#fb923c", ("Temperatury", "Temperatures"), [
        ("Jakie mam temperatury?", "What are my temperatures?"),
        ("Czy procesor się przegrzewa?", "Is my CPU overheating?"),
        ("Czy karta graficzna się przegrzewa?", "Is my GPU overheating?"),
        ("Jak obniżyć temperaturę procesora?", "How do I lower my CPU temperature?"),
        ("Dlaczego wentylatory są głośne?", "Why are my fans so loud?"),
        ("Jaka temperatura procesora jest normalna?", "What CPU temperature is normal?"),
        ("Czy jest goręcej niż zwykle?", "Is my PC hotter than usual lately?"),
        ("Jak sterować wentylatorami?", "How do I control my fans?")]),
    ("disk", "disk", "#34d399", ("Dysk i porządki", "Disk and cleanup"), [
        ("Co zajmuje miejsce na dysku?", "What is taking up my disk space?"),
        ("Jak wyczyścić dysk?", "How do I clean my disk?"),
        ("Czy mój dysk jest zdrowy?", "Is my disk healthy?"),
        ("Dlaczego dysk ma 100% użycia?", "Why is my disk at 100%?"),
        ("Ile mam wolnego miejsca?", "How much free space do I have?"),
        ("Jak usunąć pliki tymczasowe?", "How do I delete temporary files?"),
        ("Których programów dawno nie otwierałem?", "Which apps have not been opened in a month?"),
        ("Jak przyspieszyć dysk?", "How do I make my disk faster?")]),
    ("windows", "grid", "#60a5fa", ("Windows i błędy", "Windows and errors"), [
        ("Dlaczego komputer sam się wyłączył?", "Why did my PC shut down by itself?"),
        ("Dlaczego mam niebieski ekran?", "Why do I get a blue screen?"),
        ("Co się działo przed ostatnim zawieszeniem?", "What was happening before the freeze?"),
        ("Jakie mam sterowniki?", "Which drivers do I have?"),
        ("Jakie usługi mogę wyłączyć?", "Which services can I turn off?"),
        ("Co uruchamia się z Windows?", "What starts with Windows?"),
        ("Jak zaktualizować Windows?", "How do I update Windows?"),
        ("Jak zrobić punkt przywracania?", "How do I create a restore point?")]),
    ("net", "globe", "#22d3ee", ("Internet", "Internet"), [
        ("Dlaczego internet jest wolny?", "Why is my internet slow?"),
        ("Co teraz zużywa internet?", "What is using my internet right now?"),
        ("Dlaczego Wi-Fi się rozłącza?", "Why does my Wi-Fi keep disconnecting?"),
        ("Jaki mam ping?", "What is my ping?"),
        ("Jak zmienić DNS?", "How do I change DNS?"),
        ("Jakie mam IP?", "What is my IP address?")]),
    ("mypc", "pc", "#f472b6", ("Mój komputer", "My PC"), [
        ("Jaki mam komputer?", "What are my PC specs?"),
        ("Jaki mam procesor?", "What CPU do I have?"),
        ("Jaką mam kartę graficzną?", "What GPU do I have?"),
        ("Ile mam RAM-u?", "How much RAM do I have?"),
        ("Jaką mam płytę główną?", "What motherboard do I have?"),
        ("Co warto wymienić w komputerze?", "What should I upgrade in my PC?"),
        ("Czy mogę dołożyć RAM?", "Can I add more RAM?"),
        ("Opowiedz ciekawostkę o moim komputerze", "Tell me a fun fact about my PC")]),
    ("safe", "shield", "#4ade80", ("Bezpieczeństwo", "Security"), [
        ("Czy mam wirusa?", "Do I have a virus?"),
        ("Sprawdź podejrzane procesy", "Check suspicious processes"),
        ("Co to jest svchost?", "What is svchost?"),
        ("Czy mam włączoną zaporę?", "Is my firewall on?"),
        ("Co zagraża mojemu komputerowi?", "What risks does my PC have?"),
        ("Jakie dane o mnie zbierasz?", "What data do you collect about me?")]),
]


def _n(lang: str) -> int:
    return 1 if lang == "en" else 0


def topics(lang: str = "pl") -> list:
    """[(id, icon, accent, title, [questions])] in the language."""
    n = _n(lang)
    return [(i, ic, ac, names[n], [q[n] for q in qs]) for i, ic, ac, names, qs in TOPICS]


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower().replace(chr(0x142), "l"))
    s = "".join(c if c.isalnum() else " " for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


# little words that match everything
_SMALL = {"czy", "jak", "co", "jaki", "jaka", "jakie", "jest", "mam", "moj", "mi", "sie", "na", "to", "ile", "the",
          "is", "my", "how", "do", "what", "why", "pc", "are", "does", "komputer", "dlaczego", "and", "which"}


def closest(text: str, lang: str = "pl", most: int = 3) -> list:
    """Ready questions that go with what is being typed."""
    said = fold(text)
    words = [w for w in said.split() if len(w) > 2 and w not in _SMALL]
    if not words:
        return []
    found = []
    for t, (_i, _ic, _ac, _title, qs) in enumerate(topics(lang)):
        for n, q in enumerate(qs):
            f = fold(q)
            if f == said:
                continue
            parts, score = f.split(), 0
            for w in words:
                stem = w[:-1] if len(w) > 5 else w
                if any(p.startswith(stem) for p in parts):
                    score += 2 if any(p == w for p in parts) else 1
            if score:
                found.append((-score, t, n, q))
    best = min((x[0] for x in found), default=0)
    return [q for s, _t, _n2, q in sorted(found) if s == best or s <= -2][:most]


def help_lines(lang: str = "pl") -> list:
    """The answer to "help": one screen."""
    if lang == "en":
        return ["hck_GPT: Ask in plain words, your own way. I answer from this PC's own measurements.",
                "  Click \"What can I ask?\" above for ready questions, for example: \"why is my pc slow\", \"what holds back my games\".",
                "  I can act too: \"optimize my pc\", \"disable Discord at startup\". I always ask for your OK first.",
                "  Short words work as well: stats, temp, health, specs. The whole list: type \"all commands\"."]
    return ["hck_GPT: Pytaj zwyczajnie, własnymi słowami. Odpowiadam z pomiarów tego komputera.",
            "  Kliknij u góry „O co zapytać?”, a zobaczysz gotowe pytania, na przykład: „dlaczego komputer jest wolny”, „co ogranicza moje gry”.",
            "  Umiem też działać: „zoptymalizuj komputer”, „wyłącz Discord z autostartu”. Zawsze najpierw pytam o zgodę.",
            "  Działają też krótkie słowa: stats, temp, health, specs. Cała lista: napisz „wszystkie komendy”."]
