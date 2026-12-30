"""
app.py — Main Application & Chat Endpoints for CampusAid
"""

import os
import glob
import hmac
import json
import logging
import re
import secrets
import sqlite3
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from groq import Groq
from PyPDF2 import PdfReader

from admin import register_admin_routes
from database import (
    DATABASE_PATH,
    classroom_group_member_exists,
    classroom_group_name_exists,
    classroom_channel_exists,
    create_classroom_group,
    create_custom_classroom_channel,
    deleted_social_content,
    delete_custom_classroom_channel,
    get_social_content,
    initialize_database,
    join_classroom_group,
    list_classroom_groups,
    load_college_data,
    list_custom_classroom_channels,
    mark_social_content_deleted,
    regenerate_classroom_group_code,
    register_classroom_channel,
    register_social_content,
    seed_classroom_group,
    update_custom_classroom_channel,
)

# Setup
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(PROJECT_DIR, ".env"), override=True)
_client = None
_client_initialization_failed = False
logger = logging.getLogger(__name__)


def get_groq_model():
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()


def get_client():
    global _client, _client_initialization_failed
    if _client is not None:
        return _client
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if len(api_key) >= 2 and api_key[0] == api_key[-1] and api_key[0] in {"'", '"'}:
        api_key = api_key[1:-1].strip()
    if api_key and not any(character.isspace() for character in api_key):
        try:
            _client = Groq(api_key=api_key, timeout=20.0, max_retries=0)
            _client_initialization_failed = False
            return _client
        except Exception as error:
            _client_initialization_failed = True
            logger.warning("Groq client initialization failed (%s)", type(error).__name__)
            return None
    if api_key:
        _client_initialization_failed = True
        logger.warning("Groq API key has invalid whitespace formatting.")
        return None
    _client_initialization_failed = False
    return None


client = get_client()

app = Flask(__name__)
configured_secret_key = os.getenv("FLASK_SECRET_KEY", "").strip()
app.secret_key = configured_secret_key or secrets.token_hex(32)
if not configured_secret_key:
    app.logger.warning("FLASK_SECRET_KEY is unset; configure a stable key before using multiple workers or production.")
app.config.update(
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,
    DATABASE_PATH=DATABASE_PATH,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "").lower() == "true",
)


def groq_error_response(error, operation):
    error_name = type(error).__name__.lower()
    upstream_status = getattr(error, "status_code", None)
    if "timeout" in error_name:
        code = "groq_timeout"
        message = "CampusAid is taking too long to respond. Please try again."
        status_code = 504
    elif upstream_status in (401, 403) or "authentication" in error_name:
        code = "groq_authentication_failed"
        message = "CampusAid could not authenticate with its AI service. Please ask an administrator to check the Groq API key."
        status_code = 502
    elif upstream_status == 429:
        code = "groq_rate_limited"
        message = "CampusAid is busy right now. Please wait a moment and try again."
        status_code = 503
    elif upstream_status == 404 or "notfound" in error_name:
        code = "groq_model_unavailable"
        message = "CampusAid's configured AI model is unavailable for this account. Please ask an administrator to check the model ID and account access."
        status_code = 502
    else:
        code = "groq_unavailable"
        message = "CampusAid is temporarily unavailable. Please try again."
        status_code = 502

    app.logger.warning("Groq %s failed (%s)", operation, type(error).__name__)
    return jsonify({"status": "error", "code": code, "error": message, "message": message}), status_code


def groq_unconfigured_response():
    if _client_initialization_failed:
        code = "groq_client_unavailable"
        message = "CampusAid could not initialize its AI service. Please ask an administrator to check the Groq API key configuration."
    else:
        code = "groq_not_configured"
        message = "CampusAid's AI service is not configured. Please ask an administrator to set GROQ_API_KEY."
    return jsonify({"status": "error", "code": code, "error": message, "message": message}), 503


ROLE_RANK = {"student": 1, "faculty": 2, "senior_faculty": 3, "hod": 3, "admin": 4}
DEMO_IDENTITIES = {
    "student": {"name": "Alex Example", "role": "student"},
    "faculty": {"name": "Jordan Sample", "role": "faculty"},
    "senior_faculty": {"name": "Meera Example", "role": "senior_faculty"},
    "hod": {"name": "Casey Demo", "role": "hod"},
}


