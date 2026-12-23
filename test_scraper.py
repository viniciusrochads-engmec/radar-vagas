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


def test_antifraude_dominios():
    n, m = sc.avaliar_risco("https://cefet-rj-estagio.xyz/inscricao", "Estágio CEFET")
    assert n == "alto" and m
    n, _ = sc.avaliar_risco("https://gupi.io/vaga", "vaga")      # parecido com gupy.io
    assert n == "alto"
    n, _ = sc.avaliar_risco("http://192.168.0.10/vaga", "vaga")
    assert n == "alto"
    n, _ = sc.avaliar_risco("https://carreiras.gupy.io/jobs/1", "Estágio em engenharia mecânica")
    assert n == "ok"
    n, _ = sc.avaliar_risco("https://www.gov.br/cnpq/edital", "Taxa de inscrição via pix")
    assert n == "atencao"          # domínio oficial nunca é bloqueado


def test_antifraude_texto():
    n, m = sc.avaliar_risco("https://vagas-top.online/x", "Ganhe R$ 3000 renda extra, pague o kit inicial via pix")
    assert n == "alto"
    n, _ = sc.avaliar_risco("https://empresa-real.com.br/vaga", "Estágio mecânica, envie currículo para rh@empresa-real.com.br")
    assert n == "ok"


def test_filtrar_antifraude():
    itens = [{"titulo": "Falsa", "link": "https://cefet-estagios.top/a"},
             {"titulo": "Boa", "link": "https://empresa.gupy.io/jobs/1"}]
    ok, bloq = sc.filtrar_antifraude(itens, {}, orcamento={"n": 0})
    assert [x["titulo"] for x in ok] == ["Boa"] and len(bloq) == 1


def test_antifraude_sem_falso_positivo_comum():
    n, _ = sc.avaliar_risco("https://www.nubenergia.com.br/vagas", "Estágio mecânica")
    assert n != "alto"
    n, _ = sc.avaliar_risco("https://www.weg.net/carreiras", "Estágio")
    assert n == "ok"


def test_limpar_url_remove_rastreio():
    assert sc.limpar_url("https://x.com/v?id=3&utm_source=a&fbclid=P") == "https://x.com/v?id=3"
    assert sc.limpar_url("https://x.com/v") == "https://x.com/v"
    assert "news.google.com" in sc.limpar_url("https://news.google.com/rss/articles/abc?oc=5")


def test_limpar_titulo_post():
    t = sc.limpar_titulo_post("1️⃣5️⃣ Estágio Mecânica - Petrobras 🔗 https://tinyurl.com/x")
    assert "tinyurl" not in t and "🔗" not in t and "1" not in t[:2] and "Estágio" in t


def test_filtro_gupy_e_pagina_encerrada():
    assert sc.vaga_gupy_irrelevante("Estágio em Engenharia Civil")
    assert sc.vaga_gupy_irrelevante("Jovem Aprendiz Administrativo")
    assert not sc.vaga_gupy_irrelevante("Estágio Engenharia Mecânica")
    assert not sc.vaga_gupy_irrelevante("Estágio Produção e Manutenção")
    assert sc.pagina_indica_encerrada("Vaga X. Candidaturas encerradas para esta vaga")
    assert not sc.pagina_indica_encerrada("Inscrições abertas até 10/01")


def test_futuras_descarta_lixo_e_duplicatas():
    hoje = sc.HOJE_STR
    base = {"empresa": "Braskem", "data": hoje, "prazo": "Fluxo contínuo"}
    lst = [dict(base, titulo="Programa Jovem Talento Braskem", link="https://a.com/1"),
           dict(base, titulo="Programa Jovem Talento Braskem", link="https://a.com/2"),
           dict(base, titulo="Edital 08/2025", prazo="Encerrado", link="https://a.com/3"),
           dict(base, titulo="Consulta de acervo premiados Crea", link="https://a.com/4")]
    out = sc.mesclar_futuras(lst, [], {"disliked": []})
    assert [v["link"] for v in out] == ["https://a.com/1"]


def test_gupy_fallback_endpoint(monkeypatch):
    chamadas = []
    class R:
        def __init__(s, c): s.status_code = c
        def json(s): return {"data": [{"name": "x"}]}
    def fake_get(url, **k):
        chamadas.append(url)
        return R(200 if "employability" in url else 404)
    monkeypatch.setattr(sc.requests, "get", fake_get)
    sc._gupy_ep_ok["i"] = None
    cod, dados = sc._consultar_api_gupy("mecanica", 0, {})
    assert cod == "200" and dados and len(chamadas) == 2
    cod2, _ = sc._consultar_api_gupy("mecanica", 0, {})
    assert len(chamadas) == 3  # já lembra o endpoint que funciona
    sc._gupy_ep_ok["i"] = None


def test_dia_sem_email_fim_de_semana_e_feriados():
    from datetime import date
    assert sc.dia_sem_email(date(2026, 12, 26))      # sábado
    assert sc.dia_sem_email(date(2026, 12, 27))      # domingo
    assert sc.dia_sem_email(date(2026, 12, 25))      # Natal (sexta)
    assert sc.dia_sem_email(date(2026, 2, 17))       # Carnaval (terça)
    assert sc.dia_sem_email(date(2026, 4, 3))        # Sexta Santa
    assert sc.dia_sem_email(date(2026, 6, 4))        # Corpus Christi
    assert sc.dia_sem_email(date(2026, 4, 23))       # São Jorge (RJ)
    assert not sc.dia_sem_email(date(2026, 12, 23))  # quarta comum
    assert not sc.dia_sem_email(date(2026, 12, 28))  # segunda comum


def test_email_nao_envia_em_fim_de_semana(monkeypatch):
    from datetime import datetime
    monkeypatch.setenv("RESEND_API_KEY", "x"); monkeypatch.setenv("EMAIL_TO", "a@b.c")
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)
    monkeypatch.setattr(sc, "DRY_RUN", False)
    chamadas = []
    monkeypatch.setattr(sc.requests, "post", lambda *a, **k: chamadas.append(1))
    monkeypatch.setattr(sc, "agora", lambda: datetime(2026, 12, 26, 8, 0, tzinfo=sc.TZ_BR))
    v = {"link": "https://x.com/1", "titulo": "t", "empresa": "e", "categoria": "c", "local": "l",
         "periodo": "p", "salario": "s", "prazo": "Fluxo contínuo"}
    sc.enviar_email_diario([v], [], [], {})
    assert not chamadas
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")  # manual sempre envia
    class R: status_code = 200; text = ""
    monkeypatch.setattr(sc.requests, "post", lambda *a, **k: (chamadas.append(1), R())[1])
    sc.enviar_email_diario([v], [], [], {})
    assert chamadas
