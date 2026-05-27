"""Motor de transcrição usando OpenAI Whisper.

Não gerencia threads internamente — o chamador (api.py) é responsável
por rodar executar() em uma thread separada.
"""

import os
import whisper
import whisper.audio
import torch
from typing import Callable, Optional

_CHUNK_SEGUNDOS = 30
_SAMPLE_RATE = whisper.audio.SAMPLE_RATE  # 16000 Hz
_CHUNK_SAMPLES = _CHUNK_SEGUNDOS * _SAMPLE_RATE

# Tamanhos aproximados dos modelos em MB (para exibir no modal de download)
_TAMANHO_MODELO_MB = {
    "tiny":   75,
    "base":   142,
    "small":  461,
    "medium": 1500,
    "large":  2900,
}

# Cache padrão do Whisper
_CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "whisper")


def _modelo_em_cache(model_name: str) -> bool:
    """Verifica se o arquivo .pt do modelo já está no cache local."""
    # O Whisper salva como <nome>.pt dentro de ~/.cache/whisper/
    pt = os.path.join(_CACHE_DIR, f"{model_name}.pt")
    return os.path.isfile(pt)


def _detectar_device() -> tuple[str, str | None]:
    """Retorna (device, nome_gpu|None)."""
    if torch.cuda.is_available():
        try:
            nome = torch.cuda.get_device_name(0)
        except Exception:
            nome = "GPU desconhecida"
        return "cuda", nome
    return "cpu", None