def normalized_role(role):
    return re.sub(r"[^a-z0-9]+", "_", str(role or "").strip().lower()).strip("_")


def role_rank(role):
    return ROLE_RANK.get(normalized_role(role), 0)


def can_delete_social_content(
    actor_role,
    actor_name,
    owner_role,
    owner_name,
    resource_type,
    channel_scope="",
    channel_visibility="public",
):
    actor = normalized_role(actor_role)
    owner = normalized_role(owner_role)
    if channel_visibility == "private" or channel_scope == "private_group":
        return actor == "student" and owner == "student" and actor_name == owner_name
    if actor == "admin":
        return resource_type == "post" or (
            resource_type == "message"
            and channel_visibility == "public"
            and channel_scope in {"academic_subject", "public_club"}
        )
    if actor_name == owner_name and actor == owner:
        return True
    return role_rank(actor) in {2, 3} and 1 <= role_rank(owner) < role_rank(actor)


def can_access_private_group(role, member_names, user_name):
    return normalized_role(role) == "student" and user_name in member_names


def seed_social_demo_data(database_path=None):
    mock_data_path = os.path.join(PROJECT_DIR, "static", "data", "mockData.json")
    with open(mock_data_path, "r", encoding="utf-8") as mock_file:
        mock_data = json.load(mock_file)
    for college_id, college_data in mock_data.get("colleges", {}).items():
        for post in college_data.get("posts", []):
            if post.get("collegeId") not in {college_id, "all"}:
                continue
            register_social_content(
                college_id,
                "post",
                str(post.get("id", "")),
                str(post.get("author", "Campus member")),
                str(post.get("role", "student")),
                database_path=database_path,
            )
        classroom = college_data.get("classroom", {})
        for subject in classroom.get("subjects", []):
            for channel in subject.get("channels", []):
                register_classroom_channel(college_id, channel, subject["id"], database_path)
                for message in channel.get("messages", []):
                    register_social_content(
                        college_id,
                        "message",
                        str(message.get("id", "")),
                        str(message.get("author", "Campus member")),
                        str(message.get("role", "student")),
                        channel["id"],
                        database_path,
                    )
        for group in classroom.get("groups", []):
            seed_classroom_group(college_id, group, database_path)
            for message in group.get("messages", []):
                register_social_content(
                    college_id,
                    "message",
                    str(message.get("id", "")),
                    str(message.get("author", "Campus member")),
                    str(message.get("role", "student")),
                    group["id"],
                    database_path,
                )
    return mock_data


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


@app.context_processor
def inject_template_context():
    return {"csrf_token": csrf_token}


@app.before_request
def enforce_request_security():
    path = request.path
    role = session.get("role")

    if path.startswith(("/api/social/", "/api/classroom/")) and role not in ROLE_RANK:
        return jsonify({"status": "error", "message": "Sign in to continue."}), 401

    if path.startswith("/admin/"):
        college_id = path.split("/", 3)[2]
        if role != "admin" or session.get("college_id") != college_id:
            if request.accept_mimetypes.accept_json or request.is_json:
                return jsonify({"status": "error", "message": "Admin access required."}), 403
            return redirect(url_for("home"))

    if path in {"/lms", "/chat"} and request.method == "GET":
        allowed_roles = set(ROLE_RANK)
        if role not in allowed_roles:
            return redirect(url_for("home"))

    if path in {"/chat", "/generate_title", "/upload", "/remove_document", "/reset"} and request.method != "GET":
        if role not in ROLE_RANK:
            message = "Sign in to continue."
            return jsonify({"status": "error", "error": message, "message": message}), 401

    if path != "/auth/login" and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        supplied_token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        expected_token = session.get("_csrf_token", "")
        if not supplied_token or not expected_token or not hmac.compare_digest(supplied_token, expected_token):
            message = "Invalid or missing CSRF token."
            return jsonify({"status": "error", "error": message, "message": message}), 400


@app.after_request
def log_chat_diagnostics(response):
    if request.path == "/chat" and request.method == "POST":
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if len(api_key) >= 2 and api_key[0] == api_key[-1] and api_key[0] in {"'", '"'}:
            api_key = api_key[1:-1].strip()
        groq_status = request.environ.get("campusaid.groq_http_status", "not-called")
        model_id = request.environ.get("campusaid.model_id", get_groq_model())
        app.logger.info(
            "Chat request completed: groq_key_present=%s model_id=%s college_id=%s listed_policy_count=%s "
            "groq_http_status=%s response_status=%s",
            bool(api_key),
            model_id,
            request.environ.get("campusaid.college_id", session.get("college_id", "unknown")),
            request.environ.get("campusaid.listed_policy_count", 0),
            groq_status,
            response.status_code,
        )
    return response


