"""Find functions in source text: their names, lengths, parameters, and bodies.

Python is parsed. For other languages this blanks out strings and comments and then matches brackets,
which is enough for a flag that a person or agent reads."""
from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import takewhile

MIN_TOKENS = 12
FUZZY_TOKENS = 30
FUZZY_MATCH = 0.8

FAMILY = {"tsx": "ts", "js": "ts", "jsx": "ts", "mjs": "ts", "cjs": "ts", "mts": "ts", "cts": "ts"}
# Names that frameworks expect many files to define.
COMMON = {
    "main", "init", "setup", "teardown", "handler", "handle", "render", "constructor", "default",
    "test", "run", "new", "New", "String", "Error", "ServeHTTP", "toString", "get", "set", "load",
    "GET", "POST", "PUT", "PATCH", "DELETE", "loader", "action", "Page", "Layout", "middleware",
    "config", "up", "down", "__init__", "__str__", "__repr__",
}
KEYWORDS = {
    "return", "if", "else", "elif", "for", "while", "def", "func", "fn", "function", "const", "let", "var",
    "await", "async", "try", "except", "catch", "finally", "raise", "throw", "new", "in", "of", "not", "and",
    "or", "is", "None", "nil", "null", "undefined", "true", "false", "True", "False", "yield", "with", "as",
    "break", "continue", "switch", "case", "default", "struct", "type", "interface", "lambda", "pass",
    "range", "defer", "go", "match", "impl", "mut", "typeof", "instanceof", "delete", "void",
    "fun", "val", "when", "object", "suspend", "override", "private", "internal", "companion", "init",
}

# Where a function starts, up to its name. A match counts only when parameters and a body follow.
_JAVA = r"^[ \t]+(?:(?:public|private|protected|internal|static|final|abstract|synchronized|async|override|virtual)\s+)+[\w<>\[\],.? ]+?\s(?P<name>\w+)(?=[ \t]*\()"
STARTS = {
    "ts": r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\*?\s+(?P<name>\w+)"
          r"|^(?:export\s+)?(?:const|let)\s+(?P<arrow>\w+)\s*(?::[^=\n]+)?=\s*(?:async\s+|async(?=\())?(?:function\*?\s*\w*\s*)?"
          r"|^[ \t]+(?:(?:public|private|protected|static|async|override|get|set)\s+)*\*?(?P<method>#?(?!(?:if|for|while|switch|catch|with|function|return|await)\b)\w+)",
    "kt": r"^[ \t]*(?:@\w+\s+)*(?:\w+[ \t]+)*?fun\s+(?:<[^>\n]+>\s+)?(?:[\w.<>?, *]+\.)?(?P<name>\w+)",
    "go": r"^func\s+(?:\([^)\n]*\)\s*)?(?P<name>\w+)(?:\[[^\]\n]*\])?",
    "rs": r"^[ \t]*(?:pub(?:\([^)\n]*\))?\s+)?(?:(?:async|const|unsafe|extern\s+\S*)\s+)*fn\s+(?P<name>\w+)",
    "swift": r"^[ \t]*(?:@\w+\s+)*(?:\w+[ \t]+)*?func\s+(?P<name>\w+)",
    "java": _JAVA,
    "cs": _JAVA,
}
STARTS = {family: re.compile(pattern, re.M) for family, pattern in STARTS.items()}

# Top-level definitions only: methods and local closures legitimately share names.
DEFINITION = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:pub(?:\([^)]*\))?\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:function\*?\s+(\w+)|def\s+(\w+)|class\s+(\w+)|fn\s+(\w+)|func\s+(\w+)"
    r"|(?:const|let)\s+(\w+)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*(?::[^=]+)?=>|\w+\s*=>|\($))"
)
KOTLIN_TOP = re.compile(r"^(?:\w+\s+)*?(?:fun\s+(?:<[^>]+>\s+)?(?:[\w<>?]+\.)?(\w+)\s*\(|(?:class|object)\s+(\w+))")
KOTLIN_PRIVATE = re.compile(r"^\s+(?:\w+\s+)*?(?:private|internal)\s+(?:\w+\s+)*?fun\s+(?:<[^>]+>\s+)?(?:[\w<>?]+\.)?(\w+)\s*\(")

