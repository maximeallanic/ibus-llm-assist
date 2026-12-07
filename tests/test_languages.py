"""The guards of the typing assistant in scripts that are not Latin (the engine answers in the language of the text, whatever it is):
edit distance, sentence ends, completion cleaning, in CJK, Arabic, Devanagari, Thai and with combining marks."""
import ctypes
import unittest

from tests import _path  # noqa: F401
from llm_assist.boundaries import cut_at_sentence_end, ends_sentence, graphemes, sentence_start_before
from llm_assist.completion import Suggestion, clean_completion
from llm_assist.correction import in_form_of, is_light_edit
from llm_assist.limits import fits

PANGO_VERSION = ctypes.CDLL('libpango-1.0.so.0').pango_version()   # 10000 * major + 100 * minor + micro


class LightEditTest(unittest.TestCase):
    ACCEPTED = {
        'ja': ('今日は天気がいいでずね。', '今日は天気がいいですね。'),
        'ja short': ('高い心。', '高い心。'),
        'zh': ('我昨天去了学校，可时没有人。', '我昨天去了学校，可是没有人。'),
        'ko': ('저는 학교에 갑니다', '저는 학교에 갑니다.'),
        'ar': ('انا ذهبت الى المدرسه', 'أنا ذهبت إلى المدرسة'),
        'he': ('שלום עולם', 'שלום עולם!'),
        'hi': ('मै स्कूल गया था', 'मैं स्कूल गया था'),
        'th': ('ฉันไปโรงเรียนเมือวาน', 'ฉันไปโรงเรียนเมื่อวาน'),
        'fr nfd': ('Je suis allé au marche', 'Je suis allé au marché'),
    }

    def test_a_correction_that_fixes_a_few_graphemes_is_light(self):
        for name, (original, corrected) in self.ACCEPTED.items():
            self.assertTrue(is_light_edit(original, corrected), name)

    def test_a_rewrite_is_refused_in_every_script(self):
        for original, rewrite in (('今日は天気がいいですね。', '本日は晴天に恵まれ、実に爽やかな一日です。'),
                                  ('انا ذهبت الى المدرسه', 'لقد توجهت صباح اليوم نحو المؤسسة التعليمية'),
                                  ('मै स्कूल गया था', 'मैं कल सुबह विद्यालय की ओर रवाना हुआ था'),
                                  ('ฉันไปโรงเรียนเมือวาน', 'เมื่อวานนี้ดิฉันเดินทางไปยังสถานศึกษาแห่งหนึ่ง')):
            self.assertFalse(is_light_edit(original, rewrite), original)

    def test_a_dropped_or_added_word_is_refused_where_words_have_spaces(self):
        self.assertFalse(is_light_edit('Je suis alle au marche', 'Je suis allé marché'))
        self.assertFalse(is_light_edit('انا ذهبت الى المدرسه', 'أنا ذهبت المدرسة'))

    def test_a_changed_number_is_refused_in_every_script(self):
        self.assertFalse(is_light_edit('私は三人います', '私は二人います'))
        self.assertFalse(is_light_edit('عندي ١٥٠٠ ريال', 'عندي ١٥٠١ ريال'))

    def test_a_correction_is_given_back_in_the_form_the_person_wrote(self):
        self.assertEqual(in_form_of('café', 'café'), 'café')
        self.assertEqual(in_form_of('café', 'café'), 'café')


class SentenceEndTest(unittest.TestCase):
    def test_full_stops_of_other_scripts(self):
        for text in ('雨です。', '你好！', 'هل تمطر؟ ', 'यह अच्छा है। ', 'ok? ', '안녕하세요. '):
            self.assertTrue(ends_sentence(text, len(text)), text)

    def test_thai_ends_a_sentence_on_a_space_not_on_a_letter(self):
        text = 'ฉันไปตลาด วันนี้ '
        self.assertFalse(ends_sentence('ฉันไปตลาด', len('ฉันไปตลาด')))
        self.assertTrue(ends_sentence(text, len('ฉันไปตลาด ')))
        self.assertTrue(ends_sentence(text, len(text)))
        self.assertEqual(sentence_start_before(text, len(text)), len('ฉันไปตลาด '))
        self.assertEqual(cut_at_sentence_end(text), 'ฉันไปตลาด')

    def test_a_space_does_not_end_a_sentence_in_latin_or_cjk_without_a_stop(self):
        for text in ('je vais ', '今日は ', 'انا اذهب '):
            self.assertFalse(ends_sentence(text, len(text)), text)

    def test_lao_and_khmer_follow_thai(self):
        for text in ('ຂ້ອຍໄປຕະຫຼາດ ', 'ខ្ញុំទៅផ្សារ '):
            self.assertTrue(ends_sentence(text, len(text)), text)