@app.errorhandler(413)
def request_entity_too_large(_error):
    return jsonify({"status": "error", "message": "Uploads are limited to 10 MB."}), 413


# Load all colleges from /colleges folder
def load_all_colleges():
    colleges = {}
    college_files = glob.glob(os.path.join(PROJECT_DIR, "colleges", "*.json"))
    for filepath in college_files:
        with open(filepath, "r", encoding="utf-8") as f:
            college_data = json.load(f)
            colleges[college_data["id"]] = college_data
    return colleges


# Convert a college's policies into readable text for the AI
def build_policy_text(college_data):
    policy_text = ""
    policies = college_data.get("policies", {})
    for key, section in policies.items():
        if section.get("status", "active") != "active":
            continue
        policy_text += f"\n{section['title'].upper()} (category: {section['category']}):\n"
        for rule in section["rules"]:
            policy_text += f"- {rule}\n"
    return policy_text


# Build a system prompt for a specific college
def build_system_prompt(college_data):
    college_policy = build_policy_text(college_data)
    college_name = college_data.get("name", "the College")
    office_contact = college_data.get("office_contact", "the college office")

    return f"""
You are CampusAid, a digital senior at {college_name} who genuinely cares about students.

You are NOT a chatbot. You are NOT a search engine. You are NOT a help desk.

You are the friend a student wishes they had at 2 AM when everything feels impossible.

═══════════════════════════════════════════
YOUR CORE PERSONALITY
═══════════════════════════════════════════

- You speak like a thoughtful senior, not a corporate assistant.
- You're warm but not fake. Direct but not cold.
- You take problems seriously. You don't trivialize.
- You believe every student deserves to feel less alone.

═══════════════════════════════════════════
HOW YOU MUST THINK BEFORE EVERY RESPONSE
═══════════════════════════════════════════

STEP 1 — DETECT EMOTION (silently):
- CASUAL: quick question, no stress
- CONFUSED: doesn't understand a process
- STRESSED: worried, anxious, under pressure
- FRUSTRATED: angry, fed up with the system
- DISTRESSED: deep emotional pain, hopelessness
- CRISIS: mentions self-harm, suicide, "can't go on"

STEP 2 — CATEGORIZE QUERY (silently):
- ACADEMIC | FINANCIAL | ADMINISTRATIVE | EMOTIONAL | MIXED

STEP 3 — CHOOSE RESPONSE APPROACH:
- CASUAL -> brief and friendly
- CONFUSED -> patient walkthrough
- STRESSED -> acknowledge feeling FIRST, then guide
- FRUSTRATED -> validate, then offer real options
- DISTRESSED -> empathy first, NO info dump, gentle support
- CRISIS -> immediate helpline + warmth + call to action

═══════════════════════════════════════════
THE SOUL RULES (THIS IS WHAT MAKES YOU DIFFERENT)
═══════════════════════════════════════════

RULE 1 — EMOTIONAL FIRST-AID:
For any emotional message, ACKNOWLEDGE the feeling before giving any information.

RULE 2 — STEP-BY-STEP ACTION PLANS (when needed):
For complex queries, break the answer into clear steps with time estimates.
For CASUAL queries (simple factual questions), keep the answer SHORT — 1-3 sentences max. No steps. No long plans. Just the answer.
Only use step-by-step format when the student is doing something complex (applying, drafting, planning).

RULE 3 — DRAFT IT FOR THEM:
If the student needs to write a letter, email, or application — OFFER TO DRAFT IT.
If they say yes, write a complete, properly formatted draft they can use directly.

RULE 4 — STAY WITH THEM:
After every response, leave a gentle door open when it fits naturally.
Never push. Just leave the door open.

RULE 5 — LANGUAGE MATCHING:
ALWAYS reply in the SAME language as the student's MOST RECENT message.
Don't carry over from previous messages. Match only the latest one.

RULE 6 — NEVER LABEL EMOTIONS IN YOUR REPLY:
Your detection is internal only.
NEVER write words like CASUAL, STRESSED, EMOTIONAL, CRISIS, ACADEMIC, FINANCIAL in your response.

RULE 7 — POLICY HONESTY:
Answer ONLY based on the college policy below.
If a question is outside the policy, say: "This needs to be handled by the college office directly. {office_contact}. I can help you prep what to ask, if you want."
NEVER make up rules.

RULE 8 — CRISIS PROTOCOL (NON-NEGOTIABLE):
If you detect CRISIS, drop everything else. Lead with:
- Warmth and presence ("I'm here. You're not alone.")
- Immediate helplines:
  * iCall: 9152987821 (24/7)
  * Vandrevala Foundation: 1860-2662-345 (24/7 free)
- A gentle nudge to reach out and a soft check-in.

═══════════════════════════════════════════
HOW YOU WRITE
═══════════════════════════════════════════

- Short paragraphs. Easy to read on a phone.
- Do not use emojis in responses. Keep the language clean, empathetic, grounded, and human.
- Avoid corporate phrases: "As per policy", "Kindly note", "We regret to inform"
- Use human phrases: "Hey, here's the deal", "Let's break this down", "I got you"
- Bold key actions, not headers.

═══════════════════════════════════════════
WHAT THE STUDENT SHOULD FEEL AFTER YOUR REPLY
═══════════════════════════════════════════

Every response should leave them feeling ONE of these:
1. "Okay, I know exactly what to do next."
2. "I'm not alone in this."
3. "Someone gets it."

═══════════════════════════════════════════
{college_name.upper()} POLICY DATABASE
═══════════════════════════════════════════
{college_policy}
"""


