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

  FUNÇÃO BBB24H (Rangel, 2026-12-10 17:46–18:46 — "A FUNÇÃO
  DA CENTRAL DO BBB VAI COPIA TUDO DA PÁGINA E POSTA"; a
  arquitetura final: "vai ficar no bot: o GitHub + Cloudflare").
  As páginas vigiadas são @centralreality, @choquei, @bbb,
  @RealitySocial e @HugoGloss, e delas só entra post com tema
  de BBB (o filtro é da vigia). Quem produz é a VIGIA,
  chamando este produtor com a env BBB24H_URL — independente
  da fábrica estar ligada. A forma final da produção
  (produzir_bbb24h): copia tudo da página; post com VÍDEO →
  o vídeo vai INTACTO, com o ÁUDIO ORIGINAL, dentro do
  template da casa (fit 1080x1920 sobre o fundo desfocado
  dele mesmo + logo + encerramento; sem narração, sem mudo,
  sem texto sobre o vídeo) — criamos SÓ a legenda; post só
  de FOTOS → o CARROSSEL da casa (cartão + fotos cheias
  1080x1350). A legenda tem 3 modos (env LEGENDA_CENTRAL):
  "video" (padrão com vídeo) = compreender o VÍDEO —
  transcrição do áudio no Whisper da Groq + frames pro
  Gemini — e criar a legenda sobre o que acontece nele;
  "nova" (padrão sem vídeo) = compreender o POST e criar
  legenda nova; "copiar" (só por escolha explícita, ou a
  rede de segurança quando a compreensão falha) = o texto
  ORIGINAL do post copiado e colado. O modo EFETIVO fica
  registrado no evento. A Fonte é o nome da página de
  origem. A entrega é a da BBB24H (enviar_bbb24h): o alerta
  exato "🚨🚨🚨🚨POST NOW🚨🚨🚨🚨🚨" → a mídia → a legenda,
  tudo em mensagens separadas, sem capa. A trava final vale
  também aqui, com as adaptações de formato documentadas
  nela (o vídeo intacto não tem narração a conferir; o
  carrossel confere os itens 1080x1350).
  Os 3 modos de legenda também vivem no caminho do link na
  FÁBRICA (modo FONTE com LEGENDA_CENTRAL, Reel narrado —
  pacote_central): é o caminho de quando o link é despachado
  pra fábrica; o da vigia é o da forma final, acima.

  A VIGIA (vigia.py) lê as páginas pela Cloudflare (o Worker
  é a primeira rota — o X não responde à leitura direta dos
  computadores do GitHub), enfileira os posts novos de BBB
  em fila_central.json e PRODUZ a fila ela mesma: o item só
  sai da fila depois da entrega confirmada, com a régua de
  3 tentativas.

  ESTRATÉGIA DA FÁBRICA (modo normal, aprovada em 2026-12-10
  18:12): nota de potencial viral decidindo a ordem das
  tentativas, triagem barata antes da geração, teto de
  notícia dura no ciclo de 20 (entretenimento ≥14; a linha
  Sergipe dentro do teto), preferencias.json alimentando a
  nota, boost pros temas recentes da BBB24H e o ritmo de
  pico (11:30–13:30 e 18:00–22:30 de Brasília; fora dele,
  --pausa-ritmo devolve a pausa sorteada pro loop do
  workflow). Ver a seção "estratégia (feeds)" no código.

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
  BBB24H_URL=<url> python3 produzir.py
                                   # FUNÇÃO BBB24H na forma final:
                                   # UM post de uma das páginas
                                   # vigiadas, produzido e entregue
                                   # pela vigia (vídeo intacto com o
                                   # áudio original no template, ou
                                   # carrossel; entrega POST NOW).
                                   # É a vigia quem chama assim.
  python3 produzir.py --pausa-ritmo
                                   # imprime a pausa (segundos) do
                                   # ritmo da estratégia e sai: 0 nas
                                   # janelas de pico de Brasília,
                                   # 600–1200 fora delas. Quem dorme
                                   # é o loop do fabrica.yml.

Códigos de saída:
  0 = Reel entregue no Telegram | 3 = nenhum assunto fresco novo
  4 = falhou TTS ou render | 5 = vídeo pronto mas o Telegram falhou
  6 = BUSCAR (env TEMA): nenhum item fresco sobre o tema — nada
      produzido, nada entregue, nada gravado no posted.json
      (o dono é avisado no Telegram: BUSCAR não falha em silêncio)
  6 = FONTE (env FONTE_URL): o post do X não rendeu post válido
      (não pôde ser lido, sem foto real, duplicata ou barrado na
      trava) — nada produzido, nada entregue, nada gravado
  2 = BBB24H (env BBB24H_URL): o post já tinha sido entregue
      (a vigia tira da fila sem contar tentativa); 0, 4, 5 e 6
      valem como nos outros modos
