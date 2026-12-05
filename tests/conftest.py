"""Fixtures compartilhadas: os testes não dependem de rede nem de chave de LLM."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from infodengue_agent import ibge, infodengue  # noqa: E402

PASTA_FIXTURES = Path(__file__).resolve().parent / "fixtures"

MUNICIPIOS_TESTE = (
    ibge.Municipio(3304557, "Rio de Janeiro", "RJ", "Rio de Janeiro"),
    ibge.Municipio(3303302, "Niterói", "RJ", "Rio de Janeiro"),
    ibge.Municipio(3550308, "São Paulo", "SP", "São Paulo"),
    ibge.Municipio(2502201, "Bom Jesus", "PB", "Paraíba"),
    ibge.Municipio(4302303, "Bom Jesus", "RS", "Rio Grande do Sul"),
    ibge.Municipio(5200050, "Abadia de Goiás", "GO", "Goiás"),
)


@pytest.fixture
def registros_api() -> list[dict]:
    """Resposta real da API (Rio de Janeiro, dengue, SE 1 a 3 de 2025)."""
    arquivo = PASTA_FIXTURES / "alertcity_rio_dengue_2025_se01_03.json"
    return json.loads(arquivo.read_text(encoding="utf-8"))


@pytest.fixture
def municipios_offline(monkeypatch):
    """Substitui a lista do IBGE por uma lista pequena e fixa."""
    monkeypatch.setattr(ibge, "carregar_municipios", lambda: MUNICIPIOS_TESTE)


class RespostaFalsa:
    def __init__(self, dados, status_code: int = 200):
        self._dados = dados
        self.status_code = status_code

    def json(self):
        return self._dados


@pytest.fixture
def api_falsa(monkeypatch, registros_api):
    """Intercepta requests.get do cliente InfoDengue e registra os parâmetros enviados."""
    chamadas: list[dict] = []

    def get_falso(url, params=None, timeout=None):
        chamadas.append(params)
        if params["disease"] not in infodengue.DOENCAS_SUPORTADAS:
            return RespostaFalsa({"error_message": "The diseases available are: [...]"})
        return RespostaFalsa(registros_api)

    monkeypatch.setattr(infodengue.requests, "get", get_falso)
    return chamadas
