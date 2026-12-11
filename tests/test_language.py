from __future__ import annotations

import pytest

from emoscope.language import SPANISH_ERROR, ensure_spanish, is_spanish


class TestAcceptedSpanish:
    @pytest.mark.parametrize(
        "text",
        [
            "Llevo 40 minutos en la fila y nadie atiende la caja.",
            "el delivery llegó tarde",
            "El delivery fue terrible.",
            "pésimo el wifi",
            "Thanks, el pedido llegó bien",
            "gracias por todo",
            "Hola",
            "   ",
        ],
    )
    def test_accepts_spanish_and_informal_text(self, text):
        assert is_spanish(text) is True

    def test_empty_or_punctuation_is_not_rejected(self):
        assert is_spanish("12345") is True


class TestRejectedForeign:
    @pytest.mark.parametrize(
        "text",
        [
            "Hello, how are you? This is a completely English sentence.",
            "Good morning",
            "Good morning, I would like a refund please.",
            "Olá, gostaria de falar com o atendente agora.",
            "O atendimento foi péssimo e ninguém respondeu.",
            "Bonjour, je voudrais un remboursement s'il vous plaît.",
            "Le service était terrible et personne ne répond.",
            "Buongiorno, vorrei un rimborso per favore.",
            "Il servizio era pessimo e nessuno ha risposto.",
            "Guten Morgen, ich möchte bitte eine Rückerstattung für den schlechten Service.",
            "Los geht's, ich möchte eine Rückerstattung für den schlechten Service.",
            "Goedemorgen, ik wil graag een terugbetaling voor de slechte service.",
            "Доброе утро, я хочу вернуть деньги за плохое обслуживание.",
            "おはようございます。返金をお願いします。",
            "早上好\uff0c我想申请退款。",
            "안녕하세요, 환불을 원합니다.",
            "صباح الخير، أريد استرداد أموالي.",
            "Καλημέρα, θα ήθελα επιστροφή χρημάτων.",
            "God morgon, jag vill ha en återbetalning.",
            "G\u00fcnayd\u0131n, para iadesi istiyorum.",
            "Dzień dobry, chciałbym otrzymać zwrot pieniędzy.",
        ],
    )
    def test_rejects_clear_other_language(self, text):
        assert is_spanish(text) is False


class TestEnsureSpanish:
    def test_raises_contractual_message(self):
        with pytest.raises(ValueError) as error:
            ensure_spanish("Good morning, I would like a refund please.")
        assert str(error.value) == SPANISH_ERROR

    def test_does_not_raise_for_spanish(self):
        ensure_spanish("el delivery llegó tarde")
