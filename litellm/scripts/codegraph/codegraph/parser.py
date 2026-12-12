"""Extração de nós e referências de um arquivo Python usando ``ast`` (stdlib).

Um arquivo por vez; nada fica em memória entre arquivos. As referências saem cruas
(texto pontilhado, ex.: ``self.router.completion``) e são resolvidas depois pelo resolver,
que conhece o grafo inteiro.
"""
from __future__ import annotations

import ast
import builtins
from dataclasses import dataclass, field

BUILTINS = set(dir(builtins))
# módulos cujos nomes em anotações não agregam ao grafo (typing.Optional, Mapping...)
TYPING_MODULES = {"typing", "typing_extensions", "collections.abc", "types", "abc"}

MAX_SIG = 300
MAX_DOC = 400


@dataclass
class Node:
    qn: str
    kind: str
    name: str
    line: int
    end_line: int
    parent: str | None
    signature: str | None = None
    doc: str | None = None


@dataclass
class Ref:
    src: str
    kind: str        # CALLS, INHERITS, DECORATED_BY, USES_TYPE, READS, WRITES
    target: str      # texto pontilhado a resolver
    line: int
    scope_class: str | None


@dataclass
class ParseResult:
    module: str
    nodes: list[Node] = field(default_factory=list)
    refs: list[Ref] = field(default_factory=list)
    imports: dict[str, str] = field(default_factory=dict)   # alias -> qn


def module_name(rel_path: str) -> str:
    parts = rel_path[:-3].split("/") if rel_path.endswith(".py") else rel_path.split("/")
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or "__root__"


def dotted(expr: ast.AST) -> str | None:
    """Converte ``a.b.c``, ``self.x``, ``super().m`` e ``f().g`` em texto pontilhado."""
    parts: list[str] = []
    while True:
        if isinstance(expr, ast.Attribute):
            parts.append(expr.attr)
            expr = expr.value
        elif isinstance(expr, ast.Name):
            parts.append(expr.id)
            break
        elif isinstance(expr, ast.Call):
            if isinstance(expr.func, ast.Name) and expr.func.id == "super":
                parts.append("super")
                break
            # chamada encadeada (f().g): não dá para saber o tipo sem inferência
            return None
        elif isinstance(expr, ast.Subscript):
            expr = expr.value          # List[int] -> List ; d["k"].m -> d.m (aproximação)
        else:
            return None
    return ".".join(reversed(parts))


def _annotation_names(expr: ast.AST | None) -> list[str]:
    """Nomes de tipos usados numa anotação (inclui genéricos e strings forward-ref)."""
    if expr is None:
        return []
    out: list[str] = []
    for n in ast.walk(expr):
        if isinstance(n, (ast.Name, ast.Attribute)):
            d = dotted(n)
            if d:
                out.append(d)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            try:
                out.extend(_annotation_names(ast.parse(n.value, mode="eval").body))
            except SyntaxError:
                pass
    # remove prefixos redundantes (typing.List e typing aparecem os dois no walk)
    s = set(out)
    return [x for x in s if not any(o != x and o.startswith(x + ".") for o in s)]


