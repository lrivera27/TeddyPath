import json
from typing import Final

from teddypath.runner import MockCase, MockReport

from .fixture import StandaloneSkill, folder_bytes


TEXT: Final = '🍐 "C:\\two words"=é\r\n漢字\n' * 6000
ECHO: Final = """import sys
import subprocess
if len(subprocess.list2cmdline(sys.orig_argv).encode('utf-16-le')) > 8191 * 2:
    sys.exit('Arguments exceeded the Windows command budget')
sys.stdout.buffer.write(sys.argv[1].encode('utf-8'))
"""
CHECK: Final = """import sys
if sys.stdin.buffer.read() != sys.argv[1].rstrip('\\r\\n').encode('utf-8'):
    sys.exit('Unexpected result')
"""


class LongValueTests(StandaloneSkill):
    def test_generated_result_reaches_the_next_script_and_check_across_sections(self) -> None:
        # Arrange
        sut = self._copy({"name": "Copy", "steps": [
            {"section": {"name": "Prepare", "count": 1}, "script": "print('🍐' * 40000)", "output": "text"},
            {"section": {"name": "Inspect", "count": 1}, "inputs": ["text"], "verify": CHECK,
             "modules": {"labels": "COUNT: int = 40000"},
             "script": "from shared.labels import COUNT\n" + ECHO + "assert len(sys.argv[1]) == COUNT"},
        ]})
        before = folder_bytes(self.copy)

        # Act
        result = sut.start()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, ("🍐" * 40000).encode("utf-8"))
        self.assertEqual(folder_bytes(self.copy), before)
        self.assertEqual(list(self.base.rglob("values.json")), [])

    def test_start_combines_file_and_inline_values_without_newline_conversion(self) -> None:
        # Arrange
        self.document.write_bytes(TEXT.encode("utf-8"))
        sut = self._copy({"name": "Render", "steps": [
            {"script": ECHO + "sys.stdout.buffer.write(sys.argv[2].encode())", "inputs": ["text", "end"]},
        ]})

        # Act
        result = sut.start("end=!", "--value-file", f"text={self.document}")

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, (TEXT + "!").encode("utf-8"))

    def test_next_can_retry_a_missing_file_and_supply_an_exact_model_response(self) -> None:
        # Arrange
        sut = self._copy({"name": "Respond", "steps": [
            {"instruction": "Write a report.", "output": "text"},
            {"script": ECHO, "inputs": ["text"]},
        ]})
        self._stdout(sut.start())
        self._blocked(sut.next("--value-file", "text=missing.txt"))
        self._progress(0)
        self.document.write_bytes(TEXT.encode("utf-8"))

        # Act
        result = sut.next("--value-file", f"text={self.document}")

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, TEXT.encode("utf-8"))

    def test_real_offline_script_and_verifier_receive_long_inputs_through_the_test_launcher(self) -> None:
        # Arrange
        sut = self._copy({"name": "Test", "steps": [
            {"script": ECHO, "inputs": ["text"], "verify": CHECK},
        ]})
        case: MockCase = {"inputs": {"text": TEXT}, "steps": {"1": [{"script": "real", "check": "real"}]}}
        self.document.write_bytes(json.dumps(case, ensure_ascii=False).encode("utf-8"))

        # Act
        result = sut.command("mock", "--allow-real", str(self.document))

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        report: MockReport = json.loads(result.stdout)
        self.assertTrue(report["trace"][0]["real_check"])
        self.assertEqual(report["trace"][0]["stdin"], TEXT.rstrip("\r\n"))
        self.assertEqual(list(self.base.rglob("values.json")), [])
