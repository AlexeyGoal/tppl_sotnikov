"""Синтаксический анализатор методом рекурсивного спуска."""

from .errors import SyntaxErrorP
from .lexer import TokKind
from .ast_nodes import (
    Program, Block, Assign, Empty, BinOp, UnOp, Num, Var, Print
)


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        if tok.kind != TokKind.EOF:
            self.pos += 1
        return tok

    def expect(self, kind, msg):
        tok = self.peek()
        if tok.kind != kind:
            raise SyntaxErrorP(tok.line, tok.col, msg)
        return self.advance()

    # program ::= complex_statement DOT
    def parse_program(self):
        body = self.parse_complex_statement()
        self.expect(TokKind.DOT, "ожидалась '.'")
        if self.peek().kind != TokKind.EOF:
            tok = self.peek()
            raise SyntaxErrorP(tok.line, tok.col, "неожиданный токен после '.'")
        return Program(body)

    # complex_statement ::= BEGIN statement_list END
    def parse_complex_statement(self):
        self.expect(TokKind.BEGIN, "ожидалось 'BEGIN'")
        statements = self.parse_statement_list()
        self.expect(TokKind.END, "ожидалось 'END'")
        return Block(statements)

    # statement_list ::= statement { SEMI statement }
    def parse_statement_list(self):
        statements = [self.parse_statement()]
        while self.peek().kind == TokKind.SEMI:
            self.advance()
            statements.append(self.parse_statement())
        
        
        tok = self.peek()
        if tok.kind not in (TokKind.END, TokKind.EOF):
            raise SyntaxErrorP(tok.line, tok.col, "expected ';'")
            
        return statements

    # statement ::= complex_statement | assignment | empty
    def parse_statement(self):
        tok = self.peek()
        if tok.kind == TokKind.BEGIN:
            return self.parse_complex_statement()

        if tok.kind == TokKind.PRINT:
            return self.parse_print()

        if tok.kind == TokKind.ID:
            return self.parse_assignment()
        # empty (пустой оператор)
        return Empty()


    def parse_print(self):
        tok = self.expect(TokKind.PRINT, "ожидался print")
        expr = self.parse_expr()
        return Print(expr, tok.line, tok.col)

    # assignment ::= variable ASSIGN expr
    def parse_assignment(self):
        name_tok = self.expect(TokKind.ID, "ожидался идентификатор")
        self.expect(TokKind.ASSIGN, "ожидалось ':='")
        expr = self.parse_expr()
        return Assign(name_tok.value, name_tok.line, name_tok.col, expr)

    # expr ::= term { ( '+' | '-' ) term }
    def parse_expr(self):
        node = self.parse_term()
        while self.peek().kind in (TokKind.PLUS, TokKind.MINUS):
            op_tok = self.advance()
            right = self.parse_term()
            op = '+' if op_tok.kind == TokKind.PLUS else '-'
            node = BinOp(op, node, right, op_tok.line, op_tok.col)
        return node

    # term ::= factor { ( '*' | '/' ) factor }
    def parse_term(self):
        node = self.parse_factor()
        while self.peek().kind in (TokKind.MUL, TokKind.DIV, TokKind.MOD):
            op_tok = self.advance()
            right = self.parse_factor()
            if op_tok.kind == TokKind.MOD:
                op = "%"
            if op_tok.kind == TokKind.MUL:
                op = "*"
            if op_tok.kind == TokKind.DIV:
                op = "/"
           
            node = BinOp(op, node, right, op_tok.line, op_tok.col)
        return node

    # factor ::= ( '+' | '-' ) factor | NUMBER | LPAREN expr RPAREN | variable
    def parse_factor(self):
        tok = self.peek()
        if tok.kind in (TokKind.PLUS, TokKind.MINUS):
            self.advance()
            operand = self.parse_factor()
            op = '+' if tok.kind == TokKind.PLUS else '-'
            return UnOp(op, operand, tok.line, tok.col)
        if tok.kind == TokKind.NUMBER:
            self.advance()
            return Num(tok.value)
        if tok.kind == TokKind.LPAREN:
            self.advance()
            expr = self.parse_expr()
            self.expect(TokKind.RPAREN, "ожидалась ')'")
            return expr
        if tok.kind == TokKind.ID:
            self.advance()
            return Var(tok.value, tok.line, tok.col)
        raise SyntaxErrorP(tok.line, tok.col, "ожидалось выражение")


def parse(tokens):
    return Parser(tokens).parse_program()