"""SQLite persistence for college metadata, policies, and policy audit events."""

import json
import os
import secrets
import sqlite3
import string
import uuid
from datetime import datetime, timezone


DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campusaid.db")
POLICY_STATUSES = {"listed", "unlisted", "draft"}


class _ClosingConnection(sqlite3.Connection):
    def __exit__(self, exception_type, exception, traceback):
        try:
            return super().__exit__(exception_type, exception, traceback)
        finally:
            self.close()


def connect(database_path=None):
    connection = sqlite3.connect(
        database_path or DATABASE_PATH,
        timeout=10,
        factory=_ClosingConnection,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _policy_status(status):
    normalized = "listed" if status == "active" else status
    if normalized not in POLICY_STATUSES:
        raise ValueError(f"Unsupported policy status: {status}")
    return normalized


def _metadata(college_data):
    return {
        key: value
        for key, value in college_data.items()
        if key not in {"id", "name", "policies", "change_log"}
    }


def _insert_policy(connection, college_id, policy_key, policy):
    connection.execute(
        """
        INSERT INTO policies (college_id, policy_key, title, category, status, rules_json, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(college_id, policy_key) DO UPDATE SET
            title = excluded.title,
            category = excluded.category,
            status = excluded.status,
            rules_json = excluded.rules_json,
            updated_at = excluded.updated_at
        """,
        (
            college_id,
            policy_key,
            policy.get("title", ""),
            policy.get("category", ""),
            _policy_status(policy.get("status", "active")),
            json.dumps(policy.get("rules", []), ensure_ascii=False),
            datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        ),
    )


def _insert_change_log(connection, college_id, entry):
    title = entry.get("policy_title") or entry.get("policy_key") or "Policy"
    action = entry.get("action", "updated")
    summary = entry.get("summary")
    if not summary:
        summary = f"{action.replace('_', ' ').capitalize()}: {title}"
    created_at = entry.get("timestamp") or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    connection.execute(
        """
        INSERT INTO policy_change_log (college_id, policy_title, action, summary, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (college_id, title, action, summary, created_at),
    )


def initialize_database(colleges, database_path=None):
    """Create the schema and seed college JSON data without overwriting SQLite data."""
    with connect(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS colleges (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                college_id TEXT NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
                policy_key TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('listed', 'unlisted', 'draft')),
                rules_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (college_id, policy_key)
            );
            CREATE TABLE IF NOT EXISTS policy_change_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                college_id TEXT NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
                policy_title TEXT NOT NULL,
                action TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS social_content (
                college_id TEXT NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
                resource_type TEXT NOT NULL CHECK (resource_type IN ('post', 'message')),
                resource_id TEXT NOT NULL,
                author_name TEXT NOT NULL,
                author_role TEXT NOT NULL,
                channel_id TEXT NOT NULL DEFAULT '',
                channel_scope TEXT NOT NULL,
                channel_visibility TEXT NOT NULL DEFAULT 'public',
                deleted_at TEXT,
                PRIMARY KEY (college_id, resource_type, resource_id)
            );
            CREATE TABLE IF NOT EXISTS classroom_channels (
                college_id TEXT NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                subject_id TEXT NOT NULL,
                name TEXT NOT NULL,
                topic TEXT NOT NULL DEFAULT '',
                channel_type TEXT NOT NULL DEFAULT 'open',
                is_custom INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (college_id, id)
            );
            CREATE TABLE IF NOT EXISTS classroom_groups (
                college_id TEXT NOT NULL REFERENCES colleges(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                topic TEXT NOT NULL DEFAULT '',
                visibility TEXT NOT NULL CHECK (visibility IN ('public', 'private')),
                creator_name TEXT NOT NULL,
                creator_role TEXT NOT NULL,
                invite_code TEXT UNIQUE,
                PRIMARY KEY (college_id, id)
            );
            CREATE TABLE IF NOT EXISTS classroom_group_members (
                college_id TEXT NOT NULL,
                group_id TEXT NOT NULL,
                member_name TEXT NOT NULL,
                member_role TEXT NOT NULL,
                joined_at TEXT NOT NULL,
                PRIMARY KEY (college_id, group_id, member_name),
                FOREIGN KEY (college_id, group_id)
                    REFERENCES classroom_groups(college_id, id) ON DELETE CASCADE
            );
            """
        )
        classroom_channel_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(classroom_channels)")
        }
        if "is_custom" not in classroom_channel_columns:
            connection.execute(
                "ALTER TABLE classroom_channels ADD COLUMN is_custom INTEGER NOT NULL DEFAULT 0"
            )
        if "is_active" not in classroom_channel_columns:
            connection.execute(
                "ALTER TABLE classroom_channels ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1"
            )
        existing_colleges = {
            row["id"] for row in connection.execute("SELECT id FROM colleges")
        }
        for college_id, college_data in colleges.items():
            if college_id in existing_colleges:
                continue
            connection.execute(
                "INSERT INTO colleges (id, name, metadata_json) VALUES (?, ?, ?)",
                (
                    college_id,
                    college_data.get("name", college_id),
                    json.dumps(_metadata(college_data), ensure_ascii=False),
                ),
            )
            for policy_key, policy in college_data.get("policies", {}).items():
                if isinstance(policy, dict):
                    _insert_policy(connection, college_id, policy_key, policy)
            for entry in college_data.get("change_log", []):
                if isinstance(entry, dict):
                    _insert_change_log(connection, college_id, entry)


