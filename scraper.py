import json
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests
from bs4 import BeautifulSoup

ARQUIVO_DADOS = "vagas.json"
HOJE_STR = datetime.now().strftime("%d/%m/%Y")

CIDADES_ESTAGIO = ["rio de janeiro", "duque de caxias", "xerem", "belford roxo", "nova iguacu"]
ANOS_EXPIRADOS = ["2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025"]

TERMOS_ENCERRADOS = [
    "resultado final", "resultado preliminar", "homologacao", "homologação",
    "inscricoes encerradas", "inscrições encerradas", "gabarito", "convocacao",
    "convocação", "classificacao final", "classificação final", "errata",
    "evento passado", "faturou", "venceu", "conquistou", "encerrou"
]

BLOQUEAR_PERFIL = [
    "mestrado", "doutorado", "pos-graduacao", "pós-graduação", "nota 10",
    "pesquisador visitante", "cientista do nosso estado", "jovem cientista do nosso estado",
    "hospital", "hospitais", "saude", "saúde", "medicina", "enfermagem", "biomedicina",
    "agro", "agritech", "foodtech", "alimentos", "agricultura", "veterinaria", "pesca",
    "odontologia", "farmacia", "humanidades", "letras", "artes", "cultura", "turismo",
    "educacao basica", "ensino medio", "escola publica", "direito", "psicologia"
]

OUTRAS_CIDADES_ESTADOS = [
    "lajeado", "uberlandia", "campina", "rio verde", "minas gerais", "belo horizonte",
    "bahia", "salvador", "parana", "curitiba", "rio grande do sul", "porto alegre",
    "santa catarina", "florianopolis", "pernambuco", "recife", "ceara", "fortaleza",
    "goias", "goiania", "amazonas", "manaus", "brasilia", "paraiba", "espirito santo",
    "vitoria", "maringa", "londrina", "joinville", "blumenau", "sorocaba", "campinas"
]

TERMOS_AREA = [
    "engenharia mecanica", "eng. mecanica", "mecanica", "mechanical",
    "energia solar", "fotovoltaica", "energia eolica", "eolica", "wind",
    "energias renovaveis", "energia renovavel", "eficiencia energetica",
    "termofluidos", "climatizacao", "refrigeracao", "hvac", "ar condicionado",
    "manutencao mecanica", "projetos mecanicos", "metrologia", "cfd", "hidrogenio"
]

IGNORAR_LINKS = [
    "facebook", "instagram", "youtube", "bluesky", "twitter", "x.com",
    "linkedin.com/company", "socioambiental", "cultural", "investidor",
    "logo", "imprensa", "ouvidoria", "fale conosco", "politica de privacidade",
    "acessibilidade", "mapa do site", "login", "entrar", "esqueci minha senha"
]

