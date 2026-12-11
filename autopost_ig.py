#!/usr/bin/env python3
"""AUTOPOSTAGEM NO INSTAGRAM — módulo ISOLADO (Parte 2 do
pacote do Rangel, 2026-12-11).

O que ele faz: publica um MP4 + legenda como Reel numa
conta SECUNDÁRIA do Instagram, quando — e somente quando
— o dono ligar de propósito. Ele é chamado pelo
produzir.py (fluxo ACHADINHO) como SUBPROCESSO, depois
que a entrega no Telegram já aconteceu. Qualquer erro
aqui dentro é só logado por quem chamou: este módulo
NUNCA trava a fábrica nem a entrega no Telegram.

DESLIGADO POR PADRÃO: sem AUTO_POST_IG=true no ambiente,
ele roda em modo dry-run (só mostra o que faria) e sai
com código 0.

TRAVA DE SEGURANÇA: a conta principal @oxentevisse.br
está BLOQUEADA neste módulo — se a sessão configurada
for dela, ele se recusa a postar, sempre.

Variáveis de ambiente / Secrets pro dono preencher
quando quiser ligar (no repositório: Settings → Secrets
and variables → Actions):
  AUTO_POST_IG=true          liga o módulo (sem isso,
                             é sempre dry-run)
  IG2_USERNAME               usuário da conta secundária
  IG2_SESSION_JSON           sessão salva do instagrapi
                             (o JSON de settings da
                             sessão logada) — caminho
                             preferido, dispensa senha
  IG2_SESSION_FILE           (alternativa) caminho de um
                             arquivo com esse JSON
  IG2_PASSWORD               (alternativa, frágil) senha
                             da conta secundária — login
                             por senha pode pedir 2FA ou
                             cair em checkpoint; nesse
                             caso o erro é só logado
Dependência (só quando ligar): o pacote `instagrapi`
precisa ser instalado no passo de setup do workflow
(pip install instagrapi). Sem ele, o módulo avisa e sai
sem postar — a entrega no Telegram não é afetada.

Uso: python3 autopost_ig.py <video.mp4> <legenda.txt>
     python3 autopost_ig.py --dry-run <video> <legenda>
Códigos de saída: 0 ok/dry-run · 2 configuração faltando
ou dependência ausente · 3 conta proibida · 4 falha de
login/sessão/upload (sempre só logada por quem chama).
"""

import json
import os
import sys
from pathlib import Path

CONTA_PROIBIDA = "oxentevisse.br"


def _ligado():
    return os.environ.get("AUTO_POST_IG", "false").strip() \
        .lower() == "true"


def _conta_proibida(username):
    """A conta principal NUNCA recebe autopostagem por
    este módulo — nem por engano de configuração."""
    u = (username or "").strip().lower().lstrip("@")
    return u == CONTA_PROIBIDA


def _ler_legenda(alvo):
    p = Path(alvo)
    if p.exists():
        return p.read_text(encoding="utf-8")
    return alvo


def _sessao_json():
    """Devolve o dict de settings da sessão salva, do
    ambiente (IG2_SESSION_JSON) ou de um arquivo
    (IG2_SESSION_FILE). None se nada configurado."""
    bruto = os.environ.get("IG2_SESSION_JSON", "").strip()
    if bruto:
        try:
            return json.loads(bruto)
        except Exception as e:
            print(f"[autopost_ig] IG2_SESSION_JSON "
                  f"inválido: {e}")
            return None
    caminho = os.environ.get("IG2_SESSION_FILE",
                             "").strip()
    if caminho and Path(caminho).exists():
        try:
            return json.loads(
                Path(caminho).read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[autopost_ig] sessão do arquivo "
                  f"inválida: {e}")
    return None


def publicar(video, legenda, forcar_dry_run=False):
    """Publica o Reel na conta secundária, ou só simula.
    Devolve o código de saída (nunca levanta exceção)."""
    video = str(video)
    if forcar_dry_run or not _ligado():
        print("[autopost_ig] DRY-RUN (AUTO_POST_IG "
              "desligado): publicaria o Reel "
              f"{os.path.basename(video)} "
              f"({len(legenda)} caracteres de legenda) "
              "na conta secundária configurada. "
              "Nada foi postado.")
        return 0
    username = os.environ.get("IG2_USERNAME",
                              "").strip()
    if _conta_proibida(username):
        print("[autopost_ig] RECUSADO: IG2_USERNAME é a "
              "conta principal (@oxentevisse.br), que é "
              "proibida neste módulo.")
        return 3
    settings = _sessao_json()
    senha = os.environ.get("IG2_PASSWORD", "")
    if not username or (not settings and not senha):
        print("[autopost_ig] faltando configuração: "
              "preencha IG2_USERNAME e IG2_SESSION_JSON "
              "(ou IG2_PASSWORD) nos Secrets.")
        return 2
    try:
        from instagrapi import Client
    except Exception:
        print("[autopost_ig] o pacote instagrapi não "
              "está instalado neste ambiente — instale "
              "no passo de setup do workflow pra ligar "
              "a autopostagem.")
        return 2
    try:
        cl = Client()
        if settings:
            cl.set_settings(settings)
            info = cl.account_info()
            logado = info.username
        else:
            cl.login(username, senha)
            logado = username
        if _conta_proibida(logado):
            print("[autopost_ig] RECUSADO: a sessão é "
                  "da conta principal (@oxentevisse.br), "
                  "proibida neste módulo.")
            return 3
        print(f"[autopost_ig] sessão ok: @{logado} — "
              "enviando o Reel...")
        midia = cl.clip_upload(Path(video), legenda)
        print(f"[autopost_ig] Reel publicado: "
              f"@{logado} media_id={midia.pk} "
              f"code={midia.code}")
        return 0
    except Exception as e:
        # Sessão expirada, 2FA, checkpoint, rede — tudo
        # cai aqui e é SÓ LOGADO: quem chamou (a entrega
        # no Telegram) nunca é afetado.
        print(f"[autopost_ig] não postou ({type(e).__name__}: "
              f"{e}) — a entrega no Telegram segue normal.")
        return 4


def main(argv):
    args = [a for a in argv[1:] if a != "--dry-run"]
    dry = len(args) != len(argv[1:])
    if len(args) < 2:
        print("[autopost_ig] uso: autopost_ig.py "
              "[--dry-run] <video.mp4> <legenda.txt>")
        return 2
    legenda = _ler_legenda(args[1])
    return publicar(args[0], legenda, forcar_dry_run=dry)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
