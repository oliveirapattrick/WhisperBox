"""Exportação da transcrição para diferentes formatos."""

import json
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn


def _segundos_para_timestamp(segundos: float) -> str:
    """Converte segundos para HH:MM:SS,mmm (padrão SRT / JSON)."""
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    millis = int(round((segundos - int(segundos)) * 1000))
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{millis:03d}"


def _segundos_para_docx(segundos: float) -> str:
    """Formato de timestamp legível para o .docx: [HH:MM:SS]"""
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    return f"[{horas:02d}:{minutos:02d}:{segs:02d}]"


class Exporter:
    """Exporta segmentos de transcrição para .txt, .srt, .docx, .json ou clipboard."""

    def __init__(self, segmentos: list[dict], titulo: str = "Transcrição"):
        """
        segmentos : lista de dicts com chaves 'start', 'end', 'text'
        titulo    : nome do arquivo original, usado como título no .docx
        """
        self.segmentos = segmentos
        self.titulo = titulo

    def _texto_completo(self) -> str:
        return "\n".join(seg["text"] for seg in self.segmentos)

    # ── .txt ──────────────────────────────────────────────────────────────────

    def to_txt(self, output_path: str) -> None:
        """Texto simples, uma linha por segmento."""
        with open(output_path, "w", encoding="utf-8") as f:
            for seg in self.segmentos:
                f.write(seg["text"] + "\n")

    # ── .srt ──────────────────────────────────────────────────────────────────

    def to_srt(self, output_path: str) -> None:
        """Formato SRT com timestamps."""
        with open(output_path, "w", encoding="utf-8") as f:
            for i, seg in enumerate(self.segmentos, start=1):
                inicio = _segundos_para_timestamp(seg["start"])
                fim = _segundos_para_timestamp(seg["end"])
                f.write(f"{i}\n{inicio} --> {fim}\n{seg['text']}\n\n")

    # ── .docx ─────────────────────────────────────────────────────────────────

    def to_docx(self, output_path: str) -> None:
        """
        Documento Word com:
        - Título = nome do arquivo original
        - Cada segmento em parágrafo próprio
        - Timestamp em negrito + texto em Arial 11pt
        """
        doc = Document()

        # Margens normais (2,54 cm = 914400 EMUs)
        for section in doc.sections:
            section.top_margin = 914400
            section.bottom_margin = 914400
            section.left_margin = 914400
            section.right_margin = 914400

        # Título
        titulo_par = doc.add_heading(self.titulo, level=1)
        self._aplicar_fonte(titulo_par, "Arial", 14, negrito=True)

        doc.add_paragraph()  # espaço após o título

        for seg in self.segmentos:
            par = doc.add_paragraph()

            # Timestamp em negrito
            ts = _segundos_para_docx(seg["start"])
            run_ts = par.add_run(ts + "  ")
            run_ts.bold = True
            self._aplicar_fonte_run(run_ts, "Arial", 11)

            # Texto do segmento
            run_txt = par.add_run(seg["text"])
            self._aplicar_fonte_run(run_txt, "Arial", 11)

        doc.save(output_path)

    def _aplicar_fonte(self, paragrafo, nome: str, tamanho: int, negrito: bool = False):
        for run in paragrafo.runs:
            run.font.name = nome
            run.font.size = Pt(tamanho)
            run.bold = negrito

    def _aplicar_fonte_run(self, run, nome: str, tamanho: int):
        run.font.name = nome
        run.font.size = Pt(tamanho)
        # Garante que o Word use a fonte especificada e não a do tema padrão.
        # run.font.name já cria o rPr/rFonts, mas só define w:ascii via python-docx;
        # forçamos também w:hAnsi para cobrir todos os caracteres do bloco latino.
        rPr = run._element.get_or_add_rPr()
        rFonts = rPr.get_or_add_rFonts()
        rFonts.set(qn("w:ascii"), nome)
        rFonts.set(qn("w:hAnsi"), nome)

    # ── .json ─────────────────────────────────────────────────────────────────

    def to_json(self, output_path: str) -> None:
        """
        Array JSON com campos:
        index, start, end, start_formatted, end_formatted, text
        """
        dados = [
            {
                "index": i,
                "start": seg["start"],
                "end": seg["end"],
                "start_formatted": _segundos_para_timestamp(seg["start"]),
                "end_formatted": _segundos_para_timestamp(seg["end"]),
                "text": seg["text"],
            }
            for i, seg in enumerate(self.segmentos)
        ]
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)

