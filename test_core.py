"""
Teste de validação do motor de transcrição — sem UI.

Uso:
    python test_core.py
"""

import os
import sys

from src.core.audio import extrair_audio
from src.core.transcriber import Transcriber
from src.core.exporter import Exporter


def main():
    print("=" * 60)
    print("  WhisperBox — Teste do Core")
    print("=" * 60)

    caminho = input("\nCaminho do arquivo de áudio/vídeo: ").strip().strip('"')

    if not os.path.isfile(caminho):
        print(f"\nErro: arquivo não encontrado: {caminho}")
        sys.exit(1)

    # Extração de áudio
    print("\n[1/3] Extraindo áudio…")
    try:
        caminho_audio, eh_temp = extrair_audio(caminho)
    except Exception as e:
        print(f"Erro na extração de áudio: {e}")
        sys.exit(1)

    if eh_temp:
        print(f"      Arquivo temporário criado: {caminho_audio}")
    else:
        print(f"      Usando arquivo diretamente: {caminho_audio}")

    # Transcrição
    print("\n[2/3] Transcrevendo com modelo 'tiny' + idioma 'pt'…")
    print("      Modo: CPU / FP32 (fp16=False, threads=4)")
    print("      (pode demorar na primeira execução — download do modelo)")
    print("      Se faltar RAM, o motor entrará em modo chunk automático (30 s/parte)")

    def on_progress(percent: int):
        print(f"      Progresso: {percent}%", end="\r")

    transcriber = Transcriber(model_name="tiny", language="pt", on_progress=on_progress)
    future = transcriber.transcrever(caminho_audio)

    try:
        segmentos = future.result()
    except Exception as e:
        print(f"\nErro na transcrição: {e}")
        if eh_temp and os.path.exists(caminho_audio):
            os.unlink(caminho_audio)
        sys.exit(1)

    print()  # nova linha após progresso

    # Exibição dos segmentos no terminal
    print(f"\n[3/3] {len(segmentos)} segmentos transcritos:\n")
    for seg in segmentos:
        inicio = f"{seg['start']:.1f}s"
        fim = f"{seg['end']:.1f}s"
        print(f"  [{inicio} → {fim}]  {seg['text']}")

    # Exportação
    exporter = Exporter(segmentos)
    exporter.to_txt("test_output.txt")
    exporter.to_srt("test_output.srt")

    print("\n" + "=" * 60)
    print("  Arquivos salvos:")
    print("    test_output.txt")
    print("    test_output.srt")
    print("=" * 60)

    if eh_temp and os.path.exists(caminho_audio):
        os.unlink(caminho_audio)

    transcriber.shutdown()


if __name__ == "__main__":
    main()
