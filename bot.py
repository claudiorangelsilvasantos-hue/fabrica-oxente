#!/usr/bin/env python3
"""
Oxente Fábrica — bot do Telegram (o "balcão" da fábrica).

O bot é SÓ o controle remoto: ele roda nesta máquina (a "cozinha"),
escuta as ordens do dono no Telegram e chama o produzir_server.py.
Quem produz é a máquina; o Telegram só leva e traz mensagens.

Regras de segurança (invioláveis):
- BOT_TOKEN, GEMINI_KEY e GITHUB_TOKEN moram APENAS no config.env
  desta pasta (arquivo com permissão 600). Nada de segredo neste
  código, nada de segredo em log: os tokens são removidos de qualquer
  texto de erro antes de imprimir.
- O bot obedece SOMENTE ao chat id gravado em dono.txt. No modo de
  instalação (dono.txt vazio/ausente), a primeira pessoa que mandar
  /start vira o dono — por isso o /start deve ser dado logo depois
  de ligar o serviço. Todo o resto é ignorado em silêncio.
- Se a GEMINI_KEY estiver vazia no config.env, o bot pede ao dono
  que envie a chave COMO MENSAGEM AO BOT: ele grava a chave no
  config.env e APAGA a mensagem na hora (deleteMessage). A chave
  nunca é ecoada de volta.
- O GITHUB_TOKEN (controle remoto da fábrica do GitHub) entra do
  mesmo jeito: mensagem do dono começando com "github_pat_" ou
  "ghp_" é a chave — o bot grava no config.env, APAGA a mensagem na
  hora e confirma. Essa checagem vem ANTES de qualquer roteamento:
  a chave nunca pode virar "tema" de produção nem cair em log.

Comandos do dono:
- OPEN                            → LIGA a fábrica do GitHub: habilita
                                  o workflow "Fabrica Oxente Visse" e
                                  já dispara uma execução (API REST
                                  do GitHub, via GITHUB_TOKEN)
- OFF                             → DESLIGA a fábrica do GitHub:
                                  cancela as execuções ativas/fila e
                                  desabilita o workflow
- STATUS                          → diz se a fábrica do GitHub está
                                  ligada ou desligada (e quantas
                                  execuções estão rodando/na fila)
- BUSCAR <tema>                 → dispara a busca na fábrica do
                                  GitHub (workflow_dispatch com
                                  modo=buscar): ela produz o post do
                                  tema e entrega aqui no Telegram
                                  (vídeo e legenda separados). Formas
                                  aceitas também: /buscar <tema>,
                                  /tema <tema> e "tema: <tema>" — a
                                  oficial é BUSCAR.
- BBB24H                          → a função da Central Reality
                                  busca os 5 posts mais recentes da
                                  página e produz os que ainda não
                                  foram entregues (workflow_dispatch
                                  da vigia com modo=ultimos5). NÃO
                                  precisa da fábrica ligada.
- link de um post do X          → é só colar o link do post (x.com
                                  ou twitter.com) que ele é
                                  produzido: o post sai com o texto
                                  e as fotos do post, e a fonte
                                  creditada é o nome da conta que
                                  postou. Link de uma das 5 páginas
                                  vigiadas da BBB24H (@centralreality,
                                  @choquei, @bbb, @RealitySocial e
                                  @HugoGloss) vai pra função BBB24H
                                  (workflow_dispatch da vigia com o
                                  link — produz sem a fábrica estar
                                  ligada); link de outra conta vai
                                  pra fábrica do GitHub (modo=fonte).
                                  O link é limpo
                                  dos parâmetros de tracking antes
                                  do disparo. No fim da mensagem dá
                                  pra forçar o jeito da legenda da
                                  BBB24H: copiar, video ou nova.
- ZERAR                           → apaga a memória da fábrica do
                                  GitHub (o posted.json — é ela que
                                  impede assunto repetido) e limpa
                                  a fila da BBB24H junto, em DOIS
                                  passos: o bot diz quantos eventos
                                  e quantos posts da fila seriam
                                  apagados e só executa com a
                                  confirmação "ZERAR SIM"; junto,
                                  desliga a fábrica (rotina do OFF).
                                  Grava via API Contents — precisa
                                  da permissão Contents: Read and
                                  write no GITHUB_TOKEN.
- "gera aí" (ou /gera)          → produz o Reel da matéria mais fresca
                                  AQUI nesta máquina (produzir_server)
- /gera <tema> ou texto solto   → produz sobre o tema (matéria real
                                  dos feeds que case com o tema)
- link de notícia               → produz a partir daquela matéria
- "carrossel"                   → produz o Carrossel (cartão + fotos)
                                  da matéria fresca com foto forte
- carrossel <tema> ou link após → carrossel sobre o tema/da matéria
  a palavra carrossel
- /status                       → resumo DESTA máquina: fila, últimos
                                  resultados, contagem de postados e
                                  descartes
- /ajuda                        → esta ajuda

Fluxo de cada produção: produz → envia (legenda como texto, depois o
vídeo — ou, no carrossel, as imagens 1 e 2) → APAGA os arquivos do
servidor (saida/ fica limpa).

Dependências: o transporte HTTP é o binário `curl` (subprocesso) —
nesta máquina o proxy de saída barra os sockets do Python para
api.telegram.org (403 background_preparation_unavailable), mas o
curl passa. O polling é o long polling comum da Bot API (getUpdates).
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.env"
DONO_PATH = BASE / "dono.txt"
OFFSET_PATH = BASE / "offset.txt"
POSTADOS_PATH = BASE / "postados.txt"
ESTADO_FONTES_PATH = BASE / "fontes_estado.json"
DESCARTES_PATH = BASE / "descartados.log"
SAIDA_DIR = BASE / "saida"
PRODUZIR = BASE / "produzir_server.py"
PRODUZIR_CARROSSEL = BASE / "produzir_carrossel.py"

API_BASE = "https://api.telegram.org/bot{token}/{metodo}"
TIMEOUT_PRODUCAO_S = 2400  # o produtor tem renders longos; teto de 40 min
LIMITE_MSG_TELEGRAM = 4000  # margem sob o limite de 4096 da API

# Tradução dos códigos de saída do produzir_server.py (os mesmos da
# era do celular) para mensagens curtas ao dono.
MENSAGENS_ERRO = {
    1: "❌ Erro inesperado na fábrica. Olha o ultimo_erro.txt no servidor.",
    2: "❌ Problema de configuração ou de rede com as fontes (RSS).",
    3: "❌ O Gemini não respondeu (ou a verificação ficou indisponível). "
       "Nada foi aprovado no escuro — tenta de novo daqui a pouco.",
    4: "❌ Não consegui imagens boas dessa matéria.",
    5: "❌ A narração (edge-tts) falhou.",
    6: "❌ A montagem do vídeo (ffmpeg) falhou.",
    7: "❌ Falta a imagem final (final.png) na pasta da fábrica.",
    10: "ℹ️ Nenhuma matéria nova aprovada agora (tudo já produzido, "
        "reprovado na verificação ou fora dos feeds).",
}


# ---------------------------------------------------------------------------
# Configuração e dono
# ---------------------------------------------------------------------------

def ler_config() -> dict:
    """Lê o config.env (BOT_TOKEN, GEMINI_KEY). Nunca imprime valores."""
    config: dict[str, str] = {}
    if not CONFIG_PATH.exists():
        return config
    for linha in CONFIG_PATH.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        nome, valor = linha.split("=", 1)
        config[nome.strip()] = valor.strip().strip('"').strip("'")
    return config


def salvar_valor_config(nome: str, valor: str) -> None:
    """Grava/atualiza a linha NOME=valor no config.env, preservando o
    resto do arquivo (inclusive os outros segredos) e a permissão 600."""
    linhas: list[str] = []
    achou = False
    if CONFIG_PATH.exists():
        linhas = CONFIG_PATH.read_text(encoding="utf-8").splitlines()
    novas: list[str] = []
    for linha in linhas:
        if linha.strip().startswith(f"{nome}="):
            novas.append(f"{nome}={valor}")
            achou = True
        else:
            novas.append(linha)
    if not achou:
        novas.append(f"{nome}={valor}")
    temporario = CONFIG_PATH.with_suffix(".tmp")
    temporario.write_text("\n".join(novas) + "\n", encoding="utf-8")
    os.chmod(temporario, 0o600)
    temporario.replace(CONFIG_PATH)


def salvar_gemini_key(chave: str) -> None:
    """Grava/atualiza a GEMINI_KEY no config.env (ver salvar_valor_config)."""
    salvar_valor_config("GEMINI_KEY", chave)


def salvar_github_token(token: str) -> None:
    """Grava/atualiza o GITHUB_TOKEN no config.env (ver salvar_valor_config)."""
    salvar_valor_config("GITHUB_TOKEN", token)


# ID do dono FIXO no código: é o fallback do dono.txt e a
# âncora de segurança da lista de acessos — o dono é SEMPRE
# autorizado e NUNCA pode ser removido, mesmo se o
# autorizados.json for apagado ou editado na mão.
DONO_FIXO = 5020739718


def ler_dono() -> int | None:
    try:
        texto = DONO_PATH.read_text(encoding="utf-8").strip()
        return int(texto) if texto else None
    except (OSError, ValueError):
        return None


def salvar_dono(chat_id: int) -> None:
    DONO_PATH.write_text(str(chat_id) + "\n", encoding="utf-8")
    os.chmod(DONO_PATH, 0o600)


# ---------------------------------------------------------------------------
# Cliente mínimo da Bot API (o token NUNCA aparece em log)
# ---------------------------------------------------------------------------

class BotTelegram:
    def __init__(self, token: str):
        self._token = token

    def _limpar(self, texto: str) -> str:
        """Remove o token de qualquer texto antes de logar/mostrar."""
        return texto.replace(self._token, "***") if self._token else texto

    def _curl(self, rotulo: str, url: str, tempo_max: int,
              dados_json: dict | None = None,
              campos: dict | None = None,
              arquivos: list | None = None):
        """Chama a Bot API via curl (subprocesso). Ver o docstring do
        módulo para o motivo. Retorna o JSON decodificado ou None.
        O token vai na URL, como antes — nunca em log."""
        argv = ["curl", "-sS", "--max-time", str(tempo_max), url]
        if dados_json is not None:
            argv += ["-X", "POST", "-H", "Content-Type: application/json",
                     "-d", json.dumps(dados_json, ensure_ascii=False)]
        if campos or arquivos:
            argv += ["-X", "POST"]
            for chave, valor in (campos or {}).items():
                argv += ["-F", f"{chave}={valor}"]
            for campo, caminho, tipo in (arquivos or []):
                argv += ["-F", f"{campo}=@{caminho};type={tipo}"]
        try:
            proc = subprocess.run(argv, capture_output=True,
                                  timeout=tempo_max + 30)
        except Exception as exc:
            print(f"[bot] erro chamando {rotulo}: "
                  f"{self._limpar(type(exc).__name__)}", flush=True)
            return None
        if proc.returncode != 0:
            detalhe = proc.stderr.decode("utf-8", "replace").strip()
            print(f"[bot] erro chamando {rotulo}: curl rc="
                  f"{proc.returncode} {self._limpar(detalhe[:200])}",
                  flush=True)
            return None
        try:
            return json.loads(proc.stdout.decode("utf-8"))
        except Exception:
            print(f"[bot] erro chamando {rotulo}: resposta sem JSON",
                  flush=True)
            return None

    def chamar(self, metodo: str, http_timeout: int = 60, via_get: bool = False,
               **params):
        """via_get=True usa GET com query string (o getUpdates aceita):
        nesta sessão os POSTs à Bot API são negados pela política de
        saída, mas os GETs passam — o bot ao menos volta a ouvir."""
        url = API_BASE.format(token=self._token, metodo=metodo)
        if via_get:
            from urllib.parse import urlencode
            if params:
                url = url + "?" + urlencode(params)
            dados = self._curl(metodo, url, http_timeout + 5)
        else:
            dados = self._curl(metodo, url, http_timeout + 5,
                               dados_json=params or {})
        if dados is None:
            return None
        if not dados.get("ok"):
            print(f"[bot] {metodo} recusado: "
                  f"{self._limpar(str(dados.get('description', '?')))}",
                  flush=True)
            return None
        return dados.get("result")

    def enviar_texto(self, chat_id: int, texto: str) -> None:
        # A API limita a mensagem a 4096 caracteres: parte em blocos.
        for inicio in range(0, max(len(texto), 1), LIMITE_MSG_TELEGRAM):
            bloco = texto[inicio:inicio + LIMITE_MSG_TELEGRAM]
            if bloco:
                self.chamar("sendMessage", chat_id=chat_id, text=bloco)

    def enviar_video(self, chat_id: int, caminho: Path) -> bool:
        url = API_BASE.format(token=self._token, metodo="sendVideo")
        dados = self._curl(
            "sendVideo", url, 630,
            campos={"chat_id": str(chat_id), "supports_streaming": "true"},
            arquivos=[("video", str(caminho), "video/mp4")])
        if dados is None:
            print("[bot] erro enviando vídeo", flush=True)
            return False
        if not dados.get("ok"):
            print(f"[bot] sendVideo recusado: "
                  f"{self._limpar(str(dados.get('description', '?')))}",
                  flush=True)
            return False
        return True

    def enviar_foto(self, chat_id: int, caminho: Path) -> bool:
        url = API_BASE.format(token=self._token, metodo="sendPhoto")
        dados = self._curl(
            "sendPhoto", url, 330,
            campos={"chat_id": str(chat_id)},
            arquivos=[("photo", str(caminho), "image/png")])
        if dados is None:
            print("[bot] erro enviando foto", flush=True)
            return False
        if not dados.get("ok"):
            print(f"[bot] sendPhoto recusado: "
                  f"{self._limpar(str(dados.get('description', '?')))}",
                  flush=True)
            return False
        return True

    def apagar_mensagem(self, chat_id: int, message_id: int) -> None:
        self.chamar("deleteMessage", chat_id=chat_id, message_id=message_id)


# ---------------------------------------------------------------------------
# Cliente mínimo da API REST do GitHub (controle remoto da fábrica)
# ---------------------------------------------------------------------------

GH_REPO = "claudiorangelsilvasantos-hue/fabrica-oxente"
GH_WORKFLOW = "fabrica.yml"
GH_VIGIA_WORKFLOW = "vigia.yml"  # a BBB24H (função da Central Reality)
GH_API = "https://api.github.com"

MSG_SEM_TOKEN_GITHUB = (
    "🔑 Pra eu comandar a fábrica do GitHub daqui, falta a chave do "
    "GitHub.\n\n"
    "Cria assim: github.com → sua foto (canto superior) → Settings → "
    "Developer settings → Personal access tokens → Fine-grained "
    "tokens → Generate new token.\n"
    "• Repository access: Only select repositories → fabrica-oxente\n"
    "• Permissions → Repository permissions → Actions: Read and write\n\n"
    "Depois me manda a chave aqui nesta conversa (ela começa com "
    "github_pat_) que eu gravo no servidor e apago a mensagem na hora."
)

# A memória da fábrica (posted.json) zerada é EXATAMENTE este texto —
# o mesmo formato que o pacote guarda e que o produzir.py lê
# ({"eventos": [...]}; vazio = nenhum evento lembrado).
POSTED_VAZIO_TEXTO = '{"eventos":[]}'

# A fila da BBB24H (fila_central.json) zerada, no mesmo espírito.
FILA_VAZIA_TEXTO = '{"fila":[]}'

# As 5 páginas vigiadas da BBB24H (as mesmas da vigia.py):
# link de post DELAS vai pra função BBB24H (a vigia), nunca
# pra fábrica — a BBB24H entrega o vídeo intacto, com o
# áudio original, e não precisa da fábrica ligada.
CONTAS_BBB24H = {"centralreality", "choquei", "bbb",
                 "realitysocial", "hugogloss"}
NOMES_BBB24H = {"centralreality": "Central Reality",
                "choquei": "Choquei",
                "bbb": "Big Brother Brasil",
                "realitysocial": "Reality Social",
                "hugogloss": "Hugo Gloss"}

MSG_SEM_PERMISSAO_CONTENTS = (
    "🔑 A chave do GitHub que eu tenho não tem a permissão "
    "\"Contents: Read and write\" — sem ela eu consigo ligar e "
    "desligar a fábrica, mas NÃO consigo apagar a memória dela.\n\n"
    "Pra adicionar: github.com → sua foto → Settings → Developer "
    "settings → Personal access tokens → Fine-grained tokens → "
    "abre o token \"Bot Oxente\" → Permissions → Repository "
    "permissions → Contents: Read and write → salva.\n\n"
    "Se o GitHub gerar uma chave nova, me manda ela aqui que eu "
    "troco e apago a mensagem."
)


def erro_github(status: int) -> str:
    """Traduz o status HTTP do GitHub pra linguagem simples.
    Nunca inclui corpo da resposta nem o token."""
    if status == 401:
        return ("o GitHub não aceitou a chave (401) — ela pode ter "
                "expirado ou sido revogada. Me manda uma chave nova "
                "que eu troco.")
    if status == 403:
        return ("o GitHub recusou por permissão (403) — a chave "
                "precisa da permissão Actions (Read and write) só no "
                "repositório fabrica-oxente.")
    if status == 404:
        return ("não achei a fábrica no GitHub (404) — a chave "
                "precisa ser do repositório fabrica-oxente.")
    if status == 422:
        return ("o GitHub não aceitou o pedido (422) — confere se a "
                "fábrica está ligada (manda OPEN) e tenta de novo.")
    if status == 0:
        return ("não consegui falar com o GitHub agora (rede) — "
                "tenta de novo daqui a pouco.")
    return (f"o GitHub respondeu com um erro ({status}) — tenta de "
            "novo daqui a pouco.")


class GitHubFabrica:
    """Liga/desliga/dispara o workflow da fábrica via API REST.

    Transporte: o binário `curl`, igual ao do Telegram (o proxy de
    saída desta máquina barra os sockets do Python). O token vai no
    cabeçalho Authorization — NUNCA em log: erros registram só o
    status e textos já limpos do token.
    Métodos conferidos na documentação oficial da API:
    enable/disable são PUT (204); dispatches é POST (204);
    cancelar execução é POST (202); leituras são GET (200)."""

    def __init__(self, token: str):
        self._token = token

    def _limpar(self, texto: str) -> str:
        return texto.replace(self._token, "***") if self._token else texto

    def chamar(self, metodo_http: str, caminho: str,
               payload: dict | None = None) -> tuple[int, dict | None]:
        """Devolve (status_http, json_ou_None). Status 0 = nem chamou
        (rede/curl). Corpo 204/202 vem vazio → json None."""
        url = GH_API + caminho
        argv = ["curl", "-sS", "--max-time", "40",
                "-X", metodo_http,
                "-H", f"Authorization: Bearer {self._token}",
                "-H", "Accept: application/vnd.github+json",
                "-H", "X-GitHub-Api-Version: 2022-11-28",
                "-H", "User-Agent: oxente-fabrica-bot",
                "-w", "\n%{http_code}", url]
        if payload is not None:
            argv += ["-H", "Content-Type: application/json",
                     "-d", json.dumps(payload, ensure_ascii=False)]
        try:
            proc = subprocess.run(argv, capture_output=True, timeout=70)
        except Exception as exc:
            print(f"[bot] erro chamando o GitHub: "
                  f"{type(exc).__name__}", flush=True)
            return 0, None
        if proc.returncode != 0:
            detalhe = proc.stderr.decode("utf-8", "replace").strip()
            print(f"[bot] erro chamando o GitHub: curl rc="
                  f"{proc.returncode} {self._limpar(detalhe[:200])}",
                  flush=True)
            return 0, None
        saida = proc.stdout.decode("utf-8", "replace")
        corpo, _, codigo = saida.rpartition("\n")
        try:
            status = int(codigo.strip())
        except ValueError:
            status = 0
        dados = None
        if corpo.strip():
            try:
                dados = json.loads(corpo)
            except Exception:
                dados = None
        if status >= 400:
            print(f"[bot] GitHub respondeu {status} em "
                  f"{metodo_http} {caminho.split('?')[0]}", flush=True)
        return status, dados

    # -- operações do controle remoto --------------------------------

    def habilitar(self) -> tuple[int, dict | None]:
        return self.chamar(
            "PUT", f"/repos/{GH_REPO}/actions/workflows/"
                   f"{GH_WORKFLOW}/enable")

    def desabilitar(self) -> tuple[int, dict | None]:
        return self.chamar(
            "PUT", f"/repos/{GH_REPO}/actions/workflows/"
                   f"{GH_WORKFLOW}/disable")

    def disparar(self, inputs: dict | None = None) -> tuple[int, dict | None]:
        payload: dict = {"ref": "main"}
        if inputs:
            payload["inputs"] = inputs
        return self.chamar(
            "POST", f"/repos/{GH_REPO}/actions/workflows/"
                    f"{GH_WORKFLOW}/dispatches", payload)

    def estado_workflow(self) -> tuple[int, str | None]:
        """Devolve (status_http, state) — 'active', 'disabled_manually'..."""
        status, dados = self.chamar(
            "GET", f"/repos/{GH_REPO}/actions/workflows/{GH_WORKFLOW}")
        if status != 200 or not dados:
            return status, None
        return status, str(dados.get("state") or "")

    # -- a BBB24H (workflow da vigia — função da Central Reality) --
    # A BBB24H é INDEPENDENTE da fábrica: ligar/desligar a fábrica
    # (OPEN/OFF) não toca nela, e os disparos dela NÃO exigem a
    # fábrica ligada. O disparo é pelo NOME DO ARQUIVO
    # (vigia.yml) — o nome de exibição do workflow é "BBB24H —
    # Vigia Central Reality", mas o identificador não muda.

    def disparar_vigia(self, inputs: dict | None = None) -> tuple[int, dict | None]:
        payload: dict = {"ref": "main"}
        if inputs:
            payload["inputs"] = inputs
        return self.chamar(
            "POST", f"/repos/{GH_REPO}/actions/workflows/"
                    f"{GH_VIGIA_WORKFLOW}/dispatches", payload)

    def habilitar_vigia(self) -> tuple[int, dict | None]:
        return self.chamar(
            "PUT", f"/repos/{GH_REPO}/actions/workflows/"
                   f"{GH_VIGIA_WORKFLOW}/enable")

    def estado_vigia(self) -> tuple[int, str | None]:
        """Devolve (status_http, state) do workflow da vigia."""
        status, dados = self.chamar(
            "GET", f"/repos/{GH_REPO}/actions/workflows/"
                   f"{GH_VIGIA_WORKFLOW}")
        if status != 200 or not dados:
            return status, None
        return status, str(dados.get("state") or "")

    def execucoes(self, estado: str) -> tuple[int, list[int]]:
        """Ids das execuções do workflow num status (in_progress/queued)."""
        status, dados = self.chamar(
            "GET", f"/repos/{GH_REPO}/actions/workflows/{GH_WORKFLOW}"
                   f"/runs?status={estado}&per_page=20")
        if status != 200 or not dados:
            return status, []
        return status, [int(r["id"]) for r in
                        dados.get("workflow_runs", []) if r.get("id")]

    def cancelar(self, run_id: int) -> tuple[int, dict | None]:
        return self.chamar(
            "POST", f"/repos/{GH_REPO}/actions/runs/{run_id}/cancel")

    # -- memória da fábrica (posted.json, via API Contents) ----------

    def ler_lista_repo(self, arquivo: str, chave: str
                       ) -> tuple[int, str | None, int | None]:
        """Lê um arquivo JSON do repo cuja raiz guarda a lista
        <chave> (o posted.json guarda "eventos"; a
        fila_central.json guarda "fila"). Devolve (status_http,
        sha, nº de itens). Sem a permissão Contents: Read no
        token, o GitHub responde 403/404 — aí sha e contagem
        vêm None."""
        status, dados = self.chamar(
            "GET", f"/repos/{GH_REPO}/contents/{arquivo}")
        if status != 200 or not dados:
            return status, None, None
        sha = str(dados.get("sha") or "") or None
        quantidade: int | None = None
        conteudo_b64 = dados.get("content") or ""
        if conteudo_b64:
            try:
                bruto = base64.b64decode(conteudo_b64)
                quantidade = len(json.loads(
                    bruto.decode("utf-8")).get(chave, []))
            except Exception:
                quantidade = None
        return status, sha, quantidade

    def gravar_arquivo_repo(self, arquivo: str, texto: str,
                            sha: str, mensagem: str
                            ) -> tuple[int, dict | None]:
        """Sobrescreve um arquivo do repo com <texto> (PUT na
        API Contents, com o sha atual do arquivo)."""
        conteudo = base64.b64encode(
            texto.encode("utf-8")).decode("ascii")
        return self.chamar(
            "PUT", f"/repos/{GH_REPO}/contents/{arquivo}",
            {"message": mensagem, "content": conteudo,
             "sha": sha})

    def ler_arquivo_repo(self, arquivo: str
                         ) -> tuple[int, str | None, str | None]:
        """Lê o conteúdo de um arquivo do repo. Devolve
        (status_http, sha, texto). Pra arquivo binário (a logo
        do anunciante) o texto vem None, mas o sha vem certo —
        é ele que o PUT/DELETE precisam."""
        status, dados = self.chamar(
            "GET", f"/repos/{GH_REPO}/contents/{arquivo}")
        if status != 200 or not dados:
            return status, None, None
        sha = str(dados.get("sha") or "") or None
        texto: str | None = None
        try:
            texto = base64.b64decode(
                dados.get("content") or "").decode("utf-8")
        except Exception:
            texto = None
        return status, sha, texto

    def gravar_binario_repo(self, arquivo: str, bruto: bytes,
                            sha: str | None, mensagem: str
                            ) -> tuple[int, dict | None]:
        """Grava bytes num arquivo do repo (PUT na API Contents,
        em base64): cria sem sha, sobrescreve com o sha atual."""
        corpo: dict = {
            "message": mensagem,
            "content": base64.b64encode(bruto).decode("ascii")}
        if sha:
            corpo["sha"] = sha
        return self.chamar(
            "PUT", f"/repos/{GH_REPO}/contents/{arquivo}", corpo)

    def apagar_arquivo_repo(self, arquivo: str, sha: str,
                            mensagem: str
                            ) -> tuple[int, dict | None]:
        """Apaga um arquivo do repo (DELETE na API Contents)."""
        return self.chamar(
            "DELETE", f"/repos/{GH_REPO}/contents/{arquivo}",
            {"message": mensagem, "sha": sha})

    def ler_posted(self) -> tuple[int, str | None, int | None]:
        """Lê o posted.json do repo. Devolve (status_http, sha,
        nº de eventos). Sem a permissão Contents: Read no token, o
        GitHub responde 403/404 — aí sha e contagem vêm None."""
        return self.ler_lista_repo("posted.json", "eventos")

    def gravar_posted_vazio(self, sha: str) -> tuple[int, dict | None]:
        """Sobrescreve o posted.json do repo com a memória vazia
        (PUT na API Contents, com o sha atual do arquivo)."""
        return self.gravar_arquivo_repo(
            "posted.json", POSTED_VAZIO_TEXTO, sha,
            "ZERAR: memória da fábrica limpa pelo bot")

    def ler_fila(self) -> tuple[int, str | None, int | None]:
        """Lê a fila_central.json do repo (a fila da BBB24H).
        Devolve (status_http, sha, nº de itens na fila)."""
        return self.ler_lista_repo("fila_central.json", "fila")

    def gravar_fila_vazia(self, sha: str) -> tuple[int, dict | None]:
        """Sobrescreve a fila_central.json do repo com a fila
        vazia (PUT na API Contents, com o sha atual)."""
        return self.gravar_arquivo_repo(
            "fila_central.json", FILA_VAZIA_TEXTO, sha,
            "ZERAR: fila da BBB24H limpa pelo bot")


# ---------------------------------------------------------------------------
# Produção (chama o produzir_server.py em subprocesso)
# ---------------------------------------------------------------------------

ZERAR_VALIDADE_S = 300  # a confirmação do ZERAR vale por 5 minutos


class Fabrica:
    def __init__(self, bot: BotTelegram):
        self.bot = bot
        self.trava = threading.Lock()
        self.produzindo = False
        self.ultimo_resultado = "nenhuma produção ainda nesta sessão"
        # ZERAR em dois passos: depois do primeiro "ZERAR", guarda
        # aqui {chat_id, quantidade, quando} até o "ZERAR SIM".
        self.zerar_pendente: dict | None = None

    # -- comandos -----------------------------------------------------

    def comando_gera(self, chat_id: int, argumentos: list[str]) -> None:
        if not ler_config().get("GEMINI_KEY"):
            self.bot.enviar_texto(
                chat_id,
                "🔑 Ainda falta a chave do Gemini.\n\n"
                "Me manda a chave aqui nesta conversa (só o texto da "
                "chave) que eu gravo no servidor e apago a sua "
                "mensagem na hora. Depois é só pedir: gera aí.",
            )
            return
        if not self.trava.acquire(blocking=False):
            self.bot.enviar_texto(
                chat_id, "⏳ Já estou produzindo um vídeo — espera esse "
                         "terminar.")
            return
        self.produzindo = True
        thread = threading.Thread(
            target=self._produzir_e_entregar,
            args=(chat_id, argumentos),
            daemon=True,
        )
        thread.start()

    def _produzir_e_entregar(self, chat_id: int,
                             argumentos: list[str]) -> None:
        try:
            self.bot.enviar_texto(chat_id, "🎬 Produzindo… já te mando.")
            comando = [sys.executable, str(PRODUZIR), *argumentos]
            try:
                processo = subprocess.run(
                    comando,
                    cwd=str(BASE),
                    capture_output=True,
                    text=True,
                    timeout=TIMEOUT_PRODUCAO_S,
                )
            except subprocess.TimeoutExpired:
                self.ultimo_resultado = "produção estourou o tempo limite"
                self.bot.enviar_texto(
                    chat_id, "❌ A produção passou do tempo limite e foi "
                             "interrompida.")
                return

            resultado = None
            for linha in (processo.stdout or "").splitlines():
                if linha.startswith("RESULTADO_JSON: "):
                    try:
                        resultado = json.loads(
                            linha[len("RESULTADO_JSON: "):])
                    except json.JSONDecodeError:
                        resultado = None

            if processo.returncode != 0 or resultado is None:
                mensagem = MENSAGENS_ERRO.get(
                    processo.returncode,
                    f"❌ A produção falhou (código {processo.returncode}).",
                )
                self.ultimo_resultado = (
                    f"falha (código {processo.returncode})")
                self.bot.enviar_texto(chat_id, mensagem)
                return

            video = Path(resultado["video"])
            legenda_arquivo = Path(resultado["legenda_arquivo"])
            self.ultimo_resultado = (
                f"OK — {resultado.get('titulo', '?')} "
                f"({resultado.get('fonte', '?')})")

            # Entrega: primeiro a legenda completa como texto, depois
            # o vídeo (o jeito que o dono pediu).
            legenda = (resultado.get("legenda") or "").strip()
            if legenda:
                self.bot.enviar_texto(chat_id, legenda)
            if not self.bot.enviar_video(chat_id, video):
                self.bot.enviar_texto(
                    chat_id, "❌ O vídeo ficou pronto, mas o envio "
                             "falhou — ele continua no servidor "
                             "(pasta saida/).")
                return

            # Produziu, entregou, apagou: o servidor não acumula nada.
            for arquivo in (video, legenda_arquivo):
                try:
                    arquivo.unlink(missing_ok=True)
                except OSError:
                    pass
            self.bot.enviar_texto(chat_id, "✅ Entregue e apagado do "
                                           "servidor.")
        finally:
            self.produzindo = False
            self.trava.release()

    # -- Controle remoto da fábrica do GitHub (OPEN / OFF / STATUS) --

    def _github(self) -> GitHubFabrica | None:
        """Cliente do GitHub com o token do config.env — ou None se a
        chave ainda não foi cadastrada (aí o comando pede a chave)."""
        token = (ler_config().get("GITHUB_TOKEN") or "").strip()
        return GitHubFabrica(token) if token else None

    def comando_open(self, chat_id: int) -> None:
        """OPEN: habilita o workflow no GitHub e já dispara a produção."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, _ = gh.habilitar()
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui LIGAR a fábrica: "
                         + erro_github(status))
            return
        status, _ = gh.disparar()
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "⚠️ A fábrica foi habilitada, mas o disparo "
                         "da produção falhou: " + erro_github(status))
            return
        self.ultimo_resultado = "fábrica do GitHub LIGADA pelo bot (OPEN)"
        self.bot.enviar_texto(
            chat_id,
            "🟢 Fábrica LIGADA — habilitei no GitHub e já disparei a "
            "produção. Os posts chegam aqui, um atrás do outro.\n\n"
            "Pra desligar: OFF")

    def _desligar_fabrica(self, gh: GitHubFabrica) -> tuple[int, int]:
        """Cancela as execuções ativas/na fila e desabilita o
        workflow. Devolve (status, canceladas): status 204 = fábrica
        desligada; outro status = o erro HTTP que barrou o desligar
        (aí 'canceladas' conta só o que já tinha cancelado).
        É a rotina do OFF — o ZERAR usa a mesma."""
        canceladas = 0
        for estado in ("in_progress", "queued"):
            status, ids = gh.execucoes(estado)
            if status != 200:
                return status, canceladas
            for run_id in ids:
                status_cancel, _ = gh.cancelar(run_id)
                if status_cancel in (202, 204):
                    canceladas += 1
        status, _ = gh.desabilitar()
        if status != 204:
            return status, canceladas
        return 204, canceladas

    def comando_off(self, chat_id: int) -> None:
        """OFF: cancela as execuções ativas/na fila e desabilita o
        workflow no GitHub."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, canceladas = self._desligar_fabrica(gh)
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui DESLIGAR a fábrica: "
                         + erro_github(status))
            return
        self.ultimo_resultado = "fábrica do GitHub DESLIGADA pelo bot (OFF)"
        texto = "🔴 Fábrica DESLIGADA — desabilitei no GitHub"
        if canceladas:
            texto += (f" e cancelei {canceladas} execução(ões) "
                      "em andamento/na fila")
        texto += ". Nada mais sai até você mandar OPEN."
        self.bot.enviar_texto(chat_id, texto)

    # -- ZERAR: apagar a memória da fábrica (dois passos) ------------

    def _apagar_memoria(self, ler_fn, gravar_fn):
        """Esvazia UM arquivo-memória do repo (o posted.json ou
        a fila_central.json): GET pega o sha atual e a contagem,
        PUT grava o vazio por cima. Se o PUT voltar 409 — a
        vigia gravou no arquivo no meio do caminho e o sha
        envelheceu — relê o sha e tenta de novo, até 3 vezes
        (auditoria do Gemini: sem esse retry, o ZERAR falhava
        ou corrompia na corrida com a vigia).
        Devolve (status_final, quantidade_apagada)."""
        quantidade: int | None = None
        status = 0
        for _ in range(3):
            status, sha, qtd = ler_fn()
            if status != 200 or not sha:
                return status, quantidade
            if qtd is not None:
                quantidade = qtd
            status, _ = gravar_fn(sha)
            if status != 409:
                return status, quantidade
            # 409: alguém gravou no meio — o laço relê o sha
            # fresco e repete o PUT.
        return status, quantidade

    def comando_zerar(self, chat_id: int) -> None:
        """ZERAR (passo 1 de 2): lê a memória E a fila, diz
        quantos eventos e quantos posts seriam apagados e pede
        a confirmação. NÃO apaga nada, NÃO desliga nada — sem
        o "ZERAR SIM" do dono, nada acontece. A regra
        anti-repetido é sagrada: é essa memória que impede a
        fábrica de repetir assunto já entregue."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, _sha, quantidade = gh.ler_posted()
        if status in (403, 404):
            self.bot.enviar_texto(chat_id, MSG_SEM_PERMISSAO_CONTENTS)
            return
        if status != 200 or quantidade is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler a memória da fábrica: "
                         + erro_github(status))
            return
        status_f, _sha_f, quantidade_fila = gh.ler_fila()
        if status_f in (403, 404):
            self.bot.enviar_texto(chat_id, MSG_SEM_PERMISSAO_CONTENTS)
            return
        if status_f != 200 or quantidade_fila is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler a fila da BBB24H: "
                         + erro_github(status_f))
            return
        if quantidade == 0 and quantidade_fila == 0:
            self.zerar_pendente = None
            self.bot.enviar_texto(
                chat_id, "🧹 A memória da fábrica já tá zerada e "
                         "a fila da BBB24H tá vazia — nada pra "
                         "apagar.")
            return
        self.zerar_pendente = {
            "chat_id": chat_id,
            "quantidade": quantidade,
            "quantidade_fila": quantidade_fila,
            "quando": time.time(),
        }
        self.bot.enviar_texto(
            chat_id,
            f"⚠️ ZERAR apaga a memória da fábrica: são "
            f"{quantidade} evento(s) gravados — é essa memória que "
            "impede assunto repetido.\n\n"
            f"Junto, limpa a fila da BBB24H: {quantidade_fila} "
            "post(s) esperando produção lá.\n\n"
            "Se zerar, a fábrica esquece tudo que já entregou e "
            "pode repetir assunto antigo. Junto, eu desligo a "
            "fábrica.\n\n"
            "Pra confirmar, manda: ZERAR SIM\n"
            "(vale por 5 minutos — sem a confirmação, nada "
            "acontece)")

    def comando_zerar_confirmar(self, chat_id: int) -> None:
        """ZERAR SIM (passo 2 de 2): com a confirmação do dono,
        desliga a fábrica (rotina do OFF) e apaga a memória E a
        fila via API Contents — cada arquivo com o retry no
        409 do _apagar_memoria (a vigia segue rodando e pode
        gravar no meio do caminho)."""
        pendente = self.zerar_pendente
        self.zerar_pendente = None
        if not pendente or pendente.get("chat_id") != chat_id \
                or time.time() - float(pendente.get("quando", 0)) \
                > ZERAR_VALIDADE_S:
            self.bot.enviar_texto(
                chat_id, "Não tem nenhum ZERAR esperando "
                         "confirmação. Manda ZERAR primeiro que eu "
                         "te mostro quantos eventos seriam "
                         "apagados.")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        # 1) Desliga a fábrica (a mesma rotina do OFF).
        status, canceladas = self._desligar_fabrica(gh)
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui desligar a fábrica, "
                         "então NÃO mexi na memória: "
                         + erro_github(status))
            return
        # 2) Apaga a memória (posted.json), com retry no 409.
        status, quantidade = self._apagar_memoria(
            gh.ler_posted, gh.gravar_posted_vazio)
        if status in (403, 404):
            self.bot.enviar_texto(
                chat_id, "🔴 Fábrica DESLIGADA, mas a memória NÃO "
                         "foi zerada.\n\n"
                         + MSG_SEM_PERMISSAO_CONTENTS)
            return
        if status not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "🔴 Fábrica DESLIGADA, mas a gravação da "
                         "memória vazia falhou: "
                         + erro_github(status))
            return
        if quantidade is None:
            quantidade = int(pendente.get("quantidade", 0))
        # 3) Limpa a fila da BBB24H (fila_central.json), do
        #    mesmo jeito — memória zerada com a fila cheia
        #    entregaria post "esquecido" do mesmo jeito.
        status_f, quantidade_fila = self._apagar_memoria(
            gh.ler_fila, gh.gravar_fila_vazia)
        if status_f not in (200, 201):
            detalhe = (MSG_SEM_PERMISSAO_CONTENTS
                       if status_f in (403, 404)
                       else erro_github(status_f))
            self.bot.enviar_texto(
                chat_id, "🔴 Fábrica DESLIGADA e memória ZERADA, "
                         "mas a fila da BBB24H NÃO foi limpa.\n\n"
                         + detalhe)
            return
        if quantidade_fila is None:
            quantidade_fila = int(
                pendente.get("quantidade_fila", 0))
        self.ultimo_resultado = ("memória da fábrica ZERADA pelo "
                                 "bot (ZERAR SIM)")
        texto = (f"🧹 Memória ZERADA: {quantidade} evento(s) "
                 f"apagados e a fila da BBB24H limpa "
                 f"({quantidade_fila} post(s) removidos)")
        if canceladas:
            texto += f"; cancelei {canceladas} execução(ões)"
        texto += (". Fábrica DESLIGADA — a partir de agora ela "
                  "não lembra de nenhum assunto antigo.\n\n"
                  "Pra voltar a produzir: OPEN")
        self.bot.enviar_texto(chat_id, texto)

    def comando_status_remoto(self, chat_id: int) -> None:
        """STATUS: ligada ou desligada, direto do GitHub."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, estado = gh.estado_workflow()
        if status != 200 or estado is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui consultar a fábrica: "
                         + erro_github(status))
            return
        rodando = fila = "?"
        s1, ids1 = gh.execucoes("in_progress")
        if s1 == 200:
            rodando = str(len(ids1))
        s2, ids2 = gh.execucoes("queued")
        if s2 == 200:
            fila = str(len(ids2))
        ligada = estado == "active"
        texto = (
            "🏭 Fábrica Oxente Visse (GitHub)\n\n"
            f"{'🟢 LIGADA' if ligada else '🔴 DESLIGADA'}\n"
            f"Execuções rodando agora: {rodando}\n"
            f"Execuções na fila: {fila}\n\n"
            "OPEN liga • OFF desliga • STATUS consulta • "
            "BUSCAR <tema> produz um post do tema")
        self.bot.enviar_texto(chat_id, texto)

    # -- Fotos do dono guardadas (CRIAR com foto própria) ------------
    def guardar_foto(self, chat_id: int, bruto: bytes) -> None:
        """Foto sem comando: guarda por 10 min — o CRIAR POST /
        CRIAR CARROSSEL em texto logo em seguida usa as fotos
        guardadas (é assim que um álbum de 2 fotos funciona:
        manda as fotos e depois o comando)."""
        if not hasattr(self, "_fotos_guardadas"):
            self._fotos_guardadas: list = []
        agora = time.time()
        self._fotos_guardadas = [
            (t, b) for t, b in self._fotos_guardadas
            if agora - t < 600]
        self._fotos_guardadas.append((agora, bruto))
        self.bot.enviar_texto(
            chat_id,
            f"📷 Foto guardada ({len(self._fotos_guardadas)})! "
            "Agora manda CRIAR POST <assunto> ou CRIAR CARROSSEL "
            "<assunto> que eu uso ela — vale por 10 min. "
            "Pra gravar a logo do anunciante, manda a foto com a "
            "legenda LOGO ANUNCIANTE.")

    def fotos_guardadas(self) -> list:
        """Devolve as fotos guardadas ainda válidas e LIMPA a
        guarda (cada foto é usada uma vez)."""
        if not hasattr(self, "_fotos_guardadas"):
            return []
        agora = time.time()
        validas = [b for t, b in self._fotos_guardadas
                   if agora - t < 600]
        self._fotos_guardadas = []
        return validas

    # -- Acessos do bot (autorizados.json no repo) -------------------
    def _autorizados(self, forcar: bool = False) -> dict:
        """{chat_id: nome} do autorizados.json do repo, com cache
        de 5 min. Falha de leitura mantém o último cache (ou
        vazio). O DONO nunca depende desta lista: ele é fixo."""
        agora = time.time()
        if not hasattr(self, "_aut_cache"):
            self._aut_cache: dict = {}
            self._aut_quando = 0.0
        if forcar or agora - self._aut_quando > 300:
            gh = self._github()
            if gh is not None:
                status, _, texto = gh.ler_arquivo_repo(
                    "autorizados.json")
                if status == 200 and texto is not None:
                    try:
                        dados = json.loads(texto)
                        itens = (dados.get("ids")
                                 if isinstance(dados, dict)
                                 else dados)
                        self._aut_cache = {
                            int(i["id"]): str(i.get("nome") or "")
                            for i in (itens or [])
                            if isinstance(i, dict)
                            and str(i.get("id", "")).lstrip("-")
                            .isdigit()}
                        self._aut_quando = agora
                    except Exception:
                        pass
        return self._aut_cache

    def eh_autorizado(self, chat_id: int) -> bool:
        """Quem pode usar o bot: o dono (fixo) ou um ID da lista
        do autorizados.json."""
        if chat_id == (ler_dono() or DONO_FIXO):
            return True
        return chat_id in self._autorizados()

    def _so_dono(self, chat_id: int) -> bool:
        if chat_id == (ler_dono() or DONO_FIXO):
            return True
        self.bot.enviar_texto(
            chat_id, "🔒 Esse comando é só do dono.")
        return False

    def _salvar_autorizados(self, gh, sha, mapa: dict) -> int:
        """Grava o autorizados.json: o dono entra como primeiro
        item (registro), seguido dos IDs liberados."""
        dono_id = ler_dono() or DONO_FIXO
        itens = [{"id": dono_id, "nome": "Dono"}] + [
            {"id": cid, "nome": nome}
            for cid, nome in mapa.items() if cid != dono_id]
        texto = json.dumps({"ids": itens},
                           ensure_ascii=False, indent=2)
        if sha:
            status, _ = gh.gravar_arquivo_repo(
                "autorizados.json", texto, sha,
                "ACESSOS pelo bot")
        else:
            status, _ = gh.gravar_binario_repo(
                "autorizados.json", texto.encode("utf-8"), None,
                "ACESSOS pelo bot: cria autorizados.json")
        return status

    def _mapa_autorizados_repo(self, gh):
        """Lê o mapa atual direto do repo (sem cache). Devolve
        (status, sha, {chat_id: nome})."""
        status, sha, texto = gh.ler_arquivo_repo(
            "autorizados.json")
        mapa: dict = {}
        if status == 200 and texto:
            try:
                dados = json.loads(texto)
                itens = (dados.get("ids")
                         if isinstance(dados, dict) else dados)
                mapa = {
                    int(i["id"]): str(i.get("nome") or "")
                    for i in (itens or [])
                    if isinstance(i, dict)
                    and str(i.get("id", "")).lstrip("-").isdigit()}
            except Exception:
                mapa = {}
        return status, sha, mapa

    def comando_reiniciar(self, chat_id: int) -> None:
        """REINICIAR (só o dono): responde 'Reiniciando o
        bot...' e ENCERRA o processo — o vigia (watchdog)
        religa o bot limpo. Sem loop: o loop principal salva o
        offset (update marcado como lido) ANTES de processar
        cada mensagem, então este comando não é reprocessado
        quando o bot volta."""
        if not self._so_dono(chat_id):
            return
        self.bot.enviar_texto(chat_id, "Reiniciando o bot...")
        print("[bot] REINICIAR pelo dono — encerrando o "
              "processo pro vigia religar limpo.", flush=True)
        os._exit(0)

    def comando_acessos(self, chat_id: int) -> None:
        """ACESSOS (só o dono): lista quem pode usar o bot."""
        if not self._so_dono(chat_id):
            return
        dono_id = ler_dono() or DONO_FIXO
        linhas = ["🔑 ACESSOS DO BOT:",
                  f"• Dono — {dono_id} (fixo, não dá pra remover)"]
        aut = self._autorizados(forcar=True)
        outros = [(cid, nome) for cid, nome in aut.items()
                  if cid != dono_id]
        if outros:
            for cid, nome in outros:
                linhas.append(f"• {nome or 'Sem nome'} — {cid}")
        else:
            linhas.append("(ninguém além do dono)")
        linhas.append("\nADD ID <numero> [nome] libera • "
                      "TIRAR ID <numero> revoga")
        self.bot.enviar_texto(chat_id, "\n".join(linhas))

    def comando_add_id(self, chat_id: int, numero: str,
                       nome: str = "") -> None:
        """ADD ID <numero> [nome] (só o dono): libera um ID no
        autorizados.json do GitHub, valendo na hora."""
        if not self._so_dono(chat_id):
            return
        try:
            novo = int(str(numero).strip())
        except (TypeError, ValueError):
            self.bot.enviar_texto(
                chat_id, "🔑 Assim: ADD ID <numero> [nome]")
            return
        dono_id = ler_dono() or DONO_FIXO
        if novo == dono_id:
            self.bot.enviar_texto(
                chat_id, "👑 Esse é o seu próprio ID de dono — "
                         "você já tem acesso total.")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, sha, mapa = self._mapa_autorizados_repo(gh)
        if status not in (200, 404):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler o autorizados.json: "
                + self._erro_conteudo(status))
            return
        if novo in mapa:
            self.bot.enviar_texto(
                chat_id, f"🔑 O ID {novo} já tá liberado.")
            return
        mapa[novo] = (nome or "").strip() or "Sem nome"
        st = self._salvar_autorizados(gh, sha, mapa)
        if st not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui gravar: "
                + self._erro_conteudo(st))
            return
        self._aut_cache = dict(mapa)
        self._aut_quando = time.time()
        self.bot.enviar_texto(
            chat_id, f"✅ ID {novo} ({mapa[novo]}) liberado — "
                     "já pode usar o bot.")

    def comando_tirar_id(self, chat_id: int,
                         numero: str) -> None:
        """TIRAR ID <numero> (só o dono): revoga um ID do
        autorizados.json. O ID do dono NUNCA sai."""
        if not self._so_dono(chat_id):
            return
        try:
            alvo = int(str(numero).strip())
        except (TypeError, ValueError):
            self.bot.enviar_texto(
                chat_id, "🔑 Assim: TIRAR ID <numero>")
            return
        dono_id = ler_dono() or DONO_FIXO
        if alvo == dono_id:
            self.bot.enviar_texto(
                chat_id, "🔒 O seu ID de dono não pode ser "
                         "removido — ele é fixo.")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, sha, mapa = self._mapa_autorizados_repo(gh)
        if status not in (200, 404):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler o autorizados.json: "
                + self._erro_conteudo(status))
            return
        if alvo not in mapa:
            self.bot.enviar_texto(
                chat_id, f"🔑 O ID {alvo} não tá na lista de "
                         "acessos.")
            return
        nome_fora = mapa.pop(alvo)
        st = self._salvar_autorizados(gh, sha, mapa)
        if st not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui gravar: "
                + self._erro_conteudo(st))
            return
        self._aut_cache = dict(mapa)
        self._aut_quando = time.time()
        self.bot.enviar_texto(
            chat_id, f"🚫 ID {alvo} ({nome_fora}) removido — "
                     "não usa mais o bot.")

    # -- FONTES gerenciáveis (fontes.json no repo) -------------------
    def _erro_conteudo(self, status: int) -> str:
        """Erro das operações que gravam no repo: além do erro de
        sempre, lembra a permissão Contents do token — sem ela o
        GitHub recusa TODAS as gravações (é a pendência conhecida
        do token 'Bot Oxente')."""
        texto = erro_github(status)
        if status in (403, 404):
            texto += (" — se o token 'Bot Oxente' ainda estiver "
                      "sem a permissão Contents: Read and write, é "
                      "isso: ativa em github.com → Settings → "
                      "Developer settings → Fine-grained tokens.")
        return texto

    def _ler_fontes(self, gh: GitHubFabrica):
        status, sha, texto = gh.ler_arquivo_repo("fontes.json")
        if status != 200 or texto is None:
            return status, None, None
        try:
            dados = json.loads(texto)
            fontes = (dados.get("fontes")
                      if isinstance(dados, dict) else dados)
            if not isinstance(fontes, list):
                fontes = []
        except Exception:
            return status, sha, None
        return status, sha, fontes

    def comando_fontes(self, chat_id: int) -> None:
        """FONTES: lista as fontes da fábrica (ativas e
        pausadas) do fontes.json do repo."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, _, fontes = self._ler_fontes(gh)
        if fontes is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler o fontes.json: "
                + self._erro_conteudo(status))
            return
        if not fontes:
            self.bot.enviar_texto(
                chat_id, "📰 O fontes.json tá vazio — a fábrica "
                         "segue com a lista embutida de sempre.")
            return
        linhas = ["📰 FONTES DA FÁBRICA:"]
        for f in fontes:
            marca = ("✅ ativa" if f.get("ativa") is not False
                     else "⏸️ pausada")
            linhas.append(f"• {f.get('nome', '?')} — {marca}")
        linhas.append("\nADD FONTE <nome> <link> adiciona • "
                      "TIRAR FONTE <nome> pausa")
        self.bot.enviar_texto(chat_id, "\n".join(linhas))

    def comando_add_fonte(self, chat_id: int, nome: str,
                          link: str) -> None:
        """ADD FONTE <nome> <link>: adiciona uma fonte no
        fontes.json via API do GitHub. O link pode ser o do SITE
        (o bot descobre o RSS sozinho) ou o direto do feed
        RSS/XML."""
        nome = (nome or "").strip()
        link = (link or "").strip()
        if not nome or not link.startswith("http"):
            self.bot.enviar_texto(
                chat_id, "📰 Assim: ADD FONTE <nome> <link do "
                         "site ou do feed RSS>")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        feed = None
        capa = link
        baixo = link.lower()
        if baixo.endswith((".xml", ".rss")) or "feed" in baixo \
                or "rss" in baixo:
            feed = link
            from urllib.parse import urlparse
            p = urlparse(link)
            capa = f"{p.scheme}://{p.netloc}/"
        else:
            feed = descobrir_feed_site(link)
        if not feed:
            self.bot.enviar_texto(
                chat_id, "❌ Não achei o feed RSS desse site — "
                         "manda o link direto do feed (RSS/XML) "
                         "que eu cadastro.")
            return
        status, sha, fontes = self._ler_fontes(gh)
        if fontes is None or sha is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler o fontes.json: "
                + self._erro_conteudo(status))
            return
        for f in fontes:
            if str(f.get("nome", "")).casefold() == nome.casefold() \
                    or feed in (f.get("feeds") or []):
                self.bot.enviar_texto(
                    chat_id, f"📰 A fonte '{nome}' já tá "
                             "cadastrada.")
                return
        fontes.append({"nome": nome, "fonte": nome, "capa": capa,
                       "feeds": [feed], "ativa": True})
        texto = json.dumps({"fontes": fontes},
                           ensure_ascii=False, indent=2)
        status, _ = gh.gravar_arquivo_repo(
            "fontes.json", texto, sha,
            f"ADD FONTE pelo bot: {nome}")
        if status not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui gravar a fonte: "
                + self._erro_conteudo(status))
            return
        self.bot.enviar_texto(
            chat_id, f"✅ Fonte '{nome}' adicionada! Feed: {feed}"
                     "\nEla entra na próxima produção da fábrica.")

    def comando_tirar_fonte(self, chat_id: int, nome: str) -> None:
        """TIRAR FONTE <nome>: PAUSA a fonte no fontes.json (ela
        continua na lista, marcada como pausada, e a fábrica
        pula ela)."""
        nome = (nome or "").strip()
        if not nome:
            self.bot.enviar_texto(
                chat_id, "📰 Assim: TIRAR FONTE <nome>")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, sha, fontes = self._ler_fontes(gh)
        if fontes is None or sha is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui ler o fontes.json: "
                + self._erro_conteudo(status))
            return
        alvo = None
        for f in fontes:
            if str(f.get("nome", "")).casefold() == nome.casefold():
                alvo = f
                break
        if alvo is None:
            self.bot.enviar_texto(
                chat_id, f"📰 Não achei a fonte '{nome}' — manda "
                         "FONTES pra ver a lista.")
            return
        if alvo.get("ativa") is False:
            self.bot.enviar_texto(
                chat_id, f"⏸️ A fonte '{alvo.get('nome')}' já tá "
                         "pausada.")
            return
        alvo["ativa"] = False
        texto = json.dumps({"fontes": fontes},
                           ensure_ascii=False, indent=2)
        status, _ = gh.gravar_arquivo_repo(
            "fontes.json", texto, sha,
            f"TIRAR FONTE pelo bot: {alvo.get('nome')}")
        if status not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui gravar: "
                + self._erro_conteudo(status))
            return
        self.bot.enviar_texto(
            chat_id, f"⏸️ Fonte '{alvo.get('nome')}' pausada — "
                     "a fábrica não usa mais ela.")

    # -- Logo do anunciante (assets/logo_anunciante.png) --------------
    def comando_logo_anunciante(self, chat_id: int,
                                bruto: bytes) -> None:
        """Foto com a legenda LOGO ANUNCIANTE: grava a imagem em
        assets/logo_anunciante.png no repo — as próximas capas
        saem com ela na faixa, no lugar do 'SUA LOGO AQUI'."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        _, sha, _ = gh.ler_arquivo_repo(
            "assets/logo_anunciante.png")
        status, _ = gh.gravar_binario_repo(
            "assets/logo_anunciante.png", bruto, sha,
            "LOGO ANUNCIANTE gravada pelo bot")
        if status not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui gravar a logo: "
                + self._erro_conteudo(status))
            return
        self.bot.enviar_texto(
            chat_id, "🖼️ Logo do anunciante gravada! As próximas "
                     "capas saem com ela na faixa, no lugar do "
                     "'SUA LOGO AQUI'. Pra voltar ao texto: TIRAR "
                     "ANUNCIANTE.")

    def comando_tirar_anunciante(self, chat_id: int) -> None:
        """TIRAR ANUNCIANTE: apaga o assets/logo_anunciante.png
        do repo — a faixa da capa volta pro 'SUA LOGO AQUI'."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, sha, _ = gh.ler_arquivo_repo(
            "assets/logo_anunciante.png")
        if status == 404 or not sha:
            self.bot.enviar_texto(
                chat_id, "🖼️ Não tem logo de anunciante gravada "
                         "agora — a faixa já tá no 'SUA LOGO "
                         "AQUI'.")
            return
        status, _ = gh.apagar_arquivo_repo(
            "assets/logo_anunciante.png", sha,
            "TIRAR ANUNCIANTE pelo bot")
        if status not in (200, 201):
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui apagar a logo: "
                + self._erro_conteudo(status))
            return
        self.bot.enviar_texto(
            chat_id, "🗑️ Logo do anunciante apagada — a faixa "
                     "da capa voltou pro 'SUA LOGO AQUI'.")

    # -- CRIAR POST / CRIAR CARROSSEL sob demanda ---------------------
    def comando_criar(self, chat_id: int, tipo: str, assunto: str,
                      fotos: list | None = None) -> None:
        """CRIAR POST / CRIAR CARROSSEL <assunto>: produção SOB
        DEMANDA na fábrica do GitHub — workflow_dispatch isolado
        (modo=criar_post/criar_carrossel), sem mexer no ciclo
        automático. Com fotos do dono, elas sobem pro repo em
        uploads/ e a fábrica monta com elas; sem fotos, a
        fábrica pesquisa o tema e usa as fotos reais da
        matéria."""
        assunto = (assunto or "").strip()
        rotulo = ("CRIAR POST" if tipo == "post"
                  else "CRIAR CARROSSEL")
        if not assunto:
            self.bot.enviar_texto(
                chat_id, f"✍️ Manda o assunto junto, assim: "
                         f"{rotulo} gkay bbb")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, estado = gh.estado_workflow()
        if status != 200 or estado is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui disparar: "
                + erro_github(status))
            return
        if estado != "active":
            self.bot.enviar_texto(
                chat_id, "🔴 A fábrica tá DESLIGADA — manda OPEN "
                         f"pra ligar e depois repete o {rotulo}.")
            return
        caminhos: list = []
        if fotos:
            base = int(time.time())
            for i, bruto in enumerate(fotos):
                caminho = f"uploads/criar-{base}-{i + 1}.jpg"
                st, _ = gh.gravar_binario_repo(
                    caminho, bruto, None,
                    f"{rotulo}: foto do dono")
                if st not in (200, 201):
                    self.bot.enviar_texto(
                        chat_id, "❌ Não consegui guardar suas "
                        "fotos no GitHub: "
                        + self._erro_conteudo(st))
                    return
                caminhos.append(caminho)
        inputs: dict = {
            "modo": ("criar_post" if tipo == "post"
                     else "criar_carrossel"),
            "tema": assunto}
        if caminhos:
            inputs["fotos"] = ",".join(caminhos)
        status, _ = gh.disparar(inputs)
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui disparar: "
                + erro_github(status))
            return
        self.bot.enviar_texto(
            chat_id, f"✍️ {rotulo} '{assunto}' disparado na "
                     "fábrica"
                     + (" — com suas fotos!" if caminhos else "")
                     + " O post pronto chega aqui nesta conversa, "
                       "vídeo e legenda separados.")

    # -- BUSCAR: quem produz é a fábrica do GitHub --------------------

    def comando_buscar(self, chat_id: int, tema: str) -> None:
        """BUSCAR <tema>: dispara a busca na fábrica do GitHub
        (workflow_dispatch com modo=buscar + tema) e confirma aqui.

        Quem produz é o GitHub: a execução roda o produzir.py UMA vez
        com a env TEMA (candidato forçado pelo tema nos feeds da
        casa) e entrega o post aqui no Telegram — vídeo e legenda
        separados, como sempre. Se não houver item fresco do tema,
        a fábrica não inventa: registra no log dela e nada chega.

        Com a fábrica DESLIGADA o GitHub não aceita o disparo — aí o
        bot avisa e não chama nada (ligar é o OPEN, decisão do dono).
        """
        tema = (tema or "").strip()
        if not tema:
            self.bot.enviar_texto(
                chat_id, "🔍 Manda o tema junto, assim: BUSCAR fazenda")
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, estado = gh.estado_workflow()
        if status != 200 or estado is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui disparar a busca: "
                         + erro_github(status))
            return
        if estado != "active":
            self.bot.enviar_texto(
                chat_id,
                "🔴 A fábrica tá DESLIGADA — com ela desligada, o "
                "GitHub não aceita a busca. Manda OPEN pra ligar e "
                "depois repete o BUSCAR.")
            return
        status, _ = gh.disparar({"modo": "buscar", "tema": tema})
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui disparar a busca: "
                         + erro_github(status))
            return
        self.ultimo_resultado = (f"busca '{tema}' disparada na "
                                 "fábrica do GitHub")
        self.bot.enviar_texto(
            chat_id,
            f"🔍 Correndo atrás de: {tema} 🏃\n\n"
            "Disparei a busca na fábrica. Se tiver matéria fresca "
            "desse tema, o post chega aqui em alguns minutos (vídeo "
            "e legenda separados). Se não tiver nada fresco e "
            "seguro, a fábrica não inventa — aí é só tentar outro "
            "tema ou pedir de novo daqui a pouco.")

    # -- FONTE: link de um post do X, quem produz é a do GitHub -----

    def comando_fonte(self, chat_id: int, url: str,
                      modo_legenda: str | None = None) -> None:
        """Link de um post do X: dispara a fábrica do GitHub com
        modo=fonte + o link limpo — ela produz UM post DAQUELE
        post (texto e fotos dele) e entrega aqui, com a fonte
        creditada pelo nome da conta que postou.

        Quem produz é o GitHub: a execução roda o produzir.py UMA
        vez com a env FONTE_URL (o post é resolvido pelos espelhos
        públicos do X lá dentro). Se o post não puder ser lido ou
        não render post válido, o próprio produtor avisa aqui no
        Telegram — nada de esperar no vazio.

        modo_legenda é o jeito da legenda da FUNÇÃO BBB24H
        ("copiar", "video" ou "nova" — vem no fim da mensagem do
        dono, ex.: "fonte <link> copiar") e vai como input
        legenda_central no dispatch. Sem modo, a fábrica usa o
        padrão automático (post com vídeo → video, resto → nova).

        Com a fábrica DESLIGADA o GitHub não aceita o disparo — aí
        o bot avisa e não chama nada (ligar é o OPEN, decisão do
        dono). É a mesma filosofia do BUSCAR.

        EXCEÇÃO (regra do dono de 2026-12-10): link de post de
        uma das 5 PÁGINAS VIGIADAS da BBB24H (@centralreality,
        @choquei, @bbb, @RealitySocial e @HugoGloss) NÃO vai
        pra fábrica — vai pra função BBB24H
        (comando_fonte_central), que produz sem a fábrica
        estar ligada e com o vídeo INTACTO, no formato dela.
        (Antes só a Central caía nessa rota e link das outras
        4 páginas era produzido pela fábrica, narrado e
        pedindo OPEN — bug apontado na auditoria do Gemini
        em 2026-12-10.)"""
        url = (url or "").strip()
        if not url:
            self.bot.enviar_texto(
                chat_id, "🔗 Cola o link do post do X que eu mando "
                         "a fábrica produzir ele.")
            return
        m = RE_POST_X.search(url)
        if m and m.group(1).casefold() in CONTAS_BBB24H:
            self.comando_fonte_central(chat_id, url, modo_legenda)
            return
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status, estado = gh.estado_workflow()
        if status != 200 or estado is None:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui mandar o link pra fábrica: "
                         + erro_github(status))
            return
        if estado != "active":
            self.bot.enviar_texto(
                chat_id,
                "🔴 A fábrica tá DESLIGADA — com ela desligada, o "
                "GitHub não aceita produzir o post. Manda OPEN pra "
                "ligar e depois cola o link de novo.")
            return
        inputs = {"modo": "fonte", "tema": url}
        if modo_legenda in ("copiar", "video", "nova"):
            inputs["legenda_central"] = modo_legenda
        status, _ = gh.disparar(inputs)
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui mandar o link pra fábrica: "
                         + erro_github(status))
            return
        self.ultimo_resultado = ("post do X disparado na fábrica "
                                 f"do GitHub: {url}")
        detalhe_modo = {
            "copiar": "\n\nLegenda no modo copiar: o texto original "
                      "do post, sem reescrever.",
            "video": "\n\nLegenda no modo vídeo: sobre o que acontece "
                     "no vídeo do post.",
            "nova": "\n\nLegenda no modo nova: uma legenda nova sobre "
                    "o post.",
        }.get(modo_legenda or "", "")
        self.bot.enviar_texto(
            chat_id,
            "🔗 Recebi o link e mandei pra fábrica produzir esse "
            "post.\n\n"
            "Quando ficar pronto, o vídeo e a legenda chegam aqui, "
            "separados como sempre. Se o post não puder ser lido "
            "ou não render um post válido, a fábrica avisa aqui "
            "também." + detalhe_modo)

    # -- BBB24H: a função das páginas vigiadas (independente) -----

    def _disparar_bbb24h(self, gh: GitHubFabrica,
                         inputs: dict) -> int:
        """Dispara o workflow da vigia (a BBB24H) e devolve o
        status HTTP final. A BBB24H é pra ficar SEMPRE de pé:
        se o disparo voltar 422 (workflow desabilitado), o bot
        religa SÓ ELA — nunca a fábrica — e tenta de novo."""
        status, _ = gh.disparar_vigia(inputs)
        if status == 422:
            st_hab, _ = gh.habilitar_vigia()
            if st_hab == 204:
                status, _ = gh.disparar_vigia(inputs)
        return status

    def comando_fonte_central(self, chat_id: int, url: str,
                              modo_legenda: str | None = None) -> None:
        """Link de um post de uma das 5 PÁGINAS VIGIADAS
        (@centralreality, @choquei, @bbb, @RealitySocial ou
        @HugoGloss): vai pra função BBB24H (workflow_dispatch
        da vigia com o input url) — ela produz AQUELE post na
        hora, no formato dela, SEM a fábrica estar ligada. O
        bot NÃO pede OPEN pra esse caso (regra do dono de
        2026-12-10: "os post dessa página não precisa tá
        ligado o bot").
        O modo de legenda que o dono pediu no fim da mensagem
        ("copiar", "video" ou "nova") vai junto, no input
        legenda do disparo."""
        m = RE_POST_X.search(url or "")
        conta = m.group(1).casefold() if m else ""
        nome = NOMES_BBB24H.get(conta, "Central Reality")
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        inputs: dict = {"url": url}
        if modo_legenda in ("copiar", "video", "nova"):
            inputs["legenda"] = modo_legenda
        status = self._disparar_bbb24h(gh, inputs)
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui mandar o link pra função "
                         "BBB24H: " + erro_github(status))
            return
        self.ultimo_resultado = (f"post da {nome} disparado na "
                                 f"função BBB24H: {url}")
        detalhe_modo = {
            "copiar": "\n\nLegenda no modo copiar: o texto "
                      "original do post, sem reescrever.",
            "video": "\n\nLegenda no modo vídeo: compreendendo o "
                     "vídeo do post.",
            "nova": "\n\nLegenda no modo nova: uma legenda nova "
                    "compreendendo o post.",
        }.get(modo_legenda or "", "")
        self.bot.enviar_texto(
            chat_id,
            "📺 Recebi o link e mandei pra função BBB24H produzir "
            f"esse post da {nome}.\n\n"
            "Ela NÃO depende da fábrica estar ligada. Quando "
            "ficar pronto, chega aqui no formato dela: o alerta "
            "POST NOW, a mídia (Reel ou carrossel) e a legenda, "
            "tudo em mensagens separadas. Se o post não puder "
            "ser lido ou não render, a BBB24H avisa aqui também."
            + detalhe_modo)

    def comando_bbb24h(self, chat_id: int) -> None:
        """BBB24H (a palavra sozinha): dispara o modo ÚLTIMOS 5
        da função da Central — o workflow da vigia busca os 5
        posts mais recentes da página e produz os que ainda não
        foram entregues (já entregue não repete). Não precisa
        da fábrica ligada."""
        gh = self._github()
        if gh is None:
            self.bot.enviar_texto(chat_id, MSG_SEM_TOKEN_GITHUB)
            return
        status = self._disparar_bbb24h(gh, {"modo": "ultimos5"})
        if status != 204:
            self.bot.enviar_texto(
                chat_id, "❌ Não consegui acionar a BBB24H: "
                         + erro_github(status))
            return
        self.ultimo_resultado = ("modo ÚLTIMOS 5 da BBB24H "
                                 "disparado pelo bot")
        self.bot.enviar_texto(
            chat_id,
            "📺 BBB24H acionada! Mandei buscar os 5 posts mais "
            "recentes da Central Reality.\n\n"
            "Os que ainda não foram entregues chegam aqui um por "
            "um, no formato POST NOW (alerta, mídia e legenda "
            "separados). Post já entregue não repete — e não "
            "precisa da fábrica ligada pra isso.")


    # -- carrossel (MODO CARROSSEL: cartão + fotos, sem vídeo) --------

    def comando_carrossel(self, chat_id: int,
                          argumentos: list[str]) -> None:
        if not ler_config().get("GEMINI_KEY"):
            self.bot.enviar_texto(
                chat_id,
                "🔑 Ainda falta a chave do Gemini.\n\n"
                "Me manda a chave aqui nesta conversa (só o texto da "
                "chave) que eu gravo no servidor e apago a sua "
                "mensagem na hora. Depois é só pedir: carrossel.",
            )
            return
        if not self.trava.acquire(blocking=False):
            self.bot.enviar_texto(
                chat_id, "⏳ Já estou produzindo — espera esse "
                         "terminar.")
            return
        self.produzindo = True
        thread = threading.Thread(
            target=self._produzir_carrossel_e_entregar,
            args=(chat_id, argumentos),
            daemon=True,
        )
        thread.start()

    def _produzir_carrossel_e_entregar(self, chat_id: int,
                                       argumentos: list[str]) -> None:
        try:
            self.bot.enviar_texto(chat_id, "🖼️ Produzindo o carrossel… "
                                           "já te mando.")
            comando = [sys.executable, str(PRODUZIR_CARROSSEL),
                       *argumentos]
            try:
                processo = subprocess.run(
                    comando,
                    cwd=str(BASE),
                    capture_output=True,
                    text=True,
                    timeout=TIMEOUT_PRODUCAO_S,
                )
            except subprocess.TimeoutExpired:
                self.ultimo_resultado = ("carrossel estourou o tempo "
                                         "limite")
                self.bot.enviar_texto(
                    chat_id, "❌ A produção do carrossel passou do "
                             "tempo limite e foi interrompida.")
                return

            resultado = None
            for linha in (processo.stdout or "").splitlines():
                if linha.startswith("RESULTADO_JSON: "):
                    try:
                        resultado = json.loads(
                            linha[len("RESULTADO_JSON: "):])
                    except json.JSONDecodeError:
                        resultado = None

            if processo.returncode != 0 or resultado is None:
                mensagem = MENSAGENS_ERRO.get(
                    processo.returncode,
                    f"❌ A produção falhou (código {processo.returncode}).",
                )
                self.ultimo_resultado = (
                    f"falha no carrossel (código {processo.returncode})")
                self.bot.enviar_texto(chat_id, mensagem)
                return

            imagem1 = Path(resultado["imagem1"])
            imagem2 = Path(resultado["imagem2"])
            legenda_arquivo = Path(resultado["legenda_arquivo"])
            self.ultimo_resultado = (
                f"OK (carrossel) — {resultado.get('titulo', '?')} "
                f"({resultado.get('fonte', '?')})")

            # Entrega: primeiro a legenda completa como texto, depois
            # a imagem 1 (o cartão) e a imagem 2 (as fotos limpas).
            legenda = (resultado.get("legenda") or "").strip()
            if legenda:
                self.bot.enviar_texto(chat_id, legenda)
            if not self.bot.enviar_foto(chat_id, imagem1) \
                    or not self.bot.enviar_foto(chat_id, imagem2):
                self.bot.enviar_texto(
                    chat_id, "❌ O carrossel ficou pronto, mas o envio "
                             "das imagens falhou — elas continuam no "
                             "servidor (pasta saida/).")
                return

            # Produziu, entregou, apagou: o servidor não acumula nada.
            for arquivo in (imagem1, imagem2, legenda_arquivo):
                try:
                    arquivo.unlink(missing_ok=True)
                except OSError:
                    pass
            self.bot.enviar_texto(chat_id, "✅ Entregue e apagado do "
                                           "servidor.")
        finally:
            self.produzindo = False
            self.trava.release()

    # -- status ---------------------------------------------------------

    def comando_status(self, chat_id: int) -> None:
        config = ler_config()
        total_postados = 0
        ultimos: list[str] = []
        if POSTADOS_PATH.exists():
            linhas = [
                linha.strip()
                for linha in POSTADOS_PATH.read_text(
                    encoding="utf-8").splitlines()
                if linha.strip()
            ]
            total_postados = len(linhas)
            ultimos = linhas[-3:]
        descartes = 0
        if DESCARTES_PATH.exists():
            descartes = sum(
                1 for linha in DESCARTES_PATH.read_text(
                    encoding="utf-8").splitlines() if linha.strip())
        na_saida = []
        if SAIDA_DIR.exists():
            na_saida = [p.name for p in SAIDA_DIR.iterdir() if p.is_file()]
        ciclo = ""
        if ESTADO_FONTES_PATH.exists():
            try:
                estado = json.loads(
                    ESTADO_FONTES_PATH.read_text(encoding="utf-8"))
                ciclo = f"\nCiclo de fontes: {estado.get('total', 0)}/20 posts"
            except (json.JSONDecodeError, OSError):
                ciclo = ""
        texto = (
            "🏭 Oxente Fábrica — status (esta máquina)\n\n"
            f"Chave do Gemini: "
            f"{'configurada ✅' if config.get('GEMINI_KEY') else 'FALTA 🔑'}\n"
            f"Chave do GitHub (controle remoto): "
            f"{'configurada ✅' if config.get('GITHUB_TOKEN') else 'FALTA 🔑'}\n"
            f"Produzindo agora: {'sim ⏳' if self.produzindo else 'não'}\n"
            f"Último resultado: {self.ultimo_resultado}\n"
            f"Matérias já produzidas (postados.txt): {total_postados}"
            f"{ciclo}\n"
            f"Descartes na verificação: {descartes}\n"
            f"Arquivos esperando na saida/: "
            f"{', '.join(na_saida) if na_saida else 'nenhum'}"
        )
        if ultimos:
            texto += "\n\nÚltimas produzidas:\n" + "\n".join(
                f"• {titulo}" for titulo in ultimos)
        self.bot.enviar_texto(chat_id, texto)


