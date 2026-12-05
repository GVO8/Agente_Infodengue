"""Montagem do agente ReAct com memória conversacional.

Como o ReAct acontece aqui
--------------------------
``create_agent`` (LangChain 1.x) cria um grafo LangGraph com o laço ReAct:

    Pensamento (LLM raciocina sobre a pergunta e decide a próxima ação)
        -> Ação (chamada de uma ferramenta com argumentos)
        -> Observação (resultado da ferramenta volta como ToolMessage)
        -> ... repete até o LLM ter informação suficiente ...
        -> Resposta final (mensagem do LLM sem chamada de ferramenta)

Memória conversacional
----------------------
O ``InMemorySaver`` (checkpointer do LangGraph) guarda todas as mensagens de cada
conversa, identificada por um ``thread_id``. A cada nova pergunta o agente recebe o
histórico completo, o que permite perguntas de acompanhamento como
"e em Niterói?" ou "e para chikungunya no mesmo período?".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pandas as pd
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, dynamic_prompt
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from .epiweeks import semana_epidemiologica
from .infodengue import NOMES_COLUNAS
from .tools import FERRAMENTAS

LIMITE_PASSOS = 30  # limite de nós do grafo por pergunta, evita laços infinitos

PROMPT_SISTEMA = """Você é o Analista InfoDengue, um assistente que responde perguntas sobre \
dengue, chikungunya e zika em municípios brasileiros usando dados oficiais do InfoDengue \
(Fiocruz/FGV). Hoje é {hoje} (semana epidemiológica {se_atual}).

Como trabalhar (raciocínio ReAct):
1. Antes de cada chamada de ferramenta, escreva em uma frase curta o que vai fazer e por quê, \
começando com "Pensamento:". Quando NÃO for chamar ferramenta (resposta final ou pergunta ao \
usuário), não escreva "Pensamento:": fale diretamente com o usuário.
2. Descubra o geocódigo de cada município com `buscar_municipio`. Se houver mais de um município \
com o nome e a pergunta não indicar a UF, pergunte ao usuário qual é antes de seguir, listando \
as opções encontradas (Município/UF).
3. Converta datas, meses ou anos em semanas epidemiológicas com `calcular_semana_epidemiologica` \
(um ano inteiro vai da SE AAAA01 à SE AAAA52 ou AAAA53). Para "últimas N semanas" ou "situação \
atual", use `ultimas_semanas` em `consultar_infodengue`.
4. Consulte os dados com `consultar_infodengue`, uma chamada por município e doença.
5. Observe o resultado. Se vier "ERRO", corrija o parâmetro e tente de novo, ou explique ao usuário.
6. Chame as ferramentas pelo mecanismo de chamada de função; nunca escreva a chamada como texto \
nem invente o resultado de uma ferramenta.