def load_college_data(college_id, database_path=None, listed_only=False):
    with connect(database_path) as connection:
        college = connection.execute(
            "SELECT id, name, metadata_json FROM colleges WHERE id = ?",
            (college_id,),
        ).fetchone()
        if college is None:
            return None

        data = json.loads(college["metadata_json"])
        data.update({"id": college["id"], "name": college["name"]})
        data["policies"] = {}
        status_filter = " AND status = 'listed'" if listed_only else ""
        rows = connection.execute(
            f"""
            SELECT policy_key, title, category, status, rules_json
            FROM policies WHERE college_id = ?{status_filter} ORDER BY id
            """,
            (college_id,),
        ).fetchall()
        for row in rows:
            data["policies"][row["policy_key"]] = {
                "title": row["title"],
                "category": row["category"],
                "status": "active" if row["status"] == "listed" else row["status"],
                "rules": json.loads(row["rules_json"]),
            }

        data["change_log"] = [
            {
                "timestamp": row["created_at"],
                "action": row["action"],
                "policy_title": row["policy_title"],
                "summary": row["summary"],
            }
            for row in connection.execute(
                """
                SELECT policy_title, action, summary, created_at
                FROM policy_change_log WHERE college_id = ?
                ORDER BY id DESC LIMIT 500
                """,
                (college_id,),
            )
        ]
        return data


def save_college_data(college_data, audit_entries=(), database_path=None):
    """Persist the full policy set and metadata atomically, plus new audit entries."""
    college_id = college_data["id"]
    policies = college_data.get("policies", {})
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO colleges (id, name, metadata_json) VALUES (?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                metadata_json = excluded.metadata_json
            """,
            (
                college_id,
                college_data.get("name", college_id),
                json.dumps(_metadata(college_data), ensure_ascii=False),
            ),
        )
        keys = list(policies)
        if keys:
            placeholders = ",".join("?" for _ in keys)
            connection.execute(
                f"DELETE FROM policies WHERE college_id = ? AND policy_key NOT IN ({placeholders})",
                [college_id, *keys],
            )
        else:
            connection.execute("DELETE FROM policies WHERE college_id = ?", (college_id,))

        for policy_key, policy in policies.items():
            _insert_policy(connection, college_id, policy_key, policy)
        for entry in audit_entries:
            _insert_change_log(connection, college_id, entry)


def register_classroom_channel(college_id, channel, subject_id, database_path=None):
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO classroom_channels
                (college_id, id, subject_id, name, topic, channel_type)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                college_id,
                channel["id"],
                subject_id,
                channel.get("name", ""),
                channel.get("topic", ""),
                channel.get("type", "open"),
            ),
        )


def create_custom_classroom_channel(college_id, channel, subject_id, database_path=None):
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO classroom_channels
                (college_id, id, subject_id, name, topic, channel_type, is_custom)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (
                college_id,
                channel["id"],
                subject_id,
                channel.get("name", ""),
                channel.get("topic", ""),
                channel.get("type", "open"),
            ),
        )


def update_custom_classroom_channel(college_id, channel_id, name, topic, database_path=None):
    with connect(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE classroom_channels SET name = ?, topic = ?
            WHERE college_id = ? AND id = ? AND is_custom = 1 AND is_active = 1
            """,
            (name, topic, college_id, channel_id),
        )
        return cursor.rowcount == 1


def delete_custom_classroom_channel(college_id, channel_id, database_path=None):
    with connect(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE classroom_channels SET is_active = 0
            WHERE college_id = ? AND id = ? AND is_custom = 1 AND is_active = 1
            """,
            (college_id, channel_id),
        )
        return cursor.rowcount == 1


def classroom_channel_exists(college_id, channel_id, database_path=None):
    with connect(database_path) as connection:
        return connection.execute(
            """
            SELECT 1 FROM classroom_channels
            WHERE college_id = ? AND id = ? AND is_custom = 1 AND is_active = 1
            """,
            (college_id, channel_id),
        ).fetchone() is not None


def list_custom_classroom_channels(college_id, database_path=None):
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT id, subject_id, name, topic, channel_type
            FROM classroom_channels
            WHERE college_id = ? AND is_custom = 1 AND is_active = 1
            ORDER BY name COLLATE NOCASE
            """,
            (college_id,),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "subjectId": row["subject_id"],
                "name": row["name"],
                "topic": row["topic"],
                "type": row["channel_type"],
                "isCustom": True,
                "messages": [],
                "unread": 0,
            }
            for row in rows
        ]


