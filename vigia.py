#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VIGIA DA CENTRAL REALITY — vigia.py
====================================
Vigia a página @centralreality no X e enfileira os posts NOVOS
dela pra fábrica produzir com prioridade (pedido do Rangel em
2026-12-10: "post automático de TUDO da Central, checagem a
cada 3 minutos").

Como funciona:
  1. Cada execução fica viva ~55 min (o relógio do GitHub só
     dispara a cada 5 min — o truque é o mesmo da fábrica) e
     checa a linha do tempo da @centralreality a cada 3 min.
  2. Leitura por rotas públicas, em ordem (a primeira que
     responder com dados parseáveis vence, e o log diz qual):
       a. syndication do X (srv/timeline-profile): a página traz
          um JSON estruturado (__NEXT_DATA__) com os posts;
       b. syndication do X (cdn.syndication.twimg.com): o JSON
          traz o HTML do widget, com os posts dentro;
       c. RSS público do perfil (RSSHub e Nitter públicos).
     Os espelhos da fase 1 (vxtwitter/fxtwitter) resolvem UM
     post pelo link, mas não têm linha do tempo — por isso não
     entram aqui; quem resolve o post na produção é o produtor.
  3. Estado no repo: central_vistos.json (ids já vistos, a
     marca d'água do maior id e o estado da cegueira) e
     fila_central.json (a fila). Na ESTREIA, tudo que já existe
     é marcado como visto e NADA é enfileirado — sem despejar
     o histórico inteiro na fábrica.
  4. Post novo que entra na fila: ORIGINAL da página (sem
     resposta, sem RT de terceiros), COM mídia (foto ou vídeo)
     e com id MAIOR que a marca d'água (post antigo que
     reaparece na página nunca entra). Ordem: mais antigo
     primeiro. Quem produz é a fábrica, no loop normal dela,
     pelo caminho do link (modo fonte em processo) — a vigia
     NÃO despacha execução nenhuma e NÃO escreve no posted.json.
  5. CEGUEIRA: se TODAS as rotas falharem por 5 checagens
     seguidas, a vigia manda UM aviso no Telegram do dono (e
     outro curto quando a leitura volta). Um aviso por episódio,
     sem spam.

A vigia NÃO posta nada no Instagram, NÃO produz vídeo e NÃO
mexe no posted.json. Só lê a Central e mantém a fila.

Uso:
  python3 vigia.py             # loop de ~55 min, checando de 3 em 3
  VIGIA_UMA_VEZ=1 python3 vigia.py   # uma checagem só (teste/estreia)
  VIGIA_DURACAO_S=<segundos>   # muda a duração do loop
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VISTOS_PATH = RAIZ / "central_vistos.json"
FILA_PATH = RAIZ / "fila_central.json"
CONTA = "centralreality"
INTERVALO_S = 180  # a palavra do Rangel: checagem a cada 3 minutos
DURACAO_S = int(os.environ.get("VIGIA_DURACAO_S", "3300"))
FALHAS_PRA_CEGUEIRA = 5
MAX_VISTOS = 500
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                    "OxenteVisseVigia/1.0"}


def log(msg):
    print(f"[vigia] {msg}", flush=True)


def baixar(url, timeout=30):
    """Baixa uma URL e devolve bytes. None se falhar."""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if r.status != 200:
                return None
            return r.read()
    except Exception as e:
        log(f"falhou {url[:70]}: {type(e).__name__}")
        return None


# ------------------------------------------------- rotas de leitura
# Cada rota devolve uma lista de posts normalizados
# {id, texto, reply, rt, tem_midia} — ou None se a rota não
# respondeu com nada parseável (aí tenta a próxima).

def _norm(id_, texto, reply, rt, tem_midia):
    return {"id": str(id_), "texto": texto or "",
            "reply": bool(reply), "rt": bool(rt),
            "tem_midia": bool(tem_midia)}


def _posts_da_srv():
    """Syndication do X (página do perfil): o HTML traz o JSON
    __NEXT_DATA__ com a linha do tempo estruturada."""
    raw = baixar(
        f"https://syndication.twitter.com/srv/timeline-profile/"
        f"screen-name/{CONTA}", timeout=35)
    if not raw:
        return None
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">'
        r"(.*?)</script>", raw.decode("utf-8", "ignore"), re.S)
    if not m:
        return None
    try:
        dados = json.loads(m.group(1))
        entries = (dados["props"]["pageProps"]["timeline"]
                   ["entries"])
    except Exception:
        return None
    posts = []
    for e in entries:
        t = (e.get("content") or {}).get("tweet") or {}
        user = (t.get("user") or {}).get("screen_name") or ""
        if user.lower() != CONTA or not t.get("id_str"):
            continue
        ent = t.get("extended_entities") or t.get("entities") or {}
        posts.append(_norm(
            t["id_str"], t.get("full_text"),
            bool(t.get("in_reply_to_status_id")),
            bool(t.get("retweeted_status")),
            bool(ent.get("media"))))
    return posts or None


