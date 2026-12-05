"""Configuração do Qwen 3.5 no Ollama e extração do raciocínio (thinking)."""

import pytest
import requests
from langchain_core.messages import AIMessage
from langchain_ollama import ChatOllama

from infodengue_agent import config
from infodengue_agent.agent import raciocinio_da_mensagem, texto_da_mensagem
from infodengue_agent.config import ConfiguracaoQwen, ErroConfiguracao, criar_llm, verificar_ollama


class RespostaTags:
    def __init__(self, modelos):
        self._modelos = modelos

    def raise_for_status(self):
        pass

    def json(self):
        return {"models": [{"name": nome} for nome in self._modelos]}


def test_configuracao_do_ambiente(monkeypatch):
    monkeypatch.setenv("QWEN_MODELO", "qwen3.5:4b")
    monkeypatch.setenv("OLLAMA_URL", "http://servidor:11434/")
    monkeypatch.setenv("QWEN_CONTEXTO", "8192")
    monkeypatch.setenv("QWEN_RACIOCINIO", "true")
    cfg = ConfiguracaoQwen.do_ambiente()
    assert cfg == ConfiguracaoQwen("qwen3.5:4b", "http://servidor:11434", 8192, True)


def test_criar_llm_gera_chat_ollama_com_qwen():
    llm = criar_llm(ConfiguracaoQwen(raciocinio=True), verificar=False)
    assert isinstance(llm, ChatOllama)
    assert llm.model == "qwen3.5:4b"
    assert llm.num_ctx == 16384 and llm.temperature == 0 and llm.reasoning is True


def test_rejeita_modelo_que_nao_e_qwen35():
    with pytest.raises(ErroConfiguracao, match="apenas o Qwen 3.5"):
        verificar_ollama(ConfiguracaoQwen(modelo="llama3.1:8b"))


def test_ollama_fora_do_ar(monkeypatch):
    def falha(*args, **kwargs):
        raise requests.ConnectionError("recusado")

    monkeypatch.setattr(config.requests, "get", falha)
    with pytest.raises(ErroConfiguracao, match="ollama.com/download"):
        verificar_ollama(ConfiguracaoQwen())


def test_modelo_nao_baixado(monkeypatch):
    monkeypatch.setattr(config.requests, "get", lambda *a, **k: RespostaTags(["qwen3.5:9b"]))
    with pytest.raises(ErroConfiguracao, match="ollama pull qwen3.5:4b"):
        verificar_ollama(ConfiguracaoQwen())
    verificar_ollama(ConfiguracaoQwen(modelo="qwen3.5:9b"))  # baixado: não levanta erro


def test_raciocinio_do_qwen_vira_pensamento():
    via_kwargs = AIMessage(content="Resposta.", additional_kwargs={"reasoning_content": "Preciso do geocódigo."})
    assert raciocinio_da_mensagem(via_kwargs) == "Preciso do geocódigo."

    via_tag = AIMessage(content="<think>Vou converter as datas.</think>Resposta final.")
    assert raciocinio_da_mensagem(via_tag) == "Vou converter as datas."
    assert texto_da_mensagem(via_tag) == "Resposta final."
