import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from anki_generator.services.anki import build_apkg, safe_download_name, stable_anki_id


def package_data(buffer):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        package_path = root / "deck.apkg"
        package_path.write_bytes(buffer.getvalue())
        with ZipFile(package_path) as archive:
            archive.extract("collection.anki2", root)
        database = sqlite3.connect(root / "collection.anki2")
        decks, models = database.execute("select decks, models from col").fetchone()
        note_count = database.execute("select count(*) from notes").fetchone()[0]
        card_count = database.execute("select count(*) from cards").fetchone()[0]
        fields = database.execute("select flds from notes order by id limit 1").fetchone()[0]
        database.close()
        return json.loads(decks), json.loads(models), note_count, card_count, fields


class AnkiServiceTests(unittest.TestCase):
    def test_ids_are_stable_and_namespaced(self):
        first = stable_anki_id("deck", "Meu Deck")
        second = stable_anki_id("deck", " meu deck ")
        other = stable_anki_id("model", "Meu Deck")

        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertGreaterEqual(first, 1 << 30)
        self.assertLess(first, 1 << 31)

    def test_download_name_removes_paths_and_has_unicode_fallback(self):
        self.assertEqual(safe_download_name("../../Meu Deck"), "Meu_Deck.apkg")
        self.assertEqual(safe_download_name("한국어 기본"), "한국어_기본.apkg")
        self.assertEqual(safe_download_name("///"), "deck.apkg")

    def test_basic_package_is_stable_generic_and_escapes_html(self):
        first = package_data(build_apkg("Meu Deck", [("<script>", "resposta")]))
        second = package_data(build_apkg("Meu Deck", [("<script>", "resposta")]))

        first_decks = {key: value for key, value in first[0].items() if value["name"] != "Default"}
        second_decks = {key: value for key, value in second[0].items() if value["name"] != "Default"}
        model = next(iter(first[1].values()))

        self.assertEqual(set(first_decks), set(second_decks))
        self.assertEqual([field["name"] for field in model["flds"]], ["Frente", "Verso"])
        self.assertEqual(first[2:4], (1, 1))
        self.assertIn("&lt;script&gt;", first[4])

    def test_bidirectional_package_creates_two_cards_per_note(self):
        data = package_data(
            build_apkg("Meu Deck", [("frente", "verso")], note_type="bidirectional")
        )

        self.assertEqual(data[2:4], (1, 2))


if __name__ == "__main__":
    unittest.main()
