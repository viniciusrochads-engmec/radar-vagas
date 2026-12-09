import asyncio
import base64
import email
from email.header import decode_header
import html
import imaplib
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
ARQUIVO_FUTURAS = "futuras.json"
ARQUIVO_PENDENTES = "pendentes_ia.json"
ARQUIVO_HISTORICO = "historico_editais.json"
ARQUIVO_FEEDBACK = "feedback.json"
ARQUIVO_PERFIL = "perfil.json"
REPO_GITHUB = "viniciusrochads-engmec/radar-vagas"
SITE_URL = "https://viniciusrochads-engmec.github.io/radar-vagas/"
HOJE_STR = datetime.now().strftime("%d/%m/%Y")

PERFIL_PADRAO = {
    "nome": "Vinicius Rocha da Silva",
    "instituicao": "UFCIRJ / CEFET-RJ (Campus Nova Iguaçu -> previsão Maracanã)",
    "cidade_base": "Duque de Caxias - RJ",
    "periodo_atual": "2º período oficial (concluindo em 23/12/2026 e entrando no 3º período em janeiro/2027)",
    "cr_geral": "5.25",
    "disponibilidade": "Turno da manhã livre (aulas seg-sex das 12h50 às 19h55; férias livres entre dez e fev)",
    "competencias": [
        "Extensão em Laboratório Didático de Energia Eólica (aerodinâmica, perfis NACA, manufatura aditiva/impressão 3D)",
        "CAD 3D / Desenho Mecânico / Expressão Gráfica",
        "Programação (Python, lógica, Cálculo Numérico)",
        "Metrologia e Ciência dos Materiais",
        "Formação técnica prévia em Segurança do Trabalho"
    ],
    "objetivos": [
        "Estágio em Engenharia Mecânica, Energias Renováveis (Solar/Eólica), O&M, Termofluidos ou Manutenção",
        "Iniciação Científica (PIBIC / FAPERJ / CNPq) e publicações (JIPP, CREEM, COBEM)",
        "Dupla Diplomação em Portugal / Mobilidade Internacional"
    ]
}

MESES_PT = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
    5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
    9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
}

HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
}

LOCAIS_BAIXADA = [
    "duque de caxias", "xerem", "campos eliseos", "nova iguacu", "belford roxo",
    "sao joao de meriti", "nilopolis", "mesquita", "queimados", "mage",
    "japeri", "paracambi", "seropedica", "itaguai", "baixada fluminense"
]
LOCAIS_ZONA_NORTE = [
    "maracana", "tijuca", "vila isabel", "grajau", "andarai", "sao cristovao",
    "benfica", "bonsucesso", "ilha do fundao", "fundao", "cidade universitaria",
    "cenpes", "cepel", "del castilho", "maria da graca", "inhauma",
    "engenho novo", "meier", "cachambi", "penha", "olaria", "ramos", "zona norte"
]
LOCAIS_CENTRO = [
    "centro", "porto maravilha", "porto maravalley", "cidade nova", "santo cristo",
    "gamboa", "saude", "castelo", "cinelandia", "lapa", "gloria", "flamengo",
    "catete", "largo do machado"
]
LOCAIS_ZONA_SUL = [
    "botafogo", "humaita", "jardim botanico", "laranjeiras", "cosme velho",
    "gavea", "leblon", "ipanema", "copacabana", "urca", "sao conrado", "zona sul"
]
TODOS_LOCAIS_ESTAGIO = (
    ["rio de janeiro", "rj", "remoto", "home office", "hibrido"]
    + LOCAIS_BAIXADA + LOCAIS_ZONA_NORTE + LOCAIS_CENTRO + LOCAIS_ZONA_SUL
)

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

REGEX_OUTROS_ESTADOS = re.compile(
    r"\b(rondonia|vilhena|amazonia|ufpa|ufsm|puc-campinas|lajeado|uberlandia|"
    r"campina grande|rio verde|belo horizonte|salvador|curitiba|porto alegre|"
    r"florianopolis|recife|fortaleza|goiania|manaus|vitoria|maringa|londrina|"
    r"joinville|blumenau|sorocaba|uva integra|santa catarina|minas gerais|parana|"
    r"rio grande do sul|bahia|pernambuco|ceara)\b"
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
    "cad", "solidworks", "autocad", "qualidade", "processos", "naval", "offshore",
    "oleo e gas", "petroleo", "refino", "nuclear", "siderurgia"
]

EMPRESAS_ENERGIA_CHAVE = [
    "rio energy", "rioenergy", "engie", "tag", "edp", "enel", "edf",
    "casa dos ventos", "casadosventos", "elecnor", "mdc energia", "axia",
    "statkraft", "auren", "voltalia", "neoenergia", "serena", "omega",
    "atlas renewable", "elera", "comerc", "matrix energia", "origo",
    "2w ecobank", "alupar", "qair", "solatio", "echoenergia", "eneva",
    "taesa", "weg", "aeris", "equinor", "totalenergies", "prio", "braskem",
    "vibra", "raizen", "ternium", "white martins", "linde", "eletrobras", "light",
    "naturgy", "subsea7", "technipfmc", "modec", "sbm", "vestas", "siemens energy",
    "ge vernova", "nordex", "lightsource", "slb", "baker hughes", "vallourec",
    "transpetro", "reduc", "nuclep", "inb"
]