"""
import base64
import hashlib
import html
import json
import os
import random
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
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

# FONTES GERENCIÁVEIS PELO BOT (pedido do dono, 2026-12-10): se
# existir um fontes.json na raiz do repo, é ELE que manda na lista
# de portais — é esse arquivo que os comandos FONTES / ADD FONTE /
# TIRAR FONTE do bot editam. Fallback absoluto: arquivo ausente,
# ilegível, vazio ou sem nenhuma fonte ativa utilizável = vale a
# lista PORTAIS acima, do jeito que sempre foi, sem travar nada.
def _carregar_fontes_json():
    try:
        dados = json.loads(
            (RAIZ / "fontes.json").read_text(encoding="utf-8"))
        lista = dados.get("fontes") if isinstance(dados, dict) else dados
        portais = []
        for f in lista or []:
            if not isinstance(f, dict) or f.get("ativa") is False:
                continue
            feeds = f.get("feeds") or (
                [f["feed"]] if f.get("feed") else [])
            feeds = [u for u in feeds
                     if isinstance(u, str) and u.startswith("http")]
            nome = str(f.get("nome") or "").strip().rstrip(" |").strip()
            if not nome or not feeds:
                continue
            portais.append({
                "nome": nome,
                "fonte": str(f.get("fonte") or nome).strip().rstrip(" |").strip(),
                "capa": str(f.get("capa") or feeds[0]),
                "feeds": feeds})
        return portais
    except Exception:
        return []


_fontes_do_json = _carregar_fontes_json()
if _fontes_do_json:
    PORTAIS = _fontes_do_json

# CRIAR POST com fotos do dono: quando o bot dispara a produção
# com as fotos que o dono mandou (env FOTOS_USUARIO), os caminhos
# delas (arquivos já no repo, em uploads/) entram aqui em main() e
# o baixar_imagens devolve ESSAS fotos em vez de baixar as da
# matéria. Lista vazia = comportamento de sempre.
_FOTOS_DO_DONO = []

# CRIAR POST com VÍDEO do dono: quando o bot repassa o
# file_id do vídeo anexado (env VIDEO_FILE_ID), o main baixa
# o vídeo pela API do Telegram e o caminho local fica aqui —
# o produzir_tentativa usa ele como o clipe da produção (os
# cortes mudos nas cenas, com a narração por cima), pelo
# MESMO pipeline dos vídeos de matéria. Vazio = sem vídeo.
_VIDEO_DO_DONO = []

# CRIAR POST com "som original" ou "clipe" no assunto (e
# vídeo do dono ativo): o produzir_tentativa monta o vídeo
# INTACTO no template, com o áudio original, sem narração.
# Marcado pelo main a partir do TEMA; vazio = padrão.
_SOM_ORIGINAL = []

# SEM NARRAÇÃO (2026-12-12): "sem narração" (ou "sem
# locução"/"sem voz") no assunto do CRIAR POST com
# mídia do dono — com vídeo, ele vai intacto com o
# áudio original (o mesmo caminho do som original);
# com fotos, o template sai MUDO, sem gerar TTS.
# Marcado pelo main a partir do TEMA; vazio = com
# narração (o padrão da casa).
_SEM_NARRACAO = []

# REFAZER (botões ✂️/📜 do post no Telegram, 2026-12-11):
# o Worker re-dispara a mesma matéria no sob-demanda com
# o input versao (curta|longa), que chega aqui pela env
# VERSAO_REF. Lista de 1 item, mesmo truque do
# _SOM_ORIGINAL: o main marca a versão e os prompts e
# limites leem daqui. Vazia = tamanho padrão da casa.
_VERSAO_REF = []


def _versao_ref():
    return _VERSAO_REF[0] if _VERSAO_REF else ""


def _faixa_txt():
    """A faixa de palavras da narração como texto pros
    prompts, conforme a versão do REFAZER."""
    if _versao_ref() == "curta":
        return "20 a 35"
    if _versao_ref() == "longa":
        return "80 a 110"
    return "35 a 65"


def _limite_versao(padrao, curta, longa):
    """Limite de caracteres do caminho local conforme a
    versão do REFAZER."""
    if _versao_ref() == "curta":
        return curta
    if _versao_ref() == "longa":
        return longa
    return padrao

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


def limpar_texto_rss(texto: str) -> str:
    """Limpeza de lixo de RSS de QUALQUER fonte (pedido do dono,
    2026-12-10): roda na INGESTÃO de cada item (título e resumo),
    então vale pra todas as fontes — WordPress, G1, UOL, Léo
    Dias, Hugo Gloss, Choquei e futuras — antes do prompt da IA
    e de qualquer fallback. Tira rodapés de feed ("O post ...
    apareceu primeiro em ...", "Leia mais em ..."), chamadas de
    vídeo/galeria e créditos de agência de foto."""
    if not texto:
        return ""
    # Remove rodapés padrão de qualquer feed RSS/WordPress ("O post ... apareceu primeiro em ...", "Leia mais em ...", "Veja mais no ...")
    texto = re.sub(r"O post\s+.+?\s+apareceu primeiro em\s+[^.]+(?:\.)?", "", texto, flags=re.IGNORECASE | re.DOTALL)
    texto = re.sub(r"(?:Leia|Veja|Confira|Saiba)\s+(?:mais|tudo)\s+(?:em|no|na)\s+[^.]+(?:\.)?", "", texto, flags=re.IGNORECASE)
    # Remove tags de vídeo, galeria e agências de foto de qualquer portal
    texto = re.sub(r"[;|\-–]\s*(?:assista|veja o vídeo|confira|fotos)\b.*$", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\b(?:GETTY(?:\s+IMAGES)?|REUTERS|AFP|AGNEWS|DIVULGAÇÃO|REPRODUÇÃO)\b", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\(\s*(?:Foto|Crédito|Imagem)\s*:.*?\)", "", texto, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", texto).strip()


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


_PALAVRAS_PENDURADAS = {
    "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas",
    "para", "pra", "com", "sem", "que", "e", "ou", "antes", "depois",
    "quando", "onde", "por", "pelo", "pela", "pelos", "pelas", "ao",
    "aos", "um", "uma", "uns", "umas", "seu", "sua", "seus", "suas",
    "mais", "como", "sobre", "entre", "ate", "apos", "contra",
}


def _termina_truncado(texto):
    """True se o texto termina NO MEIO da frase: reticências
    no fim (a fonte cortou o resumo), palavra pendurada
    (preposição/conjunção por último) ou resto de frase sem
    pontuação de fechamento. Regra da casa: a história tem
    que sair COMPLETA no post — texto cortado não vai pro
    ar (flagrado pelo dono em 2026-12-11: corpo terminando
    em "antes de...")."""
    t = (texto or "").strip()
    if not t:
        return True
    if t.rstrip("\"'”’ ").endswith(("...", "…")):
        return True
    partes = re.split(r"[.!?]+", t)
    resto = (partes[-1] if partes else "").strip().strip("\"'”’ ").strip()
    if not resto:
        return False
    palavras = re.findall(r"[\wÀ-ú']+", resto.lower())
    if not palavras:
        return False
    return True


def cortar_na_frase(texto, limite):
    """Corta o texto na ÚLTIMA fronteira de frase (., !, ?) dentro
    do limite. Regra da casa: frase cortada no meio não vai pra voz,
    pra tela nem pro corpo da legenda. Sem frase completa aproveitável
    no trecho, devolve '' — e o candidato é pulado.

    As reticências do FEED ("...antes de...") NÃO são fronteira
    de frase: são o corte que a fonte fez no resumo. Se o trecho
    termina em reticências, a cauda truncada é descartada e o
    corte volta pra última frase completa de verdade."""
    t = (texto or "").strip()
    pedaco = t[:limite]
    if pedaco.rstrip().endswith(("...", "…")):
        pedaco = pedaco.rstrip()
        pedaco = pedaco[:-3] if pedaco.endswith("...") else pedaco[:-1]
        cortes = list(re.finditer(r"[.!?]+(?=\s|$)", pedaco))
        if not cortes:
            return ""
        return pedaco[:cortes[-1].end()].strip()
    cortes = list(re.finditer(r"[.!?…]+(?=\s|$)", pedaco))
    if not cortes:
        return ""
    return pedaco[:cortes[-1].end()].strip()


_ENTIDADES_HTML = {
    "nbsp": "#160", "hellip": "#8230", "mdash": "#8212",
    "ndash": "#8211", "ldquo": "#8220", "rdquo": "#8221",
    "lsquo": "#8216", "rsquo": "#8217", "laquo": "#171",
    "raquo": "#187", "copy": "#169", "reg": "#174",
    "trade": "#8482", "bull": "#8226", "middot": "#183",
    "ccedil": "#231", "atilde": "#227", "otilde": "#245",
    "aacute": "#225", "eacute": "#233", "iacute": "#237",
    "oacute": "#243", "uacute": "#250", "acirc": "#226",
    "ecirc": "#234", "ocirc": "#244", "agrave": "#224",
    "ordm": "#186", "ordf": "#170", "deg": "#176",
    "plusmn": "#177", "times": "#215", "divide": "#247",
    "euro": "#8364", "pound": "#163", "yen": "#165",
    "cent": "#162", "sup2": "#178", "sup3": "#179",
}


def _sanear_xml(raw):
    """Feeds de vários portais trazem entidades HTML
    (&nbsp;, &hellip;, &ccedil;...) dentro do XML — o
    parser estrito morre com 'undefined entity' e a
    fonte INTEIRA some da rodada (visto no areavip em
    2026-12-11). Troca as entidades HTML conhecidas por
    referências numéricas (válidas em XML) e as
    desconhecidas por um espaço, sem tocar nas 5
    entidades próprias do XML."""
    if not raw:
        return raw
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "replace")

    def _troca(m):
        nome = m.group(1).decode("ascii", "ignore")
        if nome in ("amp", "lt", "gt", "quot", "apos"):
            return m.group(0)
        ref = _ENTIDADES_HTML.get(nome)
        return ("&" + ref + ";").encode() if ref else b" "

    return re.sub(rb"&([a-zA-Z][a-zA-Z0-9]+);", _troca, raw)


def ler_feed(url):
    """Lê um feed RSS/Atom e devolve a lista de itens (dicts)."""
    raw = baixar(url, timeout=20)
    if not raw:
        return []
    try:
        raiz = ET.fromstring(_sanear_xml(raw))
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
    return {"titulo": limpar_texto_rss(limpar_html(_texto(el, "title"))),
            "link": _texto(el, "link"),
            "resumo": limpar_texto_rss(limpar_html(desc)),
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
    return {"titulo": limpar_texto_rss(limpar_html(titulo)), "link": link,
            "resumo": limpar_texto_rss(limpar_html(resumo)),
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
def _palavras_chave(titulo):
    """As palavras significativas de um título: sem acento, sem
    números e sem palavras vazias. É a matéria-prima da chave de
    evento e do cruzamento por título com os eventos x:."""
    s = unicodedata.normalize("NFKD", titulo or "")
    s = s.encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\d+", " ", s)  # números fora: mesmo fato, número diferente
    stop = {"para", "com", "dos", "das", "que", "uma", "por", "seu", "sua",
            "nos", "nas", "aos", "pelo", "pela", "sobre", "apos", "entre",
            "quando", "onde", "como", "mais", "foi", "sao", "esta", "isso",
            "dos", "das", "ele", "ela", "eles", "elas", "fim", "dia"}
    return [p for p in re.findall(r"[a-z]{3,}", s) if p not in stop]


def chave_evento(titulo, fonte):
    """Chave do EVENTO (não do título): sem números e sem palavras
    vazias, pra '800 mil sem luz' e '840 mil sem luz' caírem na
    mesma chave. SEM corte de palavras: até 2026-12-10 a chave
    cortava nas primeiras 8 palavras, e a auditoria de código
    apontou que o corte enfraquecia a comparação (dois fatos
    diferentes com o mesmo começo viravam a "mesma" chave, e o
    miolo do título nem entrava). As chaves ANTIGAS cortadas
    continuam valendo como 'entregue' — o ja_postado reconhece
    a chave velha do mesmo título pela regra de subconjunto."""
    return (fonte.lower().replace(" ", "") + ":"
            + "-".join(_palavras_chave(titulo)))


# Status de um evento no posted.json: "entregue" (foi pro
# Telegram) ou "processando" (a RESERVA do claim-before-deliver,
# ver reservar_evento). Eventos antigos não têm o campo: são
# "entregue" por compatibilidade.
RESERVA_EXPIRA_S = 2 * 3600  # ~2h: reserva órfã expira


def _status_evento(e):
    return e.get("status") or "entregue"


def _reserva_valida(e):
    """True se o evento é uma reserva 'processando' ainda dentro
    do prazo (~2h). Reserva órfã (o processo morreu depois de
    publicar a reserva) EXPIRA: passado o prazo ela não bloqueia
    o assunto pra sempre — outro processo pode reassumir."""
    if _status_evento(e) != "processando":
        return False
    carimbo = e.get("reservado_em") or e.get("data") or ""
    try:
        t = datetime.fromisoformat(carimbo)
    except Exception:
        return False  # sem carimbo legível: não bloqueia pra sempre
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).total_seconds() \
        < RESERVA_EXPIRA_S


def carregar_posted():
    try:
        dados = json.loads(POSTED.read_text(encoding="utf-8"))
        return dados.get("eventos", [])
    except Exception:
        return []


def _eventos_ativos(eventos):
    """Os eventos que CONTAM como 'já postado': os 'entregue'
    (antigos sem status, idem) e as reservas 'processando'
    ainda dentro do prazo. Reserva expirada não conta."""
    return [e for e in eventos
            if _status_evento(e) == "entregue" or _reserva_valida(e)]


def _mesmo_evento(novo, velho):
    """A régua de similaridade entre dois conjuntos de palavras
    de título/chave: 75% de palavras iguais = mesmo evento. E a
    regra de COMPATIBILIDADE com as chaves antigas (cortadas em
    8 palavras): se o menor conjunto tem 8+ palavras e é
    subconjunto exato do outro, é a chave velha do MESMO título
    — sem ela, evento antigo de título longo 'renasceria' com a
    chave nova completa."""
    if not novo or not velho:
        return False
    if len(novo & velho) / max(len(novo | velho), 1) >= 0.75:
        return True
    return min(len(novo), len(velho)) >= 8 \
        and (velho <= novo or novo <= velho)


def ja_postado(chave, eventos):
    ativos = _eventos_ativos(eventos)
    chaves = {e.get("chave", "") for e in ativos}
    if chave in chaves:
        return True
    # quase igual: 75% das palavras iguais = mesmo evento
    novo = set(chave.split(":")[-1].split("-"))
    for antiga in chaves:
        velho = set(antiga.split(":")[-1].split("-"))
        if _mesmo_evento(novo, velho):
            return True
    return False


def titulo_ja_entregue(titulo, eventos):
    """Cruzamento fábrica × BBB24H (apontado pela auditoria de
    código do Gemini): os eventos da BBB24H entram no
    posted.json com a chave x:<id numérico> — a chave_evento e
    o ja_postado do modo RSS nunca enxergariam o mesmo assunto
    neles, e o fato podia sair na BBB24H e DEPOIS na fábrica.
    Aqui os eventos x: entram pela comparação de TÍTULO (o
    campo titulo salvo no evento), com a mesma régua do
    ja_postado."""
    novo = set(_palavras_chave(titulo))
    if not novo:
        return False
    for e in _eventos_ativos(eventos):
        if not str(e.get("chave", "")).startswith("x:"):
            continue
        velho = set(_palavras_chave(e.get("titulo", "")))
        if _mesmo_evento(novo, velho):
            return True
    return False


# ------------------------------------- estado compartilhado (git)
def _git(*args):
    return subprocess.run(["git", "-C", str(RAIZ), *args],
                          capture_output=True, text=True)


def _gravar_posted(eventos):
    """Escreve o posted.json (atômica: tmp + replace)."""
    tmp = POSTED.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"eventos": eventos},
                              ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(POSTED)


def git_publicar(mensagem):
    """Publica o posted.json no repo: commit + push com
    pull --rebase antes de CADA tentativa — 3 tentativas, ~5s
    entre elas. É o mesmo desenho do git_publicar da vigia: a
    fábrica e a vigia publicam no MESMO repo e podem se cruzar
    (non-fast-forward); o rebase integra o que o outro lado
    publicou e a repetição conclui, sem perder registro de
    nenhum dos lados. Devolve True se ficou publicado (ou se
    não havia nada pra publicar); False se as 3 tentativas
    esgotaram, com log ALTO — nesse caso o registro ficou só
    neste runner por enquanto (e é a RESERVA já publicada quem
    segura a duplicata, ver reservar_evento/marcar_entregue)."""
    _git("add", POSTED.name)
    if _git("diff", "--cached", "--quiet").returncode == 0:
        return True
    _git("commit", "-q", "-m", mensagem)
    for tentativa in range(1, 4):
        _git("pull", "--rebase")
        r = _git("push")
        if r.returncode == 0:
            log("posted.json publicado no repo")
            return True
        if tentativa < 3:
            log(f"push recusado (tentativa {tentativa}/3) — "
                "puxando de novo e repetindo")
            time.sleep(5)
    log("⚠️ PUSH do posted.json FALHOU nas 3 tentativas — o "
        "registro fica só neste runner por enquanto")
    return False


def recarregar_posted():
    """Relê o posted.json FRESCO: puxa o repo (pull --rebase,
    silencioso em falha — fora do Actions pode não haver repo
    ou rede, e nada pode travar por isso) e lê o arquivo do
    disco de novo. É a foto mais recente do estado COMPARTILHADO
    com a vigia: o que ela gravar durante uma execução da
    fábrica entra na leitura seguinte, sem esperar a próxima
    execução."""
    _git("pull", "--rebase")
    return carregar_posted()


def reservar_evento(cand, eventos):
    """A RESERVA (claim-before-deliver) do modo normal: grava o
    evento do candidato no posted.json com status 'processando'
    e PUBLICA antes de renderizar qualquer coisa. É ela que
    fecha o vão entrega→registro onde a duplicata nascia: se
    este processo morrer no meio, a reserva publicada continua
    lá dizendo 'esse evento já é meu' — e expira em ~2h se
    ninguém concluir (ver _reserva_valida). Devolve True se a
    reserva é NOSSA (pode produzir); False se o evento já está
    entregue ou reservado dentro do prazo por outro processo
    (aí o candidato é pulado). A lista `eventos` é sincronizada
    no lugar com o estado fresco."""
    eventos[:] = recarregar_posted()
    chave = cand["chave"]
    for e in eventos:
        if e.get("chave") == chave:
            if _status_evento(e) == "entregue" \
                    or _reserva_valida(e):
                log("reserva: evento já entregue ou reservado "
                    "por outro processo — pulando: " + chave)
                return False
            # Reserva órfã expirada do MESMO evento: reassume.
            agora = datetime.now(timezone.utc).isoformat()
            e["status"] = "processando"
            e["reservado_em"] = agora
            e["data"] = agora
            _gravar_posted(eventos)
            git_publicar(f"fabrica: reserva do evento {chave}")
            log("reserva reassumida (a anterior expirou): "
                + chave)
            return True
    if ja_postado(chave, eventos) \
            or titulo_ja_entregue(cand["titulo"], eventos):
        log("reserva: evento parecido já entregue/reservado — "
            "pulando: " + chave)
        return False
    agora = datetime.now(timezone.utc).isoformat()
    eventos.append({"chave": chave, "titulo": cand["titulo"],
                    "fonte": cand["fonte"],
                    "link": cand.get("link", ""), "data": agora,
                    "status": "processando", "reservado_em": agora})
    _gravar_posted(eventos)
    git_publicar(f"fabrica: reserva do evento {chave}")
    log("evento reservado antes de produzir: " + chave)
    return True


def remover_reserva(cand, eventos):
    """Tira a reserva do candidato (a produção ou a entrega
    falhou — exits 3/4/5 do caminho normal). DECISÃO
    documentada: REMOVER, não marcar 'falhou' — um evento
    'falhou' poluía a janela do teto da estratégia e a lista
    dos últimos 30 da checagem semântica, e o assunto merece
    poder ser tentado de novo numa rodada futura. A morte dura
    do processo com a reserva já publicada é coberta pela
    expiração de ~2h (ver _reserva_valida)."""
    atuais = recarregar_posted()
    atuais = [e for e in atuais
              if not (e.get("chave") == cand["chave"]
                      and _status_evento(e) == "processando")]
    _gravar_posted(atuais)
    git_publicar("fabrica: reserva liberada " + cand["chave"])
    eventos[:] = atuais
    log("reserva liberada (produção/entrega falhou): "
        + cand["chave"])


def _carimbar_entrega(evento, tipo):
    """O carimbo do STATUS (bot, 2026-12-10): todo post
    ENTREGUE ganha a data/hora ISO da entrega (entregue_em),
    o tipo (automatico / sob-demanda / bbb24h) e a fonte
    garantida. É o que alimenta o bloco de resumo do comando
    STATUS no Telegram. Registros antigos não têm os campos
    novos: o STATUS conta eles no total geral e usa o campo
    'data' como reserva pras janelas de dias."""
    evento["entregue_em"] = _agora_maceio_iso()
    evento["tipo"] = tipo
    if not evento.get("fonte"):
        evento["fonte"] = "Oxente Visse"
    # Publicação (botões ✅/❌ do Telegram): nasce pendente,
    # sem ninguém — o clique no botão é que preenche.
    evento["id_curto"] = _id_curto(evento.get("chave", ""))
    evento["pub_status"] = "pendente"
    evento["quem_clicou"] = None
    return evento


def marcar_entregue(evento, eventos):
    """Vira a RESERVA do evento no registro definitivo
    ('entregue'), com a gravação protegida. Se a reserva não
    estiver no estado fresco (expirou e foi reassumida/limpa
    por outro processo), anexa o evento como 'entregue' novo.
    Devolve o resultado do git_publicar: False = o registro
    ficou só neste runner por enquanto (log ALTO lá dentro) —
    quem produziu já entregou no Telegram e NÃO deve tentar de
    novo por causa disso; a reserva publicada é a proteção."""
    atuais = recarregar_posted()
    for e in atuais:
        if e.get("chave") == evento["chave"] \
                and _status_evento(e) == "processando":
            e.update(evento)
            e["status"] = "entregue"
            e.pop("reservado_em", None)
            break
    else:
        novo = dict(evento)
        novo["status"] = "entregue"
        atuais.append(novo)
    _gravar_posted(atuais)
    eventos[:] = atuais
    return git_publicar("Reel entregue: " + evento["chave"])


def limpar_work():
    """Higiene da pasta de trabalho no começo de cada processo:
    apaga os temporários que a produção anterior deixou (fotos
    numeradas da matéria e da web, capa, áudio, clipe, textos
    de tela, itens de carrossel, frames) — arquivo velho
    esquecido na pasta é risco de contaminação entre produções.
    FICAM video.mp4 e legenda.txt: são o par que o passo de
    artefato do workflow guarda no fim do job."""
    padroes = ("foto*.jpg", "webfoto*.jpg", "capa.png",
               "narracao.mp3", "narracao.txt", "clipe.mp4",
               "video_pagina.mp4", "_txt_*.txt", "carrossel*",
               "frame*.jpg", "logo_transparent.png")
    for padrao in padroes:
        for arq in WORK.glob(padrao):
            try:
                if arq.is_file():
                    arq.unlink()
            except Exception:
                pass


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


def _nomes_fontes_todas():
    """Nomes de TODAS as fontes da casa — as do fontes.json
    (ativas E pausadas) mais as da lista embutida PORTAIS. É a
    base da limpeza da narração: nenhum veículo pode sobrar na
    fala, nem o de uma fonte pausada."""
    nomes = set()
    try:
        dados = json.loads(
            (RAIZ / "fontes.json").read_text(encoding="utf-8"))
        lista = dados.get("fontes") if isinstance(dados, dict) else dados
        for f in lista or []:
            if isinstance(f, dict):
                for chave in ("nome", "fonte"):
                    v = str(f.get(chave) or "").strip()
                    if v:
                        nomes.add(v)
    except Exception:
        pass
    for p in PORTAIS:
        nomes.add(p["nome"])
        nomes.add(p["fonte"])
    return sorted(nomes)


def limpar_narracao_tts(narracao: str, nomes_fontes: list[str]) -> str:
    """Limpeza FINAL da narração antes do Edge TTS (pedido do
    dono, 2026-12-10): a fala NUNCA cita fonte — tira a linha
    "Fonte: ...", as menções "segundo/de acordo com/via/no/na/
    do/da/pelo/pela <veículo>" e até o nome solto de qualquer
    veículo (fontes da casa, ativas e pausadas, + portais
    comuns), e hashtags. A fonte vive SÓ na legenda."""
    narracao = re.sub(r"\bFonte\s*:.*$", "", narracao, flags=re.IGNORECASE | re.MULTILINE)
    todos_veiculos = set(nomes_fontes + ["G1", "Hugo Gloss", "Léo Dias", "Leo Dias", "UOL", "Choquei", "Central Reality", "Globo", "Splash", "Metrópoles", "Quem", "Contigo"])
    for fonte in todos_veiculos:
        f_esc = re.escape(fonte.strip())
        if f_esc:
            narracao = re.sub(rf"\b(?:segundo|de acordo com|conforme|via|no|na|do|da|pelo|pela)\s+(?:o|a|portal|site|jornal|coluna)?\s*{f_esc}\b[,:]?", "", narracao, flags=re.IGNORECASE)
            narracao = re.sub(rf"\b{f_esc}\b", "", narracao, flags=re.IGNORECASE)
    narracao = re.sub(r"#\w+", "", narracao)
    return re.sub(r"\s+", " ", narracao).strip()


FECHO_NARRACAO = "Siga a Oxente e reposte este vídeo."
PERGUNTA_FECHO_NARRACAO = "E você, o que achou disso?"
_CTA_FECHO_RE = re.compile(
    r"(siga|segue|curta|comente|comentem|compartilhe|"
    r"compartilhem|reposte|reposta|ative o sininho|"
    r"se inscreva|inscreva-se)", re.IGNORECASE)


def _fecho_narracao(texto):
    """Fecho falado padrão da casa (pedido do dono,
    2026-12-11): TODA narração da fofoca termina com a
    pergunta final seguida exatamente de "Siga a Oxente
    e reposte este vídeo." Aplicado num ponto só, depois
    da limpeza da fala, pros caminhos de IA, cópia e
    local — garantido em código, não só no prompt. Se a
    IA já fechou com outra chamada (siga, curta, comente,
    compartilhe...), a frase final é trocada pelo fecho
    da casa, sem duplicar."""
    t = (texto or "").strip()
    if not t:
        return t
    norm = unicodedata.normalize("NFKD", t.lower())
    norm = "".join(c for c in norm
                   if not unicodedata.combining(c))
    if "siga a oxente e reposte este video" in norm:
        return t
    frases = re.split(r"(?<=[.!?…])\s+", t)
    while len(frases) > 1 and _CTA_FECHO_RE.search(frases[-1]):
        frases.pop()
    t = " ".join(frases).strip()
    if not t.endswith("?"):
        if not t.endswith((".", "!")):
            t += "."
        t += " " + PERGUNTA_FECHO_NARRACAO
    return t + " " + FECHO_NARRACAO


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
        ' "narracao": "<roteiro EXCLUSIVO pra fala (a voz do vídeo), '
        f'{_faixa_txt()} palavras, ritmo dinâmico de Reel, com gancho nos '
        'primeiros segundos. Comece com o tema UMA SÓ VEZ (nunca '
        'escreva \'o tema é\'), depois escreva exatamente PARA TUDO! '
        'OXENTE! e então a notícia direto, sem repetir o tema. '
        'Escreva números por extenso. PROIBIDO citar na narração o '
        'nome de QUALQUER portal, site, jornal ou perfil, e proibido '
        'usar a palavra Fonte: NUNCA escreva \'segundo o G1\', '
        '\'de acordo com o UOL\', \'no Hugo Gloss\', \'fonte Léo Dias\' '
        'nem nada parecido — a fonte vai SÓ na legenda, nunca na '
        'fala. Termine a narração com uma pergunta final curta '
        'seguida exatamente de: Siga a Oxente e reposte este '
        'vídeo (o fecho conta no total de palavras).>",\n'
        ' "legenda": "<legenda completa do post, em português, com emojis: '
        'primeira linha o título com emojis, linha em branco, a frase '
        'PARA TUDO! OXENTE!, linha em branco, a história COMPLETA em '
        '3 ou 4 parágrafos curtos (o leitor entende tudo sem sair do '
        'post), linha em branco, a linha Fonte: com o nome do veículo. '
        'A legenda TERMINA na linha Fonte: — NÃO escreva a pergunta '
        'aqui dentro; a pergunta vai SÓ no campo pergunta, separado. '
        'NÃO escreva hashtags aqui '
        'e NUNCA mande o leitor pro site da fonte. PROIBIDO na '
        'legenda: propaganda, jabá e chamadas de engajamento '
        '(siga, curta, comente, compartilhe).>",\n'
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
        pacote = _interpretar_pacote(texto, "Gemini")
        if pacote:
            return pacote
        # O modelo RESPONDEU, mas sem pacote aproveitável
        # (JSON quebrado, resposta vazia, bloqueio): isso
        # é falha DESTE modelo, não da cadeia inteira —
        # segue pro próximo modelo e, no fim, pro Groq e
        # pro Claude, como o desenho promete. (Era o furo
        # de 2026-12-11: a primeira resposta ruim matava
        # a IA da execução inteira e sobrava só o caminho
        # local, que descarta a maioria das pautas de
        # vários portais — o lote repetiu o único post
        # que o caminho local aprovou.)
        log(f"Gemini/{modelo} respondeu sem pacote "
            "aproveitável — tentando o próximo modelo")
        continue
    log("Gemini falhou em todos os modelos da cadeia — "
        "tentando o Groq (plano B) e o Claude (plano C)")
    return chamar_groq(candidatos, tema)



def chamar_claude_texto(prompt, max_tokens=1200):
    """Transporte de TEXTO do Claude — o PLANO C da cadeia
    de IA da casa (Gemini -> Groq -> Claude), pedido do
    Rangel em 2026-12-11. Lê ANTHROPIC_API_KEY do
    ambiente (Secret do repo); SEM a chave, devolve None
    na hora e a cadeia segue exatamente como sempre foi.
    Falha, timeout ou cota do Claude também devolvem
    None — quem chama cai pras reservas de sempre, sem
    interromper a produção. Devolve o texto da resposta
    ou None."""
    chave = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not chave:
        return None
    modelo = (os.environ.get("ANTHROPIC_MODEL", "").strip()
              or "claude-haiku-4-5")
    corpo = {"model": modelo, "max_tokens": max_tokens,
             "messages": [{"role": "user",
                           "content": prompt}]}
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(corpo).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "x-api-key": chave,
                 "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
        partes = [b.get("text", "")
                  for b in resp.get("content", [])
                  if b.get("type") == "text"]
        texto = "".join(partes).strip()
        return texto or None
    except Exception as e:
        log(f"Claude falhou: {e}")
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
        log(f"Groq falhou: {e} — tentando o Claude (plano C)")
        texto = chamar_claude_texto(
            _prompt_reel(candidatos, tema))
        if not texto:
            return None
        dados = _interpretar_pacote(texto, "Claude")
        if dados:
            log("roteiro e legenda gerados pelo Claude "
                "(plano C)")
        return dados
    dados = _interpretar_pacote(texto, "Groq")
    if dados:
        log("roteiro e legenda gerados pelo Groq (plano B)")
    return dados


def _resposta_sim_nao(prompt):
    """Uma pergunta curta (SIM/NÃO) à IA, pela cadeia da casa:
    Gemini (do modelo leve pro mais forte) e, na cota esgotada
    ou na falha geral, o Groq leve de reserva. Devolve o texto
    da resposta ou None se ninguém responder (sem chave, cota
    esgotada ou erro) — quem chama trata o None como 'não sei'
    e segue pras regras de sempre, sem travar a produção."""
    global _GEMINI_ESGOTADO
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if chave and not _GEMINI_ESGOTADO:
        corpo = {"contents": [{"parts": [{"text": prompt}]}]}
        for modelo in MODELOS_GEMINI:
            req = urllib.request.Request(
                GEMINI_URL_BASE + modelo + ":generateContent",
                data=json.dumps(corpo).encode(), method="POST",
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": chave})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    resp = json.loads(r.read())
                return resp["candidates"][0]["content"] \
                    ["parts"][0]["text"]
            except Exception as e:
                if _erro_de_cota(e):
                    _GEMINI_ESGOTADO = True
                    log("cota do Gemini esgotada na pergunta "
                        "curta — Groq assume")
                    break
                log(f"Gemini/{modelo} falhou na pergunta curta: "
                    f"{e} — tentando o próximo")
                continue
    chave_g = os.environ.get("GROQ_API_KEY", "").strip()
    if not chave_g:
        return chamar_claude_texto(prompt)
    corpo = {"model": GROQ_MODELO_LEVE,
             "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(corpo).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + chave_g})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
        return resp["choices"][0]["message"]["content"]
    except Exception as e:
        log(f"Groq falhou na pergunta curta: {e} — "
            "tentando o Claude")
        return chamar_claude_texto(prompt)


def eh_duplicata_semantica(cand, eventos):
    """A CHECAGEM SEMÂNTICA anti-duplicata (a brecha que a
    auditoria de código apontou): o mesmo FATO chega por
    portais diferentes com títulos completamente diferentes —
    a chave canônica e a similaridade de palavras não pegam.
    Antes de produzir, pergunta ao modelo leve: o fato do
    candidato é o MESMO acontecimento de algum dos últimos
    ~60 eventos ENTREGUES ou reservados na fila.
    Antes da pergunta, um portão determinístico por
    palavras-chave (Jaccard do vocabulário do título)
    barra a repetição óbvia sem gastar IA. A lista
    inclui os eventos x: da
    BBB24H PELO TÍTULO salvo (a chave deles é o id numérico —
    é o cruzamento do titulo_ja_entregue, agora também pelo
    significado). Devolve True (é duplicata), False (não é)
    ou None ('não sei': sem IA, sem cota ou resposta fora do
    esperado — quem chama cai pras checagens de sempre e a
    produção NÃO trava)."""
    recentes = [e for e in eventos
                if _status_evento(e) in ("entregue",
                                         "processando")]
    if not recentes:
        return False
    recentes = recentes[-60:]
    # Portão determinístico por PALAVRAS-CHAVE (reforço
    # de 2026-12-11, sem custo de IA): compara o
    # vocabulário do fato (o mesmo conjunto das chaves
    # de evento) com o dos últimos 60 registros
    # (entregues + os reservados da fila recente).
    # Jaccard alto = o mesmo fato com o título
    # reescrito — bloqueia ANTES da pergunta semântica
    # e de qualquer geração de áudio ou vídeo.
    _vocab = set(_palavras_chave(cand["titulo"]))
    if len(_vocab) >= 3:
        for _e in recentes:
            _outro = set(_palavras_chave(
                str(_e.get("titulo", ""))))
            if not _outro:
                continue
            _uniao = len(_vocab | _outro)
            _sim = (len(_vocab & _outro) / _uniao
                    if _uniao else 0)
            if _sim >= 0.55:
                log("duplicata por palavras-chave "
                    f"(similaridade {_sim:.2f}): "
                    f"{cand['titulo'][:60]!r} repete "
                    f"{str(_e.get('titulo', ''))[:60]!r}")
                return True
    entregues = recentes
    lista = "\n".join("- " + str(e.get("titulo", ""))
                      for e in entregues[-60:])
    prompt = (
        "Um post novo tem o título \"" + cand["titulo"]
        + "\" e o resumo \"" + (cand.get("resumo", "") or "")[:300]
        + "\".\nEle é o MESMO acontecimento (o mesmo fato) de "
        "algum destes posts já publicados?\n" + lista
        + "\nResponda SÓ com SIM ou NÃO.")
    resp = _resposta_sim_nao(prompt)
    if resp is None:
        log("checagem semântica indisponível (sem IA/cota) — "
            "valem as checagens de chave/similaridade")
        return None
    r = resp.strip().upper()
    if r.startswith("SIM"):
        return True
    if r.startswith("N"):
        return False
    log("checagem semântica: resposta fora do esperado "
        f"({resp[:40]!r}) — valem as checagens de sempre")
    return None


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
        if any(p in corpo for p in proibido):
            return False
        # História COMPLETA (regra da casa): narração e corpo
        # da legenda não podem terminar no meio da frase.
        if _termina_truncado(d["narracao"]):
            return False
        corpo_leg = d["legenda"].split("Fonte:")[0]
        if _termina_truncado(corpo_leg):
            return False
        return True
    except Exception:
        return False


# ------------------------------------------------------- legenda (modo RSS)
def hashtag_de(palavra):
    s = unicodedata.normalize("NFKD", palavra)
    s = s.encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]", "", s)
    return s[:1].upper() + s[1:] if s else ""


_TAGS_BLOQUEIO = {
    "plot", "twist", "bomba", "urgente", "alerta", "chocante",
    "descobre", "revela", "confirma", "detona", "flagra", "aponta",
    "para", "pode", "ser", "sua", "seu", "suas", "seus", "como",
    "mais", "sobre", "depois", "antes", "contra", "entre", "essa",
    "esse", "esta", "isso", "aquela", "aquele", "onde", "quando",
    "muito", "muita", "novo", "nova", "fala", "falou", "disse",
    "quer", "vai", "vem", "fez", "faz", "sido", "pela", "pelo",
    "pelas", "pelos", "numa", "duma", "que", "dos", "das", "aos",
    "arma", "esconder", "verdade", "irma",
}


def _tag_bloqueada(palavra):
    s = unicodedata.normalize("NFKD", palavra.lower())
    s = s.encode("ascii", "ignore").decode()
    return s in _TAGS_BLOQUEIO


def montar_hashtags(titulo, fonte):
    tags = ["#OxenteVisse"]
    palavras = re.findall(r"[A-Za-zÀ-ú]{4,}", titulo or "")
    # 1ª preferência: nome próprio (Titlecase fora do começo
    # do título) — é o assunto de verdade (#Vanessa, #Bela).
    # Palavra de isca do título (#PLOT, #TWIST) e fragmento
    # fraco (#Descobre, #Pode) ficam de fora — flagrado pelo
    # dono em 2026-12-11.
    proprios = [p for p in palavras[1:]
                if p[:1].isupper() and p[1:].islower()
                and not _tag_bloqueada(p)]
    resto = [p for p in palavras
             if not _tag_bloqueada(p) and p not in proprios]
    for p in proprios + resto:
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
    corpo = cortar_na_frase(resumo, _limite_versao(900, 480, 1500))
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
    resumo = cortar_na_frase(texto_para_fala(resumo), _limite_versao(700, 380, 1150))
    if len(resumo) < 40:
        return ""
    narr = f"{tema}. PARA TUDO! OXENTE! {resumo}"
    return re.sub(r"\s+", " ", narr).strip()


def _corpo_da_legenda(legenda):
    """O corpo da história dentro da legenda montada: o que
    fica entre a linha do PARA TUDO! e a linha da Fonte:."""
    try:
        depois = legenda.split("PARA TUDO! OXENTE!", 1)[1]
        return depois.split("\nFonte:", 1)[0].strip()
    except Exception:
        return ""


def validar_legenda_final(legenda):
    """A legenda só vai pro ar se passar em tudo."""
    tags = re.findall(r"#\w+", legenda)
    checks = {
        "tem PARA TUDO! OXENTE!": "PARA TUDO! OXENTE!" in legenda,
        "corpo completo, sem corte no meio da frase": not _termina_truncado(
            _corpo_da_legenda(legenda)),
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
    aplicam).

    FORMATO (registro["formato"], padrão "reel"): a trava é a
    mesma, mas a MÍDIA muda com o formato — as checagens de
    legenda (1)-(8) valem pra todos; as de mídia se adaptam:
      "reel"          o Reel narrado de sempre: vídeo 1080x1920
                      com duração = narração + 4s, fotos da
                      matéria e capa (itens 9-11 como sempre);
      "video-intacto" BBB24H de post com vídeo: o vídeo da
                      página encaixado no template, com o áudio
                      ORIGINAL — NÃO há narração, então a trava
                      NÃO exige duração de narração nem texto
                      de tela; exige vídeo 1080x1920 com a
                      duração original + 4s do encerramento
                      (registro["duracao_esperada"]) e, se a
                      página tinha áudio (registro
                      ["audio_original"]), o stream de áudio
                      presente no arquivo final. Fotos e capa
                      não se aplicam;
      "carrossel"     BBB24H de post só de fotos: a mídia são
                      os itens do carrossel (registro
                      ["imagens_saida"]) — cada um existe e é
                      1080x1350. Vídeo/fotos-de-cena/capa de
                      Reel não se aplicam."""
    motivos = []
    formato = registro.get("formato") or "reel"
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
    # No vídeo intacto da BBB24H NADA é desenhado sobre o vídeo
    # (sem título queimado, sem narração): a régua de tela dos
    # textos desenhados não se aplica a esse formato.
    if formato != "video-intacto" and (
            _fora_da_tela(registro.get("titulo"))
            or _fora_da_tela(registro.get("narracao"))):
        motivos.append("vídeo: título/narração com caractere fora "
                       "do conjunto seguro de tela (viraria □)")

    if formato == "carrossel":
        # (9c) BBB24H de post só de fotos: a mídia são os itens
        # do carrossel — cada um existe e é 1080x1350 (o modelo
        # da casa). As checagens de vídeo, de foto-de-cena e de
        # capa de Reel (9)-(11) não se aplicam a este formato.
        from PIL import Image
        itens = registro.get("imagens_saida") or []
        if len(itens) < 2:
            motivos.append("carrossel: menos de 2 itens de saída")
        for f in itens:
            if not Path(f).exists():
                motivos.append("carrossel: item de saída "
                               "inexistente")
                break
            try:
                with Image.open(f) as im:
                    tam = im.size
            except Exception:
                motivos.append("carrossel: item de saída ilegível")
                break
            if tam != (1080, 1350):
                motivos.append(f"carrossel: item fora de "
                               f"1080x1350 ({tam[0]}x{tam[1]})")
                break
        return motivos

    # (9) o vídeo existe, é 1080x1920 e tem a duração esperada
    # (tolerância de 1s): no Reel narrado, narração + 4s do
    # encerramento; no vídeo intacto da BBB24H, a duração
    # ORIGINAL do vídeo da página + 4s do encerramento (o
    # registro traz duracao_esperada pronta).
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
        if formato == "video-intacto":
            esperado = float(registro.get("duracao_esperada")
                             or 0)
            rotulo = "a duração original do vídeo + 4s do " \
                     "encerramento"
        elif formato == "sem-narracao":
            esperado = float(registro.get("duracao_esperada")
                             or 0)
            rotulo = "o tempo das fotos + 4s do " \
                     "encerramento"
        else:
            esperado = float(registro.get("duracao_audio")
                             or 0) + 4.0
            rotulo = "a narração + 4s do encerramento"
        if abs(meta["dur"] - esperado) > 1.0:
            motivos.append("vídeo: duração incoerente com "
                           + rotulo)
        if formato == "video-intacto" \
                and registro.get("audio_original") \
                and not _tem_audio(video):
            motivos.append("vídeo: o áudio ORIGINAL da página "
                           "se perdeu no encaixe")

    if formato == "video-intacto":
        # Sem fotos de cena e sem capa neste formato: os itens
        # (10) e (11) não se aplicam — a mídia é o vídeo da
        # própria página, já conferido no item (9).
        return motivos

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
# --------------------------------------------------- portão de marca
# DEFEITO visto pelo Rangel em 2026-12-10 19:06: a fábrica usou
# a LOGO DO G1 como "foto" de uma matéria da PEC/Câmara — a cena
# saiu uma tela vermelha chapada com a marca "g1" gigante. A
# imagem genérica/de marca do portal tinha passado no portão de
# tamanho. Regra da casa: logo/marca da fonte NUNCA é foto.
# O portão de fotos ganha 3 rejeições, valendo pros feeds
# (baixar_imagens) e pra completação web (buscar_fotos_web):
#   (1) URL/NOME de marca ou placeholder (lista abaixo);
#   (2) REUSO: a mesma URL aparecendo como "foto" de matérias
#       DIFERENTES do mesmo lote é o placeholder do portal —
#       foto de verdade é da matéria (registrar_lote, chamada
#       pelo main com os candidatos coletados);
#   (3) VISUAL: o cartão de marca — cor chapada dominante com
#       variedade de cor baixíssima (imagem_parece_marca).
# Se TODAS as fotos de uma matéria caem aqui, ela é pulada
# como "sem foto real" — a regra dura de sempre: nunca a logo.
_PADROES_URL_MARCA = re.compile(
    r"(logo|logotipo|marca|placeholder|sem[-_]?foto|"
    r"no[-_]?image|favicon|brand|sprite|default[-_]?image|"
    r"imagem[-_]?padrao|generica|avatar|1x1|pixel\.|blank\.)",
    re.I)

_URLS_PLACEHOLDER_LOTE = set()


def url_parece_marca(url):
    """(1) A URL/nome do arquivo denuncia imagem de marca ou
    placeholder do portal?"""
    return bool(_PADROES_URL_MARCA.search(url or ""))


def registrar_lote(candidatos):
    """(2) Marca como placeholder toda URL de imagem que
    aparece em MAIS DE UMA matéria do lote de candidatos."""
    dono = {}
    for c in candidatos:
        titulo = c.get("titulo") or ""
        for u in c.get("imagens") or []:
            if u in dono and dono[u] != titulo:
                _URLS_PLACEHOLDER_LOTE.add(u)
            dono.setdefault(u, titulo)
    if _URLS_PLACEHOLDER_LOTE:
        log(f"portão de marca: {len(_URLS_PLACEHOLDER_LOTE)} "
            "URL(s) repetida(s) em matérias diferentes — "
            "placeholder do portal, fora das fotos")


def imagem_parece_marca(img):
    """(3) O cartão de marca: cor chapada dominante + variedade
    de cor baixíssima. Amostragem barata (48x48, cor quantizada
    a 3 bits por canal — a quantização grossa junta os tons do
    antialiasing da marca, que é o que separa o cartão de uma
    foto) e limiares CONSERVADORES, os três JUNTOS: a cor
    dominante cobre ≥ 85% dos pixels, as 3 cores mais comuns
    somam ≥ 97% e a amostra tem no máximo 24 cores distintas.
    Foto real — mesmo de céu ou de parede — varia mais que
    isso (gradiente, textura, sombra); o fundo chapado com a
    marca no meio, não. Medido nas fixtures: o cartão-síntese
    do defeito dá dom 0,94 / top3 0,98 / 8 cores; um céu em
    gradiente dá dom 0,27; uma foto variada, dom 0,01."""
    amostra = img.convert("RGB").resize((48, 48))
    contagem = {}
    for r, g, b in amostra.getdata():
        chave = (r >> 5, g >> 5, b >> 5)
        contagem[chave] = contagem.get(chave, 0) + 1
    total = 48 * 48
    comuns = sorted(contagem.values(), reverse=True)
    dom = comuns[0] / total
    top3 = sum(comuns[:3]) / total
    return dom >= 0.85 and top3 >= 0.97 and len(contagem) <= 24


BLOCKLIST_URL_IMG = ("agoranog1", "plantao", "og-image", "og_image", "share", "default", "placeholder", "marca", "logo")


def imagem_valida_sem_arte_g1(caminho_img: str, url_img: str = "") -> bool:
    """Bloqueia a arte vermelha padrão do G1 ("AGORA NO G1" /
    logo g1) e cards genéricos de qualquer portal (pedido do
    dono, 2026-12-10): URL com cara de arte/share/placeholder
    nem entra; imagem com mais de 42% de pixels de vermelho
    forte (a cor chapada do cartão do G1) é arte, não foto.
    Sem mudar resolução mínima nem corte: quem falha aqui só
    faz o funil pegar a PRÓXIMA foto limpa da matéria."""
    from PIL import Image
    url_low = (url_img or "").lower()
    if any(bad in url_low for bad in BLOCKLIST_URL_IMG):
        return False
    try:
        with Image.open(caminho_img) as img:
            rgb = img.convert("RGB").resize((120, 120))
            pixels = list(rgb.getdata())
            vermelhos = sum(1 for r, g, b in pixels if r > 155 and g < 65 and b < 65)
            if (vermelhos / len(pixels)) > 0.42:
                return False
    except Exception:
        return False
    return True


def baixar_imagens(item, destino, qtd=3):
    """Baixa as fotos da matéria. Devolve a lista de arquivos jpg."""
    if _FOTOS_DO_DONO:
        # CRIAR POST com as fotos do dono: a montagem usa as fotos
        # DELE, não as da matéria (pedido dele, 2026-12-10).
        log(f"baixar_imagens: usando {len(_FOTOS_DO_DONO)} "
            "foto(s) do dono (CRIAR POST)")
        return list(_FOTOS_DO_DONO)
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
        # Portão de marca (o defeito da logo do G1, 2026-12-10):
        # URL de marca/placeholder e URL repetida de outra
        # matéria do lote nem são baixadas.
        if url_parece_marca(u):
            log(f"foto de marca/placeholder pela URL — fora: {u[:70]}")
            continue
        if u in _URLS_PLACEHOLDER_LOTE:
            log("foto repetida em matérias diferentes "
                f"(placeholder do portal) — fora: {u[:70]}")
            continue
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
        if imagem_parece_marca(img):
            log("foto com cara de cartão de marca (cor chapada "
                f"dominante) — fora: {u[:70]}")
            continue
        alvo = destino / f"foto{len(arquivos) + 1}.jpg"
        img.save(alvo, "JPEG", quality=92)
        if not imagem_valida_sem_arte_g1(str(alvo), u):
            log("foto é arte padrão do portal (cartão vermelho/"
                f"genérico) — fora: {u[:70]}")
            try:
                alvo.unlink()
            except OSError:
                pass
            continue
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
        # O portão de marca vale aqui também (a completação web
        # não pode trazer a logo do portal como "foto real").
        if url_parece_marca(u):
            continue
        raw = _baixar_limitado(u, WEB_MAX_BYTES, timeout=20)
        if not raw or len(raw) < 8000:
            continue
        try:
            img = Image.open(__import__("io").BytesIO(raw)).convert("RGB")
        except Exception:
            continue
        if max(img.size) < 1000 or min(img.size) < 560:
            continue
        if imagem_parece_marca(img):
            log("foto web com cara de cartão de marca — fora: "
                + u[:70])
            continue
        h = hashlib.md5(raw).hexdigest()
        if h in vistos:
            continue
        vistos.add(h)
        n = len(list(destino.glob("webfoto*.jpg"))) + 1
        alvo = destino / f"webfoto{n}.jpg"
        img.save(alvo, "JPEG", quality=92)
        if not imagem_valida_sem_arte_g1(str(alvo), u):
            log("foto web é arte padrão do portal — fora: "
                + u[:70])
            try:
                alvo.unlink()
            except OSError:
                pass
            continue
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


def _tem_audio(arquivo):
    """True se o arquivo tem stream de áudio (ffprobe). É a
    régua da trava pro vídeo intacto da BBB24H: se o vídeo da
    página tinha áudio, o arquivo final TEM que ter também —
    o áudio original é intocável naquele formato."""
    if not arquivo or not Path(arquivo).exists():
        return False
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0",
         str(arquivo)], capture_output=True, text=True)
    return r.returncode == 0 and "audio" in (r.stdout or "")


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


