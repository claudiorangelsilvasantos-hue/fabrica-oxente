#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vigia da BBB24H — o OLHO das páginas do X (Oxente Visse).

Arquitetura final do Rangel (2026-12-10 18:46): "vai ficar no
bot: o GitHub + Cloudflare" — o OLHO lê as páginas na
Cloudflare, a PRODUÇÃO roda aqui no GitHub e o comando é pelo
bot do Telegram. A vigia roda no GitHub Actions (vigia.yml) e
é INDEPENDENTE da fábrica: post das páginas NÃO precisa da
fábrica ligada.

COMO RODA: o relógio do GitHub só dispara a cada 5 min,
então cada execução fica viva ~55 min checando a cada 3 min
POR DENTRO (a palavra dele: checagem a cada 3 minutos), e o
gatilho de 5 em 5 min engata a próxima execução.

AS PÁGINAS (pesquisa aprovada por ele em 2026-12-10 18:45):
@centralreality, @choquei, @bbb (oficial), @RealitySocial e
@HugoGloss — cobertura de BBB em tempo real. A Fonte da
legenda de cada post é a página de onde ele veio.

FILTRO DE TEMA (regra dele: BBB desde 2026-12-10; A
Fazenda incluída em 2026-12-11; e NO MESMO DIA, por
decisão dele, o filtro SAIU da checagem automática): na
checagem automática entra post novo de QUALQUER pauta
das páginas monitoradas — passou na deduplicação e tem
conteúdo válido (original, com mídia), entra na fila e
produz na hora. O filtro de BBB e A Fazenda (a lista
TERMOS_BBB abaixo) sobrevive SÓ no ÚLTIMOS 5, que é o
comando exclusivo da BBB24H.

A LEITURA, em ordem de tentativa por página:
  1. o WORKER DA CLOUDFLARE (worker/vigia-worker.js no repo)
     — o X não responde à leitura direta dos computadores do
     GitHub (a vigia nasceu "cega" lendo daqui: 5 tentativas,
     nenhuma rota respondeu), mas responde à rede da
     Cloudflare (provado em 2026-12-10 18:38). Contrato:
     GET <WORKER>?conta=<handle> → JSON com a lista de posts
     {id, texto, fotos[], video_url, conta, reply, rt};
  2. as rotas de RESERVA: o espelho srv do X, o espelho cdn
     e o RSS público (RSSHub/Nitter) — se um dia voltarem a
     responder daqui, a vigia funciona mesmo sem o Worker.
NENHUMA rota usa login nem a conta dele.

O FLUXO de cada checagem:
  - lê as 5 páginas; post novo (acima da marca d'água da
    conta e nunca visto), de qualquer pauta, entra na
    fila (fila_central.json) e a fila DRENA
    INTEIRA na mesma checagem (modo imediato, 2026-12-11):
    vídeo atrás de vídeo, sem teto por rodada.
    Na ESTREIA de cada página, tudo que já existe vira base
    e NADA é enfileirado — sem despejar o histórico;
  - a vigia PRODUZ a fila ELA MESMA, chamando o produzir.py
    com a env BBB24H_URL (a forma final da BBB24H: vídeo
    intacto com o áudio original no template, ou carrossel;
    entrega POST NOW). O item só sai da fila depois da
    entrega confirmada; 3 tentativas e a entrada é
    descartada — e o descarte AVISA no Telegram, uma vez
    por item, com o motivo curto da última falha. No
    máximo 2 produções por checagem, pra checagem
    continuar no ritmo de 3 em 3. A memória de cada item
    que sai da fila é salva e publicada NA HORA (não só
    no fim do ciclo): perder o job no timeout do GitHub
    não perde mais o registro do que já foi entregue;
  - o estado (central_vistos.json: vistos e marca d'água POR
    CONTA), a fila e o posted.json voltam pro repo em
    commit — é a memória entre execuções. O formato antigo
    do estado (só a Central, campos na raiz) migra sozinho
    na primeira leitura.

MODOS (envs do workflow_dispatch — o contrato que o bot do
Telegram já usa; estes modos rodam UMA vez e saem):
  VIGIA_URL=<url de um post> → produz AQUELE post na hora,
    na forma da BBB24H, qualquer que seja a página (quem
    colou o link no bot escolheu o post — o filtro de tema é
    da checagem automática, não deste modo). LEGENDA_CENTRAL
    (nova|video|copiar) acompanha, quando o dono pede.
  VIGIA_MODO=ultimos5 → o modo ÚLTIMOS 5 da BBB24H: os 5
    posts de BBB mais recentes das páginas que ainda NÃO
    foram entregues (anti-duplicado pelo posted.json e pela
    fila; o mesmo fato vindo de duas páginas entra uma vez
    só, pela página de maior prioridade), produzidos do mais
    antigo pro mais novo. No fim SEMPRE sai UMA mensagem
    final no Telegram: quantos entregou (e por que menos
    de 5, quando for o caso) ou, entregando zero, o MOTIVO
    (a leitura falhou, nenhum post recente é de BBB, os
    recentes já foram entregues ou nenhum passou na
    produção) — falha nunca é silêncio (pedido dele,
    2026-12-10 19:31).
  VIGIA_UMA_VEZ=1 → um ciclo de checagem e sai (depuração).
  VIGIA_DURACAO_S=<segundos> → muda a duração do loop.

CEGUEIRA: se TODAS as páginas falharem em TODAS as rotas, a
falha conta; 5 checagens cegas seguidas abrem o episódio
com UM aviso no Telegram, e outro quando a leitura voltar.
Enquanto o episódio durar, no máximo UM lembrete a cada
60 min — TODOS os avisos de cegueira (o geral e os por
conta) passam pela mesma janela global gravada no estado,
então nada se repete a cada checagem nem quando a leitura
oscila. Durante o episódio, o intervalo entre checagens
sobe uma escada pelo número de falhas seguidas (3 min →
6 → 10 → 15 → 20 → 30 min no teto): martelar a rota
limitada do X — o 429 — só prolonga o bloqueio. A escada
mora no estado em disco, continua de uma execução pra
outra e volta aos 3 min na primeira leitura boa.
E a cegueira também é contada POR CONTA: @centralreality
ou @choquei mudas por 5 checagens seguidas ganham aviso
próprio — mesmo com as outras páginas respondendo — mas
também respeitando a janela global de 60 min.

