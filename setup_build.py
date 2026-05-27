"""
setup_build.py — Prepara o ambiente antes do PyInstaller.

Executa:
1. Cria assets/bin/ se não existir
2. Baixa FFmpeg estático (se não estiver em cache)
3. Extrai ffmpeg.exe e ffprobe.exe para assets/bin/
4. Garante que whisperbox.spec declara os binários corretamente
"""

import os
import sys
import zipfile
import urllib.request
from pathlib import Path

ROOT       = Path(__file__).parent
ASSETS_BIN = ROOT / "assets" / "bin"
FFMPEG_EXE = ASSETS_BIN / "ffmpeg.exe"
FFPROBE_EXE = ASSETS_BIN / "ffprobe.exe"
ZIP_URL    = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
ZIP_PATH   = ROOT / "assets" / "ffmpeg-release-essentials.zip"
SPEC_PATH  = ROOT / "whisperbox.spec"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _barra(bloco, tamanho_bloco, total):
    baixado = bloco * tamanho_bloco
    if total > 0:
        pct = min(baixado * 100 // total, 100)
        barra = "#" * (pct // 2) + "-" * (50 - pct // 2)
        mb = baixado / 1_048_576
        total_mb = total / 1_048_576
        print(f"\r  [{barra}] {pct:3d}%  {mb:.1f}/{total_mb:.1f} MB", end="", flush=True)


def _baixar_ffmpeg():
    print(f"  Baixando FFmpeg de:\n  {ZIP_URL}")
    ASSETS_BIN.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(ZIP_URL, ZIP_PATH, reporthook=_barra)
    print()  # nova linha após a barra


def _extrair_ffmpeg():
    print("  Extraindo ffmpeg.exe e ffprobe.exe...")
    ASSETS_BIN.mkdir(parents=True, exist_ok=True)

    alvos = {"ffmpeg.exe", "ffprobe.exe"}
    encontrados = set()

    with zipfile.ZipFile(ZIP_PATH, "r") as z:
        for membro in z.namelist():
            nome = Path(membro).name
            if nome in alvos:
                dados = z.read(membro)
                destino = ASSETS_BIN / nome
                destino.write_bytes(dados)
                encontrados.add(nome)
                print(f"    → {destino}")

    faltando = alvos - encontrados
    if faltando:
        print(f"  [AVISO] Não encontrados no zip: {faltando}", file=sys.stderr)

    ZIP_PATH.unlink(missing_ok=True)
    print("  Zip removido.")


def _garantir_ffmpeg():
    if FFMPEG_EXE.exists() and FFPROBE_EXE.exists():
        print("  FFmpeg já presente em assets/bin/ — pulando download.")
        return
    _baixar_ffmpeg()
    _extrair_ffmpeg()


# ── Atualização do .spec ──────────────────────────────────────────────────────

_BINARIES_PLACEHOLDER = "    binaries=[],"

_BINARIES_CORRETO = """\
    binaries=[
        (str(ROOT / "assets" / "bin" / "ffmpeg.exe"),  "."),
        (str(ROOT / "assets" / "bin" / "ffprobe.exe"), "."),
    ],"""


def _spec_tem_ffmpeg(conteudo: str) -> bool:
    return "ffmpeg.exe" in conteudo and "ffprobe.exe" in conteudo


def _corrigir_spec():
    conteudo = SPEC_PATH.read_text(encoding="utf-8")

    if _spec_tem_ffmpeg(conteudo):
        print("  whisperbox.spec já declara os binários FFmpeg.")
        return

    if _BINARIES_PLACEHOLDER not in conteudo:
        print(
            "  [AVISO] Não foi possível localizar 'binaries=[]' no spec.\n"
            "  Adicione manualmente:\n" + _BINARIES_CORRETO,
            file=sys.stderr,
        )
        return

    novo = conteudo.replace(_BINARIES_PLACEHOLDER, _BINARIES_CORRETO, 1)
    SPEC_PATH.write_text(novo, encoding="utf-8")
    print("  whisperbox.spec atualizado com os binários FFmpeg.")


# ── Entrada ───────────────────────────────────────────────────────────────────

def main():
    print("\n=== setup_build.py ===\n")

    print("[1/2] FFmpeg...")
    _garantir_ffmpeg()

    print()
    print("[2/2] Verificando whisperbox.spec...")
    _corrigir_spec()

    print()
    print("FFmpeg pronto. Pode rodar o build.bat")
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuário.", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"\n[ERRO] {exc}", file=sys.stderr)
        sys.exit(1)