def seed_classroom_group(college_id, group, database_path=None):
    visibility = group.get("visibility", "public")
    if visibility not in {"public", "private"}:
        visibility = "public"
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO classroom_groups
                (college_id, id, name, topic, visibility, creator_name, creator_role, invite_code)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                college_id,
                group["id"],
                group.get("name", ""),
                group.get("topic", ""),
                visibility,
                group.get("creator", "Campus member"),
                group.get("creatorRole", "student"),
                group.get("inviteCode"),
            ),
        )
        creator_name = group.get("creator", "Campus member")
        connection.execute(
            """
            INSERT OR IGNORE INTO classroom_group_members
                (college_id, group_id, member_name, member_role, joined_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                college_id,
                group["id"],
                creator_name,
                group.get("creatorRole", "student"),
                datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            ),
        )


def register_social_content(
    college_id,
    resource_type,
    resource_id,
    author_name,
    author_role,
    channel_id="",
    database_path=None,
):
    if resource_type == "post":
        channel_scope = "campus_feed"
        channel_visibility = "public"
    elif resource_type == "message":
        with connect(database_path) as connection:
            channel = connection.execute(
                """
                SELECT 'academic_subject' AS channel_scope, 'public' AS visibility
                FROM classroom_channels WHERE college_id = ? AND id = ? AND is_active = 1
                UNION ALL
                SELECT CASE visibility WHEN 'private' THEN 'private_group' ELSE 'public_club' END,
                    visibility
                FROM classroom_groups WHERE college_id = ? AND id = ?
                LIMIT 1
                """,
                (college_id, channel_id, college_id, channel_id),
            ).fetchone()
            if channel is None:
                raise ValueError("The classroom channel is not available.")
            channel_scope = channel["channel_scope"]
            channel_visibility = channel["visibility"]
            if channel_visibility == "private":
                member = connection.execute(
                    """
                    SELECT 1 FROM classroom_group_members
                    WHERE college_id = ? AND group_id = ? AND member_name = ?
                    """,
                    (college_id, channel_id, author_name),
                ).fetchone()
                if author_role.lower() != "student" or member is None:
                    raise PermissionError("Only student members can post in a private study group.")
    else:
        raise ValueError("Unsupported social content type.")

    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO social_content
                (college_id, resource_type, resource_id, author_name, author_role,
                 channel_id, channel_scope, channel_visibility)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                college_id,
                resource_type,
                resource_id,
                author_name,
                author_role,
                channel_id,
                channel_scope,
                channel_visibility,
            ),
        )
        return connection.execute(
            """
            SELECT college_id, resource_type, resource_id, author_name, author_role,
                   channel_id, channel_scope, channel_visibility, deleted_at
            FROM social_content WHERE college_id = ? AND resource_type = ? AND resource_id = ?
            """,
            (college_id, resource_type, resource_id),
        ).fetchone()


def get_social_content(college_id, resource_type, resource_id, database_path=None):
    with connect(database_path) as connection:
        return connection.execute(
            """
            SELECT college_id, resource_type, resource_id, author_name, author_role,
                   channel_id, channel_scope, channel_visibility, deleted_at
            FROM social_content WHERE college_id = ? AND resource_type = ? AND resource_id = ?
            """,
            (college_id, resource_type, resource_id),
        ).fetchone()


def mark_social_content_deleted(college_id, resource_type, resource_id, database_path=None):
    deleted_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    with connect(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE social_content SET deleted_at = ?
            WHERE college_id = ? AND resource_type = ? AND resource_id = ? AND deleted_at IS NULL
            """,
            (deleted_at, college_id, resource_type, resource_id),
        )
        return cursor.rowcount == 1


def deleted_social_content(college_id, member_name=None, role=None, database_path=None):
    with connect(database_path) as connection:
        return [
            {"type": row["resource_type"], "id": row["resource_id"], "channelId": row["channel_id"]}
            for row in connection.execute(
                """
                SELECT content.resource_type, content.resource_id, content.channel_id
                FROM social_content AS content
                WHERE content.college_id = ? AND content.deleted_at IS NOT NULL
                    AND (
                        content.channel_visibility != 'private'
                        OR (
                            ? = 'student' AND EXISTS (
                                SELECT 1 FROM classroom_group_members AS members
                                WHERE members.college_id = content.college_id
                                    AND members.group_id = content.channel_id
                                    AND members.member_name = ?
                            )
                        )
                    )
                """,
                (college_id, role, member_name),
            )
        ]


