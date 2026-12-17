"""Private Python projects. One namespace, import cache and PRNG per entrant.

The public deployment must additionally isolate the disposable simulation worker
at OS level. No database or session objects are supplied to a program.
"""

import ast
import builtins
import math
import random
import re
import sys
from types import SimpleNamespace

NAMES = (
    "abs all any bool dict enumerate filter float int len list map max min pow "
    "range reversed round set sorted str sum tuple zip"
).split()
MODULE = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{0,30}\.py\Z")
RESERVED = {"sys", "os", "math", "random", "builtins"}
MATH = SimpleNamespace(
    **{
        k: getattr(math, k)
        for k in (
            "acos asin atan atan2 ceil cos degrees dist e exp floor hypot isclose log pi radians "
            "sin sqrt tan tau trunc"
        ).split()
    }
)
ALLOWED = (
    ast.Module,
    ast.Assign,
    ast.AugAssign,
    ast.AnnAssign,
    ast.FunctionDef,
    ast.arguments,
    ast.arg,
    ast.Return,
    ast.If,
    ast.For,
    ast.While,
    ast.Break,
    ast.Continue,
    ast.Pass,
    ast.Expr,
    ast.Global,
    ast.Assert,
    ast.Name,
    ast.Attribute,
    ast.Subscript,
    ast.Slice,
    ast.Load,
    ast.Store,
    ast.Constant,
    ast.List,
    ast.Dict,
    ast.Set,
    ast.Tuple,
    ast.Call,
    ast.keyword,
    ast.ListComp,
    ast.DictComp,
    ast.SetComp,
    ast.GeneratorExp,
    ast.comprehension,
    ast.IfExp,
    ast.Compare,
    ast.cmpop,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.boolop,
    ast.unaryop,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.Import,
    ast.ImportFrom,
    ast.alias,
    ast.Lambda,
    ast.JoinedStr,
    ast.FormattedValue,
)


class Limit(Exception):
    pass


def validate_files(files):
    if not isinstance(files, dict) or len(files) > 16:
        raise ValueError("Bis zu 16 Dateien pro Projekt.")
    for name, code in files.items():
        if not MODULE.fullmatch(name) or name[:-3] in RESERVED:
            raise ValueError("Dateinamen wie navigation.py verwenden.")
        if not isinstance(code, str) or len(code) > 20000:
            raise ValueError("Maximal 20.000 Zeichen pro Datei.")
    if sum(map(len, files.values())) > 64000:
        raise ValueError("Das Projekt ist größer als 64.000 Zeichen.")


def compile_file(name, source):
    tree = ast.parse(source, name)
    for node in ast.walk(tree):
        bad = not isinstance(node, ALLOWED)
        if isinstance(node, ast.Attribute):
            bad |= node.attr.startswith("_") or node.attr in ("format", "format_map")
            bad |= not isinstance(node.ctx, ast.Load)
        if isinstance(node, ast.Name):
            bad |= node.id.startswith("__")
        if isinstance(node, ast.ImportFrom):
            bad |= bool(node.level)
        if isinstance(node, ast.FunctionDef):
            bad |= bool(node.decorator_list)
        if bad:
            raise SyntaxError(
                "Dieser Ausdruck ist im Bot nicht verfügbar.",
                (name, getattr(node, "lineno", 1), 0, ""),
            )
    return compile(tree, "bot/" + name, "exec")


def describe(value):
    if type(value) in (str, int, float, bool, list, tuple, dict, type(None)):
        if type(value) in (dict, list, tuple):
            if len(value) > 12:
                return f"{type(value).__name__} ({len(value)})"
            return str(
                [
                    describe(x)
                    for x in list(value)[:5]
                    if type(x) in (str, int, float, bool)
                ]
            )[:80]
        return str(value)[:80]
    return "…"


class Project:
    def __init__(self, files, seed, debug=False):
        validate_files(files)
        self.files = files
        self.cache = {}
        rng = random.Random(seed)
        self.modules = {
            "math": SimpleNamespace(**vars(MATH)),
            "random": SimpleNamespace(
                random=rng.random,
                choice=rng.choice,
                randint=rng.randint,
                uniform=rng.uniform,
                shuffle=rng.shuffle,
                randrange=rng.randrange,
            ),
        }
        self.safe = {key: getattr(builtins, key) for key in NAMES}
        self.safe.update(__import__=self.load, print=self.log)
        self.debug = debug
        self.trace = []
        self.line = None
        self.error = None
        self.started = False
        self.callback = None
        self.output = []

    def log(self, *args):
        if len(self.output) < 5:
            self.output.append(" ".join(describe(a) for a in args[:8])[:160])

    def load(self, name, globals=None, locals=None, fromlist=(), level=0):
        if name in self.modules:
            return self.modules[name]
        file = name + ".py"
        if file not in self.files or name == "main":
            raise ImportError("Unbekanntes Modul " + name)
        if name not in self.cache:
            self.cache[name] = self.execute(file)
        return self.cache[name]

    def execute(self, name):
        module = SimpleNamespace()
        env = vars(module)
        env.update(__builtins__=self.safe, __name__=name[:-3], robot=self.robot)
        exec(compile_file(name, self.files[name]), env)
        return module

    def watch(self, frame, event, arg):
        if not frame.f_code.co_filename.startswith("bot/"):
            return None
        if event == "line":
            self.left -= 1
            self.line = [frame.f_code.co_filename[4:], frame.f_lineno]
            if self.left < 0:
                raise Limit("Zu viele Schritte. Prüfe deine Schleife.")
            if self.debug and len(self.trace) < 500:
                names = {
                    k: describe(v)
                    for k, v in list(frame.f_locals.items())[:16]
                    if not k.startswith("_") and k != "robot" and not callable(v)
                }
                self.trace.append([*self.line, names])
        return self.watch

    def call(self, robot, required=True):
        if self.error:
            return
        self.robot = robot
        self.left = 4000
        self.output.clear()
        before = sys.gettrace()
        try:
            sys.settrace(self.watch)
            if not self.started:
                self.started = True
                self.main = self.execute("main.py")
                self.callback = getattr(self.main, "update", None)
                if required and not callable(self.callback):
                    raise ValueError(
                        "Schreibe def update(robot): und rücke die Befehle darunter ein."
                    )
            if self.callback:
                self.callback(robot)
        except Exception as exc:
            if isinstance(exc, SyntaxError):
                self.line = [
                    (exc.filename or "main.py").removeprefix("bot/"),
                    exc.lineno or 1,
                ]
            message = str(exc)[:180] or "Prüfung fehlgeschlagen."
            if isinstance(exc, NameError):
                message = f"Der Name {exc.name} fehlt. Prüfe die Schreibweise."
            elif isinstance(exc, IndentationError):
                message = "Prüfe die Einrückung. Ein Block beginnt vier Leerzeichen weiter rechts."
            elif isinstance(exc, AttributeError):
                message = f"Unbekannter Befehl: {exc.name}. Schau im Handbuch nach."
            elif isinstance(exc, ZeroDivisionError):
                message = "Durch null teilen geht nicht."
            elif isinstance(exc, SyntaxError) and exc.msg == "invalid syntax":
                message = "Python versteht diese Zeile nicht. Prüfe Klammern und Doppelpunkte."
            self.error = dict(at=self.line, message=message)
        finally:
            sys.settrace(before)
