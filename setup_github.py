"""
setup_github.py — Cria o repositório WhisperBox no GitHub e faz o push inicial.
O script se auto-deleta após execução bem-sucedida.
"""

import json
import os
import subprocess
import sys
import urllib.request
import urllib.error
from pathlib import Path

REPO_NAME  = "WhisperBox"
REPO_OWNER = "oliveirapattrick"
REPO_DESC  = "Transcritor local de áudio e vídeo para Windows usando OpenAI Whisper"
REPO_URL   = f"https://github.com/{REPO_OWNER}/{REPO_NAME}"
ROOT       = Path(__file__).parent


def _git(*args: str) -> None:
    cmd = ["git"] + list(args)
    print(f"  $ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if result.stdout.strip():
        print(f"    {result.stdout.strip()}")
    if result.returncode != 0:
        err = result.stderr.strip()
        raise RuntimeError(f"Falha em '{' '.join(cmd)}':\n    {err}")


def _criar_repo(token: str) -> None:
    payload = json.dumps({
        "name":        REPO_NAME,
        "description": REPO_DESC,
        "private":     False,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.github.com/user/repos",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept":        "application/vnd.github+json",
            "Content-Type":  "application/json",
            "User-Agent":    "WhisperBox-setup",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req) as resp:
            print(f"  Repositório criado: {REPO_URL}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        if e.code == 422 and "already exists" in body:
            print(f"  Repositório já existe — continuando.")
        elif e.code == 401:
            raise RuntimeError("Token inválido ou sem permissão. Verifique o Personal Access Token.")
        else:
            raise RuntimeError(f"Erro HTTP {e.code} ao criar repositório:\n  {body}")


def _remote_existe() -> bool:
    result = subprocess.run(
        ["git", "remote"], cwd=ROOT, capture_output=True, text=True
    )
    return "origin" in result.stdout.split()


def main():
    print("\n=== setup_github.py — WhisperBox ===\n")

    token = input("Cole seu GitHub Personal Access Token: ").strip()
    if not token:
        raise SystemExit("Token não informado. Abortando.")

    print()
    print("[1/3] Criando repositório no GitHub...")
    _criar_repo(token)

    print()
    print("[2/3] Configurando Git local...")

    # Garante .gitignore mínimo antes do commit
    gitignore = ROOT / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(
            "__pycache__/\n*.pyc\nbuild/\ndist/\n*.spec.bak\n"
            "assets/ffmpeg-release-essentials.zip\n",
            encoding="utf-8",
        )
        print("  .gitignore criado.")

    # Git init (idempotente)
    if not (ROOT / ".git").exists():
        _git("init")
    else:
        print("  Repositório git já inicializado.")

    _git("add", ".")
    _git("commit", "-m", "feat: initial commit — WhisperBox v1.0")

    remote_url = f"https://{token}@github.com/{REPO_OWNER}/{REPO_NAME}.git"
    if _remote_existe():
        _git("remote", "set-url", "origin", remote_url)
    else:
        _git("remote", "add", "origin", remote_url)

    _git("branch", "-M", "main")

    print()
    print("[3/3] Enviando código para o GitHub...")
    _git("push", "-u", "origin", "main")

    print()
    print("=" * 50)
    print(f"Repositório disponível em: {REPO_URL}")
    print("=" * 50)
    print()

    # Auto-delete do script
    script = Path(__file__)
    script.unlink()
    print("(setup_github.py removido do projeto)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrompido.", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"\n[ERRO] {exc}", file=sys.stderr)
        sys.exit(1)
