"""
admin.py — Admin Dashboard Routes for CampusAid
"""

import json
import logging
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from docx import Document
from flask import Response, jsonify, redirect, request, session, stream_with_context, url_for
from PyPDF2 import PdfReader
from database import load_college_data as load_database_college_data
from database import save_college_data as save_database_college_data

POLICY_CATEGORIES = ("academic", "financial", "administrative", "emotional")
logger = logging.getLogger(__name__)


def get_groq_model():
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()


def college_data_path(college_id):
    return os.path.join(os.path.dirname(__file__), "colleges", f"{college_id}.json")


def policy_summary(policy):
    if policy is None:
        return None
    rules = policy.get("rules", [])
    return {
        "title": policy.get("title", ""),
        "category": policy.get("category", ""),
        "status": policy.get("status", "active"),
        "rule_count": len(rules) if isinstance(rules, list) else 0,
    }


def college_categories(college_data):
    categories = list(POLICY_CATEGORIES)
    stored_categories = college_data.get("custom_categories", [])
    if not isinstance(stored_categories, list):
        stored_categories = []
    policy_categories = [
        policy.get("category")
        for policy in college_data.get("policies", {}).values()
        if isinstance(policy, dict)
    ]
    for category in stored_categories + policy_categories:
        if not isinstance(category, str):
            continue
        category = category.strip()
        if category and category.casefold() not in {item.casefold() for item in categories}:
            categories.append(category)
    return categories


def write_college_data_atomic(filepath, college_data):
    directory = os.path.dirname(os.path.abspath(filepath))
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            prefix=".college-",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = temporary_file.name
            json.dump(college_data, temporary_file, indent=2, ensure_ascii=False)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, filepath)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


