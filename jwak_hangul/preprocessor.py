import json
import re

from jwak_python.runtime import MAX_VARIABLE_SIZE


_OUTPUT_NAMES = ("한글따잇", "한글따따잇")
_OUTPUT_CALL = re.compile(r'(한글따잇|한글따따잇)[ \t]*\([ \t]*("(?:[^"\\]|\\.)*")[ \t]*\)')
_VARIABLE = re.compile(r"슝|슈우*웅")
_GOTO = re.compile(r"에잇(ㅋ*)(?:에잇(ㅋ*))?")
_IGNORED_CHARACTERS = str.maketrans("", "", " ?.!")
_CONDITION_SEPARATOR = re.compile(r"하[ ?.!]*는[ ?.!]*재[ ?.!]*미")


class PreprocessError(ValueError):
    """An error located on a line of the input program."""

    def __init__(self, line_number: int, message: str):
        self.line_number = line_number
        super().__init__(f"Line {line_number}: {message}")


def _parse_output(line: str, line_number: int) -> str | None:
    call = line.strip(" \t")
    if not call.startswith(_OUTPUT_NAMES):
        return None

    match = _OUTPUT_CALL.fullmatch(call)
    if match is None:
        raise PreprocessError(line_number, '문자열 출력은 한 줄에 한글따잇("…") 또는 한글따따잇("…")으로 써야 합니다.')

    name, literal = match.groups()
    try:
        value = json.loads(literal)
    except json.JSONDecodeError as error:
        raise PreprocessError(line_number, "문자열에 잘못된 문자나 이스케이프가 있습니다.") from error

    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise PreprocessError(line_number, "문자열에 유효한 유니코드 문자로 짝지어지지 않은 이스케이프가 있습니다.")
    return value + "\n" if name == "한글따따잇" else value


def _temporary_variable(native_lines: dict[int, str], line_number: int) -> int:
    used = set()
    for line in native_lines.values():
        for match in _VARIABLE.finditer(line):
            variable = match.group()
            used.add(0 if variable == "슝" else variable.count("우") + 1)

        command = line.partition("하는재미")[0]
        if command.startswith(("비비", "순수")):
            used.add(command.count("ㅋ") - 1)

    for index in range(MAX_VARIABLE_SIZE):
        if index not in used:
            return index
    raise PreprocessError(line_number, f"변수 {MAX_VARIABLE_SIZE}개가 모두 사용 중이어서 문자열을 출력할 수 없습니다.")


def _number(value: int) -> str:
    if value == 0:
        return "좍;좍"
    if value == 1:
        return "좍"
    return "좌" + "아" * (value - 2) + "악"


def _encode_string(value: str, variable_index: int) -> list[str]:
    variable = "슝" if variable_index == 0 else "슈" + "우" * (variable_index - 1) + "웅"
    output = "비비따잇" + "ㅋ" * (variable_index + 1)
    lines = []
    for char in value:
        first, *digits = str(ord(char))
        expression = [_number(int(first))]
        for digit in digits:
            expression.append("," + _number(10))
            if digit != "0":
                expression.append("~" + _number(int(digit)))
        lines.extend([variable + "".join(expression), output])
    return lines


def _jump_offset(command: str) -> int:
    match = _GOTO.fullmatch(command)
    if match is None:
        return 0

    before, after = match.groups()
    if after is None:
        return -len(before)
    return len(before) + len(after)


def preprocess(source: str) -> str:
    """Expand standalone Hangul output calls into source for the Python interpreter."""
    original = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    outputs = {}
    native_lines = {}
    for index, line in enumerate(original):
        value = _parse_output(line, index + 1)
        if value is None:
            native_lines[index] = line.translate(_IGNORED_CHARACTERS)
        else:
            outputs[index] = value

    if not outputs:
        return source
    if native_lines.get(0) != "교주님":
        raise PreprocessError(1, "프로그램은 교주님으로 시작해야 합니다.")

    first_output = next((index for index, value in outputs.items() if value), None)
    variable_index = 0 if first_output is None else _temporary_variable(native_lines, first_output + 1)

    expanded = []
    starts = []
    for index, line in enumerate(original):
        starts.append(len(expanded))
        if index in outputs:
            # Keep an empty call as a line so a jump can still land on it.
            expanded.extend(_encode_string(outputs[index], variable_index) or [""])
        else:
            expanded.append(line)

    for index, line in native_lines.items():
        offset = _jump_offset(line.partition("하는재미")[0])
        if not offset:
            continue

        target = index + offset
        if target < 0:
            raise PreprocessError(index + 1, "점프 대상이 프로그램 시작보다 앞에 있습니다.")

        # A forward jump past the last source line must still end the program.
        target_start = starts[target] if target < len(starts) else len(expanded) + (target - len(starts))
        new_offset = target_start - starts[index]
        if new_offset == offset:
            continue

        prefix = "에잇에잇" if new_offset > 0 else "에잇"
        separator = _CONDITION_SEPARATOR.search(original[index])
        condition = original[index][separator.start():] if separator else ""
        expanded[starts[index]] = prefix + "ㅋ" * abs(new_offset) + condition

    return "\n".join(expanded)
