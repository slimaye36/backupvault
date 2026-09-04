from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

user_role = sa.Enum("USER", "ADMIN", name="userrole")
file_category = sa.Enum("photos", "videos", "documents", "archives", "apks", "audio", "other", name="filecategory")
upload_status = sa.Enum("pending", "uploading", "completed", "failed", "cancelled", name="uploadstatus")

def upgrade():
    bind = op.get_bind()
    user_role.create(bind, checkfirst=True)
    file_category.create(bind, checkfirst=True)
    upload_status.create(bind, checkfirst=True)
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "files",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(1024), nullable=False),
        sa.Column("extension", sa.String(32), nullable=False),
        sa.Column("mime_type", sa.String(255), nullable=True),
        sa.Column("category", file_category, nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("blob_name", sa.String(2048), nullable=True, unique=True),
        sa.Column("blob_container", sa.String(255), nullable=True),
        sa.Column("checksum", sa.String(128), nullable=True),
        sa.Column("upload_status", upload_status, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_files_user_id", "files", ["user_id"])
    op.create_index("ix_files_extension", "files", ["extension"])
    op.create_index("ix_files_category", "files", ["category"])
    op.create_index("ix_files_upload_status", "files", ["upload_status"])

def downgrade():
    op.drop_table("files")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    bind = op.get_bind()
    upload_status.drop(bind, checkfirst=True)
    file_category.drop(bind, checkfirst=True)
    user_role.drop(bind, checkfirst=True)
