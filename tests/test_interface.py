"""Confere que a interface Streamlit renderiza resposta, raciocínio, tabela e download."""

from streamlit.testing.v1 import AppTest


def _pagina_com_resposta():
    import json
    import sys
    from pathlib import Path

    raiz = Path.cwd()
    sys.path.insert(0, str(raiz))
    from app import mostrar_resposta
    from infodengue_agent.agent import PassoReAct, RespostaAgente, TabelaResultado
    from infodengue_agent.infodengue import padronizar_registros

    registros = json.loads(
        (raiz / "tests" / "fixtures" / "alertcity_rio_dengue_2025_se01_03.json").read_text("utf-8")
    )
    tabela = padronizar_registros(registros, "Rio de Janeiro", "RJ", 3304557, "dengue")
    resposta = RespostaAgente(
        texto="Foram 1482 casos notificados.",
        passos=[PassoReAct("acao", "consultar_infodengue({})"), PassoReAct("observacao", "ok")],
        tabelas=[TabelaResultado("Dengue — Rio de Janeiro/RJ", tabela)],
    )
    mostrar_resposta(resposta, 0)


def test_interface_mostra_tabela_padronizada(monkeypatch):
    from pathlib import Path

    monkeypatch.chdir(Path(__file__).resolve().parent.parent)
    pagina = AppTest.from_function(_pagina_com_resposta).run(timeout=30)
    assert not pagina.exception
    assert "Foram 1482 casos notificados." in pagina.markdown[0].value
    tabela = pagina.dataframe[0].value
    assert len(tabela) == 3
    assert "Casos estimados" in tabela.columns
    assert len(pagina.expander) == 1  # raciocínio ReAct
