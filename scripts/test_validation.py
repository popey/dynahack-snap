import unittest
from pathlib import Path
from validation import SOURCE, gameplay_ready, identity, require, turn


class ValidationTests(unittest.TestCase):
    def test_identity_checks_every_required_field(self):
        correct = dict(name='dynahack', version='v0.6.0', base='core24', grade='stable', confinement='strict', architectures=['amd64'])
        identity(correct, SOURCE)
        for field in correct:
            changed = dict(correct); changed[field] = None
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                identity(changed, SOURCE)
        with self.assertRaises(RuntimeError):
            identity(correct, '0' * 40)

    def test_guards_and_unique_turn_counter(self):
        with self.assertRaises(RuntimeError):
            require(False, 'must fail under optimization')
        self.assertEqual(turn('HP: 16/16 T:2'), 2)
        for text in ('', 'T:unknown', 'T:2 T:3'):
            with self.subTest(text=text), self.assertRaises(RuntimeError):
                turn(text)

    def test_introduction_overlay_does_not_count_as_ready_gameplay(self):
        captured = (Path(__file__).parent / 'fixtures/introduction-status.txt').read_text()
        self.assertIn('HP:', captured)
        self.assertEqual(turn(captured), 1)
        self.assertFalse(gameplay_ready(captured))
        self.assertFalse(gameplay_ready(captured, 0))
        self.assertTrue(gameplay_ready('Snapstead HP:10 T:2', 1))
        self.assertFalse(gameplay_ready('Snapstead HP:10 T:1', 1))
        self.assertFalse(gameplay_ready('Snapstead HP:10 T:2 --More--', 1))


if __name__ == '__main__':
    unittest.main()