FONTES_ORGAOS_PUBLICOS = [
    {"nome": "TRF2 (Tribunal Regional Federal 2ª Região)", "url": "https://www.trf2.jus.br/trf2/institucional/estagio", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "TJRJ (Tribunal de Justiça RJ)", "url": "https://www.tjrj.jus.br/web/guest/institucional/estagio", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "TRT-1 (Tribunal Regional do Trabalho RJ)", "url": "https://www.trt1.jus.br/web/guest/estagio", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "Governo do Estado RJ (Trabalho e Estágio)", "url": "https://www.rj.gov.br/cidadao/servicos/trabalho-e-estagio/categoria/20", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "CGE-RJ (Controladoria Geral do Estado)", "url": "https://cge.rj.gov.br/programa-de-estagio/", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "Prefeitura do Rio (IplanRio)", "url": "https://iplanrio.prefeitura.rio/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "Prefeitura de Duque de Caxias", "url": "https://portal.duquedecaxias.rj.gov.br/", "cidade": "Duque de Caxias - RJ"},
    {"nome": "INMETRO (Campus Xerém)", "url": "https://www.gov.br/inmetro/pt-br/acesso-a-informacao/servidores/estagio", "cidade": "Duque de Caxias - RJ (Xerém)"},
    {"nome": "CEPEL (Pesquisa de Energia Elétrica)", "url": "https://www.cepel.br/trabalhe-conosco/", "cidade": "Rio de Janeiro - RJ (Fundão)"},
    {"nome": "EPE (Empresa de Pesquisa Energética)", "url": "https://www.epe.gov.br/pt/a-epe/trabalhe-na-epe", "cidade": "Rio de Janeiro - RJ (Centro)"},
    {"nome": "CIEE (Processos Seletivos Públicos)", "url": "https://portal.ciee.org.br/processos-seletivos-especiais/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "MUDES (Estágios RJ)", "url": "https://www.mudes.org.br/", "cidade": "Rio de Janeiro / Baixada"}
]

FONTES_BOLSAS = [
    {"nome": "CEFET/RJ (UFCIRJ) — Editais & SRI Intercâmbio", "url": "https://www.cefet-rj.br/index.php/editais-e-processos-seletivos", "cidade": "CEFET/RJ / Portugal"},
    {"nome": "DIPPG CEFET/RJ — PIBIC & Pesquisa", "url": "https://dippg.cefet-rj.br/", "cidade": "CEFET/RJ (UFCIRJ)"},
    {"nome": "FAPERJ — Editais IC & Inovação (ITI)", "url": "https://www.faperj.br/?id=28.5.7", "cidade": "Estado do Rio de Janeiro"},
    {"nome": "CNPq — Bolsas & Chamadas Públicas", "url": "https://www.gov.br/cnpq/pt-br/acesso-a-informacao/acoes-e-programas/programas/programas-ict", "cidade": "Governo Federal / RJ"},
    {"nome": "CAPES — Mobilidade & Editais Internacionais", "url": "https://www.gov.br/capes/pt-br/acesso-a-informacao/acoes-e-programas/bolsas/bolsas-e-auxilios-internacionais", "cidade": "Exterior / Portugal"}
]

EMPRESAS_GUPY = [
    "braskem", "vibraenergia", "raizen", "engiebrasil", "enel",
    "edf-renewables", "equinor", "ternium", "whitemartins",
    "eletrobras", "light", "naturgy", "subsea7", "technipfmc", "modec"
]

CERTIFICACOES_LATTES = [
    {"area": "Credly & Fabricantes", "selo": "Badge Oficial ANSYS", "titulo": "ANSYS Innovation Courses — CFD (Fluent), Heat Transfer & FEA", "inst": "ANSYS Inc. (Oficial)", "mod": "EAD • Gratuito com Badge Verificado", "desc": "Física computacional de fluidos, transferência de calor e elementos finitos — base direta para pesquisa e Europa.", "link": "https://courses.ansys.com/"},
    {"area": "Credly & Fabricantes", "selo": "Credly Badge", "titulo": "Autodesk Learn & Certification — Inventor / Fusion (CAD/CAE)", "inst": "Autodesk (Oficial)", "mod": "EAD • Gratuito (Trilhas + Badge Credly)", "desc": "Modelagem paramétrica 3D, montagens mecânicas e preparação para credenciais oficiais Autodesk.", "link": "https://www.autodesk.com/learn"},
    {"area": "Credly & Fabricantes", "selo": "Certificado Oficial", "titulo": "MATLAB & Simulink Onramp + Métodos Numéricos", "inst": "MathWorks (Oficial)", "mod": "EAD • Gratuito com Certificado Verificável", "desc": "Aplicação direta em Cálculo Numérico, matrizes, EDOs e modelagem de sistemas térmicos/dinâmicos.", "link": "https://matlabacademy.mathworks.com/"},
    {"area": "Credly & Fabricantes", "selo": "Credencial CSWA", "titulo": "MySolidWorks — Trilha Oficial de CAD 3D & Preparação CSWA", "inst": "Dassault Systèmes / SolidWorks", "mod": "EAD • Conta Estudante", "desc": "Projeto de peças, chapas, montagens e certificação industrial globalmente reconhecida (CSWA).", "link": "https://my.solidworks.com/training"},
    {"area": "Programação (Credly)", "selo": "Credly Badge", "titulo": "Python Essentials 1 & 2 (Python Institute / Cisco NetAcad)", "inst": "Cisco Networking Academy + OpenEDG", "mod": "EAD • 100% Gratuito com Badge Credly", "desc": "Fundamentos sólidos de Python com insígnia digital verificável no Credly e LinkedIn.", "link": "https://www.netacad.com/courses/python-essentials-1"},
    {"area": "Programação (Credly)", "selo": "Certificado Harvard", "titulo": "CS50's Introduction to Programming with Python (CS50P)", "inst": "Harvard University (EUA)", "mod": "EAD • Gratuito com Certificado Oficial CS50", "desc": "Automação, tratamento de dados, regex e testes unitários em Python com peso internacional no Lattes.", "link": "https://cs50.harvard.edu/python/"},
    {"area": "Instituições de Elite", "selo": "Certificado ITA", "titulo": "Cursos de Engenharia, Controle e Programação do ITA", "inst": "ITA — Inst. Tecnológico de Aeronáutica (Coursera)", "mod": "EAD • Gratuito via Auxílio Financeiro", "desc": "Cursos oficiais de professores do ITA com certificado nominal verificável para o Lattes.", "link": "https://www.coursera.org/ita"},
    {"area": "Instituições de Elite", "selo": "Universidade Europeia", "titulo": "Solar Energy & Wind Energy Engineering (TU Delft / Polimi)", "inst": "TU Delft (Holanda) • Politecnico di Milano", "mod": "EAD • edX / Polimi Open Knowledge", "desc": "Dimensionamento fotovoltaico, aerodinâmica de turbinas eólicas e transição energética europeia.", "link": "https://www.edx.org/school/delftx"}
]


def normalizar(texto):
    if not texto:
        return ""
    mapa = str.maketrans("áàãâéêíóôõúüçÁÀÃÂÉÊÍÓÔÕÚÜÇ", "aaaaeeiooouucAAAAEEIOOOUUC")
    return texto.translate(mapa).lower()


def eh_valido_basico(titulo, texto_extra="", link=""):
    comb = normalizar(f"{titulo} {texto_extra[:1500]} {link}")
    if any(a in comb for a in ANOS_EXPIRADOS):
        return False
    if any(t in comb for t in TERMOS_ENCERRADOS):
        return False
    if any(b in comb for b in BLOQUEAR_PERFIL):
        return False
    return True


def regiao_permitida_desafio(texto):
    norm = normalizar(texto)
    return not any(cid in norm for cid in OUTRAS_CIDADES_ESTADOS)


def formatar_cidade(texto_local):
    norm = normalizar(texto_local)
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
    m_prz = re.search(r"(?:inscrições\s*(?:abertas\s*)?até|prazo(?:\s*final)?[:\s]*|até\s*(?:o\s*dia\s*)?)(\d{1,2}[/\.]\d{1,2}(?:[/\.]\d{2,4})?|\d{1,2}\s*de\s*[a-zç]+)", limpo, re.I)
    periodo_num = int(m_per.group(1)) if m_per else 0
    periodo_txt = m_per.group(0).strip().capitalize() if m_per else "Ver requisitos"
    return (
        m_sal.group(1).strip() if m_sal else "Consultar no edital",
        periodo_txt,
        periodo_num,
        m_prz.group(1).strip() if m_prz else "Inscrições Abertas"
    )


def chave_evento_unico(titulo):
    norm = normalizar(titulo)
    if "nasa" in norm and any(k in norm for k in ["space apps", "hackathon", "maratona", "desafio"]):
        return "evento_nasa_space_apps"
    if "schneider" in norm and "go green" in norm:
        return "evento_schneider_go_green"
    if "shell" in norm and ("eco-marathon" in norm or "eco marathon" in norm):
        return "evento_shell_ecomarathon"
    if "red bull" in norm and "basement" in norm:
        return "evento_redbull_basement"
    if "edp" in norm and "challenge" in norm:
        return "evento_edp_challenge"
    return None


def eh_titulo_semelhante(titulo_novo, existentes, chaves_vistas):
    chave = chave_evento_unico(titulo_novo)
    if chave:
        if chave in chaves_vistas:
            return True
        chaves_vistas.add(chave)
        return False
    limpo_novo = normalizar(titulo_novo.split(" - ")[0])
    p_novo = {p for p in re.findall(r"\w+", limpo_novo) if len(p) > 3}
    for ex in existentes:
        p_ex = {p for p in re.findall(r"\w+", normalizar(ex.split(" - ")[0])) if len(p) > 3}
        if p_novo and p_ex and (len(p_novo & p_ex) / len(p_novo | p_ex)) >= 0.48:
            return True
    return False


def ler_conteudo_pagina(url):
    try:
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10, allow_redirects=True)
        if resp.status_code != 200:
            return "", url
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "aside"]):
            tag.decompose()
        return soup.get_text(" ", strip=True)[:2200], resp.url
    except Exception:
        return "", url


