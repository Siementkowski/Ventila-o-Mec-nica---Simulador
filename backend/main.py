"""
Ventilator Simulator — FastAPI backend
WebSocket: ws://localhost:8000/ws/{session_id}
REST:      http://localhost:8000/cases
"""
from __future__ import annotations
import asyncio
import json
import os
import sys

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# Ensure backend/ is on the path so engine.* imports work
sys.path.insert(0, os.path.dirname(__file__))

from game.session_manager import SessionManager, SessionSummary
from game.feedback_generator import generate_feedback
from utils.validators import validate_ventilator_params

app = FastAPI(title="Ventilator Simulator API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)

CASES_DIR = os.path.join(os.path.dirname(__file__), "cases")
session_mgr = SessionManager(cases_dir=CASES_DIR)

TICK_INTERVAL = 1.0  # seconds


# ── REST endpoints ─────────────────────────────────────────────────────────────

@app.get("/cases")
def list_cases():
    return session_mgr.list_cases()


@app.get("/cases/{case_id}")
def get_case(case_id: str):
    detail = session_mgr.get_case_detail(case_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")
    return detail


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/sessions/{session_id}/feedback")
def get_feedback(session_id: str):
    session = session_mgr.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    score = session.scoring.finalize(session.tick)
    summary = SessionSummary(
        session_id=session_id,
        case_id=session.case.id,
        duration_ticks=session.tick,
        status=session.status,
        defeat_reason=session.defeat_reason,
        score=score,
        history=session.history,
    )
    report = generate_feedback(session, summary)

    return {
        "case_id": report.case_id,
        "result": report.result,
        "overall_score": report.overall_score,
        "duration_ticks": report.duration_ticks,
        "items": [
            {
                "category": item.category,
                "is_correct": item.is_correct,
                "title": item.title,
                "explanation": item.explanation,
                "impact": item.impact,
                "refs": item.refs,
            }
            for item in report.items
        ],
        "references": report.references,
    }


# ── WebSocket ──────────────────────────────────────────────────────────────────

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()

    # Lightweight session placeholder — actual case loaded on start_case message
    _active_case: dict = {"loaded": False}

    async def send_json(payload: dict):
        try:
            await websocket.send_text(json.dumps(payload))
        except Exception:
            pass

    async def tick_loop():
        """Push patient_state to client every TICK_INTERVAL seconds."""
        while True:
            await asyncio.sleep(TICK_INTERVAL)
            session = session_mgr.get_session(session_id)
            if session is None or not _active_case["loaded"]:
                continue
            if session.status not in ("ongoing",):
                continue

            state_payload = session_mgr.tick(session_id)
            if state_payload is None:
                continue

            await send_json(state_payload)

            # Narrative event (separate message type)
            if state_payload.get("narrative_update"):
                await send_json({
                    "type": "narrative_event",
                    "tick": state_payload["timestamp"],
                    **state_payload["narrative_update"],
                })

            # Game-over / victory
            if state_payload["game_status"] in ("defeat", "victory"):
                result = state_payload["game_status"]
                await send_json({
                    "type": "game_over",
                    "result": result,
                    "reason": state_payload.get("defeat_reason") or "",
                    "message": state_payload.get("victory_message") or "",
                })

    async def receive_loop():
        """Process incoming messages from client."""
        while True:
            try:
                raw = await websocket.receive_text()
            except WebSocketDisconnect:
                return

            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await send_json({"type": "error", "message": "Invalid JSON"})
                continue

            msg_type = msg.get("type")

            if msg_type == "start_case":
                case_id = msg.get("case_id", "")
                try:
                    new_session_id = session_mgr.create_session(case_id)
                    # Re-register under the websocket's session_id key
                    session_mgr._sessions[session_id] = session_mgr._sessions.pop(new_session_id)
                    session_mgr.start_session(session_id)
                    _active_case["loaded"] = True
                    case_detail = session_mgr.get_case_detail(case_id)
                    await send_json({
                        "type": "case_started",
                        "session_id": session_id,
                        "case": case_detail,
                    })
                except FileNotFoundError:
                    await send_json({"type": "error", "message": f"Case '{case_id}' not found"})

            elif msg_type == "update_ventilator":
                params_raw = msg.get("params", {})
                validated, errors = validate_ventilator_params(params_raw)
                if errors:
                    await send_json({"type": "error", "message": "Invalid params: " + "; ".join(errors)})
                    continue
                session_mgr.update_ventilator(session_id, params_raw)
                await send_json({"type": "ack", "action": "update_ventilator"})

            elif msg_type == "attempt_extubation":
                result = session_mgr.attempt_extubation(session_id)
                if result["success"]:
                    await send_json({
                        "type": "game_over",
                        "result": "victory",
                        "reason": "",
                        "message": "Extubação bem-sucedida!",
                    })
                else:
                    await send_json({
                        "type": "extubation_failed",
                        "reason": result["reason"],
                    })

            elif msg_type == "end_session":
                summary = session_mgr.end_session(session_id)
                await send_json({
                    "type": "session_summary",
                    "session_id": summary.session_id,
                    "case_id": summary.case_id,
                    "duration_ticks": summary.duration_ticks,
                    "status": summary.status,
                    "score": {
                        "overall": summary.score.overall if summary.score else 0,
                        "categories": [
                            {
                                "category": c.category.value,
                                "score": c.score,
                                "comment": c.comment,
                            }
                            for c in (summary.score.categories if summary.score else [])
                        ],
                        "critical_errors": [
                            {"tick": e.tick, "description": e.description, "detail": e.detail}
                            for e in (summary.score.critical_errors if summary.score else [])
                        ],
                        "correct_decisions": [
                            {"tick": e.tick, "description": e.description}
                            for e in (summary.score.correct_decisions if summary.score else [])
                        ],
                    },
                    "history": [
                        {
                            "tick": h.tick,
                            "param": h.param,
                            "old_value": h.old_value,
                            "new_value": h.new_value,
                        }
                        for h in summary.history
                    ],
                })

            else:
                await send_json({"type": "error", "message": f"Unknown message type: {msg_type}"})

    # Run both loops concurrently; cancel both when either exits
    tick_task = asyncio.create_task(tick_loop())
    recv_task = asyncio.create_task(receive_loop())

    try:
        done, pending = await asyncio.wait(
            [tick_task, recv_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
    finally:
        for task in [tick_task, recv_task]:
            if not task.done():
                task.cancel()
