"""
Physiological model for the ventilator simulator.

All equations are documented with source rationale.
IMPORTANT: This model must be reviewed by a clinician before educational use.

Key references:
  - West JB. Respiratory Physiology — The Essentials. 10th ed.
  - Tobin MJ. Principles and Practice of Mechanical Ventilation. 3rd ed.
  - ARDSNet protocol (NEJM 2000) for lung-protective ventilation targets.
"""
from __future__ import annotations
import math
from copy import deepcopy
from dataclasses import dataclass, field
from typing import List, Optional

from .ventilator_modes import VentilatorSettings, VentilatorOutput, compute_ventilator_output
from .case_loader import PatientCase, DeteriorationTrigger


# ── Constants ─────────────────────────────────────────────────────────────────
PATM = 760.0      # atmospheric pressure mmHg (sea level)
PH2O = 47.0       # saturated water vapor at 37°C mmHg
RQ   = 0.8        # respiratory quotient (CO2 produced / O2 consumed)
HB   = 14.0       # assumed hemoglobin g/dL (average ICU patient)
O2_CAP = 1.34     # O2 carrying capacity per g Hb (ml O2/g)
O2_DISSOLVE = 0.0031  # dissolved O2 coefficient ml/dL/mmHg
SVO2 = 0.75       # assumed mixed venous O2 saturation
PVO2 = 40.0       # assumed mixed venous PO2 mmHg
HILL_N = 2.7      # Hill exponent for O2-Hb dissociation
P50 = 26.8        # PO2 at 50% saturation mmHg (standard conditions)


# ── Data classes ──────────────────────────────────────────────────────────────

@dataclass
class PatientState:
    """Immutable snapshot of patient physiology at one tick."""
    tick: int

    # Gas exchange
    PaO2: float       # mmHg — arterial O2 partial pressure
    PaCO2: float      # mmHg — arterial CO2 partial pressure
    pH: float
    HCO3: float       # mEq/L — bicarbonate (slow renal compensation)
    SpO2: float       # fraction 0–1 — O2 saturation (pulse ox)

    # Respiratory mechanics
    Pplat: float          # cmH2O — plateau pressure
    Ppeak: float          # cmH2O — peak inspiratory pressure
    driving_pressure: float  # cmH2O = Pplat - PEEP
    auto_peep: float      # cmH2O — intrinsic PEEP
    Crs_dynamic: float    # ml/cmH2O — dynamic compliance

    # Ventilator output
    tidal_volume_ml: float
    rr_effective: float
    minute_volume_lpm: float

    # Cardiovascular
    HR: float     # bpm
    SBP: float    # mmHg
    DBP: float    # mmHg

    # Mutable physiology (degrades with bad settings)
    Crs: float    # current static compliance ml/cmH2O
    Raw: float    # current airway resistance cmH2O/L/s
    shunt: float  # current intrapulmonary shunt fraction

    # Meta
    deterioration_events: List[str] = field(default_factory=list)


# ── Helper functions ──────────────────────────────────────────────────────────

def _hill_saturation(pO2: float) -> float:
    """
    O2-Hb dissociation curve (Hill equation).
    SpO2 = PaO2^n / (P50^n + PaO2^n)
    Valid range approximation; real curve has sigmoidal asymmetry not captured here.
    """
    if pO2 <= 0:
        return 0.0
    n = HILL_N
    p50n = P50 ** n
    sat = (pO2 ** n) / (p50n + pO2 ** n)
    return min(1.0, max(0.0, sat))


def _o2_content(pO2: float, sO2: float) -> float:
    """CaO2 in ml O2 / dL blood."""
    return HB * O2_CAP * sO2 + O2_DISSOLVE * pO2


def _pao2_from_cao2(cao2: float, tol: float = 0.01, max_iter: int = 40) -> float:
    """
    Iteratively solve PaO2 from CaO2 using Hill equation.
    Uses bisection between 1 and 600 mmHg.
    """
    lo, hi = 1.0, 600.0
    for _ in range(max_iter):
        mid = (lo + hi) / 2.0
        s = _hill_saturation(mid)
        c = _o2_content(mid, s)
        if abs(c - cao2) < tol:
            return mid
        if c < cao2:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _effective_shunt(shunt_baseline: float, peep: float, k: float) -> float:
    """
    PEEP reduces shunt by recruiting collapsed alveoli.
    shunt_eff = shunt_base * exp(-k * max(0, PEEP - 3))
    k = 0.08 normal lung, 0.04 SDRA (less recruitable), 0.03 severe obstruction.
    Minimum physiological shunt ~0.02 (anatomical).
    """
    recruitment = max(0.0, peep - 3.0)
    eff = shunt_baseline * math.exp(-k * recruitment)
    return max(0.02, min(eff, 1.0))