def auditar_lote_com_ia(candidatos):
    """Envia todos os candidatos (estágios, editais, bolsas e desafios) em lotes de 8 para o Gemini 2.5 Flash"""
    api_key = os.environ.get("GEMINI_API_KEY")
    aprovados = []

    if not candidatos:
        return []

    # 1. Lê o texto real de cada link (quando ainda não veio preenchido pela API da Gupy)
    preparados = []
    for c in candidatos[:32]:
        texto_real = c.get("texto_bruto", "")
        url_final = c["link"]
        if not texto_real:
            texto_real, url_final = ler_conteudo_pagina(c["link"])
        if not eh_valido_basico(c["titulo"], texto_real, url_final):
            continue
        if c["aba"] == "desafios" and not regiao_permitida_desafio(f"{c['titulo']} {texto_real[:1200]}"):
            continue
        sal_rx, per_rx, per_num, prz_rx = extrair_metadados(f"{c['titulo']} {texto_real[:1800]}")
        if c["aba"] == "estagios" and per_num >= 6:
            continue
        c["link"] = url_final
        c["texto_bruto"] = texto_real[:1500] if texto_real else f"Título: {c['titulo']} | Local: {c['local']}"
        c["fallback"] = (sal_rx, per_rx, prz_rx)
        preparados.append(c)

    if not api_key:
        print("Aviso: GEMINI_API_KEY não configurada. Aplicando filtro padrão.")
        for c in preparados:
            sal_rx, per_rx, prz_rx = c["fallback"]
            aprovados.append({
                "aba": c["aba"], "categoria": c["categoria"], "titulo": c["titulo"],
                "empresa": c["empresa"], "local": c["local"], "periodo": per_rx,
                "salario": sal_rx, "prazo": prz_rx, "link": c["link"], "data": HOJE_STR
            })
        return aprovados

    url_gemini = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"

    # 2. Envia em lotes de 8 itens para evitar limite de requisições por minuto
    for inicio in range(0, len(preparados), 8):
        lote = preparados[inicio:inicio + 8]
        bloco_itens = ""
        for idx, item in enumerate(lote):
            bloco_itens += (
                f"\n--- ITEM {idx} ---\n"
                f"ABA: {item['aba']} | CATEGORIA: {item['categoria']} | LOCAL: {item['local']}\n"
                f"TÍTULO: {item['titulo']}\n"
                f"CONTEÚDO DA PÁGINA: {item['texto_bruto']}\n"
            )

        prompt = (
            f"Hoje é {HOJE_STR}. Você é o auditor pessoal de oportunidades de Vinicius Rocha da Silva.\n"
            f"PERFIL:\n"
            f"- Estudante indo para o 4º período de Engenharia Mecânica no CEFET/RJ (Nova Iguaçu).\n"
            f"- Estágios presenciais permitidos APENAS em: Rio de Janeiro (Capital), Duque de Caxias (incl. Xerém), Nova Iguaçu e Belford Roxo.\n"
            f"- Áreas: Engenharia Mecânica, Energias Renováveis (Solar/Eólica), Termofluidos, CFD, Manutenção/Projetos, Metrologia, Python/MATLAB.\n"
            f"- Bolsas de interesse: Graduação (PIBIC, FAPERJ IC/ITI, CNPq, Extensão, Mobilidade/Subsistência Santander/CAPES/Portugal).\n\n"
            f"REGRAS DE REPROVAÇÃO (marque aprovado=false se QUALQUER uma ocorrer):\n"
            f"1. Prazo vencido antes de {HOJE_STR}, artigo antigo (2018-2025) ou evento passado ('Evento passado', 'venceu', 'faturou', 'encerrou').\n"
            f"2. Exige pós-graduação (mestrado/doutorado), diploma concluído ou estágio que exige a partir do 6º/7º/8º período.\n"
            f"3. Área totalmente fora de Engenharia/Energia/Tecnologia (saúde, hospitais, direito, agro, letras, cultura).\n"
            f"4. Estágio presencial fora das 4 cidades do RJ, ou desafio presencial fora do eixo RJ/SP sem modalidade online.\n\n"
            f"Analise todos os itens abaixo e retorne EXCLUSIVAMENTE um JSON array no formato:\n"
            f'[{{"idx": 0, "aprovado": true, "prazo": "data ou Inscrições Abertas", "requisito": "ex: 4º período / Graduação", "bolsa_premio": "valor ou Consultar", "local": "cidade/modalidade", "motivo": "motivo curto"}}]\n'
            f"{bloco_itens}"
        )

        try:
            resp = requests.post(
                url_gemini,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}
                },
                timeout=30
            )
            if resp.status_code == 200:
                raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                vereditos = {v["idx"]: v for v in json.loads(raw) if isinstance(v, dict) and "idx" in v}
                for idx, item in enumerate(lote):
                    v = vereditos.get(idx)
                    sal_rx, per_rx, prz_rx = item["fallback"]
                    if v is None:
                        continue
                    if not v.get("aprovado", False):
                        print(f"[IA REPROVOU] {item['titulo'][:55]} -> {v.get('motivo')}")
                        continue
                    print(f"[IA APROVOU]  {item['titulo'][:55]} -> {v.get('motivo')}")
                    aprovados.append({
                        "aba": item["aba"],
                        "categoria": item["categoria"],
                        "titulo": item["titulo"],
                        "empresa": item["empresa"],
                        "local": v.get("local") or item["local"],
                        "periodo": v.get("requisito") or per_rx,
                        "salario": v.get("bolsa_premio") or sal_rx,
                        "prazo": v.get("prazo") or prz_rx,
                        "link": item["link"],
                        "data": HOJE_STR
                    })
            else:
                print(f"Aviso Gemini HTTP {resp.status_code}: {resp.text[:160]}")
                for item in lote:
                    sal_rx, per_rx, prz_rx = item["fallback"]
                    aprovados.append({
                        "aba": item["aba"], "categoria": item["categoria"], "titulo": item["titulo"],
                        "empresa": item["empresa"], "local": item["local"], "periodo": per_rx,
                        "salario": sal_rx, "prazo": prz_rx, "link": item["link"], "data": HOJE_STR
                    })
        except Exception as e:
            print(f"Erro no lote IA: {e}")

        time.sleep(2)

    return aprovados


