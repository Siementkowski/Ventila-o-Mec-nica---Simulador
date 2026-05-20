from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
import math


class VentilatorMode(str, Enum):
    VCV = "VCV"   # Volume Controlled Ventilation
    PCV = "PCV"   # Pressure Controlled Ventilation
    PSV = "PSV"   # Pressure Support Ventilation
    SIMV = "SIMV" # Synchronized Intermittent Mandatory Ventilation


@dataclass
class VentilatorSettings:
    mode: VentilatorMode = VentilatorMode.VCV
    # Volume control
    tidal_volume_ml: float = 500.0     # ml (used in VCV, SIMV mandatory breaths)
    rr_set: float = 14.0               # breaths/min (mandatory rate)
    # Pressure control / support
    p_insp: float = 15.0               # cmH2O above PEEP (PCV driving pressure)
    p_support: float = 10.0            # cmH2O above PEEP (PSV support)
    # Common
    peep: float = 5.0                  # cmH2O
    fio2: float = 0.4                  # fraction 0.21–1.0
    ie_ratio: float = 0.5              # I:E expressed as I/(I+E), e.g. 1:2 → 0.333
    # Derived / read-only (set by compute_ventilator_output)
    peak_flow_lps: float = field(default=0.6, repr=False)  # L/s inspiratory flow


@dataclass
class VentilatorOutput:
    """What the ventilator actually delivers this breath cycle."""
    tidal_volume_ml: float    # delivered VT (ml)
    rr_effective: float       # effective RR (including patient-triggered in PSV)
    minute_volume_lpm: float  # VT * RR / 1000
    t_insp: float             # inspiratory time (s)
    t_exp: float              # expiratory time (s)
    peak_flow_lps: float      # peak inspiratory flow (L/s)
    mode: VentilatorMode


def compute_ventilator_output(
    settings: VentilatorSettings,
    Crs: float,
    Raw: float,
    patient_rr_spontaneous: float = 0.0,  # patient's own drive (breaths/min)
) -> VentilatorOutput:
    """
    Translate ventilator settings + patient mechanics into what is actually
    delivered. Returns VentilatorOutput used by the physiological model.

    ie_ratio stored as I/(I+E): 1:2 → 0.333, 1:3 → 0.25, 1:4 → 0.2
    """
    mode = settings.mode
    rr = settings.rr_set

    if mode == VentilatorMode.VCV:
        vt = settings.tidal_volume_ml
        t_total = 60.0 / rr
        t_insp = t_total * settings.ie_ratio
        t_exp = t_total * (1 - settings.ie_ratio)
        peak_flow = (vt / 1000.0) / t_insp  # L/s

    elif mode == VentilatorMode.PCV:
        t_total = 60.0 / rr
        t_insp = t_total * settings.ie_ratio
        t_exp = t_total * (1 - settings.ie_ratio)
        tau = Crs * Raw / 1000.0  # time constant (s), Crs in ml/cmH2O → /1000 for L/cmH2O
        # VT = Pinsp * Crs * (1 - exp(-Ti/tau))
        if tau > 0:
            vt = settings.p_insp * Crs * (1 - math.exp(-t_insp / tau))
        else:
            vt = settings.p_insp * Crs
        peak_flow = settings.p_insp / Raw if Raw > 0 else 0.5  # L/s approximation

    elif mode == VentilatorMode.PSV:
        # Patient drives RR; ventilator assists each effort with pressure support
        rr = max(patient_rr_spontaneous, 8.0)  # minimum safety rate
        t_total = 60.0 / rr
        t_insp = min(t_total * 0.35, 1.2)  # typical PSV Ti ~0.8-1.2s
        t_exp = t_total - t_insp
        tau = Crs * Raw / 1000.0
        if tau > 0:
            vt = settings.p_support * Crs * (1 - math.exp(-t_insp / tau))
        else:
            vt = settings.p_support * Crs
        peak_flow = settings.p_support / Raw if Raw > 0 else 0.3

    elif mode == VentilatorMode.SIMV:
        # Mandatory breaths at set RR; spontaneous breaths on top
        t_total = 60.0 / rr
        t_insp = t_total * settings.ie_ratio
        t_exp = t_total * (1 - settings.ie_ratio)
        vt = settings.tidal_volume_ml  # mandatory VT
        # Spontaneous breaths between mandatory: use pressure support
        tau = Crs * Raw / 1000.0
        spont_vt = settings.p_support * Crs * (1 - math.exp(-0.8 / tau)) if tau > 0 else 0
        # Effective minute volume includes spontaneous contribution
        spont_rr = max(0.0, patient_rr_spontaneous - rr)
        effective_mv = (vt * rr + spont_vt * spont_rr) / 1000.0
        peak_flow = (vt / 1000.0) / t_insp if t_insp > 0 else 0.6
        return VentilatorOutput(
            tidal_volume_ml=vt,
            rr_effective=rr + spont_rr,
            minute_volume_lpm=effective_mv,
            t_insp=t_insp,
            t_exp=t_exp,
            peak_flow_lps=peak_flow,
            mode=mode,
        )

    else:
        raise ValueError(f"Unknown ventilator mode: {mode}")

    mv = (vt * rr) / 1000.0
    return VentilatorOutput(
        tidal_volume_ml=vt,
        rr_effective=rr,
        minute_volume_lpm=mv,
        t_insp=t_insp,
        t_exp=t_exp,
        peak_flow_lps=peak_flow,
        mode=mode,
    )
