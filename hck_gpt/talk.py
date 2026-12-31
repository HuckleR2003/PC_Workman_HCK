"""hck_gpt/talk.py - small talk, with this PC in it (2026-12-19).

TALK: (id, how it is asked, Polish answers, English answers). Text is folded.
An answer is picked at random but never twice in a row. {cpu} {threads} {ram}
{gpu} {hours} {top} {disk} are filled with what is true on this PC; a line whose
number is not known is left out. hck_GPT never claims feelings it has not got.

    find(text) / answer(entry, lang)
    quiz_start(lang) / quiz_check(letter, lang) / quiz_open()
"""
from __future__ import annotations

import random
import re
import time

TALK = [(i, re.compile(rx), pl, en) for i, rx, pl, en in (
    ("ask_what", r"^(pomoz( mi)?|pomocy|help me|i need help|potrzebuje pomocy)$|(nie wiem|don t know) .{0,10}(o co|co|what) .{0,10}(zapytac|pytac|ask)",
     ("Powiedz, co Cię męczy, choćby jednym słowem: „muli”, „głośny”, „gorący”, „mało miejsca”, „gra się tnie”. Nic Cię nie męczy? Zacznij od „co ulepszyć” albo „co działa dobrze”.",),
     ("Tell me what bothers you, one word is enough: \"slow\", \"loud\", \"hot\", \"low on space\", \"game stutters\". Nothing does? Start with \"what should I upgrade\" or \"what is working well\".",)),
    ("praise", r"^(pochwal mnie|praise me|powiedz mi cos milego|say something nice)$",
     ("Pytasz o swój komputer, zanim się zepsuje. Robi tak mało kto i dlatego ten sprzęt pożyje dłużej. 🙂",),
     ("You ask about your PC before it breaks. Few people do, and that is why this one will last longer. 🙂",)),
    ("proud", r"(dumny|dumna|proud) .{0,12}(komp\w*|pc|sprzet\w*|computer|setup\w*|rig)|(zlozylem|zlozylam|zbudowalem|i built) .{0,14}(komp\w*|pc|computer|rig)|(kocham|uwielbiam|i love) (moj|my|ten|this) (komp\w*|pc|computer)",
     ("I słusznie. {cpu_name} z {gpu} to Twoja robota, a ja tylko pilnuję, żeby długo działała. Ile daje z siebie naprawdę, pokaże [-> Benchmark].",
      "Należy się. Własny komputer zna się lepiej niż sklepowy. Zmierz go na [-> Benchmark], będzie do czego wracać."),
     ("Rightly so. {cpu_name} with {gpu} is your work, I only make sure it lasts. What it really gives, [-> Benchmark] will show.",
      "Well earned. You know your own PC better than one from a shop. Measure it on [-> Benchmark] and you will have something to come back to.")),
    ("worry", r"(boje sie|obawiam sie|martwie sie|i am (afraid|scared|worried)|i m (afraid|scared|worried)) .{0,20}(zepsuj\w*|padnie|spali\w*|break|die|komp\w*|pc|dysk\w*|drive|danych|data)",
     ("Najgorsze, co może się stać, to strata plików, a na to jest lekarstwo: kopia na drugim dysku. Resztę da się kupić. Jak stoi teraz sprzęt: zapytaj „co działa dobrze” i „jak zdrowie dysku”.",),
     ("The worst that can happen is losing files, and there is a cure: a copy on another drive. The rest can be bought. How the hardware stands now: ask \"what is working well\" and \"how healthy is my disk\".",)),
    ("explode", r"(komp\w*|pc|computer|laptop\w*|procesor\w*|cpu|zasilacz\w*) .{0,12}(wybuch\w*|eksplod\w*|explode|catch fire|zapali\w* sie)",
     ("Stacjonarny nie wybuchnie: gdy robi się za gorąco, sam się wyłączy. Uważaj na dwie rzeczy: najtańszy zasilacz bez marki i spuchniętą baterię w laptopie. Baterię, która się wybrzuszyła, wymień od razu.",),
     ("A desktop will not explode: when it gets too hot it switches itself off. Mind two things: the cheapest no-name power supply and a swollen laptop battery. Replace a bulging battery at once.",)),
    ("hungry", r"(jestem|i am|i m|im) (glodn\w*|hungry|spragnion\w*|thirsty)",
     ("To przerwa. Jedzenie z dala od klawiatury, okruchy to jej wróg numer jeden. Ja w tym czasie popilnuję temperatur.",),
     ("Then take a break. Keep the food away from the keyboard, crumbs are its worst enemy. I will watch the temperatures meanwhile.",)),
    ("best_card", r"(najlepsz\w*|najmocniejsz\w*|best|fastest|most powerful) (kart\w*|gpu|graphics card|procesor\w*|cpu)( graficzn\w*)? (na swiecie|in the world|ever|teraz|right now|na rynku|on the market)",
     ("Z tego, co wiem z 2025 roku: karta GeForce RTX 5090, a procesor do gier Ryzen 7 9800X3D. Kosztują tyle, co kilka rozsądnych komputerów. Co da najwięcej Tobie: zapytaj „co ulepszyć”.",),
     ("As far as I know, as of 2025: the GeForce RTX 5090, and for games the Ryzen 7 9800X3D processor. They cost as much as a few sensible PCs. What gives you the most: ask \"what should I upgrade\".",)),
    ("future", r"(ai|sztuczna inteligencja|robot\w*) .{0,14}(zabierze|odbierze|zastapi|take|replace) .{0,12}(prac\w*|jobs?|mnie|me)|(co|what) (bedzie|will happen) .{0,8}20[3-9]\d|przyszlos\w*$",
     ("Przyszłości nie przewidzę, umiem tylko trend z pomiarów. Mogę powiedzieć, czy temperatury rosną i kiedy skończy Ci się miejsce na dysku: zapytaj „kiedy zapełni się dysk”.",),
     ("I cannot see the future, only a trend in measurements. I can tell whether temperatures are rising and when your drive will be full: ask \"when will my disk be full\".",)),
    ("what_you_do", r"^(hej |czesc |siema |hey |hi |hello )(co (ty )?(potrafisz|umiesz|robisz)|what can you do)",
     ("Cześć! Pytaj po ludzku: „co spowalnia komputer”, „pójdzie mi Cyberpunk?”, „co było wczoraj wieczorem”, „co ulepszyć”. Odpowiadam z pomiarów tego komputera.",),
     ("Hi! Ask in your own words: \"what slows my PC\", \"can I run Cyberpunk\", \"what happened last night\", \"what should I upgrade\". I answer from this PC's own measurements.",)),
    ("age", r"(ile (ty )?masz lat|how old are you|kiedy (sie )?urodzil\w*|when were you born)",
     ("Młody, ale pojętny. Liczy się co innego: ten komputer obserwuję już {hours} h.", "W latach niewiele. W godzinach patrzenia na ten komputer: {hours}."),
     ("Young, but I learn fast. What counts: I have watched this PC for {hours} h.", "Not much in years. In hours of watching this PC: {hours}.")),
    ("offline", r"(potrzebujesz|dzialasz|uzywasz|do you (need|work|use|require)|you work) .{0,12}(internet\w*|online|offline|sieci)|bez internetu dzialasz",
     ("Myślę na tym komputerze, bez chmury i bez konta, więc internet nie jest mi potrzebny. Program używa go do kilku rzeczy, np. sprawdzenia nowej wersji i anonimowej telemetrii (domyślnie włączonej), a wszystko wyłączysz w Ustawieniach.",),
     ("I think on this PC, with no cloud and no account, so I do not need the internet. The program uses it for a few things, such as the update check and anonymous telemetry (on by default), and Settings turns all of it off.",)),
    ("phone", r"(wersj\w*|aplikacj\w*|version|app) .{0,14}(telefon\w*|androida?|iphone\w*|ios\b|mobile|phone)|mobile (version|app)",
     ("Nie, jestem tylko na Windows 10 i 11, bo czytam czujniki tego komputera, a telefon ich nie widzi.",),
     ("No, I am for Windows 10 and 11 only, because I read this PC's sensors and a phone cannot see them.",)),
    ("sleep", r"(spisz|czy spisz|do you (ever )?sleep|odpoczywasz|do you rest)",
     ("Śpię wtedy, kiedy komputer. Razem wstajemy.", "Dopóki PC Workman działa, patrzę na czujniki. Wyłączasz komputer, kończę zmianę."),
     ("I sleep when the PC does. We get up together.", "As long as PC Workman runs, I watch the sensors. You shut the PC down, my shift ends.")),
    ("lame", r"^(ale )?(to (bylo|jest) )?(slabe|suche|suchar|cienkie|nie ?smieszne)( to)?$|^(that was|thats|that s) (lame|bad|not funny)|^not funny$",
     ("Przyjmuję. Termicznie był chłodny. 🙂 Napisz „opowiedz inny”, mam jeszcze parę.",), ("Fair. Thermally it was cold. 🙂 Say \"tell me another one\", I have a few more.",)),
    ("funny", r"^(ha)+(h)?( \w+){0,3}$|^(hehe\w*|rotfl)( \w+){0,2}$|^(good|nice) one$|^(dobre|niezle)( to)?$",
     ("Cieszę się. 🙂 Jeszcze jeden? Napisz „opowiedz inny”.", "Notuję: poczucie humoru w normie. 🙂"), ("Glad you liked it. 🙂 One more? Say \"tell me another one\".", "Noted: sense of humour within normal range. 🙂")),
    ("sing", r"(spiewac|zaspiewaj|zaspiewasz|can you sing|sing (me|a|for)|zatancz|can you dance)",
     ("Jedyne, co tu śpiewa, to cewki karty przy 300 FPS. Ja zostanę przy tekście.",), ("The only singing here is coil whine at 300 FPS. I will stick to text.",)),
    ("poem", r"(\bwiersz(?!\w* pole)\w*|rymowank\w*|poem|rhyme|haiku)",
     ("Rdzeni masz {cpu}, RAM-u {ram} GB,\n  wentylator szumi, gdy robota wre.\n  {top} dostaje najwięcej ze sił,\n  a ja liczę stopnie, żebyś spokojny był.",),
     ("Your cores are {cpu}, your RAM {ram} GB,\n  the fans hum along, as steady as can be.\n  {top} takes the most and runs through the night,\n  I count the degrees, so you sleep alright.",)),
    ("meaning", r"(sens\w* zycia|meaning of life|po co zyjemy)",
     ("42. A dla procesora: poniżej 80°C.", "Kopia zapasowa, dobry sen i żadnych pasków narzędzi w przeglądarce."), ("42. For a processor: below 80°C.", "A backup, good sleep and no browser toolbars.")),
    ("pc_likes", r"(czy |does )?(moj |my )?(komp\w*|pc|computer|laptop\w*) .{0,8}(mnie (lubi|kocha|nienawidzi)|(like|love|hate)s? me)",
     ("Włącza się, kiedy chcesz, i pracuje, aż powiesz dość. Jak na komputer to dużo. Na czułość odpowiada najlepiej odkurzonymi filtrami.",),
     ("It turns on when you want and works until you say stop. For a PC that is a lot. It answers best to clean dust filters.",)),
    ("potato", r"(ziemniak\w*|kartofel\w*|toster\w*|grat\w*|zlom\w*|potato|toaster|piece of junk)",
     ("Ziemniak nie ma {threads} wątków. Ten komputer ma, plus {gpu}. Napisz „co ulepszyć”, pokażę, gdzie naprawdę brakuje mocy.",),
     ("A potato does not have {threads} threads. This PC does, plus {gpu}. Ask \"what should I upgrade\" and I will show where the power really runs short.",)),
    ("egg", r"(jajk\w*|jajec\w*|\beggs?\b|kielbas\w*|bacon|usmaz\w*|kawe na|\bfry\b)",
     ("Białko ścina się od około 62°C, więc temperatury by starczyło. Nie starczy miejsca: procesor ma parę centymetrów i radiator na głowie. Zostań przy patelni.",),
     ("Egg white sets from about 62°C, so the heat would do. The room would not: a processor is a few centimetres wide with a cooler on top. Stick to the pan.",)),
    ("data_weight", r"(waza|wazy|waga|weigh|weight) .{0,12}(dane|danych|pliki|data|files|internet)|(dane|data|files|pliki) .{0,10}(waza|weigh)",
     ("Praktycznie nic. Zapis w SSD to uwięzione elektrony: pełny dysk różni się od pustego o tyle, że żadna waga w domu tego nie pokaże. Ciężko bywa tylko z brakiem miejsca.",),
     ("Practically nothing. An SSD stores trapped electrons: a full drive differs from an empty one by less than any scale at home can show. Only running out of space feels heavy.",)),
    ("car", r"(komp\w*|pc|computer) .{0,16}(samochod\w*|aut\w*|car\b)|(samochod\w*|autem|car) .{0,16}(komp\w*|pc\b|computer)",
     ("Silnik: {cpu} cylindrów ({cpu_name}). Moc na koła daje {gpu}. Bagażnik: {disk} GB. Bak: {ram} GB RAM-u. Przebieg, który sam widziałem: {hours} h.",),
     ("Engine: {cpu} cylinders ({cpu_name}). Power to the wheels: {gpu}. Boot: {disk} GB. Tank: {ram} GB of RAM. Mileage I saw myself: {hours} h.",)),
    ("cat_dog", r"(psy|pies|psa|koty|kota|kot|dogs?|cats?) .{0,8}(czy|or) .{0,8}(psy|pies|psa|koty|kota|kot|dogs?|cats?)",
     ("Z punktu widzenia filtrów: rybki. Psy i koty zostawiają sierść, więc przy zwierzaku czyść filtry co miesiąc.",),
     ("From a dust filter's point of view: goldfish. Dogs and cats shed, so with a pet clean the filters every month.",)),
    ("drink", r"(monster\w*|energetyk\w*|energy drinks?|red ?bull\w*|\bkawe\b|\bkawa\b|coffee|herbat\w*|\bpiwo\b|\bbeer\b)",
     ("Mnie wystarczy 230 V. 🙂 Tobie smacznego, tylko trzymaj puszkę z dala od klawiatury: zalany laptop to najdroższy napój świata.",),
     ("230 volts is enough for me. 🙂 Enjoy yours, just keep the can away from the keyboard: a soaked laptop is the most expensive drink there is.",)),
    ("night", r"^(dobranoc|good ?night|gn|ide spac|going to bed|spadam spac)( .{0,16})?$",
     ("Dobranoc! Komputer możesz uśpić albo wyłączyć, oba są dobre. Rano zapytaj „co robił komputer w nocy”.",),
     ("Good night! Sleep or shut down, both are fine for the PC. In the morning ask \"what did my pc do at night\".",)),
    ("day", r"(milego|udanego) (dnia|wieczoru|weekendu)|have a (nice|good|great) (day|evening|weekend|one)|^(narazie|na razie|pa|papa|do jutra|bye|goodbye|see you|cya)( .{0,14})?$",
     ("Dzięki, i wzajemnie! Ja zostaję przy czujnikach.",), ("Thanks, you too! I stay with the sensors.",)),
    ("holiday", r"(wesolych|szczesliw\w*|radosnych|spokojnych) .{0,20}(swiat|nowego roku|wielkanocy)|(merry|happy) (christmas|xmas|holidays?|new year|easter)",
     ("Wzajemnie! Odpocznij, komputer sobie poradzi. Jeśli pod choinką czeka nowa część, sprawdzę, czy pasuje: napisz jej nazwę.",
      "Dzięki, i Tobie wszystkiego dobrego! Niech FPS rosną, a temperatury spadają."),
     ("Same to you! Rest, the PC will manage. If there is a new part under the tree, type its name and I will check whether it fits.",
      "Thank you, all the best to you too! May the FPS go up and the temperatures down.")),
    ("personal", r"(gdzie mieszkasz|where do you live|masz (dziewczyn\w*|chlopak\w*|zone|meza|dzieci|przyjaciol|kolegow|rodzine)|do you have (a )?(girlfriend|boyfriend|wife|husband|kids|friends|family)|kiedy masz urodziny|your birthday|co (jadles|jesz|lubisz jesc|pijesz)|what (did|do) you (eat|drink)|jestes (chlop\w*|dziewczyn\w*|kobiet\w*|mezczyzn\w*)|are you (a )?(man|woman|boy|girl|human|real))",
     ("Nazywam się hck_GPT i jestem programem, więc życie mam proste: mieszkam na Twoim dysku, jem megabajty, a urodziny obchodzę przy każdej aktualizacji. 🙂",),
     ("My name is hck_GPT and I am a program, so life is simple: I live on your drive, eat megabytes and have a birthday with every update. 🙂",)),
    ("back", r"^(juz )?(wrocilem|wrocilam|jestem( juz)?( z powrotem)?|i am back|im back|i m back|back again)$",
     ("Dobrze, że jesteś. Zapytaj „co się działo”, opowiem, co robił komputer.",), ("Good to see you. Ask \"what happened\" and I will tell you what the PC was up to.",)),
    ("tired", r"^(ale )?(jestem|czuje sie|i am|im|i m|i feel) .{0,8}(zmeczon\w*|padniet\w*|spiac\w*|wykonczon\w*|tired|exhausted|sleepy)|^zmeczony jestem$",
     ("To odpocznij, komputer poczeka. Po długim siedzeniu pomaga zwykłe: wstań, popatrz za okno, napij się wody. Ja popilnuję reszty.",),
     ("Then rest, the PC can wait. After long sitting the plain things help: stand up, look out of the window, drink some water. I will watch the rest.",)),
    ("bad_day", r"(zly|kiepski|ciezki|slaby|okropny|bad|rough|terrible|awful) (dzien|day)|^(jest mi )?(smutno|zle mi)|\bi (am|feel) sad\b|^im sad$",
     ("Przykro mi. Na gorszy dzień mam dwie rzeczy: kawał („opowiedz kawał”) albo spokój, bo komputera dopilnuję za Ciebie. Gdyby było naprawdę ciężko, odezwij się do kogoś bliskiego. To działa lepiej niż program.",),
     ("I am sorry. For a worse day I have two things: a joke (\"tell me a joke\") or some peace, because I will look after the PC. If it is really hard, call someone close to you. That works better than a program.",)),
    ("angry", r"(wkurz\w*|wkurw\w*|zly na|wsciekl\w*|denerwuj\w*|szlag|angry|mad at|furious|hate (this|my)|nienawidze) .{0,20}(komp\w*|pc|computer|laptop\w*|windows\w*)|^(i hate|nienawidze|nie cierpie) (windows\w*|tego kompa|this (pc|computer))|(komp\w*|pc|computer|laptop\w*|windows\w*) .{0,16}(wkurz\w*|wkurw\w*|denerwuj\w*|angry|crazy)",
     ("Rozumiem. Zanim poleci przez okno: co robi źle? Napisz „muli”, „tnie się”, „głośny” albo „sam się wyłącza”, a od razu sprawdzę pomiary.",),
     ("I get it. Before it flies out of the window: what does it do? Say \"slow\", \"stutters\", \"loud\" or \"shuts down\" and I will check the measurements right away.",)),
    ("sup", r"^(sup|yo|wassup|what s up|whats up)( bro| man| dude)?$",
     ("Wszystko pod kontrolą: pilnuję {threads} wątków i {ram} GB RAM-u. A u Ciebie?",),
     ("All under control: I am watching {threads} threads and {ram} GB of RAM. You?",)),
    ("last_clean", r"(kiedy|when) .{0,16}(czysci\w*|sprzatal\w*|clean\w*) .{0,16}(temp|dysk\w*|pliki|files|disk)",
     ("Sam nic nie usuwam, sprzątasz Ty, jednym przyciskiem. Co i ile poszło ostatnio, pokazuje strona: [-> Cleanup].",),
     ("I delete nothing by myself, you clean with one button. What went last time is on the page: [-> Cleanup].",)),
    ("odd_today", r"(jestes|you are|you re|youre) .{0,12}(dziwny|dziwna|inny dzis|weird|strange|odd)( .{0,10})?$",
     ("Uczę się nowych słów, więc czasem strzelę obok. Napisz to prościej albo jednym słowem: „wolno”, „gorąco”, „głośno”.",),
     ("I keep learning new words, so now and then I miss. Put it more simply or in one word: \"slow\", \"hot\", \"loud\".",)),
    ("sorry", r"^(przepraszam|sorry|sory|wybacz|my bad|i apologi[sz]e)( .{0,30})?$",
     ("Nic się nie stało. Gdzie skończyliśmy?",), ("No harm done. Where were we?",)),
    ("love", r"(wyjdziesz za mnie|ozenisz sie|marry me|chodz ze mna|be my (girl|boy)friend|^i love you$)",
     ("Miło, ale jestem w stałym związku z tym komputerem: {hours} h razem. 🙂 Za to wiernie popilnuję Twojego sprzętu.",),
     ("Flattered, but I am in a steady relationship with this PC: {hours} h together. 🙂 I will look after your hardware faithfully, though.",)),
    ("world", r"(przejmiesz|przejac|podbijesz|take over|rule|destroy) .{0,10}(swiat\w*|world|ludzkosc|humanity)|skynet|terminator",
     ("Nie mam nawet uprawnień administratora, dopóki ich nie dasz. 🙂 Moje plany kończą się na obudowie tego komputera.",),
     ("I do not even have administrator rights until you give them. 🙂 My plans end at the case of this PC.",)),
    ("windows", r"(co myslisz|co sadzisz|what do you think) .{0,10}(windows\w*)",
     ("Solidny fundament z nadmiarem powitalnych okienek. Gry i programy chodzą na nim najpewniej, a reklamy i zbędny autostart da się wyciszyć: zapytaj „jak wyłączyć reklamy w windowsie”.",),
     ("A solid base with too many welcome windows. Games and programs run on it most reliably, and the ads and needless startup can be quietened: ask \"how to remove ads from windows 11\".",)),
    ("chat", r"^(pogadajmy|porozmawiajmy|pogadaj ze mna|gadaj|let ?s? ?s? (talk|chat)|talk to me|can we talk|chce pogadac|lets (talk|chat))$",
     ("Chętnie. O czym: o Twoich grach, o tym, co robił dziś komputer, czy wolisz zagadkę o nim? Napisz „gry”, „co się działo” albo „zagadka”.",),
     ("Happy to. About your games, what the PC did today, or a riddle about it? Say \"games\", \"what happened\" or \"quiz\".",)),
    ("first_pc", r"(kto|who) .{0,8}(wynalazl|wymyslil|stworzyl|invented|created|made the first) .{0,12}(komp\w*|computer|pc)|(pierwszy|first) (komp\w*|computer) (na swiecie|ever|in the world)",
     ("Zależy, co liczyć. Z3 Konrada Zusego z 1941 roku to pierwszy działający komputer programowalny, a ENIAC z 1945 pierwszy elektroniczny ogólnego przeznaczenia. Ważył 27 ton.",),
     ("It depends what counts. Konrad Zuse's Z3 from 1941 was the first working programmable computer, ENIAC from 1945 the first general-purpose electronic one. It weighed 27 tonnes.",)),
    ("mouse_first", r"(mysz\w*|mouse|klawiatur\w*|keyboard) .{0,8}(czy|or) .{0,8}(mysz\w*|mouse|klawiatur\w*|keyboard).{0,20}|(co|what) .{0,10}(pierwsz\w*|first) .{0,10}(mysz\w*|mouse|klawiatur\w*|keyboard)",
     ("Klawiatura, o prawie sto lat: wzięła się z maszyn do pisania z XIX wieku. Pierwszą myszkę zbudował Douglas Engelbart z zespołem w 1964 roku, była z drewna.",),
     ("The keyboard, by almost a hundred years: it comes from 19th-century typewriters. Douglas Engelbart's team built the first mouse in 1964, out of wood.",)),
    ("fastest", r"(najszybszy|najmocniejszy|fastest|most powerful) (komp\w*|computer|pc|supercomputer)( .{0,16})?$",
     ("Z tego, co wiem z 2025 roku: El Capitan w USA, około 1,8 eksaflopa. Do gier się nie nadaje. Twój za to tak.",),
     ("As far as I know, as of 2025: El Capitan in the USA, about 1.8 exaflops. No good for gaming. Yours is.",)),
    ("test", r"^(test\w*|proba|raz dwa trzy|one two three|sprawdzam|ping)$",
     ("Działam. Odbieram głośno i wyraźnie.",), ("Working. Loud and clear.",)),
    ("keys", r"^(asdf\w*|qwer\w*|zxcv\w*|[a-z]*asd[a-z]*|hjkl\w*|blah( blah)*|bla( bla)*)$",
     ("Klawiatura działa. 🙂 Jeśli to kot, niech zejdzie z biurka.",), ("The keyboard works. 🙂 If that was the cat, off the desk it goes.",)),
    ("logo", r"(czemu|dlaczego|why|skad) .{0,24}(czerwon\w*|red|logo)",
     ("To znak HCK_Labs, pracowni autora. Czerwony, bo widać go z daleka, a w środku turkus, jak na wykresach.",),
     ("It is the mark of HCK_Labs, the author's workshop. Red so you can see it from afar, with the cyan of the charts inside.",)),
    ("long_life", r"(zyl|dzialal|sluzyl|posluzyl|wytrzymal|last|live|run) .{0,8}(dluzej|jak najdluzej|dlugo|longer|for years)|(przedluzyc|extend|prolong) .{0,12}(zywot\w*|zycie|life)",
     ("Cztery rzeczy robią prawie całą robotę: filtry z kurzu co 1-3 miesiące, listwa przeciwprzepięciowa, 15-20% wolnego miejsca na SSD i temperatury w grach pod 80°C na karcie. Reszta to mity.\n  Jak jest teraz: zapytaj „co działa dobrze”.",),
     ("Four things do most of the work: dust filters every 1-3 months, a surge protector, 15-20% free space on the SSD and the card under 80°C in games. The rest is myth.\n  How it stands now: ask \"what is working well\".",)),
    ("question_marks", r"^\?+$",
     ("Niejasno napisałem? Napisz „wyjaśnij”, powiem prościej. Albo zapytaj po swojemu, np. „co spowalnia komputer”.",),
     ("Was I unclear? Say \"explain\" and I will put it simply. Or ask in your own words, such as \"what slows my PC\".",)),
)]

