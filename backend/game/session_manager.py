from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from copy import deepcopy

from engine.case_loader import CaseLoader, PatientCase
from engine.physiological_model import PhysiologicalModel, PatientState
from engine.ventilator_modes import VentilatorSettings, VentilatorMode
from engine.alarm_system import AlarmSystem
from game.scoring import ScoringEngine, SessionScore


@dataclass
class VentilatorChange:
    tick: int
    param: str
    old_value: Any
    new_value: Any


@dataclass
class GameSession:
    session_id: str
    case: PatientCase
    model: PhysiologicalModel
    settings: VentilatorSettings
    alarm_system: AlarmSystem
    scoring: ScoringEngine

    tick: int = 0
    status: str = "waiting"   # waiting | ongoing | victory | defeat
    defeat_reason: str = ""
    victory_message: str = ""

    history: List[VentilatorChange] = field(default_factory=list)
    narrative_queue: List[dict] = field(default_factory=list)

    last_state: Optional[PatientState] = None


@dataclass
class SessionSummary:
    session_id: str
    case_id: str
    duration_ticks: int
    status: str
    defeat_reason: str
    score: Optional[SessionScore]
    history: List[VentilatorChange]


class SessionManager:
    def __init__(self, cases_dir: Optional[str] = None):
        self._loader = CaseLoader(cases_dir)
        self._sessions: Dict[str, GameSession] = {}

    # ── Public API ─────────────────────────────────────────────────────────

    def create_session(self, case_id: str) -> str:
        case = self._loader.load(case_id)
        session_id = str(uuid.uuid4())

        # Build default settings from case recommendations
        rec = case.recommended
        ibw = case.patient.ibw_kg
        vt = (rec.VC_ml_kg * ibw) if rec.VC_ml_kg else 450.0

        settings = VentilatorSettings(
            mode=VentilatorMode(rec.mode),
            tidal_volume_ml=round(vt, 0),
            rr_set=rec.RR,
            peep=rec.PEEP,
            fio2=rec.FiO2,
            ie_ratio=rec.ie_ratio,
            p_insp=rec.Pinsp or 15.0,
            p_support=rec.Psupport or 8.0,
        )

        session = GameSession(
            session_id=session_id,
            case=case,
            model=PhysiologicalModel(case),
            settings=settings,
            alarm_system=AlarmSystem(),
            scoring=ScoringEngine(case),
        )
        self._sessions[session_id] = session
        return session_id

    def get_session(self, session_id: str) -> Optional[GameSession]:
        return self._sessions.get(session_id)

    def start_session(self, session_id: str):
        session = self._get_or_raise(session_id)
        if session.status == "waiting":
            session.status = "ongoing"
            # Prime first state without advancing tick
            session.last_state = session.model.tick(session.settings)
            session.tick = 1

    def update_ventilator(self, session_id: str, params: dict):
        session = self._get_or_raise(session_id)
        if session.status != "ongoing":
            return

        old_settings = deepcopy(session.settings)
        s = session.settings

        mapping = {
            "mode": ("mode", lambda v: VentilatorMode(v.upper())),
            "tidal_volume": ("tidal_volume_ml", float),
            "respiratory_rate": ("rr_set", float),
            "peep": ("peep", float),
            "fio2": ("fio2", float),
            "ie_ratio": ("ie_ratio", float),
            "pinsp": ("p_insp", float),
            "psupport": ("p_support", float),
        }

        for input_key, (attr, cast) in mapping.items():
            if input_key in params and params[input_key] is not None:
                old_val = getattr(s, attr)
                new_val = cast(params[input_key])
                if old_val != new_val:
                    setattr(s, attr, new_val)
                    session.history.append(VentilatorChange(
                        tick=session.tick,
                        param=attr,
                        old_value=old_val,
                        new_value=new_val,
                    ))

    def tick(self, session_id: str) -> Optional[dict]:
        """
        Advance one second. Returns serialisable dict for WebSocket broadcast,
        or None if session is not ongoing.
        """
        session = self._get_or_raise(session_id)
        if session.status != "ongoing":
            return None

        state = session.model.tick(session.settings)
        session.last_state = state
        session.tick += 1

        alarms = session.alarm_system.evaluate(self._alarm_dict(state, session.settings))
        scoring_events = session.scoring.evaluate_tick(session.tick, state, session.settings)

        # Check defeat
        defeat_reason = self._check_defeat(session, state)
        if defeat_reason:
            session.status = "defeat"
            session.defeat_reason = defeat_reason

        # Check victory
        if session.status == "ongoing":
            victory = self._check_victory(session, state)
            if victory:
                session.status = "victory"
                session.victory_message = session.case.victory_condition.get(
                    "description", "Paciente estabilizado com sucesso."
                )

        # Narrative events from deterioration
        narrative = None
        if state.deterioration_events:
            narrative = {
                "message": state.deterioration_events[0],
                "severity": "warning",
            }

        return {
            "type": "patient_state",
            "timestamp": session.tick,
            "vitals": {
                "spo2": round(state.SpO2 * 100, 1),
                "pao2": round(state.PaO2, 1),
                "paco2": round(state.PaCO2, 1),
                "ph": round(state.pH, 3),
                "hco3": round(state.HCO3, 1),
                "heart_rate": round(state.HR, 0),
                "bp_systolic": round(state.SBP, 0),
                "bp_diastolic": round(state.DBP, 0),
                "temperature": round(session.case.vitals.temperature, 1),
                "respiratory_rate": round(state.rr_effective, 1),
            },
            "ventilator_readings": {
                "ppeak": round(state.Ppeak, 1),
                "pplat": round(state.Pplat, 1),
                "driving_pressure": round(state.driving_pressure, 1),
                "auto_peep": round(state.auto_peep, 2),
                "tidal_volume_exhaled": round(state.tidal_volume_ml, 0),
                "minute_ventilation": round(state.minute_volume_lpm, 2),
                "compliance": round(state.Crs_dynamic, 1),
            },
            "alarms": [
                {"level": a.severity.value, "code": a.code, "message": a.message}
                for a in alarms
            ],
            "game_status": session.status,
            "narrative_update": narrative,
            "defeat_reason": session.defeat_reason if session.status == "defeat" else None,
            "victory_message": session.victory_message if session.status == "victory" else None,
        }

    def attempt_extubation(self, session_id: str) -> dict:
        session = self._get_or_raise(session_id)
        if session.status != "ongoing":
            return {"success": False, "reason": "Sessão não está em andamento."}

        state = session.last_state
        if state is None:
            return {"success": False, "reason": "Sem dados de estado disponíveis."}

        vc = session.case.victory_condition
        issues = []

        if state.SpO2 < vc.get("SpO2_min", 0.95):
            issues.append(f"SpO2={state.SpO2*100:.1f}% < {vc.get('SpO2_min',0.95)*100:.0f}%")
        if state.PaCO2 > vc.get("PaCO2_max", 50):
            issues.append(f"PaCO2={state.PaCO2:.0f} > {vc.get('PaCO2_max',50)} mmHg")
        if state.rr_effective > vc.get("RR_max", 30):
            issues.append(f"FR={state.rr_effective:.0f} > {vc.get('RR_max',30)}")

        if issues:
            return {
                "success": False,
                "reason": "Critérios de extubação não atingidos: " + "; ".join(issues),
            }

        session.status = "victory"
        session.victory_message = "Extubação bem-sucedida! Paciente em ar ambiente."
        return {"success": True, "reason": ""}

    def end_session(self, session_id: str) -> SessionSummary:
        session = self._get_or_raise(session_id)
        score = session.scoring.finalize(session.tick)
        return SessionSummary(
            session_id=session_id,
            case_id=session.case.id,
            duration_ticks=session.tick,
            status=session.status,
            defeat_reason=session.defeat_reason,
            score=score,
            history=session.history,
        )

    def list_cases(self) -> list[dict]:
        cases = self._loader.load_all()
        return [
            {
                "id": c.id,
                "name": c.name,
                "pathology": c.pathology,
                "difficulty": c.difficulty,
                "narrative_intro": c.narrative_intro,
            }
            for c in cases
        ]

    def get_case_detail(self, case_id: str) -> Optional[dict]:
        try:
            c = self._loader.load(case_id)
        except FileNotFoundError:
            return None
        return {
            "id": c.id,
            "name": c.name,
            "pathology": c.pathology,
            "difficulty": c.difficulty,
            "narrative_intro": c.narrative_intro,
            "clinical_context": c.clinical_context,
            "patient": {
                "age": c.patient.age,
                "weight_kg": c.patient.weight_kg,
                "height_cm": c.patient.height_cm,
                "sex": c.patient.sex,
                "ibw_kg": round(c.patient.ibw_kg, 1),
            },
            "initial_vitals": {
                "spo2": round(c.vitals.SpO2 * 100, 1),
                "pao2": c.vitals.PaO2,
                "paco2": c.vitals.PaCO2,
                "ph": c.vitals.pH,
                "hco3": c.vitals.HCO3,
                "hr": c.vitals.HR,
                "sbp": c.vitals.SBP,
                "dbp": c.vitals.DBP,
            },
        }

    # ── Private ────────────────────────────────────────────────────────────

    def _get_or_raise(self, session_id: str) -> GameSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Session '{session_id}' not found.")
        return session

    @staticmethod
    def _alarm_dict(state: PatientState, settings: VentilatorSettings) -> dict:
        return {
            "SpO2_pct": state.SpO2 * 100,
            "Pplat": state.Pplat,
            "driving_pressure": state.driving_pressure,
            "auto_peep": state.auto_peep,
            "Ppeak": state.Ppeak,
            "rr_effective": state.rr_effective,
            "PaCO2": state.PaCO2,
            "FiO2_pct": settings.fio2 * 100,
            "pH": state.pH,
        }

    def _check_defeat(self, session: GameSession, state: PatientState) -> Optional[str]:
        dc = session.case.defeat_condition
        if state.SpO2 * 100 < dc.get("SpO2_min", 0) * 100:
            return f"SpO2 caiu para {state.SpO2*100:.1f}% — " + dc.get("description", "")
        if state.SBP < dc.get("SBP_min", 0):
            return f"Colapso hemodinâmico: PAS={state.SBP:.0f} mmHg — " + dc.get("description", "")
        if state.PaCO2 > dc.get("PaCO2_max", 9999):
            return f"Hipercapnia incontrolável: PaCO2={state.PaCO2:.0f} mmHg"
        if state.PaCO2 < dc.get("PaCO2_min", 0):
            return f"Hipocapnia grave: PaCO2={state.PaCO2:.0f} mmHg"
        return None

    def _check_victory(self, session: GameSession, state: PatientState) -> bool:
        vc = session.case.victory_condition
        sustained = vc.get("sustained_ticks", 60)

        checks = {
            "spo2": state.SpO2 >= vc.get("SpO2_min", 0),
            "pao2": state.PaO2 >= vc.get("PaO2_min", 0),
            "paco2_max": state.PaCO2 <= vc.get("PaCO2_max", 9999),
            "paco2_min": state.PaCO2 >= vc.get("PaCO2_min", 0),
            "pplat": state.Pplat <= vc.get("Pplat_max", 9999),
            "auto_peep": state.auto_peep <= vc.get("auto_peep_max", 9999),
            "ph": state.pH >= vc.get("pH_min", 0),
            "ppeak": state.Ppeak <= vc.get("Ppeak_max", 9999),
        }
        all_met = all(checks.values())

        key = "victory_streak"
        if all_met:
            session.__dict__.setdefault("_victory_streak", 0)
            session.__dict__["_victory_streak"] += 1
            return session.__dict__["_victory_streak"] >= sustained
        else:
            session.__dict__["_victory_streak"] = 0
            return False
