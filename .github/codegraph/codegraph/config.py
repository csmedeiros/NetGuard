"""Configuração: um repositório por instância, via variáveis de ambiente."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent

DEFAULT_IGNORE_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "site-packages",
    # NetGuard/LiteLLM: código sob licença comercial e frontends não-Python
    "enterprise", "ui", "vscode-extension", "docs", "cookbook",
}
# índice TypeScript (ex.: litellm/ui/litellm-dashboard): build/artefatos do Next e testes
TS_IGNORE_DIRS = {
    ".git", "node_modules", ".next", "out", "dist", "build", "coverage", "public",
    "__tests__", "__mocks__", "e2e", "tests", "test", "mocks", "scripts",
}


@dataclass
class Config:
    repo: Path
    data_dir: Path
    include_tests: bool = False
    ignore_dirs: set[str] = field(default_factory=lambda: set(DEFAULT_IGNORE_DIRS))
    debounce_ms: int = 800           # junta rajadas de mudanças (save, git checkout) num job só
    max_file_kb: int = 1024          # arquivos maiores que isso são ignorados (gerados/dados)
    commit_every: int = 200          # arquivos por transação durante indexação
    lang: str = "python"             # "python" ou "ts" — cada um em banco/lock próprios
    index_name: str | None = None    # nome do índice (banco data/<nome>.db); default = pasta

    @property
    def name(self) -> str:
        return self.index_name or self.repo.name

    @property
    def db_path(self) -> Path:
        return self.data_dir / f"{self.name}.db"

    @property
    def lock_path(self) -> Path:
        return self.data_dir / f"{self.name}.lock"


def load(repo: str | None = None) -> Config:
    repo_path = Path(repo or os.environ.get("CODEGRAPH_REPO") or HOME.parent.parent).resolve()
    data_dir = Path(os.environ.get("CODEGRAPH_DATA", HOME / "data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    lang = os.environ.get("CODEGRAPH_LANG", "python").lower()
    if lang not in ("python", "ts"):
        raise SystemExit(f"CODEGRAPH_LANG inválido: {lang} (use python ou ts)")
    cfg = Config(repo=repo_path, data_dir=data_dir, lang=lang,
                 index_name=os.environ.get("CODEGRAPH_NAME") or None)
    if lang == "ts":
        cfg.ignore_dirs = set(TS_IGNORE_DIRS)
    cfg.include_tests = os.environ.get("CODEGRAPH_INCLUDE_TESTS", "0") == "1"
    extra = os.environ.get("CODEGRAPH_IGNORE_DIRS", "")
    cfg.ignore_dirs |= {d.strip() for d in extra.split(",") if d.strip()}
    if not cfg.include_tests:
        cfg.ignore_dirs |= {"tests", "test"}
    return cfg
