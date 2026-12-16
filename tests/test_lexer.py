
import pytest

from lexer import tokenize, LexerError


def test_keywords():
    tokens = tokenize(
        "int void bool if else while for break continue return true false"
    )
    assert [t.type for t in tokens[:-1]] == [
        "INT", "VOID", "BOOL", "IF", "ELSE",
        "WHILE", "FOR", "BREAK", "CONTINUE",
        "RETURN", "TRUE", "FALSE"
    ]


def test_identifiers():
    tokens = tokenize("main counter _value value123")
    assert [t.value for t in tokens[:-1]] == [
        "main", "counter", "_value", "value123"
    ]
    assert all(t.type == "IDENTIFIER" for t in tokens[:-1])


def test_integer_literals():
    tokens = tokenize("0 123 999")
    assert [t.value for t in tokens[:-1]] == ["0", "123", "999"]
    assert all(t.type == "INTEGER" for t in tokens[:-1])


def test_operators():
    tokens = tokenize("+ - * / % = == != < > <= >= && || !")
    assert [t.type for t in tokens[:-1]] == [
        "PLUS", "MINUS", "MULTIPLY", "DIVIDE", "MODULO",
        "ASSIGN", "EQUAL", "NOT_EQUAL", "LESS_THAN",
        "GREATER_THAN", "LESS_EQUAL", "GREATER_EQUAL",
        "LOGICAL_AND", "LOGICAL_OR", "LOGICAL_NOT"
    ]


def test_separators():
    tokens = tokenize("; , ( ) { } [ ]")
    assert [t.type for t in tokens[:-1]] == [
        "SEMICOLON", "COMMA", "LPAREN", "RPAREN",
        "LBRACE", "RBRACE", "LBRACKET", "RBRACKET"
    ]


def test_string_literal():
    tokens = tokenize('"hello world"')
    assert tokens[0].type == "STRING"
    assert tokens[0].value == "hello world"


def test_string_escape_sequences():
    tokens = tokenize(r'"hello\nworld\t!"')
    assert tokens[0].value == "hello\nworld\t!"


def test_unterminated_string():
    with pytest.raises(LexerError, match="Unterminated string"):
        tokenize('"hello')


def test_invalid_escape_sequence():
    with pytest.raises(LexerError, match="Invalid escape sequence"):
        tokenize(r'"hello\q"')


def test_invalid_character():
    with pytest.raises(LexerError, match="Unexpected character"):
        tokenize("int x = 5; @")

    
def test_single_line_comment():
    tokens = tokenize("int x; // comment\nreturn x;")
    assert [t.type for t in tokens[:-1]] == [
        "INT", "IDENTIFIER", "SEMICOLON", "RETURN",
        "IDENTIFIER", "SEMICOLON"
    ]


def test_multi_line_comment():
    tokens = tokenize("int /* comment */ x;")
    assert [t.type for t in tokens[:-1]] == [
        "INT", "IDENTIFIER", "SEMICOLON"
    ]


def test_unterminated_multi_line_comment():
    with pytest.raises(LexerError, match="Unterminated comment"):
        tokenize("int x; /* unfinished")


def test_line_and_column_tracking():
    tokens = tokenize("int x;\nreturn x;")
    return_token = next(t for t in tokens if t.type == "RETURN")
    assert return_token.line == 2
    assert return_token.column == 1


def test_eof_token():
    tokens = tokenize("int x;")
    assert tokens[-1].type == "EOF"
    assert tokens[-1].value == ""


def test_empty_source():
    tokens = tokenize("")
    assert len(tokens) == 1
    assert tokens[0].type == "EOF"

