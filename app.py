"""
Mini Compiler Web App — Flask Backend
"""

from flask import Flask, request, jsonify, render_template
import json

app = Flask(__name__)

# ─────────────────────────────────────────────────────────────
# TOKEN TYPES
# ─────────────────────────────────────────────────────────────
TT_INT    = 'INT'
TT_FLOAT  = 'FLOAT'
TT_IDENT  = 'IDENTIFIER'
TT_PLUS   = 'PLUS'
TT_MINUS  = 'MINUS'
TT_MUL    = 'MUL'
TT_DIV    = 'DIV'
TT_LPAREN = 'LPAREN'
TT_RPAREN = 'RPAREN'
TT_ASSIGN = 'ASSIGN'
TT_EOF    = 'EOF'

class Token:
    def __init__(self, type_, value):
        self.type  = type_
        self.value = value
    def __repr__(self):
        return f"Token({self.type}, {self.value!r})"

# ─────────────────────────────────────────────────────────────
# PHASE 1 — LEXER
# ─────────────────────────────────────────────────────────────
class Lexer:
    def __init__(self, text):
        self.text = text
        self.pos  = 0

    def error(self, ch):
        raise SyntaxError(f"Illegal character: '{ch}'")

    def advance(self): self.pos += 1
    def peek(self): return self.text[self.pos] if self.pos < len(self.text) else None

    def skip_whitespace(self):
        while self.peek() and self.peek().isspace(): self.advance()

    def read_number(self):
        num, dot = "", False
        while self.peek() and (self.peek().isdigit() or self.peek() == '.'):
            if self.peek() == '.':
                if dot: break
                dot = True
            num += self.peek(); self.advance()
        return Token(TT_FLOAT, float(num)) if dot else Token(TT_INT, int(num))

    def read_ident(self):
        ident = ""
        while self.peek() and (self.peek().isalnum() or self.peek() == '_'):
            ident += self.peek(); self.advance()
        return Token(TT_IDENT, ident)

    def tokenize(self):
        tokens = []
        while self.peek():
            ch = self.peek()
            if   ch.isspace():              self.skip_whitespace()
            elif ch.isdigit() or ch == '.': tokens.append(self.read_number())
            elif ch.isalpha() or ch == '_': tokens.append(self.read_ident())
            elif ch == '+': tokens.append(Token(TT_PLUS,   '+')); self.advance()
            elif ch == '-': tokens.append(Token(TT_MINUS,  '-')); self.advance()
            elif ch == '*': tokens.append(Token(TT_MUL,    '*')); self.advance()
            elif ch == '/': tokens.append(Token(TT_DIV,    '/')); self.advance()
            elif ch == '(': tokens.append(Token(TT_LPAREN, '(')); self.advance()
            elif ch == ')': tokens.append(Token(TT_RPAREN, ')')); self.advance()
            elif ch == '=': tokens.append(Token(TT_ASSIGN, '=')); self.advance()
            else: self.error(ch)
        tokens.append(Token(TT_EOF, None))
        return tokens

# ─────────────────────────────────────────────────────────────
# PHASE 2 — PARSER → AST
# ─────────────────────────────────────────────────────────────
class ASTNode: pass

class NumberNode(ASTNode):
    def __init__(self, tok): self.tok = tok
    def __repr__(self): return f"Num({self.tok.value})"

class IdentNode(ASTNode):
    def __init__(self, tok): self.tok = tok
    def __repr__(self): return f"Var({self.tok.value})"

class BinOpNode(ASTNode):
    def __init__(self, left, op, right): self.left, self.op, self.right = left, op, right
    def __repr__(self): return f"({self.left} {self.op.value} {self.right})"

class AssignNode(ASTNode):
    def __init__(self, name, expr): self.name, self.expr = name, expr
    def __repr__(self): return f"Assign({self.name} = {self.expr})"

class Parser:
    def __init__(self, tokens): self.tokens = tokens; self.pos = 0
    def current(self): return self.tokens[self.pos]
    def eat(self, tt):
        if self.current().type != tt:
            raise SyntaxError(f"Expected {tt} but got {self.current().type} ('{self.current().value}')")
        tok = self.current(); self.pos += 1; return tok
    def parse(self):
        if (self.current().type == TT_IDENT
                and self.pos + 1 < len(self.tokens)
                and self.tokens[self.pos + 1].type == TT_ASSIGN):
            node = self.assignment()
        else:
            node = self.expr()
        self.eat(TT_EOF); return node
    def assignment(self):
        name = self.eat(TT_IDENT).value; self.eat(TT_ASSIGN); return AssignNode(name, self.expr())
    def expr(self):
        node = self.term()
        while self.current().type in (TT_PLUS, TT_MINUS):
            op = self.eat(self.current().type); node = BinOpNode(node, op, self.term())
        return node
    def term(self):
        node = self.factor()
        while self.current().type in (TT_MUL, TT_DIV):
            op = self.eat(self.current().type); node = BinOpNode(node, op, self.factor())
        return node
    def factor(self):
        tok = self.current()
        if tok.type in (TT_INT, TT_FLOAT): self.eat(tok.type); return NumberNode(tok)
        elif tok.type == TT_IDENT:         self.eat(TT_IDENT); return IdentNode(tok)
        elif tok.type == TT_LPAREN:
            self.eat(TT_LPAREN); node = self.expr(); self.eat(TT_RPAREN); return node
        else:
            raise SyntaxError(f"Unexpected token: {tok.type} ('{tok.value}')")

