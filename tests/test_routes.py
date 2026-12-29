import unittest

from anki_generator import create_app


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_index_has_accessible_structure(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="main-content"', response.data)
        self.assertIn(b'role="alert"', response.data)
        self.assertIn(b'aria-live="polite"', response.data)
        self.assertIn(b'<script src="/static/js/app.js" defer></script>', response.data)
        self.assertNotIn(b"<script>", response.data)
        self.assertNotIn("Validação por linha".encode(), response.data)

    def test_favicon_does_not_generate_a_404(self):
        response = self.client.get("/favicon.ico")

        self.assertEqual(response.status_code, 204)

    def test_preview_returns_line_level_validation(self):
        response = self.client.post(
            "/api/preview",
            json={
                "cards": "ok,certo\nsem separador",
                "delimiter": "auto",
                "duplicate_policy": "skip",
            },
        )
        payload = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["valid_count"], 1)
        self.assertEqual(payload["invalid_count"], 1)
        self.assertFalse(payload["can_export"])

    def test_invalid_generation_returns_422_without_partial_download(self):
        response = self.client.post(
            "/generate",
            data={"deck_name": "Teste", "cards": "ok,certo\nlinha quebrada"},
            headers={"X-Requested-With": "fetch"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.content_type, "application/json")
        self.assertEqual(response.get_json()["preview"]["invalid_count"], 1)

    def test_valid_generation_downloads_sanitized_apkg(self):
        response = self.client.post(
            "/generate",
            data={
                "deck_name": "../../Meu Deck",
                "cards": '"hello, world","olá, mundo"',
                "note_type": "bidirectional",
                "theme": "dark",
                "font_size": "36",
            },
            headers={"X-Requested-With": "fetch"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content_type, "application/octet-stream")
        self.assertIn("Meu_Deck.apkg", response.headers["Content-Disposition"])
        self.assertNotIn("../", response.headers["Content-Disposition"])
        self.assertEqual(response.headers["X-Deck-Card-Count"], "1")
        self.assertTrue(response.data.startswith(b"PK"))


if __name__ == "__main__":
    unittest.main()