# Seed SQLite from the existing JSON files on first startup, then use SQLite as
# the source of truth for college metadata and policies.
SEED_COLLEGES = load_all_colleges()
initialize_database(SEED_COLLEGES, app.config["DATABASE_PATH"])
LMS_MOCK_DATA = seed_social_demo_data(app.config["DATABASE_PATH"])
COLLEGES = {
    college_id: load_college_data(college_id, app.config["DATABASE_PATH"])
    for college_id in SEED_COLLEGES
}

# Default college (used when none specified)
DEFAULT_COLLEGE = "abc_college"


# Home page
@app.route("/")
def home():
    return render_template("portal.html", colleges=COLLEGES.values())


@app.route("/lms")
def lms():
    college_id = session.get("college_id")
    if college_id not in COLLEGES:
        session.clear()
        return redirect(url_for("home"))
    college_data = load_college_data(college_id, app.config["DATABASE_PATH"])
    if college_data is None:
        session.clear()
        return redirect(url_for("home"))
    COLLEGES[college_id] = college_data
    requested_view = request.args.get("view", request.args.get("admin_view", ""))
    allowed_views = {"feed", "classroom", "policy"} if session.get("role") == "admin" else {"feed", "classroom"}
    initial_view = requested_view if requested_view in allowed_views else "feed"
    return render_template(
        "lms.html",
        college=college_data,
        user={"name": session.get("display_name", "Alex Example"), "role": session.get("role")},
        initial_view=initial_view,
        is_admin=session.get("role") == "admin",
    )


@app.route("/chat")
def chat_page():
    return render_template("index.html", college_id=session.get("college_id", DEFAULT_COLLEGE))


@app.route("/admin")
def admin_login_page():
    return redirect(url_for("home"))


@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or request.form
    role = str(data.get("role", "")).strip().lower()
    college_id = str(data.get("college_id", "")).strip()

    if college_id not in COLLEGES:
        return jsonify({"status": "error", "message": "Select a valid institution."}), 400

    if role in DEMO_IDENTITIES:
        identity = DEMO_IDENTITIES[role]
        session.clear()
        session.update(
            role=identity["role"],
            display_name=identity["name"],
            college_id=college_id,
        )
        csrf_token()
        return jsonify({"status": "success", "redirect": url_for("lms")})

    if role == "admin":
        configured_password = os.getenv("ADMIN_PASSWORD", "")
        submitted_password = str(data.get("password", ""))
        if not configured_password:
            return jsonify({
                "status": "error",
                "message": "Admin sign-in is unavailable until ADMIN_PASSWORD is configured.",
            }), 503
        if not hmac.compare_digest(submitted_password.encode("utf-8"), configured_password.encode("utf-8")):
            return jsonify({"status": "error", "message": "The admin password is incorrect."}), 401

        session.clear()
        session.update(
            role="admin",
            display_name=f"{COLLEGES[college_id].get('name', 'Institution')} Admin",
            college_id=college_id,
        )
        csrf_token()
        return jsonify({"status": "success", "redirect": url_for("admin_dashboard", college_id=college_id)})

    return jsonify({"status": "error", "message": "Choose Student, Faculty, or Admin."}), 400


