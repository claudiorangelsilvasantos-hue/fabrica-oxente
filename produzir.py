#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FABRICA OXENTE VISSE — produzir.py
===================================
Produz UM Reel por execução, no padrão da casa, e entrega no Telegram.

O que ele faz, em ordem:
  1. Lê os feeds RSS dos portais (G1, Hugo Gloss, Léo Dias, UOL, Choquei)
     e junta as notícias mais frescas.
  2. Pula tudo que já foi entregue (anti-duplicata por EVENTO, via posted.json).
     REGRA DURA (2026-12-10): foto SÓ da própria matéria — candidato
     sem foto real utilizável é pulado ("sem foto real — pulado, IA
     proibida"); gerar imagem por IA é proibido em qualquer caminho.
  3. Se tiver GEMINI_API_KEY, o Gemini escolhe o assunto mais quente e
     escreve título, narração e legenda. Se a cota diária do Gemini
     esgotar e tiver GROQ_API_KEY, quem escreve é o Groq (plano B
     automático, mesmo prompt e mesmo padrão). Se não tiver IA (ou ela
     falhar), usa o resumo do próprio RSS e monta a legenda no formato
     da casa.
  4. Baixa 2-3 fotos da matéria, gera a narração (edge-tts, voz masculina
     pt-BR-AntonioNeural) e monta o vídeo 1080x1920 com ffmpeg:
     zoom lento nas fotos, logo 200px no canto, título grande branco com
     contorno preto no meio inferior, final de 4s SIGA/COMENTE/COMPARTILHE.
     Tendo 2 fotos distintas, o vídeo ABRE com a capa "cartão expandido"
     (composta em PIL, ~2,5s sobre a narração da cena 1) e a imagem da
     capa vai junto na entrega, pra ele usar como capa ao postar.
     Se a página da matéria tiver VÍDEO próprio, as cenas usam cortes
     MUDOS dele (o áudio original nunca entra — a narração é sempre
     a TTS); sem vídeo, as cenas são as fotos, como sempre.
  5. Manda a CAPA (se houver), depois o VÍDEO SOZINHO e por fim a
     LEGENDA SOZINHA pro Telegram — cada um na sua mensagem.
  6. Só depois da entrega, grava o evento no posted.json.

  Antes de qualquer envio, o post PRONTO passa pela TRAVA FINAL
  DE QUALIDADE (trava_final_post): legenda sem crédito de foto no
  corpo e sem propaganda/CTA do veículo (a limpeza editorial —
  remover_creditos + remover_propaganda — roda em todos os
  caminhos de texto, e a trava confere o resultado), sem parágrafo
  repetido, pergunta final uma vez só, estrutura corpo → Fonte: →
  pergunta → exatamente 5 hashtags, corpo terminando em frase
  completa, nenhum caractere que vire □, vídeo 1080x1920 com a
  duração da narração + 4s, fotos só da própria matéria e capa
  presente quando há 2+ fotos distintas. Post barrado NÃO é
  entregue: o candidato é descartado e a produção segue pro
  próximo assunto (no BUSCAR, barrar tudo = código 6).

  No modo FONTE (env FONTE_URL com o link de um post do X — o bot
  despacha quando o dono cola o link na conversa), o post é
  resolvido por espelhos públicos do X (vxtwitter → fxtwitter →
  og:tags do fixupx — a forma programática dos sites baixadores
  de mídia do X): texto, nome da conta e as fotos/vídeo DO POST
  viram o candidato único, com a Fonte fixada no nome da conta
  (ex.: "Fonte: Central Reality"). Vale tudo igual: regra dura
  de foto real, portão de tamanho das fotos, clipe do post
  quando ele tem vídeo direto, anti-duplicata (o mesmo post
  mandado 2x = código 6) e a trava final — com UMA exceção
  aprovada pelo dono (2026-12-10): se as fotos do post forem
  pequenas demais pro portão (ou faltarem), a fábrica COMPLETA
  com fotos REAIS buscadas na web sobre a pessoa/assunto do
  post (busca de imagens publicadas, medidas uma a uma no
  mesmo portão — nunca imagem de IA, nunca banco genérico de
  outra pessoa). Sem nada que passe no portão, o post é pulado
  como sempre. Se o post não puder ser lido, o dono é avisado
  no Telegram pelo próprio produtor — ninguém fica esperando
  no vazio.

  FUNÇÃO BBB24H (Rangel, 2026-12-10 17:46 — "A FUNÇÃO DA CENTRAL
  DO BBB VAI COPIA TUDO DA PÁGINA E POSTA"): só pros posts da
  Central Reality (handle centralreality), no modo FONTE e no
  consumo da fila da vigia — o resto da fábrica NÃO muda. A mídia
  é integral (fotos e vídeo do próprio post, como hoje; foto de
  IA nunca; portão de tamanho continua valendo; sem foto
  aproveitável, a completação com fotos reais da web vale aqui
  também, porque o caminho é o mesmo do modo FONTE). O que muda
  é a LEGENDA, em 3 modos (env LEGENDA_CENTRAL, ver o Uso acima):
  "nova" (padrão sem vídeo) = compreender o POST e criar legenda
  nova no padrão da casa — é o comportamento atual; "video"
  (padrão com vídeo) = compreender o VÍDEO e criar a legenda
  sobre o que acontece nele — frames do vídeo + texto do post
  vão pra IA e, se a compreensão falhar, cai pra "nova" com log;
  "copiar" (só por escolha explícita dele) = a legenda é o texto
  ORIGINAL do post copiado e colado, sem reescrita de IA (só a
  limpeza editorial), + Fonte: + pergunta final + 5 hashtags. A
  trava final de qualidade vale pros 3 modos, inclusive o
  "copiar" (estrutura, 5 hashtags, sem propaganda, sem parágrafo
  duplicado).

  A VIGIA da Central Reality (vigia.py) enfileira os posts
  novos da página em fila_central.json; no loop normal, esta
  fila tem PRIORIDADE: a iteração produz o post mais antigo da
  fila pelo mesmo caminho do modo FONTE, com a entrega de
  urgência (mensagem de urgência → capa → vídeo → legenda), e
  o item só sai da fila depois da entrega confirmada.

NUNCA posta no Instagram — só entrega vídeo + legenda no Telegram.
NUNCA lê nem escreve nenhuma chave real: tudo vem de variável de ambiente.

Uso:
  python3 produzir.py              # produção normal (precisa das 3 envs p/ enviar)
  python3 produzir.py --dry-run    # teste sem rede e sem chaves (assunto de amostra)
  TEMA=<tema> python3 produzir.py  # modo BUSCAR: produz UM post do tema
                                   # (o candidato é forçado pelo tema nos
                                   # feeds da casa; sem casamento, não produz)
  FONTE_URL=<url> python3 produzir.py
                                   # modo FONTE: produz UM post DAQUELE
                                   # post do X (texto e fotos do post;
                                   # a Fonte é o nome da conta que postou)
  LEGENDA_CENTRAL=nova|video|copiar FONTE_URL=<url> python3 produzir.py
                                   # FUNÇÃO BBB24H (só posts da Central
                                   # Reality, no FONTE e na fila da
                                   # vigia): o jeito da legenda — nova
                                   # = legenda nova da IA sobre o post
                                   # (padrão sem vídeo), video = legenda
                                   # sobre o que acontece no vídeo do
                                   # post (padrão com vídeo), copiar =
                                   # o texto original do post, sem
                                   # reescrever. Sem a env, o padrão
                                   # automático (vídeo → video, resto
                                   # → nova); "copiar" só por escolha
                                   # explícita.

Códigos de saída:
  0 = Reel entregue no Telegram | 3 = nenhum assunto fresco novo
  4 = falhou TTS ou render | 5 = vídeo pronto mas o Telegram falhou
  6 = BUSCAR (env TEMA): nenhum item fresco sobre o tema — nada
      produzido, nada entregue, nada gravado no posted.json
  6 = FONTE (env FONTE_URL): o post do X não rendeu post válido
      (não pôde ser lido, sem foto real, duplicata ou barrado na
      trava) — nada produzido, nada entregue, nada gravado
"""
import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- constantes
RAIZ = Path(__file__).resolve().parent
WORK = RAIZ / "work"
POSTED = RAIZ / "posted.json"
LOGO = RAIZ / "assets" / "logo.png"
FINAL = RAIZ / "assets" / "encerramento.png"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FPS = 30
ZOOM_FIM = 0.07            # zoom lento 1,00 -> 1,07 (padrão da casa, render_reel.py)
VOZ = "pt-BR-AntonioNeural"  # voz masculina em português
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) OxenteVisseFabrica/1.0"}

# Portais da casa. O script DESCOBRE o feed lendo o HTML da capa de cada
# portal (tag <link rel="alternate" type="application/rss+xml">) e, se não
# achar, tenta os endereços conhecidos abaixo. Um feed fora do ar não
# derruba a execução: ele só é pulado.
PORTAIS = [
    {"nome": "G1", "fonte": "G1", "capa": "https://g1.globo.com/",
     "feeds": ["https://g1.globo.com/rss/g1/",
               "https://g1.globo.com/pop-arte/rss2.xml",
               "https://g1.globo.com/se/sergipe/rss2.xml"]},
    {"nome": "Hugo Gloss", "fonte": "Hugo Gloss", "capa": "https://hugogloss.uol.com.br/",
     "feeds": ["https://hugogloss.uol.com.br/feed/"]},
    {"nome": "Léo Dias", "fonte": "Léo Dias", "capa": "https://portalleodias.com/",
     "feeds": ["https://portalleodias.com/feed/",
               "https://www.leodias.com.br/feed/"]},
    {"nome": "UOL", "fonte": "UOL", "capa": "https://www.uol.com.br/",
     "feeds": ["https://rss.uol.com.br/feed/noticias.xml"]},
    {"nome": "Choquei", "fonte": "Choquei", "capa": "https://choquei.com/",
     "feeds": ["https://choquei.com/feed/"]},
]

# Google Notícias como rede de segurança: se nenhum portal responder,
# o assunto vem daqui (o crédito "Fonte:" continua sendo o veículo original).
GOOGLE_NEWS = ("https://news.google.com/rss/search?"
                "q=famosos+OR+celebridades+OR+novela+OR+Aracaju+OR+Sergipe"
                "&hl=pt-BR&gl=BR&ceid=BR:pt-419")

# Palavras que denunciam publi/propaganda — esses itens nunca viram Reel.
BLOQUEIO = ["compre", "desconto", "cupom", "oferta", "promoção", "promocao",
            "por apenas", "frete grátis", "frete gratis", "black friday",
            "clique e compre", "garanta já", "garanta ja", "aproveite",
            "ganhe desconto", "use o cupom", "loja", "sorteio"]

EMOJIS_TITULO = [("gravid", "🤰💙"), ("grávid", "🤰💙"), ("casamento", "💍❤️"),
                 ("casou", "💍❤️"), ("noivado", "💍❤️"), ("briga", "💥🔥"),
                 ("treta", "💥🔥"), ("barraco", "💥🔥"), ("morre", "😢🖤"),
                 ("morte", "😢🖤"), ("show", "🎤🔥"), ("lança", "🎶✨"),
                 ("lançou", "🎶✨"), ("futebol", "⚽🔥"), ("jogo", "⚽🔥"),
                 ("ponte", "🌉🚧"), ("obra", "🏗️🚧"), ("aracaju", "🌉☀️"),
                 ("sergipe", "☀️🌵"), ("fazenda", "🚜🔥"), ("bbb", "👁️🔥"),
                 ("novela", "📺🔥"), ("filme", "🎬🍿"), ("prisão", "🚔⚠️"),
                 ("preso", "🚔⚠️"), ("polícia", "🚔⚠️"), ("policia", "🚔⚠️")]
EMOJI_PADRAO = "💥🔥"


def log(msg):
    print(f"[fabrica] {msg}", flush=True)


# ------------------------------------------------------------------- rede
def baixar(url, timeout=20):
    """Baixa uma URL e devolve bytes. None se falhar."""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status != 200:
                return None
            return r.read()
    except Exception as e:
        log(f"falhou {url[:80]}: {e}")
        return None


def descobrir_feed(capa):
    """Lê a capa do portal e procura a tag RSS. Devolve a URL ou None."""
    raw = baixar(capa, timeout=15)
    if not raw:
        return None
    texto = raw.decode("utf-8", "ignore")
    m = re.search(r'<link[^>]+application/rss\+xml[^>]+href="([^"]+)"',
                  texto, re.I)
    if not m:
        m = re.search(r'<link[^>]+href="([^"]+)"[^>]+application/rss\+xml',
                      texto, re.I)
    if m:
        return urllib.parse.urljoin(capa, html.unescape(m.group(1)))
    return None


# ------------------------------------------------------------------- RSS
def limpar_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return limpar_texto_editorial(re.sub(r"\s+", " ", s).strip())


# Segmento que denuncia crédito de foto numa cadeia com barras:
# "Jornal Nacional/Reprodução/Arquivo", "Reprodução/G1",
# "Nome/Arquivo", "G1/Reprodução". O 1º segmento pode ter espaços
# (é o nome do veículo/agência); os demais são palavras coladas
# nas barras, e pelo menos um segmento é palavra de crédito.
_SEG_CREDITO = r"(?:reprodu[çc][ãa]o|arquivo|divulga[çc][ãa]o)"
_CADEIA_CREDITO = (
    r"(?:[\wÀ-ÿ'’.&-]+(?:\s+[\wÀ-ÿ'’.&-]+){0,3}\s*/\s*"
    + _SEG_CREDITO + r"(?:\s*/\s*[\wÀ-ÿ'’.&-]+)*"
    r"|" + _SEG_CREDITO + r"(?:\s*/\s*[\wÀ-ÿ'’.&-]+)+)")


def _tirar_caption_colada(t):
    """A legenda da foto vem COLADA no começo do resumo do feed,
    seguida da cadeia de crédito: 'Torneira sem água Jornal
    Nacional/Reprodução/Arquivo Uma manutenção emergencial...'
    (matéria de São Cristóvão, G1, 2026-12-10). Se o trecho antes
    da cadeia, no começo da linha/parágrafo, é um fragmento curto
    SEM pontuação de frase, ele é a legenda da foto — sai junto
    com o crédito. Se antes há uma frase de verdade (com ponto),
    ela fica e só a cadeia é removida (na limpeza geral)."""
    linhas = t.split("\n")
    for i, ln in enumerate(linhas):
        m = re.search(_CADEIA_CREDITO, ln, flags=re.I)
        if m and m.start() <= 80:
            antes = ln[:m.start()]
            if (antes.strip() and not re.search(r"[.!?…]", antes)
                    and len(antes.split()) <= 8):
                linhas[i] = ln[m.end():].lstrip(" :;—–-")
    return "\n".join(linhas)


def remover_creditos(texto):
    """Tira o crédito de foto/agência do MEIO do texto — ele vazava do
    resumo do feed pra narração, pras frases de cena e pro corpo da
    legenda (ex.: 'Ascom Arthur Henrique/Divulgação' no meio do corpo,
    no Reel de Roraima; e 'Jornal Nacional/Reprodução/Arquivo' colado
    no começo do corpo, na matéria de São Cristóvão). Crédito na casa
    é um só: a linha 'Fonte:' da legenda. Preserva as quebras de
    linha (a legenda é montada com parágrafos); só limpa dentro do
    texto corrido."""
    if not texto:
        return ""
    t = str(texto)
    # Legenda de foto colada no início + a cadeia de crédito dela.
    t = _tirar_caption_colada(t)
    # Cadeias de crédito com barras, em qualquer posição:
    # "Veículo/Reprodução/Arquivo", "Reprodução/Veículo", "Nome/Arquivo".
    t = re.sub(_CADEIA_CREDITO, " ", t, flags=re.I)
    # (Foto: ...), (Crédito: ...), (Imagem: ...), (Reprodução...)
    t = re.sub(r"\(\s*(foto|cr[ée]dito|imagem|reprodu[çc][ãa]o)[^)]*\)",
               " ", t, flags=re.I)
    # Foto: Nome / Crédito: Nome / Reprodução: Nome (até o fim da frase)
    t = re.sub(r"\b(foto|cr[ée]ditos?|imagem|reprodu[çc][ãa]o)\s*:\s*[^.;\n]+",
               " ", t, flags=re.I)
    # Nome da assessoria/agência terminado em /Divulgação — até 3
    # palavras pra trás, sem atravessar pontuação de fim de frase
    t = re.sub(r"(?:\b[\wÀ-ÿ'’-]+\s+){0,3}[\wÀ-ÿ'’-]+/divulga[çc][ãa]o\b",
               " ", t, flags=re.I)
    t = re.sub(r"\s*[/—–-]\s*divulga[çc][ãa]o\b", " ", t, flags=re.I)
    t = re.sub(r" +([.,!?])", r"\1", t)          # espaço órfão antes do ponto
    return re.sub(r"[^\S\n]+", " ", t).strip()


# Autopromoção do veículo-fonte no meio do texto é PROPAGANDA —
# proibida pela regra editorial da casa (o post é completo e seguro
# por si só; o único crédito permitido é a linha "Fonte:"). Ela vaza
# do resumo do feed em dois formatos: o boilerplate COLADO no meio
# do texto, sem pontuação final e grudado na frase seguinte (ex.: o
# "✅ Clique aqui para seguir o canal do g1 SE no WhatsApp" da
# matéria de São Cristóvão, 2026-12-10), e a FRASE de CTA solta.
# Os padrões são genéricos (valem pra qualquer veículo, não só G1)
# e miram a chamada do veículo — "siga o tratamento", "que o
# governador assine o decreto" e afins NÃO são CTA e ficam.
_PROPAGANDA_COLADA = [
    r"[^\w\s]{0,3}\s*clique\s+aqui\s+para\s+seguir\s+[^.!?…\n]{0,80}?\bwhatsapp\b",
    r"[^\w\s]{0,3}\s*entre\s+para\s+o\s+canal\s+[^.!?…\n]{0,80}?\bwhatsapp\b",
    r"[^\w\s]{0,3}\s*siga\s+o\s+canal\s+[^.!?…\n]{0,80}?\bwhatsapp\b",
    r"[^\w\s]{0,3}\s*fa[çc]a\s+parte\s+do\s+canal\s+[^.!?…\n]{0,80}?\bwhatsapp\b",
]
_CTA_FRASE = re.compile(
    r"(?:clique\s+aqui"
    r"|clique\s+para\s+(?:seguir|assinar|baixar|entrar|participar)\b"
    r"|toque\s+aqui"
    r"|siga\s+(?:o|a|os|as|nosso|nossa)\s+(?:canal|portal|site|perfil|p[áa]gina|@)"
    r"|siga\s+@"
    r"|siga-nos\b"
    r"|seguir\s+o\s+canal"
    r"|canal\s+no\s+whatsapp"
    r"|entre\s+para\s+o\s+canal"
    r"|entrar\s+para\s+o\s+canal"
    r"|fa[çc]a\s+parte\s+do\s+canal"
    r"|baixe\s+o\s+(?:app|aplicativo)"
    r"|baixar\s+o\s+(?:app|aplicativo)"
    r"|instale\s+o\s+(?:app|aplicativo)"
    r"|ative\s+(?:as\s+)?notifica[çc]"
    r"|assine\s+(?:j[áa]|agora)\b"
    r"|assine\s+(?:o|a|nosso|nossa)\s+(?:canal|plano|premium|clube|jornal|portal|site|app|aplicativo|servi[çc]o|pacote|conte[úu]do)\b"
    r"|assine\b[^.!?…]{0,60}\b(?:receber|fique|canal|newsletter|gr[áa]tis|premium|clube|alertas)\b"
    r"|receba\s+(?:as\s+)?(?:not[íi]cias|novidades)\s+(?:em\s+primeira\s+m[ãa]o|no\s+seu|por\s+e-?mail|no\s+whatsapp)"
    r"|link\s+na\s+bio"
    r")", re.I)


def remover_propaganda(texto):
    """Tira a autopromoção do veículo-fonte do MEIO do texto:
    primeiro os boilerplates colados (que não têm pontuação e
    grudam na frase seguinte — remover a 'frase' inteira levaria
    junto uma frase de verdade), depois, frase a frase, qualquer
    frase que seja uma chamada do veículo (seguir canal/perfil,
    clicar, assinar, baixar app, ativar notificação...). Preserva
    as quebras de linha, como o remover_creditos."""
    if not texto:
        return ""
    t = str(texto)
    for padrao in _PROPAGANDA_COLADA:
        t = re.sub(padrao, " ", t, flags=re.I)
    linhas = []
    for ln in t.split("\n"):
        frases = re.split(r"(?<=[.!?…])\s+", ln.strip())
        boas = [f for f in frases if f and not _CTA_FRASE.search(f)]
        linhas.append(" ".join(boas))
    t = "\n".join(linhas)
    t = re.sub(r" +([.,!?])", r"\1", t)          # espaço órfão antes do ponto
    return re.sub(r"[^\S\n]+", " ", t).strip()


def limpar_texto_editorial(texto):
    """A limpeza editorial completa da casa, num ponto só: crédito
    de foto/agência fora do corpo (remover_creditos) E autopromoção
    do veículo fora do corpo (remover_propaganda). TODO caminho de
    texto passa por aqui — o resumo do feed (limpar_html), a
    legenda e a narração da IA, a legenda e a narração locais —
    pra nenhum formato de vazamento depender do caminho."""
    return remover_propaganda(remover_creditos(texto))


def cortar_na_frase(texto, limite):
    """Corta o texto na ÚLTIMA fronteira de frase (., !, ?, …) dentro
    do limite. Regra da casa: frase cortada no meio não vai pra voz,
    pra tela nem pro corpo da legenda. Sem frase completa aproveitável
    no trecho, devolve '' — e o candidato é pulado."""
    t = (texto or "").strip()
    pedaco = t[:limite]
    cortes = list(re.finditer(r"[.!?…]+(?=\s|$)", pedaco))
    if not cortes:
        return ""
    return pedaco[:cortes[-1].end()].strip()


def ler_feed(url):
    """Lê um feed RSS/Atom e devolve a lista de itens (dicts)."""
    raw = baixar(url, timeout=20)
    if not raw:
        return []
    try:
        raiz = ET.fromstring(raw)
    except Exception as e:
        log(f"feed inválido {url[:60]}: {e}")
        return []
    itens = []
    for el in raiz.iter("item"):
        itens.append(_item_rss(el))
    if not itens:  # Atom
        for el in raiz.iter("{http://www.w3.org/2005/Atom}entry"):
            itens.append(_item_atom(el))
    return [i for i in itens if i.get("titulo") and i.get("link")]


def _texto(el, tag):
    n = el.find(tag)
    return (n.text or "").strip() if n is not None and n.text else ""


def _imagens(el):
    urls = []
    for tag in ("{http://search.yahoo.com/mrss/}content",
                "{http://search.yahoo.com/mrss/}thumbnail"):
        for n in el.findall(tag):
            u = n.get("url")
            if u:
                urls.append(u)
    for n in el.findall("enclosure"):
        if (n.get("type") or "").startswith("image"):
            urls.append(n.get("url"))
    return urls


def _item_rss(el):
    desc = _texto(el, "description")
    return {"titulo": limpar_html(_texto(el, "title")),
            "link": _texto(el, "link"),
            "resumo": limpar_html(desc),
            "data": _texto(el, "pubDate"),
            "imagens": _imagens(el)}


def _item_atom(el):
    ns = "{http://www.w3.org/2005/Atom}"
    titulo = _texto(el, ns + "title")
    link = ""
    for n in el.findall(ns + "link"):
        if n.get("rel") in (None, "alternate"):
            link = n.get("href") or ""
    resumo = _texto(el, ns + "summary") or _texto(el, ns + "content")
    return {"titulo": limpar_html(titulo), "link": link,
            "resumo": limpar_html(resumo),
            "data": _texto(el, ns + "updated"), "imagens": []}


def coletar_candidatos():
    """Junta os itens frescos de todos os portais."""
    candidatos = []
    for portal in PORTAIS:
        urls = []
        descoberto = descobrir_feed(portal["capa"])
        if descoberto:
            urls.append(descoberto)
        urls += portal["feeds"]
        vistos = set()
        for url in urls:
            if url in vistos:
                continue
            vistos.add(url)
            itens = ler_feed(url)
            if itens:
                log(f"{portal['nome']}: {len(itens)} itens de {url[:60]}")
                for it in itens:
                    it["fonte"] = portal["fonte"]
                    candidatos.append(it)
                break  # um feed bom por portal já basta
        else:
            log(f"{portal['nome']}: nenhum feed respondeu")
    if not candidatos:
        log("rede de segurança: Google Notícias")
        for it in ler_feed(GOOGLE_NEWS):
            host = urllib.parse.urlparse(it["link"]).netloc
            it["fonte"] = {"g1.globo.com": "G1",
                           "hugogloss.uol.com.br": "Hugo Gloss"}.get(host, "Google Notícias")
            candidatos.append(it)
    return candidatos


# ------------------------------------------------------- anti-duplicata
def chave_evento(titulo, fonte):
    """Chave do EVENTO (não do título): sem números e sem palavras vazias,
    pra '800 mil sem luz' e '840 mil sem luz' caírem na mesma chave."""
    s = unicodedata.normalize("NFKD", titulo or "")
    s = s.encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\d+", " ", s)  # números fora: mesmo fato, número diferente
    stop = {"para", "com", "dos", "das", "que", "uma", "por", "seu", "sua",
            "nos", "nas", "aos", "pelo", "pela", "sobre", "apos", "entre",
            "quando", "onde", "como", "mais", "foi", "sao", "esta", "isso",
            "dos", "das", "ele", "ela", "eles", "elas", "fim", "dia"}
    palavras = [p for p in re.findall(r"[a-z]{3,}", s) if p not in stop][:8]
    return fonte.lower().replace(" ", "") + ":" + "-".join(palavras)


def carregar_posted():
    try:
        dados = json.loads(POSTED.read_text(encoding="utf-8"))
        return dados.get("eventos", [])
    except Exception:
        return []


def ja_postado(chave, eventos):
    chaves = {e.get("chave", "") for e in eventos}
    if chave in chaves:
        return True
    # quase igual: 75% das palavras iguais = mesmo evento
    novo = set(chave.split(":")[-1].split("-"))
    for antiga in chaves:
        velho = set(antiga.split(":")[-1].split("-"))
        if novo and velho and len(novo & velho) / max(len(novo | velho), 1) >= 0.75:
            return True
    return False


def eh_propaganda(item):
    texto = (item.get("titulo", "") + " " + item.get("resumo", "")).lower()
    return any(p in texto for p in BLOQUEIO)

# ------------------------------------------------- números por extenso (TTS)
_UN = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete",
       "oito", "nove", "dez", "onze", "doze", "treze", "quatorze",
       "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
_DEZ = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta",
        "setenta", "oitenta", "noventa"]
_CENT = ["", "cento", "duzentos", "trezentos", "quatrocentos",
         "quinhentos", "seiscentos", "setecentos", "oitocentos",
         "novecentos"]


def _centena(n):
    if n == 100:
        return "cem"
    c, r = divmod(n, 100)
    partes = []
    if c:
        partes.append(_CENT[c])
    if r:
        if r < 20:
            partes.append(_UN[r])
        else:
            d, u = divmod(r, 10)
            partes.append(_DEZ[d] + (" e " + _UN[u] if u else ""))
    return " e ".join(partes)


def numero_por_extenso(n):
    """0 a 999.999 em português (o bastante pra narração)."""
    if n < 0 or n > 999999:
        return str(n)
    if n < 1000:
        return _centena(n)
    mil, r = divmod(n, 1000)
    base = "mil" if mil == 1 else _centena(mil) + " mil"
    return base if r == 0 else base + " e " + _centena(r)


def texto_para_fala(texto):
    """Deixa o texto pronto pra voz: números por extenso, sem símbolo."""
    texto = re.sub(r"R\$\s*([\d.,]+)\s*milh(ão|ões)",
                   lambda m: numero_por_extenso(int(m.group(1).replace(".", "").split(",")[0]))
                   + " milhões de reais", texto)
    texto = re.sub(r"R\$\s*([\d.,]+)",
                   lambda m: numero_por_extenso(int(m.group(1).replace(".", "").split(",")[0]))
                   + " reais", texto)
    texto = re.sub(r"(\d+)%", r"\1 por cento", texto)
    texto = re.sub(r"\b\d[\d.]*\b",
                   lambda m: numero_por_extenso(int(m.group(0).replace(".", "")))
                   if m.group(0).replace(".", "").isdigit()
                   and int(m.group(0).replace(".", "")) <= 999999 else m.group(0),
                   texto)
    texto = re.sub(r"https?://\S+", "", texto)
    texto = re.sub(r"[#@]\w+", "", texto)
    return re.sub(r"\s+", " ", texto).strip()


# ------------------------------------------------------- IA (Gemini/Groq)
# Camada de provedor: o prompt e a interpretação da resposta são ÚNICOS;
# o que muda entre Gemini e Groq é só o transporte (URL/formato do POST).
# O Gemini é o provedor principal. Se a cota diária dele esgotar
# (HTTP 429 / RESOURCE_EXHAUSTED / quota), ele fica marcado como esgotado
# pelo resto DESTA execução e as chamadas passam pro Groq (plano B).
# Erro que NÃO é de cota não troca de provedor: segue o caminho de sempre.
# Sem GROQ_API_KEY, o plano B fica desligado e nada muda.
_GEMINI_ESGOTADO = False

# Este pacote faz UMA chamada combinada (escolha do assunto + roteiro +
# legenda), que é a chamada PESADA — por isso o Groq usa o modelo de
# geração. O modelo leve fica nomeado aqui pra se um dia surgir uma
# chamada de triagem/verificação separada, como existe no pacote Termux.
GROQ_MODELO_GERACAO = "llama-3.3-70b-versatile"
GROQ_MODELO_LEVE = "llama-3.1-8b-instant"

# Cadeia de modelos do Gemini — a MESMA dos pacotes irmãos (servidor/
# Termux), mesmos nomes e mesma ordem: se um modelo não existe pra
# esta chave (HTTP 404 — foi o que derrubou a chamada na execução nº 1:
# só havia o gemini-2.0-flash, ele respondeu 404 e a produção caiu no
# modo RSS com texto cru do feed), tenta o próximo da cadeia. Cota
# esgotada (429) continua indo pro Groq, como já era.
MODELOS_GEMINI = ["gemini-3.5-flash-lite", "gemini-3.5-flash",
                  "gemini-2.0-flash", "gemini-2.5-flash"]
GEMINI_URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models/"


def _prompt_reel(candidatos, tema=None):
    """O MESMO prompt pros dois provedores — o contrato não muda.
    Com `tema` (modo BUSCAR), entra um bloco de ASSUNTO OBRIGATÓRIO e
    a lista já vem filtrada pelo tema; sem tema, o texto é exatamente
    o de sempre."""
    lista = "\n".join(
        f"{i + 1}. [{c['fonte']}] {c['titulo']} — {c['resumo'][:180]}"
        for i, c in enumerate(candidatos[:12]))
    abertura = (
        "Você é o roteirista da página de fofocas e notícias 'Oxente Visse'.\n"
        "Escolha UMA notícia da lista abaixo: a mais quente, mais comentada,\n"
        "mais fresca. Não escolha publi, promoção nem sorteio.\n")
    if tema:
        abertura += (
            "\nASSUNTO OBRIGATÓRIO: o dono pediu um post sobre "
            f"\"{tema}\". Todos os itens da lista são sobre esse "
            "assunto — escolha o mais quente deles, sem sair do tema.\n")
    return (
        abertura + "\n" + lista +
        "\n\nResponda SÓ com este JSON, sem nenhum texto fora dele:\n"
        '{"indice": <número da notícia escolhida>,\n'
        ' "titulo": "<manchete curta, em MAIÚSCULAS, sem emoji>",\n'
        ' "narracao": "<texto da narração, 90 a 130 palavras. Comece com o '
        'tema UMA SÓ VEZ (nunca escreva \'o tema é\'), depois escreva '
        'exatamente PARA TUDO! OXENTE! e então a notícia direto, sem '
        'repetir o tema. Escreva números por extenso.>",\n'
        ' "legenda": "<legenda completa do post, em português, com emojis: '
        'primeira linha o título com emojis, linha em branco, a frase '
        'PARA TUDO! OXENTE!, linha em branco, a história COMPLETA em '
        '3 ou 4 parágrafos curtos (o leitor entende tudo sem sair do '
        'post), linha em branco, a linha Fonte: com o nome do veículo. '
        'A legenda TERMINA na linha Fonte: — NÃO escreva a pergunta '
        'aqui dentro; a pergunta vai SÓ no campo pergunta, separado. '
        'NÃO escreva hashtags aqui '
        'e NUNCA mande o leitor pro site da fonte.>",\n'
        ' "pergunta": "<pergunta curta pra gerar comentário>",\n'
        ' "hashtags": ["#OxenteVisse", "#tag2", "#tag3", "#tag4", "#tag5"]}\n'
        "Regras das hashtags: exatamente 5, a primeira é #OxenteVisse, "
        "as outras 4 tiradas do assunto (nomes, lugar, tema).")


def _erro_de_cota(e):
    """True SÓ pra cota esgotada: HTTP 429 ou corpo/mensagem com
    RESOURCE_EXHAUSTED / quota. Qualquer outro erro devolve False e
    NÃO troca de provedor."""
    if getattr(e, "code", None) == 429:
        return True
    partes = [str(e)]
    ler = getattr(e, "read", None)
    if callable(ler):
        try:
            corpo = ler()
            if corpo:
                partes.append(corpo.decode("utf-8", "ignore")
                              if isinstance(corpo, bytes) else str(corpo))
        except Exception:
            pass
    blob = " ".join(partes).lower()
    return ("resource_exhausted" in blob or "quota" in blob
            or "429" in blob)


def _interpretar_pacote(texto, origem):
    """Mesmo parsing (regex do JSON) e MESMA validação da casa,
    venha o texto do Gemini ou do Groq."""
    m = re.search(r"\{.*\}", texto or "", re.S)
    if not m:
        log(f"{origem} não devolveu JSON")
        return None
    try:
        dados = json.loads(m.group(0))
    except Exception as e:
        log(f"JSON do {origem} inválido: {e}")
        return None
    if not validar_pacote_gemini(dados):
        log(f"pacote do {origem} fora do padrão da casa — usando modo RSS")
        return None
    return dados


def chamar_gemini(candidatos, tema=None):
    """Pede à IA pra escolher o assunto e escrever o Reel.
    Percorre a CADEIA de modelos (MODELOS_GEMINI): 404 ou outra falha
    de um modelo tenta o próximo; se a cota diária esgotar, troca
    sozinho pro Groq (plano B) e continua produzindo nesta mesma
    execução. Só devolve None (modo RSS) se a cadeia inteira falhar.
    Devolve dict com titulo/narracao/legenda/pergunta/hashtags ou None.
    `tema` (modo BUSCAR) só acrescenta o assunto obrigatório ao prompt."""
    global _GEMINI_ESGOTADO
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if not chave:
        log("sem GEMINI_API_KEY: modo RSS direto")
        return None
    if _GEMINI_ESGOTADO:
        return chamar_groq(candidatos, tema)
    corpo = {"contents": [{"parts": [{"text": _prompt_reel(candidatos, tema)}]}]}
    for modelo in MODELOS_GEMINI:
        req = urllib.request.Request(
            GEMINI_URL_BASE + modelo + ":generateContent",
            data=json.dumps(corpo).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": chave})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                resp = json.loads(r.read())
            texto = resp["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            if _erro_de_cota(e):
                _GEMINI_ESGOTADO = True
                log("cota diária do Gemini esgotada — trocando pro Groq "
                    "(plano B) pelo resto desta execução")
                return chamar_groq(candidatos, tema)
            log(f"Gemini/{modelo} falhou: {e} — tentando o próximo modelo")
            continue
        return _interpretar_pacote(texto, "Gemini")
    log("Gemini falhou em todos os modelos da cadeia — modo RSS")
    return None


def chamar_groq(candidatos, tema=None):
    """Plano B automático: mesmo prompt, mesmo JSON esperado, mesmo
    validador — via Groq (API compatível com OpenAI, só stdlib/urllib).
    Sem GROQ_API_KEY, devolve None e a fábrica segue no modo RSS,
    exatamente como sempre foi quando a IA não responde."""
    chave = os.environ.get("GROQ_API_KEY", "").strip()
    if not chave:
        log("sem GROQ_API_KEY: plano B desligado — modo RSS")
        return None
    corpo = {"model": GROQ_MODELO_GERACAO,
             "messages": [{"role": "user",
                           "content": _prompt_reel(candidatos, tema)}]}
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(corpo).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + chave})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
        texto = resp["choices"][0]["message"]["content"]
    except Exception as e:
        log(f"Groq falhou: {e}")
        return None
    dados = _interpretar_pacote(texto, "Groq")
    if dados:
        log("roteiro e legenda gerados pelo Groq (plano B)")
    return dados


def validar_pacote_gemini(d):
    try:
        tags = d["hashtags"]
        ok = (isinstance(d.get("indice"), int)
              and d.get("titulo") and d.get("narracao") and d.get("legenda")
              and d.get("pergunta")
              and isinstance(tags, list) and len(tags) == 5
              and tags[0] == "#OxenteVisse"
              and "PARA TUDO! OXENTE!" in d["narracao"]
              and "PARA TUDO! OXENTE!" in d["legenda"]
              and "Fonte:" in d["legenda"]
              and "o tema é" not in d["narracao"].lower())
        if not ok:
            return False
        proibido = ["reveja no", "confira no site", "leia mais no",
                    "saiba mais no", "veja a matéria completa"]
        corpo = (d["legenda"] + d["narracao"]).lower()
        return not any(p in corpo for p in proibido)
    except Exception:
        return False


# ------------------------------------------------------- legenda (modo RSS)
def hashtag_de(palavra):
    s = unicodedata.normalize("NFKD", palavra)
    s = s.encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]", "", s)
    return s[:1].upper() + s[1:] if s else ""


def montar_hashtags(titulo, fonte):
    tags = ["#OxenteVisse"]
    for p in re.findall(r"[A-Za-zÀ-ú]{4,}", titulo):
        h = "#" + hashtag_de(p)
        if h not in tags and len(h) > 4:
            tags.append(h)
        if len(tags) == 5:
            break
    extras = {"G1": ["#Brasil", "#Noticias"], "Hugo Gloss": ["#Famosos", "#Babado"],
              "Léo Dias": ["#Famosos", "#Babado"], "UOL": ["#Brasil", "#Noticias"],
              "Choquei": ["#Famosos", "#Babado"]}.get(fonte, ["#Babado", "#Famosos"])
    for h in extras + ["#Sergipe", "#Cidade", "#Famosos", "#Babado"]:
        if len(tags) == 5:
            break
        if h not in tags:
            tags.append(h)
    return tags[:5]


def montar_legenda_local(item):
    """Legenda no formato da casa a partir do RSS (sem Gemini).
    O corpo é o resumo cortado NA FRONTEIRA DA FRASE (nada de corte
    seco no meio). Devolve None se não houver frase completa
    aproveitável — aí o candidato é pulado, não remendado."""
    titulo = item["titulo"].strip().upper()
    emoji = EMOJI_PADRAO
    for chave, e in EMOJIS_TITULO:
        if chave in titulo.lower():
            emoji = e
            break
    resumo = limpar_texto_editorial(item.get("resumo", "") or "")
    resumo = re.sub(r"(?i)(leia mais|saiba mais|confira).*$", "", resumo).strip()
    corpo = cortar_na_frase(resumo, 900)
    if len(corpo) < 60:
        return None
    pergunta = "O que você achou dessa? Comenta aqui embaixo! 👇🔥"
    legenda = (f"{emoji} {titulo} {emoji}\n\nPARA TUDO! OXENTE! 😱\n\n"
               f"{corpo}\n\nFonte: {item['fonte']}\n\n{pergunta}\n\n"
               + " ".join(montar_hashtags(item["titulo"], item["fonte"])))
    return legenda


def _norm_paragrafo(texto):
    """Normalização pra comparar parágrafos: minúsculas, espaços
    colapsados e sem pontuação final."""
    s = re.sub(r"\s+", " ", (texto or "").lower()).strip()
    return s.rstrip(".!?… ").strip()


def deduplicar_paragrafos(legenda):
    """GUARDA GERAL da legenda (Rangel, 2026-12-10): nenhum parágrafo
    pode sair duas vezes seguidas no post. Vale pra legenda da IA,
    pra local/RSS e pro modo BUSCAR — é aplicada na legenda final,
    antes da validação. Comparação normalizada (sem caixa, sem
    espaços extras, sem pontuação final); mantém a 1ª ocorrência."""
    blocos = re.split(r"\n\s*\n", legenda or "")
    saida = []
    for b in blocos:
        if (saida and _norm_paragrafo(b)
                and _norm_paragrafo(b) == _norm_paragrafo(saida[-1])):
            log("guarda da legenda: parágrafo repetido removido: "
                + b.strip()[:60])
            continue
        saida.append(b)
    return "\n\n".join(saida).strip()


def montar_legenda_ia(pacote):
    """Monta a legenda final do pacote da IA: corpo + pergunta +
    hashtags. A IA costuma escrever a pergunta final DENTRO do
    corpo da legenda E de novo no campo 'pergunta' — sem o corte
    abaixo, a pergunta saía DUAS VEZES seguidas no post (flagrado
    pelo Rangel nas entregas de 2026-12-10 15:54/15:55). Se o
    último parágrafo do corpo for a própria pergunta (comparação
    normalizada), ele é removido e a pergunta entra uma vez só,
    no lugar certo: depois da Fonte:, antes das hashtags."""
    corpo = limpar_texto_editorial(pacote["legenda"]).strip()
    pergunta = pacote["pergunta"].strip()
    blocos = re.split(r"\n\s*\n", corpo)
    if (len(blocos) > 1
            and _norm_paragrafo(blocos[-1]) == _norm_paragrafo(pergunta)):
        blocos = blocos[:-1]
        corpo = "\n\n".join(blocos).strip()
        log("legenda da IA: pergunta repetida no fim do corpo — "
            "removida, entra só a do campo pergunta")
    return (corpo + "\n\n" + pergunta
            + "\n\n" + " ".join(pacote["hashtags"]))


def montar_narracao_local(item):
    """Narração a partir do RSS, só com frases COMPLETAS do resumo
    (o resto cortado do feed é descartado). Devolve '' se não houver
    frase completa aproveitável — o candidato é pulado."""
    tema = item["titulo"].strip().rstrip(".!?")
    resumo = limpar_texto_editorial(item.get("resumo", "") or "")
    resumo = re.sub(r"(?i)(leia mais|saiba mais|confira).*$", "", resumo).strip()
    resumo = cortar_na_frase(texto_para_fala(resumo), 700)
    if len(resumo) < 40:
        return ""
    narr = f"{tema}. PARA TUDO! OXENTE! {resumo}"
    return re.sub(r"\s+", " ", narr).strip()


def validar_legenda_final(legenda):
    """A legenda só vai pro ar se passar em tudo."""
    tags = re.findall(r"#\w+", legenda)
    checks = {
        "tem PARA TUDO! OXENTE!": "PARA TUDO! OXENTE!" in legenda,
        "tem linha Fonte:": "\nFonte:" in legenda or legenda.startswith("Fonte:"),
        "exatamente 5 hashtags": len(tags) == 5,
        "primeira é #OxenteVisse": tags[:1] == ["#OxenteVisse"],
        "sem empurrar pro site": not any(
            p in legenda.lower() for p in
            ["reveja no", "confira no site", "leia mais no",
             "saiba mais no", "veja a matéria completa", "link na bio"]),
        "sem publi": not any(p in legenda.lower() for p in BLOQUEIO),
    }
    ruins = [k for k, v in checks.items() if not v]
    if ruins:
        log("legenda REPROVADA: " + "; ".join(ruins))
        return False
    return True


# ------------------------------------------------- trava final de qualidade
# TRAVA FINAL (Rangel, 2026-12-10 16:10: "não pode acontecer os
# outros casos também" — nada de corrigir defeito caso a caso).
# Validação ÚNICA sobre o post PRONTO (legenda final + vídeo +
# registro da produção), executada imediatamente antes de qualquer
# envio ao Telegram, nos modos normal e BUSCAR. A trava VERIFICA —
# não reimplementa: reaproveita as réguas de limpar_texto_tela,
# remover_creditos, deduplicar_paragrafos, do portão de fotos de
# baixar_imagens e da regra dura de foto real. Devolve a lista de
# motivos (cada um nomeando a trava que barrou); lista vazia =
# post aprovado. Qualquer motivo = o post NÃO é entregue, o
# candidato é descartado e a produção segue pro próximo assunto.
_RESIDUO_CREDITO = [
    r"\(\s*(?:foto|cr[ée]dito|imagem|reprodu[çc][ãa]o)\b",
    r"\b(?:foto|cr[ée]ditos?|imagem|reprodu[çc][ãa]o)\s*:",
    r"/\s*(?:divulga[çc][ãa]o|reprodu[çc][ãa]o|arquivo)\b",
    r"\b(?:divulga[çc][ãa]o|reprodu[çc][ãa]o|arquivo)\s*/",
]


class _TTSForaDoAr(Exception):
    """O TTS falhou de vez: não é defeito do candidato — a
    execução para com o código 4, como sempre foi."""


def _fora_da_tela(texto):
    """Caracteres fora do conjunto seguro de tela — a MESMA régua
    do limpar_texto_tela (o que a DejaVu Sans não desenha, vira □).
    Vale pros textos que são DESENHADOS no vídeo: o título e a
    narração (dela saem as frases de cena)."""
    ruins = []
    for ch in str(texto or ""):
        if ch.isspace():
            continue
        if unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Cn"):
            ruins.append(ch)
        elif not (ord(ch) < 0x250 or 0x300 <= ord(ch) <= 0x36F
                  or ch in _SIMBOLOS_TELA):
            ruins.append(ch)
    return ruins


def trava_final_post(registro):
    """A trava final. `registro` é o retrato da produção do post:
    legenda, titulo, narracao, video (Path), duracao_audio (float),
    fotos (arquivos usados), fotos_da_materia (todas vieram de
    baixar_imagens, da própria matéria), fotos_distintas (int),
    capa (Path ou None), capa_pulada_motivo (str ou None),
    fotos_origem (dict arquivo -> "materia"/"post"/"web") e
    permite_foto_web (True SÓ nos modos FONTE/vigia — a exceção
    aprovada de 2026-12-10: foto marcada "web" é foto real
    buscada na web sobre o assunto do post do X, no mesmo
    portão de tamanho) e amostra (True só no --dry-run, que
    não é post de verdade: origem de foto e capa não se
    aplicam)."""
    motivos = []
    legenda = (registro.get("legenda") or "").strip()
    blocos = [b.strip() for b in re.split(r"\n\s*\n", legenda)
              if b.strip()]

    # (3) nenhum parágrafo repetido em sequência
    for a, b in zip(blocos, blocos[1:]):
        na, nb = _norm_paragrafo(a), _norm_paragrafo(b)
        if na and na == nb:
            motivos.append("legenda: parágrafo repetido em sequência")
            break

    # (5) estrutura: corpo -> Fonte: -> pergunta -> hashtags
    idx_fonte = [i for i, b in enumerate(blocos)
                 if re.match(r"Fonte:\s*\S", b)]
    i_fonte = idx_fonte[0] if len(idx_fonte) == 1 else None
    if i_fonte is None:
        motivos.append("legenda: estrutura sem exatamente uma "
                       "linha 'Fonte:'")
    else:
        i_pt = next((i for i, b in enumerate(blocos)
                     if "PARA TUDO! OXENTE!" in b), None)
        corpo_blocos = blocos[(i_pt + 1 if i_pt is not None else 1):
                              i_fonte]
        pergunta = (blocos[i_fonte + 1]
                    if i_fonte + 1 < len(blocos) else "")
        if i_pt is None or i_pt >= i_fonte:
            motivos.append("legenda: estrutura sem o bloco "
                           "'PARA TUDO! OXENTE!' antes do corpo")
        if not corpo_blocos:
            motivos.append("legenda: corpo vazio entre o "
                           "'PARA TUDO! OXENTE!' e a 'Fonte:'")
        if i_fonte + 2 != len(blocos) - 1:
            motivos.append("legenda: estrutura fora da ordem "
                           "corpo → Fonte: → pergunta → hashtags")
        if not pergunta or "?" not in pergunta:
            motivos.append("legenda: pergunta final ausente depois "
                           "da linha 'Fonte:'")
        # (4) a pergunta final aparece UMA vez no post inteiro
        elif _norm_paragrafo(legenda).count(
                _norm_paragrafo(pergunta)) != 1:
            motivos.append("legenda: pergunta final não aparece "
                           "exatamente uma vez")
        # (7) o corpo termina em frase completa
        if corpo_blocos:
            ultimo = corpo_blocos[-1]
            fins = list(re.finditer(r"[.!?…]", ultimo))
            if not fins or re.search(r"[\wÀ-ÿ]",
                                     ultimo[fins[-1].end():]):
                motivos.append("legenda: corpo não termina em "
                               "frase completa")

    # (1) nenhum crédito de foto no corpo (a linha 'Fonte:' é o
    # único crédito permitido e fica fora da varredura)
    sem_fonte = "\n\n".join(b for i, b in enumerate(blocos)
                            if i != i_fonte)
    for padrao in _RESIDUO_CREDITO:
        if re.search(padrao, sem_fonte, flags=re.I):
            motivos.append("legenda: crédito de foto no corpo")
            break

    # (2) nenhuma propaganda/CTA do veículo no corpo
    if (_CTA_FRASE.search(sem_fonte)
            or any(p in legenda.lower() for p in BLOQUEIO)):
        motivos.append("legenda: propaganda/CTA do veículo no corpo")

    # (6) exatamente 5 hashtags, com #OxenteVisse, no bloco final
    tags = re.findall(r"#\w+", legenda)
    if len(tags) != 5 or "#OxenteVisse" not in tags:
        motivos.append("legenda: hashtags fora do padrão "
                       "(exatamente 5, com #OxenteVisse)")
    elif not blocos or re.findall(r"#\w+", blocos[-1]) != tags:
        motivos.append("legenda: hashtags fora do bloco final")

    # (8) nada que vire □: a legenda não carrega caractere de
    # controle/formato (NEL, ZWSP e afins — os que a limpeza de
    # tela remove), e os textos DESENHADOS no vídeo (título e
    # narração) estão inteiros no conjunto seguro de tela, a mesma
    # régua do limpar_texto_tela. (O emoji da legenda é do
    # Telegram e bem-vindo lá — ele nunca é desenhado no vídeo.)
    if any(ch != "\n" and unicodedata.category(ch)
           in ("Cc", "Cf", "Cs", "Co") for ch in legenda):
        motivos.append("legenda: caractere de controle/formato "
                       "no texto")
    if (_fora_da_tela(registro.get("titulo"))
            or _fora_da_tela(registro.get("narracao"))):
        motivos.append("vídeo: título/narração com caractere fora "
                       "do conjunto seguro de tela (viraria □)")

    # (9) o vídeo existe, é 1080x1920 e dura narração + 4s do
    # encerramento (tolerância de 1s)
    video = registro.get("video")
    meta = _meta_video(video) if video and Path(video).exists() \
        else None
    if not meta:
        motivos.append("vídeo: arquivo inexistente ou ilegível "
                       "pro ffprobe")
    else:
        if (meta["largura"], meta["altura"]) != (1080, 1920):
            motivos.append(f"vídeo: resolução "
                           f"{meta['largura']}x{meta['altura']} "
                           "fora de 1080x1920")
        esperado = float(registro.get("duracao_audio") or 0) + 4.0
        if abs(meta["dur"] - esperado) > 1.0:
            motivos.append("vídeo: duração incoerente com a "
                           "narração + 4s do encerramento")

    if not registro.get("amostra"):
        # (10) toda foto usada passou no portão de tamanho e tem
        # origem válida (a trava confere o registro e os arquivos
        # — não rebaixa nada). Regra dura: nos modos normal e
        # BUSCAR, foto SÓ da própria matéria (fotos_da_materia).
        # Nos modos FONTE/vigia (permite_foto_web), vale foto do
        # próprio post ("post") ou foto REAL da web sobre o
        # assunto ("web") — a exceção aprovada de 2026-12-10 —
        # e o portão de tamanho é o mesmo pros dois casos.
        if not registro.get("permite_foto_web") \
                and not registro.get("fotos_da_materia"):
            motivos.append("vídeo: foto que não veio da própria "
                           "matéria (regra dura)")
        else:
            from PIL import Image
            origens = registro.get("fotos_origem") or {}
            for f in registro.get("fotos") or []:
                if registro.get("permite_foto_web") \
                        and origens.get(str(f)) not in ("post", "web"):
                    motivos.append("vídeo: foto sem origem válida "
                                   "(post do X ou web do assunto)")
                    break
                try:
                    with Image.open(f) as im:
                        w, h = im.size
                except Exception:
                    motivos.append("vídeo: foto usada ilegível")
                    break
                if max(w, h) < 1000 or min(w, h) < 560:
                    motivos.append("vídeo: foto abaixo do portão "
                                   "de tamanho (1000x560)")
                    break
        # (11) com 2+ fotos distintas, a capa está presente — ou
        # foi pulada por um motivo registrado na produção
        capa = registro.get("capa")
        if capa:
            if not Path(capa).exists():
                motivos.append("vídeo: capa registrada mas o "
                               "arquivo não existe")
        elif (registro.get("fotos_distintas") or 0) >= 2 \
                and not registro.get("capa_pulada_motivo"):
            motivos.append("vídeo: havia 2+ fotos distintas e a "
                           "capa sumiu sem motivo registrado")
    return motivos

# ------------------------------------------------------------------ imagens
def baixar_imagens(item, destino, qtd=3):
    """Baixa as fotos da matéria. Devolve a lista de arquivos jpg."""
    from PIL import Image
    urls = list(dict.fromkeys(item.get("imagens", [])))
    if len(urls) < qtd and item.get("link"):
        pagina = baixar(item["link"], timeout=20)
        if pagina:
            texto = pagina.decode("utf-8", "ignore")
            m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"',
                          texto, re.I)
            if m:
                urls.insert(0, html.unescape(m.group(1)))
            for src in re.findall(r'<img[^>]+src="([^"]+)"', texto, re.I)[:12]:
                u = urllib.parse.urljoin(item["link"], html.unescape(src))
                if u not in urls and not u.lower().endswith(".svg"):
                    urls.append(u)
    arquivos = []
    for u in urls:
        if len(arquivos) >= qtd:
            break
        raw = baixar(u, timeout=20)
        if not raw or len(raw) < 8000:
            continue
        try:
            img = Image.open(__import__("io").BytesIO(raw)).convert("RGB")
        except Exception:
            continue
        # Portão de qualidade da foto-fonte: os Reels de referência
        # usam a foto original grande da matéria. Miniatura ampliada
        # (a fábrica aceitava 400x400!) é o que deixava o vídeo
        # borrado/pixelado, por melhor que fosse o encode — os
        # parâmetros de encode já são os mesmos da referência.
        if max(img.size) < 1000 or min(img.size) < 560:
            log(f"foto pequena demais ({img.width}x{img.height}) — pulada")
            continue
        alvo = destino / f"foto{len(arquivos) + 1}.jpg"
        img.save(alvo, "JPEG", quality=92)
        arquivos.append(alvo)
        log(f"foto {len(arquivos)}: {img.width}x{img.height} de {u[:70]}")
    # Poucas fotos? Reaproveita a melhor com outro foco (o zoom muda a cena).
    while 0 < len(arquivos) < qtd:
        origem = arquivos[0]
        alvo = destino / f"foto{len(arquivos) + 1}.jpg"
        from PIL import Image as _I
        _I.open(origem).save(alvo, "JPEG", quality=92)
        arquivos.append(alvo)
    return arquivos


def _fotos_distintas(arquivos):
    """Os arquivos de foto DISTINTOS da lista (baixar_imagens
    completa a lista repetindo a foto 1; repetida não conta como
    foto nova em regra nenhuma da casa)."""
    distintas, vistos = [], set()
    for f in arquivos:
        try:
            h = hashlib.md5(Path(f).read_bytes()).hexdigest()
        except Exception:
            continue
        if h not in vistos:
            vistos.add(h)
            distintas.append(f)
    return distintas


def contar_fotos_reais(arquivos):
    """Quantas fotos reais distintas a lista tem. É a medida da
    REGRA DURA de 2026-12-10: foto SÓ da própria matéria — com
    zero foto real utilizável, o candidato é pulado; inventar
    imagem com IA é proibido em qualquer caminho deste arquivo."""
    return len(_fotos_distintas(arquivos))


# --------------------------------------- fotos reais da web (só posts do X)
# EXCEÇÃO APROVADA pelo Rangel (2026-12-10, "Simples"): nos modos
# FONTE e fila da vigia, quando as fotos do próprio post do X são
# pequenas demais pro portão (ou faltam), a fábrica COMPLETA com
# fotos REAIS buscadas na web sobre a pessoa/assunto do post. É
# busca de fotos PUBLICADAS (páginas de busca de imagens), medidas
# uma a uma no MESMO portão dos feeds — nunca geração por IA,
# nunca banco genérico de outra pessoa. Nos modos normal e
# BUSCAR esta seção NÃO é chamada: foto só da matéria, sempre.

WEB_MAX_BYTES = 10_000_000  # teto do download de cada candidata da web


def _baixar_limitado(url, limite, timeout=20):
    """Baixa até `limite` bytes da URL; None se passar do teto
    ou falhar. (O baixar() comum não tem teto — e candidata de
    busca pode apontar pra um arquivo gigante.)"""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status != 200:
                return None
            partes, total = [], 0
            while True:
                pedaco = r.read(65536)
                if not pedaco:
                    break
                total += len(pedaco)
                if total > limite:
                    return None
                partes.append(pedaco)
            return b"".join(partes)
    except Exception as e:
        log(f"falhou {url[:80]}: {e}")
        return None


def _urls_busca_bing(consulta):
    """Candidatas da busca de imagens do Bing (endpoint async:
    o HTML traz o JSON de cada resultado com a URL original da
    foto em "murl"). Thumb do próprio Bing (mm.bing.net) é
    miniatura gerada — fora."""
    q = urllib.parse.quote_plus(consulta)
    raw = baixar("https://www.bing.com/images/async?q=" + q
                 + "&first=0&count=40&adlt=off", timeout=25)
    if not raw:
        return []
    texto = html.unescape(raw.decode("utf-8", "ignore"))
    urls = []
    for u in re.findall(r'"murl"\s*:\s*"([^"]+)"', texto):
        u = u.replace("\\/", "/")
        if "mm.bing.net" in u or u.lower().endswith(".svg"):
            continue
        if u not in urls:
            urls.append(u)
    return urls


def _urls_busca_ddg(consulta):
    """Candidatas da busca de imagens do DuckDuckGo: a página
    de busca entrega o token vqd e o i.js devolve JSON com a
    URL original de cada foto em "image"."""
    q = urllib.parse.quote_plus(consulta)
    raw = baixar("https://duckduckgo.com/?q=" + q
                     + "&iax=images&ia=images", timeout=25)
    if not raw:
        return []
    m = re.search(r"vqd=([\d-]+)", raw.decode("utf-8", "ignore"))
    if not m:
        return []
    raw = baixar("https://duckduckgo.com/i.js?l=wt-wt&o=json&q=" + q
                 + "&vqd=" + m.group(1) + "&f=,,,&p=1", timeout=25)
    if not raw:
        return []
    try:
        dados = json.loads(raw)
    except Exception:
        return []
    urls = []
    for r in dados.get("results") or []:
        u = (r.get("image") or "").strip()
        if u and u not in urls and not u.lower().endswith(".svg"):
            urls.append(u)
    return urls


def buscar_fotos_web(consulta, quantas, destino=None, existentes=()):
    """Busca fotos REAIS da web sobre `consulta` e devolve os
    arquivos (salvos em `destino`) das que passam no MESMO
    portão dos feeds: lado maior >= 1000, lado menor >= 560,
    imagem válida, sem repetir nenhuma de `existentes` (md5).
    Bing primeiro, DuckDuckGo como segunda via; no máximo
    `quantas` fotos. O log diz quantas candidatas vieram e
    quantas passaram."""
    from PIL import Image
    if destino is None:
        destino = WORK
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    candidatas = []
    for rota in (_urls_busca_bing, _urls_busca_ddg):
        try:
            for u in rota(consulta):
                if u not in candidatas:
                    candidatas.append(u)
        except Exception as e:
            log(f"busca web: uma rota falhou pra '{consulta}': {e}")
        if len(candidatas) >= 6:
            break
    vistos = set()
    for f in existentes:
        try:
            vistos.add(hashlib.md5(Path(f).read_bytes()).hexdigest())
        except Exception:
            pass
    ok = []
    for u in candidatas:
        if len(ok) >= quantas:
            break
        raw = _baixar_limitado(u, WEB_MAX_BYTES, timeout=20)
        if not raw or len(raw) < 8000:
            continue
        try:
            img = Image.open(__import__("io").BytesIO(raw)).convert("RGB")
        except Exception:
            continue
        if max(img.size) < 1000 or min(img.size) < 560:
            continue
        h = hashlib.md5(raw).hexdigest()
        if h in vistos:
            continue
        vistos.add(h)
        n = len(list(destino.glob("webfoto*.jpg"))) + 1
        alvo = destino / f"webfoto{n}.jpg"
        img.save(alvo, "JPEG", quality=92)
        ok.append(alvo)
        log(f"foto web {len(ok)}: {img.width}x{img.height} de {u[:70]}")
    log(f"busca web '{consulta}': {len(candidatas)} candidatas, "
        f"{len(ok)} no portão")
    return ok


_PARADA_NOME = {"Segundo", "Ele", "Ela", "Isso", "Mas", "Como",
                "Após", "Apos", "Hoje", "Ontem", "Para", "Com",
                "Sem", "Não", "Nao", "Uma", "Que", "Quem", "Quando",
                "Onde", "Sobre", "Entre", "Também", "Tambem", "Já",
                "Ja", "Diz", "Veja", "Fotos", "Foto", "Vídeo",
                "Video"}


def _nomes_proprios(texto):
    """Nomes próprios do texto, na ordem em que aparecem:
    palavras capitalizadas fora da lista de paradas e siglas
    com dígitos (BBB27). É a matéria-prima das consultas da
    busca web de fotos."""
    nomes, vistos = [], set()
    for tok in re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ]*", texto or ""):
        proprio = (len(tok) >= 3 and tok[0].isupper()
                   and tok not in _PARADA_NOME) or \
                  (len(tok) >= 3 and tok.upper() == tok
                   and any(c.isdigit() for c in tok))
        if proprio and tok.lower() not in vistos:
            vistos.add(tok.lower())
            nomes.append(tok)
    return nomes


def _consultas_fotos_web(cand, pacote_ia=None):
    """As consultas da busca web de fotos de um post do X,
    tiradas do próprio post: a pessoa em destaque, a pessoa +
    o assunto e o assunto. Ex.: o post da Gkay vira ["Gkay",
    "Gkay Big Brother Brasil", "Big Brother Brasil"]. As
    hashtags do pacote da IA (que já resumem pessoa/assunto)
    entram como reforço no fim."""
    texto = f"{cand.get('titulo', '')} {cand.get('resumo', '')}"
    nomes = _nomes_proprios(texto)
    tags = []
    if pacote_ia:
        for t in pacote_ia.get("hashtags") or []:
            t = str(t).lstrip("#").strip()
            if t and t.lower() != "oxentevisse" and t not in tags:
                tags.append(t)
    assunto = ""
    if re.search(r"\bBBB\s?\d*\b", texto, re.I):
        assunto = "Big Brother Brasil"
    elif re.search(r"fazenda", texto, re.I):
        assunto = "A Fazenda"
    pessoa = nomes[0] if nomes else (tags[0] if tags else "")
    consultas = []

    def add(q):
        q = " ".join(str(q or "").split())
        if q and q.lower() not in {c.lower() for c in consultas}:
            consultas.append(q)

    add(pessoa)
    if pessoa and assunto:
        add(f"{pessoa} {assunto}")
    add(assunto)
    if len(nomes) > 1:
        add(nomes[1])
    for t in tags:
        if len(consultas) >= 3:
            break
        add(t)
    return consultas[:3]


def imagens_amostra(destino):
    """3 imagens de teste (gradiente laranja da casa) pro --dry-run."""
    from PIL import Image, ImageDraw
    cores = [(255, 140, 0), (230, 90, 20), (255, 180, 60)]
    arquivos = []
    for i, cor in enumerate(cores, 1):
        img = Image.new("RGB", (1080, 1920), cor)
        d = ImageDraw.Draw(img)
        d.rectangle([80, 800, 1000, 1120], fill=(0, 0, 0))
        alvo = destino / f"foto{i}.jpg"
        img.save(alvo, "JPEG", quality=88)
        arquivos.append(alvo)
    return arquivos


# ------------------------------------------------------------------ clipes
CLIPE_MAX_MB = 60  # teto do download do vídeo da matéria


def descobrir_video(item):
    """Procura o vídeo da PRÓPRIA matéria na página dela (o mesmo
    link de onde saem as fotos): og:video, twitter:player:stream,
    <video src>/<source src> e JSON-LD VideoObject (contentUrl).
    Só vale ARQUIVO de vídeo direto (mp4/webm/mov/m4v) — player
    embedado de outro site não é vídeo da matéria. Devolve a URL
    ou None."""
    direto = item.get("video_direto")
    if direto:
        # O item já traz o arquivo de vídeo direto (modo FONTE:
        # o vídeo do próprio post do X, resolvido pelo espelho).
        log(f"vídeo direto do item: {direto[:90]}")
        return direto
    link = item.get("link")
    if not link:
        return None
    raw = baixar(link, timeout=20)
    if not raw:
        return None
    texto = raw.decode("utf-8", "ignore")
    achados = []

    def meta(prop):
        for padrao in (
                rf'<meta[^>]+(?:property|name)="{re.escape(prop)}"'
                rf'[^>]+content="([^"]+)"',
                rf'<meta[^>]+content="([^"]+)"'
                rf'[^>]+(?:property|name)="{re.escape(prop)}"'):
            m = re.search(padrao, texto, re.I)
            if m:
                return html.unescape(m.group(1))
        return None

    for prop in ("og:video:secure_url", "og:video:url", "og:video",
                 "twitter:player:stream"):
        u = meta(prop)
        if u:
            achados.append(u)
    # JSON-LD: VideoObject com contentUrl (varre @graph e listas)
    for bloco in re.findall(
            r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>',
            texto, re.I | re.S):
        try:
            dados = json.loads(bloco.strip())
        except Exception:
            continue
        pilha = dados if isinstance(dados, list) else [dados]
        while pilha:
            no = pilha.pop()
            if isinstance(no, dict):
                if str(no.get("@type", "")).lower() == "videoobject":
                    for chave in ("contentUrl", "embedUrl"):
                        if no.get(chave):
                            achados.append(str(no[chave]))
                pilha.extend(no.values())
            elif isinstance(no, list):
                pilha.extend(no)
    for m in re.finditer(r'<video[^>]*\bsrc="([^"]+)"', texto, re.I):
        achados.append(html.unescape(m.group(1)))
    for bloco in re.findall(r"<video[^>]*>(.*?)</video>", texto,
                             re.I | re.S):
        for m in re.finditer(r'<source[^>]*\bsrc="([^"]+)"', bloco,
                             re.I):
            achados.append(html.unescape(m.group(1)))
    for u in achados:
        u = urllib.parse.urljoin(link, u.strip())
        if urllib.parse.urlparse(u).path.lower().endswith(
                (".mp4", ".webm", ".mov", ".m4v")):
            log(f"vídeo da matéria encontrado: {u[:90]}")
            return u
    return None


def _meta_video(arquivo):
    """Largura/altura/duração do clipe via ffprobe. None se o
    arquivo não for um vídeo válido com stream de vídeo."""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height",
         "-show_entries", "format=duration", "-of", "json",
         str(arquivo)], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        st = d["streams"][0]
        return {"largura": int(st["width"]),
                "altura": int(st["height"]),
                "dur": float(d["format"]["duration"])}
    except Exception:
        return None


def baixar_video(url, destino):
    """Baixa o vídeo da matéria com teto de ~60 MB e valida com
    ffprobe. Devolve (caminho, meta) ou (None, None): qualquer
    problema (download, tamanho, arquivo inválido) vira 'sem
    clipe' e a produção segue com as fotos, sem travar."""
    limite = CLIPE_MAX_MB * 1024 * 1024
    total = 0
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r, \
                open(destino, "wb") as f:
            while True:
                pedaco = r.read(262144)
                if not pedaco:
                    break
                total += len(pedaco)
                if total > limite:
                    log(f"clipe passa de {CLIPE_MAX_MB} MB — "
                        "abandonado, seguindo com as fotos")
                    f.close()
                    destino.unlink(missing_ok=True)
                    return None, None
                f.write(pedaco)
    except Exception as e:
        log(f"download do clipe falhou: {e} — seguindo com as fotos")
        return None, None
    meta = _meta_video(destino)
    if not meta:
        log("clipe inválido (ffprobe não leu vídeo) — seguindo "
            "com as fotos")
        try:
            destino.unlink()
        except Exception:
            pass
        return None, None
    log(f"clipe pronto: {meta['largura']}x{meta['altura']}, "
        f"{meta['dur']:.1f}s, {total // 1048576} MB")
    return destino, meta


def _filtro_clipe(idx, i, frames, inicio, fx, fy, meta):
    """O visual da cena i a partir do vídeo da matéria: um corte
    MUDO de `frames` frames começando em `inicio` segundos (o
    áudio do clipe NUNCA entra — quem fala é a narração TTS).
    Enquadramento com a regra da casa: se o cover cortaria mais
    de 35% da largura (clipe largo 16:9 comendo os rostos das
    pontas), vai de fit sobre o fundo desfocado do próprio clipe;
    senão, cover com foco, como nas fotos."""
    seg = frames / FPS
    pre = (f"[{idx}:v]trim=start={inicio:.2f}:duration={seg:.3f},"
           "setpts=PTS-STARTPTS")
    if _corte_largura_cover(meta["largura"], meta["altura"]) > 0.35:
        return (
            f"{pre},split=2[cs{i}][cd{i}];"
            f"[cs{i}]scale=1080:1920:"
            "force_original_aspect_ratio=increase,crop=1080:1920,"
            f"gblur=sigma=50,fps={FPS},setsar=1,format=yuv420p,"
            f"trim=end_frame={frames}[bg{i}];"
            f"[cd{i}]scale=1080:1920:"
            "force_original_aspect_ratio=decrease,"
            f"fps={FPS},setsar=1,format=rgba,trim=end_frame={frames}"
            f"[fg{i}];"
            f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,"
            f"format=yuv420p[b{i}]")
    return (
        f"{pre},scale=2160:3840:force_original_aspect_ratio=increase,"
        f"crop=2160:3840:x='(in_w-2160)*{fx:.3f}':"
        f"y='(in_h-3840)*{fy:.3f}',fps={FPS},setsar=1,"
        # A cena sai em 1080x1920, como as cenas de foto (o concat
        # exige o mesmo tamanho em todos os trechos).
        f"format=yuv420p,trim=end_frame={frames},scale=1080:1920[b{i}]")


# ---------------------------------------------------------------------- TTS
def gerar_narracao(texto, saida, tentar_tts=True):
    """Narração com edge-tts (voz masculina). 3 tentativas.
    No --dry-run sem edge-tts, usa silêncio estimado (só pra testar)."""
    if tentar_tts:
        txt = saida.with_suffix(".txt")
        txt.write_text(texto, encoding="utf-8")
        for tentativa in (1, 2, 3):
            r = subprocess.run(
                [sys.executable, "-m", "edge_tts", "--voice", VOZ,
                 "--file", str(txt), "--write-media", str(saida)],
                capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and saida.exists() and saida.stat().st_size > 1000:
                log(f"narração pronta ({saida.stat().st_size // 1024} KB)")
                return True
            log(f"TTS tentativa {tentativa} falhou: {(r.stderr or '')[:200]}")
            import time
            time.sleep(20)
        return False
    # dry-run sem TTS: silêncio de ~24s (3 cenas de 8s)
    palavras = max(len(texto.split()), 60)
    dur = min(max(palavras / 2.6, 18), 40)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                        "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{dur:.1f}",
                        "-c:a", "libmp3lame", "-q:a", "4", str(saida)],
                       capture_output=True, text=True)
    return r.returncode == 0


def duracao_audio(arquivo):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", str(arquivo)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except Exception:
        return 24.0


# ------------------------------------------------------------- logo / texto
def logo_transparente():
    """Tira o fundo branco da logo (só o branco ligado à borda).
    Mesmo método do make_ending.py da casa, com numpy puro."""
    import numpy as np
    from PIL import Image
    out = WORK / "logo_transparent.png"
    if out.exists():
        return out
    arr = np.array(Image.open(LOGO).convert("RGBA"))
    rgb = arr[:, :, :3].astype(int)
    branco = (rgb[:, :, 0] > 240) & (rgb[:, :, 1] > 240) & (rgb[:, :, 2] > 240)
    masc = np.zeros_like(branco)
    masc[0, :] = branco[0, :]
    masc[-1, :] = branco[-1, :]
    masc[:, 0] = branco[:, 0]
    masc[:, -1] = branco[:, -1]
    while True:
        cresc = masc.copy()
        cresc[1:, :] |= masc[:-1, :]
        cresc[:-1, :] |= masc[1:, :]
        cresc[:, 1:] |= masc[:, :-1]
        cresc[:, :-1] |= masc[:, 1:]
        cresc &= branco
        if (cresc == masc).all():
            break
        masc = cresc
    alfa = arr[:, :, 3].copy()
    alfa[masc] = 0
    Image.fromarray(np.dstack([arr[:, :, :3], alfa]), "RGBA").save(out)
    return out


# Símbolos além de letras Latin-1, dígitos e pontuação ASCII que a
# DejaVu Sans (2.37, a do runner) desenha sem virar caixinha — conferidos
# um a um no cmap da fonte. É o que o padrão da casa usa em título/frase.
_SIMBOLOS_TELA = set("–—‘’‚“”„«»‹›…•·°ªº§©®™€£¥¢+×÷=<>≤≥±†‡‰′″")


def limpar_texto_tela(texto):
    """Normaliza QUALQUER texto que vai pra tela (título e frases de cena)
    pro conjunto que a DejaVu Sans desenha sem virar caixinha (□):

    - todo whitespace Unicode vira espaço comum — NBSP, espaço fino,
      U+2028 e o NEL (U+0085), que a IA às vezes usa como quebra de
      frase e que o textwrap ignora (ele só conhece whitespace ASCII);
      a fonte não tem U+0085, então ele viraria □ se chegasse à tela.
      (O □ no fim de TODA linha dos Reels de 2026-12-10 tinha outra
      causa, provada depois: o drawtext do ffmpeg 8.0.1 do runner
      desenha o próprio \\n como □ — a correção é o drawtext por
      linha de preparar_texto, não esta limpeza, que segue valendo
      pros caracteres que a fonte não desenha.);
    - caracteres de controle e de formato (Cc/Cf: ZWSP, BOM, word joiner,
      soft hyphen...) são REMOVIDOS;
    - letras Latin-1/Latin Extended, dígitos, acentos combinantes e a
      pontuação comum ficam; o que estiver fora da lista segura
      (ex.: emoji, que a DejaVu não desenha) é removido — na dúvida,
      sai o caractere, nunca entra a caixinha.
    A legenda do Telegram NÃO passa por aqui (lá o emoji é bem-vindo);
    isto é só pro texto desenhado no vídeo."""
    if not texto:
        return ""
    limpo = []
    for ch in unicodedata.normalize("NFC", str(texto)):
        codigo = ord(ch)
        if ch.isspace():
            limpo.append(" ")
        elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Cn"):
            continue  # controle/formato: fora, sem deixar rastro
        elif codigo < 0x250 or 0x300 <= codigo <= 0x36F \
                or ch in _SIMBOLOS_TELA:
            limpo.append(ch)
        # fora da lista segura: remove (na fonte viraria □)
    return re.sub(r" +", " ", "".join(limpo)).strip()


def preparar_texto(texto, caminho):
    """Quebra o texto (até 15 caracteres por linha) e prepara o bloco
    pra desenhar LINHA POR LINHA — devolve um dict com a geometria do
    padrão da casa (base do bloco a 500px da borda de baixo, linha
    branca 130px acima) e um arquivo de texto POR LINHA.

    Por que um drawtext por linha, e não um drawtext só com o texto
    multilinha? CAUSA RAIZ do □ provada em 2026-12-10: no ffmpeg
    8.0.1 do runner do GitHub (Ubuntu 26.04, harfbuzz 12.3.2 +
    freetype 2.14.2), o drawtext desenha o próprio caractere de
    quebra de linha (\\n) como .notdef (□) no fim de cada linha —
    com o texto 100% limpo, vindo de textfile= ou de text= (provado
    com renders lado a lado; nas builds antigas o mesmo arquivo sai
    limpo). A limpeza de caracteres (limpar_texto_tela) continua
    valendo pros caracteres que a fonte não tem (emoji etc.), mas
    contra o \\n desenhado não há limpeza possível: a saída é nunca
    deixar um \\n chegar ao drawtext. Cada linha vai sozinha, sem
    nenhum \\n no arquivo, e a caixa preta vira um drawbox à parte,
    medido com a PIL na mesma fonte (geometria conferida pixel a
    pixel contra o render do drawtext multilinha: caixa, passo de
    linha e centragem idênticos)."""
    import textwrap
    texto = limpar_texto_tela(texto)
    linhas = textwrap.wrap(texto, width=15, break_long_words=False,
                           break_on_hyphens=False) or ["OXENTE VISSE"]
    maior = max(len(l) for l in linhas)
    fs = 72 if maior <= 11 else 66 if maior <= 14 else 60 if maior <= 16 else 54
    altura = int(len(linhas) * fs * 1.15) + 56
    y_texto = 1920 - altura - 500
    # Passo de linha do drawtext na DejaVu (altura de linha da fonte:
    # 2384/2048 em ≈ 1,164 — medido no render: 70px exatos a fs=60).
    passo = round(fs * 1.164)
    try:
        from PIL import ImageFont
        fonte = ImageFont.truetype(FONT, fs)
        maior_px = max(fonte.getlength(l) for l in linhas)
    except Exception:
        maior_px = maior * fs * 0.60  # estimativa: nunca trava a produção
    arquivos = []
    for j, linha in enumerate(linhas):
        arq = caminho.with_name(f"{caminho.name}.{j}")
        arq.write_text(linha, encoding="utf-8")  # sem \n: ver docstring
        arquivos.append(arq)
    x_texto = (1080 - maior_px) / 2
    return {
        "fs": fs,
        "y_texto": y_texto,
        "y_linha": y_texto - 130,
        "arquivos": arquivos,
        "passo": passo,
        "x_texto": x_texto,
        # Caixa preta do bloco (antes era o box=1 do drawtext):
        "caixa_x": x_texto - 28,
        "caixa_y": y_texto - 28,
        "caixa_w": maior_px + 56,
        "caixa_h": (len(linhas) - 1) * passo + round(fs * 0.77) + 56,
    }


def dividir_roteiro(narracao, total):
    """Divide a narração em `total` trechos, cortando nas frases."""
    frases = [f.strip() for f in re.findall(r"[^.!?…]+[.!?…]*", narracao)
              if f.strip()]
    # Regra da frase completa: um resto final sem pontuação de fim de
    # frase é frase cortada no meio — descarta, não vira frase de cena.
    if frases and not re.search(r"[.!?…]$", frases[-1]):
        frases = frases[:-1]
    if not frases:
        return [narracao] + [""] * (total - 1)
    if len(frases) <= total:
        return frases + [""] * (total - len(frases))
    alvo = len(narracao) / total
    trechos, atual = [], ""
    for frase in frases:
        if atual and len(atual) + 1 + len(frase) > alvo and len(trechos) < total - 1:
            trechos.append(atual)
            atual = frase
        else:
            atual = f"{atual} {frase}".strip()
    if atual:
        trechos.append(atual)
    while len(trechos) < total:
        trechos.append("")
    return trechos[:total]


# -------------------------------------------------------------------- capa
CAPA_DUR = 2.5  # segundos da capa no abre do vídeo (dentro da cena 1)


def _logo_redonda(diametro):
    """A logo do sertão recortada redonda (RGBA), no diâmetro
    pedido — o mesmo recorte do esboço aprovado (fit + máscara
    circular sobre o logo.png)."""
    from PIL import Image, ImageDraw, ImageOps
    base = ImageOps.fit(Image.open(LOGO).convert("RGB"),
                        (diametro, diametro))
    masc = Image.new("L", (diametro, diametro), 0)
    ImageDraw.Draw(masc).ellipse([0, 0, diametro, diametro], fill=255)
    out = Image.new("RGBA", (diametro, diametro), (0, 0, 0, 0))
    out.paste(base, (0, 0), masc)
    return out


def _quebrar_largura(desenho, texto, fonte, largura_max):
    """Quebra o texto em linhas pela LARGURA em pixels (medida na
    própria fonte), sem partir palavra."""
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = f"{atual} {palavra}".strip()
        if desenho.textlength(teste, font=fonte) <= largura_max or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def _celula_capa(img, cw, ch):
    """Encaixa a foto numa célula da capa: cover com foco a 30% do
    topo (onde ficam os rostos), como no esboço aprovado. Só vai
    de fit (foto inteira sobre o fundo desfocado dela mesma)
    quando o cover cortaria mais de 35% da ALTURA da foto — foto
    em pé demais, em que o cover comeria cabeça/queixo. Foto larga
    é cover mesmo: o corte é nas laterais e o rosto fica."""
    from PIL import Image, ImageFilter, ImageOps
    iw, ih = img.size
    esc = max(cw / iw, ch / ih)
    corte_v = 1 - (ch / esc) / ih
    if corte_v > 0.35:
        fundo = ImageOps.fit(img, (cw, ch))
        fundo = fundo.filter(ImageFilter.GaussianBlur(40))
        frente = img.copy()
        frente.thumbnail((cw, ch), Image.LANCZOS)
        fundo.paste(frente, ((cw - frente.width) // 2,
                             (ch - frente.height) // 2))
        return fundo
    r = img.resize((round(iw * esc), round(ih * esc)), Image.LANCZOS)
    x = (r.width - cw) // 2
    y = int((r.height - ch) * 0.30)
    return r.crop((x, y, x + cw, y + ch))


def gerar_capa(titulo, fotos, saida):
    """Monta a capa no modelo 'cartão expandido' (1080x1920, PIL —
    desenho determinístico, igual ao carrossel da casa), aprovado
    pelo Rangel em 2026-12-10: fundo branco; cabeçalho do cartão
    (logo redonda 120px, 'Oxente Visse', '@oxentevisse.br'); o
    título da matéria em preto; as 2 primeiras fotos lado a lado
    expandidas até y=1770, com a logo de 180px (anel branco)
    carimbada no centro da costura; e a faixa branca de 150px com
    o texto 'SUA LOGO AQUI' (espaço de logo de anunciante, nome
    literal dele). Devolve o caminho da capa ou None: sem 2 fotos
    DISTINTAS utilizáveis (a lista de fotos é completada com
    repetições da foto 1, e repetida não conta), com título longo
    demais ou em qualquer erro, o vídeo sai SEM a capa nova e a
    produção nunca trava por causa dela."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        # Só foto REAL da própria matéria (a mesma regra dura das
        # cenas): repetida não conta, e sem 2 distintas não há capa.
        distintas = _fotos_distintas(fotos)
        if len(distintas) < 2:
            log("capa nova pulada: menos de 2 fotos distintas "
                "utilizáveis")
            return None
        tela = Image.new("RGB", (1080, 1920), (255, 255, 255))
        d = ImageDraw.Draw(tela)
        f_nome = ImageFont.truetype(FONT, 62)
        try:
            f_user = ImageFont.truetype(FONT_REG, 40)
        except Exception:
            f_user = f_nome
        logo120 = _logo_redonda(120)
        tela.paste(logo120, (45, 48), logo120)
        d.text((185, 52), "Oxente Visse", font=f_nome, fill=(0, 0, 0))
        d.text((187, 128), "@oxentevisse.br", font=f_user,
               fill=(110, 110, 110))
        # Título: o MESMO do post, bold preto, quebra por largura.
        texto = limpar_texto_tela(titulo)
        fs, f_tit, linhas = 63, None, []
        for fs in (63, 57, 51):
            f_tit = ImageFont.truetype(FONT, fs)
            linhas = _quebrar_largura(d, texto, f_tit, 990)
            if len(linhas) <= 8:
                break
        passo = round(fs * 76 / 63)
        y = 215
        for ln in linhas:
            d.text((45, y), ln, font=f_tit, fill=(0, 0, 0))
            y += passo
        topo = y + 18
        base_fotos = 1770
        if base_fotos - topo < 300:
            log("capa nova pulada: título longo demais, sem área "
                "pras fotos")
            return None
        alt = base_fotos - topo
        for i, arq in enumerate(distintas[:2]):
            img = Image.open(arq).convert("RGB")
            tela.paste(_celula_capa(img, 540, alt), (i * 540, topo))
        d.rectangle([537, topo, 543, base_fotos], fill=(255, 255, 255))
        cy = topo + alt // 2
        d.ellipse([540 - 100, cy - 100, 540 + 100, cy + 100],
                  fill=(255, 255, 255))
        logo180 = _logo_redonda(180)
        tela.paste(logo180, (540 - 90, cy - 90), logo180)
        # Faixa branca do anunciante: só o texto, centralizado.
        f_faixa = ImageFont.truetype(FONT, 46)
        faixa = "SUA LOGO AQUI"
        bb = d.textbbox((0, 0), faixa, font=f_faixa)
        fx = (1080 - (bb[2] - bb[0])) // 2 - bb[0]
        fy = 1770 + (150 - (bb[3] - bb[1])) // 2 - bb[1]
        d.text((fx, fy), faixa, font=f_faixa, fill=(60, 60, 60))
        tela.save(saida, "PNG")
        log(f"capa nova pronta: {saida}")
        return saida
    except Exception as e:
        log(f"capa nova falhou ({e}) — vídeo sai sem ela")
        return None


# ------------------------------------------------------------------ render
def _corte_largura_cover(largura, altura):
    """Fração da LARGURA que o cover (preencher 1080x1920 cortando)
    perderia de uma foto largura x altura. Foto em pé ou no formato
    do vídeo não perde nada de largura (o corte é na altura)."""
    if not largura or not altura:
        return 0.0
    aspecto = largura / altura
    alvo = 1080 / 1920
    if aspecto <= alvo:
        return 0.0
    return 1 - alvo / aspecto


def renderizar(fotos, audio, titulo, narracao, saida, capa=None,
               clipe=None, clipe_meta=None):
    """Monta o Reel 1080x1920. Filtros copiados do render_reel.py da casa
    (zoompan 1,00 -> 1,07) e do build_reel_v8.sh (logo, título, final).
    Com `capa` (a imagem do cartão expandido), o vídeo ABRE com ela:
    a capa é o visual dos primeiros ~2,5s da cena 1 (a narração da
    cena 1 toca por cima) e o visual da cena 1 entra pelo restante —
    duração total e sincronia narração↔cenas não mudam.
    Com `clipe` (o vídeo da própria matéria), TODAS as cenas usam
    cortes MUDOS dele em vez das fotos — o áudio original do clipe
    nunca entra, quem fala é a narração TTS (regra da casa)."""
    dur_total = duracao_audio(audio)
    n = len(fotos)
    dur_cena = dur_total / n
    logo = logo_transparente()
    if clipe and not clipe_meta:
        log("clipe sem metadados — ignorando o clipe")
        clipe = None
    capa_frames = 0
    if capa:
        # A capa mora DENTRO da cena 1: ela toma os primeiros frames
        # e a foto da cena 1 fica com o resto (total da cena intacto).
        capa_frames = min(round(CAPA_DUR * FPS),
                          max(1, round(dur_cena * FPS)) - 1)
        if capa_frames < 1:
            capa_frames = 0
    # Índice da entrada do clipe no ffmpeg: depois de fotos, áudio,
    # encerramento, silêncio, logo e (se houver) capa.
    idx_clipe = None
    if clipe:
        idx_clipe = n + 4 + (1 if capa_frames else 0)
    trechos = dividir_roteiro(narracao, n)
    textos = [titulo] + [(trechos[i] or titulo) for i in range(1, n)]

    partes = [f"[{n + 3}:v]scale=200:200,split={n}"
              + "".join(f"[lg{i}]" for i in range(n))]
    for i, foto in enumerate(fotos):
        frames = max(1, round(dur_cena * FPS))
        if i == 0 and capa_frames:
            frames = max(1, frames - capa_frames)
        tf = WORK / f"_txt_{i + 1}.txt"
        prep = preparar_texto(textos[i], tf)
        fs, y_texto, y_linha = prep["fs"], prep["y_texto"], prep["y_linha"]
        fx, fy = [(0.50, 0.38), (0.35, 0.30), (0.65, 0.45)][i % 3]
        try:
            from PIL import Image as _Img
            with _Img.open(foto) as _im:
                _fw, _fh = _im.size
        except Exception:
            _fw = _fh = 0
        if clipe:
            # Cena com corte do vídeo da matéria: cada cena pega um
            # trecho novo do clipe (a cena 1 começa depois da capa).
            inicio = i * dur_cena + (capa_frames / FPS if i == 0
                                     else 0.0)
            base = _filtro_clipe(idx_clipe, i, frames, inicio, fx, fy,
                                 clipe_meta)
        elif _corte_largura_cover(_fw, _fh) > 0.35:
            # Foto larga demais pro cover: cortaria mais de ~35% da
            # largura e comeria os rostos das pontas (regra da casa:
            # rosto sempre inteiro, com margem). Vai de ENCAIXE: a foto
            # inteira, 100% visível e parada, sobre o fundo desfocado
            # dela mesma ampliada — o zoom lento continua, no fundo.
            base = (
                f"[{i}:v]split=2[fgb{i}][fgg{i}];"
                f"[fgg{i}]scale=2160:3840:"
                "force_original_aspect_ratio=increase,crop=2160:3840,"
                "gblur=sigma=50,"
                f"zoompan=z='1+{ZOOM_FIM}*on/{frames}'"
                ":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s=1080x1920:fps={FPS},setsar=1,"
                f"format=yuv420p[bg{i}];"
                f"[fgb{i}]scale=1080:1920:"
                "force_original_aspect_ratio=decrease,setsar=1,"
                f"format=rgba[fgi{i}];"
                f"[bg{i}][fgi{i}]overlay=(W-w)/2:(H-h)/2,"
                f"format=yuv420p[b{i}]")
        else:
            base = (
                f"[{i}:v]"
                "scale=2160:3840:force_original_aspect_ratio=increase,"
                f"crop=2160:3840:x='(in_w-2160)*{fx:.3f}':y='(in_h-3840)*{fy:.3f}',"
                f"zoompan=z='1+{ZOOM_FIM}*on/{frames}'"
                ":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s=1080x1920:fps={FPS},setsar=1,format=yuv420p"
                f"[b{i}]")
        partes.append(
            base + ";"
            f"[b{i}][lg{i}]overlay=x=W-w-40:y=40:shortest=1,"
            # Linha branca: x=0 (560px a partir da borda esquerda) —
            # é o padrão do render_reel.py, o renderizador de
            # referência dos Reels feitos aqui (conferido no vídeo
            # pronto dele). NÃO "corrigir" pra centrada sem falar
            # com o dono: a igualdade com a referência é o combinado.
            f"drawbox=x=0:y={y_linha}:w=560:h=6:color=white:t=fill,"
            # Caixa preta do bloco como drawbox próprio e UM drawtext
            # POR LINHA (arquivo de uma linha só, sem \n) — no ffmpeg
            # 8.0.1 do runner o drawtext multilinha desenha o \n como
            # □ no fim de cada linha. Ver preparar_texto().
            f"drawbox=x={prep['caixa_x']:.1f}:y={prep['caixa_y']}"
            f":w={prep['caixa_w']:.1f}:h={prep['caixa_h']}"
            f":color=black@0.55:t=fill,"
            + ",".join(
                f"drawtext=fontfile={FONT}:textfile={arq}"
                f":fontsize={fs}:fontcolor=white:borderw=3:bordercolor=black"
                f":x={prep['x_texto']:.1f}"
                f":y={y_texto + j * prep['passo']}"
                for j, arq in enumerate(prep["arquivos"]))
            + f"[v{i}]")
    partes.append(
        f"[{n + 1}:v]scale=1080:1920:"
        "force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,"
        f"fps={FPS},format=yuv420p[vf]")
    if capa_frames:
        # A capa é a ÚLTIMA entrada (índice n+4, depois da logo):
        # imagem parada, exatamente capa_frames frames.
        partes.append(
            f"[{n + 4}:v]scale=1080:1920:"
            "force_original_aspect_ratio=increase,crop=1080:1920,"
            f"setsar=1,fps={FPS},format=yuv420p,"
            f"trim=end_frame={capa_frames},setpts=PTS-STARTPTS[vcapa]")
    videos = "".join(f"[v{i}]" for i in range(n))
    if capa_frames:
        videos = "[vcapa]" + videos
        partes.append(f"{videos}concat=n={n + 1}:v=1:a=0[vimg]")
    else:
        partes.append(f"{videos}concat=n={n}:v=1:a=0[vimg]")
    partes.append(f"[{n}:a]aresample=48000,asetpts=N/SR/TB[a0]")
    partes.append(f"[{n + 2}:a]aresample=48000,asetpts=N/SR/TB[a1]")
    partes.append("[vimg][a0][vf][a1]concat=n=2:v=1:a=1[v][a]")
    filtro = ";".join(partes)

    cmd = ["ffmpeg", "-y"]
    for foto in fotos:
        cmd += ["-i", str(foto)]
    cmd += ["-i", str(audio)]
    cmd += ["-loop", "1", "-t", "4", "-i", str(FINAL)]
    cmd += ["-f", "lavfi", "-t", "4",
            "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    cmd += ["-loop", "1", "-t", f"{dur_total:.3f}", "-i", str(logo)]
    if capa_frames:
        cmd += ["-loop", "1", "-t", f"{capa_frames / FPS:.3f}",
                "-i", str(capa)]
    if clipe:
        # Em loop infinito: clipe curto cobre qualquer duração de
        # cena via os trim por cena. Só o vídeo entra (nunca o áudio).
        cmd += ["-stream_loop", "-1", "-i", str(clipe)]
    cmd += ["-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
            str(saida)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        log("ffmpeg falhou:\n" + (r.stderr or "")[-1500:])
        return False
    log(f"vídeo pronto: {saida} ({dur_total + 4:.1f}s)")
    return True


# --------------------------------------------------------------- Telegram
def _telegram_json(metodo, payload):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{metodo}",
        data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:
        log(f"Telegram {metodo} falhou: {e}")
        return False


def _enviar_foto(foto):
    """Manda UMA foto SOZINHA (sendPhoto) — é assim que a capa vai,
    na mensagem dela. True se o Telegram aceitou."""
    import io
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return False
    limite = "---------------------------" + hashlib.md5(
        os.urandom(16)).hexdigest()
    corpo = io.BytesIO()
    corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                f'name="chat_id"\r\n\r\n{chat}\r\n'.encode())
    corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                f'name="photo"; filename="capa.png"\r\n'
                f"Content-Type: image/png\r\n\r\n".encode())
    corpo.write(Path(foto).read_bytes())
    corpo.write(f"\r\n--{limite}--\r\n".encode())
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendPhoto",
        data=corpo.getvalue(), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:
        log(f"Telegram sendPhoto falhou: {e}")
        return False


def enviar_telegram(video, legenda, capa=None, titulo=None,
                    origem=None):
    """Ordem da entrega, cada um na sua mensagem: 1º a CAPA (se
    houver), 2º o vídeo SOZINHO, 3º a legenda SOZINHA. Se a capa
    falhar no envio, vídeo e legenda seguem normalmente.

    Entrega da VIGIA (origem="vigia-central" — adendo do Rangel
    de 2026-12-10 16:29): post vindo da Central Reality é tempo
    real, então a sequência ganha a MENSAGEM DE URGÊNCIA na
    frente — 4 mensagens: urgência, capa (o pôster), vídeo e
    legenda. As outras origens (normal, BUSCAR e o link manual)
    seguem com as 3 mensagens de sempre."""
    import io
    import mimetypes
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        log("sem TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID — não enviado")
        return False
    if origem == "vigia-central":
        aviso = ("🚨 URGENTE — CENTRAL REALITY AGORA\n\n"
                 + (titulo or "") + "\n\npost completo a seguir")
        if _telegram_json("sendMessage",
                          {"chat_id": chat, "text": aviso}):
            log("mensagem de urgência entregue no Telegram")
        else:
            log("mensagem de urgência NÃO foi — capa, vídeo e "
                "legenda seguem normalmente")
    if capa:
        if _enviar_foto(capa):
            log("capa entregue no Telegram")
        else:
            log("capa NÃO foi enviada — vídeo e legenda seguem "
                "normalmente")
    limite = "---------------------------" + hashlib.md5(
        os.urandom(16)).hexdigest()
    corpo = io.BytesIO()
    for nome, valor in [("chat_id", chat), ("supports_streaming", "true")]:
        corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                    f'name="{nome}"\r\n\r\n{valor}\r\n'.encode())
    dados = video.read_bytes()
    corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                f'name="video"; filename="reel.mp4"\r\n'
                f"Content-Type: video/mp4\r\n\r\n".encode())
    corpo.write(dados)
    corpo.write(f"\r\n--{limite}--\r\n".encode())
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendVideo",
        data=corpo.getvalue(), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            ok_video = json.loads(r.read()).get("ok", False)
    except Exception as e:
        log(f"Telegram sendVideo falhou: {e}")
        return False
    if not ok_video:
        log("Telegram recusou o vídeo")
        return False
    log("vídeo entregue no Telegram")
    if _telegram_json("sendMessage", {"chat_id": chat, "text": legenda}):
        log("legenda entregue no Telegram")
        return True
    log("vídeo foi, mas a legenda falhou — reenvie a legenda do artefato")
    return False


# ------------------------------------------------- modo FONTE (post do X)
# O dono cola o link de um post do X no bot (ex.: um post da
# Central Reality) e o bot despacha o workflow com FONTE_URL.
# O X não deixa ler o post direto daqui, então a resolução usa
# ESPELHOS PÚBLICOS do X — é a forma programática dos "sites que
# baixam vídeos e imagens do X" que o Rangel conhece (nota dele
# de 2026-12-10 16:22): as APIs devolvem o JSON do post com o
# texto, o nome da conta e os links DIRETOS das fotos/vídeo.
# Ordem das vias: api.vxtwitter.com → api.fxtwitter.com →
# og:tags do fixupx.com. Os sites baixadores clássicos
# (ssstwitter, twitsave) foram avaliados como terceira via e NÃO
# têm endpoint estável parseável: a página de resultado é montada
# por JavaScript e o HTML cru não traz nenhum link direto de
# mídia (conferido no twitsave em 2026-12-10) — por isso a
# terceira via é o fixupx, que responde HTML com og:tags.
RE_POST_X = re.compile(
    r"(?:x\.com|twitter\.com)/([A-Za-z0-9_]+)/status/(\d+)", re.I)


def _foto_orig(url):
    """Foto do X no tamanho ORIGINAL: pbs.twimg.com com
    name=orig — sem isso, o espelho devolve a versão média e o
    portão de tamanho barra a foto boa."""
    if "pbs.twimg.com" not in url:
        return url
    base, _, frag = url.partition("#")
    if "?" in base:
        base = (re.sub(r"name=[^&]*", "name=orig", base)
                if "name=" in base else base + "&name=orig")
    else:
        base += "?name=orig"
    return base + ("#" + frag if frag else "")


def _partes_post_x(url):
    """(usuário, id, url_canônica) de um link de post do X —
    a canônica é sempre x.com/<user>/status/<id>, sem nenhum
    parâmetro de tracking. None se não for link de post."""
    m = RE_POST_X.search(url or "")
    if not m:
        return None
    return (m.group(1), m.group(2),
            f"https://x.com/{m.group(1)}/status/{m.group(2)}")


def _resolver_vxtwitter(usuario, sid):
    raw = baixar(f"https://api.vxtwitter.com/{usuario}/status/{sid}",
                 timeout=25)
    if not raw:
        return None
    try:
        d = json.loads(raw)
    except Exception:
        return None
    texto = (d.get("text") or "").strip()
    nome = (d.get("user_name") or "").strip()
    if not texto or not nome:
        return None
    fotos, video = [], None
    for md in d.get("media_extended") or []:
        u = (md.get("url") or "").strip()
        tipo = (md.get("type") or "").lower()
        if not u:
            continue
        if tipo == "image":
            fotos.append(_foto_orig(u))
        elif tipo in ("video", "gif") and video is None:
            video = u
    if not fotos and video is None:
        for u in d.get("mediaURLs") or []:
            caminho = u.split("?")[0].lower()
            if caminho.endswith((".mp4", ".webm", ".mov", ".m4v")):
                video = video or u
            else:
                fotos.append(_foto_orig(u))
    return {"texto": texto, "nome": nome,
            "arroba": d.get("user_screen_name") or usuario,
            "fotos": list(dict.fromkeys(fotos)), "video": video}


def _resolver_fxtwitter(usuario, sid):
    raw = baixar(f"https://api.fxtwitter.com/{usuario}/status/{sid}",
                 timeout=25)
    if not raw:
        return None
    try:
        d = json.loads(raw)
    except Exception:
        return None
    tw = d.get("tweet") or {}
    autor = tw.get("author") or {}
    texto = (tw.get("text") or "").strip()
    nome = (autor.get("name") or "").strip()
    if not texto or not nome:
        return None
    media = tw.get("media") or {}
    fotos = [_foto_orig(p["url"]) for p in media.get("photos") or []
             if p.get("url")]
    video = None
    for v in media.get("videos") or []:
        if v.get("url"):
            video = v["url"]
            break
    return {"texto": texto, "nome": nome,
            "arroba": autor.get("screen_name") or usuario,
            "fotos": list(dict.fromkeys(fotos)), "video": video}


def _resolver_fixupx(usuario, sid):
    """Terceira via: as og:tags da página do fixupx. og:title traz
    "Nome (@conta)", og:description traz o texto do post e
    og:image/og:video trazem a mídia. Num post com várias fotos, o
    og:image é o MOSAICO do post (a grade com as fotos dele) —
    mídia do próprio post, entra como foto única (sem capa)."""
    raw = baixar(f"https://fixupx.com/{usuario}/status/{sid}",
                 timeout=25)
    if not raw:
        return None
    pagina = raw.decode("utf-8", "ignore")

    def og(prop):
        m = re.search(
            rf'<meta[^>]+property="og:{re.escape(prop)}"'
            rf'[^>]+content="([^"]*)"', pagina, re.I)
        return html.unescape(m.group(1)).strip() if m else ""

    texto = og("description")
    nome, arroba = "", usuario
    m = re.match(r"^(.*?)\s*\(@([A-Za-z0-9_]+)\)", og("title"))
    if m:
        nome, arroba = m.group(1).strip(), m.group(2)
    if not texto or not nome:
        return None
    fotos = []
    img = og("image")
    if img and "profile_images" not in img:
        fotos.append(img)
    video = og("video") or og("video:url") or None
    return {"texto": texto, "nome": nome, "arroba": arroba,
            "fotos": fotos, "video": video}


def resolver_post_x(url):
    """Resolve o post do X tentando as vias em ordem e registra
    no log QUAL via resolveu. Devolve o dict do post {id, usuario,
    link, texto, nome, arroba, fotos, video, via} ou None."""
    partes = _partes_post_x(url)
    if not partes:
        log(f"FONTE: link não é de um post do X: {(url or '')[:80]}")
        return None
    usuario, sid, canonica = partes
    for via, fn in (("vxtwitter", _resolver_vxtwitter),
                    ("fxtwitter", _resolver_fxtwitter),
                    ("fixupx (og:tags)", _resolver_fixupx)):
        try:
            post = fn(usuario, sid)
        except Exception as e:
            log(f"FONTE: a via {via} quebrou: {e}")
            post = None
        if post:
            post.update({"id": sid, "usuario": usuario,
                         "link": canonica, "via": via})
            log(f"FONTE: post resolvido pela via {via}: "
                f"@{post['arroba']} ({post['nome']}), "
                f"{len(post['fotos'])} foto(s)"
                + (", com vídeo direto" if post["video"] else ""))
            return post
        log(f"FONTE: a via {via} não resolveu o post {sid}")
    return None


def _item_do_post_x(post):
    """Monta o candidato da fábrica a partir do post do X já
    resolvido: o texto do post é a matéria-prima (título/resumo),
    as fotos são as do próprio post e a Fonte é o nome da conta,
    fixada. Hashtags cruas do X (#BBB27) perdem o '#' — dentro
    da legenda elas estouram a régua de exatamente-5-hashtags
    da casa (a palavra fica; a narração já tratava assim via
    texto_para_fala). Vale pro link manual (FONTE_URL) e pra
    fila da vigia — o caminho é um só."""
    texto_item = re.sub(r"#(\w+)", r"\1", post["texto"])
    titulo_item = texto_item[:110]
    if len(texto_item) > 110:  # corta em fronteira de palavra
        titulo_item = titulo_item.rsplit(" ", 1)[0]
    item = {"titulo": titulo_item.rstrip(),
            "link": post["link"],
            "resumo": texto_item,
            "data": "",
            "imagens": post["fotos"],
            "fonte": post["nome"],
            "fonte_fixa": True,
            "chave": "x:" + post["id"]}
    if post["video"]:
        item["video_direto"] = post["video"]
    return item


def _avisar_fonte(url, texto):
    """Aviso curto no Telegram sobre o post do X pedido — pra
    ele não ficar esperando no vazio quando o post não sai.
    (Sucesso não avisa: a entrega É o post.) Usa as mesmas
    credenciais de envio da entrega normal."""
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not chat:
        log("sem TELEGRAM_CHAT_ID — aviso da FONTE não enviado")
        return
    _telegram_json("sendMessage", {"chat_id": chat, "text": texto})


# ------------------------------------------- FUNÇÃO BBB24H (Central Reality)
# (Rangel, 2026-12-10 17:46 — "A FUNÇÃO DA CENTRAL DO BBB VAI COPIA
# TUDO DA PÁGINA E POSTA"): SÓ pros posts da Central Reality (handle
# centralreality), no modo FONTE e no consumo da fila da vigia — o
# resto da fábrica NÃO muda. A mídia é integral (fotos e vídeo do
# próprio post, como hoje; foto de IA nunca; portão de tamanho
# continua valendo; sem foto aproveitável, a completação com fotos
# REAIS da web — a exceção aprovada — vale aqui também, porque o
# caminho é o mesmo do modo FONTE). O que muda é a LEGENDA, em 3
# modos (env LEGENDA_CENTRAL):
#   "nova"   (PADRÃO pra post sem vídeo): compreender o POST e criar
#            legenda nova no padrão da casa — é o comportamento atual.
#   "video"  (PADRÃO pra post com vídeo): compreender o VÍDEO e criar
#            a legenda sobre o que acontece nele — frames do vídeo +
#            texto do post vão pra IA; se a compreensão falhar, cai
#            pra "nova", com log.
#   "copiar" (SÓ por escolha explícita dele): a legenda é o texto
#            ORIGINAL do post copiado e colado — sem reescrita de IA
#            (só a limpeza editorial), + Fonte: + pergunta + 5
#            hashtags. A trava final vale pros 3 modos.
# Padrão automático (env vazia ou inválida): post com vídeo →
# "video"; post só de texto/foto → "nova". "copiar" nunca é
# automático.
MODOS_LEGENDA_CENTRAL = ("nova", "video", "copiar")
FRAMES_VIDEO_MAX = 8  # frames distribuídos que a IA "vê" do vídeo


def modo_legenda_central(post):
    """O modo de legenda da BBB24H pra ESTE post (ver o bloco acima).
    Env LEGENDA_CENTRAL com um dos 3 modos vale; vazia ou inválida
    usa o padrão automático (vídeo → "video", resto → "nova")."""
    pedido = os.environ.get("LEGENDA_CENTRAL", "").strip().lower()
    if pedido in MODOS_LEGENDA_CENTRAL:
        return pedido
    if pedido:
        log(f"LEGENDA_CENTRAL inválido: {pedido!r} — usando o padrão "
            "automático")
    return "video" if post.get("video") else "nova"


def montar_legenda_copiada(item):
    """Legenda do modo "copiar" da BBB24H: o texto ORIGINAL do post
    do X, copiado e colado — sem reescrita de IA. Só entram a
    limpeza editorial de sempre (créditos de foto e propaganda da
    fonte saem) e o enquadramento da casa (título com emojis,
    PARA TUDO! OXENTE!, Fonte: da conta, pergunta final e
    exatamente 5 hashtags). Links crus do post (t.co etc.) saem —
    a legenda da casa nunca manda o leitor pro site da fonte.
    Devolve None se a limpeza esvaziar o corpo — aí o candidato
    é pulado, não remendado."""
    titulo = item["titulo"].strip().upper()
    emoji = EMOJI_PADRAO
    for chave, e in EMOJIS_TITULO:
        if chave in titulo.lower():
            emoji = e
            break
    corpo = limpar_texto_editorial(item.get("resumo", "") or "")
    corpo = re.sub(r"https?://\S+", "", corpo)
    corpo = re.sub(r"(?i)(leia mais|saiba mais|confira).*$", "",
                   corpo).strip()
    corpo = re.sub(r"[ \t]+", " ", corpo)
    corpo = re.sub(r"\n{3,}", "\n\n", corpo).strip()
    if len(corpo) < 60:
        return None
    pergunta = "O que você achou dessa? Comenta aqui embaixo! 👇🔥"
    return (f"{emoji} {titulo} {emoji}\n\nPARA TUDO! OXENTE! 😱\n\n"
            f"{corpo}\n\nFonte: {item['fonte']}\n\n{pergunta}\n\n"
            + " ".join(montar_hashtags(item["titulo"], item["fonte"])))


def extrair_frames_video(url_video, destino_dir,
                         max_frames=FRAMES_VIDEO_MAX):
    """Baixa o vídeo do post (mesmo teto de 60 MB de baixar_video)
    e extrai até `max_frames` frames distribuídos por toda a
    duração (JPEG 480px de largura), pra IA compreender o que
    acontece no vídeo. Devolve (frames, arquivo_video): frames é
    a lista de caminhos (vazia se qualquer passo falhar) e
    arquivo_video é o vídeo baixado (ou None). Falhar aqui NUNCA
    trava a produção: o modo "video" cai pra "nova" com log, e o
    vídeo baixado é reaproveitado como clipe da produção (item
    "_video_arquivo") pra não baixar duas vezes."""
    destino = Path(destino_dir)
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / "video_post.mp4"
    caminho, meta = baixar_video(url_video, arquivo)
    if caminho is None or not meta or meta["dur"] <= 0:
        return [], None
    pasta_frames = destino / "frames_video"
    for velho in pasta_frames.glob("frame*.jpg"):
        velho.unlink(missing_ok=True)
    pasta_frames.mkdir(parents=True, exist_ok=True)
    intervalo = max(meta["dur"] / max_frames, 0.5)
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(caminho),
         "-vf", f"fps=1/{intervalo:.2f},scale=480:-1",
         "-q:v", "4", str(pasta_frames / "frame%02d.jpg")],
        capture_output=True, text=True)
    if r.returncode != 0:
        log(f"frames do vídeo: ffmpeg falhou — {r.stderr[:120]}")
        return [], caminho
    frames = sorted(pasta_frames.glob("frame*.jpg"))[:max_frames]
    log(f"frames do vídeo: {len(frames)} frame(s) extraídos "
        f"de {meta['dur']:.1f}s")
    return frames, caminho


def _prompt_video(item):
    """O prompt da compreensão do VÍDEO (modo "video" da BBB24H):
    o MESMO contrato JSON da casa (titulo/narracao/legenda/pergunta/
    hashtags), mas a narração e a legenda descrevem O QUE ACONTECE
    NO VÍDEO — os frames chegam em ordem, e o texto do post é só
    o contexto do que o vídeo mostra."""
    texto_post = limpar_texto_editorial(item.get("resumo", "") or "")
    return (
        "Você é o roteirista da página de fofocas e notícias "
        "'Oxente Visse'.\n"
        "Abaixo estão FRAMES de um vídeo (em ordem, do começo ao "
        "fim) e o texto do post que publicou esse vídeo. ASSISTA ao "
        "vídeo pelos frames e DESCREVA O QUE ACONTECE NELE: quem "
        "aparece, o que fazem, o que muda de cena em cena.\n\n"
        f"Texto do post: {texto_post[:500]}\n\n"
        "Responda SÓ com este JSON, sem nenhum texto fora dele:\n"
        '{"indice": 1,\n'
        ' "titulo": "<manchete curta, em MAIÚSCULAS, sem emoji>",\n'
        ' "narracao": "<texto da narração, 90 a 130 palavras, SOBRE '
        'O QUE ACONTECE NO VÍDEO. Comece com o tema UMA SÓ VEZ '
        "(nunca escreva 'o tema é'), depois escreva exatamente "
        'PARA TUDO! OXENTE! e então o que acontece no vídeo, sem '
        'repetir o tema. Escreva números por extenso.>",\n'
        ' "legenda": "<legenda completa do post, em português, com '
        'emojis: primeira linha o título com emojis, linha em '
        'branco, a frase PARA TUDO! OXENTE!, linha em branco, a '
        'história COMPLETA do que acontece no vídeo em 3 ou 4 '
        'parágrafos curtos (o leitor entende tudo sem sair do '
        'post), linha em branco, a linha Fonte: com o nome '
        f"'{item['fonte']}'. A legenda TERMINA na linha Fonte: — "
        'NÃO escreva a pergunta aqui dentro; a pergunta vai SÓ no '
        "campo pergunta, separado. NÃO escreva hashtags aqui e "
        'NUNCA mande o leitor pro site da fonte.>",\n'
        ' "pergunta": "<pergunta curta pra gerar comentário>",\n'
        ' "hashtags": ["#OxenteVisse", "#tag2", "#tag3", "#tag4", "#tag5"]}\n'
        "Regras das hashtags: exatamente 5, a primeira é #OxenteVisse, "
        "as outras 4 tiradas do assunto (nomes, lugar, tema).")


def chamar_gemini_video(item, frames):
    """Compreensão do VÍDEO (modo "video" da BBB24H): manda os
    frames + o prompt ao Gemini (mesma cadeia de modelos do texto)
    e devolve o pacote da casa ou None. Cota esgotada (429) marca
    o Gemini como esgotado e devolve None — quem chama cai pra
    "nova" (que usa o Groq como plano B). Qualquer outra falha
    tenta o próximo modelo da cadeia, como no texto."""
    global _GEMINI_ESGOTADO
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if not chave:
        log("sem GEMINI_API_KEY: compreensão do vídeo impossível")
        return None
    if _GEMINI_ESGOTADO:
        log("Gemini esgotado — compreensão do vídeo pulada")
        return None
    partes = [{"text": _prompt_video(item)}]
    for f in frames:
        try:
            dados_b64 = base64.b64encode(
                Path(f).read_bytes()).decode("ascii")
        except Exception:
            continue
        partes.append({"inlineData": {"mimeType": "image/jpeg",
                                      "data": dados_b64}})
    if len(partes) < 2:
        log("compreensão do vídeo: nenhum frame legível")
        return None
    corpo = {"contents": [{"parts": partes}]}
    for modelo in MODELOS_GEMINI:
        req = urllib.request.Request(
            GEMINI_URL_BASE + modelo + ":generateContent",
            data=json.dumps(corpo).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": chave})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                resp = json.loads(r.read())
            texto = resp["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            if _erro_de_cota(e):
                _GEMINI_ESGOTADO = True
                log("cota diária do Gemini esgotada na compreensão "
                    "do vídeo — caindo pra 'nova' (Groq é o plano B)")
                return None
            log(f"Gemini/{modelo} (vídeo) falhou: {e} — tentando o "
                "próximo modelo")
            continue
        pacote = _interpretar_pacote(texto, "Gemini (vídeo)")
        if pacote:
            log("legenda e narração geradas a partir do VÍDEO "
                "(BBB24H)")
        return pacote
    log("Gemini falhou em todos os modelos na compreensão do vídeo")
    return None


def pacote_central(item, post):
    """O pacote de IA (ou None) de UM post do X segundo o modo de
    legenda da BBB24H — e grava o modo efetivo no item
    ("modo_legenda"), que produzir_tentativa lê. "copiar" não chama
    IA nenhuma; "video" compreende o vídeo e, se falhar, cai pra
    "nova" (o comportamento atual); "nova" é o comportamento atual.
    Devolve (pacote_ia_ou_None, modo_efetivo). Vale pro link manual
    (FONTE_URL) e pra fila da vigia — o caminho é um só."""
    modo = modo_legenda_central(post)
    item["modo_legenda"] = modo
    if modo == "copiar":
        log("BBB24H: modo 'copiar' — a legenda é o texto original "
            "do post, sem IA")
        return None, modo
    if modo == "video":
        frames, arquivo_video = extrair_frames_video(
            post.get("video"), WORK)
        if arquivo_video is not None:
            item["_video_arquivo"] = str(arquivo_video)
        if frames:
            pacote = chamar_gemini_video(item, frames)
            if pacote:
                return pacote, modo
        log("BBB24H: compreensão do vídeo não rendeu — caindo "
            "pra 'nova'")
        modo = "nova"
        item["modo_legenda"] = modo
    return chamar_gemini([item]), modo


# ------------------------------------------------------------- modo BUSCAR
def _normalizar_busca(s):
    """Minúsculas e sem acento, pro casamento do tema não depender de
    caixa nem de acentuação ('Fazenda' casa com 'fazenda')."""
    s = unicodedata.normalize("NFKD", s or "")
    s = s.encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _palavras_tema(tema):
    """Palavras-chave do tema: normalizadas, sem as curtinhas (<3
    letras: 'a', 'do', 'de'...). Se sobrar nenhuma (tema só de
    palavra curta), o tema inteiro vira a palavra-chave."""
    palavras = [p for p in _normalizar_busca(tema).split() if len(p) >= 3]
    return palavras or [_normalizar_busca(tema)]


def _tema_casa(item, palavras):
    """True se TODAS as palavras-chave aparecem no título+resumo."""
    texto = _normalizar_busca(item.get("titulo", "") + " "
                              + item.get("resumo", ""))
    return all(p in texto for p in palavras)


# ------------------------------------------------- fila da vigia (Central)
# A vigia (vigia.py/vigia.yml) vigia a @centralreality e enfileira
# os posts novos dela em fila_central.json, no repo. Quem CONSOME
# a fila é este produtor, no loop normal (ver tentar_fila_central
# dentro do main): serializado no produtor único, sem corrida de
# commits — a vigia só enfileira, quem produz e desenfileira é
# a fábrica. O item só sai da fila depois da entrega confirmada.
FILA_CENTRAL = RAIZ / "fila_central.json"
FILA_MAX_TENTATIVAS = 3  # falhou 3 vezes, a entrada é descartada


def carregar_fila_central():
    try:
        dados = json.loads(FILA_CENTRAL.read_text(encoding="utf-8"))
        fila = dados.get("fila", [])
        return [e for e in fila
                if isinstance(e, dict) and e.get("id")]
    except Exception:
        return []


def salvar_fila_central(fila):
    """Escrita atômica, igual à do posted.json."""
    tmp = FILA_CENTRAL.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"fila": fila}, ensure_ascii=False,
                              indent=2), encoding="utf-8")
    tmp.replace(FILA_CENTRAL)


# -------------------------------------------------------------------- main
AMOSTRA = {
    "titulo": "Cantora anuncia show surpresa em Aracaju",
    "link": "https://exemplo.invalid/amostra",
    "resumo": ("A cantora anunciou um show surpresa em Aracaju para o "
               "próximo fim de semana. Os ingressos começam a ser vendidos "
               "nesta sexta-feira e a expectativa é de casa cheia na "
               "Orla de Atalaia. Fãs de todo o Sergipe já comentam a "
               "novidade nas redes sociais."),
    "fonte": "G1", "imagens": [],
}


def main():
    seco = "--dry-run" in sys.argv
    WORK.mkdir(parents=True, exist_ok=True)
    if not LOGO.exists() or not FINAL.exists():
        log("ERRO: faltam assets/logo.png ou assets/encerramento.png")
        return 4

    eventos = carregar_posted()

    # REGRA DURA (Rangel, 2026-12-10): foto SÓ da própria
    # matéria. Candidato sem foto real utilizável é PULADO —
    # inventar imagem com IA é proibido em qualquer caminho,
    # e nenhum candidato é "ilustrado" com imagem genérica.
    sem_foto = set()

    def fotos_do_candidato(cand, pacote_ia=None):
        """Baixa as fotos do candidato já aplicando a regra
        dura: sem nenhuma foto real distinta, devolve None e
        o candidato é pulado (com log), nunca ilustrado.
        Devolve (arquivos, origens): origens diz de onde veio
        cada arquivo — "materia" (feeds/BUSCAR: sempre a
        própria matéria), "post" (foto do próprio post do X)
        ou "web" (foto real da web completando um post do X,
        a exceção aprovada — SÓ pros itens do X)."""
        if cand["chave"] in sem_foto:
            return None
        baixadas = baixar_imagens(cand, WORK)
        if not cand.get("fonte_fixa"):
            if contar_fotos_reais(baixadas) < 1:
                sem_foto.add(cand["chave"])
                log("sem foto real — pulado, IA proibida: "
                    + cand["titulo"][:70])
                return None
            return baixadas, {str(f): "materia" for f in baixadas}
        # Item do X (FONTE manual ou fila da vigia): primeiro
        # as fotos do post que passaram no portão; faltando
        # foto pras cenas e pra capa (2 distintas), COMPLETA
        # com fotos reais da web sobre a pessoa/assunto do
        # post. Foto do post abaixo do portão continua FORA —
        # a regra não baixa o portão pra ninguém.
        distintas = _fotos_distintas(baixadas)
        origens = {str(f): "post" for f in distintas}
        veio_web = False
        if len(distintas) < 3:
            for consulta in _consultas_fotos_web(cand, pacote_ia):
                if len(distintas) >= 3:
                    break
                novas = buscar_fotos_web(
                    consulta, 3 - len(distintas), WORK,
                    existentes=distintas)
                for f in novas:
                    origens[str(f)] = "web"
                    veio_web = True
                distintas += novas
        if not distintas:
            sem_foto.add(cand["chave"])
            log("sem foto real — pulado, IA proibida: "
                + cand["titulo"][:70])
            return None
        if not veio_web:
            # Sem completação: a lista é a de sempre (com as
            # repetições que o baixar_imagens já monta).
            return baixadas, {str(f): "post" for f in baixadas}
        finais = list(distintas)
        while 0 < len(finais) < 3:
            primeira = finais[0]
            alvo = WORK / f"fotoextra{len(finais) + 1}.jpg"
            alvo.write_bytes(Path(primeira).read_bytes())
            origens[str(alvo)] = origens[str(primeira)]
            finais.append(alvo)
        return finais, origens

    falha_render = {"sim": False}

    def produzir_tentativa(cand, pacote_ia, fotos_prontas=None):
        """Produz o post de UM candidato até o vídeo pronto e o
        submete à TRAVA FINAL. Devolve o dict do post pronto
        (item/titulo/legenda/video/capa/chave) ou None —
        candidato descartado, com o motivo no log: texto sem
        frase completa, sem foto real, legenda fora do padrão,
        render, ou a trava final nomeando o defeito. Quem chama
        segue pro próximo candidato: post defeituoso NÃO é
        entregue."""
        if pacote_ia is not None:
            titulo = pacote_ia["titulo"].strip().upper()
            narracao = texto_para_fala(
                limpar_texto_editorial(pacote_ia["narracao"]))
            legenda = montar_legenda_ia(pacote_ia)
        elif cand.get("modo_legenda") == "copiar":
            # BBB24H, modo "copiar": a legenda é o texto ORIGINAL
            # do post (montar_legenda_copiada); a narração sai do
            # texto original, sem reescrita — o caminho local.
            leg = montar_legenda_copiada(cand)
            nar = montar_narracao_local(cand)
            if not (leg and nar):
                return None
            titulo = cand["titulo"].strip().upper()
            narracao = texto_para_fala(nar)
            legenda = leg
        else:
            leg = montar_legenda_local(cand)
            nar = montar_narracao_local(cand)
            if not (leg and nar):
                return None
            titulo = cand["titulo"].strip().upper()
            narracao = texto_para_fala(nar)
            legenda = leg
        if cand.get("fonte_fixa"):
            # Modo FONTE: o crédito é o nome da conta do post do
            # X, exatamente — a IA às vezes troca o veículo na
            # linha da Fonte, e aqui a fonte é fixada por desenho.
            legenda = re.sub(r"(?im)^[ \t]*Fonte:[ \t]*.*$",
                             "Fonte: " + cand["fonte"], legenda,
                             count=1)
        if fotos_prontas is not None:
            fotos, fotos_origem = fotos_prontas, {}
        else:
            res_fotos = fotos_do_candidato(cand, pacote_ia)
            if res_fotos is None:
                return None
            fotos, fotos_origem = res_fotos
        legenda = deduplicar_paragrafos(legenda)
        if not validar_legenda_final(legenda):
            log("candidato descartado: legenda fora do padrão "
                "da casa — " + cand["titulo"][:60])
            return None
        audio = WORK / "narracao.mp3"
        if not gerar_narracao(narracao, audio, tentar_tts=not seco):
            raise _TTSForaDoAr()
        # Vídeo da própria matéria? As cenas usam cortes mudos
        # dele. Sem vídeo (ou com qualquer problema no download),
        # ficam as fotos como sempre — nunca trava a produção.
        # (No --dry-run não há rede: o clipe nem é procurado.)
        clipe_t, clipe_meta_t = None, None
        if not seco:
            # BBB24H, modo "video": o vídeo já foi baixado pra
            # extrair os frames — reaproveita, sem baixar de novo.
            cache_video = cand.get("_video_arquivo")
            if cache_video and Path(cache_video).exists():
                clipe_t = Path(cache_video)
                clipe_meta_t = _meta_video(clipe_t)
                if clipe_meta_t:
                    log("clipe do post reaproveitado da compreensão "
                        "do vídeo")
                else:
                    clipe_t = None
            if clipe_t is None:
                url_video = descobrir_video(cand)
                if url_video:
                    clipe_t, clipe_meta_t = baixar_video(
                        url_video, WORK / "clipe.mp4")
        # Capa "cartão expandido": sem 2 fotos distintas,
        # gerar_capa devolve None e o vídeo sai como antes —
        # nunca trava. O motivo da pulada fica registrado pra
        # trava final conferir (item da capa).
        capa = gerar_capa(titulo, fotos, WORK / "capa.png")
        motivo_capa = None
        if capa is None:
            motivo_capa = (
                "menos de 2 fotos distintas utilizáveis"
                if contar_fotos_reais(fotos) < 2 else
                "gerar_capa pulou — motivo no log (título longo "
                "demais ou erro de composição)")
        video = WORK / "video.mp4"
        if not renderizar(fotos, audio, titulo, narracao, video,
                          capa=capa, clipe=clipe_t,
                          clipe_meta=clipe_meta_t):
            if clipe_t or capa:
                # Trava de segurança: se o render com capa/clipe
                # quebrar, o post sai do jeito antigo (só fotos)
                # em vez de morrer.
                log("render com capa/clipe falhou — tentando de "
                    "novo só com as fotos")
                if not renderizar(fotos, audio, titulo, narracao,
                                  video):
                    falha_render["sim"] = True
                    return None
            else:
                falha_render["sim"] = True
                return None
        if clipe_t:
            # O clipe já está dentro do vídeo: o arquivo baixado
            # era cache só desta produção e é apagado no fim dela.
            try:
                Path(clipe_t).unlink()
            except Exception:
                pass
        # TRAVA FINAL: o post PRONTO (legenda + vídeo + registro
        # da produção) é verificado inteiro antes de qualquer
        # envio. Barrado = candidato descartado e a produção
        # segue pro próximo assunto.
        registro = {
            "legenda": legenda, "titulo": titulo,
            "narracao": narracao, "video": video,
            "duracao_audio": duracao_audio(audio),
            "fotos": fotos,
            "fotos_da_materia": not seco and not any(
                o == "web" for o in fotos_origem.values()),
            "fotos_origem": fotos_origem,
            "permite_foto_web": bool(cand.get("fonte_fixa")),
            "fotos_distintas": contar_fotos_reais(fotos),
            "capa": capa, "capa_pulada_motivo": motivo_capa,
            "amostra": seco,
        }
        motivos = trava_final_post(registro)
        if motivos:
            for m in motivos:
                log("TRAVA FINAL barrou '" + cand["titulo"][:60]
                    + "': " + m)
            return None
        return {"item": cand, "titulo": titulo, "legenda": legenda,
                "video": video, "capa": capa,
                "chave": cand["chave"]}

    def tentar_fila_central():
        """Fila da VIGIA da Central Reality: tendo post dela
        esperando, ele tem PRIORIDADE sobre os feeds e é
        produzido pelo mesmo caminho do link manual (modo fonte
        em processo), com a entrega de urgência (origem
        "vigia-central": urgência → capa → vídeo → legenda).
        O item só sai da fila depois da entrega confirmada;
        tentativa que falha soma 1 no contador da entrada e, na
        3ª, a entrada é descartada com log — a fila nunca trava
        num post impossível, e os demais itens são tentados na
        mesma iteração. Devolve o código de saída quando a fila
        rendeu a produção desta iteração; None quando é pros
        feeds seguirem (fila vazia ou nada aproveitável agora)."""
        fila = carregar_fila_central()
        if not fila:
            return None
        log(f"FILA DA CENTRAL: {len(fila)} post(s) esperando — "
            "prioridade sobre os feeds")
        mudou = False
        for entrada in list(fila):
            chave_x = "x:" + str(entrada["id"])
            if ja_postado(chave_x, eventos):
                fila.remove(entrada)
                mudou = True
                log("fila da Central: o post " + str(entrada["id"])
                    + " já tinha sido entregue — fora da fila")
                continue
            post = resolver_post_x(entrada.get("url", ""))
            pronto_x = None
            item_x = None
            # Sem foto no post NÃO é descarte imediato: a
            # produção tenta completar com fotos reais da web
            # (a exceção aprovada) antes de desistir do item.
            if post is not None:
                item_x = _item_do_post_x(post)
                pacote_x, _modo_x = pacote_central(item_x, post)
                tentativas_x = ([(item_x, pacote_x)] if pacote_x
                                else []) + [(item_x, None)]
                for cand_x, pac_x in tentativas_x:
                    pronto_x = produzir_tentativa(cand_x, pac_x)
                    if pronto_x:
                        break
            if pronto_x is not None:
                (WORK / "legenda.txt").write_text(
                    pronto_x["legenda"], encoding="utf-8")
                log("legenda pronta:\n" + pronto_x["legenda"])
                if not enviar_telegram(
                        pronto_x["video"], pronto_x["legenda"],
                        capa=pronto_x["capa"],
                        titulo=pronto_x["titulo"],
                        origem="vigia-central"):
                    log("Telegram falhou — o post da Central "
                        "CONTINUA na fila pra próxima iteração")
                    if mudou:
                        salvar_fila_central(fila)
                    return 5
                eventos.append({
                    "chave": pronto_x["chave"],
                    "titulo": pronto_x["titulo"],
                    "fonte": item_x["fonte"],
                    "link": item_x["link"],
                    "data": datetime.now(timezone.utc).isoformat()})
                tmp = POSTED.with_suffix(".json.tmp")
                tmp.write_text(json.dumps({"eventos": eventos},
                                          ensure_ascii=False,
                                          indent=2),
                               encoding="utf-8")
                tmp.replace(POSTED)
                log("evento gravado no posted.json: "
                    + pronto_x["chave"])
                fila.remove(entrada)
                salvar_fila_central(fila)
                log("fila da Central: post entregue e fora da fila")
                return 0
            entrada["tentativas"] = int(
                entrada.get("tentativas", 0)) + 1
            mudou = True
            if entrada["tentativas"] >= FILA_MAX_TENTATIVAS:
                fila.remove(entrada)
                log("fila da Central: post " + str(entrada["id"])
                    + " descartado após "
                    + str(FILA_MAX_TENTATIVAS)
                    + " tentativas sem render post válido")
            else:
                log("fila da Central: post " + str(entrada["id"])
                    + " não rendeu agora (tentativa "
                    + str(entrada["tentativas"])
                    + ") — fica na fila; tentando o próximo")
        if mudou:
            salvar_fila_central(fila)
        return None

    if seco:
        log("DRY-RUN: assunto de AMOSTRA, sem rede e sem chaves")
        item = dict(AMOSTRA)
        item["chave"] = "amostra:teste"
        try:
            pronto = produzir_tentativa(
                item, None, fotos_prontas=imagens_amostra(WORK))
        except _TTSForaDoAr:
            pronto = None
        if pronto is None:
            log("ERRO: a AMOSTRA não rendeu post aprovado na "
                "trava final")
            return 4
        (WORK / "legenda.txt").write_text(pronto["legenda"],
                                          encoding="utf-8")
        log("legenda pronta:\n" + pronto["legenda"])
        log("DRY-RUN OK: vídeo + legenda gerados, nada enviado. "
            f"Veja {pronto['video']} e {WORK / 'legenda.txt'}")
        return 0

    fonte_url = os.environ.get("FONTE_URL", "").strip()
    if fonte_url:
        # Modo FONTE (bot): o dono colou o link de um post do X.
        # O candidato é AQUELE post — resolvido pelos espelhos
        # públicos: texto e fotos dele, a Fonte é o nome da conta.
        post = resolver_post_x(fonte_url)
        if post is None:
            log("FONTE: não consegui ler esse post do X")
            _avisar_fonte(
                fonte_url,
                f"⚠️ Não consegui ler esse post do X: {fonte_url}\n"
                "Ele pode ter sido apagado, ser de conta protegida "
                "ou os espelhos estarem fora do ar agora. Confere "
                "o link e me manda de novo daqui a pouco.")
            return 6
        item = _item_do_post_x(post)
        if ja_postado(item["chave"], eventos):
            log("FONTE: esse post do X já foi produzido antes — "
                "duplicata, nada a fazer")
            _avisar_fonte(
                fonte_url,
                "ℹ️ Esse post do X já foi produzido antes — não "
                "produzi de novo pra não repetir assunto.")
            return 6
        # Post sem foto (ou com foto pequena demais) NÃO sai
        # daqui direto: a produção tenta completar com fotos
        # reais da web sobre o assunto (a exceção aprovada de
        # 2026-12-10). Só desiste — com o aviso certo abaixo —
        # se nem a web trouxer foto no portão.
        if eh_propaganda(item):
            log("FONTE: o post do X caiu no filtro de publi — "
                "pulado")
            return 6
        pacote_f, _modo_f = pacote_central(item, post)
        tentativas_f = ([(item, pacote_f)] if pacote_f else []) \
            + [(item, None)]
        pronto_f = None
        try:
            for cand_f, pac_f in tentativas_f:
                pronto_f = produzir_tentativa(cand_f, pac_f)
                if pronto_f:
                    break
        except _TTSForaDoAr:
            log("ERRO: TTS falhou 3 vezes — sem narração, sem Reel")
            return 4
        if pronto_f is None:
            log("FONTE: o post do X não rendeu post válido "
                "(foto real no portão, frase completa e trava "
                "final) — nada produzido")
            if not post["fotos"]:
                # O post não tinha foto nenhuma e nem a busca
                # na web salvou: o aviso é o de foto faltante.
                _avisar_fonte(
                    fonte_url,
                    "ℹ️ Li o post do X, mas ele não tem foto "
                    "aproveitável — nem no post nem na busca da "
                    "web sobre o assunto — e foto inventada é "
                    "proibida aqui. Não produzi esse post.")
            else:
                _avisar_fonte(
                    fonte_url,
                    "ℹ️ Li o post do X, mas ele não rendeu um post "
                    "válido no padrão da fábrica (foto no tamanho "
                    "certo, texto completo e trava de qualidade). "
                    "Não produzi esse post.")
            return 6
        (WORK / "legenda.txt").write_text(pronto_f["legenda"],
                                          encoding="utf-8")
        log("legenda pronta:\n" + pronto_f["legenda"])
        if not enviar_telegram(pronto_f["video"],
                               pronto_f["legenda"],
                               capa=pronto_f["capa"]):
            log("Telegram falhou — vídeo e legenda estão no "
                "artefato da execução")
            return 5
        eventos.append({"chave": pronto_f["chave"],
                        "titulo": pronto_f["titulo"],
                        "fonte": item["fonte"],
                        "link": item["link"],
                        "data": datetime.now(timezone.utc).isoformat()})
        tmp = POSTED.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"eventos": eventos},
                                  ensure_ascii=False, indent=2),
                       encoding="utf-8")
        tmp.replace(POSTED)
        log(f"evento gravado no posted.json: {pronto_f['chave']}")
        return 0

    tema = os.environ.get("TEMA", "").strip()
    if not tema:
        # Loop normal: a fila da vigia da Central Reality vem
        # PRIMEIRO — tendo post dela esperando, esta iteração é
        # dele (ver tentar_fila_central). Fila vazia ou nada
        # aproveitável agora = os feeds seguem como sempre.
        try:
            desfecho_fila = tentar_fila_central()
        except _TTSForaDoAr:
            log("ERRO: TTS falhou 3 vezes — sem narração, sem Reel")
            return 4
        if desfecho_fila is not None:
            return desfecho_fila
    candidatos = [c for c in coletar_candidatos()
                  if not eh_propaganda(c)]
    log(f"{len(candidatos)} candidatos após o filtro de publi")
    if tema:
        # Modo BUSCAR: o candidato é FORÇADO pelo tema — só entra
        # item dos feeds da casa que case com TODAS as palavras do
        # tema (título+resumo, sem acento/caixa). Sem casamento,
        # NÃO produz (nada de "item mais próximo"): sai com o
        # código 6, sem entregar e sem gravar no posted.json.
        palavras = _palavras_tema(tema)
        casados = [c for c in candidatos if _tema_casa(c, palavras)]
        log(f"BUSCAR '{tema}': {len(casados)} item(ns) casando "
            "nos feeds da casa")
        if not casados:
            log(f"BUSCAR: nenhum item fresco sobre o tema '{tema}'")
            return 6
        candidatos = casados
    frescos = []
    for c in candidatos:
        c["chave"] = chave_evento(c["titulo"], c["fonte"])
        if not ja_postado(c["chave"], eventos):
            frescos.append(c)
    if not frescos:
        if tema:
            log(f"BUSCAR: o tema '{tema}' casou nos feeds, mas "
                "tudo já foi postado — nada novo pra produzir")
            return 6
        log("nenhum assunto fresco e novo — nada pra produzir agora")
        return 3
    log(f"{len(frescos)} assuntos novos")

    # Ordem das tentativas: primeiro a escolha da IA (se ela
    # respondeu); depois TODOS os candidatos pelo caminho local/
    # RSS, na ordem dos feeds — inclusive a escolha da IA, que
    # pode render um post limpo pelo caminho local. A primeira
    # tentativa aprovada na trava final é a que vai pro ar.
    pacote = chamar_gemini(frescos, tema or None)
    tentativas = []
    if pacote:
        idx = pacote["indice"] - 1
        esc = frescos[idx] if 0 <= idx < len(frescos) else frescos[0]
        tentativas.append((esc, pacote))
    tentativas += [(c, None) for c in frescos]
    pronto = None
    try:
        for cand, pac in tentativas:
            pronto = produzir_tentativa(cand, pac)
            if pronto:
                break
    except _TTSForaDoAr:
        log("ERRO: TTS falhou 3 vezes — sem narração, sem Reel")
        return 4
    if pronto is None:
        if tema:
            log(f"BUSCAR: o tema '{tema}' casou nos feeds, mas "
                "nenhum candidato rendeu post válido (frase "
                "completa, foto real e trava final) — nada "
                "produzido")
            return 6
        if falha_render["sim"]:
            log("ERRO: render falhou — execução parada")
            return 4
        log("nenhum candidato aprovável (frase completa, foto "
            "real e trava final) — nada pra produzir agora")
        return 3
    item = pronto["item"]
    titulo = pronto["titulo"]
    legenda = pronto["legenda"]
    video = pronto["video"]
    capa = pronto["capa"]
    chave = pronto["chave"]
    (WORK / "legenda.txt").write_text(legenda, encoding="utf-8")
    log("legenda pronta:\n" + legenda)

    if not enviar_telegram(video, legenda, capa=capa):
        log("Telegram falhou — vídeo e legenda estão no artefato da execução")
        return 5

    # Só grava o evento DEPOIS da entrega (escrita atômica).
    eventos.append({"chave": chave, "titulo": titulo, "fonte": item["fonte"],
                    "link": item.get("link", ""),
                    "data": datetime.now(timezone.utc).isoformat()})
    tmp = POSTED.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"eventos": eventos}, ensure_ascii=False,
                              indent=2), encoding="utf-8")
    tmp.replace(POSTED)
    log(f"evento gravado no posted.json: {chave}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
