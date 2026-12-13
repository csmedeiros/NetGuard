"""Extração de nós e referências de arquivos TypeScript/TSX com tree-sitter.

Produz o mesmo ``ParseResult`` do parser Python, com nomes pontilhados, para que o
``Resolver`` seja reaproveitado sem mudanças:
- módulo = caminho relativo à raiz TS, sem extensão, ``/`` -> ``.`` (``.`` no nome vira ``_``;
  ``index`` representa o diretório);
- imports: ``import {A as B} from "./m"`` -> ``B -> <mod m>.A``; default -> ``<mod>.default``;
  ``import * as ns`` -> ``ns -> <mod>``; ``export * from`` -> ``*<mod>`` (star);
  ``@/x`` -> ``src/x`` (paths do tsconfig); pacotes npm ficam com o nome cru (externos);
- ``this.x`` vira ``self.x`` (membro da classe corrente, seguindo extends);
- JSX ``<Comp />`` vira RENDERS; ``new X()`` vira CALLS (o resolver converte em INSTANTIATES).
"""
from __future__ import annotations

import posixpath

import tree_sitter_typescript as tsts
from tree_sitter import Language, Parser

from .parser import MAX_DOC, MAX_SIG, Node, ParseResult, Ref

TS = Language(tsts.language_typescript())
TSX = Language(tsts.language_tsx())
_PARSERS = {"ts": Parser(TS), "tsx": Parser(TSX)}

SUFFIXES = (".ts", ".tsx", ".mts", ".cts")
PATH_ALIASES = {"@/": "src/"}           # tsconfig "paths" da litellm-dashboard
# globais do runtime/DOM e utilitários de tipo: não agregam ao grafo
JS_GLOBALS = {
    "console", "window", "document", "JSON", "Math", "Object", "Array", "String", "Number",
    "Boolean", "Promise", "Date", "Error", "Map", "Set", "RegExp", "Symbol", "parseInt",
    "parseFloat", "setTimeout", "clearTimeout", "setInterval", "clearInterval", "fetch",
    "localStorage", "sessionStorage", "navigator", "location", "URL", "URLSearchParams",
    "encodeURIComponent", "decodeURIComponent", "structuredClone", "globalThis", "process",
    "require", "Record", "Partial", "Required", "Readonly", "Pick", "Omit", "Exclude",
    "Extract", "ReturnType", "Parameters", "NonNullable", "Awaited", "Array", "undefined",
    "describe", "it", "test", "expect", "vi", "jest", "beforeEach", "afterEach",
}

FUNC_VALUES = {"arrow_function", "function_expression", "function"}
FUNC_DECLS = {"function_declaration", "generator_function_declaration", "function_signature"}
CLASS_DECLS = {"class_declaration", "abstract_class_declaration", "class"}


def is_source(name: str) -> bool:
    return name.endswith(SUFFIXES)


def is_test(name: str) -> bool:
    base = name.rsplit("/", 1)[-1]
    return any(t in base for t in (".test.", ".spec.", ".stories.", ".test-d."))


def module_name(rel: str) -> str:
    for s in sorted(SUFFIXES, key=len, reverse=True):
        if rel.endswith(s):
            rel = rel[: -len(s)]
            break
    parts = rel.split("/")
    if parts and parts[-1] == "index":
        parts = parts[:-1]
    return ".".join(p.replace(".", "_") for p in parts) or "__root__"


def resolve_spec(spec: str, rel: str) -> str:
    """Especificador de import -> qn do módulo (interno) ou nome do pacote (externo)."""
    for alias, target in PATH_ALIASES.items():
        if spec.startswith(alias):
            return module_name(target + spec[len(alias):])
    if spec.startswith("."):
        path = posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec))
        return module_name(path)
    return spec.replace("/", ".")


def _text(n) -> str:
    return n.text.decode("utf-8", errors="replace") if n is not None else ""