ANTI-RAJADA (auditoria do Gemini, 2026-12-10): dentro de
um ciclo, as 5 páginas NÃO são lidas no mesmo segundo —
entre uma e outra há um respiro sorteado de 25–40s (o
ciclo fecha em ~2,5 min, dentro da janela de 3 min).
Rajada sincronizada é o que mais dispara o 429 do X. O
caminho manual (ÚLTIMOS 5/link) não ganha essa espera:
comando do dono é pra rodar rápido, e o cache do Worker
segura a rajada dele.

MODO IMEDIATO (pedido dele, 2026-12-11): a produção NÃO
espera a próxima checagem nem tem teto por rodada —
post aprovado no filtro (BBB e A Fazenda) e na
deduplicação entra na fila e a fila drena inteira na
mesma checagem, um vídeo atrás do outro, com o estado
salvo a cada entrega (se a execução acabar no meio, a
próxima continua de onde parou, sem repetir nem gerar
fantasma). A produção é a da própria vigia (subprocesso
do produzir.py): despachar um workflow por post só
somaria fila e risco de execução fantasma no GitHub,
sem ganhar velocidade. O cron de 5 min segue como a
checagem contínua de fundo, e o backoff em escada da
cegueira segue valendo quando nada responde.

VITRINE (construída e DESLIGADA no mesmo dia,
2026-12-11): por algumas horas a checagem automática
ofereceu as novidades numa vitrine pro dono escolher;
ele mandou voltar à PRODUÇÃO DIRETA — novidade
aprovada vira vídeo e entrega na hora, sem escolha.
A função oferecer_vitrine fica no código, sem uso,
pra reativar se ele pedir.
"""

import json
import os
import random
import re
import subprocess
import sys
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VISTOS_PATH = RAIZ / "central_vistos.json"
FILA_PATH = RAIZ / "fila_central.json"
OPCOES_PATH = RAIZ / "opcoes.json"
POSTED_PATH = RAIZ / "posted.json"

# As páginas vigiadas, NA ORDEM DE PRIORIDADE (é ela que
# desempata o mesmo fato vindo de duas páginas no ÚLTIMOS 5).
CONTAS = ["centralreality", "choquei", "bbb", "realitysocial",
          "hugogloss"]
NOMES = {"centralreality": "Central Reality", "choquei": "Choquei",
         "bbb": "Big Brother Brasil",
         "realitysocial": "Reality Social",
         "hugogloss": "Hugo Gloss"}

# O Worker da Cloudflare — a PRIMEIRA rota de leitura (ver o
# cabeçalho). O código dele mora em worker/vigia-worker.js.
WORKER_URL = ("https://vigia-teste.claudiorangelsilvasantos"
              ".workers.dev/")

# ---------------------------------------------------------------
# FILTRO DE TEMA — A LISTA DE TERMOS (lugar único, fácil
# de editar: é aqui, e só aqui). Desde 2026-12-11 esta
# lista vale SÓ pro ÚLTIMOS 5 (o comando BBB24H): lá, o
# post entra se o texto dele (sem acento, minúsculas)
# contiver QUALQUER um destes termos — os de BBB e os
# de A Fazenda. Na checagem automática NÃO há filtro de
# tema (decisão dele, 2026-12-11). Os termos
# da Fazenda são os precisos do programa ("a fazenda",
# a hashtag "afazenda", "fazendeiro", "na roca",
# "da roca", "lampiao") — "fazenda" sozinho ficou de
# fora pra não pegar notícia de fazenda de verdade, e
# "peao" também (é pedaço de "campeao").
TERMOS_BBB = [
    "bbb", "big brother", "paredao", "prova do lider",
    "prova do anjo", "big fone", "bigfone", "monstro",
    "lider da semana", "anjo da semana", "bate e volta",
    "jogo da discordia", "sincerao", "quarto branco",
    "quarto secreto", "casa de vidro", "formacao de paredao",
    "eliminacao do bbb", "votacao do bbb", "gshow",
    # A Fazenda (decisão dele, 2026-12-11):
    "a fazenda", "afazenda", "fazendeiro", "na roca",
    "da roca", "lampiao",
]
# ---------------------------------------------------------------

INTERVALO_S = 180  # a palavra do Rangel: checagem a cada 3 min
# O respiro ANTI-RAJADA entre a leitura de uma página e
# outra no ciclo automático (ver espera_entre_contas).
JITTER_CONTAS_MIN_S = 25
JITTER_CONTAS_MAX_S = 40
# A cegueira POR CONTA: as duas páginas que mais importam
# ganham aviso próprio quando mudam por checagens seguidas
# — mesmo que as outras sigam respondendo (ver checar_conta).
CONTAS_ALERTA_CEGA = ("centralreality", "choquei")
FALHAS_CONTA_PRA_AVISO = 5
# Cega (nenhuma página respondeu — o 429 do X), a vigia
# espaça a próxima checagem numa escada pelo número de
# checagens cegas seguidas: 3 min na primeira, depois 6,
# 10, 15, 20 e 30 min no teto, até a leitura voltar (ver
# espera_ate_proxima). Martelar a rota limitada só
# prolonga o bloqueio.
ESPERA_CEGA_ESCADA_S = (180, 360, 600, 900, 1200, 1800)
# A janela global dos avisos de cegueira: queda e volta
# avisam na hora; enquanto durar o episódio, no máximo
# 1 lembrete a cada 60 min, somando TODAS as fontes de
# aviso (geral + por conta).
AVISO_CEGA_INTERVALO_S = 3600
DURACAO_S = int(os.environ.get("VIGIA_DURACAO_S", "3300"))
FALHAS_PRA_CEGUEIRA = 5
MAX_VISTOS = 500           # ids lembrados por conta
# MODO IMEDIATO (pedido dele, 2026-12-11): tem notícia
# aprovada, produz na hora — a fila drena inteira na
# mesma checagem, vídeo atrás de vídeo, sem teto por
# rodada. Os números abaixo são só válvulas físicas de
# segurança (a fila em si já é limitada por LIMITE_FILA);
# o que não couber no tempo da execução fica salvo em
# disco pra próxima checagem, sem perder nada.
POR_CONTA_POR_CHECAGEM = 10  # válvula: novos por página
MAX_POR_CHECAGEM = 999       # válvula: produções/checagem
FILA_MAX_TENTATIVAS = 3      # falhou 3 vezes, a entrada sai
LIMITE_FILA = 40             # a fila nunca passa disso

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")


def log(msg):
    print(f"[vigia] {msg}", flush=True)


def _norm(texto):
    """Sem acento e minúsculas — a normalização das comparações."""
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t
                   if not unicodedata.combining(c)).lower()


def eh_bbb(texto):
    """O filtro de tema (BBB e A Fazenda): o texto do
    post casa com a lista?"""
    t = _norm(texto)
    return any(termo in t for termo in TERMOS_BBB)


def baixar(url, timeout=30):
    """Baixa uma URL e devolve os bytes. None se falhar."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status != 200:
                return None
            return r.read()
    except Exception:
        return None


