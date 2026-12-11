class Node:
    pass


class Print(Node):
    def __init__(self,expr,line,col):
        self.expr = expr 
        self.line = line
        self.col = col 

class Program(Node):
    def __init__(self, body):
        self.body = body


class Block(Node):
    """complex_statement: BEGIN statement_list END"""
    def __init__(self, statements):
        self.statements = statements


class Assign(Node):
    def __init__(self, name, name_line, name_col, expr):
        self.name = name
        self.name_line = name_line
        self.name_col = name_col
        self.expr = expr


class Empty(Node):
    pass


class BinOp(Node):
    def __init__(self, op, left, right, line, col):
        self.op = op
        self.left = left
        self.right = right
        self.line = line
        self.col = col


class UnOp(Node):
    def __init__(self, op, operand, line, col):
        self.op = op
        self.operand = operand
        self.line = line
        self.col = col


class Num(Node):
    def __init__(self, value):
        self.value = value


class Var(Node):
    def __init__(self, name, line, col):
        self.name = name
        self.line = line
        self.col = col