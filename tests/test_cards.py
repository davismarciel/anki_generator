import unittest

from anki_generator.domain.cards import parse_cards


class ParseCardsTests(unittest.TestCase):
    def test_parses_quoted_csv_without_splitting_inner_commas(self):
        result = parse_cards('"hello, world","olá, mundo"')

        self.assertEqual(result.cards, [("hello, world", "olá, mundo")])
        self.assertTrue(result.can_export)

    def test_detects_semicolon_and_tab(self):
        semicolon = parse_cards("olá;hello\ntchau;bye")
        tab = parse_cards("frente\tverso\n안녕\tolá", has_header=True)

        self.assertEqual(semicolon.delimiter, ";")
        self.assertEqual(semicolon.valid_count, 2)
        self.assertEqual(tab.delimiter, "\t")
        self.assertEqual(tab.valid_count, 1)
        self.assertEqual(tab.header_count, 1)

    def test_reports_each_invalid_line_and_blocks_export(self):
        result = parse_cards("sem separador\n,sem frente\nsem verso,")

        self.assertEqual(result.invalid_count, 3)
        self.assertEqual(result.valid_count, 0)
        self.assertFalse(result.can_export)
        self.assertEqual([row.line_number for row in result.rows], [1, 2, 3])
        self.assertIn("Separador não encontrado", result.rows[0].message)

    def test_duplicate_policy_is_explicit(self):
        skipped = parse_cards("a,b\nA, b", duplicate_policy="skip")
        kept = parse_cards("a,b\nA, b", duplicate_policy="keep")

        self.assertEqual(skipped.valid_count, 1)
        self.assertEqual(skipped.duplicate_count, 1)
        self.assertTrue(skipped.can_export)
        self.assertEqual(kept.valid_count, 2)
        self.assertTrue(kept.rows[1].exportable)

    def test_more_than_two_unquoted_columns_is_an_error(self):
        result = parse_cards("one,two,three")

        self.assertEqual(result.invalid_count, 1)
        self.assertIn("mais de duas colunas", result.rows[0].message)


if __name__ == "__main__":
    unittest.main()
