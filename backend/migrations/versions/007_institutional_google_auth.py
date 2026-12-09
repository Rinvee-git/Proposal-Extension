"""Browser-bound single-use OAuth transactions and stable Google identities."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "007_google_auth"
down_revision = "decefa9a19ba"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users", sa.Column("google_subject", sa.String(255, collation="utf8mb4_bin"), nullable=True)
    )
    op.create_unique_constraint("uq_users_google_subject", "users", ["google_subject"])
    op.create_table(
        "oauth_login_states",
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True, autoincrement=True),
        sa.Column("uuid", sa.String(36), nullable=False, unique=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.text("UTC_TIMESTAMP()")
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False, server_default=sa.text("UTC_TIMESTAMP()")
        ),
        sa.Column("state_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("browser_hash", sa.String(64), nullable=False),
        sa.Column("nonce_hash", sa.String(64), nullable=False),
        sa.Column("code_verifier", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
    )
    op.create_index("ix_oauth_state_expiry", "oauth_login_states", ["expires_at"])


def downgrade():
    op.drop_table("oauth_login_states")
    op.drop_constraint("uq_users_google_subject", "users", type_="unique")
    op.drop_column("users", "google_subject")