class SentenceEndsUax29MissesTest(unittest.TestCase):
    def test_greek_question_mark_is_a_semicolon(self):
        for text in ('Τι κάνεις; ', 'Τι κάνεις;', 'Τι κάνεις\u037e '):
            self.assertTrue(ends_sentence(text, len(text)), text)
        self.assertEqual(cut_at_sentence_end('Τι κάνεις; Καλά'), 'Τι κάνεις;')
        self.assertEqual(sentence_start_before('Τι κάνεις; Καλά', len('Τι κάνεις; Καλά')), len('Τι κάνεις; '))

    def test_a_semicolon_elsewhere_ends_nothing(self):
        for text in ('x = 1; ', 'int main(); ', 'a;b '):
            self.assertFalse(ends_sentence(text, len(text)), text)

    def test_tibetan_shad(self):
        text = 'ང་སློབ་གྲྭར་ཕྱིན། '
        self.assertTrue(ends_sentence(text, len(text)))
        self.assertFalse(ends_sentence('ང་སློབ་གྲྭར་', len('ང་སློབ་གྲྭར་')))


class PromptsNameNoLanguageTest(unittest.TestCase):
    def test_instructions_ask_for_the_language_of_the_text(self):
        from llm_assist.llm import COMPLETE_INSTRUCTIONS, CORRECT_INSTRUCTIONS
        for text in (COMPLETE_INSTRUCTIONS, CORRECT_INSTRUCTIONS):
            self.assertIn('language of the text', text)
            for name in ('French', 'English', 'German', 'Spanish', 'Arabic', 'Chinese', 'Japanese'):
                self.assertNotIn(name, text)

    def test_german_french_english_corrections_are_light_edits(self):
        for original, corrected in (('Ich habe gestern ein Buch gelessen.', 'Ich habe gestern ein Buch gelesen.'),
                                    ('Das ist ein Tset.', 'Das ist ein Test.'),
                                    ('Il a ete tres content.', 'Il a été très content.'),
                                    ('I definately agree.', 'I definitely agree.')):
            self.assertTrue(is_light_edit(original, corrected), original)


class GraphemeTest(unittest.TestCase):
    @unittest.skipIf(PANGO_VERSION < 15400, 'Pango before 1.54 (Ubuntu 24.04 has 1.52) does not join conjuncts')
    def test_indic_conjunct_is_one_character(self):
        self.assertEqual(len(graphemes('क्षि')), 1)       # Devanagari conjunct with a vowel sign (Unicode 15.1, GB9c)

    def test_user_perceived_characters(self):
        self.assertEqual(len(graphemes('ก็')), 1)         # Thai consonant and mark
        self.assertEqual(len(graphemes('한')), 1)
        self.assertEqual(len(graphemes('한')), 1)   # Hangul jamo of one syllable
        self.assertEqual(len(graphemes('مَدْرَسَة')), 5)
        self.assertEqual(len(graphemes('🇫🇷🇯🇵')), 2)


class CompletionTest(unittest.TestCase):
    def test_right_to_left_marks_and_joiners_are_kept_other_invisibles_dropped(self):
        self.assertEqual(clean_completion('می‌خواهم'), 'می‌خواهم')
        self.assertEqual(clean_completion('שלום‏'), 'שלום‏')
        self.assertIsNone(clean_completion('‮abc'))

    def test_the_suggestion_is_eaten_by_graphemes_whatever_the_form_typed(self):
        s = Suggestion()
        s.show('é!')
        self.assertTrue(s.consume('é'))
        self.assertEqual(s.text, '!')
        s.show('हिंदी')
        self.assertTrue(s.consume('हिं'))
        self.assertEqual(s.text, 'दी')

    def test_size_limit_is_in_bytes_so_cjk_and_thai_are_not_let_through(self):
        self.assertTrue(fits('a' * 4096))
        self.assertFalse(fits('あ' * 2000))     # 6000 bytes, 2000 characters
        self.assertFalse(fits('ก' * 2000))


if __name__ == '__main__':
    unittest.main()