def _post(id_, texto, fotos, video, reply=False, rt=False):
    return {"id": str(id_), "texto": texto or "",
            "fotos": fotos or [], "video": video,
            "reply": bool(reply), "rt": bool(rt)}


# ----------------------------------------------------- rotas de leitura
def _video_do_tweet(tw):
    """A melhor URL de vídeo (maior bitrate mp4) de um tweet."""
    midias = ((tw.get("extended_entities") or {}).get("media")
              or (tw.get("entities") or {}).get("media") or [])
    for md in midias:
        if md.get("type") in ("video", "animated_gif"):
            variantes = ((md.get("video_info") or {})
                         .get("variants") or [])
            mp4 = [v for v in variantes
                   if v.get("content_type") == "video/mp4"
                   and v.get("url")]
            if mp4:
                return max(mp4,
                           key=lambda v: v.get("bitrate") or 0
                           )["url"]
    return None


def _post_do_tweet(tw):
    midias = ((tw.get("extended_entities") or {}).get("media")
              or (tw.get("entities") or {}).get("media") or [])
    fotos = [md["media_url_https"] + "?name=orig" for md in midias
             if md.get("type") == "photo"
             and md.get("media_url_https")]
    texto = re.sub(r"https://t\.co/\S+\s*$", "",
                   tw.get("full_text") or tw.get("text")
                   or "").strip()
    return _post(tw.get("id_str") or tw.get("id"), texto, fotos,
                 _video_do_tweet(tw),
                 reply=bool(tw.get("in_reply_to_status_id_str")),
                 rt=texto.startswith("RT @"))


def _posts_do_next_data(html):
    """Os posts do __NEXT_DATA__ de uma página de timeline."""
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">'
        r"(.*?)</script>", html, re.S)
    if not m:
        return None
    try:
        dados = json.loads(m.group(1))
        entradas = (dados["props"]["pageProps"]["timeline"]
                    ["entries"])
    except Exception:
        return None
    posts = []
    for e in entradas:
        tw = ((e or {}).get("content") or {}).get("tweet")
        if tw:
            p = _post_do_tweet(tw)
            if p["id"]:
                posts.append(p)
    return posts or None


def _posts_via_worker(conta):
    """PRIMEIRA ROTA: o Worker da Cloudflare (o contrato está
    no cabeçalho). Resposta fora do contrato (o Worker antigo
    de teste, por exemplo, devolve estatísticas) = a rota
    falha e a vigia cai pras de reserva, sem quebrar nada."""
    bruto = baixar(WORKER_URL + "?conta=" + conta)
    if not bruto:
        return None
    try:
        dados = json.loads(bruto)
    except Exception:
        return None
    if isinstance(dados, dict):
        dados = dados.get("posts")
    if not isinstance(dados, list):
        return None
    posts = []
    for d in dados:
        if not isinstance(d, dict) or not d.get("id"):
            continue
        posts.append(_post(
            d["id"], d.get("texto"),
            [f for f in (d.get("fotos") or []) if f],
            d.get("video_url") or None,
            reply=bool(d.get("reply")), rt=bool(d.get("rt"))))
    return posts or None


def _posts_via_srv(conta):
    bruto = baixar(
        "https://syndication.twitter.com/srv/timeline-profile/"
        f"screen-name/{conta}")
    if not bruto:
        return None
    return _posts_do_next_data(bruto.decode("utf-8", "ignore"))


def _posts_via_cdn(conta):
    bruto = baixar(
        "https://cdn.syndication.twimg.com/timeline/profile"
        f"?screen_name={conta}&lang=pt")
    if not bruto:
        return None
    try:
        dados = json.loads(bruto)
    except Exception:
        return None
    return _posts_do_next_data(dados.get("body") or "")


def _posts_via_rss(conta):
    for url in (f"https://rsshub.app/twitter/user/{conta}",
                f"https://rsshub.rssforever.com/twitter/user/"
                f"{conta}",
                f"https://nitter.privacydev.net/{conta}/rss",
                f"https://nitter.poast.org/{conta}/rss"):
        bruto = baixar(url)
        if not bruto:
            continue
        try:
            raiz = ET.fromstring(bruto)
        except Exception:
            continue
        posts = []
        for item in raiz.iter("item"):
            link = (item.findtext("link") or "").strip()
            m = re.search(r"/status/(\d+)", link)
            if not m:
                continue
            titulo = (item.findtext("title") or "").strip()
            posts.append(_post(m.group(1), titulo, [], None,
                               rt=titulo.startswith("RT @")))
        if posts:
            return posts
    return None


ROTAS = (("worker da Cloudflare", _posts_via_worker),
         ("srv", _posts_via_srv),
         ("cdn", _posts_via_cdn),
         ("rss público", _posts_via_rss))


def ler_conta(conta):
    """Lê UMA página pelas rotas, na ordem. Devolve
    (posts, nome_da_rota) ou (None, None) se tudo falhar."""
    for nome, rota in ROTAS:
        try:
            posts = rota(conta)
        except Exception:
            posts = None
        if posts:
            return posts, nome
    return None, None


# ------------------------------------------------------------ estado/fila
def carregar_json(caminho, padrao):
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else padrao
    except Exception:
        return padrao


def salvar_json(caminho, dados):
    tmp = caminho.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False,
                              indent=2), encoding="utf-8")
    tmp.replace(caminho)


def carregar_estado():
    """O estado por conta. O formato ANTIGO (só a Central,
    com vistos/marca na raiz do arquivo) migra sozinho: os
    campos viram a conta centralreality."""
    dados = carregar_json(VISTOS_PATH, {})
    contas = dados.get("contas")
    if not isinstance(contas, dict):
        contas = {}
        if dados.get("vistos") or dados.get("marca"):
            contas["centralreality"] = {
                "vistos": [str(v)
                           for v in dados.get("vistos", [])],
                "marca": dados.get("marca"),
                "inicializado": bool(dados.get("inicializado")),
            }
            log("estado antigo migrado pro formato por conta "
                "(a Central guardou vistos e marca)")
    for conta in CONTAS:
        c = contas.setdefault(conta, {})
        if not isinstance(c, dict):
            contas[conta] = c = {}
        c.setdefault("vistos", [])
        c.setdefault("marca", None)
        c.setdefault("inicializado", False)
    return {"contas": contas,
            "falhas": int(dados.get("falhas") or 0),
            "cega": bool(dados.get("cega")),
            "cega_desde": dados.get("cega_desde"),
            "ultimo_aviso_cega": float(
                dados.get("ultimo_aviso_cega") or 0)}


