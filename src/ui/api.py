"""Camada de API entre o frontend HTML e o backend Python.

Todos os métodos públicos desta classe ficam acessíveis no JS via
window.pywebview.api.<método>().
"""

import base64
import json
import os
import subprocess
import threading

import webview

from src.core.audio import validar_arquivo, FORMATOS_SUPORTADOS
from src.core.exporter import Exporter
from src.core.transcriber import Transcriber
from src.utils import config

# Mapeamento formato → (método do Exporter, extensão)
_METODOS_EXPORT = {
    "txt":  ("to_txt",  ".txt"),
    "srt":  ("to_srt",  ".srt"),
    "docx": ("to_docx", ".docx"),
    "json": ("to_json", ".json"),
}


class WhisperBoxAPI:
    """API exposta ao JavaScript via window.pywebview.api."""

    def __init__(self):
        self._window: webview.Window | None = None   # injetado pelo main.py após criação
        self._transcriber: Transcriber | None = None
        self._batch_cancelar = False
        self._batch_transcriber: Transcriber | None = None

    # ─────────────────────────────────────────────
    # Diálogos de sistema
    # ─────────────────────────────────────────────

    def selecionar_arquivo(self) -> dict:
        """Abre diálogo de arquivo único. Retorna {path, nome} ou {path: None}."""
        extensoes_str = ";".join(f"*{e}" for e in sorted(FORMATOS_SUPORTADOS))
        resultado = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=(f"Áudio e Vídeo ({extensoes_str})", "Todos os arquivos (*.*)"),
        )
        if resultado:
            caminho = resultado[0]
            return {"path": caminho, "nome": os.path.basename(caminho)}
        return {"path": None, "nome": None}

    def selecionar_arquivos(self) -> list[dict]:
        """Abre diálogo de múltiplos arquivos para batch."""
        extensoes_str = ";".join(f"*{e}" for e in sorted(FORMATOS_SUPORTADOS))
        resultado = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=True,
            file_types=(f"Áudio e Vídeo ({extensoes_str})", "Todos os arquivos (*.*)"),
        )
        if resultado:
            return [{"path": c, "nome": os.path.basename(c)} for c in resultado]
        return []

    def selecionar_pasta(self) -> dict:
        """Abre diálogo de seleção de pasta."""
        resultado = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if resultado:
            return {"path": resultado[0]}
        return {"path": None}

    # ─────────────────────────────────────────────
    # Transcrição de arquivo único
    # ─────────────────────────────────────────────

    def transcrever(self, file_path: str, modelo: str, idioma: str) -> dict:
        """
        Inicia a transcrição em thread separada.
        Retorna {"ok": True} imediatamente.
        Progresso/conclusão/erro chegam ao JS via eventos CustomEvent.
        """
        try:
            validar_arquivo(file_path)
        except Exception as e:
            return {"ok": False, "erro": str(e)}

        idioma_codigo = None if idioma == "auto" else idioma

        self._transcriber = Transcriber(
            model_name=modelo,
            language=idioma_codigo,
            on_progress=lambda p: self._emitir("progresso", {"percent": p}),
            on_status=lambda msg: self._emitir("status", {"mensagem": msg}),
            on_event=self._emitir,
        )

        threading.Thread(
            target=self._thread_transcrever,
            args=(file_path,),
            daemon=True,
        ).start()

        return {"ok": True}

    def _thread_transcrever(self, file_path: str):
        try:
            segmentos = self._transcriber.executar(file_path)
        except Exception as e:
            self._emitir("erro", {"mensagem": str(e)})
            return

        texto = "\n".join(s["text"] for s in segmentos)
        self._emitir("concluido", {"segmentos": segmentos, "texto": texto})

    def cancelar(self) -> dict:
        if self._transcriber:
            self._transcriber.cancel()
        return {"ok": True}

    # ─────────────────────────────────────────────
    # Exportação
    # ─────────────────────────────────────────────

    def exportar(
        self,
        formato: str,
        segmentos: list[dict],
        nome_arquivo: str,
        pasta_saida: str = "",
    ) -> dict:
        """
        Salva a transcrição no formato pedido.
        Se pasta_saida for uma pasta válida, salva diretamente.
        Caso contrário, abre diálogo save-as.
        """
        if formato not in _METODOS_EXPORT:
            return {"ok": False, "erro": f"Formato desconhecido: {formato}"}

        metodo, ext = _METODOS_EXPORT[formato]
        nome_base = os.path.splitext(nome_arquivo)[0]

        if pasta_saida and os.path.isdir(pasta_saida):
            caminho = os.path.join(pasta_saida, nome_base + ext)
        else:
            nomes_tipo = {
                ".txt":  "Arquivo de texto (*.txt)",
                ".srt":  "Legenda SRT (*.srt)",
                ".docx": "Documento Word (*.docx)",
                ".json": "JSON (*.json)",
            }
            resultado = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=nome_base + ext,
                file_types=(nomes_tipo.get(ext, f"*{ext}"),),
            )
            if not resultado:
                return {"ok": False, "erro": "cancelado"}
            caminho = resultado if isinstance(resultado, str) else resultado[0]

        try:
            exp = Exporter(segmentos, titulo=nome_base)
            getattr(exp, metodo)(caminho)
            return {"ok": True, "caminho": caminho, "nome": os.path.basename(caminho)}
        except Exception as e:
            return {"ok": False, "erro": str(e)}

    def copiar_texto(self, texto: str) -> dict:
        """Copia texto para a área de transferência via PowerShell (sem tkinter)."""
        try:
            subprocess.run(
                ["powershell", "-command", f"Set-Clipboard -Value @'\n{texto}\n'@"],
                check=True,
                capture_output=True,
            )
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "erro": str(e)}

    # ─────────────────────────────────────────────
    # Batch
    # ─────────────────────────────────────────────

    def iniciar_lote(
        self,
        arquivos: list[dict],
        formatos: list[str],
        modelo: str,
        idioma: str,
        pasta_saida: str = "",
        auto_salvar: bool = True,
    ) -> dict:
        """
        Inicia processamento em lote em thread separada.
        Retorna {"ok": True} imediatamente.
        """
        self._batch_cancelar = False
        idioma_codigo = None if idioma == "auto" else idioma

        threading.Thread(
            target=self._thread_lote,
            args=(arquivos, formatos, modelo, idioma_codigo, pasta_saida, auto_salvar),
            daemon=True,
        ).start()
        return {"ok": True}

    def cancelar_lote(self) -> dict:
        self._batch_cancelar = True
        if self._batch_transcriber:
            self._batch_transcriber.cancel()
        return {"ok": True}

    def _thread_lote(
        self,
        arquivos: list[dict],
        formatos: list[str],
        modelo: str,
        idioma: str | None,
        pasta_saida: str,
        auto_salvar: bool,
    ):
        total = len(arquivos)

        for idx, arq in enumerate(arquivos):
            if self._batch_cancelar:
                break

            caminho = arq["path"]
            nome = arq["nome"]

            self._emitir("lote:progresso", {
                "index": idx,
                "status": "processando",
                "mensagem": f"Processando: {nome}",
            })

            try:
                transcriber = Transcriber(
                    model_name=modelo,
                    language=idioma,
                    on_status=lambda msg, n=nome: self._emitir(
                        "lote:progresso",
                        {"index": idx, "status": "processando", "mensagem": f"[{n}] {msg}"},
                    ),
                    on_event=self._emitir,
                )
                self._batch_transcriber = transcriber
                segmentos = transcriber.executar(caminho)

                salvos: list[str] = []
                if segmentos and auto_salvar and formatos:
                    base = os.path.splitext(caminho)[0]
                    titulo = os.path.basename(base)
                    exp = Exporter(segmentos, titulo=titulo)
                    for fmt in formatos:
                        if fmt not in _METODOS_EXPORT:
                            continue
                        metodo, ext = _METODOS_EXPORT[fmt]
                        destino = (
                            os.path.join(pasta_saida, os.path.basename(base) + ext)
                            if pasta_saida and os.path.isdir(pasta_saida)
                            else base + ext
                        )
                        getattr(exp, metodo)(destino)
                        salvos.append(os.path.basename(destino))

                self._emitir("lote:progresso", {
                    "index": idx,
                    "status": "concluido",
                    "mensagem": (
                        "Salvo: " + ", ".join(salvos) if salvos else "Concluído (sem exportação)"
                    ),
                    "arquivos_salvos": salvos,
                })

            except Exception as e:
                self._emitir("lote:progresso", {
                    "index": idx,
                    "status": "erro",
                    "mensagem": str(e)[:150],
                })

        ok = sum(
            1 for i, arq in enumerate(arquivos)
            # contagem feita via evento — aqui apenas emitimos o resumo final
        )
        self._emitir("lote:concluido", {
            "cancelado": self._batch_cancelar,
            "total": total,
        })
        self._batch_transcriber = None

    # ─────────────────────────────────────────────
    # Configurações
    # ─────────────────────────────────────────────

    def get_config(self) -> dict:
        return config.carregar()

    def salvar_config(self, cfg: dict) -> dict:
        config.salvar(cfg)
        return {"ok": True}

    # ─────────────────────────────────────────────
    # Helper interno
    # ─────────────────────────────────────────────

    def _emitir(self, evento: str, data: dict):
        """
        Dispara um CustomEvent no JS: whisper:<evento>.
        Usa base64 para evitar qualquer problema de escape com aspas ou
        barras invertidas no conteúdo da transcrição.
        """
        if not self._window:
            return
        payload_b64 = base64.b64encode(
            json.dumps(data, ensure_ascii=True).encode("ascii")
        ).decode("ascii")
        self._window.evaluate_js(
            f"window.dispatchEvent(new CustomEvent('whisper:{evento}',{{"
            f"detail: JSON.parse(atob('{payload_b64}'))}}));"
        )
