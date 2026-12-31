"""hck_gpt.windows_texts - the tables behind hck_gpt/responses/r_windows.py
(2026-12-13): what a kind of work needs, what to check when a device stops,
what helps one slow program, and which Windows page a chat link opens.
Patterns match folded text (lowercase, no Polish letters, no punctuation).
"""
from __future__ import annotations


def _w(pl, en, rx, least, good, card, tip_pl="", tip_en=""):
    return {"name": {"pl": pl, "en": en}, "rx": rx, "min": least, "good": good, "card": card,
            "tip": {"pl": tip_pl, "en": tip_en} if tip_pl else None}


# RAM in GB: what the makers ask for at least, and what is comfortable
WORK = [
    _w("DaVinci Resolve", "DaVinci Resolve", r"davinci|resolve", 16, 32, True,
       "Przy 4K ustaw podgląd na połowę rozdzielczości i włącz proxy.", "For 4K set the preview to half resolution and turn proxies on."),
    _w("Premiere Pro / After Effects", "Premiere Pro / After Effects", r"premiere|after effects", 16, 32, True,
       "Przy 4K pracuj na plikach proxy.", "For 4K work on proxy files."),
    _w("Photoshop", "Photoshop", r"photoshop", 8, 16, False),
    _w("Lightroom", "Lightroom", r"lightroom|obrobk\w* zdjec", 8, 16, False),
    _w("Blender", "Blender", r"blender", 8, 32, True,
       "Renderuj na karcie graficznej (Cycles: GPU Compute).", "Render on the graphics card (Cycles: GPU Compute)."),
    _w("CAD", "CAD", r"autocad|solidworks", 16, 32, True),
    _w("Montaż filmów", "Video editing", r"montaz|montow|video edit|edit video|obrobk\w* (film|wideo)", 16, 32, True,
       "Przy 4K pracuj na plikach proxy.", "For 4K work on proxy files."),
    _w("Nagrywanie i stream", "Recording and streaming", r"\bobs\b|stream|nagryw", 8, 16, True,
       "W OBS wybierz enkoder karty (NVENC, AMF, QuickSync), nie x264.", "In OBS pick the card's encoder (NVENC, AMF, QuickSync), not x264."),
    _w("Unreal / Unity", "Unreal / Unity", r"unreal|unity", 16, 32, True),
    _w("Programowanie", "Programming", r"programow|programming|coding|visual studio", 8, 16, False),
    _w("Biuro i nauka", "Office and school", r"office|excel|word|szkol|nauk|studi|school", 4, 8, False),
]

