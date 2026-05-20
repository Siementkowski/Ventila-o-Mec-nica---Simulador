"""
Phase 1 validation test.
Run: python tests/test_engine.py  (from ventilator-sim/ root)

For each of the 5 clinical cases:
  1. Apply CORRECT settings → expect stabilization in 60 ticks
  2. Apply WRONG settings  → expect deterioration (SpO2 drop, alarms)
"""
import sys
import os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.engine.case_loader import CaseLoader
from backend.engine.physiological_model import PhysiologicalModel
from backend.engine.ventilator_modes import VentilatorSettings, VentilatorMode
from backend.engine.alarm_system import AlarmSystem, AlarmSeverity

TICKS = 60
SEPARATOR = "-" * 60


def make_settings_from_recommended(case) -> VentilatorSettings:
    """Build VentilatorSettings from a case's recommended settings."""
    r = case.recommended
    ibw = case.patient.ibw_kg
    vt = (r.VC_ml_kg * ibw) if r.VC_ml_kg else 450.0
    return VentilatorSettings(
        mode=VentilatorMode(r.mode),
        tidal_volume_ml=round(vt, 0),
        rr_set=r.RR,
        peep=r.PEEP,
        fio2=r.FiO2,
        ie_ratio=r.ie_ratio,
        p_insp=r.Pinsp or 15.0,
        p_support=r.Psupport or 8.0,
    )


def wrong_settings(case_id: str) -> VentilatorSettings:
    """Return deliberately wrong settings per case."""
    presets = {
        "01_sdra": VentilatorSettings(
            mode=VentilatorMode.VCV,
            tidal_volume_ml=700,   # 10 ml/kg — too high
            rr_set=18,
            peep=4,                # too low — desrecruitment
            fio2=0.35,             # too low for this shunt
            ie_ratio=0.333,
        ),
        "02_dpoc": VentilatorSettings(
            mode=VentilatorMode.VCV,
            tidal_volume_ml=500,
            rr_set=20,             # too fast — no time to exhale
            peep=5,
            fio2=0.35,
            ie_ratio=0.333,        # 1:2 — insufficient expiratory time
        ),
        "03_tce": VentilatorSettings(
            mode=VentilatorMode.VCV,
            tidal_volume_ml=600,
            rr_set=24,             # hyperventilation → PaCO2 < 30
            peep=5,
            fio2=0.4,
            ie_ratio=0.333,
        ),
        "04_pos_op": VentilatorSettings(
            mode=VentilatorMode.VCV,
            tidal_volume_ml=500,
            rr_set=8,              # too slow → CO2 retention
            peep=2,                # too low → micro-atelectasis
            fio2=0.21,             # room air forgotten → SpO2 drops with any shunt
            ie_ratio=0.333,
        ),
        "05_asma": VentilatorSettings(
            mode=VentilatorMode.VCV,
            tidal_volume_ml=450,
            rr_set=20,             # far too fast → massive dynamic hyperinflation
            peep=8,                # PEEP too high in asthma → stacks on auto-PEEP
            fio2=0.5,
            ie_ratio=0.4,          # I:E=1:1.5 — almost no time for exhalation
        ),
    }
    return presets.get(case_id, VentilatorSettings())