def _string_value(n) -> str:
    return _text(n).strip("'\"`")


def _member_dotted(n) -> str | None:
    """a.b.c / this.x / A.B -> texto pontilhado; chamadas encadeadas -> None."""
    parts = []
    while n is not None:
        t = n.type
        if t in ("identifier", "property_identifier", "type_identifier",
                 "shorthand_property_identifier"):
            parts.append(_text(n))
            break
        if t == "this":
            parts.append("self")
            break
        if t == "super":
            parts.append("super")
            break
        if t in ("member_expression", "nested_identifier", "nested_type_identifier",
                 "jsx_namespace_name"):
            prop = n.child_by_field_name("property") or n.child_by_field_name("name") or n.named_children[-1]
            parts.append(_text(prop))
            n = n.child_by_field_name("object") or n.child_by_field_name("module") or n.named_children[0]
            continue
        if t in ("non_null_expression", "parenthesized_expression", "as_expression",
                 "satisfies_expression"):
            n = n.named_children[0] if n.named_children else None
            continue
        if t == "generic_type":
            n = n.child_by_field_name("name") or (n.named_children[0] if n.named_children else None)
            continue
        return None
    return ".".join(reversed(parts)) if parts else None


def _doc_before(n) -> str | None:
    # declarador -> declaração -> export: o JSDoc fica antes do nó mais externo
    while n.parent is not None and n.parent.type in ("export_statement", "lexical_declaration",
                                                     "variable_declaration") and n.prev_named_sibling is None:
        n = n.parent
    prev = n.prev_named_sibling
    if prev is not None and prev.type == "comment" and prev.end_point[0] >= n.start_point[0] - 1:
        txt = _text(prev)
        if txt.startswith("/**"):
            lines = [ln.strip().lstrip("*").strip() for ln in txt[3:-2].splitlines()]
            doc = " ".join(ln for ln in lines if ln)
            return doc[:MAX_DOC] or None
    return None


def _signature(n) -> str:
    body = n.child_by_field_name("body")
    end = body.start_byte if body is not None else n.end_byte
    sig = n.text[: end - n.start_byte].decode("utf-8", errors="replace")
    return " ".join(sig.split())[:MAX_SIG]


