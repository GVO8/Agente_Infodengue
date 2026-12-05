"""Ferramentas (tools) que o agente ReAct pode acionar.

Cada ferramenta tem nome, descrição (docstring, que o LLM lê para decidir quando usá-la)
e uma função Python. Erros nunca são lançados para o agente: viram uma mensagem
"ERRO: ..." que ele observa e usa para corrigir o próximo passo (por exemplo,
perguntar a UF ao usuário ou ajustar o período).
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from langchain_core.tools import tool

from .epiweeks import SemanaEpidemiologica, parse_data, semana_epidemiologica
from .ibge import ErroIBGE, buscar_municipios, municipio_por_geocodigo
from .infodengue import (
    ErroInfoDengue,
    buscar_alertas,
    padronizar_registros,
    resumir_tabela,
    validar_doenca,
)

# Folga usada em "últimas N semanas": a semana corrente quase nunca já tem dados
# publicados, então buscamos algumas semanas a mais e ficamos com as N mais recentes.
FOLGA_SEMANAS_RECENTES = 3


@tool
def buscar_municipio(nome: str, uf: Optional[str] = None) -> str:
    """Encontra o geocódigo IBGE (7 dígitos) de um município brasileiro pelo nome.

    Use SEMPRE antes de consultar o InfoDengue, pois a consulta exige o geocódigo.
    Args:
        nome: nome do município, com ou sem acentos (ex.: "Sao Paulo", "Niterói").
        uf: sigla do estado (ex.: "SP"), opcional. Informe quando o usuário disser o estado,
            principalmente para nomes que existem em mais de um estado.
    Retorna a lista de municípios encontrados. Se vier mais de um e a pergunta não deixar
    claro qual é, pergunte ao usuário antes de consultar.
    """
    try:
        encontrados = buscar_municipios(nome, uf)
    except ErroIBGE as erro:
        return f"ERRO: {erro}"
    if not encontrados:
        filtro = f" na UF {uf.upper()}" if uf else ""
        return f"ERRO: nenhum município chamado '{nome}'{filtro} foi encontrado. Confira a grafia."
    linhas = [f"- {m.nome}/{m.uf} ({m.estado}): geocódigo {m.geocodigo}" for m in encontrados]
    if len(encontrados) == 1:
        return "\n".join(["1 município encontrado:", *linhas])
    opcoes = ", ".join(f"{m.nome}/{m.uf}" for m in encontrados)
    return "\n".join([
        f"{len(encontrados)} municípios encontrados:",
        *linhas,
        "Se a pergunta não indicou a UF, não consulte ainda: responda ao usuário perguntando "
        f"qual destes ele quer ({opcoes}).",
    ])


@tool
def calcular_semana_epidemiologica(
    data_inicio: Optional[str] = None, data_fim: Optional[str] = None
) -> str:
    """Converte datas do calendário em semanas epidemiológicas (SE) no formato AAAASS.

    O InfoDengue organiza os dados por SE (domingo a sábado). Use esta ferramenta quando a
    pergunta citar datas ou meses (ex.: "em março de 2024" -> data_inicio="2024-03-01",
    data_fim="2024-03-31") ou para saber a semana atual (chame sem argumentos).
    Args:
        data_inicio: data inicial em AAAA-MM-DD ou DD/MM/AAAA (opcional).
        data_fim: data final em AAAA-MM-DD ou DD/MM/AAAA (opcional).
    """
    linhas = []
    hoje = semana_epidemiologica(date.today())
    linhas.append(
        f"Hoje ({date.today().isoformat()}) está na SE {hoje.codigo} "
        f"({hoje.inicio.isoformat()} a {hoje.fim.isoformat()})."
    )
    for rotulo, valor in (("Data inicial", data_inicio), ("Data final", data_fim)):
        if not valor:
            continue
        try:
            dia = parse_data(valor)
        except ValueError as erro:
            return f"ERRO: {erro}"
        se = semana_epidemiologica(dia)
        linhas.append(
            f"{rotulo} {dia.isoformat()} -> SE {se.codigo} "
            f"(semana {se.semana} de {se.ano}, de {se.inicio.isoformat()} a {se.fim.isoformat()})."
        )
    return "\n".join(linhas)


def _semana_de_codigo(codigo: int, nome_parametro: str) -> SemanaEpidemiologica:
    """Transforma 202503 em SemanaEpidemiologica(2025, 3), validando o formato."""
    if not 100000 <= int(codigo) <= 999999:
        raise ErroInfoDengue(
            f"{nome_parametro}={codigo} inválido: use o formato AAAASS (ex.: 202503)."
        )
    return SemanaEpidemiologica(int(codigo) // 100, int(codigo) % 100)


@tool(response_format="content_and_artifact")
def consultar_infodengue(
    geocodigo: int,
    doenca: str = "dengue",
    se_inicial: Optional[int] = None,
    se_final: Optional[int] = None,
    ultimas_semanas: Optional[int] = None,
) -> tuple[str, dict[str, Any]]:
    """Consulta a API do InfoDengue: casos, estimativas, incidência, Rt, nível de alerta e clima,
    semana a semana, para UM município e UMA doença.

    Args:
        geocodigo: geocódigo IBGE de 7 dígitos (obtenha com buscar_municipio).
        doenca: "dengue", "chikungunya" ou "zika".
        se_inicial: semana epidemiológica inicial no formato AAAASS (ex.: 202401).
        se_final: semana epidemiológica final AAAASS (padrão: semana atual).
        ultimas_semanas: alternativa ao período: traz as N semanas mais recentes com dados
            (ex.: 4 para "últimas 4 semanas"). Quando informado, se_inicial/se_final são ignorados.
    Para comparar municípios ou doenças, chame a ferramenta uma vez para cada combinação.
    Retorna um resumo com totais, pico, tendência e o detalhe semanal; a tabela completa
    padronizada é exibida automaticamente ao usuário.
    """
    artefato_vazio: dict[str, Any] = {"titulo": "", "registros": []}
    try:
        doenca = validar_doenca(doenca)
        municipio = municipio_por_geocodigo(int(geocodigo))
        if municipio is None:
            return (
                f"ERRO: geocódigo {geocodigo} não corresponde a nenhum município do IBGE. "
                "Use buscar_municipio para obter o código correto.",
                artefato_vazio,
            )

        semana_atual = semana_epidemiologica(date.today())
        if ultimas_semanas:
            if not 1 <= int(ultimas_semanas) <= 260:
                raise ErroInfoDengue("ultimas_semanas deve estar entre 1 e 260.")
            inicio = semana_atual.deslocar(-(int(ultimas_semanas) + FOLGA_SEMANAS_RECENTES))
            fim = semana_atual
        elif se_inicial:
            inicio = _semana_de_codigo(se_inicial, "se_inicial")
            fim = _semana_de_codigo(se_final, "se_final") if se_final else semana_atual
        else:
            raise ErroInfoDengue(
                "Informe o período: se_inicial (e opcionalmente se_final) ou ultimas_semanas."
            )

        registros = buscar_alertas(municipio.geocodigo, doenca, inicio, fim)
        tabela = padronizar_registros(
            registros, municipio.nome, municipio.uf, municipio.geocodigo, doenca
        )
        if ultimas_semanas:
            tabela = tabela.tail(int(ultimas_semanas)).reset_index(drop=True)
    except (ErroInfoDengue, ErroIBGE, ValueError, TypeError) as erro:
        return f"ERRO: {erro}", artefato_vazio

    if tabela.empty:
        return (
            f"Nenhum dado de {doenca} para {municipio.descricao()} entre as SE "
            f"{inicio.codigo} e {fim.codigo}. Semanas muito recentes podem ainda não ter sido "
            "publicadas; períodos futuros não têm dados.",
            artefato_vazio,
        )

    titulo = (
        f"{doenca.capitalize()} — {municipio.nome}/{municipio.uf} — "
        f"SE {tabela['semana_epidemiologica'].iloc[0]} a {tabela['semana_epidemiologica'].iloc[-1]}"
    )
    # NaN -> None para o artefato ficar serializável e "limpo" na memória do agente.
    registros_limpos = tabela.astype(object).where(tabela.notna(), None).to_dict("records")
    return resumir_tabela(tabela), {"titulo": titulo, "registros": registros_limpos}


FERRAMENTAS = [buscar_municipio, calcular_semana_epidemiologica, consultar_infodengue]
