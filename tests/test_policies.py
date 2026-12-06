"""What the controller leaves alone: the battery policy, fields that hold no prose, text too long to be sent."""
import unittest

from tests import _path  # noqa: F401
from llm_assist.limits import MAX_PROMPT_BYTES, WINDOW_CHARS
from llm_assist.controller import Controller
from tests.test_controller import FakeClock, FakeLlm, FakeSink

DIGITS, PHONE, EMAIL = 2, 4, 6
SPELLCHECK, WORD_COMPLETION, UPPERCASE_SENTENCES, MULTILINE = 1, 4, 64, 16384


class PolicyCase(unittest.TestCase):
    def setUp(self):
        self.sink, self.llm, self.clock = FakeSink(), FakeLlm(), FakeClock()
        self.c = Controller(self.sink, self.llm, self.clock.schedule, self.clock.unschedule)
        self.c.on_capabilities(True)
        self.c.on_content_type(0, 0)

    def type(self, text_after):
        """A key press, then the surrounding text the application reports after it."""
        self.c.on_key(text_after[-1:], False, ord(text_after[-1:] or ' '))
        self.c.on_surrounding(text_after, len(text_after), len(text_after))

    def suggest(self, before='Hello wor', answer='ld'):
        self.type(before)
        self.clock.advance(self.c.PAUSE_MS)
        self.llm.completions[-1][1](answer)


class BatteryPolicyTest(PolicyCase):
    def test_no_completion_is_asked_on_battery(self):
        self.c.set_on_battery(True)
        self.type('Hello wor')
        self.clock.advance(self.c.PAUSE_MS)
        self.assertEqual(self.llm.completions, [])

    def test_completion_comes_back_on_mains(self):
        self.c.set_on_battery(True)
        self.c.set_on_battery(False)
        self.type('Hello wor')
        self.clock.advance(self.c.PAUSE_MS)
        self.assertEqual(len(self.llm.completions), 1)

    def test_correction_is_kept_on_battery(self):
        self.c.set_on_battery(True)
        self.type('Il a ete content. ')
        self.clock.advance(self.c.PAUSE_MS)
        self.assertEqual(len(self.llm.corrections), 1)
        self.assertEqual(self.llm.completions, [])

    def test_unplugging_drops_the_request_and_the_suggestion_in_the_air(self):
        self.type('Hello wor')
        self.clock.advance(self.c.PAUSE_MS)
        asked = self.llm.completions[-1]
        self.c.set_on_battery(True)
        self.assertTrue(asked[2].cancelled)
        asked[1]('ld')   # a late answer of the cancelled request
        self.assertNotIn(('show', 'ld'), self.sink.calls)
        self.c.set_on_battery(False)
        self.suggest('Hello worl', 'd')
        self.assertIn(('show', 'd'), self.sink.calls)
        self.c.set_on_battery(True)
        self.assertEqual(self.sink.calls[-1], ('clear',))

    def test_the_user_can_keep_suggestions_on_battery(self):
        self.c.set_pause_on_battery(False)
        self.c.set_on_battery(True)
        self.type('Hello wor')
        self.clock.advance(self.c.PAUSE_MS)
        self.assertEqual(len(self.llm.completions), 1)

    def test_choosing_to_pause_on_battery_takes_effect_at_once(self):
        self.c.set_pause_on_battery(False)
        self.c.set_on_battery(True)
        self.type('Hello wor')
        self.clock.advance(self.c.PAUSE_MS)
        asked = self.llm.completions[-1]
        self.c.set_pause_on_battery(True)
        self.assertTrue(asked[2].cancelled)

    def test_pausing_is_the_default(self):
        self.assertTrue(self.c.pause_on_battery)


class FieldTest(PolicyCase):
    def asked(self) -> bool:
        self.type('Il a ete. Il fai')
        self.clock.advance(self.c.PAUSE_MS)
        return bool(self.llm.completions or self.llm.corrections)

    def test_a_field_with_no_hint_is_worked_in_by_default(self):
        self.c.on_content_type(0, 0)
        self.assertTrue(self.asked())

    def test_numbers_phones_and_addresses_are_never_sent(self):
        for purpose in (DIGITS, PHONE, EMAIL):
            with self.subTest(purpose=purpose):
                self.c.on_content_type(purpose, SPELLCHECK)
                self.assertFalse(self.asked())

    def test_prose_fields_only_leaves_a_field_with_no_hint_alone(self):
        self.c.set_prose_fields_only(True)
        self.c.on_content_type(0, 0)
        self.assertFalse(self.asked())

    def test_prose_fields_only_still_works_where_a_field_says_prose(self):
        self.c.set_prose_fields_only(True)
        for hints in (SPELLCHECK, WORD_COMPLETION, UPPERCASE_SENTENCES, MULTILINE):
            with self.subTest(hints=hints):
                self.llm.completions.clear()
                self.c.on_focus_out()
                self.c.on_content_type(0, hints)
                self.assertTrue(self.asked())

    def test_a_prose_field_is_served_whatever_the_script(self):
        self.c.set_prose_fields_only(True)
        self.c.on_content_type(0, SPELLCHECK)
        for text in ('これは文章です。これは', 'هذه جملة. هذه', 'Привет мир. Это'):
            with self.subTest(text=text):
                self.llm.completions.clear()
                self.c.on_focus_out()
                self.c.on_content_type(0, SPELLCHECK)
                self.type(text)
                self.clock.advance(self.c.PAUSE_MS)
                self.assertTrue(self.llm.completions)


class LimitsTest(PolicyCase):
    def test_a_sentence_too_long_for_the_server_is_not_sent(self):
        self.type('word ' * (MAX_PROMPT_BYTES // 5 + 100))
        self.clock.advance(self.c.PAUSE_MS)
        self.assertEqual(self.llm.completions, [])

    def test_a_long_document_sends_only_its_last_sentences(self):
        text = 'Une phrase de plus. ' * (WINDOW_CHARS // 10) + 'Il fai'
        self.type(text)
        self.clock.advance(self.c.PAUSE_MS)
        self.assertEqual(len(self.llm.completions), 1)
        self.assertLessEqual(len(self.llm.completions[0][0].encode()), MAX_PROMPT_BYTES)


if __name__ == '__main__':
    unittest.main()
