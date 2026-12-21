# hck_gpt/service_setup_wizard.py
"""
Service Setup Wizard
Interactive wizard for optimizing Windows services
"""

import re

from .services_manager import ServicesManager


def _L(pl: str, en: str) -> str:
    """The wizard spoke English only until 2026-12-13."""
    try:
        from utils.i18n import get_lang
        return pl if get_lang() == "pl" else en
    except Exception:
        return en


_NAMES_PL = {"printer": "Drukowanie", "bluetooth": "Bluetooth", "remote": "Pulpit zdalny i rejestr zdalny",
             "fax": "Faks", "tablet": "Tablet i pióro", "xbox": "Usługi Xbox",
             "telemetry": "Telemetria i diagnostyka"}

class ServiceSetupWizard:
    """Interactive wizard for service optimization"""

    def __init__(self):
        self.services_manager = ServicesManager()
        self.state = "idle"  # idle, intro, questions, confirmation, done
        self.current_question = 0
        self.user_responses = {}

        # (id, Polish, English); the id is the category in ServicesManager
        self._asked = [
            ("printer", "Masz drukarkę podłączoną do komputera?", "Do you have a printer connected to your PC?"),
            ("bluetooth", "Używasz urządzeń Bluetooth?", "Do you use Bluetooth devices?"),
            ("remote", "Używasz Pulpitu zdalnego albo dostępu do komputera z zewnątrz?",
             "Do you use Remote Desktop or reach this PC from outside?"),
            ("fax", "Używasz faksu?", "Do you use fax?"),
            ("tablet", "Masz tablet graficzny albo piszesz piórem po ekranie?",
             "Do you have a drawing tablet or use pen input?"),
            ("xbox", "Używasz funkcji Xbox w grach?", "Do you use Xbox features in games?"),
            ("telemetry", "Zostawić włączoną telemetrię Windows?", "Keep Windows telemetry on?"),
        ]

    @property
    def questions(self):
        """In the language of the interface now, not at start."""
        out = []
        for cat, pl, en in self._asked:
            hint = _L("(Tak/Nie)", "(Yes/No)")
            if cat == "telemetry":
                hint = _L("(Tak/Nie; dla prywatności lepiej Nie)", "(Yes/No; No is better for privacy)")
            out.append({"id": cat, "question": _L(pl, en), "hint": hint, "service_category": cat})
        return out

    def _name(self, category, info):
        return _L(_NAMES_PL.get(category, info["display"]), info["display"])

    def start(self):
        """Start the wizard"""
        self.state = "intro"
        self.current_question = 0
        self.user_responses = {}
        return self.get_intro_message()

    def get_intro_message(self):
        """Get the introduction message"""
        return [
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L("📋 Kreator usług", "📋 Service Setup"),
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            _L("Siedem pytań o to, czego używasz. Usługi Windows,", "Seven questions about what you use. The Windows services"),
            _L("których nie potrzebujesz, wyłączę za Twoją zgodą,", "you do not need are turned off with your consent,"),
            _L("np. bufor wydruku, Bluetooth, Pulpit zdalny.", "e.g. Print Spooler, Bluetooth, Remote Desktop."),
            "",
            _L("Zysk: trochę mniej zajętej pamięci i mniej rzeczy w tle.", "The gain: a little less memory used and fewer things in the background."),
            _L("Nic nie zmieni się przed podsumowaniem na końcu.", "Nothing changes before the summary at the end."),
            "",
            _L("Napisz „Tak”, by zacząć, albo „Nie”, by zrezygnować", "Type 'Yes' to start or 'No' to cancel"),
        ]

    def process_input(self, user_input):
        """
        Process user input and return response

        Args:
            user_input: User's text input

        Returns:
            list: Response messages to display
        """
        user_input = user_input.strip().lower()

        if self.state == "intro":
            return self._handle_intro_response(user_input)
        elif self.state == "questions":
            return self._handle_question_response(user_input)
        elif self.state == "confirmation":
            return self._handle_confirmation_response(user_input)
        else:
            return [_L("Błąd: kreator jest w nieznanym stanie", "Error: Invalid wizard state")]

    @staticmethod
    def _parse_yes_no(user_input):
        """Return True, False or None using whole answers, never substrings.

        The previous one-letter substring checks could read "not now",
        "no thanks" or "nie teraz" as consent to change Windows services.
        """
        clean = re.sub(r"[^\wąćęłńóśźż]+", " ", user_input.lower()).strip()
        positive = {
            "yes", "y", "yeah", "yep", "yes please", "ok", "okay", "sure",
            "confirm", "apply", "tak", "t", "jasne", "zgoda", "potwierdzam",
        }
        negative = {
            "no", "n", "nope", "cancel", "no thanks", "not now",
            "nie", "nie teraz", "anuluj", "bez zmian", "nie dziękuję",
            "nie dziekuje",
        }
        if clean in negative:
            return False
        if clean in positive:
            return True
        return None

    def _handle_intro_response(self, user_input):
        """Handle response to intro message"""
        answer = self._parse_yes_no(user_input)
        if answer is True:
            self.state = "questions"
            return self._get_current_question()
        elif answer is False:
            self.state = "idle"
            return [
                _L("Przerwane, nic się nie zmieniło.", "Cancelled, nothing was changed."),
                _L("Napisz „service setup”, by zacząć od nowa.", "Type 'service setup' anytime to start again."),
            ]
        else:
            return [
                _L("Odpowiedz Tak albo Nie", "Please answer Yes or No"),
            ]

    def _handle_question_response(self, user_input):
        """Handle response to a question"""
        uses_service = self._parse_yes_no(user_input)

        if uses_service is None:
            return [
                _L("Odpowiedz Tak albo Nie", "Please answer Yes or No"),
                self.questions[self.current_question]["question"],
                self.questions[self.current_question]["hint"]
            ]

        # Save response
        question = self.questions[self.current_question]
        self.user_responses[question["id"]] = {
            "uses_service": uses_service,
            "category": question["service_category"]
        }

        # Move to next question or confirmation
        self.current_question += 1

        if self.current_question >= len(self.questions):
            self.state = "confirmation"
            return self._get_confirmation_message()
        else:
            return self._get_current_question()

    def _handle_confirmation_response(self, user_input):
        """Handle confirmation response"""
        answer = self._parse_yes_no(user_input)
        if answer is True:
            return self._apply_optimization()
        elif answer is False:
            self.state = "idle"
            return [
                _L("Przerwane, nic się nie zmieniło.", "Cancelled, nothing was changed."),
                _L("Napisz „service setup”, by zacząć od nowa.", "Type 'service setup' to start again."),
            ]
        else:
            return [
                _L("Napisz „Tak”, by zastosować, albo „Nie”, by zrezygnować", "Type 'Yes' to apply or 'No' to cancel"),
            ]

    def _get_current_question(self):
        """Get the current question message"""
        question = self.questions[self.current_question]
        progress = f"[{self.current_question + 1}/{len(self.questions)}]"

        return [
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L("🔧 Kreator usług", "🔧 Service Setup") + f" {progress}",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            question["question"],
            question["hint"]
        ]

    def _get_confirmation_message(self):
        """Get the confirmation message with summary"""
        messages = [
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L("✅ Kreator usług: podsumowanie", "✅ Service Setup: summary"),
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            _L("Z Twoich odpowiedzi wynika, że te usługi", "From your answers, these services"),
            _L("zostaną WYŁĄCZONE:", "will be TURNED OFF:"),
            ""
        ]

        # List services that will be disabled
        to_disable = []
        for q_id, response in self.user_responses.items():
            if not response["uses_service"]:  # User doesn't use it
                category = response["category"]
                service_info = self.services_manager.SERVICES.get(category)
                if service_info:
                    to_disable.append(f"  • {self._name(category, service_info)}")

        if to_disable:
            messages.extend(to_disable)
        else:
            messages.append(_L("  (żadna, używasz wszystkich)", "  (none, you use them all)"))

        messages.extend([
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L("Te usługi ZOSTANĄ włączone:", "These services will STAY on:"),
            ""
        ])

        # List services that will remain enabled
        to_keep = []
        for q_id, response in self.user_responses.items():
            if response["uses_service"]:  # User uses it
                category = response["category"]
                service_info = self.services_manager.SERVICES.get(category)
                if service_info:
                    to_keep.append(f"  • {self._name(category, service_info)}")

        if to_keep:
            messages.extend(to_keep)
        else:
            messages.append(_L("  (żadna)", "  (none)"))

        messages.extend([
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L("Wszystko można cofnąć: napisz „restore services”.", "Everything can be undone: type 'restore services'."),
            "",
            _L("Napisz „Tak”, by zastosować, albo „Nie”, by zrezygnować", "Type 'Yes' to apply or 'No' to cancel"),
        ])

        return messages

    def _apply_optimization(self):
        """Apply the service optimization based on user responses"""
        messages = [
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L("⚙️  Zmieniam usługi...", "⚙️  Changing the services..."),
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            ""
        ]

        success_count = 0
        fail_count = 0

        # Apply optimizations
        for q_id, response in self.user_responses.items():
            category = response["category"]
            should_disable = not response["uses_service"]

            if should_disable:
                success, results = self.services_manager.apply_optimization(
                    category, should_disable=True
                )

                service_info = self.services_manager.SERVICES.get(category)
                if success:
                    messages.append(_L("✅ Wyłączone: ", "✅ Turned off: ") + f"{self._name(category, service_info)}")
                    success_count += 1
                else:
                    messages.append(_L("❌ Nie udało się: ", "❌ Failed: ") + f"{self._name(category, service_info)}")
                    fail_count += 1

        messages.extend([
            "",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            _L(f"Gotowe. Wyłączone grupy usług: {success_count}", f"Done. Groups of services turned off: {success_count}"),
        ])

        if fail_count > 0:
            messages.append(_L(
                f"Nie udało się: {fail_count} (może być potrzebny administrator)",
                f"Failed: {fail_count} (may need administrator)"))

        messages.extend([
            "",
            _L("Cofnięcie: napisz „restore services”", "Undo: type 'restore services'"),
            _L("Stan usług: napisz „service status”", "State of the services: type 'service status'"),
        ])

        self.state = "done"
        return messages

    def is_active(self):
        """Check if wizard is currently active"""
        return self.state in ["intro", "questions", "confirmation"]

    def reset(self):
        """Reset wizard to initial state"""
        self.state = "idle"
        self.current_question = 0
        self.user_responses = {}
