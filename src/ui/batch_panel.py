"""Painel de processamento em lote (batch) — Fase 2."""

import os
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox

from src.core.audio import FORMATOS_SUPORTADOS
from src.core.transcriber import Transcriber
from src.core.exporter import Exporter
from src.utils import config

# Cores de status
_COR_AGUARDANDO  = ("#9e9e9e", "#6b6b6b")
_COR_PROCESSANDO = ("#1976d2", "#42a5f5")
_COR_CONCLUIDO   = ("#2e7d32", "#66bb6a")
_COR_ERRO        = ("#c62828", "#ef5350")

# Formatos disponíveis no seletor de exportação do batch
_FORMATOS_DISPONIVEIS = ["txt", "srt", "docx", "json"]


class ItemFila:
    """Representa um arquivo na fila com seus widgets de linha."""

    def __init__(self, caminho: str, frame_pai: ctk.CTkScrollableFrame, linha: int):
        self.caminho = caminho
        self.nome = os.path.basename(caminho)
        self.status = "aguardando"
        self.arquivos_salvos: list[str] = []

        self.label_nome = ctk.CTkLabel(
            frame_pai, text=self.nome, anchor="w", wraplength=300
        )
        self.label_nome.grid(row=linha, column=0, padx=(8, 4), pady=3, sticky="ew")

        self.label_status = ctk.CTkLabel(
            frame_pai, text="Aguardando", width=120, anchor="center"
        )
        self.label_status.grid(row=linha, column=1, padx=4, pady=3)

    def atualizar_status(self, status: str, detalhe: str | None = None):
        """Atualiza texto e cor do label de status. Deve rodar na thread principal."""
        self.status = status

        textos = {
            "aguardando":  "Aguardando",
            "processando": "Processando…",
            "concluido":   "Concluído ✓",
            "erro":        "Erro",
        }
        cores = {
            "aguardando":  _COR_AGUARDANDO,
            "processando": _COR_PROCESSANDO,
            "concluido":   _COR_CONCLUIDO,
            "erro":        _COR_ERRO,
        }
        cor_light, cor_dark = cores.get(status, _COR_AGUARDANDO)
        self.label_status.configure(
            text=textos.get(status, status),
            text_color=(cor_light, cor_dark),
        )

        if status == "concluido" and self.arquivos_salvos:
            # Mostra os nomes dos arquivos gerados abaixo do nome original
            nomes = ", ".join(os.path.basename(p) for p in self.arquivos_salvos)
            self.label_nome.configure(text=f"{self.nome}\n→ {nomes}")
        elif status == "erro" and detalhe:
            self.label_nome.configure(text=f"{self.nome}\n⚠ {detalhe[:70]}")


