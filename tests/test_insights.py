from __future__ import annotations

import pytest

from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.insights import NpsClass, build_report, classify_nps, value_at_risk
from emoscope.insights.relationship import keywords, nps_zone
from emoscope.repository import EmailDelivery, StoredAnalysis


def _analysis(
    analysis_id: str,
    text: str,
    *,
    sentiment: Sentiment,
    sentiment_score: float = 0.9,
    emotion: Emotion = Emotion.OTHERS,
    emotion_score: float = 0.9,
    urgent: bool = False,
    reviewed: bool = False,
) -> Analysis:
    return Analysis(
        id=analysis_id,
        text=text,
        sentiment=sentiment,
        sentiment_score=sentiment_score,
        emotion=emotion,
        emotion_score=emotion_score,
        urgent=urgent,
        model_version="test",
        reviewed=reviewed,
    )


def _stored(analysis: Analysis, created_at: str = "2026-12-10T15:00:00+00:00") -> StoredAnalysis:
    return StoredAnalysis(created_at=created_at, analysis=analysis)


def _delivery(
    analysis_id: str,
    created_at: str,
    status: str = "sent",
    kind: str = "reply",
) -> EmailDelivery:
    return EmailDelivery(
        id=f"d-{analysis_id}-{created_at}-{kind}",
        analysis_id=analysis_id,
        kind=kind,
        recipient_masked="c***@x.com",
        status=status,
        provider_id="p",
        error_code=None,
        created_at=created_at,
    )


class TestClassifyNps:
    def test_negative_sentiment_is_detractor(self):
        item = _analysis("1", "Muy mal", sentiment=Sentiment.NEG, sentiment_score=0.4)
        assert classify_nps(item) is NpsClass.DETRACTOR

    def test_neutral_with_confident_anger_is_detractor(self):
        item = _analysis(
            "1", "Otra vez", sentiment=Sentiment.NEU, emotion=Emotion.ANGER, emotion_score=0.6
        )
        assert classify_nps(item) is NpsClass.DETRACTOR

    def test_neutral_with_weak_disgust_is_passive(self):
        item = _analysis(
            "1", "Bueno", sentiment=Sentiment.NEU, emotion=Emotion.DISGUST, emotion_score=0.3
        )
        assert classify_nps(item) is NpsClass.PASSIVE

    def test_confident_positive_is_promoter(self):
        item = _analysis("1", "Genial", sentiment=Sentiment.POS, sentiment_score=0.6)
        assert classify_nps(item) is NpsClass.PROMOTER

    def test_weak_positive_is_passive(self):
        item = _analysis("1", "Bien", sentiment=Sentiment.POS, sentiment_score=0.59)
        assert classify_nps(item) is NpsClass.PASSIVE

    def test_positive_with_confident_anger_is_detractor(self):
        item = _analysis("1", "Gracias por nada", sentiment=Sentiment.POS, emotion=Emotion.ANGER)
        assert classify_nps(item) is NpsClass.DETRACTOR

    def test_labels_in_spanish(self):
        assert NpsClass.PROMOTER.label_es == "Promotores"
        assert NpsClass.DETRACTOR.label_es == "Detractores"


class TestNpsZone:
    @pytest.mark.parametrize(
        ("index", "zone"),
        [(100, "excellent"), (50, "excellent"), (20, "good"), (0, "fragile"), (-1, "critical")],
    )
    def test_zones(self, index, zone):
        assert nps_zone(index)[0] == zone


class TestKeywords:
    def test_removes_stopwords_short_words_and_accents(self):
        assert keywords("El envío llegó tardísimo y sin factura") == {
            "envio",
            "llego",
            "tardisimo",
            "factura",
        }

    def test_keeps_enye_and_ignores_masked_data(self):
        words = keywords("Escribí a [EMAIL] por la contraseña de [NOMBRE]")
        assert "contraseña" in words
        assert "email" not in words
        assert "nombre" not in words


