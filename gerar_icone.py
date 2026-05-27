"""
gerar_icone.py — Gera assets/icon.ico para o WhisperBox.

Requer: pip install Pillow
Executa: python gerar_icone.py
"""

from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:
    raise SystemExit("Pillow nao encontrado. Execute: pip install Pillow")

OUT = Path(__file__).parent / "assets" / "icon.ico"
OUT.parent.mkdir(parents=True, exist_ok=True)

# Paleta — alto contraste para boa leitura em qualquer tamanho
BG        = (18,  18,  24,  255)   # fundo quase preto
DOC_CORPO = (230, 235, 255, 255)   # papel branco-azulado
DOC_FOLD  = (170, 178, 220, 255)   # canto dobrado mais escuro
LINHA     = (120, 128, 175, 210)   # linhas de texto
AZUL      = ( 37,  99, 235, 255)   # acento principal
AZUL_M    = ( 37,  99, 235, 175)   # onda média
AZUL_F    = ( 37,  99, 235, 100)   # onda externa


def _icone(s: int) -> Image.Image:
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d   = ImageDraw.Draw(img)

    # ── Fundo arredondado ─────────────────────────────────────
    r = max(3, s // 6)
    d.rounded_rectangle([0, 0, s-1, s-1], radius=r, fill=BG)

    # ── Documento (ocupa lado esquerdo) ───────────────────────
    dl = round(s * 0.10)
    dr = round(s * 0.56)
    dt = round(s * 0.10)
    db = round(s * 0.88)
    fz = round(s * 0.18)   # canto dobrado

    # corpo
    d.polygon([
        dl,      dt,
        dr - fz, dt,
        dr,      dt + fz,
        dr,      db,
        dl,      db,
    ], fill=DOC_CORPO)

    # canto dobrado
    d.polygon([
        dr - fz, dt,
        dr - fz, dt + fz,
        dr,      dt + fz,
    ], fill=DOC_FOLD)

    # linhas de texto (só em 32px+)
    if s >= 32:
        lx1 = dl + round(s * 0.09)
        lx2 = dr - round(s * 0.10)
        lh  = max(2, round(s * 0.055))
        gap = max(1, round(s * 0.040))
        ly  = dt + fz + round(s * 0.06)
        for i in range(5):
            y0 = ly + i * (lh + gap)
            y1 = y0 + lh
            if y1 > db - round(s * 0.08):
                break
            x2 = lx2 if i != 3 else lx1 + round((lx2 - lx1) * 0.55)
            d.rounded_rectangle([lx1, y0, x2, y1],
                                 radius=max(1, lh // 2), fill=LINHA)

    # ── Ondas sonoras (lado direito) ──────────────────────────
    cx = round(s * 0.745)
    cy = round(s * 0.590)
    lw = max(2, round(s * 0.052))

    raios = [
        (round(s * 0.090), AZUL),
        (round(s * 0.165), AZUL_M),
        (round(s * 0.245), AZUL_F),
    ]
    for raio, cor in raios:
        d.arc([cx - raio, cy - raio, cx + raio, cy + raio],
              start=-58, end=58, fill=cor, width=lw)

    # ponto central
    pr = max(2, round(s * 0.052))
    d.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], fill=AZUL)

    return img


def main():
    # Apaga .ico anterior para forçar regeneração limpa
    if OUT.exists():
        OUT.unlink()

    master   = _icone(512)
    tamanhos = [16, 24, 32, 48, 64, 128, 256]
    frames   = [master.resize((t, t), Image.LANCZOS) for t in tamanhos]

    frames[0].save(
        OUT,
        format="ICO",
        sizes=[(t, t) for t in tamanhos],
        append_images=frames[1:],
    )
    print(f"Icone gerado: {OUT}  ({', '.join(str(t) for t in tamanhos)} px)")


if __name__ == "__main__":
    main()