DEVICES = [
    {"key": "printer", "rx": r"drukark|printer", "service": "Spooler",
     "pl": ["Włącz ją i sprawdź, czy jest w tej samej sieci Wi-Fi albo na kablu.",
            "Kolejka bywa zablokowana jednym wydrukiem: w [-> Services Manager] zatrzymaj i uruchom bufor wydruku.",
            "Usuń drukarkę z listy i dodaj ją na nowo, najlepiej sterownikiem ze strony producenta."],
     "en": ["Turn it on and check it is on the same Wi-Fi or on the cable.",
            "One print job can block the queue: stop and start the Print Spooler in [-> Services Manager].",
            "Remove the printer from the list and add it again, best with the maker's own driver."]},
    {"key": "bluetooth", "rx": r"bluetooth", "service": "bthserv",
     "pl": ["Przełącz urządzenie w tryb parowania i rozłącz je z telefonem: często łączy się tylko z jednym naraz.",
            "Usuń je z listy w Windows i sparuj od nowa.",
            "Komputer stacjonarny: przykręć antenki Wi-Fi do płyty, Bluetooth korzysta z tych samych."],
     "en": ["Put the device in pairing mode and disconnect it from the phone: many talk to one at a time.",
            "Remove it from the list in Windows and pair again.",
            "On a desktop screw the Wi-Fi antennas to the board, Bluetooth uses the same ones."]},
    {"key": "camera", "rx": r"kamer|camera|webcam", "privacy": "webcam",
     "pl": ["Zamknij inne programy z kamerą: zwykle ma ją jeden naraz.",
            "W programie (Teams, Zoom, Discord) wybierz właściwą kamerę w ustawieniach urządzeń.",
            "Laptop: sprawdź zasłonkę i klawisz z przekreśloną kamerą."],
     "en": ["Close other programs that use the camera: usually one has it at a time.",
            "In the program (Teams, Zoom, Discord) pick the right camera in its device settings.",
            "Laptop: check the shutter and the key with a crossed-out camera."]},
    {"key": "mic", "rx": r"mikrofon|microphone|\bmic\b", "privacy": "microphone",
     "pl": ["Wybierz go jako urządzenie wejściowe i patrz, czy pasek głośności rusza się, gdy mówisz.",
            "W programie (Discord, Teams, gra) wybierz ten sam mikrofon.",
            "Słuchawki z jedną wtyczką jack do dwóch osobnych gniazd wymagają rozdzielacza."],
     "en": ["Pick it as the input device and watch whether the level bar moves when you speak.",
            "Pick the same microphone inside the program (Discord, Teams, the game).",
            "A headset with a single jack plug needs a splitter for two separate sockets."]},
    {"key": "sound", "rx": r"glosnik|dzwiek|sound|audio|slychac|speaker|headphone|sluchaw", "service": "Audiosrv",
     "pl": ["Kliknij głośnik przy zegarze i wybierz właściwe wyjście: po podpięciu monitora przez HDMI dźwięk lubi przeskoczyć na monitor.",
            "Sprawdź Mikser głośności, program może być wyciszony.",
            "Menedżer urządzeń > dźwięk > odinstaluj urządzenie i zrestartuj komputer: Windows doda je na nowo."],
     "en": ["Click the speaker by the clock and pick the right output: after a monitor is connected by HDMI, sound tends to jump to it.",
            "Check the Volume mixer, the program may be muted.",
            "Device Manager > sound > uninstall the device and restart the PC: Windows adds it again."]},
    {"key": "flicker", "rx": r"\bmiga|mruga|migocz|flicker|blink",
     "pl": ["Otwórz Menedżera zadań (Ctrl+Shift+Esc). Miga razem z resztą ekranu: winny jest sterownik karty. Nie miga: winny jest program.",
            "Dociśnij albo wymień kabel i spróbuj innego gniazda.",
            "Ustaw pełne odświeżanie monitora i na próbę wyłącz G-Sync/FreeSync."],
     "en": ["Open Task Manager (Ctrl+Shift+Esc). It flickers with the rest of the screen: the graphics driver. It does not: a program.",
            "Reseat or replace the cable and try another port.",
            "Set the monitor's full refresh rate and, as a test, turn G-Sync/FreeSync off."]},
    {"key": "mouse", "rx": r"mysz|mouse|klawiatur|keyboard",
     "pl": ["Bezprzewodowa: nowa bateria i odbiornik wpięty z przodu, blisko biurka.",
            "Przewodowa: inne gniazdo USB, prosto do komputera, bez huba.",
            "Sprawdź na innym komputerze. Tam też nie działa: to sprzęt, nie Windows."],
     "en": ["Wireless: a fresh battery and the receiver in a front port, close to the desk.",
            "Wired: another USB port, straight into the PC, with no hub.",
            "Try it on another PC. It fails there too: it is the hardware, not Windows."]},
    {"key": "usb", "rx": r"\busb\b|pendrive",
     "pl": ["Wepnij prosto do komputera, z tyłu, bez huba i przedłużacza.",
            "Sprawdź na innym komputerze: to od razu mówi, czy winne jest urządzenie.",
            "Menedżer urządzeń > kontrolery USB > odinstaluj pozycję z wykrzyknikiem i zrestartuj komputer."],
     "en": ["Plug it straight into the PC, at the back, with no hub or extension.",
            "Try it on another PC: that tells at once whether the device is to blame.",
            "Device Manager > USB controllers > uninstall the entry with the warning mark and restart the PC."]},
    {"key": "update", "rx": r"update|aktualizac", "service": "wuauserv",
     "pl": ["Daj jej godzinę: pasek potrafi stać na jednej liczbie, a praca trwa. Nie odcinaj wtedy prądu.",
            "Potem zrestartuj i spróbuj jeszcze raz.",
            "Dalej stoi: usuń pobrane pliki aktualizacji w [-> Cleanup], Windows pobierze je od nowa. Potem (jako administrator) sfc /scannow."],
     "en": ["Give it an hour: the bar can sit on one number while the work goes on. Do not cut the power then.",
            "Then restart and try again.",
            "Still stuck: remove the downloaded update files in [-> Cleanup], Windows fetches them again. Then (as administrator) sfc /scannow."]},
    {"key": "file", "rx": r"plik|folder|file",
     "pl": ["Zamknij program, który go otworzył, i okno Eksploratora z podglądem tego folderu.",
            "Nie wiesz, który to program: Monitor zasobów (resmon) > Procesor > Skojarzone dojścia, wpisz nazwę pliku.",
            "Nic nie pomaga: zrestartuj komputer i usuń plik, zanim cokolwiek otworzysz."],
     "en": ["Close the program that opened it and the Explorer window previewing that folder.",
            "Not sure which program: Resource Monitor (resmon) > CPU > Associated Handles, type the file's name.",
            "Nothing helps: restart the PC and delete the file before opening anything."]},
]
HEAD = {"printer": ("Drukarka nie działa. Po kolei:", "The printer does not work. In this order:"),
        "bluetooth": ("Bluetooth nie łączy. Po kolei:", "Bluetooth does not connect. In this order:"),
        "camera": ("Kamera nie działa. Po kolei:", "The camera does not work. In this order:"),
        "mic": ("Mikrofon nie działa. Po kolei:", "The microphone does not work. In this order:"),
        "sound": ("Nie ma dźwięku. Po kolei:", "There is no sound. In this order:"),
        "flicker": ("Ekran miga. Po kolei:", "The screen flickers. In this order:"),
        "mouse": ("Myszka lub klawiatura nie działa. Po kolei:", "The mouse or keyboard does not work. In this order:"),
        "usb": ("Komputer nie widzi urządzenia USB. Po kolei:", "The PC does not see the USB device. In this order:"),
        "file": ("Plik jest zajęty przez jakiś program. Po kolei:", "Some program holds the file. In this order:"),
        "update": ("Aktualizacja Windows stoi. Po kolei:", "Windows Update is stuck. In this order:")}

