"""Roda os casos de uso do README contra o agente real e salva um relatório em Markdown.

Uso:
    python avaliar_casos_de_uso.py                # usa o Qwen 3.5 configurado no .env
    python avaliar_casos_de_uso.py --modelo qwen3.5:9b --raciocinio
    python avaliar_casos_de_uso.py --saida resultados_casos_de_uso.md

Os casos 3 e 4 são perguntas de acompanhamento e dependem da memória (mesma conversa).
"""

from __future__ import annotations

import argparse
import time
import uuid
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from infodengue_agent.agent import AgenteInfoDengue
from infodengue_agent.config import ConfiguracaoQwen, criar_llm
from infodengue_agent.infodengue import formatar_para_exibicao

# (identificador, descrição, pergunta, nova_conversa?)
CASOS_DE_USO = [
    ("CU1", "Situação recente de um município", "Como está a dengue no Rio de Janeiro nas últimas 4 semanas?", True),
    ("CU2", "Total anual com conversão de período", "Quantos casos de chikungunya Belo Horizonte teve em 2024? Qual foi a pior semana?", True),
    ("CU3", "Acompanhamento usando a memória", "E em Contagem, no mesmo período?", False),
    ("CU4", "Troca de doença mantendo o contexto", "E de dengue, em Contagem?", False),
    ("CU5", "Comparação entre municípios", "Compare a incidência de dengue em Campinas e Ribeirão Preto em março de 2024.", True),
    ("CU6", "Município ambíguo (deve pedir a UF)", "Como está a zika em Bom Jesus?", True),
    ("CU7", "Fora do escopo da API", "E a situação da influenza em Curitiba?", True),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--modelo", default=None, help="tag do Qwen 3.5 no Ollama")
    parser.add_argument("--raciocinio", action="store_true", help="liga o modo thinking")
    parser.add_argument("--saida", default="resultados_casos_de_uso.md")
    argumentos = parser.parse_args()

    config = ConfiguracaoQwen.do_ambiente()
    config = replace(
        config,
        modelo=argumentos.modelo or config.modelo,
        raciocinio=argumentos.raciocinio or config.raciocinio,
    )
    agente = AgenteInfoDengue(criar_llm(config))

    linhas = [
        "# Resultados dos casos de uso",
        f"Execução em {datetime.now():%d/%m/%Y %H:%M} com Qwen 3.5 via Ollama "
        f"(`{config.modelo}`, thinking {'ligado' if config.raciocinio else 'desligado'}).\n",
    ]
    id_conversa = str(uuid.uuid4())
    for identificador, descricao, pergunta, nova_conversa in CASOS_DE_USO:
        if nova_conversa:
            id_conversa = str(uuid.uuid4())
        print(f"{identificador}: {pergunta}")
        inicio = time.perf_counter()
        linhas += [f"## {identificador} — {descricao}", f"**Pergunta:** {pergunta}\n"]
        try:
            resposta = agente.perguntar(pergunta, id_conversa)
        except Exception as erro:  # noqa: BLE001 — registra a falha e segue para o próximo caso
            linhas.append(f"**Falha:** `{erro}`\n")
            continue
        duracao = time.perf_counter() - inicio
        acoes = [p.conteudo for p in resposta.passos if p.tipo == "acao"]
        linhas.append(f"**Ações do agente ({len(acoes)}, {duracao:.1f}s):**\n")
        linhas += [f"- `{acao}`" for acao in acoes] or ["- (nenhuma ferramenta usada)"]
        linhas.append(f"\n**Resposta:**\n\n{resposta.texto}\n")
        tabela = resposta.tabela_consolidada()
        if not tabela.empty:
            exibicao = formatar_para_exibicao(tabela)
            colunas = ["Município", "UF", "Doença", "SE (AAAASS)", "Casos notificados",
                       "Casos estimados", "Incidência por 100 mil hab.", "Cor do alerta"]
            linhas.append(f"**Tabela padronizada:** {len(exibicao)} registros (primeiras linhas)\n")
            linhas.append(exibicao[colunas].head(6).to_markdown(index=False) + "\n")

    Path(argumentos.saida).write_text("\n".join(linhas), encoding="utf-8")
    print(f"Relatório salvo em {argumentos.saida}")


if __name__ == "__main__":
    main()