def run_simulation(model: PhysiologicalModel, settings: VentilatorSettings, ticks: int, verbose: bool = False):
    alarm_sys = AlarmSystem()
    history = []
    for t in range(ticks):
        state = model.tick(settings)
        alarm_state = {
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
        alarms = alarm_sys.evaluate(alarm_state)
        history.append((state, alarms))
        if verbose and (t % 10 == 0 or t == ticks - 1 or state.deterioration_events):
            critical = [a.code for a in alarms if a.severity == AlarmSeverity.CRITICAL]
            high = [a.code for a in alarms if a.severity == AlarmSeverity.HIGH]
            print(
                f"  t={t+1:3d} | SpO2={state.SpO2*100:.1f}% PaO2={state.PaO2:.0f} "
                f"PaCO2={state.PaCO2:.0f} pH={state.pH:.3f} | "
                f"Pplat={state.Pplat:.1f} DP={state.driving_pressure:.1f} "
                f"autoPEEP={state.auto_peep:.1f} | HR={state.HR:.0f} PAS={state.SBP:.0f}"
                + (f" | CRITICAL:{critical}" if critical else "")
                + (f" | HIGH:{high}" if high else "")
                + (f" | EVENT:{state.deterioration_events}" if state.deterioration_events else "")
            )
    return history


def check_stabilized(history, case) -> tuple[bool, str]:
    """Check last 20 ticks for stability."""
    last = [s for s, _ in history[-20:]]
    vc = case.victory_condition
    spO2_ok = all(s.SpO2 >= vc.get("SpO2_min", 0.0) for s in last)
    paco2_ok = all(s.PaCO2 <= vc.get("PaCO2_max", 999) for s in last)
    pplat_ok = all(s.Pplat <= vc.get("Pplat_max", 999) for s in last)
    dp_ok = all(s.driving_pressure <= vc.get("driving_pressure_max", 999) for s in last)
    auto_peep_ok = all(s.auto_peep <= vc.get("auto_peep_max", 999) for s in last)
    ph_ok = all(s.pH >= vc.get("pH_min", 0.0) for s in last)
    paco2_min_ok = all(s.PaCO2 >= vc.get("PaCO2_min", 0.0) for s in last)
    rr_ok = all(s.rr_effective <= vc.get("RR_max", 999) for s in last)
    ppeak_ok = all(s.Ppeak <= vc.get("Ppeak_max", 999) for s in last)
    all_ok = spO2_ok and paco2_ok and pplat_ok and dp_ok and auto_peep_ok and ph_ok and paco2_min_ok and rr_ok and ppeak_ok
    final = history[-1][0]
    detail = (
        f"SpO2={final.SpO2*100:.1f}% PaO2={final.PaO2:.0f} "
        f"PaCO2={final.PaCO2:.0f} pH={final.pH:.3f} "
        f"Pplat={final.Pplat:.1f} DP={final.driving_pressure:.1f} "
        f"autoPEEP={final.auto_peep:.1f}"
    )
    return all_ok, detail


def check_deteriorated(history_correct, history_wrong) -> tuple[bool, str]:
    """Deterioration: final SpO2 must be lower than correct run, or alarms fired."""
    final_correct = history_correct[-1][0].SpO2
    final_wrong = history_wrong[-1][0].SpO2
    wrong_alarms = set()
    for _, alarms in history_wrong:
        for a in alarms:
            wrong_alarms.add(a.code)
    critical_or_high = {a for a in wrong_alarms
                        if any(r[2] in (AlarmSeverity.CRITICAL, AlarmSeverity.HIGH) and r[0] == a
                               for r in AlarmSystem._RULES)}
    spO2_worse = final_wrong < final_correct - 0.02
    deteriorated = spO2_worse or bool(critical_or_high)
    detail = (
        f"SpO2_wrong={final_wrong*100:.1f}% vs SpO2_correct={final_correct*100:.1f}% | "
        f"alarms: {wrong_alarms or 'none'}"
    )
    return deteriorated, detail


def main():
    loader = CaseLoader()
    cases = loader.load_all()
    alarm_sys = AlarmSystem()

    results = []

    for case in cases:
        print(f"\n{SEPARATOR}")
        print(f"CASO: {case.name}")
        print(f"Patologia: {case.pathology} | Dificuldade: {case.difficulty}")
        print(f"Paciente: {case.patient.age}a {case.patient.sex} "
              f"{case.patient.weight_kg}kg IBW={case.patient.ibw_kg:.1f}kg")
        print(SEPARATOR)

        correct = make_settings_from_recommended(case)
        wrong = wrong_settings(case.id)

        # ── Correct settings run ──────────────────────────────────────────
        print(f"\n▶ Parâmetros CORRETOS: mode={correct.mode.value} "
              f"VT={correct.tidal_volume_ml:.0f}ml "
              f"FR={correct.rr_set} PEEP={correct.peep} FiO2={correct.fio2:.2f} "
              f"PS={correct.p_support:.0f} I:E=1:{1/correct.ie_ratio - 1:.1f}")
        model_correct = PhysiologicalModel(case)
        hist_correct = run_simulation(model_correct, correct, TICKS, verbose=True)
        stabilized, detail_c = check_stabilized(hist_correct, case)

        if stabilized:
            print(f"\n✓ [{case.name}] — Correto → Estabilizou em {TICKS} ticks")
        else:
            print(f"\n✗ [{case.name}] — Correto → NÃO estabilizou (revisar modelo ou parâmetros)")
        print(f"  Final: {detail_c}")

        # ── Wrong settings run ────────────────────────────────────────────
        print(f"\n▶ Parâmetros ERRADOS: mode={wrong.mode.value} "
              f"VT={wrong.tidal_volume_ml:.0f}ml "
              f"FR={wrong.rr_set} PEEP={wrong.peep} FiO2={wrong.fio2:.2f} "
              f"I:E=1:{1/wrong.ie_ratio - 1:.1f}")
        model_wrong = PhysiologicalModel(case)
        hist_wrong = run_simulation(model_wrong, wrong, TICKS, verbose=True)
        deteriorated, detail_w = check_deteriorated(hist_correct, hist_wrong)

        if deteriorated:
            print(f"\n✗ [{case.name}] — Errado  → Paciente deteriorou (comportamento esperado ✓)")
        else:
            print(f"\n? [{case.name}] — Errado  → Deterioração não detectada (revisar triggers)")
        print(f"  Final: {detail_w}")

        results.append({
            "case": case.name,
            "correct_stabilized": stabilized,
            "wrong_deteriorated": deteriorated,
        })

    # ── Summary ───────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print("RESUMO")
    print('='*60)
    all_pass = True
    for r in results:
        c_icon = "✓" if r["correct_stabilized"] else "✗"
        w_icon = "✓" if r["wrong_deteriorated"] else "?"
        print(f"  {c_icon} Correto estabiliza | {w_icon} Errado deteriora  ← {r['case']}")
        if not r["correct_stabilized"] or not r["wrong_deteriorated"]:
            all_pass = False

    print()
    if all_pass:
        print("✓ Engine validada — todos os casos responderam conforme esperado.")
        print("⚠ LEMBRETE: aguardar validação clínica dos modelos antes da Fase 2.")
    else:
        print("✗ Alguns casos precisam de ajuste. Revisar parâmetros ou thresholds.")

    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