def create_classroom_group(college_id, name, topic, visibility, creator_name, creator_role, database_path=None):
    group_id = f"group-{uuid.uuid4()}"
    invite_code = None
    if visibility == "private":
        token = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(12))
        invite_code = f"CS-{token[:4]}-{token[4:8]}-{token[8:12]}"
    with connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO classroom_groups
                (college_id, id, name, topic, visibility, creator_name, creator_role, invite_code)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (college_id, group_id, name, topic, visibility, creator_name, creator_role, invite_code),
        )
        connection.execute(
            """
            INSERT INTO classroom_group_members
                (college_id, group_id, member_name, member_role, joined_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                college_id,
                group_id,
                creator_name,
                creator_role,
                datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            ),
        )
    return get_classroom_group(college_id, group_id, creator_name, creator_role, database_path)


def classroom_group_name_exists(college_id, name, database_path=None):
    with connect(database_path) as connection:
        return connection.execute(
            "SELECT 1 FROM classroom_groups WHERE college_id = ? AND name = ? COLLATE NOCASE",
            (college_id, name),
        ).fetchone() is not None


def classroom_group_member_exists(college_id, group_id, member_name, database_path=None):
    with connect(database_path) as connection:
        return connection.execute(
            """
            SELECT 1 FROM classroom_group_members
            WHERE college_id = ? AND group_id = ? AND member_name = ?
            """,
            (college_id, group_id, member_name),
        ).fetchone() is not None


def _classroom_group_dict(connection, row, member_name, role):
    members = [
        {"name": member["member_name"], "role": member["member_role"]}
        for member in connection.execute(
            """
            SELECT member_name, member_role FROM classroom_group_members
            WHERE college_id = ? AND group_id = ? ORDER BY joined_at
            """,
            (row["college_id"], row["id"]),
        )
    ]
    is_member = any(member["name"] == member_name for member in members)
    return {
        "id": row["id"],
        "name": row["name"],
        "topic": row["topic"],
        "visibility": row["visibility"],
        "creator": row["creator_name"],
        "creatorRole": row["creator_role"],
        "members": members,
        "inviteCode": row["invite_code"] if row["visibility"] == "private" and role == "student" and is_member else None,
        "messages": [],
        "unread": 0,
    }


def get_classroom_group(college_id, group_id, member_name, role, database_path=None):
    with connect(database_path) as connection:
        row = connection.execute(
            "SELECT * FROM classroom_groups WHERE college_id = ? AND id = ?",
            (college_id, group_id),
        ).fetchone()
        if row is None:
            return None
        is_member = connection.execute(
            """
            SELECT 1 FROM classroom_group_members
            WHERE college_id = ? AND group_id = ? AND member_name = ?
            """,
            (college_id, group_id, member_name),
        ).fetchone() is not None
        if row["visibility"] == "private" and (role != "student" or not is_member):
            return None
        return _classroom_group_dict(connection, row, member_name, role)


def list_classroom_groups(college_id, member_name, role, database_path=None):
    with connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT groups.* FROM classroom_groups AS groups
            WHERE groups.college_id = ? AND (
                groups.visibility = 'public'
                OR (
                    ? = 'student' AND EXISTS (
                        SELECT 1 FROM classroom_group_members AS members
                        WHERE members.college_id = groups.college_id
                            AND members.group_id = groups.id
                            AND members.member_name = ?
                    )
                )
            )
            ORDER BY groups.name COLLATE NOCASE
            """,
            (college_id, role, member_name),
        ).fetchall()
        return [_classroom_group_dict(connection, row, member_name, role) for row in rows]


def join_classroom_group(college_id, invite_code, member_name, member_role, database_path=None):
    with connect(database_path) as connection:
        row = connection.execute(
            """
            SELECT * FROM classroom_groups
            WHERE college_id = ? AND visibility = 'private' AND invite_code = ?
            """,
            (college_id, invite_code),
        ).fetchone()
        if row is None:
            return None
        connection.execute(
            """
            INSERT OR IGNORE INTO classroom_group_members
                (college_id, group_id, member_name, member_role, joined_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                college_id,
                row["id"],
                member_name,
                member_role,
                datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            ),
        )
    return get_classroom_group(college_id, row["id"], member_name, "student", database_path)


def regenerate_classroom_group_code(college_id, group_id, creator_name, database_path=None):
    token = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(12))
    invite_code = f"CS-{token[:4]}-{token[4:8]}-{token[8:12]}"
    with connect(database_path) as connection:
        cursor = connection.execute(
            """
            UPDATE classroom_groups SET invite_code = ?
            WHERE college_id = ? AND id = ? AND creator_name = ? AND visibility = 'private'
            """,
            (invite_code, college_id, group_id, creator_name),
        )
        if cursor.rowcount != 1:
            return None
    return invite_code
