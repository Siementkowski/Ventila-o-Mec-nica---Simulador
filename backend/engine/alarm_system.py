from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import List


class AlarmSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class Alarm:
    code: str
    message: str
    severity: AlarmSeverity
    value: float
    threshold: float


class AlarmSystem:
    """
    Evaluates current patient/ventilator state and returns active alarms.
    Thresholds follow standard ICU ventilator alarm recommendations.
    """

    # (code, message, severity, param_key, operator, threshold)
    _RULES = [
        ("SPO2_LOW",       "SpO2 crítica",                   AlarmSeverity.CRITICAL, "SpO2_pct",        "<",  90.0),
        ("SPO2_WARN",      "SpO2 limítrofe",                 AlarmSeverity.HIGH,     "SpO2_pct",        "<",  94.0),
        ("PPLAT_HIGH",     "Pressão de platô elevada (VILI)",AlarmSeverity.HIGH,     "Pplat",           ">",  30.0),
        ("DP_HIGH",        "Driving pressure > 15 cmH2O",    AlarmSeverity.HIGH,     "driving_pressure",">",  15.0),
        ("AUTO_PEEP",      "Auto-PEEP detectado",            AlarmSeverity.MEDIUM,   "auto_peep",       ">",   5.0),
        ("PPEAK_HIGH",     "Pressão de pico elevada",        AlarmSeverity.HIGH,     "Ppeak",           ">",  45.0),
        ("RR_HIGH",        "Frequência respiratória alta",   AlarmSeverity.MEDIUM,   "rr_effective",    ">",  35.0),
        ("PACO2_HIGH",     "Hipercapnia grave",              AlarmSeverity.HIGH,     "PaCO2",           ">",  60.0),
        ("PACO2_LOW",      "Hipocapnia grave",               AlarmSeverity.HIGH,     "PaCO2",           "<",  25.0),
        ("PACO2_WARN_LOW", "PaCO2 baixa — vasoconstrição?",  AlarmSeverity.MEDIUM,   "PaCO2",           "<",  30.0),
        ("FIO2_TOXIC",     "FiO2 = 1.0 — risco de toxicidade", AlarmSeverity.MEDIUM, "FiO2_pct",       ">=", 100.0),
        ("PH_LOW",         "Acidose grave",                  AlarmSeverity.HIGH,     "pH",              "<",   7.20),
        ("PH_HIGH",        "Alcalose grave",                 AlarmSeverity.HIGH,     "pH",              ">",   7.55),
    ]

    def evaluate(self, state: dict) -> List[Alarm]:
        """
        state dict keys: SpO2_pct, Pplat, driving_pressure, auto_peep, Ppeak,
                         rr_effective, PaCO2, FiO2_pct, pH
        Returns list of active Alarm objects (may be empty).
        """
        alarms: List[Alarm] = []
        for code, msg, severity, key, op, threshold in self._RULES:
            value = state.get(key)
            if value is None:
                continue
            triggered = (
                (op == "<"  and value < threshold) or
                (op == ">"  and value > threshold) or
                (op == ">=" and value >= threshold)
            )
            if triggered:
                alarms.append(Alarm(
                    code=code,
                    message=msg,
                    severity=severity,
                    value=round(value, 2),
                    threshold=threshold,
                ))
        # Deduplicate: if CRITICAL fires, suppress the less-severe variant
        codes = {a.code for a in alarms}
        if "SPO2_LOW" in codes:
            alarms = [a for a in alarms if a.code != "SPO2_WARN"]
        return alarms