AJUDA = (
    "🏭 Oxente Fábrica — comandos:\n\n"
    "CONTROLE DA FÁBRICA DO GITHUB:\n"
    "• OPEN — liga a fábrica (habilita e já dispara a produção)\n"
    "• OFF — desliga a fábrica (cancela o que estiver rodando e "
    "desabilita)\n"
    "• STATUS — diz se a fábrica do GitHub está ligada ou desligada\n"
    "• BUSCAR <tema> — a fábrica do GitHub produz UM post do tema e "
    "entrega aqui, ex.: BUSCAR fazenda (vale também /buscar <tema> "
    "ou tema: <tema>)\n"
    "• BBB24H — a função da Central Reality busca os 5 posts "
    "mais recentes da página e entrega os que ainda não saíram "
    "(não precisa da fábrica ligada)\n"
    "• link de um post do X — é só colar o link de um post do X "
    "que ele é produzido: o post sai com o texto e as fotos "
    "daquele post, e a fonte creditada é a conta que postou. "
    "Link de uma das páginas vigiadas (Central Reality, "
    "Choquei, Big Brother Brasil, Reality Social ou Hugo "
    "Gloss) vai pra função BBB24H (produz sem a fábrica estar "
    "ligada, no formato POST NOW); link de "
    "outra conta vai pra fábrica. No fim do link dá pra pedir "
    "o jeito da legenda: copiar (o texto original do post, sem "
    "reescrever), video (a legenda conta o que acontece no "
    "vídeo do post) ou nova (uma legenda nova sobre o post) — "
    "sem nada, o jeito é automático: vídeo vira video, o resto "
    "vira nova\n"
    "• ACESSOS — lista quem pode usar o bot (só o dono); "
    "ADD ID <numero> [nome] libera uma pessoa na hora; "
    "TIRAR ID <numero> revoga (o ID do dono nunca sai); "
    "REINICIAR reinicia o bot na hora\n"
    "• FONTES — lista as fontes da fábrica (ativas e "
    "pausadas)\n"
    "• ADD FONTE <nome> <link> — adiciona uma fonte nova: o "
    "link pode ser o do site (eu descubro o RSS) ou o direto "
    "do feed\n"
    "• TIRAR FONTE <nome> — pausa uma fonte\n"
    "• CRIAR POST <assunto> — a fábrica produz UM Reel sob "
    "demanda do assunto; mandando 1 ou 2 fotos junto (ou logo "
    "antes), ela monta com as suas fotos\n"
    "• CRIAR CARROSSEL <assunto> — igual ao CRIAR POST, mas "
    "sai o Carrossel (cartão + fotos) + legenda\n"
    "• foto com a legenda LOGO ANUNCIANTE — grava a logo do "
    "anunciante na faixa da capa dos próximos posts; TIRAR "
    "ANUNCIANTE volta pro texto 'SUA LOGO AQUI'\n"
    "• ZERAR — apaga a memória da fábrica (é ela que impede "
    "assunto repetido) e limpa a fila da BBB24H junto: o bot "
    "mostra quantos eventos e quantos posts da fila seriam "
    "apagados, pede a confirmação ZERAR SIM e desliga a fábrica "
    "junto\n\n"
    "PRODUÇÃO AQUI NESTA MÁQUINA:\n"
    "• gera aí — produz o Reel da matéria mais fresca\n"
    "• /gera <tema> (ou só o tema) — produz sobre um assunto, "
    "ex.: /gera bbb\n"
    "• link da matéria — produz a partir daquela página\n"
    "• carrossel — produz o Carrossel (cartão + fotos) da matéria "
    "fresca com foto forte\n"
    "• carrossel <tema> ou carrossel <link> — carrossel sobre o "
    "assunto/da matéria\n"
    "• /status — como anda a produção desta máquina\n"
    "• /ajuda — esta ajuda\n\n"
    "A legenda chega em texto logo antes do vídeo (ou das imagens "
    "do carrossel). Depois da entrega, os arquivos são apagados do "
    "servidor."
)