class TestBuildReport:
    def _history(self):
        return [
            _stored(
                _analysis(
                    "p1",
                    "Excelente atención del equipo",
                    sentiment=Sentiment.POS,
                    emotion=Emotion.JOY,
                ),
                "2026-12-09T15:00:00+00:00",
            ),
            _stored(
                _analysis("p2", "Excelente producto", sentiment=Sentiment.POS),
                "2026-12-10T15:00:00+00:00",
            ),
            _stored(
                _analysis("n1", "La factura llegó tarde", sentiment=Sentiment.NEU),
                "2026-12-10T15:00:00+00:00",
            ),
            _stored(
                _analysis(
                    "d1",
                    "El envío llegó roto, pésimo",
                    sentiment=Sentiment.NEG,
                    emotion=Emotion.ANGER,
                    urgent=True,
                ),
                "2026-12-10T15:00:00+00:00",
            ),
            _stored(
                _analysis(
                    "d2",
                    "El envío nunca llegó",
                    sentiment=Sentiment.NEG,
                    emotion=Emotion.SADNESS,
                    reviewed=True,
                ),
                "2026-12-10T15:00:00+00:00",
            ),
        ]

    def test_counts_and_index(self):
        report = build_report(self._history())
        assert report.total == 5
        assert (report.promoters, report.passives, report.detractors) == (2, 1, 2)
        assert report.index == 0
        assert report.zone == "fragile"
        assert report.promoter_percent == 40.0
        assert report.has_data

    def test_segments_follow_urgency_rule(self):
        report = build_report(self._history())
        counts = {segment.key: segment.count for segment in report.segments}
        assert counts == {"critical": 1, "at_risk": 1, "silent": 1, "ambassadors": 2}
        assert report.segments[0].key == "critical"
        assert all(s.play.action and s.play.owner and s.play.sla for s in report.segments)

    def test_closed_loop_uses_review_and_sent_emails(self):
        deliveries = {
            "d1": [
                _delivery("d1", "2026-12-10T17:00:00+00:00"),
                _delivery("d1", "2026-12-10T16:00:00+00:00", status="failed"),
            ]
        }
        loop = build_report(self._history(), deliveries).closed_loop
        assert loop.detractors == 2
        assert loop.reviewed == 1
        assert loop.contacted == 1
        assert loop.attended == 2
        assert loop.open == 0
        assert loop.rate == 100.0
        assert loop.median_hours_to_contact == 2.0

    def test_failed_email_does_not_close_the_loop(self):
        deliveries = {"d1": [_delivery("d1", "2026-12-10T16:00:00+00:00", status="failed")]}
        loop = build_report(self._history(), deliveries).closed_loop
        assert loop.contacted == 0
        assert loop.open == 1
        assert loop.median_hours_to_contact is None

    def test_internal_report_does_not_count_as_customer_contact(self):
        deliveries = {
            "d1": [
                _delivery(
                    "d1",
                    "2026-12-10T16:00:00+00:00",
                    kind="report",
                )
            ]
        }
        loop = build_report(self._history(), deliveries).closed_loop
        assert loop.contacted == 0
        assert loop.open == 1
        assert loop.median_hours_to_contact is None

    def test_drivers_hidden_below_minimum_sample(self):
        report = build_report(self._history())
        assert report.pain_drivers == []
        assert report.loyalty_drivers == []
        assert report.driver_min_sample == 10

    def test_drivers_require_significance(self):
        history = [
            _stored(_analysis(f"d{i}", "El envío llegó roto otra vez", sentiment=Sentiment.NEG))
            for i in range(8)
        ]
        history += [
            _stored(_analysis(f"d{i}", "La factura vino mal", sentiment=Sentiment.NEG))
            for i in range(8, 12)
        ]
        history += [
            _stored(_analysis(f"p{i}", "Excelente atención del asesor", sentiment=Sentiment.POS))
            for i in range(12)
        ]
        report = build_report(history)
        pain = {d.word: d for d in report.pain_drivers}
        loyalty = {d.word for d in report.loyalty_drivers}
        assert "envio" in pain
        assert pain["envio"].p_value < 0.05
        assert pain["envio"].percent == 66.7
        assert "excelente" in loyalty
        assert not set(pain) & loyalty
        # «factura» aparece en 4 de 12 detractores y 0 de 12 promotores: p = 0,047
        assert "factura" in pain

    def test_index_margin(self):
        report = build_report(self._history())
        assert report.index_margin > 0
        assert report.index_low <= report.index <= report.index_high
        assert report.small_sample

    def test_trend_groups_by_day(self):
        report = build_report(self._history())
        assert [p.total for p in report.trend] == [1, 4]
        assert report.trend[0].index == 100
        assert report.trend[-1].index == -25
        assert report.trend[-1].label

    def test_trend_respects_day_limit(self):
        assert len(build_report(self._history(), trend_days=1).trend) == 1

    def test_detractor_emotions(self):
        labels = {label for label, _, _ in build_report(self._history()).detractor_emotions}
        assert labels == {"Enojo", "Tristeza"}

    def test_readings_prioritize_open_detractors(self):
        readings = build_report(self._history()).readings
        assert readings[0].startswith("1 detractor sigue")
        assert any("embajadores" in note for note in readings)
        assert len(readings) <= 4

    def test_empty_history(self):
        report = build_report([])
        assert report.total == 0
        assert not report.has_data
        assert report.index == 0
        assert report.readings == []
        assert report.closed_loop.rate == 0.0
        assert report.pain_drivers == []


class TestValueAtRisk:
    def test_amounts(self):
        result = value_at_risk(
            detractors=10, open_detractors=4, customer_value=1000, churn_rate=0.3, reach=2
        )
        assert result.customers_at_risk == 20
        assert result.amount_at_risk == 6000
        assert result.amount_unattended == 2400

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"detractors": -1},
            {"open_detractors": 11},
            {"customer_value": -5},
            {"customer_value": float("inf")},
            {"customer_value": True},
            {"churn_rate": 1.5},
            {"churn_rate": "0.3"},
            {"reach": 0},
            {"reach": 1.5},
        ],
    )
    def test_rejects_invalid_inputs(self, kwargs):
        base = {
            "detractors": 10,
            "open_detractors": 4,
            "customer_value": 1000,
            "churn_rate": 0.3,
            "reach": 1,
        }
        with pytest.raises(ValueError):
            value_at_risk(**{**base, **kwargs})


class TestStatistics:
    def test_fisher_matches_reference_values(self):
        from emoscope.insights.relationship import fisher_greater

        # Tabla [[3, 1], [1, 3]] (té de la dama): p de una cola = 17/70
        assert fisher_greater(3, 4, 1, 4) == pytest.approx(17 / 70)
        assert fisher_greater(0, 5, 5, 5) == 1.0
        assert fisher_greater(5, 5, 0, 5) == pytest.approx(1 / 252)

    @pytest.mark.parametrize("args", [(-1, 2, 0, 2), (3, 2, 0, 2), (1, 2, 3, 2), (True, 2, 0, 2)])
    def test_fisher_rejects_invalid(self, args):
        from emoscope.insights.relationship import fisher_greater

        with pytest.raises(ValueError):
            fisher_greater(*args)

    def test_nps_margin_reference(self):
        from emoscope.insights.relationship import nps_margin

        # 50% promotores, 20% detractores, n=100: var = (0.7 - 0.09)/100 -> ±15.3 pts
        assert nps_margin(50, 20, 100) == 15.3
        assert nps_margin(0, 0, 0) == 0.0
        assert nps_margin(100, 0, 100) == 0.0