def carregar_fila():
    dados = carregar_json(FILA_PATH, {"fila": []})
    fila = []
    for e in dados.get("fila", []):
        if isinstance(e, dict) and e.get("id"):
            # Entrada da fase 1 (sem "conta") é da Central.
            e.setdefault("conta", "centralreality")
            fila.append(e)
    return fila


def ids_postados():
    """Os ids x:<id> já entregues (o anti-duplicado)."""
    dados = carregar_json(POSTED_PATH, {"eventos": []})
    ids = set()
    for e in dados.get("eventos", []):
        chave = str(e.get("chave", ""))
        if chave.startswith("x:"):
            ids.add(chave[2:])
    return ids


def _git(*args):
    return subprocess.run(["git", "-C", str(RAIZ), *args],
                          capture_output=True, text=True)


def git_publicar(mensagem):
    """Grava estado/fila/posted no repo: commit + push com
    pull --rebase antes de CADA tentativa — 3 tentativas,
    ~5s entre elas. A fábrica publica no mesmo repo e o
    comando manual da BBB24H agora roda em paralelo com o
    loop, então um push pode perder a corrida
    (non-fast-forward): o rebase integra o que o outro
    publicou e a repetição conclui, sem perder commit de
    nenhum dos lados. Esgotando as 3, loga ALTO e segue
    sem travar — a próxima publicação tenta de novo. Sem
    mudança, sem commit."""
    _git("add", VISTOS_PATH.name, FILA_PATH.name,
         POSTED_PATH.name)
    if _git("diff", "--cached", "--quiet").returncode == 0:
        return
    _git("commit", "-q", "-m", mensagem)
    for tentativa in range(1, 4):
        _git("pull", "--rebase")
        r = _git("push")
        if r.returncode == 0:
            log("estado publicado no repo")
            return
        if tentativa < 3:
            log(f"push recusado (tentativa {tentativa}/3) "
                "— puxando de novo e repetindo")
            time.sleep(5)
    log("⚠️ PUSH DO ESTADO FALHOU nas 3 tentativas — o "
        "estado fica só neste runner e a próxima "
        "publicação tenta de novo")


def espera_entre_contas():
    """O respiro ANTI-RAJADA entre a leitura de uma página e
    outra no ciclo automático: 25–40s sorteados. O 429 do X
    é disparado por RAJADA — as 5 páginas pedidas no mesmo
    segundo, a cada 3 min cravados, são a assinatura
    perfeita de robô (auditoria do Gemini, 2026-12-10).
    Espaçadas, o ciclo das 5 fecha em ~2,5 min, dentro da
    janela de 3 min. O caminho MANUAL (ÚLTIMOS 5 e o link
    direto) NÃO passa por aqui: ele chama ler_conta direto,
    sem espera entre contas — comando do dono é pra rodar
    rápido, e quem segura a rajada dele é o cache do
    Worker."""
    time.sleep(random.uniform(JITTER_CONTAS_MIN_S,
                              JITTER_CONTAS_MAX_S))


def _pode_avisar_cega(estado, agora=None):
    """A janela global dos avisos de cegueira: passou
    AVISO_CEGA_INTERVALO_S desde o último aviso de
    cegueira (de qualquer fonte)? É o que impede o
    alerta de se repetir a cada checagem."""
    if agora is None:
        agora = time.time()
    ultimo = float(estado.get("ultimo_aviso_cega") or 0)
    return agora - ultimo >= AVISO_CEGA_INTERVALO_S


def _registrar_aviso_cega(estado, agora=None):
    if agora is None:
        agora = time.time()
    estado["ultimo_aviso_cega"] = agora


def espera_ate_proxima(estado):
    """Quanto esperar até a próxima checagem do loop. Com
    leitura, os 3 min da palavra do Rangel. CEGA (a última
    checagem não leu nenhuma página — o episódio de 429 do
    X), a espera sobe a escada pelo número de checagens
    cegas seguidas: 3 min, 6, 10, 15, 20 e 30 min no teto
    (com um sorteio curto por cima) — ficar batendo na
    rota limitada a cada 3 min só prolonga o bloqueio. O
    contador mora no estado em disco, então a escada
    continua de uma execução pra outra. Volta aos 3 min
    na primeira checagem que ler alguma página (é quando
    o contador de falhas zera)."""
    falhas = int(estado.get("falhas") or 0)
    if falhas <= 0:
        return INTERVALO_S
    idx = min(falhas, len(ESPERA_CEGA_ESCADA_S)) - 1
    return (ESPERA_CEGA_ESCADA_S[idx]
            + random.randint(0, 60))


def avisar_telegram(texto, botoes=None):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return False
    payload = {"chat_id": chat, "text": texto}
    if botoes:
        payload["reply_markup"] = {"inline_keyboard": botoes}
    corpo = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=corpo, method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception as e:
        log(f"aviso no Telegram falhou: {e}")
        return False


def _publicar_opcoes():
    """Publica o opcoes.json (a vitrine vigente) no
    repo: commit SÓ dele, com pull --rebase antes de
    cada tentativa — é esse arquivo que o bot lê pela
    API quando um botão da vitrine é tocado."""
    _git("add", OPCOES_PATH.name)
    if _git("diff", "--cached", "--quiet").returncode == 0:
        return
    _git("commit", "-q", "-m", "vitrine: opções atualizadas")
    for _ in range(3):
        _git("pull", "--rebase")
        if _git("push").returncode == 0:
            return
        time.sleep(3)


