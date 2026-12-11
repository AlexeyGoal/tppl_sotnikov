
from .errors import RuntimeErrorP
from .ast_nodes import (
    Program, Block, Assign, Empty, BinOp, UnOp, Num, Var,Print
)


class Scope:
    def __init__(self, parent=None):
        self.parent = parent
        self.vars = {}

    def lookup(self, name):
        scope = self
        while scope is not None:
            if name in scope.vars:
                return scope
            scope = scope.parent
        return None


class Interpreter:
    def __init__(self):
        self.root = None

    def run(self, program):
        self.root = Scope(parent=None)
        self.exec_block(program.body, self.root, is_root=True)
        return self.root.vars

    def exec_block(self, block, parent_scope, is_root=False):
        if is_root:
            scope = parent_scope 
        else:
            scope = Scope(parent=parent_scope)  
            
        for stmt in block.statements:
            self.exec_statement(stmt, scope)

    def exec_statement(self, stmt, scope):
        if isinstance(stmt, Empty):
            return
        if isinstance(stmt, Assign):
            value = self.eval_expr(stmt.expr, scope)
            found = scope.lookup(stmt.name)
            if found is not None:
                found.vars[stmt.name] = value
            else:
                scope.vars[stmt.name] = value
            return
        if isinstance(stmt, Block):
            self.exec_block(stmt, scope)
            return

        if isinstance(stmt, Print):
            value = self.eval_expr(stmt.expr,scope)
            print(value)
            return 
        raise AssertionError(f"неизвестный оператор: {stmt!r}")

    def eval_expr(self, node, scope):
        if isinstance(node, Num):
            return node.value

        if isinstance(node, Var):
            found = scope.lookup(node.name)
            if found is None:
                raise RuntimeErrorP(
                    node.line, node.col,
                    f"undefined variable '{node.name}'"
                )
            return found.vars[node.name]

        if isinstance(node, UnOp):
            v = self.eval_expr(node.operand, scope)
            if node.op == '+':
                return v
            return -v

        if isinstance(node, BinOp):
            left = self.eval_expr(node.left, scope)
            right = self.eval_expr(node.right, scope)
            op = node.op
            if op == '+':
                return left + right
            if op == '-':
                return left - right
            if op == '*':
                return left * right
            if op == '/':
                if right == 0:
                    raise RuntimeErrorP(node.line, node.col, "division by zero")
                return left / right

            if op == "%":
                if right == 0:
                    raise RuntimeErrorP(node.line, node.col, "division by zero")
                return left % right 

            raise AssertionError(f"неизвестная операция: {op}")

        raise AssertionError(f"неизвестный узел: {node!r}")


def interpret(program):
    return Interpreter().run(program)