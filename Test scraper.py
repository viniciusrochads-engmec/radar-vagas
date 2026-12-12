"""Testes do RADAR.MEC. Rode:  python -m pytest -q test_scraper.py"""
import re
from datetime import datetime, timedelta

import pytest

import scraper as sc


def _fixa_hoje(monkeypatch, y=2026, m=12, d=12, h=10):
    fixo = datetime(y, m, d, h, 0, tzinfo=sc.TZ_BR)
    monkeypatch.setattr(sc, "agora", lambda: fixo)
    return fixo


def test_agora_fuso_brasilia():
    assert sc.agora().utcoffset() == timedelta(hours=-3)


def test_dias_restantes_usa_agora(monkeypatch):
    _fixa_hoje(monkeypatch)
    assert sc.calcular_dias_restantes("Até 15/12/2026") == 3
    assert sc.calcular_dias_restantes("Até 12/12/2026") == 0
    assert sc.calcular_dias_restantes("Prazo não confirmado") is None


def test_extrair_metadados_fallback():
    meta = sc.extrair_metadados("Estágio em engenharia mecânica sem datas")
    assert "Fluxo contínuo" not in str(meta)


def test_nivel_saude():
    assert sc.nivel_saude(10, 10) == "OK"
    assert sc.nivel_saude(5, 10) == "Parcial"
    assert sc.nivel_saude(0, 10) == "Erro"


def test_ano_antigo_dinamico(monkeypatch):
    _fixa_hoje(monkeypatch, y=2027, m=3)
    assert sc.titulo_tem_ano_antigo("edital pibic 2024")
    assert not sc.titulo_tem_ano_antigo("edital pibic 2027")


def test_valido_basico_rejeita_lixo():
    assert not sc.eh_valido_basico("Resultado final do processo seletivo", "https://x.com/a")
    assert not sc.eh_valido_basico("Candidatos pré-selecionados no programa", "https://x.com/b")


def test_limitar_destaques():
    itens = [{"link": f"l{i}", "destaque": True} for i in range(9)]
    out = sc.limitar_destaques(itens, links_curtidos={"l7"})
    assert sum(1 for x in out if x.get("destaque")) <= sc.MAX_DESTAQUES
    assert next(x for x in out if x["link"] == "l7").get("destaque")


def test_sincronizar_listas_remove_duplicata():
    a = [{"link": "https://crea-rj.org/x", "titulo": "CREA-RJ"}]
    f = [{"link": "https://crea-rj.org/x", "titulo": "CREA-RJ"}]
    a2, f2 = sc.sincronizar_listas(a, f)
    assert len(a2) + len(f2) == 1


def test_post_vetrio():
    assert sc.post_vetrio_relevante("Vaga de estágio para Engenharia Civil, Mecânica ou Produção")
    assert not sc.post_vetrio_relevante("Estágio em Engenharia Civil. Obras em Niterói")


def test_normalizar_status_e_parse():
    assert sc.normalizar_status({"status": "APROVADO "}) == "aprovado"
    assert sc.normalizar_status({"status": "talvez"}) is None
    assert sc.normalizar_status({"aprovado": False}) == "reprovado"
    r = sc.parse_vereditos('[{"idx": 1, "status": "reprovado", "motivo": "x"}]')
    assert 1 in r


def test_gnews_com_decoder_falso(monkeypatch):
    itens = [{"titulo": "t", "link": "https://news.google.com/rss/articles/abc", "fonte": "gn"}]
    monkeypatch.setattr(
        sc, "gnewsdecoder",
        lambda u, *a, **k: {"success": True, "decoded_url": "https://empresa.com/vaga"}, raising=False)
    out, stats = sc.resolver_lote_gnews(itens)
    assert stats["resolvidos"] == 1 and out[0]["link"] == "https://empresa.com/vaga"


def test_gnews_sem_decoder_nao_zera(monkeypatch):
    monkeypatch.setattr(sc, "gnewsdecoder", None)
    itens = [{"titulo": "t", "link": "https://news.google.com/rss/articles/abc"}]
    out, stats = sc.resolver_lote_gnews(itens)
    assert len(out) == 1 and stats["sem_decoder"]


def test_ics(monkeypatch):
    _fixa_hoje(monkeypatch)
    itens = [
        {"titulo": "Estágio " + "muito longo " * 12, "empresa": "ACME", "prazo": "Até 20/12/2026", "link": "https://a.com"},
        {"titulo": "Vencida", "empresa": "X", "prazo": "Até 01/01/2026", "link": "https://b.com"},
    ]
    ics = sc.gerar_ics(itens, hoje=sc.agora().date())
    assert "\r\n" in ics and ics.startswith("BEGIN:VCALENDAR")
    assert all(len(l.encode()) <= 75 for l in ics.split("\r\n"))
    assert ics.count("BEGIN:VEVENT") == 1
    from icalendar import Calendar
    assert len(list(Calendar.from_ical(ics).walk("VEVENT"))) == 1


def test_gerar_html(tmp_path, monkeypatch):
    _fixa_hoje(monkeypatch)
    monkeypatch.setattr(sc, "SAIDA_DIR", str(tmp_path))
    itens = [{"titulo": "Estágio Mecânica", "empresa": "ACME", "link": "https://a.com/1", "prazo": "Até 20/12/2026",
              "categoria": "Estágio", "aba": "estagios", "destaque": False, "resumo": "r", "local": "Duque de Caxias",
              "regiao": "baixada", "selo": "", "requisito": "", "fonte": "gupy", "periodo": "2º em diante", "salario": "A combinar", "data": "12/12/2026"}]
    futuras = [{"titulo": f"Fut {i}", "link": f"https://f.com/{i}", "prazo": "Previsão", "empresa": "F", "categoria": "Bolsa"} for i in range(3)]
    sc.gerar_html(itens, {"liked": [], "disliked": [], "funil": {}}, [sc._linha("x", "Fonte", "OK", 1, "ok")], {}, futuras)
    h = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert not re.findall(r"__[A-Z_]+__", h)
    assert "apple-touch-icon" in h and "manifest.webmanifest" in h
    assert "Radar Futuro (3)" in h
