# ===================== TYPE CONSTANTS =====================

TYPE_INT = "int"
TYPE_STRING = "str"
TYPE_BOOL = "bool"
TYPE_VOID = "void"


# ===================== TYPE ENVIRONMENT =====================

class TypeEnvironment:
    def __init__(self):
        self.types = {}

    def store_type(self, name, t):
        self.types[name] = t

    def get_type(self, name):
        return self.types.get(name, TYPE_INT)


# ===================== AST NODES =====================

class Number:
    def __init__(self, value):
        self.value = value

    def compile(self, code):
        code.append(("PUSH_CONST", self.value))

    def type_check(self, env):
        return TYPE_INT


class StringLiteral:
    def __init__(self, value):
        self.value = value

    def compile(self, code):
        code.append(("PUSH_CONST", self.value))

    def type_check(self, env):
        return TYPE_STRING


class Variable:
    def __init__(self, name):
        self.name = name

    def compile(self, code):
        code.append(("LOAD_VAR", self.name))

    def type_check(self, env):
        return env.get_type(self.name)


class UnaryOp:
    def __init__(self, op, expr):
        self.op = op
        self.expr = expr

    def compile(self, code):
        self.expr.compile(code)
        code.append(("UNARY_NEG",))

    def type_check(self, env):
        if self.expr.type_check(env) != TYPE_INT:
            raise TypeError("Unary '-' requires INT")
        return TYPE_INT


class BinOp:
    def __init__(self, op, left, right):
        self.op = op
        self.left = left
        self.right = right

    def compile(self, code):
        self.left.compile(code)
        self.right.compile(code)
        ops = {
            "+": "ADD", "-": "SUB",
            "*": "MUL", "/": "DIV",
            "==": "EQ", "!=": "NE",
            "<": "LT", ">": "GT",
            "<=": "LE", ">=": "GE"
        }
        code.append((ops[self.op],))

    def type_check(self, env):
        lt = self.left.type_check(env)
        rt = self.right.type_check(env)

        if self.op in ("+", "-", "*", "/"):
            if lt != TYPE_INT or rt != TYPE_INT:
                raise TypeError("Arithmetic requires INT operands")
            return TYPE_INT

        if lt != rt:
            raise TypeError("Comparison requires same types")

        return TYPE_BOOL


# ===================== STATEMENTS =====================

class PrintStatement:
    def __init__(self, expr):
        self.expr = expr

    def compile(self, code):
        self.expr.compile(code)
        code.append(("PRINT",))

    def type_check(self, env):
        self.expr.type_check(env)
        return TYPE_VOID


class AssignStatement:
    def __init__(self, name, expr):
        self.name = name
        self.expr = expr

    def compile(self, code):
        self.expr.compile(code)
        code.append(("STORE_VAR", self.name))

    def type_check(self, env):
        env.store_type(self.name, self.expr.type_check(env))
        return TYPE_VOID


class IfStatement:
    def __init__(self, cond):
        self.condition = cond
        self.then_body = []

    def compile(self, code):
        self.condition.compile(code)
        jmp_false = len(code)
        code.append(("JMP_IF_FALSE", None))

        for s in self.then_body:
            s.compile(code)

        code[jmp_false] = ("JMP_IF_FALSE", len(code))

    def type_check(self, env):
        t = self.condition.type_check(env)
        if t not in (TYPE_BOOL, TYPE_INT):   # ✅ FIX
            raise TypeError("If condition must be BOOLEAN or INT")
        for s in self.then_body:
            s.type_check(env)
        return TYPE_VOID


class WhileStatement:
    def __init__(self, cond):
        self.condition = cond
        self.body = []

    def compile(self, code):
        start = len(code)
        self.condition.compile(code)
        jmp_false = len(code)
        code.append(("JMP_IF_FALSE", None))

        for s in self.body:
            s.compile(code)

        code.append(("JMP", start))
        code[jmp_false] = ("JMP_IF_FALSE", len(code))

    def type_check(self, env):
        t = self.condition.type_check(env)
        if t not in (TYPE_BOOL, TYPE_INT):   # ✅ FIX
            raise TypeError("While condition must be BOOLEAN or INT")
        for s in self.body:
            s.type_check(env)
        return TYPE_VOID


# ===================== LR(1) TABLE =====================

ACTION = {
    (0,'NUM'):('s',5),(0,'ID'):('s',6),(0,'STR'):('s',7),
    (1,'+'):('s',8),(1,'-'):('s',8),(1,'$'):('acc',),
    (2,'+'):('r',2),(2,'-'):('r',2),(2,'*'):('s',9),(2,'/'):('s',9),(2,'$'):('r',2),
    (3,'+'):('r',4),(3,'-'):('r',4),(3,'*'):('r',4),(3,'/'):('r',4),(3,'$'):('r',4),
    (5,'+'):('r',5),(5,'-'):('r',5),(5,'*'):('r',5),(5,'/'):('r',5),(5,'$'):('r',5),
    (6,'+'):('r',6),(6,'-'):('r',6),(6,'*'):('r',6),(6,'/'):('r',6),(6,'$'):('r',6),
    (7,'+'):('r',7),(7,'-'):('r',7),(7,'*'):('r',7),(7,'/'):('r',7),(7,'$'):('r',7),
    (8,'NUM'):('s',5),(8,'ID'):('s',6),(8,'STR'):('s',7),
    (9,'NUM'):('s',5),(9,'ID'):('s',6),(9,'STR'):('s',7),
    (10,'+'):('r',1),(10,'-'):('r',1),(10,'*'):('s',9),(10,'/'):('s',9),(10,'$'):('r',1),
    (11,'+'):('r',3),(11,'-'):('r',3),(11,'*'):('r',3),(11,'/'):('r',3),(11,'$'):('r',3)
}

