from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional

from game.session_manager import GameSession, SessionSummary
from game.scoring import EventClassification
from utils.literature_refs import LITERATURE


@dataclass
class FeedbackItem:
    category: str
    is_correct: bool
    title: str
    explanation: str
    impact: str
    refs: List[str] = field(default_factory=list)


@dataclass
class FeedbackReport:
    case_id: str
    result: str
    overall_score: float
    duration_ticks: int
    items: List[FeedbackItem]
    references: dict


# ── Public entry point ────────────────────────────────────────────────────────

def generate_feedback(session: GameSession, summary: SessionSummary) -> FeedbackReport:
    score = summary.score
    if score is None:
        return FeedbackReport(
            case_id=summary.case_id, result=summary.status,
            overall_score=0, duration_ticks=summary.duration_ticks,
            items=[], references={},
        )

    items: List[FeedbackItem] = []
    pathology = session.case.pathology
    settings  = session.settings
    rec       = session.case.recommended
    ibw       = session.case.patient.ibw_kg

    # ── Convert scoring events ────────────────────────────────────────────
    for event in score.critical_errors:
        item = _event_to_item(event, pathology, is_correct=False)
        if item:
            items.append(item)
    for event in score.correct_decisions:
        item = _event_to_item(event, pathology, is_correct=True)
        if item:
            items.append(item)

    # ── Pathology-specific structural checks ──────────────────────────────

    if pathology == "sdra":
        vt_per_kg = settings.tidal_volume_ml / max(ibw, 1)
        if vt_per_kg > 7:
            items.append(FeedbackItem(
                category="Proteção Pulmonar",
                is_correct=False,
                title=f"Volume corrente alto: {settings.tidal_volume_ml:.0f} ml ({vt_per_kg:.1f} ml/kg PIB)",
                explanation=(
                    f"O protocolo ARDSNet recomenda VC ≤ 6 ml/kg do peso ideal ({ibw:.0f} kg). "
                    f"Você utilizou {vt_per_kg:.1f} ml/kg, aumentando pressões e risco de VILI."
                ),
                impact="Volumes altos elevam driving pressure, causam barotrauma e aumentam mortalidade.",
                refs=["ARDSnet_2000", "driving_pressure_2015"],
            ))
        elif vt_per_kg <= 6.5:
            items.append(FeedbackItem(
                category="Proteção Pulmonar",
                is_correct=True,
                title=f"Volume corrente adequado: {settings.tidal_volume_ml:.0f} ml ({vt_per_kg:.1f} ml/kg PIB)",
                explanation="VC dentro do protocolo ARDSNet (≤ 6 ml/kg do peso ideal).",
                impact="Redução de VILI e melhora de sobrevida demonstrada no ARDSNet trial.",
                refs=["ARDSnet_2000"],
            ))

        if settings.peep >= rec.PEEP - 2:
            items.append(FeedbackItem(
                category="Oxigenação",
                is_correct=True,
                title=f"PEEP adequado para SDRA: {settings.peep} cmH2O",
                explanation=f"PEEP ≥ {rec.PEEP - 2} cmH2O promove recrutamento alveolar em SDRA moderada.",
                impact="PEEP alto reduz shunt intrapulmonar, melhora PaO2 e permite titular FiO2 para baixo.",
                refs=["ARDSnet_2000", "lungsafe_2016"],
            ))
        elif settings.peep < rec.PEEP - 2:
            items.append(FeedbackItem(
                category="Oxigenação",
                is_correct=False,
                title=f"PEEP insuficiente para SDRA: {settings.peep} cmH2O (recomendado ≥ {rec.PEEP} cmH2O)",
                explanation="Em SDRA moderada com shunt elevado, PEEP alto é necessário para recrutar alvéolos colapsados.",
                impact="PEEP baixo perpetua atelectasia, hipoxemia refratária e deterioração progressiva.",
                refs=["ARDSnet_2000", "lungsafe_2016"],
            ))

    elif pathology == "dpoc":
        if settings.rr_set > 16:
            items.append(FeedbackItem(
                category="Ventilação",
                is_correct=False,
                title=f"Frequência respiratória alta para DPOC: {settings.rr_set:.0f} rpm",
                explanation="Em DPOC, FR > 14 rpm impede expiração completa, causando auto-PEEP progressivo. Alvo: 10–14 rpm.",
                impact="Auto-PEEP eleva PIC intratorácica, reduz retorno venoso e aumenta risco de barotrauma.",
                refs=["ventilation_dpoc", "gold_dpoc_2023"],
            ))
        else:
            items.append(FeedbackItem(
                category="Ventilação",
                is_correct=True,
                title=f"Frequência respiratória adequada para DPOC: {settings.rr_set:.0f} rpm",
                explanation="FR baixa garante tempo expiratório suficiente para prevenir air trapping.",
                impact="Prevenção de auto-PEEP e estabilidade hemodinâmica.",
                refs=["ventilation_dpoc"],
            ))

        if settings.ie_ratio < 0.35:
            items.append(FeedbackItem(
                category="Ventilação",
                is_correct=True,
                title=f"Relação I:E adequada para DPOC: 1:{1/settings.ie_ratio:.1f}",
                explanation="I:E ≤ 1:3 garante tempo expiratório longo necessário em DPOC com obstrução grave.",
                impact="Evita air trapping e auto-PEEP com consequente comprometimento hemodinâmico.",
                refs=["ventilation_dpoc"],
            ))
        else:
            items.append(FeedbackItem(
                category="Ventilação",
                is_correct=False,
                title=f"Relação I:E insuficiente para DPOC: 1:{1/settings.ie_ratio:.1f}",
                explanation="DPOC necessita I:E ≤ 1:3. Com expiração curta, alvéolos com obstrução não esvaziam completamente.",
                impact="Air trapping progressivo → auto-PEEP → instabilidade hemodinâmica → possível barotrauma.",
                refs=["ventilation_dpoc", "gold_dpoc_2023"],
            ))

    elif pathology == "tce":
        if session.last_state is not None:
            paco2 = session.last_state.PaCO2
            if paco2 < 32:
                items.append(FeedbackItem(
                    category="Ventilação",
                    is_correct=False,
                    title=f"Hipocapnia em TCE: PaCO2 = {paco2:.0f} mmHg",
                    explanation=(
                        "Hiperventilação intencional em TCE está indicada APENAS em herniação iminente "
                        "como medida temporária. PaCO2 alvo: 35–40 mmHg."
                    ),
                    impact="PaCO2 < 35 causa vasoconstrição cerebral, isquemia secundária e piora o prognóstico neurológico.",
                    refs=["tce_guidelines_2017"],
                ))
            elif 35 <= paco2 <= 42:
                items.append(FeedbackItem(
                    category="Ventilação",
                    is_correct=True,
                    title=f"PaCO2 dentro do alvo em TCE: {paco2:.0f} mmHg",
                    explanation="PaCO2 35–40 mmHg mantém perfusão cerebral adequada sem hipertensão intracraniana.",
                    impact="Normoventilação reduz risco de isquemia cerebral secundária.",
                    refs=["tce_guidelines_2017"],
                ))

    elif pathology == "asma":
        if settings.rr_set > 14:
            items.append(FeedbackItem(
                category="Ventilação",
                is_correct=False,
                title=f"FR alta em asma grave: {settings.rr_set:.0f} rpm",
                explanation=(
                    "Asma grave com broncoespasmo acentuado necessita tempo expiratório longo. "
                    "FR > 14 rpm não permite expiração completa. Alvo: 8–12 rpm."
                ),
                impact="Auto-PEEP elevado em asma pode causar pneumotórax e colapso hemodinâmico súbito.",
                refs=["gina_asma_2022"],
            ))

    # ── Collect unique references ─────────────────────────────────────────
    ref_keys: set = set()
    for item in items:
        ref_keys.update(item.refs)
    references = {k: LITERATURE[k] for k in ref_keys if k in LITERATURE}

    return FeedbackReport(
        case_id=summary.case_id,
        result=summary.status,
        overall_score=score.overall,
        duration_ticks=summary.duration_ticks,
        items=items,
        references=references,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _event_to_item(event, pathology: str, is_correct: bool) -> Optional[FeedbackItem]:
    desc = event.description.lower()
    refs: List[str] = []

    if "platô" in desc or "pplat" in desc:
        refs = ["ARDSnet_2000"]
    elif "driving" in desc:
        refs = ["driving_pressure_2015"]
    elif "spo2" in desc or "hipox" in desc:
        refs = ["lungsafe_2016"]
    elif "fio2" in desc:
        refs = ["ARDSnet_2000"]
    elif "hipercapnia" in desc:
        refs = ["gold_dpoc_2023"] if pathology in ("dpoc", "asma") else ["tce_guidelines_2017"]
    elif "hipocapnia" in desc:
        refs = ["tce_guidelines_2017"]
    elif "auto-peep" in desc or "auto_peep" in desc:
        refs = ["ventilation_dpoc", "gina_asma_2022"]
    elif "peep" in desc:
        refs = ["ARDSnet_2000", "lungsafe_2016"]

    return FeedbackItem(
        category=event.category.value.replace("_", " ").title(),
        is_correct=is_correct,
        title=event.description,
        explanation=event.detail,
        impact="",
        refs=refs,
    )