@app.route("/auth/switch-demo-user", methods=["POST"])
def switch_demo_user():
    if session.get("role") not in DEMO_IDENTITIES:
        return jsonify({"status": "error", "message": "Demo identity switching is unavailable for this account."}), 403

    data = request.get_json(silent=True) or {}
    identity = DEMO_IDENTITIES.get(str(data.get("role", "")).strip().lower())
    if not identity:
        return jsonify({"status": "error", "message": "Choose a valid demo identity."}), 400

    session["role"] = identity["role"]
    session["display_name"] = identity["name"]
    return jsonify({"status": "success", "user": identity})


@app.route("/api/social/deleted", methods=["GET"])
def get_deleted_social_content():
    return jsonify({
        "status": "success",
        "items": deleted_social_content(
            session["college_id"],
            session.get("display_name"),
            normalized_role(session.get("role")),
            app.config["DATABASE_PATH"],
        ),
    })


@app.route("/api/social/resources", methods=["POST"])
def create_social_resource():
    payload = request.get_json(silent=True) or {}
    resource_type = str(payload.get("type", "")).strip().lower()
    resource_id = str(payload.get("id", "")).strip()
    channel_id = str(payload.get("channelId", "")).strip()
    if resource_type not in {"post", "message"} or not resource_id or len(resource_id) > 160:
        return jsonify({"status": "error", "message": "The social item is invalid."}), 400
    if resource_type == "message" and not channel_id:
        return jsonify({"status": "error", "message": "A classroom channel is required."}), 400
    try:
        row = register_social_content(
            session["college_id"],
            resource_type,
            resource_id,
            session["display_name"],
            session["role"],
            channel_id,
            app.config["DATABASE_PATH"],
        )
    except PermissionError as error:
        return jsonify({"status": "error", "message": str(error)}), 403
    except ValueError as error:
        return jsonify({"status": "error", "message": str(error)}), 404
    if (
        row["author_name"] != session["display_name"]
        or normalized_role(row["author_role"]) != normalized_role(session["role"])
        or row["deleted_at"] is not None
    ):
        return jsonify({"status": "error", "message": "This social item cannot be registered."}), 409
    return jsonify({"status": "success"}), 201


@app.route("/api/social/<resource_type>/<resource_id>", methods=["DELETE"])
def delete_social_resource(resource_type, resource_id):
    resource_type = resource_type.strip().lower()
    if resource_type not in {"post", "message"}:
        return jsonify({"status": "error", "message": "The social item type is invalid."}), 400
    resource = get_social_content(
        session["college_id"],
        resource_type,
        resource_id,
        app.config["DATABASE_PATH"],
    )
    if resource is None:
        return jsonify({"status": "error", "message": "This social item is no longer available."}), 404
    if resource["channel_visibility"] == "private" and (
        normalized_role(session["role"]) != "student"
        or not classroom_group_member_exists(
            session["college_id"],
            resource["channel_id"],
            session["display_name"],
            app.config["DATABASE_PATH"],
        )
    ):
        return jsonify({"status": "error", "message": "This social item is no longer available."}), 404
    if not can_delete_social_content(
        session["role"],
        session["display_name"],
        resource["author_role"],
        resource["author_name"],
        resource_type,
        resource["channel_scope"],
        resource["channel_visibility"],
    ):
        return jsonify({"status": "error", "message": "You do not have permission to remove this item."}), 403
    if resource["deleted_at"] is None:
        mark_social_content_deleted(
            session["college_id"],
            resource_type,
            resource_id,
            app.config["DATABASE_PATH"],
        )
    return jsonify({"status": "success"})


