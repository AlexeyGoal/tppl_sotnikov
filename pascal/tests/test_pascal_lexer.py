import pytest

from Src.errors import LexError
from Src.lexer import (
    TokKind, Token, is_digit, is_id_char, is_id_start, tokenize,
)


def kinds(tokens):
    return [t.kind for t in tokens]


@pytest.mark.parametrize("char, expected", [
    ("0", True),
    ("5", True),
    ("9", True),
    ("a", False),
    (" ", False),
    (".", False),
])
def test_is_digit(char, expected):
    assert is_digit(char) == expected


@pytest.mark.parametrize("char, expected", [
    ("a", True),
    ("z", True),
    ("A", True),
    ("Z", True),
    ("_", True),
    ("1", False),
    ("+", False),
])
def test_is_id_start(char, expected):
    assert is_id_start(char) == expected


@pytest.mark.parametrize("char, expected", [
    ("a", True),
    ("_", True),
    ("0", True),
    ("9", True),
    ("+", False),
    (" ", False),
])
def test_is_id_char(char, expected):
    assert is_id_char(char) == expected


def test_tokenize_empty_source_gives_only_eof():
    tokens = tokenize("")
    assert len(tokens) == 1
    assert tokens[0].kind == TokKind.EOF
    assert tokens[0].value is None



def test_tokenize_full_program():
    tokens = tokenize("BEGIN x := 12.5; y := x END.")
    assert [t.kind for t in tokens] == [
        TokKind.BEGIN,
        TokKind.ID,
        TokKind.ASSIGN,
        TokKind.NUMBER,
        TokKind.SEMI,
        TokKind.ID,
        TokKind.ASSIGN,
        TokKind.ID,
        TokKind.END,
        TokKind.DOT,
        TokKind.EOF,
    ]
    assert [t.value for t in tokens] == [
        "BEGIN", "x", ":=", 12.5, ";", "y", ":=", "x", "END", ".", None,
    ]


@pytest.mark.parametrize("source, kind", [
    ("begin", TokKind.BEGIN),
    ("BEGIN", TokKind.BEGIN),
    ("BeGiN", TokKind.BEGIN),
    ("end", TokKind.END),
    ("END", TokKind.END),
    ("eNd", TokKind.END),
])
def test_keywords_are_case_insensitive(source, kind):
    tokens = tokenize(source)
    assert tokens[0].kind == kind
    assert tokens[0].value == source



@pytest.mark.parametrize("source, expected_kind, expected_value", [
    ("x", TokKind.ID, "x"),
    ("_x1", TokKind.ID, "_x1"),
    ("abc_def_123", TokKind.ID, "abc_def_123"),
    ("0", TokKind.NUMBER, 0),
    ("123", TokKind.NUMBER, 123),
    ("12.5", TokKind.NUMBER, 12.5),
    ("0.25", TokKind.NUMBER, 0.25),
])
def test_identifiers_and_numbers(source, expected_kind, expected_value):
    tokens = tokenize(source)
    assert tokens[0].kind == expected_kind


def test_number_without_fraction_keeps_dot_separate():
    tokens = tokenize("12.")
    assert kinds(tokens) == [TokKind.NUMBER, TokKind.DOT, TokKind.EOF]
    assert tokens[0].value == 12


def test_dot_followed_by_digit_is_not_a_number_start():
    tokens = tokenize(".5")
    assert kinds(tokens) == [TokKind.DOT, TokKind.NUMBER, TokKind.EOF]
    assert tokens[1].value == 5


def test_real_number_requires_digits_on_both_sides_of_dot():
    tokens = tokenize("1.2.3")
    assert kinds(tokens) == [
        TokKind.NUMBER, TokKind.DOT, TokKind.NUMBER, TokKind.EOF,
    ]
    assert [t.value for t in tokens[:3]] == [1.2, ".", 3]


@pytest.mark.parametrize("source, kind", [
    ("+", TokKind.PLUS),
    ("-", TokKind.MINUS),
    ("*", TokKind.MUL),
    ("/", TokKind.DIV),
    ("\\", TokKind.DIV),
    (";", TokKind.SEMI),
    ("(", TokKind.LPAREN),
    (")", TokKind.RPAREN),
    (".", TokKind.DOT),
])
def test_single_character_tokens(source, kind):
    tokens = tokenize(source)
    assert tokens[0].kind == kind
    

def test_assign_operator():
    tokens = tokenize(":=")
    assert kinds(tokens) == [TokKind.ASSIGN, TokKind.EOF]
    assert tokens[0].value == ":="
    

def test_colon_without_equals_is_a_lexical_error():
    with pytest.raises(LexError) as excinfo:
        tokenize("x : 1")
    assert excinfo.value.line == 1
    assert excinfo.value.col == 3
    assert excinfo.value.message == "недопустимый символ ':'"


def test_invalid_character_is_a_lexical_error():
    with pytest.raises(LexError) as excinfo:
        tokenize("a @ b")
    assert (excinfo.value.line, excinfo.value.col) == (1, 3)
    assert excinfo.value.message == "недопустимый символ '@'"


def test_line_and_column_tracking():
    tokens = tokenize("BEGIN\n\tx := 12.5;\r\nEND.")
    positions = [(t.line, t.col) for t in tokens]
    assert positions == [
        (1, 1),   # BEGIN
        (2, 2),   # x
        (2, 4),   # :=
        (2, 7),   # 12.5
        (2, 11),  # ;
        (3, 1),   # END
        (3, 4),   # .
        (3, 5),   # EOF
    ]


def test_token_repr():
    token = Token(TokKind.NUMBER, 7, 2, 3)
    assert repr(token) == "Token(NUMBER, 7, 2:3)"
