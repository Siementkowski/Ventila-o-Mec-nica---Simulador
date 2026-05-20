from __future__ import annotations
import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class DeteriorationTrigger:
    condition_param: str       # e.g. "PEEP", "PaCO2", "auto_peep", "driving_pressure"
    operator: str              # "<", ">", ">="
    threshold: float
    duration_ticks: int        # must be active for this many ticks before firing
    effect: Dict[str, float]   # e.g. {"shunt_delta": 0.03, "Crs_delta": -2.0}
    description: str = ""
    # runtime state (not from JSON)
    active_ticks: int = field(default=0, repr=False)


@dataclass
class PatientBaseline:
    age: int
    weight_kg: float
    height_cm: float
    sex: str  # "M" or "F"

    @property
    def ibw_kg(self) -> float:
        """Ideal body weight (Devine formula)."""
        h = self.height_cm - 152.4
        if self.sex.upper() == "M":
            return 50.0 + 0.91 * h
        return 45.5 + 0.91 * h


@dataclass
class InitialPhysiology:
    Crs: float             # respiratory system compliance ml/cmH2O
    Raw: float             # airway resistance cmH2O/L/s
    shunt: float           # intrapulmonary shunt fraction (0–1)
    drive_co2: float       # metabolic CO2 production multiplier (1.0 = normal 200 ml/min)
    FRC: float             # functional residual capacity ml
    auto_peep_tendency: bool


@dataclass
class InitialVitals:
    SpO2: float     # fraction 0–1
    PaO2: float     # mmHg
    PaCO2: float    # mmHg
    pH: float
    HCO3: float     # mEq/L
    HR: float       # bpm
    SBP: float      # mmHg
    DBP: float      # mmHg
    temperature: float  # °C


@dataclass
class RecommendedSettings:
    mode: str
    VC_ml_kg: Optional[float]
    RR: float
    PEEP: float
    FiO2: float
    Pinsp: Optional[float]
    Psupport: Optional[float]
    ie_ratio: float  # I/(I+E)


@dataclass
class PatientCase:
    id: str
    name: str
    pathology: str
    difficulty: str
    patient: PatientBaseline
    physiology: InitialPhysiology
    vitals: InitialVitals
    recommended: RecommendedSettings
    deterioration_triggers: List[DeteriorationTrigger]
    victory_condition: Dict[str, Any]
    defeat_condition: Dict[str, Any]
    narrative_intro: str
    clinical_context: str


class CaseLoader:
    _CASES_DIR = os.path.join(os.path.dirname(__file__), "..", "cases")

    def __init__(self, cases_dir: Optional[str] = None):
        self.cases_dir = cases_dir or self._CASES_DIR

    def load(self, case_id: str) -> PatientCase:
        filename = f"case_{case_id}.json"
        path = os.path.join(self.cases_dir, filename)
        if not os.path.exists(path):
            # Try direct path
            candidates = [f for f in os.listdir(self.cases_dir) if case_id in f]
            if not candidates:
                raise FileNotFoundError(f"Case file not found: {path}")
            path = os.path.join(self.cases_dir, candidates[0])
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return self._parse(data)

    def load_all(self) -> List[PatientCase]:
        cases = []
        for fname in sorted(os.listdir(self.cases_dir)):
            if fname.endswith(".json"):
                with open(os.path.join(self.cases_dir, fname), encoding="utf-8") as f:
                    data = json.load(f)
                cases.append(self._parse(data))
        return cases

    def _parse(self, d: dict) -> PatientCase:
        pb = d["patient_baseline"]
        ip = d["initial_physiology"]
        iv = d["initial_vitals"]
        rs = d["recommended_settings"]

        triggers = []
        for t in d.get("deterioration_triggers", []):
            triggers.append(DeteriorationTrigger(
                condition_param=t["condition_param"],
                operator=t["operator"],
                threshold=t["threshold"],
                duration_ticks=t["duration_ticks"],
                effect=t["effect"],
                description=t.get("description", ""),
            ))

        return PatientCase(
            id=d["id"],
            name=d["name"],
            pathology=d["pathology"],
            difficulty=d["difficulty"],
            patient=PatientBaseline(
                age=pb["age"],
                weight_kg=pb["weight_kg"],
                height_cm=pb["height_cm"],
                sex=pb["sex"],
            ),
            physiology=InitialPhysiology(
                Crs=ip["Crs"],
                Raw=ip["Raw"],
                shunt=ip["shunt"],
                drive_co2=ip["drive_co2"],
                FRC=ip["FRC"],
                auto_peep_tendency=ip["auto_peep_tendency"],
            ),
            vitals=InitialVitals(
                SpO2=iv["SpO2"],
                PaO2=iv["PaO2"],
                PaCO2=iv["PaCO2"],
                pH=iv["pH"],
                HCO3=iv["HCO3"],
                HR=iv["HR"],
                SBP=iv["SBP"],
                DBP=iv["DBP"],
                temperature=iv["temperature"],
            ),
            recommended=RecommendedSettings(
                mode=rs["mode"],
                VC_ml_kg=rs.get("VC_ml_kg"),
                RR=rs["RR"],
                PEEP=rs["PEEP"],
                FiO2=rs["FiO2"],
                Pinsp=rs.get("Pinsp"),
                Psupport=rs.get("Psupport"),
                ie_ratio=rs["ie_ratio"],
            ),
            deterioration_triggers=triggers,
            victory_condition=d.get("victory_condition", {}),
            defeat_condition=d.get("defeat_condition", {}),
            narrative_intro=d.get("narrative_intro", ""),
            clinical_context=d.get("clinical_context", ""),
        )

    def check_triggers(
        self,
        triggers: List[DeteriorationTrigger],
        current_state: dict,
        ventilator_params: dict,
    ) -> List[DeteriorationTrigger]:
        """
        Advance trigger timers based on current state. Returns list of
        triggers that just fired (reached duration_ticks threshold).
        """
        fired = []
        merged = {**current_state, **ventilator_params}
        for t in triggers:
            val = merged.get(t.condition_param)
            if val is None:
                continue
            condition_met = (
                (t.operator == "<"  and val < t.threshold) or
                (t.operator == ">"  and val > t.threshold) or
                (t.operator == ">=" and val >= t.threshold)
            )
            if condition_met:
                t.active_ticks += 1
                if t.active_ticks >= t.duration_ticks:
                    fired.append(t)
            else:
                t.active_ticks = max(0, t.active_ticks - 1)
        return fired
