"""Cliente da API do InfoDengue e padronização dos registros retornados.

Documentação da API: https://info.dengue.mat.br/services/api

Endpoint usado:
    GET https://info.dengue.mat.br/api/alertcity
        ?geocode=<IBGE 7 dígitos>&disease=<dengue|chikungunya|zika>&format=json
        &ew_start=<SE inicial>&ew_end=<SE final>&ey_start=<ano inicial>&ey_end=<ano final>

Cada registro da API é uma semana epidemiológica de um município. Aqui os campos
são renomeados para um esquema único (``COLUNAS_PADRAO``), para que toda resposta
do agente traga uma tabela com as mesmas colunas, na mesma ordem e com os mesmos tipos.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests

from .epiweeks import SemanaEpidemiologica

URL_ALERTCITY = "https://info.dengue.mat.br/api/alertcity"
DOENCAS_SUPORTADAS = ("dengue", "chikungunya", "zika")
MAXIMO_SEMANAS_POR_CONSULTA = 260  # ~5 anos: evita respostas gigantes por engano.
TIMEOUT_SEGUNDOS = 40
TENTATIVAS = 3

NIVEIS_ALERTA = {1: "Verde", 2: "Amarelo", 3: "Laranja", 4: "Vermelho"}

# Esquema padronizado da tabela: (nome interno da coluna, rótulo exibido ao usuário).
COLUNAS_PADRAO: list[tuple[str, str]] = [
    ("municipio", "Município"),
    ("uf", "UF"),
    ("geocodigo", "Geocódigo IBGE"),
    ("doenca", "Doença"),
    ("semana_epidemiologica", "SE (AAAASS)"),
    ("inicio_semana", "Início da semana"),
    ("fim_semana", "Fim da semana"),
    ("casos_notificados", "Casos notificados"),
    ("casos_estimados", "Casos estimados"),
    ("casos_estimados_min", "Casos estimados (mín.)"),
    ("casos_estimados_max", "Casos estimados (máx.)"),
    ("incidencia_100k", "Incidência por 100 mil hab."),
    ("rt", "Rt"),
    ("prob_rt_maior_1", "Prob. Rt > 1"),
    ("nivel_alerta", "Nível de alerta"),
    ("cor_alerta", "Cor do alerta"),
    ("populacao", "População"),
    ("temp_min", "Temp. mín. (°C)"),
    ("temp_media", "Temp. média (°C)"),
    ("temp_max", "Temp. máx. (°C)"),
    ("umidade_min", "Umidade mín. (%)"),
    ("umidade_media", "Umidade média (%)"),
    ("umidade_max", "Umidade máx. (%)"),
    ("clima_receptivo", "Clima receptivo"),
    ("transmissao_sustentada", "Transmissão sustentada"),
]
NOMES_COLUNAS = [nome for nome, _ in COLUNAS_PADRAO]
ROTULOS_COLUNAS = dict(COLUNAS_PADRAO)


class ErroInfoDengue(RuntimeError):
    """Falha ao consultar a API do InfoDengue ou parâmetros inválidos."""


def _para_float(valor: Any) -> float | None:
    """Converte números que a API às vezes devolve como texto; None se vazio/inválido."""
    if valor is None or valor == "":
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _para_int(valor: Any) -> int | None:
    numero = _para_float(valor)
    return int(round(numero)) if numero is not None else None


def validar_doenca(doenca: str) -> str:
    """Normaliza o nome da doença e garante que a API a suporta."""
    normalizada = (doenca or "").strip().lower()
    if normalizada == "chikungunha":  # grafia comum em português
        normalizada = "chikungunya"
    if normalizada not in DOENCAS_SUPORTADAS:
        raise ErroInfoDengue(
            f"Doença '{doenca}' não suportada. O InfoDengue só tem dados de: "
            f"{', '.join(DOENCAS_SUPORTADAS)}."
        )
    return normalizada


def validar_periodo(inicio: SemanaEpidemiologica, fim: SemanaEpidemiologica) -> None:
    """Confere se o intervalo de semanas é coerente e de tamanho razoável."""
    for se in (inicio, fim):
        if not 1 <= se.semana <= 53:
            raise ErroInfoDengue(f"Semana epidemiológica inválida: {se.semana} (use 1 a 53).")
        if not 2010 <= se.ano <= datetime.now().year + 1:
            raise ErroInfoDengue(f"Ano fora do intervalo com dados: {se.ano}.")
    if inicio.codigo > fim.codigo:
        raise ErroInfoDengue(
            f"Período invertido: SE inicial {inicio.codigo} é posterior à final {fim.codigo}."
        )
    semanas = (fim.inicio - inicio.inicio).days // 7 + 1
    if semanas > MAXIMO_SEMANAS_POR_CONSULTA:
        raise ErroInfoDengue(
            f"Período de {semanas} semanas é longo demais "
            f"(máximo {MAXIMO_SEMANAS_POR_CONSULTA}). Divida a consulta."
        )


def buscar_alertas(
    geocodigo: int,
    doenca: str,
    inicio: SemanaEpidemiologica,
    fim: SemanaEpidemiologica,
) -> list[dict[str, Any]]:
    """Chama o endpoint ``alertcity`` e devolve os registros brutos da API.

    Tenta de novo em falhas de rede/servidor (a API pública às vezes fica lenta).

    Raises:
        ErroInfoDengue: parâmetros inválidos, erro devolvido pela API ou falha de rede.
    """
    doenca = validar_doenca(doenca)
    validar_periodo(inicio, fim)
    parametros = {
        "geocode": geocodigo,
        "disease": doenca,
        "format": "json",
        "ew_start": inicio.semana,
        "ew_end": fim.semana,
        "ey_start": inicio.ano,
        "ey_end": fim.ano,
    }

    ultimo_erro: Exception | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = requests.get(URL_ALERTCITY, params=parametros, timeout=TIMEOUT_SEGUNDOS)
            if resposta.status_code >= 500:
                raise requests.HTTPError(f"HTTP {resposta.status_code} do servidor do InfoDengue")
            dados = resposta.json()
            break
        except (requests.RequestException, ValueError) as erro:
            ultimo_erro = erro
            if tentativa < TENTATIVAS:
                time.sleep(1.5 * tentativa)
    else:
        raise ErroInfoDengue(f"Falha ao acessar a API do InfoDengue: {ultimo_erro}")

    # Em caso de parâmetro inválido a API devolve {"error_message": "..."} em vez de uma lista.
    if isinstance(dados, dict):
        raise ErroInfoDengue(f"A API do InfoDengue recusou a consulta: {dados.get('error_message', dados)}")
    if not isinstance(dados, list):
        raise ErroInfoDengue("Resposta inesperada da API do InfoDengue.")
    return dados


def padronizar_registros(
    registros: list[dict[str, Any]],
    municipio: str,
    uf: str,
    geocodigo: int,
    doenca: str,
) -> pd.DataFrame:
    """Converte os registros brutos da API para o esquema de ``COLUNAS_PADRAO``.

    A tabela sai em ordem cronológica (a API devolve da semana mais recente para a mais antiga).
    """
    linhas = []
    for registro in registros:
        codigo_se = _para_int(registro.get("SE"))
        if codigo_se is None:
            continue
        se = SemanaEpidemiologica(codigo_se // 100, codigo_se % 100)
        nivel = _para_int(registro.get("nivel"))
        linhas.append(
            {
                "municipio": municipio,
                "uf": uf,
                "geocodigo": geocodigo,
                "doenca": doenca,
                "semana_epidemiologica": codigo_se,
                "inicio_semana": _data_inicio(registro.get("data_iniSE"), se).isoformat(),
                "fim_semana": se.fim.isoformat(),
                "casos_notificados": _para_int(registro.get("casos")),
                "casos_estimados": _para_float(registro.get("casos_est")),
                "casos_estimados_min": _para_float(registro.get("casos_est_min")),
                "casos_estimados_max": _para_float(registro.get("casos_est_max")),
                "incidencia_100k": _arredondar(registro.get("p_inc100k"), 2),
                "rt": _arredondar(registro.get("Rt"), 3),
                "prob_rt_maior_1": _arredondar(registro.get("p_rt1"), 3),
                "nivel_alerta": nivel,
                "cor_alerta": NIVEIS_ALERTA.get(nivel, "Sem informação"),
                "populacao": _para_int(registro.get("pop")),
                "temp_min": _arredondar(registro.get("tempmin"), 1),
                "temp_media": _arredondar(registro.get("tempmed"), 1),
                "temp_max": _arredondar(registro.get("tempmax"), 1),
                "umidade_min": _arredondar(registro.get("umidmin"), 1),
                "umidade_media": _arredondar(registro.get("umidmed"), 1),
                "umidade_max": _arredondar(registro.get("umidmax"), 1),
                "clima_receptivo": _sim_nao(registro.get("receptivo")),
                "transmissao_sustentada": _sim_nao(registro.get("transmissao")),
            }
        )
    tabela = pd.DataFrame(linhas, columns=NOMES_COLUNAS)
    return tabela.sort_values("semana_epidemiologica", ignore_index=True)


def _arredondar(valor: Any, casas: int) -> float | None:
    numero = _para_float(valor)
    return round(numero, casas) if numero is not None else None


def _sim_nao(valor: Any) -> str | None:
    numero = _para_int(valor)
    if numero is None:
        return None
    return "Sim" if numero > 0 else "Não"


def _data_inicio(milissegundos: Any, se: SemanaEpidemiologica):
    """Data de início da SE: usa o valor da API (epoch em ms) e cai para o cálculo local."""
    numero = _para_float(milissegundos)
    if numero is None:
        return se.inicio
    return datetime.fromtimestamp(numero / 1000, tz=timezone.utc).date()


def _data_br(data_iso: str) -> str:
    """Converte AAAA-MM-DD em DD/MM/AAAA."""
    ano, mes, dia = str(data_iso).split("-")
    return f"{dia}/{mes}/{ano}"


def resumir_tabela(tabela: pd.DataFrame, max_linhas_detalhe: int = 60) -> str:
    """Gera um resumo textual compacto da tabela padronizada para o LLM ler.

    O resumo traz os números agregados já calculados (o LLM não precisa somar nada) e,
    quando cabe, as linhas semana a semana com as colunas principais.
    """
    if tabela.empty:
        return "Nenhum registro encontrado para os parâmetros informados."

    primeira, ultima = tabela.iloc[0], tabela.iloc[-1]
    pico = tabela.loc[tabela["casos_estimados"].fillna(-1).idxmax()]
    nivel_maximo = tabela["nivel_alerta"].max()
    semanas_nivel_maximo = tabela.loc[tabela["nivel_alerta"] == nivel_maximo, "semana_epidemiologica"]
    # Datas já no formato brasileiro: modelos pequenos erram ao converter AAAA-MM-DD sozinhos.
    linhas = [
        f"Município: {primeira['municipio']}/{primeira['uf']} | Doença: {primeira['doenca']}",
        f"Período: de {_data_br(primeira['inicio_semana'])} (início da SE "
        f"{primeira['semana_epidemiologica']}) até {_data_br(ultima['fim_semana'])} (fim da SE "
        f"{ultima['semana_epidemiologica']}) — {len(tabela)} semanas",
        f"Total de casos notificados: {int(tabela['casos_notificados'].fillna(0).sum())}",
        f"Total de casos estimados: {tabela['casos_estimados'].fillna(0).sum():.0f}",
        f"Média semanal de casos estimados: {tabela['casos_estimados'].mean():.1f}",
        f"Semana de pico: SE {pico['semana_epidemiologica']} (de {_data_br(pico['inicio_semana'])} a "
        f"{_data_br(pico['fim_semana'])}) com {pico['casos_estimados']:.0f} casos estimados, "
        f"incidência {pico['incidencia_100k']} por 100 mil, nível de alerta {pico['nivel_alerta']} "
        f"({pico['cor_alerta']})",
        f"Nível de alerta mais alto no período: {nivel_maximo} ({NIVEIS_ALERTA.get(nivel_maximo, '?')}), "
        f"em {len(semanas_nivel_maximo)} semanas (SE {semanas_nivel_maximo.min()} a "
        f"{semanas_nivel_maximo.max()}, não necessariamente seguidas)",
        f"Incidência acumulada no período (soma semanal por 100 mil hab.): "
        f"{tabela['incidencia_100k'].fillna(0).sum():.1f}",
        f"Última semana (SE {ultima['semana_epidemiologica']}): {ultima['casos_notificados']} notificados, "
        f"{ultima['casos_estimados']} estimados, Rt={ultima['rt']}, "
        f"nível de alerta {ultima['nivel_alerta']} ({ultima['cor_alerta']})",
        f"População: {ultima['populacao']}",
        "Semanas por cor de alerta: "
        + ", ".join(f"{cor}={qtd}" for cor, qtd in tabela["cor_alerta"].value_counts().items()),
    ]
    if len(tabela) >= 8:
        recentes = tabela["casos_estimados"].iloc[-4:].mean()
        anteriores = tabela["casos_estimados"].iloc[-8:-4].mean()
        if anteriores and anteriores > 0:
            variacao = (recentes - anteriores) / anteriores * 100
            linhas.append(
                f"Tendência: média das últimas 4 semanas {recentes:.1f} vs. 4 anteriores "
                f"{anteriores:.1f} ({variacao:+.1f}%)"
            )

    colunas_detalhe = [
        "semana_epidemiologica", "inicio_semana", "casos_notificados",
        "casos_estimados", "incidencia_100k", "rt", "nivel_alerta",
    ]
    detalhe = tabela[colunas_detalhe]
    if len(detalhe) > max_linhas_detalhe:
        linhas.append(
            f"Detalhe semanal omitido ({len(detalhe)} semanas); mostrando as 10 últimas:"
        )
        detalhe = detalhe.tail(10)
    else:
        linhas.append("Detalhe semanal:")
    linhas.append(detalhe.to_csv(index=False).strip())
    linhas.append(
        "Observação: casos estimados das semanas mais recentes vêm de nowcasting e podem ser revisados."
    )
    return "\n".join(linhas)


def formatar_para_exibicao(tabela: pd.DataFrame) -> pd.DataFrame:
    """Troca os nomes internos das colunas pelos rótulos amigáveis em português."""
    return tabela.reindex(columns=NOMES_COLUNAS).rename(columns=ROTULOS_COLUNAS)