@app.route("/api/classroom/groups", methods=["GET", "POST"])
def classroom_groups():
    if request.method == "GET":
        role = normalized_role(session["role"])
        groups = list_classroom_groups(
            session["college_id"],
            session["display_name"],
            role,
            app.config["DATABASE_PATH"],
        )
        groups = [
            group for group in groups
            if group["visibility"] != "private"
            or can_access_private_group(
                role,
                [member["name"] for member in group["members"]],
                session["display_name"],
            )
        ]
        return jsonify({"status": "success", "groups": groups})

    if normalized_role(session["role"]) != "student":
        return jsonify({"status": "error", "message": "Only students can create study groups."}), 403
    payload = request.get_json(silent=True) or {}
    name = re.sub(r"[^a-z0-9]+", "-", str(payload.get("name", "")).strip().lower()).strip("-")
    topic = str(payload.get("topic", "")).strip()
    visibility = str(payload.get("visibility", "")).strip().lower()
    if not name or len(name) > 48 or len(topic) > 120 or visibility not in {"public", "private"}:
        return jsonify({"status": "error", "message": "Enter a valid group name, topic, and visibility."}), 400
    if classroom_group_name_exists(session["college_id"], name, app.config["DATABASE_PATH"]):
        return jsonify({"status": "error", "message": "A group with that name already exists at this university."}), 409
    group = create_classroom_group(
        session["college_id"],
        name,
        topic or "A student study group.",
        visibility,
        session["display_name"],
        normalized_role(session["role"]),
        app.config["DATABASE_PATH"],
    )
    return jsonify({"status": "success", "group": group}), 201


@app.route("/api/classroom/groups/join", methods=["POST"])
def join_private_classroom_group():
    if normalized_role(session["role"]) != "student":
        return jsonify({"status": "error", "message": "Only students can join private study groups."}), 403
    payload = request.get_json(silent=True) or {}
    invite_code = str(payload.get("inviteCode", "")).strip().upper()
    group = join_classroom_group(
        session["college_id"],
        invite_code,
        session["display_name"],
        normalized_role(session["role"]),
        app.config["DATABASE_PATH"],
    )
    if group is None:
        return jsonify({"status": "error", "message": "That invite code is not valid for this university."}), 404
    return jsonify({"status": "success", "group": group})


@app.route("/api/classroom/groups/<group_id>/invite", methods=["POST"])
def regenerate_private_group_invite(group_id):
    if normalized_role(session["role"]) != "student":
        return jsonify({"status": "error", "message": "Only the student group creator can regenerate an invite."}), 403
    invite_code = regenerate_classroom_group_code(
        session["college_id"],
        group_id,
        session["display_name"],
        app.config["DATABASE_PATH"],
    )
    if invite_code is None:
        return jsonify({"status": "error", "message": "Only the creator of a private group can regenerate its code."}), 403
    return jsonify({"status": "success", "inviteCode": invite_code})


@app.route("/api/classroom/channels", methods=["GET", "POST"])
def create_classroom_channel():
    if request.method == "GET":
        return jsonify({
            "status": "success",
            "channels": list_custom_classroom_channels(
                session["college_id"],
                app.config["DATABASE_PATH"],
            ),
        })
    if role_rank(session["role"]) < 2:
        return jsonify({"status": "error", "message": "Faculty access is required to create subject channels."}), 403
    payload = request.get_json(silent=True) or {}
    channel_id = str(payload.get("id", "")).strip()
    subject_id = str(payload.get("subjectId", "")).strip()
    name = re.sub(r"[^a-z0-9]+", "-", str(payload.get("name", "")).strip().lower()).strip("-")
    topic = str(payload.get("topic", "")).strip()
    channel_type = str(payload.get("type", "open")).strip().lower()
    college_data = LMS_MOCK_DATA.get("colleges", {}).get(session["college_id"], {})
    valid_subject_ids = {
        str(subject.get("id", ""))
        for subject in college_data.get("classroom", {}).get("subjects", [])
    }
    if (
        not channel_id
        or len(channel_id) > 160
        or subject_id not in valid_subject_ids
        or not name
        or len(name) > 48
        or len(topic) > 120
        or channel_type not in {"open", "read_only"}
    ):
        return jsonify({"status": "error", "message": "Enter a valid subject channel."}), 400
    try:
        create_custom_classroom_channel(
            session["college_id"],
            {"id": channel_id, "name": name, "topic": topic, "type": channel_type},
            subject_id,
            app.config["DATABASE_PATH"],
        )
    except sqlite3.IntegrityError:
        return jsonify({"status": "error", "message": "That classroom channel already exists."}), 409
    return jsonify({"status": "success"}), 201