def _local_names(fn: ast.AST, params: set[str]) -> set[str]:
    """Parâmetros + nomes atribuídos no corpo (sem entrar em defs aninhadas), menos global/nonlocal."""
    names, declared_global = set(params), set()
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
            continue
        if isinstance(n, ast.Lambda):
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            declared_global.update(n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        # imports dentro da função NÃO são locais "sem tipo": entram no mapa de imports do
        # arquivo (visit_Import*) e resolvem normalmente (padrão comum p/ evitar import circular)
        stack.extend(ast.iter_child_nodes(n))
    return names - declared_global


def _first_line(doc: str | None) -> str | None:
    if not doc:
        return None
    return doc.strip().split("\n\n")[0].replace("\n", " ")[:MAX_DOC]


class _Visitor(ast.NodeVisitor):
    def __init__(self, module: str, is_package: bool):
        self.module = module
        self.is_package = is_package
        self.res = ParseResult(module=module)
        self.scope: list[tuple[str, str]] = [(module, "module")]   # (qn, kind)
        self.seen: set[str] = set()
        self.locals: list[set[str]] = []     # nomes locais das funções que envolvem o ponto atual

    # ---- helpers -----------------------------------------------------------
    @property
    def cur(self) -> str:
        return self.scope[-1][0]

    @property
    def cur_kind(self) -> str:
        return self.scope[-1][1]

    def _class(self) -> str | None:
        for qn, kind in reversed(self.scope):
            if kind == "class":
                return qn
        return None

    def _add_node(self, n: Node) -> None:
        if n.qn in self.seen:
            # redefinição: para funções vale a última (semântica do Python; pula @overload);
            # para variáveis mantém a primeira (geralmente a declaração documentada)
            if n.kind in ("function", "method"):
                for i, old in enumerate(self.res.nodes):
                    if old.qn == n.qn:
                        self.res.nodes[i] = n
                        break
            return
        self.seen.add(n.qn)
        self.res.nodes.append(n)

    def _ref(self, kind: str, target: str | None, line: int) -> None:
        if not target:
            return
        head = target.split(".", 1)[0]
        if self.locals and kind in ("READS", "WRITES", "CALLS"):
            # variável local (ou parâmetro) de alguma função envolvente: sem tipo -> descarta
            if head not in ("self", "cls", "super") and any(head in s for s in self.locals):
                return
        if kind in ("READS", "USES_TYPE") and head in BUILTINS and "." not in target:
            return
        self.res.refs.append(Ref(self.cur, kind, target, line, self._class()))

    def _resolve_relative(self, level: int, mod: str | None) -> str:
        base = self.module.split(".")
        if not self.is_package:
            base = base[:-1]
        if level > 1:
            base = base[: len(base) - (level - 1)]
        return ".".join([*base, mod] if mod else base)

    # ---- definições --------------------------------------------------------
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qn = f"{self.cur}.{node.name}"
        bases = [ast.unparse(b) for b in node.bases]
        self._add_node(Node(qn, "class", node.name, node.lineno, node.end_lineno or node.lineno,
                            self.cur, f"class {node.name}({', '.join(bases)})"[:MAX_SIG],
                            _first_line(ast.get_docstring(node))))
        for d in node.decorator_list:
            self._ref("DECORATED_BY", dotted(d.func if isinstance(d, ast.Call) else d), d.lineno)
        self.scope.append((qn, "class"))
        for b in node.bases:
            self._ref("INHERITS", dotted(b), b.lineno)
        for d in node.decorator_list:
            if isinstance(d, ast.Call):
                for a in d.args:
                    self.visit(a)
        for stmt in node.body:
            self.visit(stmt)
        self.scope.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        kind = "method" if self.cur_kind == "class" else "function"
        qn = f"{self.cur}.{node.name}"
        prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
        ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
        sig = f"{prefix} {node.name}({ast.unparse(node.args)}){ret}"[:MAX_SIG]
        self._add_node(Node(qn, kind, node.name, node.lineno, node.end_lineno or node.lineno,
                            self.cur, sig, _first_line(ast.get_docstring(node))))
        for d in node.decorator_list:
            self._ref("DECORATED_BY", dotted(d.func if isinstance(d, ast.Call) else d), d.lineno)
        self.scope.append((qn, kind))
        all_args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
        if node.args.vararg:
            all_args.append(node.args.vararg)
        if node.args.kwarg:
            all_args.append(node.args.kwarg)
        self.locals.append(_local_names(node, {a.arg for a in all_args}))
        for a in all_args:
            for t in _annotation_names(a.annotation):
                self._ref("USES_TYPE", t, a.lineno)
        for t in _annotation_names(node.returns):
            self._ref("USES_TYPE", t, node.lineno)
        for default in [*node.args.defaults, *node.args.kw_defaults]:
            if default is not None:
                self.visit(default)
        for stmt in node.body:
            self.visit(stmt)
        self.locals.pop()
        self.scope.pop()

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self.locals.append({a.arg for a in [*node.args.posonlyargs, *node.args.args,
                                            *node.args.kwonlyargs]})
        self.visit(node.body)
        self.locals.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func

    # ---- variáveis e atributos ---------------------------------------------
    def _assign_target(self, t: ast.AST, line: int, end_line: int, value_src: str | None) -> None:
        if isinstance(t, (ast.Tuple, ast.List)):
            for e in t.elts:
                self._assign_target(e, line, end_line, None)
            return
        if isinstance(t, ast.Starred):
            self._assign_target(t.value, line, end_line, None)
            return
        if isinstance(t, ast.Name):
            if self.cur_kind in ("module", "class"):
                kind = "variable" if self.cur_kind == "module" else "attribute"
                self._add_node(Node(f"{self.cur}.{t.id}", kind, t.id, line, end_line, self.cur,
                                    value_src))
            else:
                # atribuição dentro de função: só vira aresta se for global de módulo
                # (o resolver descarta WRITES para nomes que não sejam variáveis conhecidas)
                self._ref("WRITES", t.id, line)
            return
        if isinstance(t, ast.Attribute):
            d = dotted(t)
            cls = self._class()
            if d and cls and d.count(".") == 1 and d.split(".")[0] in ("self", "cls"):
                # self.x = ... declara atributo de instância na classe
                self._add_node(Node(f"{cls}.{t.attr}", "attribute", t.attr, line, end_line, cls,
                                    value_src))
            if d:
                self._ref("WRITES", d, line)
            self.visit(t.value)
            return
        self.visit(t)

    @staticmethod
    def _value_src(value: ast.AST | None) -> str | None:
        if value is None:
            return None
        try:
            return ("= " + ast.unparse(value))[:MAX_SIG]
        except Exception:
            return None

    def visit_Assign(self, node: ast.Assign) -> None:
        src = self._value_src(node.value)
        for t in node.targets:
            self._assign_target(t, node.lineno, node.end_lineno or node.lineno, src)
        self.visit(node.value)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        ann = ast.unparse(node.annotation)
        src = f": {ann} {self._value_src(node.value) or ''}".strip()[:MAX_SIG]
        self._assign_target(node.target, node.lineno, node.end_lineno or node.lineno, src)
        for t in _annotation_names(node.annotation):
            self._ref("USES_TYPE", t, node.lineno)
        if node.value:
            self.visit(node.value)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        d = dotted(node.target)
        if d:
            self._ref("WRITES", d, node.lineno)
            self._ref("READS", d, node.lineno)
        self.visit(node.value)

    # ---- imports -----------------------------------------------------------
    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            if a.asname:
                self.res.imports.setdefault(a.asname, a.name)
            else:
                top = a.name.split(".")[0]
                self.res.imports.setdefault(top, top)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base = self._resolve_relative(node.level, node.module) if node.level else (node.module or "")
        for a in node.names:
            if a.name == "*":
                self.res.imports.setdefault(f"*{base}", base)   # marcador de star-import
                continue
            self.res.imports.setdefault(a.asname or a.name, f"{base}.{a.name}" if base else a.name)

    # ---- usos --------------------------------------------------------------
    def visit_Call(self, node: ast.Call) -> None:
        self._ref("CALLS", dotted(node.func), node.lineno)
        # não revisita node.func como leitura de atributo: a chamada já cobre
        f = node.func
        while isinstance(f, ast.Attribute):
            f = f.value
        if not isinstance(f, ast.Name):
            self.visit(f)
        for a in node.args:
            self.visit(a)
        for k in node.keywords:
            self.visit(k.value)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if isinstance(node.ctx, ast.Load) and self.cur_kind in ("function", "method"):
            self._ref("READS", dotted(node), node.lineno)
            return
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load) and self.cur_kind in ("function", "method"):
            self._ref("READS", node.id, node.lineno)

    def visit_Global(self, node: ast.Global) -> None:
        pass


def parse_source(source: str, rel_path: str) -> ParseResult:
    module = module_name(rel_path)
    tree = ast.parse(source, filename=rel_path)
    v = _Visitor(module, rel_path.endswith("__init__.py"))
    lines = source.count("\n") + 1
    v._add_node(Node(module, "module", module.split(".")[-1], 1, lines,
                     module.rsplit(".", 1)[0] if "." in module else None, None,
                     _first_line(ast.get_docstring(tree))))
    for stmt in tree.body:
        v.visit(stmt)
    imp = v.res.imports
    typing_aliases = {a for a, t in imp.items()
                      if t in TYPING_MODULES or t.rsplit(".", 1)[0] in TYPING_MODULES}
    v.res.refs = [r for r in v.res.refs
                  if not (r.kind == "USES_TYPE" and r.target.split(".", 1)[0] in typing_aliases)]
    return v.res


def is_source(name: str) -> bool:
    return name.endswith(".py")


def is_test(name: str) -> bool:
    return name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"
