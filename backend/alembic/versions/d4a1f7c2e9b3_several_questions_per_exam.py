"""several questions per exam

An exam gets one to four questions (exam_questions), and each seated student one answer per
question (answers), which takes over the version, code, graded submission and test-mark
override that used to sit on the session. Every existing exam becomes a one-question exam with
the same problem, marks and seat offset, so exams already set up (or already marked) carry on
exactly as before.

Revision ID: d4a1f7c2e9b3
Revises: c2f8a6d31b47
Create Date: 2026-11-23 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4a1f7c2e9b3"
down_revision: str | Sequence[str] | None = "c2f8a6d31b47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "exam_questions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("exam_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("problem_id", sa.Integer(), nullable=False),
        sa.Column("marks", sa.Integer(), nullable=False),
        sa.Column("variant_offset", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_id", "position"),
    )
    op.create_index(op.f("ix_exam_questions_exam_id"), "exam_questions", ["exam_id"])
    op.execute(
        "INSERT INTO exam_questions (exam_id, position, problem_id, marks, variant_offset) "
        "SELECT id, 0, problem_id, test_marks, variant_offset FROM exams"
    )

    op.create_table(
        "answers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("variant_id", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=True),
        sa.Column("code", sa.Text(), nullable=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submission_id", sa.Integer(), nullable=True),
        sa.Column("test_override", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["question_id"], ["exam_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["exam_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submission_id"], ["submissions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variant_id"], ["variants.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "question_id"),
    )
    op.create_index(op.f("ix_answers_session_id"), "answers", ["session_id"])
    op.execute(
        "INSERT INTO answers (session_id, question_id, variant_id, language, code, saved_at, "
        "submission_id, test_override) "
        "SELECT s.id, q.id, s.variant_id, s.language, s.code, s.saved_at, s.submission_id, "
        "s.test_override FROM exam_sessions s JOIN exam_questions q ON q.exam_id = s.exam_id "
        "ORDER BY s.id"
    )

    # Snapshots belong to an answer now
    op.add_column("code_snapshots", sa.Column("answer_id", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE code_snapshots SET answer_id = a.id FROM answers a "
        "WHERE a.session_id = code_snapshots.session_id"
    )
    op.alter_column("code_snapshots", "answer_id", nullable=False)
    op.create_foreign_key(
        None, "code_snapshots", "answers", ["answer_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index(op.f("ix_code_snapshots_answer_id"), "code_snapshots", ["answer_id"])
    op.drop_index("ix_code_snapshots_session_id", table_name="code_snapshots")
    op.drop_column("code_snapshots", "session_id")

    # Which answer a viva question is about, and which answer a test-mark change was for
    op.add_column("viva_questions", sa.Column("about_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        None, "viva_questions", "answers", ["about_id"], ["id"], ondelete="CASCADE"
    )
    op.execute(
        "UPDATE viva_questions SET about_id = a.id FROM answers a "
        "WHERE a.session_id = viva_questions.session_id"
    )
    op.add_column("score_changes", sa.Column("answer_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        None, "score_changes", "answers", ["answer_id"], ["id"], ondelete="SET NULL"
    )
    op.execute(
        "UPDATE score_changes SET answer_id = a.id FROM answers a "
        "WHERE a.session_id = score_changes.session_id AND score_changes.what = 'tests'"
    )

    # A copy-check pair is two answers now, not two students
    for side in ("first_id", "second_id"):
        op.drop_constraint(f"similarity_pairs_{side}_fkey", "similarity_pairs", type_="foreignkey")
        op.execute(
            f"UPDATE similarity_pairs SET {side} = a.id FROM answers a "
            f"WHERE a.session_id = similarity_pairs.{side}"
        )
        op.create_foreign_key(
            None, "similarity_pairs", "answers", [side], ["id"], ondelete="CASCADE"
        )
    op.execute(
        "UPDATE copy_checks SET skipped = ("
        "  SELECT COALESCE(json_agg(json_build_object("
        "    'answer_id', a.id, 'reason', item->>'reason')), '[]'::json)"
        "  FROM json_array_elements(copy_checks.skipped) AS item"
        "  JOIN answers a ON a.session_id = (item->>'session_id')::int"
        ") WHERE json_array_length(skipped) > 0"
    )

    op.drop_column("exam_sessions", "variant_id")
    op.drop_column("exam_sessions", "language")
    op.drop_column("exam_sessions", "code")
    op.drop_column("exam_sessions", "submission_id")
    op.drop_column("exam_sessions", "test_override")
    op.drop_column("exams", "problem_id")
    op.drop_column("exams", "variant_offset")
    op.drop_column("exams", "test_marks")


def downgrade() -> None:
    """Back to one question per exam: keeps Q1 of each exam and drops the other questions."""
    op.add_column("exams", sa.Column("test_marks", sa.Integer(), server_default="10"))
    op.add_column("exams", sa.Column("variant_offset", sa.Integer()))
    op.add_column("exams", sa.Column("problem_id", sa.Integer()))
    op.execute(
        "UPDATE exams SET problem_id = q.problem_id, variant_offset = q.variant_offset, "
        "test_marks = q.marks FROM exam_questions q WHERE q.exam_id = exams.id AND q.position = 0"
    )
    op.alter_column("exams", "test_marks", nullable=False)
    op.alter_column("exams", "variant_offset", nullable=False)
    op.alter_column("exams", "problem_id", nullable=False)
    op.create_foreign_key(None, "exams", "problems", ["problem_id"], ["id"], ondelete="RESTRICT")

    op.add_column("exam_sessions", sa.Column("test_override", sa.Float()))
    op.add_column("exam_sessions", sa.Column("submission_id", sa.Integer()))
    op.add_column("exam_sessions", sa.Column("code", sa.Text()))
    op.add_column("exam_sessions", sa.Column("language", sa.String(length=10)))
    op.add_column("exam_sessions", sa.Column("variant_id", sa.Integer()))
    op.execute(
        "UPDATE exam_sessions SET variant_id = a.variant_id, language = a.language, "
        "code = a.code, submission_id = a.submission_id, test_override = a.test_override "
        "FROM answers a JOIN exam_questions q ON q.id = a.question_id "
        "WHERE a.session_id = exam_sessions.id AND q.position = 0"
    )
    op.alter_column("exam_sessions", "variant_id", nullable=False)
    op.create_foreign_key(
        None, "exam_sessions", "variants", ["variant_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_foreign_key(
        None, "exam_sessions", "submissions", ["submission_id"], ["id"], ondelete="SET NULL"
    )

    first = (
        "SELECT a.id FROM answers a JOIN exam_questions q ON q.id = a.question_id "
        "WHERE q.position = 0"
    )
    op.execute(f"DELETE FROM similarity_pairs WHERE first_id NOT IN ({first})")
    for side in ("first_id", "second_id"):
        op.drop_constraint(f"similarity_pairs_{side}_fkey", "similarity_pairs", type_="foreignkey")
        op.execute(
            f"UPDATE similarity_pairs SET {side} = a.session_id FROM answers a "
            f"WHERE a.id = similarity_pairs.{side}"
        )
        op.create_foreign_key(
            None, "similarity_pairs", "exam_sessions", [side], ["id"], ondelete="CASCADE"
        )
    op.execute(
        "UPDATE copy_checks SET skipped = ("
        "  SELECT COALESCE(json_agg(json_build_object("
        "    'session_id', a.session_id, 'reason', item->>'reason')), '[]'::json)"
        "  FROM json_array_elements(copy_checks.skipped) AS item"
        "  JOIN answers a ON a.id = (item->>'answer_id')::int"
        ") WHERE json_array_length(skipped) > 0"
    )

    op.drop_constraint("score_changes_answer_id_fkey", "score_changes", type_="foreignkey")
    op.drop_column("score_changes", "answer_id")
    op.drop_constraint("viva_questions_about_id_fkey", "viva_questions", type_="foreignkey")
    op.drop_column("viva_questions", "about_id")

    op.add_column("code_snapshots", sa.Column("session_id", sa.Integer()))
    op.execute(
        "UPDATE code_snapshots SET session_id = a.session_id FROM answers a "
        "WHERE a.id = code_snapshots.answer_id"
    )
    op.execute(f"DELETE FROM code_snapshots WHERE answer_id NOT IN ({first})")
    op.alter_column("code_snapshots", "session_id", nullable=False)
    op.create_foreign_key(
        None, "code_snapshots", "exam_sessions", ["session_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_code_snapshots_session_id", "code_snapshots", ["session_id"])
    op.drop_index(op.f("ix_code_snapshots_answer_id"), table_name="code_snapshots")
    op.drop_column("code_snapshots", "answer_id")

    op.drop_index(op.f("ix_answers_session_id"), table_name="answers")
    op.drop_table("answers")
    op.drop_index(op.f("ix_exam_questions_exam_id"), table_name="exam_questions")
    op.drop_table("exam_questions")