PROGRAMS = [
    {"name": "OBS", "rx": r"\bobs\b",
     "pl": ["Ustawienia > Wyjście > enkoder karty (NVENC, AMF albo QuickSync) zamiast x264.",
            "Ogranicz FPS w grze: gdy gra bierze 99% karty, OBS nie ma czym składać obrazu.",
            "Uruchom OBS jako administrator, wtedy Windows daje mu pierwszeństwo do karty."],
     "en": ["Settings > Output > the card's encoder (NVENC, AMF or QuickSync) instead of x264.",
            "Cap the game's FPS: when it takes 99% of the card, OBS has nothing left to compose with.",
            "Run OBS as administrator, Windows then gives it priority on the card."]},
    {"name": "DaVinci Resolve", "rx": r"davinci|resolve",
     "pl": ["Playback > Timeline Proxy Resolution > Half, a ciężkim plikom zrób proxy (Generate Proxy Media).",
            "Zamknij przeglądarkę na czas montażu: Resolve chce 16 GB RAM i więcej.", "Trzymaj pliki na SSD."],
     "en": ["Playback > Timeline Proxy Resolution > Half, and Generate Proxy Media for heavy files.",
            "Close the browser while editing: Resolve wants 16 GB of RAM and more.", "Keep the files on an SSD."]},
    {"name": "Premiere Pro", "rx": r"premiere",
     "pl": ["Podgląd na 1/2 albo 1/4 i proxy dla 4K.", "Project Settings > Renderer: CUDA albo OpenCL, nie Software.",
            "Pliki i Media Cache na SSD."],
     "en": ["Playback at 1/2 or 1/4 and proxies for 4K.", "Project Settings > Renderer: CUDA or OpenCL, not Software.",
            "Files and Media Cache on an SSD."]},
    {"name": "Photoshop", "rx": r"photoshop",
     "pl": ["Preferencje > Wydajność: ok. 70% RAM i włączony procesor graficzny.", "Dysk magazynujący na SSD z zapasem miejsca."],
     "en": ["Preferences > Performance: about 70% of RAM and the graphics processor on.", "Scratch disk on an SSD with free space."]},
    {"name": "", "rx": r"chrome|firefox|\bedge\b|opera|brave|przegladark|browser",
     "pl": ["Otwórz tę samą stronę w oknie prywatnym. Tam szybko: winne jest rozszerzenie, wyłączaj po jednym.",
            "Wszędzie wolno: sprawdzę łącze, napisz „wolny internet”.",
            "Dużo kart: włącz oszczędzanie pamięci w ustawieniach przeglądarki."],
     "en": ["Open the same page in a private window. Fast there: an extension is to blame, turn them off one by one.",
            "Slow everywhere: I can test the connection, type \"slow internet\".",
            "Many tabs: turn on memory saving in the browser's settings."]},
    {"name": "", "rx": r"explorer|eksplorator",
     "pl": ["Eksplorator > Opcje: wyczyść historię i ustaw otwieranie na „Ten komputer”.",
            "Odłącz dyski sieciowe, które są niedostępne: Eksplorator czeka na każdy z nich.",
            "Folder z filmami: Właściwości > Dostosuj > optymalizuj dla „Elementy ogólne”."],
     "en": ["Explorer > Options: clear the history and set it to open \"This PC\".",
            "Disconnect network drives that are not reachable: Explorer waits for each of them.",
            "A folder of videos: Properties > Customize > optimize for \"General items\"."]},
    {"name": "", "rx": r"",
     "pl": ["Zamknij go całkiem (także z zasobnika przy zegarze) i otwórz ponownie.", "Sprawdź, czy ma aktualizację.",
            "Wyłącz w nim akcelerację sprzętową i zobacz, czy jest lepiej."],
     "en": ["Close it completely (also from the tray by the clock) and open it again.", "Check whether it has an update.",
            "Turn hardware acceleration off in it and see if that is better."]},
]

