from alembic import op
import sqlalchemy as sa

revision = "0003_account_verification"
down_revision = "0002_security_hardening"
branch_labels = None
depends_on = None


def upgrade():
    # Existing accounts predate email verification. Preserve their access while
    # requiring verification for every newly created account going forward.
    op.add_column("users", sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.alter_column("users", "is_verified", server_default=sa.false())

    verification_token = sa.String(128)
    op.create_table(
        "email_verification_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", verification_token, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_email_verification_tokens_user_id", "email_verification_tokens", ["user_id"])
    op.create_index("ix_email_verification_tokens_token_hash", "email_verification_tokens", ["token_hash"], unique=True)
    op.create_index("ix_email_verification_tokens_expires_at", "email_verification_tokens", ["expires_at"])

    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'email_verification_request'")
    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'email_verified'")
    op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'account_delete'")


def downgrade():
    op.drop_table("email_verification_tokens")
    op.drop_column("users", "is_verified")
