"""Busca do código IBGE (geocódigo) de municípios brasileiros.

A API do InfoDengue identifica cada município pelo geocódigo IBGE de 7 dígitos.
Este módulo baixa a lista oficial de municípios da API de Localidades do IBGE uma
única vez, guarda em cache no disco e faz a busca por nome sem depender de acentos.
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import requests

URL_MUNICIPIOS_IBGE = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado"
ARQUIVO_CACHE = Path(__file__).resolve().parent.parent / "data" / "municipios_ibge.json"
TIMEOUT_SEGUNDOS = 30


class ErroIBGE(RuntimeError):
    """Falha ao obter a lista de municípios do IBGE."""


@dataclass(frozen=True)
class Municipio:
    """Município brasileiro com os dados necessários para consultar o InfoDengue."""

    geocodigo: int
    nome: str
    uf: str
    estado: str

    def descricao(self) -> str:
        return f"{self.nome}/{self.uf} (geocódigo {self.geocodigo})"


def normalizar_texto(texto: str) -> str:
    """Remove acentos, apóstrofos e espaços extras e passa para minúsculas."""
    sem_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    sem_apostrofos = sem_acentos.replace("'", "").replace("`", "").replace("-", " ")
    return " ".join(sem_apostrofos.lower().split())


def _baixar_municipios() -> list[dict]:
    """Baixa a lista de municípios do IBGE e salva o cache em disco."""
    try:
        resposta = requests.get(URL_MUNICIPIOS_IBGE, timeout=TIMEOUT_SEGUNDOS)
        resposta.raise_for_status()
        dados = resposta.json()
    except (requests.RequestException, ValueError) as erro:
        raise ErroIBGE(f"Não foi possível obter a lista de municípios do IBGE: {erro}") from erro

    registros = [
        {
            "geocodigo": item["municipio-id"],
            "nome": item["municipio-nome"],
            "uf": item["UF-sigla"],
            "estado": item["UF-nome"],
        }
        for item in dados
    ]
    try:
        ARQUIVO_CACHE.parent.mkdir(parents=True, exist_ok=True)
        ARQUIVO_CACHE.write_text(json.dumps(registros, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # O cache em disco é só uma otimização; seguimos com os dados em memória.
    return registros


@lru_cache(maxsize=1)
def carregar_municipios() -> tuple[Municipio, ...]:
    """Retorna todos os municípios do Brasil (cache em disco e em memória)."""
    registros: list[dict] | None = None
    if ARQUIVO_CACHE.exists():
        try:
            registros = json.loads(ARQUIVO_CACHE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            registros = None  # Cache corrompido: baixa de novo.
    if not registros:
        registros = _baixar_municipios()
    return tuple(Municipio(**registro) for registro in registros)


def buscar_municipios(nome: str, uf: str | None = None, limite: int = 10) -> list[Municipio]:
    """Busca municípios pelo nome, opcionalmente filtrando pela UF.

    A busca é feita em três níveis de precisão, e retorna o primeiro que encontrar algo:
    1. nome idêntico (ignorando acentos e maiúsculas);
    2. nome que começa com o texto buscado;
    3. nome que contém o texto buscado.
    """
    alvo = normalizar_texto(nome)
    if not alvo:
        return []
    uf_normalizada = uf.strip().upper() if uf else None

    candidatos = [
        municipio
        for municipio in carregar_municipios()
        if uf_normalizada is None or municipio.uf == uf_normalizada
    ]
    criterios = (
        lambda texto: texto == alvo,
        lambda texto: texto.startswith(alvo),
        lambda texto: alvo in texto,
    )
    for criterio in criterios:
        encontrados = [m for m in candidatos if criterio(normalizar_texto(m.nome))]
        if encontrados:
            return sorted(encontrados, key=lambda m: (m.nome, m.uf))[:limite]
    return []


def municipio_por_geocodigo(geocodigo: int) -> Municipio | None:
    """Localiza um município pelo geocódigo IBGE."""
    for municipio in carregar_municipios():
        if municipio.geocodigo == geocodigo:
            return municipio
    return None
