import json
from pathlib import Path

import onnx
import pytest
from onnx import TensorProto, helper
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker
from tokenizers import Tokenizer, models, pre_tokenizers

from app import detector, exams, worker
from app.config import get_settings
from app.grading import submit
from app.jobs import JobFailed
from app.models import DetectorScore, Exam, Job, JobKind, Submission, SubmissionKind, utcnow
from tests.fakes import FakeSandbox

SUSPECT = "def solve():\n    # Initialize the result\n    result = 0\n    return result\n"
PLAIN = "n = int(input())\nprint(n)\n"


def tiny_model(folder: Path, *, threshold: float = 0.6, logits: int = 2) -> Path:
    """A real ONNX classifier small enough to build in a test: each word of the code has a
    fixed vote, and the logits are the votes averaged. Comment words like "Initialize" vote
    AI; everything else votes human."""
    vocab = {"[UNK]": 0, "Initialize": 1, "result": 2, "input": 3, "print": 4}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    folder.mkdir(parents=True, exist_ok=True)
    tokenizer.save(str(folder / "tokenizer.json"))

    # Columns: human, AI (or a single AI logit)
    votes = [[0.0, 0.0], [0.0, 8.0], [0.0, 3.0], [2.0, 0.0], [2.0, 0.0]]
    if logits == 1:
        votes = [[ai - human] for human, ai in votes]
    graph = helper.make_graph(
        [
            helper.make_node("Gather", ["votes", "input_ids"], ["each"]),
            helper.make_node("ReduceMean", ["each"], ["logits"], axes=[1], keepdims=0),
        ],
        "tiny",
        [
            helper.make_tensor_value_info("input_ids", TensorProto.INT64, [1, None]),
            helper.make_tensor_value_info("attention_mask", TensorProto.INT64, [1, None]),
        ],
        [helper.make_tensor_value_info("logits", TensorProto.FLOAT, [1, logits])],
        [
            helper.make_tensor(
                "votes", TensorProto.FLOAT, [len(votes), logits], [v for row in votes for v in row]
            )
        ],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 8
    onnx.save(model, str(folder / "model.onnx"))
    (folder / "detector.json").write_text(
        json.dumps({"name": "tiny-test", "threshold": threshold, "temperature": 2.0})
    )
    return folder


@pytest.fixture
def model(tmp_path, monkeypatch) -> Path:
    folder = tiny_model(tmp_path / "detector")
    monkeypatch.setattr(get_settings(), "detector_dir", str(folder))
    monkeypatch.setattr(detector, "_current", None)
    return folder


def test_the_model_scores_code(model):
    scorer = detector.OnnxDetector(model)

    suspect, plain = scorer.score(SUSPECT), scorer.score(PLAIN)

    assert scorer.settings == detector.Settings(name="tiny-test", threshold=0.6, temperature=2.0)
    assert suspect > 0.6 > plain
    assert 0 <= plain <= 1


def test_temperature_softens_the_score(tmp_path):
    folder = tiny_model(tmp_path / "hot")
    sharp = detector.OnnxDetector(folder).score(SUSPECT)
    settings = json.loads((folder / "detector.json").read_text())
    (folder / "detector.json").write_text(json.dumps({**settings, "temperature": 8.0}))

    soft = detector.OnnxDetector(folder).score(SUSPECT)

    assert 0.5 < soft < sharp


def test_a_model_with_one_logit(tmp_path):
    scorer = detector.OnnxDetector(tiny_model(tmp_path / "one", logits=1))

    assert scorer.score(SUSPECT) > 0.6 > scorer.score(PLAIN)


def test_code_is_cleaned_up_first_when_the_model_was_trained_that_way(model):
    commented = "x = 1  # Initialize Initialize Initialize\n"
    before = detector.OnnxDetector(model).score(commented, "python")
    settings = json.loads((model / "detector.json").read_text())
    (model / "detector.json").write_text(json.dumps({**settings, "normalize": True}))

    after = detector.OnnxDetector(model).score(commented, "python")

    assert after <= 0.5 < before  # only the comment voted AI


def test_long_code_is_cut_to_the_models_length(model):
    settings = json.loads((model / "detector.json").read_text())
    (model / "detector.json").write_text(json.dumps({**settings, "max_length": 3}))

    # Only the first three words count, and none of them votes AI
    assert detector.OnnxDetector(model).score("print print print " + SUSPECT) < 0.5


@pytest.mark.parametrize(
    "settings",
    [{"threshold": 0.5}, {"name": "x", "threshold": 1.5}, {"name": "x", "threshold": "high"}],
)
def test_a_broken_settings_file_is_a_clear_failure(model, settings):
    (model / "detector.json").write_text(json.dumps(settings))

    with pytest.raises(JobFailed, match="detector.json"):
        detector.OnnxDetector(model).settings  # noqa: B018


def test_the_detector_is_off_without_its_files(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "detector_dir", str(tmp_path / "missing"))

    assert detector.installed() is False
    assert detector.current() is None


def handed_in(sqlite_db, live, students, code: str) -> Submission:
    exam = sqlite_db.get(Exam, live["id"])
    session = exam.sessions[0]
    exams.save_code(sqlite_db, session.answers[0], "python", code, utcnow())
    exams.hand_in(sqlite_db, session, utcnow())
    sqlite_db.commit()
    return session.answers[0].submission


def test_handing_in_queues_the_detector(sqlite_db, live, students):
    answer = handed_in(sqlite_db, live, students, SUSPECT)

    job = sqlite_db.scalar(select(Job).where(Job.kind == JobKind.detect))
    assert job.subject_id == answer.id


def test_the_teacher_sees_the_score(as_teacher, sqlite_db, live, students, model):
    answer = handed_in(sqlite_db, live, students, SUSPECT)

    detector.detect(sqlite_db, answer.id, detector.current())

    stored = sqlite_db.scalar(select(DetectorScore))
    assert (stored.submission_id, stored.model, stored.threshold) == (answer.id, "tiny-test", 0.6)
    seat = as_teacher.get(f"/api/exams/{live['id']}").json()["sessions"][0]
    assert seat["ai_score"] == stored.score > 0.6
    assert seat["ai_flagged"] is True
    one = as_teacher.get(f"/api/exams/{live['id']}/sessions/{seat['id']}").json()
    assert one["ai_score"] == stored.score
    assert as_teacher.get("/api/health").json()["detector"] == "ok"


def test_without_a_detector_answers_get_no_score(as_teacher, sqlite_db, live, students):
    answer = handed_in(sqlite_db, live, students, SUSPECT)

    detector.detect(sqlite_db, answer.id, None)

    assert sqlite_db.scalars(select(DetectorScore)).all() == []
    seat = as_teacher.get(f"/api/exams/{live['id']}").json()["sessions"][0]
    assert (seat["ai_score"], seat["ai_flagged"]) == (None, None)


def test_scoring_again_replaces_the_score(sqlite_db, live, students, model):
    answer = handed_in(sqlite_db, live, students, SUSPECT)
    detector.detect(sqlite_db, answer.id, detector.current())
    detector.detect(sqlite_db, answer.id, detector.current())

    assert len(sqlite_db.scalars(select(DetectorScore)).all()) == 1


def test_backfill_queues_answers_without_a_score(sqlite_db, live, students, variant, teacher):
    answer = handed_in(sqlite_db, live, students, SUSPECT)
    sqlite_db.execute(delete(Job))
    # A teacher's own test run is not an answer
    submit(sqlite_db, variant, teacher, SubmissionKind.teacher_run, "python", PLAIN)
    sqlite_db.commit()

    assert detector.backfill(sqlite_db) == 1
    [job] = sqlite_db.scalars(select(Job).where(Job.kind == JobKind.detect)).all()
    assert job.subject_id == answer.id


def test_the_worker_runs_the_detector_lane(engine, sqlite_db, live, students, model):
    answer = handed_in(sqlite_db, live, students, SUSPECT)
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    lane = worker.lane(worker.tasks(FakeSandbox()), worker.LANES["detector"][0])

    assert worker.run_next(sessions, lane) is True

    sqlite_db.expire_all()
    assert sqlite_db.get(Submission, answer.id).detection.model == "tiny-test"
    assert worker.run_next(sessions, lane) is False


def test_an_answer_deleted_while_it_is_scored_is_skipped(engine, sqlite_db, live, students, model):
    answer = handed_in(sqlite_db, live, students, SUSPECT)
    scorer = detector.OnnxDetector(model)

    class DeletedMeanwhile:
        settings = scorer.settings

        def score(self, code, language=""):
            # A teacher deletes the exam, in another request, while the model is busy
            sqlite_db.execute(delete(Job))
            sqlite_db.execute(delete(Submission).where(Submission.id == answer.id))
            sqlite_db.commit()
            return scorer.score(code, language)

    with Session(engine, expire_on_commit=False) as db:
        detector.detect(db, answer.id, DeletedMeanwhile())

    sqlite_db.expire_all()
    assert sqlite_db.get(Submission, answer.id) is None
    assert sqlite_db.scalars(select(DetectorScore)).all() == []
