"""Configuração do LLM do agente: Qwen 3.5 rodando localmente pelo Ollama.

A aplicação usa um único modelo, o Qwen 3.5 (Alibaba, pesos abertos), servido pelo
Ollama na própria máquina e integrado ao LangChain pelo pacote ``langchain-ollama``.
Não há chave de API: basta o Ollama estar em execução com o modelo baixado.

Variáveis de ambiente (arquivo .env, todas opcionais):
    QWEN_MODELO      tag do modelo no Ollama (padrão: qwen3.5:4b)
    OLLAMA_URL       endereço do servidor Ollama (padrão: http://localhost:11434)
    QWEN_CONTEXTO    janela de contexto em tokens (padrão: 16384)
    QWEN_RACIOCINIO  "true" liga o modo thinking do Qwen 3.5 (mais lento, raciocínio visível)
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import requests
from dotenv import load_dotenv
from langchain_ollama import ChatOllama

load_dotenv()

# Tamanhos do Qwen 3.5 com suporte a ferramentas publicados no Ollama (tag: descrição).
MODELOS_QWEN = {
    "qwen3.5:4b": "4B — padrão (3,3 GB), roda bem em notebook sem GPU",
    "qwen3.5:9b": "9B — mais preciso (6,6 GB), mais lento sem GPU",
    "qwen3.5:27b": "27B — mais preciso (17 GB), pede GPU ou bastante RAM",
    "qwen3.5:35b-a3b": "35B MoE com 3B ativos — preciso e relativamente rápido (22 GB)",
}
MODELO_PADRAO = "qwen3.5:4b"
URL_OLLAMA_PADRAO = "http://localhost:11434"
# O Ollama usa por padrão uma janela pequena; as observações das tools (até ~60 semanas)
# mais o histórico da conversa precisam de mais espaço, senão o início é cortado sem aviso.
CONTEXTO_PADRAO = 16384


class ErroConfiguracao(RuntimeError):
    """Ollama fora do ar, modelo não baixado ou configuração inválida."""


@dataclass(frozen=True)
class ConfiguracaoQwen:
    """Parâmetros de execução do Qwen 3.5 no Ollama."""

    modelo: str = MODELO_PADRAO
    url_ollama: str = URL_OLLAMA_PADRAO
    contexto: int = CONTEXTO_PADRAO
    raciocinio: bool = False

    @classmethod
    def do_ambiente(cls) -> "ConfiguracaoQwen":
        """Lê a configuração das variáveis de ambiente / .env."""
        try:
            contexto = int(os.getenv("QWEN_CONTEXTO", CONTEXTO_PADRAO))
        except ValueError as erro:
            raise ErroConfiguracao("QWEN_CONTEXTO deve ser um número inteiro de tokens.") from erro
        return cls(
            modelo=os.getenv("QWEN_MODELO", MODELO_PADRAO),
            url_ollama=os.getenv("OLLAMA_URL", URL_OLLAMA_PADRAO).rstrip("/"),
            contexto=contexto,
            raciocinio=os.getenv("QWEN_RACIOCINIO", "false").strip().lower() in {"1", "true", "sim"},
        )


def verificar_ollama(config: ConfiguracaoQwen) -> None:
    """Confere se o Ollama responde e se o modelo do Qwen 3.5 já foi baixado.

    Raises:
        ErroConfiguracao: com a instrução exata para o usuário resolver o problema.
    """
    if not config.modelo.startswith("qwen3.5"):
        raise ErroConfiguracao(
            f"Modelo '{config.modelo}' não suportado: a aplicação usa apenas o Qwen 3.5 "
            f"(ex.: {', '.join(MODELOS_QWEN)})."
        )
    try:
        resposta = requests.get(f"{config.url_ollama}/api/tags", timeout=5)
        resposta.raise_for_status()
        instalados = {modelo["name"] for modelo in resposta.json().get("models", [])}
    except (requests.RequestException, ValueError) as erro:
        raise ErroConfiguracao(
            f"Não consegui falar com o Ollama em {config.url_ollama}. Instale o Ollama "
            "(https://ollama.com/download) e deixe-o aberto, ou rode `ollama serve`."
        ) from erro

    nome = config.modelo if ":" in config.modelo else f"{config.modelo}:latest"
    if nome not in instalados:
        raise ErroConfiguracao(
            f"O modelo {config.modelo} não está baixado no Ollama. Rode: ollama pull {config.modelo}"
        )


def criar_llm(config: ConfiguracaoQwen | None = None, verificar: bool = True) -> ChatOllama:
    """Instancia o Qwen 3.5 como modelo de chat do LangChain.

    Args:
        config: parâmetros do modelo; por padrão lidos do ambiente.
        verificar: confere antes se o Ollama está no ar e o modelo existe (mensagem de erro clara).
    """
    config = config or ConfiguracaoQwen.do_ambiente()
    if verificar:
        verificar_ollama(config)
    return ChatOllama(
        model=config.modelo,
        base_url=config.url_ollama,
        temperature=0,           # decisões de ferramenta mais estáveis
        num_ctx=config.contexto,
        reasoning=config.raciocinio,  # True: o "thinking" do Qwen vem separado da resposta
        keep_alive="30m",        # mantém o modelo carregado entre perguntas da conversa
    )
