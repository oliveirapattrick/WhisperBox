"""Janela principal do WhisperBox — layout com CTkTabview."""

import os
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox

from src.core.audio import extrair_audio, FORMATOS_SUPORTADOS
from src.core.transcriber import Transcriber
from src.core.exporter import Exporter
from src.utils import config

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

MODELOS = {
    "tiny  — 1 GB RAM":  "tiny",
    "base  — 1 GB RAM":  "base",
    "small — 2 GB RAM":  "small",
    "medium — 5 GB RAM": "medium",
    "large — 10 GB RAM": "large",
}

IDIOMAS = {
    "Automático": "auto",
    "Português":  "pt",
    "Inglês":     "en",
    "Espanhol":   "es",
    "Francês":    "fr",
    "Alemão":     "de",
    "Italiano":   "it",
    "Japonês":    "ja",
}

_FORMATOS = ["txt", "srt", "docx", "json"]

_METODOS_EXPORT = {
    "txt":  ("to_txt",  ".txt"),
    "srt":  ("to_srt",  ".srt"),
    "docx": ("to_docx", ".docx"),
    "json": ("to_json", ".json"),
}

# Cores de feedback
_COR_OK    = ("#2e7d32", "#66bb6a")
_COR_ERRO  = ("#c62828", "#ef5350")
_COR_NEUTRO = ("gray10", "gray90")

# Cores de status do batch
_COR_AGUARDANDO  = ("gray50", "gray60")
_COR_PROCESSANDO = ("#1976d2", "#42a5f5")
_COR_CONCLUIDO   = ("#2e7d32", "#66bb6a")
_COR_ERRO_BATCH  = ("#c62828", "#ef5350")


# ─────────────────────────────────────────────────────────────────────────────
# Item da fila de batch
# ─────────────────────────────────────────────────────────────────────────────

class _ItemFila:
    def __init__(self, caminho: str, frame: ctk.CTkScrollableFrame, linha: int):
        self.caminho = caminho
        self.nome = os.path.basename(caminho)
        self.status = "aguardando"
        self.arquivos_salvos: list[str] = []

        self.label_nome = ctk.CTkLabel(frame, text=self.nome, anchor="w", wraplength=460)
        self.label_nome.grid(row=linha, column=0, padx=(8, 4), pady=3, sticky="ew")

        self.label_status = ctk.CTkLabel(frame, text="Aguardando", width=120, anchor="center")
        self.label_status.grid(row=linha, column=1, padx=4, pady=3)

    def atualizar_status(self, status: str, detalhe: str | None = None):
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
            "erro":        _COR_ERRO_BATCH,
        }
        cor = cores.get(status, _COR_AGUARDANDO)
        self.label_status.configure(text=textos.get(status, status), text_color=cor)

        if status == "concluido" and self.arquivos_salvos:
            nomes = ", ".join(os.path.basename(p) for p in self.arquivos_salvos)
            self.label_nome.configure(text=f"{self.nome}\n→ {nomes}")
        elif status == "erro" and detalhe:
            self.label_nome.configure(text=f"{self.nome}\n⚠ {detalhe[:80]}")


# ─────────────────────────────────────────────────────────────────────────────
# Janela principal
# ─────────────────────────────────────────────────────────────────────────────

class WhisperBoxApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("WhisperBox")
        self.geometry("780x720")
        self.minsize(700, 600)

        self._cfg = config.carregar()

        # Estado da aba Arquivo único
        self._arquivo_selecionado: str | None = None
        self._segmentos: list[dict] = []
        self._transcriber: Transcriber | None = None
        self._after_reset_status: str | None = None

        # Estado da aba Lote
        self._itens_batch: list[_ItemFila] = []
        self._batch_rodando = False
        self._batch_cancelar = False
        self._batch_transcriber: Transcriber | None = None

        self._construir_ui()

    # ─────────────────────────────────────────────
    # Construção — estrutura geral
    # ─────────────────────────────────────────────

    def _construir_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._construir_topo()

        tabs = ctk.CTkTabview(self)
        tabs.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        tabs.add("Arquivo único")
        tabs.add("Lote")

        tabs.tab("Arquivo único").grid_columnconfigure(0, weight=1)
        tabs.tab("Arquivo único").grid_rowconfigure(4, weight=1)
        tabs.tab("Lote").grid_columnconfigure(0, weight=1)
        tabs.tab("Lote").grid_rowconfigure(1, weight=1)

        self._construir_aba_arquivo(tabs.tab("Arquivo único"))
        self._construir_aba_lote(tabs.tab("Lote"))

    # ─────────────────────────────────────────────
    # Topo fixo
    # ─────────────────────────────────────────────

    def _construir_topo(self):
        topo = ctk.CTkFrame(self)
        topo.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        topo.grid_columnconfigure(5, weight=1)  # entry da pasta expande

        # Modelo
        ctk.CTkLabel(topo, text="Modelo:").grid(row=0, column=0, padx=(12, 4), pady=8)
        self.combo_modelo = ctk.CTkComboBox(topo, values=list(MODELOS.keys()), width=210, state="readonly")
        modelo_salvo = self._cfg.get("modelo_padrao", "base")
        self.combo_modelo.set(
            next((k for k, v in MODELOS.items() if v == modelo_salvo), "base  — 1 GB RAM")
        )
        self.combo_modelo.grid(row=0, column=1, padx=4, pady=8)

        # Idioma
        ctk.CTkLabel(topo, text="Idioma:").grid(row=0, column=2, padx=(16, 4), pady=8)
        self.combo_idioma = ctk.CTkComboBox(topo, values=list(IDIOMAS.keys()), width=140, state="readonly")
        idioma_salvo = self._cfg.get("idioma_padrao", "pt")
        self.combo_idioma.set(
            next((k for k, v in IDIOMAS.items() if v == idioma_salvo), "Português")
        )
        self.combo_idioma.grid(row=0, column=3, padx=4, pady=8)

        # Pasta de saída
        ctk.CTkLabel(topo, text="Saída:").grid(row=0, column=4, padx=(16, 4), pady=8)
        self.entry_pasta = ctk.CTkEntry(topo, placeholder_text="mesma pasta do arquivo")
        self.entry_pasta.grid(row=0, column=5, padx=4, pady=8, sticky="ew")
        pasta_salva = self._cfg.get("pasta_saida", "")
        if pasta_salva:
            self.entry_pasta.insert(0, pasta_salva)
        self.entry_pasta.bind("<FocusOut>", self._on_pasta_alterada)

        ctk.CTkButton(topo, text="…", width=32, command=self._selecionar_pasta_saida
                      ).grid(row=0, column=6, padx=(4, 12), pady=8)

    # ─────────────────────────────────────────────
    # Aba "Arquivo único"
    # ─────────────────────────────────────────────

    def _construir_aba_arquivo(self, pai: ctk.CTkFrame):
        # Seleção de arquivo
        frame_arq = ctk.CTkFrame(pai)
        frame_arq.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        frame_arq.grid_columnconfigure(0, weight=1)

        self.label_arquivo = ctk.CTkLabel(
            frame_arq, text="Nenhum arquivo selecionado", anchor="w", wraplength=520
        )
        self.label_arquivo.grid(row=0, column=0, padx=12, pady=10, sticky="ew")
        ctk.CTkButton(
            frame_arq, text="Selecionar arquivo", width=160, command=self._selecionar_arquivo
        ).grid(row=0, column=1, padx=12, pady=10)

        # Botões Transcrever / Cancelar + status
        frame_acao = ctk.CTkFrame(pai)
        frame_acao.grid(row=1, column=0, sticky="ew", padx=8, pady=4)

        self.btn_transcrever = ctk.CTkButton(
            frame_acao, text="Transcrever", width=130, command=self._iniciar_transcricao
        )
        self.btn_transcrever.grid(row=0, column=0, padx=12, pady=8)

        self.btn_cancelar = ctk.CTkButton(
            frame_acao, text="Cancelar", width=100,
            fg_color="#c0392b", hover_color="#922b21",
            state="disabled", command=self._cancelar_transcricao,
        )
        self.btn_cancelar.grid(row=0, column=1, padx=4, pady=8)

        self.label_status = ctk.CTkLabel(frame_acao, text="", anchor="w")
        self.label_status.grid(row=0, column=2, padx=12, pady=8, sticky="w")

        # Barras de progresso
        self.progress_indet = ctk.CTkProgressBar(pai, mode="indeterminate")
        self.progress_indet.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 2))
        self.progress_indet.grid_remove()

        self.progress_bar = ctk.CTkProgressBar(pai, mode="determinate")
        self.progress_bar.grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 2))
        self.progress_bar.set(0)

        # Área de texto
        self.textbox = ctk.CTkTextbox(pai, state="disabled", wrap="word")
        self.textbox.grid(row=4, column=0, sticky="nsew", padx=8, pady=(2, 4))

        # Rodapé: checkboxes de formato + auto-salvar + botões
        frame_rodape = ctk.CTkFrame(pai)
        frame_rodape.grid(row=5, column=0, sticky="ew", padx=8, pady=(0, 8))

        ctk.CTkLabel(frame_rodape, text="Formato:").grid(row=0, column=0, padx=(12, 6), pady=8)

        self._fmt_vars_arquivo: dict[str, ctk.BooleanVar] = {}
        formatos_salvos_arq: list = self._cfg.get("formatos_arquivo", [])
        for i, fmt in enumerate(_FORMATOS, start=1):
            var = ctk.BooleanVar(value=(fmt in formatos_salvos_arq))
            var.trace_add("write", lambda *_, f=fmt: self._persistir_formatos_arquivo())
            self._fmt_vars_arquivo[fmt] = var
            ctk.CTkCheckBox(
                frame_rodape, text=f".{fmt.upper()}", variable=var,
                width=70, checkbox_width=16, checkbox_height=16,
            ).grid(row=0, column=i, padx=4, pady=8)

        # Separador visual
        ctk.CTkFrame(frame_rodape, width=2, fg_color=("gray70", "gray30")
                     ).grid(row=0, column=5, sticky="ns", padx=8, pady=4)

        self._var_auto_salvar = ctk.BooleanVar(
            value=self._cfg.get("auto_salvar_arquivo", False)
        )
        self._var_auto_salvar.trace_add(
            "write", lambda *_: config.definir("auto_salvar_arquivo", self._var_auto_salvar.get())
        )
        ctk.CTkCheckBox(
            frame_rodape, text="Salvar automaticamente ao concluir",
            variable=self._var_auto_salvar, width=230,
            checkbox_width=16, checkbox_height=16,
        ).grid(row=0, column=6, padx=(0, 8), pady=8)

        # Botões de exportação manual
        self._btn_salvar = ctk.CTkButton(
            frame_rodape, text="Salvar selecionados", width=150,
            state="disabled", command=self._salvar_selecionados
        )
        self._btn_salvar.grid(row=0, column=7, padx=4, pady=8)

        self._btn_copiar = ctk.CTkButton(
            frame_rodape, text="Copiar", width=80,
            state="disabled", command=self._copiar
        )
        self._btn_copiar.grid(row=0, column=8, padx=(4, 12), pady=8)

    # ─────────────────────────────────────────────
    # Aba "Lote"
    # ─────────────────────────────────────────────

    def _construir_aba_lote(self, pai: ctk.CTkFrame):
        # Topo da aba: botão adicionar + checkboxes
        frame_topo = ctk.CTkFrame(pai)
        frame_topo.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))

        ctk.CTkButton(
            frame_topo, text="Adicionar arquivos", width=150,
            command=self._batch_adicionar
        ).grid(row=0, column=0, padx=12, pady=8)

        ctk.CTkLabel(frame_topo, text="Exportar como:").grid(row=0, column=1, padx=(16, 6), pady=8)

        self._fmt_vars_batch: dict[str, ctk.BooleanVar] = {}
        formatos_salvos_batch: list = self._cfg.get("formatos_batch", ["txt", "srt"])
        for i, fmt in enumerate(_FORMATOS, start=2):
            var = ctk.BooleanVar(value=(fmt in formatos_salvos_batch))
            var.trace_add("write", lambda *_, f=fmt: self._persistir_formatos_batch())
            self._fmt_vars_batch[fmt] = var
            ctk.CTkCheckBox(
                frame_topo, text=f".{fmt.upper()}", variable=var,
                width=70, checkbox_width=16, checkbox_height=16,
            ).grid(row=0, column=i, padx=4, pady=8)

        ctk.CTkFrame(frame_topo, width=2, fg_color=("gray70", "gray30")
                     ).grid(row=0, column=6, sticky="ns", padx=8, pady=4)

        self._var_auto_salvar_batch = ctk.BooleanVar(
            value=self._cfg.get("auto_salvar_batch", True)
        )
        self._var_auto_salvar_batch.trace_add(
            "write", lambda *_: config.definir("auto_salvar_batch", self._var_auto_salvar_batch.get())
        )
        ctk.CTkCheckBox(
            frame_topo, text="Salvar automaticamente",
            variable=self._var_auto_salvar_batch,
            width=190, checkbox_width=16, checkbox_height=16,
        ).grid(row=0, column=7, padx=(0, 12), pady=8)

        # Lista scrollável
        self._batch_scroll = ctk.CTkScrollableFrame(pai, label_text="")
        self._batch_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        self._batch_scroll.grid_columnconfigure(0, weight=1)

        self._batch_label_vazio = ctk.CTkLabel(
            self._batch_scroll, text="Nenhum arquivo adicionado.", text_color="gray"
        )
        self._batch_label_vazio.grid(row=0, column=0, columnspan=2, pady=20)

        # Status + barra de progresso do lote
        self.label_batch_status = ctk.CTkLabel(pai, text="", anchor="w", text_color="gray")
        self.label_batch_status.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 2))

        self.progress_batch = ctk.CTkProgressBar(pai, mode="determinate")
        self.progress_batch.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.progress_batch.set(0)

        # Botões de controle
        frame_btns = ctk.CTkFrame(pai, fg_color="transparent")
        frame_btns.grid(row=4, column=0, sticky="ew", padx=8, pady=(0, 10))

        self._btn_batch_iniciar = ctk.CTkButton(
            frame_btns, text="Iniciar lote", width=120,
            fg_color="#1565c0", hover_color="#0d47a1",
            state="disabled", command=self._batch_iniciar
        )
        self._btn_batch_iniciar.grid(row=0, column=0, padx=(0, 8), pady=4)

        self._btn_batch_cancelar = ctk.CTkButton(
            frame_btns, text="Cancelar", width=90,
            fg_color="#c0392b", hover_color="#922b21",
            state="disabled", command=self._batch_cancelar
        )
        self._btn_batch_cancelar.grid(row=0, column=1, padx=8, pady=4)

        self._btn_batch_limpar = ctk.CTkButton(
            frame_btns, text="Limpar lista", width=100,
            fg_color="#555", hover_color="#333",
            command=self._batch_limpar
        )
        self._btn_batch_limpar.grid(row=0, column=2, padx=8, pady=4)

    # ─────────────────────────────────────────────
    # Helpers do topo (modelo / idioma / pasta)
    # ─────────────────────────────────────────────

    def _modelo_selecionado(self) -> str:
        return MODELOS.get(self.combo_modelo.get(), "base")

    def _idioma_selecionado(self) -> str | None:
        codigo = IDIOMAS.get(self.combo_idioma.get(), "auto")
        return None if codigo == "auto" else codigo

    def _pasta_saida(self) -> str:
        return self.entry_pasta.get().strip()

    def _selecionar_pasta_saida(self):
        pasta = filedialog.askdirectory(title="Selecionar pasta de saída padrão")
        if pasta:
            self.entry_pasta.delete(0, "end")
            self.entry_pasta.insert(0, pasta)
            config.definir("pasta_saida", pasta)

    def _on_pasta_alterada(self, _event=None):
        config.definir("pasta_saida", self._pasta_saida())

    def _resolver_caminho(self, extensao: str, nome_base: str) -> str | None:
        """Retorna caminho de saída. Se pasta configurada, não abre seletor."""
        pasta = self._pasta_saida()
        if pasta and os.path.isdir(pasta):
            return os.path.join(pasta, nome_base + extensao)
        nomes = {
            ".txt":  ("Arquivo de texto", "*.txt"),
            ".srt":  ("Legenda SRT", "*.srt"),
            ".docx": ("Documento Word", "*.docx"),
            ".json": ("JSON", "*.json"),
        }
        desc, padrao = nomes.get(extensao, ("Arquivo", f"*{extensao}"))
        return filedialog.asksaveasfilename(
            defaultextension=extensao,
            filetypes=[(desc, padrao)],
            initialfile=nome_base,
        ) or None

    # ─────────────────────────────────────────────
    # Persistência de checkboxes
    # ─────────────────────────────────────────────

    def _persistir_formatos_arquivo(self):
        config.definir("formatos_arquivo",
                       [f for f, v in self._fmt_vars_arquivo.items() if v.get()])

    def _persistir_formatos_batch(self):
        config.definir("formatos_batch",
                       [f for f, v in self._fmt_vars_batch.items() if v.get()])

    def _formatos_arquivo_marcados(self) -> list[str]:
        return [f for f, v in self._fmt_vars_arquivo.items() if v.get()]

    def _formatos_batch_marcados(self) -> list[str]:
        return [f for f, v in self._fmt_vars_batch.items() if v.get()]

    # ─────────────────────────────────────────────
    # Aba Arquivo único — lógica
    # ─────────────────────────────────────────────

    def _selecionar_arquivo(self):
        extensoes = " ".join(f"*{ext}" for ext in sorted(FORMATOS_SUPORTADOS))
        caminho = filedialog.askopenfilename(
            title="Selecionar arquivo de áudio ou vídeo",
            filetypes=[("Áudio e Vídeo", extensoes), ("Todos os arquivos", "*.*")],
        )
        if caminho:
            self._arquivo_selecionado = caminho
            self.label_arquivo.configure(text=os.path.basename(caminho))
            self._limpar_transcricao()

    def _iniciar_transcricao(self):
        if not self._arquivo_selecionado:
            messagebox.showwarning("WhisperBox", "Selecione um arquivo primeiro.")
            return

        self._limpar_transcricao()
        self._definir_ui_transcrevendo(True)
        self._atualizar_status("Iniciando…")

        config.definir("modelo_padrao", self._modelo_selecionado())
        config.definir("idioma_padrao", IDIOMAS.get(self.combo_idioma.get(), "pt"))

        self._transcriber = Transcriber(
            model_name=self._modelo_selecionado(),
            language=self._idioma_selecionado(),
            on_progress=lambda p: self.after(0, self._on_progresso_chunk, p),
            on_status=lambda msg: self.after(0, self._atualizar_status, msg),
        )

        print("[app] iniciando thread de transcrição")
        threading.Thread(
            target=self._thread_transcrever,
            args=(self._arquivo_selecionado,),
            daemon=True,
        ).start()

    def _thread_transcrever(self, file_path: str):
        """Thread de background — sem acesso direto a widgets."""
        try:
            extrair_audio(file_path)
        except Exception as e:
            self.after(0, self._on_erro, str(e))
            return

        self.after(0, self._iniciar_progresso_indet)

        try:
            segmentos = self._transcriber.executar(file_path)
        except Exception as e:
            self.after(0, self._on_erro, str(e))
            return

        self.after(0, self._on_transcricao_concluida, segmentos)

    def _cancelar_transcricao(self):
        if self._transcriber:
            self._transcriber.cancel()
        self._atualizar_status("Cancelando…")
        self.btn_cancelar.configure(state="disabled")

    def _on_progresso_chunk(self, percent: int):
        self._parar_progresso_indet()
        self.progress_bar.set(percent / 100)

    def _on_transcricao_concluida(self, segmentos: list[dict]):
        self._segmentos = segmentos
        self._parar_progresso_indet()
        self._definir_ui_transcrevendo(False)
        self.progress_bar.set(1.0)

        if not segmentos:
            self._atualizar_status("Transcrição cancelada ou vazia.")
            return

        self._atualizar_status(f"Concluído — {len(segmentos)} segmentos.")
        self.textbox.configure(state="normal")
        self.textbox.delete("1.0", "end")
        self.textbox.insert("end", "\n".join(seg["text"] for seg in segmentos))
        self.textbox.configure(state="disabled")
        self._btn_salvar.configure(state="normal")
        self._btn_copiar.configure(state="normal")

        # Salva automaticamente se o checkbox estiver marcado
        if self._var_auto_salvar.get():
            self._salvar_selecionados(silencioso=True)

    def _on_erro(self, mensagem: str):
        self._parar_progresso_indet()
        self._definir_ui_transcrevendo(False)
        self._atualizar_status("Erro.")
        messagebox.showerror("WhisperBox — Erro", mensagem)

    # ─────────────────────────────────────────────
    # Exportação — arquivo único
    # ─────────────────────────────────────────────

    def _exporter(self) -> Exporter:
        titulo = os.path.splitext(os.path.basename(self._arquivo_selecionado or ""))[0]
        return Exporter(self._segmentos, titulo=titulo)

    def _salvar_selecionados(self, silencioso: bool = False):
        """Salva nos formatos marcados pelos checkboxes. silencioso=True pula o aviso de nenhum marcado."""
        formatos = self._formatos_arquivo_marcados()
        if not formatos:
            if not silencioso:
                messagebox.showwarning(
                    "WhisperBox", "Marque ao menos um formato antes de salvar."
                )
            return

        nome_base = os.path.splitext(os.path.basename(self._arquivo_selecionado or "transcricao"))[0]
        exp = self._exporter()
        salvos: list[str] = []
        erros: list[str] = []

        pasta = self._pasta_saida()
        for fmt in formatos:
            metodo, ext = _METODOS_EXPORT[fmt]
            if pasta and os.path.isdir(pasta):
                caminho = os.path.join(pasta, nome_base + ext)
            else:
                caminho = self._resolver_caminho(ext, nome_base)
            if not caminho:
                continue  # usuário cancelou o seletor para este formato
            try:
                getattr(exp, metodo)(caminho)
                salvos.append(os.path.basename(caminho))
            except OSError as e:
                erros.append(f"{ext}: {e}")

        if erros:
            self._feedback_status_erro("Erro: " + "; ".join(erros))
        elif salvos:
            self._feedback_status_ok("Salvo: " + ", ".join(salvos))

    def _copiar(self):
        self._exporter().to_clipboard()
        self._btn_copiar.configure(text="Copiado!")
        self.after(2000, lambda: self._btn_copiar.configure(text="Copiar"))

    # ─────────────────────────────────────────────
    # Aba Lote — lógica
    # ─────────────────────────────────────────────

    def _batch_adicionar(self):
        extensoes = " ".join(f"*{ext}" for ext in sorted(FORMATOS_SUPORTADOS))
        caminhos = filedialog.askopenfilenames(
            title="Selecionar arquivos para o lote",
            filetypes=[("Áudio e Vídeo", extensoes), ("Todos os arquivos", "*.*")],
        )
        for caminho in caminhos:
            if any(it.caminho == caminho for it in self._itens_batch):
                continue
            linha = len(self._itens_batch)
            self._itens_batch.append(_ItemFila(caminho, self._batch_scroll, linha))

        self._batch_sync_visibilidade()
        self._batch_sync_botoes()

    def _batch_limpar(self):
        if self._batch_rodando:
            return
        for item in self._itens_batch:
            item.label_nome.destroy()
            item.label_status.destroy()
        self._itens_batch.clear()
        self._batch_sync_visibilidade()
        self.progress_batch.set(0)
        self.label_batch_status.configure(text="")
        self._batch_sync_botoes()

    def _batch_sync_visibilidade(self):
        if self._itens_batch:
            self._batch_label_vazio.grid_remove()
        else:
            self._batch_label_vazio.grid()

    def _batch_sync_botoes(self):
        tem = bool(self._itens_batch)
        self._btn_batch_iniciar.configure(
            state="normal" if (tem and not self._batch_rodando) else "disabled"
        )
        self._btn_batch_limpar.configure(state="disabled" if self._batch_rodando else "normal")
        self._btn_batch_cancelar.configure(state="normal" if self._batch_rodando else "disabled")

    def _batch_iniciar(self):
        if not self._formatos_batch_marcados() and self._var_auto_salvar_batch.get():
            messagebox.showwarning(
                "WhisperBox — Lote",
                "Selecione ao menos um formato de exportação antes de iniciar o lote."
            )
            return

        pendentes = [it for it in self._itens_batch if it.status in ("aguardando", "erro")]
        if not pendentes:
            return

        self._batch_rodando = True
        self._batch_cancelar = False
        self._batch_sync_botoes()

        threading.Thread(target=self._batch_thread, args=(pendentes,), daemon=True).start()

    def _batch_cancelar(self):
        self._batch_cancelar = True
        if self._batch_transcriber:
            self._batch_transcriber.cancel()
        self.after(0, self.label_batch_status.configure, {"text": "Cancelando…"})

    def _batch_thread(self, itens: list[_ItemFila]):
        total = len(itens)
        formatos = self._formatos_batch_marcados()
        auto_salvar = self._var_auto_salvar_batch.get()

        for idx, item in enumerate(itens):
            if self._batch_cancelar:
                break

            self.after(0, item.atualizar_status, "processando")
            self.after(0, self.label_batch_status.configure,
                       {"text": f"Processando {idx + 1}/{total}: {item.nome}"})

            try:
                salvos = self._batch_transcrever_item(item, formatos, auto_salvar)
                item.arquivos_salvos = salvos
                self.after(0, item.atualizar_status, "concluido")
            except Exception as e:
                detalhe = str(e)[:120]
                print(f"[batch] erro em '{item.nome}': {e}")
                self.after(0, item.atualizar_status, "erro", detalhe)

            self.after(0, self.progress_batch.set, (idx + 1) / total)

        if self._batch_cancelar:
            self.after(0, self.label_batch_status.configure, {"text": "Lote cancelado."})
        else:
            ok = sum(1 for it in self._itens_batch if it.status == "concluido")
            err = sum(1 for it in self._itens_batch if it.status == "erro")
            self.after(0, self.label_batch_status.configure,
                       {"text": f"Lote concluído — {ok} ok, {err} erro(s)."})

        self._batch_rodando = False
        self._batch_transcriber = None
        self.after(0, self._batch_sync_botoes)

    def _batch_transcrever_item(
        self, item: _ItemFila, formatos: list[str], auto_salvar: bool
    ) -> list[str]:
        transcriber = Transcriber(
            model_name=self._modelo_selecionado(),
            language=self._idioma_selecionado(),
            on_status=lambda msg: self.after(
                0, self.label_batch_status.configure,
                {"text": f"[{item.nome}] {msg}"}
            ),
        )
        self._batch_transcriber = transcriber
        segmentos = transcriber.executar(item.caminho)

        if not segmentos or not auto_salvar or not formatos:
            return []

        base = os.path.splitext(item.caminho)[0]
        titulo = os.path.basename(base)
        exp = Exporter(segmentos, titulo=titulo)
        salvos: list[str] = []

        pasta = self._pasta_saida()
        for fmt in formatos:
            metodo, ext = _METODOS_EXPORT[fmt]
            caminho = (
                os.path.join(pasta, os.path.basename(base) + ext)
                if pasta and os.path.isdir(pasta)
                else base + ext
            )
            getattr(exp, metodo)(caminho)
            salvos.append(caminho)

        return salvos

    # ─────────────────────────────────────────────
    # Progresso (aba Arquivo único)
    # ─────────────────────────────────────────────

    def _iniciar_progresso_indet(self):
        self.progress_bar.grid_remove()
        self.progress_indet.grid()
        self.progress_indet.start()

    def _parar_progresso_indet(self):
        if not hasattr(self, "progress_indet"):
            return
        self.progress_indet.stop()
        self.progress_indet.grid_remove()
        self.progress_bar.grid()

    # ─────────────────────────────────────────────
    # Feedback de status (label com timer)
    # ─────────────────────────────────────────────

    def _feedback_status_ok(self, mensagem: str, ms: int = 4000):
        self._cancelar_reset_status()
        self.label_status.configure(text=mensagem, text_color=_COR_OK)
        self._after_reset_status = self.after(ms, self._resetar_status)

    def _feedback_status_erro(self, mensagem: str, ms: int = 6000):
        self._cancelar_reset_status()
        self.label_status.configure(text=mensagem, text_color=_COR_ERRO)
        self._after_reset_status = self.after(ms, self._resetar_status)

    def _resetar_status(self):
        self._after_reset_status = None
        self.label_status.configure(text="", text_color=_COR_NEUTRO)

    def _cancelar_reset_status(self):
        if self._after_reset_status:
            self.after_cancel(self._after_reset_status)
            self._after_reset_status = None

    def _atualizar_status(self, texto: str):
        """Status neutro — chamado pelo Transcriber via on_status."""
        self._cancelar_reset_status()
        self.label_status.configure(text=texto, text_color=_COR_NEUTRO)

    # ─────────────────────────────────────────────
    # Helpers de estado da UI
    # ─────────────────────────────────────────────

    def _definir_ui_transcrevendo(self, transcrevendo: bool):
        self.btn_transcrever.configure(state="disabled" if transcrevendo else "normal")
        self.btn_cancelar.configure(state="normal" if transcrevendo else "disabled")
        self.combo_modelo.configure(state="disabled" if transcrevendo else "readonly")
        self.combo_idioma.configure(state="disabled" if transcrevendo else "readonly")

    def _limpar_transcricao(self):
        self._segmentos = []
        self._cancelar_reset_status()
        self._parar_progresso_indet()
        self.progress_bar.set(0)
        self.textbox.configure(state="normal")
        self.textbox.delete("1.0", "end")
        self.textbox.configure(state="disabled")
        if hasattr(self, "_btn_salvar"):
            self._btn_salvar.configure(state="disabled")
        if hasattr(self, "_btn_copiar"):
            self._btn_copiar.configure(state="disabled")
        self._resetar_status()
