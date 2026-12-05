"""Cálculo de semanas epidemiológicas (SE) no padrão usado pelo SINAN / InfoDengue.

Regras do calendário epidemiológico:
- A semana começa no domingo e termina no sábado.
- A SE 1 de um ano é a primeira semana que tem pelo menos 4 dias dentro desse ano
  (equivale a: a semana, de domingo a sábado, que contém o dia 4 de janeiro).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class SemanaEpidemiologica:
    """Uma semana epidemiológica identificada por ano e número da semana."""

    ano: int
    semana: int

    @property
    def codigo(self) -> int:
        """Código no formato AAAASS usado pelo InfoDengue (ex.: 202503)."""
        return self.ano * 100 + self.semana

    @property
    def inicio(self) -> date:
        """Domingo em que a semana começa."""
        return inicio_semana_1(self.ano) + timedelta(weeks=self.semana - 1)

    @property
    def fim(self) -> date:
        """Sábado em que a semana termina."""
        return self.inicio + timedelta(days=6)

    def deslocar(self, semanas: int) -> "SemanaEpidemiologica":
        """Retorna a SE que fica `semanas` semanas antes (negativo) ou depois (positivo)."""
        return semana_epidemiologica(self.inicio + timedelta(weeks=semanas))


def inicio_semana_1(ano: int) -> date:
    """Domingo em que começa a SE 1 do ano informado."""
    quatro_de_janeiro = date(ano, 1, 4)
    # weekday(): segunda=0 ... domingo=6. Recuamos até o domingo anterior (ou o próprio dia).
    dias_desde_domingo = (quatro_de_janeiro.weekday() + 1) % 7
    return quatro_de_janeiro - timedelta(days=dias_desde_domingo)


def semanas_no_ano(ano: int) -> int:
    """Quantidade de semanas epidemiológicas do ano (52 ou 53)."""
    return (inicio_semana_1(ano + 1) - inicio_semana_1(ano)).days // 7


def semana_epidemiologica(dia: date) -> SemanaEpidemiologica:
    """Converte uma data na semana epidemiológica a que ela pertence."""
    ano = dia.year
    # Datas do fim de dezembro podem cair na SE 1 do ano seguinte;
    # datas do começo de janeiro podem cair na última SE do ano anterior.
    if dia >= inicio_semana_1(ano + 1):
        ano += 1
    elif dia < inicio_semana_1(ano):
        ano -= 1
    semana = (dia - inicio_semana_1(ano)).days // 7 + 1
    return SemanaEpidemiologica(ano, semana)


def parse_data(texto: str) -> date:
    """Interpreta uma data em AAAA-MM-DD ou DD/MM/AAAA.

    Raises:
        ValueError: quando o texto não está em nenhum dos formatos aceitos.
    """
    texto = texto.strip()
    try:
        if "/" in texto:
            dia, mes, ano = (int(parte) for parte in texto.split("/"))
            return date(ano, mes, dia)
        return date.fromisoformat(texto)
    except (ValueError, TypeError) as erro:
        raise ValueError(
            f"Data inválida: '{texto}'. Use o formato AAAA-MM-DD ou DD/MM/AAAA."
        ) from erro