def _faixa_anunciante(tela):
    """A logo do ANUNCIANTE na faixa branca inferior da capa
    (150px, y 1770..1920): se existir assets/logo_anunciante.png
    (gravada pelo bot com o comando LOGO ANUNCIANTE), desenha a
    imagem CENTRALIZADA na faixa e devolve True. Arquivo ausente
    ou qualquer erro = False, e a capa segue com o texto
    'SUA LOGO AQUI' de sempre — nunca trava a produção."""
    try:
        caminho = RAIZ / "assets" / "logo_anunciante.png"
        if not caminho.exists():
            return False
        from PIL import Image
        img = Image.open(caminho).convert("RGBA")
        escala = min(120 / img.height, 900 / img.width, 1.0)
        if escala < 1.0:
            img = img.resize(
                (max(1, round(img.width * escala)),
                 max(1, round(img.height * escala))))
        x = (1080 - img.width) // 2
        y = 1770 + (150 - img.height) // 2
        tela.paste(img, (x, y), img)
        log("capa: faixa com a logo do anunciante")
        return True
    except Exception as e:
        log(f"capa: logo do anunciante falhou ({e}) — texto no lugar")
        return False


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
        # Faixa branca do anunciante: com a imagem do anunciante
        # gravada (assets/logo_anunciante.png), ela vai
        # centralizada na faixa; sem ela, o texto de sempre.
        if not _faixa_anunciante(tela):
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


# ---------------------------------------------------------------- carrossel
def gerar_carrossel(titulo, fotos, prefixo):
    """O CARROSSEL da BBB24H (post só de fotos), no modelo da
    casa — o mesmo desenho do carrossel da ponte, confirmado
    pelo Rangel em 2026-12-09 (1080x1350, 4:5):
      item 1 (o cartão): fundo branco, cabeçalho 100% Oxente
      Visse (logo redonda + "Oxente Visse" + @oxentevisse.br
      em cinza), a manchete em negrito em até 2 linhas e as
      fotos lado a lado ocupando a largura toda, com a logo
      redonda CARIMBADA no meio da junção das fotos;
      item 2 (as fotos cheias): as mesmas fotos lado a lado,
      em tamanho cheio, sem texto — só a logo discreta no
      canto inferior direito.
    As fotos entram pelas células da capa (_celula_capa: cover
    com foco nos rostos; fit sobre o fundo desfocado quando o
    cover comeria a foto). FOTO ÚNICA (o post só tinha uma foto
    aproveitável, mesmo depois da completação web): o cartão
    leva a foto em LARGURA CHEIA e o item 2 é a foto sozinha
    em tela cheia — é o tratamento documentado da foto única,
    sem inventar segunda foto.
    Devolve (item1, item2) ou None (sem foto distinta ou erro
    de composição) — nunca trava a produção."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        distintas = _fotos_distintas(fotos)
        if not distintas:
            log("carrossel pulado: nenhuma foto distinta "
                "utilizável")
            return None
        prefixo = Path(prefixo)
        item1 = prefixo.with_name(prefixo.name + "-1.png")
        item2 = prefixo.with_name(prefixo.name + "-2.png")

        def celula(arq, cw, ch):
            return _celula_capa(Image.open(arq).convert("RGB"),
                                cw, ch)

        # ---------- item 1: o cartão ----------
        tela = Image.new("RGB", (1080, 1350), (255, 255, 255))
        d = ImageDraw.Draw(tela)
        logo92 = _logo_redonda(92)
        tela.paste(logo92, (48, 38), logo92)
        f_nome = ImageFont.truetype(FONT, 47)
        try:
            f_user = ImageFont.truetype(FONT_REG, 34)
        except Exception:
            f_user = f_nome
        d.text((164, 40), "Oxente Visse", font=f_nome,
               fill=(17, 17, 17))
        d.text((164, 97), "@oxentevisse.br", font=f_user,
               fill=(110, 110, 110))
        # Manchete: até 2 linhas, reduzindo a fonte; se nem na
        # menor couber, a 2ª linha é truncada com reticências
        # (o mesmo comportamento do carrossel da ponte).
        texto = limpar_texto_tela(titulo)
        f_man, linhas = None, []
        for fs in (58, 54, 50, 46, 42, 38):
            f_man = ImageFont.truetype(FONT, fs)
            linhas = _quebrar_largura(d, texto, f_man, 984)
            if len(linhas) <= 2:
                break
        if len(linhas) > 2:
            primeira, resto = linhas[0], " ".join(linhas[1:])
            while resto and d.textlength(resto + "…",
                                         font=f_man) > 984:
                resto = resto[:-1].rstrip()
            linhas = [primeira, (resto + "…") if resto else ""]
        y = 160
        passo = int(f_man.size * 1.16)
        for ln in linhas:
            d.text((48, y), ln, font=f_man, fill=(17, 17, 17))
            y += passo
        topo = y + 30
        alt = 1350 - topo
        if alt < 300:
            log("carrossel pulado: manchete longa demais, sem "
                "área pras fotos")
            return None
        if len(distintas) >= 2:
            tela.paste(celula(distintas[0], 537, alt), (0, topo))
            tela.paste(celula(distintas[1], 537, alt),
                       (543, topo))
        else:
            tela.paste(celula(distintas[0], 1080, alt), (0, topo))
        # Carimbo: a logo redonda no meio da junção (ou no
        # centro, com foto única), na altura do meio das fotos.
        cy = topo + alt // 2
        d.ellipse([540 - 96, cy - 96, 540 + 96, cy + 96],
                  fill=(255, 255, 255))
        logo180 = _logo_redonda(180)
        tela.paste(logo180, (540 - 90, cy - 90), logo180)
        tela.save(item1, "PNG")

        # ---------- item 2: as fotos cheias ----------
        tela2 = Image.new("RGB", (1080, 1350), (255, 255, 255))
        if len(distintas) >= 2:
            tela2.paste(celula(distintas[0], 537, 1350), (0, 0))
            tela2.paste(celula(distintas[1], 537, 1350),
                        (543, 0))
        else:
            tela2.paste(celula(distintas[0], 1080, 1350), (0, 0))
        d2 = ImageDraw.Draw(tela2)
        d2.ellipse([1080 - 28 - 104, 1350 - 28 - 104,
                    1080 - 28, 1350 - 28], fill=(255, 255, 255))
        logo96 = _logo_redonda(96)
        tela2.paste(logo96, (1080 - 28 - 100, 1350 - 28 - 100),
                    logo96)
        tela2.save(item2, "PNG")
        log(f"carrossel pronto: {item1.name} + {item2.name} "
            f"({len(distintas)} foto(s) distinta(s))")
        return item1, item2
    except Exception as e:
        log(f"carrossel falhou ({e}) — post não rendeu")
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



def _acabamento_audio(audio):
    """Acabamento da narração (pacote editorial de
    2026-12-11): apara os silêncios longos ENTRE as
    frases (trecho de silêncio acima de ~0,7s vira
    ~0,25s, a fala fica contínua e conversacional) e
    aplica fade-in de 0,15s e fade-out de 0,45s.
    Devolve o caminho do áudio acabado — ou o
    original, se qualquer passo falhar (o acabamento
    nunca trava a produção)."""
    try:
        bruto = WORK / "narracao_bruta.mp3"
        r = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i",
             str(audio),
             "-af", ("silenceremove=stop_periods=-1:"
                     "stop_duration=0.7:"
                     "stop_threshold=-42dB:"
                     "stop_silence=0.25"),
             str(bruto)],
            capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not bruto.exists():
            return audio
        dur = duracao_audio(bruto)
        if dur <= 0:
            return audio
        saida = WORK / "narracao_final.mp3"
        ini_fade = max(0.0, dur - 0.45)
        r = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i",
             str(bruto),
             "-af", (f"afade=t=in:st=0:d=0.15,"
                     f"afade=t=out:st={ini_fade:.2f}"
                     ":d=0.45"),
             str(saida)],
            capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not saida.exists():
            return audio
        log(f"acabamento de áudio: "
            f"{duracao_audio(audio):.1f}s -> {dur:.1f}s "
            "(silêncios aparados + fades)")
        return saida
    except Exception as e:
        log(f"acabamento de áudio falhou ({e}) — "
            "áudio original mantido")
        return audio


def _tempos_whisper(audio):
    """Tempos por PALAVRA da narração, pelo Whisper da
    Groq (verbose_json com granularidade de palavra).
    Devolve [(inicio, fim, palavra)] ou None (sem
    GROQ_API_KEY ou qualquer falha) — sem ele, a
    legenda usa os tempos proporcionais."""
    chave = os.environ.get("GROQ_API_KEY", "").strip()
    if not chave:
        return None
    try:
        import io
        limite = ("---------------------------"
                  + hashlib.md5(
                      os.urandom(16)).hexdigest())
        corpo = io.BytesIO()
        for nome, valor in [
                ("model", "whisper-large-v3-turbo"),
                ("language", "pt"),
                ("response_format", "verbose_json"),
                ("timestamp_granularities[]", "word")]:
            corpo.write(
                f"--{limite}\r\nContent-Disposition: "
                f'form-data; name="{nome}"\r\n\r\n'
                f"{valor}\r\n".encode())
        corpo.write(
            f"--{limite}\r\nContent-Disposition: "
            f'form-data; name="file"; '
            f'filename="narracao.mp3"\r\n'
            f"Content-Type: audio/mpeg\r\n\r\n"
            .encode())
        corpo.write(pathlib.Path(audio).read_bytes())
        corpo.write(f"\r\n--{limite}--\r\n".encode())
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/audio/"
            "transcriptions",
            data=corpo.getvalue(), method="POST",
            headers={
                "Authorization": f"Bearer {chave}",
                "Content-Type":
                    "multipart/form-data; boundary="
                    f"{limite}"})
        with urllib.request.urlopen(req, timeout=120)                 as resp:
            dados = json.loads(resp.read())
        palavras = []
        for w in dados.get("words") or []:
            texto_w = (w.get("word") or "").strip()
            if texto_w:
                palavras.append((float(w["start"]),
                                 float(w["end"]), texto_w))
        if palavras:
            log(f"legenda: {len(palavras)} palavras com "
                "tempo real do Whisper")
        return palavras or None
    except Exception as e:
        log(f"tempos do Whisper indisponíveis ({e}) "
            "— legenda proporcional")
        return None


def _blocos_legenda(narracao, dur_total, audio=None):
    """Quebra a narração em blocos curtos de legenda
    editorial (2 a 4 palavras por vez) com o tempo de
    cada bloco. Com os tempos do Whisper, os blocos
    nascem das palavras REALMENTE faladas (sincronia
    de verdade); sem Whisper, os tempos são
    proporcionais à posição das palavras no roteiro
    (o TTS fala em ritmo quase constante). Devolve
    [(inicio, fim, texto)]."""
    palavras = [p for p in narracao.split() if p]
    if not palavras or dur_total <= 0:
        return []
    tempos = _tempos_whisper(audio) if audio else None
    if tempos:
        grupos = [tempos[i:i + 3]
                  for i in range(0, len(tempos), 3)]
        if len(grupos) > 1 and len(grupos[-1]) == 1:
            grupos[-2] = grupos[-2] + grupos[-1]
            grupos.pop()
        return [(max(0.0, g[0][0]),
                 min(dur_total, g[-1][1]),
                 " ".join(w for _, _, w in g))
                for g in grupos]
    grupos = [palavras[i:i + 3]
              for i in range(0, len(palavras), 3)]
    if len(grupos) > 1 and len(grupos[-1]) == 1:
        grupos[-2].append(grupos[-1][0])
        grupos.pop()
    spp = dur_total / len(palavras)
    blocos, k = [], 0
    for g in grupos:
        ini = k * spp
        k += len(g)
        blocos.append((ini, min(dur_total, k * spp),
                       " ".join(g)))
    return blocos


def _cortes(dur_total, n_fotos):
    """Cortes dinâmicos de 2,5s a 4s sobre a narração:
    quantos cortes couberem no áudio, as fotos em
    ciclo e o movimento de câmera alternando entre
    aproximar, afastar e deslizar pros lados — ritmo
    de edição humana. Devolve [{ini, fim, foto, mov}].
    """
    if dur_total <= 5 or n_fotos <= 1:
        n = max(1, n_fotos)
    else:
        n = int(round(dur_total / 3.2))
        n = max(n_fotos, min(16, n))
        while n > 1 and dur_total / n < 2.5:
            n -= 1
        while dur_total / n > 4.0:
            n += 1
    dur = dur_total / n
    movs = ("in", "out", "panx", "pany")
    return [{"ini": i * dur, "fim": (i + 1) * dur,
             "foto": i % n_fotos, "mov": movs[i % 4]}
            for i in range(n)]


def _faixa_achadinho():
    """Faixa de palavras da narração do achadinho:
    o vídeo é CURTO (15–20s de fala). O REFAZER
    (curta/longa) mexe na faixa sem sair do estilo."""
    if _VERSAO_REF and _VERSAO_REF[-1] == "curta":
        return "30 a 38"
    if _VERSAO_REF and _VERSAO_REF[-1] == "longa":
        return "50 a 58"
    return "38 a 50"


def _cortes_achadinho(dur_total, n_midia):
    """Cortes do review: 2,5s a 3,5s cada, a mídia
    em ciclo e o movimento de câmera alternando
    (zoom-in, zoom-out, pan lateral e vertical)."""
    n_midia = max(1, n_midia)
    if dur_total <= 3.5:
        n = 1
    else:
        n = int(round(dur_total / 3.0))
        n = max(n_midia, n)
        while n > 1 and dur_total / n < 2.5:
            n -= 1
        while dur_total / n > 3.5:
            n += 1
    dur = dur_total / n
    movs = ("in", "out", "panx", "pany")
    return [{"ini": i * dur, "fim": (i + 1) * dur,
             "foto": i % n_midia, "mov": movs[i % 4]}
            for i in range(n)]

def _zoom_mov(mov, frames):
    """Expressões (z, x, y) do zoompan pro movimento
    do corte. O zoom é de no máximo 5% e a foto entra
    a 92% do quadro: a janela do zoompan nunca alcança
    a foto — ela aparece INTEIRA o corte todo (só a
    margem desfocada é que entra/sai do quadro)."""
    centro_x = "iw/2-(iw/zoom/2)"
    centro_y = "ih/2-(ih/zoom/2)"
    if mov == "in":
        return (f"1+0.03*on/{frames}", centro_x,
                centro_y)
    if mov == "out":
        return (f"1.03-0.03*on/{frames}", centro_x,
                centro_y)
    if mov == "panx":
        return ("1.05",
                f"(iw-iw/zoom)*(0.35+0.3*on/{frames})",
                centro_y)
    return ("1.05", centro_x,
            f"(ih-ih/zoom)*(0.35+0.3*on/{frames})")

def renderizar(fotos, audio, titulo, narracao, saida, capa=None,
               clipe=None, clipe_meta=None):
    """Monta o Reel 1080x1920 na EDIÇÃO PROFISSIONAL
    (pacote de 2026-12-11): a foto entra INTEIRA e
    nítida (encaixe a 92%) sobre o fundo desfocado
    dela mesma — nada de tarja, caixa ou título sobre
    a imagem. Cortes dinâmicos de 2,5s a 4s com o
    movimento de câmera alternando, legenda editorial
    em blocos curtos de 2 a 4 palavras sincronizados
    com a fala na zona segura inferior (sem caixa,
    só contorno fino e sombra suave) e a narração com
    o acabamento de áudio (silêncios aparados + fades).
    Com `capa` (a imagem do cartão expandido), o vídeo
    ABRE com ela: a capa é o visual dos primeiros
    ~2,5s do corte 1 (a narração toca por cima) e o
    visual do corte 1 entra pelo restante.
    Com `clipe` (o vídeo da própria matéria), os
    cortes usam trechos MUDOS dele em vez das fotos —
    o áudio original do clipe nunca entra, quem fala
    é a narração TTS (regra da casa)."""
    audio = _acabamento_audio(audio)
    dur_total = duracao_audio(audio)
    n = len(fotos)
    cortes = _cortes(dur_total, n)
    nc = len(cortes)
    logo = logo_transparente()
    if clipe and not clipe_meta:
        log("clipe sem metadados — ignorando o clipe")
        clipe = None
    capa_frames = 0
    if capa:
        # A capa mora DENTRO do corte 1: ela toma os
        # primeiros frames e o visual do corte 1 fica
        # com o resto (total do corte intacto).
        dur_corte1 = cortes[0]["fim"] - cortes[0]["ini"]
        capa_frames = min(round(CAPA_DUR * FPS),
                          max(1, round(dur_corte1 * FPS)) - 1)
        if capa_frames < 1:
            capa_frames = 0
    # Índice da entrada do clipe no ffmpeg: depois de
    # fotos, áudio, encerramento, silêncio, logo e
    # (se houver) capa.
    idx_clipe = None
    if clipe:
        idx_clipe = n + 4 + (1 if capa_frames else 0)
    partes = [f"[{n + 3}:v]scale=200:200,split={nc}"
              + "".join(f"[lg{i}]" for i in range(nc))]
    # Cada foto é dividida entre os cortes que a usam
    # (um fluxo por corte; dentro do corte ela se
    # divide de novo em fundo + frente).
    usos = {}
    for ci, corte in enumerate(cortes):
        usos.setdefault(corte["foto"], []).append(ci)
    for p, lista in usos.items():
        partes.append(
            f"[{p}:v]split={len(lista)}"
            + "".join(f"[sp{p}_{j}]"
                      for j in range(len(lista))))
    for i, corte in enumerate(cortes):
        frames = max(1, round(
            (corte["fim"] - corte["ini"]) * FPS))
        if i == 0 and capa_frames:
            frames = max(1, frames - capa_frames)
        if clipe:
            # Corte com trecho do vídeo da matéria: cada
            # corte pega um trecho novo do clipe (o
            # corte 1 começa depois da capa).
            fx, fy = [(0.50, 0.38), (0.35, 0.30),
                      (0.65, 0.45)][i % 3]
            inicio = corte["ini"] + (
                capa_frames / FPS if i == 0 else 0.0)
            base = _filtro_clipe(idx_clipe, i, frames,
                                 inicio, fx, fy,
                                 clipe_meta)
        else:
            # EDIÇÃO LIMPA: a foto INTEIRA (encaixe a
            # 92%, 100% visível) sobre o fundo
            # desfocado dela mesma ampliada; o
            # movimento de câmera do corte é um zoompan
            # suave sobre o quadro composto — a janela
            # nunca alcança a foto (ver _zoom_mov).
            p = corte["foto"]
            j = usos[p].index(i)
            z, zx, zy = _zoom_mov(corte["mov"], frames)
            base = (
                f"[sp{p}_{j}]split=2[cbg{i}][cfg{i}];"
                f"[cbg{i}]scale=1080:1920:"
                "force_original_aspect_ratio=increase,"
                "crop=1080:1920,gblur=sigma=50,setsar=1,"
                f"format=yuv420p[cbb{i}];"
                f"[cfg{i}]scale=993:1766:"
                "force_original_aspect_ratio=decrease,"
                f"setsar=1,format=rgba[cfgf{i}];"
                f"[cbb{i}][cfgf{i}]"
                "overlay=(W-w)/2:(H-h)/2,setsar=1,"
                f"zoompan=z='{z}':x='{zx}':y='{zy}'"
                f":d={frames}:s=1080x1920:fps={FPS},"
                f"format=yuv420p[b{i}]")
        partes.append(
            base + ";"
            f"[b{i}][lg{i}]overlay=x=W-w-40:y=40"
            f":shortest=1,format=yuv420p[v{i}]")
    partes.append(
        f"[{n + 1}:v]scale=1080:1920:"
        "force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,"
        f"fps={FPS},format=yuv420p[vf]")
    if capa_frames:
        # A capa é a ÚLTIMA entrada (índice n+4, depois
        # da logo): imagem parada, exatamente
        # capa_frames frames.
        partes.append(
            f"[{n + 4}:v]scale=1080:1920:"
            "force_original_aspect_ratio=increase,crop=1080:1920,"
            f"setsar=1,fps={FPS},format=yuv420p,"
            f"trim=end_frame={capa_frames},setpts=PTS-STARTPTS[vcapa]")
    videos = "".join(f"[v{i}]" for i in range(nc))
    if capa_frames:
        videos = "[vcapa]" + videos
        partes.append(
            f"{videos}concat=n={nc + 1}:v=1:a=0[vimg]")
    else:
        partes.append(
            f"{videos}concat=n={nc}:v=1:a=0[vimg]")
    # LEGENDA EDITORIAL: blocos curtos de 2 a 4
    # palavras sincronizados com a fala, na zona
    # segura inferior (y=1490, acima dos botões do
    # Reels), tipografia limpa de alto contraste com
    # contorno fino e sombra suave — SEM caixa e sem
    # nada tampando a imagem.
    blocos = _blocos_legenda(narracao, dur_total, audio)
    rotulo_video = "[vimg]"
    if blocos:
        cadeia = "[vimg]"
        for k, (ini, fim, texto) in enumerate(blocos):
            tf = WORK / f"_sub_{k + 1}.txt"
            tf.write_text(texto, encoding="utf-8")
            cadeia += (
                f"drawtext=fontfile={FONT}"
                f":textfile={tf}:expansion=none"
                f":fontsize=54:fontcolor=white"
                f":borderw=2:bordercolor=black"
                f":shadowcolor=black@0.5:shadowx=2"
                f":shadowy=2:x=(w-text_w)/2:y=1490"
                f":enable='between(t,{ini:.2f},"
                f"{fim:.2f})',")
        partes.append(cadeia.rstrip(",") + "[vleg]")
        rotulo_video = "[vleg]"
    partes.append(f"[{n}:a]aresample=48000,asetpts=N/SR/TB[a0]")
    partes.append(f"[{n + 2}:a]aresample=48000,asetpts=N/SR/TB[a1]")
    partes.append(
        f"{rotulo_video}[a0][vf][a1]concat=n=2:v=1:a=1[v][a]")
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


def renderizar_sem_narracao(fotos, saida, capa=None):
    """SEM NARRAÇÃO (pedido do dono, 2026-12-12): o
    template da casa com as fotos DELE, mas SEM
    locução — nenhum TTS é gerado nem aplicado. As
    fotos entram inteiras a 92% sobre o fundo
    desfocado delas mesmas, cortes de 2,5–4s com o
    movimento de câmera alternando, a capa-cartão
    abrindo (quando há), a logo no canto e o
    encerramento de 4s — com uma trilha SILENCIOSA:
    o vídeo sai mudo, pronto pra ele pôr a música
    que quiser no Instagram/TikTok. Devolve
    (ok, duração das cenas) — a duração volta pro
    registro conferir na trava final."""
    n = len(fotos)
    if n < 1:
        return False, 0.0
    cortes = _cortes(3.2 * n, n)
    nc = len(cortes)
    dur_cenas = sum(c["fim"] - c["ini"] for c in cortes)
    logo = logo_transparente()
    capa_frames = 0
    if capa:
        dur_corte1 = cortes[0]["fim"] - cortes[0]["ini"]
        capa_frames = min(round(CAPA_DUR * FPS),
                          max(1, round(dur_corte1 * FPS)) - 1)
        if capa_frames < 1:
            capa_frames = 0
    # Entradas do ffmpeg: fotos (0..n-1), logo (n),
    # encerramento (n+1), silêncio (n+2), capa (n+3).
    partes = [f"[{n}:v]scale=200:200,split={nc}"
              + "".join(f"[lg{i}]" for i in range(nc))]
    usos = {}
    for ci, corte in enumerate(cortes):
        usos.setdefault(corte["foto"], []).append(ci)
    for p, lista in usos.items():
        partes.append(
            f"[{p}:v]split={len(lista)}"
            + "".join(f"[sp{p}_{j}]"
                      for j in range(len(lista))))
    for i, corte in enumerate(cortes):
        frames = max(1, round(
            (corte["fim"] - corte["ini"]) * FPS))
        if i == 0 and capa_frames:
            frames = max(1, frames - capa_frames)
        p = corte["foto"]
        j = usos[p].index(i)
        z, zx, zy = _zoom_mov(corte["mov"], frames)
        partes.append(
            f"[sp{p}_{j}]split=2[cbg{i}][cfg{i}];"
            f"[cbg{i}]scale=1080:1920:"
            "force_original_aspect_ratio=increase,"
            "crop=1080:1920,gblur=sigma=50,setsar=1,"
            f"format=yuv420p[cbb{i}];"
            f"[cfg{i}]scale=993:1766:"
            "force_original_aspect_ratio=decrease,"
            f"setsar=1,format=rgba[cfgf{i}];"
            f"[cbb{i}][cfgf{i}]"
            "overlay=(W-w)/2:(H-h)/2,setsar=1,"
            f"zoompan=z='{z}':x='{zx}':y='{zy}'"
            f":d={frames}:s=1080x1920:fps={FPS},"
            f"format=yuv420p[b{i}];"
            f"[b{i}][lg{i}]overlay=x=W-w-40:y=40"
            f":shortest=1,format=yuv420p[v{i}]")
    partes.append(
        f"[{n + 1}:v]scale=1080:1920:"
        "force_original_aspect_ratio=increase,"
        "crop=1080:1920,setsar=1,"
        f"fps={FPS},format=yuv420p[vf]")
    if capa_frames:
        partes.append(
            f"[{n + 3}:v]scale=1080:1920:"
            "force_original_aspect_ratio=increase,"
            "crop=1080:1920,setsar=1,"
            f"fps={FPS},format=yuv420p,"
            f"trim=end_frame={capa_frames},"
            "setpts=PTS-STARTPTS[vcapa]")
    videos = "".join(f"[v{i}]" for i in range(nc))
    if capa_frames:
        videos = "[vcapa]" + videos
        partes.append(
            f"{videos}concat=n={nc + 1}:v=1:a=0[vimg]")
    else:
        partes.append(
            f"{videos}concat=n={nc}:v=1:a=0[vimg]")
    partes.append("[vimg][vf]concat=n=2:v=1:a=0[v]")
    partes.append(
        f"[{n + 2}:a]aresample=48000,asetpts=N/SR/TB[a]")
    filtro = ";".join(partes)
    cmd = ["ffmpeg", "-y"]
    for foto in fotos:
        cmd += ["-i", str(foto)]
    cmd += ["-loop", "1", "-t", f"{dur_cenas:.3f}",
            "-i", str(logo)]
    cmd += ["-loop", "1", "-t", "4", "-i", str(FINAL)]
    cmd += ["-f", "lavfi", "-t", f"{dur_cenas + 4:.3f}",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000"]
    if capa_frames:
        cmd += ["-loop", "1", "-t",
                f"{capa_frames / FPS:.3f}", "-i", str(capa)]
    cmd += ["-filter_complex", filtro, "-map", "[v]",
            "-map", "[a]", "-c:v", "libx264", "-preset",
            "veryfast", "-crf", "20", "-c:a", "aac",
            "-b:a", "160k", "-movflags", "+faststart",
            str(saida)]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       timeout=600)
    if r.returncode != 0:
        log("ffmpeg (sem narração) falhou:\n"
            + (r.stderr or "")[-1500:])
        return False, 0.0
    log(f"vídeo SEM NARRAÇÃO pronto: {saida} "
        f"({dur_cenas + 4:.1f}s, mudo)")
    return True, dur_cenas


def renderizar_achadinho(fotos, audio, narracao,
                         saida, video_produto=None):
    """Montagem EXCLUSIVA do achadinho (pedido dele,
    2026-12-11): vídeo curto de produto (15–20s),
    100% visual do produto. A foto entra INTEIRA e
    nítida sobre o fundo desfocado dela mesma; com
    vídeo (do anúncio ou do dono), os cortes são
    trechos MUDOS dele. Cortes de 2,5–3,5s com
    zoom/pan suaves, legenda editorial em blocos de
    2 a 4 palavras sincronizados com a fala, na zona
    segura inferior. SEM logo da casa, SEM
    capa-cartão e SEM o encerramento de fofoca —
    quem aparece é o produto e quem fala é a
    narração do review."""
    audio = _acabamento_audio(audio)
    dur_total = duracao_audio(audio)
    if dur_total <= 0:
        return False
    meta_vid = None
    if video_produto and Path(video_produto).exists():
        meta_vid = _meta_video(video_produto)
        if not meta_vid:
            video_produto = None
    n_mid = 1 if meta_vid else max(1, len(fotos))
    cortes = _cortes_achadinho(dur_total, n_mid)
    nc = len(cortes)
    partes = []
    usos = {}
    if not meta_vid:
        for c in cortes:
            usos[c["foto"]] = usos.get(c["foto"], 0) + 1
        for p, qtd in usos.items():
            if qtd > 1:
                partes.append(
                    f"[{p}:v]split={qtd}" + "".join(
                        f"[sp{p}_{j}]"
                        for j in range(qtd)))
    cont = {p: 0 for p in usos}
    rotulos = []
    focos = [(0.50, 0.38), (0.35, 0.30),
             (0.65, 0.30), (0.50, 0.55)]
    for i, c in enumerate(cortes):
        frames = max(1, round((c["fim"] - c["ini"])
                              * FPS))
        if meta_vid:
            seg = frames / FPS
            dur_vid = meta_vid.get("duracao") or 0
            inicio = (c["ini"] % max(0.5, dur_vid - seg)
                      if dur_vid > seg else 0.0)
            fx, fy = focos[i % 4]
            partes.append(_filtro_clipe(
                len(fotos) + 1, i, frames, inicio, fx,
                fy, meta_vid))
            rotulos.append(f"[b{i}]")
            continue
        p = c["foto"]
        j = cont[p]
        cont[p] += 1
        src = (f"[sp{p}_{j}]" if usos[p] > 1
               else f"[{p}:v]")
        z, x, y = _zoom_mov(c["mov"], frames)
        partes.append(
            f"{src}split=2[abg{i}][afg{i}];"
            f"[abg{i}]scale=1080:1920:"
            "force_original_aspect_ratio=increase,"
            "crop=1080:1920,gblur=sigma=50,"
            f"fps={FPS},setsar=1,format=yuv420p"
            f"[bg{i}];"
            f"[afg{i}]scale=993:1766:"
            "force_original_aspect_ratio=decrease,"
            f"fps={FPS},setsar=1,format=rgba[fg{i}];"
            f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,"
            f"zoompan=z='{z}':x='{x}':y='{y}'"
            f":d={frames}:s=1080x1920:fps={FPS},"
            f"trim=end_frame={frames}[s{i}]")
        rotulos.append(f"[s{i}]")
    partes.append(
        "".join(rotulos)
        + f"concat=n={nc}:v=1:a=0[vimg]")
    blocos = _blocos_legenda(narracao, dur_total,
                             audio)
    rotulo_video = "[vimg]"
    if blocos:
        cadeia = "[vimg]"
        for k, (ini, fim, texto) in enumerate(blocos):
            tf = WORK / f"_suba_{k + 1}.txt"
            tf.write_text(texto, encoding="utf-8")
            cadeia += (
                f"drawtext=fontfile={FONT}"
                f":textfile={tf}:expansion=none"
                f":fontsize=54:fontcolor=white"
                f":borderw=2:bordercolor=black"
                f":shadowcolor=black@0.5:shadowx=2"
                f":shadowy=2:x=(w-text_w)/2:y=1490"
                f":enable='between(t,{ini:.2f},"
                f"{fim:.2f})',")
        partes.append(cadeia.rstrip(",") + "[vleg]")
        rotulo_video = "[vleg]"
    partes.append(
        f"[{len(fotos)}:a]aresample=48000,"
        "asetpts=N/SR/TB[a]")
    filtro = ";".join(partes)
    cmd = ["ffmpeg", "-y"]
    for foto in fotos:
        cmd += ["-i", str(foto)]
    cmd += ["-i", str(audio)]
    if meta_vid:
        cmd += ["-stream_loop", "-1", "-i",
                str(video_produto)]
    cmd += ["-filter_complex", filtro,
            "-map", rotulo_video, "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "20", "-c:a", "aac", "-b:a",
            "160k", "-movflags", "+faststart",
            str(saida)]
    r = subprocess.run(cmd, capture_output=True,
                       text=True, timeout=600)
    if r.returncode != 0:
        log("ffmpeg do achadinho falhou:\n"
            + (r.stderr or "")[-1500:])
        return False
    log(f"achadinho pronto: {saida} "
        f"({dur_total:.1f}s)")
    return True

def renderizar_video_pagina(arquivo, meta, saida):
    """O vídeo INTACTO da página dentro do template da casa —
    é a forma final da BBB24H pros posts com vídeo (Rangel,
    2026-12-10 18:44: "os vídeos que vem não mudar, permanece
    o áudio deles das páginas" + "colocar o vídeo no nosso
    template" + "criamos só a legenda").

    O que o template faz, e SÓ isso: encaixa o vídeo INTEIRO
    (fit) no quadro 1080x1920 sobre o fundo desfocado dele
    mesmo (nada é cortado), carimba a logo da casa no canto
    superior direito (a identidade, como em toda cena) e
    fecha com os 4s do encerramento SIGA/COMENTE/COMPARTILHE.
    O que ele NÃO faz: sem narração, sem deixar mudo (o ÁUDIO
    É O ORIGINAL do vídeo da página, do começo ao fim dele),
    sem texto queimado sobre o vídeo, sem remontar o conteúdo.
    Se o vídeo da página não tiver áudio, o trecho dele vai
    com silêncio (não há áudio a preservar) e o fato é
    registrado no log. Devolve True/False."""
    dur = float(meta["dur"])
    tem_audio = _tem_audio(arquivo)
    if not tem_audio:
        log("vídeo da página sem stream de áudio — o trecho "
            "dele vai em silêncio (não há áudio a preservar)")
    logo = logo_transparente()
    # Índices das entradas do ffmpeg: 0 = o vídeo da página,
    # 1 = o encerramento, 2 = o silêncio (do encerramento, ou
    # o do trecho do vídeo quando ele não tem áudio — aí o
    # silêncio do encerramento é a entrada 3), e a logo por
    # último (3 com áudio, 4 sem áudio).
    idx_logo = 3 if tem_audio else 4
    partes = [
        "[0:v]split=2[bgs][fgs];"
        "[bgs]scale=1080:1920:force_original_aspect_ratio="
        "increase,crop=1080:1920,gblur=sigma=50,setsar=1,"
        f"fps={FPS},format=yuv420p[bg];"
        "[fgs]scale=1080:1920:force_original_aspect_ratio="
        "decrease,setsar=1,"
        f"fps={FPS},format=yuv420p[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2[vv0];"
        f"[{idx_logo}:v]scale=200:200[lg];"
        "[vv0][lg]overlay=x=W-w-40:y=40:shortest=1[vv];"
        "[1:v]scale=1080:1920:force_original_aspect_ratio="
        "increase,crop=1080:1920,setsar=1,"
        f"fps={FPS},format=yuv420p[vf]",
    ]
    if tem_audio:
        partes.append("[0:a]aresample=48000,asetpts=N/SR/TB[a0]")
        idx_silencio = 2
    else:
        partes.append("[2:a]aresample=48000,asetpts=N/SR/TB[a0]")
        idx_silencio = 3
    partes.append(
        f"[{idx_silencio}:a]aresample=48000,asetpts=N/SR/TB[a1]")
    partes.append("[vv][a0][vf][a1]concat=n=2:v=1:a=1[v][a]")
    filtro = ";".join(partes)

    cmd = ["ffmpeg", "-y", "-i", str(arquivo)]
    cmd += ["-loop", "1", "-t", "4", "-i", str(FINAL)]
    if tem_audio:
        cmd += ["-f", "lavfi", "-t", "4",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    else:
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        cmd += ["-f", "lavfi", "-t", "4",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    cmd += ["-loop", "1", "-t", f"{dur + 4:.3f}", "-i", str(logo)]
    cmd += ["-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
            str(saida)]
    r = subprocess.run(cmd, capture_output=True, text=True,
                       timeout=600)
    if r.returncode != 0:
        log("ffmpeg falhou no vídeo intacto:\n"
            + (r.stderr or "")[-1500:])
        return False
    log(f"vídeo intacto da página pronto: {saida} "
        f"({dur + 4:.1f}s, áudio original "
        f"{'preservado' if tem_audio else 'inexistente'})")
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


def _enviar_video(video, teclado=None):
    """Manda UM vídeo SOZINHO (sendVideo, com streaming) — é o
    passo de vídeo de todas as entregas. True se o Telegram
    aceitou. Com `teclado`, os botões do post vão NO VÍDEO
    também (pedido do dono, 2026-12-11: o botão de refazer
    'não aparecia nos posts' porque só vivia na mensagem da
    legenda, a última da entrega — o vídeo É o post, então
    ele carrega o mesmo teclado; o estado é único no
    posted.json, o clique em qualquer mensagem vale)."""
    import io
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return False
    limite = "---------------------------" + hashlib.md5(
        os.urandom(16)).hexdigest()
    corpo = io.BytesIO()
    campos = [("chat_id", chat),
              ("supports_streaming", "true")]
    if teclado:
        campos.append(("reply_markup", json.dumps(teclado)))
    for nome, valor in campos:
        corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                    f'name="{nome}"\r\n\r\n{valor}\r\n'.encode())
    dados = Path(video).read_bytes()
    corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                f'name="video"; filename="reel.mp4"\r\n'
                f"Content-Type: video/mp4\r\n\r\n".encode())
    corpo.write(dados)
    corpo.write(f"\r\n--{limite}--\r\n".encode())
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendVideo",
        data=corpo.getvalue(), method="POST",
        headers={"Content-Type":
                     f"multipart/form-data; boundary={limite}"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:
        log(f"Telegram sendVideo falhou: {e}")
        return False


def _agora_maceio_iso():
    """Data/hora ISO no fuso America/Maceio (o fuso do dono)
    — é o carimbo que o STATUS e os botões de publicação
    usam. Sem tzdata no ambiente, cai pra UTC."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Maceio")).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def _id_curto(chave):
    """O id curto do post pros botões de publicação do
    Telegram (o callback_data tem limite de 64 bytes): 10
    caracteres do hash da chave do evento — único por post,
    estável, e é por ele que o Worker acha o registro no
    posted.json quando alguém clica."""
    return hashlib.md5(
        str(chave).encode("utf-8")).hexdigest()[:10]


