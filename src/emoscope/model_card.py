"""Model Cards y licencias de los modelos base.

Los datos se tomaron de los Model Cards de Hugging Face y del LICENSE.md de
pysentimiento. Los pesos se distribuyen para uso académico/investigación y no
comercial; el proyecto debe respetar esa restricción.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelCard:
    model_id: str
    task: str
    language: str
    base_model: str
    training_data: str
    metrics: Mapping[str, float]
    weights_mb: int
    license_name: str
    license_url: str
    commercial_use: bool
    hardware: str
    version: str
    limitations: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.model_id.strip():
            raise ValueError("model_id es obligatorio")
        if not self.task.strip():
            raise ValueError("task es obligatorio")
        if self.weights_mb <= 0:
            raise ValueError("weights_mb debe ser positivo")
        if not self.metrics:
            raise ValueError("metrics no puede estar vacío")
        for name, value in self.metrics.items():
            if not isinstance(value, (int, float)) or not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"La métrica {name} debe estar entre 0 y 1")
        if not self.license_name.strip() or not self.license_url.startswith("http"):
            raise ValueError("La licencia debe tener nombre y URL")
        if not self.commercial_use and "no comercial" not in self.license_name.lower():
            raise ValueError("Una licencia no comercial debe declararlo")

    @property
    def academic_only(self) -> bool:
        return not self.commercial_use

    @property
    def license_summary(self) -> str:
        scope = "uso académico/no comercial" if self.academic_only else "uso comercial permitido"
        return f"{self.license_name} ({scope})"

    def to_dict(self) -> dict[str, object]:
        return {
            "model_id": self.model_id,
            "task": self.task,
            "language": self.language,
            "base_model": self.base_model,
            "training_data": self.training_data,
            "metrics": dict(self.metrics),
            "weights_mb": self.weights_mb,
            "license_name": self.license_name,
            "license_url": self.license_url,
            "commercial_use": self.commercial_use,
            "hardware": self.hardware,
            "version": self.version,
            "limitations": list(self.limitations),
        }


EMOTION_MODEL = ModelCard(
    model_id="pysentimiento/robertuito-emotion-analysis",
    task="Clasificación de emociones (6 Ekman + others)",
    language="es",
    base_model="RoBERTuito (RoBERTa entrenado con tuits en español)",
    training_data="TASS 2020 Task 2, aproximadamente 5.000 tuits",
    metrics={"macro_f1": 0.560},
    weights_mb=435,
    license_name="pysentimiento no comercial / TASS Research-Non Commercial",
    license_url="https://github.com/pysentimiento/pysentimiento/blob/master/LICENSE.md",
    commercial_use=False,
    hardware="CPU; ~2 GB RAM para los dos modelos en ejecución",
    version="bcd6835f4d1ab1a061bd7437c9d762623c8437ad",
    limitations=(
        "Entrenado con tuits, no con reseñas de clientes.",
        "Puede fallar con sarcasmo, ironía o lenguaje corporativo.",
        "La cobertura de dialectos y registros es limitada.",
    ),
)

SENTIMENT_MODEL = ModelCard(
    model_id="pysentimiento/robertuito-sentiment-analysis",
    task="Clasificación de sentimiento POS / NEU / NEG",
    language="es",
    base_model="RoBERTuito (RoBERTa entrenado con tuits en español)",
    training_data="TASS 2020, aproximadamente 5.000 tuits",
    metrics={"macro_f1": 0.705},
    weights_mb=435,
    license_name="pysentimiento no comercial / TASS Research-Non Commercial",
    license_url="https://github.com/pysentimiento/pysentimiento/blob/master/LICENSE.md",
    commercial_use=False,
    hardware="CPU; ~2 GB RAM para los dos modelos en ejecución",
    version="a2cc0f67ebd705c55191e25a05ba23d885fcc09b",
    limitations=(
        "Entrenado con tuits, no con reseñas de clientes.",
        "Las clases pueden estar desbalanceadas en dominios nuevos.",
        "No sustituye la revisión humana de una queja urgente.",
    ),
)

MODEL_CARDS: tuple[ModelCard, ...] = (EMOTION_MODEL, SENTIMENT_MODEL)
MODEL_CARDS_BY_ID = {card.model_id: card for card in MODEL_CARDS}


def license_notice() -> str:
    return (
        "Uso académico y de investigación, no comercial. Los modelos se entrenaron "
        "con TASS 2020 y están sujetos a la licencia Research/Non Commercial de TASS. "
        "No usar en producción comercial sin autorización."
    )
