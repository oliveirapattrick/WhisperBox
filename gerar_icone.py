"""
gerar_icone.py — Converte assets/icon.svg em assets/icon.ico.

Usa Playwright (Chromium headless) para renderizar o SVG com fidelidade total,
preservando filtros, gradientes e blur. Sem dependências de bibliotecas nativas.

Requer: pip install playwright && python -m playwright install chromium
Executa: python gerar_icone.py
"""

import io
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    raise SystemExit("Pillow nao encontrado. Execute: pip install Pillow")

ROOT    = Path(__file__).parent
SVG_IN  = ROOT / "assets" / "icon.svg"
ICO_OUT = ROOT / "assets" / "icon.ico"

TAMANHOS = [16, 24, 32, 48, 64, 128, 256]
MASTER   = 512   # renderiza nesse tamanho e reduz com LANCZOS


def _renderizar_svg_playwright(svg_path: Path, size: int) -> Image.Image:
    """Renderiza o SVG via Chromium headless e retorna imagem PIL."""
    from playwright.sync_api import sync_playwright

    svg_content = svg_path.read_text(encoding="utf-8")
    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * {{ margin: 0; padding: 0; }}
  body {{ width: {size}px; height: {size}px; background: transparent; overflow: hidden; }}
  svg {{ width: {size}px; height: {size}px; display: block; }}
</style>
</head>
<body>{svg_content}</body>
</html>"""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": size, "height": size},
        )
        page.set_content(html, wait_until="networkidle")
        png_bytes = page.screenshot(
            clip={"x": 0, "y": 0, "width": size, "height": size},
            omit_background=True,
        )
        browser.close()

    return Image.open(io.BytesIO(png_bytes)).convert("RGBA")


def _instalar_chromium():
    import subprocess
    print("  Instalando Chromium para Playwright...")
    result = subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Falha ao instalar Chromium:\n{result.stderr}")
    print("  Chromium instalado.")


def main():
    if not SVG_IN.exists():
        raise SystemExit(f"SVG nao encontrado: {SVG_IN}")

    # Garante que o Playwright e o Chromium estão disponíveis
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit(
            "Playwright nao encontrado.\n"
            "Execute: pip install playwright && python -m playwright install chromium"
        )

    # Tenta renderizar; se o Chromium não estiver instalado, instala e tenta de novo
    try:
        print(f"  Renderizando SVG em {MASTER}x{MASTER}px via Chromium...")
        master = _renderizar_svg_playwright(SVG_IN, MASTER)
    except Exception as e:
        if "Executable doesn't exist" in str(e) or "chromium" in str(e).lower():
            _instalar_chromium()
            print(f"  Renderizando SVG em {MASTER}x{MASTER}px via Chromium...")
            master = _renderizar_svg_playwright(SVG_IN, MASTER)
        else:
            raise

    print(f"  Redimensionando para {TAMANHOS}...")
    frames = [master.resize((t, t), Image.LANCZOS) for t in TAMANHOS]

    if ICO_OUT.exists():
        ICO_OUT.unlink()

    frames[0].save(
        ICO_OUT,
        format="ICO",
        sizes=[(t, t) for t in TAMANHOS],
        append_images=frames[1:],
    )

    print(f"  Icone gerado: {ICO_OUT}")


if __name__ == "__main__":
    print("\n=== gerar_icone.py ===\n")
    try:
        main()
    except Exception as e:
        print(f"\n[ERRO] {e}", file=sys.stderr)
        sys.exit(1)
