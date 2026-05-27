# -*- mode: python ; coding: utf-8 -*-
"""
whisperbox.spec — PyInstaller spec for WhisperBox
Gera um executável único (onefile) sem janela de console (windowed).
"""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH)

# ── Arquivos de dados a incluir ───────────────────────────────────────────────

datas = [
    # Interface web
    (str(ROOT / "src" / "ui" / "index.html"), "src/ui"),

    # Modelos Whisper — assets multilíngues (mel_filters, vocab, etc.)
    *collect_data_files("whisper"),

    # pywebview — recursos internos (CEF / EdgeChromium / templates)
    *collect_data_files("webview"),
]

# Ícone (se existir)
icon_path = str(ROOT / "assets" / "icon.ico")

# ── Hidden imports ────────────────────────────────────────────────────────────

hiddenimports = [
    # Whisper
    "whisper",
    "whisper.audio",
    "whisper.tokenizer",
    "whisper.transcribe",
    "whisper.utils",
    "whisper.decoding",
    "whisper.model",

    # PyWebView backends (inclui todos para rodar em diferentes ambientes)
    "webview",
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "webview.platforms.mshtml",
    "clr",          # pythonnet — necessário para winforms/edge
    "clr_loader",

    # Torch
    "torch",
    "torch.nn.functional",

    # Numpy
    "numpy",
    "numpy.core._multiarray_umath",

    # python-docx
    "docx",
    "docx.oxml.ns",

    # Outros
    "pydub",
    "ffmpeg",
    "regex",
    "tiktoken",
    "tiktoken.registry",
    "tiktoken_ext",
    "tiktoken_ext.openai_public",
    "tqdm",
    "numba",
    "llvmlite",
]

# ── Excluir módulos pesados desnecessários ─────────────────────────────────────

excludes = [
    "matplotlib",
    "tkinter",
    "_tkinter",
    "tkinter.ttk",
]

# ── Análise ───────────────────────────────────────────────────────────────────

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[
        (str(ROOT / "assets" / "bin" / "ffmpeg.exe"),  "."),
        (str(ROOT / "assets" / "bin" / "ffprobe.exe"), "."),
    ],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="WhisperBox",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # sem janela de terminal
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_path if Path(icon_path).exists() else None,
)
