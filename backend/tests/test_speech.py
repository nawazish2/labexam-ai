import io
import os
from pathlib import Path
from types import SimpleNamespace

import av
import numpy as np
import pytest
from faster_whisper import decode_audio
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app import speech, worker
from app.config import get_settings
from app.models import Job, JobKind, JobStatus
from tests.fakes import FakeLLM, FakeSandbox


class FakeTranscriber:
    def __init__(self, text: str = "I split the line to read both numbers") -> None:
        self.text = text
        self.calls: list[tuple[Path, str]] = []

    def transcribe(self, path: Path, hint: str) -> str:
        assert path.is_file()
        self.calls.append((path, hint))
        return self.text


@pytest.fixture(autouse=True)
def audio_dir(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(get_settings(), "audio_dir", str(tmp_path))
    return tmp_path


def upload(client, exam_path, question_id, data=b"OggS fake opus", content_type="audio/webm"):
    return client.post(
        f"{exam_path}/viva/{question_id}/audio",
        files={"audio": ("answer.webm", data, content_type)},
    )


def test_a_spoken_answer_is_written_down_and_the_recording_deleted(
    sqlite_db, simran, exam_path, answering, audio_dir
):
    question = answering.viva[0]

    response = upload(simran, exam_path, question.id, content_type="audio/webm;codecs=opus")

    assert response.status_code == 202, response.text
    shown = response.json()["questions"][0]
    assert (shown["answer_mode"], shown["transcript"], shown["answer"]) == (
        "voice",
        "pending",
        None,
    )
    [recording] = list(audio_dir.iterdir())
    assert recording.read_bytes() == b"OggS fake opus"
    job = sqlite_db.scalar(select(Job).where(Job.kind == JobKind.transcribe))
    assert job.subject_id == question.id

    transcriber = FakeTranscriber()
    speech.transcribe(sqlite_db, question.id, transcriber)

    assert (question.answer, question.transcript) == (
        "I split the line to read both numbers",
        "done",
    )
    assert transcriber.calls[0][1] == question.question  # the question helps with the words
    assert list(audio_dir.iterdir()) == []
    assert question.audio_file is None


@pytest.mark.parametrize(
    ("data", "content_type", "code"),
    [
        (b"x", "video/mp4", 415),
        (b"x" * (speech.MAX_BYTES + 1), "audio/webm", 413),
        (b"", "audio/ogg", 422),
    ],
)
def test_recordings_that_cant_be_used(simran, exam_path, answering, data, content_type, code):
    assert upload(simran, exam_path, answering.viva[0].id, data, content_type).status_code == code


def test_typing_over_a_recording(sqlite_db, simran, exam_path, answering, audio_dir):
    question = answering.viva[0]
    upload(simran, exam_path, question.id)

    typed = simran.put(f"{exam_path}/viva/{question.id}", json={"answer": "Typed instead"})
    speech.transcribe(sqlite_db, question.id, transcriber := FakeTranscriber())

    assert typed.json()["questions"][0]["transcript"] is None
    assert list(audio_dir.iterdir()) == []
    assert transcriber.calls == []
    assert (question.answer, question.answer_mode) == ("Typed instead", "typed")


def test_recording_again_replaces_the_first(sqlite_db, simran, exam_path, answering, audio_dir):
    question = answering.viva[0]
    upload(simran, exam_path, question.id, b"first")
    upload(simran, exam_path, question.id, b"second")

    [recording] = list(audio_dir.iterdir())
    assert recording.read_bytes() == b"second"


def test_nothing_heard_asks_for_typing(sqlite_db, simran, exam_path, answering):
    question = answering.viva[0]
    upload(simran, exam_path, question.id)

    speech.transcribe(sqlite_db, question.id, FakeTranscriber(""))

    assert (question.answer, question.transcript) == ("", "failed")


def test_a_failed_transcription_asks_for_typing(sqlite_db, simran, exam_path, answering, audio_dir):
    question = answering.viva[0]
    upload(simran, exam_path, question.id)

    speech.gave_up(sqlite_db, question.id, "The recording couldn't be transcribed.")

    assert question.transcript == "failed"
    assert list(audio_dir.iterdir()) == []


def test_finishing_waits_for_the_transcript(sqlite_db, simran, exam_path, answering):
    upload(simran, exam_path, answering.viva[0].id)

    response = simran.post(f"{exam_path}/viva/finish")

    assert response.status_code == 409
    assert "still being written down" in response.json()["detail"]


def test_scoring_waits_for_the_transcript(
    engine, sqlite_db, as_teacher, simran, exam_path, live, answering
):
    upload(simran, exam_path, answering.viva[0].id)
    as_teacher.post(f"/api/exams/{live['id']}/sessions/{answering.id}/viva/end")
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    handlers = worker.lane(
        worker.tasks(FakeSandbox(), FakeLLM(), FakeTranscriber()), (JobKind.score_viva,)
    )

    worker.run_next(sessions, handlers)

    sqlite_db.expire_all()
    job = sqlite_db.scalar(select(Job).where(Job.kind == JobKind.score_viva))
    assert (job.status, job.attempts) == (JobStatus.pending, 0)
    assert answering.state.value == "viva"


def test_whisper_gets_the_vocabulary_and_the_question(tmp_path):
    seen = {}

    class Model:
        def transcribe(self, path, **options):
            seen.update(options, path=path)
            return iter([SimpleNamespace(text=" I loop "), SimpleNamespace(text="over it. ")]), None

    whisper = speech.Whisper("small", "en")
    whisper._model = Model()

    text = whisper.transcribe(tmp_path / "a.webm", "Why the loop?")

    assert text == "I loop over it."
    assert seen["language"] == "en"
    assert seen["initial_prompt"].endswith("Why the loop?")
    assert seen["vad_filter"] is True


def browser_recording() -> bytes:
    """One second of tone as WebM with Opus, what Chrome and Firefox's MediaRecorder upload."""
    buffer = io.BytesIO()
    with av.open(buffer, "w", format="webm") as out:
        stream = out.add_stream("libopus", rate=48000)
        stream.layout = "mono"
        tone = np.sin(2 * np.pi * 440 * np.arange(48000) / 48000).astype(np.float32)
        frame = av.AudioFrame.from_ndarray(0.3 * tone.reshape(1, -1), format="flt", layout="mono")
        frame.sample_rate = 48000
        for packet in [*stream.encode(frame), *stream.encode(None)]:
            out.mux(packet)
    return buffer.getvalue()


def test_whisper_can_read_what_browsers_record(tmp_path):
    path = tmp_path / "answer.webm"
    path.write_bytes(browser_recording())

    # Whisper's own reader, at its 16 kHz
    assert len(decode_audio(str(path))) == 16000


def test_stray_recordings_are_cleared_but_waiting_ones_kept(
    sqlite_db, simran, exam_path, answering, audio_dir
):
    upload(simran, exam_path, answering.viva[0].id)
    [waiting] = list(audio_dir.iterdir())
    stray, fresh = audio_dir / "9-9-left.webm", audio_dir / "9-9-new.webm"
    stray.write_bytes(b"old")
    fresh.write_bytes(b"new")
    old = waiting.stat().st_mtime - 3600
    os.utime(stray, (old, old))
    os.utime(waiting, (old, old))

    assert speech.clear_strays(sqlite_db) == 1

    assert sorted(audio_dir.iterdir()) == sorted([waiting, fresh])


def test_failure_of_old_recording_preserves_its_replacement(
    engine, sqlite_db, simran, exam_path, answering, audio_dir
):
    question = answering.viva[0]
    upload(simran, exam_path, question.id, b"first")

    class ReplaceThenFail:
        def transcribe(self, path, hint):
            assert upload(simran, exam_path, question.id, b"replacement").status_code == 202
            raise ValueError("The old recording could not be decoded")

    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    handlers = worker.lane(
        worker.tasks(FakeSandbox(), FakeLLM(), ReplaceThenFail()), (JobKind.transcribe,)
    )

    assert worker.run_next(sessions, handlers)

    sqlite_db.expire_all()
    assert question.transcript == "pending"
    [replacement] = list(audio_dir.iterdir())
    assert replacement.name == question.audio_file
    assert replacement.read_bytes() == b"replacement"
    jobs = sqlite_db.scalars(
        select(Job).where(Job.kind == JobKind.transcribe).order_by(Job.id)
    ).all()
    assert [job.status for job in jobs] == [JobStatus.failed, JobStatus.pending]
    handlers = worker.lane(
        worker.tasks(FakeSandbox(), FakeLLM(), FakeTranscriber("Replacement answer")),
        (JobKind.transcribe,),
    )
    assert worker.run_next(sessions, handlers)
    sqlite_db.expire_all()
    assert (question.answer, question.transcript) == ("Replacement answer", "done")
    assert list(audio_dir.iterdir()) == []


def test_worker_failure_marks_only_its_recording_failed(
    engine, sqlite_db, simran, exam_path, answering, audio_dir
):
    question = answering.viva[0]
    upload(simran, exam_path, question.id)

    class Fail:
        def transcribe(self, path, hint):
            raise ValueError("The recording could not be decoded")

    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    handlers = worker.lane(worker.tasks(FakeSandbox(), FakeLLM(), Fail()), (JobKind.transcribe,))

    assert worker.run_next(sessions, handlers)

    sqlite_db.expire_all()
    assert question.transcript == "failed"
    assert question.audio_file is None
    assert list(audio_dir.iterdir()) == []
    job = sqlite_db.scalar(select(Job).where(Job.kind == JobKind.transcribe))
    assert job.status == JobStatus.failed
