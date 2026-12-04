import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from jwak_hangul import PreprocessError, preprocess
from jwak_python.runtime import MAX_VARIABLE_SIZE, Lang_shung_jwak


class JwakHangulTests(unittest.TestCase):
    def run_jwak(self, generated, input_text=""):
        output = io.StringIO()
        with redirect_stdout(output), patch("builtins.input", return_value=input_text):
            Lang_shung_jwak().compile(generated)
        return output.getvalue()

    def test_forward_jump_skips_expanded_string_and_preserves_variable(self):
        source = "\n".join((
            "교주님",
            "슝좌아악",
            "에잇?ㅋ 에잇!ㅋ",
            '한글따잇("안녕")',
            '한글따따잇("끝")',
            "비비보호막따잇ㅋ",
        ))

        generated = preprocess(source)

        self.assertEqual(generated.splitlines()[2], "에잇에잇ㅋㅋㅋㅋㅋ")
        self.assertNotRegex(generated, r"한글따(?:따)?잇")
        self.assertEqual(self.run_jwak(generated), "끝\n3")

    def test_conditional_backward_jump_returns_to_start_of_expansion(self):
        source = "\n".join((
            "교주님",
            "슝",
            '한글따잇("슝!")',
            "슝슝~좍",
            "에잇ㅋㅋ하는 재미 슝;좍",
            '한글따따잇("")',
            "비비보호막따잇ㅋ",
        ))

        self.assertEqual(self.run_jwak(preprocess(source)), "슝!슝!\n2")

    def test_forward_jump_to_empty_expansion_keeps_its_destination(self):
        source = "\n".join((
            "교주님",
            "에잇에잇ㅋㅋㅋ",
            '한글따잇("생략")',
            "",
            '한글따잇("")',
            '한글따따잇("")',
            '한글따잇("보존")',
        ))

        self.assertEqual(self.run_jwak(preprocess(source)), "\n보존")

    def test_forward_jump_past_end_skips_expansion(self):
        source = '교주님\n에잇에잇ㅋㅋㅋㅋㅋ\n한글따잇("건너뛰는 문자열")\n'

        self.assertEqual(self.run_jwak(preprocess(source)), "")

    def test_preserves_variables_used_by_input_output_expressions_and_conditions(self):
        source = "\n".join((
            "교주님",
            "순수?ㅋ따잇!ㅋ",
            '한글따잇("교주님ㅋㅋ")',
            "비비ㅋ보호막따잇ㅋ",
            "비비ㅋ보호막따잇",
            "슈우우웅슈우웅",
            "비비보호막따잇ㅋㅋㅋㅋ하는 재미 슈우우우웅",
        ))

        self.assertEqual(self.run_jwak(preprocess(source), input_text="7"), "교주님ㅋㅋ700")

    def test_decodes_literal_escapes_and_preserves_unicode(self):
        statement = r'한글따잇("슝좍!? Hello, \"😀\" \\ \t\n\u0000")'
        source = f"교주님\r\n{statement}\r\n"

        self.assertEqual(self.run_jwak(preprocess(source)), '슝좍!? Hello, "😀" \\ \t\n\0')

    def test_plain_jwak_is_preserved_exactly(self):
        source = "교주님\r\n\r\n슝좍  \r\n비비ㅋ보호막따잇\r\n\r\n"

        self.assertEqual(preprocess(source), source)

    def test_malformed_call_reports_original_line(self):
        source = '교주님\n한글따잇("이 줄은 여러 줄이 됩니다")\n한글따잇("닫히지 않음)\n'

        with self.assertRaisesRegex(PreprocessError, r"Line 3\b"):
            preprocess(source)

    def test_reports_exhausted_variable_slots(self):
        variables = ["슝"] + [
            "슈" + "우" * index + "웅" for index in range(MAX_VARIABLE_SIZE - 1)
        ]
        source = "\n".join(("교주님", *variables, '한글따잇("출력")'))

        with self.assertRaisesRegex(PreprocessError, rf"Line {MAX_VARIABLE_SIZE + 2}\b"):
            preprocess(source)