def _teclado_post(id_curto):
    """Os botões ✅ Postado / ❌ Descartado da mensagem final
    do post. O clique volta pro Worker (callback_query), que
    grava o status e quem clicou no posted.json."""
    if not id_curto:
        return None
    return {"inline_keyboard": [
        [
            {"text": "✅ Postado",
             "callback_data": f"post_status:posted:{id_curto}"},
            {"text": "❌ Descartado",
             "callback_data": f"post_status:discarded:{id_curto}"},
        ],
        [
            {"text": "✂️ Mais curta",
             "callback_data": f"post_refazer:curta:{id_curto}"},
            {"text": "📜 Mais longa",
             "callback_data": f"post_refazer:longa:{id_curto}"},
        ],
    ]}


def enviar_telegram(video, legenda, capa=None, titulo=None,
                    origem=None, id_curto=None, rotulo=None):
    """Ordem da entrega, cada um na sua mensagem: 1º a CAPA (se
    houver), 2º o vídeo SOZINHO, 3º a legenda SOZINHA. Se a capa
    falhar no envio, vídeo e legenda seguem normalmente.

    Entrega da VIGIA (origem="vigia-central" — adendo do Rangel
    de 2026-12-10 16:29): post vindo da Central Reality é tempo
    real, então a sequência ganha a MENSAGEM DE URGÊNCIA na
    frente — 4 mensagens: urgência, capa (o pôster), vídeo e
    legenda. As outras origens (normal, BUSCAR e o link manual)
    seguem com as 3 mensagens de sempre. (A BBB24H tem a
    entrega PRÓPRIA dela — enviar_bbb24h, POST NOW — que é
    quem entrega os posts das páginas vigiadas agora.)"""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        log("sem TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID — não enviado")
        return False
    if rotulo:
        # SELO DE ORIGEM (ajuste dele, 2026-12-11): o
        # selo vai numa mensagem PRÓPRIA, antes de
        # tudo — a legenda entregue fica pura, pronta
        # pra copiar e colar no Instagram.
        if _telegram_json("sendMessage",
                          {"chat_id": chat, "text": rotulo}):
            log("selo de origem entregue: " + rotulo)
        else:
            log("selo de origem NÃO foi — a entrega "
                "segue normalmente")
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
    teclado = _teclado_post(id_curto)
    if not _enviar_video(video, teclado):
        log("Telegram recusou o vídeo")
        return False
    log("vídeo entregue no Telegram")
    payload_leg = {"chat_id": chat, "text": legenda}
    if teclado:
        payload_leg["reply_markup"] = teclado
    if _telegram_json("sendMessage", payload_leg):
        log("legenda entregue no Telegram")
        return True
    log("vídeo foi, mas a legenda falhou — reenvie a legenda do artefato")
    return False


_TERMOS_REALITY = (
    "bbb", "big brother", "paredao", "a fazenda", "afazenda",
    "fazendeiro", "peoa", "na roca", "da roca", "lampiao",
    "prova do lider", "prova do anjo", "formacao de paredao",
    "central reality")


def _eh_reality(texto):
    """O post é de reality (BBB ou A Fazenda)? É o que
    decide o RÓTULO da entrega no Telegram (pedido dele,
    2026-12-11): 📺 POST BBB pros realities, 🌐 POST
    OPEN pro resto. Normaliza sem acento e procura os
    termos — a lista espelha a da vigia, só pro rótulo."""
    s = unicodedata.normalize("NFKD", texto or "")
    s = s.encode("ascii", "ignore").decode().lower()
    return any(t in s for t in _TERMOS_REALITY)


ALERTA_BBB24H = "🚨🚨🚨🚨POST NOW🚨🚨🚨🚨🚨"