class BatchPanel(ctk.CTkFrame):
    """Painel lateral de processamento em lote."""

    def __init__(self, master, get_modelo_fn, get_idioma_fn, **kwargs):
        super().__init__(master, **kwargs)

        self._get_modelo = get_modelo_fn
        self._get_idioma = get_idioma_fn
        self._itens: list[ItemFila] = []
        self._rodando = False
        self._cancelar = False
        self._transcriber_atual: Transcriber | None = None

        # Carrega seleção de formatos persistida
        self._cfg = config.carregar()
        self._formatos_vars: dict[str, ctk.BooleanVar] = {}

        self._construir_ui()

    # ──────────────────────────────────────────────
    # Construção do painel
    # ──────────────────────────────────────────────

    def _construir_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Cabeçalho
        ctk.CTkLabel(
            self, text="Processamento em Lote",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, padx=12, pady=(12, 6), sticky="w")

        # Lista de arquivos (área scrollável)
        self._scroll = ctk.CTkScrollableFrame(self, label_text="")
        self._scroll.grid(row=1, column=0, padx=8, pady=4, sticky="nsew")
        self._scroll.grid_columnconfigure(0, weight=1)

        self._label_vazio = ctk.CTkLabel(
            self._scroll, text="Nenhum arquivo adicionado.", text_color="gray"
        )
        self._label_vazio.grid(row=0, column=0, columnspan=2, pady=20)

        # Seletor de formatos de exportação
        frame_formatos = ctk.CTkFrame(self, fg_color="transparent")
        frame_formatos.grid(row=2, column=0, padx=12, pady=(8, 2), sticky="ew")

        ctk.CTkLabel(frame_formatos, text="Exportar como:").grid(
            row=0, column=0, padx=(0, 8), pady=2, sticky="w"
        )

        formatos_salvos: list[str] = self._cfg.get("formatos_batch", ["txt", "srt"])
        for col, fmt in enumerate(_FORMATOS_DISPONIVEIS, start=1):
            var = ctk.BooleanVar(value=(fmt in formatos_salvos))
            var.trace_add("write", lambda *_, f=fmt: self._on_formato_alterado(f))
            self._formatos_vars[fmt] = var
            ctk.CTkCheckBox(
                frame_formatos,
                text=f".{fmt.upper()}",
                variable=var,
                width=70,
                checkbox_width=16,
                checkbox_height=16,
            ).grid(row=0, column=col, padx=4, pady=2)

        # Status geral e barra de progresso do lote
        self.label_lote_status = ctk.CTkLabel(self, text="", anchor="w", text_color="gray")
        self.label_lote_status.grid(row=3, column=0, padx=12, pady=(4, 2), sticky="ew")

        self.progress_lote = ctk.CTkProgressBar(self, mode="determinate")
        self.progress_lote.grid(row=4, column=0, padx=8, pady=(0, 6), sticky="ew")
        self.progress_lote.set(0)

        # Botões de controle
        frame_btns = ctk.CTkFrame(self, fg_color="transparent")
        frame_btns.grid(row=5, column=0, padx=8, pady=(0, 10), sticky="ew")

        self.btn_adicionar = ctk.CTkButton(
            frame_btns, text="Adicionar arquivos", width=140,
            command=self._adicionar_arquivos
        )
        self.btn_adicionar.grid(row=0, column=0, padx=(0, 6), pady=4)

        self.btn_iniciar = ctk.CTkButton(
            frame_btns, text="Iniciar lote", width=100,
            fg_color="#1565c0", hover_color="#0d47a1",
            state="disabled", command=self._iniciar_lote
        )
        self.btn_iniciar.grid(row=0, column=1, padx=6, pady=4)

        self.btn_cancelar_lote = ctk.CTkButton(
            frame_btns, text="Cancelar", width=80,
            fg_color="#c0392b", hover_color="#922b21",
            state="disabled", command=self._cancelar_lote
        )
        self.btn_cancelar_lote.grid(row=0, column=2, padx=6, pady=4)

        self.btn_limpar = ctk.CTkButton(
            frame_btns, text="Limpar", width=70,
            fg_color="#555", hover_color="#333",
            command=self._limpar_lista
        )
        self.btn_limpar.grid(row=0, column=3, padx=(6, 0), pady=4)

    # ──────────────────────────────────────────────
    # Seleção de formatos
    # ──────────────────────────────────────────────

    def _formatos_marcados(self) -> list[str]:
        return [fmt for fmt, var in self._formatos_vars.items() if var.get()]

    def _on_formato_alterado(self, _fmt: str):
        """Persiste a seleção sempre que um checkbox muda."""
        config.definir("formatos_batch", self._formatos_marcados())

    # ──────────────────────────────────────────────
    # Gerenciamento da fila
    # ──────────────────────────────────────────────

    def _adicionar_arquivos(self):
        extensoes = " ".join(f"*{ext}" for ext in sorted(FORMATOS_SUPORTADOS))
        caminhos = filedialog.askopenfilenames(
            title="Selecionar arquivos para o lote",
            filetypes=[("Áudio e Vídeo", extensoes), ("Todos os arquivos", "*.*")],
        )
        for caminho in caminhos:
            if any(it.caminho == caminho for it in self._itens):
                continue
            linha = len(self._itens)
            self._itens.append(ItemFila(caminho, self._scroll, linha))

        self._atualizar_visibilidade_lista()
        self._sincronizar_botoes()

    def _limpar_lista(self):
        if self._rodando:
            return
        for item in self._itens:
            item.label_nome.destroy()
            item.label_status.destroy()
        self._itens.clear()
        self._atualizar_visibilidade_lista()
        self.progress_lote.set(0)
        self.label_lote_status.configure(text="")
        self._sincronizar_botoes()

    def _atualizar_visibilidade_lista(self):
        if self._itens:
            self._label_vazio.grid_remove()
        else:
            self._label_vazio.grid()

    def _sincronizar_botoes(self):
        tem_itens = bool(self._itens)
        self.btn_iniciar.configure(
            state="normal" if (tem_itens and not self._rodando) else "disabled"
        )
        self.btn_adicionar.configure(state="disabled" if self._rodando else "normal")
        self.btn_limpar.configure(state="disabled" if self._rodando else "normal")
        self.btn_cancelar_lote.configure(state="normal" if self._rodando else "disabled")

    # ──────────────────────────────────────────────
    # Execução do lote
    # ──────────────────────────────────────────────

    def _iniciar_lote(self):
        if not self._formatos_marcados():
            messagebox.showwarning(
                "WhisperBox — Batch",
                "Selecione ao menos um formato de exportação antes de iniciar o lote."
            )
            return

        pendentes = [it for it in self._itens if it.status in ("aguardando", "erro")]
        if not pendentes:
            return

        self._rodando = True
        self._cancelar = False
        self._sincronizar_botoes()

        threading.Thread(target=self._thread_lote, args=(pendentes,), daemon=True).start()

    def _cancelar_lote(self):
        self._cancelar = True
        if self._transcriber_atual:
            self._transcriber_atual.cancel()
        self.after(0, self._atualizar_status_lote, "Cancelando…")

    def _thread_lote(self, itens: list[ItemFila]):
        """Processa cada arquivo em sequência — erros individuais não param o lote."""
        total = len(itens)
        formatos = self._formatos_marcados()

        for idx, item in enumerate(itens):
            if self._cancelar:
                break

            self.after(0, item.atualizar_status, "processando")
            self.after(0, self._atualizar_status_lote,
                       f"Processando {idx + 1}/{total}: {item.nome}")

            try:
                salvos = self._transcrever_item(item, formatos)
                item.arquivos_salvos = salvos
                self.after(0, item.atualizar_status, "concluido")
            except Exception as e:
                detalhe = str(e)[:120]
                print(f"[batch] erro em '{item.nome}': {e}")
                self.after(0, item.atualizar_status, "erro", detalhe)

            self.after(0, self.progress_lote.set, (idx + 1) / total)

        if self._cancelar:
            self.after(0, self._atualizar_status_lote, "Lote cancelado.")
        else:
            concluidos = sum(1 for it in self._itens if it.status == "concluido")
            erros = sum(1 for it in self._itens if it.status == "erro")
            self.after(0, self._atualizar_status_lote,
                       f"Lote concluído — {concluidos} ok, {erros} erro(s).")

        self._rodando = False
        self._transcriber_atual = None
        self.after(0, self._sincronizar_botoes)

    def _transcrever_item(self, item: ItemFila, formatos: list[str]) -> list[str]:
        """
        Transcreve um arquivo e exporta nos formatos marcados.
        Retorna lista com os caminhos dos arquivos gerados.
        """
        transcriber = Transcriber(
            model_name=self._get_modelo(),
            language=self._get_idioma(),
            on_status=lambda msg: self.after(
                0, self._atualizar_status_lote, f"[{item.nome}] {msg}"
            ),
        )
        self._transcriber_atual = transcriber

        segmentos = transcriber.executar(item.caminho)
        if not segmentos:
            return []  # cancelado ou vazio

        base = os.path.splitext(item.caminho)[0]
        titulo = os.path.basename(base)
        exporter = Exporter(segmentos, titulo=titulo)

        metodos = {
            "txt":  ("to_txt",  ".txt"),
            "srt":  ("to_srt",  ".srt"),
            "docx": ("to_docx", ".docx"),
            "json": ("to_json", ".json"),
        }
        salvos: list[str] = []
        for fmt in formatos:
            if fmt not in metodos:
                continue
            metodo, ext = metodos[fmt]
            caminho_saida = base + ext
            getattr(exporter, metodo)(caminho_saida)
            salvos.append(caminho_saida)

        return salvos

    def _atualizar_status_lote(self, texto: str):
        self.label_lote_status.configure(text=texto)
