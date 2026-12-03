import pytest

from Src.ast_nodes import Assign, BinOp, Block, Empty, Num, Program, UnOp, Var
from Src.errors import SyntaxErrorP
from Src.lexer import tokenize
from Src.parser import Parser, parse


def parse_src(source):
    return parse(tokenize(source))


def test_parse_returns_program_with_block():
    program = parse_src("BEGIN x := 1 END.")
    assert isinstance(program, Program)
    assert isinstance(program.body, Block)
    assert len(program.body.statements) == 1
    assert isinstance(program.body.statements[0], Assign)


def test_assignment_fields():
    program = parse_src("BEGIN x := 42 END.")
    stmt = program.body.statements[0]
    assert stmt.name == "x"
    assert (stmt.name_line, stmt.name_col) == (1, 7)
    assert isinstance(stmt.expr, Num)
    assert stmt.expr.value == 42


def test_parse_keywords_case_insensitively():
    program = parse_src("begin x := 1 end.")
    assert isinstance(program.body, Block)
    assert program.body.statements[0].name == "x"


def test_parse_empty_block():
    program = parse_src("BEGIN END.")
    assert isinstance(program.body, Block)
    assert len(program.body.statements) == 1
    assert isinstance(program.body.statements[0], Empty)


def test_parse_trailing_semicolon():
    program = parse_src("BEGIN x := 1; END.")
    assert len(program.body.statements) == 2
    assert isinstance(program.body.statements[0], Assign)
    assert isinstance(program.body.statements[1], Empty)


def test_parse_multiple_empty_statements():
    program = parse_src("BEGIN ; ; END.")
    assert len(program.body.statements) == 3
    assert all(isinstance(stmt, Empty) for stmt in program.body.statements)


def test_parse_nested_blocks():
    program = parse_src("BEGIN BEGIN x := 1 END; y := 2 END.")
    outer = program.body.statements
    assert isinstance(outer[0], Block)
    assert isinstance(outer[0].statements[0], Assign)
    assert isinstance(outer[1], Assign)
    assert outer[1].name == "y"


def test_arithmetic_precedence():
    program = parse_src("BEGIN x := 1 + 2 * 3 END.")
    expr = program.body.statements[0].expr
    assert isinstance(expr, BinOp)
    assert expr.op == "+"
    assert isinstance(expr.left, Num) and expr.left.value == 1
    assert isinstance(expr.right, BinOp)
    assert expr.right.op == "*"
    assert expr.right.left.value == 2
    assert expr.right.right.value == 3


def test_multiplication_and_division_are_left_associative():
    program = parse_src("BEGIN x := 8 / 2 * 3 END.")
    expr = program.body.statements[0].expr
    assert expr.op == "*"
    assert isinstance(expr.left, BinOp) and expr.left.op == "/"
    assert expr.left.left.value == 8
    assert expr.left.right.value == 2
    assert expr.right.value == 3


def test_addition_and_subtraction_are_left_associative():
    program = parse_src("BEGIN x := 1 - 2 + 3 END.")
    expr = program.body.statements[0].expr
    assert expr.op == "+"
    assert isinstance(expr.left, BinOp) and expr.left.op == "-"
    assert expr.left.left.value == 1
    assert expr.left.right.value == 2
    assert expr.right.value == 3


def test_parentheses_change_precedence():
    program = parse_src("BEGIN x := (1 + 2) * 3 END.")
    expr = program.body.statements[0].expr
    assert expr.op == "*"
    assert isinstance(expr.left, BinOp) and expr.left.op == "+"
    assert expr.right.value == 3


def test_unary_minus():
    program = parse_src("BEGIN x := -3 END.")
    expr = program.body.statements[0].expr
    assert isinstance(expr, UnOp)
    assert expr.op == "-"
    assert isinstance(expr.operand, Num) and expr.operand.value == 3


def test_unary_plus():
    program = parse_src("BEGIN x := +3 END.")
    expr = program.body.statements[0].expr
    assert isinstance(expr, UnOp)
    assert expr.op == "+"
    assert expr.operand.value == 3


def test_chained_unary_operators():
    program = parse_src("BEGIN x := - -3 END.")
    expr = program.body.statements[0].expr
    assert isinstance(expr, UnOp) and expr.op == "-"
    assert isinstance(expr.operand, UnOp) and expr.operand.op == "-"
    assert expr.operand.operand.value == 3


def test_unary_binds_tighter_than_multiplication():
    program = parse_src("BEGIN x := -2 * 3 END.")
    expr = program.body.statements[0].expr
    assert expr.op == "*"
    assert isinstance(expr.left, UnOp)
    assert expr.right.value == 3


def test_variable_in_expression():
    program = parse_src("BEGIN x := y + 1 END.")
    expr = program.body.statements[0].expr
    assert isinstance(expr.left, Var)
    assert expr.left.name == "y"
    assert (expr.left.line, expr.left.col) == (1, 12)


def test_binop_stores_operator_position():
    program = parse_src("BEGIN x := 1 + 2 END.")
    expr = program.body.statements[0].expr
    assert (expr.line, expr.col) == (1, 14)


def test_unicode_is_rejected_by_lexer():
    from Src.errors import LexError

    with pytest.raises(LexError):
        parse_src("BEGIN x := 1 END. ъ")


def test_parser_peek_and_advance():
    parser = Parser(tokenize("x"))
    assert parser.peek().value == "x"
    assert parser.advance().value == "x"
    assert parser.peek().kind.name == "EOF"
    # EOF не сдвигает позицию
    assert parser.advance().kind.name == "EOF"
    assert parser.pos == 1


@pytest.mark.parametrize("source, message, line, col", [
    ("x := 1 .", "ожидалось 'BEGIN'", 1, 1),
    ("BEGIN a := 1", "ожидалось 'END'", 1, 13),
    ("BEGIN a := 1 END", "ожидалась '.'", 1, 17),
    ("BEGIN a := 1 END. x", "неожиданный токен после '.'", 1, 19),
    ("BEGIN a 1 END.", "ожидалось ':='", 1, 9),
    ("BEGIN a := END.", "ожидалось выражение", 1, 12),
    ("BEGIN a := (1 END.", "ожидалась ')'", 1, 15),
    ("BEGIN a := 1 b := 2 END.", "expected ';'", 1, 14),
    ("BEGIN a := 1 + END.", "ожидалось выражение", 1, 16),
])
def test_syntax_errors(source, message, line, col):
    with pytest.raises(SyntaxErrorP) as excinfo:
        parse_src(source)
    assert excinfo.value.message == message
    assert (excinfo.value.line, excinfo.value.col) == (line, col)


def test_ast_node_attributes():
    program = Program(Block([]))
    assert program.body.statements == []

    block = Block([Empty()])
    assert len(block.statements) == 1

    assign = Assign("x", 1, 2, Num(3))
    assert (assign.name, assign.name_line, assign.name_col) == ("x", 1, 2)

    binop = BinOp("+", Num(1), Num(2), 3, 4)
    assert (binop.op, binop.line, binop.col) == ("+", 3, 4)

    unop = UnOp("-", Num(1), 5, 6)
    assert (unop.op, unop.line, unop.col) == ("-", 5, 6)

    var = Var("v", 7, 8)
    assert (var.name, var.line, var.col) == ("v", 7, 8)