class _Visitor:
    def __init__(self, rel: str):
        self.rel = rel
        self.module = module_name(rel)
        self.res = ParseResult(module=self.module)
        self.res.nodes.append(Node(self.module, "module", self.module.rsplit(".", 1)[-1] or self.module,
                                   1, 1, None))
        self.seen: set[str] = {self.module}
        self.locals: list[set[str]] = []

    # ---- helpers ----------------------------------------------------------------
    def add_node(self, qn, kind, name, n, parent, sig=None, doc_node=None) -> bool:
        if qn in self.seen:
            return False
        self.seen.add(qn)
        self.res.nodes.append(Node(qn, kind, name, n.start_point[0] + 1, n.end_point[0] + 1,
                                   parent, sig, _doc_before(doc_node or n)))
        return True

    def ref(self, src, kind, target, n, scope_class):
        if not target:
            return
        head = target.split(".", 1)[0]
        if head in JS_GLOBALS:
            return
        if head not in ("self", "super") and any(head in s for s in self.locals):
            return
        self.res.refs.append(Ref(src, kind, target, n.start_point[0] + 1, scope_class))

    # ---- topo do módulo ----------------------------------------------------------
    def visit_program(self, root):
        for ch in root.named_children:
            self.top(ch)
        self.res.nodes[0].end_line = root.end_point[0] + 1
        # `export default x` / `export { x as y }` onde x é um import: aponta para a origem
        prefix = self.module + "."
        for alias, target in list(self.res.imports.items()):
            if target.startswith(prefix):
                local = target[len(prefix):]
                if "." not in local and local not in {n.name for n in self.res.nodes[1:2]} \
                        and f"{prefix}{local}" not in self.seen and local in self.res.imports \
                        and local != alias:
                    self.res.imports[alias] = self.res.imports[local]

    def top(self, n, exported_default=False):
        t = n.type
        if t == "import_statement":
            self.imports(n)
        elif t == "export_statement":
            self.export(n)
        elif t in FUNC_DECLS:
            self.function(n, self.module, None, n)
        elif t in CLASS_DECLS:
            self.klass(n, self.module, n)
        elif t in ("lexical_declaration", "variable_declaration"):
            self.variables(n, self.module, n)
        elif t == "interface_declaration":
            self.interface(n, n)
        elif t == "type_alias_declaration":
            name = _text(n.child_by_field_name("name"))
            qn = f"{self.module}.{name}"
            self.add_node(qn, "type", name, n, self.module, " ".join(_text(n).split())[:MAX_SIG])
            self.types_in(n.child_by_field_name("value"), qn, None)
        elif t == "enum_declaration":
            name = _text(n.child_by_field_name("name"))
            self.add_node(f"{self.module}.{name}", "enum", name, n, self.module, f"enum {name}")
        elif t in ("module", "internal_module", "ambient_declaration"):
            for ch in n.named_children:
                if ch.type not in ("identifier", "string", "nested_identifier"):
                    self.top(ch) if ch.type != "statement_block" else [self.top(c) for c in ch.named_children]
        elif t == "expression_statement":
            self.scan(n, self.module, None)

    def imports(self, n):
        src = n.child_by_field_name("source")
        if src is None:
            return
        mod = resolve_spec(_string_value(src), self.rel)
        clause = next((c for c in n.named_children if c.type == "import_clause"), None)
        if clause is None:
            return
        for c in clause.named_children:
            if c.type == "identifier":
                self.res.imports[_text(c)] = f"{mod}.default"
            elif c.type == "namespace_import":
                ident = next((x for x in c.named_children if x.type == "identifier"), None)
                if ident is not None:
                    self.res.imports[_text(ident)] = mod
            elif c.type == "named_imports":
                for spec in c.named_children:
                    if spec.type != "import_specifier":
                        continue
                    name = _text(spec.child_by_field_name("name"))
                    alias = spec.child_by_field_name("alias")
                    self.res.imports[_text(alias) if alias is not None else name] = f"{mod}.{name}"

    def export(self, n):
        src = n.child_by_field_name("source")
        decl = n.child_by_field_name("declaration")
        is_default = any(c.type == "default" for c in n.children)
        if src is not None:                          # re-export
            mod = resolve_spec(_string_value(src), self.rel)
            clause = next((c for c in n.named_children if c.type == "export_clause"), None)
            if clause is None:
                ns = next((c for c in n.named_children if c.type == "namespace_export"), None)
                if ns is not None and ns.named_children:
                    self.res.imports[_text(ns.named_children[-1])] = mod
                else:
                    self.res.imports[f"*{mod}"] = mod
                return
            for spec in clause.named_children:
                if spec.type != "export_specifier":
                    continue
                name = _text(spec.child_by_field_name("name"))
                alias = spec.child_by_field_name("alias")
                self.res.imports[_text(alias) if alias is not None else name] = f"{mod}.{name}"
            return
        if decl is not None:
            before = len(self.res.nodes)
            self.top(decl)
            if is_default and len(self.res.nodes) > before:
                self.res.imports["default"] = self.res.nodes[before].qn
            elif is_default and decl.type in FUNC_DECLS | CLASS_DECLS:
                # função/classe anônima: export default function() {...}
                qn = f"{self.module}.default"
                kind = "class" if decl.type in CLASS_DECLS else "function"
                if self.add_node(qn, kind, "default", decl, self.module, _signature(decl), n):
                    self.scan(decl, qn, None)
            return
        if is_default:
            val = n.child_by_field_name("value") or (n.named_children[-1] if n.named_children else None)
            if val is None:
                return
            if val.type == "identifier":
                self.res.imports["default"] = f"{self.module}.{_text(val)}"
            elif val.type in FUNC_VALUES | CLASS_DECLS:
                qn = f"{self.module}.default"
                kind = "class" if val.type in CLASS_DECLS else "function"
                if self.add_node(qn, kind, "default", val, self.module, _signature(val), n):
                    if kind == "class":
                        self.class_body(val, qn)
                    else:
                        self.func_body(val, qn, None)
            else:                                   # export default connect(...)(X) etc.
                self.scan(val, self.module, None)
            return
        clause = next((c for c in n.named_children if c.type == "export_clause"), None)
        if clause is not None:                      # export { a as b }
            for spec in clause.named_children:
                if spec.type == "export_specifier":
                    name = _text(spec.child_by_field_name("name"))
                    alias = spec.child_by_field_name("alias")
                    if alias is not None and _text(alias) != name:
                        self.res.imports[_text(alias)] = f"{self.module}.{name}"

    # ---- declarações -----------------------------------------------------------
    def function(self, n, parent, scope_class, doc_node):
        name_n = n.child_by_field_name("name")
        if name_n is None:
            return
        name = _text(name_n)
        qn = f"{parent}.{name}"
        kind = "method" if scope_class else "function"
        if not self.add_node(qn, kind, name, n, parent, _signature(n), doc_node):
            return
        self.func_body(n, qn, scope_class)

    def func_body(self, n, qn, scope_class):
        params = n.child_by_field_name("parameters") or n.child_by_field_name("parameter")
        names = set()
        if params is not None:
            names |= self._binding_names(params)
            self.types_in(params, qn, scope_class)
        ret = n.child_by_field_name("return_type")
        if ret is not None:
            self.types_in(ret, qn, scope_class)
        body = n.child_by_field_name("body")
        if body is not None:
            names |= self._declared_in(body)
        self.locals.append(names)
        if body is not None:
            self.scan(body, qn, scope_class)
        self.locals.pop()

    def variables(self, n, parent, doc_node):
        for d in n.named_children:
            if d.type != "variable_declarator":
                continue
            name_n = d.child_by_field_name("name")
            val = d.child_by_field_name("value")
            if name_n is None or name_n.type != "identifier":
                if val is not None:
                    self.scan(val, parent, None)
                continue
            name = _text(name_n)
            qn = f"{parent}.{name}"
            inner = val
            while inner is not None and inner.type in ("call_expression",) and \
                    _text(inner.child_by_field_name("function")).split(".")[-1] in (
                        "memo", "forwardRef", "useCallback", "useMemo", "React.memo"):
                args = inner.child_by_field_name("arguments")
                fn = next((a for a in (args.named_children if args else []) if a.type in FUNC_VALUES), None)
                if fn is None:
                    break
                self.ref(parent, "CALLS", _member_dotted(inner.child_by_field_name("function")), inner, None)
                inner = fn
            if inner is not None and inner.type in FUNC_VALUES:
                sig = f"const {name} = " + _signature(inner)
                if self.add_node(qn, "function", name, d, parent, sig[:MAX_SIG], doc_node):
                    self.func_body(inner, qn, None)
            elif inner is not None and inner.type in CLASS_DECLS:
                if self.add_node(qn, "class", name, d, parent, f"class {name}", doc_node):
                    self.class_body(inner, qn)
            else:
                typ = d.child_by_field_name("type")
                sig = " ".join(_text(d).split())[:MAX_SIG]
                if self.add_node(qn, "variable", name, d, parent, sig, doc_node):
                    if typ is not None:
                        self.types_in(typ, qn, None)
                    if val is not None:
                        self.scan(val, qn, None)

    def klass(self, n, parent, doc_node):
        name_n = n.child_by_field_name("name")
        if name_n is None:
            return
        name = _text(name_n)
        qn = f"{parent}.{name}"
        if self.add_node(qn, "class", name, n, parent, _signature(n), doc_node):
            self.class_body(n, qn)

    def class_body(self, n, qn):
        for ch in n.named_children:
            if ch.type == "class_heritage":
                for clause in ch.named_children:
                    for v in clause.named_children:
                        if v.type in ("type_arguments", "arguments"):
                            continue
                        self.ref(qn, "INHERITS", _member_dotted(v), v, None)
        body = n.child_by_field_name("body")
        if body is None:
            return
        for m in body.named_children:
            if m.type in ("method_definition", "method_signature", "abstract_method_signature"):
                name_n = m.child_by_field_name("name")
                if name_n is None:
                    continue
                name = _text(name_n)
                mqn = f"{qn}.{name}"
                if self.add_node(mqn, "method", name, m, qn, _signature(m)):
                    self.func_body(m, mqn, qn)
            elif m.type in ("public_field_definition", "property_signature"):
                name_n = m.child_by_field_name("name")
                if name_n is None:
                    continue
                name = _text(name_n)
                aqn = f"{qn}.{name}"
                val = m.child_by_field_name("value")
                if val is not None and val.type in FUNC_VALUES:
                    if self.add_node(aqn, "method", name, m, qn, " ".join(_text(m).split())[:MAX_SIG]):
                        self.func_body(val, aqn, qn)
                    continue
                if self.add_node(aqn, "attribute", name, m, qn, " ".join(_text(m).split())[:MAX_SIG]):
                    typ = m.child_by_field_name("type")
                    if typ is not None:
                        self.types_in(typ, aqn, qn)
                    if val is not None:
                        self.scan(val, aqn, qn)

    def interface(self, n, doc_node):
        name = _text(n.child_by_field_name("name"))
        qn = f"{self.module}.{name}"
        if not self.add_node(qn, "interface", name, n, self.module, _signature(n), doc_node):
            return
        for ch in n.named_children:
            if ch.type == "extends_type_clause":
                for v in ch.named_children:
                    self.ref(qn, "INHERITS", _member_dotted(v), v, None)
        body = n.child_by_field_name("body")
        for m in (body.named_children if body is not None else []):
            if m.type in ("property_signature", "method_signature"):
                name_n = m.child_by_field_name("name")
                if name_n is None:
                    continue
                pname = _text(name_n)
                pqn = f"{qn}.{pname}"
                kind = "method" if m.type == "method_signature" else "attribute"
                if self.add_node(pqn, kind, pname, m, qn, " ".join(_text(m).split())[:MAX_SIG]):
                    self.types_in(m, pqn, qn)

    # ---- corpo: referências -----------------------------------------------------
    def types_in(self, n, src, scope_class):
        if n is None:
            return
        stack = [n]
        while stack:
            x = stack.pop()
            if x.type in ("type_identifier", "nested_type_identifier"):
                self.ref(src, "USES_TYPE", _member_dotted(x), x, scope_class)
                continue
            stack.extend(x.named_children)

    def scan(self, n, src, scope_class):
        """Percorre expressões/statements coletando CALLS, RENDERS e tipos (iterativo)."""
        stack = [n]
        while stack:
            x = stack.pop()
            t = x.type
            if t in FUNC_DECLS and x is not n:
                self.function(x, src, None, x) if src == self.module else self._nested_fn(x, src, scope_class)
                continue
            if t in FUNC_VALUES and x is not n:
                # callback anônimo: referências são atribuídas à função que o contém
                names = self._binding_names(x.child_by_field_name("parameters") or
                                            x.child_by_field_name("parameter"))
                body = x.child_by_field_name("body")
                if body is not None:
                    names |= self._declared_in(body)
                self.locals.append(names)
                self.scan(body if body is not None else x, src, scope_class)
                self.types_in(x.child_by_field_name("return_type"), src, scope_class)
                self.locals.pop()
                continue
            if t in CLASS_DECLS and x is not n:
                name_n = x.child_by_field_name("name")
                if src == self.module and name_n is not None:
                    self.klass(x, src, x)
                continue
            if t == "call_expression":
                fn = x.child_by_field_name("function")
                self.ref(src, "CALLS", _member_dotted(fn), x, scope_class)
            elif t == "new_expression":
                self.ref(src, "CALLS", _member_dotted(x.child_by_field_name("constructor")), x, scope_class)
            elif t in ("jsx_opening_element", "jsx_self_closing_element"):
                name_n = x.child_by_field_name("name")
                tgt = _member_dotted(name_n) if name_n is not None else None
                if tgt and tgt.split(".")[-1][:1].isupper():
                    self.ref(src, "RENDERS", tgt, x, scope_class)
            elif t in ("type_annotation", "type_arguments", "as_expression", "satisfies_expression"):
                if t != "as_expression" and t != "satisfies_expression":
                    self.types_in(x, src, scope_class)
                    continue
            stack.extend(reversed(x.named_children))

    def _nested_fn(self, x, src, scope_class):
        self.locals.append(self._binding_names(x.child_by_field_name("parameters")) |
                           self._declared_in(x.child_by_field_name("body")))
        body = x.child_by_field_name("body")
        if body is not None:
            self.scan(body, src, scope_class)
        self.locals.pop()

    @staticmethod
    def _binding_names(n) -> set[str]:
        out: set[str] = set()
        if n is None:
            return out
        stack = [n]
        while stack:
            x = stack.pop()
            if x.type in ("identifier", "shorthand_property_identifier_pattern"):
                out.add(_text(x))
                continue
            if x.type in ("type_annotation", "default_value"):
                continue
            # em `{a: b}` só `b` é ligado; em `x = 1` só `x`
            if x.type == "pair_pattern":
                v = x.child_by_field_name("value")
                if v is not None:
                    stack.append(v)
                continue
            if x.type in ("assignment_pattern", "object_assignment_pattern"):
                left = x.child_by_field_name("left") or (x.named_children[0] if x.named_children else None)
                if left is not None:
                    stack.append(left)
                continue
            if x.type in ("required_parameter", "optional_parameter"):
                p = x.child_by_field_name("pattern")
                if p is not None:
                    stack.append(p)
                continue
            stack.extend(x.named_children)
        return out

    def _declared_in(self, body) -> set[str]:
        """Nomes declarados (const/let/var/function/catch/for) dentro do corpo, sem descer
        em funções aninhadas (essas têm seu próprio escopo)."""
        out: set[str] = set()
        if body is None:
            return out
        stack = list(body.named_children) if body.type == "statement_block" else []
        while stack:
            x = stack.pop()
            t = x.type
            if t == "variable_declarator":
                out |= self._binding_names(x.child_by_field_name("name"))
                v = x.child_by_field_name("value")
                if v is not None and v.type not in FUNC_VALUES:
                    stack.append(v)
                continue
            if t in FUNC_DECLS or t in CLASS_DECLS:
                nm = x.child_by_field_name("name")
                if nm is not None:
                    out.add(_text(nm))
                continue
            if t in FUNC_VALUES:
                continue
            if t == "catch_clause":
                p = x.child_by_field_name("parameter")
                out |= self._binding_names(p)
            if t in ("for_in_statement",):
                out |= self._binding_names(x.child_by_field_name("left"))
            stack.extend(x.named_children)
        return out


def parse_source(src: str, rel: str) -> ParseResult:
    parser = _PARSERS["tsx" if rel.endswith(".tsx") else "ts"]
    tree = parser.parse(src.encode("utf-8"))
    if tree.root_node.has_error and tree.root_node.named_child_count == 0:
        raise ValueError("arquivo não parseável")
    v = _Visitor(rel)
    v.visit_program(tree.root_node)
    return v.res