def descobrir_feed_site(url: str) -> str | None:
    """Descobre o feed RSS/Atom de um site (pro ADD FONTE): se a
    própria URL já for um feed, devolve ela; senão lê a página e
    procura a tag <link rel="alternate"
    type="application/rss+xml"> (ou atom). Sem feed, None."""
    try:
        r = subprocess.run(["curl", "-sSL", "--max-time", "25", url],
                           capture_output=True, timeout=35)
        html = (r.stdout or b"").decode("utf-8", "ignore")
    except Exception:
        return None
    if not html:
        return None
    inicio = html.lstrip()[:300].lower()
    if "<rss" in inicio or "<feed" in inicio:
        return url
    m = re.search(
        r'<link[^>]+type=["\']application/(?:rss|atom)\+xml["\'][^>]*>',
        html, re.I)
    if m:
        h = re.search(r'href=["\']([^"\']+)["\']', m.group(0), re.I)
        if h:
            from urllib.parse import urljoin
            return urljoin(url, h.group(1))
    return None


def baixar_midia_telegram(bot: BotTelegram, mensagem: dict
                          ) -> bytes | None:
    """Baixa a mídia de uma mensagem do dono: a maior versão da
    foto, ou o documento quando ele é imagem (PNG/JPG — é assim
    que um PNG de verdade chega, sem o Telegram recomprimir).
    Devolve os bytes ou None."""
    file_id = None
    fotos = mensagem.get("photo") or []
    if fotos:
        file_id = fotos[-1].get("file_id")
    doc = mensagem.get("document") or {}
    if doc and (str(doc.get("mime_type") or "").startswith("image/")
                or str(doc.get("file_name") or "").lower().endswith(
                    (".png", ".jpg", ".jpeg"))):
        file_id = doc.get("file_id") or file_id
    if not file_id:
        return None
    info = bot.chamar("getFile", file_id=file_id)
    if not info or not info.get("file_path"):
        return None
    token = (ler_config().get("BOT_TOKEN") or "").strip()
    if not token:
        return None
    url = ("https://api.telegram.org/file/bot" + token + "/"
           + str(info["file_path"]))
    try:
        r = subprocess.run(["curl", "-sS", "--max-time", "60", url],
                           capture_output=True, timeout=75)
        if r.returncode == 0 and r.stdout:
            return r.stdout
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Roteamento das mensagens
# ---------------------------------------------------------------------------

