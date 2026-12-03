import pytest

from Src.ast_nodes import Assign, BinOp, Block, Empty, Num, Program, UnOp, Var
from Src.errors import RuntimeErrorP
from Src.interpreter import Interpreter, Scope, interpret
from Src.lexer import tokenize
from Src.parser import parse


def run_src(source):
    return interpret(parse(tokenize(source)))


def eval_src(expression):
    return run_src(f"BEGIN result := {expression} END.")["result"]


def test_simple_assignment():
    assert run_src("BEGIN x := 42 END.") == {"x": 42}


def test_multiple_assignments():
    assert run_src("BEGIN a := 1; b := 2; c := 3 END.") == {
        "a": 1, "b": 2, "c": 3,
    }


@pytest.mark.parametrize("expression, expected", [
    ("1 + 2", 3),
    ("5 - 3", 2),
    ("4 * 3", 12),
    ("10 / 2", 5.0),
    ("10 / 4", 2.5),
    ("1 + 2 * 3", 7),
    ("(1 + 2) * 3", 9),
    ("10 - 2 - 3", 5),
    ("8 / 2 / 2", 2.0),
    ("-3", -3),
    ("+3", 3),
    ("- -3", 3),
    ("-(2 + 3)", -5),
    ("2.5 + 0.5", 3.0),
])
def test_arithmetic(expression, expected):
    assert eval_src(expression) == expected


def test_variable_is_used_in_expression():
    result = run_src("BEGIN a := 10; b := a * 2 + 1 END.")
    assert result == {"a": 10, "b": 21}


def test_assignment_can_reuse_same_variable():
    assert run_src("BEGIN a := 1; a := a + 1; a := a * 5 END.") == {"a": 10}


def test_input_example():
    source = """
    BEGIN
      y := 2;
      BEGIN
        a := 3;
        a := a;
        b := 10 + a + 10 * y / 4;
        c := a - b
      END;
      x := 11;
    END.
    """
    
    assert run_src(source) == {"y": 2, "x": 11}


def test_nested_block_sees_outer_variables():
    result = run_src("""
    BEGIN
      a := 1;
      BEGIN
        b := 2;
        a := a + b
      END
    END.
    """)
    assert result == {"a": 3}



def test_sibling_blocks_do_not_share_locals():
    with pytest.raises(RuntimeErrorP) as excinfo:
        run_src("BEGIN BEGIN b := 1 END; x := b END.")
    assert excinfo.value.message == "undefined variable 'b'"



def test_undefined_variable_error_position():
    with pytest.raises(RuntimeErrorP) as excinfo:
        run_src("BEGIN x := y END.")
    assert excinfo.value.message == "undefined variable 'y'"
    assert (excinfo.value.line, excinfo.value.col) == (1, 12)


def test_division_by_zero_error():
    with pytest.raises(RuntimeErrorP) as excinfo:
        run_src("BEGIN x := 1 / 0 END.")
    assert excinfo.value.message == "division by zero"
    assert (excinfo.value.line, excinfo.value.col) == (1, 14)




def test_scope_lookup():
    root = Scope()
    root.vars["a"] = 1
    child = Scope(parent=root)
    child.vars["b"] = 2
    grandchild = Scope(parent=child)

    assert root.lookup("a") is root
    assert child.lookup("a") is root
    assert grandchild.lookup("a") is root
    assert grandchild.lookup("b") is child
    assert grandchild.lookup("c") is None


def test_eval_expr_directly():
    interpreter = Interpreter()
    scope = Scope()
    scope.vars["x"] = 4
    node = BinOp("+", Var("x", 1, 1), Num(1), 1, 1)
    assert interpreter.eval_expr(node, scope) == 5


def test_unary_plus_eval():
    interpreter = Interpreter()
    assert interpreter.eval_expr(UnOp("+", Num(7), 1, 1), Scope()) == 7


def test_exec_statement_unknown_node_raises():
    interpreter = Interpreter()

    class Unknown:
        pass

    with pytest.raises(AssertionError, match="неизвестный оператор"):
        interpreter.exec_statement(Unknown(), Scope())


def test_eval_expr_unknown_node_raises():
    interpreter = Interpreter()

    class Unknown:
        pass

    with pytest.raises(AssertionError, match="неизвестный узел"):
        interpreter.eval_expr(Unknown(), Scope())


def test_eval_expr_unknown_operation_raises():
    interpreter = Interpreter()
    with pytest.raises(AssertionError, match="неизвестная операция"):
        interpreter.eval_expr(BinOp("%", Num(1), Num(2), 1, 1), Scope())