def enviar_bbb24h(midia, legenda, formato, id_curto=None,
                  rotulo=None):
    """A ENTREGA da BBB24H (Rangel, 2026-12-10 17:51), TUDO em
    mensagens separadas, nesta ordem exata:
      1. o alerta, com o texto EXATO de ALERTA_BBB24H;
      2. a MÍDIA: o vídeo intacto da página (formato
         "video-intacto", `midia` é o caminho do vídeo) ou os
         2 itens do carrossel (formato "carrossel", `midia` é
         a lista [cartão, fotos cheias]), cada um na sua
         mensagem;
      3. a legenda + hashtags, sozinha.
    Sem capa separada: a capa é peça do Reel narrado, e este
    formato não tem Reel narrado. Devolve True só com mídia E
    legenda entregues — é essa confirmação que tira o item da
    fila da vigia (o alerta é aviso: se ele falhar, o resto
    segue e o fato fica no log)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        log("sem TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID — não enviado")
        return False
    if _telegram_json("sendMessage",
                      {"chat_id": chat, "text": ALERTA_BBB24H}):
        log("BBB24H: alerta POST NOW entregue")
    else:
        log("BBB24H: o alerta POST NOW falhou — mídia e legenda "
            "seguem normalmente")
    if rotulo:
        # SELO DE ORIGEM (ajuste dele, 2026-12-11):
        # mensagem PRÓPRIA, logo depois do alerta — a
        # legenda fica pura pra copiar pro Instagram.
        if _telegram_json("sendMessage",
                          {"chat_id": chat, "text": rotulo}):
            log("BBB24H: selo de origem entregue: "
                + rotulo)
        else:
            log("BBB24H: selo de origem NÃO foi — a "
                "entrega segue normalmente")
    teclado = _teclado_post(id_curto)
    if formato == "carrossel":
        for f in midia:
            if not _enviar_foto(f):
                log("BBB24H: um item do carrossel falhou no "
                    "envio — entrega incompleta")
                return False
        log("BBB24H: carrossel entregue no Telegram")
    else:
        if not _enviar_video(midia, teclado):
            log("BBB24H: o vídeo falhou no envio")
            return False
        log("BBB24H: vídeo entregue no Telegram")
    payload_leg = {"chat_id": chat, "text": legenda}
    if teclado:
        payload_leg["reply_markup"] = teclado
    if _telegram_json("sendMessage", payload_leg):
        log("BBB24H: legenda entregue no Telegram")
        return True
    log("BBB24H: a mídia foi, mas a legenda falhou")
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


def _avisar_buscar(tema):
    """Modo BUSCAR sem resultado (exit 6): o dono pediu o tema
    no bot e ficava esperando no vazio — só saía log no GitHub
    (apontado na auditoria de código). Agora todo exit 6 do
    caminho do tema avisa no Telegram pelo mesmo canal dos
    avisos da FONTE: UMA vez por disparo (cada disparo cai em
    no máximo um dos pontos de saída), sem spam. Sucesso não
    avisa: a entrega É o post."""
    _avisar_fonte("", f"ℹ️ BUSCAR '{tema}': não achei nenhuma "
                      "matéria fresca e aprovada sobre esse "
                      "assunto agora.")


# ------------------------------------------- FUNÇÃO BBB24H (Central Reality)
# (Rangel, 2026-12-10 17:46 — "A FUNÇÃO DA CENTRAL DO BBB VAI COPIA
# TUDO DA PÁGINA E POSTA".) Estes ajudantes de LEGENDA servem aos
# dois caminhos da função: o link despachado pra FÁBRICA (modo
# FONTE, Reel narrado — pacote_central, abaixo) e a FORMA FINAL
# da BBB24H produzida pela VIGIA (env BBB24H_URL — a mídia muda
# lá: vídeo intacto com o áudio original no template, ou
# carrossel; ver produzir_bbb24h). Nos dois, a legenda tem 3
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


def _frames_do_arquivo(caminho, meta, destino_dir,
                        max_frames=FRAMES_VIDEO_MAX):
    """Extrai até `max_frames` frames distribuídos de um vídeo
    JÁ BAIXADO (JPEG 480px de largura), pra IA compreender o
    que acontece nele. Devolve a lista de caminhos (vazia se o
    ffmpeg falhar) — falhar aqui nunca trava a produção."""
    destino = Path(destino_dir)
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
        return []
    frames = sorted(pasta_frames.glob("frame*.jpg"))[:max_frames]
    log(f"frames do vídeo: {len(frames)} frame(s) extraídos "
        f"de {meta['dur']:.1f}s")
    return frames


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
    return _frames_do_arquivo(caminho, meta, destino,
                              max_frames), caminho


def transcrever_audio_groq(video_arquivo, destino_dir=None):
    """Transcreve o ÁUDIO de um vídeo com o Whisper da Groq —
    é a metade "ouvir" da compreensão do vídeo da BBB24H: a
    legenda nasce do que é FALADO no vídeo + do que se VÊ nos
    frames. O áudio é extraído em mono 16 kHz/64 kbps (cabe no
    limite de 25 MB do Whisper pra vídeos bem longos). Devolve
    o texto da transcrição ou None (sem GROQ_API_KEY, sem
    áudio, extração ou chamada falhando) — falhar aqui NUNCA
    trava: a compreensão segue só com os frames."""
    chave = os.environ.get("GROQ_API_KEY", "").strip()
    if not chave:
        log("transcrição do vídeo: sem GROQ_API_KEY — a "
            "compreensão vai só pelos frames")
        return None
    destino = Path(destino_dir or WORK)
    destino.mkdir(parents=True, exist_ok=True)
    audio = destino / "audio_video.mp3"
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video_arquivo),
         "-vn", "-ac", "1", "-ar", "16000", "-b:a", "64k",
         str(audio)], capture_output=True, text=True)
    if r.returncode != 0 or not audio.exists() \
            or audio.stat().st_size < 1000:
        log("transcrição do vídeo: extração do áudio falhou "
            "ou o vídeo não tem áudio aproveitável")
        return None
    if audio.stat().st_size > 24 * 1024 * 1024:
        log("transcrição do vídeo: áudio passa do limite do "
            "Whisper — compreensão só pelos frames")
        return None
    import io
    limite = "---------------------------" + hashlib.md5(
        os.urandom(16)).hexdigest()
    corpo = io.BytesIO()
    for nome, valor in [("model", "whisper-large-v3-turbo"),
                        ("language", "pt"),
                        ("response_format", "json")]:
        corpo.write(f"--{limite}\r\nContent-Disposition: "
                    f'form-data; name="{nome}"\r\n\r\n'
                    f"{valor}\r\n".encode())
    corpo.write(f"--{limite}\r\nContent-Disposition: form-data; "
                f'name="file"; filename="audio.mp3"\r\n'
                f"Content-Type: audio/mpeg\r\n\r\n".encode())
    corpo.write(audio.read_bytes())
    corpo.write(f"\r\n--{limite}--\r\n".encode())
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        data=corpo.getvalue(), method="POST",
        headers={"Authorization": f"Bearer {chave}",
                 "Content-Type":
                     f"multipart/form-data; boundary={limite}"})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            texto = (json.loads(resp.read()).get("text")
                     or "").strip()
    except Exception as e:
        log(f"transcrição do vídeo (Groq) falhou: {e}")
        return None
    if texto:
        log(f"transcrição do vídeo: {len(texto)} caracteres do "
            "áudio original")
        return texto
    log("transcrição do vídeo: o Whisper devolveu texto vazio")
    return None


def _prompt_video(item, transcricao=None):
    """O prompt da compreensão do VÍDEO (modo "video" da BBB24H):
    o MESMO contrato JSON da casa (titulo/narracao/legenda/pergunta/
    hashtags), mas a narração e a legenda descrevem O QUE ACONTECE
    NO VÍDEO — os frames chegam em ordem, o texto do post é o
    contexto, e a TRANSCRIÇÃO do áudio original (Whisper da Groq,
    quando existe) diz o que é FALADO no vídeo."""
    texto_post = limpar_texto_editorial(item.get("resumo", "") or "")
    bloco_audio = ""
    if transcricao:
        bloco_audio = (
            "\n\nTranscrição do ÁUDIO ORIGINAL do vídeo (o que "
            "é falado nele — use como fonte principal do que "
            f"acontece): {transcricao[:1500]}")
    return (
        "Você é o roteirista da página de fofocas e notícias "
        "'Oxente Visse'.\n"
        "Abaixo estão FRAMES de um vídeo (em ordem, do começo ao "
        "fim) e o texto do post que publicou esse vídeo. ASSISTA ao "
        "vídeo pelos frames e DESCREVA O QUE ACONTECE NELE: quem "
        "aparece, o que fazem, o que muda de cena em cena.\n\n"
        f"Texto do post: {texto_post[:500]}{bloco_audio}\n\n"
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


def chamar_gemini_video(item, frames, transcricao=None):
    """Compreensão do VÍDEO (modo "video" da BBB24H): manda os
    frames + o prompt (com a transcrição do áudio, se houver) ao
    Gemini (mesma cadeia de modelos do texto)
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
    partes = [{"text": _prompt_video(item, transcricao)}]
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
        transcricao = None
        if arquivo_video is not None:
            item["_video_arquivo"] = str(arquivo_video)
            # UNIFICADO (auditoria do Gemini, 2026-12-10):
            # este caminho (o link manual na fábrica) enxergava
            # o vídeo MUDO — só os frames. Agora ele OUve o
            # vídeo igual à forma final da BBB24H
            # (montar_legenda_bbb24h): transcreve o áudio com
            # o Whisper da Groq e entrega a transcrição à
            # compreensão, com a mesma escada de queda.
            transcricao = transcrever_audio_groq(arquivo_video)
        if frames:
            pacote = chamar_gemini_video(item, frames,
                                         transcricao)
            if pacote:
                return pacote, modo
        if transcricao:
            # Sem a visão (ou com ela falha), mas COM o que
            # foi falado: a compreensão de texto ganha a
            # transcrição inteira como contexto do post.
            item_t = dict(item)
            item_t["resumo"] = (
                (item.get("resumo") or "")
                + "\n\nTranscrição do áudio do vídeo: "
                + transcricao)
            pacote = chamar_gemini([item_t])
            if pacote:
                return pacote, modo
        log("BBB24H: compreensão do vídeo não rendeu — caindo "
            "pra 'nova'")
        modo = "nova"
        item["modo_legenda"] = modo
    return chamar_gemini([item]), modo


# --------------------------------- BBB24H: a forma final (produção)
# (Rangel, 2026-12-10 17:46–18:46 — a arquitetura final: "vai
# ficar no bot: o GitHub + Cloudflare".) Os 3 modos de legenda
# acima nasceram pro caminho do link na FÁBRICA (Reel narrado).
# A forma FINAL da função BBB24H — quem produz é a VIGIA
# (vigia.py), chamando este produtor com a env BBB24H_URL —
# muda a MÍDIA, mantendo os modos de legenda:
#   post com VÍDEO → o vídeo vai INTACTO, com o ÁUDIO ORIGINAL,
#     dentro do template da casa (renderizar_video_pagina) —
#     criamos SÓ a legenda (compreendendo o vídeo: transcrição
#     do áudio no Whisper da Groq + frames pro Gemini);
#   post só de FOTOS → CARROSSEL no modelo da casa
#     (gerar_carrossel) — a legenda compreende o post ("nova")
#     ou copia o original ("copiar");
#   a ENTREGA é a da BBB24H (enviar_bbb24h): o alerta exato
#     POST NOW → a mídia → a legenda, tudo separado, sem capa.
# A Fonte da legenda é o nome da PÁGINA de origem (o mapa
# abaixo — o espelho devolve o nome de exibição da conta, que
# varia em caixa/formato; o crédito da casa é este nome fixo).
NOMES_FONTE_BBB24H = {
    "centralreality": "Central Reality",
    "choquei": "Choquei",
    "bbb": "Big Brother Brasil",
    "realitysocial": "Reality Social",
    "hugogloss": "Hugo Gloss",
}


def montar_legenda_bbb24h(item, post, modo, video_arquivo=None,
                           meta_video=None):
    """Monta a legenda de UM post na forma final da BBB24H,
    devolvendo (legenda, titulo, modo_efetivo) ou None. A
    escada de queda é a regra do dono: COMPREENDER é o padrão
    (o vídeo — transcrição + frames — ou o post); o COPIA-E-
    COLA é a rede de segurança quando a compreensão falha.
    O modo EFETIVO é o que de fato gerou a legenda — é ele
    que vai registrado no evento do posted.json:
      "video"  = a legenda nasceu da compreensão do VÍDEO
                 (frames+transcrição no Gemini, ou a
                 transcrição sozinha na compreensão de texto);
      "nova"   = legenda nova compreendendo o POST (pacote da
                 IA ou o caminho local da casa);
      "copiar" = o texto original do post, copiado e colado."""
    titulo = item["titulo"].strip().upper()
    pacote = None
    efetivo = modo
    if modo == "copiar":
        leg = montar_legenda_copiada(item)
        if leg:
            return leg, titulo, "copiar"
        log("BBB24H: o modo copiar não rendeu (texto original "
            "curto demais) — tentando compreender o post")
        efetivo = "nova"
    if efetivo == "video":
        frames, transcricao = [], None
        if video_arquivo is not None:
            transcricao = transcrever_audio_groq(video_arquivo)
            if meta_video:
                frames = _frames_do_arquivo(
                    video_arquivo, meta_video, WORK)
        if frames:
            pacote = chamar_gemini_video(item, frames,
                                         transcricao)
        if pacote:
            efetivo = "video"
        else:
            if transcricao:
                # Sem a visão, mas COM o que foi falado: a
                # compreensão de texto ganha a transcrição
                # inteira como contexto do post.
                item_t = dict(item)
                item_t["resumo"] = (
                    (item.get("resumo") or "")
                    + "\n\nTranscrição do áudio do vídeo: "
                    + transcricao)
                pacote = chamar_gemini([item_t])
                if pacote:
                    efetivo = "video"
            if not pacote:
                log("BBB24H: a compreensão do vídeo não "
                    "rendeu — caindo pra 'nova'")
                efetivo = "nova"
    if not pacote and efetivo == "nova":
        pacote = chamar_gemini([item])
    if pacote:
        legenda = montar_legenda_ia(pacote)
        titulo = (pacote.get("titulo")
                  or titulo).strip().upper()
    else:
        leg_local = montar_legenda_local(item)
        if leg_local:
            legenda = leg_local
            if efetivo == "video":
                efetivo = "nova"
        else:
            leg = montar_legenda_copiada(item)
            if not leg:
                log("BBB24H: nenhuma legenda rendeu pra este "
                    "post — descartado")
                return None
            legenda = leg
            efetivo = "copiar"
    # A Fonte é o nome da página, fixado — como no modo FONTE,
    # a linha que a IA escrever é substituída pela certa.
    legenda = re.sub(r"(?im)^[ \t]*Fonte:[ \t]*.*$",
                     "Fonte: " + item["fonte"], legenda, count=1)
    legenda = deduplicar_paragrafos(legenda)
    if not validar_legenda_final(legenda):
        log("BBB24H: legenda fora do padrão da casa — post "
            "descartado")
        return None
    return legenda, titulo, efetivo


def produzir_bbb24h(post, item, fotos_do_candidato):
    """Produz e ENTREGA um post na forma final da BBB24H e
    devolve (código, evento): 0 = entregue (o evento vem
    pronto pra gravar no posted.json, com o modo de legenda
    EFETIVO e o formato registrados); 4 = o render falhou;
    5 = o Telegram falhou; 6 = o post não rendeu (sem mídia
    aproveitável, sem legenda válida ou barrado na trava).
    `fotos_do_candidato` é o resolvedor de fotos dos itens do
    X do main (foto do post no portão + completação web)."""
    modo = modo_legenda_central(post)
    if post.get("video"):
        caminho, meta = baixar_video(post["video"],
                                     WORK / "video_pagina.mp4")
        if caminho is not None:
            res_leg = montar_legenda_bbb24h(
                item, post, modo, caminho, meta)
            if res_leg is None:
                return 6, None
            legenda, titulo, efetivo = res_leg
            saida = WORK / "video.mp4"
            if not renderizar_video_pagina(caminho, meta,
                                           saida):
                return 4, None
            registro = {
                "legenda": legenda, "titulo": titulo,
                "narracao": "", "video": saida,
                "formato": "video-intacto",
                "duracao_esperada": meta["dur"] + 4.0,
                "audio_original": _tem_audio(caminho),
                "duracao_audio": 0.0,
                "fotos": [], "fotos_origem": {},
                "fotos_da_materia": False,
                "permite_foto_web": True,
                "fotos_distintas": 0,
                "capa": None,
                "capa_pulada_motivo":
                    "BBB24H: a entrega POST NOW não tem capa "
                    "separada",
                "amostra": False,
            }
            motivos = trava_final_post(registro)
            if motivos:
                for m in motivos:
                    log("TRAVA FINAL barrou o post da BBB24H '"
                        + item["titulo"][:60] + "': " + m)
                return 6, None
            (WORK / "legenda.txt").write_text(
                legenda, encoding="utf-8")
            log("legenda pronta:\n" + legenda)
            if not enviar_bbb24h(
                    saida, legenda, "video-intacto",
                    id_curto=_id_curto(item["chave"]),
                    rotulo=("📺 POST BBB" if _eh_reality(
                        item["titulo"]) else "🌐 POST OPEN")):
                return 5, None
            return 0, {
                "chave": item["chave"], "titulo": titulo,
                "fonte": item["fonte"], "link": item["link"],
                "data": datetime.now(timezone.utc).isoformat(),
                "modo_legenda": efetivo, "formato": "video"}
        log("BBB24H: o vídeo do post não baixou — tentando "
            "pelas fotos do post")
    # Post só de fotos (ou o vídeo não baixou e o post tem
    # fotos): o formato é o CARROSSEL da casa.
    res_fotos = fotos_do_candidato(item)
    if res_fotos is None:
        return 6, None
    fotos, origens = res_fotos
    res_leg = montar_legenda_bbb24h(item, post, modo)
    if res_leg is None:
        return 6, None
    legenda, titulo, efetivo = res_leg
    itens = gerar_carrossel(titulo, fotos, WORK / "carrossel")
    if itens is None:
        return 6, None
    registro = {
        "legenda": legenda, "titulo": titulo, "narracao": "",
        "video": None, "formato": "carrossel",
        "imagens_saida": list(itens),
        "duracao_audio": 0.0,
        "fotos": fotos, "fotos_origem": origens,
        "fotos_da_materia": False, "permite_foto_web": True,
        "fotos_distintas": contar_fotos_reais(fotos),
        "capa": None,
        "capa_pulada_motivo":
            "BBB24H: carrossel não usa a capa do Reel",
        "amostra": False,
    }
    motivos = trava_final_post(registro)
    if motivos:
        for m in motivos:
            log("TRAVA FINAL barrou o post da BBB24H '"
                + item["titulo"][:60] + "': " + m)
        return 6, None
    (WORK / "legenda.txt").write_text(legenda, encoding="utf-8")
    log("legenda pronta:\n" + legenda)
    if not enviar_bbb24h(
            list(itens), legenda, "carrossel",
            id_curto=_id_curto(item["chave"]),
            rotulo=("📺 POST BBB" if _eh_reality(
                item["titulo"]) else "🌐 POST OPEN")):
        return 5, None
    return 0, {
        "chave": item["chave"], "titulo": titulo,
        "fonte": item["fonte"], "link": item["link"],
        "data": datetime.now(timezone.utc).isoformat(),
        "modo_legenda": efetivo, "formato": "carrossel"}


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
# A vigia (vigia.py/vigia.yml) vigia as páginas da BBB24H e
# enfileira os posts novos de BBB em fila_central.json, no
# repo. Desde a arquitetura final (2026-12-10 18:46), quem
# CONSOME a fila é a PRÓPRIA VIGIA: ela chama este produtor
# com a env BBB24H_URL pra cada item, na forma final da
# BBB24H (produzir_bbb24h), independente da fábrica estar
# ligada — a fábrica NÃO lê mais a fila no loop normal. O
# item só sai da fila depois da entrega confirmada (a vigia
# é quem desenfileira, com a mesma régua de 3 tentativas).
FILA_CENTRAL = RAIZ / "fila_central.json"


# ------------------------------------------------------ estratégia (feeds)
# ESTRATÉGIA DA FÁBRICA (aprovada pelo Rangel em 2026-12-10
# 18:12, depois da sessão em que a fábrica entregou 13 posts
# seguidos de notícia dura do G1): no MODO NORMAL (feeds), a
# fábrica passa a CAÇAR VIEW em vez de só produzir o que o
# feed entrega primeiro. Os 6 pilares:
#   (1) NOTA DE POTENCIAL VIRAL decidindo a ORDEM: sinais
#       determinísticos no título/resumo (reality, famosos,
#       futebol, polêmica SOBEM; notícia dura DESCE) — a
#       produção tenta os candidatos da maior nota pra menor;
#   (2) MISTURA COM TETO: no ciclo de 20 posts (a janela dos
#       últimos 19 entregues + o próximo), entretenimento é
#       a maioria e notícia dura + cidade (a linha Sergipe
#       mora DENTRO do teto) somam no máximo 5 — com a
#       exceção da notícia dura GRANDE demais pra ignorar;
#   (3) RITMO (pausa_ritmo, consumida pelo loop do
#       fabrica.yml): SEMPRE post atrás de post, em qualquer
#       hora — o antigo ritmo de pico (pausa de 10–20 min
#       fora das janelas) foi removido em 2026-12-11, por
#       ordem do dono (fábrica sem limite de horário);
#   (4) TRIAGEM BARATA: a nota é determinística (custo zero
#       de IA) e roda ANTES de qualquer geração — candidato
#       descartado pela nota ou pelo teto NÃO chama a geração
#       completa (nem a IA, nem o caminho local);
#   (5) APRENDIZADO: preferencias.json no repo alimenta a
#       nota (boost de palavras e de fontes) — os padrões
#       que vêm no arquivo são reality/famosos/futebol em
#       alta, e o arquivo é o lugar de ajustar sem código;
#   (6) CARONA NO BBB: temas dos posts recentes da BBB24H
#       (eventos x: do posted.json + a fila atual) dão boost
#       na nota de quem casa com eles nos feeds.
# A estratégia vale SÓ pro modo normal: FONTE, BUSCAR e a
# BBB24H não passam por ela.
FONTES_ENTRETENIMENTO = {"Hugo Gloss", "Léo Dias", "Choquei"}
TETO_DURAS_CICLO = 5  # notícia dura + cidade, na janela de 20

# Os termos são comparados no texto NORMALIZADO (sem acento,
# minúsculas — a mesma normalização do BUSCAR).
TERMOS_REALITY = ["bbb", "big brother", "paredao",
                  "prova do lider", "prova do anjo", "big fone",
                  "a fazenda", "fazenda", "reality", "roca",
                  "lider da semana", "anjo da semana"]
TERMOS_ENTRETENIMENTO = ["novela", "cantor", "cantora",
                         "atriz", "ator", "famosos", "famosa",
                         "famoso", "celebridade", "influenciador",
                         "influenciadora", "show", "casamento",
                         "gravida", "filme", "serie", "estreia"]
TERMOS_FUTEBOL = ["futebol", "gol", "brasileirao",
                  "libertadores", "copa do brasil", "flamengo",
                  "corinthians", "palmeiras", "santos",
                  "gremio", "selecao brasileira", "jogador",
                  "campeonato"]
TERMOS_POLEMICA = ["traicao", "separacao", "separou", "briga",
                   "treta", "polemica", "barraco", "processo",
                   "acusado", "acusada", "prisao", "morre",
                   "morte", "internado", "internada", "agressao",
                   "denuncia", "escandalo"]
TERMOS_DURA = ["governo", "presidente", "ministro", "senado",
               "camara", "deputado", "vereador", "prefeitura",
               "prefeito", "economia", "inflacao", "juros",
               "orcamento", "pec", "reforma", "transito",
               "rodovia", "chuva", "tempestade", "clima",
               "operacao policial", "suspeito", "dnit",
               "infraestrutura", "saneamento", "auxilio"]
TERMOS_CIDADE = ["sergipe", "aracaju", "sao cristovao",
                 "nossa senhora do socorro", "lagarto",
                 "itabaiana", "estancia", "tobias barreto",
                 "propria", "barra dos coqueiros", "simao dias"]
TERMOS_GRANDE = ["morre", "morte", "tragedia", "acidente grave",
                 "desab", "enchente", "terremoto", "massacre",
                 "explos", "incendio de grandes proporcoes"]

PREFERENCIAS = RAIZ / "preferencias.json"


