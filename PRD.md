# WhisperBox — PRD v1.0

**Autor:** Pattrick Oliveira  
**Data:** Maio 2026  
**Público:** Uso interno — agência  
**Stack:** Python + CustomTkinter  

---

## 01 — Visão geral

WhisperBox é um aplicativo desktop Windows para transcrição local de áudio e vídeo. Roda 100% offline usando o modelo Whisper da OpenAI, sem envio de dados para servidores externos. Desenvolvido para uso interno da agência, com foco em velocidade de operação, processamento em lote e múltiplos formatos de exportação.

---

## 02 — Contexto e problema

Transcrever conteúdo de clientes (entrevistas, podcasts, reuniões, vídeos) é uma tarefa recorrente na operação da agência. As soluções online cobram por minuto, exigem upload dos arquivos e não funcionam offline. WhisperBox elimina esse custo e mantém os arquivos dos clientes privados.

---

## 03 — Definições do projeto

| Campo | Valor |
|---|---|
| Plataforma | Windows 10 / 11 |
| Motor de transcrição | OpenAI Whisper (local) |
| Stack principal | Python + CustomTkinter |
| Distribuição | .exe via PyInstaller |
| Público | Equipe interna |
| Conexão necessária | Nenhuma (offline) |

---

## 04 — Requisitos funcionais

> Prioridades: 🔴 MVP obrigatório · 🟡 Importante · 🟢 Nice to have

### Transcrição

- 🔴 Importar arquivos de áudio e vídeo por drag & drop ou seletor de arquivo
  - Formatos suportados: `mp3`, `mp4`, `wav`, `m4a`, `mkv`, `mov`, `webm`, `ogg`, `flac`
- 🔴 Selecionar modelo Whisper antes de transcrever (`tiny`, `base`, `small`, `medium`, `large`) com indicador de RAM necessária por modelo
- 🔴 Selecionar idioma do áudio (ou detecção automática)
- 🔴 Barra de progresso em tempo real durante a transcrição
- 🟡 Cancelar transcrição em andamento
- 🟡 Exibir tempo estimado restante durante processamento

### Exportação

- 🔴 Exportar transcrição nos formatos: `.txt`, `.srt`, `.docx`, `.json`
  - `.json` deve conter timestamps por segmento
- 🔴 Copiar transcrição para área de transferência com um clique
- 🟡 Configurar pasta de saída padrão para os arquivos exportados
- 🟢 Abrir automaticamente a pasta de destino após exportar

### Batch (processamento em lote)

- 🔴 Adicionar múltiplos arquivos à fila de transcrição
- 🔴 Fila visual com status por item: `aguardando`, `processando`, `concluído`, `erro`
- 🔴 Processar arquivos em sequência (um de cada vez)
- 🟢 Notificação sonora ou toast ao concluir o lote

### UI / UX

- 🟢 Pré-visualizar transcrição com scroll antes de exportar
- 🟢 Indicador visual do modelo carregado em memória

---

## 05 — Requisitos não-funcionais

- 🔴 **Privacidade:** 100% offline — nenhum dado sai da máquina local
- 🔴 **Responsividade:** UI não trava durante transcrição (processamento em thread separada)
- 🔴 **Distribuição:** Empacotado como único `.exe` sem necessidade de instalar Python
- 🟡 **Performance:** Suporte a GPU via CUDA para acelerar transcrição quando disponível
- 🟡 **Tamanho:** `.exe` abaixo de 500MB — modelo Whisper baixado na primeira execução e cacheado localmente

---

## 06 — Stack técnica

| Camada | Tecnologia | Motivo |
|---|---|---|
| UI | CustomTkinter | Visual moderno, nativo Windows |
| Motor ASR | openai-whisper | Local, multilíngue, preciso |
| Áudio/vídeo | FFmpeg + pydub | Extração e conversão de formatos |
| Exportação DOCX | python-docx | Geração de arquivos .docx |
| Threading | concurrent.futures | UI responsiva durante transcrição |
| Empacotamento | PyInstaller | Gera .exe standalone |

### Dependências principais (`requirements.txt`)

```
openai-whisper
customtkinter
python-docx
pydub
torch
ffmpeg-python
```

> **Nota:** O FFmpeg deve ser empacotado junto no `.exe` via PyInstaller com o binário estático do Windows para evitar problemas de PATH na máquina do usuário.

---

## 07 — Estrutura de pastas sugerida

```
WhisperBox/
├── main.py                  # Entry point
├── requirements.txt
├── PRD.md
├── assets/
│   └── icon.ico
├── src/
│   ├── ui/
│   │   ├── app.py           # Janela principal (CustomTkinter)
│   │   ├── batch_panel.py   # Painel de fila de arquivos
│   │   └── settings.py      # Tela de configurações
│   ├── core/
│   │   ├── transcriber.py   # Lógica de transcrição (Whisper)
│   │   ├── exporter.py      # Exportação txt/srt/docx/json
│   │   └── audio.py         # Extração de áudio via FFmpeg/pydub
│   └── utils/
│       ├── config.py        # Leitura/escrita de configurações locais
│       └── helpers.py       # Funções auxiliares
└── build/                   # Output do PyInstaller (não commitar)
```

---

## 08 — Roadmap de desenvolvimento

### Fase 1 — Core funcional (~1 semana)
- [ ] Setup do projeto + ambiente Python
- [ ] Integração com Whisper (transcrição de 1 arquivo)
- [ ] Exportação `.txt` e `.srt` funcionando
- [ ] UI básica com CustomTkinter

### Fase 2 — Batch + exportações completas (~1 semana)
- [ ] Fila de arquivos (batch) com status por item
- [ ] Exportação `.docx` e `.json` com timestamps
- [ ] Copy to clipboard
- [ ] Barra de progresso + cancelamento

### Fase 3 — Polimento + distribuição (~3 dias)
- [ ] Tela de configurações (pasta de saída, modelo padrão)
- [ ] Suporte CUDA (GPU) quando disponível
- [ ] Empacotamento com PyInstaller
- [ ] Testes em máquinas sem Python instalado

---

## 09 — Riscos e mitigações

| Risco | Severidade | Mitigação |
|---|---|---|
| `.exe` muito grande por incluir modelo Whisper | Alta | Baixar o modelo na primeira execução e cachear localmente. Usuário escolhe o modelo (tiny ≈ 75MB, large ≈ 3GB). |
| UI travada durante transcrição longa | Alta | Toda transcrição roda em thread separada via `concurrent.futures`. CustomTkinter atualiza progresso via `.after()`. |
| FFmpeg não encontrado no PATH | Média | Empacotar FFmpeg junto no `.exe` via PyInstaller com binário estático do Windows. |
| Precisão baixa em áudios ruidosos | Média | Expor seleção de modelo (small → large) e opção de prompt inicial para dar contexto ao Whisper. |

---

## 10 — Fora do escopo (v1)

- Diarização de falantes (identificar quem fala)
- Resumo com IA
- Histórico de transcrições anteriores
- Integração com APIs externas
- Versão web ou mobile

---

## 11 — Critérios de aceite do MVP

O MVP está completo quando:

1. É possível arrastar um arquivo `.mp4` para a janela e receber um `.txt` e `.srt` corretos
2. A fila de batch processa 3+ arquivos sem travar a UI
3. O `.docx` exportado abre corretamente no Word
4. O `.json` exportado contém `start`, `end` e `text` por segmento
5. O `.exe` roda em uma máquina Windows sem Python instalado
