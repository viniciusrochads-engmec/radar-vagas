import asyncio
import base64
import html
import io
import json
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests
import urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ARQUIVO_DADOS = "vagas.json"
ARQUIVO_FEEDBACK = "feedback.json"
REPO_GITHUB = "viniciusrochads-engmec/radar-vagas"
HOJE_STR = datetime.now().strftime("%d/%m/%Y")

HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
}

CIDADES_ESTAGIO = ["rio de janeiro", "duque de caxias", "xerem", "belford roxo", "nova iguacu", "remoto", "home office"]

TERMOS_LIXO_NOTICIA = [
    "resultado final", "resultado preliminar", "lista preliminar", "homologacao",
    "inscricoes encerradas", "gabarito", "convocacao", "classificacao final",
    "evento passado", "faturou", "venceu", "vencedores", "premiados",
    "cerimonia de premiacao", "entrega do premio", "premio melhores programas",
    "conquistou", "encerrou", "anuncia os", "contemplada", "contemplado",
    "reune jovens", "mobiliza talentos", "divulga trabalhos", "divulga lista",
    "empresas aprovadas", "centelha", "proposta aprovada", "conheca os vencedores"
]

TITULOS_GENERICOS = {
    "acesse aqui o edital", "chamadas abertas", "inscricoes em eventos",
    "editais abertos", "saiba mais", "clique aqui", "leia mais", "edital completo"
}

REGEX_BLOQUEAR_PERFIL = re.compile(
    r"\b(ppgep|ppgenf|proppg|postgraduate|pos-doutorado|nota 10|pesquisador visitante|"
    r"cientista do nosso estado|maes cientistas|programa aurora|medicina|enfermagem|"
    r"biomedicina|odontologia|farmacia|veterinaria|psicologia|pedagogia|letras|"
    r"fisioterapia|nutricao|servico social|agritech|foodtech|educacao basica)\b"
)

REGEX_OUTROS_LOCAIS = re.compile(
    r"\b(rondonia|vilhena|amazonia|ufpa|ufsm|puc-campinas|lajeado|uberlandia|"
    r"campina grande|rio verde|belo horizonte|salvador|curitiba|porto alegre|"
    r"florianopolis|recife|fortaleza|goiania|manaus|vitoria|maringa|londrina|"
    r"joinville|blumenau|sorocaba|uva integra)\b"
)

REGEX_ANOS_ANTIGOS_TITULO = re.compile(r"\b20(1[7-9]|2[0-4])\b")

TERMOS_AREA = [
    "engenharia", "mecanica", "mechanical", "eletromecanica",
    "energia solar", "fotovoltaica", "usinas fotovoltaicas", "energia eolica",
    "eolica", "parques eolicos", "wind", "energias renovaveis", "energia renovavel",
    "eficiencia energetica", "transicao energetica", "hidrogenio", "termofluidos",
    "cfd", "climatizacao", "refrigeracao", "hvac", "manutencao", "projetos",
    "confiabilidade", "gestao de ativos", "equipamentos rotativos", "vibracao",
    "integridade mecanica", "tubulacoes", "dutos", "comissionamento",
    "o&m", "operacao e manutencao", "subestacoes", "metrologia", "industrial",
    "cad", "solidworks", "autocad", "qualidade", "processos"
]

EMPRESAS_ENERGIA_CHAVE = [
    "rio energy", "rioenergy", "engie", "tag", "edp", "enel", "edf",
    "casa dos ventos", "casadosventos", "elecnor", "mdc energia", "axia",
    "statkraft", "auren", "voltalia", "neoenergia", "serena", "omega",
    "atlas renewable", "elera", "comerc", "matrix energia", "origo",
    "2w ecobank", "alupar", "qair", "solatio", "echoenergia", "eneva",
    "taesa", "weg", "aeris", "equinor", "totalenergies", "prio", "braskem",
    "vibra", "raizen", "ternium", "white martins", "eletrobras", "light",
    "naturgy", "subsea7", "technipfmc", "modec", "sbm", "vestas", "siemens energy",
    "ge vernova", "nordex", "lightsource"
]

IGNORAR_LINKS = [
    "facebook", "instagram", "youtube", "bluesky", "twitter", "x.com",
    "linkedin.com/company", "investidor", "logo", "ouvidoria", "fale conosco",
    "politica de privacidade", "acessibilidade", "mapa do site", "login",
    "entrar", "esqueci minha senha", "universo-ciee", "premio-ciee"
]

