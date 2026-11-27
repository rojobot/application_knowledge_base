"""facts, fact versions, owner assignments, answers, answer history

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("reads_facts", sa.JSON(), nullable=False,
                                         server_default=sa.text("'[]'")))
    op.add_column("questions", sa.Column("confirms_facts", sa.JSON(), nullable=False,
                                         server_default=sa.text("'[]'")))
    op.create_table(
        "facts",
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("owner", sa.String(length=60), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("confirmed_by", sa.String(length=200), nullable=False),
        sa.Column("confirmed_date", sa.Date(), nullable=True),
        sa.CheckConstraint("type IN ('list', 'text', 'yesno', 'number')", name="ck_facts_type"),
        sa.CheckConstraint("status IN ('Draft', 'Confirmed', 'Retired')", name="ck_facts_status"),
        sa.PrimaryKeyConstraint("key"),
    )
    op.create_index("ix_facts_owner", "facts", ["owner"])
    op.create_table(
        "fact_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fact_key", sa.String(length=60), nullable=False),
        sa.Column("v", sa.Integer(), nullable=False),
        sa.Column("hash", sa.String(length=8), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("confirmed_by", sa.String(length=200), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["fact_key"], ["facts.key"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("fact_key", "v", name="uq_fact_versions_fact_key_v"),
    )
    op.create_index("ix_fact_versions_fact_key", "fact_versions", ["fact_key"])
    op.create_table(
        "fact_owner_assignments",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("owner", sa.String(length=60), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id", "owner"),
    )
    op.create_table(
        "answers",
        sa.Column("question_id", sa.String(length=60), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("respondent", sa.String(length=500), nullable=False),
        sa.Column("interview_date", sa.Date(), nullable=True),
        sa.Column("answer_source", sa.String(length=100), nullable=False),
        sa.Column("agrees_with_facts", sa.String(length=20), nullable=False),
        sa.Column("disagreement_detail", sa.Text(), nullable=False),
        sa.Column("carry_into_oracle", sa.String(length=40), nullable=False),
        sa.Column("fact_versions_used", sa.Text(), nullable=False),
        sa.Column("facts_shown_stamp", sa.Text(), nullable=False),
        sa.Column("superseded_answer", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.String(length=100), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
        sa.PrimaryKeyConstraint("question_id"),
    )
    op.create_table(
        "answer_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=60), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("changed_by", sa.String(length=100), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_answer_history_question_id", "answer_history", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_answer_history_question_id", table_name="answer_history")
    op.drop_table("answer_history")
    op.drop_table("answers")
    op.drop_table("fact_owner_assignments")
    op.drop_index("ix_fact_versions_fact_key", table_name="fact_versions")
    op.drop_table("fact_versions")
    op.drop_index("ix_facts_owner", table_name="facts")
    op.drop_table("facts")
    op.drop_column("questions", "confirms_facts")
    op.drop_column("questions", "reads_facts")