def oferecer_vitrine(fila):
    """A VITRINE DA VIGIA (pedido dele, 2026-12-11):
    as novidades da fila viram uma lista numerada no
    Telegram, com um botão por pauta — o dono toca no
    número e SÓ aquele post é produzido (a escolha
    volta pelo bot, que despacha esta vigia com a URL
    do post, no caminho manual de sempre). Antes de
    mandar, grava e publica o opcoes.json (batch +
    opções). Devolve quantos itens foram oferecidos;
    0 = a vitrine não saiu e a fila fica intacta pra
    próxima checagem."""
    itens = list(fila[:8])
    if not itens:
        return 0
    batch = str(int(time.time()))
    opcoes = []
    linhas = ["🗞️ VITRINE DE PAUTAS — novidades das "
              "páginas vigiadas 👇",
              "Toca no número que eu produzo SÓ aquela, "
              "na hora, no formato POST NOW:\n"]
    botoes = []
    for i, e in enumerate(itens, 1):
        titulo = " ".join((e.get("texto") or "").split())
        fonte = NOMES.get(e["conta"], e["conta"])
        opcoes.append({"n": i, "titulo": titulo[:200],
                       "fonte": fonte, "link": e["url"],
                       "resumo": titulo[:200],
                       "escolhida": False})
        linhas.append(f"{i}. {titulo[:90]} ({fonte})")
        botoes.append([{"text": f"{i} • {titulo[:38]}",
                        "callback_data": f"opc:{batch}:{i}"}])
    dados = {"batch": batch, "origem": "vigia",
             "gerado_em":
                 datetime.now(timezone.utc).isoformat(),
             "opcoes": opcoes}
    salvar_json(OPCOES_PATH, dados)
    _publicar_opcoes()
    if not avisar_telegram("\n".join(linhas), botoes=botoes):
        log("vitrine da vigia: a mensagem não saiu — a "
            "fila fica pra próxima checagem")
        return 0
    log(f"vitrine da vigia: {len(itens)} pauta(s) "
        "oferecida(s) pro dono escolher")
    return len(itens)


# ---------------------------------------------------------------- a fila
def enfileirar(fila, conta, post):
    """Entra na fila (sem repetir id, com teto). True se entrou."""
    if any(str(e["id"]) == post["id"] for e in fila):
        return False
    if len(fila) >= LIMITE_FILA:
        log(f"fila cheia ({LIMITE_FILA}) — post {post['id']} "
            f"de {NOMES[conta]} ficou pra próxima")
        return False
    fila.append({"id": post["id"], "conta": conta,
                 "texto": post["texto"][:200],
                 "fotos": post["fotos"], "video": post["video"],
                 "url": (f"https://x.com/{conta}/status/"
                         f"{post['id']}"),
                 "detectado_em":
                     datetime.now(timezone.utc).isoformat(),
                 "tentativas": 0})
    return True


def produzir_item(entrada):
    """Produz UM item chamando o produzir.py com a env
    BBB24H_URL (a forma final da BBB24H mora lá). Devolve o
    código de saída do produtor (0 = entregue, 2 = já tinha
    sido entregue, outros = falha). A LEGENDA_CENTRAL, quando
    o dono pede um modo, chega pela env do workflow e é
    herdada daqui."""
    url = (entrada.get("url")
           or f"https://x.com/{entrada['conta']}/status/"
              f"{entrada['id']}")
    env = dict(os.environ)
    env["BBB24H_URL"] = url
    log(f"produzindo o post {entrada['id']} de "
        f"{NOMES.get(entrada['conta'], entrada['conta'])} "
        "pela BBB24H…")
    try:
        r = subprocess.run([sys.executable, "produzir.py"],
                           cwd=RAIZ, env=env, capture_output=True,
                           text=True, timeout=1200)
    except Exception as e:
        log(f"a produção nem rodou: {e}")
        return 1
    for linha in ((r.stdout or "") + (r.stderr or "")
                  ).strip().splitlines()[-12:]:
        log("  " + linha)
    log(f"produção do post {entrada['id']} terminou com o "
        f"código {r.returncode}")
    return r.returncode


def _motivo_falha(codigo):
    """O motivo curto e genérico de uma produção que falhou,
    pelo código de saída do produzir.py — é o que vai nos
    avisos da BBB24H pro dono (sem jargão, sem detalhe
    interno)."""
    return {
        6: "não rendeu post válido (foto/vídeo ou a trava "
           "de qualidade barrou)",
        5: "o Telegram falhou na entrega",
        4: "falha na produção do vídeo",
    }.get(codigo, "falha na produção")


def processar_fila(fila, produzir_fn, limite=MAX_POR_CHECAGEM,
                   apos_entrega=None):
    """Produz a fila, do mais antigo pro mais novo — no
    modo imediato, drena a fila inteira na checagem (o
    `limite` é só a válvula de segurança física). O item SÓ sai depois da entrega
    confirmada (código 0 — ou 2, já entregue antes); falhou,
    conta a tentativa e 3 tentativas descartam a entrada —
    e o descarte avisa UMA vez no Telegram, com o motivo
    curto da última falha (pedido dele, 2026-12-10 19:31:
    falha nunca pode ser silêncio).
    `produzir_fn` é injetável (os testes usam um dublê).
    `apos_entrega`, quando vem, é chamado IMEDIATAMENTE
    depois que um item SAI da fila (entregue ou descartado),
    já com a fila atualizada: é o gancho pra salvar e
    publicar a memória na hora — se o job morrer no
    timeout do GitHub no meio do ciclo, o registro do que
    já saiu NÃO se perde mais (auditoria do Gemini)."""
    stats = {"tentados": 0, "entregues": 0, "descartados": 0}
    entradas = list(fila)
    restantes = []
    for i, entrada in enumerate(entradas):
        if stats["tentados"] >= limite:
            restantes.append(entrada)
            continue
        stats["tentados"] += 1
        codigo = produzir_fn(entrada)
        if codigo in (0, 2):
            stats["entregues"] += 1
            log(f"fila: post {entrada['id']} entregue — fora "
                "da fila")
            if apos_entrega is not None:
                fila[:] = restantes + entradas[i + 1:]
                apos_entrega()
        else:
            entrada["tentativas"] = (int(entrada.get(
                "tentativas") or 0) + 1)
            if entrada["tentativas"] >= FILA_MAX_TENTATIVAS:
                stats["descartados"] += 1
                log(f"fila: post {entrada['id']} falhou "
                    f"{FILA_MAX_TENTATIVAS} vezes — descartado")
                avisar_telegram(
                    "⚠️ BBB24H: um post da "
                    f"{NOMES.get(entrada['conta'], entrada['conta'])} "
                    f"não passou depois de "
                    f"{FILA_MAX_TENTATIVAS} tentativas e foi "
                    f"descartado — {_motivo_falha(codigo)}")
                if apos_entrega is not None:
                    fila[:] = restantes + entradas[i + 1:]
                    apos_entrega()
            else:
                restantes.append(entrada)
                log(f"fila: post {entrada['id']} falhou "
                    f"(tentativa {entrada['tentativas']}/"
                    f"{FILA_MAX_TENTATIVAS}) — fica na fila")
    fila[:] = restantes
    return stats


