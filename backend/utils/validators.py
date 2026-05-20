from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, field_validator, model_validator


class VentilatorParamsInput(BaseModel):
    mode: str = "VCV"
    tidal_volume: Optional[float] = None   # ml
    respiratory_rate: float = 14.0         # breaths/min
    peep: float = 5.0                      # cmH2O
    fio2: float = 0.4                      # fraction
    ie_ratio: float = 0.333               # I/(I+E)
    pinsp: Optional[float] = None          # cmH2O above PEEP (PCV)
    psupport: Optional[float] = None       # cmH2O above PEEP (PSV/SIMV)

    @field_validator("mode")
    @classmethod
    def mode_must_be_valid(cls, v: str) -> str:
        valid = {"VCV", "PCV", "PSV", "SIMV"}
        v = v.upper()
        if v not in valid:
            raise ValueError(f"mode must be one of {valid}, got '{v}'")
        return v

    @field_validator("tidal_volume")
    @classmethod
    def tidal_volume_range(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (200 <= v <= 900):
            raise ValueError(f"tidal_volume must be 200–900 ml, got {v}")
        return v

    @field_validator("respiratory_rate")
    @classmethod
    def rr_range(cls, v: float) -> float:
        if not (4 <= v <= 40):
            raise ValueError(f"respiratory_rate must be 4–40, got {v}")
        return v

    @field_validator("peep")
    @classmethod
    def peep_range(cls, v: float) -> float:
        if not (0 <= v <= 24):
            raise ValueError(f"peep must be 0–24 cmH2O, got {v}")
        return v

    @field_validator("fio2")
    @classmethod
    def fio2_range(cls, v: float) -> float:
        if not (0.21 <= v <= 1.0):
            raise ValueError(f"fio2 must be 0.21–1.0, got {v}")
        return v

    @field_validator("ie_ratio")
    @classmethod
    def ie_ratio_range(cls, v: float) -> float:
        # ie_ratio = I/(I+E): 1:4 → 0.2, 1:2 → 0.333, 1:1 → 0.5, 2:1 → 0.667
        if not (0.2 <= v <= 0.8):
            raise ValueError(f"ie_ratio must be 0.2–0.8 (i.e. I:E from 1:4 to 4:1), got {v}")
        return v

    @field_validator("pinsp")
    @classmethod
    def pinsp_range(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (5 <= v <= 40):
            raise ValueError(f"pinsp must be 5–40 cmH2O, got {v}")
        return v

    @field_validator("psupport")
    @classmethod
    def psupport_range(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (0 <= v <= 30):
            raise ValueError(f"psupport must be 0–30 cmH2O, got {v}")
        return v

    @model_validator(mode="after")
    def mode_requires_params(self) -> "VentilatorParamsInput":
        if self.mode == "VCV" and self.tidal_volume is None:
            raise ValueError("VCV mode requires tidal_volume")
        if self.mode == "PCV" and self.pinsp is None:
            raise ValueError("PCV mode requires pinsp")
        return self


def validate_ventilator_params(raw: dict) -> tuple[VentilatorParamsInput, list[str]]:
    """Returns (validated_params, error_messages). errors is empty on success."""
    try:
        params = VentilatorParamsInput(**raw)
        return params, []
    except Exception as e:
        errors = [str(err["msg"]) for err in e.errors()] if hasattr(e, "errors") else [str(e)]
        return None, errors