FONTES_ORGAOS_PUBLICOS = [
    {"nome": "INMETRO (Campus Xerém)", "url": "https://www.gov.br/inmetro/pt-br/acesso-a-informacao/servidores/estagio", "cidade": "Duque de Caxias - RJ (Xerém)"},
    {"nome": "INT (Inst. Nacional de Tecnologia - MCTI)", "url": "https://www.gov.br/int/pt-br/assuntos/estagio", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "IEN / CNEN (Engenharia Nuclear - Fundão)", "url": "https://www.gov.br/ien/pt-br", "cidade": "Rio de Janeiro - RJ (Fundão)"},
    {"nome": "ANP (Petróleo, Gás e Biocombustíveis)", "url": "https://www.gov.br/anp/pt-br/acesso-a-informacao/servidores/estagio", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "Finep (Inovação e Pesquisa - MCTI)", "url": "http://www.finep.gov.br/a-finep-externo/estagio", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "BNDES (Programa de Estágio)", "url": "https://www.bndes.gov.br/wps/portal/site/home/quem-somos/trabalhe-conosco/estagio", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "Eletronuclear (Setor Elétrico)", "url": "https://www.eletronuclear.gov.br/Quem-Somos/Paginas/Estagio.aspx", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "CEPEL (Pesquisa de Energia Elétrica)", "url": "https://www.cepel.br/trabalhe-conosco/", "cidade": "Rio de Janeiro - RJ (Fundão)"},
    {"nome": "EPE (Empresa de Pesquisa Energética)", "url": "https://www.epe.gov.br/pt/a-epe/trabalhe-na-epe", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "CEDAE (Sistemas Fluidomecânicos)", "url": "https://cedae.com.br/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "TRF2 (Tribunal Regional Federal 2ª Região)", "url": "https://www.trf2.jus.br/trf2/institucional/estagio", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "TJRJ (Tribunal de Justiça RJ)", "url": "https://www.tjrj.jus.br/web/guest/institucional/estagio", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "TRT-1 (Tribunal Regional do Trabalho RJ)", "url": "https://www.trt1.jus.br/web/guest/estagio", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "Governo do Estado RJ (Trabalho e Estágio)", "url": "https://www.rj.gov.br/cidadao/servicos/trabalho-e-estagio/categoria/20", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "CGE-RJ (Controladoria Geral do Estado)", "url": "https://cge.rj.gov.br/programa-de-estagio/", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "Prefeitura do Rio (IplanRio)", "url": "https://iplanrio.prefeitura.rio/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "Prefeitura de Duque de Caxias", "url": "https://portal.duquedecaxias.rj.gov.br/", "cidade": "Duque de Caxias - RJ"},
    {"nome": "Prefeitura de Nova Iguaçu", "url": "https://www.novaiguacu.rj.gov.br/", "cidade": "Nova Iguaçu - RJ"},
    {"nome": "IEL-RJ / FIRJAN (Estágios Industriais)", "url": "https://www.firjan.com.br/iel/", "cidade": "Rio de Janeiro / Baixada"},
    {"nome": "CIEE (Processos Seletivos Públicos)", "url": "https://portal.ciee.org.br/processos-seletivos-especiais/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "MUDES (Estágios RJ)", "url": "https://www.mudes.org.br/", "cidade": "Rio de Janeiro / Baixada"}
]

FONTES_BOLSAS = [
    {"nome": "CEFET/RJ (UFCIRJ) — Editais & SRI Intercâmbio", "url": "https://www.cefet-rj.br/index.php/editais-e-processos-seletivos", "cidade": "CEFET/RJ / Portugal"},
    {"nome": "DIPPG CEFET/RJ — PIBIC & Pesquisa", "url": "https://dippg.cefet-rj.br/", "cidade": "CEFET/RJ (UFCIRJ)"},
    {"nome": "FAPERJ — Editais IC & Inovação (ITI)", "url": "https://www.faperj.br/?id=28.5.7", "cidade": "Estado do Rio de Janeiro"},
    {"nome": "CNPq — Bolsas & Chamadas Públicas", "url": "https://www.gov.br/cnpq/pt-br/acesso-a-informacao/acoes-e-programas/programas/programas-ict", "cidade": "Governo Federal / RJ"}
]

FONTES_PREMIOS = [
    {"nome": "CREA-RJ — Prêmio de Trabalhos Científicos e Tecnológicos", "url": "https://www.crea-rj.org.br/premiocrea/", "cidade": "Rio de Janeiro - RJ", "hub_direto": True},
    {"nome": "CNPq / FRM / Shell — Prêmio Jovem Cientista", "url": "https://jovemcientista.cnpq.br/projeto/premio-jovem-cientista", "cidade": "Nacional / Online", "hub_direto": True},
    {"nome": "CNPq — Portal de Prêmios Científicos", "url": "https://www.gov.br/cnpq/pt-br/assuntos/noticias/premios", "cidade": "Nacional / Online", "hub_direto": False},
    {"nome": "DIPPG CEFET/RJ — JIPP / JIC / SEPEX", "url": "https://dippg.cefet-rj.br/jipp/", "cidade": "CEFET/RJ (UFCIRJ)", "hub_direto": True},
    {"nome": "ABCM — Congressos & Prêmios (CREEM / COBEM / CONEM)", "url": "https://abcm.org.br/news", "cidade": "Nacional / Engenharia Mecânica", "hub_direto": False},
    {"nome": "Finep — Chamadas & Inovação (MCTI)", "url": "http://www.finep.gov.br/chamadas-publicas", "cidade": "Nacional / RJ", "hub_direto": False}
]

FONTES_IMERSOES_UNIV = [
    {"nome": "Parque Tecnológico da UFRJ — Editais & Escola de Inovação", "url": "https://www.parque.ufrj.br/editais/", "cidade": "Rio de Janeiro - RJ (Fundão)"},
    {"nome": "Parque Tecnológico da UFRJ — Imersões & Programas", "url": "https://www.parque.ufrj.br/noticias/", "cidade": "Rio de Janeiro - RJ (Fundão)"},
    {"nome": "COPPE / UFRJ — Escolas, Inovação & Editais", "url": "https://coppe.ufrj.br/", "cidade": "Rio de Janeiro - RJ (Fundão)"},
    {"nome": "Instituto Gênesis PUC-Rio — Inovação & Desafios", "url": "https://www.genesis.puc-rio.br/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "IME — Inst. Militar de Engenharia (Eventos & Prêmios)", "url": "https://www.ime.eb.mil.br/", "cidade": "Rio de Janeiro - RJ (Urca)"},
    {"nome": "LNCC (MCTI) — Escolas de Verão & Modelagem Computacional", "url": "https://www.gov.br/lncc/pt-br", "cidade": "Petrópolis - RJ / Online"},
    {"nome": "Inova Unicamp — Desafio Unicamp & Prêmios de Inovação", "url": "https://www.inova.unicamp.br/", "cidade": "Nacional / Unicamp"},
    {"nome": "Poli-USP — Inovação, Desafios & Escolas de Engenharia", "url": "https://www.poli.usp.br/", "cidade": "Nacional / USP"},
    {"nome": "ITA — Competições, Escolas & Chamadas de Engenharia", "url": "https://www.ita.br/", "cidade": "Nacional / ITA"}
]

CERTIFICACOES_LATTES = [
    {"area": "Credly & Fabricantes", "selo": "ANSYS BADGE", "titulo": "ANSYS Innovation Courses — CFD (Fluent), Heat Transfer & FEA", "inst": "ANSYS Inc. (Oficial)", "mod": "EAD • Gratuito com Badge Verificado", "desc": "Física computacional de fluidos, transferência de calor e elementos finitos — base direta para pesquisa e Europa.", "link": "https://courses.ansys.com/"},
    {"area": "Credly & Fabricantes", "selo": "CREDLY BADGE", "titulo": "Autodesk Learn & Certification — Inventor / Fusion (CAD/CAE)", "inst": "Autodesk (Oficial)", "mod": "EAD • Gratuito (Trilhas + Badge Credly)", "desc": "Modelagem paramétrica 3D, montagens mecânicas e preparação para credenciais oficiais Autodesk.", "link": "https://www.autodesk.com/learn"},
    {"area": "Credly & Fabricantes", "selo": "MATHWORKS", "titulo": "MATLAB & Simulink Onramp + Métodos Numéricos", "inst": "MathWorks (Oficial)", "mod": "EAD • Gratuito com Certificado Verificável", "desc": "Aplicação direta em Cálculo Numérico, matrizes, EDOs e modelagem de sistemas térmicos/dinâmicos.", "link": "https://matlabacademy.mathworks.com/"},
    {"area": "Credly & Fabricantes", "selo": "CSWA PREP", "titulo": "MySolidWorks — Trilha Oficial de CAD 3D & Preparação CSWA", "inst": "Dassault Systèmes / SolidWorks", "mod": "EAD • Conta Estudante", "desc": "Projeto de peças, chapas, montagens e certificação industrial globalmente reconhecida (CSWA).", "link": "https://my.solidworks.com/training"},
    {"area": "Programação (Credly)", "selo": "CREDLY BADGE", "titulo": "Python Essentials 1 & 2 (Python Institute / Cisco NetAcad)", "inst": "Cisco Networking Academy + OpenEDG", "mod": "EAD • 100% Gratuito com Badge Credly", "desc": "Fundamentos sólidos de Python com insígnia digital verificável no Credly e LinkedIn.", "link": "https://www.netacad.com/courses/python-essentials-1"},
    {"area": "Programação (Credly)", "selo": "HARVARD CS50", "titulo": "CS50's Introduction to Programming with Python (CS50P)", "inst": "Harvard University (EUA)", "mod": "EAD • Gratuito com Certificado Oficial CS50", "desc": "Automação, tratamento de dados, regex e testes unitários em Python com peso internacional no Lattes.", "link": "https://cs50.harvard.edu/python/"},
    {"area": "Instituições de Elite", "selo": "ITA COURSERA", "titulo": "Cursos de Engenharia, Controle e Programação do ITA", "inst": "ITA — Inst. Tecnológico de Aeronáutica", "mod": "EAD • Gratuito via Auxílio Financeiro", "desc": "Cursos oficiais de professores do ITA com certificado nominal verificável para o Lattes.", "link": "https://www.coursera.org/ita"},
    {"area": "Instituições de Elite", "selo": "EUROPA", "titulo": "Solar Energy & Wind Energy Engineering (TU Delft / Polimi)", "inst": "TU Delft (Holanda) • Politecnico di Milano", "mod": "EAD • edX / Polimi Open Knowledge", "desc": "Dimensionamento fotovoltaico, aerodinâmica de turbinas eólicas e transição energética europeia.", "link": "https://www.edx.org/school/delftx"}
]


def normalizar(texto):
    if not texto:
        return ""
    mapa = str.maketrans("áàãâéêíóôõúüçÁÀÃÂÉÊÍÓÔÕÚÜÇ", "aaaaeeiooouucAAAAEEIOOOUUC")
    return texto.translate(mapa).lower()


def prazo_expirou(prazo_str):
    if not prazo_str:
        return False
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", prazo_str)
    if not m:
        return False
    try:
        dt = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        return dt < datetime.now().date()
    except ValueError:
        return False


def dias_desde(data_str):
    try:
        dt = datetime.strptime(data_str, "%d/%m/%Y").date()
        return (datetime.now().date() - dt).days
    except Exception:
        return 0


def baixar_url_seguro(url, timeout=15):
    try:
        return requests.get(url, headers=HEADERS_HTTP, timeout=timeout, allow_redirects=True)
    except requests.exceptions.SSLError:
        return requests.get(url, headers=HEADERS_HTTP, timeout=timeout, allow_redirects=True, verify=False)


def carregar_feedback():
    if os.path.exists(ARQUIVO_FEEDBACK):
        try:
            with open(ARQUIVO_FEEDBACK, "r", encoding="utf-8") as f:
                dados = json.load(f)
                return {"liked": dados.get("liked", []), "disliked": dados.get("disliked", [])}
        except Exception as e:
            print(f"Aviso ao ler feedback.json: {e}")
    return {"liked": [], "disliked": []}


def eh_valido_basico(titulo, link="", checar_local=False):
    norm_t = normalizar(titulo).strip()
    norm_l = normalizar(link)
    if norm_t in TITULOS_GENERICOS:
        return False
    if REGEX_ANOS_ANTIGOS_TITULO.search(norm_t):
        return False
    if any(t in norm_t for t in TERMOS_LIXO_NOTICIA):
        return False
    if REGEX_BLOQUEAR_PERFIL.search(norm_t):
        return False
    if checar_local and REGEX_OUTROS_LOCAIS.search(f"{norm_t} {norm_l}"):
        return False
    return True


def formatar_cidade(texto_local):
    norm = normalizar(texto_local)
    if "remoto" in norm or "home office" in norm:
        return "Remoto"
    if "duque de caxias" in norm or "xerem" in norm:
        return "Duque de Caxias - RJ"
    if "nova iguacu" in norm:
        return "Nova Iguaçu - RJ"
    if "belford roxo" in norm:
        return "Belford Roxo - RJ"
    if "rio de janeiro" in norm:
        return "Rio de Janeiro - RJ"
    if "sao paulo" in norm:
        return "São Paulo - SP"
    return texto_local


def extrair_metadados(texto_completo):
    limpo = BeautifulSoup(texto_completo or "", "html.parser").get_text(" ", strip=True)
    m_sal = re.search(r"(?:bolsa[\s\-auxílio]*|remuneração|salário|auxílio|prêmio|valor)?\s*((?:R\$|€|US\$)\s*\d{1,3}(?:[\.,]\d{3})*(?:,\d{2})?)", limpo, re.I)
    m_per = re.search(r"(?:a partir do\s*)?(\d{1,2})[º°o]\s*(?:ao\s*\d{1,2}[º°o]\s*)?(?:período|periodo|semestre)", limpo, re.I)
    m_prz = re.search(r"(?:inscrições\s*(?:abertas\s*)?até|prazo(?:\s*final)?[:\s]*|até\s*(?:o\s*dia\s*)?)(\d{1,2}[/\.]\d{1,2}(?:[/\.]\d{2,4})?|\d{1,2}\s*de\s*[a-zç]+(?:\s*de\s*\d{4})?)", limpo, re.I)
    periodo_txt = m_per.group(0).strip().capitalize() if m_per else "Ver requisitos"
    return (
        m_sal.group(1).strip() if m_sal else "Consultar no edital",
        periodo_txt,
        f"Até {m_prz.group(1).strip()}" if m_prz else "Fluxo contínuo"
    )


def extrair_trechos_criticos(texto, limite=4000):
    texto = re.sub(r"\s+", " ", texto or "").strip()
    if len(texto) <= limite:
        return texto
    partes = [texto[:1200]]
    usado = 1200
    ultimo_fim = 1200
    padrao = re.compile(
        r"(prazo|inscri[cç][õo]|cronograma|encerrad|submiss[ãa]o|per[ií]odo|semestre|requisit|bolsa|pr[êe]mio|imers[ãa]o|vagas|at[eé]\s+(?:o\s+dia\s+)?\d{1,2})",
        re.I
    )
    for m in padrao.finditer(texto, pos=1200):
        ini = max(ultimo_fim, m.start() - 120)
        fim = min(len(texto), m.end() + 320)
        if fim <= ini:
            continue
        trecho = texto[ini:fim]
        if usado + len(trecho) > limite:
            break
        partes.append(" [...] " + trecho)
        usado += len(trecho)
        ultimo_fim = fim
    return "".join(partes)


def ler_conteudo_pagina(url, titulo="", empresa=""):
    try:
        resp = baixar_url_seguro(url, timeout=15)
        if resp.status_code != 200:
            print(f"  [HTTP {resp.status_code}] {titulo[:45]} ({url[:55]})")
            return "", url, None, None
        ctype = resp.headers.get("Content-Type", "").lower()
        eh_pdf = ("pdf" in ctype) or (".pdf" in resp.url.lower().split("?")[0])
        if eh_pdf:
            try:
                from pypdf import PdfReader
                leitor = PdfReader(io.BytesIO(resp.content))
                paginas = [p.extract_text() or "" for p in leitor.pages[:6]]
                texto_pdf = extrair_trechos_criticos(" ".join(paginas), limite=4000)
                if len(texto_pdf) >= 80:
                    return f"[TEXTO EXTRAÍDO DO PDF] {texto_pdf}", resp.url, None, None
            except Exception as e:
                print(f"  [Aviso pypdf] {titulo[:40]}: {e}")
            if len(resp.content) <= 1_800_000:
                return f"[PDF ESCANEADO ANEXADO — LEIA O DOCUMENTO ANEXO] {titulo}", resp.url, base64.b64encode(resp.content).decode("ascii"), "application/pdf"
            return "", resp.url, None, None

        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "aside"]):
            tag.decompose()
        texto_html = extrair_trechos_criticos(soup.get_text(" ", strip=True), limite=4000)
        return texto_html, resp.url, None, None
    except Exception as e:
        print(f"  [Erro download] {titulo[:45]}: {type(e).__name__}")
        return "", url, None, None


async def _ler_vetrio_async(api_id, api_hash, session_str):
    from telethon import TelegramClient
    from telethon.sessions import StringSession
    achados = []
    async with TelegramClient(StringSession(session_str), int(api_id), api_hash) as client:
        alvo = None
        async for d in client.iter_dialogs(limit=150):
            if not d.is_channel:
                continue
            nome = normalizar(d.name or "")
            if "vetrio" in nome or ("vagas" in nome and "estagio" in nome) or ("vagas" in nome and "trainee" in nome):
                alvo = d.entity
                print(f"Canal Telegram conectado: {d.name}")
                break
        if not alvo:
            return achados
        async for msg in client.iter_messages(alvo, limit=45):
            txt = msg.message or ""
            if not txt:
                continue
            norm = normalizar(txt)
            if any(ex in norm for ex in ["engenharia civil", "engenharia naval", "engenharia de alimentos", "engenharia quimica"]):
                continue
            if any(k in norm for k in ["engenharia", "mecanica", "eletromecanica", "energia", "solar", "eolica", "industrial", "manutencao", "projetos", "qualidade", "processos"]):
                urls = re.findall(r"https?://[^\s\)\]]+", txt)
                if not urls and msg.entities:
                    for ent in msg.entities:
                        u = getattr(ent, "url", None)
                        if u and u.startswith("http"):
                            urls.append(u)
                if not urls:
                    continue
                img_b64 = None
                if msg.photo:
                    try:
                        buf = io.BytesIO()
                        await client.download_media(msg, file=buf)
                        raw_img = buf.getvalue()
                        if 1000 < len(raw_img) <= 900_000:
                            img_b64 = base64.b64encode(raw_img).decode("ascii")
                    except Exception as e:
                        print(f"  Aviso foto VETRio: {e}")
                limpo = txt.replace("\n", " ").strip()
                achados.append({
                    "aba": "estagios",
                    "categoria": "Agentes (Nube/MUDES/CIEE)",
                    "titulo": limpo[:120],
                    "empresa": "VETRio (Telegram)",
                    "local": "Rio de Janeiro / Remoto",
                    "link": urls[0],
                    "legenda_extra": limpo,
                    "anexo_b64": img_b64,
                    "anexo_mime": "image/jpeg" if img_b64 else None
                })
    print(f"VETRio: {len(achados)} vagas de Engenharia capturadas ({sum(1 for a in achados if a.get('anexo_b64'))} com imagem para visão da IA).")
    return achados


def buscar_vetrio_telegram():
    api_id = os.environ.get("TG_API_ID")
    api_hash = os.environ.get("TG_API_HASH")
    session_str = os.environ.get("TG_SESSION")
    if not (api_id and api_hash and session_str):
        return []
    try:
        return asyncio.run(_ler_vetrio_async(api_id, api_hash, session_str))
    except Exception as e:
        print(f"Aviso Telethon VETRio: {e}")
        return []


def buscar_gupy():
    encontradas = []
    erros = 0
    consultas = [
        "estagio engenharia mecanica",
        "estagio energia",
        "estagio manutencao",
        "estagio projetos mecanicos",
        "estagiario engenharia",
        "estagio renovaveis"
    ]
    for q in consultas:
        try:
            url = f"https://employability-portal.gupy.io/api/v1/jobs?jobName={urllib.parse.quote(q)}&limit=40&offset=0"
            resp = baixar_url_seguro(url, timeout=12)
            if resp.status_code != 200:
                erros += 1
                print(f"  [Gupy HTTP {resp.status_code}] busca '{q}'")
                continue
            for v in resp.json().get("data", []):
                titulo = v.get("name", "")
                desc = v.get("description", "")
                emp = v.get("careerPageName", "") or "Gupy"
                cid = f"{v.get('city', '')} {v.get('state', '')} {'remoto' if v.get('isRemoteWork') else ''}"
                prazo_api = v.get("applicationDeadline") or ""
                norm_tit = normalizar(titulo)
                norm_cid = normalizar(cid)
                busca = normalizar(f"{titulo} {desc} {emp}")
                eh_est = any(k in norm_tit for k in ["estagi", "intern"]) or v.get("type") == "vacancy_type_internship"
                eh_local = any(c in norm_cid for c in CIDADES_ESTAGIO)
                eh_area = any(t in busca for t in TERMOS_AREA)
                if eh_est and eh_local and eh_area and eh_valido_basico(titulo):
                    eh_ren = any(k in busca for k in ["solar", "eolica", "renovavel", "renovaveis", "eficiencia energetica", "hidrogenio", "transicao energetica"] + EMPRESAS_ENERGIA_CHAVE)
                    desc_limpa = BeautifulSoup(desc, "html.parser").get_text(" ", strip=True)
                    if prazo_api:
                        desc_limpa = f"Prazo limite oficial Gupy: {prazo_api} | {desc_limpa}"
                    encontradas.append({
                        "aba": "estagios",
                        "categoria": "Energia Solar & Eólica" if eh_ren else "Indústria & Engenharia",
                        "titulo": titulo,
                        "empresa": emp,
                        "local": formatar_cidade(cid),
                        "link": v.get("jobUrl", ""),
                        "texto_bruto": desc_limpa
                    })
        except Exception as e:
            erros += 1
            print(f"  [Gupy erro] '{q}': {type(e).__name__}")
    print(f"Gupy Portal v1: {len(encontradas)} vagas no RJ/Baixada/Remoto encontradas ({erros} erros).")
    return encontradas


def montar_bloco_aprendizado(feedback):
    likes = feedback.get("liked", [])[-12:]
    dislikes = feedback.get("disliked", [])[-18:]
    if not likes and not dislikes:
        return ""

    bloq = [i for i in dislikes if i.get("acao") == "bloquear"]
    futuro = [i for i in dislikes if i.get("acao") == "futuro"]
    ponderar = [i for i in dislikes if i.get("acao", "ponderar") not in ("bloquear", "futuro")]

    linhas = ["\nPREFERÊNCIAS E PONDERAÇÕES DO USUÁRIO:"]
    if likes:
        linhas.append("⭐ ITENS MARCADOS COMO INTERESSANTES (priorize perfis semelhantes e considere como GRANDE CHANCE):")
        for i in likes:
            linhas.append(f"  + {i.get('titulo', '')} ({i.get('empresa', '')} | {i.get('categoria', '')})")
    if bloq:
        linhas.append("🚫 BLOQUEIO FORTE (evite enviar novamente este padrão/área):")
        for i in bloq:
            mot = f" — Motivo: {i.get('motivo')}" if i.get("motivo") else ""
            linhas.append(f"  - {i.get('titulo', '')} ({i.get('empresa', '')}){mot}")
    if futuro:
        linhas.append("⏳ PAUSAR POR ENQUANTO — PERÍODO DISTANTE (NÃO mostre vagas exigindo 4º/5º+ período agora, mas NÃO bloqueie a empresa nem a área se surgir vaga compatível com 2º/3º período):")
        for i in futuro:
            mot = f" — Nota: {i.get('motivo')}" if i.get("motivo") else ""
            linhas.append(f"  ~ {i.get('titulo', '')} ({i.get('empresa', '')}){mot}")
    if ponderar:
        linhas.append("⚖️ PONDERAÇÃO CONTEXTUAL (NÃO bloqueie cegamente a empresa nem a função; avalie o contexto — ex.: função comercial/vendas numa empresa genérica não interessa, mas numa empresa de energia renovável pode valer a pena):")
        for i in ponderar:
            mot = f" — Ponderação: {i.get('motivo')}" if i.get("motivo") else ""
            linhas.append(f"  ? {i.get('titulo', '')} ({i.get('empresa', '')}){mot}")

    return "\n".join(linhas) + "\n"


def balancear_candidatos(candidatos):
    """Garante espaço justo para Estágios, Bolsas, Prêmios e Imersões Universitárias"""
    limites_cat = {
        "Imersões & Escolas Universitárias": 12,
        "Prêmios Científicos & Inovação": 10,
        "Desafios & Hackathons": 6
    }
    limites_aba = {"estagios": 22, "bolsas": 12, "desafios": 24}
    cont_aba = {"estagios": 0, "bolsas": 0, "desafios": 0}
    cont_cat = {}
    saida = []
    for c in candidatos:
        aba = c.get("aba", "estagios")
        cat = c.get("categoria", "")
        if cont_aba.get(aba, 0) >= limites_aba.get(aba, 15):
            continue
        if cat in limites_cat and cont_cat.get(cat, 0) >= limites_cat[cat]:
            continue
        saida.append(c)
        cont_aba[aba] = cont_aba.get(aba, 0) + 1
        cont_cat[cat] = cont_cat.get(cat, 0) + 1
    print(
        f"Cota balanceada p/ IA -> Estágios: {cont_aba['estagios']} | Bolsas: {cont_aba['bolsas']} | "
        f"Prêmios/Imersões/Desafios: {cont_aba['desafios']} (Imersões: {cont_cat.get('Imersões & Escolas Universitárias', 0)})"
    )
    return saida


def limpar_selo(selo, categoria):
    s = (selo or "").strip().upper()
    if not s or " OU " in s or len(s) > 26:
        if "Imersões" in categoria:
            return "IMERSÃO DE ELITE"
        if "Energia" in categoria:
            return "ENERGIA RENOVÁVEL"
        if "Prêmios" in categoria or "PIBIC" in categoria or "Mobilidade" in categoria:
            return "OURO NO LATTES"
        return "ALTA ADERÊNCIA"
    return s


def auditar_lote_com_ia(candidatos, feedback):
    api_key = os.environ.get("GEMINI_API_KEY")
    aprovados = []
    reprovados_links = set()
    if not candidatos:
        return [], reprovados_links
    if not api_key:
        print("ERRO: GEMINI_API_KEY não encontrada nos Secrets.")
        return [], reprovados_links

    links_rejeitados = {i.get("link", "") for i in feedback.get("disliked", [])}
    bloco_aprendizado = montar_bloco_aprendizado(feedback)

    preparados = []
    for c in balancear_candidatos(candidatos):
        if not c.get("link") or c["link"] in links_rejeitados:
            print(f"[OCULTADO PELO FEEDBACK] {c['titulo'][:50]}")
            continue
        texto_real = c.get("texto_bruto", "")
        url_final = c["link"]
        anexo_b64 = c.get("anexo_b64")
        anexo_mime = c.get("anexo_mime")

        if not texto_real:
            texto_real, url_final, pdf_b64, pdf_mime = ler_conteudo_pagina(c["link"], c["titulo"], c["empresa"])
            if not anexo_b64 and pdf_b64:
                anexo_b64, anexo_mime = pdf_b64, pdf_mime

        if url_final in links_rejeitados:
            continue

        if c.get("legenda_extra"):
            aviso_img = " | [IMAGEM DA VAGA ANEXADA ABAIXO — LEIA LOCAL, SEMESTRE, ATIVIDADES E BENEFÍCIOS NA IMAGEM]" if anexo_b64 else ""
            texto_real = f"Postagem VETRio: {c['legenda_extra']}{aviso_img} | Página do link: {texto_real}"

        if not texto_real.strip() and not anexo_b64:
            print(f"[SEM CONTEÚDO LEGÍVEL] {c['titulo'][:50]}")
            continue

        sal_rx, per_rx, prz_rx = extrair_metadados(f"{c['titulo']} {texto_real[:2500]}")
        c["link"] = url_final
        c["texto_bruto"] = texto_real[:3200]
        c["anexo_b64"] = anexo_b64
        c["anexo_mime"] = anexo_mime
        c["fallback"] = (sal_rx, per_rx, prz_rx)
        preparados.append(c)

    url_gemini = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"

    for inicio in range(0, len(preparados), 4):
        lote = preparados[inicio:inicio + 4]
        prompt_cab = (
            f"Hoje é {HOJE_STR}. Você é o curador pessoal e auditor ULTRA-RIGOROSO de oportunidades de Vinicius Rocha da Silva.\n"
            f"PERFIL OFICIAL: Estudante de Engenharia Mecânica na UFCIRJ / CEFET-RJ (Campus Nova Iguaçu), residente em Duque de Caxias - RJ. "
            f"Período acadêmico: concluindo o 2º período em 23/12/2026 e entrando no 3º período em janeiro/2027 (já cursando Mecânica Técnica, Cálculo Numérico, Metrologia e Física II; aprovado em Ciência dos Materiais, Programação I/II e Desenho Mecânico). "
            f"Disponibilidade: TURNO DA MANHÃ LIVRE (aulas seg-sex das 12h50 às 19h55; férias livres entre fim de dezembro e fevereiro).\n"
            f"Foco máximo: estágios no RJ, Duque de Caxias (Xerém), Nova Iguaçu, Belford Roxo ou Remoto voltados a Engenharia Mecânica, Energias Renováveis (Solar/Eólica), O&M, Confiabilidade, Termofluidos, CFD, Projetos/Manutenção; "
            f"Iniciação Científica/Tecnológica (PIBIC, FAPERJ IC/ITI, CNPq), Mobilidade Internacional (Portugal/Europa), Prêmios Científicos/Inovação (CREA-RJ, Jovem Cientista, Finep, JIPP, CREEM, ABCM) "
            f"E PROGRAMAS DE IMERSÃO / ESCOLAS DE FÉRIAS / DEEP DIVES / DESAFIOS DE UNIVERSIDADES DE PONTA (Parque Tecnológico da UFRJ, COPPE, PUC-Rio, IME, LNCC, USP/Poli, Inova Unicamp, ITA, Porto Maravalley, Firjan) abertos a graduandos de outras instituições.\n"
            f"{bloco_aprendizado}\n"
            f"REGRAS RÍGIDAS DE AUDITORIA:\n"
            f"1. IMAGENS E PDFs ANEXOS: Quando houver imagem (vaga VETRio) ou PDF anexado logo abaixo de um ITEM, LEIA o conteúdo visual para extrair local, período, atividades, bolsa e prazo. NÃO reprove por 'link encurtado' se a imagem trouxer os detalhes.\n"
            f"2. DATAS REAIS: Compare TODA data limite com HOJE ({HOJE_STR}). Se encerrou antes de {HOJE_STR}, marque aprovado=false. Se for edital sem confirmação de prazo >= {HOJE_STR}, fluxo contínuo ou janela 2027, marque aprovado=false.\n"
            f"3. PERÍODO & TRANSIÇÃO 2027: Como 2026.2 encerra em 23/12/2026, CONSIDERE O ESTUDANTE ELEGÍVEL para qualquer vaga, bolsa, imersão ou edital (inclusive FAPERJ IC/ITI e CNPq) que exija a partir do 1º, 2º OU 3º período — NUNCA reprove por exigir 'a partir do 3º período'. REPROVE apenas exigências a partir do 4º/5º/6º/7º/8º período ou estágio presencial exclusivamente à tarde.\n"
            f"4. IMERSÕES & PROGRAMAS DE OUTRAS UNIVERSIDADES: APROVE programas de imersão, deep dives (ex.: TechnipFMC/Parque UFRJ), escolas de verão/férias, desafios de inovação e prêmios universitários (UFRJ, COPPE, PUC-Rio, IME, LNCC, USP, Unicamp, ITA) se aceitarem estudantes externos de graduação em Engenharia e forem no RJ, online/híbrido ou imersão curta de férias/premiação nacional. REPROVE se for restrito apenas a alunos internos daquela universidade.\n"
            f"5. REPROVE páginas genéricas de índice/menu, notícias de vencedores/resultados, pós-graduação exclusiva e áreas sem relação (Civil pura, Naval pura, Saúde, Direito, Artesanato).\n"
            f"6. PONDERAÇÃO: Aplique os feedbacks do usuário respeitando o peso (ponderar/futuro/bloquear).\n"
            f"7. GRANDE CHANCE (destaque=true): Marque true para oportunidades muito fortes na área de Mecânica/Renováveis/Termofluidos/P&D, imersões corporativas/universitárias de engenharia com premiação ou peso alto no Lattes (ex.: Parque UFRJ, COPPE, USP, Unicamp, ITA, IME, LNCC, ABCM, CREA-RJ). Em 'selo_destaque', escolha UMA etiqueta curta (máx. 20 caracteres), como 'IMERSÃO DE ELITE', 'OURO NO LATTES', 'ENERGIA RENOVÁVEL' ou 'ALTA ADERÊNCIA' (NUNCA escreva a palavra 'ou').\n"
            f"8. PRAZO E RESUMO: Em 'prazo', coloque 'Até DD/MM/AAAA' ou 'Fluxo contínuo'. Em 'resumo', escreva 1 a 2 frases curtas (máx. 165 caracteres) explicando o escopo ou premiação.\n\n"
            f"Retorne APENAS um JSON array válido:\n"
            f'[{{"idx": 0, "aprovado": true, "destaque": false, "selo_destaque": "IMERSÃO DE ELITE", "resumo": "Resumo concreto curto", "prazo": "Até DD/MM/AAAA ou Fluxo contínuo", "requisito": "período/curso", "bolsa_premio": "valor/prêmio ou Consultar", "local": "cidade/Remoto/Online", "motivo": "motivo curto"}}]\n'
        )

        parts = [{"text": prompt_cab}]
        for idx, item in enumerate(lote):
            parts.append({
                "text": (
                    f"\n--- ITEM {idx} ---\n"
                    f"ABA: {item['aba']} | CATEGORIA: {item['categoria']} | FONTE: {item['empresa']} | LOCAL: {item['local']}\n"
                    f"TÍTULO: {item['titulo']}\n"
                    f"CONTEÚDO: {item['texto_bruto']}\n"
                )
            })
            if item.get("anexo_b64") and item.get("anexo_mime"):
                parts.append({
                    "inline_data": {
                        "mime_type": item["anexo_mime"],
                        "data": item["anexo_b64"]
                    }
                })

        resp = None
        esperas = [8, 15, 0]
        for tentativa in range(3):
            try:
                resp = requests.post(
                    url_gemini,
                    json={
                        "contents": [{"parts": parts}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0}
                    },
                    timeout=45
                )
                if resp.status_code in (429, 503) and tentativa < 2:
                    pausa = esperas[tentativa]
                    print(f"Gemini HTTP {resp.status_code} temporário — tentativa {tentativa + 1}/3, aguardando {pausa}s...")
                    time.sleep(pausa)
                    continue
                break
            except Exception as e:
                print(f"Erro no lote IA: {e}")
                resp = None
                break

        if resp is not None and resp.status_code == 200:
            try:
                raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                vereditos = {v["idx"]: v for v in json.loads(raw) if isinstance(v, dict) and "idx" in v}
                for idx, item in enumerate(lote):
                    v = vereditos.get(idx)
                    if not v or not v.get("aprovado", False):
                        reprovados_links.add(item["link"])
                        print(f"[REPROVADO] {item['titulo'][:55]} -> {v.get('motivo') if v else 'Sem veredito'}")
                        continue
                    eh_destaque = bool(v.get("destaque", False))
                    tag_log = "★ GRANDE CHANCE" if eh_destaque else "APROVADO"
                    print(f"[{tag_log}] {item['titulo'][:55]} -> {v.get('motivo')}")
                    sal_rx, per_rx, prz_rx = item["fallback"]
                    aprovados.append({
                        "aba": item["aba"],
                        "categoria": item["categoria"],
                        "titulo": item["titulo"],
                        "empresa": item["empresa"],
                        "local": v.get("local") or item["local"],
                        "periodo": v.get("requisito") or per_rx,
                        "salario": v.get("bolsa_premio") or sal_rx,
                        "prazo": v.get("prazo") or prz_rx,
                        "resumo": (v.get("resumo") or "").strip()[:190],
                        "destaque": eh_destaque,
                        "selo_destaque": limpar_selo(v.get("selo_destaque"), item["categoria"]),
                        "link": item["link"],
                        "data": HOJE_STR
                    })
            except Exception as e:
                print(f"Erro ao interpretar JSON do Gemini: {e}")
        elif resp is not None:
            print(f"Erro Gemini HTTP {resp.status_code}: {resp.text[:160]}")

        time.sleep(3)

    aprovados.sort(key=lambda x: not x.get("destaque", False))
    return aprovados, reprovados_links


def mesclar_oportunidades(antigas, aprovados, reprovados_links, feedback):
    """Mantém cards já aprovados enquanto o prazo não vencer e o usuário não recusar"""
    links_rejeitados = {i.get("link", "") for i in feedback.get("disliked", [])}
    links_curtidos = {i.get("link", "") for i in feedback.get("liked", [])}

    mapa = {}
    mantidas = 0
    for v in antigas:
        lnk = v.get("link", "")
        if not lnk or lnk in links_rejeitados:
            continue
        if prazo_expirou(v.get("prazo", "")):
            print(f"[EXPIRADO] Removendo vencido: {v.get('titulo', '')[:50]} ({v.get('prazo')})")
            continue
        if lnk in reprovados_links and lnk not in links_curtidos:
            print(f"[ENCERRADO NA REAUDITORIA] Removendo: {v.get('titulo', '')[:50]}")
            continue
        tem_data_futura = bool(re.search(r"\d{1,2}/\d{1,2}/\d{4}", v.get("prazo", "")))
        if not tem_data_futura and lnk not in links_curtidos and dias_desde(v.get("data", "")) > 21:
            print(f"[ANTIGO >21d] Removendo fluxo contínuo antigo: {v.get('titulo', '')[:50]}")
            continue
        mapa[lnk] = v
        mantidas += 1

    for v in aprovados:
        lnk = v.get("link", "")
        if lnk and lnk not in links_rejeitados and not prazo_expirou(v.get("prazo", "")):
            mapa[lnk] = v

    finais = list(mapa.values())
    finais.sort(key=lambda x: (not x.get("destaque", False), x.get("link", "") not in links_curtidos))
    print(f"Persistência: {mantidas} cards preservados de rodadas anteriores | {len(finais)} ativos no site.")
    return finais


def coletar_candidatos():
    candidatos = []

    # 1. Gupy Portal v1
    candidatos += buscar_gupy()

    # 2. Canal Privado VETRio no Telegram (com visão de imagens)
    candidatos += buscar_vetrio_telegram()

    # 3. Nube (Eng. Mecânica RJ & Baixada)
    try:
        resp = baixar_url_seguro("https://www.nube.com.br/vagas-de-estagio/engenharia-mecanica", timeout=12)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                if "/detalhes-vaga/" in a["href"]:
                    txt = a.get_text(" | ", strip=True)
                    norm = normalizar(f"{txt} {a['href']}")
                    if any(c in norm for c in CIDADES_ESTAGIO) and eh_valido_basico(txt, a["href"]):
                        link = a["href"] if a["href"].startswith("http") else f"https://www.nube.com.br{a['href']}"
                        candidatos.append({"aba": "estagios", "categoria": "Agentes (Nube/MUDES/CIEE)", "titulo": txt[:120], "empresa": "Nube — Eng. Mecânica", "local": formatar_cidade(norm), "link": link})
    except Exception:
        pass

    # 4. Órgãos Federais, Estaduais, Municipais e Institutos
    for f in FONTES_ORGAOS_PUBLICOS:
        try:
            resp = baixar_url_seguro(f["url"], timeout=10)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            achados = 0
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                norm = normalizar(txt)
                href = urllib.parse.urljoin(f["url"], a["href"])
                if 12 <= len(txt) <= 180 and href.startswith("http") and not any(ig in normalizar(f"{txt} {href}") for ig in IGNORAR_LINKS) and any(t in norm for t in ["estagio", "estagiario", "edital", "processo seletivo", "selecao", "engenharia", "mecanica", "inscricoes"]) and eh_valido_basico(txt, href):
                    candidatos.append({"aba": "estagios", "categoria": "Órgãos Públicos & Estatais", "titulo": txt, "empresa": f["nome"], "local": f["cidade"], "link": href})
                    achados += 1
                    if achados >= 2:
                        break
        except Exception:
            pass

    # 5. Bolsas Graduação & Mobilidade
    for f in FONTES_BOLSAS:
        try:
            resp = baixar_url_seguro(f["url"], timeout=10)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            achados = 0
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                norm = normalizar(txt)
                href = urllib.parse.urljoin(f["url"], a["href"])
                eh_grad = any(p in norm for p in ["pibic", "pibit", "iniciacao", "bolsa", "graduacao", "intercambio", "dupla diplomacao", "mobilidade", "portugal", "assistencia estudantil", "extensao", "monitoria", "brafitec", "erasmus"])
                tem_ab = any(k in norm for k in ["edital", "chamada", "abertura", "inscric", "selecao", "2026", "2027"])
                if 14 <= len(txt) <= 190 and href.startswith("http") and not any(ig in normalizar(f"{txt} {href}") for ig in IGNORAR_LINKS) and eh_grad and tem_ab and eh_valido_basico(txt, href):
                    eh_mob = any(m in norm for m in ["intercambio", "dupla diplomacao", "mobilidade", "portugal", "exterior", "brafitec", "erasmus"])
                    candidatos.append({"aba": "bolsas", "categoria": "Mobilidade & Subsistência Exterior" if eh_mob else "PIBIC / FAPERJ / CNPq", "titulo": txt, "empresa": f["nome"], "local": f["cidade"], "link": href})
                    achados += 1
                    if achados >= 3:
                        break
        except Exception:
            pass

    # 6. Imersões, Escolas de Férias & Desafios de Universidades de Ponta (UFRJ, COPPE, PUC-Rio, IME, LNCC, USP, Unicamp, ITA)
    gatilhos_imersao = [
        "imersao", "deep dive", "escola de inovacao", "escola de verao", "verao", "ferias",
        "bootcamp", "desafio", "hackathon", "premio", "edital", "inscric", "inovacao",
        "engenharia", "chamada", "maratona", "competicao", "2026", "2027"
    ]
    for f in FONTES_IMERSOES_UNIV:
        try:
            resp = baixar_url_seguro(f["url"], timeout=10)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            achados = 0
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                norm = normalizar(txt)
                href = urllib.parse.urljoin(f["url"], a["href"])
                if 14 <= len(txt) <= 190 and href.startswith("http") and not any(ig in normalizar(f"{txt} {href}") for ig in IGNORAR_LINKS) and any(k in norm for k in gatilhos_imersao) and eh_valido_basico(txt, href):
                    candidatos.append({
                        "aba": "desafios",
                        "categoria": "Imersões & Escolas Universitárias",
                        "titulo": txt,
                        "empresa": f["nome"].split("—")[0].strip(),
                        "local": f["cidade"],
                        "link": href
                    })
                    achados += 1
                    if achados >= 2:
                        break
        except Exception:
            pass

    # 7. Portais Oficiais de Prêmios Científicos, Inovação & Congressos
    for f in FONTES_PREMIOS:
        try:
            if f.get("hub_direto"):
                candidatos.append({"aba": "desafios", "categoria": "Prêmios Científicos & Inovação", "titulo": f["nome"], "empresa": f["nome"].split("—")[0].strip(), "local": f["cidade"], "link": f["url"]})
            resp = baixar_url_seguro(f["url"], timeout=10)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            achados = 0
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                norm = normalizar(txt)
                href = urllib.parse.urljoin(f["url"], a["href"])
                tem_gatilho = any(k in norm for k in ["premio", "edital", "regulamento", "inscric", "submiss", "creem", "cobem", "conem", "jipp", "inovacao", "chamada", "2026", "2027"])
                if 14 <= len(txt) <= 190 and href.startswith("http") and not any(ig in normalizar(f"{txt} {href}") for ig in IGNORAR_LINKS) and tem_gatilho and eh_valido_basico(txt, href):
                    candidatos.append({"aba": "desafios", "categoria": "Prêmios Científicos & Inovação", "titulo": txt, "empresa": f["nome"].split("—")[0].strip(), "local": f["cidade"], "link": href})
                    achados += 1
                    if achados >= 2:
                        break
        except Exception:
            pass

    # 8. Radar RSS (Energia + Bolsas + Imersões/Escolas Universitárias + Prêmios + Desafios)
    consultas_rss = [
        ('("Rio Energy" OR "ENGIE" OR "TAG" OR "EDP Renewables" OR "EDF Power Solutions" OR "Lightsource bp" OR "Statkraft" OR "Vestas" OR "Siemens Energy" OR "GE Vernova") ("estágio" OR "estagiário") ("engenharia" OR "mecânica" OR "energia") ("Rio de Janeiro" OR "remoto") when:14d', "estagios", "Energia Solar & Eólica", "Radar Energia & Renováveis", "Rio de Janeiro / Remoto", True),
        ('("Elecnor" OR "MDC Energia" OR "AXIA Energia" OR "Casa dos Ventos" OR "Green Solar" OR "BYD Energy" OR "Huawei Digital Power" OR "Canadian Solar") "estágio" ("engenharia" OR "mecânica" OR "solar") ("Rio de Janeiro" OR "Duque de Caxias" OR "Nova Iguaçu" OR "remoto") when:14d', "estagios", "Energia Solar & Eólica", "Radar Energia & Integradores", "Rio de Janeiro / Baixada", True),
        ('("Santander Open Academy" OR "IAESTE" OR "intercâmbio" OR "mobilidade") "graduação" ("inscrições abertas" OR "edital") when:14d', "bolsas", "Mobilidade & Subsistência Exterior", "Fomento Externo / Mobilidade", "Brasil / Portugal / Europa", False),
        ('("Parque Tecnológico da UFRJ" OR "Escola de Inovação" OR "COPPE" OR "TechnipFMC" OR "PUC-Rio" OR "IME" OR "LNCC" OR "Porto Maravalley" OR "Firjan SENAI") ("imersão" OR "deep dive" OR "escola de verão" OR "curso de férias" OR "desafio" OR "prêmio") ("engenharia" OR "graduação" OR "energia" OR "inovação") ("inscrições abertas" OR "edital") when:21d', "desafios", "Imersões & Escolas Universitárias", "Imersão / Hub Universitário RJ", "Rio de Janeiro / Online", False),
        ('("Poli-USP" OR "USP" OR "Inova Unicamp" OR "Desafio Unicamp" OR "ITA" OR "UFMG" OR "UFF" OR "UERJ") ("imersão" OR "escola de verão" OR "desafio" OR "prêmio" OR "bootcamp" OR "maratona") ("engenharia" OR "inovação" OR "energia" OR "tecnologia") ("inscrições abertas" OR "edital") when:21d', "desafios", "Imersões & Escolas Universitárias", "Programa / Prêmio Universitário", "Nacional / Online", False),
        ('("Prêmio CREA-RJ" OR "Prêmio CREA" OR "Prêmio Jovem Cientista" OR "Prêmio Finep" OR "Prêmio Mercosul" OR "Prêmio de Inovação") ("inscrições abertas" OR "edital" OR "regulamento" OR "submissão") when:21d', "desafios", "Prêmios Científicos & Inovação", "Premiação Científica / Inovação", "RJ / Nacional", False),
        ('("prêmio universitário" OR "prêmio de engenharia" OR "CREEM" OR "JIPP CEFET" OR "Catalisa ICT") ("inscrições abertas" OR "edital" OR "chamada" OR "submissão") when:21d', "desafios", "Prêmios Científicos & Inovação", "Premiação & Congresso", "RJ / Nacional", False),
        ('("Schneider Go Green" OR "NASA Space Apps" OR "Shell Eco-marathon" OR "Red Bull Basement" OR "EDP University Challenge" OR "Vale Open Innovation" OR "hackathon energia") ("inscrições abertas" OR "abertas" OR "edital") when:21d', "desafios", "Desafios & Hackathons", "Competição / Inovação Aberta", "Online / RJ / SP", True)
    ]
    for q, aba, cat, org, loc, checar_loc in consultas_rss:
        try:
            resp = baixar_url_seguro(f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=pt-BR&gl=BR&ceid=BR:pt-419", timeout=10)
            if resp.status_code == 200:
                for item in ET.fromstring(resp.content).findall(".//item")[:3]:
                    t = item.findtext("title", "").split(" - ")[0]
                    l = item.findtext("link", "")
                    if eh_valido_basico(t, l, checar_local=checar_loc):
                        candidatos.append({"aba": aba, "categoria": cat, "titulo": t, "empresa": org, "local": loc, "link": l})
        except Exception:
            pass

    vistos, filtrados = set(), []
    for c in candidatos:
        if c["link"] not in vistos:
            vistos.add(c["link"])
            filtrados.append(c)
    return filtrados


def enviar_telegram(novas):
    token, chat_id = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id or not novas:
        return
    for v in novas[:8]:
        t = v["titulo"].replace("*", "").replace("_", "").replace("[", "(").replace("]", ")")
        res = (v.get("resumo") or "").replace("*", "").replace("_", "")
        cab = f"✨ *GRANDE CHANCE — {v.get('selo_destaque', 'DESTAQUE')}* ✨" if v.get("destaque") else f"🚨 *Aprovado pela IA ({v['categoria']})*"
        bloco_res = f"\n📝 _{res}_\n" if res else "\n"
        msg = f"{cab}\n\n📌 *{t}*{bloco_res}\n🏢 {v['empresa']}\n📍 {v['local']}\n🎓 Requisito: {v['periodo']}\n⏳ Prazo: {v['prazo']}\n💰 Valor/Prêmio: {v['salario']}\n\n🔗 [Acessar Oficial]({v['link']})"
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": msg, "parse_mode": "Markdown"}, timeout=10)
        except Exception as e:
            print(f"Erro Telegram: {e}")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>RADAR.MEC — Engenharia Mecânica</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext y='.9em' font-size='90'%3E⚙️%3C/text%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Inter:wght@400;500;600;700;800&family=Space+Mono:wght@700&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#0d0d0d;--surface:#161616;--cream:#f5f2eb;--ink:#0d0d0d;--white:#f5f2eb;
  --muted:#a1a1aa;--line:#2d2d2d;--yellow:#ffe14d;--gold:#fbbf24;--mint:#6ee7b7;
  --cyan:#67e8f9;--coral:#ff7b7b;--indigo:#818cf8;--orange:#fdba74;--pink:#e879f9;--lime:#a3e635;
}
*{box-sizing:border-box;-webkit-font-smoothing:antialiased}
body{margin:0;background:var(--bg);color:var(--white);font-family:'Inter',sans-serif;padding-bottom:96px}
.topbar{position:sticky;top:0;z-index:40;background:var(--bg);border-bottom:2px solid var(--line);padding:12px 18px;display:flex;justify-content:space-between;align-items:center;gap:12px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none;color:var(--white)}
.logo-grid{display:grid;grid-template-columns:1fr 1fr;gap:3px;width:24px;height:24px}
.logo-grid span{border-radius:3px;display:block}
.lg1{background:var(--coral)}.lg2{background:var(--indigo)}.lg3{background:var(--yellow)}.lg4{background:var(--mint)}
.brand-name{font-family:'Archivo Black',sans-serif;font-size:1.05rem;letter-spacing:.02em}
.top-actions{display:flex;align-items:center;gap:8px}
.pill-status{display:inline-flex;align-items:center;gap:6px;background:var(--mint);color:var(--ink);font-family:'Space Mono',monospace;font-size:.72rem;font-weight:700;padding:6px 11px;border-radius:9px;border:2px solid var(--white);box-shadow:2px 2px 0 var(--white)}
.pill-status i{width:7px;height:7px;border-radius:50%;border:2px solid var(--ink);display:inline-block}
.icon-btn{width:36px;height:36px;border-radius:9px;border:2px solid var(--white);display:inline-flex;align-items:center;justify-content:center;cursor:pointer;font-size:1rem;transition:transform .12s;text-decoration:none}
.icon-btn:active{transform:translate(2px,2px)}
.btn-y{background:var(--yellow);color:var(--ink);box-shadow:2px 2px 0 var(--white)}
.btn-d{background:var(--surface);color:var(--white);box-shadow:2px 2px 0 var(--white)}
.wrap{max-width:1080px;margin:0 auto;padding:24px 18px}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-family:'Space Mono',monospace;font-size:.72rem;color:var(--muted);letter-spacing:.08em;text-transform:uppercase;margin-bottom:14px}
.eyebrow b{width:9px;height:9px;border-radius:50%;background:var(--white);display:inline-block}
h1{font-family:'Archivo Black',sans-serif;font-size:clamp(2.1rem,6vw,3.6rem);line-height:.98;letter-spacing:-.02em;margin:0 0 18px;text-transform:uppercase}
.mark-y{display:inline-block;background:var(--yellow);color:var(--ink);padding:2px 12px 4px;margin-top:6px;transform:rotate(-1.2deg);box-shadow:4px 4px 0 var(--white)}
.hero-desc{color:#d4d4d8;font-size:.98rem;line-height:1.5;max-width:640px;margin:0 0 22px}
.hero-btns{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:28px}
.cta-main{background:var(--yellow);color:var(--ink);border:2px solid var(--white);box-shadow:4px 4px 0 var(--white);padding:12px 18px;border-radius:11px;font-weight:800;font-size:.88rem;cursor:pointer;display:inline-flex;align-items:center;gap:8px;text-decoration:none}
.cta-sec{background:var(--surface);color:var(--white);border:2px solid var(--white);box-shadow:4px 4px 0 var(--white);padding:12px 18px;border-radius:11px;font-weight:700;font-size:.88rem;cursor:pointer;display:inline-flex;align-items:center;gap:8px;text-decoration:none}
.cta-main:active,.cta-sec:active{transform:translate(2px,2px);box-shadow:2px 2px 0 var(--white)}
.stats-grid{display:grid;grid-template-columns:repeat(3,1fr);border-top:2px solid var(--line);border-bottom:2px solid var(--line);margin-bottom:26px}
.stat-cell{padding:16px 14px;border-right:2px solid var(--line)}
.stat-cell:last-child{border-right:none}
.stat-lbl{font-family:'Space Mono',monospace;font-size:.68rem;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}
.stat-num{font-family:'Archivo Black',sans-serif;font-size:clamp(1.6rem,4vw,2.2rem);margin-top:4px;color:var(--white)}
.stat-gold{color:var(--yellow)}
.sec-tag{font-family:'Space Mono',monospace;font-size:.72rem;color:var(--muted);letter-spacing:.08em;text-transform:uppercase;margin:20px 0 10px}
.dock,.frow{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}
.dock a{background:var(--surface);color:var(--white);border:2px solid var(--line);padding:7px 12px;border-radius:9px;text-decoration:none;font-size:.8rem;font-weight:600;transition:.15s}
.dock a:hover{border-color:var(--yellow);color:var(--yellow)}
.fpill{background:var(--surface);color:var(--muted);border:2px solid var(--line);padding:7px 13px;border-radius:9px;font-family:'Space Mono',monospace;font-size:.74rem;font-weight:700;cursor:pointer;text-transform:uppercase}
.fpill.active{background:var(--yellow);color:var(--ink);border-color:var(--white);box-shadow:2px 2px 0 var(--white)}
.fpill-gold{border-color:var(--yellow);color:var(--yellow)}
.fpill-gold.active{background:linear-gradient(120deg,#ffe14d,#fff5b8,#ffe14d);color:var(--ink);box-shadow:0 0 14px rgba(255,225,77,.45)}

.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px;margin-top:14px}
.card{position:relative;overflow:hidden;background:var(--surface);border:2px solid var(--white);border-radius:16px;padding:18px;box-shadow:5px 5px 0 var(--white);display:flex;flex-direction:column;justify-content:space-between;transition:transform .15s}
.card:hover{transform:translate(-2px,-2px);box-shadow:7px 7px 0 var(--yellow)}
.card.is-liked{border-color:var(--mint);box-shadow:5px 5px 0 var(--mint)}

@keyframes shimmer{0%{transform:translateX(-120%) skewX(-20deg)}100%{transform:translateX(260%) skewX(-20deg)}}
@keyframes twinkle{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.55;transform:scale(1.2)}}
.card.is-destaque{border:2.5px solid var(--yellow);background:linear-gradient(165deg,#211d0f 0%,#161616 42%,#161616 100%);box-shadow:5px 5px 0 var(--yellow),0 0 22px rgba(255,225,77,.18)}
.card.is-destaque::before{content:"";position:absolute;top:0;left:0;width:45%;height:100%;background:linear-gradient(90deg,transparent,rgba(255,225,77,.12),transparent);pointer-events:none;animation:shimmer 4.5s infinite}
.star-banner{display:inline-flex;align-items:center;gap:6px;background:linear-gradient(90deg,#ffe14d,#fde047,#fef08a);color:var(--ink);font-family:'Space Mono',monospace;font-size:.69rem;font-weight:700;padding:5px 10px;border-radius:8px;border:1.5px solid var(--ink);box-shadow:2px 2px 0 var(--white);margin-bottom:12px;text-transform:uppercase;width:fit-content}
.star-banner .sp{display:inline-block;animation:twinkle 1.8s ease-in-out infinite}

.c-head{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px}
.c-left{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.c-num{font-family:'Space Mono',monospace;font-size:.82rem;font-weight:700;color:var(--muted)}
.tag{font-family:'Space Mono',monospace;font-size:.68rem;font-weight:700;padding:4px 8px;border-radius:6px;border:1.5px solid var(--ink);color:var(--ink);text-transform:uppercase}
.t-eng{background:var(--mint)}.t-pub{background:var(--yellow)}.t-ag{background:var(--indigo)}.t-bol{background:var(--cyan)}.t-mob{background:var(--orange)}.t-des{background:var(--coral)}.t-prm{background:var(--pink)}.t-ime{background:var(--lime)}.t-cur{background:var(--cyan)}
.c-date{font-family:'Space Mono',monospace;font-size:.68rem;color:var(--muted)}
.card h3{margin:0 0 5px;font-size:1.05rem;font-weight:800;line-height:1.3;color:var(--white)}
.c-emp{margin:0 0 10px;font-size:.82rem;color:var(--muted);font-weight:600}
.c-resumo{margin:0 0 12px;font-size:.83rem;line-height:1.45;color:#e4e4e7;background:rgba(255,255,255,.04);border-left:3px solid var(--cyan);padding:8px 10px;border-radius:0 8px 8px 0}
.card.is-destaque .c-resumo{border-left-color:var(--yellow);background:rgba(255,225,77,.07)}
.specs{background:#0d0d0d;border:1.5px solid var(--line);border-radius:10px;padding:10px 12px;margin-bottom:14px;display:flex;flex-direction:column;gap:6px;font-size:.8rem}
.specs div{display:flex;justify-content:space-between;gap:10px}
.specs span{color:var(--muted);font-family:'Space Mono',monospace;font-size:.7rem;text-transform:uppercase}
.specs b{text-align:right;font-weight:600;color:var(--white)}
.specs .prz{color:var(--yellow);font-weight:700}
.desc{margin:4px 0 0;color:#d4d4d8;line-height:1.45;font-size:.82rem}
.c-foot{display:flex;flex-direction:column;gap:8px}
.btn-open{display:flex;justify-content:space-between;align-items:center;background:var(--white);color:var(--ink);text-decoration:none;padding:10px 14px;border-radius:10px;font-family:'Space Mono',monospace;font-weight:700;font-size:.78rem;border:2px solid var(--white);transition:.15s}
.btn-open:hover{background:var(--yellow);border-color:var(--yellow)}
.card.is-destaque .btn-open{background:var(--yellow);border-color:var(--yellow)}
.fb-row{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.fb-btn{background:#0d0d0d;color:var(--white);border:1.5px solid var(--line);border-radius:9px;padding:8px 10px;font-size:.76rem;font-weight:700;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:5px;transition:.15s}
.fb-like:hover,.fb-like.active{background:var(--mint);color:var(--ink);border-color:var(--mint)}
.fb-nope:hover{background:var(--coral);color:var(--ink);border-color:var(--coral)}
.cream-box{background:var(--cream);color:var(--ink);border-radius:20px;padding:28px 24px;margin-top:34px;border:2px solid var(--white);box-shadow:6px 6px 0 var(--cyan)}
.cb-badge{display:inline-flex;align-items:center;gap:8px;font-family:'Space Mono',monospace;font-size:.74rem;font-weight:700;margin-bottom:14px}
.cb-badge span{background:var(--cyan);border:2px solid var(--ink);padding:2px 7px;border-radius:5px}
.cream-box h2{font-family:'Archivo Black',sans-serif;font-size:clamp(1.7rem,5vw,2.6rem);line-height:1;margin:0 0 22px;text-transform:uppercase}
.mark-c{display:inline-block;background:var(--cyan);padding:2px 10px 4px;transform:rotate(-1deg)}
.cb-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px}
.cb-item{display:flex;gap:12px;align-items:flex-start}
.cb-ico{width:38px;height:38px;flex-shrink:0;background:var(--cyan);border:2px solid var(--ink);border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:1.1rem}
.cb-item b{display:block;font-size:.86rem;text-transform:uppercase;margin-bottom:3px}
.cb-item p{margin:0;font-size:.82rem;color:#3f3f46;line-height:1.4}

.bottom-nav{position:fixed;bottom:0;left:0;right:0;z-index:50;background:#111;border-top:2px solid var(--line);display:flex;justify-content:space-around;align-items:center;padding:8px 6px calc(8px + env(safe-area-inset-bottom))}
.bnav-btn{background:transparent;border:2px solid transparent;color:var(--muted);display:flex;flex-direction:column;align-items:center;gap:3px;font-size:.68rem;font-weight:700;cursor:pointer;padding:6px 12px;border-radius:10px;min-width:62px;transition:all .15s}
.bnav-btn span.ico{font-size:1.15rem}
.bnav-btn:hover{color:var(--white)}
.bnav-btn.active{background:var(--yellow);color:var(--ink)!important;border:2px solid var(--white);box-shadow:3px 3px 0 var(--white);transform:translateY(-3px)}

.modal-bg{position:fixed;inset:0;z-index:100;background:rgba(0,0,0,.84);display:flex;align-items:flex-end;justify-content:center;padding:16px}
@media(min-width:640px){.modal-bg{align-items:center}}
.modal{background:#121212;color:var(--white);border:2px solid var(--white);box-shadow:6px 6px 0 var(--yellow);border-radius:20px;width:100%;max-width:480px;padding:22px}
.m-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}
.m-top h3{margin:0;font-family:'Archivo Black',sans-serif;font-size:1.12rem;text-transform:uppercase}
.m-close{background:transparent;border:none;color:var(--muted);font-size:1.2rem;cursor:pointer;font-weight:700}
.m-desc{font-size:.82rem;color:#d4d4d8;margin:0 0 12px;line-height:1.45}
.m-sublbl{font-family:'Space Mono',monospace;font-size:.68rem;color:var(--muted);text-transform:uppercase;margin:10px 0 7px}
.mode-grid{display:grid;grid-template-columns:1fr;gap:7px;margin-bottom:12px}
.mode-btn{background:#1a1a1a;color:var(--white);border:1.5px solid var(--line);border-radius:10px;padding:9px 11px;text-align:left;cursor:pointer;display:flex;flex-direction:column;gap:2px}
.mode-btn b{font-size:.8rem}
.mode-btn small{font-size:.72rem;color:var(--muted)}
.mode-btn.sel{background:var(--yellow);color:var(--ink);border-color:var(--white)}
.mode-btn.sel small{color:#27272a}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.chip{background:#1f1f1f;color:var(--white);border:1.5px solid var(--line);padding:6px 10px;border-radius:8px;font-size:.74rem;font-weight:600;cursor:pointer}
.chip.sel{background:var(--cyan);color:var(--ink);border-color:var(--white)}
.m-input{width:100%;background:#0a0a0a;color:var(--white);border:2px solid var(--line);border-radius:10px;padding:11px 12px;font-family:'Inter',sans-serif;font-size:.85rem;margin-bottom:14px}
.m-input:focus{outline:none;border-color:var(--yellow)}
.m-submit{width:100%;background:var(--white);color:var(--ink);border:none;border-radius:99px;padding:12px;font-weight:800;font-size:.9rem;cursor:pointer}
.m-submit:hover{background:var(--yellow)}
.toast{position:fixed;top:72px;right:18px;z-index:120;background:var(--yellow);color:var(--ink);border:2px solid var(--ink);box-shadow:4px 4px 0 var(--white);padding:10px 15px;border-radius:10px;font-weight:800;font-size:.82rem;max-width:310px}
.hidden{display:none!important}
.vazio{grid-column:1/-1;background:var(--surface);border:2px dashed var(--line);border-radius:16px;padding:28px;text-align:center;color:var(--muted)}
</style>
</head>
<body>

<header class="topbar">
  <a href="#" class="brand" onclick="setAba('todas')">
    <div class="logo-grid"><span class="lg1"></span><span class="lg2"></span><span class="lg3"></span><span class="lg4"></span></div>
    <span class="brand-name">RADAR.MEC</span>
  </a>
  <div class="top-actions">
    <span class="pill-status" id="sync-pill"><i></i> IA ATIVA</span>
    <button class="icon-btn btn-y" onclick="abrirConfig()" title="Configurar Memória da IA">⚙</button>
    <a class="icon-btn btn-d" href="https://github.com/__REPO__/actions" target="_blank" title="Abrir GitHub Actions">↗</a>
  </div>
</header>

<main class="wrap">
  <section>
    <div class="eyebrow"><b></b> UFCIRJ (CEFET/RJ) • 2º → 3º PERÍODO (MANHÃ LIVRE) • ATUALIZADO __ATUALIZACAO__</div>
    <h1>TUDO QUE VOCÊ PRECISA.<br>DIRETO NO SEU<br><span class="mark-y">RADAR.</span></h1>
    <p class="hero-desc">Estágios de Engenharia Mecânica &amp; Energias Renováveis no RJ/Baixada, canal VETRio, bolsas de graduação, <b>imersões universitárias (Parque UFRJ, COPPE, PUC-Rio, IME, USP, Unicamp, ITA)</b>, prêmios e certificações Lattes.</p>
    <div class="hero-btns">
      <button class="cta-main" onclick="abrirConfig()">🧠 Treinar IA / Conectar GitHub</button>
      <a class="cta-sec" href="https://linktr.ee/vagas.estagio.rio" target="_blank">📲 Canal VETRio</a>
    </div>
    <div class="stats-grid">
      <div class="stat-cell"><div class="stat-lbl">Aprovadas</div><div class="stat-num" id="st-total">__TOTAL__</div></div>
      <div class="stat-cell"><div class="stat-lbl">✨ Grandes Chances</div><div class="stat-num stat-gold" id="st-destaques">__DESTAQUES__</div></div>
      <div class="stat-cell"><div class="stat-lbl">Feedbacks IA</div><div class="stat-num" id="st-fb">__FB_COUNT__</div></div>
    </div>
  </section>

  <div id="p-op">
    <div class="sec-tag">01 // ACESSO RÁPIDO AOS PORTAIS, HUBS &amp; PRÊMIOS</div>
    <div class="dock">
      <a href="https://www.parque.ufrj.br/editais/" target="_blank">🚀 Parque UFRJ</a>
      <a href="https://www.crea-rj.org.br/premiocrea/" target="_blank">🏆 Prêmio CREA-RJ</a>
      <a href="https://jovemcientista.cnpq.br/projeto/premio-jovem-cientista" target="_blank">🧪 Jovem Cientista</a>
      <a href="https://www.inova.unicamp.br/" target="_blank">💡 Inova Unicamp</a>
      <a href="https://dippg.cefet-rj.br/jipp/" target="_blank">📄 JIPP CEFET</a>
      <a href="https://www.santanderopenacademy.com/pt_br/index.html" target="_blank">🌍 Santander</a>
      <a href="https://www.faperj.br/?id=28.5.7" target="_blank">🔬 FAPERJ</a>
      <a href="https://www.gov.br/inmetro/pt-br/acesso-a-informacao/servidores/estagio" target="_blank">🏛️ INMETRO</a>
      <a href="https://www.nube.com.br/vagas-de-estagio/engenharia-mecanica" target="_blank">📋 Nube</a>
      <a href="https://www.firjan.com.br/iel/" target="_blank">🏭 IEL-RJ</a>
    </div>

    <div class="sec-tag">02 // FILTROS RÁPIDOS</div>
    <div class="frow">
      <button class="fpill fpill-gold" id="btn-so-dest" onclick="toggleSoDestaques(this)">✨ Só Grandes Chances</button>
    </div>

    <div id="c-est">
      <div class="frow" id="fcity">
        <button class="fpill active" onclick="setCity('todas',this)">Todas Cidades</button>
        <button class="fpill" onclick="setCity('Rio de Janeiro',this)">Rio</button>
        <button class="fpill" onclick="setCity('Duque de Caxias',this)">Caxias</button>
        <button class="fpill" onclick="setCity('Nova Iguaçu',this)">Nova Iguaçu</button>
        <button class="fpill" onclick="setCity('Belford Roxo',this)">Belford Roxo</button>
        <button class="fpill" onclick="setCity('Remoto',this)">Remoto</button>
      </div>
    </div>

    <div id="c-bol" class="hidden">
      <div class="frow" id="fbol">
        <button class="fpill active" onclick="setBolsa('todas',this)">Todas Bolsas</button>
        <button class="fpill" onclick="setBolsa('Mobilidade & Subsistência Exterior',this)">Mobilidade &amp; Portugal</button>
        <button class="fpill" onclick="setBolsa('PIBIC / FAPERJ / CNPq',this)">PIBIC / FAPERJ / CNPq</button>
      </div>
    </div>

    <div id="c-des" class="hidden">
      <div class="frow" id="fdes">
        <button class="fpill active" onclick="setPremio('todas',this)">Todos</button>
        <button class="fpill" onclick="setPremio('Imersões & Escolas Universitárias',this)">Imersões &amp; Escolas (UFRJ/USP/ITA)</button>
        <button class="fpill" onclick="setPremio('Prêmios Científicos & Inovação',this)">Prêmios &amp; Congressos (CREA/CNPq)</button>
        <button class="fpill" onclick="setPremio('Desafios & Hackathons',this)">Desafios &amp; Hackathons</button>
      </div>
    </div>

    <div class="sec-tag" id="titulo-lista">03 // TODAS AS OPORTUNIDADES AUDITADAS</div>
    <div class="grid" id="grid-op">__CARDS_OP__</div>
  </div>

  <div id="p-cur" class="hidden">
    <div class="sec-tag">CERTIFICAÇÕES DE PESO PARA O LATTES &amp; CREDLY</div>
    <div class="frow" id="fcur">
      <button class="fpill active" onclick="setArea('todas',this)">Todas (__CERT_COUNT__)</button>
      <button class="fpill" onclick="setArea('Credly & Fabricantes',this)">ANSYS / MATLAB / CAD</button>
      <button class="fpill" onclick="setArea('Programação (Credly)',this)">Python (Credly/Harvard)</button>
      <button class="fpill" onclick="setArea('Instituições de Elite',this)">ITA &amp; Europa</button>
    </div>
    <div class="grid">__CARDS_CUR__</div>
  </div>

  <section class="cream-box">
    <div class="cb-badge"><span>IA</span> VISÃO + HUBS UNIVERSITÁRIOS</div>
    <h2>SEU FEEDBACK AFINA O <span class="mark-c">ALGORITMO.</span></h2>
    <div class="cb-list">
      <div class="cb-item"><div class="cb-ico">✨</div><div><b>GRANDES CHANCES NO TOPO</b><p>Estágios de Mecânica/Renováveis, imersões de universidades de ponta e prêmios de peso no Lattes sobem com brilho dourado.</p></div></div>
      <div class="cb-item"><div class="cb-ico">👁️</div><div><b>VISÃO NAS FOTOS &amp; PDFs</b><p>O Gemini lê diretamente as imagens do VETRio e os PDFs dos editais para checar período e prazo exato.</p></div></div>
      <div class="cb-item"><div class="cb-ico">⚖️</div><div><b>PONDERAÇÃO INTELIGENTE</b><p>Os cards continuam visíveis enquanto estiverem abertos — você escolhe entre ponderar, guardar pro futuro ou bloquear.</p></div></div>
    </div>
  </section>
</main>

<nav class="bottom-nav">
  <button class="bnav-btn active" data-aba="todas" onclick="setAba('todas')"><span class="ico">🏠</span><span>Todas</span></button>
  <button class="bnav-btn" data-aba="estagios" onclick="setAba('estagios')"><span class="ico">⚡</span><span>Estágios</span></button>
  <button class="bnav-btn" data-aba="bolsas" onclick="setAba('bolsas')"><span class="ico">🎓</span><span>Bolsas</span></button>
  <button class="bnav-btn" data-aba="desafios" onclick="setAba('desafios')"><span class="ico">🏆</span><span>Prêmios</span></button>
  <button class="bnav-btn" data-aba="cursos" onclick="setAba('cursos')"><span class="ico">🏅</span><span>Lattes</span></button>
</nav>

<div id="modal-nope" class="modal-bg hidden" onclick="if(event.target===this)fecharModais()">
  <div class="modal">
    <div class="m-top"><h3>Feedback para a IA</h3><button class="m-close" onclick="fecharModais()">✕</button></div>
    <p class="m-desc" id="nope-titulo">Como a IA deve interpretar este feedback?</p>

    <div class="m-sublbl">1. Peso da decisão</div>
    <div class="mode-grid" id="mode-grid">
      <button class="mode-btn sel" data-acao="ponderar" onclick="selMode(this)">
        <b>⚖️ Ponderar pelo contexto</b>
        <small>Não coube aqui, mas avalie caso a caso (ex.: outra empresa de energia pode valer).</small>
      </button>
      <button class="mode-btn" data-acao="futuro" onclick="selMode(this)">
        <b>⏳ Guardar pro futuro (período distante)</b>
        <small>Não mandar agora, mas manter a empresa/área no radar para semestres futuros.</small>
      </button>
      <button class="mode-btn" data-acao="bloquear" onclick="selMode(this)">
        <b>🚫 Bloquear padrão</b>
        <small>Área fora do perfil (ex.: Eng. Civil, notícia, encerrado) — não enviar parecidos.</small>
      </button>
    </div>

    <div class="m-sublbl">2. Motivo rápido (opcional)</div>
    <div class="chips" id="nope-chips">
      <button class="chip" onclick="selChip(this)">Prazo encerrado</button>
      <button class="chip" onclick="selChip(this)">Função fora (ex.: vendas/adm)</button>
      <button class="chip" onclick="selChip(this)">Outra engenharia (ex.: Civil)</button>
      <button class="chip" onclick="selChip(this)">Período avançado demais</button>
      <button class="chip" onclick="selChip(this)">Longe / outra cidade</button>
      <button class="chip" onclick="selChip(this)">Só notícia, não vaga/edital</button>
    </div>
    <input type="text" id="nope-texto" class="m-input" placeholder="Ex.: vendas aqui não, mas em energia solar vale...">
    <button class="m-submit" onclick="confirmarRejeicao()">Enviar ponderação para a IA</button>
  </div>
</div>

<div id="modal-cfg" class="modal-bg hidden" onclick="if(event.target===this)fecharModais()">
  <div class="modal">
    <div class="m-top"><h3>Conectar Memória da IA</h3><button class="m-close" onclick="fecharModais()">✕</button></div>
    <p class="m-desc">Cole seu <b>Token do GitHub</b> (com permissão de escrita em <i>Contents</i> no repositório <b>radar-vagas</b>) para que seus cliques salvem direto no <code>feedback.json</code> e treinem o Gemini.</p>
    <input type="password" id="cfg-token" class="m-input" placeholder="github_pat_... ou ghp_...">
    <button class="m-submit" onclick="salvarToken()">Salvar conexão neste aparelho</button>
    <p class="m-desc" style="margin-top:12px;margin-bottom:0;font-size:.75rem;color:#a1a1aa" id="cfg-status"></p>
  </div>
</div>

<div id="toast" class="toast hidden"></div>

<script>
const REPO = "__REPO__";
let aba='todas', city='todas', bolsa='todas', premio='todas', soDestaques=false, acaoSel='ponderar', cardAlvo=null;
let localFB = JSON.parse(localStorage.getItem('radar_fb_v1') || '{"liked":[],"disliked":[]}');

function toast(msg){
  const t=document.getElementById('toast');t.textContent=msg;t.classList.remove('hidden');
  clearTimeout(window._tt);window._tt=setTimeout(()=>t.classList.add('hidden'),3400);
}
function toB64(str){const b=new TextEncoder().encode(str);let s='';b.forEach(x=>s+=String.fromCharCode(x));return btoa(s)}
function fromB64(b64){const s=atob(b64.replace(/\s/g,''));const b=Uint8Array.from(s,c=>c.charCodeAt(0));return new TextDecoder().decode(b)}

function atualizarBadgeSync(){
  const tem = !!localStorage.getItem('radar_gh_pat');
  const pill = document.getElementById('sync-pill');
  pill.innerHTML = tem ? '<i></i> IA SYNC ON' : '<i></i> LOCAL';
  document.getElementById('cfg-status').textContent = tem ? '🟢 Conectado ao GitHub: cada feedback atualiza feedback.json automaticamente.' : '🟡 Sem token: seus votos funcionam neste navegador, mas ainda não vão para o robô do GitHub.';
}

function aplicarEstadoLocal(){
  const likes = new Set(localFB.liked.map(x=>x.link));
  const dislikes = new Set(localFB.disliked.map(x=>x.link));
  document.querySelectorAll('.item-din').forEach(card=>{
    const lnk = card.dataset.link;
    if(dislikes.has(lnk)){ card.dataset.hidden='1'; card.style.display='none'; }
    if(likes.has(lnk)){
      card.classList.add('is-liked');
      const b=card.querySelector('.fb-like'); if(b){b.classList.add('active');b.textContent='👍 Salvo p/ IA';}
    }
  });
  const totalLocal = likes.size + dislikes.size;
  document.getElementById('st-fb').textContent = Math.max(Number(document.getElementById('st-fb').textContent), totalLocal);
  atualizarBadgeSync();
}

async function sincronizarGitHub(item, tipo){
  const pat = localStorage.getItem('radar_gh_pat');
  if(!pat){ toast(tipo==='like' ? '👍 Salvo aqui (conecte em ⚙ p/ treinar o robô)' : '⚖️ Salvo aqui (conecte em ⚙ p/ avisar o robô)'); return; }
  toast('🧠 Salvando ponderação no GitHub...');
  const url = `https://api.github.com/repos/${REPO}/contents/feedback.json`;
  const headers = {'Authorization':'Bearer '+pat, 'Accept':'application/vnd.github+json', 'Content-Type':'application/json'};
  try{
    let sha=null, dados={liked:[], disliked:[]};
    const rGet = await fetch(url+'?t='+Date.now(), {headers});
    if(rGet.ok){
      const j = await rGet.json();
      sha = j.sha;
      dados = JSON.parse(fromB64(j.content));
      dados.liked = dados.liked || []; dados.disliked = dados.disliked || [];
    }
    dados.liked = dados.liked.filter(x=>x.link!==item.link);
    dados.disliked = dados.disliked.filter(x=>x.link!==item.link);
    if(tipo==='like') dados.liked.push(item); else dados.disliked.push(item);
    const body = {message:`Feedback IA (${tipo}/${item.acao||'like'}): ${item.titulo.slice(0,36)}`, content:toB64(JSON.stringify(dados,null,2))};
    if(sha) body.sha = sha;
    const rPut = await fetch(url, {method:'PUT', headers, body:JSON.stringify(body)});
    if(rPut.ok){ toast(tipo==='like' ? '✅ IA treinada: prioridade salva!' : '✅ IA atualizada com sua ponderação!'); }
    else{ toast('⚠️ Erro no Token GitHub (confira em ⚙)'); }
  }catch(e){ toast('⚠️ Falha de rede ao salvar no GitHub'); }
}

function extrairCard(card){
  return {
    titulo: card.dataset.titulo, empresa: card.dataset.empresa,
    categoria: card.dataset.cat, local: card.dataset.city,
    link: card.dataset.link, data: new Date().toLocaleDateString('pt-BR')
  };
}

function curtirCard(btn){
  const card = btn.closest('.card');
  const item = extrairCard(card);
  localFB.liked = localFB.liked.filter(x=>x.link!==item.link);
  localFB.disliked = localFB.disliked.filter(x=>x.link!==item.link);
  localFB.liked.push(item);
  localStorage.setItem('radar_fb_v1', JSON.stringify(localFB));
  card.classList.add('is-liked');
  btn.classList.add('active'); btn.textContent='👍 Salvo p/ IA';
  document.getElementById('st-fb').textContent = Number(document.getElementById('st-fb').textContent) + 1;
  sincronizarGitHub(item, 'like');
}

function abrirRejeitar(btn){
  cardAlvo = btn.closest('.card');
  document.getElementById('nope-titulo').textContent = '"' + cardAlvo.dataset.titulo.slice(0,70) + '"';
  acaoSel = 'ponderar';
  document.querySelectorAll('#mode-grid .mode-btn').forEach(b=>b.classList.toggle('sel', b.dataset.acao==='ponderar'));
  document.querySelectorAll('#nope-chips .chip').forEach(c=>c.classList.remove('sel'));
  document.getElementById('nope-texto').value='';
  document.getElementById('modal-nope').classList.remove('hidden');
}

function selMode(el){
  acaoSel = el.dataset.acao;
  document.querySelectorAll('#mode-grid .mode-btn').forEach(b=>b.classList.remove('sel'));
  el.classList.add('sel');
}

function selChip(el){ el.classList.toggle('sel'); }

function confirmarRejeicao(){
  if(!cardAlvo) return;
  const chips = [...document.querySelectorAll('#nope-chips .chip.sel')].map(c=>c.textContent);
  const extra = document.getElementById('nope-texto').value.trim();
  if(extra) chips.push(extra);
  const item = extrairCard(cardAlvo);
  item.acao = acaoSel;
  item.motivo = chips.join('; ') || (acaoSel==='futuro' ? 'Período distante — considerar no futuro' : acaoSel==='bloquear' ? 'Fora do perfil' : 'Não coube neste contexto específico');
  localFB.disliked = localFB.disliked.filter(x=>x.link!==item.link);
  localFB.liked = localFB.liked.filter(x=>x.link!==item.link);
  localFB.disliked.push(item);
  localStorage.setItem('radar_fb_v1', JSON.stringify(localFB));
  cardAlvo.dataset.hidden='1'; cardAlvo.style.display='none';
  document.getElementById('st-fb').textContent = Number(document.getElementById('st-fb').textContent) + 1;
  fecharModais();
  sincronizarGitHub(item, 'dislike');
}

function abrirConfig(){
  document.getElementById('cfg-token').value = localStorage.getItem('radar_gh_pat') || '';
  atualizarBadgeSync();
  document.getElementById('modal-cfg').classList.remove('hidden');
}

function salvarToken(){
  const v = document.getElementById('cfg-token').value.trim();
  if(v) localStorage.setItem('radar_gh_pat', v); else localStorage.removeItem('radar_gh_pat');
  atualizarBadgeSync();
  fecharModais();
  toast(v ? '🟢 GitHub conectado! Seus feedbacks já treinam a IA.' : 'Token removido deste aparelho.');
}

function fecharModais(){
  document.getElementById('modal-nope').classList.add('hidden');
  document.getElementById('modal-cfg').classList.add('hidden');
}

const TITULOS_ABA = {
  todas: '03 // TODAS AS OPORTUNIDADES AUDITADAS',
  estagios: '03 // ESTÁGIOS RJ, BAIXADA & ENERGIA',
  bolsas: '03 // BOLSAS DE GRADUAÇÃO & MOBILIDADE',
  desafios: '03 // IMERSÕES, PRÊMIOS & DESAFIOS'
};

function setAba(a){
  aba=a;
  document.querySelectorAll('.bnav-btn').forEach(b=>b.classList.toggle('active', b.dataset.aba===a));
  document.getElementById('p-op').classList.toggle('hidden', a==='cursos');
  document.getElementById('p-cur').classList.toggle('hidden', a!=='cursos');
  document.getElementById('c-est').style.display=(a==='estagios'||a==='todas')?'block':'none';
  document.getElementById('c-bol').classList.toggle('hidden', a!=='bolsas');
  document.getElementById('c-des').classList.toggle('hidden', a!=='desafios');
  if(TITULOS_ABA[a]) document.getElementById('titulo-lista').textContent = TITULOS_ABA[a];
  filtrar();
}
function toggleSoDestaques(b){soDestaques=!soDestaques;b.classList.toggle('active',soDestaques);filtrar()}
function setCity(c,b){city=c;document.querySelectorAll('#fcity .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');filtrar()}
function setBolsa(bl,b){bolsa=bl;document.querySelectorAll('#fbol .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');filtrar()}
function setPremio(pr,b){premio=pr;document.querySelectorAll('#fdes .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');filtrar()}
function filtrar(){
  document.querySelectorAll('.item-din').forEach(x=>{
    if(x.dataset.hidden==='1'){x.style.display='none';return;}
    const okDest=(!soDestaques || x.dataset.destaque==='1');
    const okAba=(aba==='todas'||x.dataset.aba===aba);
    const okCity=(city==='todas'||(aba!=='estagios'&&aba!=='todas')||x.dataset.aba!=='estagios'||x.dataset.city.includes(city));
    const okBol=(aba!=='bolsas'||bolsa==='todas'||x.dataset.cat===bolsa);
    const okDes=(aba!=='desafios'||premio==='todas'||x.dataset.cat===premio);
    x.style.display=(okDest&&okAba&&okCity&&okBol&&okDes)?'flex':'none';
  });
}
function setArea(ar,b){
  document.querySelectorAll('#fcur .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');
  document.querySelectorAll('.card-cur').forEach(x=>{x.style.display=(ar==='todas'||x.dataset.area===ar)?'flex':'none'});
}
aplicarEstadoLocal();
</script>
</body>
</html>
"""


def gerar_html(itens, feedback):
    atualizacao = datetime.now().strftime("%d/%m/%Y %H:%M")
    cores = {
        "Energia Solar & Eólica": "t-eng",
        "Órgãos Públicos & Estatais": "t-pub",
        "Agentes (Nube/MUDES/CIEE)": "t-ag",
        "PIBIC / FAPERJ / CNPq": "t-bol",
        "Mobilidade & Subsistência Exterior": "t-mob",
        "Desafios & Hackathons": "t-des",
        "Prêmios Científicos & Inovação": "t-prm",
        "Imersões & Escolas Universitárias": "t-ime"
    }

    cards_op = []
    qtd_destaques = 0
    for idx, v in enumerate(itens, 1):
        num = f"{idx:02d}"
        t_esc = html.escape(v["titulo"], quote=True)
        e_esc = html.escape(v["empresa"], quote=True)
        c_esc = html.escape(v["categoria"], quote=True)
        l_esc = html.escape(v["local"], quote=True)
        u_esc = html.escape(v["link"], quote=True)
        p_esc = html.escape(v["periodo"], quote=True)
        s_esc = html.escape(v["salario"], quote=True)
        z_esc = html.escape(v["prazo"], quote=True)
        r_esc = html.escape(v.get("resumo") or "", quote=True)
        eh_dest = bool(v.get("destaque", False))
        if eh_dest:
            qtd_destaques += 1
        selo_dest = html.escape(limpar_selo(v.get("selo_destaque"), v["categoria"]), quote=True)
        tag_cls = cores.get(v["categoria"], "t-eng")

        cls_dest = " is-destaque" if eh_dest else ""
        banner_dest = f'<div class="star-banner"><span class="sp">✨</span><span>GRANDE CHANCE • {selo_dest}</span><span class="sp">✨</span></div>' if eh_dest else ""
        bloco_res = f'<p class="c-resumo">{r_esc}</p>' if r_esc else ""

        cards_op.append(
            f'<article class="card item-din{cls_dest}" data-destaque="{"1" if eh_dest else "0"}" data-aba="{v["aba"]}" data-cat="{c_esc}" data-city="{l_esc}" data-titulo="{t_esc}" data-empresa="{e_esc}" data-link="{u_esc}">'
            f'<div>{banner_dest}<div class="c-head"><div class="c-left"><span class="c-num">{num}</span><span class="tag {tag_cls}">{c_esc}</span></div><span class="c-date">{v["data"]}</span></div>'
            f'<h3>{t_esc}</h3><p class="c-emp">{e_esc}</p>{bloco_res}'
            f'<div class="specs"><div><span>Local</span><b>{l_esc}</b></div><div><span>Prazo</span><b class="prz">{z_esc}</b></div><div><span>Requisito</span><b>{p_esc}</b></div><div><span>Valor/Prêmio</span><b>{s_esc}</b></div></div></div>'
            f'<div class="c-foot"><a href="{u_esc}" target="_blank" rel="noopener" class="btn-open"><span>ABRIR OPORTUNIDADE</span><span>→</span></a>'
            f'<div class="fb-row"><button class="fb-btn fb-like" onclick="curtirCard(this)">👍 Interessante</button><button class="fb-btn fb-nope" onclick="abrirRejeitar(this)">👎 Feedback</button></div></div>'
            f'</article>'
        )

    html_op = "\n".join(cards_op) if cards_op else '<div class="vazio">Nenhuma oportunidade aberta aprovada pela auditoria IA nesta rodada.</div>'

    cards_cur = []
    for idx, c in enumerate(CERTIFICACOES_LATTES, 1):
        cards_cur.append(
            f'<article class="card card-cur" data-area="{html.escape(c["area"], quote=True)}">'
            f'<div><div class="c-head"><div class="c-left"><span class="c-num">{idx:02d}</span><span class="tag t-cur">{html.escape(c["selo"])}</span></div><span class="c-date">{html.escape(c["area"])}</span></div>'
            f'<h3>{html.escape(c["titulo"])}</h3><p class="c-emp">{html.escape(c["inst"])}</p>'
            f'<div class="specs"><div><span>Formato</span><b>{html.escape(c["mod"])}</b></div><p class="desc">{html.escape(c["desc"])}</p></div></div>'
            f'<div class="c-foot"><a href="{html.escape(c["link"], quote=True)}" target="_blank" rel="noopener" class="btn-open"><span>ACESSAR OFICIAL</span><span>→</span></a></div>'
            f'</article>'
        )

    fb_total = len(feedback.get("liked", [])) + len(feedback.get("disliked", []))
    pagina = (
        HTML_TEMPLATE
        .replace("__REPO__", REPO_GITHUB)
        .replace("__ATUALIZACAO__", atualizacao)
        .replace("__TOTAL__", str(len(itens)))
        .replace("__DESTAQUES__", str(qtd_destaques))
        .replace("__FB_COUNT__", str(fb_total))
        .replace("__CERT_COUNT__", str(len(CERTIFICACOES_LATTES)))
        .replace("__CARDS_OP__", html_op)
        .replace("__CARDS_CUR__", "\n".join(cards_cur))
    )

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(pagina)


def main():
    feedback = carregar_feedback()
    antigas = []
    if os.path.exists(ARQUIVO_DADOS):
        try:
            with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
                antigas = json.load(f)
        except Exception:
            antigas = []

    links_antigos = {v["link"] for v in antigas}
    candidatos = coletar_candidatos()
    print(f"Candidatos coletados antes da IA: {len(candidatos)} | Feedback carregado: {len(feedback['liked'])} likes / {len(feedback['disliked'])} feedbacks")

    aprovados, reprovados_links = auditar_lote_com_ia(candidatos, feedback)
    finais = mesclar_oportunidades(antigas, aprovados, reprovados_links, feedback)
    ineditas = [v for v in aprovados if v["link"] not in links_antigos]

    with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
        json.dump(finais, f, ensure_ascii=False, indent=2)

    gerar_html(finais, feedback)
    enviar_telegram(ineditas)
    print(f"Concluído! {len(finais)} oportunidades ativas no site ({sum(1 for x in finais if x.get('destaque'))} Grandes Chances | {len(ineditas)} novas hoje).")


if __name__ == "__main__":
    main()