# link name in the chat -> what Windows opens
WIN_PAGES = {"Windows Security": "windowsdefender:", "Printers": "ms-settings:printers", "Bluetooth": "ms-settings:bluetooth",
             "Camera access": "ms-settings:privacy-webcam", "Microphone access": "ms-settings:privacy-microphone",
             "Sound": "ms-settings:sound", "Display": "ms-settings:display", "Windows Update": "ms-settings:windowsupdate",
             "Restore point": "sysdm.cpl,,4", "Device Manager": "devmgmt.msc"}
WIN_PAGES_FOR = {"printer": "Printers", "bluetooth": "Bluetooth", "camera": "Camera access", "mic": "Microphone access",
                 "sound": "Sound", "flicker": "Display", "update": "Windows Update"}


# a link of the knowledge cards gives its address directly; only these kinds open
_OPENABLE = ("ms-settings:", "windowsdefender:", "sysdm.cpl", "control", "devmgmt.msc")


def open_win_page(name: str) -> bool:
    target = WIN_PAGES.get(name, "") or (name if name.startswith(_OPENABLE) else "")
    try:
        if target == "devmgmt.msc":
            import os
            from utils.win_tools import win_tool
            os.startfile(win_tool("devmgmt.msc"))
        elif target.startswith(("sysdm", "control")):
            import subprocess
            from utils.win_tools import win_tool
            rest = target.split(" ")[1:] if target.startswith("control") else [target]
            subprocess.Popen([win_tool("control"), *rest])
        elif target:
            import os
            os.startfile(target)
        return bool(target)
    except Exception:
        return False