def carregar_preferencias():
    """O preferencias.json da estratégia (boost de palavras e
    de fontes + a nota mínima da triagem). Arquivo ausente ou
    inválido = {} (os padrões do código valem) — nunca trava."""
    try:
        dados = json.loads(
            PREFERENCIAS.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _conta_termos(texto_norm, termos):
    return sum(1 for t in termos if t in texto_norm)


def classificar_candidato(cand):
    """A categoria do candidato pra mistura da estratégia:
    "entretenimento", "dura" (notícia dura) ou "cidade" (a
    linha Sergipe/cidade — que mora DENTRO do teto das duras).
    Cidade sergipana com sinal forte de entretenimento (show
    de cantora em Aracaju) é entretenimento: a cidade só é
    "cidade" quando o entretenimento é fraco."""
    texto = _normalizar_busca(
        (cand.get("titulo") or "") + " " + (cand.get("resumo")
                                           or ""))
    ent = (_conta_termos(texto, TERMOS_ENTRETENIMENTO)
           + _conta_termos(texto, TERMOS_REALITY)
           + _conta_termos(texto, TERMOS_FUTEBOL)
           + _conta_termos(texto, TERMOS_POLEMICA))
    dura = _conta_termos(texto, TERMOS_DURA)
    cidade = ("sergipe" in texto or "aracaju" in texto
              or _conta_termos(texto, TERMOS_CIDADE) >= 2)
    if cidade and ent < 2:
        return "cidade"
    if cand.get("fonte") in FONTES_ENTRETENIMENTO or ent >= 2:
        return "entretenimento"
    if dura >= 1:
        return "dura"
    if ent >= 1:
        return "entretenimento"
    return ("dura" if cand.get("fonte") in
            ("G1", "UOL", "Google Notícias")
            else "entretenimento")


def nota_viral(cand, preferencias=None, temas_quentes=()):
    """A NOTA DE POTENCIAL VIRAL do candidato (pilar 1):
    determinística, custo zero de IA. Reality/entretenimento/
    futebol/polêmica sobem; notícia dura desce; a fonte tem
    peso-base; o preferencias.json e os temas quentes da
    BBB24H (pilares 5 e 6) entram como boost com teto."""
    texto = _normalizar_busca(
        (cand.get("titulo") or "") + " " + (cand.get("resumo")
                                           or ""))
    fonte = cand.get("fonte") or ""
    prefs = preferencias or {}
    base_fontes = {"Hugo Gloss": 3.0, "Léo Dias": 3.0,
                   "Choquei": 3.0, "G1": 0.0, "UOL": 0.0,
                   "Google Notícias": -1.0}
    nota = float((prefs.get("boost_fontes") or {}).get(
        fonte, base_fontes.get(fonte, 0.0)))
    nota += min(_conta_termos(texto, TERMOS_REALITY) * 2.0, 6.0)
    nota += min(_conta_termos(texto,
                              TERMOS_ENTRETENIMENTO) * 1.5, 4.5)
    nota += min(_conta_termos(texto, TERMOS_FUTEBOL) * 1.5, 4.5)
    nota += min(_conta_termos(texto, TERMOS_POLEMICA) * 2.0, 4.0)
    nota -= min(_conta_termos(texto, TERMOS_DURA) * 2.0, 6.0)
    boost = 0.0
    for termo, valor in (prefs.get("boost_palavras")
                         or {}).items():
        if _normalizar_busca(termo) in texto:
            try:
                boost += float(valor)
            except Exception:
                pass
    nota += min(boost, 6.0)
    quentes = {_normalizar_busca(t) for t in temas_quentes}
    acertos = sum(1 for t in quentes if t and t in texto)
    nota += min(acertos * 2.0, 4.0)
    return nota


def eh_noticia_grande(cand):
    """Notícia dura GRANDE demais pra ignorar (a exceção do
    teto): morte, tragédia, desastre — o fato que domina o
    país não espera a mistura liberar vaga."""
    texto = _normalizar_busca(
        (cand.get("titulo") or "") + " " + (cand.get("resumo")
                                           or ""))
    return any(t in texto for t in TERMOS_GRANDE)


def temas_quentes_bbb24h(eventos):
    """Os temas dos posts RECENTES da BBB24H (pilar 6): as
    palavras significativas dos títulos dos últimos eventos
    x: do posted.json + o texto da fila atual. Candidato dos
    feeds que casa com esses temas pega carona no hype."""
    stop = {"para", "com", "dos", "das", "que", "uma", "por",
            "seu", "sua", "nos", "nas", "aos", "pelo", "pela",
            "sobre", "apos", "entre", "quando", "onde", "como",
            "mais", "foi", "sao", "esta", "isso", "ele", "ela",
            "eles", "elas", "fim", "oxente", "visse", "tudo"}
    palavras = set()

    def colher(texto):
        for p in re.findall(r"[a-z0-9]{4,}",
                            _normalizar_busca(texto or "")):
            if p not in stop:
                palavras.add(p)

    recentes = [e for e in eventos
                if str(e.get("chave", "")).startswith("x:")][-10:]
    for e in recentes:
        colher(e.get("titulo", ""))
    try:
        fila = json.loads(
            FILA_CENTRAL.read_text(encoding="utf-8")).get(
                "fila", [])
        for entrada in fila:
            colher(entrada.get("texto", ""))
    except Exception:
        pass
    return palavras


def aplicar_estrategia(frescos, eventos):
    """Aplica a estratégia (pilares 1, 2, 4, 5 e 6) nos
    candidatos frescos do modo normal e devolve a lista que
    PRODUZ: triada, dentro do teto e ORDENADA pela nota viral
    (a ordem das tentativas de produção é a da nota — a
    escolha da IA e o caminho local enxergam essa ordem).
    Candidato descartado aqui NÃO chama geração nenhuma."""
    prefs = carregar_preferencias()
    temas = temas_quentes_bbb24h(eventos)
    for c in frescos:
        c["_categoria"] = classificar_candidato(c)
        c["_nota"] = nota_viral(c, prefs, temas)
    ordenados = sorted(frescos, key=lambda c: -c["_nota"])
    # (4) TRIAGEM BARATA: abaixo da nota mínima, fora — mas
    # só quando existe candidato acima dela (a fábrica nunca
    # fica sem produzir por causa da triagem sozinha).
    try:
        limiar = float(prefs.get("nota_minima", 1.0))
    except Exception:
        limiar = 1.0
    fortes = [c for c in ordenados if c["_nota"] >= limiar]
    if fortes and len(fortes) < len(ordenados):
        log(f"estratégia: a triagem descartou "
            f"{len(ordenados) - len(fortes)} candidato(s) "
            f"abaixo da nota {limiar} — sem chamar a geração")
        ordenados = fortes
    # (2) TETO do ciclo: janela dos últimos 19 eventos + o
    # próximo. Evento x: (BBB24H) conta como entretenimento.
    janela = []
    for e in eventos[-19:]:
        if str(e.get("chave", "")).startswith("x:"):
            janela.append("entretenimento")
        elif e.get("categoria"):
            janela.append(e["categoria"])
        else:
            janela.append(classificar_candidato(
                {"titulo": e.get("titulo", ""), "resumo": "",
                 "fonte": e.get("fonte", "")}))
    duras = sum(1 for c in janela if c in ("dura", "cidade"))
    if duras >= TETO_DURAS_CICLO:
        mantidos, cortados = [], 0
        for c in ordenados:
            if c["_categoria"] in ("dura", "cidade") \
                    and not eh_noticia_grande(c):
                cortados += 1
            else:
                mantidos.append(c)
        if cortados:
            log(f"estratégia: teto de notícia dura do ciclo "
                f"cheio ({duras}/{TETO_DURAS_CICLO}) — "
                f"{cortados} candidato(s) duro(s) fora desta "
                "rodada (só entra o grande demais pra ignorar)")
        ordenados = mantidos
    if ordenados:
        topo = ordenados[0]
        log(f"estratégia: ordem pela nota viral — na frente: "
            f"'{topo['titulo'][:50]}' (nota {topo['_nota']:.1f}"
            f", {topo['_categoria']})")
    return ordenados


def pausa_ritmo(agora=None):
    """A pausa entre um post entregue e o próximo, em
    segundos — o loop do fabrica.yml chama
    `produzir.py --pausa-ritmo` e dorme o que sair daqui.

    SEMPRE ZERO desde 2026-12-11 (pedido do dono: remover
    qualquer limite de horário da fábrica). Antes havia o
    "ritmo de pico" da estratégia: 0 nas janelas de pico
    de Brasília e pausa sorteada de 10–20 min fora delas
    pra guardar cota — removido por ordem dele: ligada, a
    fábrica é post atrás de post em qualquer hora."""
    return 0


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


def _avisar_criar(tema):
    """CRIAR sem entrega — só quando nem a CRIAÇÃO LIVRE
    rendeu post (ex.: nenhuma foto limpa do assunto na web).
    Aviso PRÓPRIO no Telegram, diferente do aviso do BUSCAR:
    pro CRIAR, o texto 'não achei matéria fresca' não existe."""
    _avisar_fonte("", f"⚠️ CRIAR '{tema}': tentei até com "
                      "criação livre, mas não rendeu post "
                      "válido agora (faltou foto limpa do "
                      "assunto). Tenta de novo ou manda uma "
                      "foto junto do comando.")


def _contexto_web_tema(tema):
    """Contexto fresco do Google News pro CRIAR LIVRE: os 5
    itens mais recentes sobre o tema na web aberta, com o
    veículo de cada um (o nome depois do ' - ' no título do
    Google News). Sem resultado, a fonte vira a Redação."""
    url = ("https://news.google.com/rss/search?q="
           + urllib.parse.quote(tema)
           + "&hl=pt-BR&gl=BR&ceid=BR:pt-419")
    itens = []
    for it in ler_feed(url):
        titulo = (it.get("titulo") or "").strip()
        fonte = "Redação Oxente Visse"
        if " - " in titulo:
            titulo, fonte = titulo.rsplit(" - ", 1)
            titulo = titulo.strip()
            fonte = fonte.strip() or "Redação Oxente Visse"
        if titulo:
            itens.append({"titulo": titulo,
                          "resumo": it.get("resumo", "") or "",
                          "fonte": fonte,
                          "link": it.get("link", "") or ""})
    log(f"CRIAR LIVRE: contexto web de '{tema}': "
        f"{len(itens)} item(ns)")
    return itens[:5]


def _prompt_criar_livre(tema, contexto):
    """Prompt do CRIAR LIVRE: a IA monta a matéria do assunto
    com o contexto da web + o conhecimento dela — o MESMO
    contrato de JSON da casa (narração sem fonte, legenda
    completa com Fonte:)."""
    if contexto:
        linhas = "\n".join(
            f"- [{c['fonte']}] {c['titulo']} — {c['resumo'][:160]}"
            for c in contexto)
    else:
        linhas = ("- (a busca na web não trouxe contexto "
                  "fresco: monte a matéria com o seu "
                  "conhecimento sobre o assunto)")
    return (
        "Você é o roteirista da página de fofocas e notícias "
        "'Oxente Visse'.\n"
        f"O dono pediu um post SOB DEMANDA sobre: \"{tema}\".\n"
        "Monte a matéria LIVREMENTE sobre esse assunto, usando "
        "o contexto recente da web abaixo e o seu conhecimento "
        "— ela NÃO depende de existir matéria em nenhum feed "
        "fixo.\n\nCONTEXTO RECENTE DA WEB:\n" + linhas +
        "\n\nResponda SÓ com este JSON, sem nenhum texto fora dele:\n"
        '{"titulo": "<manchete curta, em MAIÚSCULAS, sem emoji>",\n'
        ' "narracao": "<roteiro EXCLUSIVO pra fala, ' + _faixa_txt() + ' palavras, ritmo dinâmico de Reel, gancho nos primeiros segundos. Comece com o tema UMA SÓ VEZ (nunca escreva \'o tema é\'), depois escreva exatamente PARA TUDO! OXENTE! e então a notícia direto, sem repetir o tema. Números por extenso. PROIBIDO citar qualquer portal, site, jornal ou perfil na narração, e proibido usar a palavra Fonte nela. Termine a narração com uma pergunta final curta seguida exatamente de: Siga a Oxente e reposte este vídeo.>",\n'
        ' "legenda": "<legenda completa do post, em português, com emojis: primeira linha o título com emojis, linha em branco, a frase PARA TUDO! OXENTE!, linha em branco, a história COMPLETA em 3 ou 4 parágrafos curtos (o leitor entende tudo sem sair do post), linha em branco, e a linha Fonte: com o nome do veículo. A legenda TERMINA na linha Fonte: — a pergunta vai SÓ no campo pergunta e NADA de hashtags aqui. NUNCA mande o leitor pro site da fonte. PROIBIDO na legenda: propaganda, jabá e chamadas de engajamento (siga, curta, comente, compartilhe).>",\n'
        ' "fonte": "<o veículo do contexto que embasa a matéria (ex.: G1, Hugo Gloss), ou Redação Oxente Visse se nenhum veículo embasar>",\n'
        ' "pergunta": "<pergunta curta pra gerar comentário>",\n'
        ' "hashtags": ["#OxenteVisse", "#tag2", "#tag3", "#tag4", "#tag5"]}\n'
        "Regras das hashtags: exatamente 5, a primeira é "
        "#OxenteVisse, as outras 4 tiradas do assunto.")


def _validar_pacote_livre(d):
    """Validação do pacote do CRIAR LIVRE: a mesma da casa,
    sem o 'indice' (não há lista pra escolher) e sem exigir a
    linha Fonte: — ela é FORÇADA depois, com a fonte decidida."""
    try:
        tags = d["hashtags"]
        ok = (d.get("titulo") and d.get("narracao")
              and d.get("legenda") and d.get("pergunta")
              and isinstance(tags, list) and len(tags) == 5
              and tags[0] == "#OxenteVisse"
              and "PARA TUDO! OXENTE!" in d["narracao"]
              and "PARA TUDO! OXENTE!" in d["legenda"]
              and "o tema é" not in d["narracao"].lower())
        if not ok:
            return False
        proibido = ["reveja no", "confira no site",
                    "leia mais no", "saiba mais no",
                    "veja a matéria completa"]
        corpo = (d["legenda"] + d["narracao"]).lower()
        return not any(p in corpo for p in proibido)
    except Exception:
        return False


def _interpretar_livre(texto, origem):
    m = re.search(r"\{.*\}", texto or "", re.S)
    if not m:
        log(f"CRIAR LIVRE: {origem} não devolveu JSON")
        return None
    try:
        dados = json.loads(m.group(0))
    except Exception as e:
        log(f"CRIAR LIVRE: JSON do {origem} inválido: {e}")
        return None
    if not _validar_pacote_livre(dados):
        log(f"CRIAR LIVRE: pacote do {origem} fora do padrão")
        return None
    dados["indice"] = 1
    return dados


def _chamar_ia_livre(tema, contexto):
    """IA do CRIAR LIVRE: o transporte da casa (cadeia de
    modelos do Gemini; cota esgotada → Groq plano B), com o
    prompt livre. Devolve o pacote validado ou None."""
    global _GEMINI_ESGOTADO
    prompt = _prompt_criar_livre(tema, contexto)
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if chave and not _GEMINI_ESGOTADO:
        corpo = {"contents": [{"parts": [{"text": prompt}]}]}
        for modelo in MODELOS_GEMINI:
            req = urllib.request.Request(
                GEMINI_URL_BASE + modelo + ":generateContent",
                data=json.dumps(corpo).encode(), method="POST",
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": chave})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    resp = json.loads(r.read())
                texto = (resp["candidates"][0]["content"]
                         ["parts"][0]["text"])
            except Exception as e:
                if _erro_de_cota(e):
                    _GEMINI_ESGOTADO = True
                    log("CRIAR LIVRE: cota do Gemini esgotada "
                        "— indo pro Groq")
                    break
                log(f"CRIAR LIVRE: Gemini/{modelo} falhou: {e}")
                continue
            pacote = _interpretar_livre(texto, "Gemini")
            if pacote:
                return pacote
    chave_groq = os.environ.get("GROQ_API_KEY", "").strip()
    if chave_groq:
        corpo = {"model": GROQ_MODELO_GERACAO,
                 "messages": [{"role": "user",
                               "content": prompt}]}
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(corpo).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + chave_groq})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                resp = json.loads(r.read())
            texto = resp["choices"][0]["message"]["content"]
        except Exception as e:
            log(f"CRIAR LIVRE: Groq falhou: {e} — "
                "tentando o Claude (plano C)")
            texto = None
        if texto:
            return _interpretar_livre(texto, "Groq")
    texto = chamar_claude_texto(prompt)
    if texto:
        pacote = _interpretar_livre(texto, "Claude")
        if pacote:
            log("CRIAR LIVRE: pacote gerado pelo Claude "
                "(plano C)")
        return pacote
    return None


def _pacote_livre_local(tema, contexto):
    """Pacote do CRIAR LIVRE sem IA (cota/rede): monta do
    contexto web no formato local da casa. Nunca devolve
    None: sem contexto nenhum, o pacote sai do próprio tema
    e a fonte é a Redação Oxente Visse."""
    base = contexto[0] if contexto else {
        "titulo": tema, "resumo": "", "link": "",
        "fonte": "Redação Oxente Visse"}
    item = {"titulo": base["titulo"], "resumo": base["resumo"],
            "fonte": base["fonte"]}
    nar = montar_narracao_local(item)
    if not nar:
        nar = (tema.rstrip(".!?") + ". PARA TUDO! OXENTE! "
               "O assunto tá bombando e a gente tá "
               "acompanhando cada detalhe pra te contar tudo "
               "que tá rolando agora, sem perder nenhum lance "
               "dessa história!")
    leg = montar_legenda_local(item)
    if leg:
        corpo = re.sub(r"(\nFonte: [^\n]+)\n\n.*$", r"\1",
                       leg, flags=re.S)
    else:
        corpo = (f"🚨 {base['titulo'].upper()} 🚨\n\n"
                 "PARA TUDO! OXENTE! 😱\n\n"
                 f"{(base['resumo'] or tema).strip()}\n\n"
                 f"Fonte: {base['fonte']}")
    return {"indice": 1, "titulo": base["titulo"],
            "narracao": nar, "legenda": corpo,
            "pergunta": "O que você achou dessa? Comenta "
                        "aqui embaixo! 👇🔥",
            "hashtags": montar_hashtags(base["titulo"],
                                         base["fonte"]),
            "fonte": base["fonte"]}


def _criar_livre(tema):
    """CRIAÇÃO LIVRE do CRIAR POST/CARROSSEL (pedido do dono,
    2026-12-10): o assunto vai DIRETO pra IA montar a matéria
    (contexto fresco do Google News + conhecimento dela), sem
    exigir matéria nos 5 feeds fixos da casa. Devolve
    (candidato, pacote) prontos pros fluxos de sempre: o
    candidato carrega as URLs de foto da busca web do assunto
    (o baixar_imagens baixa pelo portão de sempre — tamanho,
    marca e arte do G1 — e as fotos do dono, quando existem,
    têm prioridade lá dentro, como em todo CRIAR)."""
    contexto = _contexto_web_tema(tema)
    pacote = _chamar_ia_livre(tema, contexto)
    if pacote is None:
        log("CRIAR LIVRE: sem IA — pacote local do "
            "contexto web")
        pacote = _pacote_livre_local(tema, contexto)
    base = contexto[0] if contexto else {
        "titulo": tema, "resumo": "", "link": "",
        "fonte": "Redação Oxente Visse"}
    fonte = re.sub(r"\s+", " ",
                   str(pacote.pop("fonte", "") or "")).strip()[:60]
    if not fonte:
        fonte = base["fonte"]
    # A linha Fonte: da legenda é EXATAMENTE a fonte decidida
    # (a encontrada na web ou Redação Oxente Visse).
    if re.search(r"(?im)^[ \t]*Fonte:.*$", pacote["legenda"]):
        pacote["legenda"] = re.sub(
            r"(?im)^[ \t]*Fonte:.*$", "Fonte: " + fonte,
            pacote["legenda"], count=1)
    else:
        pacote["legenda"] = (pacote["legenda"].rstrip()
                             + "\n\nFonte: " + fonte)
    urls = []
    for consulta in (pacote["titulo"], tema):
        for rota in (_urls_busca_bing, _urls_busca_ddg):
            try:
                for u in rota(consulta):
                    if u not in urls:
                        urls.append(u)
            except Exception as e:
                log(f"CRIAR LIVRE: rota de fotos falhou: {e}")
        if len(urls) >= 8:
            break
    cand = {"titulo": base["titulo"], "resumo": base["resumo"],
            "fonte": fonte, "link": base["link"],
            "imagens": urls[:8], "data": "", "livre": True}
    cand["chave"] = chave_evento(base["titulo"], fonte)
    log(f"CRIAR LIVRE '{tema}': fonte '{fonte}', "
        f"{len(urls[:8])} URL(s) de foto candidatas")
    return cand, pacote


