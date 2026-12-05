import pytest

from infodengue_agent import infodengue
from infodengue_agent.epiweeks import SemanaEpidemiologica
from infodengue_agent.infodengue import (
    NOMES_COLUNAS,
    ErroInfoDengue,
    buscar_alertas,
    formatar_para_exibicao,
    padronizar_registros,
    resumir_tabela,
    validar_doenca,
)
from infodengue_agent.ibge import buscar_municipios, normalizar_texto


def test_padronizacao_segue_o_esquema(registros_api):
    tabela = padronizar_registros(registros_api, "Rio de Janeiro", "RJ", 3304557, "dengue")
    assert list(tabela.columns) == NOMES_COLUNAS
    # Ordem cronológica (a API devolve da mais recente para a mais antiga).
    assert tabela["semana_epidemiologica"].tolist() == [202501, 202502, 202503]
    primeira = tabela.iloc[0]
    assert primeira["inicio_semana"] == "2024-12-29"
    assert primeira["fim_semana"] == "2025-01-04"
    assert primeira["casos_notificados"] == 398
    assert primeira["populacao"] == 6625849  # vem como texto na API
    assert primeira["cor_alerta"] == "Amarelo"
    assert primeira["clima_receptivo"] == "Sim"
    assert isinstance(primeira["temp_media"], float)


def test_padronizacao_sem_registros():
    tabela = padronizar_registros([], "X", "RJ", 1, "zika")
    assert tabela.empty and list(tabela.columns) == NOMES_COLUNAS


def test_rotulos_de_exibicao(registros_api):
    tabela = padronizar_registros(registros_api, "Rio de Janeiro", "RJ", 3304557, "dengue")
    assert "Casos estimados" in formatar_para_exibicao(tabela).columns


def test_resumo_tem_totais_e_pico(registros_api):
    tabela = padronizar_registros(registros_api, "Rio de Janeiro", "RJ", 3304557, "dengue")
    resumo = resumir_tabela(tabela)
    assert "Total de casos notificados: 1482" in resumo
    assert "Semana de pico: SE 202503" in resumo


@pytest.mark.parametrize("entrada", ["Dengue", " ZIKA ", "chikungunha"])
def test_validar_doenca_aceita_variacoes(entrada):
    assert validar_doenca(entrada) in infodengue.DOENCAS_SUPORTADAS


def test_validar_doenca_rejeita_outras():
    with pytest.raises(ErroInfoDengue, match="não suportada"):
        validar_doenca("influenza")


def test_buscar_alertas_monta_parametros(api_falsa):
    buscar_alertas(3304557, "dengue", SemanaEpidemiologica(2024, 50), SemanaEpidemiologica(2025, 2))
    assert api_falsa[0] == {
        "geocode": 3304557, "disease": "dengue", "format": "json",
        "ew_start": 50, "ew_end": 2, "ey_start": 2024, "ey_end": 2025,
    }


def test_buscar_alertas_periodo_invertido(api_falsa):
    with pytest.raises(ErroInfoDengue, match="invertido"):
        buscar_alertas(3304557, "dengue", SemanaEpidemiologica(2025, 5), SemanaEpidemiologica(2025, 1))
    assert api_falsa == []  # nem chega a chamar a API


def test_buscar_alertas_erro_da_api(monkeypatch):
    class Resposta:
        status_code = 200

        @staticmethod
        def json():
            return {"error_message": "geocode inválido"}

    monkeypatch.setattr(infodengue.requests, "get", lambda *a, **k: Resposta())
    with pytest.raises(ErroInfoDengue, match="recusou"):
        buscar_alertas(1, "dengue", SemanaEpidemiologica(2025, 1), SemanaEpidemiologica(2025, 2))


def test_busca_de_municipio_sem_acento(municipios_offline):
    encontrados = buscar_municipios("niteroi")
    assert [m.geocodigo for m in encontrados] == [3303302]


def test_busca_de_municipio_ambigua_e_filtro_por_uf(municipios_offline):
    assert len(buscar_municipios("Bom Jesus")) == 2
    assert [m.uf for m in buscar_municipios("bom jesus", "rs")] == ["RS"]


def test_normalizar_texto():
    assert normalizar_texto("  Abadia   de Goiás ") == "abadia de goias"
    assert normalizar_texto("Alta Floresta D'Oeste") == "alta floresta doeste"
