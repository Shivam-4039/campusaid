import copy
import io
import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app as campus_app
import database as campus_database
from admin import write_college_data_atomic


class CampusAidAuthTests(unittest.TestCase):
    def setUp(self):
        campus_app.app.config.update(TESTING=True)
        self.original_colleges = copy.deepcopy(campus_app.COLLEGES)
        self.original_database_path = campus_app.app.config["DATABASE_PATH"]
        self.temp_directory = tempfile.TemporaryDirectory()
        campus_app.app.config["DATABASE_PATH"] = os.path.join(self.temp_directory.name, "campusaid-test.db")
        campus_database.initialize_database(self.original_colleges, campus_app.app.config["DATABASE_PATH"])
        self.client = campus_app.app.test_client()
        self.csrf = "test-csrf-token"

    def tearDown(self):
        campus_app.COLLEGES.clear()
        campus_app.COLLEGES.update(self.original_colleges)
        campus_app.app.config["DATABASE_PATH"] = self.original_database_path
        self.temp_directory.cleanup()

    def build_saved_prompt(self, college_id):
        college_data = campus_database.load_college_data(
            college_id,
            campus_app.app.config["DATABASE_PATH"],
        )
        return campus_app.build_system_prompt(college_data)

    def set_session(self, **values):
        with self.client.session_transaction() as browser_session:
            browser_session.clear()
            browser_session["_csrf_token"] = self.csrf
            browser_session.update(values)

    def test_home_uses_minimal_shared_login_template(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertEqual(html.count('class="portal-card"'), 1)
        self.assertIn("CampusAid", html)
        self.assertIn("Sign in to continue", html)
        self.assertIn("Continue to CampusAid", html)
        self.assertIn("/static/design-system.css", html)
        self.assertIn("/static/lms.css", html)
        for removed_copy in (
            "One connected campus",
            "Your university,",
            "in one place.",
            "Connect with your campus community",
            "Institution-specific support and community",
            "Secure portal",
            "Choose your campus and role",
            "Demo access is provided",
            "CampusAid support is available",
            "University community workspace",
        ):
            self.assertNotIn(removed_copy, html)

    def login(self, role, college_id="abc_college", password=""):
        self.set_session()
        return self.client.post(
            "/auth/login",
            json={"role": role, "college_id": college_id, "password": password},
            headers={"X-CSRF-Token": self.csrf},
        )

    def test_login_does_not_require_a_pre_existing_csrf_session(self):
        response = self.client.post(
            "/auth/login",
            json={"role": "student", "college_id": "abc_college", "password": ""},
        )
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as browser_session:
            self.assertTrue(browser_session["_csrf_token"])

    def test_state_changing_requests_require_csrf(self):
        self.set_session(role="student", college_id="abc_college")
        response = self.client.post("/reset")
        self.assertEqual(response.status_code, 400)

    def test_chat_endpoints_require_csrf_and_keep_the_signed_in_session(self):
        self.set_session(role="student", college_id="abc_college")
        self.assertEqual(self.client.post("/chat", json={"message": "Hello"}).status_code, 400)
        self.assertEqual(self.client.post("/generate_title", json={"message": "Hello"}).status_code, 400)
        self.assertEqual(self.client.post("/upload").status_code, 400)
        self.assertEqual(self.client.post("/reset").status_code, 400)

    def test_student_cannot_access_admin_routes(self):
        response = self.login("student")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["redirect"], "/lms")
        lms_response = self.client.get("/lms")
        self.assertEqual(lms_response.status_code, 200)
        self.assertIn(b"Campus Feed", lms_response.data)
        self.assertEqual(self.client.get("/admin/abc_college/get_policies", headers={"Accept": "application/json"}).status_code, 403)
        self.assertEqual(self.client.post(
            "/admin/abc_college/save_policies",
            json={"policies": []},
            headers={"X-CSRF-Token": self.csrf, "Accept": "application/json"},
        ).status_code, 403)
        self.assertEqual(self.client.put(
            "/admin/abc_college/edit_policy/attendance",
            json={"title": "Changed", "category": "academic", "rules": ["A rule."]},
            headers={"X-CSRF-Token": self.csrf, "Accept": "application/json"},
        ).status_code, 403)
        self.assertEqual(self.client.put(
            "/admin/abc_college/policy/attendance/visibility",
            json={"status": "unlisted"},
            headers={"X-CSRF-Token": self.csrf, "Accept": "application/json"},
        ).status_code, 403)
        self.assertEqual(self.client.post(
            "/admin/abc_college/add_policy",
            json={"title": "Blocked", "category": "academic", "rules": ["Blocked."]},
            headers={"X-CSRF-Token": self.csrf, "Accept": "application/json"},
        ).status_code, 403)

    def test_admin_requires_configured_password_and_is_college_scoped(self):
        with patch.dict(os.environ, {"ADMIN_PASSWORD": "test-admin-pass"}):
            response = self.login("admin", password="test-admin-pass")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["redirect"], "/admin/abc_college")
            self.assertEqual(self.client.get("/lms").status_code, 200)
            dashboard = self.client.get("/admin/abc_college", follow_redirects=True)
            self.assertEqual(dashboard.status_code, 200)
            self.assertIn(b"Policy Manager", dashboard.data)
            self.assertIn(b'CAMPUSAID_INITIAL_VIEW = "policy"', dashboard.data)
            self.assertEqual(self.client.get("/admin/abc_college/get_policies").status_code, 200)
            self.assertEqual(
                self.client.get("/admin/xyz_institute/get_policies", headers={"Accept": "application/json"}).status_code,
                403,
            )

    def test_admin_can_open_feed_and_classroom_previews_without_losing_session(self):
        self.set_session(role="admin", college_id="abc_college")
        for view in ("feed", "classroom"):
            response = self.client.get(f"/lms?admin_view={view}")
            self.assertEqual(response.status_code, 200)
            self.assertIn(f'CAMPUSAID_INITIAL_VIEW = "{view}"'.encode(), response.data)
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session["role"], "admin")
            self.assertEqual(browser_session["college_id"], "abc_college")

    def test_admin_moderation_uses_one_shell_and_shared_theme(self):
        self.set_session(role="admin", display_name="ABC College Admin", college_id="abc_college")
        response = self.client.get("/admin/abc_college", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertEqual(html.count('<aside class="sidebar"'), 1)
        self.assertNotIn("<iframe", html.lower())
        self.assertNotIn('class="admin-sidebar"', html)
        self.assertIn('data-view="policy"', html)
        self.assertEqual(html.count('id="stories-tray"'), 1)
        self.assertNotIn("CAMPUSAID_ADMIN_EMBEDDED", html)

    def test_admin_without_password_configuration_cannot_sign_in(self):
        with patch.dict(os.environ, {"ADMIN_PASSWORD": ""}):
            response = self.login("admin", password="anything")
        self.assertEqual(response.status_code, 503)

    def test_faculty_demo_login_supports_hierarchy_levels(self):
        for role in ("faculty", "senior_faculty", "hod"):
            with self.subTest(role=role):
                response = self.login(role)
                self.assertEqual(response.status_code, 200)
                with self.client.session_transaction() as browser_session:
                    self.assertEqual(browser_session["role"], role)

    def test_admin_policy_lifecycle_updates_prompt_and_audit_log(self):
        with patch.dict(os.environ, {"ADMIN_PASSWORD": "test-admin-pass"}):
            login_response = self.login("admin", password="test-admin-pass")
            self.assertEqual(login_response.status_code, 200)
            with self.client.session_transaction() as browser_session:
                csrf = browser_session["_csrf_token"]
            edit_response = self.client.put(
                "/admin/abc_college/edit_policy/attendance",
                json={
                    "title": "Updated Attendance Policy",
                    "category": "academic",
                    "rules": ["Students need at least 75% attendance."],
                },
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(edit_response.status_code, 200)
            self.assertEqual(edit_response.get_json()["policy"]["title"], "Updated Attendance Policy")

            visibility_url = "/admin/abc_college/policy/attendance/visibility"
            unlist_response = self.client.put(
                visibility_url,
                json={"status": "unlisted"},
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(unlist_response.status_code, 200)
            self.assertNotIn("UPDATED ATTENDANCE POLICY", self.build_saved_prompt("abc_college"))

            relist_response = self.client.put(
                visibility_url,
                json={"status": "active"},
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(relist_response.status_code, 200)
            self.assertIn("UPDATED ATTENDANCE POLICY", self.build_saved_prompt("abc_college"))
            with campus_database.connect(campus_app.app.config["DATABASE_PATH"]) as connection:
                stored_status = connection.execute(
                    "SELECT status FROM policies WHERE college_id = ? AND policy_key = ?",
                    ("abc_college", "attendance"),
                ).fetchone()["status"]
            self.assertEqual(stored_status, "listed")

            delete_response = self.client.delete(
                "/admin/abc_college/delete_policy/attendance",
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(delete_response.status_code, 200)
            self.assertEqual(
                [entry["action"] for entry in delete_response.get_json()["change_log"][:4]],
                ["deleted", "relisted", "unlisted", "edited"],
            )

    def test_unlisted_policies_are_excluded_from_prompt(self):
        college_data = copy.deepcopy(campus_app.COLLEGES["abc_college"])
        college_data["policies"]["attendance"]["status"] = "unlisted"
        policy_text = campus_app.build_policy_text(college_data)
        self.assertNotIn("ATTENDANCE POLICY", policy_text)
        self.assertIn("FEE POLICY", policy_text)

    def test_database_seeds_json_policies_with_listed_status(self):
        college_data = {
            "id": "seeded_college",
            "name": "Seeded University",
            "office_contact": "student services",
            "policies": {
                "attendance": {
                    "title": "Attendance Policy",
                    "category": "academic",
                    "rules": ["Attend scheduled classes."],
                    "status": "active",
                }
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            database_path = os.path.join(directory, "seeded.db")
            campus_database.initialize_database({"seeded_college": college_data}, database_path)
            with campus_database.connect(database_path) as connection:
                row = connection.execute(
                    "SELECT status, rules_json FROM policies WHERE college_id = ?",
                    ("seeded_college",),
                ).fetchone()
            self.assertEqual(row["status"], "listed")
            self.assertEqual(json.loads(row["rules_json"]), ["Attend scheduled classes."])
            loaded = campus_database.load_college_data("seeded_college", database_path)
            self.assertEqual(loaded["policies"]["attendance"]["status"], "active")
            self.assertEqual(loaded["name"], "Seeded University")
            changed_seed = copy.deepcopy(college_data)
            changed_seed["policies"]["attendance"]["rules"] = ["Do not overwrite database data."]
            campus_database.initialize_database({"seeded_college": changed_seed}, database_path)
            reloaded = campus_database.load_college_data("seeded_college", database_path)
            self.assertEqual(
                reloaded["policies"]["attendance"]["rules"],
                ["Attend scheduled classes."],
            )

    def test_missing_groq_key_does_not_initialize_client(self):
        with patch.object(campus_app, "_client", None):
            with patch.object(campus_app, "_client_initialization_failed", False):
                with patch.dict(os.environ, {"GROQ_API_KEY": ""}):
                    self.assertIsNone(campus_app.get_client())
                    self.assertFalse(campus_app._client_initialization_failed)

    def test_groq_key_with_embedded_whitespace_is_rejected(self):
        with patch.object(campus_app, "_client", None):
            with patch.object(campus_app, "_client_initialization_failed", False):
                with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test invalid"}):
                    self.assertIsNone(campus_app.get_client())
                    self.assertTrue(campus_app._client_initialization_failed)

    def test_groq_key_outer_quotes_and_whitespace_are_trimmed(self):
        fake_client = object()
        with patch.object(campus_app, "_client", None):
            with patch.object(campus_app, "_client_initialization_failed", False):
                with patch.dict(os.environ, {"GROQ_API_KEY": '  "gsk_test_key"  '}):
                    with patch.object(campus_app, "Groq", return_value=fake_client) as groq_factory:
                        self.assertIs(campus_app.get_client(), fake_client)
        groq_factory.assert_called_once_with(
            api_key="gsk_test_key",
            timeout=20.0,
            max_retries=0,
        )

    def test_add_custom_category_draft_and_publish_policy(self):
        with patch.dict(os.environ, {"ADMIN_PASSWORD": "test-admin-pass"}):
            self.assertEqual(self.login("admin", password="test-admin-pass").status_code, 200)
            with self.client.session_transaction() as browser_session:
                csrf = browser_session["_csrf_token"]
            headers = {"X-CSRF-Token": csrf}
            missing_csrf = self.client.post(
                "/admin/abc_college/add_policy",
                json={"title": "Blocked", "category": "academic", "rules": ["Blocked."]},
            )
            self.assertEqual(missing_csrf.status_code, 400)

            create_response = self.client.post(
                "/admin/abc_college/add_policy",
                json={
                    "title": "Peer Support",
                    "category": "__other__",
                    "custom_category": "Student Support",
                    "rules": ["Peer advisors are available to students."],
                    "status": "active",
                },
                headers=headers,
            )
            self.assertEqual(create_response.status_code, 200)
            created = create_response.get_json()
            self.assertEqual(created["policy"]["category"], "Student Support")
            self.assertIn("Student Support", created["categories"])
            self.assertIn("PEER SUPPORT", self.build_saved_prompt("abc_college"))

            draft_response = self.client.post(
                "/admin/abc_college/add_policy",
                json={
                    "title": "",
                    "category": "Student Support",
                    "rules": [],
                    "status": "draft",
                },
                headers=headers,
            )
            self.assertEqual(draft_response.status_code, 200)
            draft = draft_response.get_json()
            self.assertEqual(draft["policy"]["status"], "draft")
            self.assertEqual(draft["policy"]["title"], "Untitled draft")
            self.assertNotIn("UNTITLED DRAFT", self.build_saved_prompt("abc_college"))

            publish_response = self.client.put(
                f"/admin/abc_college/edit_policy/{draft['policy_key']}",
                json={
                    "title": "Published Support Policy",
                    "category": "Student Support",
                    "rules": ["Students may contact peer advisors."],
                    "status": "active",
                },
                headers=headers,
            )
            self.assertEqual(publish_response.status_code, 200)
            self.assertEqual(publish_response.get_json()["policy"]["status"], "active")
            self.assertEqual(publish_response.get_json()["change_log"][0]["action"], "draft_published")

            persisted = campus_database.load_college_data(
                "abc_college", campus_app.app.config["DATABASE_PATH"]
            )
            self.assertIn("Student Support", persisted["custom_categories"])
            actions = [entry["action"] for entry in persisted["change_log"]]
            self.assertIn("category_created", actions)
            self.assertIn("draft_published", actions)

    def test_logout_alias_clears_session(self):
        self.set_session(role="student", college_id="abc_college")
        response = self.client.post("/logout", headers={"X-CSRF-Token": self.csrf})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["redirect"], "/")
        with self.client.session_transaction() as browser_session:
            self.assertNotIn("role", browser_session)

    def test_chat_uses_the_signed_in_college(self):
        self.set_session(role="student", college_id="xyz_institute")
        captured = {}

        def create_completion(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="Policy answer"))]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create_completion))
        )
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(campus_app, "get_client", return_value=fake_client):
                response = self.client.post(
                    "/chat",
                    json={
                        "message": "What is the attendance rule?",
                        "history": [
                            {"role": "system", "content": "Untrusted prompt"},
                            {"role": "user", "content": "Previous question"},
                        ],
                        "college_id": "abc_college",
                        "document_text": "Notes attached by the student.",
                        "document_name": "notes.pdf",
                    },
                    headers={"X-CSRF-Token": self.csrf},
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["reply"], "Policy answer")
        self.assertIn("XYZ INSTITUTE OF TECHNOLOGY POLICY DATABASE", captured["messages"][0]["content"])
        self.assertEqual(captured["model"], "openai/gpt-oss-20b")
        self.assertIn("Notes attached by the student.", captured["messages"][0]["content"])
        self.assertEqual(
            [message["role"] for message in captured["messages"][1:]],
            ["user", "user"],
        )

    def test_chat_reloads_listed_policies_from_sqlite(self):
        self.set_session(role="student", college_id="abc_college")
        college_data = campus_database.load_college_data(
            "abc_college", campus_app.app.config["DATABASE_PATH"]
        )
        college_data["policies"]["live_test_policy"] = {
            "title": "Live Test Policy",
            "category": "academic",
            "rules": ["Students may use the newly published review session."],
            "status": "active",
        }
        college_data["policies"]["hidden_test_policy"] = {
            "title": "Hidden Test Policy",
            "category": "academic",
            "rules": ["This rule is not listed."],
            "status": "unlisted",
        }
        campus_database.save_college_data(
            college_data, database_path=campus_app.app.config["DATABASE_PATH"]
        )
        captured = {}

        def create_completion(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="Policy answer"))]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create_completion))
        )
        with patch.object(campus_app, "get_client", return_value=fake_client):
            response = self.client.post(
                "/chat",
                json={"message": "What is the review session?"},
                headers={"X-CSRF-Token": self.csrf},
            )

        self.assertEqual(response.status_code, 200)
        prompt = captured["messages"][0]["content"]
        self.assertIn("LIVE TEST POLICY", prompt)
        self.assertIn("newly published review session", prompt)
        self.assertNotIn("HIDDEN TEST POLICY", prompt)

    def test_newly_saved_listed_policy_is_in_the_next_chat_prompt(self):
        self.set_session(role="admin", college_id="abc_college")
        save_response = self.client.post(
            "/admin/abc_college/save_policies",
            json={
                "policies": [{
                    "title": "New Library Hours",
                    "category": "academic",
                    "rules": ["The library stays open until midnight during exams."],
                }]
            },
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(save_response.status_code, 200)

        with campus_database.connect(campus_app.app.config["DATABASE_PATH"]) as connection:
            saved_status = connection.execute(
                "SELECT status FROM policies WHERE college_id = ? AND title = ?",
                ("abc_college", "New Library Hours"),
            ).fetchone()["status"]
        self.assertEqual(saved_status, "listed")

        captured = {}

        def create_completion(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="The library is open until midnight."))]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create_completion))
        )
        with patch.object(campus_app, "get_client", return_value=fake_client):
            response = self.client.post(
                "/chat",
                json={
                    "message": "When does the library close during exams?",
                    "history": [],
                    "college_id": "abc_college",
                    "document_text": "",
                },
                headers={"X-CSRF-Token": self.csrf},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["reply"], "The library is open until midnight.")
        prompt = captured["messages"][0]["content"]
        self.assertIn("NEW LIBRARY HOURS", prompt)
        self.assertIn("library stays open until midnight during exams", prompt)

    def test_chat_returns_structured_error_when_groq_is_not_configured(self):
        self.set_session(role="student", college_id="abc_college")
        with patch.object(campus_app, "get_client", return_value=None):
            with patch.object(campus_app, "_client_initialization_failed", False):
                response = self.client.post(
                    "/chat",
                    json={"message": "What is the attendance policy?"},
                    headers={"X-CSRF-Token": self.csrf},
                )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["status"], "error")
        self.assertEqual(response.get_json()["code"], "groq_not_configured")
        self.assertIn("GROQ_API_KEY", response.get_json()["message"])

    def test_chat_returns_json_error_when_policy_storage_is_unavailable(self):
        self.set_session(role="student", college_id="abc_college")
        with patch.object(
            campus_app,
            "load_college_data",
            side_effect=sqlite3.OperationalError("database unavailable"),
        ):
            response = self.client.post(
                "/chat",
                json={"message": "What is the attendance policy?"},
                headers={"X-CSRF-Token": self.csrf},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "policy_context_unavailable")
        self.assertIn("error", response.get_json())

    def test_chat_returns_safe_authentication_error_for_groq_failures(self):
        self.set_session(role="student", college_id="abc_college")

        class AuthenticationFailure(Exception):
            status_code = 401

        def create_completion(**_kwargs):
            raise AuthenticationFailure("upstream request contained secret material")

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create_completion))
        )
        with patch.object(campus_app, "get_client", return_value=fake_client):
            response = self.client.post(
                "/chat",
                json={"message": "What is the attendance policy?"},
                headers={"X-CSRF-Token": self.csrf},
            )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["code"], "groq_authentication_failed")
        self.assertNotIn("secret material", response.get_data(as_text=True))

    def test_chat_returns_specific_error_when_groq_model_is_unavailable(self):
        self.set_session(role="student", college_id="abc_college")

        class ModelNotFound(Exception):
            status_code = 404

        def create_completion(**_kwargs):
            raise ModelNotFound("model identifier is not available")

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create_completion))
        )
        with patch.object(campus_app, "get_client", return_value=fake_client):
            response = self.client.post(
                "/chat",
                json={"message": "What is the attendance policy?"},
                headers={"X-CSRF-Token": self.csrf},
            )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json()["code"], "groq_model_unavailable")
        self.assertIn("model ID and account access", response.get_json()["message"])

    def test_chat_diagnostics_include_upstream_status_without_logging_api_key(self):
        self.set_session(role="student", college_id="abc_college")
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **_kwargs: SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content="A clear reply."))]
                    )
                )
            )
        )
        secret_key = "test-key-must-not-be-logged"
        with patch.dict(
            os.environ,
            {"GROQ_API_KEY": secret_key, "GROQ_MODEL": " openai/gpt-oss-20b "},
        ):
            with patch.object(campus_app, "get_client", return_value=fake_client):
                with self.assertLogs("app", level="INFO") as captured:
                    response = self.client.post(
                        "/chat",
                        json={"message": "Hello"},
                        headers={"X-CSRF-Token": self.csrf},
                    )

        self.assertEqual(response.status_code, 200)
        output = "\n".join(captured.output)
        self.assertIn("groq_key_present=True", output)
        self.assertIn("model_id=openai/gpt-oss-20b", output)
        self.assertIn("college_id=abc_college", output)
        self.assertIn("listed_policy_count=", output)
        self.assertIn("groq_http_status=200", output)
        self.assertNotIn(secret_key, output)

    def test_title_generation_returns_structured_configuration_error(self):
        self.set_session(role="student", college_id="abc_college")
        with patch.object(campus_app, "get_client", return_value=None):
            response = self.client.post(
                "/generate_title",
                json={"message": "Attendance question"},
                headers={"X-CSRF-Token": self.csrf},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "groq_not_configured")

    def test_admin_policy_upload_reports_missing_groq_configuration(self):
        self.set_session(role="admin", college_id="abc_college")
        with patch.object(campus_app, "_client", None):
            with patch.object(campus_app, "_client_initialization_failed", False):
                with patch.dict(os.environ, {"GROQ_API_KEY": ""}):
                    response = self.client.post(
                        "/admin/abc_college/upload_document",
                        data={"file": (io.BytesIO(b"Attendance policy: minimum 75 percent."), "policy.txt")},
                        headers={"X-CSRF-Token": self.csrf},
                    )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "groq_not_configured")

    def test_policy_upload_reports_failed_chunks_without_crashing_stream(self):
        self.set_session(role="admin", college_id="abc_college")
        captured_models = []
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: (
                        captured_models.append(kwargs["model"])
                        or SimpleNamespace(
                            choices=[SimpleNamespace(message=SimpleNamespace(content="not valid json"))]
                        )
                    )
                )
            )
        )
        with patch.dict(os.environ, {"GROQ_MODEL": " groq-test-model "}):
            with patch.object(campus_app, "_client", fake_client):
                response = self.client.post(
                    "/admin/abc_college/upload_document",
                    data={"file": (io.BytesIO(b"Attendance policy: minimum 75 percent."), "policy.txt")},
                    headers={"X-CSRF-Token": self.csrf},
                )
                response_body = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(captured_models, ["groq-test-model"])
        events = [
            json.loads(line[6:])
            for line in response_body.splitlines()
            if line.startswith("data: ")
        ]
        chunk_done = next(event for event in events if event["type"] == "chunk_done")
        complete = next(event for event in events if event["type"] == "complete")
        self.assertEqual(chunk_done["found_in_chunk"], 0)
        self.assertEqual(complete["status"], "error")
        self.assertEqual(complete["errors"][0]["code"], "policy_extraction_failed")

    def test_atomic_policy_writer_replaces_complete_json(self):
        with tempfile.TemporaryDirectory() as directory:
            target = os.path.join(directory, "college.json")
            payload = {"name": "Example University", "policies": {"fee": {"rules": ["Pay by the due date."]}}}
            write_college_data_atomic(target, payload)
            with open(target, "r", encoding="utf-8") as policy_file:
                self.assertEqual(json.load(policy_file), payload)

    def test_social_delete_routes_enforce_the_full_role_rank_hierarchy(self):
        test_cases = [
            ("student", "Alex Example", "student", "Alex Example", 200),
            ("student", "Alex Example", "student", "Riya Demo", 403),
            ("faculty", "Jordan Sample", "student", "Riya Demo", 200),
            ("faculty", "Jordan Sample", "faculty", "Jordan Sample", 200),
            ("faculty", "Jordan Sample", "faculty", "Other Faculty", 403),
            ("faculty", "Jordan Sample", "senior_faculty", "Meera Example", 403),
            ("faculty", "Jordan Sample", "admin", "ABC College Admin", 403),
            ("senior_faculty", "Meera Example", "student", "Riya Demo", 200),
            ("senior_faculty", "Meera Example", "faculty", "Jordan Sample", 200),
            ("senior_faculty", "Meera Example", "senior_faculty", "Meera Example", 200),
            ("senior_faculty", "Meera Example", "senior_faculty", "Other Senior Faculty", 403),
            ("senior_faculty", "Meera Example", "admin", "ABC College Admin", 403),
            ("hod", "Casey Demo", "faculty", "Jordan Sample", 200),
            ("hod", "Casey Demo", "hod", "Other HOD", 403),
            ("hod", "Casey Demo", "admin", "ABC College Admin", 403),
            ("admin", "ABC College Admin", "student", "Riya Demo", 200),
            ("admin", "ABC College Admin", "faculty", "Jordan Sample", 200),
            ("admin", "ABC College Admin", "senior_faculty", "Meera Example", 200),
            ("admin", "ABC College Admin", "admin", "Other Admin", 200),
        ]
        campus_database.register_classroom_channel(
            "abc_college",
            {"id": "rbac-academic-channel", "name": "general"},
            "cs-301",
            campus_app.app.config["DATABASE_PATH"],
        )
        for index, (actor_role, actor_name, owner_role, owner_name, expected) in enumerate(test_cases):
            with self.subTest(actor=actor_role, owner=owner_role, expected=expected):
                resources = (
                    ("post", f"rbac-post-{index}", ""),
                    ("message", f"rbac-message-{index}", "rbac-academic-channel"),
                )
                for resource_type, resource_id, channel_id in resources:
                    campus_database.register_social_content(
                        "abc_college",
                        resource_type,
                        resource_id,
                        owner_name,
                        owner_role,
                        channel_id,
                        campus_app.app.config["DATABASE_PATH"],
                    )
                self.set_session(
                    role=actor_role,
                    display_name=actor_name,
                    college_id="abc_college",
                )
                for resource_type, resource_id, _channel_id in resources:
                    with self.subTest(resource_type=resource_type):
                        response = self.client.delete(
                            f"/api/social/{resource_type}/{resource_id}",
                            headers={"X-CSRF-Token": self.csrf},
                        )
                        self.assertEqual(response.status_code, expected)

    def test_private_group_invite_visibility_and_private_message_isolation(self):
        self.set_session(
            role="student",
            display_name="Alex Example",
            college_id="abc_college",
        )
        created = self.client.post(
            "/api/classroom/groups",
            json={"name": "private-study-circle", "topic": "Study notes", "visibility": "private"},
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(created.status_code, 201)
        group = created.get_json()["group"]
        invite_code = group["inviteCode"]
        self.assertRegex(invite_code, r"^CS-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$")

        campus_database.register_social_content(
            "abc_college",
            "message",
            "private-message-for-alex",
            "Alex Example",
            "student",
            group["id"],
            campus_app.app.config["DATABASE_PATH"],
        )
        campus_database.mark_social_content_deleted(
            "abc_college",
            "message",
            "private-message-for-alex",
            campus_app.app.config["DATABASE_PATH"],
        )

        for role, name in (("faculty", "Jordan Sample"), ("admin", "ABC College Admin")):
            with self.subTest(role=role):
                self.set_session(role=role, display_name=name, college_id="abc_college")
                groups_response = self.client.get("/api/classroom/groups")
                self.assertEqual(groups_response.status_code, 200)
                self.assertNotIn(group["id"], [item["id"] for item in groups_response.get_json()["groups"]])
                self.assertNotIn(invite_code, groups_response.get_data(as_text=True))
                denied_join = self.client.post(
                    "/api/classroom/groups/join",
                    json={"inviteCode": invite_code},
                    headers={"X-CSRF-Token": self.csrf},
                )
                self.assertEqual(denied_join.status_code, 403)
                deleted_response = self.client.get("/api/social/deleted")
                self.assertNotIn(
                    "private-message-for-alex",
                    [item["id"] for item in deleted_response.get_json()["items"]],
                )
                delete_response = self.client.delete(
                    "/api/social/message/private-message-for-alex",
                    headers={"X-CSRF-Token": self.csrf},
                )
                self.assertEqual(delete_response.status_code, 404)

        self.set_session(role="student", display_name="Riya Demo", college_id="abc_college")
        self.assertNotIn(
            group["id"],
            [item["id"] for item in self.client.get("/api/classroom/groups").get_json()["groups"]],
        )
        joined = self.client.post(
            "/api/classroom/groups/join",
            json={"inviteCode": invite_code},
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(joined.status_code, 200)
        self.assertEqual(joined.get_json()["group"]["id"], group["id"])
        self.assertEqual(joined.get_json()["group"]["inviteCode"], invite_code)

    def test_faculty_can_manage_only_custom_subject_channels(self):
        channel_id = "custom-channel-rbac-test"
        self.set_session(
            role="faculty",
            display_name="Jordan Sample",
            college_id="abc_college",
        )
        created = self.client.post(
            "/api/classroom/channels",
            json={
                "id": channel_id,
                "subjectId": "cs-301",
                "name": "midterm-prep",
                "topic": "Preparation for midterms.",
                "type": "open",
            },
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(created.status_code, 201)
        renamed = self.client.put(
            f"/api/classroom/channels/{channel_id}",
            json={"name": "review-session", "topic": "Updated topic."},
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(renamed.status_code, 200)
        with campus_database.connect(campus_app.app.config["DATABASE_PATH"]) as connection:
            channel = connection.execute(
                "SELECT name, topic FROM classroom_channels WHERE college_id = ? AND id = ?",
                ("abc_college", channel_id),
            ).fetchone()
        self.assertEqual((channel["name"], channel["topic"]), ("review-session", "Updated topic."))

        self.set_session(role="student", display_name="Alex Example", college_id="abc_college")
        visible_channels = self.client.get("/api/classroom/channels").get_json()["channels"]
        self.assertIn(channel_id, [item["id"] for item in visible_channels])

        self.set_session(role="faculty", display_name="Jordan Sample", college_id="abc_college")
        deleted = self.client.delete(
            f"/api/classroom/channels/{channel_id}",
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(
            self.client.delete(
                "/api/classroom/channels/abc-cs301-general",
                headers={"X-CSRF-Token": self.csrf},
            ).status_code,
            404,
        )
        self.set_session(role="student", display_name="Alex Example", college_id="abc_college")
        denied = self.client.post(
            "/api/classroom/channels",
            json={
                "id": "student-custom-channel",
                "subjectId": "cs-301",
                "name": "unauthorized",
                "topic": "",
                "type": "open",
            },
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(denied.status_code, 403)


if __name__ == "__main__":
    unittest.main()