GOTO = {
    (0,'E'):1,(0,'T'):2,(0,'F'):3,
    (8,'T'):10,(8,'F'):3,
    (9,'F'):11
}

RULES = {
    1:("E",3), 2:("E",1),
    3:("T",3), 4:("T",1),
    5:("F",1), 6:("F",1), 7:("F",1)
}


# ===================== TOKENIZER =====================

def tokenize(expr):
    i, tokens = 0, []
    while i < len(expr):
        if expr[i].isspace():
            i += 1
        elif expr[i].isdigit():
            j = i
            while j < len(expr) and expr[j].isdigit():
                j += 1
            tokens.append(("NUM", int(expr[i:j])))
            i = j
        elif expr[i].isalpha() or expr[i] == "_":
            j = i
            while j < len(expr) and (expr[j].isalnum() or expr[j] == "_"):
                j += 1
            tokens.append(("ID", expr[i:j]))
            i = j
        elif expr[i] == '"':
            j = i + 1
            while j < len(expr) and expr[j] != '"':
                j += 1
            tokens.append(("STR", expr[i+1:j]))
            i = j + 1
        else:
            tokens.append((expr[i], None))
            i += 1
    tokens.append(("$", None))
    return tokens


# ===================== LR PARSER =====================
def parse_expression(expr):
    tokens = tokenize(expr)
    state_stack = [0]
    value_stack = []
    i = 0

    while True:
        state = state_stack[-1]
        tok, val = tokens[i]

        action = ACTION.get((state, tok))
        if not action:
            raise SyntaxError("LR(1) syntax error")

        # ================= SHIFT =================
        if action[0] == 's':
            state_stack.append(action[1])

            if tok == "NUM":
                value_stack.append(Number(val))
            elif tok == "ID":
                value_stack.append(Variable(val))
            elif tok == "STR":
                value_stack.append(StringLiteral(val))
            elif tok in ("+", "-", "*", "/"):
                value_stack.append(tok)   # store operator

            i += 1

        # ================= REDUCE =================
        elif action[0] == 'r':
            lhs, size = RULES[action[1]]

            rhs = value_stack[-size:]
            value_stack = value_stack[:-size]
            state_stack = state_stack[:-size]

            if size == 3:
                node = BinOp(rhs[1], rhs[0], rhs[2])
            else:
                node = rhs[0]

            goto_state = GOTO.get((state_stack[-1], lhs))
            if goto_state is None:
                raise SyntaxError("LR(1) goto error")

            state_stack.append(goto_state)
            value_stack.append(node)

        # ================= ACCEPT =================
        else:
            return value_stack[0]



# ===================== VIRTUAL MACHINE =====================

class VirtualMachine:
    def __init__(self, code):
        self.code, self.stack, self.env, self.pc = code, [], {}, 0

    def run(self):
        while self.pc < len(self.code):
            instr = self.code[self.pc]
            self.pc += 1
            op = instr[0]

            if op == "PUSH_CONST": self.stack.append(instr[1])
            elif op == "LOAD_VAR": self.stack.append(self.env.get(instr[1], 0))
            elif op == "STORE_VAR": self.env[instr[1]] = self.stack.pop()
            elif op == "ADD": b,a = self.stack.pop(), self.stack.pop(); self.stack.append(a+b)
            elif op == "SUB": b,a = self.stack.pop(), self.stack.pop(); self.stack.append(a-b)
            elif op == "MUL": b,a = self.stack.pop(), self.stack.pop(); self.stack.append(a*b)
            elif op == "DIV": b,a = self.stack.pop(), self.stack.pop(); self.stack.append(a/b)
            elif op == "PRINT": print(self.stack.pop())
            elif op == "JMP": self.pc = instr[1]
            elif op == "JMP_IF_FALSE":
                if not self.stack.pop():
                    self.pc = instr[1]


# ===================== REPL =====================

def run_compiler():
    ast, stack = [], []
    print("Portugol Compiler with LR(1) Parser (Ctrl+D to run)")

    while True:
        try:
            line = input(">>> ").strip()
        except EOFError:
            break

        if not line: continue

        if line == "fim":
            block = stack.pop()
            if stack:
                stack[-1].body.append(block)
            else:
                ast.append(block)
            continue

        if line.startswith("enquanto "):
            stack.append(WhileStatement(parse_expression(line[9:])))
            continue

        if line.startswith("imprimir "):
            stmt = PrintStatement(parse_expression(line[9:]))
        elif "=" in line:
            n,e = line.split("=",1)
            stmt = AssignStatement(n.strip(), parse_expression(e))
        else:
            continue

        if stack:
            stack[-1].body.append(stmt)
        else:
            ast.append(stmt)

    env = TypeEnvironment()
    for s in ast:
        s.type_check(env)

    code = []
    for s in ast:
        s.compile(code)

    VirtualMachine(code).run()


if __name__ == "__main__":
    run_compiler()
