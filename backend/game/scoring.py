from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class ScoreCategory(str, Enum):
    OXYGENATION = "oxygenation"
    VENTILATION = "ventilation"
    LUNG_PROTECTION = "lung_protection"
    WEANING = "weaning"


class EventClassification(str, Enum):
    CRITICAL_ERROR = "critical_error"
    MINOR_ERROR = "minor_error"
    CORRECT_DECISION = "correct_decision"
    NEUTRAL = "neutral"


@dataclass
class ScoringEvent:
    tick: int
    category: ScoreCategory
    classification: EventClassification
    description: str
    detail: str = ""


@dataclass
class CategoryScore:
    category: ScoreCategory
    score: float        # 0–100
    events: List[ScoringEvent] = field(default_factory=list)
    comment: str = ""


@dataclass
class SessionScore:
    overall: float
    categories: List[CategoryScore]
    critical_errors: List[ScoringEvent]
    correct_decisions: List[ScoringEvent]
    duration_ticks: int


class ScoringEngine:
    """
    Evaluates player decisions tick-by-tick against the case's ideal protocol.
    Scores are accumulated and finalized at session end.
    """

    # Sustained-violation tracking: how many consecutive ticks each violation active
    def __init__(self, case):
        self.case = case
        self._events: List[ScoringEvent] = []
        self._violation_counters: dict[str, int] = {}
        self._correct_counters: dict[str, int] = {}

    def evaluate_tick(self, tick: int, state, settings) -> List[ScoringEvent]:
        """
        Called once per tick. Evaluates current state + settings against
        the case protocol. Returns new events generated this tick.
        """
        new_events: List[ScoringEvent] = []
        rec = self.case.recommended

        # ── Lung protection ──────────────────────────────────────────────────
        self._track(
            key="pplat_high",
            condition=state.Pplat > 30,
            sustained_ticks=30,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.LUNG_PROTECTION,
                classification=EventClassification.CRITICAL_ERROR,
                description="Pressão de platô > 30 cmH2O mantida",
                detail=f"Pplat={state.Pplat:.1f} cmH2O por {30}s — risco de VILI",
            )),
        )

        self._track(
            key="dp_high",
            condition=state.driving_pressure > 15,
            sustained_ticks=60,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.LUNG_PROTECTION,
                classification=EventClassification.CRITICAL_ERROR,
                description="Driving pressure > 15 cmH2O mantida por 60s",
                detail=f"DP={state.driving_pressure:.1f} cmH2O — lesão pulmonar cumulativa",
            )),
        )

        # ── Oxygenation ───────────────────────────────────────────────────────
        self._track(
            key="spo2_critical",
            condition=state.SpO2 < 0.88,
            sustained_ticks=20,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.OXYGENATION,
                classification=EventClassification.CRITICAL_ERROR,
                description="SpO2 < 88% por mais de 20s",
                detail=f"SpO2={state.SpO2*100:.1f}% — hipoxemia grave não corrigida",
            )),
        )

        self._track(
            key="fio2_toxic",
            condition=settings.fio2 >= 1.0,
            sustained_ticks=60,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.OXYGENATION,
                classification=EventClassification.MINOR_ERROR,
                description="FiO2 = 100% por mais de 60s",
                detail="Risco de toxicidade pelo oxigênio — titular FiO2 para SpO2 92-96%",
            )),
        )

        # ── Ventilation ───────────────────────────────────────────────────────
        self._track(
            key="hypercapnia_severe",
            condition=state.PaCO2 > 70 and self.case.pathology not in ("dpoc", "asma"),
            sustained_ticks=30,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.VENTILATION,
                classification=EventClassification.CRITICAL_ERROR,
                description="Hipercapnia grave (PaCO2 > 70) sem permissividade indicada",
                detail=f"PaCO2={state.PaCO2:.0f} mmHg, pH={state.pH:.3f}",
            )),
        )

        self._track(
            key="hypocapnia",
            condition=state.PaCO2 < 30,
            sustained_ticks=20,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.VENTILATION,
                classification=EventClassification.CRITICAL_ERROR,
                description="Hipocapnia (PaCO2 < 30) — vasoconstrição e alcalose",
                detail=f"PaCO2={state.PaCO2:.0f} mmHg, pH={state.pH:.3f}",
            )),
        )

        self._track(
            key="auto_peep_severe",
            condition=state.auto_peep > 8,
            sustained_ticks=20,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.VENTILATION,
                classification=EventClassification.CRITICAL_ERROR,
                description="Auto-PEEP grave (> 8 cmH2O)",
                detail=f"Auto-PEEP={state.auto_peep:.1f} cmH2O — comprometimento hemodinâmico",
            )),
        )

        # ── Correct decisions (PEEP within recommended range for 30s) ─────────
        peep_ok = abs(settings.peep - rec.PEEP) <= 2
        self._track_correct(
            key="peep_correct",
            condition=peep_ok,
            sustained_ticks=30,
            on_fire=lambda: new_events.append(ScoringEvent(
                tick=tick,
                category=ScoreCategory.OXYGENATION,
                classification=EventClassification.CORRECT_DECISION,
                description="PEEP adequado para o caso",
                detail=f"PEEP={settings.peep} cmH2O (recomendado: {rec.PEEP})",
            )),
        )

        self._events.extend(new_events)
        return new_events

    def finalize(self, duration_ticks: int) -> SessionScore:
        """Compute final scores at end of session."""
        def _score_category(cat: ScoreCategory) -> CategoryScore:
            evts = [e for e in self._events if e.category == cat]
            critical = sum(1 for e in evts if e.classification == EventClassification.CRITICAL_ERROR)
            minor = sum(1 for e in evts if e.classification == EventClassification.MINOR_ERROR)
            correct = sum(1 for e in evts if e.classification == EventClassification.CORRECT_DECISION)
            base = 100.0
            base -= critical * 20
            base -= minor * 5
            base += correct * 10
            score = max(0.0, min(100.0, base))
            return CategoryScore(category=cat, score=score, events=evts)

        cats = [_score_category(c) for c in ScoreCategory]
        overall = sum(c.score for c in cats) / len(cats)

        critical_errors = [e for e in self._events if e.classification == EventClassification.CRITICAL_ERROR]
        correct_decisions = [e for e in self._events if e.classification == EventClassification.CORRECT_DECISION]

        return SessionScore(
            overall=round(overall, 1),
            categories=cats,
            critical_errors=critical_errors,
            correct_decisions=correct_decisions,
            duration_ticks=duration_ticks,
        )

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _track(self, key: str, condition: bool, sustained_ticks: int, on_fire):
        if condition:
            self._violation_counters[key] = self._violation_counters.get(key, 0) + 1
            if self._violation_counters[key] == sustained_ticks:
                on_fire()
        else:
            self._violation_counters[key] = 0

    def _track_correct(self, key: str, condition: bool, sustained_ticks: int, on_fire):
        if condition:
            self._correct_counters[key] = self._correct_counters.get(key, 0) + 1
            if self._correct_counters[key] == sustained_ticks:
                on_fire()
                self._correct_counters[key] = 0  # reset so it can fire again
        else:
            self._correct_counters[key] = 0