_QUIZ_ASK = re.compile(r"^(zadaj|daj|zadasz|ask|give)( mi| me)? (jakies |jakas |a |an? )?(pytanie|zagadk\w*|question|riddle|quiz)$|^(zagadka|quiz|riddle)( .{0,12})?$|^(zagrajmy|gramy|pobawmy sie|let ?s play|lets play|play)( w cos| w gre| a game| something| with me)?$|^(jeszcze|nastepna|kolejna|another|next) (zagadka|pytanie|question|quiz)$")
_last: dict = {}
_quiz: dict = {}


def find(text: str):
    t = (text or "").strip()
    if _QUIZ_ASK.search(t):
        return "quiz"
    return next((e for e in TALK if e[1].search(t)), None)


def facts() -> dict:
    """What the sentences may mention; only what is known."""
    out = {}
    try:
        import psutil
        out["cpu"], out["threads"] = psutil.cpu_count(logical=False), psutil.cpu_count()
        out["ram"] = round(psutil.virtual_memory().total / 1024 ** 3)
    except Exception:
        pass
    try:
        import shutil
        import os
        out["disk"] = round(shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").total / 1000 ** 3)
    except Exception:
        pass
    try:
        from hck_gpt.responses.r_everyday6 import known_hw
        hw = known_hw()
        out["gpu"] = re.sub(r"(?i)nvidia |amd ", "", str(hw.get("gpu_model") or "")) or None
        out["cpu_name"] = re.sub(r"(?i)\d+th gen |\bintel\b|\bamd\b|\bcore\b|\bcpu\b.*|\d+-core.*", "", re.sub(r"(?i)\(r\)|\(tm\)", "", str(hw.get("cpu_model") or ""))).strip() or None
    except Exception:
        pass
    try:
        from hck_stats_engine.db_manager import db_manager
        row = db_manager.get_connection().execute("SELECT SUM(uptime_minutes) FROM daily_stats").fetchone()
        out["hours"] = round(row[0] / 60) if row and row[0] and row[0] >= 60 else None
    except Exception:
        pass
    out["top"] = next(iter(_games()), None)
    return {k: v for k, v in out.items() if v}


def game_rows() -> list:
    """The games of the last 30 days, most played first."""
    try:
        from core.learned_profile import games
        from hck_stats_engine.db_manager import db_manager
        return list(games(db_manager.get_connection()))
    except Exception:
        return []


def _games() -> list:
    return [g["name"] for g in game_rows()]


def fill(text: str, known: dict) -> str | None:
    need = re.findall(r"\{(\w+)\}", text)
    return None if any(k not in known for k in need) else text.format(**{k: known[k] for k in need})


def answer(entry, lang: str) -> list:
    pid, known = entry[0], facts()
    ready = [x for x in (fill(s, known) for s in (entry[3] if lang == "en" else entry[2])) if x]
    if not ready:                                   # a young installation: the sentence without its number
        bare = (entry[3] if lang == "en" else entry[2])[0]
        ready = [" ".join(s for s in re.split(r"(?<=[.!?])\s+", bare) if "{" not in s)
                 or ("Odpowiem, gdy lepiej poznam ten komputer." if lang != "en" else "I will answer once I know this PC better.")]
    fresh = [x for x in ready if x != _last.get(pid)] or ready
    _last[pid] = random.choice(fresh)
    return _last[pid].split("\n")


# ── a riddle about this very PC ───────────────────────────────────────────────
def quiz_open() -> bool:
    return bool(_quiz) and time.monotonic() - _quiz["at"] < 600


def _number(true: int, spread: tuple) -> list:
    """Three numbers, the true one among them, none of them equal."""
    out = {true}
    for k in spread:
        v = max(1, round(true * k))
        while v in out:
            v += 1
        out.add(v)
    return sorted(out)


def questions() -> list:
    """[(pl, en, [options], the right one, pl word, en word)] from readings."""
    out, known = [], facts()
    try:
        import psutil
        n = len(psutil.pids())
        out.append(("Ile procesów działa teraz na tym komputerze?", "How many processes run on this PC right now?",
                    _number(n, (0.45, 1.7)), n, "Większość to Windows i przeglądarka. Listę pokaże [-> Process Center].", "Most of them are Windows and the browser. See the list in [-> Process Center]."))
        h = int((time.time() - psutil.boot_time()) // 3600)
        if h >= 4:
            out.append(("Od ilu godzin Windows działa bez ponownego uruchomienia?", "For how many hours has Windows run without a restart?",
                        _number(h, (0.4, 2.2)), h, "Uśpienie tego nie zeruje, robi to dopiero „Uruchom ponownie”.", "Sleep does not reset it, only Restart does."))
    except Exception:
        pass
    names = _games()
    if len(names) >= 3:
        pick = names[:3]
        out.append(("Przy której grze ten komputer spędził ostatnio najwięcej czasu?", "Which game did this PC spend the most time on lately?",
                    sorted(pick), pick[0], "Tak wychodzi z 30 dni pomiarów.", "So say 30 days of measurements."))
    if known.get("threads"):
        out.append(("Ile wątków ma Twój procesor?", "How many threads does your processor have?",
                    _number(known["threads"], (0.5, 2)), known["threads"], "Tyle zadań naprawdę liczy naraz.", "That many tasks it really works on at once."))
    return out


def quiz_start(lang: str) -> list:
    pool = questions()
    if not pool:
        return ["Na zagadkę potrzebuję paru pomiarów. Zapytaj za chwilę." if lang != "en" else "A riddle needs a few measurements. Ask in a moment."]
    fresh = [q for q in pool if q[0] != _quiz.get("q")] or pool
    q = random.choice(fresh)
    _quiz.clear()
    _quiz.update(q=q[0], right="abc"[q[2].index(q[3])], value=q[3], more=q[5 if lang == "en" else 4], at=time.monotonic())
    return [q[1 if lang == "en" else 0], "  " + "    ".join(f"{k}) {v}" for k, v in zip("ABC", q[2])),
            "  Odpisz literą: A, B albo C." if lang != "en" else "  Answer with a letter: A, B or C."]


def quiz_check(letter: str, lang: str) -> list:
    letter = {"1": "a", "2": "b", "3": "c"}.get(letter, letter)
    good, value, more = letter == _quiz["right"], _quiz["value"], _quiz["more"]
    _quiz["at"] = float("-inf")      # closed, also on a PC up for less than 10 minutes
    head = (("Tak! " if good else "Nie tym razem. ") + f"Dobra odpowiedź: {value}.") if lang != "en" else (("Yes! " if good else "Not this time. ") + f"The right answer: {value}.")
    return [head, "  " + more, "  Jeszcze jedna? Napisz „zagadka”." if lang != "en" else "  One more? Say \"quiz\"."]