class Transcriber:
    """Encapsula a lógica de carregamento do modelo e transcrição de áudio."""

    def __init__(
        self,
        model_name: str = "base",
        language: Optional[str] = None,
        on_progress: Optional[Callable[[int], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
        on_event: Optional[Callable[[str, dict], None]] = None,
    ):
        self.model_name = model_name
        self.language = language
        self.on_progress = on_progress   # % real (modo chunk)
        self.on_status = on_status       # texto descritivo de cada etapa
        self.on_event = on_event         # eventos estruturados (download, device)
        self._cancel_requested = False

    def cancel(self):
        self._cancel_requested = True

    def _opcoes_base(self) -> dict:
        device, _ = _detectar_device()
        return {
            "fp16": device == "cuda",
            **({"language": self.language} if self.language and self.language != "auto" else {}),
        }

    def executar(self, file_path: str) -> list[dict]:
        """
        Executa a transcrição de forma síncrona.
        Deve ser chamado dentro de uma thread separada.
        """
        self._cancel_requested = False
        torch.set_num_threads(4)

        # ── Detecção de device ────────────────────
        device, nome_gpu = _detectar_device()
        self._emitir_evento("device", {"device": device, "nome_gpu": nome_gpu})
        print(f"[transcriber] device: {device}" + (f" ({nome_gpu})" if nome_gpu else ""))

        # ── Download do modelo se necessário ──────
        if not _modelo_em_cache(self.model_name):
            mb_total = _TAMANHO_MODELO_MB.get(self.model_name, 0)
            self._emitir_evento("download:inicio", {
                "modelo": self.model_name,
                "mb_total": mb_total,
            })
            print(f"[transcriber] modelo '{self.model_name}' não encontrado — baixando")

            try:
                # whisper.load_model faz o download automaticamente via urllib;
                # não há API de progresso granular, então monitoramos o tamanho
                # do arquivo em cache em uma thread paralela enquanto o download ocorre.
                self._carregar_modelo_com_progresso(device)
            except Exception as e:
                raise RuntimeError(
                    f"Não foi possível baixar o modelo '{self.model_name}'. "
                    "Verifique sua conexão e tente novamente."
                ) from e

            self._emitir_evento("download:concluido", {"modelo": self.model_name})
        else:
            print(f"[transcriber] modelo '{self.model_name}' encontrado no cache")

        # ── Carrega o modelo ──────────────────────
        self._notificar_status("Carregando modelo Whisper…")
        print(f"[transcriber] carregando modelo '{self.model_name}'")
        try:
            modelo = whisper.load_model(self.model_name, device=device, in_memory=True)
        except Exception as e:
            raise RuntimeError(f"Falha ao carregar modelo '{self.model_name}': {e}")
        print("[transcriber] modelo carregado")

        # ── Lê o áudio ───────────────────────────
        self._notificar_status("Lendo áudio…")
        print(f"[transcriber] lendo áudio: {file_path}")
        try:
            audio = whisper.load_audio(file_path)
        except Exception as e:
            raise RuntimeError(
                f"Falha ao ler o áudio com FFmpeg: {e}\n"
                "Verifique se o FFmpeg está instalado e no PATH do sistema."
            )
        print(f"[transcriber] áudio carregado — {len(audio) / _SAMPLE_RATE:.1f}s")

        # ── Transcrição ───────────────────────────
        self._notificar_status("Transcrevendo… (aguarde)")
        print("[transcriber] iniciando transcrição")
        try:
            resultado = modelo.transcribe(audio, **self._opcoes_base())
            segmentos_raw = resultado.get("segments", [])
            print(f"[transcriber] transcrição concluída — {len(segmentos_raw)} segmentos")
            return self._normalizar(segmentos_raw)
        except Exception as e:
            if not (isinstance(e, MemoryError) or "allocate" in str(e).lower() or "memory" in str(e).lower()):
                raise RuntimeError(f"Falha durante a transcrição: {e}")
            print("[transcriber] MemoryError — entrando em modo chunk")
            return self._transcrever_em_chunks(modelo, audio)

    def _carregar_modelo_com_progresso(self, device: str):
        """
        Dispara o download via whisper.load_model() enquanto monitora o tamanho
        do arquivo .pt crescendo em disco e emite eventos de progresso.
        """
        import threading
        import time

        mb_total = _TAMANHO_MODELO_MB.get(self.model_name, 0)
        pt_path = os.path.join(_CACHE_DIR, f"{self.model_name}.pt")
        concluido = threading.Event()

        def _monitorar():
            while not concluido.is_set():
                if os.path.isfile(pt_path) and mb_total > 0:
                    mb_baixado = os.path.getsize(pt_path) / (1024 * 1024)
                    percent = min(int(mb_baixado / mb_total * 100), 99)
                    self._emitir_evento("download:progresso", {
                        "percent": percent,
                        "mb_baixado": round(mb_baixado, 1),
                        "mb_total": mb_total,
                    })
                time.sleep(0.5)

        monitor = threading.Thread(target=_monitorar, daemon=True)
        monitor.start()

        try:
            # O download acontece aqui — bloqueia até concluir
            whisper.load_model(self.model_name, device=device, in_memory=False,
                               download_root=_CACHE_DIR)
        finally:
            concluido.set()

    def _transcrever_em_chunks(self, modelo, audio) -> list[dict]:
        """Fallback de memória: processa o áudio em pedaços de 30 s."""
        chunks = [audio[i: i + _CHUNK_SAMPLES] for i in range(0, len(audio), _CHUNK_SAMPLES)]
        total = len(chunks)
        print(f"[transcriber] modo chunk — {total} partes de {_CHUNK_SEGUNDOS}s")
        segmentos_raw: list[dict] = []

        for idx, chunk in enumerate(chunks):
            if self._cancel_requested:
                break
            offset = idx * _CHUNK_SEGUNDOS
            chunk_padded = whisper.audio.pad_or_trim(chunk)
            resultado = modelo.transcribe(chunk_padded, **self._opcoes_base())
            for seg in resultado.get("segments", []):
                segmentos_raw.append({
                    "start": seg["start"] + offset,
                    "end":   seg["end"]   + offset,
                    "text":  seg["text"],
                })
            percent = int((idx + 1) / total * 100)
            print(f"[transcriber] chunk {idx + 1}/{total} — {percent}%")
            self._notificar_status(f"Transcrevendo… {percent}%")
            if self.on_progress:
                self.on_progress(percent)

        return self._normalizar(segmentos_raw)

    def _normalizar(self, segmentos_raw: list) -> list[dict]:
        resultado = []
        for seg in segmentos_raw:
            if self._cancel_requested:
                break
            resultado.append({
                "start": seg["start"],
                "end":   seg["end"],
                "text":  seg["text"].strip(),
            })
        return resultado

    def _notificar_status(self, msg: str):
        if self.on_status:
            self.on_status(msg)

    def _emitir_evento(self, evento: str, data: dict):
        """Passa eventos estruturados para cima (api.py repassa ao JS)."""
        if self.on_event:
            self.on_event(evento, data)