RE_POST_X = re.compile(
    r"(?:https?://)?(?:www\.)?(?:x\.com|twitter\.com)/"
    r"([A-Za-z0-9_]+)/status/(\d+)", re.I)


def url_post_x(texto: str) -> str | None:
    """Se o texto CONTÉM o link de um post do X (x.com ou
    twitter.com, com ou sem texto em volta), devolve o link LIMPO
    — sempre https://x.com/<conta>/status/<id>, sem os parâmetros
    de tracking (?a=..., &s=...) que o app do X cola no link.
    Sem link de post no texto, devolve None."""
    m = RE_POST_X.search(texto or "")
    if not m:
        return None
    return f"https://x.com/{m.group(1)}/status/{m.group(2)}"


def interpretar(texto: str) -> tuple[str, list[str]]:
    """Devolve (ação, argumentos do produtor).

    ações: 'tema' | 'tema_vazio' | 'gera' | 'carrossel' | 'status' |
    'open' | 'off' | 'status_remoto' | 'zerar' | 'zerar_sim' |
    'bbb24h' | 'fonte' | 'ajuda' | 'start' | 'chave' | 'ignorar'
    BBB24H (palavra sozinha, qualquer caixa) aciona o modo
    ÚLTIMOS 5 da função da Central Reality.
    OPEN/OFF/STATUS (palavra sozinha, qualquer caixa) são o controle
    remoto da fábrica do GitHub. /status continua sendo o resumo
    DESTA máquina; o STATUS sem barra é o do GitHub.
    ZERAR (palavra sozinha) é o passo 1 do apagamento da memória;
    a confirmação exata "ZERAR SIM" é o passo 2 que executa.
    O comando de pesquisa por tema é o BUSCAR (estilo OPEN/OFF do
    dono): "BUSCAR <tema>". Também aceita /buscar <tema>,
    /tema <tema> e "tema: <tema>". Em 'tema', os argumentos são
    [tema]; em 'tema_vazio', o comando veio sem o assunto.
    Mensagem contendo o link de um post do X é a ação 'fonte',
    com o link LIMPO (sem tracking) em [url] — essa checagem vem
    antes da rota genérica de link (que é produção local), porque
    post do X quem produz é a fábrica do GitHub. Se a mensagem
    terminar com copiar, video ou nova, o modo de legenda da
    BBB24H vai em [modo] (ex.: "fonte <link> copiar").
    Texto solto do dono (com a chave já configurada) é tratado como
    tema; sem a chave, texto solto é a própria chave (ver main).
    """
    limpo = (texto or "").strip()
    minusculo = limpo.casefold()
    if minusculo.startswith("/start"):
        return "start", []
    if minusculo in ("open", "/open"):
        return "open", []
    if minusculo in ("off", "/off"):
        return "off", []
    if minusculo in ("zerar sim", "/zerar sim"):
        return "zerar_sim", []
    if minusculo in ("zerar", "/zerar"):
        return "zerar", []
    if minusculo in ("bbb24h", "/bbb24h"):
        return "bbb24h", []
    if minusculo == "status":
        return "status_remoto", []
    if minusculo.startswith("/status"):
        return "status", []
    if minusculo.startswith("/ajuda") or minusculo.startswith("/help"):
        return "ajuda", []
    link_x = url_post_x(limpo)
    if link_x:
        # BBB24H: o modo de legenda pode vir no fim da mensagem —
        # "fonte <link> copiar" (texto original), "video" (a legenda
        # conta o que acontece no vídeo) ou "nova" (legenda nova).
        # Sem nada, o padrão automático (vídeo → video, resto → nova).
        modo = None
        for palavra in ("copiar", "video", "nova"):
            if re.search(r"\b" + palavra + r"\s*$", limpo, re.I):
                modo = palavra
                break
        return "fonte", [link_x] + ([modo] if modo else [])
    if minusculo.startswith("http://") or minusculo.startswith("https://"):
        return "gera", ["--url", limpo.split()[0]]
    if minusculo in ("acessos", "/acessos"):
        return "acessos", []
    if minusculo in ("reiniciar", "/reiniciar"):
        return "reiniciar", []
    if minusculo.startswith("add id "):
        resto = limpo[len("add id "):].strip()
        partes = resto.split(" ", 1)
        if partes and partes[0].lstrip("-").isdigit():
            return "add_id", [partes[0],
                              partes[1].strip()
                              if len(partes) > 1 else ""]
        return "add_id_invalido", []
    if minusculo.startswith("tirar id "):
        numero = limpo[len("tirar id "):].strip()
        if numero.lstrip("-").isdigit():
            return "tirar_id", [numero]
        return "tirar_id_invalido", []
    if minusculo in ("fontes", "/fontes"):
        return "fontes", []
    if minusculo.startswith("add fonte "):
        resto = limpo[len("add fonte "):].strip()
        partes = resto.rsplit(" ", 1)
        if len(partes) == 2 and partes[1].startswith("http"):
            return "add_fonte", [partes[0].strip(),
                                 partes[1].strip()]
        return "add_fonte_invalido", []
    if minusculo.startswith("tirar fonte "):
        nome_f = limpo[len("tirar fonte "):].strip()
        return ("tirar_fonte", [nome_f]) if nome_f else ("ignorar", [])
    if minusculo in ("tirar anunciante", "/tirar anunciante"):
        return "tirar_anunciante", []
    if minusculo in ("logo anunciante", "/logo anunciante"):
        return "logo_sem_foto", []
    if minusculo.startswith("criar carrossel "):
        return "criar_carrossel", [
            limpo[len("criar carrossel "):].strip()]
    if minusculo.startswith("criar post "):
        return "criar_post", [limpo[len("criar post "):].strip()]
    if minusculo in ("criar carrossel", "criar post"):
        return "criar_vazio", []
    # BUSCAR <tema> — a forma oficial de pesquisar por tema.
    if minusculo == "buscar" or minusculo.startswith("buscar "):
        resto = limpo[len("buscar"):].strip()
        return ("tema", [resto]) if resto else ("tema_vazio", [])
    if minusculo.startswith("/buscar"):
        resto = limpo[len("/buscar"):].strip()
        return ("tema", [resto]) if resto else ("tema_vazio", [])
    if minusculo.startswith("/tema"):
        resto = limpo[len("/tema"):].strip()
        return ("tema", [resto]) if resto else ("tema_vazio", [])
    if minusculo.startswith("tema:"):
        resto = limpo[len("tema:"):].strip()
        return ("tema", [resto]) if resto else ("tema_vazio", [])
    if minusculo.startswith("/gera"):
        resto = limpo[len("/gera"):].strip()
        if resto.startswith("http"):
            return "gera", ["--url", resto.split()[0]]
        return ("gera", ["--tema", resto]) if resto else ("gera", [])
    if minusculo.startswith("/carrossel"):
        resto = limpo[len("/carrossel"):].strip()
        if resto.startswith("http"):
            return "carrossel", ["--url", resto.split()[0]]
        return (("carrossel", ["--tema", resto]) if resto
                else ("carrossel", []))
    if minusculo == "carrossel":
        return "carrossel", []
    if minusculo.startswith("carrossel "):
        resto = limpo[len("carrossel "):].strip()
        if resto.startswith("http"):
            return "carrossel", ["--url", resto.split()[0]]
        return (("carrossel", ["--tema", resto]) if resto
                else ("carrossel", []))
    if minusculo in ("gera aí", "gera ai", "gera", "gerar", "gera um",
                     "gera um aí", "gera um ai"):
        return "gera", []
    if limpo:
        return "gera", ["--tema", limpo]
    return "ignorar", []