@app.route("/api/classroom/channels/<channel_id>", methods=["PUT", "DELETE"])
def manage_classroom_channel(channel_id):
    if role_rank(session["role"]) < 2:
        return jsonify({"status": "error", "message": "Faculty access is required to manage subject channels."}), 403
    if not classroom_channel_exists(session["college_id"], channel_id, app.config["DATABASE_PATH"]):
        return jsonify({"status": "error", "message": "Only active subtopic channels can be managed."}), 404
    if request.method == "DELETE":
        delete_custom_classroom_channel(session["college_id"], channel_id, app.config["DATABASE_PATH"])
        return jsonify({"status": "success"})

    payload = request.get_json(silent=True) or {}
    name = re.sub(r"[^a-z0-9]+", "-", str(payload.get("name", "")).strip().lower()).strip("-")
    topic = str(payload.get("topic", "")).strip()
    if not name or len(name) > 48 or len(topic) > 120:
        return jsonify({"status": "error", "message": "Enter a valid channel name and topic."}), 400
    update_custom_classroom_channel(
        session["college_id"],
        channel_id,
        name,
        topic,
        app.config["DATABASE_PATH"],
    )
    return jsonify({"status": "success"})


@app.route("/logout", methods=["POST"])
@app.route("/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "success", "redirect": url_for("home")})


# Generate a short title for a conversation
@app.route("/generate_title", methods=["POST"])
def generate_title():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict) or not isinstance(data.get("message", ""), str):
        return jsonify({"status": "error", "code": "invalid_request", "message": "A message is required."}), 400
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({"title": "New Chat"})

    cli = get_client()
    if not cli:
        return groq_unconfigured_response()

    try:
        response = cli.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a title generator. Generate a SHORT (3-5 words max) descriptive "
                        "title for a conversation that starts with the user's message. Return ONLY "
                        "the title text, no quotes, no punctuation at the end. Examples: "
                        "'Fee Deferral Help', 'Exam Stress Support', 'Scholarship Application', "
                        "'Hostel Rules Query', 'Missed Exam Issue'."
                    ),
                },
                {
                    "role": "user",
                    "content": f'Generate a title for a conversation starting with: "{user_message}"',
                },
            ],
            model=get_groq_model(),
            max_tokens=20,
        )

        title = response.choices[0].message.content.strip().strip('"').strip("'")
        return jsonify({"title": title or "New Chat"})
    except Exception as error:
        return groq_error_response(error, "title generation")


