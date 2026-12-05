"""Interface de linha de comando do Analista InfoDengue.

Uso:
    python cli.py                        # conversa interativa
    python cli.py --mostrar-raciocinio   # exibe os passos ReAct de cada resposta
    python cli.py --modelo qwen3.5:9b --raciocinio   # outro tamanho e modo thinking
Comandos durante a conversa: /nova (reinicia a memória), /csv <arquivo> (salva a última tabela), /sair.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from dataclasses import replace

from infodengue_agent.agent import AgenteInfoDengue, RespostaAgente
from infodengue_agent.config import MODELOS_QWEN, ConfiguracaoQwen, ErroConfiguracao, criar_llm
from infodengue_agent.infodengue import formatar_para_exibicao

COLUNAS_RESUMO_CLI = [
    "Município", "UF", "Doença", "SE (AAAASS)", "Início da semana",
    "Casos notificados", "Casos estimados", "Incidência por 100 mil hab.", "Rt", "Cor do alerta",
]


def imprimir_resposta(resposta: RespostaAgente, mostrar_raciocinio: bool) -> None:
    if mostrar_raciocinio:
        for passo in resposta.passos:
            print(f"  [{passo.tipo.upper()}] {passo.conteudo}")
        print()
    print(f"Agente: {resposta.texto}\n")
    tabela = resposta.tabela_consolidada()
    if not tabela.empty:
        exibicao = formatar_para_exibicao(tabela)
        print(f"Tabela padronizada ({len(exibicao)} registros, colunas principais):")
        print(exibicao[COLUNAS_RESUMO_CLI].to_string(index=False))
        print("(use /csv <arquivo.csv> para salvar a tabela completa)\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Agente ReAct de consulta ao InfoDengue")
    parser.add_argument("--modelo", default=None, help=f"tag do Qwen 3.5 no Ollama ({', '.join(MODELOS_QWEN)})")
    parser.add_argument("--raciocinio", action="store_true", help="liga o modo thinking do Qwen 3.5")
    parser.add_argument("--mostrar-raciocinio", action="store_true")
    argumentos = parser.parse_args()

    try:
        config = ConfiguracaoQwen.do_ambiente()
        config = replace(
            config,
            modelo=argumentos.modelo or config.modelo,
            raciocinio=argumentos.raciocinio or config.raciocinio,
        )
        agente = AgenteInfoDengue(criar_llm(config))
    except ErroConfiguracao as erro:
        print(f"Erro de configuração: {erro}", file=sys.stderr)
        return 1

    id_conversa = str(uuid.uuid4())
    ultima_resposta: RespostaAgente | None = None
    print(f"Analista InfoDengue ({config.modelo} via Ollama) — pergunte sobre dengue, chikungunya ou zika. (/sair para encerrar)\n")
    while True:
        try:
            pergunta = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not pergunta:
            continue
        if pergunta == "/sair":
            return 0
        if pergunta == "/nova":
            id_conversa = str(uuid.uuid4())
            print("Memória reiniciada.\n")
            continue
        if pergunta.startswith("/csv"):
            arquivo = pergunta.removeprefix("/csv").strip() or "infodengue_consulta.csv"
            if ultima_resposta is None or not ultima_resposta.tabelas:
                print("Ainda não há tabela para salvar.\n")
                continue
            formatar_para_exibicao(ultima_resposta.tabela_consolidada()).to_csv(
                arquivo, index=False, sep=";", decimal=",", encoding="utf-8-sig"
            )
            print(f"Tabela salva em {arquivo}\n")
            continue

        try:
            ultima_resposta = agente.perguntar(pergunta, id_conversa)
        except Exception as erro:  # noqa: BLE001 — falhas do Ollama não derrubam o CLI
            print(f"Erro ao consultar o agente: {erro}\n")
            continue
        imprimir_resposta(ultima_resposta, argumentos.mostrar_raciocinio)


if __name__ == "__main__":
    sys.exit(main())