def _posts_do_cdn():
    """Syndication do X (CDN do widget): o JSON traz o HTML dos
    posts; cada bloco começa em data-tweet-id. Sem os campos
    estruturados da rota srv: resposta/RT não são detectáveis
    aqui (o widget é chamado com showReplies=false) — é a rota
    reserva, a estruturada é a principal."""
    raw = baixar(
        "https://cdn.syndication.twimg.com/timeline/profile"
        f"?screen_name={CONTA}&lang=pt&showReplies=false",
        timeout=35)
    if not raw:
        return None
    try:
        corpo = json.loads(raw).get("body") or ""
    except Exception:
        return None
    posts = []
    for bloco in re.split(r'data-tweet-id="', corpo)[1:]:
        m = re.match(r"(\d+)", bloco)
        if not m:
            continue
        texto = ""
        mp = re.search(r"<p[^>]*>(.*?)</p>", bloco, re.S)
        if mp:
            texto = re.sub(r"<[^>]+>", " ", mp.group(1))
            texto = re.sub(r"\s+", " ", texto).strip()
        posts.append(_norm(
            m.group(1), texto, False, False,
            "pbs.twimg.com/media" in bloco
            or "video.twimg.com" in bloco))
    return posts or None


def _posts_do_rss():
    """RSS público do perfil (RSSHub/Nitter): item a item, o id
    sai do link /status/<id>, a mídia aparece como imagem no
    corpo, e RT/resposta vêm marcados no título."""
    for url in (
            f"https://rsshub.app/twitter/user/{CONTA}",
            f"https://rsshub.rssforever.com/twitter/user/{CONTA}",
            f"https://nitter.privacydev.net/{CONTA}/rss"):
        raw = baixar(url, timeout=35)
        if not raw:
            continue
        try:
            raiz = ET.fromstring(raw)
        except Exception:
            continue
        posts = []
        for item in raiz.iter("item"):
            link = (item.findtext("link") or "").strip()
            m = re.search(r"/status/(\d+)", link)
            if not m:
                continue
            titulo = (item.findtext("title") or "").strip()
            corpo = item.findtext("description") or ""
            posts.append(_norm(
                m.group(1), titulo,
                titulo.startswith(("R to ", "R to @")),
                titulo.startswith("RT "),
                "pbs.twimg.com/media" in corpo
                or "video.twimg.com" in corpo
                or "<img" in corpo))
        if posts:
            return posts
    return None


ROTAS = (("syndication srv", _posts_da_srv),
         ("syndication cdn", _posts_do_cdn),
         ("rss público", _posts_do_rss))


def ler_timeline():
    """A primeira rota que responder vence. (posts, nome) ou
    (None, None) se TODAS falharem — é a checagem cega."""
    for nome, fn in ROTAS:
        try:
            posts = fn()
        except Exception as e:
            log(f"rota {nome} quebrou: {type(e).__name__}")
            posts = None
        if posts:
            log(f"leitura OK pela rota {nome}: "
                f"{len(posts)} post(s) na página")
            return posts, nome
        log(f"rota {nome} não respondeu")
    return None, None


# ------------------------------------------------------- estado/fila

def carregar_json(caminho, padrao):
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else padrao
    except Exception:
        return padrao


def salvar_json(caminho, dados):
    tmp = caminho.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    tmp.replace(caminho)


def _git(*args):
    return subprocess.run(["git", "-C", str(RAIZ), *args],
                          capture_output=True, text=True)


def git_publicar(mensagem):
    """Grava estado/fila no repo (commit + pull --rebase + push,
    com uma segunda tentativa — a fábrica publica no mesmo repo)."""
    _git("add", VISTOS_PATH.name, FILA_PATH.name)
    if _git("diff", "--cached", "--quiet").returncode == 0:
        return
    _git("commit", "-q", "-m", mensagem)
    _git("pull", "--rebase")
    r = _git("push")
    if r.returncode != 0:
        _git("pull", "--rebase")
        r = _git("push")
    log("estado publicado no repo" if r.returncode == 0
        else "push do estado falhou — tenta de novo na próxima")