# ------------------------------------------------------------- ÚLTIMOS 5
_STOP = {"para", "com", "dos", "das", "que", "uma", "por",
         "seu", "sua", "nos", "nas", "aos", "pelo", "pela",
         "sobre", "apos", "entre", "quando", "onde", "como",
         "mais", "foi", "sao", "esta", "isso", "ele", "ela"}


def _palavras(texto):
    return {p for p in re.findall(r"[a-z0-9]{3,}", _norm(texto))
            if p not in _STOP}


def _similaridade(a, b):
    """O quanto dois textos contam o MESMO FATO (Jaccard das
    palavras). Abaixo de 4 palavras significativas num dos
    dois, não dá pra dizer que é óbvio — devolve 0."""
    wa, wb = _palavras(a), _palavras(b)
    if len(wa) < 4 or len(wb) < 4:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def coletar_ultimos5(ler_fn, fila, postados, diag=None):
    """O modo ÚLTIMOS 5: os 5 posts de BBB mais recentes das
    páginas que ainda NÃO foram entregues — fora os já
    entregues (posted.json), os já enfileirados, respostas,
    RTs e posts sem mídia; o mesmo fato em duas páginas entra
    UMA vez (pela de maior prioridade em CONTAS). Devolve os
    posts do MAIS ANTIGO pro MAIS NOVO (a ordem de produção).
    `ler_fn(conta)` é injetável pros testes. `diag`, quando
    vem, é um dict que a função preenche com os contadores
    da coleta (páginas lidas, já entregues, fora do tema,
    candidatos) — é dele que sai o MOTIVO da mensagem final
    do modo (ver executar_ultimos5)."""
    if diag is not None:
        for chave in ("lidas", "ja_entregues",
                      "ja_entregues_bbb", "fora_tema",
                      "candidatos"):
            diag.setdefault(chave, 0)
    na_fila = {str(e["id"]) for e in fila}
    candidatos = []
    for conta in CONTAS:
        posts = ler_fn(conta)
        if not posts:
            continue
        if diag is not None:
            diag["lidas"] += 1
        for p in posts:
            if p["id"] in postados or p["id"] in na_fila:
                if diag is not None:
                    diag["ja_entregues"] += 1
                    if eh_bbb(p.get("texto")):
                        diag["ja_entregues_bbb"] += 1
                continue
            if p.get("reply") or p.get("rt"):
                continue
            if not p.get("fotos") and not p.get("video"):
                continue
            if not eh_bbb(p.get("texto")):
                if diag is not None:
                    diag["fora_tema"] += 1
                continue
            candidatos.append((conta, p))
    prioridade = {c: i for i, c in enumerate(CONTAS)}
    candidatos.sort(key=lambda t: prioridade[t[0]])
    unicos = []
    for conta, p in candidatos:
        if any(_similaridade(p["texto"], q["texto"]) >= 0.6
               for _, q in unicos):
            log(f"ÚLTIMOS 5: o post {p['id']} de "
                f"{NOMES[conta]} conta o mesmo fato de um já "
                "escolhido — fica de fora")
            continue
        unicos.append((conta, p))
    if diag is not None:
        diag["candidatos"] = len(unicos)
    unicos.sort(key=lambda t: -int(t[1]["id"]))
    escolhidos = unicos[:5]
    escolhidos.reverse()
    return [dict(p, conta=conta) for conta, p in escolhidos]


def _complemento_ultimos5(escolhidos, diag, falhas):
    """Por que saíram MENOS de 5 no ÚLTIMOS 5 — a frase curta
    que completa a mensagem de sucesso parcial."""
    if falhas:
        return ("os outros escolhidos não passaram na "
                "produção agora")
    if diag.get("ja_entregues_bbb"):
        return "os outros recentes já tinham sido entregues"
    return (f"só achei {len(escolhidos)} com tema BBB/Fazenda "
            "desta vez")


def _mensagem_final_ultimos5(entregues, escolhidos, diag,
                             falhas):
    """A mensagem de FECHAMENTO do ÚLTIMOS 5 — sai SEMPRE,
    entregue ou não (pedido dele, 2026-12-10 19:31). Com
    entrega: quantos foram e, se menos de 5, o porquê. Sem
    nenhuma: o motivo, distinguindo leitura falhou / nada
    de BBB / tudo já entregue / nada passou na produção."""
    if entregues >= 1:
        msg = (f"✅ BBB24H: entreguei {entregues} post(s) "
               "dos mais recentes.")
        if entregues < 5:
            msg += " " + _complemento_ultimos5(
                escolhidos, diag, falhas)
        return msg
    if escolhidos:
        motivo = ("os posts existiam, mas nenhum passou na "
                  f"produção — {_motivo_falha(falhas[0])}")
    elif not diag.get("lidas"):
        motivo = ("não consegui ler as páginas agora — o "
                  "olho não respondeu em nenhuma rota")
    elif diag.get("ja_entregues_bbb"):
        motivo = ("os posts recentes de BBB/Fazenda já foram todos "
                  "entregues")
    elif diag.get("fora_tema"):
        motivo = ("li as páginas, mas nenhum post recente "
                  "é de tema BBB/Fazenda")
    elif diag.get("ja_entregues"):
        motivo = "os posts recentes já foram todos entregues"
    else:
        motivo = ("li as páginas, mas não achei post "
                  "recente aproveitável (só respostas, RTs "
                  "ou posts sem mídia)")
    return ("⚠️ BBB24H: não consegui trazer os posts "
            f"agora — {motivo}")


def executar_ultimos5(estado, fila):
    """O modo ÚLTIMOS 5 inteiro (o dispatch do bot cai
    aqui): coleta, produz os escolhidos do mais antigo pro
    mais novo, grava o estado e fecha com a mensagem final
    no Telegram — SEMPRE, tenha entregue ou não."""
    # ESTADO FRESCO antes de coletar: este dispatch pode
    # ter esperado enquanto o loop da vigia entregava
    # posts — sem reler, o ÚLTIMOS 5 reentregaria o que
    # ele já entregou. Puxa o repo e recarrega os três
    # arquivos (o posted.json é relido do disco pelo
    # ids_postados logo abaixo).
    _git("pull", "--rebase")
    estado = carregar_estado()
    fila = carregar_fila()
    postados = ids_postados()
    diag = {}
    escolhidos = coletar_ultimos5(
        lambda c: ler_conta(c)[0], fila, postados, diag)
    if not escolhidos:
        log("ÚLTIMOS 5: nenhum post novo de BBB nas "
            "páginas agora")
    entregues = 0
    falhas = []
    for entrada in escolhidos:
        codigo = produzir_item(entrada)
        if codigo in (0, 2):
            entregues += 1
            _marcar_visto(estado, entrada["conta"],
                          entrada["id"])
        else:
            falhas.append(codigo)
            log(f"ÚLTIMOS 5: o post {entrada['id']} não "
                f"saiu (código {codigo}) — a checagem "
                "automática pode pegá-lo depois")
    salvar_json(VISTOS_PATH, estado)
    git_publicar(f"vigia: ÚLTIMOS 5 — {entregues} "
                 "entregue(s)")
    log(f"ÚLTIMOS 5: {entregues} de {len(escolhidos)} "
        "post(s) entregue(s)")
    avisar_telegram(_mensagem_final_ultimos5(
        entregues, escolhidos, diag, falhas))
    return 0