IGNORAR_LINKS = [
    "facebook", "instagram", "youtube", "bluesky", "twitter", "x.com",
    "linkedin.com/company", "investidor", "logo", "ouvidoria", "fale conosco",
    "politica de privacidade", "acessibilidade", "mapa do site", "login",
    "entrar", "esqueci minha senha", "universo-ciee", "premio-ciee",
    "unsubscribe", "descadastrar", "optout", "preferences", "help.linkedin.com"
]

FONTES_ORGAOS_PUBLICOS = [
    {"nome": "INMETRO (Campus Xerém)", "url": "https://www.gov.br/inmetro/pt-br/acesso-a-informacao/servidores/estagio", "cidade": "Duque de Caxias - RJ (Xerém)"},
    {"nome": "INT (Inst. Nacional de Tecnologia - MCTI)", "url": "https://www.gov.br/int/pt-br/assuntos/estagio", "cidade": "Centro - RJ"},
    {"nome": "IEN / CNEN (Engenharia Nuclear - Fundão)", "url": "https://www.gov.br/ien/pt-br", "cidade": "Ilha do Fundão - RJ"},
    {"nome": "ANP (Petróleo, Gás e Biocombustíveis)", "url": "https://www.gov.br/anp/pt-br/acesso-a-informacao/servidores/estagio", "cidade": "Centro - RJ"},
    {"nome": "Finep (Inovação e Pesquisa - MCTI)", "url": "http://www.finep.gov.br/a-finep-externo/estagio", "cidade": "Centro / Flamengo - RJ"},
    {"nome": "BNDES (Programa de Estágio)", "url": "https://www.bndes.gov.br/wps/portal/site/home/quem-somos/trabalhe-conosco/estagio", "cidade": "Centro - RJ"},
    {"nome": "Eletronuclear (Setor Elétrico)", "url": "https://www.eletronuclear.gov.br/Quem-Somos/Paginas/Estagio.aspx", "cidade": "Centro - RJ"},
    {"nome": "CEPEL (Pesquisa de Energia Elétrica)", "url": "https://www.cepel.br/trabalhe-conosco/", "cidade": "Ilha do Fundão - RJ"},
    {"nome": "EPE (Empresa de Pesquisa Energética)", "url": "https://www.epe.gov.br/pt/a-epe/trabalhe-na-epe", "cidade": "Centro - RJ"},
    {"nome": "NUCLEP (Equipamentos Pesados - Itaguaí)", "url": "https://www.nuclep.gov.br/", "cidade": "Itaguaí - RJ (Baixada)"},
    {"nome": "INB (Indústrias Nucleares do Brasil)", "url": "https://www.inb.gov.br/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "Arsenal de Marinha / IPqM (Marinha)", "url": "https://www.marinha.mil.br/amrj/", "cidade": "Centro / Ilha do Governador - RJ"},
    {"nome": "CEDAE (Sistemas Fluidomecânicos)", "url": "https://cedae.com.br/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "TRF2 (Tribunal Regional Federal 2ª Região)", "url": "https://www.trf2.jus.br/trf2/institucional/estagio", "cidade": "Centro - RJ"},
    {"nome": "TJRJ (Tribunal de Justiça RJ)", "url": "https://www.tjrj.jus.br/web/guest/institucional/estagio", "cidade": "Centro - RJ"},
    {"nome": "TRT-1 (Tribunal Regional do Trabalho RJ)", "url": "https://www.trt1.jus.br/web/guest/estagio", "cidade": "Centro - RJ"},
    {"nome": "Governo do Estado RJ (Trabalho e Estágio)", "url": "https://www.rj.gov.br/cidadao/servicos/trabalho-e-estagio/categoria/20", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "CGE-RJ (Controladoria Geral do Estado)", "url": "https://cge.rj.gov.br/programa-de-estagio/", "cidade": "Centro - RJ"},
    {"nome": "Prefeitura do Rio (IplanRio)", "url": "https://iplanrio.prefeitura.rio/", "cidade": "Cidade Nova / Centro - RJ"},
    {"nome": "Prefeitura de Duque de Caxias", "url": "https://portal.duquedecaxias.rj.gov.br/", "cidade": "Duque de Caxias - RJ"},
    {"nome": "Prefeitura de Nova Iguaçu", "url": "https://www.novaiguacu.rj.gov.br/", "cidade": "Nova Iguaçu - RJ"},
    {"nome": "IEL-RJ / FIRJAN (Estágios Industriais)", "url": "https://www.firjan.com.br/iel/", "cidade": "Maracanã / Baixada / RJ"},
    {"nome": "CIEE (Processos Seletivos Públicos)", "url": "https://portal.ciee.org.br/processos-seletivos-especiais/", "cidade": "Rio de Janeiro - RJ"},
    {"nome": "MUDES (Estágios RJ)", "url": "https://www.mudes.org.br/", "cidade": "Rio de Janeiro / Baixada"}
]

FONTES_BOLSAS = [
    {"nome": "CEFET/RJ (UFCIRJ) — Editais & Transferência/SRI", "url": "https://www.cefet-rj.br/index.php/editais-e-processos-seletivos", "cidade": "CEFET/RJ / Maracanã / Portugal"},
    {"nome": "DIPPG CEFET/RJ — PIBIC & Pesquisa", "url": "https://dippg.cefet-rj.br/", "cidade": "CEFET/RJ (UFCIRJ)"},
    {"nome": "Fundação COPPETEC (UFRJ) — Bolsas & Projetos P&D", "url": "https://www.coppetec.coppe.ufrj.br/", "cidade": "Ilha do Fundão - RJ"},
    {"nome": "FAPERJ — Editais IC & Inovação (ITI)", "url": "https://www.faperj.br/?id=28.5.7", "cidade": "Estado do Rio de Janeiro"},
    {"nome": "CNPq — Bolsas & Chamadas Públicas", "url": "https://www.gov.br/cnpq/pt-br/acesso-a-informacao/acoes-e-programas/programas/programas-ict", "cidade": "Governo Federal / RJ"},
    {"nome": "CAPES — Programas Internacionais (BRAFITEC / Mobilidade)", "url": "https://www.gov.br/capes/pt-br/acesso-a-informacao/acoes-e-programas/bolsas/bolsas-e-auxilios-internacionais", "cidade": "Brasil / França / Europa"}
]

FONTES_PREMIOS = [
    {"nome": "CREA-RJ — Prêmio de Trabalhos Científicos e Tecnológicos", "url": "https://www.crea-rj.org.br/premiocrea/", "cidade": "Centro - RJ", "hub_direto": True},
    {"nome": "CNPq / FRM / Shell — Prêmio Jovem Cientista", "url": "https://jovemcientista.cnpq.br/projeto/premio-jovem-cientista", "cidade": "Nacional / Online", "hub_direto": True},
    {"nome": "CNPq — Portal de Prêmios Científicos", "url": "https://www.gov.br/cnpq/pt-br/assuntos/noticias/premios", "cidade": "Nacional / Online", "hub_direto": False},
    {"nome": "DIPPG CEFET/RJ — JIPP / JIC / SEPEX", "url": "https://dippg.cefet-rj.br/jipp/", "cidade": "CEFET/RJ (UFCIRJ)", "hub_direto": True},
    {"nome": "ABCM — Congressos & Prêmios (CREEM / COBEM / CONEM)", "url": "https://abcm.org.br/news", "cidade": "Nacional / Engenharia Mecânica", "hub_direto": False},
    {"nome": "Finep — Chamadas & Inovação (MCTI)", "url": "http://www.finep.gov.br/chamadas-publicas", "cidade": "Nacional / RJ", "hub_direto": False}
]

FONTES_IMERSOES_UNIV = [
    {"nome": "Parque Tecnológico da UFRJ — Editais & Escola de Inovação", "url": "https://www.parque.ufrj.br/editais/", "cidade": "Ilha do Fundão - RJ"},
    {"nome": "Parque Tecnológico da UFRJ — Imersões & Programas", "url": "https://www.parque.ufrj.br/noticias/", "cidade": "Ilha do Fundão - RJ"},
    {"nome": "COPPE / UFRJ — Escolas, Inovação & Editais", "url": "https://coppe.ufrj.br/", "cidade": "Ilha do Fundão - RJ"},
    {"nome": "Instituto Gênesis PUC-Rio — Inovação & Desafios", "url": "https://www.genesis.puc-rio.br/", "cidade": "Gávea (Zona Sul) - RJ"},
    {"nome": "IME — Inst. Militar de Engenharia (Eventos & Prêmios)", "url": "https://www.ime.eb.mil.br/", "cidade": "Urca (Zona Sul) - RJ"},
    {"nome": "LNCC (MCTI) — Escolas de Verão & Modelagem Computacional", "url": "https://www.gov.br/lncc/pt-br", "cidade": "Petrópolis - RJ / Online"},
    {"nome": "Inova Unicamp — Desafio Unicamp & Prêmios de Inovação", "url": "https://www.inova.unicamp.br/", "cidade": "Nacional / Unicamp"},
    {"nome": "Poli-USP — Inovação, Desafios & Escolas de Engenharia", "url": "https://www.poli.usp.br/", "cidade": "Nacional / USP"},
    {"nome": "ITA — Competições, Escolas & Chamadas de Engenharia", "url": "https://www.ita.br/", "cidade": "Nacional / ITA"}
]

LABORATORIOS_IC = [
    {
        "campus": "CEFET/RJ — Nova Iguaçu",
        "selo": "CASA / ATUAL",
        "titulo": "Laboratório Didático de Energia Eólica & Termofluidos (UnED NI)",
        "inst": "Coordenação Eng. Mecânica • Prof. Vinícius Sá Brito & Docentes de Termociências",
        "foco": "Aerodinâmica de microturbinas (HAWT/VAWT), perfis NACA, manufatura aditiva (DfAM) e ensaios experimentais — base direta para artigos na JIPP e CREEM.",
        "link": "https://dippg.cefet-rj.br/"
    },
    {
        "campus": "CEFET/RJ — Maracanã",
        "selo": "ALVO TRANSFERÊNCIA",
        "titulo": "DEMEC / PPGEM Maracanã — Laboratórios de Termociências, Fluidos & Energia",
        "inst": "Dept. de Engenharia Mecânica & Pós-Graduação (Maracanã - RJ)",
        "foco": "Transferência de calor, escoamentos multifásicos, simulação numérica (CFD), eficiência energética e projetos P&D financiados por concessionárias (ANEEL/ANP).",
        "link": "https://www.cefet-rj.br/index.php/graduacao/engenharia-mecanica-maracana"
    },
    {
        "campus": "Ilha do Fundão — UFRJ",
        "selo": "ELITE TERMOFLUIDOS",
        "titulo": "LTTC / PEM — COPPE UFRJ (Transmissão de Calor, CFD & Energias Renováveis)",
        "inst": "Programa de Engenharia Mecânica • COPPE / Poli-UFRJ",
        "foco": "Simulação computacional (OpenFOAM/ANSYS), energia solar térmica/fotovoltaica, hidrogênio e eólica offshore. Aceita alunos externos via PIBIC/FAPERJ ou IC voluntária.",
        "link": "https://www.mecanica.coppe.ufrj.br/"
    },
    {
        "campus": "Duque de Caxias — Xerém",
        "selo": "DO LADO DE CASA",
        "titulo": "INMETRO — Divisão de Dinâmica dos Fluidos (DINFL) & Metrologia Térmica",
        "inst": "Campus Xerém (Duque de Caxias - RJ) • CNPq / Pronametro",
        "foco": "Medição de vazão, túneis de vento, calibração térmica e eficiência energética de equipamentos. Excelente para conciliar com graduação sem deslocamento longo.",
        "link": "https://www.gov.br/inmetro/pt-br/assuntos/metrologia-cientifica"
    },
    {
        "campus": "Ilha do Fundão — Eletrobras",
        "selo": "ENERGIA SOLAR/EÓLICA",
        "titulo": "CEPEL — Laboratórios de Energia Solar, Eólica & Eficiência Energética",
        "inst": "Centro de Pesquisas de Energia Elétrica (Fundão - RJ)",
        "foco": "Modelagem de recursos eólicos e solares, ensaios de aerogeradores, sistemas térmicos e transição energética na América Latina.",
        "link": "https://www.cepel.br/areas-de-atuacao/"
    },
    {
        "campus": "Diretório Nacional",
        "selo": "BUSCA CNPq",
        "titulo": "Diretório dos Grupos de Pesquisa no Brasil (Lattes / CNPq)",
        "inst": "Plataforma Oficial CNPq — Filtro por Instituição e Linha de Pesquisa",
        "foco": "Permite localizar todos os grupos certificados em 'Termofluidos', 'CFD' ou 'Energia Eólica' no CEFET/RJ e UFRJ com o e-mail dos líderes de grupo.",
        "link": "http://lattes.cnpq.br/web/dgp"
    }
]

CERTIFICACOES_LATTES = [
    {"area": "Credly & Fabricantes", "selo": "ANSYS BADGE", "titulo": "ANSYS Innovation Courses — CFD (Fluent), Heat Transfer & FEA", "inst": "ANSYS Inc. (Oficial)", "mod": "EAD • Gratuito com Badge Verificado", "desc": "Física computacional de fluidos, transferência de calor e elementos finitos — base direta para pesquisa e Europa.", "link": "https://courses.ansys.com/"},
    {"area": "Credly & Fabricantes", "selo": "CREDLY BADGE", "titulo": "Autodesk Learn & Certification — Inventor / Fusion 360 (CAD/CAE)", "inst": "Autodesk (Oficial)", "mod": "EAD • Gratuito (Trilhas + Badge Credly)", "desc": "Modelagem paramétrica 3D, montagens mecânicas, simulação estrutural e credenciais oficiais Autodesk.", "link": "https://www.autodesk.com/learn"},
    {"area": "Credly & Fabricantes", "selo": "MATHWORKS", "titulo": "MATLAB & Simulink Onramp + Métodos Numéricos", "inst": "MathWorks (Oficial)", "mod": "EAD • Gratuito com Certificado Verificável", "desc": "Aplicação direta em Cálculo Numérico, matrizes, EDOs e modelagem de sistemas térmicos/dinâmicos.", "link": "https://matlabacademy.mathworks.com/"},
    {"area": "Credly & Fabricantes", "selo": "CAE / CFD", "titulo": "Altair University & OpenFOAM — Simulação Estrutural e Fluidos", "inst": "Altair Engineering / OpenFOAM Foundation", "mod": "EAD • Licença Estudante Gratuita + Cursos", "desc": "Otimização topológica, elementos finitos e CFD open-source para pesquisa científica sem custo de licença.", "link": "https://learn.altair.com/"},
    {"area": "Credly & Fabricantes", "selo": "CSWA PREP", "titulo": "MySolidWorks — Trilha Oficial de CAD 3D & Preparação CSWA", "inst": "Dassault Systèmes / SolidWorks", "mod": "EAD • Conta Estudante", "desc": "Projeto de peças, chapas, montagens e certificação industrial globalmente reconhecida (CSWA).", "link": "https://my.solidworks.com/training"},
    {"area": "Programação & IA", "selo": "CREDLY BADGE", "titulo": "Python Essentials 1 & 2 (Python Institute / Cisco NetAcad)", "inst": "Cisco Networking Academy + OpenEDG", "mod": "EAD • 100% Gratuito com Badge Credly", "desc": "Fundamentos sólidos de Python com insígnia digital verificável no Credly e LinkedIn.", "link": "https://www.netacad.com/courses/python-essentials-1"},
    {"area": "Programação & IA", "selo": "HARVARD CS50", "titulo": "CS50's Introduction to Programming with Python (CS50P)", "inst": "Harvard University (EUA)", "mod": "EAD • Gratuito com Certificado Oficial CS50", "desc": "Automação, tratamento de dados, regex e testes unitários em Python com peso internacional no Lattes.", "link": "https://cs50.harvard.edu/python/"},
    {"area": "Programação & IA", "selo": "IBM / MSFT / NVIDIA", "titulo": "IBM SkillsBuild, Microsoft Learn & NVIDIA DLI (IA e Dados)", "inst": "IBM • Microsoft • NVIDIA Deep Learning Inst.", "mod": "EAD • Gratuito com Badges e Certificados", "desc": "Trilhas gratuitas de ciência de dados, nuvem e computação acelerada aplicadas à engenharia.", "link": "https://skillsbuild.org/students"},
    {"area": "Instituições de Elite", "selo": "ITA COURSERA", "titulo": "Cursos de Engenharia, Controle e Programação do ITA", "inst": "ITA — Inst. Tecnológico de Aeronáutica", "mod": "EAD • Gratuito via Auxílio Financeiro", "desc": "Cursos oficiais de professores do ITA com certificado nominal verificável para o Lattes.", "link": "https://www.coursera.org/ita"},
    {"area": "Instituições de Elite", "selo": "EUROPA", "titulo": "Solar Energy & Wind Energy Engineering (TU Delft / Polimi)", "inst": "TU Delft (Holanda) • Politecnico di Milano", "mod": "EAD • edX / Polimi Open Knowledge", "desc": "Dimensionamento fotovoltaico, aerodinâmica de turbinas eólicas e transição energética europeia.", "link": "https://www.edx.org/school/delftx"}
]


def normalizar(texto):
    if not texto:
        return ""
    mapa = str.maketrans("áàãâéêíóôõúüçÁÀÃÂÉÊÍÓÔÕÚÜÇ", "aaaaeeiooouucAAAAEEIOOOUUC")
    return texto.translate(mapa).lower()


def classificar_regiao_e_tempo(texto_local):
    norm = normalizar(texto_local)
    if "remoto" in norm or "home office" in norm:
        return "Remoto", "Remoto (0 min deslocamento)"
    if any(b in norm for b in LOCAIS_BAIXADA):
        cidade = formatar_cidade(texto_local)
        return "Baixada Fluminense", f"{cidade} (~15–40 min)"
    if any(z in norm for z in LOCAIS_ZONA_NORTE):
        return "Zona Norte / Maracanã", f"{texto_local} (~35–50 min / Eixo Maracanã)"
    if any(c in norm for c in LOCAIS_CENTRO):
        return "Centro & Porto", f"{texto_local} (~45–60 min)"
    if any(s in norm for s in LOCAIS_ZONA_SUL):
        return "Zona Sul", f"{texto_local} (~60–75 min via Metrô)"
    if "rio de janeiro" in norm or norm.strip() == "rj":
        return "Rio de Janeiro (Geral)", "Rio de Janeiro - RJ (~45–65 min)"
    return "Nacional / Online", texto_local


def formatar_cidade(texto_local):
    norm = normalizar(texto_local)
    if "remoto" in norm or "home office" in norm:
        return "Remoto"
    if "xerem" in norm:
        return "Duque de Caxias - RJ (Xerém)"
    if "duque de caxias" in norm or "campos eliseos" in norm:
        return "Duque de Caxias - RJ"
    if "nova iguacu" in norm:
        return "Nova Iguaçu - RJ"
    if "belford roxo" in norm:
        return "Belford Roxo - RJ"
    if "sao joao de meriti" in norm:
        return "São João de Meriti - RJ"
    if "nilopolis" in norm:
        return "Nilópolis - RJ"
    if "mesquita" in norm:
        return "Mesquita - RJ"
    if "queimados" in norm:
        return "Queimados - RJ"
    if "itaguai" in norm:
        return "Itaguaí - RJ"
    if "mage" in norm:
        return "Magé - RJ"
    if "fundao" in norm or "cidade universitaria" in norm:
        return "Ilha do Fundão - RJ"
    if "maracana" in norm:
        return "Maracanã - RJ"
    if "tijuca" in norm:
        return "Tijuca - RJ"
    if "botafogo" in norm:
        return "Botafogo - RJ"
    if "gavea" in norm:
        return "Gávea - RJ"
    if "rio de janeiro" in norm:
        return "Rio de Janeiro - RJ"
    return texto_local


def calcular_dias_restantes(prazo_str):
    if not prazo_str:
        return None
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", prazo_str)
    if not m:
        return None
    try:
        dt = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        return (dt - datetime.now().date()).days
    except ValueError:
        return None


def prazo_expirou(prazo_str):
    dias = calcular_dias_restantes(prazo_str)
    return dias is not None and dias < 0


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


def carregar_json(caminho, padrao):
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Aviso ao ler {caminho}: {e}")
    return padrao


def carregar_perfil():
    perfil = carregar_json(ARQUIVO_PERFIL, None)
    if not perfil:
        perfil = PERFIL_PADRAO
        with open(ARQUIVO_PERFIL, "w", encoding="utf-8") as f:
            json.dump(perfil, f, ensure_ascii=False, indent=2)
    return perfil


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
    if checar_local and REGEX_OUTROS_ESTADOS.search(f"{norm_t} {norm_l}"):
        return False
    return True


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
        r"(prazo|inscri[cç][õo]|cronograma|encerrad|submiss[ãa]o|per[ií]odo|semestre|requisit|bolsa|pr[êe]mio|imers[ãa]o|vagas|document|etapa|at[eé]\s+(?:o\s+dia\s+)?\d{1,2})",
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


def _decodificar_cabecalho(valor):
    if not valor:
        return ""
    partes = []
    for txt, enc in decode_header(valor):
        if isinstance(txt, bytes):
            partes.append(txt.decode(enc or "utf-8", errors="ignore"))
        else:
            partes.append(txt)
    return "".join(partes).strip()


def buscar_emails_imap():
    user = (os.environ.get("IMAP_USER") or "").strip()
    pwd = (os.environ.get("IMAP_PASS") or "").strip()
    host = (os.environ.get("IMAP_HOST") or "imap.gmail.com").strip()
    pasta = (os.environ.get("IMAP_FOLDER") or "RadarVagas").strip()

    if not (user and pwd):
        return [], {"fonte": "E-mail Alertas (IMAP)", "status": "Inativo", "qtd": 0, "detalhe": "Aguardando secrets IMAP_*"}

    achados = []
    try:
        mail = imaplib.IMAP4_SSL(host, 993)
        mail.login(user, pwd)
        status, _ = mail.select(f'"{pasta}"')
        if status != "OK":
            mail.select("INBOX")
        _, dados = mail.search(None, "UNSEEN")
        ids = dados[0].split()[-25:]

        for num in ids:
            _, msg_data = mail.fetch(num, "(RFC822)")
            if not msg_data or not msg_data[0]:
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            assunto = _decodificar_cabecalho(msg.get("Subject", ""))
            remetente = _decodificar_cabecalho(msg.get("From", ""))

            corpo_html, corpo_txt = "", ""
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    if "attachment" in str(part.get("Content-Disposition", "")):
                        continue
                    payload = part.get_payload(decode=True)
                    if not payload:
                        continue
                    charset = part.get_content_charset() or "utf-8"
                    dec = payload.decode(charset, errors="ignore")
                    if ctype == "text/html":
                        corpo_html += dec
                    elif ctype == "text/plain":
                        corpo_txt += dec
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    dec = payload.decode(msg.get_content_charset() or "utf-8", errors="ignore")
                    if msg.get_content_type() == "text/html":
                        corpo_html = dec
                    else:
                        corpo_txt = dec

            soup = BeautifulSoup(corpo_html, "html.parser") if corpo_html else None
            texto_limpo = soup.get_text(" ", strip=True) if soup else re.sub(r"\s+", " ", corpo_txt)

            links_validos = []
            if soup:
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    txt_a = a.get_text(" ", strip=True)
                    if href.startswith("http") and not any(ig in normalizar(f"{href} {txt_a}") for ig in IGNORAR_LINKS):
                        if any(dom in normalizar(href) for dom in ["linkedin.com/comm/jobs", "linkedin.com/jobs", "indeed.com", "glassdoor.com", "infojobs.com.br", "catho.com.br", "gupy.io", "ciee.org.br", "nube.com.br", "vagas.com.br", "solides"]):
                            links_validos.append((txt_a or assunto, href))

            if not links_validos:
                for u in re.findall(r"https?://[^\s\"'<>]+", corpo_txt or corpo_html):
                    if not any(ig in normalizar(u) for ig in IGNORAR_LINKS):
                        links_validos.append((assunto, u))
                        break

            origem = "Alerta E-mail"
            rem_norm = normalizar(remetente)
            for marca in ["LinkedIn", "Indeed", "Glassdoor", "InfoJobs", "Catho", "CIEE", "Nube", "Gupy"]:
                if marca.lower() in rem_norm:
                    origem = f"{marca} (E-mail)"
                    break

            for tit_link, href in links_validos[:3]:
                tit_final = tit_link if len(tit_link) >= 12 else assunto
                if eh_valido_basico(tit_final, href):
                    achados.append({
                        "aba": "estagios",
                        "categoria": "Agentes (Nube/MUDES/CIEE)",
                        "titulo": tit_final[:130],
                        "empresa": origem,
                        "local": "Rio de Janeiro / Baixada / Remoto",
                        "link": href.split("?trackingId=")[0],
                        "texto_bruto": f"[ALERTA RECEBIDO POR E-MAIL] Assunto: {assunto} | Remetente: {remetente} | Trecho: {texto_limpo[:2200]}"
                    })

        mail.logout()
        print(f"IMAP ({pasta}): {len(ids)} e-mails novos lidos -> {len(achados)} links de vagas extraídos.")
        return achados, {"fonte": "E-mail Alertas (IMAP)", "status": "OK", "qtd": len(achados), "detalhe": f"{len(ids)} e-mails lidos"}
    except Exception as e:
        print(f"ERRO IMAP: {e}")
        return [], {"fonte": "E-mail Alertas (IMAP)", "status": "Erro", "qtd": 0, "detalhe": f"{type(e).__name__}: {str(e)[:55]}"}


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
    return achados


def buscar_vetrio_telegram():
    api_id = os.environ.get("TG_API_ID")
    api_hash = os.environ.get("TG_API_HASH")
    session_str = os.environ.get("TG_SESSION")
    if not (api_id and api_hash and session_str):
        return [], {"fonte": "VETRio (Telegram)", "status": "Inativo", "qtd": 0, "detalhe": "Secrets TG_* ausentes"}
    try:
        itens = asyncio.run(_ler_vetrio_async(api_id, api_hash, session_str))
        com_img = sum(1 for a in itens if a.get("anexo_b64"))
        print(f"VETRio: {len(itens)} vagas capturadas ({com_img} com imagem).")
        return itens, {"fonte": "VETRio (Telegram)", "status": "OK", "qtd": len(itens), "detalhe": f"{com_img} com imagem"}
    except Exception as e:
        print(f"ERRO Telethon VETRio: {e}")
        return [], {"fonte": "VETRio (Telegram)", "status": "Erro", "qtd": 0, "detalhe": f"{type(e).__name__}: {str(e)[:60]}"}


def _extrair_vagas_next_data(obj, encontradas=None):
    """Percorre o JSON do __NEXT_DATA__ do portal.gupy.io e coleta os objetos de vaga."""
    if encontradas is None:
        encontradas = []
    if isinstance(obj, dict):
        if "name" in obj and ("jobUrl" in obj or ("id" in obj and "companyId" in obj)):
            encontradas.append(obj)
            return encontradas
        for valor in obj.values():
            _extrair_vagas_next_data(valor, encontradas)
    elif isinstance(obj, list):
        for item in obj:
            _extrair_vagas_next_data(item, encontradas)
    return encontradas


def buscar_gupy():
    """Substitui a API antiga (404) lendo o SSR oficial em portal.gupy.io/job-search."""
    consultas = [
        ("estagio engenharia mecanica", "state=Rio%20de%20Janeiro"),
        ("estagio energia", "state=Rio%20de%20Janeiro"),
        ("estagio manutencao", "state=Rio%20de%20Janeiro"),
        ("estagio projetos mecanicos", "state=Rio%20de%20Janeiro"),
        ("estagiario engenharia", "state=Rio%20de%20Janeiro"),
        ("estagio engenharia", "workplaceTypes[]=remote"),
    ]

    candidatos = []
    urls_vistas = set()
    erros = 0

    for termo, filtro in consultas:
        url = f"https://portal.gupy.io/job-search/term={urllib.parse.quote(termo)}&{filtro}"
        try:
            resp = baixar_url_seguro(url, timeout=15)
            if resp.status_code != 200:
                print(f"  [Gupy HTTP {resp.status_code}] busca '{termo}'")
                erros += 1
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            vagas_raw = []

            # 1) Caminho principal: JSON embutido pelo Next.js
            script_next = soup.find("script", id="__NEXT_DATA__")
            if script_next and script_next.string:
                try:
                    dados_next = json.loads(script_next.string)
                    vagas_raw = _extrair_vagas_next_data(dados_next)
                except Exception as e:
                    print(f"  [Gupy JSON aviso] '{termo}': {e}")

            # 2) Fallback: links diretos de vaga no HTML renderizado
            if not vagas_raw:
                for a in soup.find_all("a", href=True):
                    href = urllib.parse.urljoin("https://portal.gupy.io", a["href"].strip())
                    if "gupy.io/jobs/" in href:
                        txt_card = a.get_text(" | ", strip=True)
                        vagas_raw.append({
                            "name": txt_card[:120],
                            "description": txt_card,
                            "careerPageName": "Portal Gupy",
                            "city": "Rio de Janeiro" if "Rio" in filtro else "Remoto",
                            "state": "RJ" if "Rio" in filtro else "",
                            "isRemoteWork": "remote" in filtro,
                            "jobUrl": href,
                        })

            for v in vagas_raw:
                titulo = (v.get("name") or "").strip()
                link = (v.get("jobUrl") or "").strip()
                if not link and v.get("id"):
                    link = f"https://portal.gupy.io/job/{v['id']}"
                if link and not link.startswith("http"):
                    link = urllib.parse.urljoin("https://portal.gupy.io", link)
                if not titulo or not link or link in urls_vistas:
                    continue

                desc = v.get("description") or ""
                empresa = (v.get("careerPageName") or "Empresa Gupy").strip()
                remoto = bool(v.get("isRemoteWork")) or (v.get("workplaceType") == "remote")
                cid = f"{v.get('city', '')} {v.get('state', '')} {'remoto' if remoto else ''}".strip()

                norm_tit = normalizar(titulo)
                norm_cid = normalizar(cid)
                busca = normalizar(f"{titulo} {desc} {empresa}")

                eh_est = any(k in norm_tit for k in ["estag", "intern"]) or v.get("type") == "vacancy_type_internship"
                eh_local = any(c in norm_cid for c in TODOS_LOCAIS_ESTAGIO) and not REGEX_OUTROS_ESTADOS.search(norm_cid)
                eh_area = any(t in busca for t in TERMOS_AREA)

                if eh_est and eh_local and eh_area and eh_valido_basico(titulo, link):
                    eh_ren = any(
                        k in busca
                        for k in [
                            "solar", "eolica", "renovavel", "renovaveis",
                            "eficiencia energetica", "hidrogenio", "transicao energetica"
                        ] + EMPRESAS_ENERGIA_CHAVE
                    )
                    desc_limpa = BeautifulSoup(desc, "html.parser").get_text(" ", strip=True)
                    prazo_api = v.get("applicationDeadline") or ""
                    if prazo_api:
                        desc_limpa = f"Prazo limite oficial Gupy: {prazo_api} | {desc_limpa}"

                    urls_vistas.add(link)
                    candidatos.append({
                        "aba": "estagios",
                        "categoria": "Energia Solar & Eólica" if eh_ren else "Indústria & Engenharia",
                        "titulo": titulo,
                        "empresa": empresa,
                        "local": formatar_cidade(cid),
                        "link": link,
                        "texto_bruto": desc_limpa,
                    })

        except Exception as e:
            print(f"  [Gupy erro conexão] '{termo}': {type(e).__name__}")
            erros += 1

        time.sleep(0.8)

    status = "Erro" if erros == len(consultas) else ("Alerta" if erros > 0 else "OK")
    detalhe = f"{erros} falhas HTTP" if erros else "Operacional (SSR)"
    print(f"Gupy Portal: {len(candidatos)} vagas no RJ/Baixada/Remoto encontradas ({erros} erros).")
    return candidatos, {"fonte": "Gupy Portal", "status": status, "qtd": len(candidatos), "detalhe": detalhe}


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
        linhas.append("⏳ PAUSAR POR ENQUANTO — PERÍODO DISTANTE (classifique como status='futuro' se exigir 4º/5º+ período, mas NÃO bloqueie a empresa nem a área se surgir vaga compatível com 2º/3º período):")
        for i in futuro:
            mot = f" — Nota: {i.get('motivo')}" if i.get("motivo") else ""
            linhas.append(f"  ~ {i.get('titulo', '')} ({i.get('empresa', '')}){mot}")
    if ponderar:
        linhas.append("⚖️ PONDERAÇÃO CONTEXTUAL (NÃO bloqueie cegamente a empresa nem a função; avalie o contexto):")
        for i in ponderar:
            mot = f" — Ponderação: {i.get('motivo')}" if i.get("motivo") else ""
            linhas.append(f"  ? {i.get('titulo', '')} ({i.get('empresa', '')}){mot}")

    return "\n".join(linhas) + "\n"


def balancear_candidatos(candidatos):
    limites_cat = {
        "Imersões & Escolas Universitárias": 12,
        "Prêmios Científicos & Inovação": 10,
        "Desafios & Hackathons": 6
    }
    limites_aba = {"estagios": 24, "bolsas": 12, "desafios": 24}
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
        f"Prêmios/Imersões/Desafios: {cont_aba['desafios']}"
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


def _limpar_para_valvula(item):
    copia = dict(item)
    copia.pop("anexo_b64", None)
    copia.pop("anexo_mime", None)
    copia.pop("fallback", None)
    return copia


def auditar_lote_com_ia(candidatos, feedback, perfil):
    api_key = os.environ.get("GEMINI_API_KEY")
    aprovados = []
    futuras = []
    reprovados_links = set()
    nao_verificados = []

    if not candidatos:
        return [], [], reprovados_links, nao_verificados
    if not api_key:
        print("ERRO: GEMINI_API_KEY não encontrada nos Secrets.")
        return [], [], reprovados_links, [_limpar_para_valvula(c) for c in candidatos]

    links_rejeitados = {i.get("link", "") for i in feedback.get("disliked", [])}
    bloco_aprendizado = montar_bloco_aprendizado(feedback)
    comp_txt = "; ".join(perfil.get("competencias", []))
    obj_txt = "; ".join(perfil.get("objetivos", []))

    preparados = []
    for c in balancear_candidatos(candidatos):
        if not c.get("link") or c["link"] in links_rejeitados:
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
            f"Hoje é {HOJE_STR}. Você é o curador pessoal e auditor ULTRA-RIGOROSO de oportunidades de {perfil.get('nome', 'Vinicius Rocha da Silva')}.\n"
            f"PERFIL OFICIAL (perfil.json): Estudante de Engenharia Mecânica na {perfil.get('instituicao')}, residente em {perfil.get('cidade_base')}. "
            f"Período: {perfil.get('periodo_atual')}. CR atual: {perfil.get('cr_geral')}. "
            f"Disponibilidade: {perfil.get('disponibilidade')}. "
            f"Competências atuais: {comp_txt}. Objetivos: {obj_txt}.\n"
            f"ÁREA GEOGRÁFICA ACEITA PARA ESTÁGIOS: Toda a Baixada Fluminense (Duque de Caxias/Xerém, Nova Iguaçu, Belford Roxo, São João de Meriti, Nilópolis, Mesquita, Queimados, Magé, Itaguaí), Zona Norte / Eixo Maracanã / Ilha do Fundão, Centro / Porto Maravilha, Zona Sul (acesso metrô) ou Remoto.\n"
            f"{bloco_aprendizado}\n"
            f"CLASSIFICAÇÃO EM 3 STATUS (campo 'status'):\n"
            f"- 'aprovado': Oportunidade aberta hoje para o estudante (aceita 1º, 2º ou 3º período — inclusive FAPERJ IC/ITI, CNPq, COPPETEC, imersões e prêmios 2027), na área certa e no local certo.\n"
            f"- 'futuro': Oportunidade EXCELENTE na área de Engenharia Mecânica / Energias Renováveis / Termofluidos / P&D no RJ/Remoto, mas que exige a partir do 4º, 5º ou 6º período (ou turno da tarde). Em vez de jogar fora, marcamos como 'futuro' para mapear empresas-alvo para 2027.2/2028.1!\n"
            f"- 'reprovado': Encerrado antes de {HOJE_STR}, sem prazo confirmado, página genérica de índice/menu, notícia passada, pós-graduação exclusiva, fora do RJ (para estágios) ou outra área (Civil pura, Saúde, Direito, Marketing, Artesanato).\n\n"
            f"REGRAS EXTRAS:\n"
            f"1. IMAGENS E PDFs ANEXOS: Leia o conteúdo visual de imagens (VETRio) e PDFs anexos.\n"
            f"2. GRANDE CHANCE (destaque=true): Marque true apenas em 'aprovado' para oportunidades de altíssimo encaixe (Mecânica/Renováveis/Termofluidos, imersões de universidades de