def _baixar_video_telegram(file_id, nome="video_dono.mp4"):
    """Baixa o vídeo que o dono anexou no CRIAR POST: o bot
    repassa só o file_id (env VIDEO_FILE_ID); aqui o getFile
    resolve o caminho e o arquivo vem do servidor do
    Telegram, com o token do bot das envs do workflow.
    Devolve o Path local ou None (a produção segue com as
    fotos, como sempre — nunca trava)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or not file_id:
        return None
    try:
        with urllib.request.urlopen(
                "https://api.telegram.org/bot" + token
                + "/getFile?"
                + urllib.parse.urlencode({"file_id": file_id}),
                timeout=30) as r:
            dados = json.loads(r.read())
        caminho = (dados.get("result") or {}).get("file_path")
        if not caminho:
            log("CRIAR POST: getFile do Telegram sem file_path")
            return None
        destino = WORK / nome
        with urllib.request.urlopen(
                "https://api.telegram.org/file/bot" + token
                + "/" + caminho, timeout=180) as r, \
                open(destino, "wb") as f:
            while True:
                bloco = r.read(1 << 20)
                if not bloco:
                    break
                f.write(bloco)
        if destino.stat().st_size < 10000:
            log("CRIAR POST: o vídeo do Telegram veio vazio")
            return None
        log(f"CRIAR POST: vídeo do dono baixado "
            f"({destino.stat().st_size // 1024} KB)")
        return destino
    except Exception as e:
        log(f"CRIAR POST: baixar o vídeo do Telegram "
            f"falhou: {e}")
        return None


def _avisar_juntar(motivo):
    """Aviso de falha do JUNTAR no Telegram — nunca silêncio
    (regra da casa)."""
    _avisar_fonte("", f"⚠️ JUNTAR: {motivo} Manda os "
                      "vídeos de novo que eu tento outra vez.")


def _concatenar_videos(clipes, saida):
    """Une os clipes em sequência, um atrás do outro, com a
    trilha de áudio contínua. A saída é SEMPRE vertical de
    Reels (1080x1920, 30 fps, H.264 + AAC): cada clipe é
    centralizado no quadro ANTES da junção (scale com
    force_original_aspect_ratio=decrease + pad preto —
    nunca estica, nunca distorce, nunca sai quadrado,
    venha o clipe na resolução que vier; quem não tem
    áudio ganha silêncio). Normalizados pro mesmo formato,
    a junção é por cópia de stream (leve). A saída só vale
    se a duração for ~a soma dos dois."""
    def _dur(p):
        m = _meta_video(p)
        return float(m["dur"]) if m else 0.0

    esperado = sum(_dur(c) for c in clipes)
    if esperado <= 0:
        return False

    def _ok():
        d = _dur(saida)
        return d > 0 and abs(d - esperado) <= max(2.0,
                                                 esperado * 0.1)

    lista = WORK / "concat.txt"

    def _juntar_copy(arquivos):
        lista.write_text(
            "".join(f"file '{c}'\n" for c in arquivos),
            encoding="utf-8")
        r = subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
             "-i", str(lista), "-c", "copy", str(saida)],
            capture_output=True, timeout=600)
        return r.returncode == 0 and saida.exists() and _ok()

    # Saída SEMPRE vertical de Reels (pedido do dono,
    # 2026-12-10): cada clipe é centralizado em 1080x1920
    # antes da junção — scale sem distorcer (decrease) +
    # pad preto pros lados que faltarem. Não existe mais
    # caminho sem normalizar: é o que garante que vídeo
    # quadrado ou deitado nunca sai quadrado nem torto.
    vf = ("scale=1080:1920:"
          "force_original_aspect_ratio=decrease,"
          "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,"
          "fps=30,format=yuv420p")
    norm = []
    for i, c in enumerate(clipes):
        destino = WORK / f"juntar_norm_{i}.mp4"
        if _tem_audio(c):
            cmd = ["ffmpeg", "-y", "-i", str(c), "-vf", vf,
                   "-c:v", "libx264", "-preset", "veryfast",
                   "-c:a", "aac", "-ar", "48000", "-ac", "2",
                   str(destino)]
        else:
            cmd = ["ffmpeg", "-y", "-i", str(c),
                   "-f", "lavfi", "-i",
                   "anullsrc=r=48000:cl=stereo",
                   "-vf", vf, "-map", "0:v", "-map", "1:a",
                   "-c:v", "libx264", "-preset", "veryfast",
                   "-c:a", "aac", "-shortest", str(destino)]
        r = subprocess.run(cmd, capture_output=True,
                           timeout=900)
        if r.returncode != 0 or not destino.exists():
            return False
        norm.append(destino)
    if _juntar_copy(norm):
        log("JUNTAR: união em 1080x1920 (clipes "
            "normalizados pro vertical de Reels)")
        return True
    return False



# ------------------------------------------------------------ ACHADINHO
def _desescapar(s):
    return (s.replace("&amp;", "&").replace("&quot;", '"')
             .replace("&#39;", "'").replace("&lt;", "<")
             .replace("&gt;", ">"))


def _http_texto(url, timeout=30):
    """GET com cara de navegador (a Shopee trata robô
    mal). Devolve (url_final, texto) ou (None, None)."""
    req = urllib.request.Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (iPhone; CPU iPhone OS "
                       "17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like "
                       "Safari) Version/17.0 Mobile/15E148"),
        "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            bruto = r.read()
            return r.geturl(), bruto.decode("utf-8", "ignore")
    except Exception as e:
        log(f"ACHADINHO: GET falhou ({url[:60]}...): {e}")
        return None, None


def _preco_txt(valor):
    try:
        v = float(valor)
    except Exception:
        return ""
    return ("R$ " + f"{v:,.2f}").replace(",", "X") \
        .replace(".", ",").replace("X", ".")



def _resolver_shopid(itemid):
    """Acha a loja (shopid) de um produto pelo código
    (itemid), na busca pública da Shopee. Devolve o
    shopid (str) ou None."""
    try:
        _, txt = _http_texto(
            "https://shopee.com.br/api/v4/search/"
            "search_items?by=relevancy"
            f"&keyword={itemid}&limit=5&newest=0"
            "&order=desc&page_type=search"
            "&scenario=PAGE_GLOBAL_SEARCH&version=2")
        if not txt:
            return None
        for it in (json.loads(txt).get("items")
                   or []):
            bas = (it or {}).get("item_basic") or {}
            if str(bas.get("itemid")) == str(itemid) \
                    and bas.get("shopid"):
                return str(bas["shopid"])
    except Exception as e:
        log(f"achadinho: busca do shopid falhou ({e})")
    return None


def _resolver_codigo(codigo):
    """Resolve o código curto de afiliado
    (XXX-XXX-XXX) pela busca pública da Shopee:
    devolve o link canônico do primeiro produto
    encontrado, ou None."""
    try:
        _, txt = _http_texto(
            "https://shopee.com.br/api/v4/search/"
            "search_items?by=relevancy"
            f"&keyword={codigo}&limit=3&newest=0"
            "&order=desc&page_type=search"
            "&scenario=PAGE_GLOBAL_SEARCH&version=2")
        if not txt:
            return None
        for it in (json.loads(txt).get("items")
                   or []):
            bas = (it or {}).get("item_basic") or {}
            if bas.get("shopid") and bas.get("itemid"):
                return ("https://shopee.com.br/"
                        "product/"
                        f"{bas['shopid']}/{bas['itemid']}")
    except Exception as e:
        log(f"achadinho: busca do código falhou ({e})")
    return None

def _extrair_produto_shopee(link):
    """Título, preço, descrição e imagens de um produto
    da Shopee. Caminho principal: a API pública do item
    (api/v4/item/get, com shopid/itemid tirados da URL
    já resolvida). Reserva: as meta tags og: da página.
    Devolve dict ou None (sem título ou sem imagem não
    tem achadinho)."""
    link_canonico = None
    if link.startswith("cod:"):
        # Código curto de afiliado XXX-XXX-XXX
        # (pedido dele, 2026-12-11): resolve pela
        # busca da Shopee; sem retorno, o chamador
        # avisa pedindo o link de compartilhamento.
        cod0 = link[4:].strip().upper()
        link_c = _resolver_codigo(cod0)
        if not link_c:
            log(f"achadinho: código {cod0} sem "
                "produto na busca da Shopee")
            return None
        link = link_c
        link_canonico = link
    if link.startswith("id:"):
        # Só o código do produto (pedido dele,
        # 2026-12-11): resolve a loja pela busca e
        # monta o link canônico; sem loja, devolve
        # None e o chamador avisa o motivo.
        iid0 = link[3:].strip()
        sid0 = _resolver_shopid(iid0)
        if not sid0:
            log("achadinho: não achei a loja do "
                f"produto {iid0} só pelo código")
            return None
        link = (f"https://shopee.com.br/product/"
                f"{sid0}/{iid0}")
        link_canonico = link
    final, _ = _http_texto(link)
    alvo = final or link
    m = re.search(r"i\.(\d+)\.(\d+)", alvo) or \
        re.search(r"/product/(\d+)/(\d+)", alvo)
    if m:
        sid, iid = m.group(1), m.group(2)
        _, txt = _http_texto(
            "https://shopee.com.br/api/v4/item/get"
            f"?itemid={iid}&shopid={sid}")
        if txt:
            try:
                d = (json.loads(txt).get("data") or {})
            except Exception:
                d = {}
            if d.get("name"):
                preco = d.get("price") or \
                    d.get("price_min") or 0
                imgs = ["https://cf.shopee.com.br/file/" + i
                        for i in (d.get("images") or [])
                        if isinstance(i, str)]
                video_url = ""
                for vent in (d.get("video_info_list")
                             or []):
                    if isinstance(vent, dict):
                        for chave_v in ("video_url",
                                        "url"):
                            cand_v = vent.get(chave_v)
                            if isinstance(cand_v, str) \
                                    and cand_v.startswith(
                                        "http"):
                                video_url = cand_v
                                break
                    if video_url:
                        break
                if imgs:
                    return {
                        "titulo":
                            _desescapar(str(d["name"])
                                        .strip()),
                        "preco": _preco_txt(
                            preco / 100000) if preco else "",
                        "descricao":
                            str(d.get("description")
                                or "").strip(),
                        "imagens": imgs[:6],
                        "video": video_url,
                        "itemid": iid,
                        "link": link_canonico}
    # Reserva: meta tags og: da página do produto.
    _, html = _http_texto(alvo)
    if html:
        def _og(prop):
            mm = re.search(
                r'property="og:' + prop
                + r'"\s+content="([^"]+)"', html) or \
                re.search(r'content="([^"]+)"\s+property='
                          r'"og:' + prop + '"', html)
            return (_desescapar(mm.group(1).strip())
                    if mm else "")
        titulo = _og("title")
        imagem = _og("image")
        if titulo and imagem:
            mp = re.search(
                r'"price":\s*"?(\d+(?:[.,]\d+)?)"?', html)
            return {"titulo": titulo,
                    "preco": _preco_txt(
                        mp.group(1).replace(",", "."))
                    if mp else "",
                    "descricao": _og("description"),
                    "imagens": [imagem],
                    "video": "",
                    "itemid": "",
                    "link": link_canonico}
    return None


def _baixar_fotos_produto(urls, maximo=4):
    """Baixa as fotos do produto pro WORK. Gate próprio
    (foto de produto é quadrada — o gate de notícia
    1000x560 não se aplica): arquivo de verdade, lado
    menor >= 600, sem repetir a mesma imagem."""
    from PIL import Image
    salvas, vistos = [], set()
    for url in urls:
        if len(salvas) >= maximo:
            break
        if url in vistos:
            continue
        vistos.add(url)
        destino = WORK / f"produto_{len(salvas)}.jpg"
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req,
                                        timeout=30) as r:
                destino.write_bytes(r.read())
            with Image.open(destino) as im:
                w, h = im.size
                im.convert("RGB").save(destino, quality=92)
            if min(w, h) < 600:
                log(f"ACHADINHO: foto pequena demais "
                    f"({w}x{h}) — fora")
                destino.unlink(missing_ok=True)
                continue
            salvas.append(str(destino))
        except Exception as e:
            log(f"ACHADINHO: foto falhou ({e})")
            destino.unlink(missing_ok=True)
    return salvas


def _prompt_achadinho(prod):
    return (
        "Você escreve o roteiro de um vídeo CURTO de "
        "REVIEW de produto (achadinho): estilo review "
        "natural, de quem usa e recomenda — NÃO é "
        "propaganda institucional da Shopee e NÃO é "
        "notícia. Fale 100% do produto real abaixo, "
        "sem inventar característica, preço ou "
        "desconto fora dos dados.\n"
        f"PRODUTO: {prod['titulo']}\n"
        f"PREÇO ATUAL: {prod['preco'] or 'ver no link'}\n"
        "DESCRIÇÃO DO ANÚNCIO (resumo): "
        + (prod["descricao"] or "")[:600] + "\n\n"
        "A narração segue 4 partes curtas, uma frase "
        "por parte: (1) gancho de utilidade ou "
        "surpresa com o produto; (2) o benefício "
        "prático no dia a dia; (3) características e "
        "detalhes reais do item; (4) fechamento "
        "chamando pra ver o produto no link da "
        "legenda.\n\n"
        "Responda SÓ com um JSON válido, sem markdown:\n"
        '{\"titulo\": \"título curto e chamativo do '
        'vídeo, em caixa alta, até 70 caracteres\", '
        '\"narracao\": \"as 4 partes do review, de '
        + _faixa_achadinho() + ' palavras, tom de '
        'review conversado e natural; NÃO inclua '
        'link, NÃO grite bordão de fofoca e NÃO '
        'trate a Shopee como anunciante\", '
        '\"corpo\": \"2 ou 3 frases completas sobre '
        'os benefícios do produto, terminando em '
        'frase completa\", '
        '\"pergunta\": \"uma pergunta curta pro '
        'seguidor comentar\"}')


def _interpretar_achadinho(texto):
    if not texto:
        return None
    ini, fim = texto.find("{"), texto.rfind("}")
    if ini < 0 or fim <= ini:
        return None
    try:
        d = json.loads(texto[ini:fim + 1])
    except Exception:
        return None
    titulo = str(d.get("titulo") or "").strip()
    narracao = str(d.get("narracao") or "").strip()
    corpo = str(d.get("corpo") or "").strip()
    pergunta = str(d.get("pergunta") or "").strip()
    if not titulo or not narracao or not corpo:
        return None
    if _termina_truncado(narracao) or \
            _termina_truncado(corpo):
        return None
    if not pergunta:
        pergunta = "Você compraria? 👀"
    return {"titulo": titulo.upper()[:80],
            "narracao": narracao, "corpo": corpo,
            "pergunta": pergunta}


def _chamar_ia_achadinho(prod):
    """Cadeia da casa (Gemini -> Groq -> Claude) pro
    roteiro do achadinho. Devolve o pacote ou None."""
    global _GEMINI_ESGOTADO
    prompt = _prompt_achadinho(prod)
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if chave and not _GEMINI_ESGOTADO:
        corpo = {"contents": [{"parts": [{"text": prompt}]}]}
        for modelo in MODELOS_GEMINI:
            req = urllib.request.Request(
                GEMINI_URL_BASE + modelo
                + ":generateContent",
                data=json.dumps(corpo).encode(),
                method="POST",
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": chave})
            try:
                with urllib.request.urlopen(
                        req, timeout=60) as r:
                    resp = json.loads(r.read())
                texto = (resp["candidates"][0]["content"]
                         ["parts"][0]["text"])
            except Exception as e:
                if _erro_de_cota(e):
                    _GEMINI_ESGOTADO = True
                    break
                log(f"ACHADINHO: Gemini/{modelo} "
                    f"falhou: {e}")
                continue
            pacote = _interpretar_achadinho(texto)
            if pacote:
                return pacote
    chave_g = os.environ.get("GROQ_API_KEY", "").strip()
    if chave_g:
        corpo = {"model": GROQ_MODELO_GERACAO,
                 "messages": [{"role": "user",
                               "content": prompt}]}
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(corpo).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + chave_g})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                resp = json.loads(r.read())
            pacote = _interpretar_achadinho(
                resp["choices"][0]["message"]["content"])
            if pacote:
                return pacote
        except Exception as e:
            log(f"ACHADINHO: Groq falhou: {e}")
    texto = chamar_claude_texto(prompt)
    if texto:
        return _interpretar_achadinho(texto)
    return None


def _pacote_achadinho_local(prod):
    """Sem IA: review curto montado dos dados do
    produto, nas 4 partes do estilo (gancho de
    utilidade, benefício no dia a dia, detalhes
    reais, fechamento pro link)."""
    nome = prod["titulo"]
    preco = prod["preco"]
    titulo = nome[:80].upper()
    desc = (prod["descricao"] or "").strip()
    narracao = ""
    for limite in (110, 60, 0):
        detalhe = (cortar_na_frase(desc, limite)
                   if limite else "")
        narracao = (
            f"Olha esse achadinho: {nome}. "
            "Ele facilita a sua vida no dia a dia, "
            "daqueles que a gente usa toda hora."
            + (f" {detalhe}" if detalhe else "")
            + (f" E tá por {preco}." if preco
               else "")
            + " O link tá na legenda pra você "
            "ver todos os detalhes.")
        if len(narracao.split()) <= 55:
            break
    detalhe = cortar_na_frase(desc, 160)
    corpo = detalhe if detalhe else (
        f"O {nome} tá fazendo sucesso porque "
        "resolve um problema real do dia a dia.")
    if preco and preco not in corpo:
        corpo += f" Preço de agora: {preco}."
    return {"titulo": titulo, "narracao": narracao,
            "corpo": corpo,
            "pergunta": "Você teria um desse? 👀"}


def _avisar_achadinho(link, motivo):
    _avisar_fonte("", "🛍️ ACHADINHO não saiu: " + motivo
                  + f"\nLink: {link}")


def _autopost_ig_hook(video, legenda):
    """Gancho do módulo ISOLADO de autopostagem no
    Instagram (autopost_ig.py, Parte 2 do pacote de
    2026-12-11): roda como subprocesso DEPOIS da entrega
    no Telegram. O módulo é DESLIGADO por padrão
    (AUTO_POST_IG) e qualquer falha dele é só logada
    aqui — NUNCA trava nem desfaz a entrega."""
    try:
        leg = WORK / "legenda_achadinho.txt"
        leg.write_text(legenda, encoding="utf-8")
        r = subprocess.run(
            [sys.executable, str(RAIZ / "autopost_ig.py"),
             str(video), str(leg)],
            capture_output=True, text=True, timeout=900)
        for linha in (r.stdout or "").splitlines()[-5:]:
            log("autopost_ig: " + linha)
        if r.returncode != 0:
            log(f"autopost_ig saiu com o código "
                f"{r.returncode} (só log — a entrega no "
                "Telegram já foi feita)")
    except Exception as e:
        log(f"autopost_ig: o gancho falhou ({e}) — a "
            "entrega segue normal")



def _foto_do_dono_achadinho():
    """Foto que o dono mandou junto com o link ou
    código da Shopee (env FOTO_FILE_ID, repassada
    pelo bot): baixa pela API do Telegram e valida
    como imagem de verdade. É o asset principal do
    vídeo — a produção não depende só do scraping
    da Shopee. Devolve o Path ou None (a produção
    segue com as fotos do anúncio)."""
    fid = (os.environ.get("FOTO_FILE_ID")
           or "").strip()
    if not fid:
        return None
    bruto = _baixar_video_telegram(
        fid, "produto_dono.bin")
    if not bruto:
        return None
    try:
        from PIL import Image
        img = Image.open(bruto)
        img.load()
        if min(img.size) < 300:
            log("ACHADINHO: foto do dono pequena "
                f"demais ({img.size}) — ignorada")
            return None
        saida = WORK / "produto_dono.jpg"
        img.convert("RGB").save(saida, quality=92)
        log("ACHADINHO: foto do dono aproveitada "
            "como asset principal")
        return saida
    except Exception as e:
        log(f"ACHADINHO: foto do dono inválida ({e})")
        return None

def _baixar_video_produto(url):
    """Baixa o vídeo do próprio anúncio (quando a
    Shopee expõe a URL no item). Limite de ~30 MB e
    validação pelo ffprobe. Devolve o Path ou None
    (a produção segue com as fotos)."""
    if not url:
        return None
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent":
                          ("Mozilla/5.0 (iPhone; CPU "
                           "iPhone OS 17_0 like Mac "
                           "OS X)")})
        destino = WORK / "produto_video.mp4"
        total = 0
        with urllib.request.urlopen(
                req, timeout=120) as r, \
                open(destino, "wb") as f:
            while True:
                bloco = r.read(1 << 20)
                if not bloco:
                    break
                total += len(bloco)
                if total > 30 * 1024 * 1024:
                    raise ValueError(
                        "vídeo do produto grande demais")
                f.write(bloco)
        if not _meta_video(destino):
            destino.unlink(missing_ok=True)
            return None
        return destino
    except Exception as e:
        log(f"ACHADINHO: vídeo do anúncio não "
            f"baixou ({e})")
        return None


def _hashtags_produto(titulo_produto):
    """5 hashtags do achadinho: a da casa, a da
    categoria e o resto das palavras fortes do
    nome do produto (montar_hashtags da casa já
    filtra as palavras fracas)."""
    tags = montar_hashtags(titulo_produto, "Shopee")
    if "#Achadinhos" not in tags:
        tags = tags[:4] + ["#Achadinhos"]
    return tags[:5]

def _produzir_achadinho(link, eventos):
    """ACHADINHO (pedido do Rangel, 2026-12-11): extrai
    o produto da Shopee, monta o vídeo vertical no
    padrão visual da Oxente com roteiro de achadinhos,
    legenda com o link dele, e entrega no Telegram com
    os botões (✅/❌ e ✂️/📜). NUNCA posta no Instagram
    por padrão — a autopostagem é o módulo isolado."""
    log(f"ACHADINHO: produzindo de {link}")
    _v = (os.environ.get("VERSAO_REF")
          or "").strip().lower()
    if _v in ("curta", "longa"):
        _VERSAO_REF.append(_v)
    prod = _extrair_produto_shopee(link)
    if not prod:
        if link.startswith("cod:"):
            _avisar_achadinho(
                link, "não achei produto nenhum pelo "
                      "código "
                      + link[4:].upper()
                      + " — a Shopee não retornou "
                      "nada por ele. Manda o link de "
                      "compartilhamento do produto "
                      "que eu produzo na hora.")
        elif link.startswith("id:"):
            _avisar_achadinho(
                link, "não achei a loja desse produto "
                      "só pelo código — manda o link "
                      "completo ou no formato ACHADINHO "
                      "<loja>.<produto>.")
        else:
            _avisar_achadinho(
                link, "não consegui extrair o produto "
                      "desse link — a Shopee não "
                      "respondeu ou o link não é de um "
                      "produto.")
        return 6
    link_final = prod.get("link") or link
    fotos = _baixar_fotos_produto(prod["imagens"])
    foto_dono = _foto_do_dono_achadinho()
    if foto_dono:
        fotos = [foto_dono] + fotos
    # Mídia em vídeo do review: a do dono (enviada
    # no Telegram) tem prioridade; senão, o vídeo
    # do próprio anúncio, quando a Shopee expõe.
    video_mid = None
    fid_vid = (os.environ.get("VIDEO_FILE_ID")
               or "").strip()
    if fid_vid:
        video_mid = _baixar_video_telegram(
            fid_vid, "produto_dono_video.mp4")
    if not video_mid and prod.get("video"):
        video_mid = _baixar_video_produto(
            prod["video"])
    if not fotos and not video_mid:
        _avisar_achadinho(
            link, "não consegui a mídia real desse "
                  "produto (nem foto nem vídeo do "
                  "anúncio, e nenhuma mídia "
                  "enviada) — sem mídia real eu não "
                  "gero o vídeo. Manda a foto ou o "
                  "vídeo do produto junto com o "
                  "link.")
        return 6
    pacote = _chamar_ia_achadinho(prod) or \
        _pacote_achadinho_local(prod)
    titulo = pacote["titulo"]
    narracao = limpar_narracao_tts(pacote["narracao"], [])
    audio = WORK / "narracao.mp3"
    if not gerar_narracao(texto_para_fala(narracao),
                          audio):
        _avisar_achadinho(link, "a narração não saiu "
                                "(o TTS falhou).")
        return 5
    video = WORK / "video.mp4"
    try:
        ok_render = renderizar_achadinho(
            fotos, audio, narracao, video,
            video_produto=video_mid)
    except Exception as e:
        log(f"ACHADINHO: a montagem estourou: {e}")
        ok_render = False
    if not ok_render or not video.exists():
        _avisar_achadinho(link, "a montagem do vídeo "
                                "falhou.")
        return 5
    legenda = (
        f"🛍️ {titulo} 🛍️\n\n"
        f"{pacote['corpo']}\n\n"
        f"🛒 Quer um também? Tá aqui o link: "
        f"{link_final}\n\n"
        + " ".join(_hashtags_produto(
            prod["titulo"])))
    chave = "achadinho:" + (
        prod["itemid"]
        or re.sub(r"[^a-z0-9]+", "-",
                  prod["titulo"].lower()).strip("-")[:40])
    evento = {"chave": chave, "titulo": titulo,
              "fonte": "Shopee", "link": link_final,
              "data": datetime.now(
                  timezone.utc).isoformat()}
    _carimbar_entrega(evento, "achadinho")
    if not enviar_telegram(video, legenda,
                           titulo=titulo,
                           id_curto=_id_curto(chave)):
        return 5
    eventos.append(evento)
    _gravar_posted(eventos)
    log("ACHADINHO entregue no Telegram com os botões")
    _autopost_ig_hook(video, legenda)
    return 0


def _montagem_direta(eventos):
    """TÍTULO + VÍDEO PRONTO (pedido do dono, 2026-12-12):
    ele manda o título (env TEMA) e um vídeo JÁ PRONTO
    (env VIDEO_FILE_ID) — a montagem é DIRETA no
    template da casa: o vídeo vai INTACTO
    (renderizar_video_pagina — encaixe inteiro no
    1080x1920 sobre o fundo desfocado dele mesmo, logo
    no canto, ÁUDIO ORIGINAL preservado e o fechamento
    VISUAL de 4s do template), SEM gerar narração, SEM
    IA no texto e sem encerramento FALADO. O título
    dele vira a chamada da legenda. Entrega como post
    (vídeo + legenda, com os botões) e registra no
    posted.json, como os demais sob demanda."""
    titulo = limpar_texto_tela(
        os.environ.get("TEMA", "").strip())
    fid = os.environ.get("VIDEO_FILE_ID", "").strip()
    if not titulo or not fid:
        _avisar_fonte("", "⚠️ TÍTULO + VÍDEO: faltou o "
                      "título ou o vídeo no disparo — "
                      "nada foi montado.")
        return 6
    bruto = _baixar_video_telegram(fid, "direto.mp4")
    if not bruto:
        _avisar_fonte("", "⚠️ TÍTULO + VÍDEO: não "
                      "consegui baixar o vídeo — o "
                      "limite da API do Telegram é de "
                      "20 MB por arquivo.")
        return 6
    meta = _meta_video(bruto)
    if not meta:
        _avisar_fonte("", "⚠️ TÍTULO + VÍDEO: o arquivo "
                      "não parece um vídeo válido — "
                      "nada foi montado.")
        return 6
    saida = WORK / "video.mp4"
    if not renderizar_video_pagina(bruto, meta, saida):
        _avisar_fonte("", "⚠️ TÍTULO + VÍDEO: a "
                      "montagem no template falhou "
                      "dessa vez — tenta de novo em "
                      "instantes.")
        return 6
    legenda = (titulo + "\n\n#OxenteVisse #Viral "
               "#Reels #Brasil #Fofoca")
    chave = ("direto:" + titulo + ":" + datetime.now(
        timezone.utc).isoformat())
    if not enviar_telegram(saida, legenda, titulo=titulo,
                           id_curto=_id_curto(chave),
                           rotulo="🌐 POST OPEN"):
        log("TÍTULO + VÍDEO: a entrega no Telegram falhou")
        return 5
    evento = {"chave": chave, "titulo": titulo,
              "fonte": "Vídeo do dono (montagem direta)",
              "link": "",
              "data": datetime.now(timezone.utc).isoformat()}
    _carimbar_entrega(evento, "sob-demanda")
    eventos.append(evento)
    _gravar_posted(eventos)
    log(f"TÍTULO + VÍDEO: montagem direta entregue: {titulo}")
    return 0


def _juntar_videos():
    """JUNTAR (bot, 2026-12-10): baixa os dois vídeos do
    dono (envs VIDEO_FILE_ID e VIDEO_FILE_ID_2 — o limite da
    API do Telegram é 20 MB por arquivo), une em sequência e
    devolve o MP4 unido no chat. Não é post: não entra no
    posted.json nem passa pela trava de post."""
    fid1 = os.environ.get("VIDEO_FILE_ID", "").strip()
    fid2 = os.environ.get("VIDEO_FILE_ID_2", "").strip()
    if not fid1 or not fid2:
        _avisar_juntar("faltou um dos dois vídeos no disparo.")
        return 6
    v1 = _baixar_video_telegram(fid1, "juntar_1.mp4")
    v2 = _baixar_video_telegram(fid2, "juntar_2.mp4")
    if not v1 or not v2:
        _avisar_juntar("não consegui baixar um dos vídeos — "
                       "o limite da API do Telegram é de "
                       "20 MB por arquivo.")
        return 6
    saida = WORK / "video.mp4"
    if not _concatenar_videos([v1, v2], saida):
        _avisar_juntar("não consegui unir os vídeos dessa vez.")
        return 6
    if _enviar_video(saida):
        _avisar_fonte("", "🎬 JUNTAR pronto: os dois vídeos "
                          "viraram um só 👆")
        log("JUNTAR: vídeo unido entregue no Telegram")
        return 0
    _avisar_juntar("uni os vídeos, mas o envio pro Telegram "
                   "falhou.")
    return 6


def _criar_carrossel(eventos):
    """CRIAR CARROSSEL <assunto> (pedido do dono, 2026-12-10):
    fluxo isolado, disparado pelo bot via workflow_dispatch.
    Pesquisa o tema nos feeds da casa (o mesmo casamento do
    BUSCAR), baixa as fotos reais da matéria pelo portão de
    sempre e entrega o CARROSSEL da casa (cartão + fotos cheias)
    + a legenda, em mensagens separadas no Telegram, registrando
    o evento no posted.json. Sem casamento ou sem fotos
    aprovadas: avisa no Telegram e sai com o código 6."""
    tema = os.environ.get("TEMA", "").strip()
    if not tema:
        log("CRIAR CARROSSEL sem tema — nada a fazer")
        return 6
    for _p in os.environ.get("FOTOS_USUARIO", "").split(","):
        _p = _p.strip()
        if _p and (RAIZ / _p).exists():
            _FOTOS_DO_DONO.append(str(RAIZ / _p))
    if _FOTOS_DO_DONO:
        log(f"CRIAR CARROSSEL: {len(_FOTOS_DO_DONO)} foto(s) "
            "do dono ativas nesta produção")
    candidatos = [c for c in coletar_candidatos()
                  if not eh_propaganda(c)]
    registrar_lote(candidatos)
    palavras = _palavras_tema(tema)
    casados = [c for c in candidatos if _tema_casa(c, palavras)]
    log(f"CRIAR CARROSSEL '{tema}': {len(casados)} item(ns) "
        "casando nos feeds da casa")
    pacote = None
    if not casados:
        # CRIAR CARROSSEL não depende dos feeds: sem
        # casamento, entra a CRIAÇÃO LIVRE (a IA monta a
        # matéria do assunto, com contexto e fotos da web).
        cand_livre, pacote = _criar_livre(tema)
        casados = [cand_livre]
        log("CRIAR CARROSSEL: feeds sem casamento — "
            "criação livre montada")
    if pacote is None:
        pacote = chamar_gemini(casados, tema)
    ordem = []
    if pacote:
        idx = pacote["indice"] - 1
        if 0 <= idx < len(casados):
            ordem.append((casados[idx], pacote))
    ordem += [(c, None) for c in casados]
    vistos = set()
    for cand, pac in ordem:
        chave = chave_evento(cand["titulo"], cand["fonte"])
        if chave in vistos:
            continue
        vistos.add(chave)
        if not cand.get("livre") and (
                ja_postado(chave, eventos) or
                titulo_ja_entregue(cand["titulo"], eventos)):
            continue
        fotos = baixar_imagens(cand, WORK, qtd=4)
        if cand.get("livre") and len(fotos or []) < 2:
            # Criação livre: completa com a busca web direta
            # (o mesmo portão) se as URLs candidatas do
            # candidato renderam pouco.
            fotos = list(fotos or []) + buscar_fotos_web(
                tema, 4 - len(fotos or []), WORK,
                existentes=fotos or [])
        if not fotos or len(fotos) < 2:
            log("CRIAR CARROSSEL: fotos insuficientes em '"
                + cand["titulo"][:60] + "' — próximo candidato")
            continue
        titulo = cand["titulo"]
        if pac:
            legenda = montar_legenda_ia(pac)
        else:
            legenda = montar_legenda_local(cand)
        legenda = deduplicar_paragrafos(legenda)
        itens = gerar_carrossel(titulo, fotos, WORK / "carrossel")
        if itens is None:
            continue
        (WORK / "legenda.txt").write_text(legenda, encoding="utf-8")
        log("legenda pronta:\n" + legenda)
        ok = True
        for f in itens:
            if not _enviar_foto(f):
                ok = False
                break
        if ok:
            _payload_car = {
                "chat_id": os.environ.get("TELEGRAM_CHAT_ID", ""),
                "text": legenda}
            _teclado_car = _teclado_post(_id_curto(chave))
            if _teclado_car:
                _payload_car["reply_markup"] = _teclado_car
            ok = bool(_telegram_json("sendMessage", _payload_car))
        if not ok:
            log("CRIAR CARROSSEL: a entrega no Telegram falhou")
            return 5
        eventos.append({
            "chave": chave, "titulo": titulo,
            "fonte": cand["fonte"], "link": cand.get("link", ""),
            "data": datetime.now(timezone.utc).isoformat(),
            "entregue_em": _agora_maceio_iso(),
            "tipo": "sob-demanda",
            "id_curto": _id_curto(chave),
            "pub_status": "pendente", "quem_clicou": None,
            "formato": "carrossel-criar"})
        _gravar_posted(eventos)
        log(f"CRIAR CARROSSEL entregue: {titulo[:60]}")
        return 0
    if any(c.get("livre") for c in casados):
        _avisar_criar(tema)
    else:
        _avisar_buscar(tema)
    return 6


def _texto_da_pagina(html_bruto):
    """O texto corrido de uma página de matéria: a
    og:description + os primeiros parágrafos de verdade
    (tags removidas). Matéria-prima do resgate de
    resumo. Devolve '' se nada prestar."""
    if not html_bruto:
        return ""
    if isinstance(html_bruto, bytes):
        html_bruto = html_bruto.decode("utf-8", "replace")
    og = ""
    m = re.search(r'property="og:description"\s+content="([^"]+)"',
                  html_bruto) or re.search(
        r'content="([^"]+)"\s+property="og:description"',
        html_bruto)
    if m:
        og = html.unescape(m.group(1)).strip()
    paras = []
    for pm in re.finditer(r"<p[^>]*>(.*?)</p>", html_bruto,
                          re.S | re.I):
        t = html.unescape(re.sub(r"<[^>]+>", " ", pm.group(1)))
        t = re.sub(r"\s+", " ", t).strip()
        if len(t) >= 60:
            paras.append(t)
        if sum(len(p) for p in paras) >= 1200:
            break
    corpo = " ".join(paras)
    if og and og not in corpo:
        corpo = (og + " " + corpo).strip()
    return corpo[:1500]


def _resgatar_resumo(cand):
    """RESGATE DO TEXTO (2026-12-11): o resumo que vem
    no feed de vários portais é um teaser SEM frase
    completa — o pacote local (legenda/narração a
    partir do resumo) devolvia vazio e o candidato era
    descartado EM SILÊNCIO, mesmo a matéria sendo
    válida. Aqui a matéria ganha uma segunda chance
    com o texto da PRÓPRIA página (og:description +
    parágrafos), passando pelas MESMAS travas de
    frase completa de sempre. Uma vez por candidato;
    só vale se o texto da página for maior que o
    resumo do feed. Post do X fica fora (a página dele
    não é a matéria)."""
    if cand.get("_resumo_resgatado"):
        return False
    link = cand.get("link") or ""
    if not link.startswith("http"):
        return False
    host = urllib.parse.urlparse(link).netloc.lower()
    if "x.com" in host or "twitter.com" in host:
        return False
    cand["_resumo_resgatado"] = True
    texto = _texto_da_pagina(baixar(link, timeout=20))
    if not texto or len(texto) <= len(cand.get("resumo") or ""):
        return False
    cand["resumo"] = texto
    log("texto resgatado da página da matéria ("
        + str(len(texto)) + " chars): "
        + cand["titulo"][:50])
    return True


OPCOES_PATH = RAIZ / "opcoes.json"


def _publicar_opcoes():
    """Publica o opcoes.json (a vitrine vigente) no repo:
    commit SÓ dele, com pull --rebase antes de cada
    tentativa — é esse arquivo que o bot lê pela API
    quando um botão da vitrine é tocado."""
    _git("add", OPCOES_PATH.name)
    if _git("diff", "--cached", "--quiet").returncode == 0:
        return
    _git("commit", "-q", "-m", "vitrine: opções atualizadas")
    for _ in range(3):
        _git("pull", "--rebase")
        if _git("push").returncode == 0:
            return
        time.sleep(3)


def _enviar_vitrine(opcoes, origem):
    """A MENSAGEM DA VITRINE (pedido dele, 2026-12-11):
    a lista curta das pautas novas aprovadas na dedup,
    com um botão por pauta — o dono toca no número e
    SÓ aquela pauta é produzida. Antes de mandar,
    grava e publica o opcoes.json (batch + opções): é
    ele que dá sentido aos botões quando são tocados.
    Devolve True se a mensagem saiu."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        log("vitrine: sem Telegram configurado — nada enviado")
        return False
    batch = str(int(time.time()))
    linhas = ["🗞️ VITRINE DE PAUTAS — novidades pra você "
              "escolher 👇",
              "Toca no número que eu produzo SÓ aquela, "
              "na hora:\n"]
    botoes = []
    for o in opcoes:
        titulo = " ".join((o["titulo"] or "").split())
        linhas.append(f"{o['n']}. {titulo[:90]} "
                      f"({o['fonte']})")
        botoes.append([{"text": f"{o['n']} • {titulo[:38]}",
                        "callback_data":
                            f"opc:{batch}:{o['n']}"}])
    dados = {"batch": batch, "origem": origem,
             "gerado_em":
                 datetime.now(timezone.utc).isoformat(),
             "opcoes": opcoes}
    OPCOES_PATH.write_text(
        json.dumps(dados, ensure_ascii=False, indent=2),
        encoding="utf-8")
    _publicar_opcoes()
    ok = _telegram_json("sendMessage", {
        "chat_id": chat, "text": "\n".join(linhas),
        "reply_markup": {"inline_keyboard": botoes}})
    if not ok:
        log("vitrine: a mensagem não saiu no Telegram")
    return bool(ok)