# --------------------------------------------------------------- checagem
def checar_conta(conta, est, fila, postados,
                 estado_geral=None):
    """Checa UMA página: lê, marca o visto e enfileira os
    novos de BBB. Devolve (leu, mudou)."""
    posts, rota = ler_conta(conta)
    if posts is None:
        # A cegueira DESTA conta conta separada: a Central e
        # a Choquei mudas por 5 checagens seguidas ganham UM
        # aviso próprio — mesmo com as outras páginas
        # respondendo (aí a cegueira geral nunca dispara e o
        # dono ficaria sem saber). O contador e a trava do
        # aviso moram no estado da conta (est["falhas"] e
        # est["cega_aviso"]) e zeram quando ela volta a ler.
        est["falhas"] = int(est.get("falhas") or 0) + 1
        log(f"{NOMES[conta]}: nenhuma rota respondeu nesta "
            f"checagem (falha {est['falhas']} seguida(s) "
            "desta página)")
        if conta in CONTAS_ALERTA_CEGA \
                and est["falhas"] >= FALHAS_CONTA_PRA_AVISO \
                and not est.get("cega_aviso"):
            # Só MARCA a intenção: quem decide o envio
            # é o checar_tudo, depois de saber se a
            # checagem foi cega total (aí quem fala é
            # o aviso geral) ou parcial (aí este aviso
            # faz sentido) — e sempre pela janela
            # global de 60 min.
            est["cega_aviso_pendente"] = True
        return False, True
    # Leu: a conta se recuperou — zera o contador dela e
    # rearma o aviso (um episódio novo avisa de novo). O
    # reset é mudança de estado e entra no `mudou`.
    recuperou = bool(est.get("falhas") or est.get("cega_aviso")
                     or est.get("cega_aviso_pendente"))
    if recuperou:
        est["falhas"] = 0
        est["cega_aviso"] = False
        est["cega_aviso_pendente"] = False
    vistos = {str(v) for v in est.get("vistos", [])}
    marca = int(est.get("marca") or 0)
    if not est.get("inicializado"):
        # ESTREIA da página: tudo que já existe vira base e
        # NADA é enfileirado — sem despejar o histórico.
        for p in posts:
            vistos.add(p["id"])
            marca = max(marca, int(p["id"]))
        est["vistos"] = sorted(vistos, key=int)[-MAX_VISTOS:]
        est["marca"] = str(marca)
        est["inicializado"] = True
        log(f"{NOMES[conta]}: ESTREIA (via {rota}) — "
            f"{len(posts)} post(s) viram a base, nenhum "
            "enfileirado")
        return True, True
    novos = [p for p in posts if p["id"] not in vistos]
    for p in posts:
        vistos.add(p["id"])
    maior = max([int(p["id"]) for p in posts] + [marca])
    mudou = maior != marca or recuperou
    est["marca"] = str(maior)
    est["vistos"] = sorted(vistos, key=int)[-MAX_VISTOS:]
    entrou = 0
    for p in sorted(novos, key=lambda x: int(x["id"])):
        # Só entra: original da página, com mídia, DEPOIS da
        # marca d'água e com tema de BBB.
        if p["reply"] or p["rt"] or not (p["fotos"]
                                         or p["video"]):
            continue
        if int(p["id"]) <= marca:
            continue
        # SEM filtro de tema na checagem automática
        # (decisão dele, 2026-12-11): qualquer pauta
        # das páginas monitoradas entra — o filtro de
        # BBB e A Fazenda ficou só no ÚLTIMOS 5.
        if p["id"] in postados:
            continue
        if entrou >= POR_CONTA_POR_CHECAGEM:
            log(f"{NOMES[conta]}: teto de "
                f"{POR_CONTA_POR_CHECAGEM} novos por checagem "
                "— o resto entra na próxima")
            break
        if enfileirar(fila, conta, p):
            entrou += 1
            mudou = True
            log(f"{NOMES[conta]}: NOVO NA FILA {p['id']} — "
                + p["texto"][:70].replace("\n", " "))
    return True, mudou