def processar_mensagem(bot: BotTelegram, fabrica: Fabrica,
                       mensagem: dict) -> None:
    chat = mensagem.get("chat") or {}
    chat_id = chat.get("id")
    texto = mensagem.get("text") or ""
    if chat_id is None:
        return

    dono = ler_dono() or DONO_FIXO
    if dono is None:
        # Modo de instalação: o primeiro /start vira o dono.
        if texto.strip().casefold().startswith("/start"):
            salvar_dono(int(chat_id))
            bot.enviar_texto(
                int(chat_id),
                "👋 Pronto! Você é o dono desta fábrica — só obedeço "
                "você a partir de agora.\n\n" + AJUDA,
            )
            if not ler_config().get("GEMINI_KEY"):
                bot.enviar_texto(
                    int(chat_id),
                    "🔑 Falta a chave do Gemini: me manda a chave aqui "
                    "nesta conversa que eu gravo no servidor e apago "
                    "a mensagem na hora.",
                )
        return

    chat_id = int(chat_id)
    eh_dono = chat_id == int(dono)
    if not eh_dono and not fabrica.eh_autorizado(chat_id):
        # ID desconhecido: responde com o PRÓPRIO código, pra
        # pessoa mandar pro dono e ele liberar com ADD ID, se
        # quiser (pedido do dono, 2026-12-10).
        bot.enviar_texto(
            chat_id,
            "Acesso restrito. Envie este código para o "
            f"administrador liberar seu acesso: {chat_id}")
        return

    # Chave do GitHub (controle remoto): mensagem começando com
    # github_pat_ ou ghp_ É a chave — grava no config.env, APAGA a
    # mensagem na hora e confirma. Esta checagem vem ANTES de tudo
    # (inclusive da entrada da chave do Gemini): a chave nunca pode
    # ser tratada como tema nem cair em log.
    texto_limpo = texto.strip()
    if eh_dono and texto_limpo.startswith(("github_pat_", "ghp_")):
        salvar_github_token(texto_limpo.split()[0])
        bot.apagar_mensagem(chat_id, mensagem.get("message_id", 0))
        bot.enviar_texto(
            chat_id,
            "🔑 Chave do GitHub gravada no servidor e sua mensagem "
            "apagada. Agora é só mandar: OPEN, OFF, STATUS ou "
            "BUSCAR <tema>.",
        )
        return

    # Foto/documento do dono: a legenda da foto é o comando —
    # LOGO ANUNCIANTE grava a logo do anunciante no repo e
    # CRIAR POST/CARROSSEL com a legenda usa a foto dele na
    # montagem. Foto SEM legenda fica guardada por 10 min: o
    # CRIAR em texto logo em seguida usa as fotos guardadas
    # (é assim que um álbum de 2 fotos funciona).
    if mensagem.get("photo") or mensagem.get("document"):
        bruto = baixar_midia_telegram(bot, mensagem)
        if bruto is None:
            bot.enviar_texto(
                chat_id, "📷 Não consegui baixar essa foto — "
                         "tenta de novo.")
            return
        legenda = (mensagem.get("caption") or "").strip()
        if legenda.casefold() == "logo anunciante":
            fabrica.comando_logo_anunciante(chat_id, bruto)
            return
        acao_foto, args_foto = interpretar(legenda)
        if acao_foto in ("criar_post", "criar_carrossel") \
                and args_foto:
            fabrica.comando_criar(
                chat_id,
                "post" if acao_foto == "criar_post" else "carrossel",
                args_foto[0], [bruto])
            return
        fabrica.guardar_foto(chat_id, bruto)
        return

    acao, argumentos = interpretar(texto)

    # Sem a chave do Gemini, um texto solto do dono PODE ser a
    # chave — mas só entra se tiver a cara dela: a chave do
    # Gemini (Google AI Studio) começa com "AIza". Fora desse
    # formato o bot NÃO salva nada e NÃO apaga a mensagem:
    # pede pra conferir (auditoria do Gemini: uma frase
    # qualquer sem espaços não pode virar "chave" por engano
    # e travar a fábrica com lixo gravado no config).
    if eh_dono and not ler_config().get("GEMINI_KEY") and acao == "gera" \
            and argumentos[:1] == ["--tema"]:
        candidata = texto_limpo.split()[0] if texto_limpo else ""
        if candidata.startswith("AIza") and len(candidata) >= 20:
            salvar_gemini_key(candidata)
            bot.apagar_mensagem(chat_id, mensagem.get("message_id", 0))
            bot.enviar_texto(
                chat_id,
                "🔑 Chave gravada no servidor e sua mensagem apagada. "
                "Pode pedir: gera aí.",
            )
            return
        bot.enviar_texto(
            chat_id,
            "🔑 Isso aí não parece a chave do Gemini — a chave de "
            "lá começa com \"AIza\". Confere a chave e me manda "
            "de novo, só o texto dela, que eu gravo no servidor "
            "e apago a mensagem na hora.")
        return

    if acao == "start":
        bot.enviar_texto(chat_id, "👋 Fábrica ligada. " + AJUDA)
    elif acao == "ajuda":
        bot.enviar_texto(chat_id, AJUDA)
    elif acao == "open":
        fabrica.comando_open(chat_id)
    elif acao == "off":
        fabrica.comando_off(chat_id)
    elif acao == "zerar":
        fabrica.comando_zerar(chat_id)
    elif acao == "zerar_sim":
        fabrica.comando_zerar_confirmar(chat_id)
    elif acao == "bbb24h":
        fabrica.comando_bbb24h(chat_id)
    elif acao == "status_remoto":
        fabrica.comando_status_remoto(chat_id)
    elif acao == "status":
        fabrica.comando_status(chat_id)
    elif acao == "tema":
        fabrica.comando_buscar(chat_id, argumentos[0] if argumentos
                               else "")
    elif acao == "fonte":
        fabrica.comando_fonte(chat_id, argumentos[0] if argumentos
                              else "",
                              argumentos[1] if len(argumentos) > 1
                              else None)
    elif acao == "tema_vazio":
        bot.enviar_texto(
            chat_id, "🔍 Manda o tema junto, assim: BUSCAR fazenda")
    elif acao == "gera":
        fabrica.comando_gera(chat_id, argumentos)
    elif acao == "carrossel":
        fabrica.comando_carrossel(chat_id, argumentos)
    elif acao == "acessos":
        fabrica.comando_acessos(chat_id)
    elif acao == "reiniciar":
        fabrica.comando_reiniciar(chat_id)
    elif acao == "add_id":
        fabrica.comando_add_id(
            chat_id, argumentos[0],
            argumentos[1] if len(argumentos) > 1 else "")
    elif acao == "add_id_invalido":
        bot.enviar_texto(
            chat_id, "🔑 Assim: ADD ID <numero> [nome] — ex.: "
                     "ADD ID 123456789 Maria")
    elif acao == "tirar_id":
        fabrica.comando_tirar_id(
            chat_id, argumentos[0] if argumentos else "")
    elif acao == "tirar_id_invalido":
        bot.enviar_texto(chat_id, "🔑 Assim: TIRAR ID <numero>")
    elif acao == "fontes":
        fabrica.comando_fontes(chat_id)
    elif acao == "add_fonte":
        fabrica.comando_add_fonte(chat_id, argumentos[0],
                                  argumentos[1])
    elif acao == "add_fonte_invalido":
        bot.enviar_texto(
            chat_id, "📰 Assim: ADD FONTE <nome> <link do site "
                     "ou do feed RSS> — ex.: ADD FONTE Choquei "
                     "https://choquei.com")
    elif acao == "tirar_fonte":
        fabrica.comando_tirar_fonte(
            chat_id, argumentos[0] if argumentos else "")
    elif acao == "tirar_anunciante":
        fabrica.comando_tirar_anunciante(chat_id)
    elif acao == "logo_sem_foto":
        bot.enviar_texto(
            chat_id, "🖼️ Manda a FOTO do anunciante com a "
                     "legenda LOGO ANUNCIANTE que eu gravo ela "
                     "no lugar do 'SUA LOGO AQUI'.")
    elif acao == "criar_post":
        fabrica.comando_criar(
            chat_id, "post", argumentos[0] if argumentos else "",
            fabrica.fotos_guardadas())
    elif acao == "criar_carrossel":
        fabrica.comando_criar(
            chat_id, "carrossel",
            argumentos[0] if argumentos else "",
            fabrica.fotos_guardadas())
    elif acao == "criar_vazio":
        bot.enviar_texto(
            chat_id, "✍️ Manda o assunto junto, assim: CRIAR "
                     "POST gkay bbb ou CRIAR CARROSSEL gkay bbb")
    # 'ignorar': mensagem sem texto útil (sticker, foto etc.)


