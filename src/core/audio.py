"""Validação de formato de arquivo — sem conversão prévia.

O Whisper carrega o áudio diretamente via whisper.load_audio(),
que usa FFmpeg com pipe streaming e não bufferiza o arquivo inteiro na memória.
O pydub não é mais usado no fluxo de transcrição.
"""

import os

# Todos os formatos que o FFmpeg (e portanto whisper.load_audio) suporta diretamente
FORMATOS_SUPORTADOS = {
    ".mp3", ".wav", ".m4a", ".ogg", ".flac",   # áudio
    ".mp4", ".mkv", ".mov", ".webm",            # vídeo
}


def validar_arquivo(file_path: str) -> str:
    """
    Valida se o arquivo existe e tem extensão suportada.
    Retorna o caminho original — sem conversão ou cópia.
    Levanta ValueError/FileNotFoundError em caso de problema.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

    extensao = os.path.splitext(file_path)[1].lower()
    if extensao not in FORMATOS_SUPORTADOS:
        raise ValueError(
            f"Formato '{extensao}' não suportado. "
            f"Use: {', '.join(sorted(FORMATOS_SUPORTADOS))}"
        )

    return file_path


# Mantido por compatibilidade com chamadas existentes em app.py e test_core.py.
# Retorna (caminho_original, False) — nunca cria arquivo temporário.
def extrair_audio(file_path: str) -> tuple[str, bool]:
    return validar_arquivo(file_path), False