def checar_tudo(estado, fila):
    """Um ciclo de checagem: as 5 páginas + a cegueira.
    Devolve True se o estado ou a fila mudaram."""
    postados = ids_postados()
    lidas = 0
    mudou = False
    for i, conta in enumerate(CONTAS):
        if i:
            # Anti-rajada: uma página por vez, com respiro
            # sorteado entre elas (ver espera_entre_contas).
            espera_entre_contas()
        leu, m = checar_conta(conta, estado["contas"][conta],
                              fila, postados, estado)
        lidas += 1 if leu else 0
        mudou = mudou or m
    # Avisos POR CONTA pendentes (a decisão prometida
    # no checar_conta): com leitura parcial, o primeiro
    # pendente sai e registra a janela global; na
    # cegueira TOTAL os pendentes caem, porque quem
    # fala é o aviso geral — o texto por conta diria
    # que as outras páginas seguem lendo, o que seria
    # mentira nesse caso.
    if lidas > 0:
        for conta in CONTAS_ALERTA_CEGA:
            est_c = estado["contas"][conta]
            if not est_c.get("cega_aviso_pendente"):
                continue
            est_c["cega_aviso_pendente"] = False
            mudou = True
            if est_c.get("cega_aviso") \
                    or not _pode_avisar_cega(estado):
                continue
            if avisar_telegram(
                    "👁️⚠️ A vigia está sem leitura da "
                    f"{NOMES[conta]} há "
                    f"{FALHAS_CONTA_PRA_AVISO} checagens "
                    "seguidas — as outras páginas seguem "
                    "sendo vigiadas, mas essa está muda. "
                    "Continuo tentando."):
                est_c["cega_aviso"] = True
                _registrar_aviso_cega(estado)
    else:
        for conta in CONTAS_ALERTA_CEGA:
            estado["contas"][conta][
                "cega_aviso_pendente"] = False
    if lidas == 0:
        estado["falhas"] = int(estado.get("falhas") or 0) + 1
        log(f"checagem CEGA ({estado['falhas']} seguida(s)): "
            "nenhuma página respondeu em nenhuma rota")
        agora = time.time()
        if estado["falhas"] >= FALHAS_PRA_CEGUEIRA \
                and not estado.get("cega"):
            # O episódio abre SEMPRE no estado; o
            # aviso de queda só sai com a janela
            # global aberta (senão o lembrete cobre).
            estado["cega"] = True
            estado["cega_desde"] = agora
            if _pode_avisar_cega(estado, agora) \
                    and avisar_telegram(
                    "👁️⚠️ BBB24H: a vigia perdeu a leitura das "
                    "páginas (Central Reality, Choquei, BBB, "
                    "Reality Social e Hugo Gloss) — checagens "
                    "seguidas sem resposta de nenhuma rota, "
                    "nem da Cloudflare. Continuo tentando, "
                    "espaçando as tentativas (até 30 min) pra "
                    "não prolongar o bloqueio, e te aviso "
                    "quando voltar. Enquanto isso, o caminho "
                    "manual segue valendo: é só colar o link "
                    "do post aqui no bot."):
                _registrar_aviso_cega(estado, agora)
        elif estado.get("cega") \
                and _pode_avisar_cega(estado, agora):
            # Lembrete do episódio em curso: no máximo 1
            # por hora, pela janela global.
            if avisar_telegram(
                    "👁️⚠️ BBB24H: a vigia SEGUE sem leitura "
                    "das páginas — já são "
                    f"{estado['falhas']} checagens seguidas "
                    "sem resposta. As tentativas estão "
                    "espaçadas (até 30 min) e eu te aviso "
                    "assim que a leitura voltar."):
                _registrar_aviso_cega(estado, agora)
        return True
    if estado.get("cega"):
        avisar_telegram(
            "👁️✅ BBB24H: a leitura das páginas voltou — a "
            "vigia está de olho de novo.")
        estado["cega"] = False
        estado["cega_desde"] = None
        mudou = True
    if estado.get("falhas"):
        estado["falhas"] = 0
        mudou = True
    fila.sort(key=lambda e: int(e["id"]))  # antigo primeiro
    return mudou


def _extrair_de_url(url):
    m = re.search(r"/([^/]+)/status/(\d+)", url or "")
    if not m:
        return None, None
    return m.group(1).lower(), m.group(2)


def _marcar_visto(estado, conta, pid):
    est = estado["contas"].get(conta)
    if est is None:
        return
    vistos = {str(v) for v in est.get("vistos", [])}
    vistos.add(str(pid))
    est["vistos"] = sorted(vistos, key=int)[-MAX_VISTOS:]


# ----------------------------------------------------------------- main

def main():
    _git("config", "user.name", "oxente-vigia")
    _git("config", "user.email", "vigia@oxente.visse")
    estado = carregar_estado()
    fila = carregar_fila()
    url_direta = os.environ.get("VIGIA_URL", "").strip()
    modo = os.environ.get("VIGIA_MODO", "").strip().lower()

    if url_direta:
        # O link que o dono mandou pro bot: produz AQUELE post
        # na hora, na forma da BBB24H (o filtro de tema é da
        # checagem automática — aqui quem escolheu foi ele).
        conta, pid = _extrair_de_url(url_direta)
        if not pid:
            log("VIGIA_URL não é um link de post do X: "
                + url_direta)
            return 1
        codigo = produzir_item({"id": pid,
                                "conta": conta or "",
                                "url": url_direta})
        if conta in estado["contas"]:
            _marcar_visto(estado, conta, pid)
            salvar_json(VISTOS_PATH, estado)
        git_publicar(f"vigia: post direto {pid} de {conta} "
                     f"(código {codigo})")
        return 0 if codigo in (0, 2) else 1

    if modo == "ultimos5":
        return executar_ultimos5(estado, fila)

    uma_vez = os.environ.get("VIGIA_UMA_VEZ") == "1"
    fim = time.time() + DURACAO_S
    log("vigia BBB24H no ar: checando as 5 páginas a cada "
        f"{INTERVALO_S // 60} min"
        + (" (uma checagem só)" if uma_vez
           else f" por ~{DURACAO_S // 60} min"))
    while True:
        try:
            mudou = checar_tudo(estado, fila)
        except Exception as e:
            # Um ciclo quebrado não derruba a vigia: conta
            # como checagem falha e o estado em disco não muda.
            log(f"checagem quebrou: {type(e).__name__} — "
                "estado preservado, segue o loop")
            mudou = False
            estado["falhas"] = int(estado.get("falhas")
                                   or 0) + 1
        stats = {"tentados": 0, "entregues": 0, "descartados": 0}
        if fila:
            # PRODUÇÃO DIRETA (ajuste dele, 2026-12-11,
            # o mesmo dia): a checagem automática voltou
            # a produzir e entregar a fila inteira na
            # hora, sem vitrine nem escolha. (A função
            # oferecer_vitrine fica no código, desligada,
            # pra se um dia ele quiser reativar.)
            def _publicar_agora():
                # A memória de CADA item que sai da fila é
                # salva e publicada NA HORA (ver o gancho
                # apos_entrega do processar_fila): perder o
                # job no timeout não perde mais o registro.
                salvar_json(VISTOS_PATH, estado)
                salvar_json(FILA_PATH, {"fila": fila})
                git_publicar("vigia: item da fila entregue")
            stats = processar_fila(fila, produzir_item,
                                   apos_entrega=_publicar_agora)
            if stats["tentados"]:
                mudou = True
        if mudou:
            salvar_json(VISTOS_PATH, estado)
            salvar_json(FILA_PATH, {"fila": fila})
            git_publicar("vigia: checagem BBB24H")
        if stats["entregues"]:
            log(f"ciclo: {stats['entregues']} post(s) da fila "
                "entregue(s)")
        if uma_vez:
            break
        espera = espera_ate_proxima(estado)
        if time.time() + espera >= fim:
            break
        if espera != INTERVALO_S:
            log(f"cega: próxima checagem em ~{espera // 60} "
                "min (espaçando enquanto o olho não "
                "responde)")
        time.sleep(espera)
    log("vigia encerrando esta execução")
    return 0


if __name__ == "__main__":
    sys.exit(main())