_STRING = r'"""[\s\S]*?"""|"(?:[^"\\\n]|\\.)*"'
_COMMENT = r"/\*[\s\S]*?\*/|//[^\n]*"
_QUOTED = r"'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`"
_REGEX = r"(?<=[(\[=,:!&|?;])\s*/(?![*/])(?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/"
OPAQUE = {
    "rs": re.compile(rf"{_COMMENT}|{_STRING}|'(?:[^'\\\n]|\\[^\n]{{1,8}}?)'"),  # 'a is a lifetime, 'a' is a character
    "ts": re.compile(rf"{_COMMENT}|{_STRING}|{_QUOTED}|{_REGEX}"),
}
OPAQUE_DEFAULT = re.compile(rf"{_COMMENT}|{_STRING}|{_QUOTED}")
COMMENTS = re.compile(rf"(?P<keep>{_STRING}|{_QUOTED})|{_COMMENT}")
TOKEN = re.compile(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`[^`]*`|\S")
SELF = re.compile(r"^(?:&\s*)?(?:'\w+\s+)?(?:mut\s+)?self\b")
CLOSER = {"(": ")", "[": "]", "{": "}"}


@dataclass(frozen=True)
class Function:
    path: str
    name: str
    lines: int
    params: int
    body: tuple[str, ...]  # normalized, so a copy with renamed variables still matches


def family(path: str) -> str:
    """Compare names and bodies only within one language family."""
    ext = path.rpartition(".")[2] if "." in path.rpartition("/")[2] else ""
    return FAMILY.get(ext, ext)


def functions(path: str, text: str) -> list[Function]:
    """Functions and methods. One nested inside another counts as part of it."""
    lang = family(path)
    if lang == "py":
        return list(python_functions(path, text))
    return list(bracket_functions(path, text, lang)) if lang in STARTS else []


def python_functions(path: str, text: str) -> Iterator[Function]:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return
    lines = text.splitlines()
    scopes = [("", tree.body), *((f"{node.name}.", node.body) for node in tree.body if isinstance(node, ast.ClassDef))]
    for prefix, nodes in scopes:
        for node in nodes:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            args = node.args
            names = [arg.arg for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg] if arg]
            start = node.body[1].lineno if ast.get_docstring(node) and len(node.body) > 1 else node.body[0].lineno
            body = re.sub(r"(?m)#.*$", "", "\n".join(lines[start - 1:node.end_lineno]))
            yield Function(path, prefix + node.name, node.end_lineno - node.lineno + 1,
                           len([name for name in names if name not in ("self", "cls")]), normalize(body))


def bracket_functions(path: str, text: str, lang: str) -> Iterator[Function]:
    code = OPAQUE.get(lang, OPAQUE_DEFAULT).sub(blank, text)
    done = 0
    for match in STARTS[lang].finditer(code):
        if match.start() < done:
            continue  # nested in the previous function
        params, after = read_parameters(code, match.end(), bool(match.groupdict().get("arrow")))
        body = find_body(code, after, match.start()) if after else None
        if not body:
            continue
        start, done = body
        kind = match.lastgroup
        yield Function(path, match.group(kind), code.count("\n", match.start(kind), done) + 1,
                       0 if is_composable(code, match.start(kind)) else params,
                       normalize(COMMENTS.sub(lambda m: m.group("keep") or "", text[start:done])))


def blank(match: re.Match[str]) -> str:
    """Comments become spaces and strings become quotes, so brackets inside them don't count."""
    return re.sub(r"[^\n]", " " if match.group().startswith(("//", "/*")) else '"', match.group())


def is_composable(code: str, at: int) -> bool:
    """Compose functions take many parameters by design, so their count says nothing."""
    head, *above = reversed(code[max(0, at - 400):at].split("\n"))
    return "@Composable" in "".join([head, *takewhile(lambda line: line.lstrip().startswith("@"), above)])


def read_parameters(code: str, at: int, arrow: bool) -> tuple[int, int]:
    """(parameter count, index after them), or (0, 0) when this isn't a function."""
    at = skip_generics(code, skip_space(code, at))
    if code[at:at + 1] == "(":
        end = closing(code, at)
        return (count_parameters(code[at + 1:end]), end + 1) if end else (0, 0)
    single = re.compile(r"\w+\s*(?==>)").match(code, at) if arrow else None
    return (1, single.end()) if single else (0, 0)


def find_body(code: str, at: int, start: int) -> tuple[int, int] | None:
    """The span of a `{ … }` or expression body after the parameters, or None for a bare declaration."""
    is_arrow = re.compile(r"(?:export\s+)?(?:const|let)\b").match(code, start) and "function" not in code[start:at]
    while at < len(code):
        char, before = code[at], code[start:at].rstrip()
        if char == "{" and not is_arrow and not (before[-1] in ":|&<," or before.endswith(("interface", "struct"))):
            end = closing(code, at)
            return (at + 1, end + 1) if end else None
        if code.startswith("=>", at) or (char == "=" and not is_arrow):
            at = skip_space(code, at + (2 if code.startswith("=>", at) else 1))
            end = closing(code, at) if code[at:at + 1] == "{" else expression_end(code, at, start)
            return (at, end + 1) if end else None
        if char in CLOSER:
            at = closing(code, at) or len(code)
        elif char == "<" and skip_generics(code, at) > at:
            at = skip_generics(code, at) - 1
        elif char in ";)}" or (char == "\n" and not re.compile(r"\s*(?:[:{=]|->|where\b|throws\b)").match(code, at)):
            return None
        at += 1
    return None


def expression_end(code: str, at: int, start: int) -> int:
    """An expression body ends at a line break outside brackets, unless the next line is indented further."""
    line_start = code.rfind("\n", 0, start + 1) + 1
    indent = len(re.compile(r"[ \t]*").match(code, line_start).group())
    while at < len(code):
        if code[at] in CLOSER:
            at = closing(code, at) or len(code)
        elif code[at] == ";" or code[at] in ")}]":
            return at - 1
        elif code[at] == "\n":
            following = re.compile(r"\n([ \t]*)\S").match(code, at)
            if not following or len(following.group(1)) <= indent:
                return at - 1
        at += 1
    return len(code) - 1


def closing(code: str, at: int) -> int:
    """The index of the bracket that closes the one at `at`, or 0."""
    opener, closer, depth = code[at], CLOSER[code[at]], 0
    for match in re.compile(f"[{re.escape(opener + closer)}]").finditer(code, at):
        depth += 1 if match.group() == opener else -1
        if not depth:
            return match.start()
    return 0


def skip_space(code: str, at: int) -> int:
    return re.compile(r"\s*").match(code, at).end()


def skip_generics(code: str, at: int) -> int:
    depth = 0
    for match in re.compile(r"[-=]>|[<>(]").finditer(code, at) if code[at:at + 1] == "<" else ():
        depth += {"<": 1, ">": -1}.get(match.group(), 0)
        if not depth:
            return skip_space(code, match.end())
    return at


def count_parameters(code: str) -> int:
    """Commas outside brackets and generics. A destructured object is one parameter; Rust's `self` is none."""
    depth, parts = 0, [""]
    for token in re.findall(r"[-=]>|\w+<|[^\w]|\w+", code):
        if token in "([{" or token[1:].endswith("<"):
            depth += 1
        elif token in ")]}" or (token == ">" and depth):
            depth -= 1
        if token == "," and not depth:
            parts.append("")
        else:
            parts[-1] += token
    return len([part for part in parts if part.strip() and not SELF.match(part.strip())])


def normalize(body: str) -> tuple[str, ...]:
    """Keep keywords, called names, attributes, and literals; other names become placeholders."""
    tokens = TOKEN.findall(body)
    out = []
    for i, token in enumerate(tokens):
        named = token[0].isalpha() or token[0] == "_"
        called = tokens[i + 1:i + 2] == ["("]
        attribute = i > 0 and tokens[i - 1] == "."
        out.append("_" if named and token not in KEYWORDS and not called and not attribute else token)
    return tuple(out)


# Names and bodies that something else already defines

def definition_name(line: str, path: str) -> str | None:
    """The top-level name a line defines, or a private Kotlin helper's."""
    if path.endswith(".kt"):
        if re.search(r"\b(?:override|abstract)\b", line):
            return None
        match = KOTLIN_TOP.match(line) or KOTLIN_PRIVATE.match(line)
    else:
        match = DEFINITION.match(line)
    return next(name for name in match.groups() if name) if match else None


def comparable(name: str, path: str) -> bool:
    """Skip framework names, and Go's exported names, which their package already namespaces."""
    return len(name) >= 3 and name not in COMMON and not (path.endswith(".go") and name[0].isupper())


def similar_bodies(new: set[tuple[str, str]], tree: dict[str, str]) -> list[str]:
    """New (path, name) functions whose bodies match a function in another file."""
    if not new:
        return []
    corpus = [f for path, text in tree.items() for f in functions(path, text)
              if len(f.body) >= MIN_TOKENS and f.name.rpartition(".")[2] not in COMMON]
    shapes = {f: shingles(f.body) for f in corpus if len(f.body) >= FUZZY_TOKENS}
    found: dict[frozenset[tuple[str, str]], str] = {}
    for mine in corpus:
        if (mine.path, mine.name) not in new:
            continue
        others = [f for f in corpus if f.path != mine.path and family(f.path) == family(mine.path)]
        matches = [(f, "same body") for f in others if f.body == mine.body]
        if not matches and mine in shapes:
            matches = [(f, "similar body") for f in others if f in shapes and overlap(shapes[mine], shapes[f]) >= FUZZY_MATCH]
        for other, how in matches[:2]:
            pair = frozenset({(mine.path, mine.name), (other.path, other.name)})
            found.setdefault(pair, f"{mine.name}  {mine.path}  ~ {other.name}  {other.path} ({how})")
    return list(found.values())[:15]


def shingles(tokens: tuple[str, ...]) -> set[tuple[str, ...]]:
    return {tokens[i:i + 4] for i in range(len(tokens) - 3)}


def overlap(mine: set[tuple[str, ...]], theirs: set[tuple[str, ...]]) -> float:
    if not 0.6 <= len(theirs) / len(mine) <= 1.6:
        return 0.0
    return len(mine & theirs) / len(mine | theirs)