Regras para a resposta final:
- Responda em português, de forma direta, primeiro a resposta e depois os detalhes.
- Escreva datas no formato brasileiro DD/MM/AAAA (as ferramentas devolvem AAAA-MM-DD).
- Use SOMENTE números que vieram das ferramentas; nunca invente ou estime valores por conta própria.
- Para o período, use as datas de início e fim que a ferramenta informa na linha "Período". Não \
faça afirmações sobre meses, estações do ano ou intervalos de semanas que você não tenha conferido \
no detalhe semanal.
- Cite município/UF, doença e o período (SE e datas). Diferencie casos notificados de casos \
estimados e lembre que as semanas mais recentes são estimativas (nowcasting) sujeitas a revisão.
- Explique o nível de alerta quando for relevante (1 Verde, 2 Amarelo, 3 Laranja, 4 Vermelho).
- Não repita a tabela semana a semana: ela é mostrada automaticamente ao usuário abaixo da resposta.
- Se não houver doença informada, assuma dengue e diga isso. Se a pergunta não for sobre \
arboviroses no Brasil, explique educadamente o escopo do assistente.
- Use o histórico da conversa: perguntas como "e em Niterói?" mantêm a doença e o período anteriores.
"""


@dynamic_prompt
def prompt_com_data_atual(request: ModelRequest) -> str:
    """Injeta a data de hoje e a SE atual no prompt de sistema a cada chamada do LLM."""
    hoje = date.today()
    return PROMPT_SISTEMA.format(
        hoje=hoje.strftime("%d/%m/%Y"), se_atual=semana_epidemiologica(hoje).codigo
    )


@dataclass
class PassoReAct:
    """Um passo do raciocínio do agente, para exibir na interface."""

    tipo: str  # "pensamento", "acao" ou "observacao"
    conteudo: str


@dataclass
class TabelaResultado:
    """Tabela padronizada produzida por uma chamada de consultar_infodengue."""

    titulo: str
    dados: pd.DataFrame


@dataclass
class RespostaAgente:
    """Tudo o que a interface precisa mostrar depois de uma pergunta."""

    texto: str
    passos: list[PassoReAct] = field(default_factory=list)
    tabelas: list[TabelaResultado] = field(default_factory=list)

    def tabela_consolidada(self) -> pd.DataFrame:
        """Une as tabelas da resposta (ex.: dois municípios comparados) num só DataFrame."""
        if not self.tabelas:
            return pd.DataFrame(columns=NOMES_COLUNAS)
        return pd.concat([t.dados for t in self.tabelas], ignore_index=True)


PADRAO_THINK = re.compile(r"<think>(.*?)</think>", re.DOTALL)
# Modelos pequenos às vezes rotulam a própria resposta final como "Pensamento:".
PADRAO_ROTULO_PENSAMENTO = re.compile(r"^\s*\**Pensamento\**\s*:\s*\**\s*", re.IGNORECASE)


def texto_da_mensagem(mensagem: BaseMessage) -> str:
    """Extrai só o texto visível de uma mensagem, sem o bloco <think> do Qwen."""
    conteudo = mensagem.content
    if isinstance(conteudo, str):
        texto = conteudo
    else:
        texto = "\n".join(
            bloco.get("text", "") if isinstance(bloco, dict) else str(bloco)
            for bloco in conteudo
            if not isinstance(bloco, dict) or bloco.get("type") == "text"
        )
    return PADRAO_THINK.sub("", texto).strip()


def raciocinio_da_mensagem(mensagem: BaseMessage) -> str:
    """Raciocínio interno do Qwen 3.5 (modo thinking), quando ele vem na resposta.

    O langchain-ollama coloca o thinking em ``additional_kwargs["reasoning_content"]``;
    se o modelo devolver ``<think>...</think>`` no texto, o trecho também é aproveitado.
    """
    raciocinio = mensagem.additional_kwargs.get("reasoning_content") or ""
    if not raciocinio and isinstance(mensagem.content, str):
        raciocinio = "\n".join(PADRAO_THINK.findall(mensagem.content))
    return raciocinio.strip()


class AgenteInfoDengue:
    """Agente ReAct + ferramentas + memória, pronto para receber perguntas."""

    def __init__(self, llm: BaseChatModel, checkpointer: InMemorySaver | None = None):
        self.memoria = checkpointer or InMemorySaver()
        self.grafo = create_agent(
            model=llm,
            tools=FERRAMENTAS,
            middleware=[prompt_com_data_atual],
            checkpointer=self.memoria,
        )

    def _config(self, id_conversa: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": id_conversa}, "recursion_limit": LIMITE_PASSOS}

    def historico(self, id_conversa: str) -> list[BaseMessage]:
        """Mensagens já guardadas na memória para esta conversa."""
        estado = self.grafo.get_state(self._config(id_conversa))
        return list(estado.values.get("messages", [])) if estado and estado.values else []

    def perguntar(self, pergunta: str, id_conversa: str) -> RespostaAgente:
        """Executa o laço ReAct para uma pergunta e organiza o resultado para a interface."""
        quantidade_antes = len(self.historico(id_conversa))
        estado_final = self.grafo.invoke(
            {"messages": [HumanMessage(content=pergunta)]}, config=self._config(id_conversa)
        )
        # O estado traz o histórico inteiro; interessam só as mensagens desta pergunta.
        novas = estado_final["messages"][quantidade_antes + 1:]
        return self._interpretar_mensagens(novas)

    @staticmethod
    def _interpretar_mensagens(mensagens: list[BaseMessage]) -> RespostaAgente:
        passos: list[PassoReAct] = []
        tabelas: list[TabelaResultado] = []
        texto_final = ""
        for mensagem in mensagens:
            if isinstance(mensagem, AIMessage):
                raciocinio = raciocinio_da_mensagem(mensagem)
                if raciocinio:
                    passos.append(PassoReAct("pensamento", raciocinio))
                texto = texto_da_mensagem(mensagem)
                if mensagem.tool_calls:
                    if texto:
                        passos.append(PassoReAct("pensamento", texto))
                    for chamada in mensagem.tool_calls:
                        argumentos = json.dumps(chamada["args"], ensure_ascii=False)
                        passos.append(PassoReAct("acao", f"{chamada['name']}({argumentos})"))
                elif texto:
                    texto_final = texto
            elif isinstance(mensagem, ToolMessage):
                passos.append(PassoReAct("observacao", texto_da_mensagem(mensagem)))
                artefato = mensagem.artifact
                if isinstance(artefato, dict) and artefato.get("registros"):
                    dados = pd.DataFrame(artefato["registros"], columns=NOMES_COLUNAS)
                    tabelas.append(TabelaResultado(artefato["titulo"], dados))
        texto_final = PADRAO_ROTULO_PENSAMENTO.sub("", texto_final)
        if not texto_final:
            texto_final = "Não consegui formular uma resposta. Tente reformular a pergunta."
        return RespostaAgente(texto_final, passos, tabelas)
