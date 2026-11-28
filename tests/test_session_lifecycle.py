from pathlib import Path
from time import monotonic, sleep
from threading import Event, Thread

from app.data import Dataset
from app.engine import AgentEngine
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]


def build_engine(tmp_path):
    return AgentEngine(Dataset(ROOT), Store(str(tmp_path / "session-lifecycle.sqlite3")))


def mark_expired(engine, session, ttl):
    session.last_activity_monotonic = monotonic() - ttl - 1
    with engine._session_locks_guard:
        engine._push_session_expiry(session)


def test_transcript_retention_is_bounded(tmp_path):
    engine = build_engine(tmp_path)
    started = engine.start_call("R002")
    call_id = started["call_id"]
    for _ in range(70):
        engine.respond(call_id, "unrecognised utterance", confidence=0.1)
    transcript = engine.sessions[call_id].transcript
    assert len(transcript) == engine.MAX_TRANSCRIPT_MESSAGES == 80
    assert transcript[-1]["role"] == "agent"


def test_idle_active_sessions_expire_on_next_admission(tmp_path):
    engine = build_engine(tmp_path)
    first = engine.start_call("R002")["call_id"]
    session = engine.sessions[first]
    mark_expired(engine, session, engine.ACTIVE_SESSION_IDLE_TTL_SECONDS)

    second = engine.start_call("R003")["call_id"]

    assert first not in engine.sessions
    assert first not in engine._session_locks
    assert second in engine.sessions


def test_closed_sessions_expire_faster_than_active_sessions(tmp_path):
    engine = build_engine(tmp_path)
    closed = engine.start_call("R002")["call_id"]
    active = engine.start_call("R003")["call_id"]
    engine.end_call(closed)
    mark_expired(engine, engine.sessions[closed], engine.CLOSED_SESSION_TTL_SECONDS)
    mark_expired(engine, engine.sessions[active], engine.CLOSED_SESSION_TTL_SECONDS)

    engine.start_call("R004")

    assert closed not in engine.sessions
    assert active in engine.sessions


def test_session_pruning_does_not_remove_a_session_while_its_lock_is_held(tmp_path):
    engine = build_engine(tmp_path)
    call_id = engine.start_call("R002")["call_id"]
    session = engine.sessions[call_id]
    mark_expired(engine, session, engine.ACTIVE_SESSION_IDLE_TTL_SECONDS)
    lock = engine._session_locks[call_id]
    acquired = Event()
    release = Event()

    def hold_lock():
        with lock:
            acquired.set()
            release.wait(timeout=5)

    worker = Thread(target=hold_lock)
    worker.start()
    assert acquired.wait(timeout=2)
    try:
        removed = engine._prune_sessions()
        assert removed == 0
        assert call_id in engine.sessions
    finally:
        release.set()
        worker.join(timeout=2)
    sleep(1.05)  # busy locks are retried by the expiry heap after one second
    assert engine._prune_sessions() == 1
    assert call_id not in engine.sessions


def test_expiry_heap_prunes_one_due_session_among_many_live_sessions(tmp_path):
    from app.engine import CallSession

    engine = build_engine(tmp_path)
    now = monotonic()
    with engine._session_locks_guard:
        for index in range(5000):
            call_id = f"live-{index}"
            session = CallSession(call_id=call_id, retailer_id="R002", language="Hindi")
            session.last_activity_monotonic = now
            engine.sessions[call_id] = session
            engine._session_locks[call_id] = __import__("threading").RLock()
            engine._push_session_expiry(session)
        expired = CallSession(call_id="expired-one", retailer_id="R003", language="Hindi")
        expired.last_activity_monotonic = now - engine.ACTIVE_SESSION_IDLE_TTL_SECONDS - 1
        engine.sessions[expired.call_id] = expired
        engine._session_locks[expired.call_id] = __import__("threading").RLock()
        engine._push_session_expiry(expired)

    assert engine._prune_sessions() == 1
    assert expired.call_id not in engine.sessions
    assert len(engine.sessions) == 5000


def test_concurrent_turns_on_one_session_do_not_deadlock_or_lose_transcript(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    engine = build_engine(tmp_path)
    call_id = engine.start_call("R002")["call_id"]

    def send(index):
        return engine.respond(call_id, f"unrecognised phrase {index}", confidence=0.1)

    with ThreadPoolExecutor(max_workers=16) as pool:
        responses = list(pool.map(send, range(64)))

    assert len(responses) == 64
    assert all("message" in response for response in responses)
    assert len(engine.sessions[call_id].transcript) == engine.MAX_TRANSCRIPT_MESSAGES