def _compute_auto_peep(Raw: float, Crs: float, vt_ml: float, t_exp: float) -> float:
    """
    Steady-state auto-PEEP model (dynamic hyperinflation).

    At equilibrium, each breath retains a volume above FRC.
    Derivation (West, Tobin):
      EELV_above_FRC = VT * exp(-t_exp/tau) / (1 - exp(-t_exp/tau))
      auto_peep = EELV_above_FRC / Crs

    tau = Crs(L/cmH2O) * Raw(cmH2O/L/s) = (Crs_ml/1000) * Raw  [seconds]
    """
    if t_exp <= 0 or Crs <= 0:
        return 0.0
    tau = (Crs / 1000.0) * Raw  # expiratory time constant in seconds
    if tau <= 0:
        return 0.0
    exp_factor = math.exp(-t_exp / tau)
    denom = 1.0 - exp_factor
    if denom < 1e-9:
        return 0.0
    eelv_above_frc = vt_ml * exp_factor / denom
    return round(eelv_above_frc / Crs, 2)


# ── Main class ────────────────────────────────────────────────────────────────

class PhysiologicalModel:
    """
    Simulates patient response to mechanical ventilation.

    Usage:
        model = PhysiologicalModel(case)
        for tick in range(60):
            state = model.tick(ventilator_settings)
    """

    # PEEP recruitment coefficient by pathology class (set on init from case)
    _PEEP_K_DEFAULT = 0.06

    def __init__(self, case: PatientCase):
        self.case = case
        self._tick = 0

        # Mutable physiology — starts at case baseline, degrades with bad care
        self._Crs = case.physiology.Crs
        self._Raw = case.physiology.Raw
        self._shunt = case.physiology.shunt
        self._HCO3 = case.vitals.HCO3
        self._HR = case.vitals.HR
        self._SBP = case.vitals.SBP
        self._DBP = case.vitals.DBP

        # Triggers are stateful (active_ticks counter)
        self._triggers: List[DeteriorationTrigger] = deepcopy(case.deterioration_triggers)

        # PEEP k coefficient — SDRA less recruitable
        self._peep_k = 0.04 if "sdra" in case.pathology.lower() else self._PEEP_K_DEFAULT
        if "asma" in case.pathology.lower() or "dpoc" in case.pathology.lower():
            self._peep_k = 0.03

        # Patient spontaneous RR drive (used in PSV/SIMV)
        # Derived from initial PaCO2 — higher CO2 = stronger drive
        base_drive = case.vitals.PaCO2 / 40.0
        self._patient_rr_drive = 14.0 * base_drive

    # ── Public API ────────────────────────────────────────────────────────────

    def tick(self, settings: VentilatorSettings, dt: float = 1.0) -> PatientState:
        """
        Advance simulation by dt seconds (default 1s tick).
        Returns the new PatientState.
        """
        self._tick += 1

        # 1. Compute what the ventilator delivers given current mechanics
        vent_out = compute_ventilator_output(
            settings, self._Crs, self._Raw, self._patient_rr_drive
        )

        # 2. Compute mechanics (pressures)
        pressures = self._compute_pressures(settings, vent_out)

        # 3. Compute gas exchange (slower — gasometry updates)
        pao2, paco2, spo2 = self._compute_gas_exchange(settings, vent_out)

        # 4. pH from Henderson-Hasselbalch
        ph = self._compute_ph(paco2)

        # 5. Slow HCO3 renal compensation (tiny per tick at 1s resolution)
        self._update_hco3(paco2, dt)

        # 6. Cardiovascular response
        self._update_cardiovascular(spo2, pressures["auto_peep"], ph)

        # 7. Check deterioration triggers and apply effects
        events = self._process_triggers(settings, pressures, pao2, paco2, spo2)

        state = PatientState(
            tick=self._tick,
            PaO2=round(pao2, 1),
            PaCO2=round(paco2, 1),
            pH=round(ph, 3),
            HCO3=round(self._HCO3, 1),
            SpO2=round(spo2, 4),
            Pplat=round(pressures["Pplat"], 1),
            Ppeak=round(pressures["Ppeak"], 1),
            driving_pressure=round(pressures["driving_pressure"], 1),
            auto_peep=round(pressures["auto_peep"], 2),
            Crs_dynamic=round(pressures["Crs_dynamic"], 1),
            tidal_volume_ml=round(vent_out.tidal_volume_ml, 1),
            rr_effective=round(vent_out.rr_effective, 1),
            minute_volume_lpm=round(vent_out.minute_volume_lpm, 2),
            HR=round(self._HR, 0),
            SBP=round(self._SBP, 0),
            DBP=round(self._DBP, 0),
            Crs=round(self._Crs, 1),
            Raw=round(self._Raw, 1),
            shunt=round(self._shunt, 3),
            deterioration_events=events,
        )
        return state

    def reset(self):
        """Restore model to initial case state."""
        self.__init__(self.case)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _compute_pressures(self, settings: VentilatorSettings, vent_out: VentilatorOutput) -> dict:
        vt = vent_out.tidal_volume_ml
        flow = vent_out.peak_flow_lps

        # Total PEEP = set PEEP + auto-PEEP
        auto_peep = 0.0
        if self.case.physiology.auto_peep_tendency:
            auto_peep = _compute_auto_peep(
                self._Raw, self._Crs, vt, vent_out.t_exp
            )
        total_peep = settings.peep + auto_peep

        # Plateau pressure: elastic component only
        # Pplat = PEEP_total + VT / Crs
        Pplat = total_peep + (vt / self._Crs)

        # Peak pressure includes resistive component
        # Ppeak = Pplat + Raw * flow
        Ppeak = Pplat + self._Raw * flow

        driving_pressure = Pplat - total_peep  # = VT / Crs

        # Dynamic compliance: VT / (Ppeak - PEEP) — reflects resistance too
        Crs_dynamic = vt / (Ppeak - total_peep) if (Ppeak - total_peep) > 0 else self._Crs

        return {
            "Pplat": Pplat,
            "Ppeak": Ppeak,
            "driving_pressure": driving_pressure,
            "auto_peep": auto_peep,
            "total_peep": total_peep,
            "Crs_dynamic": Crs_dynamic,
        }

    def _compute_gas_exchange(
        self, settings: VentilatorSettings, vent_out: VentilatorOutput
    ) -> tuple[float, float, float]:
        """Returns (PaO2, PaCO2, SpO2)."""
        ibw = self.case.patient.ibw_kg

        # ── PaCO2 via alveolar ventilation equation ──────────────────────────
        vd_ml = ibw * 2.2  # anatomical dead space ml (Fowler: ~2.2 ml/kg IBW)
        vt = vent_out.tidal_volume_ml
        rr = vent_out.rr_effective
        va_lpm = max(0.1, (vt - vd_ml) * rr / 1000.0)  # alveolar ventilation L/min
        vco2_ml_min = self.case.physiology.drive_co2 * 200.0  # baseline VCO2 ml/min
        paco2 = (vco2_ml_min * 0.863) / va_lpm

        # ── PaO2 via alveolar gas equation + shunt ───────────────────────────
        pao2_alv = settings.fio2 * (PATM - PH2O) - paco2 / RQ

        # Effective shunt after PEEP recruitment
        shunt_eff = _effective_shunt(self._shunt, settings.peep, self._peep_k)

        # End-capillary O2 (assume fully equilibrated with PAO2)
        sc_o2 = _hill_saturation(pao2_alv)
        cc_o2 = _o2_content(pao2_alv, sc_o2)

        # Mixed venous O2 (fixed assumption — adequate for educational sim)
        cv_o2 = _o2_content(PVO2, SVO2)

        # Arterial O2 content via shunt equation
        ca_o2 = (1.0 - shunt_eff) * cc_o2 + shunt_eff * cv_o2

        # Solve PaO2 from CaO2 iteratively
        pao2 = _pao2_from_cao2(ca_o2)
        spo2 = _hill_saturation(pao2)

        return pao2, paco2, spo2

    def _compute_ph(self, paco2: float) -> float:
        """Henderson-Hasselbalch: pH = 6.1 + log10(HCO3 / (0.03 * PaCO2))."""
        if paco2 <= 0:
            return 7.40
        denom = 0.03 * paco2
        if denom <= 0:
            return 7.40
        return 6.1 + math.log10(self._HCO3 / denom)

    def _update_hco3(self, paco2: float, dt: float):
        """
        Renal compensation is very slow (hours to days).
        At 1s ticks: negligible change. Modelled as tiny drift toward compensation.
        Acute rule: ΔHCO3 ≈ 0.1 * ΔPaCO2 per hour (acute respiratory).
        """
        baseline_paco2 = self.case.vitals.PaCO2
        delta_paco2 = paco2 - baseline_paco2
        # Compensation rate: 0.1 mEq/L per 10 mmHg per hour → per second:
        rate = 0.1 * delta_paco2 / 10.0 / 3600.0
        self._HCO3 += rate * dt
        self._HCO3 = max(5.0, min(50.0, self._HCO3))

    def _update_cardiovascular(self, spo2: float, auto_peep: float, ph: float):
        """
        Simplified CV response:
        - Hypoxemia → tachycardia
        - Severe auto-PEEP → reduced venous return → hypotension + tachycardia
        - Acidosis → compensatory tachycardia
        """
        target_hr = self.case.vitals.HR

        # Hypoxemia response
        if spo2 < 0.90:
            target_hr += (0.90 - spo2) * 400  # up to +40 bpm at SpO2 0.80
        elif spo2 < 0.94:
            target_hr += (0.94 - spo2) * 100

        # Acidosis response
        if ph < 7.30:
            target_hr += (7.30 - ph) * 200

        # Auto-PEEP: reduces preload → BP drops, HR compensates
        if auto_peep > 5:
            sbp_drop = (auto_peep - 5) * 3
            self._SBP = max(60.0, self.case.vitals.SBP - sbp_drop)
            target_hr += (auto_peep - 5) * 4

        # Smooth HR toward target (1s lag)
        self._HR += (target_hr - self._HR) * 0.05
        self._HR = max(30.0, min(200.0, self._HR))

    def _process_triggers(
        self,
        settings: VentilatorSettings,
        pressures: dict,
        pao2: float,
        paco2: float,
        spo2: float,
    ) -> List[str]:
        """Check deterioration triggers; apply effects to mutable physiology."""
        events = []

        # Build state dict for trigger evaluation
        state_dict = {
            "PaO2": pao2,
            "PaCO2": paco2,
            "SpO2": spo2 * 100,  # triggers use %
            "Pplat": pressures["Pplat"],
            "Ppeak": pressures["Ppeak"],
            "driving_pressure": pressures["driving_pressure"],
            "auto_peep": pressures["auto_peep"],
        }
        vent_dict = {
            "PEEP": settings.peep,
            "FiO2": settings.fio2,
            "RR": settings.rr_set,
            "VC": settings.tidal_volume_ml,
        }

        for trigger in self._triggers:
            val = {**state_dict, **vent_dict}.get(trigger.condition_param)
            if val is None:
                continue

            condition_met = (
                (trigger.operator == "<"  and val < trigger.threshold) or
                (trigger.operator == ">"  and val > trigger.threshold) or
                (trigger.operator == ">=" and val >= trigger.threshold)
            )
            if condition_met:
                trigger.active_ticks += 1
                if trigger.active_ticks == trigger.duration_ticks:
                    # Fire: apply effect
                    self._apply_effect(trigger.effect)
                    events.append(trigger.description or f"Trigger: {trigger.condition_param}")
                elif trigger.active_ticks > trigger.duration_ticks:
                    # Continues to fire every duration_ticks ticks (progressive)
                    if trigger.active_ticks % trigger.duration_ticks == 0:
                        self._apply_effect(trigger.effect, scale=0.5)  # diminishing
            else:
                trigger.active_ticks = max(0, trigger.active_ticks - 1)

        return events

    def _apply_effect(self, effect: dict, scale: float = 1.0):
        """Apply a deterioration effect dict to mutable physiology."""
        if "Crs_delta" in effect:
            self._Crs = max(5.0, self._Crs + effect["Crs_delta"] * scale)
        if "Raw_delta" in effect:
            self._Raw = max(2.0, min(50.0, self._Raw + effect["Raw_delta"] * scale))
        if "shunt_delta" in effect:
            self._shunt = max(0.02, min(0.80, self._shunt + effect["shunt_delta"] * scale))
        if "SBP_delta" in effect:
            self._SBP = max(40.0, self._SBP + effect["SBP_delta"] * scale)
        if "HR_delta" in effect:
            self._HR = max(30.0, min(200.0, self._HR + effect["HR_delta"] * scale))