def register_admin_routes(app, client, COLLEGES, load_all_colleges=None):
    """Registers all admin-related routes with the Flask app."""

    def load_college_data(college_id):
        return load_database_college_data(college_id, app.config.get("DATABASE_PATH"))

    def save_college_data(college_id, college_data, audit_entries=()):
        save_database_college_data(
            college_data,
            audit_entries=audit_entries,
            database_path=app.config.get("DATABASE_PATH"),
        )
        persisted_data = load_college_data(college_id)
        if persisted_data is None:
            raise RuntimeError(f"College {college_id} disappeared after saving.")
        COLLEGES[college_id] = persisted_data

    def record_policy_change(college_data, action, policy_key, before, after):
        title = (after or before or {}).get("title", policy_key)
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": action,
            "policy_key": policy_key,
            "policy_title": title,
            "before": policy_summary(before),
            "after": policy_summary(after),
            "summary": f"{action.replace('_', ' ').capitalize()}: {title}",
        }
        change_log = college_data.setdefault("change_log", [])
        if not isinstance(change_log, list):
            change_log = []
            college_data["change_log"] = change_log
        change_log.insert(0, entry)
        del change_log[500:]
        return entry

    def record_category_change(college_data, category):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "action": "category_created",
            "policy_key": f"category:{category}",
            "policy_title": category,
            "summary": f"Category added: {category}",
            "before": None,
            "after": {
                "title": category,
                "category": category,
                "status": "category",
                "rule_count": 0,
            },
        }
        change_log = college_data.setdefault("change_log", [])
        if not isinstance(change_log, list):
            change_log = []
            college_data["change_log"] = change_log
        change_log.insert(0, entry)
        del change_log[500:]
        return entry

    def resolve_policy_fields(payload, college_data, allow_draft=False):
        if not isinstance(payload, dict):
            return None, None

        title = payload.get("title", "")
        title = title.strip() if isinstance(title, str) else ""
        status = payload.get("status", "active")
        allowed_statuses = ("active", "draft") if allow_draft else ("active",)
        if status not in allowed_statuses:
            return None, None

        raw_category = payload.get("category", "")
        category = raw_category.strip() if isinstance(raw_category, str) else ""
        if category == "__other__":
            custom_category = payload.get("custom_category", "")
            category = custom_category.strip() if isinstance(custom_category, str) else ""

        categories = college_categories(college_data)
        existing_by_casefold = {item.casefold(): item for item in categories}
        category = existing_by_casefold.get(category.casefold(), category)
        if not category and allow_draft:
            category = "academic"
        if (
            not category
            or len(category) > 60
            or any(ord(character) < 32 for character in category)
        ):
            return None, None

        raw_rules = payload.get("rules", [])
        if not isinstance(raw_rules, list) or len(raw_rules) > 100:
            return None, None
        rules = []
        for rule in raw_rules:
            if not isinstance(rule, str) or len(rule.strip()) > 2000:
                return None, None
            if rule.strip():
                rules.append(rule.strip())

        if status == "draft":
            title = title or "Untitled draft"
        elif not title or len(title) > 200 or not rules:
            return None, None

        if len(title) > 200:
            return None, None

        return {
            "title": title,
            "category": category,
            "rules": rules,
            "status": status,
        }, category not in categories

    def register_custom_category(college_data, category):
        if category.casefold() in {item.casefold() for item in POLICY_CATEGORIES}:
            return None
        categories = college_data.setdefault("custom_categories", [])
        if not isinstance(categories, list):
            categories = []
            college_data["custom_categories"] = categories
        if category.casefold() in {item.casefold() for item in categories if isinstance(item, str)}:
            return None
        categories.append(category)
        return record_category_change(college_data, category)

    def new_policy_key(title, policies):
        base_key = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:80] or "policy"
        key = base_key
        suffix = 2
        while key in policies:
            key = f"{base_key}_{suffix}"
            suffix += 1
        return key

    def valid_policy(policy):
        return (
            isinstance(policy, dict)
            and isinstance(policy.get("title"), str)
            and bool(policy["title"].strip())
            and len(policy["title"].strip()) <= 200
            and isinstance(policy.get("category"), str)
            and policy["category"] in {"academic", "financial", "administrative", "emotional"}
            and isinstance(policy.get("rules"), list)
            and 1 <= len(policy["rules"]) <= 100
            and all(isinstance(rule, str) and rule.strip() and len(rule.strip()) <= 2000 for rule in policy["rules"])
        )

    # ─────────────────────────────────────────
    # ADMIN DASHBOARD HOME
    # ─────────────────────────────────────────

    @app.route("/admin/<college_id>")
    def admin_dashboard(college_id):
        if college_id not in COLLEGES:
            return "College not found", 404
        college_data = load_college_data(college_id)
        if college_data is None:
            return "College not found", 404
        COLLEGES[college_id] = college_data
        return redirect(url_for("lms", view="policy"))

    # ─────────────────────────────────────────
    # EXTRACT TEXT FROM PDF/DOCX/TXT
    # ─────────────────────────────────────────

    def extract_text_from_file(file):
        filename = file.filename.lower()

        if filename.endswith(".pdf"):
            reader = PdfReader(file)
            text = ""
            for page in reader.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
            return text.strip()

        elif filename.endswith(".docx"):
            doc = Document(file)
            text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
            return text.strip()

        elif filename.endswith(".txt"):
            return file.read().decode("utf-8").strip()

        else:
            return None

    # ─────────────────────────────────────────
    # EXTRACT POLICIES FROM A SINGLE CHUNK
    # ─────────────────────────────────────────

    def extract_chunk(chunk_text, chunk_num, total_chunks):
        extraction_prompt = f"""You are a policy extraction AI for college handbooks.

This is chunk {chunk_num} of {total_chunks} from a college document.

Your job: Extract every policy/rule from the text below into structured JSON.

CATEGORIES (use these EXACT names):
- academic (exams, attendance, grading, integrity, plagiarism)
- financial (fees, scholarships, deferrals, refunds)
- administrative (hostel, grievances, contacts, procedures)
- emotional (mental health, counseling, support services)

OUTPUT FORMAT (return ONLY valid JSON):
{{
  "extracted_policies": [
    {{
      "title": "Short policy title",
      "category": "academic",
      "rules": [
        "Clear rule statement.",
        "Another rule."
      ]
    }}
  ]
}}

RULES:
1. Extract EVERY policy in this chunk.
2. Each rule must be a complete sentence.
3. Use ONLY the 4 categories above.
4. Default to "administrative" if unsure.
5. Return ONLY JSON. No markdown. No explanation.
6. If no policies found, return: {{"extracted_policies": []}}
"""

        ai_response = ""
        try:
            groq_client = client() if callable(client) else client
            if not groq_client:
                raise ValueError("Groq client is not configured. Please set GROQ_API_KEY in .env.")

            response = groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": extraction_prompt},
                    {"role": "user", "content": f"Extract policies from this text:\n\n{chunk_text}"},
                ],
                model=get_groq_model(),
                max_tokens=2000,
                temperature=0.1,
            )

            ai_response = response.choices[0].message.content.strip()

            if "```" in ai_response:
                parts = ai_response.split("```")
                if len(parts) >= 2:
                    ai_response = parts[1]
                    if ai_response.startswith("json"):
                        ai_response = ai_response[4:]
            ai_response = ai_response.strip()

            start = ai_response.find("{")
            end = ai_response.rfind("}")
            if start != -1 and end != -1:
                ai_response = ai_response[start:end + 1]

            extracted = json.loads(ai_response)
            return extracted.get("extracted_policies", [])

        except Exception as error:
            logger.warning("Policy extraction failed for chunk %s (%s)", chunk_num, type(error).__name__)
            return None

    # ─────────────────────────────────────────
    # STREAMING UPLOAD ENDPOINT
    # ─────────────────────────────────────────

    @app.route("/admin/<college_id>/upload_document", methods=["POST"])
    def admin_upload_document(college_id):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        if "file" not in request.files:
            return jsonify({"status": "error", "message": "No file uploaded"}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"status": "error", "message": "No file selected"}), 400

        allowed = file.filename.lower().endswith((".pdf", ".docx", ".txt"))
        if not allowed:
            return jsonify({"status": "error", "message": "Only PDF, DOCX, or TXT files supported"}), 400

        try:
            text = extract_text_from_file(file)
            if not text:
                return jsonify({"status": "error", "message": "Could not extract text from file"}), 400
        except Exception as error:
            logger.warning("Uploaded document extraction failed (%s)", type(error).__name__)
            return jsonify({
                "status": "error",
                "code": "document_extraction_failed",
                "message": "Could not read the uploaded document. Check that the file is valid and try again.",
            }), 400

        groq_client = client() if callable(client) else client
        if not groq_client:
            return jsonify({
                "status": "error",
                "code": "groq_not_configured",
                "message": "Policy extraction is unavailable because GROQ_API_KEY is missing or invalid. Please ask an administrator to check the configuration.",
            }), 503

        filename = file.filename

        def generate():
            yield f"data: {json.dumps({'type': 'start', 'message': 'Reading document...', 'length': len(text)})}\n\n"

            CHUNK_SIZE = 3000
            chunks = []

            if "\n\n" in text:
                paragraphs = text.split("\n\n")
            else:
                paragraphs = text.split("\n")

            current_chunk = ""
            for para in paragraphs:
                if len(current_chunk) + len(para) < CHUNK_SIZE:
                    current_chunk += para + "\n"
                else:
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                    current_chunk = para + "\n"
            if current_chunk:
                chunks.append(current_chunk.strip())

            final_chunks = []
            for chunk in chunks:
                if len(chunk) <= CHUNK_SIZE:
                    final_chunks.append(chunk)
                else:
                    for i in range(0, len(chunk), CHUNK_SIZE):
                        final_chunks.append(chunk[i:i + CHUNK_SIZE])
            chunks = final_chunks

            total_chunks = len(chunks)
            yield f"data: {json.dumps({'type': 'chunking', 'total_chunks': total_chunks})}\n\n"

            all_policies = []
            failed_chunks = []
            chunk_errors = []

            for i, chunk in enumerate(chunks):
                current_num = i + 1

                yield f"data: {json.dumps({'type': 'processing', 'current': current_num, 'total': total_chunks, 'policies_so_far': len(all_policies)})}\n\n"

                chunk_policies = extract_chunk(chunk, current_num, total_chunks)
                if chunk_policies is None:
                    failed_chunks.append(current_num)
                    chunk_errors.append({
                        "chunk": current_num,
                        "code": "policy_extraction_failed",
                        "message": "The AI service could not process this document section.",
                    })
                elif chunk_policies:
                    all_policies.extend(chunk_policies)

                yield f"data: {json.dumps({'type': 'chunk_done', 'current': current_num, 'total': total_chunks, 'policies_so_far': len(all_policies), 'found_in_chunk': len(chunk_policies or [])})}\n\n"

                if i < total_chunks - 1:
                    yield f"data: {json.dumps({'type': 'waiting', 'current': current_num, 'total': total_chunks, 'policies_so_far': len(all_policies)})}\n\n"
                    time.sleep(12)

            result_status = "error" if failed_chunks and not all_policies else ("partial" if failed_chunks else "success")
            yield f"data: {json.dumps({'type': 'complete', 'status': result_status, 'failed_chunks': failed_chunks, 'errors': chunk_errors, 'filename': filename, 'policy_count': len(all_policies), 'extracted_policies': all_policies})}\n\n"

        return Response(stream_with_context(generate()), mimetype="text/event-stream")

    # ─────────────────────────────────────────
    # SAVE APPROVED POLICIES
    # ─────────────────────────────────────────

    @app.route("/admin/<college_id>/save_policies", methods=["POST"])
    def admin_save_policies(college_id):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        data = request.json or {}
        new_policies = data.get("policies", [])

        if not new_policies:
            return jsonify({"status": "error", "message": "No policies to save"}), 400

        try:
            college_data = load_college_data(college_id)
            if college_data is None:
                return jsonify({"status": "error", "message": "College not found"}), 404

            existing_policies = college_data.get("policies", {})

            # Build a set of existing titles (lowercased for comparison)
            existing_titles = {p["title"].lower().strip() for p in existing_policies.values()}

            added_count = 0
            skipped_count = 0
            added_titles = []
            skipped_titles = []
            audit_entries = []

            for policy in new_policies:
                if not valid_policy(policy):
                    return jsonify({"status": "error", "message": "A policy has an invalid format."}), 400
                policy_title_lower = policy["title"].lower().strip()

                # Check if this policy title already exists
                if policy_title_lower in existing_titles:
                    skipped_count += 1
                    skipped_titles.append(policy["title"])
                    continue

                # New policy — add it
                base_key = policy["title"].lower().replace(" ", "_").replace("/", "_")
                key = base_key
                counter = 1

                while key in existing_policies:
                    key = f"{base_key}_{counter}"
                    counter += 1

                existing_policies[key] = {
                    "title": policy["title"].strip(),
                    "category": policy["category"],
                    "rules": [rule.strip() for rule in policy["rules"]],
                    "status": "active",
                }
                existing_titles.add(policy_title_lower)
                added_count += 1
                added_titles.append(policy["title"])
                audit_entries.append(record_policy_change(college_data, "created", key, None, existing_policies[key]))

            college_data["policies"] = existing_policies

            # Persist only when at least one new policy was accepted.
            if added_count > 0:
                save_college_data(college_id, college_data, audit_entries)

            # Build a clear message based on what happened
            if added_count == 0 and skipped_count > 0:
                message = f"All {skipped_count} policies already exist in {college_data['name']}. Nothing new to add."
                status = "info"
            elif added_count > 0 and skipped_count == 0:
                message = f"Added {added_count} new policies to {college_data['name']}."
                status = "success"
            else:
                message = f"Added {added_count} new policies, skipped {skipped_count} duplicates."
                status = "success"

            return jsonify({
                "status": status,
                "message": message,
                "added_count": added_count,
                "skipped_count": skipped_count,
                "added_titles": added_titles,
                "skipped_titles": skipped_titles,
                "total_policies": len(existing_policies),
            })

        except Exception:
            logger.exception("Policy save failed for college %s", college_id)
            return jsonify({"status": "error", "code": "policy_save_failed", "message": "Could not save the policies. Please try again."}), 500

    # ─────────────────────────────────────────
    # GET ALL POLICIES
    # ─────────────────────────────────────────

    @app.route("/admin/<college_id>/get_policies", methods=["GET"])
    def admin_get_policies(college_id):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        college_data = load_college_data(college_id)
        if college_data is None:
            return jsonify({"status": "error", "message": "College not found"}), 404
        return jsonify({
            "status": "success",
            "college_name": college_data.get("name"),
            "policies": college_data.get("policies", {}),
            "change_log": college_data.get("change_log", []),
            "categories": college_categories(college_data),
        })

    @app.route("/admin/<college_id>/add_policy", methods=["POST"])
    def admin_add_policy(college_id):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        payload = request.get_json(silent=True) or {}
        try:
            college_data = load_college_data(college_id)
            if college_data is None:
                return jsonify({"status": "error", "message": "College not found"}), 404
            policy, is_new_category = resolve_policy_fields(payload, college_data, allow_draft=True)
            if policy is None:
                return jsonify({"status": "error", "message": "Enter a valid title, category, and policy rules."}), 400

            policies = college_data.setdefault("policies", {})
            audit_entries = []
            if is_new_category:
                category_entry = register_custom_category(college_data, policy["category"])
                if category_entry:
                    audit_entries.append(category_entry)

            policy_key = new_policy_key(policy["title"], policies)
            policies[policy_key] = policy
            audit_entries.append(record_policy_change(college_data, "created", policy_key, None, policy))
            save_college_data(college_id, college_data, audit_entries)
            return jsonify({
                "status": "success",
                "message": "Draft saved." if policy["status"] == "draft" else f"Added '{policy['title']}'.",
                "policy_key": policy_key,
                "policy": policy,
                "policies": policies,
                "categories": college_categories(college_data),
                "change_log": college_data.get("change_log", []),
            })
        except Exception:
            logger.exception("Policy creation failed for college %s", college_id)
            return jsonify({"status": "error", "code": "policy_save_failed", "message": "Could not save the policy. Please try again."}), 500

    @app.route("/admin/<college_id>/edit_policy/<policy_key>", methods=["PUT", "POST"])
    def admin_edit_policy(college_id, policy_key):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        payload = request.get_json(silent=True) or {}

        try:
            college_data = load_college_data(college_id)
            if college_data is None:
                return jsonify({"status": "error", "message": "College not found"}), 404
            policies = college_data.get("policies", {})
            if policy_key not in policies:
                return jsonify({"status": "error", "message": "Policy not found"}), 404

            fields, is_new_category = resolve_policy_fields(payload, college_data)
            if fields is None:
                return jsonify({"status": "error", "message": "Enter a title, valid category, and 1 to 100 non-empty rules."}), 400
            before = dict(policies[policy_key])
            audit_entries = []
            if is_new_category:
                category_entry = register_custom_category(college_data, fields["category"])
                if category_entry:
                    audit_entries.append(category_entry)
            edited = dict(fields)
            current_status = before.get("status", "active")
            publish_draft = current_status == "draft" and payload.get("status") == "active"
            edited["status"] = "active" if publish_draft else current_status
            policies[policy_key] = edited
            audit_entries.append(record_policy_change(
                college_data,
                "draft_published" if publish_draft else "edited",
                policy_key,
                before,
                edited,
            ))
            save_college_data(college_id, college_data, audit_entries)
            return jsonify({
                "status": "success",
                "message": f"Updated '{edited['title']}'.",
                "policy": edited,
                "categories": college_categories(college_data),
                "change_log": college_data["change_log"],
            })
        except Exception:
            logger.exception("Policy update failed for college %s", college_id)
            return jsonify({"status": "error", "code": "policy_save_failed", "message": "Could not update the policy. Please try again."}), 500

    @app.route("/admin/<college_id>/policy/<policy_key>/visibility", methods=["PUT"])
    def admin_set_policy_visibility(college_id, policy_key):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        requested_status = (request.get_json(silent=True) or {}).get("status")
        if requested_status not in ("active", "unlisted"):
            return jsonify({"status": "error", "message": "Choose active or unlisted visibility."}), 400

        try:
            college_data = load_college_data(college_id)
            if college_data is None:
                return jsonify({"status": "error", "message": "College not found"}), 404
            policies = college_data.get("policies", {})
            if policy_key not in policies:
                return jsonify({"status": "error", "message": "Policy not found"}), 404

            policy = policies[policy_key]
            current_status = policy.get("status", "active")
            if current_status != requested_status:
                before = dict(policy)
                policy["status"] = requested_status
                if current_status == "draft" and requested_status == "active":
                    action = "draft_published"
                else:
                    action = "unlisted" if requested_status == "unlisted" else "relisted"
                entry = record_policy_change(college_data, action, policy_key, before, policy)
                save_college_data(college_id, college_data, [entry])

            return jsonify({
                "status": "success",
                "policy": policy,
                "change_log": college_data.get("change_log", []),
            })
        except Exception:
            logger.exception("Policy visibility update failed for college %s", college_id)
            return jsonify({"status": "error", "code": "policy_save_failed", "message": "Could not update policy visibility. Please try again."}), 500

    # ─────────────────────────────────────────
    # DELETE A POLICY
    # ─────────────────────────────────────────

    @app.route("/admin/<college_id>/delete_policy/<policy_key>", methods=["DELETE"])
    def admin_delete_policy(college_id, policy_key):
        if college_id not in COLLEGES:
            return jsonify({"status": "error", "message": "College not found"}), 404

        try:
            college_data = load_college_data(college_id)
            if college_data is None:
                return jsonify({"status": "error", "message": "College not found"}), 404

            policies = college_data.get("policies", {})

            if policy_key not in policies:
                return jsonify({"status": "error", "message": "Policy not found"}), 404

            deleted_policy = dict(policies[policy_key])
            deleted_title = deleted_policy["title"]
            del policies[policy_key]
            college_data["policies"] = policies
            entry = record_policy_change(college_data, "deleted", policy_key, deleted_policy, None)
            save_college_data(college_id, college_data, [entry])

            return jsonify({
                "status": "success",
                "message": f"Deleted '{deleted_title}'",
                "total_policies": len(policies),
                "change_log": college_data.get("change_log", []),
            })

        except Exception:
            logger.exception("Policy deletion failed for college %s", college_id)
            return jsonify({"status": "error", "code": "policy_save_failed", "message": "Could not delete the policy. Please try again."}), 500

    return app