# ---------------------------------------------------------------------------
# Loop principal (long polling)
# ---------------------------------------------------------------------------

def ler_offset() -> int:
    try:
        return int(OFFSET_PATH.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0


def salvar_offset(offset: int) -> None:
    try:
        OFFSET_PATH.write_text(str(offset), encoding="utf-8")
    except OSError:
        pass


def main() -> int:
    config = ler_config()
    token = config.get("BOT_TOKEN", "")
    if not token:
        print("[bot] BOT_TOKEN vazio no config.env — preencha e "
              "reinicie o serviço.", flush=True)
        return 2

    bot = BotTelegram(token)
    fabrica = Fabrica(bot)
    offset = ler_offset()
    print("[bot] Oxente Fábrica no ar (long polling).", flush=True)
    if ler_dono() is None:
        print("[bot] MODO DE INSTALAÇÃO: esperando o /start do dono.",
              flush=True)

    while True:
        # Long polling: a API segura a resposta por até 50s; o HTTP
        # espera 70s. Sem atualizações, o result vem [] e o loop
        # volta a esperar.
        atualizacoes = bot.chamar(
            "getUpdates", http_timeout=70, via_get=True,
            offset=offset, timeout=50)
        if atualizacoes is None:
            time.sleep(5)
            continue
        for atualizacao in atualizacoes:
            offset = max(offset, int(atualizacao.get("update_id", 0)) + 1)
            salvar_offset(offset)
            mensagem = atualizacao.get("message") or {}
            try:
                processar_mensagem(bot, fabrica, mensagem)
            except Exception as exc:  # uma mensagem ruim não derruba o bot
                print(f"[bot] erro processando mensagem: "
                      f"{bot._limpar(type(exc).__name__)}", flush=True)
        # loop de long polling: sem atualizações, volta a esperar


if __name__ == "__main__":
    sys.exit(main())