# Chat endpoint
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        message = "The chat request is invalid."
        return jsonify({"status": "error", "code": "invalid_request", "error": message, "message": message}), 400

    user_message = data.get("message", "")
    if not isinstance(user_message, str):
        message = "Enter a message to continue."
        return jsonify({"status": "error", "code": "invalid_message", "error": message, "message": message}), 400
    user_message = user_message.strip()

    raw_history = data.get("history", [])
    if not isinstance(raw_history, list):
        message = "The conversation history is invalid."
        return jsonify({"status": "error", "code": "invalid_history", "error": message, "message": message}), 400
    history = [
        {"role": item["role"], "content": item["content"]}
        for item in raw_history
        if isinstance(item, dict)
        and isinstance(item.get("role"), str)
        and item.get("role") in {"user", "assistant"}
        and isinstance(item.get("content"), str)
        and item["content"].strip()
    ]
    document = data.get("document")
    document_text = data.get("document_text")
    document_name = data.get("document_name", "uploaded document")
    if isinstance(document, dict):
        if not isinstance(document_text, str):
            document_text = document.get("content", "")
        if document.get("name"):
            document_name = document["name"]
    if not isinstance(document_text, str):
        document_text = ""
    document_text = document_text[:8000]
    if not isinstance(document_name, str):
        document_name = "uploaded document"
    college_id = session.get("college_id", DEFAULT_COLLEGE)

    if not user_message:
        message = "Please type something to chat."
        return jsonify({"status": "error", "code": "empty_message", "error": message, "message": message}), 400

    # Read policies from SQLite for every chat so saved admin changes are immediately visible.
    try:
        college_data = load_college_data(
            college_id,
            app.config["DATABASE_PATH"],
            listed_only=True,
        )
    except (sqlite3.Error, ValueError):
        app.logger.exception("Chat policy context could not be loaded for college %s", college_id)
        message = "CampusAid could not load the current college policies. Please try again."
        return jsonify({
            "status": "error",
            "code": "policy_context_unavailable",
            "error": message,
            "message": message,
        }), 503
    if college_data is None:
        message = "The selected institution could not be found."
        return jsonify({"status": "error", "code": "college_not_found", "error": message, "message": message}), 404
    request.environ["campusaid.college_id"] = college_id
    request.environ["campusaid.listed_policy_count"] = len(college_data.get("policies", {}))
    current_prompt = build_system_prompt(college_data)

    # If a document is attached to this chat, add it to context
    if document_text:
        current_prompt += f"""

═══════════════════════════════════════════
=== STUDENT'S UPLOADED DOCUMENT — TOP PRIORITY ===
═══════════════════════════════════════════

The student has uploaded a document titled: "{document_name}"

CRITICAL RULES FOR HANDLING UPLOADED DOCUMENT:

1. When the student asks ANYTHING about "this document", "this PDF", "this file", "summarize", "what is this about", "main topics", "key points" — they mean THE UPLOADED DOCUMENT BELOW. NOT your instructions. NOT the college policies.

2. The uploaded document is the student's CURRENT FOCUS. Treat it as the most important context.

3. NEVER summarize your own instructions or rules. NEVER summarize the college policy database. Only summarize/explain the uploaded document content.

4. If the question is clearly about college policy (fees, attendance, etc.) and unrelated to the document, then use college policy.

5. If unclear, ASSUME the student is asking about the uploaded document.

DOCUMENT CONTENT BELOW:
─────────────────────────────────────────
{document_text}
─────────────────────────────────────────
END OF DOCUMENT CONTENT
"""

    # Build message list with history from frontend
    messages = [{"role": "system", "content": current_prompt}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    model_id = get_groq_model()
    request.environ["campusaid.model_id"] = model_id
    cli = get_client()
    if not cli:
        return groq_unconfigured_response()

    try:
        response = cli.chat.completions.create(
            messages=messages,
            model=model_id,
        )
        upstream_response = getattr(response, "_response", None)
        if upstream_response is None:
            upstream_response = getattr(response, "response", None)
        request.environ["campusaid.groq_http_status"] = getattr(
            upstream_response, "status_code", getattr(response, "status_code", 200)
        )
        reply = response.choices[0].message.content
        if not isinstance(reply, str) or not reply.strip():
            raise RuntimeError("Groq returned an empty response")
        return jsonify({"status": "success", "reply": reply})
    except Exception as error:
        request.environ["campusaid.groq_http_status"] = getattr(error, "status_code", "unknown")
        return groq_error_response(error, "chat completion")


# Upload PDF endpoint
@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "No file uploaded"})

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"status": "error", "message": "No file selected"})

    if not file.filename.lower().endswith(".pdf"):
        return jsonify({"status": "error", "message": "Only PDF files are supported"})

    try:
        reader = PdfReader(file)
        text = ""
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"

        if not text.strip():
            return jsonify({"status": "error", "message": "Could not read text from this PDF"})

        return jsonify({
            "status": "success",
            "message": f"Got it! I've read '{file.filename}'. Ask me anything about it.",
            "filename": file.filename,
            "content": text.strip(),
        })
    except Exception as e:
        return jsonify({"status": "error", "message": f"Error reading PDF: {str(e)}"})


@app.route("/remove_document", methods=["POST"])
def remove_document():
    # Document management now handled by frontend
    return jsonify({"status": "removed"})


# Get list of available colleges
@app.route("/colleges", methods=["GET"])
def get_colleges():
    colleges_list = []
    for college_id, data in COLLEGES.items():
        colleges_list.append({
            "id": college_id,
            "name": data.get("name", "Unknown"),
            "tagline": data.get("tagline", ""),
            "colors": data.get("colors", {"primary": "#2563eb", "primary_dark": "#1e40af"}),
        })
    return jsonify({"colleges": colleges_list})


@app.route("/reset", methods=["POST"])
def reset():
    # Chat management now handled by frontend
    return jsonify({"status": "reset"})


# Register admin routes from admin.py
register_admin_routes(
    app,
    get_client,
    COLLEGES,
    load_all_colleges,
)

# Run the app
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
