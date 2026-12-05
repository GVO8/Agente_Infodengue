"""Testa o laço ReAct, as ferramentas e a memória com um LLM falso (roteirizado).

O modelo falso devolve mensagens pré-definidas: primeiro pede as ferramentas, depois
responde. Assim conferimos a integração (ferramentas -> observações -> tabela -> memória)
sem gastar chamadas de API de um LLM real.
"""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from infodengue_agent.agent import AgenteInfoDengue
from infodengue_agent.infodengue import NOMES_COLUNAS


class ModeloRoteirizado(GenericFakeChatModel):
    """GenericFakeChatModel aceitando bind_tools (o create_agent exige)."""

    def bind_tools(self, tools, **kwargs):
        return self


def chamada(nome, argumentos, identificador):
    return {"name": nome, "args": argumentos, "id": identificador, "type": "tool_call"}


def test_laco_react_gera_tabela_e_guarda_memoria(municipios_offline, api_falsa):
    roteiro = iter([
        # Pergunta 1: busca município -> consulta -> responde
        AIMessage(content="Pensamento: preciso do geocódigo.",
                  tool_calls=[chamada("buscar_municipio", {"nome": "Rio de Janeiro"}, "c1")]),
        AIMessage(content="", tool_calls=[chamada(
            "consultar_infodengue",
            {"geocodigo": 3304557, "doenca": "dengue", "se_inicial": 202501, "se_final": 202503},
            "c2")]),
        AIMessage(content="Foram 1482 casos notificados de dengue no Rio de Janeiro."),
        # Pergunta 2 (acompanhamento): só responde
        AIMessage(content="Usei o mesmo período da pergunta anterior."),
    ])
    agente = AgenteInfoDengue(ModeloRoteirizado(messages=roteiro))

    resposta = agente.perguntar("Dengue no Rio no início de 2025?", "conversa-1")
    assert resposta.texto.startswith("Foram 1482")
    assert [p.tipo for p in resposta.passos] == ["pensamento", "acao", "observacao", "acao", "observacao"]
    tabela = resposta.tabela_consolidada()
    assert list(tabela.columns) == NOMES_COLUNAS
    assert len(tabela) == 3 and set(tabela["municipio"]) == {"Rio de Janeiro"}

    # A memória guarda o histórico: a 2ª pergunta enxerga a 1ª.
    resposta_2 = agente.perguntar("E no mesmo período?", "conversa-1")
    assert resposta_2.tabelas == []
    historico = agente.historico("conversa-1")
    assert historico[0].content == "Dengue no Rio no início de 2025?"
    assert historico[-2].content == "E no mesmo período?"

    # Conversas diferentes não compartilham memória.
    assert agente.historico("outra-conversa") == []


def test_erro_de_ferramenta_vira_observacao(municipios_offline, api_falsa):
    roteiro = iter([
        AIMessage(content="", tool_calls=[chamada(
            "consultar_infodengue", {"geocodigo": 3304557, "doenca": "influenza", "ultimas_semanas": 4}, "c1")]),
        AIMessage(content="O InfoDengue só cobre dengue, chikungunya e zika."),
    ])
    agente = AgenteInfoDengue(ModeloRoteirizado(messages=roteiro))
    resposta = agente.perguntar("Influenza no Rio?", "conversa-erro")
    observacao = [p for p in resposta.passos if p.tipo == "observacao"][0]
    assert observacao.conteudo.startswith("ERRO:")
    assert resposta.tabelas == []
    assert "dengue, chikungunya e zika" in resposta.texto


def test_rotulo_pensamento_sai_da_resposta_final():
    roteiro = iter([AIMessage(content="Pensamento: O InfoDengue não tem dados de influenza.")])
    agente = AgenteInfoDengue(ModeloRoteirizado(messages=roteiro))
    resposta = agente.perguntar("Influenza em Curitiba?", "conversa-rotulo")
    assert resposta.texto == "O InfoDengue não tem dados de influenza."
