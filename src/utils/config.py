"""Leitura e escrita de configurações locais via config.json."""

import json
import os

# Salvo na raiz do projeto (junto ao main.py)
_CAMINHO_CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config.json")

_PADROES: dict = {
    "pasta_saida": "",
    "modelo_padrao": "base",
    "idioma_padrao": "pt",
    "formatos_arquivo": ["txt", "srt"], # checkboxes da aba Arquivo único
    "auto_salvar_arquivo": False,     # checkbox "Salvar automaticamente" na aba Arquivo único
    "formatos_batch": ["txt", "srt"], # checkboxes da aba Lote
    "auto_salvar_batch": True,        # checkbox "Salvar automaticamente" na aba Lote
}


def carregar() -> dict:
    """Retorna as configurações salvas, mescladas com os padrões."""
    if not os.path.isfile(_CAMINHO_CONFIG):
        return dict(_PADROES)
    try:
        with open(_CAMINHO_CONFIG, "r", encoding="utf-8") as f:
            salvo = json.load(f)
        config = dict(_PADROES)
        config.update(salvo)
        return config
    except (json.JSONDecodeError, OSError):
        return dict(_PADROES)


def salvar(config: dict) -> None:
    """Persiste o dicionário de configurações em config.json."""
    try:
        with open(_CAMINHO_CONFIG, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"[config] falha ao salvar configurações: {e}")


def obter(chave: str):
    """Atalho para ler uma chave específica."""
    return carregar().get(chave, _PADROES.get(chave))


def definir(chave: str, valor) -> None:
    """Atalho para atualizar uma única chave e persistir."""
    config = carregar()
    config[chave] = valor
    salvar(config)