def _rodar_vitrine(frescos, eventos):
    """A VITRINE DA FÁBRICA (pedido dele, 2026-12-11):
    no ciclo automático (env CICLO_FABRICA), a fábrica
    NÃO produz sozinha — registra as melhores pautas
    frescas como 'oferecido' (pra nunca oferecer a
    mesma duas vezes), publica a vitrine e sai. A
    pauta que ele escolher volta pelo modo opcao do
    sob-demanda e é produzida na hora, sozinha."""
    ja = {e.get("chave") for e in eventos}
    novos = [c for c in frescos
             if c["chave"] not in ja][:5]
    if not novos:
        log("vitrine: nenhuma pauta nova pra oferecer "
            "agora")
        return 0
    agora = datetime.now(timezone.utc).isoformat()
    opcoes = []
    for i, c in enumerate(novos, 1):
        opcoes.append({"n": i, "titulo": c["titulo"],
                       "fonte": c["fonte"],
                       "link": c.get("link", ""),
                       "resumo": c.get("resumo", ""),
                       "escolhida": False})
        eventos.append({"chave": c["chave"],
                        "titulo": c["titulo"],
                        "fonte": c["fonte"],
                        "link": c.get("link", ""),
                        "data": agora,
                        "status": "oferecido"})
    _gravar_posted(eventos)
    git_publicar("fabrica: vitrine oferecida ("
                 + str(len(opcoes)) + " pautas)")
    if _enviar_vitrine(opcoes, "fabrica"):
        log(f"vitrine: {len(opcoes)} pauta(s) "
            "oferecida(s) pro dono escolher")
    return 0


def main():
    if "--pausa-ritmo" in sys.argv:
        # O loop do fabrica.yml pergunta a pausa do ritmo da
        # estratégia entre um post entregue e o próximo: só
        # imprime os segundos e sai (0 no pico).
        print(pausa_ritmo())
        return 0
    seco = "--dry-run" in sys.argv
    WORK.mkdir(parents=True, exist_ok=True)
    limpar_work()
    if not LOGO.exists() or not FINAL.exists():
        log("ERRO: faltam assets/logo.png ou assets/encerramento.png")
        return 4

    # Estado FRESCO já na largada: o que a vigia gravou desde o
    # checkout entra na foto inicial (ver recarregar_posted).
    eventos = recarregar_posted()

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
                log("candidato descartado: o texto "
                    "original não rendeu legenda/narração "
                    "completa — " + cand["titulo"][:60])
                return None
            titulo = cand["titulo"].strip().upper()
            narracao = texto_para_fala(nar)
            legenda = leg
        else:
            leg = montar_legenda_local(cand)
            nar = montar_narracao_local(cand)
            if not (leg and nar) and _resgatar_resumo(cand):
                leg = montar_legenda_local(cand)
                nar = montar_narracao_local(cand)
            if not (leg and nar):
                log("candidato descartado: sem texto "
                    "completo aproveitável (nem o resumo "
                    "do feed nem a página da matéria) — "
                    + cand["titulo"][:60])
                return None
            titulo = cand["titulo"].strip().upper()
            narracao = texto_para_fala(nar)
            legenda = leg
        # Limpeza final da narração (pedido do dono,
        # 2026-12-10): a FALA nunca cita fonte/portal — a fonte
        # vive só na legenda. Um ponto só, pros três caminhos
        # (IA, copiar e local), antes de qualquer uso da
        # narração (TTS e frases de cena). E o FECHO
        # falado da casa (2026-12-11): toda narração
        # termina com a pergunta final + "Siga a Oxente
        # e reposte este vídeo."
        narracao = _fecho_narracao(limpar_narracao_tts(
            narracao, _nomes_fontes_todas()))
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
        # CRIAR POST com vídeo do dono + "som original"/
        # "clipe" no assunto: o vídeo vai INTACTO no template
        # (renderizar_video_pagina, o mesmo da BBB24H), com o
        # áudio original — sem narração TTS. A trava confere
        # no formato "video-intacto". Sem as palavras, o
        # padrão segue: cortes mudos + narração.
        sem_narracao = bool(_SEM_NARRACAO) and (
            bool(_VIDEO_DO_DONO) or bool(_FOTOS_DO_DONO))
        if sem_narracao:
            log("CRIAR POST: SEM NARRAÇÃO (pedido do "
                "dono) — "
                + ("vídeo intacto com o áudio original"
                   if _VIDEO_DO_DONO else
                   "fotos no template, vídeo mudo, sem TTS"))
        som_original = bool(_VIDEO_DO_DONO) and (
            bool(_SOM_ORIGINAL) or sem_narracao)
        meta_dono = None
        if som_original:
            meta_dono = _meta_video(Path(_VIDEO_DO_DONO[0]))
            if not (meta_dono and renderizar_video_pagina(
                    Path(_VIDEO_DO_DONO[0]), meta_dono,
                    WORK / "video.mp4")):
                log("CRIAR POST: montar com o som original "
                    "falhou — caindo pro padrão (cortes "
                    "mudos + narração)")
                som_original = False
            else:
                log("CRIAR POST: vídeo do dono no template "
                    "com o SOM ORIGINAL")
        if not som_original and not sem_narracao \
                and not gerar_narracao(
                narracao, audio, tentar_tts=not seco):
            raise _TTSForaDoAr()
        # Vídeo da própria matéria? As cenas usam cortes mudos
        # dele. Sem vídeo (ou com qualquer problema no download),
        # ficam as fotos como sempre — nunca trava a produção.
        # (No --dry-run não há rede: o clipe nem é procurado.)
        clipe_t, clipe_meta_t = None, None
        if not seco and not som_original and not sem_narracao:
            # BBB24H, modo "video": o vídeo já foi baixado pra
            # extrair os frames — reaproveita, sem baixar de novo.
            cache_video = cand.get("_video_arquivo") or (
                _VIDEO_DO_DONO[0] if _VIDEO_DO_DONO else None)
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
        dur_sem_narracao = 0.0
        if sem_narracao and not som_original:
            ok_sn, dur_sem_narracao = \
                renderizar_sem_narracao(fotos, video,
                                        capa=capa)
            if not ok_sn:
                # O mudo falhou: cai pro padrão COM
                # narração em vez de perder o post.
                log("render sem narração falhou — "
                    "caindo pro padrão COM narração")
                if not gerar_narracao(
                        narracao, audio,
                        tentar_tts=not seco):
                    raise _TTSForaDoAr()
                sem_narracao = False
        if not som_original and not sem_narracao \
                and not renderizar(
                fotos, audio, titulo, narracao, video,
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
            "duracao_audio": (
                dur_sem_narracao if sem_narracao
                and not som_original
                else duracao_audio(audio)),
            "fotos": fotos,
            "fotos_da_materia": not seco and not any(
                o == "web" for o in fotos_origem.values()),
            "fotos_origem": fotos_origem,
            "permite_foto_web": bool(cand.get("fonte_fixa")),
            "fotos_distintas": contar_fotos_reais(fotos),
            "capa": capa, "capa_pulada_motivo": motivo_capa,
            "formato": ("video-intacto" if som_original
                        else "sem-narracao" if sem_narracao
                        else "reel"),
            "duracao_esperada": (
                float(meta_dono["dur"]) + 4.0
                if som_original else
                (dur_sem_narracao + 4.0 if sem_narracao
                 else None)),
            "audio_original": (
                _tem_audio(_VIDEO_DO_DONO[0])
                if som_original else None),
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

    bbb_url = os.environ.get("BBB24H_URL", "").strip()
    if bbb_url:
        # FUNÇÃO BBB24H (a forma final): quem chama é a VIGIA
        # (o item da fila dela, o link que o dono mandou pro
        # bot ou o modo ÚLTIMOS 5) — UM post das páginas
        # vigiadas, produzido e entregue na forma da BBB24H
        # (produzir_bbb24h): vídeo intacto com o áudio
        # original no template, ou carrossel; entrega POST
        # NOW. Códigos: 0 = entregue e gravado; 2 = já tinha
        # sido entregue (a vigia tira da fila sem contar
        # tentativa); 5 = Telegram falhou; 6 = não rendeu.
        post = resolver_post_x(bbb_url)
        if post is None:
            log("BBB24H: não consegui ler esse post do X")
            _avisar_fonte(
                bbb_url,
                f"⚠️ BBB24H: não consegui ler esse post do X: "
                f"{bbb_url}\nEle pode ter sido apagado, ser de "
                "conta protegida ou os espelhos estarem fora "
                "do ar agora.")
            return 6
        item = _item_do_post_x(post)
        nome_fonte = NOMES_FONTE_BBB24H.get(
            (post.get("usuario") or "").lower())
        if nome_fonte:
            item["fonte"] = nome_fonte
        if ja_postado(item["chave"], eventos):
            log("BBB24H: esse post já foi entregue antes — "
                "nada a fazer")
            return 2
        if eh_propaganda(item):
            log("BBB24H: o post caiu no filtro de publi — "
                "pulado")
            return 6
        codigo, evento = produzir_bbb24h(post, item,
                                         fotos_do_candidato)
        if codigo == 0 and evento:
            _carimbar_entrega(evento, "bbb24h")
            eventos.append(evento)
            tmp = POSTED.with_suffix(".json.tmp")
            tmp.write_text(json.dumps({"eventos": eventos},
                                      ensure_ascii=False,
                                      indent=2),
                           encoding="utf-8")
            tmp.replace(POSTED)
            log("evento gravado no posted.json: "
                + evento["chave"])
        elif codigo == 6:
            _avisar_fonte(
                bbb_url,
                "ℹ️ BBB24H: li o post, mas ele não rendeu um "
                "post válido (mídia aproveitável e legenda no "
                "padrão da casa) — não produzi esse post.")
        return codigo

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
        if not enviar_telegram(
                pronto_f["video"], pronto_f["legenda"],
                capa=pronto_f["capa"],
                id_curto=_id_curto(pronto_f["chave"]),
                rotulo=("📺 POST BBB" if _eh_reality(
                    item["titulo"]) else "🌐 POST OPEN")):
            log("Telegram falhou — vídeo e legenda estão no "
                "artefato da execução")
            return 5
        eventos.append({"chave": pronto_f["chave"],
                        "titulo": pronto_f["titulo"],
                        "fonte": item["fonte"],
                        "link": item["link"],
                        "data": datetime.now(timezone.utc).isoformat(),
                        "entregue_em": _agora_maceio_iso(),
                        "tipo": "sob-demanda",
                        "id_curto": _id_curto(pronto_f["chave"]),
                        "pub_status": "pendente",
                        "quem_clicou": None})
        tmp = POSTED.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"eventos": eventos},
                                  ensure_ascii=False, indent=2),
                       encoding="utf-8")
        tmp.replace(POSTED)
        log(f"evento gravado no posted.json: {pronto_f['chave']}")
        return 0

    # CRIAR POST / CRIAR CARROSSEL sob demanda (bot, 2026-12-10):
    # fluxo isolado por workflow_dispatch — não mexe no ciclo
    # automático. O CARROSSEL tem o caminho próprio; o POST segue
    # pelo fluxo do tema (TEMA) logo abaixo, com as fotos do dono
    # quando elas vêm (env FOTOS_USUARIO: caminhos no repo, em
    # uploads/, que o baixar_imagens passa a devolver).
    if os.environ.get("MODO_ACHADINHO", "").strip():
        return _produzir_achadinho(
            os.environ.get("TEMA", "").strip(), eventos)

    modo_criar = os.environ.get("MODO_CRIAR", "").strip().lower()
    if modo_criar == "juntar":
        return _juntar_videos()
    if modo_criar == "direto":
        return _montagem_direta(eventos)
    if modo_criar == "carrossel":
        return _criar_carrossel(eventos)
    if modo_criar == "post":
        _versao_env = (os.environ.get("VERSAO_REF")
                       or "").strip().lower()
        if _versao_env in ("curta", "longa"):
            _VERSAO_REF.append(_versao_env)
            log(f"REFAZER: versão {_versao_env} desta "
                "matéria — a faixa da narração e os "
                "limites do texto acompanham o pedido")
        for _p in os.environ.get("FOTOS_USUARIO", "").split(","):
            _p = _p.strip()
            if _p and (RAIZ / _p).exists():
                _FOTOS_DO_DONO.append(str(RAIZ / _p))
        if _FOTOS_DO_DONO:
            log(f"CRIAR POST: {len(_FOTOS_DO_DONO)} foto(s) do "
                "dono ativas nesta produção")
        _vid_id = os.environ.get("VIDEO_FILE_ID", "").strip()
        if _vid_id:
            _vid = _baixar_video_telegram(_vid_id)
            if _vid:
                _VIDEO_DO_DONO.append(str(_vid))
                log("CRIAR POST: vídeo do dono ativo — as "
                    "cenas usam os cortes mudos dele, com a "
                    "narração e a legenda do assunto")
        _tema_min = os.environ.get("TEMA", "").lower()
        if _VIDEO_DO_DONO and ("som original" in _tema_min
                               or "clipe" in _tema_min):
            _SOM_ORIGINAL.append(1)
            log("CRIAR POST: o assunto pede SOM ORIGINAL — "
                "o vídeo do dono vai intacto no template, "
                "com o áudio dele, sem narração")
        if ("sem narração" in _tema_min
                or "sem narracao" in _tema_min
                or "sem locução" in _tema_min
                or "sem locucao" in _tema_min
                or "sem voz" in _tema_min):
            _SEM_NARRACAO.append(1)
            log("CRIAR POST: o assunto pede SEM "
                "NARRAÇÃO — com vídeo, ele vai intacto "
                "com o áudio original; com fotos, o "
                "template sai mudo, sem TTS")

    # OPÇÃO DA VITRINE (2026-12-11): o dono escolheu uma
    # pauta na vitrine do Telegram — o bot despacha o
    # sob-demanda com o OPCAO_JSON dela e ESTE candidato,
    # sozinho, é produzido (o mesmo funil de sempre:
    # dedup, reserva, fotos, IA/local, trava final). A
    # reserva reassume o registro 'oferecido' da vitrine.
    eh_opcao = False
    cand_opcao = None
    _opcao_bruta = os.environ.get("OPCAO_JSON", "").strip()
    if _opcao_bruta:
        try:
            _op = json.loads(_opcao_bruta)
            cand_opcao = {"titulo": _op["titulo"],
                          "resumo": _op.get("resumo", ""),
                          "fonte": _op["fonte"],
                          "link": _op.get("link", "")}
            eh_opcao = True
            log("OPÇÃO DA VITRINE: produzindo a pauta "
                "escolhida pelo dono: "
                + cand_opcao["titulo"][:60])
        except Exception as e:
            log(f"OPCAO_JSON inválido: {e}")
            return 6

    tema = os.environ.get("TEMA", "").strip()
    # A fila da BBB24H NÃO é mais consumida aqui: desde a
    # arquitetura final (2026-12-10 18:46), a própria vigia
    # produz a fila dela chamando este produtor com a env
    # BBB24H_URL (ver o dispatch acima) — a fábrica cuida só
    # dos feeds, do BUSCAR e do FONTE.
    candidatos = ([cand_opcao] if eh_opcao else
                  [c for c in coletar_candidatos()
                   if not eh_propaganda(c)])
    log(f"{len(candidatos)} candidatos após o filtro de publi")
    # Portão de marca, sinal (2): URL de imagem repetida em
    # matérias diferentes do lote = placeholder do portal.
    registrar_lote(candidatos)
    pacote_forcado = None
    cand_livre = None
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
            if modo_criar == "post":
                # CRIAR POST não depende dos feeds: sem
                # casamento, entra a CRIAÇÃO LIVRE (a IA
                # monta a matéria do assunto, com o contexto
                # fresco da web).
                cand_livre, pacote_forcado = _criar_livre(tema)
                casados = [cand_livre]
                log("CRIAR POST: feeds sem casamento — "
                    "criação livre montada")
            else:
                log(f"BUSCAR: nenhum item fresco sobre o tema '{tema}'")
                _avisar_buscar(tema)
                return 6
        candidatos = casados
    frescos = []
    for c in candidatos:
        c["chave"] = chave_evento(c["titulo"], c["fonte"])
        # O cruzamento por TÍTULO com os eventos x: da BBB24H
        # entra junto: o mesmo fato que já saiu pela BBB24H não
        # sai de novo pela fábrica (ver titulo_ja_entregue).
        if not ja_postado(c["chave"], eventos) \
                and not titulo_ja_entregue(c["titulo"], eventos):
            frescos.append(c)
    if not frescos:
        if tema:
            if modo_criar == "post":
                if pacote_forcado is None:
                    cand_livre, pacote_forcado = \
                        _criar_livre(tema)
                frescos = [cand_livre]
                log("CRIAR POST: feeds já postados — "
                    "criação livre montada")
            else:
                log(f"BUSCAR: o tema '{tema}' casou nos feeds, mas "
                    "tudo já foi postado — nada novo pra produzir")
                _avisar_buscar(tema)
                return 6
        elif eh_opcao:
            _avisar_fonte(
                "", "⚠️ A pauta da vitrine que você "
                "escolheu já foi produzida por outro "
                "caminho — não produzi de novo pra não "
                "repetir o post.")
            return 3
        else:
            log("nenhum assunto fresco e novo — nada pra produzir agora")
            return 3
    log(f"{len(frescos)} assuntos novos")
    if not tema and not eh_opcao:
        # ESTRATÉGIA DA FÁBRICA (só no modo normal): triagem
        # barata + teto de notícia dura + a ORDEM das
        # tentativas passa a ser a da nota viral. Se a
        # estratégia não deixar ninguém (tudo duro com o teto
        # cheio), esta iteração não produz.
        frescos = aplicar_estrategia(frescos, eventos)
        if not frescos:
            log("estratégia: nenhum candidato passou (triagem/"
                "teto) — nada pra produzir agora")
            return 3

    # PRODUÇÃO DIRETA (ajuste dele, 2026-12-11, o
    # mesmo dia): o fluxo automático voltou a produzir
    # e entregar direto, sem vitrine nem escolha — a
    # vitrine (opcao/_rodar_vitrine) fica no código,
    # desligada, pra se um dia ele quiser reativar.

    # Ordem das tentativas: primeiro a escolha da IA (se ela
    # respondeu); depois TODOS os candidatos pelo caminho local/
    # RSS, na ordem dos feeds — inclusive a escolha da IA, que
    # pode render um post limpo pelo caminho local. A primeira
    # tentativa aprovada na trava final é a que vai pro ar.
    pacote = pacote_forcado or chamar_gemini(frescos, tema or None)
    tentativas = []
    if pacote:
        idx = pacote["indice"] - 1
        esc = frescos[idx] if 0 <= idx < len(frescos) else frescos[0]
        tentativas.append((esc, pacote))
    tentativas += [(c, None) for c in frescos]
    pronto = None
    chave_reservada = None
    sem_cache = {}
    try:
        for cand, pac in tentativas:
            if not tema:
                # MODO NORMAL: antes de renderizar QUALQUER
                # coisa deste candidato, a checagem SEMÂNTICA
                # (o mesmo fato com outro título) e a RESERVA
                # do evento (claim-before-deliver) — ver as
                # funções. BUSCAR/FONTE/BBB24H não passam por
                # aqui: o comportamento deles é o de sempre.
                if cand["chave"] not in sem_cache:
                    sem_cache[cand["chave"]] = \
                        eh_duplicata_semantica(cand, eventos)
                if sem_cache[cand["chave"]]:
                    log("duplicata semântica — candidato pulado: "
                        + cand["titulo"][:60])
                    continue
                if not reservar_evento(cand, eventos):
                    continue
                chave_reservada = cand["chave"]
            try:
                pronto = produzir_tentativa(cand, pac)
            except _TTSForaDoAr:
                if chave_reservada == cand["chave"]:
                    remover_reserva(cand, eventos)
                    chave_reservada = None
                raise
            if pronto:
                break
            if chave_reservada == cand["chave"]:
                # Candidato descartado na produção: a reserva
                # sai junto (decisão em remover_reserva).
                remover_reserva(cand, eventos)
                chave_reservada = None
    except _TTSForaDoAr:
        log("ERRO: TTS falhou 3 vezes — sem narração, sem Reel")
        return 4
    if pronto is None:
        if tema:
            if modo_criar == "post" and pacote_forcado is None:
                # CRIAR POST: os feeds casaram mas nada rendeu
                # post válido — a última palavra é a CRIAÇÃO
                # LIVRE, nunca o aviso do BUSCAR.
                cand_livre, pacote_forcado = _criar_livre(tema)
                try:
                    pronto = produzir_tentativa(cand_livre,
                                                pacote_forcado)
                except _TTSForaDoAr:
                    log("ERRO: TTS falhou 3 vezes — sem "
                        "narração, sem Reel")
                    return 4
            if pronto is None:
                if modo_criar == "post":
                    _avisar_criar(tema)
                else:
                    log(f"BUSCAR: o tema '{tema}' casou nos feeds, mas "
                        "nenhum candidato rendeu post válido (frase "
                        "completa, foto real e trava final) — nada "
                        "produzido")
                    _avisar_buscar(tema)
                return 6
        if eh_opcao:
            _avisar_fonte(
                "", "⚠️ A pauta da vitrine que você "
                "escolheu não rendeu post válido agora "
                "(foto real ou texto completo faltando). "
                "Escolhe outra da vitrine ou manda um "
                "BUSCAR do tema.")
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

    if not enviar_telegram(video, legenda, capa=capa,
                           id_curto=_id_curto(chave),
                           rotulo="🌐 POST OPEN"):
        log("Telegram falhou — vídeo e legenda estão no artefato da execução")
        if chave_reservada == chave:
            # Falha de ENTREGA (exit 5): a reserva sai — o
            # assunto NÃO foi entregue e não pode ficar
            # bloqueado como se tivesse sido.
            remover_reserva(item, eventos)
        return 5

    # A categoria e a nota da estratégia vão junto no registro:
    # são elas que alimentam a janela do teto nas próximas
    # rodadas.
    evento = {"chave": chave, "titulo": titulo,
              "fonte": item["fonte"], "link": item.get("link", ""),
              "data": datetime.now(timezone.utc).isoformat()}
    if item.get("_categoria"):
        evento["categoria"] = item["_categoria"]
    if item.get("_nota") is not None:
        evento["nota"] = round(float(item["_nota"]), 1)
    _carimbar_entrega(evento, "automatico" if not tema
                      else "sob-demanda")
    if not tema:
        # MODO NORMAL: quem produziu foi a RESERVA feita antes
        # do render — ela vira o registro definitivo aqui
        # (marcar_entregue, com a gravação protegida). Não
        # existe mais o vão entrega→registro onde a duplicata
        # nascia: se o processo morresse entre a entrega e
        # este ponto, a reserva publicada continuaria barrando
        # a repetição.
        marcar_entregue(evento, eventos)
    else:
        # BUSCAR: comportamento de sempre — anexa e grava o
        # arquivo; quem commita é o passo do workflow.
        eventos.append(evento)
        _gravar_posted(eventos)
    log(f"evento gravado no posted.json: {chave}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
