from datetime import date

import pytest

from infodengue_agent.epiweeks import (
    SemanaEpidemiologica,
    inicio_semana_1,
    parse_data,
    semana_epidemiologica,
    semanas_no_ano,
)


@pytest.mark.parametrize(
    ("dia", "esperado"),
    [
        (date(2024, 12, 29), 202501),  # domingo: a SE 1 de 2025 começa ainda em dezembro
        (date(2025, 1, 4), 202501),
        (date(2025, 1, 5), 202502),
        (date(2026, 1, 3), 202553),  # 2025 tem 53 semanas
        (date(2026, 1, 4), 202601),
        (date(2024, 3, 1), 202409),
        (date(2026, 12, 4), 202648),
    ],
)
def test_semana_epidemiologica(dia, esperado):
    assert semana_epidemiologica(dia).codigo == esperado


def test_inicio_e_fim_da_semana_coincidem_com_a_api():
    # A API devolve data_iniSE = 2024-12-29 para a SE 202501.
    se = SemanaEpidemiologica(2025, 1)
    assert se.inicio == date(2024, 12, 29)
    assert se.fim == date(2025, 1, 4)
    assert inicio_semana_1(2025) == date(2024, 12, 29)


def test_semanas_no_ano():
    assert semanas_no_ano(2024) == 52
    assert semanas_no_ano(2025) == 53


def test_deslocar_atravessa_o_ano():
    assert SemanaEpidemiologica(2025, 2).deslocar(-3).codigo == 202451


@pytest.mark.parametrize("texto", ["2024-03-01", "01/03/2024", " 2024-03-01 "])
def test_parse_data_formatos(texto):
    assert parse_data(texto) == date(2024, 3, 1)


def test_parse_data_invalida():
    with pytest.raises(ValueError, match="Data inválida"):
        parse_data("março de 2024")