# ─────────────────────────────────────────────────────────────
# PHASE 3 — SEMANTIC ANALYSIS
# ─────────────────────────────────────────────────────────────
class SemanticAnalyzer:
    def __init__(self, pre_declared=None):
        self.symbol_table = dict(pre_declared or {})
    def analyse(self, node):
        if isinstance(node, AssignNode):
            self.analyse(node.expr); self.symbol_table[node.name] = 'number'
        elif isinstance(node, BinOpNode):
            self.analyse(node.left); self.analyse(node.right)
            if node.op.type == TT_DIV and isinstance(node.right, NumberNode) and node.right.tok.value == 0:
                raise ZeroDivisionError("Division by zero detected.")
        elif isinstance(node, IdentNode):
            if node.tok.value not in self.symbol_table:
                raise NameError(f"Variable '{node.tok.value}' used before declaration.")

# ─────────────────────────────────────────────────────────────
# PHASE 4 — INTERMEDIATE CODE GENERATION
# ─────────────────────────────────────────────────────────────
class ICGGenerator:
    def __init__(self): self.temp_count = 0; self.instructions = []
    def new_temp(self): self.temp_count += 1; return f"t{self.temp_count}"
    def generate(self, node):
        if isinstance(node, AssignNode):
            rhs = self.generate(node.expr)
            self.instructions.append((node.name, '=', rhs, '')); return node.name
        elif isinstance(node, NumberNode): return str(node.tok.value)
        elif isinstance(node, IdentNode):  return node.tok.value
        elif isinstance(node, BinOpNode):
            l = self.generate(node.left); r = self.generate(node.right)
            tmp = self.new_temp(); self.instructions.append((tmp, node.op.value, l, r)); return tmp
    def as_lines(self):
        out = []
        for (res, op, a1, a2) in self.instructions:
            out.append(f"{res} = {a1}" if op == '=' else f"{res} = {a1} {op} {a2}")
        return out

# ─────────────────────────────────────────────────────────────
# PHASE 5 — OPTIMIZER
# ─────────────────────────────────────────────────────────────
_OPS = {'+': lambda a,b: a+b, '-': lambda a,b: a-b, '*': lambda a,b: a*b, '/': lambda a,b: a/b}
def _is_num(s):
    try: float(s); return True
    except: return False

class Optimizer:
    def optimize(self, instructions):
        folded, value_map = [], {}
        for (res, op, a1, a2) in instructions:
            a1r = value_map.get(a1, a1); a2r = value_map.get(a2, a2) if a2 else a2
            if op != '=' and _is_num(a1r) and _is_num(a2r):
                c = _OPS[op](float(a1r), float(a2r))
                c = int(c) if c == int(c) else c
                value_map[res] = str(c); folded.append((res, '=', str(c), ''))
            else:
                folded.append((res, op, a1r, a2r))
        return folded
    def as_lines(self, instructions):
        out = []
        for (res, op, a1, a2) in instructions:
            out.append(f"{res} = {a1}" if op == '=' else f"{res} = {a1} {op} {a2}")
        return out

# ─────────────────────────────────────────────────────────────
# PHASE 6 — TARGET CODE GENERATOR
# ─────────────────────────────────────────────────────────────
class TargetCodeGenerator:
    OP_MAP = {'+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV'}
    def generate(self, instructions):
        asm = []
        for (res, op, a1, a2) in instructions:
            if op == '=':
                asm.append(f"LOADI R0, {a1}" if _is_num(a1) else f"LOAD  R0, {a1}")
                asm.append(f"STORE {res}, R0")
            else:
                asm.append(f"LOADI R0, {a1}" if _is_num(a1) else f"LOAD  R0, {a1}")
                asm.append(f"LOADI R1, {a2}" if _is_num(a2) else f"LOAD  R1, {a2}")
                asm.append(f"{self.OP_MAP[op]:<5} R0, R0, R1")
                asm.append(f"STORE {res}, R0")
        return asm

# ─────────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/compile', methods=['POST'])
def compile_expr():
    data   = request.get_json()
    source = (data.get('expression') or '').strip()
    syms   = data.get('symbol_table') or {}

    result = {'success': False, 'phases': {}, 'error': None, 'symbol_table': {}}

    # Phase 1 — Lexical
    try:
        lexer  = Lexer(source)
        tokens = lexer.tokenize()
        result['phases']['lexical'] = [
            {'type': t.type, 'value': str(t.value)} for t in tokens if t.type != TT_EOF
        ]
    except SyntaxError as e:
        result['error'] = {'phase': 'Lexical Analysis', 'message': str(e)}
        return jsonify(result)

    # Phase 2 — Syntax
    try:
        parser = Parser(list(tokens))
        ast    = parser.parse()
        result['phases']['syntax'] = str(ast)
    except SyntaxError as e:
        result['error'] = {'phase': 'Syntax Analysis', 'message': str(e)}
        return jsonify(result)

    # Phase 3 — Semantic
    try:
        sem = SemanticAnalyzer(pre_declared=syms)
        sem.analyse(ast)
        result['phases']['semantic'] = {'passed': True, 'symbol_table': sem.symbol_table}
        result['symbol_table'] = sem.symbol_table
    except (NameError, ZeroDivisionError) as e:
        result['error'] = {'phase': 'Semantic Analysis', 'message': str(e)}
        return jsonify(result)

    # Phase 4 — ICG
    icg = ICGGenerator()
    icg.generate(ast)
    result['phases']['intermediate'] = icg.as_lines()

    # Phase 5 — Optimize
    opt      = Optimizer()
    opt_instr = opt.optimize(icg.instructions)
    result['phases']['optimized'] = opt.as_lines(opt_instr)

    # Phase 6 — Target
    tcg = TargetCodeGenerator()
    result['phases']['target'] = tcg.generate(opt_instr)

    result['success'] = True
    return jsonify(result)

if __name__ == '__main__':
    app.run(debug=True, port=5050)