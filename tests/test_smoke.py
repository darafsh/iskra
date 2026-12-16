import unittest
from app import create_app


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True, "SECRET_KEY": "test-only-key", "DATABASE_USER": "test",
            "DATABASE_PASSWORD": "test", "DATABASE_NAME": "test", "OAUTH_CONSUMER_KEY": "test",
            "OAUTH_CONSUMER_SECRET": "test", "SESSION_COOKIE_SECURE": False,
            "HUB_NAME": "Test Hub", "VOTING_TIMEZONE": "UTC",
        })
        self.client = self.app.test_client()

    def test_home(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Hub", response.data)

    def test_anonymous_admin_redirect(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_post_rejects_missing_csrf(self):
        self.assertEqual(self.client.post("/auth/logout").status_code, 400)

    def test_logout_requires_post_and_token(self):
        with self.client.session_transaction() as state:
            state["user"] = {"username": "Test"}
            state["csrf_token"] = "test-token"
        self.assertEqual(self.client.get("/auth/logout").status_code, 405)
        self.assertEqual(self.client.post("/auth/logout", data={"csrf_token": "wrong"}).status_code, 400)
        self.assertEqual(self.client.post("/auth/logout", data={"csrf_token": "test-token"}).status_code, 302)
        with self.client.session_transaction() as state:
            self.assertNotIn("user", state)

    def test_templates_compile(self):
        with self.app.app_context():
            for template in self.app.jinja_env.list_templates():
                self.app.jinja_env.get_template(template)


if __name__ == "__main__":
    unittest.main()
