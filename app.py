"""Interface Streamlit do Analista InfoDengue.

Execute com:  streamlit run app.py
"""

from __future__ import annotations

import uuid

import pandas as pd
import streamlit as st

from infodengue_agent.agent import AgenteInfoDengue, RespostaAgente
from langgraph.checkpoint.memory import InMemorySaver

from infodengue_agent.config import MODELOS_QWEN, ConfiguracaoQwen, ErroConfiguracao, criar_llm
from infodengue_agent.infodengue import formatar_para_exibicao

PERGUNTAS_EXEMPLO = [
    "Como está a dengue no Rio de Janeiro nas últimas 4 semanas?",
    "Quantos casos de chikungunya Belo Horizonte teve em 2024?",
    "Compare a dengue em Campinas e Ribeirão Preto em março de 2024.",
    "Qual foi a semana com mais casos de zika em Salvador em 2025?",
]
ICONES_PASSO = {"pensamento": "💭 Pensamento", "acao": "🛠️ Ação", "observacao": "👀 Observação"}

st.set_page_config(page_title="Analista InfoDengue", page_icon="🦟", layout="wide")


@st.cache_resource(show_spinner=False)
def memoria_compartilhada() -> InMemorySaver:
    """Memória conversacional única do servidor: sobrevive a recarregamentos da página e à
    troca de tamanho do modelo. Cada sessão do navegador usa o seu próprio ``thread_id``."""
    return InMemorySaver()


@st.cache_resource(show_spinner=False)
def obter_agente(config: ConfiguracaoQwen) -> AgenteInfoDengue:
    """Cria o agente uma vez por configuração do Qwen 3.5 (o Ollama é verificado aqui)."""
    return AgenteInfoDengue(criar_llm(config), checkpointer=memoria_compartilhada())


def iniciar_sessao() -> None:
    if "id_conversa" not in st.session_state:
        st.session_state.id_conversa = str(uuid.uuid4())
        st.session_state.mensagens = []  # [{"papel": "user"|"assistant", "conteudo": ...}]


def nova_conversa() -> None:
    st.session_state.id_conversa = str(uuid.uuid4())
    st.session_state.mensagens = []


def mostrar_resposta(resposta: RespostaAgente, indice: int) -> None:
    """Exibe texto, raciocínio ReAct e a tabela padronizada de uma resposta do agente."""
    st.markdown(resposta.texto)

    if resposta.passos:
        with st.expander(f"Raciocínio do agente (ReAct) — {len(resposta.passos)} passos"):
            for passo in resposta.passos:
                st.markdown(f"**{ICONES_PASSO.get(passo.tipo, passo.tipo)}**")
                if passo.tipo == "observacao":
                    st.code(passo.conteudo, language="text")
                else:
                    st.markdown(passo.conteudo)

    tabela = resposta.tabela_consolidada()
    if tabela.empty:
        return
    st.markdown("**Registros consultados (tabela padronizada)**")
    st.caption(" · ".join(t.titulo for t in resposta.tabelas))
    exibicao = formatar_para_exibicao(tabela)
    st.dataframe(exibicao, hide_index=True, width="stretch")

    col_grafico, col_download = st.columns([4, 1])
    with col_grafico:
        serie = tabela.assign(
            serie=tabela["municipio"] + "/" + tabela["uf"] + " · " + tabela["doenca"],
            inicio=pd.to_datetime(tabela["inicio_semana"]),
        ).pivot_table(index="inicio", columns="serie", values="casos_estimados", aggfunc="sum")
        if len(serie) > 1:
            st.line_chart(serie, y_label="Casos estimados por semana", x_label="Início da semana")
    with col_download:
        st.download_button(
            "Baixar CSV",
            data=exibicao.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
            file_name="infodengue_consulta.csv",
            mime="text/csv",
            key=f"download_{indice}",
        )


def barra_lateral() -> ConfiguracaoQwen:
    padrao = ConfiguracaoQwen.do_ambiente()
    with st.sidebar:
        st.header("⚙️ Modelo: Qwen 3.5 (Ollama)")
        opcoes = list(MODELOS_QWEN)
        if padrao.modelo not in opcoes:
            opcoes.insert(0, padrao.modelo)
        modelo = st.selectbox(
            "Tamanho do modelo",
            opcoes,
            index=opcoes.index(padrao.modelo),
            format_func=lambda tag: f"{tag} — {MODELOS_QWEN[tag]}" if tag in MODELOS_QWEN else tag,
            help="O modelo precisa estar baixado: ollama pull <tag>",
        )
        raciocinio = st.toggle(
            "Modo raciocínio (thinking)",
            value=padrao.raciocinio,
            help="O Qwen 3.5 pensa antes de agir e o pensamento aparece no rastro ReAct. "
                 "Responde melhor perguntas complexas, mas fica mais lento.",
        )
        st.caption(f"Servidor Ollama: `{padrao.url_ollama}` · contexto: {padrao.contexto} tokens")
        st.button("🗑️ Nova conversa", on_click=nova_conversa, width="stretch")

        st.divider()
        st.subheader("Exemplos de perguntas")
        for exemplo in PERGUNTAS_EXEMPLO:
            if st.button(exemplo, width="stretch"):
                st.session_state.pergunta_exemplo = exemplo
        st.divider()
        st.caption(
            "Dados: [InfoDengue](https://info.dengue.mat.br) (Fiocruz/FGV) e "
            "[API de Localidades do IBGE](https://servicodados.ibge.gov.br/api/docs/localidades)."
        )
    return ConfiguracaoQwen(
        modelo=modelo, url_ollama=padrao.url_ollama, contexto=padrao.contexto, raciocinio=raciocinio
    )


def main() -> None:
    iniciar_sessao()
    config = barra_lateral()

    st.title("🦟 Analista InfoDengue")
    st.write(
        "Pergunte sobre **dengue, chikungunya ou zika** em qualquer município do Brasil. "
        "O agente busca o município, converte o período em semanas epidemiológicas, consulta "
        "a API do InfoDengue e responde com uma tabela padronizada dos registros usados."
    )

    for indice, mensagem in enumerate(st.session_state.mensagens):
        with st.chat_message(mensagem["papel"]):
            if mensagem["papel"] == "user":
                st.markdown(mensagem["conteudo"])
            else:
                mostrar_resposta(mensagem["conteudo"], indice)

    pergunta = st.chat_input("Ex.: Como está a dengue em Niterói nas últimas 8 semanas?")
    pergunta = pergunta or st.session_state.pop("pergunta_exemplo", None)
    if not pergunta:
        return

    st.session_state.mensagens.append({"papel": "user", "conteudo": pergunta})
    with st.chat_message("user"):
        st.markdown(pergunta)

    with st.chat_message("assistant"):
        try:
            agente = obter_agente(config)
            with st.spinner(f"{config.modelo} raciocinando e consultando o InfoDengue..."):
                resposta = agente.perguntar(pergunta, st.session_state.id_conversa)
        except ErroConfiguracao as erro:
            st.session_state.mensagens.pop()
            st.error(str(erro))
            return
        except Exception as erro:  # noqa: BLE001 — falhas do Ollama/modelo (memória, tempo, rede)
            st.session_state.mensagens.pop()
            st.error(f"Não foi possível obter a resposta do agente: {erro}")
            return
        indice = len(st.session_state.mensagens)
        mostrar_resposta(resposta, indice)
    st.session_state.mensagens.append({"papel": "assistant", "conteudo": resposta})


if __name__ == "__main__":  # o Streamlit executa o script como __main__; o guard permite importar nos testes
    main()
