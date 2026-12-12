"""Resolução de referências cruas -> arestas do grafo.

Regras (aproximação estática, sem inferência de tipos):
- nomes simples: escopo de funções aninhadas -> módulo -> imports -> star-imports
- ``mod.attr``/re-exports: segue a tabela ``imports`` de cada módulo (até 6 saltos)
- ``self.x``/``cls.x``: membro da classe corrente seguindo a MRO (arestas INHERITS)
- ``super().m``: membro das bases (exclui a própria classe)
- CALLS para uma classe vira INSTANTIATES
- READS/WRITES só viram aresta se o destino for variável/atributo conhecido (descarta locais)
- OVERRIDES: método cujo nome existe numa base
Destinos externos (libs) ficam com resolved=0 quando vêm de import.
"""
from __future__ import annotations

import builtins
import sqlite3
from collections import defaultdict

BUILTINS = set(dir(builtins))
VAR_KINDS = {"variable", "attribute"}
RESOLVER_KINDS = ("CALLS", "INSTANTIATES", "INHERITS", "OVERRIDES", "READS", "WRITES",
                  "USES_TYPE", "DECORATED_BY", "IMPORTS", "RENDERS")


class Resolver:
    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.kinds: dict[str, str] = {}
        self.imports: dict[str, dict[str, str]] = defaultdict(dict)
        self.stars: dict[str, list[str]] = defaultdict(list)
        self.bases: dict[str, list[str]] = defaultdict(list)
        self._mro_cache: dict[str, list[str]] = {}
        self.reload()

    # ---- carga do estado global ------------------------------------------------
    def reload(self) -> None:
        self.kinds = {r[0]: r[1] for r in self.con.execute("SELECT qn, kind FROM nodes")}
        self.imports.clear()
        self.stars.clear()
        for module, alias, target in self.con.execute("SELECT module, alias, target FROM imports"):
            if alias.startswith("*"):
                self.stars[module].append(target)
            else:
                self.imports[module][alias] = target
        self.bases.clear()
        for src, dst in self.con.execute(
                "SELECT src, dst FROM edges WHERE kind='INHERITS' AND resolved=1"):
            self.bases[src].append(dst)
        self._mro_cache.clear()

    # ---- primitivas -------------------------------------------------------------
    def mro(self, cls: str) -> list[str]:
        if cls in self._mro_cache:
            return self._mro_cache[cls]
        out, seen, queue = [], set(), [cls]
        while queue and len(out) < 64:
            c = queue.pop(0)
            if c in seen:
                continue
            seen.add(c)
            out.append(c)
            queue.extend(self.bases.get(c, []))
        self._mro_cache[cls] = out
        return out

    def member(self, cls: str, name: str, skip_self: bool = False) -> str | None:
        for c in self.mro(cls)[1 if skip_self else 0:]:
            qn = f"{c}.{name}"
            if qn in self.kinds:
                return qn
        return None

    def resolve_qn(self, qn: str, depth: int = 0) -> str | None:
        if qn in self.kinds:
            return qn
        if depth > 6:
            return None
        parts = qn.split(".")
        for i in range(len(parts) - 1, 0, -1):
            prefix = ".".join(parts[:i])
            kind = self.kinds.get(prefix)
            if kind is None:
                continue
            rest = parts[i:]
            if kind == "module":
                imp = self.imports.get(prefix, {}).get(rest[0])
                if imp:
                    return self.resolve_qn(".".join([imp, *rest[1:]]), depth + 1)
                for star in self.stars.get(prefix, []):
                    r = self.resolve_qn(".".join([star, *rest]), depth + 1)
                    if r:
                        return r
                return None
            if kind == "class":
                m = self.member(prefix, rest[0])
                if m and len(rest) == 1:
                    return m
                return None
            return None
        # módulo não indexado como nó (pacote sem __init__.py) mas importado por alguém
        return None

    def _local_scopes(self, src: str) -> list[str]:
        """Escopos léxicos de funções que envolvem src (corpo de classe não é visível)."""
        out, cur = [], src
        while cur and self.kinds.get(cur) in ("function", "method"):
            out.append(cur)
            cur = cur.rsplit(".", 1)[0] if "." in cur else ""
        return out

    def resolve_ref(self, src: str, target: str, scope_class: str | None,
                    module: str) -> tuple[str | None, bool]:
        """Retorna (qn_destino, resolvido_no_repo)."""
        parts = target.split(".")
        head, rest = parts[0], parts[1:]
        if head in ("self", "cls") and scope_class:
            if not rest:
                return None, False
            m = self.member(scope_class, rest[0])
            if m and len(rest) == 1:
                return m, True
            if m and self.kinds.get(m) in VAR_KINDS:
                return None, False          # self.attr.metodo: tipo do atributo desconhecido
            return None, False
        if head == "super" and scope_class:
            if rest:
                m = self.member(scope_class, rest[0], skip_self=True)
                if m:
                    return m, True
            return None, False

        candidates: list[str] = [f"{s}.{head}" for s in self._local_scopes(src)]
        candidates.append(f"{module}.{head}")
        imp = self.imports.get(module, {}).get(head)
        if imp:
            candidates.append(imp)
        candidates.extend(f"{s}.{head}" for s in self.stars.get(module, []))
        for base in candidates:
            full = ".".join([base, *rest])
            r = self.resolve_qn(full)
            if r:
                return r, True
        if imp:
            return ".".join([imp, *rest]), False      # externo (biblioteca)
        if head in BUILTINS and not rest:
            return f"builtins.{head}", False
        return None, False

    def prime_inherits(self) -> None:
        """Resolve todas as heranças antes das demais referências (MRO entre arquivos)."""
        rows = self.con.execute(
            "SELECT r.src, r.target, f.module FROM refs r JOIN files f ON f.path=r.file"
            " WHERE r.kind='INHERITS'").fetchall()
        self.bases.clear()
        for _ in range(2):              # 2 passadas: bases re-exportadas via classes
            for src, target, module in rows:
                dst, ok = self.resolve_ref(src, target, None, module)
                if ok and dst and dst not in self.bases[src]:
                    self.bases[src].append(dst)
        self._mro_cache.clear()

    # ---- processamento por arquivo ----------------------------------------------
    def resolve_files(self, files: list[str]) -> int:
        """Re-resolve as arestas dos arquivos dados. Retorna nº de arestas escritas."""
        total = 0
        cur = self.con.cursor()
        modules = dict(cur.execute("SELECT path, module FROM files").fetchall())
        kinds_sql = ",".join(f"'{k}'" for k in RESOLVER_KINDS)
        for path in files:
            module = modules.get(path)
            cur.execute(f"DELETE FROM edges WHERE file=? AND kind IN ({kinds_sql})", (path,))
            if module is None:
                continue
            edges: dict[tuple[str, str, str], tuple[int, int]] = {}

            def add(src, dst, kind, line, resolved):
                key = (src, dst, kind)
                if key not in edges:
                    edges[key] = (line, 1 if resolved else 0)

            # 1) INHERITS primeiro: a MRO alimenta as demais resoluções
            refs = cur.execute(
                "SELECT src, kind, target, line, scope_class FROM refs WHERE file=?",
                (path,)).fetchall()
            for src, kind, target, line, scope_class in refs:
                if kind != "INHERITS":
                    continue
                dst, ok = self.resolve_ref(src, target, None, module)
                if dst:
                    add(src, dst, "INHERITS", line, ok)
                    if ok and dst not in self.bases[src]:
                        self.bases[src].append(dst)
                        self._mro_cache.clear()
            # 2) demais referências
            for src, kind, target, line, scope_class in refs:
                if kind == "INHERITS":
                    continue
                dst, ok = self.resolve_ref(src, target, scope_class, module)
                if not dst:
                    continue
                dkind = self.kinds.get(dst) if ok else None
                if kind in ("READS", "WRITES"):
                    if dkind in VAR_KINDS:
                        add(src, dst, kind, line, ok)
                    continue
                if kind == "CALLS":
                    if dst.startswith("builtins."):
                        continue
                    add(src, dst, "INSTANTIATES" if dkind == "class" else "CALLS", line, ok)
                    continue
                if kind == "USES_TYPE" and not ok:
                    continue                    # tipo externo: não agrega navegação
                add(src, dst, kind, line, ok)
            # 3) IMPORTS do módulo
            for alias, target in cur.execute(
                    "SELECT alias, target FROM imports WHERE file=?", (path,)).fetchall():
                r = self.resolve_qn(target)
                add(module, r or target, "IMPORTS", 0, r is not None)
            # 4) OVERRIDES
            for qn, parent in cur.execute(
                    "SELECT qn, parent FROM nodes WHERE file=? AND kind='method'", (path,)).fetchall():
                if parent in self.bases:
                    name = qn.rsplit(".", 1)[1]
                    over = self.member(parent, name, skip_self=True)
                    if over:
                        add(qn, over, "OVERRIDES", 0, True)
            cur.executemany(
                "INSERT INTO edges(src, dst, kind, file, line, resolved) VALUES (?,?,?,?,?,?)",
                [(s, d, k, path, ln, rv) for (s, d, k), (ln, rv) in edges.items()])
            total += len(edges)
        return total

    def affected_files(self, changed_modules: set[str]) -> set[str]:
        """Arquivos cujas resoluções podem mudar quando os módulos dados mudam."""
        out: set[str] = set()
        cur = self.con.cursor()
        for m in changed_modules:
            lo, hi = m + ".", m + "/"          # '/' é o caractere seguinte a '.' em ASCII
            out.update(r[0] for r in cur.execute(
                "SELECT DISTINCT file FROM imports WHERE target=? OR (target>=? AND target<?)",
                (m, lo, hi)))
            out.update(r[0] for r in cur.execute(
                "SELECT DISTINCT file FROM edges WHERE dst>=? AND dst<?", (lo, hi)))
        return out
