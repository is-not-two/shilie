"""Print guarded community schema SQL; never executes DDL at startup or from the CLI."""
from __future__ import annotations

import argparse
import os
import re
from importlib.resources import files

MIGRATIONS = (
    "community_schema.sql",
    "community_identity.sql",
    "community_invitations.sql",
    "community_preview_grants.sql",
    "community_attachment_storage.sql",
    "community_scan_permissions.sql",
    "community_search.sql",
    "community_search_rank.sql",
    "community_feed_order.sql",
    "community_review_evidence.sql",
    "community_workspace_owner.sql",
    "community_revision.sql",
    "community_public_epoch.sql",
    "community_issue_invite.sql",
    "community_return_invite.sql",
    "community_invite_idempotency.sql",
    "community_attachment_admission.sql",
    "community_attachment_reservation.sql",
    "community_questions.sql",
    "community_question_replies.sql",
    "community_help_requests.sql",
    "community_help_work.sql",
    "community_help_notices.sql",
    "community_help_files.sql",
    "community_help_request_notices.sql",
    "community_member_admin.sql",
    "community_help_file_guard.sql",
    "community_attachment_shared_budget.sql",
    "community_help_file_access.sql",
    "community_content_policy.sql",
    "community_support_queue_metadata.sql",
    "community_admin_console.sql",
    "community_help_history.sql",
    "community_reputation.sql",
    "community_explore.sql",
    "community_member_items.sql",
)


def psql_script(*, test_database: str | None = None) -> str:
    """Return a psql script guarded against accidental application to the wrong database/port.

    Expected database, port and application role are read from POSTGRES_DB, POSTGRES_PORT and
    COMMUNITY_APP_ROLE (defaults: shilie, 5432, shilie_app). Apply the printed SQL only as a
    database administrator after reviewing it and provisioning the application role.
    """
    database = test_database or os.environ.get("POSTGRES_DB", "shilie")
    port = os.environ.get("POSTGRES_PORT", "5432")
    role = os.environ.get("COMMUNITY_APP_ROLE", "shilie_app")
    if test_database is not None and not re.fullmatch(r"shilie_ci_[a-f0-9]{12}", test_database):
        raise ValueError("only generated shilie_ci_<12 hex> test databases are allowed")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", role):
        raise ValueError("COMMUNITY_APP_ROLE must be a simple PostgreSQL role name")
    guard = """
DO $guard$
BEGIN
 IF current_database() <> '__EXPECTED_DATABASE__' OR current_setting('port') <> '__EXPECTED_PORT__' THEN
  RAISE EXCEPTION 'Community migration refuses this database/port';
 END IF;
 IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='__APPLICATION_ROLE__') THEN
  RAISE EXCEPTION 'Application role must be provisioned first';
 END IF;
END $guard$;
""".replace("__EXPECTED_DATABASE__", database).replace("__EXPECTED_PORT__", port).replace("__APPLICATION_ROLE__", role)
    chunks = [chr(92) + "set ON_ERROR_STOP on", guard]
    root = files("rag_tech_retriever.platform")
    for name in MIGRATIONS:
        source = root.joinpath(name).read_text(encoding="utf-8-sig")
        if role != "shilie_app":
            source = source.replace("shilie_app", role)
        if role != "shilie_attachment_scanner":
            source = source.replace("shilie_attachment_scanner", role + "_attachment_scanner")
        chunks.extend(["-- " + name, source])
    return chr(10).join(chunks)


def main() -> None:
    """List migrations by default; --emit prints SQL without connecting to any database."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true", help="Print guarded SQL for psql; does not execute it.")
    parser.add_argument("--test-database", help="Explicit generated CI database; cannot name production")
    args = parser.parse_args()
    if args.test_database and not args.emit:
        parser.error("--test-database requires --emit; this command never connects")
    print(psql_script(test_database=args.test_database) if args.emit else chr(10).join(MIGRATIONS))


if __name__ == "__main__":
    main()