def coletar_candidatos():
    candidatos = []

    # 1. Nube (Eng. Mecânica RJ & Baixada)
    try:
        resp = requests.get("https://www.nube.com.br/vagas-de-estagio/engenharia-mecanica", headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                if "/detalhes-vaga/" in a["href"]:
                    txt = a.get_text(" | ", strip=True)
                    norm = normalizar(f"{txt} {a['href']}")
                    if any(c in norm for c in CIDADES_ESTAGIO) and eh_valido_basico(txt, "", a["href"]):
                        link = a["href"] if a["href"].startswith("http") else f"https://www.nube.com.br{a['href']}"
                        candidatos.append({"aba": "estagios", "categoria": "Agentes (Nube/MUDES/CIEE)", "titulo": txt[:120], "empresa": "Nube — Eng. Mecânica", "local": formatar_cidade(norm), "link": link})
    except Exception as e:
        print(f"Aviso Nube: {e}")

    # 2. Órgãos Públicos (TRF2, Governo RJ, Prefeituras, INMETRO, CEPEL, EPE, CIEE, MUDES)
    for f in FONTES_ORGAOS_PUBLICOS:
        try:
            resp = requests.get(f["url"], headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            soup = BeautifulSoup(resp.text, "html.parser")
            achados = 0
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                norm = normalizar(txt)
                href = a["href"] if a["href"].startswith("http") else "/".join(f["url"].split("/")[:3]) + a["href"]
                if 12 <= len(txt) <= 180 and href.startswith("http") and not any(ig in normalizar(f"{txt} {href}") for ig in IGNORAR_LINKS) and any(t in norm for t in ["estagio", "edital", "processo seletivo", "selecao", "engenharia", "mecanica", "inscricoes"]) and eh_valido_basico(txt, "", href):
                    candidatos.append({"aba": "estagios", "categoria": "Órgãos Públicos & Estatais", "titulo": txt, "empresa": f["nome"], "local": f["cidade"], "link": href})
                    achados += 1
                    if achados >= 3:
                        break
        except Exception as e:
            print(f"Aviso ({f['nome']}): {e}")

    # 3. Empresas de Energia & Indústria na Gupy (RJ & Baixada)
    for emp in EMPRESAS_GUPY:
        try:
            resp = requests.get(f"https://portal.api.gupy.io/api/job?jobName=estagio&subdomain={emp}&limit=30", headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if resp.status_code == 200:
                for v in resp.json().get("data", []):
                    titulo, desc = v.get("name", ""), v.get("description", "")
                    cid = f"{v.get('city', '')} {v.get('state', '')}"
                    busca = normalizar(f"{titulo} {desc}")
                    if "estagio" in normalizar(titulo) and any(c in normalizar(cid) for c in CIDADES_ESTAGIO) and any(t in busca for t in TERMOS_AREA) and eh_valido_basico(titulo):
                        eh_ren = any(k in busca for k in ["solar", "eolica", "renovavel", "renovaveis", "eficiencia energetica", "hidrogenio"])
                        desc_limpa = BeautifulSoup(desc, "html.parser").get_text(" ", strip=True)
                        candidatos.append({"aba": "estagios", "categoria": "Energia Solar & Eólica" if eh_ren else "Indústria & Engenharia", "titulo": titulo, "empresa": emp.upper(), "local": formatar_cidade(cid), "link": v.get("jobUrl", f"https://{emp}.gupy.io/"), "texto_bruto": desc_limpa})
        except Exception as e:
            print(f"Aviso Gupy ({emp}): {e}")

    # 4. Bolsas Graduação & Mobilidade (CEFET/UFCIRJ, FAPERJ, CNPq, CAPES)
    for f in FONTES_BOLSAS:
        try:
            resp = requests.get(f["url"], headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            soup = BeautifulSoup(resp.text, "html.parser")
            achados = 0
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                norm = normalizar(txt)
                href = a["href"] if a["href"].startswith("http") else "/".join(f["url"].split("/")[:3]) + a["href"]
                eh_grad = any(p in norm for p in ["pibic", "pibiti", "iniciacao cientifica", "iniciacao tecnologica", "graduacao", "intercambio", "dupla diplomacao", "mobilidade", "portugal", "assistencia estudantil"])
                eh_eng = any(k in norm for k in ["engenharia", "energia", "renovavel", "solar", "eolica", "fluidos", "sustentabilidade"])
                tem_ab = any(k in norm for k in ["edital", "chamada", "abertura", "inscricoes", "selecao", "2026", "2027"])
                if 14 <= len(txt) <= 190 and href.startswith("http") and not any(ig in normalizar(f"{txt} {href}") for ig in IGNORAR_LINKS) and (eh_grad or eh_eng) and tem_ab and eh_valido_basico(txt, "", href):
                    eh_mob = any(m in norm for m in ["intercambio", "dupla diplomacao", "mobilidade", "portugal", "capes", "exterior"])
                    candidatos.append({"aba": "bolsas", "categoria": "Mobilidade & Subsistência Exterior" if eh_mob else "PIBIC / FAPERJ / CNPq", "titulo": txt, "empresa": f["nome"], "local": f["cidade"], "link": href})
                    achados += 1
                    if achados >= 3:
                        break
        except Exception as e:
            print(f"Aviso Bolsas ({f['nome']}): {e}")

    # 5. Radar RSS Recente (Santander, Bolsas Governo, Desafios de Energia Limpa)
    consultas_rss = [
        ('("Santander Universidades" OR "Santander Open Academy" OR "IAESTE" OR "CAPES") ("graduação" OR "intercâmbio" OR "mobilidade") ("inscrições abertas" OR "edital") when:14d', "bolsas", "Mobilidade & Subsistência Exterior", "Fomento Externo / Mobilidade", "Brasil / Portugal / Europa"),
        ('("PIBIC" OR "iniciação científica" OR "iniciação tecnológica") ("FAPERJ" OR "CNPq" OR "CEFET") ("inscrições abertas" OR "edital") when:14d', "bolsas", "PIBIC / FAPERJ / CNPq", "Fomento Graduação RJ", "Rio de Janeiro - RJ"),
        ('("Schneider Go Green" OR "NASA Space Apps" OR "Shell Eco-marathon" OR "Red Bull Basement" OR "EDP University Challenge" OR "EXPIN") ("inscrições abertas" OR "abertas") when:14d', "desafios", "Desafios & Hackathons", "Competição / Inovação Aberta", "Online / Global"),
        ('("hackathon" OR "desafio de inovação") ("energia limpa" OR "energia renovável" OR "energia solar" OR "energia eólica") ("inscrições abertas" OR "online" OR "Rio de Janeiro" OR "São Paulo") when:14d', "desafios", "Desafios & Hackathons", "Inovação em Energia", "Online / RJ / SP")
    ]
    for q, aba, cat, org, loc in consultas_rss:
        try:
            resp = requests.get(f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=pt-BR&gl=BR&ceid=BR:pt-419", timeout=12)
            if resp.status_code == 200:
                for item in ET.fromstring(resp.content).findall(".//item")[:4]:
                    t = item.findtext("title", "").split(" - ")[0]
                    l = item.findtext("link", "")
                    if eh_valido_basico(t, "", l) and (aba != "desafios" or regiao_permitida_desafio(t)):
                        candidatos.append({"aba": aba, "categoria": cat, "titulo": t, "empresa": org, "local": loc, "link": l})
        except Exception as e:
            print(f"Aviso RSS: {e}")

    # Deduplicação prévia antes de enviar para a IA
    vistos, titulos, chaves, filtrados = set(), [], set(), []
    for c in candidatos:
        if c["link"] not in vistos and not eh_titulo_semelhante(c["titulo"], titulos, chaves):
            vistos.add(c["link"])
            titulos.append(c["titulo"])
            filtrados.append(c)

    return filtrados


def enviar_telegram(novas):
    token, chat_id = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id or not novas:
        return
    for v in novas[:8]:
        t = v["titulo"].replace("*", "").replace("_", "").replace("[", "(").replace("]", ")")
        msg = f"🚨 *Aprovado pela IA ({v['categoria']})*\n\n📌 *{t}*\n🏢 {v['empresa']}\n📍 {v['local']}\n🎓 Requisito: {v['periodo']}\n⏳ Prazo: {v['prazo']}\n💰 Valor: {v['salario']}\n\n🔗 [Acessar Oficial]({v['link']})"
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": msg, "parse_mode": "Markdown"}, timeout=10)
        except Exception as e:
            print(f"Erro Telegram: {e}")


def gerar_html(itens):
    atualizacao = datetime.now().strftime("%d/%m/%Y às %H:%M")
    cores = {
        "Mobilidade & Subsistência Exterior": "p-tel",
        "PIBIC / FAPERJ / CNPq": "p-org",
        "Desafios & Hackathons": "p-pnk",
        "Órgãos Públicos & Estatais": "p-amb",
        "Energia Solar & Eólica": "p-grn",
        "Agentes (Nube/MUDES/CIEE)": "p-pur"
    }

    cards_op = [
        f'<article class="glass-card item-din" data-aba="{v["aba"]}" data-cat="{v["categoria"]}" data-city="{v["local"]}">'
        f'<div class="c-top"><span class="pill {cores.get(v["categoria"], "p-blu")}">{v["categoria"]}</span><span class="dt">{v["data"]}</span></div>'
        f'<h3>{v["titulo"]}</h3><p class="sub-c">{v["empresa"]}</p>'
        f'<div class="spec"><div><span>Local</span><b>{v["local"]}</b></div><div><span>Prazo</span><b class="prz">{v["prazo"]}</b></div><div><span>Requisito</span><b>{v["periodo"]}</b></div><div><span>Bolsa/Auxílio</span><b>{v["salario"]}</b></div></div>'
        f'<a href="{v["link"]}" target="_blank" rel="noopener" class="btn">Abrir Edital / Inscrição ↗</a></article>'
        for v in itens
    ]
    html_op = "\n".join(cards_op) if cards_op else '<div class="glass-card vazio">Nenhuma oportunidade aprovada pela auditoria IA nesta rodada (itens vencidos ou fora do 4º período foram descartados). Use os portais acima.</div>'

    cards_cur = [
        f'<article class="glass-card card-cur" data-area="{c["area"]}">'
        f'<div class="c-top"><span class="pill p-tel">{c["selo"]}</span><span class="dt">{c["area"]}</span></div>'
        f'<h3>{c["titulo"]}</h3><p class="sub-c">{c["inst"]}</p>'
        f'<div class="spec"><div><span>Credencial</span><b>{c["mod"]}</b></div><p class="desc">{c["desc"]}</p></div>'
        f'<a href="{c["link"]}" target="_blank" rel="noopener" class="btn btn-g">Acessar Plataforma Oficial ↗</a></article>'
        for c in CERTIFICACOES_LATTES
    ]
    html_cur = "\n".join(cards_cur)

    html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radar Engenharia Mecânica • Auditoria IA</title>
<style>
:root{{--bg:#070b14;--tx:rgba(255,255,255,.94);--tx2:rgba(255,255,255,.62);--gl:rgba(255,255,255,.06);--glh:rgba(255,255,255,.1);--bd:rgba(255,255,255,.15);--hi:rgba(255,255,255,.3);--sp:rgba(0,0,0,.3);--ac:#0a84ff;--o1:rgba(10,132,255,.35);--o2:rgba(94,92,230,.28);--o3:rgba(48,209,88,.2)}}
body.light{{--bg:#eef2f8;--tx:rgba(15,23,42,.92);--tx2:rgba(15,23,42,.64);--gl:rgba(255,255,255,.65);--glh:rgba(255,255,255,.85);--bd:rgba(255,255,255,.8);--hi:#fff;--sp:rgba(241,245,249,.75);--ac:#007aff;--o1:rgba(0,122,255,.22);--o2:rgba(88,86,214,.18);--o3:rgba(52,199,89,.18)}}
*{{box-sizing:border-box;-webkit-font-smoothing:antialiased}}
body{{font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display",Inter,sans-serif;background:var(--bg);color:var(--tx);margin:0;padding:24px 18px 60px;min-height:100vh;transition:.3s}}
.bg-orbs{{position:fixed;inset:0;z-index:-1;overflow:hidden;pointer-events:none}}
.orb{{position:absolute;border-radius:50%;filter:blur(90px);animation:flt 16s ease-in-out infinite alternate}}
.o1{{width:500px;height:500px;background:var(--o1);top:-100px;left:-80px}}.o2{{width:460px;height:460px;background:var(--o2);top:25%;right:-90px;animation-delay:-5s}}.o3{{width:440px;height:440px;background:var(--o3);bottom:-120px;left:30%;animation-delay:-10s}}
@keyframes flt{{to{{transform:translate(35px,25px) scale(1.08)}}}}
.wrap{{max-width:1160px;margin:0 auto}}
.hero,.seg,.glass-card,.dock a,.fpill,.tbtn{{background:var(--gl);backdrop-filter:blur(26px) saturate(180%);-webkit-backdrop-filter:blur(26px) saturate(180%);border:1px solid var(--bd);box-shadow:0 18px 38px -14px rgba(0,0,0,.45),inset 0 1px 0 var(--hi)}}
.hero{{border-radius:24px;padding:24px 28px;margin-bottom:20px;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}}
.badge-live{{display:inline-flex;align-items:center;gap:7px;font-size:.75rem;font-weight:600;text-transform:uppercase;color:var(--ac);background:rgba(10,132,255,.15);padding:4px 12px;border-radius:99px;margin-bottom:8px}}
.dot{{width:7px;height:7px;border-radius:50%;background:#30d158;box-shadow:0 0 8px #30d158}}
h1{{margin:0 0 5px;font-size:1.65rem;letter-spacing:-.02em}}.sub{{margin:0;color:var(--tx2);font-size:.9rem}}
.tbtn{{color:var(--tx);padding:9px 15px;border-radius:99px;font-weight:600;font-size:.83rem;cursor:pointer}}
.seg{{display:flex;flex-wrap:wrap;gap:6px;padding:6px;border-radius:18px;margin-bottom:22px}}
.tab{{flex:1 1 auto;background:transparent;border:1px solid transparent;color:var(--tx2);padding:10px 14px;border-radius:13px;font-weight:600;font-size:.86rem;cursor:pointer;transition:.2s}}
.tab.active,.tab:hover{{background:var(--glh);color:var(--tx);border-color:var(--hi)}}
.lbl{{font-size:.75rem;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--tx2);margin:14px 0 8px 4px}}
.dock,.frow{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}}
.dock a{{color:var(--tx);padding:7px 13px;border-radius:12px;text-decoration:none;font-size:.82rem;font-weight:500;transition:.2s}}
.dock a:hover,.glass-card:hover{{background:var(--glh);transform:translateY(-3px)}}
.fpill{{color:var(--tx2);padding:6px 14px;border-radius:99px;font-size:.82rem;font-weight:600;cursor:pointer}}
.fpill.active{{background:var(--ac);color:#fff;border-color:transparent}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}}
.glass-card{{border-radius:22px;padding:20px;display:flex;flex-direction:column;justify-content:space-between;transition:.25s}}
.c-top{{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px}}
.pill{{padding:4px 10px;border-radius:99px;font-size:.72rem;font-weight:700}}
.p-amb{{background:rgba(255,214,10,.18);color:#ffd60a}}.p-grn{{background:rgba(48,209,88,.18);color:#32d74b}}.p-pur{{background:rgba(191,90,242,.2);color:#bf5af2}}.p-org{{background:rgba(255,159,10,.2);color:#ff9f0a}}.p-pnk{{background:rgba(255,55,95,.2);color:#ff375f}}.p-blu{{background:rgba(10,132,255,.2);color:#64d2ff}}.p-tel{{background:rgba(100,210,255,.2);color:#5ac8fa}}
body.light .p-amb{{color:#9a6700}}body.light .p-grn{{color:#1a7f37}}body.light .p-pur{{color:#8250df}}body.light .p-org{{color:#bc4c00}}body.light .p-pnk{{color:#cf222e}}body.light .p-blu{{color:#0969da}}body.light .p-tel{{color:#0550ae}}
.dt{{font-size:.74rem;color:var(--tx2)}}h3{{margin:0 0 5px;font-size:1.02rem;line-height:1.35}}.sub-c{{margin:0 0 12px;font-size:.84rem;color:var(--tx2)}}
.spec{{background:var(--sp);border-radius:14px;padding:11px 13px;margin-bottom:14px;display:flex;flex-direction:column;gap:6px;font-size:.81rem}}
.spec div{{display:flex;justify-content:space-between;gap:8px}}.spec span{{color:var(--tx2)}}.spec b{{text-align:right;font-weight:500}}.prz{{color:#64d2ff!important;font-weight:600!important}}.desc{{margin:2px 0 0;color:var(--tx2);line-height:1.4}}
.btn{{display:block;text-align:center;background:var(--ac);color:#fff;text-decoration:none;padding:10px;border-radius:12px;font-weight:600;font-size:.85rem}}.btn-g{{background:#28a745}}
.hidden{{display:none!important}}.vazio{{grid-column:1/-1;text-align:center;color:var(--tx2)}}
</style></head>
<body>
<div class="bg-orbs"><div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div></div>
<div class="wrap">
<header class="hero"><div><div class="badge-live"><span class="dot"></span> Auditoria Universal IA • {atualizacao}</div><h1>Radar Engenharia Mecânica (4º Período)</h1><p class="sub">100% Auditado por IA • Estágios RJ/Baixada • Bolsas Graduação &amp; Mobilidade • Certificações Credly/Lattes</p></div><button class="tbtn" onclick="toggleTheme()" id="tbtn">☀️ Modo Claro</button></header>
<nav class="seg">
<button class="tab active" onclick="setAba('todas',this)">Aprovadas ({len(itens)})</button>
<button class="tab" onclick="setAba('estagios',this)">Estágios RJ &amp; Baixada</button>
<button class="tab" onclick="setAba('bolsas',this)">Bolsas Graduação &amp; Exterior</button>
<button class="tab" onclick="setAba('desafios',this)">Desafios &amp; Hackathons</button>
<button class="tab" onclick="setAba('cursos',this)">Certificações &amp; Credly (Lattes)</button>
</nav>
<div id="p-op">
<div class="lbl">Portais Oficiais — Mobilidade, Bolsas Graduação &amp; Estágios</div>
<div class="dock">
<a href="https://www.santanderopenacademy.com/pt_br/index.html" target="_blank">🌍 Santander Open Academy</a>
<a href="https://www.gov.br/capes/pt-br/acesso-a-informacao/acoes-e-programas/bolsas/bolsas-e-auxilios-internacionais" target="_blank">✈️ CAPES Internacional</a>
<a href="https://www.cefet-rj.br/index.php/editais-e-processos-seletivos" target="_blank">🎓 CEFET/UFCIRJ &amp; SRI</a>
<a href="https://www.faperj.br/?id=28.5.7" target="_blank">🔬 FAPERJ (IC / ITI)</a>
<a href="https://www.trf2.jus.br/trf2/institucional/estagio" target="_blank">⚖️ TRF2 Estágios</a>
<a href="https://www.nube.com.br/vagas-de-estagio/engenharia-mecanica" target="_blank">📋 Nube Mecânica</a>
<a href="https://www.mudes.org.br/" target="_blank">📋 MUDES RJ</a>
<a href="https://portal.ciee.org.br/processos-seletivos-especiais/" target="_blank">📋 CIEE Editais</a>
<a href="https://iaeste.org.br/" target="_blank">🇪🇺 IAESTE Brasil</a>
</div>
<div id="c-est"><div class="lbl">Filtrar Cidade (Estágios)</div><div class="frow" id="fcity">
<button class="fpill active" onclick="setCity('todas',this)">Todas</button>
<button class="fpill" onclick="setCity('Rio de Janeiro',this)">Rio de Janeiro</button>
<button class="fpill" onclick="setCity('Duque de Caxias',this)">Duque de Caxias</button>
<button class="fpill" onclick="setCity('Nova Iguaçu',this)">Nova Iguaçu</button>
<button class="fpill" onclick="setCity('Belford Roxo',this)">Belford Roxo</button>
</div></div>
<div id="c-bol" class="hidden"><div class="lbl">Filtrar Tipo de Bolsa</div><div class="frow" id="fbol">
<button class="fpill active" onclick="setBolsa('todas',this)">Todas as Bolsas</button>
<button class="fpill" onclick="setBolsa('Mobilidade & Subsistência Exterior',this)">Mobilidade &amp; Subsistência (Santander/Governo/Portugal)</button>
<button class="fpill" onclick="setBolsa('PIBIC / FAPERJ / CNPq',this)">Pesquisa Graduação (PIBIC / FAPERJ / CNPq)</button>
</div></div>
<div class="grid">{html_op}</div>
</div>
<div id="p-cur" class="hidden">
<div class="lbl">Credenciais Reconhecidas (Fabricantes, Universidades de Elite &amp; Credly Badges)</div>
<div class="frow" id="fcur">
<button class="fpill active" onclick="setArea('todas',this)">Todas ({len(CERTIFICACOES_LATTES)})</button>
<button class="fpill" onclick="setArea('Credly & Fabricantes',this)">ANSYS / MathWorks / Autodesk / SolidWorks</button>
<button class="fpill" onclick="setArea('Programação (Credly)',this)">Python (Credly &amp; Harvard CS50P)</button>
<button class="fpill" onclick="setArea('Instituições de Elite',this)">ITA &amp; Universidades Europeias</button>
</div>
<div class="grid">{html_cur}</div>
</div></div>
<script>
let aba='todas',city='todas',bolsa='todas';
function toggleTheme(){{document.body.classList.toggle('light');document.getElementById('tbtn').textContent=document.body.classList.contains('light')?'🌙 Modo Escuro':'☀️ Modo Claro'}}
function setAba(a,b){{aba=a;document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.getElementById('p-op').classList.toggle('hidden',a==='cursos');document.getElementById('p-cur').classList.toggle('hidden',a!=='cursos');document.getElementById('c-est').style.display=(a==='estagios'||a==='todas')?'block':'none';document.getElementById('c-bol').classList.toggle('hidden',a!=='bolsas');filtrar()}}
function setCity(c,b){{city=c;document.querySelectorAll('#fcity .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');filtrar()}}
function setBolsa(bl,b){{bolsa=bl;document.querySelectorAll('#fbol .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');filtrar()}}
function filtrar(){{document.querySelectorAll('.item-din').forEach(x=>{{const okAba=(aba==='todas'||x.dataset.aba===aba);const okCity=(city==='todas'||(aba!=='estagios'&&aba!=='todas')||x.dataset.aba!=='estagios'||x.dataset.city.includes(city));const okBol=(aba!=='bolsas'||bolsa==='todas'||x.dataset.cat===bolsa);x.style.display=(okAba&&okCity&&okBol)?'flex':'none'}})}}
function setArea(ar,b){{document.querySelectorAll('#fcur .fpill').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.querySelectorAll('.card-cur').forEach(x=>{{x.style.display=(ar==='todas'||x.dataset.area===ar)?'flex':'none'}})}}
</script></body></html>"""

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)


def main():
    antigas = []
    if os.path.exists(ARQUIVO_DADOS):
        try:
            with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
                antigas = json.load(f)
        except Exception:
            antigas = []

    links_antigos = {v["link"] for v in antigas}
    candidatos = coletar_candidatos()
    print(f"Candidatos coletados antes da IA: {len(candidatos)}")

    aprovados = auditar_lote_com_ia(candidatos)
    ineditas = [v for v in aprovados if v["link"] not in links_antigos]

    with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
        json.dump(aprovados, f, ensure_ascii=False, indent=2)

    gerar_html(aprovados)
    enviar_telegram(ineditas)
    print(f"Concluído! {len(aprovados)} oportunidades aprovadas pela IA ({len(ineditas)} novas).")


if __name__ == "__main__":
    main()