def avisar_telegram(texto):
    """Aviso direto pro dono (cegueira/volta da leitura), com as
    credenciais dos Secrets — script simples, só stdlib."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        log("sem TELEGRAM_BOT_TOKEN/CHAT_ID — aviso não enviado")
        return False
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat, "text": texto}).encode(),
        method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:
        log(f"aviso no Telegram falhou: {type(e).__name__}")
        return False


# ------------------------------------------------------------ checagem

def checar(estado, fila):
    """Uma checagem da página. Devolve True quando o estado ou a
    fila mudaram e precisam ser publicados. Falha de leitura em
    TODAS as rotas conta pra cegueira (5 seguidas = 1 aviso)."""
    posts, _rota = ler_timeline()
    if posts is None:
        estado["falhas"] = int(estado.get("falhas", 0)) + 1
        log(f"checagem CEGA ({estado['falhas']} seguida(s)): "
            "nenhuma rota respondeu")
        if estado["falhas"] >= FALHAS_PRA_CEGUEIRA \
                and not estado.get("cega"):
            if avisar_telegram(
                    "👁️⚠️ A vigia da Central Reality perdeu a "
                    "leitura da página — 5 checagens seguidas "
                    "sem resposta de nenhuma rota. Continuo "
                    "tentando a cada 3 minutos e te aviso quando "
                    "voltar. Enquanto isso, o caminho manual "
                    "segue valendo: é só colar o link do post "
                    "aqui no bot."):
                estado["cega"] = True
                return True
        return False

    mudou = False
    if estado.get("cega"):
        avisar_telegram(
            "👁️✅ A leitura da Central Reality voltou — a "
            "vigia está de olho de novo.")
        estado["cega"] = False
        mudou = True
    estado["falhas"] = 0

    vistos = {str(v) for v in estado.get("vistos", [])}
    marca = int(estado.get("marca", "0") or "0")

    if not estado.get("inicializado"):
        # ESTREIA: marca tudo que já existe como visto e NÃO
        # enfileira nada — sem despejar o histórico na fábrica.
        for p in posts:
            vistos.add(p["id"])
            marca = max(marca, int(p["id"]))
        estado["vistos"] = sorted(vistos, key=int)[-MAX_VISTOS:]
        estado["marca"] = str(marca)
        estado["inicializado"] = True
        log(f"ESTREIA: {len(posts)} post(s) atuais marcados "
            "como vistos, NENHUM enfileirado")
        return True

    novos = [p for p in posts if p["id"] not in vistos]
    for p in posts:
        vistos.add(p["id"])
    maior = max([int(p["id"]) for p in posts] + [marca])
    if maior != marca:
        estado["marca"] = str(maior)
        mudou = True
    estado["vistos"] = sorted(vistos, key=int)[-MAX_VISTOS:]

    ids_fila = {str(e.get("id")) for e in fila}
    enfileirados = 0
    for p in sorted(novos, key=lambda x: int(x["id"])):
        # Só entra: original da página, com mídia, e DEPOIS da
        # marca d'água (post antigo reaparecendo nunca entra).
        if p["reply"] or p["rt"] or not p["tem_midia"]:
            continue
        if int(p["id"]) <= marca and str(marca) != "0":
            continue
        if p["id"] in ids_fila:
            continue
        fila.append({
            "id": p["id"],
            "url": f"https://x.com/{CONTA}/status/{p['id']}",
            "texto": p["texto"][:200],
            "detectado_em": datetime.now(timezone.utc).isoformat(),
            "tentativas": 0})
        ids_fila.add(p["id"])
        enfileirados += 1
        log(f"NOVO NA FILA: post {p['id']} — "
            + p["texto"][:70].replace("\n", " "))
    fila.sort(key=lambda e: int(e["id"]))  # mais antigo primeiro
    if enfileirados:
        mudou = True
    log(f"checagem OK: {len(posts)} na página, {len(novos)} "
        f"não vistos, {enfileirados} enfileirado(s); "
        f"fila agora com {len(fila)}")
    return mudou


# ----------------------------------------------------------------- main

def main():
    _git("config", "user.name", "oxente-vigia")
    _git("config", "user.email", "vigia@oxente.visse")
    estado = carregar_json(VISTOS_PATH, {
        "vistos": [], "inicializado": False, "falhas": 0,
        "cega": False, "marca": "0"})
    fila = carregar_json(FILA_PATH, {"fila": []}).get("fila", [])
    uma_vez = os.environ.get("VIGIA_UMA_VEZ") == "1"
    fim = time.time() + DURACAO_S
    log(f"vigia no ar: checando a @{CONTA} a cada "
        f"{INTERVALO_S // 60} min"
        + (" (uma checagem só)" if uma_vez else
           f" por ~{DURACAO_S // 60} min"))
    while True:
        try:
            mudou = checar(estado, fila)
        except Exception as e:
            # Uma checagem quebrada não derruba a vigia: conta
            # como checagem falha e o estado em disco não muda.
            log(f"checagem quebrou: {type(e).__name__} — "
                "estado preservado, segue o loop")
            mudou = False
            estado["falhas"] = int(estado.get("falhas", 0)) + 1
        if mudou:
            salvar_json(VISTOS_PATH, estado)
            salvar_json(FILA_PATH, {"fila": fila})
            git_publicar("vigia: checagem da Central Reality")
        if uma_vez or time.time() + INTERVALO_S >= fim:
            break
        time.sleep(INTERVALO_S)
    log("vigia encerrando esta execução")
    return 0


if __name__ == "__main__":
    sys.exit(main())
