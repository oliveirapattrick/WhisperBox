# WhisperBox

Transcritor local de áudio e vídeo para Windows, powered by [OpenAI Whisper](https://github.com/openai/whisper).

Toda a transcrição acontece **offline, na sua máquina** — nenhum arquivo é enviado para servidores externos.

---

## Interface

- **Aba Arquivo único** — arraste ou selecione um arquivo, escolha o modelo e idioma, transcreva e exporte
- **Aba Lote** — processe vários arquivos em sequência com exportação automática
- Exportação para `.txt`, `.srt`, `.docx` e `.json`
- Detecção automática de GPU (CUDA) com badge de status
- Download automático do modelo Whisper na primeira execução

---

## Requisitos

- Windows 10 ou 11 (64-bit)
- Python 3.10 ou superior
- FFmpeg instalado e no PATH (para desenvolvimento; o `.exe` já inclui o FFmpeg)

---

## Instalação para desenvolvimento

```bash
git clone https://github.com/oliveirapattrick/WhisperBox.git
cd WhisperBox
pip install -r requirements.txt
python main.py
```

---

## Gerar o executável (.exe)

```bash
build.bat
```

O script baixa o FFmpeg automaticamente, gera o ícone e empacota tudo em `dist\WhisperBox.exe` via PyInstaller. O usuário final não precisa instalar nada.

---

## Modelos disponíveis

| Modelo | RAM necessária | Velocidade | Precisão |
|--------|---------------|------------|----------|
| tiny   | ~1 GB         | Muito rápida | Básica |
| base   | ~1 GB         | Rápida       | Boa    |
| small  | ~2 GB         | Moderada     | Ótima  |
| medium | ~5 GB         | Lenta        | Excelente |
| large  | ~10 GB        | Muito lenta  | Máxima |

O modelo é baixado automaticamente na primeira transcrição e armazenado em `~/.cache/whisper/`.

---

## Formatos de entrada suportados

`.mp3` `.wav` `.m4a` `.ogg` `.flac` `.mp4` `.mkv` `.mov` `.webm`

---

## Formatos de exportação

| Formato | Descrição |
|---------|-----------|
| `.txt`  | Texto simples, uma linha por segmento |
| `.srt`  | Legenda com timestamps (compatível com qualquer player) |
| `.docx` | Documento Word com timestamps em negrito |
| `.json` | Dados estruturados com índice, timestamps e texto |

---

## Licença

MIT — livre para uso pessoal e comercial.

---

*Created by Pattrick Oliveira 🇧🇷*
