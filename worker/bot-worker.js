// Bot Oxente Visse — versão NUVEM (Cloudflare Worker + webhook do
// Telegram). Porta fiel do bot.py (a ponte local): os mesmos
// comandos e as mesmas respostas, mas rodando 100% na nuvem —
// sem máquina ligada, sem celular, sem long polling.
// Segredos (Worker secrets, gravados pelo deploy):
//   TELEGRAM_BOT_TOKEN — o token do @Oxentevissebot
//   GITHUB_TOKEN       — o token "Bot Oxente" (Actions + Contents
//                        + Secrets, só no repo fabrica-oxente)
// Estado que o bot.py guardava na memória vive no repo:
//   autorizados.json — quem pode usar o bot
//   bot_estado.json  — ZERAR pendente + fotos guardadas (10 min)

const DONO_FIXO = 5020739718;

// ACHADINHO LIGADO/DESLIGADO (pedido dele, 2026-12-11):
// DESLIGADO por padrão por enquanto — o comando, a
// detecção automática (link/código da Shopee) e
// qualquer disparo ficam barrados na porta, com
// aviso pra ele, e TODO o código do fluxo segue
// intacto. Pra religar: trocar pra true e republicar
// o Worker (o deploy é automático no push).
const ACHADINHO_ATIVO = false;
const MSG_ACHADINHO_OFF = "🛍️ O ACHADINHO tá "
  + "desligado por enquanto, amor — quando você "
  + "quiser usar de novo, me fala que eu ligo "
  + "na hora.";
const REPO = "claudiorangelsilvasantos-hue/fabrica-oxente";
const WF_FABRICA = "fabrica.yml";
const WF_VIGIA = "vigia.yml";
const WF_SOBDEMANDA = "sob-demanda.yml";
const POSTED_VAZIO = '{"eventos":[]}';
const FILA_VAZIA = '{"fila":[]}';
const ZERAR_VALIDADE_S = 300;
const CONTAS_BBB24H = new Set([
  "centralreality", "choquei", "bbb", "realitysocial", "hugogloss",
]);
const NOMES_BBB24H = {
  centralreality: "Central Reality",
  choquei: "Choquei",
  bbb: "Big Brother Brasil",
  realitysocial: "Reality Social",
  hugogloss: "Hugo Gloss",
};

// TELA INICIAL POR CARGO (2026-12-11): cada um só vê o
// que o cargo dele pode usar — o que ele não pode, nem
// aparece. O texto é montado das seções conforme o
// cargo da sessão.
function ajudaPara(cargo) {
  const partes = [];
  partes.push("🏭 FÁBRICA OXENTE VISSE — TELA INICIAL\n\n"
    + `Seu cargo: ${cargo}. Só aparece aqui o que o seu `
    + "cargo pode usar. Quase tudo funciona com a fábrica "
    + "DESLIGADA (vai pelo sob demanda); o que é do piloto "
    + "automático tá marcado.");
  let fab = "\n\n🟢 FÁBRICA (piloto automático)"
    + "\n• OPEN — liga a fábrica e já dispara a produção, post atrás de post (precisa estar OFF pra ligar)"
    + "\n• OFF — desliga: cancela o que tá rodando e desativa";
  if (temCargo(cargo, "CO-CEO")) {
    fab += "\n• STATUS — situação da fábrica + 📊 métricas: produzidos hoje, 7 e 30 dias e total; ✅ postados, ❌ descartados e ⏳ pendentes; quem mais postou; top fontes e tipos";
  }
  partes.push(fab);
  if (temCargo(cargo, "ADMINISTRADOR")) {
    partes.push("\n\n🔎 BUSCAR (fábrica OFF ok)"
      + "\n• BUSCAR <tema> — produz UM post do tema na hora. Vale também /buscar <tema>, tema: <tema> e /tema <tema>");
    partes.push("\n\n✍️ CRIAR SOB DEMANDA (fábrica OFF ok)"
      + "\n• CRIAR POST <assunto> — um Reel do assunto: acha nos feeds ou cria livre com o contexto fresco da web"
      + "\n• CRIAR CARROSSEL <assunto> — igual, mas sai o carrossel (cartão + fotos)"
      + "\n• GERAR <n> POSTS — um lote de N posts do ciclo normal na hora (1 a 10), mesmo com a fábrica OFF; roda avulso e NÃO liga a fábrica"
      + "\n• ACHADINHO — desligado por enquanto (me fala que eu ligo de novo)"
      + "\n• Com 1 ou 2 fotos junto (ou mandadas até 10 min antes): monta com as suas fotos"
      + "\n• Com 1 vídeo junto (ou até 10 min antes): as cenas são os cortes dele, com narração"
      + "\n• Com as palavras \"som original\" ou \"clipe\" no assunto + vídeo: o vídeo vai intacto no template, com o áudio original dele"
      + "\n• Com \"sem narração\" no assunto + sua mídia: SEM locução — com vídeo, ele vai intacto com o áudio original; com fotos, o template sai MUDO (pronto pra você pôr a música que quiser)"
      + "\n• Com \"com narração\" no assunto + sua mídia: o padrão da casa, com locução e o fechamento falado (sem escrever nada, também sai com narração)"
      + "\n• TÍTULO <texto> + vídeo PRONTO (na legenda do vídeo ou logo antes/depois dele): montagem DIRETA no template — o vídeo vai intacto, com o áudio original e SEM narração; o título vira a chamada do post");
    partes.push("\n\n🎬 JUNTAR (fábrica OFF ok)"
      + "\n• Manda 2 vídeos um atrás do outro e depois manda: JUNTAR"
      + "\n• Ou responde um vídeo com outro vídeo com a legenda JUNTAR"
      + "\nSai um vídeo só, sempre vertical 1080x1920 (cada vídeo até 20 MB)");
    partes.push("\n\n🔗 LINKS QUE VIRAM POST (fábrica OFF ok)"
      + "\n• Link de post do X: é só colar que eu produzo aquele post. No fim do link dá pra pedir o jeito da legenda: copiar (o texto original), video (a legenda conta o vídeo) ou nova (legenda nova). Sem nada, o jeito é automático"
      + "\n• Link das páginas vigiadas (Central Reality, Choquei, Big Brother Brasil, Reality Social, Hugo Gloss) vai pra função BBB24H"
      + "\n• Link de Reel do Instagram ou de vídeo do TikTok com a palavra video no fim: entra na mesma produção");
    partes.push("\n\n📺 BBB24H (não precisa da fábrica)"
      + "\n• BBB24H — traz os 5 posts de BBB e A Fazenda mais recentes das páginas vigiadas que ainda não saíram. A vigia também entrega sozinha, no formato POST NOW, quando sai post novo");
  }
  if (temCargo(cargo, "CO-CEO")) {
    partes.push("\n\n📰 FONTES"
      + "\n• FONTES — lista as fontes (ativas ✅ e pausadas ⏸️)"
      + "\n• ADD FONTE <nome> <link> — adiciona uma fonte nova (o link pode ser o do site ou o do feed RSS)"
      + "\n• TIRAR FONTE <nome> — pausa uma fonte"
      + "\n• ATIVAR FONTE <nome> — reativa uma fonte pausada"
      + "\n• REMOVER FONTE <nome> — exclui a fonte do cadastro (EXCLUIR FONTE vale também)");
    partes.push("\n\n🖼️ ANUNCIANTE"
      + "\n• Foto com a legenda LOGO ANUNCIANTE — grava a logo do anunciante na faixa da capa dos posts"
      + "\n• TIRAR ANUNCIANTE — volta pro texto \"SUA LOGO AQUI\"");
  }
  if (temCargo(cargo, "ADMINISTRADOR")) {
    partes.push("\n\n✅ BOTÕES DOS POSTS"
      + "\nTodo post pronto chega com os botões ✅ Postado e ❌ Descartado embaixo da legenda: toca que fica registrado quem marcou (nome e @), e dá pra desfazer se tocar sem querer"
      + "\nOs botões ✂️ Mais curta / 📜 Mais longa refazem o post (texto + vídeo) na versão escolhida — vale pra todo mundo com a sessão aberta");
  }
  if (cargo === "AGENTE" || cargo === "ADMINISTRADOR") {
    partes.push("\n\n💰 CARTEIRA (R$ 0,50 por post)"
      + "\n• Cada post que você marca ✅ Postado soma R$ 0,50 na sua carteira da semana — o mesmo post não conta 2x, e desfazer/descartar tira o crédito"
      + "\n• CARTEIRA — quantos posts você fez na semana e quanto acumulou"
      + "\n• PIX <sua chave> — cadastra ou troca sua chave Pix (a mensagem é apagada na hora). O pagamento é manual, via Pix, toda segunda-feira, pelo CEO"
      + "\n• Os botões ✅ Postado / ❌ Descartado e ✂️ Mais curta / 📜 Mais longa dos posts também valem pra você");
  }
  if (cargo === "CEO") {
    partes.push("\n\n💸 PAGAMENTOS DA SEMANA (só o CEO)"
      + "\n• PAGAMENTOS — quem marcou posts como postados na semana (AGENTE e ADMINISTRADOR ganham R$ 0,50 por post), quantos posts, quanto cada um recebe e a chave Pix cadastrada"
      + "\n• Na própria tela, o botão de marcar a semana como paga zera os contadores — o registro fica salvo no histórico de cada carteira e na auditoria"
      + "\n• Pro CO-CEO, a tela libera nas mesmas condições da auditoria (+3 dias sem o CEO, ou com a senha dele)");
  }
  if (cargo === "CEO") {
    partes.push("\n\n🔑 ACESSOS E SENHAS (só o CEO)"
      + "\n• ACESSOS — quem já entrou, os cargos e quais senhas estão definidas"
      + "\n• DEFINIR SENHA <CARGO> <número> — cria/troca a senha de um cargo (CEO, CO-CEO, ADMINISTRADOR, AGENTE); a mensagem é apagada na hora e a senha fica guardada como código, nunca escrita"
      + "\n• CRIAR SENHA <CARGO> <número> — senha PESSOAL, de uma pessoa só: no primeiro uso ela se vincula ao ID de quem digitou e ninguém mais entra com ela"
      + "\n• REMOVER SENHA PESSOAL <número> — apaga uma senha pessoal"
      + "\n• DESATIVAR CARGO <CARGO> / ATIVAR CARGO <CARGO> — pausa/retoma um cargo inteiro (o CEO nunca desativa)"
      + "\n• DESATIVAR ACESSO <id> / ATIVAR ACESSO <id> — pausa/retoma uma pessoa pelo ID (o dono nunca desativa)"
      + "\n• Quem digita a senha de um cargo entra com ele de qualquer aparelho; a senha do CEO, a qualquer momento, dá posse total na hora"
      + "\n• Colar uma chave do GitHub (github_pat_...) aqui: eu apago a mensagem na hora — a chave mora no Secret do repositório");
    partes.push("\n\n📋 AUDITORIA (só o CEO)"
      + "\n• AUDITORIA — tudo que cada um pediu/fez no bot: seleção por usuário, períodos (Hoje, Ontem, 7/30/90 dias), resumo de posts pedidos e o histórico detalhado, com paginação"
      + "\n• AUDITORIA <nome ou id> — já abre filtrado naquela pessoa"
      + "\n• Pro CO-CEO, a auditoria libera se o CEO ficar +3 dias sem entrar (ou a qualquer momento com a senha do CEO)");
  }
  if (cargo === "CO-CEO") {
    partes.push("\n\n📋 AUDITORIA"
      + "\n• AUDITORIA — libera pra você se o CEO ficar +3 dias sem entrar no bot (ou a qualquer momento entrando com a senha dele)");
  }
  if (temCargo(cargo, "CO-CEO")) {
    partes.push("\n\n🧹 MEMÓRIA"
      + "\n• DESTRAVAR — tenta limpar as execuções presas na fila da fábrica (as cascas fantasmas)"
      + "\n• ZERAR — mostra quantos eventos e posts da fila seriam apagados; ZERAR SIM confirma: apaga a memória anti-repetição e a fila da BBB24H, e desliga a fábrica junto"
      + "\n• REINICIAR — na nuvem não precisa: o bot acorda sozinho a cada mensagem");
  }
  let outros = "\n\nℹ️ OUTROS"
    + "\n• SAIR — encerra sua sessão (o bot volta a pedir a senha)"
    + "\n• MENU, INICIO, AJUDA, COMANDOS ou /start — mostram esta tela"
    + "\n• A sessão cai toda noite às 23:59: no dia seguinte, digita a senha de novo";
  if (temCargo(cargo, "ADMINISTRADOR")) {
    outros += "\n• /status — como anda o bot na nuvem"
      + "\n• Foto ou vídeo sem legenda: fica guardado por 10 min pro próximo CRIAR";
  }
  partes.push(outros);
  return partes.join("");
}

const MSG_SEM_TOKEN_NUVEM = (
  "🔑 A chave do GitHub não está configurada nos segredos do " +
  "bot da nuvem — sem ela eu não consigo comandar a fábrica."
);

const MSG_SEM_PERMISSAO_CONTENTS = (
  "🔑 A chave do GitHub que eu tenho não tem a permissão " +
  "\"Contents: Read and write\" — sem ela eu consigo ligar e " +
  "desligar a fábrica, mas NÃO consigo apagar a memória dela."
);

// ----------------------------------------------------------------
// Utilidades
// ----------------------------------------------------------------

function erroGithub(status) {
  if (status === 401) return "o GitHub não aceitou a chave (401) — ela pode ter expirado ou sido revogada.";
  if (status === 403) return "o GitHub recusou por permissão (403) — a chave precisa da permissão Actions (Read and write) só no repositório fabrica-oxente.";
  if (status === 404) return "não achei a fábrica no GitHub (404) — a chave precisa ser do repositório fabrica-oxente.";
  if (status === 422) return "o GitHub não aceitou o pedido (422) — confere se a fábrica está ligada (manda OPEN) e tenta de novo.";
  if (status === 0) return "não consegui falar com o GitHub agora (rede) — tenta de novo daqui a pouco.";
  return `o GitHub respondeu com um erro (${status}) — tenta de novo daqui a pouco.`;
}

function erroConteudo(status) {
  let texto = erroGithub(status);
  if (status === 403 || status === 404) {
    texto += " — se o token 'Bot Oxente' ainda estiver sem a permissão Contents: Read and write, é isso: ativa em github.com → Settings → Developer settings → Fine-grained tokens.";
  }
  return texto;
}

function b64DeBytes(bytes) {
  let bin = "";
  const CH = 0x8000;
  for (let i = 0; i < bytes.length; i += CH) {
    bin += String.fromCharCode(...bytes.subarray(i, i + CH));
  }
  return btoa(bin);
}

function b64Texto(texto) {
  return b64DeBytes(new TextEncoder().encode(texto));
}

function textoDeB64(b64) {
  const bin = atob(String(b64 || "").replace(/\s/g, ""));
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

// ----------------------------------------------------------------
// Telegram
// ----------------------------------------------------------------

async function tg(env, metodo, corpo) {
  try {
    const r = await fetch(
      `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${metodo}`,
      { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(corpo) });
    return await r.json().catch(() => null);
  } catch {
    return null;
  }
}

function enviar(env, chat_id, texto) {
  return tg(env, "sendMessage", { chat_id, text: texto });
}

async function baixarMidia(env, mensagem) {
  let file_id = null;
  const fotos = mensagem.photo || [];
  if (fotos.length) file_id = fotos[fotos.length - 1].file_id;
  const doc = mensagem.document || {};
  if (doc && (String(doc.mime_type || "").startsWith("image/") ||
              /\.(png|jpe?g)$/i.test(String(doc.file_name || "")))) {
    file_id = doc.file_id || file_id;
  }
  if (!file_id) return null;
  const info = await tg(env, "getFile", { file_id });
  const caminho = info && info.result && info.result.file_path;
  if (!caminho) return null;
  try {
    const r = await fetch(
      `https://api.telegram.org/file/bot${env.TELEGRAM_BOT_TOKEN}/${caminho}`);
    if (!r.ok) return null;
    return new Uint8Array(await r.arrayBuffer());
  } catch {
    return null;
  }
}

// ----------------------------------------------------------------
// GitHub (API REST, com o token dos segredos do Worker)
// ----------------------------------------------------------------

async function gh(env, metodo, caminho, corpo) {
  let resp;
  try {
    resp = await fetch("https://api.github.com" + caminho, {
      method: metodo,
      headers: {
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "oxente-fabrica-bot-nuvem",
        ...(corpo ? { "Content-Type": "application/json" } : {}),
      },
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
  } catch {
    return { status: 0, dados: null };
  }
  let dados = null;
  const txt = await resp.text();
  if (txt) { try { dados = JSON.parse(txt); } catch { dados = null; } }
  return { status: resp.status, dados };
}

const api = (sufixo) => `/repos/${REPO}/actions/workflows/${sufixo}`;

async function habilitarFabrica(env) {
  return gh(env, "PUT", api(`${WF_FABRICA}/enable`));
}
async function desabilitarFabrica(env) {
  return gh(env, "PUT", api(`${WF_FABRICA}/disable`));
}
async function dispararFabrica(env, inputs) {
  const corpo = { ref: "main" };
  if (inputs) corpo.inputs = inputs;
  return gh(env, "POST", api(`${WF_FABRICA}/dispatches`), corpo);
}
async function esperarWorkflowAtivo(env, wf, tentativas = 5) {
  // Depois do enable, o GitHub leva uns segundos pra
  // assentar. Disparar NO MESMO INSTANTE do enable é o
  // que cria as execuções-fantasma (investigação de
  // 2026-12-10: as 4 cascas — 00:30 x2, 00:54 e 02:43 —
  // nasceram todas assim: a execução é criada, mas as
  // tarefas dela nunca são inicializadas; 0 jobs e
  // queued pra sempre). Espera a leitura confirmar
  // "active" antes de qualquer dispatch. Devolve true
  // se confirmou a tempo.
  for (let i = 0; i < tentativas; i++) {
    const r = await gh(env, "GET", api(wf));
    if (r.status === 200 && r.dados &&
        String(r.dados.state || "") === "active") return true;
    if (i < tentativas - 1) {
      await new Promise((res) => setTimeout(res, 3000));
    }
  }
  return false;
}

async function estadoFabrica(env) {
  const { status, dados } = await gh(env, "GET", api(WF_FABRICA));
  if (status !== 200 || !dados) return { status, estado: null };
  return { status, estado: String(dados.state || "") };
}
async function dispararVigia(env, inputs) {
  const corpo = { ref: "main" };
  if (inputs) corpo.inputs = inputs;
  return gh(env, "POST", api(`${WF_VIGIA}/dispatches`), corpo);
}
async function habilitarVigia(env) {
  return gh(env, "PUT", api(`${WF_VIGIA}/enable`));
}
async function execucoesFabrica(env, estado) {
  const { status, dados } = await gh(
    env, "GET", api(`${WF_FABRICA}/runs?status=${estado}&per_page=20`));
  if (status !== 200 || !dados) return { status, ids: [] };
  return { status,
           ids: (dados.workflow_runs || []).map((r) => r.id).filter(Boolean) };
}
async function cancelarExecucao(env, run_id) {
  return gh(env, "POST", `/repos/${REPO}/actions/runs/${run_id}/cancel`);
}

async function desligarFabrica(env) {
  // Rotina do OFF (também usada pelo ZERAR): cancela o que está
  // rodando/na fila e desabilita. Devolve {status, canceladas}.
  let canceladas = 0;
  for (const estado of ["in_progress", "queued"]) {
    const { status, ids } = await execucoesFabrica(env, estado);
    if (status !== 200) return { status, canceladas };
    for (const id of ids) {
      const c = await cancelarExecucao(env, id);
      if (c.status === 202 || c.status === 204) canceladas += 1;
    }
  }
  const d = await desabilitarFabrica(env);
  if (d.status !== 204) return { status: d.status, canceladas };
  return { status: 204, canceladas };
}

async function dispararBbb24h(env, inputs) {
  // A BBB24H é pra ficar SEMPRE de pé: se o disparo voltar 422
  // (workflow desabilitado), religa SÓ ELA e tenta de novo.
  let r = await dispararVigia(env, inputs);
  if (r.status === 422) {
    const h = await habilitarVigia(env);
    if (h.status === 204) {
      // Mesma regra do OPEN: nada de disparar no mesmo
      // instante do enable (é a origem das fantasmas).
      await esperarWorkflowAtivo(env, WF_VIGIA);
      r = await dispararVigia(env, inputs);
    }
  }
  return r.status;
}

async function dispararSobDemanda(env, inputs) {
  // CRIAR POST/CARROSSEL e BUSCAR rodam no workflow DEDICADO
  // sob-demanda.yml (pedido do dono, 2026-12-10): ele fica
  // SEMPRE ativo, sem agenda e sem loop — um disparo = uma
  // produção. NADA de habilitar/desabilitar o fabrica.yml: o
  // desenho anterior (habilita → dispara → desabilita rápido)
  // CONGELOU execuções na fila do GitHub. O fabrica.yml fica
  // exclusivo do piloto automático (OPEN/OFF). Se um dia o
  // sob-demanda.yml estiver desabilitado (422), o bot
  // reabilita ELE (só ele) e tenta de novo.
  const disp = () => gh(env, "POST",
    api(`${WF_SOBDEMANDA}/dispatches`), { ref: "main", inputs });
  let d = await disp();
  if (d.status === 422) {
    await gh(env, "PUT", api(`${WF_SOBDEMANDA}/enable`));
    // Mesma regra do OPEN: espera assentar antes de
    // redisparar, pra não nascer fantasma aqui também.
    await esperarWorkflowAtivo(env, WF_SOBDEMANDA);
    d = await disp();
  }
  return d.status;
}

// ----------------------------------------------------------------
// Arquivos do repo (API Contents)
// ----------------------------------------------------------------

async function lerArquivoRepo(env, arq) {
  const { status, dados } = await gh(
    env, "GET", `/repos/${REPO}/contents/${arq}`);
  if (status !== 200 || !dados) return { status, sha: null, texto: null };
  let texto = null;
  try { texto = textoDeB64(dados.content || ""); } catch { texto = null; }
  return { status, sha: dados.sha || null, texto };
}

async function gravarArquivoRepo(env, arq, texto, sha, mensagem) {
  const corpo = { message: mensagem, content: b64Texto(texto) };
  if (sha) corpo.sha = sha;
  return gh(env, "PUT", `/repos/${REPO}/contents/${arq}`, corpo);
}

async function gravarBinarioRepo(env, arq, bytes, sha, mensagem) {
  const corpo = { message: mensagem, content: b64DeBytes(bytes) };
  if (sha) corpo.sha = sha;
  return gh(env, "PUT", `/repos/${REPO}/contents/${arq}`, corpo);
}

async function apagarArquivoRepo(env, arq, sha, mensagem) {
  return gh(env, "DELETE", `/repos/${REPO}/contents/${arq}`,
            { message: mensagem, sha });
}

async function lerListaRepo(env, arq, chave) {
  const { status, sha, texto } = await lerArquivoRepo(env, arq);
  let qtd = null;
  if (status === 200 && texto !== null) {
    try {
      const dados = JSON.parse(texto);
      const lista = dados ? dados[chave] : null;
      qtd = Array.isArray(lista) ? lista.length : null;
    } catch { qtd = null; }
  }
  return { status, sha, qtd };
}

// ----------------------------------------------------------------
// Estado do bot (bot_estado.json): ZERAR pendente + fotos guardadas
// ----------------------------------------------------------------

async function lerEstado(env) {
  const { status, sha, texto } = await lerArquivoRepo(env, "bot_estado.json");
  let dados = { zerar: null, fotos: [] };
  if (status === 200 && texto) {
    try {
      const p = JSON.parse(texto);
      if (p && typeof p === "object") {
        // Preserva as demais chaves do estado (video/vídeos
        // do CRIAR e do JUNTAR) — só normaliza zerar/fotos.
        dados = { ...p,
                  zerar: p.zerar || null,
                  fotos: Array.isArray(p.fotos) ? p.fotos : [] };
      }
    } catch { /* estado padrão */ }
  }
  return { dados, sha };
}

async function gravarEstado(env, dados, sha) {
  return gravarArquivoRepo(env, "bot_estado.json",
                           JSON.stringify(dados, null, 2), sha,
                           "bot nuvem: estado (zerar/fotos)");
}

// ----------------------------------------------------------------
// Acessos (autorizados.json)
// ----------------------------------------------------------------

async function mapaAutorizados(env) {
  const { status, sha, texto } = await lerArquivoRepo(env, "autorizados.json");
  const mapa = new Map();
  if (status === 200 && texto) {
    try {
      const d = JSON.parse(texto);
      const itens = Array.isArray(d) ? d : d.ids;
      for (const i of itens || []) {
        const id = Number(i && i.id);
        if (Number.isFinite(id)) {
          mapa.set(id, {
            nome: String(i.nome || ""),
            nivel: i.nivel === "gestor" ? "gestor" : "operador",
          });
        }
      }
    } catch { /* mapa vazio */ }
  }
  return { status, sha, mapa };
}

async function salvarAutorizados(env, sha, mapa) {
  const itens = [{ id: DONO_FIXO, nome: "Dono" }];
  for (const [cid, e] of mapa) {
    if (cid !== DONO_FIXO) {
      itens.push({ id: cid, nome: (e && e.nome) || "",
                   nivel: e && e.nivel === "gestor"
                     ? "gestor" : "operador" });
    }
  }
  const texto = JSON.stringify({ ids: itens }, null, 2);
  if (sha) {
    const r = await gravarArquivoRepo(env, "autorizados.json", texto, sha,
                                      "ACESSOS pelo bot");
    return r.status;
  }
  const r = await gravarBinarioRepo(
    env, "autorizados.json", new TextEncoder().encode(texto), null,
    "ACESSOS pelo bot: cria autorizados.json");
  return r.status;
}

function soDono(env, chat_id) {
  if (chat_id === DONO_FIXO) return true;
  enviar(env, chat_id, "🔒 Esse comando é só do dono.");
  return false;
}

// NÍVEIS DE PERMISSÃO (pedido dele, 2026-12-11): cada
// ID liberado tem um nível — operador (a produção do
// dia a dia), gestor (a operação completa, menos
// pessoas e acessos) e dono (tudo, e o ID dele é
// intocável). Entrada sem nível no arquivo = operador,
// o menor privilégio.
const NIVEL_PESO = { operador: 1, gestor: 2, dono: 3 };

function nivelDeEntrada(e) {
  return e && e.nivel === "gestor" ? "gestor" : "operador";
}

async function nivelDoUsuario(env, chat_id) {
  // Compatibilidade (2026-12-11): o nível antigo derivado
  // da SESSÃO por senha — CEO = dono, CO-CEO = gestor,
  // ADMINISTRADOR/AGENTE = operador, sem sessão = null.
  const { dados } = await lerAcessos(env);
  const s = sessaoAtual(dados, chat_id);
  if (!s) return null;
  return s.cargo === "CEO" ? "dono"
    : s.cargo === "CO-CEO" ? "gestor" : "operador";
}

function temNivel(nivel, minimo) {
  return (NIVEL_PESO[nivel] || 0) >= NIVEL_PESO[minimo];
}

// ----------------------------------------------------------------
// ACESSO POR SENHA, CARGOS E AUDITORIA (pedido dele,
// 2026-12-11): o acesso ao bot é pela SENHA NUMÉRICA do
// cargo, não mais pelo ID puro. Quem digita a senha de
// um cargo assume o cargo na hora, de qualquer conta ou
// aparelho, e a identidade/histórico acompanha o login.
// A sessão vale até 23:59 (America/Maceio): no dia
// seguinte a tela inicial volta a pedir a senha. As
// senhas ficam em acessos.json como HASH SHA-256 — o
// repo é público, a senha nunca aparece escrita.
// Cargos: CEO (o dono, único e intocável) > CO-CEO >
// ADMINISTRADOR > AGENTE (só OPEN e OFF). O que o cargo
// não pode usar nem aparece na tela dele, e a tentativa
// manual é bloqueada no portão de cargo.
// ----------------------------------------------------------------

const CARGOS = ["CEO", "CO-CEO", "ADMINISTRADOR", "AGENTE"];
const CARGO_PESO = { AGENTE: 1, ADMINISTRADOR: 2, "CO-CEO": 3, CEO: 4 };

function temCargo(cargo, minimo) {
  return (CARGO_PESO[cargo] || 0) >= (CARGO_PESO[minimo] || 99);
}

function normalizarCargo(txt) {
  const t = String(txt || "").toLowerCase();
  if (t === "ceo") return "CEO";
  if (t === "co-ceo" || t === "coceo") return "CO-CEO";
  if (t === "administrador" || t === "admin") return "ADMINISTRADOR";
  if (t === "agente") return "AGENTE";
  return null;
}

async function hashSenha(senha) {
  const buf = await crypto.subtle.digest("SHA-256",
    new TextEncoder().encode("oxente-senha:" + String(senha)));
  return [...new Uint8Array(buf)]
    .map((b) => b.toString(16).padStart(2, "0")).join("");
}

function hojeMaceio() {
  return new Intl.DateTimeFormat("en-CA",
    { timeZone: "America/Maceio", year: "numeric",
      month: "2-digit", day: "2-digit" }).format(new Date());
}

function acessosPadrao() {
  return {
    senhas: { CEO: null, "CO-CEO": null,
              ADMINISTRADOR: null, AGENTE: null },
    cargos_off: [],
    identidades: {},
    sessoes: {},
    senhas_pessoais: [],
    ultimo_login_ceo: null,
  };
}

async function montarAcessosInicial(env) {
  // Migração: quem tinha nível no autorizados.json vira
  // identidade com o cargo equivalente (gestor vira
  // CO-CEO; operador vira ADMINISTRADOR, que é o cargo
  // de produção do dia a dia); o dono é o CEO. NENHUMA
  // senha é semeada aqui: a do CEO nasce no primeiro
  // acesso dele (bootstrap no processar) ou ele define
  // com DEFINIR SENHA — nada fica escrito no código.
  const d = acessosPadrao();
  d.identidades[String(DONO_FIXO)] = {
    nome: "Rangel", cargo: "CEO", off: false, ultimo_login: null };
  const { mapa } = await mapaAutorizados(env);
  for (const [cid, e] of mapa) {
    if (cid === DONO_FIXO) continue;
    d.identidades[String(cid)] = {
      nome: (e && e.nome) || "",
      cargo: e && e.nivel === "gestor" ? "CO-CEO" : "ADMINISTRADOR",
      off: false, ultimo_login: null };
  }
  return d;
}

async function lerAcessos(env) {
  const { status, sha, texto } = await lerArquivoRepo(env, "acessos.json");
  if (status === 200 && texto) {
    try {
      const d = JSON.parse(texto);
      const base = acessosPadrao();
      return { sha, dados: {
        senhas: { ...base.senhas, ...(d.senhas || {}) },
        cargos_off: Array.isArray(d.cargos_off) ? d.cargos_off : [],
        senhas_pessoais: Array.isArray(d.senhas_pessoais)
          ? d.senhas_pessoais : [],
        identidades: d.identidades || {},
        sessoes: d.sessoes || {},
        ultimo_login_ceo: d.ultimo_login_ceo || null,
      } };
    } catch { /* cai pra migração */ }
  }
  const dados = await montarAcessosInicial(env);
  await gravarArquivoRepo(env, "acessos.json",
    JSON.stringify(dados, null, 2), null,
    "bot nuvem: cria acessos.json (senhas, cargos e auditoria)");
  return { sha: null, dados };
}

async function salvarAcessos(env, sha, dados) {
  const r = await gravarArquivoRepo(env, "acessos.json",
    JSON.stringify(dados, null, 2), sha,
    "bot nuvem: acessos (senhas/cargos/sessões)");
  return r.status;
}

// Lê, altera e grava acessos.json com retentativa em
// conflito (duas pessoas mexendo ao mesmo tempo).
async function atualizarAcessos(env, mutador) {
  for (let i = 0; i < 3; i++) {
    const { sha, dados } = await lerAcessos(env);
    const retorno = await mutador(dados);
    const st = await salvarAcessos(env, sha, dados);
    if (st === 200 || st === 201) return retorno;
    if (st !== 409 && st !== 422) return retorno;
  }
  return null;
}

function identidadeDe(dados, chat_id) {
  return dados.identidades[String(chat_id)] || null;
}

// Sessão válida: logada HOJE (a tela reinicia às 23:59),
// identidade e cargo ativos. O dono é sempre CEO,
// aconteça o que acontecer com o arquivo.
function sessaoAtual(dados, chat_id) {
  const s = dados.sessoes[String(chat_id)];
  if (!s || s.dia !== hojeMaceio()) return null;
  const idn = identidadeDe(dados, chat_id);
  if (idn && idn.off) return null;
  const cargo = chat_id === DONO_FIXO ? "CEO" : s.cargo;
  if (!CARGOS.includes(cargo)) return null;
  if (cargo !== "CEO" && dados.cargos_off.includes(cargo)) return null;
  return { cargo, nome: s.nome || (idn && idn.nome) || "",
           desde: s.desde || null };
}

async function apagarMensagem(env, chat_id, message_id) {
  if (message_id) {
    await tg(env, "deleteMessage", { chat_id, message_id });
  }
}

// Casa a senha digitada com um cargo (na ordem da
// hierarquia). Devolve o cargo ou null.
async function cargoDaSenha(dados, senha) {
  const h = await hashSenha(senha);
  for (const c of CARGOS) {
    if (dados.senhas[c] && dados.senhas[c] === h) return c;
  }
  return null;
}

// SENHA PESSOAL (2026-12-11, pedido do dono: "dois ou
// três Adm, senha diferente em cada um"): número
// individual de UMA pessoa pra um cargo, criado pelo
// CEO com CRIAR SENHA. Devolve o registro
// { hash, cargo, tid } que casa com a senha digitada —
// tid null = ainda não vinculada (o primeiro uso
// vincula ao Telegram ID de quem digitou, e a ninguém
// mais).
async function senhaPessoal(dados, senha) {
  const h = await hashSenha(senha);
  return (dados.senhas_pessoais || [])
    .find((p) => p && p.hash === h) || null;
}

// AUDITORIA (auditoria.json): cada ação relevante vira
// um evento ligado à identidade (nome/cargo/ID), com
// data/hora, tipo, quantidade pedida e resumo do que
// foi solicitado. Gravar é o melhor esforço: falha de
// auditoria NUNCA trava a operação.
const AUDITORIA_TETO = 3000;

async function registrarAuditoria(env, ev) {
  try {
    for (let i = 0; i < 3; i++) {
      const { status, sha, texto } =
        await lerArquivoRepo(env, "auditoria.json");
      let eventos = [];
      if (status === 200 && texto) {
        try {
          const p = JSON.parse(texto);
          eventos = Array.isArray(p.eventos) ? p.eventos : [];
        } catch { eventos = []; }
      }
      eventos.push({ ts: agoraMaceioISO(), ...ev });
      if (eventos.length > AUDITORIA_TETO) {
        eventos = eventos.slice(-AUDITORIA_TETO);
      }
      const g = await gravarArquivoRepo(env, "auditoria.json",
        JSON.stringify({ eventos }, null, 2), sha,
        `auditoria: ${ev.acao} por ${ev.nome || ev.tid}`);
      if (g.status === 200 || g.status === 201) return;
      if (g.status !== 409 && g.status !== 422) return;
    }
  } catch { /* auditoria nunca trava a operação */ }
}

async function lerAuditoria(env) {
  const { texto } = await lerArquivoRepo(env, "auditoria.json");
  if (!texto) return [];
  try {
    const p = JSON.parse(texto);
    return Array.isArray(p.eventos) ? p.eventos : [];
  } catch { return []; }
}

// Contingência da auditoria: o CO-CEO só abre se o CEO
// estiver há +3 dias sem entrar (login dele ou qualquer
// ação de CEO registrada). Sem registro do CEO, não libera.
async function ceoAusente3Dias(env, dados) {
  let ultimo = dados.ultimo_login_ceo
    ? Date.parse(dados.ultimo_login_ceo) : 0;
  const eventos = await lerAuditoria(env);
  for (const e of eventos) {
    if (e && e.cargo === "CEO") {
      const t = Date.parse(e.ts) || 0;
      if (t > ultimo) ultimo = t;
    }
  }
  return ultimo > 0 &&
    (Date.now() - ultimo) > 3 * 24 * 3600 * 1000;
}

async function podeVerAuditoria(env, dados, sessao) {
  if (!sessao) return false;
  if (sessao.cargo === "CEO") return true;
  if (sessao.cargo === "CO-CEO") {
    return ceoAusente3Dias(env, dados);
  }
  return false;
}

// Traduz a ação do processar pro evento de auditoria:
// o que foi solicitado, quanto e um resumo curto. As
// senhas NUNCA entram no resumo (só o cargo alvo).
async function auditarAcao(env, chat_id, sessao, acao, args) {
  const curto = (s, n = 70) => {
    s = String(s || "");
    return s.length > n ? s.slice(0, n - 1) + "…" : s;
  };
  let ev = null;
  switch (acao) {
    case "open": ev = { acao: "open", qtd: 0, resumo: "ligou a fábrica" }; break;
    case "off": ev = { acao: "off", qtd: 0, resumo: "desligou a fábrica" }; break;
    case "tema": ev = { acao: "buscar", qtd: 1, resumo: curto("tema: " + (args[0] || "")) }; break;
    case "criar_post": ev = { acao: "criar_post", qtd: 1, resumo: curto(args[0] || "") }; break;
    case "criar_carrossel": ev = { acao: "criar_carrossel", qtd: 1, resumo: curto(args[0] || "") }; break;
    case "lote": ev = { acao: "lote", qtd: Number(args[0]) || 0, resumo: `lote de ${args[0]} posts` }; break;
    case "bbb24h": ev = { acao: "bbb24h", qtd: 5, resumo: "últimos 5 das páginas vigiadas" }; break;
    case "juntar": ev = { acao: "juntar", qtd: 1, resumo: "uniu 2 vídeos" }; break;
    case "fonte": ev = { acao: "fonte", qtd: 1, resumo: curto(args[0] || "") }; break;
    case "achadinho": ev = { acao: "achadinho", qtd: 1, resumo: curto(args[0] || "") }; break;
    case "status_remoto": ev = { acao: "status_remoto", qtd: 0, resumo: "consultou o STATUS" }; break;
    case "destravar": ev = { acao: "destravar", qtd: 0, resumo: "destravou a fila" }; break;
    case "zerar": ev = { acao: "zerar", qtd: 0, resumo: "pediu o ZERAR" }; break;
    case "zerar_sim": ev = { acao: "zerar", qtd: 0, resumo: "confirmou o ZERAR" }; break;
    case "add_fonte": ev = { acao: "add_fonte", qtd: 0, resumo: curto("fonte: " + (args[0] || "")) }; break;
    case "tirar_fonte": ev = { acao: "tirar_fonte", qtd: 0, resumo: curto("fonte: " + (args[0] || "")) }; break;
    case "ativar_fonte": ev = { acao: "ativar_fonte", qtd: 0, resumo: curto("fonte: " + (args[0] || "")) }; break;
    case "remover_fonte": ev = { acao: "remover_fonte", qtd: 0, resumo: curto("fonte: " + (args[0] || "")) }; break;
    case "tirar_anunciante": ev = { acao: "tirar_anunciante", qtd: 0, resumo: "tirou o anunciante" }; break;
    case "reiniciar": ev = { acao: "reiniciar", qtd: 0, resumo: "reiniciar" }; break;
    case "definir_senha": ev = { acao: "definir_senha", qtd: 0, resumo: "senha do cargo " + (args[0] || "") }; break;
    case "titulo_video": ev = { acao: "titulo_video", qtd: 0, resumo: "título + vídeo pronto: " + curto(args[0] || "") }; break;
    case "criar_senha": ev = { acao: "senha_pessoal_criada", qtd: 0, resumo: "senha pessoal de " + (args[0] || "") }; break;
    case "remover_senha_pessoal": ev = { acao: "senha_pessoal_removida", qtd: 0, resumo: "senha pessoal removida" }; break;
    case "desativar_cargo": ev = { acao: "cargo_off", qtd: 0, resumo: "cargo " + (args[0] || "") }; break;
    case "ativar_cargo": ev = { acao: "cargo_on", qtd: 0, resumo: "cargo " + (args[0] || "") }; break;
    case "desativar_acesso": ev = { acao: "acesso_off", qtd: 0, resumo: "acesso " + (args[0] || "") }; break;
    case "ativar_acesso": ev = { acao: "acesso_on", qtd: 0, resumo: "acesso " + (args[0] || "") }; break;
    case "sair": ev = { acao: "sair", qtd: 0, resumo: "encerrou a sessão" }; break;
    case "pix": ev = { acao: "pix", qtd: 0, resumo: "cadastrou/atualizou a chave Pix" }; break;
    case "carteira": ev = { acao: "carteira", qtd: 0, resumo: "consultou a carteira" }; break;
    case "pagamentos": ev = { acao: "pagamentos", qtd: 0, resumo: "abriu a tela de pagamentos" }; break;
    default: ev = null;
  }
  if (ev) {
    await registrarAuditoria(env, { tid: chat_id,
      nome: sessao.nome || "", cargo: sessao.cargo, ...ev });
  }
}

// ----------------------------------------------------------------
// Carteira semanal (pedido do dono, 2026-12-11)
// ----------------------------------------------------------------
// AGENTE e ADMINISTRADOR ganham R$ 0,50 por post que
// marcam ✅ Postado (o clique no botão credita, com
// trava anti-duplicata por post; desfazer/descartar
// tira o crédito de quem tinha marcado). Cada um
// cadastra a própria chave Pix com PIX <chave> (a
// mensagem é apagada na hora). A tela PAGAMENTOS é do
// CEO — pro CO-CEO, libera nas mesmas condições da
// auditoria (+3 dias sem o CEO, ou com a senha dele) —
// e mostra nome, posts da semana, valor e a chave Pix
// de cada um; o botão de marcar a semana como paga
// zera os contadores e deixa o registro no histórico
// de cada carteira e na auditoria. Pagamento manual
// via Pix, toda segunda-feira.
const ARQ_CARTEIRA = "carteira.json";
const VALOR_POR_POST = 0.5;

function fmtReais(v) {
  return "R$ " + Number(v || 0).toFixed(2).replace(".", ",");
}

function valorCarteira(w) {
  const n = w && Array.isArray(w.posts) ? w.posts.length : 0;
  return Math.round(n * VALOR_POR_POST * 100) / 100;
}

async function lerCarteira(env) {
  const { status, texto } = await lerArquivoRepo(env, ARQ_CARTEIRA);
  if (status === 200 && texto) {
    try {
      const d = JSON.parse(texto);
      if (d && typeof d === "object" && !Array.isArray(d)) return d;
    } catch { /* nasce do zero */ }
  }
  return {};
}

async function atualizarCarteira(env, fn) {
  for (let i = 0; i < 3; i++) {
    const { status, sha, texto } =
      await lerArquivoRepo(env, ARQ_CARTEIRA);
    let d = {};
    if (status === 200 && texto) {
      try { d = JSON.parse(texto) || {}; } catch { d = {}; }
    }
    if (!d || typeof d !== "object" || Array.isArray(d)) d = {};
    await fn(d);
    const g = await gravarArquivoRepo(env, ARQ_CARTEIRA,
      JSON.stringify(d, null, 2), sha,
      "bot nuvem: carteira semanal");
    if (g.status === 200 || g.status === 201) return d;
    if (g.status !== 409) return d;
  }
  return null;
}

function carteiraDe(d, tid, nome, cargo) {
  const k = String(tid);
  if (!d[k] || typeof d[k] !== "object") {
    d[k] = { nome: "", cargo: "", pix: "",
             posts: [], pagamentos: [] };
  }
  if (nome) d[k].nome = nome;
  if (cargo) d[k].cargo = cargo;
  if (!Array.isArray(d[k].posts)) d[k].posts = [];
  if (!Array.isArray(d[k].pagamentos)) d[k].pagamentos = [];
  if (typeof d[k].pix !== "string") d[k].pix = "";
  return d[k];
}

async function creditarPostei(env, tid, nome, cargo,
                              idCurto, titulo) {
  // Só AGENTE e ADMINISTRADOR têm carteira de posts.
  if (cargo !== "AGENTE" && cargo !== "ADMINISTRADOR") {
    return null;
  }
  let resultado = null;
  await atualizarCarteira(env, (d) => {
    const w = carteiraDe(d, tid, nome, cargo);
    if (w.posts.some((p) => p.id === idCurto)) {
      resultado = { repetido: true,
        total: valorCarteira(w), n: w.posts.length };
      return;
    }
    w.posts.push({ id: idCurto,
      titulo: String(titulo || "").slice(0, 60),
      ts: agoraMaceioISO() });
    resultado = { repetido: false,
      total: valorCarteira(w), n: w.posts.length };
  });
  return resultado;
}

async function debitarPostei(env, tid, idCurto) {
  if (!tid) return;
  await atualizarCarteira(env, (d) => {
    const w = d[String(tid)];
    if (!w || !Array.isArray(w.posts)) return;
    w.posts = w.posts.filter((p) => p.id !== idCurto);
  });
}

function montarPagamentos(carteira, identidades) {
  const linhas = ["💸 PAGAMENTOS DA SEMANA\n"];
  let totalValor = 0, totalPosts = 0, tem = false;
  for (const [tid, w] of Object.entries(carteira || {})) {
    const n = (w.posts || []).length;
    if (!n) continue;
    tem = true;
    const v = valorCarteira(w);
    totalPosts += n;
    totalValor = Math.round((totalValor + v) * 100) / 100;
    const idt = (identidades || {})[tid] || {};
    const nome = idt.nome || w.nome || tid;
    const cargo = idt.cargo || w.cargo || "";
    linhas.push(`• ${nome}${cargo ? " (" + cargo + ")" : ""}`
      + ` — ${n} posts — ${fmtReais(v)}`
      + ` — ${w.pix || "SEM PIX CADASTRADO"}`);
  }
  if (!tem) {
    linhas.push("Nenhum post pendente de pagamento "
      + "nesta semana.");
  } else {
    linhas.push(`\nTotal da semana: ${totalPosts} posts`
      + ` — ${fmtReais(totalValor)}`);
    linhas.push("\nPagamento manual via Pix, toda "
      + "segunda-feira. Depois de pagar todo mundo, "
      + "marca a semana como paga aqui embaixo: os "
      + "contadores zeram e o registro fica salvo no "
      + "histórico de cada carteira e na auditoria.");
  }
  const botoes = [[{ text: "🔄 Atualizar",
                     callback_data: "pag:ver" }]];
  if (tem) {
    botoes.push([{ text: "✅ Marcar semana como paga",
                   callback_data: "pag:pagar" }]);
  }
  return { texto: linhas.join("\n"),
           teclado: { inline_keyboard: botoes },
           temPendente: tem };
}

async function comandoPix(env, chat_id, sessao, chave) {
  await atualizarCarteira(env, (d) => {
    carteiraDe(d, chat_id, sessao.nome,
      sessao.cargo).pix = String(chave || "").trim();
  });
  await enviar(env, chat_id,
    "✅ Chave Pix salva na sua carteira. A mensagem com "
    + "a chave foi apagada daqui — ela fica guardada no "
    + "sistema e aparece só na tela de Pagamentos "
    + "do CEO.");
}

async function comandoPixVer(env, chat_id, sessao) {
  const carteira = await lerCarteira(env);
  const w = carteira[String(chat_id)];
  if (w && w.pix) {
    await enviar(env, chat_id,
      `🔑 Sua chave Pix cadastrada: ${w.pix}\n`
      + "Pra trocar, manda: PIX <nova chave>");
  } else {
    await enviar(env, chat_id,
      "🔑 Você ainda não cadastrou sua chave Pix.\n"
      + "Manda assim: PIX <sua chave>\n"
      + "(pode ser CPF, e-mail, celular ou chave "
      + "aleatória — a mensagem é apagada na hora)");
  }
}

async function comandoCarteira(env, chat_id, sessao) {
  const carteira = await lerCarteira(env);
  const w = carteira[String(chat_id)] ||
    { pix: "", posts: [], pagamentos: [] };
  const posts = Array.isArray(w.posts) ? w.posts : [];
  const pags = Array.isArray(w.pagamentos)
    ? w.pagamentos : [];
  let texto = "💰 SUA CARTEIRA — SEMANA ATUAL\n\n"
    + `Posts marcados como postados: ${posts.length}\n`
    + `Valor acumulado: ${fmtReais(valorCarteira(w))} `
    + `(${fmtReais(VALOR_POR_POST)} por post)\n`
    + (w.pix
      ? `Chave Pix: ${w.pix}\n`
      : "Chave Pix: NÃO cadastrada — manda PIX <sua "
        + "chave> pra cadastrar (a mensagem é apagada "
        + "na hora)\n")
    + "\nO pagamento é manual, via Pix, toda "
    + "segunda-feira, feito pelo CEO.";
  if (pags.length) {
    const u = pags[pags.length - 1];
    texto += `\n\nÚltimo pagamento registrado: `
      + `${u.posts} post(s) — ${fmtReais(u.valor || 0)}.`;
  }
  if (sessao.cargo !== "AGENTE" &&
      sessao.cargo !== "ADMINISTRADOR") {
    texto += "\n\n(No seu cargo a carteira fica zerada: "
      + "quem recebe por post é AGENTE e ADMINISTRADOR.)";
  }
  await enviar(env, chat_id, texto);
}

async function comandoPagamentos(env, chat_id, sessao) {
  const { dados } = await lerAcessos(env);
  if (!(await podeVerAuditoria(env, dados, sessao))) {
    await enviar(env, chat_id,
      "🔒 A tela de Pagamentos é do CEO — pro CO-CEO, "
      + "ela libera nas mesmas condições da auditoria: "
      + "CEO +3 dias sem entrar, ou entrando com a "
      + "senha dele.");
    return;
  }
  const carteira = await lerCarteira(env);
  const mont = montarPagamentos(carteira, dados.identidades);
  await tg(env, "sendMessage", { chat_id, text: mont.texto,
    reply_markup: mont.teclado });
}

// ----------------------------------------------------------------
// Comandos
// ----------------------------------------------------------------

async function disparoVirouProducao(env, tentativas = 4) {
  // Confere se o disparo mais recente da fábrica virou
  // produção de verdade: a execução nova ganha tarefas
  // (jobs ≥ 1) em segundos; a casca fantasma fica em 0
  // pra sempre. É a rede de segurança do OPEN (pedido
  // dele, 2026-12-10): fantasma nenhuma — nova ou
  // antiga — pode travar o automático. Devolve true se
  // confirmou; se não deu pra identificar a execução
  // nova (leitura falhou), devolve true também — falha
  // de leitura não pode travar o OPEN.
  let alvo = null;
  for (let i = 0; i < 3 && !alvo; i++) {
    const r = await gh(env, "GET",
      api(`${WF_FABRICA}/runs?per_page=5`));
    if (r.status === 200 && r.dados) {
      const runs = (r.dados.workflow_runs || [])
        .filter((x) => x.event === "workflow_dispatch");
      if (runs.length &&
          Date.now() - (Date.parse(runs[0].created_at) || 0) < 180000) {
        alvo = runs[0];
      }
    }
    if (!alvo) {
      await new Promise((res) => setTimeout(res, 4000));
    }
  }
  if (!alvo) return true;
  for (let i = 0; i < tentativas; i++) {
    const j = await gh(env, "GET",
      `/repos/${REPO}/actions/runs/${alvo.id}/jobs?per_page=1`);
    const total = j.dados && typeof j.dados.total_count === "number"
      ? j.dados.total_count : null;
    if (total === null || total >= 1) return true;
    if (i < tentativas - 1) {
      await new Promise((res) => setTimeout(res, 4000));
    }
  }
  return false;
}

async function comandoOpen(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const h = await habilitarFabrica(env);
  if (h.status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui LIGAR a fábrica: " + erroGithub(h.status));
    return;
  }
  // NÃO disparar no mesmo instante do enable: é essa
  // pressa que cria as execuções-fantasma (0 tarefas).
  // Espera o GitHub confirmar a fábrica ativa.
  const assentou = await esperarWorkflowAtivo(env, WF_FABRICA);
  if (!assentou) {
    await enviar(env, chat_id,
      "🟢 Habilitei a fábrica, mas o GitHub ainda tá " +
      "assentando a ligação. Espera uns segundos e manda " +
      "OPEN de novo pra disparar — disparar no mesmo " +
      "instante do enable é o que criava as " +
      "execuções-fantasma na fila.");
    return;
  }
  // Já tem produção rodando? Então o disparo novo é
  // espera legítima atrás dela — não é fantasma e não
  // se julga. Sem nada rodando, o disparo TEM que virar
  // produção: confere as tarefas da execução nova.
  const jaRodando = await execucoesFabrica(env, "in_progress");
  const produzindo = jaRodando.status === 200 &&
    jaRodando.ids.length > 0;
  const d = await dispararFabrica(env);
  if (d.status !== 204) {
    await enviar(env, chat_id, "⚠️ A fábrica foi habilitada, mas o disparo da produção falhou: " + erroGithub(d.status));
    return;
  }
  let nota = "";
  if (!produzindo) {
    let confirmado = await disparoVirouProducao(env);
    if (!confirmado) {
      // Nasceu fantasma: redispara UMA vez (a fábrica já
      // assentou faz tempo — o redisparo nasce sadio) e
      // confere de novo.
      const d2 = await dispararFabrica(env);
      if (d2.status === 204) {
        confirmado = await disparoVirouProducao(env);
        if (confirmado) {
          nota = "\n\n⚠️ A primeira tentativa nasceu " +
            "fantasma (0 tarefas) — disparei de novo e " +
            "confirmei: a produção tá rodando.";
        }
      }
    }
    if (!confirmado) {
      await enviar(env, chat_id,
        "🟢 A fábrica tá habilitada, mas o disparo não " +
        "virou produção (nasceu fantasma). As fantasmas " +
        "antigas não bloqueiam nada — manda OPEN de novo " +
        "em 1 minutinho que ele redispara.");
      return;
    }
  }
  await enviar(env, chat_id,
    "🟢 Fábrica LIGADA — habilitei no GitHub e já disparei a " +
    "produção. Os posts chegam aqui, um atrás do outro." +
    nota + "\n\n" +
    "Pra desligar: OFF");
}

async function comandoOff(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, canceladas } = await desligarFabrica(env);
  if (status === 403) {
    // 403 aqui costuma ser o GitHub recusando desabilitar o que
    // JÁ está desabilitado — confirma o estado antes de tratar
    // como erro (pedido do dono, 2026-12-10).
    const e = await estadoFabrica(env);
    if (e.estado && e.estado.startsWith("disabled")) {
      await enviar(env, chat_id, "🔴 A fábrica já estava desligada.");
      return;
    }
  }
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui DESLIGAR a fábrica: " + erroGithub(status));
    return;
  }
  let texto = "🔴 Fábrica DESLIGADA — desabilitei no GitHub";
  if (canceladas) texto += ` e cancelei ${canceladas} execução(ões) em andamento/na fila`;
  texto += ". Nada mais sai até você mandar OPEN.";
  await enviar(env, chat_id, texto);
}

async function resumoPosts(env) {
  // Resumo do posted.json pro STATUS: total entregue,
  // hoje / últimos 7 / últimos 30 dias (fuso
  // America/Maceio), top 3 fontes e divisão por tipo.
  // Registro antigo sem data/tipo entra no total geral e
  // é ignorado nas outras contas — nunca dá erro.
  const { status, texto } = await lerArquivoRepo(env, "posted.json");
  if (status !== 200 || !texto) return null;
  let eventos = [];
  try {
    const p = JSON.parse(texto);
    eventos = Array.isArray(p) ? p
      : (Array.isArray(p.eventos) ? p.eventos : []);
  } catch { return null; }
  const fmt = new Intl.DateTimeFormat("en-CA",
    { timeZone: "America/Maceio", year: "numeric",
      month: "2-digit", day: "2-digit" });
  const diaDe = (ms) => fmt.format(new Date(ms));
  const agora = Date.now();
  const hoje = diaDe(agora);
  const corte7 = diaDe(agora - 6 * 86400000);
  const corte30 = diaDe(agora - 29 * 86400000);
  let total = 0, nHoje = 0, n7 = 0, n30 = 0;
  const fontes = new Map();
  let tAuto = 0, tSob = 0, tBbb = 0, temTipo = false;
  let pubPost = 0, pubDesc = 0, pubPend = 0, temPub = false;
  const ranking = new Map();
  for (const ev of eventos) {
    if (!ev || typeof ev !== "object") continue;
    const st = String(ev.status || "entregue");
    if (!st.startsWith("entregue")) continue;
    total++;
    const fonte = String(ev.fonte || "").trim();
    if (fonte) fontes.set(fonte, (fontes.get(fonte) || 0) + 1);
    if (ev.tipo) {
      temTipo = true;
      if (ev.tipo === "automatico") tAuto++;
      else if (ev.tipo === "sob-demanda") tSob++;
      else if (ev.tipo === "bbb24h") tBbb++;
    }
    if (ev.pub_status) {
      temPub = true;
      if (ev.pub_status === "postado") {
        pubPost++;
        const quem = String(ev.quem_clicou || "").trim();
        if (quem) ranking.set(quem, (ranking.get(quem) || 0) + 1);
      } else if (ev.pub_status === "descartado") pubDesc++;
      else if (ev.pub_status === "pendente") pubPend++;
    }
    const bruto = ev.entregue_em || ev.data || ev.reservado_em;
    const ms = bruto ? Date.parse(bruto) : NaN;
    if (Number.isFinite(ms)) {
      const dia = diaDe(ms);
      if (dia === hoje) nHoje++;
      if (dia >= corte7) n7++;
      if (dia >= corte30) n30++;
    }
  }
  const top = [...fontes.entries()]
    .sort((a, b) => b[1] - a[1]).slice(0, 3);
  const linhas = ["📊 RESUMO DOS POSTS",
    `Total entregue: ${total}`,
    `Hoje: ${nHoje} • Últimos 7 dias: ${n7} • Últimos 30 dias: ${n30}`];
  if (temPub) {
    linhas.push(`✅ Postados: ${pubPost} • ❌ Descartados: ${pubDesc} • ⏳ Pendentes: ${pubPend}`);
    const rank = [...ranking.entries()]
      .sort((a, b) => b[1] - a[1]).slice(0, 5);
    if (rank.length) {
      linhas.push("🏆 Quem mais postou: " + rank
        .map(([q, n]) => `${q}: ${n} postados`).join(" • "));
    }
  }
  if (top.length) {
    linhas.push("Top fontes: " +
      top.map(([f, n]) => `${f} (${n})`).join(" • "));
  }
  if (temTipo) {
    let t = `Tipos: Automático ${tAuto} • Sob demanda/links ${tSob}`;
    if (tBbb) t += ` • BBB24H ${tBbb}`;
    linhas.push(t);
  }
  return linhas.join("\n");
}

async function filaReal(env) {
  // A contagem REAL da fila (pedido dele, 2026-12-10): as
  // "cascas fantasmas" — execuções em queued com 0 tarefas
  // (jobs) — são IGNORADAS na contagem: nunca rodaram, não
  // vão rodar e a API do GitHub não apaga elas. NADA é
  // apagado nem cancelado aqui — é só leitura. Execução
  // de verdade tem ≥1 tarefa desde que entra na fila; se
  // a leitura das tarefas de uma execução falhar, ela
  // conta como real (não esconde o que não deu pra
  // conferir). Devolve { reais, fantasmas } ou null.
  const r = await gh(env, "GET",
    `/repos/${REPO}/actions/workflows/${WF_FABRICA}/runs?status=queued&per_page=30`);
  if (r.status !== 200 || !r.dados) return null;
  let reais = 0, fantasmas = 0;
  for (const run of r.dados.workflow_runs || []) {
    const j = await gh(env, "GET",
      `/repos/${REPO}/actions/runs/${run.id}/jobs?per_page=1`);
    const total = j.dados && typeof j.dados.total_count === "number"
      ? j.dados.total_count : null;
    if (total === 0) fantasmas++;
    else reais++;
  }
  return { reais, fantasmas };
}

async function comandoStatusRemoto(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, estado } = await estadoFabrica(env);
  if (status !== 200 || estado === null) {
    await enviar(env, chat_id, "❌ Não consegui consultar a fábrica: " + erroGithub(status));
    return;
  }
  let rodando = "?", fila = "?";
  const e1 = await execucoesFabrica(env, "in_progress");
  if (e1.status === 200) rodando = String(e1.ids.length);
  const fq = await filaReal(env);
  if (fq) {
    fila = String(fq.reais) + (fq.fantasmas
      ? ` (${fq.fantasmas} fantasma${fq.fantasmas > 1 ? "s" : ""} ignorada${fq.fantasmas > 1 ? "s" : ""})`
      : "");
  }
  const ligada = estado === "active";
  let resumo = null;
  try { resumo = await resumoPosts(env); } catch { resumo = null; }
  await enviar(env, chat_id,
    "🏭 Fábrica Oxente Visse (GitHub)\n\n" +
    `${ligada ? "🟢 LIGADA" : "🔴 DESLIGADA"}\n` +
    `Execuções rodando agora: ${rodando}\n` +
    `Execuções na fila: ${fila}\n\n` +
    "OPEN liga • OFF desliga • STATUS consulta • " +
    "BUSCAR <tema> produz um post do tema" +
    (resumo ? "\n\n" + resumo
            : "\n\n📊 Resumo dos posts indisponível agora."));
}

async function apagarMemoria(env, arq, chave, textoVazio, mensagem) {
  // Esvazia um arquivo-memória do repo com retry no 409 (a vigia
  // pode gravar no meio do caminho e o sha envelhece).
  let quantidade = null, status = 0;
  for (let i = 0; i < 3; i++) {
    const l = await lerListaRepo(env, arq, chave);
    status = l.status;
    if (status !== 200 || !l.sha) return { status, quantidade };
    if (l.qtd !== null) quantidade = l.qtd;
    const g = await gravarArquivoRepo(env, arq, textoVazio, l.sha, mensagem);
    status = g.status;
    if (status !== 409) return { status, quantidade };
  }
  return { status, quantidade };
}

async function comandoDestravar(env, chat_id) {
  // DESTRAVAR (pedido dele, 2026-12-10): tenta limpar as
  // execuções PRESAS na fila da fábrica — as "cascas
  // fantasmas": entraram na fila com a fábrica desligada,
  // têm 0 tarefas, nunca rodaram e a API do GitHub costuma
  // recusar o cancelamento delas (409). Quem tá esperando
  // de verdade (entrou DEPOIS da execução que tá rodando)
  // NÃO é tocado. Não mexe no posted.json, nas métricas,
  // nas fontes nem nos acessos — é só a fila.
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  if (!temNivel(await nivelDoUsuario(env, chat_id), "gestor")) {
    await enviar(env, chat_id, "🔒 Destravar a fila é de gestor pra cima.");
    return;
  }
  const rod = await gh(env, "GET",
    `/repos/${REPO}/actions/workflows/${WF_FABRICA}/runs?status=in_progress&per_page=10`);
  const rodando = rod.status === 200 && rod.dados
    ? (rod.dados.workflow_runs || []) : [];
  const marco = rodando.length
    ? Math.min(...rodando.map((r) => Date.parse(r.created_at) || Infinity))
    : null;
  const presas = [];
  for (const stt of ["queued", "pending"]) {
    const r = await gh(env, "GET",
      `/repos/${REPO}/actions/workflows/${WF_FABRICA}/runs?status=${stt}&per_page=30`);
    if (r.status !== 200 || !r.dados) {
      await enviar(env, chat_id,
        "❌ Não consegui ler a fila da fábrica: " + erroGithub(r.status));
      return;
    }
    for (const run of r.dados.workflow_runs || []) {
      const criada = Date.parse(run.created_at) || 0;
      // Presa = entrou ANTES da execução que tá rodando
      // (foi pulada pela fila) ou tá esperando há mais de
      // 30 min sem nada rodando. Mais nova que a rodando =
      // espera legítima, não toca.
      const pulada = marco !== null && criada < marco;
      const orfa = marco === null && criada < Date.now() - 30 * 60000;
      if (pulada || orfa) presas.push(run);
    }
  }
  if (!presas.length) {
    await enviar(env, chat_id,
      "✅ Fila limpa: nenhuma execução presa. " +
      "(Quem tá esperando atrás da que tá rodando é espera normal, não mexi.)");
    return;
  }
  let canceladas = 0;
  const recusadas = [];
  for (const run of presas) {
    let ok = false;
    for (const rota of ["cancel", "force-cancel"]) {
      const r = await gh(env, "POST",
        `/repos/${REPO}/actions/runs/${run.id}/${rota}`);
      if (r.status === 202 || r.status === 200) { ok = true; break; }
    }
    if (ok) canceladas++;
    else recusadas.push(run.id);
  }
  if (!recusadas.length) {
    await enviar(env, chat_id,
      `✅ DESTRAVAR feito: cancelei ${canceladas} ` +
      "execução(ões) presa(s) — a fila zerou.");
    return;
  }
  let msg = "🧹 DESTRAVAR: ";
  if (canceladas) msg += `cancelei ${canceladas} presa(s), mas `;
  msg += `o GitHub recusou apagar ${recusadas.length} ` +
    "casca(s) fantasma (" + recusadas.join(", ") + "). " +
    "Elas têm 0 tarefas, nunca rodaram e NÃO bloqueiam nada " +
    "— a fábrica produz normalmente com elas lá. A API não " +
    "apaga essas: elas só somem pela tela do GitHub " +
    "(Actions → a execução → cancelar) ou expiram sozinhas. " +
    "Enquanto existirem, o STATUS mostra a fila contando elas.";
  await enviar(env, chat_id, msg);
}

async function comandoZerar(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const p = await lerListaRepo(env, "posted.json", "eventos");
  if (p.status === 403 || p.status === 404) { await enviar(env, chat_id, MSG_SEM_PERMISSAO_CONTENTS); return; }
  if (p.status !== 200 || p.qtd === null) {
    await enviar(env, chat_id, "❌ Não consegui ler a memória da fábrica: " + erroGithub(p.status));
    return;
  }
  const f = await lerListaRepo(env, "fila_central.json", "fila");
  if (f.status === 403 || f.status === 404) { await enviar(env, chat_id, MSG_SEM_PERMISSAO_CONTENTS); return; }
  if (f.status !== 200 || f.qtd === null) {
    await enviar(env, chat_id, "❌ Não consegui ler a fila da BBB24H: " + erroGithub(f.status));
    return;
  }
  const { dados, sha } = await lerEstado(env);
  if (p.qtd === 0 && f.qtd === 0) {
    dados.zerar = null;
    await gravarEstado(env, dados, sha);
    await enviar(env, chat_id, "🧹 A memória da fábrica já tá zerada e a fila da BBB24H tá vazia — nada pra apagar.");
    return;
  }
  dados.zerar = { chat_id, quantidade: p.qtd, quantidade_fila: f.qtd,
                  quando: Math.floor(Date.now() / 1000) };
  await gravarEstado(env, dados, sha);
  await enviar(env, chat_id,
    `⚠️ ZERAR apaga a memória da fábrica: são ${p.qtd} evento(s) ` +
    "gravados — é essa memória que impede assunto repetido.\n\n" +
    `Junto, limpa a fila da BBB24H: ${f.qtd} post(s) esperando ` +
    "produção lá.\n\n" +
    "Se zerar, a fábrica esquece tudo que já entregou e pode " +
    "repetir assunto antigo. Junto, eu desligo a fábrica.\n\n" +
    "Pra confirmar, manda: ZERAR SIM\n" +
    "(vale por 5 minutos — sem a confirmação, nada acontece)");
}

async function comandoZerarConfirmar(env, chat_id) {
  const { dados, sha } = await lerEstado(env);
  const pendente = dados.zerar;
  dados.zerar = null;
  await gravarEstado(env, dados, sha);
  if (!pendente || pendente.chat_id !== chat_id ||
      Math.floor(Date.now() / 1000) - Number(pendente.quando || 0) > ZERAR_VALIDADE_S) {
    await enviar(env, chat_id,
      "Não tem nenhum ZERAR esperando confirmação. Manda ZERAR " +
      "primeiro que eu te mostro quantos eventos seriam apagados.");
    return;
  }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const des = await desligarFabrica(env);
  if (des.status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui desligar a fábrica, então NÃO mexi na memória: " + erroGithub(des.status));
    return;
  }
  const mem = await apagarMemoria(env, "posted.json", "eventos", POSTED_VAZIO,
                                  "ZERAR: memória da fábrica limpa pelo bot");
  if (mem.status === 403 || mem.status === 404) {
    await enviar(env, chat_id, "🔴 Fábrica DESLIGADA, mas a memória NÃO foi zerada.\n\n" + MSG_SEM_PERMISSAO_CONTENTS);
    return;
  }
  if (mem.status !== 200 && mem.status !== 201) {
    await enviar(env, chat_id, "🔴 Fábrica DESLIGADA, mas a gravação da memória vazia falhou: " + erroGithub(mem.status));
    return;
  }
  const quantidade = mem.quantidade !== null ? mem.quantidade : Number(pendente.quantidade || 0);
  const fila = await apagarMemoria(env, "fila_central.json", "fila", FILA_VAZIA,
                                   "ZERAR: fila da BBB24H limpa pelo bot");
  if (fila.status !== 200 && fila.status !== 201) {
    const detalhe = (fila.status === 403 || fila.status === 404)
      ? MSG_SEM_PERMISSAO_CONTENTS : erroGithub(fila.status);
    await enviar(env, chat_id, "🔴 Fábrica DESLIGADA e memória ZERADA, mas a fila da BBB24H NÃO foi limpa.\n\n" + detalhe);
    return;
  }
  const qtdFila = fila.quantidade !== null ? fila.quantidade : Number(pendente.quantidade_fila || 0);
  let texto = `🧹 Memória ZERADA: ${quantidade} evento(s) apagados e a fila da BBB24H limpa (${qtdFila} post(s) removidos)`;
  if (des.canceladas) texto += `; cancelei ${des.canceladas} execução(ões)`;
  texto += ". Fábrica DESLIGADA — a partir de agora ela não lembra de nenhum assunto antigo.\n\nPra voltar a produzir: OPEN";
  await enviar(env, chat_id, texto);
}


async function disparoAchadinhoVerificado(env, inputs) {
  // Dispara o sob-demanda e confere se a execução
  // nasceu com tarefas (jobs ≥ 1). Casca fantasma
  // (0 jobs com a fila livre) = redispara UMA vez.
  // Se outra execução está produzindo ou esperando
  // na frente, a espera da nossa é legítima — não
  // julga nem redispara. Leitura falhou = não julga.
  // Só o ACHADINHO usa (correção 2026-12-11).
  let st = await dispararSobDemanda(env, inputs);
  if (st !== 204) return st;
  let alvo = null;
  for (let i = 0; i < 3 && !alvo; i++) {
    const r = await gh(env, "GET",
      api(`${WF_SOBDEMANDA}/runs?per_page=5`));
    if (r.status === 200 && r.dados) {
      const runs = (r.dados.workflow_runs || [])
        .filter((x) => x.event === "workflow_dispatch");
      if (runs.length &&
          Date.now() - (Date.parse(runs[0].created_at)
            || 0) < 180000) {
        alvo = runs[0];
      }
    }
    if (!alvo) {
      await new Promise((res) => setTimeout(res, 4000));
    }
  }
  if (!alvo) return st;
  const producao = await gh(env, "GET",
    api(`${WF_SOBDEMANDA}/runs?status=in_progress`
      + "&per_page=5"));
  if (producao.status === 200 && producao.dados &&
      (producao.dados.workflow_runs || [])
        .some((x) => x.id !== alvo.id)) {
    return st;
  }
  const fila = await gh(env, "GET",
    api(`${WF_SOBDEMANDA}/runs?status=queued`
      + "&per_page=10"));
  if (fila.status === 200 && fila.dados &&
      (fila.dados.workflow_runs || []).some((x) =>
        x.id !== alvo.id &&
        (Date.parse(x.created_at) || 0)
          <= (Date.parse(alvo.created_at) || 0))) {
    return st;
  }
  for (let i = 0; i < 3; i++) {
    const j = await gh(env, "GET",
      `/repos/${REPO}/actions/runs/${alvo.id}`
      + "/jobs?per_page=1");
    const total = j.dados
      && typeof j.dados.total_count === "number"
      ? j.dados.total_count : null;
    if (total === null || total >= 1) return st;
    if (i < 2) {
      await new Promise((res) => setTimeout(res, 4000));
    }
  }
  // Nasceu fantasma: redispara uma vez.
  st = await dispararSobDemanda(env, inputs);
  return st;
}

async function comandoAchadinho(env, chatId, link,
    fotoFileId, videoFileId) {
  if (!ACHADINHO_ATIVO) {
    await enviar(env, chatId, MSG_ACHADINHO_OFF);
    return;
  }
  // Confirmação IMEDIATA no chat (correção
  // 2026-12-11): ele sabe na hora que o comando
  // chegou, antes de qualquer disparo.
  await enviar(env, chatId, "⏳ Gerando achadinho...");
  let host = "";
  try { host = new URL(link).hostname.toLowerCase(); }
  catch (e) { /* link inválido cai na orientação */ }
  const ehShopee = /(^|\.)shopee\.[a-z.]+$/.test(host)
    || host === "shope.ee";
  const ehId = /^id:\d{6,}$/.test(link || "");
  const ehCod = /^cod:[A-Za-z0-9]{3}-[A-Za-z0-9]{3}-[A-Za-z0-9]{3}$/
    .test(link || "");
  if (!ehShopee && !ehId && !ehCod) {
    await enviar(env, chatId,
      "🛍️ Esse link não parece ser da Shopee. "
      + "Manda assim: ACHADINHO <link do produto> "
      + "— vale o link completo, o encurtado, ou o "
      + "código no formato <loja>.<produto>");
    return;
  }
  const inputsAch = { modo: "achadinho", tema: link };
  if (fotoFileId) inputsAch.foto_file_id = fotoFileId;
  if (videoFileId) inputsAch.video_file_id = videoFileId;
  const st = await disparoAchadinhoVerificado(env,
    inputsAch);
  if (st === 204) {
    await enviar(env, chatId,
      "🛍️ Achadinho a caminho! Vou extrair o produto, "
      + "montar o vídeo no padrão da casa e entregar "
      + "aqui com os botões ✅/❌ e ✂️/📜. Não posto "
      + "nada no Instagram.");
  } else {
    await enviar(env, chatId,
      "⚠️ Não consegui disparar o ACHADINHO agora "
      + "(a fábrica respondeu " + st + "). Tenta de "
      + "novo em instantes.");
  }
}

async function comandoBuscar(env, chat_id, tema) {
  tema = (tema || "").trim();
  if (!tema) { await enviar(env, chat_id, "🔍 Manda o tema junto, assim: BUSCAR fazenda"); return; }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const status = await dispararSobDemanda(env, { modo: "buscar", tema });
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui disparar a busca: " + erroGithub(status));
    return;
  }
  await enviar(env, chat_id,
    `🔍 Correndo atrás de: ${tema} 🏃\n\n` +
    "Disparei a busca na fábrica. Se tiver matéria fresca desse " +
    "tema, o post chega aqui em alguns minutos (vídeo e legenda " +
    "separados). Se não tiver nada fresco e seguro, a fábrica " +
    "não inventa — aí é só tentar outro tema ou pedir de novo " +
    "daqui a pouco.");
}

const RE_POST_X = /(?:https?:\/\/)?(?:www\.)?(?:x\.com|twitter\.com)\/([A-Za-z0-9_]+)\/status\/(\d+)/i;

async function comandoFonteCentral(env, chat_id, url, modoLegenda) {
  const m = RE_POST_X.exec(url || "");
  const conta = m ? m[1].toLowerCase() : "";
  const nome = NOMES_BBB24H[conta] || "Central Reality";
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const inputs = { url };
  if (["copiar", "video", "nova"].includes(modoLegenda)) inputs.legenda = modoLegenda;
  const status = await dispararBbb24h(env, inputs);
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui mandar o link pra função BBB24H: " + erroGithub(status));
    return;
  }
  const detalhe = {
    copiar: "\n\nLegenda no modo copiar: o texto original do post, sem reescrever.",
    video: "\n\nLegenda no modo vídeo: compreendendo o vídeo do post.",
    nova: "\n\nLegenda no modo nova: uma legenda nova compreendendo o post.",
  }[modoLegenda || ""] || "";
  await enviar(env, chat_id,
    "📺 Recebi o link e mandei pra função BBB24H produzir esse " +
    `post da ${nome}.\n\n` +
    "Ela NÃO depende da fábrica estar ligada. Quando ficar " +
    "pronto, chega aqui no formato dela: o alerta POST NOW, a " +
    "mídia (Reel ou carrossel) e a legenda, tudo em mensagens " +
    "separadas. Se o post não puder ser lido ou não render, a " +
    "BBB24H avisa aqui também." + detalhe);
}

async function comandoFonte(env, chat_id, url, modoLegenda) {
  url = (url || "").trim();
  if (!url) {
    await enviar(env, chat_id, "🔗 Cola o link do post do X que eu mando a fábrica produzir ele.");
    return;
  }
  const m = RE_POST_X.exec(url);
  if (m && CONTAS_BBB24H.has(m[1].toLowerCase())) {
    await comandoFonteCentral(env, chat_id, url, modoLegenda);
    return;
  }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  // Sem trava de fábrica: o link roda no workflow dedicado
  // sob-demanda.yml, igual ao CRIAR e ao BUSCAR — funciona
  // com a fábrica em OFF (pedido do dono, 2026-12-10).
  const inputs = { modo: "fonte", tema: url };
  if (["copiar", "video", "nova"].includes(modoLegenda)) inputs.legenda_central = modoLegenda;
  const status = await dispararSobDemanda(env, inputs);
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui mandar o link pra produção: " + erroGithub(status));
    return;
  }
  const detalhe = {
    copiar: "\n\nLegenda no modo copiar: o texto original do post, sem reescrever.",
    video: "\n\nLegenda no modo vídeo: sobre o que acontece no vídeo do post.",
    nova: "\n\nLegenda no modo nova: uma legenda nova sobre o post.",
  }[modoLegenda || ""] || "";
  await enviar(env, chat_id,
    "🔗 Recebi o link e mandei pra fábrica produzir esse post.\n\n" +
    "Quando ficar pronto, o vídeo e a legenda chegam aqui, " +
    "separados como sempre. Se o post não puder ser lido ou não " +
    "render um post válido, a fábrica avisa aqui também." + detalhe);
}

async function escolherOpcao(env, chat_id, batch, n) {
  // A ESCOLHA DA VITRINE (2026-12-11): ele tocou no
  // botão (ou mandou o número) — lê o opcoes.json do
  // repo, confere o batch (botão de vitrine velha não
  // vale), marca a opção como escolhida e dispara a
  // produção SÓ dela: pauta da fábrica vai pelo
  // sob-demanda (modo opcao, com o JSON dela); pauta
  // da vigia vai pelo disparo da vigia com a URL do
  // post (o caminho manual de sempre).
  if (!env.GITHUB_TOKEN) {
    await enviar(env, chat_id,
      "⚠️ Sem acesso ao GitHub agora — não consegui "
      + "ler a vitrine.");
    return;
  }
  const { status, texto, sha } = await lerArquivoRepo(
    env, "opcoes.json");
  if (status !== 200 || !texto) {
    await enviar(env, chat_id,
      "⚠️ Não achei a vitrine atual no repositório.");
    return;
  }
  let dados = null;
  try { dados = JSON.parse(texto); } catch { dados = null; }
  if (!dados || !Array.isArray(dados.opcoes)) {
    await enviar(env, chat_id,
      "⚠️ A vitrine atual tá ilegível — espera a "
      + "próxima que eu te mando.");
    return;
  }
  if (batch && String(dados.batch) !== String(batch)) {
    await enviar(env, chat_id,
      "⌛ Essa vitrine já foi substituída por uma "
      + "mais nova, amor — escolhe na lista atual.");
    return;
  }
  const op = dados.opcoes.find(
    (o) => Number(o.n) === Number(n));
  if (!op) {
    await enviar(env, chat_id,
      "Não achei esse número na vitrine atual.");
    return;
  }
  if (op.escolhida) {
    await enviar(env, chat_id,
      "Essa pauta já foi escolhida — já mandei "
      + "produzir ela. 💛");
    return;
  }
  op.escolhida = true;
  await gravarArquivoRepo(env, "opcoes.json",
    JSON.stringify(dados, null, 2), sha,
    "vitrine: opção " + n + " escolhida pelo dono");
  let st;
  if (dados.origem === "vigia") {
    st = await dispararBbb24h(env, { url: op.link });
  } else {
    st = await dispararSobDemanda(env, {
      modo: "opcao",
      opcao: JSON.stringify({
        titulo: op.titulo, resumo: op.resumo || "",
        fonte: op.fonte, link: op.link || "" }) });
  }
  if (st !== 204) {
    await enviar(env, chat_id,
      "⚠️ Não consegui disparar a produção dessa "
      + "pauta: " + erroGithub(st));
    return;
  }
  await enviar(env, chat_id,
    "✅ Produzindo a pauta que você escolheu:\n\n"
    + (op.titulo || "") + "\n\n"
    + "Ela chega aqui daqui a pouco, com os botões.");
}

async function comandoGerarLote(env, chat_id, qtd) {
  // LOTE (2026-12-11): o dono dita quantos posts quer
  // ("GERAR 5 POSTS") e o bot dispara esse tanto de
  // produções do ciclo normal pelo sob-demanda — um
  // post por execução, na fila própria dele. A FÁBRICA
  // (fabrica.yml) NÃO é ligada nem tocada: o lote roda
  // avulso e acaba sozinho quando as execuções
  // terminam. Máximo de 10 por lote.
  if (!env.GITHUB_TOKEN) {
    await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM);
    return;
  }
  let n = Number.isFinite(qtd) ? Math.trunc(qtd) : 0;
  if (n < 1) {
    await enviar(env, chat_id,
      "🏭 Manda a quantidade junto, assim: GERAR 5 POSTS "
      + "(de 1 a 10 por lote).");
    return;
  }
  let limitado = "";
  if (n > 10) {
    n = 10;
    limitado = " (limitei a 10, que é o máximo por lote)";
  }
  // UM disparo só, com a quantidade no input qtd
  // (2026-12-11): o desenho antigo disparava N
  // execuções e o grupo de concorrência do GitHub
  // cancelava quase todas na fila (de 10, sobravam
  // 2) — agora a execução única produz o lote
  // inteiro em sequência, com a dedup valendo entre
  // um post e outro, e manda o resumo no fim.
  const st = await dispararSobDemanda(env,
    { modo: "lote", qtd: String(n) });
  if (st !== 204) {
    await enviar(env, chat_id,
      "⚠️ Não consegui disparar o lote agora — o GitHub "
      + "não aceitou o disparo. Tenta de novo daqui a "
      + "pouco.");
    return;
  }
  await enviar(env, chat_id,
    `🏭 Lote de ${n} post(s) disparado!${limitado}\n\n`
    + "Eles vão chegando um por um aqui, com os botões, "
    + "no padrão do ciclo normal — e no fim eu te mando "
    + "o resumo do lote. A fábrica continua como está "
    + "— o lote roda avulso, pelo sob demanda, e acaba "
    + "sozinho quando terminar.");
}

async function comandoBbb24h(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const status = await dispararBbb24h(env, { modo: "ultimos5" });
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui acionar a BBB24H: " + erroGithub(status));
    return;
  }
  await enviar(env, chat_id,
    "📺 BBB24H acionada! Mandei buscar os 5 posts mais recentes " +
    "da Central Reality.\n\n" +
    "Os que ainda não foram entregues chegam aqui um por um, no " +
    "formato POST NOW (alerta, mídia e legenda separados). Post " +
    "já entregue não repete — e não precisa da fábrica ligada " +
    "pra isso.");
}

// ----------------------------------------------------------------
// Fontes (fontes.json)
// ----------------------------------------------------------------

async function lerFontes(env) {
  const { status, sha, texto } = await lerArquivoRepo(env, "fontes.json");
  if (status !== 200 || texto === null) return { status, sha, fontes: null };
  try {
    const dados = JSON.parse(texto);
    let fontes = Array.isArray(dados) ? dados : dados.fontes;
    if (!Array.isArray(fontes)) fontes = [];
    return { status, sha, fontes };
  } catch {
    return { status, sha, fontes: null };
  }
}

async function comandoFontes(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, fontes } = await lerFontes(env);
  if (fontes === null) {
    await enviar(env, chat_id, "❌ Não consegui ler o fontes.json: " + erroConteudo(status));
    return;
  }
  if (!fontes.length) {
    await enviar(env, chat_id, "📰 O fontes.json tá vazio — a fábrica segue com a lista embutida de sempre.");
    return;
  }
  const linhas = ["📰 FONTES DA FÁBRICA:"];
  for (const f of fontes) {
    linhas.push(`• ${f.nome || "?"} — ${f.ativa !== false ? "✅ ativa" : "⏸️ pausada"}`);
  }
  linhas.push("\nADD FONTE <nome> <link> adiciona • TIRAR FONTE <nome> pausa • ATIVAR FONTE <nome> reativa • REMOVER FONTE <nome> exclui");
  await enviar(env, chat_id, linhas.join("\n"));
}

async function descobrirFeed(url) {
  let html = "";
  try {
    const r = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0 (bot Oxente)" }, redirect: "follow" });
    html = await r.text();
  } catch { return null; }
  if (!html) return null;
  const inicio = html.trimStart().slice(0, 300).toLowerCase();
  if (inicio.includes("<rss") || inicio.includes("<feed")) return url;
  const m = html.match(/<link[^>]+type=["']application\/(?:rss|atom)\+xml["'][^>]*>/i);
  if (m) {
    const h = m[0].match(/href=["']([^"']+)["']/i);
    if (h) { try { return new URL(h[1], url).href; } catch { return h[1]; } }
  }
  return null;
}

async function comandoAddFonte(env, chat_id, nome, link) {
  nome = (nome || "").trim();
  link = (link || "").trim();
  if (!nome || !link.startsWith("http")) {
    await enviar(env, chat_id, "📰 Assim: ADD FONTE <nome> <link do site ou do feed RSS>");
    return;
  }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  let feed = null, capa = link;
  const baixo = link.toLowerCase();
  if (baixo.endsWith(".xml") || baixo.endsWith(".rss") || baixo.includes("feed") || baixo.includes("rss")) {
    feed = link;
    try { const p = new URL(link); capa = `${p.protocol}//${p.host}/`; } catch { /* capa = link */ }
  } else {
    feed = await descobrirFeed(link);
  }
  if (!feed) {
    await enviar(env, chat_id, "❌ Não achei o feed RSS desse site — manda o link direto do feed (RSS/XML) que eu cadastro.");
    return;
  }
  const { status, sha, fontes } = await lerFontes(env);
  if (fontes === null || !sha) {
    await enviar(env, chat_id, "❌ Não consegui ler o fontes.json: " + erroConteudo(status));
    return;
  }
  for (const f of fontes) {
    if (String(f.nome || "").toLowerCase() === nome.toLowerCase() ||
        (f.feeds || []).includes(feed)) {
      await enviar(env, chat_id, f.ativa === false
        ? `📰 A fonte '${f.nome}' já tá cadastrada (e tá pausada) — pra reativar: ATIVAR FONTE ${f.nome}.`
        : `📰 A fonte '${nome}' já tá cadastrada.`);
      return;
    }
  }
  fontes.push({ nome, fonte: nome, capa, feeds: [feed], ativa: true });
  const g = await gravarArquivoRepo(env, "fontes.json",
                                    JSON.stringify({ fontes }, null, 2), sha,
                                    `ADD FONTE pelo bot: ${nome}`);
  if (g.status !== 200 && g.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui gravar a fonte: " + erroConteudo(g.status));
    return;
  }
  await enviar(env, chat_id, `✅ Fonte '${nome}' adicionada! Feed: ${feed}\nEla entra na próxima produção da fábrica.`);
}

async function comandoTirarFonte(env, chat_id, nome) {
  nome = (nome || "").trim();
  if (!nome) { await enviar(env, chat_id, "📰 Assim: TIRAR FONTE <nome>"); return; }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, sha, fontes } = await lerFontes(env);
  if (fontes === null || !sha) {
    await enviar(env, chat_id, "❌ Não consegui ler o fontes.json: " + erroConteudo(status));
    return;
  }
  const alvo = fontes.find((f) => String(f.nome || "").toLowerCase() === nome.toLowerCase());
  if (!alvo) {
    await enviar(env, chat_id, `📰 Não achei a fonte '${nome}' — manda FONTES pra ver a lista.`);
    return;
  }
  if (alvo.ativa === false) {
    await enviar(env, chat_id, `⏸️ A fonte '${alvo.nome}' já tá pausada. Pra reativar: ATIVAR FONTE ${alvo.nome}.`);
    return;
  }
  alvo.ativa = false;
  const g = await gravarArquivoRepo(env, "fontes.json",
                                    JSON.stringify({ fontes }, null, 2), sha,
                                    `TIRAR FONTE pelo bot: ${alvo.nome}`);
  if (g.status !== 200 && g.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui gravar: " + erroConteudo(g.status));
    return;
  }
  await enviar(env, chat_id, `⏸️ Fonte '${alvo.nome}' pausada — a fábrica não usa mais ela.`);
}

async function comandoAtivarFonte(env, chat_id, nome) {
  nome = (nome || "").trim();
  if (!nome) { await enviar(env, chat_id, "📰 Assim: ATIVAR FONTE <nome>"); return; }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, sha, fontes } = await lerFontes(env);
  if (fontes === null || !sha) {
    await enviar(env, chat_id, "❌ Não consegui ler o fontes.json: " + erroConteudo(status));
    return;
  }
  const alvo = fontes.find((f) => String(f.nome || "").toLowerCase() === nome.toLowerCase());
  if (!alvo) {
    await enviar(env, chat_id, `📰 Não achei a fonte '${nome}' — manda FONTES pra ver a lista.`);
    return;
  }
  if (alvo.ativa !== false) {
    await enviar(env, chat_id, `✅ A fonte '${alvo.nome}' já tá ativa.`);
    return;
  }
  alvo.ativa = true;
  const g = await gravarArquivoRepo(env, "fontes.json",
                                    JSON.stringify({ fontes }, null, 2), sha,
                                    `ATIVAR FONTE pelo bot: ${alvo.nome}`);
  if (g.status !== 200 && g.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui gravar: " + erroConteudo(g.status));
    return;
  }
  await enviar(env, chat_id, `▶️ Fonte '${alvo.nome}' reativada — a fábrica volta a usar ela.`);
}

async function comandoRemoverFonte(env, chat_id, nome) {
  nome = (nome || "").trim();
  if (!nome) { await enviar(env, chat_id, "🗑️ Assim: REMOVER FONTE <nome> (ou EXCLUIR FONTE <nome>)"); return; }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, sha, fontes } = await lerFontes(env);
  if (fontes === null || !sha) {
    await enviar(env, chat_id, "❌ Não consegui ler o fontes.json: " + erroConteudo(status));
    return;
  }
  const idx = fontes.findIndex((f) => String(f.nome || "").toLowerCase() === nome.toLowerCase());
  if (idx < 0) {
    await enviar(env, chat_id, `📰 Não achei a fonte '${nome}' — manda FONTES pra ver a lista.`);
    return;
  }
  const removida = fontes.splice(idx, 1)[0];
  const g = await gravarArquivoRepo(env, "fontes.json",
                                    JSON.stringify({ fontes }, null, 2), sha,
                                    `REMOVER FONTE pelo bot: ${removida.nome}`);
  if (g.status !== 200 && g.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui gravar: " + erroConteudo(g.status));
    return;
  }
  await enviar(env, chat_id, `🗑️ Fonte '${removida.nome}' removida do cadastro — a fábrica não usa mais ela e ela sai da lista. Pra voltar, é só ADD FONTE <nome> <link> de novo.`);
}

// ----------------------------------------------------------------
// Logo do anunciante
// ----------------------------------------------------------------

async function comandoLogoAnunciante(env, chat_id, bruto) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const atual = await lerArquivoRepo(env, "assets/logo_anunciante.png");
  const g = await gravarBinarioRepo(env, "assets/logo_anunciante.png", bruto,
                                    atual.sha, "LOGO ANUNCIANTE gravada pelo bot");
  if (g.status !== 200 && g.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui gravar a logo: " + erroConteudo(g.status));
    return;
  }
  await enviar(env, chat_id,
    "🖼️ Logo do anunciante gravada! As próximas capas saem com " +
    "ela na faixa, no lugar do 'SUA LOGO AQUI'. Pra voltar ao " +
    "texto: TIRAR ANUNCIANTE.");
}

async function comandoTirarAnunciante(env, chat_id) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const { status, sha } = await lerArquivoRepo(env, "assets/logo_anunciante.png");
  if (status === 404 || !sha) {
    await enviar(env, chat_id, "🖼️ Não tem logo de anunciante gravada agora — a faixa já tá no 'SUA LOGO AQUI'.");
    return;
  }
  const d = await apagarArquivoRepo(env, "assets/logo_anunciante.png", sha,
                                    "TIRAR ANUNCIANTE pelo bot");
  if (d.status !== 200 && d.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui apagar a logo: " + erroConteudo(d.status));
    return;
  }
  await enviar(env, chat_id, "🗑️ Logo do anunciante apagada — a faixa da capa voltou pro 'SUA LOGO AQUI'.");
}

// ----------------------------------------------------------------
// Fotos guardadas + CRIAR
// ----------------------------------------------------------------

async function guardarFoto(env, chat_id, bruto) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const caminho = `uploads/guardada-${Math.floor(Date.now() / 1000)}.jpg`;
  const g = await gravarBinarioRepo(env, caminho, bruto, null, "foto guardada pelo bot");
  if (g.status !== 200 && g.status !== 201) {
    await enviar(env, chat_id, "❌ Não consegui guardar a foto: " + erroConteudo(g.status));
    return;
  }
  const { dados, sha } = await lerEstado(env);
  const agora = Math.floor(Date.now() / 1000);
  dados.fotos = (dados.fotos || []).filter((f) => agora - Number(f.quando || 0) < 600);
  dados.fotos.push({ caminho, quando: agora, de: String(chat_id) });
  await gravarEstado(env, dados, sha);
  const minhasFotos = dados.fotos
    .filter((f) => String(f.de || "") === String(chat_id)).length;
  await enviar(env, chat_id,
    `📷 Foto guardada (${minhasFotos})! Agora manda CRIAR ` +
    "POST <assunto> ou CRIAR CARROSSEL <assunto> que eu uso ela " +
    "— vale por 10 min. Pra gravar a logo do anunciante, manda " +
    "a foto com a legenda LOGO ANUNCIANTE.");
}

async function fotosGuardadas(env, chat_id) {
  // POR PESSOA (2026-12-11): com vários agentes e
  // administradores, o CRIAR de um só consome as fotos
  // que ELE guardou — a foto de um colega nunca entra
  // no post de outro. O consumo limpa só as fotos de
  // quem chamou (e qualquer foto vencida).
  const { dados, sha } = await lerEstado(env);
  const agora = Math.floor(Date.now() / 1000);
  const tid = String(chat_id);
  const validas = (dados.fotos || [])
    .filter((f) => String(f.de || "") === tid &&
      agora - Number(f.quando || 0) < 600)
    .map((f) => f.caminho);
  if ((dados.fotos || []).length) {
    dados.fotos = (dados.fotos || [])
      .filter((f) => String(f.de || "") !== tid &&
        agora - Number(f.quando || 0) < 600);
    await gravarEstado(env, dados, sha);
  }
  return validas;
}

async function guardarVideo(env, chat_id, fileId) {
  // O vídeo NÃO é baixado aqui: guarda só o file_id por
  // 10 min — quem baixa é o produzir.py, pela API do
  // Telegram, quando o CRIAR POST disparar.
  const { dados, sha } = await lerEstado(env);
  const agoraV = Math.floor(Date.now() / 1000);
  // Vídeo guardado POR PESSOA (2026-12-11): o slot e a
  // lista do JUNTAR são de quem mandou — o vídeo de um
  // nunca cai no CRIAR nem no JUNTAR de outro.
  dados.video_por = dados.video_por || {};
  dados.video_por[String(chat_id)] = { file_id: fileId,
                                       quando: agoraV };
  delete dados.video;
  dados.videos = (dados.videos || [])
    .filter((v) => agoraV - Number(v.quando || 0) < 600);
  dados.videos.push({ file_id: fileId, quando: agoraV,
                      de: String(chat_id) });
  dados.videos = dados.videos.slice(-3);
  await gravarEstado(env, dados, sha);
  await enviar(env, chat_id,
    "🎬 Vídeo guardado! Agora manda CRIAR POST <assunto> " +
    "que eu produzo o Reel com ele: os cortes do vídeo no " +
    "nosso template, com narração e legenda do assunto — " +
    "vale por 10 min.");
}

async function videoGuardado(env, chat_id) {
  const { dados, sha } = await lerEstado(env);
  const tid = String(chat_id);
  const por = dados.video_por || {};
  const v = por[tid];
  if (!v) return "";
  delete por[tid];
  dados.video_por = por;
  await gravarEstado(env, dados, sha);
  const agora = Math.floor(Date.now() / 1000);
  return agora - Number(v.quando || 0) < 600
    ? (v.file_id || "") : "";
}

async function videosRecentesIds(env, chat_id) {
  const { dados } = await lerEstado(env);
  const agora = Math.floor(Date.now() / 1000);
  const tid = String(chat_id);
  return (dados.videos || [])
    .filter((v) => String(v.de || "") === tid &&
      agora - Number(v.quando || 0) < 600)
    .map((v) => v.file_id)
    .filter(Boolean);
}

async function dispararJuntar(env, chat_id, fid1, fid2) {
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const status = await dispararSobDemanda(env, {
    modo: "juntar", video_file_id: fid1, video_file_id_2: fid2,
  });
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui disparar a junção: " + erroGithub(status));
    return;
  }
  const { dados, sha } = await lerEstado(env);
  dados.videos = (dados.videos || [])
    .filter((v) => String(v.de || "") !== String(chat_id));
  await gravarEstado(env, dados, sha);
  await enviar(env, chat_id,
    "🎬 JUNTAR disparado: vou baixar os dois vídeos, unir " +
    "em sequência e devolver o vídeo unido aqui nesta " +
    "conversa.");
}

async function dispararDireto(env, chat_id, titulo,
                              videoFileId) {
  // TÍTULO + VÍDEO PRONTO (2026-12-12): montagem DIRETA
  // no template — a fábrica (modo=direto) encaixa o
  // vídeo intacto, com o áudio original, sem narração,
  // e o título dele vira a chamada do post.
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  const status = await dispararSobDemanda(env, {
    modo: "direto", tema: titulo, video_file_id: videoFileId,
  });
  if (status !== 204) {
    await enviar(env, chat_id, "❌ Não consegui disparar a montagem direta: " + erroGithub(status));
    return;
  }
  await enviar(env, chat_id,
    `🎬 Montagem direta disparada: '${titulo}' — o vídeo `
    + "vai intacto pro template, com o áudio original "
    + "dele e sem narração. O post pronto chega aqui, "
    + "vídeo e legenda separados.");
}

async function tituloPendente(env, chat_id) {
  // O título que ele mandou ANTES do vídeo (vale 10
  // min): lê e CONSOME — o par título+vídeo anda em
  // qualquer ordem.
  const { dados, sha } = await lerEstado(env);
  const mapa = dados.titulos_pendentes || {};
  const reg = mapa[String(chat_id)];
  if (!reg) return "";
  delete mapa[String(chat_id)];
  dados.titulos_pendentes = mapa;
  await gravarEstado(env, dados, sha);
  const agora = Math.floor(Date.now() / 1000);
  return agora - Number(reg.quando || 0) < 600
    ? (reg.titulo || "") : "";
}

async function comandoTituloVideo(env, chat_id, titulo) {
  titulo = (titulo || "").trim();
  if (!titulo) {
    await enviar(env, chat_id,
      "🎬 Assim: TÍTULO <o título> — junto do vídeo "
      + "pronto (na legenda dele) ou logo antes/depois "
      + "dele.");
    return;
  }
  const fid = await videoGuardado(env, chat_id);
  if (fid) {
    await dispararDireto(env, chat_id, titulo, fid);
    return;
  }
  const { dados, sha } = await lerEstado(env);
  dados.titulos_pendentes = dados.titulos_pendentes || {};
  dados.titulos_pendentes[String(chat_id)] = {
    titulo, quando: Math.floor(Date.now() / 1000) };
  await gravarEstado(env, dados, sha);
  await enviar(env, chat_id,
    `🎬 Título guardado: '${titulo}'. Agora manda o `
    + "vídeo pronto (vale por 10 min) que eu monto "
    + "ele direto no template — intacto, com o áudio "
    + "original e sem narração.");
}

async function comandoJuntar(env, chat_id) {
  const ids = await videosRecentesIds(env, chat_id);
  if (ids.length < 2) {
    await enviar(env, chat_id,
      "🎬 Pra JUNTAR eu preciso dos dois vídeos: manda um, " +
      "manda o outro logo em seguida e depois manda JUNTAR " +
      "— ou responde um vídeo com outro vídeo com a legenda " +
      "JUNTAR. Os vídeos valem por 10 min.");
    return;
  }
  await dispararJuntar(env, chat_id,
                        ids[ids.length - 2], ids[ids.length - 1]);
}

async function comandoCriar(env, chat_id, tipo, assunto, fotosBytes, fotosCaminhos, videoFileId = "") {
  assunto = (assunto || "").trim();
  const rotulo = tipo === "post" ? "CRIAR POST" : "CRIAR CARROSSEL";
  if (!assunto) {
    await enviar(env, chat_id, `✍️ Manda o assunto junto, assim: ${rotulo} gkay bbb`);
    return;
  }
  if (!env.GITHUB_TOKEN) { await enviar(env, chat_id, MSG_SEM_TOKEN_NUVEM); return; }
  // Sem trava de OFF: o CRIAR dispara sob demanda mesmo com
  // a fábrica desligada (dispararSobDemanda cuida disso).
  const caminhos = [...(fotosCaminhos || [])];
  if (fotosBytes && fotosBytes.length) {
    const base = Math.floor(Date.now() / 1000);
    for (let i = 0; i < fotosBytes.length; i++) {
      const caminho = `uploads/criar-${base}-${i + 1}.jpg`;
      const g = await gravarBinarioRepo(env, caminho, fotosBytes[i], null,
                                        `${rotulo}: foto do dono`);
      if (g.status !== 200 && g.status !== 201) {
        await enviar(env, chat_id, "❌ Não consegui guardar suas fotos no GitHub: " + erroConteudo(g.status));
        return;
      }
      caminhos.push(caminho);
    }
  }
  const inputs = { modo: tipo === "post" ? "criar_post" : "criar_carrossel", tema: assunto };
  if (caminhos.length) inputs.fotos = caminhos.join(",");
  if (videoFileId) inputs.video_file_id = videoFileId;
  const stDisp = await dispararSobDemanda(env, inputs);
  if (stDisp !== 204) {
    await enviar(env, chat_id, "❌ Não consegui disparar: " + erroGithub(stDisp));
    return;
  }
  // COM/SEM NARRAÇÃO (2026-12-12): a escolha vai no
  // assunto e quem decide é a fábrica — aqui é só o
  // eco na confirmação, pra ele ver o modo na hora.
  const minAssunto = assunto.toLowerCase();
  const temMidia = caminhos.length > 0 || !!videoFileId;
  let notaModo = "";
  if (temMidia && /sem (narração|narracao|locução|locucao|voz)/.test(minAssunto)) {
    notaModo = " — SEM NARRAÇÃO 🎙️🚫 (vídeo com o áudio "
      + "original ou fotos no template mudo)";
  } else if (temMidia && /com (narração|narracao|locução|locucao|voz)/.test(minAssunto)) {
    notaModo = " — COM NARRAÇÃO 🎙️";
  }
  await enviar(env, chat_id,
    `✍️ ${rotulo} '${assunto}' disparado na fábrica` +
    (caminhos.length ? " — com suas fotos!" : "") +
    (videoFileId ? " — com o seu vídeo! 🎬" : "") +
    notaModo +
    " O post pronto chega aqui nesta conversa, vídeo e legenda separados.");
}

// ----------------------------------------------------------------
// Acessos: ACESSOS / ADD ID / TIRAR ID / REINICIAR
// ----------------------------------------------------------------

async function comandoAcessos(env, chat_id) {
  if ((await nivelDoUsuario(env, chat_id)) !== "dono") {
    await enviar(env, chat_id, "🔒 Os acessos são só do CEO.");
    return;
  }
  const { dados } = await lerAcessos(env);
  const linhas = ["👥 ACESSOS — quem já entrou no bot\n"];
  const ids = Object.keys(dados.identidades);
  if (!ids.length) linhas.push("Ninguém ainda.");
  for (const id of ids) {
    const e = dados.identidades[id] || {};
    linhas.push(`• ${e.nome || "Sem nome"} — ${e.cargo || "?"}`
      + ` — ${id}${e.off ? " ⏸️ desativado" : ""}`);
  }
  linhas.push("\n🔑 SENHAS E CARGOS");
  for (const c of CARGOS) {
    const tem = dados.senhas[c] ? "definida ✅" : "sem senha ⚠️";
    const off = dados.cargos_off.includes(c)
      ? " ⏸️ cargo desativado" : "";
    linhas.push(`• ${c}: ${tem}${off}`);
  }
  const pessoais = dados.senhas_pessoais || [];
  if (pessoais.length) {
    linhas.push("\n🔑 SENHAS PESSOAIS (uma por pessoa)");
    for (const p of pessoais) {
      const quem = p.tid
        ? `${(dados.identidades[p.tid] || {}).nome || p.tid} (${p.tid})`
        : "aguardando o primeiro uso";
      linhas.push(`• ${p.cargo}: ${quem}`);
    }
  }
  linhas.push("\nPra liberar alguém: DEFINIR SENHA <CARGO> "
    + "<número> (senha do cargo, compartilhada) ou CRIAR "
    + "SENHA <CARGO> <número> (senha pessoal, de uma "
    + "pessoa só — vincula ao ID dela no primeiro uso).");
  await enviar(env, chat_id, linhas.join("\n"));
}

async function comandoAddId(env, chat_id) {
  await enviar(env, chat_id,
    "🔑 O acesso agora é por SENHA DE CARGO, não mais por "
    + "ID: DEFINIR SENHA <CARGO> <número> cria/troca a "
    + "senha e você passa ela pra pessoa — ela digita a "
    + "senha aqui e entra com o cargo, de qualquer conta "
    + "ou aparelho. ACESSOS mostra quem já entrou.");
}

async function comandoTirarId(env, chat_id) {
  await enviar(env, chat_id,
    "🔑 Pra cortar um acesso: DESATIVAR ACESSO <id> "
    + "(a pessoa para de entrar até você reativar) ou "
    + "DESATIVAR CARGO <CARGO> (corta o cargo inteiro). "
    + "ACESSOS mostra os IDs de quem já entrou.");
}

async function comandoDefinirSenha(env, chat_id, cargo, numero) {
  if (!CARGOS.includes(cargo) || !/^\d+$/.test(String(numero || ""))) {
    await enviar(env, chat_id,
      "🔑 Assim: DEFINIR SENHA <CARGO> <número> — ex.: "
      + "DEFINIR SENHA AGENTE 1234.");
    return;
  }
  const h = await hashSenha(numero);
  // A mesma senha em dois cargos confundiria o login:
  // se outro cargo já usa essa senha, avisa e não grava.
  let conflito = null;
  await atualizarAcessos(env, (d) => {
    for (const c of CARGOS) {
      if (c !== cargo && d.senhas[c] === h) conflito = c;
    }
    for (const p of (d.senhas_pessoais || [])) {
      if (p && p.hash === h) conflito = "PESSOAL";
    }
    if (!conflito) d.senhas[cargo] = h;
  });
  if (conflito) {
    await enviar(env, chat_id, conflito === "PESSOAL"
      ? "⚠️ Esse número já é uma SENHA PESSOAL de "
        + "alguém — escolhe outro, pra cada senha ser "
        + "de uma pessoa só."
      : `⚠️ Essa senha já é do cargo ${conflito} — escolhe `
        + "outra, pra cada cargo ter a sua.");
    return;
  }
  await enviar(env, chat_id,
    `✅ Senha do cargo ${cargo} atualizada. Quem digitar `
    + "ela aqui entra com esse cargo (e a mensagem da "
    + "senha some do chat na hora).");
}

async function comandoCriarSenha(env, chat_id, cargo, numero) {
  if (!CARGOS.includes(cargo) || cargo === "CEO" ||
      !/^\d+$/.test(String(numero || ""))) {
    await enviar(env, chat_id,
      "🔑 Assim: CRIAR SENHA <CARGO> <número> — ex.: "
      + "CRIAR SENHA ADMINISTRADOR 7777. Vale pra "
      + "ADMINISTRADOR, AGENTE e CO-CEO (o CEO é único "
      + "e tem a senha dele).");
    return;
  }
  const h = await hashSenha(numero);
  let conflito = null;
  await atualizarAcessos(env, (d) => {
    for (const c of CARGOS) {
      if (d.senhas[c] === h) conflito = `a senha do cargo ${c}`;
    }
    for (const p of (d.senhas_pessoais || [])) {
      if (p && p.hash === h) conflito = "outra senha pessoal";
    }
    if (!conflito) {
      if (!Array.isArray(d.senhas_pessoais)) {
        d.senhas_pessoais = [];
      }
      d.senhas_pessoais.push({ hash: h, cargo, tid: null });
    }
  });
  if (conflito) {
    await enviar(env, chat_id,
      `⚠️ Esse número já é ${conflito} — escolhe outro, `
      + "pra cada senha ser de uma pessoa só.");
    return;
  }
  await enviar(env, chat_id,
    `✅ Senha pessoal de ${cargo} criada. Passa esse `
    + "número pra pessoa: no primeiro uso, a senha se "
    + "vincula ao ID dela e ninguém mais entra com ele. "
    + "O ACESSOS mostra as senhas pessoais e de quem são.");
}

async function comandoRemoverSenhaPessoal(env, chat_id, numero) {
  if (!/^\d+$/.test(String(numero || ""))) {
    await enviar(env, chat_id,
      "🔑 Assim: REMOVER SENHA PESSOAL <número>.");
    return;
  }
  const h = await hashSenha(numero);
  let removida = null, nomeDele = "";
  await atualizarAcessos(env, (d) => {
    const lista = d.senhas_pessoais || [];
    const i = lista.findIndex((p) => p && p.hash === h);
    if (i >= 0) {
      removida = lista.splice(i, 1)[0];
      if (removida.tid) {
        nomeDele = (d.identidades[removida.tid] || {}).nome
          || removida.tid;
      }
    }
  });
  if (!removida) {
    await enviar(env, chat_id,
      "Não achei nenhuma senha pessoal com esse número.");
    return;
  }
  await enviar(env, chat_id,
    `🗑️ Senha pessoal de ${removida.cargo} removida`
    + (removida.tid ? ` (era de ${nomeDele})`
                    : " (ainda não tinha sido usada)")
    + ". Quem usava ela volta a entrar pela senha do "
    + "cargo ou por uma senha pessoal nova.");
}

async function comandoCargoOnOff(env, chat_id, cargo, ativar) {
  if (!CARGOS.includes(cargo)) {
    await enviar(env, chat_id,
      "🔑 Cargos: CEO, CO-CEO, ADMINISTRADOR, AGENTE.");
    return;
  }
  if (cargo === "CEO") {
    await enviar(env, chat_id,
      "🛡️ O cargo CEO não pode ser desativado.");
    return;
  }
  await atualizarAcessos(env, (d) => {
    const i = d.cargos_off.indexOf(cargo);
    if (!ativar && i < 0) d.cargos_off.push(cargo);
    if (ativar && i >= 0) d.cargos_off.splice(i, 1);
    if (!ativar) {
      for (const k of Object.keys(d.sessoes)) {
        if (d.sessoes[k].cargo === cargo) delete d.sessoes[k];
      }
    }
  });
  await enviar(env, chat_id, ativar
    ? `✅ Cargo ${cargo} reativado.`
    : `⏸️ Cargo ${cargo} desativado — ninguém entra com `
      + "ele (nem quem já estava dentro) até reativar.");
}

async function comandoAcessoOnOff(env, chat_id, tidTexto, ativar) {
  const tid = String(tidTexto || "").trim();
  if (!/^-?\d+$/.test(tid)) {
    await enviar(env, chat_id,
      "🔑 Assim: DESATIVAR ACESSO <id> — o ACESSOS mostra os IDs.");
    return;
  }
  if (Number(tid) === DONO_FIXO) {
    await enviar(env, chat_id,
      "🛡️ O acesso do dono não pode ser desativado.");
    return;
  }
  let achou = false;
  await atualizarAcessos(env, (d) => {
    const idn = d.identidades[tid];
    if (!idn) return;
    achou = true;
    idn.off = !ativar;
    if (!ativar) delete d.sessoes[tid];
  });
  if (!achou) {
    await enviar(env, chat_id,
      "Não achei esse ID nos acessos — a pessoa precisa "
      + "entrar uma vez com a senha pra aparecer aqui.");
    return;
  }
  await enviar(env, chat_id, ativar
    ? `✅ Acesso de ${tid} reativado.`
    : `⏸️ Acesso de ${tid} desativado — essa pessoa não `
      + "entra nem com a senha, até você reativar.");
}

async function comandoSair(env, chat_id) {
  await atualizarAcessos(env, (d) => {
    delete d.sessoes[String(chat_id)];
  });
  await enviar(env, chat_id,
    "👋 Sessão encerrada. Pra entrar de novo, digita sua senha.");
}

// ------------------------------------------------------------
// AUDITORIA — interface: seleção por usuário, filtros de
// período (Hoje, Ontem, 7/30/90 dias), resumo (ações e
// posts pedidos), histórico detalhado e paginação. O
// estado da tela viaja no callback (sem memória no Worker).
// ------------------------------------------------------------
const AUD_ROTULOS = {
  login: "ENTROU", sair: "SAIU", open: "OPEN", off: "OFF",
  buscar: "BUSCAR", criar_post: "CRIAR POST",
  criar_carrossel: "CRIAR CARROSSEL", lote: "LOTE",
  bbb24h: "BBB24H", juntar: "JUNTAR", fonte: "LINK",
  achadinho: "ACHADINHO", status_remoto: "STATUS",
  destravar: "DESTRAVAR", zerar: "ZERAR",
  add_fonte: "ADD FONTE", tirar_fonte: "TIRAR FONTE",
  ativar_fonte: "FONTE ATIVADA", remover_fonte: "FONTE REMOVIDA",
  tirar_anunciante: "TIRAR ANUNCIANTE",
  reiniciar: "REINICIAR", post_status: "BOTÃO DO POST",
  refazer: "REFAZER", definir_senha: "SENHA DEFINIDA",
  titulo_video: "TÍTULO + VÍDEO PRONTO",
  senha_pessoal_criada: "SENHA PESSOAL CRIADA",
  senha_pessoal_removida: "SENHA PESSOAL REMOVIDA",
  cargo_off: "CARGO DESATIVADO", cargo_on: "CARGO ATIVADO",
  acesso_off: "ACESSO DESATIVADO",
  acesso_on: "ACESSO ATIVADO", logo: "LOGO ANUNCIANTE",
};
const AUD_PERIODOS = [["hoje", "Hoje"], ["ontem", "Ontem"],
  ["7d", "7 dias"], ["30d", "30 dias"], ["90d", "90 dias"]];
const AUD_POR_PAGINA = 8;

function audDiaMaceio(deslocDias) {
  return new Intl.DateTimeFormat("en-CA",
    { timeZone: "America/Maceio", year: "numeric",
      month: "2-digit", day: "2-digit" })
    .format(new Date(Date.now() + deslocDias * 86400000));
}

function audFiltrar(eventos, periodo) {
  if (periodo === "hoje") {
    const h = audDiaMaceio(0);
    return eventos.filter(
      (e) => String(e.ts || "").slice(0, 10) === h);
  }
  if (periodo === "ontem") {
    const o = audDiaMaceio(-1);
    return eventos.filter(
      (e) => String(e.ts || "").slice(0, 10) === o);
  }
  const dias = { "7d": 7, "30d": 30, "90d": 90 }[periodo] || 90;
  const corte = Date.now() - dias * 86400000;
  return eventos.filter((e) => (Date.parse(e.ts) || 0) >= corte);
}

function audRender(eventos, identidades, periodo, usuario, pagina) {
  const noPeriodo = audFiltrar(eventos, periodo);
  const lista = usuario === "todos" ? noPeriodo
    : noPeriodo.filter((e) => String(e.tid) === String(usuario));
  const total = lista.length;
  const posts = lista.reduce((s, e) => s + (Number(e.qtd) || 0), 0);
  let nomeUsuario = "Todos";
  if (usuario !== "todos") {
    const idn = identidades[String(usuario)];
    nomeUsuario = (idn && idn.nome)
      || ((lista[0] && lista[0].nome) || String(usuario));
  }
  const rotPer = (AUD_PERIODOS.find((p) => p[0] === periodo)
    || [])[1] || periodo;
  const linhas = [`📋 AUDITORIA — ${rotPer}`,
    `👥 Usuário: ${nomeUsuario}`,
    `• Ações registradas: ${total}`,
    `• Posts pedidos: ${posts}`, ""];
  const ordenada = [...lista].reverse();
  const paginas = Math.max(1,
    Math.ceil(ordenada.length / AUD_POR_PAGINA));
  const pag = Math.min(Math.max(0, Number(pagina) || 0),
    paginas - 1);
  const fatia = ordenada.slice(pag * AUD_POR_PAGINA,
    (pag + 1) * AUD_POR_PAGINA);
  if (!fatia.length) linhas.push("Nada registrado nesse filtro.");
  for (const e of fatia) {
    const dt = String(e.ts || "");
    const quando = dt.length >= 16
      ? `${dt.slice(8, 10)}/${dt.slice(5, 7)} ${dt.slice(11, 16)}`
      : dt;
    const qtd = e.qtd ? ` ×${e.qtd}` : "";
    const resumo = e.resumo ? ` • ${e.resumo}` : "";
    linhas.push(`${quando} • ${e.nome || e.tid} (${e.cargo || "?"}) • `
      + `${AUD_ROTULOS[e.acao] || e.acao}${qtd}${resumo}`);
  }
  if (paginas > 1) {
    linhas.push(`\n📄 Página ${pag + 1} de ${paginas}`);
  }
  const kb = [];
  kb.push(AUD_PERIODOS.map(([p, r]) => ({
    text: (p === periodo ? "• " : "") + r,
    callback_data: `aud:${p}:${usuario}:0` })));
  const botoesUsuarios = [{ text:
    (usuario === "todos" ? "• " : "") + "👥 Todos",
    callback_data: `aud:${periodo}:todos:0` }];
  for (const id of Object.keys(identidades).slice(0, 14)) {
    const idn = identidades[id] || {};
    botoesUsuarios.push({
      text: (String(usuario) === id ? "• " : "")
        + (idn.nome || id),
      callback_data: `aud:${periodo}:${id}:0` });
  }
  for (let i = 0; i < botoesUsuarios.length; i += 2) {
    kb.push(botoesUsuarios.slice(i, i + 2));
  }
  if (paginas > 1) {
    const nav = [];
    if (pag > 0) nav.push({ text: "◀ Anterior",
      callback_data: `aud:${periodo}:${usuario}:${pag - 1}` });
    if (pag < paginas - 1) nav.push({ text: "Próxima ▶",
      callback_data: `aud:${periodo}:${usuario}:${pag + 1}` });
    if (nav.length) kb.push(nav);
  }
  return { texto: linhas.join("\n"),
           teclado: { inline_keyboard: kb } };
}

async function comandoAuditoria(env, chat_id, sessao, filtroTexto) {
  const { dados } = await lerAcessos(env);
  if (!(await podeVerAuditoria(env, dados, sessao))) {
    await enviar(env, chat_id,
      "🔒 A auditoria é exclusiva do CEO. Pro CO-CEO ela "
      + "libera só se o CEO ficar +3 dias sem entrar no "
      + "bot — ou a qualquer momento entrando com a senha "
      + "do CEO.");
    return;
  }
  const eventos = await lerAuditoria(env);
  let usuario = "todos";
  if (filtroTexto) {
    const f = String(filtroTexto).toLowerCase();
    const achado = Object.keys(dados.identidades).find((id) =>
      id === f || String(dados.identidades[id].nome || "")
        .toLowerCase().includes(f));
    if (!achado) {
      await enviar(env, chat_id,
        "🔍 Não achei ninguém com esse nome/ID nos acessos.");
      return;
    }
    usuario = achado;
  }
  const { texto, teclado } = audRender(eventos,
    dados.identidades, "hoje", usuario, 0);
  await tg(env, "sendMessage",
           { chat_id, text: texto, reply_markup: teclado });
}

async function comandoReiniciar(env, chat_id) {
  if (!temNivel(await nivelDoUsuario(env, chat_id), "gestor")) {
    await enviar(env, chat_id, "🔒 Esse comando é de gestor pra cima.");
    return;
  }
  await enviar(env, chat_id,
    "☁️ Na nuvem não precisa reiniciar: o bot acorda sozinho a " +
    "cada mensagem, sempre na versão mais nova, sem depender de " +
    "nenhuma máquina ligada.");
}

async function comandoStatusNuvem(env, chat_id) {
  let linha = "";
  if (env.GITHUB_TOKEN) {
    const { status, estado } = await estadoFabrica(env);
    if (status === 200 && estado !== null) {
      linha = `\nFábrica do GitHub: ${estado === "active" ? "🟢 LIGADA" : "🔴 DESLIGADA"}`;
    }
  }
  await enviar(env, chat_id,
    "☁️ Bot rodando na NUVEM (Cloudflare) — webhook ativo, sem " +
    "depender de máquina nem de celular ligado." + linha +
    "\n\nOPEN liga a fábrica • STATUS (sem barra) consulta • " +
    "/ajuda lista tudo");
}

async function comandoProducaoLocal(env, chat_id) {
  await enviar(env, chat_id,
    "☁️ Na nuvem quem produz é a fábrica do GitHub: OPEN liga, " +
    "BUSCAR <tema> produz um post do tema e CRIAR POST " +
    "<assunto> produz sob demanda. A produção local (gera " +
    "aí/carrossel na máquina) foi desligada na migração.");
}

// ----------------------------------------------------------------
// Roteamento (porta do interpretar + processar_mensagem do bot.py)
// ----------------------------------------------------------------

function urlPostX(texto) {
  const m = RE_POST_X.exec(texto || "");
  return m ? `https://x.com/${m[1]}/status/${m[2]}` : null;
}

const RE_REEL_TT = /(?:https?:\/\/)?(?:www\.)?(?:instagram\.com\/(?:reel|reels)\/[A-Za-z0-9_-]+|(?:www\.|m\.)?tiktok\.com\/[^\s]+|vm\.tiktok\.com\/[A-Za-z0-9]+)/i;

function urlReelOuTiktok(texto) {
  const m = RE_REEL_TT.exec(texto || "");
  return m ? m[0] : null;
}

const RE_LINK_SHOPEE =
  /https?:\/\/[^\s]*?(?:shopee\.[a-z.]+|shope\.ee)[^\s]*/i;
const RE_COD_AFILIADO =
  /\b([A-Za-z0-9]{3}-[A-Za-z0-9]{3}-[A-Za-z0-9]{3})\b/;

function linkShopee(texto) {
  const m = RE_LINK_SHOPEE.exec(texto || "");
  return m ? m[0].replace(/[)\]>,.!?;]+$/, "") : null;
}

function codigoAfiliado(texto) {
  const m = RE_COD_AFILIADO.exec(texto || "");
  return m ? m[1].toUpperCase() : null;
}

function interpretar(texto) {
  const limpo = (texto || "").trim();
  const min = limpo.toLowerCase();
  if (min.startsWith("/start")) return ["start", []];
  if (min === "open" || min === "/open") return ["open", []];
  if (min === "off" || min === "/off") return ["off", []];
  if (min === "zerar sim" || min === "/zerar sim") return ["zerar_sim", []];
  if (min === "zerar" || min === "/zerar") return ["zerar", []];
  if (min === "bbb24h" || min === "/bbb24h") return ["bbb24h", []];
  if (min === "juntar" || min === "/juntar") return ["juntar", []];
  const mlote = /^\/?(?:gerar|quero|lote)(?:\s+de)?\s+(\d{1,2})(?:\s+posts?)?$/.exec(min)
    || /^(\d{1,2})\s+posts?$/.exec(min);
  if (mlote) return ["lote", [parseInt(mlote[1], 10)]];
  // ACHADINHO (correção 2026-12-11): aceita com ou
  // sem a barra do menu (/achadinho), em qualquer
  // caixa, e extrai o PRIMEIRO link da mensagem — o
  // app da Shopee costuma mandar texto de
  // compartilhamento em volta do link. Sem link,
  // cai na orientação (nunca no silêncio).
  if (/^\/?achadinho\b/i.test(limpo)) {
    const mlink = limpo.match(/https?:\/\/\S+/i);
    if (mlink) {
      return ["achadinho",
        [mlink[0].replace(/[)\]>,.!?;]+$/, "")]];
    }
    // Pelo ID (pedido dele, 2026-12-11):
    // <loja>.<produto> monta o link canônico;
    // só o código vai como "id:<código>" e a
    // fábrica resolve a loja (ou avisa o motivo).
    const resto = limpo.replace(/^\/?achadinho\s*/i,
      "");
    const mIds = resto.match(/^(\d{3,})\.(\d{3,})$/);
    if (mIds) {
      return ["achadinho",
        [`https://shopee.com.br/product/${mIds[1]}`
         + `/${mIds[2]}`]];
    }
    if (/^\d{6,}$/.test(resto)) {
      return ["achadinho", [`id:${resto}`]];
    }
    return ["achadinho_sem_link", []];
  }
  if (["menu", "inicio", "início", "ajuda", "comandos",
       "/menu", "/inicio", "/comandos"].includes(min)) {
    return ["ajuda", []];
  }
  if (min === "destravar" || min === "limpar fila" ||
      min === "/destravar") {
    return ["destravar", []];
  }
  if (min === "status") return ["status_remoto", []];
  if (min.startsWith("/status")) return ["status", []];
  if (min.startsWith("/ajuda") || min.startsWith("/help")) return ["ajuda", []];
  const linkX = urlPostX(limpo);
  if (linkX) {
    let modo = null;
    for (const palavra of ["copiar", "video", "nova"]) {
      if (new RegExp("\\b" + palavra + "\\s*$", "i").test(limpo)) { modo = palavra; break; }
    }
    return ["fonte", modo ? [linkX, modo] : [linkX]];
  }
  // Reel do Instagram ou vídeo do TikTok com o sufixo
  // "video": mesma rota dos links do X — dispara o
  // sob-demanda.yml (funciona com a fábrica em OFF).
  const linkMidia = urlReelOuTiktok(limpo);
  if (linkMidia && /\bvideo\s*$/i.test(limpo)) {
    return ["fonte", [linkMidia, "video"]];
  }
  // Detecção AUTOMÁTICA de Shopee (pedido dele,
  // 2026-12-11): link da Shopee ou código de
  // afiliado em qualquer mensagem vira ACHADINHO,
  // sem precisar do comando — antes, isso caía na
  // resposta padrão da nuvem. Comandos explícitos
  // (CRIAR/BUSCAR/ADD/TIRAR/LOGO) têm prioridade.
  if (!/^\/?(criar|buscar|add|tirar|logo)\b/i
        .test(limpo)) {
    const lsh = linkShopee(limpo);
    if (lsh) return ["achadinho", [lsh]];
    const cod = codigoAfiliado(limpo);
    if (cod) return ["achadinho", [`cod:${cod}`]];
  }
  if (min.startsWith("http://") || min.startsWith("https://")) {
    return ["gera", ["--url", limpo.split(/\s+/)[0]]];
  }
  if (min === "acessos" || min === "/acessos") return ["acessos", []];
  if (min === "reiniciar" || min === "/reiniciar") return ["reiniciar", []];
  if (min.startsWith("add id ")) {
    const resto = limpo.slice("add id ".length).trim();
    const partes = resto.split(" ");
    const numero = partes[0];
    if (/^-?\d+$/.test(numero)) {
      const nome = resto.slice(numero.length).trim();
      return ["add_id", [numero, nome]];
    }
    return ["add_id_invalido", []];
  }
  if (min.startsWith("tirar id ")) {
    const numero = limpo.slice("tirar id ".length).trim();
    if (/^-?\d+$/.test(numero)) return ["tirar_id", [numero]];
    return ["tirar_id_invalido", []];
  }
  if (min === "fontes" || min === "/fontes") return ["fontes", []];
  if (min.startsWith("add fonte ")) {
    const resto = limpo.slice("add fonte ".length).trim();
    const idx = resto.lastIndexOf(" ");
    if (idx > 0) {
      const nome = resto.slice(0, idx).trim();
      const link = resto.slice(idx + 1).trim();
      if (link.startsWith("http")) return ["add_fonte", [nome, link]];
    }
    return ["add_fonte_invalido", []];
  }
  if (min.startsWith("tirar fonte ")) {
    const nome = limpo.slice("tirar fonte ".length).trim();
    return nome ? ["tirar_fonte", [nome]] : ["ignorar", []];
  }
  const mAtvFonte = /^ativar fonte (.+)$/i.exec(limpo);
  if (mAtvFonte) return ["ativar_fonte", [mAtvFonte[1].trim()]];
  if (min === "ativar fonte") return ["ativar_fonte", [""]];
  const mRemFonte = /^(?:remover|excluir) fonte (.+)$/i.exec(limpo);
  if (mRemFonte) return ["remover_fonte", [mRemFonte[1].trim()]];
  if (min === "remover fonte" || min === "excluir fonte") {
    return ["remover_fonte", [""]];
  }
  if (min === "tirar anunciante" || min === "/tirar anunciante") return ["tirar_anunciante", []];
  if (min === "logo anunciante" || min === "/logo anunciante") return ["logo_sem_foto", []];
  if (min.startsWith("criar carrossel ")) return ["criar_carrossel", [limpo.slice("criar carrossel ".length).trim()]];
  const mTitulo = /^t[íi]tulo[:\s]+(.+)/is.exec(limpo);
  if (mTitulo) return ["titulo_video", [mTitulo[1].trim()]];
  if (min.startsWith("criar post ")) return ["criar_post", [limpo.slice("criar post ".length).trim()]];
  if (min === "criar carrossel" || min === "criar post") return ["criar_vazio", []];
  if (min === "buscar" || min.startsWith("buscar ")) {
    const resto = limpo.slice("buscar".length).trim();
    return resto ? ["tema", [resto]] : ["tema_vazio", []];
  }
  if (min.startsWith("/buscar")) {
    const resto = limpo.slice("/buscar".length).trim();
    return resto ? ["tema", [resto]] : ["tema_vazio", []];
  }
  if (min.startsWith("/tema")) {
    const resto = limpo.slice("/tema".length).trim();
    return resto ? ["tema", [resto]] : ["tema_vazio", []];
  }
  if (min.startsWith("tema:")) {
    const resto = limpo.slice("tema:".length).trim();
    return resto ? ["tema", [resto]] : ["tema_vazio", []];
  }
  if (min.startsWith("/gera")) {
    const resto = limpo.slice("/gera".length).trim();
    if (resto.startsWith("http")) return ["gera", ["--url", resto.split(/\s+/)[0]]];
    return resto ? ["gera", ["--tema", resto]] : ["gera", []];
  }
  if (min.startsWith("/carrossel")) {
    const resto = limpo.slice("/carrossel".length).trim();
    if (resto.startsWith("http")) return ["carrossel", ["--url", resto.split(/\s+/)[0]]];
    return resto ? ["carrossel", ["--tema", resto]] : ["carrossel", []];
  }
  if (min === "carrossel") return ["carrossel", []];
  if (min.startsWith("carrossel ")) {
    const resto = limpo.slice("carrossel ".length).trim();
    if (resto.startsWith("http")) return ["carrossel", ["--url", resto.split(/\s+/)[0]]];
    return resto ? ["carrossel", ["--tema", resto]] : ["carrossel", []];
  }
  if (["gera aí", "gera ai", "gera", "gerar", "gera um", "gera um aí", "gera um ai"].includes(min)) {
    return ["gera", []];
  }
  if (min === "sair" || min === "/sair") return ["sair", []];
  if (min === "carteira" || min === "/carteira") return ["carteira", []];
  if (min === "pagamentos" || min === "/pagamentos") return ["pagamentos", []];
  if (min.startsWith("pix ")) {
    const chavePix = limpo.slice("pix ".length).trim();
    return chavePix ? ["pix", [chavePix]] : ["pix_vazio", []];
  }
  if (min === "pix" || min === "/pix") return ["pix_vazio", []];
  if (min === "auditoria" || min === "/auditoria") return ["auditoria", []];
  if (min.startsWith("auditoria ")) {
    const restoA = limpo.slice("auditoria ".length).trim();
    return restoA ? ["auditoria_busca", [restoA]] : ["auditoria", []];
  }
  const mSenha = /^definir senha (ceo|co-ceo|coceo|administrador|admin|agente) (\d+)$/.exec(min);
  if (mSenha) return ["definir_senha", [normalizarCargo(mSenha[1]), mSenha[2]]];
  if (min.startsWith("definir senha")) return ["definir_senha_invalido", []];
  const mCriarSenha = /^criar senha (ceo|co-ceo|coceo|administrador|admin|agente) (\d+)$/.exec(min);
  if (mCriarSenha) return ["criar_senha", [normalizarCargo(mCriarSenha[1]), mCriarSenha[2]]];
  if (min.startsWith("criar senha")) return ["criar_senha_invalido", []];
  const mRemPessoal = /^(?:remover|excluir|apagar) senha pessoal (\d+)$/.exec(min);
  if (mRemPessoal) return ["remover_senha_pessoal", [mRemPessoal[1]]];
  if (min.startsWith("remover senha pessoal") ||
      min.startsWith("excluir senha pessoal") ||
      min.startsWith("apagar senha pessoal")) {
    return ["remover_senha_pessoal_invalido", []];
  }
  const mCargo = /^(desativar|ativar) cargo (ceo|co-ceo|coceo|administrador|admin|agente)$/.exec(min);
  if (mCargo) return [mCargo[1] === "desativar" ? "desativar_cargo" : "ativar_cargo", [normalizarCargo(mCargo[2])]];
  const mAcesso = /^(desativar|ativar) acesso (\d+)$/.exec(min);
  if (mAcesso) return [mAcesso[1] === "desativar" ? "desativar_acesso" : "ativar_acesso", [mAcesso[2]]];
  // Número solto = a escolha da VITRINE pelo número
  // (2026-12-11): vale pra vitrine vigente. Vem ANTES
  // do fallback do tema: número sozinho não é tema.
  const mnum = /^(\d{1,2})$/.exec(min);
  if (mnum) return ["opcao_numero", [parseInt(mnum[1], 10)]];
  if (limpo) return ["gera", ["--tema", limpo]];
  return ["ignorar", []];
}

async function enviarTelaInicial(env, chat_id, cargo) {
  const c = cargo || "AGENTE";
  const botoes = [];
  if (temCargo(c, "CO-CEO")) {
    botoes.push([
      { text: "📊 Status & Métricas", callback_data: "menu:status" },
      { text: "📰 Fontes Ativas", callback_data: "menu:fontes" }]);
  }
  if (c === "CEO") {
    botoes.push([
      { text: "📋 Auditoria", callback_data: "menu:auditoria" }]);
    botoes.push([
      { text: "💸 Pagamentos", callback_data: "menu:pagamentos" }]);
  }
  if (c === "AGENTE" || c === "ADMINISTRADOR") {
    botoes.push([
      { text: "💰 Minha Carteira", callback_data: "menu:carteira" }]);
  }
  botoes.push([
    { text: "🟢 Ligar Fábrica", callback_data: "menu:open" },
    { text: "🔴 Desligar Fábrica", callback_data: "menu:off" }]);
  // A Tela do CEO passou de 5.000 caracteres (com as
  // seções de Acessos, Auditoria e Pagamentos) e o
  // Telegram RECUSA mensagem com mais de 4.096 — a tela
  // não chegava pra ele (/ajuda, /start e /menu mudos,
  // 2026-12-11). Agora a tela vai em pedaços de até
  // 3.800 caracteres, cortados nas quebras de linha,
  // com os botões no último pedaço.
  const textoTela = ajudaPara(c);
  const pedacos = [];
  let atual = "";
  for (const linha of textoTela.split("\n")) {
    if (atual &&
        (atual.length + 1 + linha.length) > 3800) {
      pedacos.push(atual);
      atual = linha;
    } else {
      atual = atual ? atual + "\n" + linha : linha;
    }
  }
  if (atual) pedacos.push(atual);
  for (let i = 0; i < pedacos.length; i++) {
    const ultimo = i === pedacos.length - 1;
    await tg(env, "sendMessage", {
      chat_id, text: pedacos[i],
      ...(ultimo
        ? { reply_markup: { inline_keyboard: botoes } }
        : {}),
    });
  }
}

function nomeQuemClicou(de) {
  const nome = [de.first_name, de.last_name]
    .filter(Boolean).join(" ").trim() || "Alguém";
  return de.username ? `${nome} (@${de.username})` : nome;
}

function agoraMaceioISO() {
  const partes = new Intl.DateTimeFormat("en-CA",
    { timeZone: "America/Maceio", year: "numeric",
      month: "2-digit", day: "2-digit", hour: "2-digit",
      minute: "2-digit", second: "2-digit",
      hourCycle: "h23" }).formatToParts(new Date());
  const g = (t) => (partes.find((p) => p.type === t) || {}).value || "00";
  return `${g("year")}-${g("month")}-${g("day")}T${g("hour")}:${g("minute")}:${g("second")}-03:00`;
}

function linhaRefazer(idCurto) {
  // REFAZER (2026-12-11): a mesma matéria em versão mais
  // curta ou mais longa — o clique re-dispara a produção
  // e a nova versão chega com os botões dela.
  return [
    { text: "✂️ Mais curta", callback_data: `post_refazer:curta:${idCurto}` },
    { text: "📜 Mais longa", callback_data: `post_refazer:longa:${idCurto}` },
  ];
}

function tecladoPosStatus(pubStatus, idCurto) {
  if (pubStatus === "postado") {
    return { inline_keyboard: [
      [
        { text: "↩️ Desfazer", callback_data: `post_status:undo:${idCurto}` },
        { text: "❌ Descartado", callback_data: `post_status:discarded:${idCurto}` },
      ],
      linhaRefazer(idCurto),
    ] };
  }
  if (pubStatus === "descartado") {
    return { inline_keyboard: [
      [
        { text: "↩️ Desfazer", callback_data: `post_status:undo:${idCurto}` },
        { text: "✅ Postado", callback_data: `post_status:posted:${idCurto}` },
      ],
      linhaRefazer(idCurto),
    ] };
  }
  return { inline_keyboard: [
    [
      { text: "✅ Postado", callback_data: `post_status:posted:${idCurto}` },
      { text: "❌ Descartado", callback_data: `post_status:discarded:${idCurto}` },
    ],
    linhaRefazer(idCurto),
  ] };
}

async function tratarCallback(cq, env) {
  const de = cq.from || {};
  const msg = cq.message || {};
  const chat_id = msg.chat ? msg.chat.id : de.id;
  const responder = (texto) => tg(env, "answerCallbackQuery",
    { callback_query_id: cq.id, text: texto || "" });
  // Mesma régua das mensagens: SESSÃO por senha válida
  // de HOJE — o cargo vem da sessão.
  const { dados: dadosAcesso } = await lerAcessos(env);
  let sessao = sessaoAtual(dadosAcesso, chat_id);
  if (!sessao && de.id && de.id !== chat_id) {
    sessao = sessaoAtual(dadosAcesso, de.id);
  }
  if (!sessao) {
    await responder("🔐 Faça login com sua senha primeiro.");
    return;
  }
  const data = String(cq.data || "");
  if (data.startsWith("menu:")) {
    const acao = data.slice("menu:".length);
    if ((acao === "status" || acao === "fontes") &&
        !temCargo(sessao.cargo, "CO-CEO")) {
      await responder("🔒 Seu cargo não usa esse atalho.");
      return;
    }
    if (acao === "auditoria" && sessao.cargo !== "CEO") {
      await responder("🔒 A auditoria é só do CEO.");
      return;
    }
    await responder("");
    if (acao === "status") await comandoStatusRemoto(env, chat_id);
    else if (acao === "fontes") await comandoFontes(env, chat_id);
    else if (acao === "open") await comandoOpen(env, chat_id);
    else if (acao === "off") await comandoOff(env, chat_id);
    else if (acao === "auditoria") {
      await comandoAuditoria(env, chat_id, sessao);
    }
    else if (acao === "carteira") {
      await comandoCarteira(env, chat_id, sessao);
    }
    else if (acao === "pagamentos") {
      await comandoPagamentos(env, chat_id, sessao);
    }
    return;
  }
  const mo = /^opc:(\d+):(\d+)$/.exec(data);
  if (mo) {
    if (!temCargo(sessao.cargo, "ADMINISTRADOR")) {
      await responder("🔒 Seu cargo não usa essa opção.");
      return;
    }
    await responder("Boa escolha! 💛");
    await escolherOpcao(env, chat_id, mo[1],
      parseInt(mo[2], 10));
    return;
  }
  const mr = /^post_refazer:(curta|longa):(.+)$/.exec(data);
  if (mr) {
    // REFAZER POST (pedido do dono, 2026-12-11): aberto
    // pra TODO mundo com a sessão ativa — escolhe CURTA
    // ou LONGA e o post é refeito (texto + vídeo), com o
    // texto focado no fato, sem propaganda nem chamada
    // de engajamento, e o rótulo de origem separado.

    if (!env.GITHUB_TOKEN) {
      await responder("Bot sem acesso ao GitHub agora.");
      return;
    }
    const versao = mr[1];
    const idRef = mr[2];
    const rotulo = versao === "curta" ? "mais curta" : "mais longa";
    const { status, texto } = await lerArquivoRepo(env, "posted.json");
    let ev = null;
    if (status === 200 && texto) {
      try {
        const p = JSON.parse(texto);
        const eventos = Array.isArray(p) ? p
          : (Array.isArray(p.eventos) ? p.eventos : []);
        ev = eventos.find((e) => e && e.id_curto === idRef) || null;
      } catch { ev = null; }
    }
    if (!ev) {
      await responder("Esse post não tá mais no histórico.");
      return;
    }
    let dispStatus;
    if (ev.tipo === "achadinho" && ev.link) {
      // Achadinho: refaz do link do produto, na
      // versão pedida (o modo honra VERSAO_REF).
      dispStatus = await dispararSobDemanda(env,
        { modo: "achadinho", tema: ev.link, versao });
    } else if (String(ev.chave || "").startsWith("x:") && ev.link) {
      // Post de página vigiada (BBB24H): reproduz do post
      // original da página, com legenda nova.
      dispStatus = await dispararBbb24h(env,
        { url: ev.link, legenda: "nova" });
    } else {
      const tema = String(ev.titulo || "").trim();
      if (!tema) {
        await responder("Esse post não tem título pra refazer.");
        return;
      }
      dispStatus = await dispararSobDemanda(env,
        { modo: "criar_post", tema, versao });
    }
    if (dispStatus !== 204) {
      await responder("Não consegui disparar a nova versão: "
        + erroGithub(dispStatus));
      return;
    }
    await responder(`Refazendo em versão ${rotulo}…`);
    await registrarAuditoria(env, { tid: chat_id,
      nome: sessao.nome || "", cargo: sessao.cargo,
      acao: "refazer", qtd: 1,
      resumo: `versão ${rotulo}: ${String(ev.titulo || "").slice(0, 50)}` });
    await enviar(env, chat_id,
      `🔁 Refazendo essa matéria em versão ${rotulo}:\n\n`
      + `${ev.titulo || ""}\n\n`
      + "A nova versão chega aqui daqui a pouco, com os "
      + "botões dela. A original fica como está.");
    return;
  }
  if (data.startsWith("pag:")) {
    if (!(await podeVerAuditoria(env, dadosAcesso, sessao))) {
      await responder("🔒 Pagamentos: tela do CEO.");
      return;
    }
    const sub = data.slice("pag:".length);
    const carteiraPag = await lerCarteira(env);
    const mont = montarPagamentos(carteiraPag,
      dadosAcesso.identidades);
    if (sub === "ver") {
      await responder("");
      await tg(env, "editMessageText",
        { chat_id, message_id: msg.message_id,
          text: mont.texto, reply_markup: mont.teclado });
      return;
    }
    if (sub === "pagar") {
      if (!mont.temPendente) {
        await responder("Nada pendente pra pagar.");
        return;
      }
      await responder("");
      await tg(env, "editMessageText",
        { chat_id, message_id: msg.message_id,
          text: mont.texto
            + "\n\n⚠️ Confirmando, os contadores da "
            + "semana ZERAM pra todo mundo (o registro "
            + "fica salvo no histórico de cada carteira "
            + "e na auditoria). Pagou todo mundo?",
          reply_markup: { inline_keyboard: [
            [{ text: "✅ Paguei todo mundo — zerar a semana",
               callback_data: "pag:confirmar" }],
            [{ text: "↩️ Voltar",
               callback_data: "pag:ver" }]] } });
      return;
    }
    if (sub === "confirmar") {
      const resumo = [];
      let totPosts = 0, totValor = 0;
      await atualizarCarteira(env, (dd) => {
        for (const [tid, w] of Object.entries(dd)) {
          const n = (w.posts || []).length;
          if (!n) continue;
          const v = valorCarteira(w);
          if (!Array.isArray(w.pagamentos)) {
            w.pagamentos = [];
          }
          w.pagamentos.push({ ts: agoraMaceioISO(),
            posts: n, valor: v,
            por: sessao.nome || "" });
          resumo.push(`${w.nome || tid}: ${n} post(s), `
            + fmtReais(v));
          totPosts += n;
          totValor = Math.round((totValor + v) * 100) / 100;
          w.posts = [];
        }
      });
      await registrarAuditoria(env, { tid: chat_id,
        nome: sessao.nome || "", cargo: sessao.cargo,
        acao: "pagamento_semana", qtd: totPosts,
        resumo: `semana paga: ${fmtReais(totValor)} — `
          + resumo.join("; ").slice(0, 120) });
      await responder("💸 Semana fechada e paga!");
      await tg(env, "editMessageText",
        { chat_id, message_id: msg.message_id,
          text: "💸 SEMANA PAGA E ZERADA\n\n"
            + resumo.map((r) => "• " + r).join("\n")
            + `\n\nTotal: ${totPosts} post(s) — `
            + fmtReais(totValor)
            + "\n\nO registro ficou salvo no histórico "
            + "de cada carteira e na auditoria. A semana "
            + "nova já começou do zero." });
      return;
    }
    await responder("Não entendi esse botão.");
    return;
  }
  const ma = /^aud:(hoje|ontem|7d|30d|90d):([^:]+):(\d+)$/.exec(data);
  if (ma) {
    if (!(await podeVerAuditoria(env, dadosAcesso, sessao))) {
      await responder("🔒 A auditoria é exclusiva do CEO.");
      return;
    }
    const eventos = await lerAuditoria(env);
    const rend = audRender(eventos, dadosAcesso.identidades,
      ma[1], ma[2], parseInt(ma[3], 10));
    await responder("");
    await tg(env, "editMessageText",
      { chat_id, message_id: msg.message_id,
        text: rend.texto, reply_markup: rend.teclado });
    return;
  }
  const m = /^post_status:(posted|discarded|undo):(.+)$/.exec(data);
  if (!m) { await responder("Não entendi esse botão."); return; }
  // Botões dos posts (2026-12-11): abertos pra todo
  // mundo com a sessão ativa — é o clique no ✅ Postado
  // que alimenta a CARTEIRA de AGENTE e ADMINISTRADOR.
  if (!env.GITHUB_TOKEN) {
    await responder("Bot sem acesso ao GitHub agora.");
    return;
  }
  const novo = m[1] === "posted" ? "postado"
    : m[1] === "discarded" ? "descartado" : "pendente";
  const idCurto = m[2];
  const nome = nomeQuemClicou(de);
  let gravou = false, achou = false, tituloPost = "";
  let prevStatus = null, prevQuemId = null;
  for (let i = 0; i < 3 && !gravou; i++) {
    const { status, sha, texto } = await lerArquivoRepo(env, "posted.json");
    if (status !== 200 || !texto) break;
    let p = null;
    try { p = JSON.parse(texto); } catch { break; }
    const eventos = Array.isArray(p) ? p
      : (Array.isArray(p.eventos) ? p.eventos : []);
    const ev = eventos.find((e) => e && e.id_curto === idCurto);
    if (!ev) break;
    achou = true;
    tituloPost = ev.titulo || "";
    if (prevStatus === null) {
      prevStatus = ev.pub_status || "pendente";
      prevQuemId = ev.quem_id || null;
    }
    ev.pub_status = novo;
    ev.quem_clicou = novo === "pendente" ? null : nome;
    ev.quem_id = novo === "pendente" ? null : (de.id || null);
    ev.clicado_em = novo === "pendente" ? null : agoraMaceioISO();
    const corpo = Array.isArray(p) ? eventos : { ...p, eventos };
    const g = await gravarArquivoRepo(env, "posted.json",
      JSON.stringify(corpo, null, 2), sha,
      `bot nuvem: post ${idCurto} -> ${novo} por ${nome}`);
    if (g.status === 409) continue;
    gravou = g.status === 200 || g.status === 201;
  }
  if (!achou) {
    await responder("Esse post não tá mais no histórico.");
    return;
  }
  if (!gravou) {
    await responder("Não consegui gravar agora — tenta de novo.");
    return;
  }
  await registrarAuditoria(env, { tid: chat_id,
    nome: sessao.nome || nome, cargo: sessao.cargo,
    acao: "post_status", qtd: 0,
    resumo: `${novo}: ${String(tituloPost).slice(0, 50)}` });
  // CARTEIRA SEMANAL: postado credita R$ 0,50 pra quem
  // clicou (AGENTE/ADMINISTRADOR, sem contar 2x o mesmo
  // post); desfazer/descartar tira o crédito de quem
  // tinha marcado. Best-effort: nunca trava o botão.
  let notaCarteira = "";
  try {
    if (novo === "postado") {
      const c = await creditarPostei(env, de.id || chat_id,
        sessao.nome || nome, sessao.cargo, idCurto,
        tituloPost);
      if (c && !c.repetido) {
        notaCarteira = `\n💰 +${fmtReais(VALOR_POR_POST)} `
          + `na sua carteira — semana: ${c.n} post(s), `
          + fmtReais(c.total);
      } else if (c && c.repetido) {
        notaCarteira = "\n💰 Esse post já tava contado "
          + "na sua carteira.";
      }
    } else if (prevStatus === "postado" && prevQuemId) {
      await debitarPostei(env, prevQuemId, idCurto);
    }
  } catch { /* a carteira nunca trava o botão */ }
  await responder(novo === "postado"
    ? "✅ Marcado como postado" + notaCarteira
    : novo === "descartado" ? "❌ Marcado como descartado"
    : "⏳ Marcação desfeita");
  // Edita a mensagem do post: a linha de status (sem
  // acumular quando clica de novo) + o teclado novo, com
  // o desfazer discreto.
  const linha = novo === "postado"
    ? `✅ Postado por ${nome}`
    : novo === "descartado" ? `❌ Descartado por ${nome}`
    : "⏳ Pendente de novo (marcação desfeita)";
  const teclado = tecladoPosStatus(novo, idCurto);
  if (msg.text) {
    const base = String(msg.text).split("\n\n———\n")[0];
    await tg(env, "editMessageText",
      { chat_id, message_id: msg.message_id,
        text: base + "\n\n———\n" + linha,
        reply_markup: teclado });
  } else if (msg.caption) {
    const base = String(msg.caption).split("\n\n———\n")[0];
    await tg(env, "editMessageCaption",
      { chat_id, message_id: msg.message_id,
        caption: base + "\n\n———\n" + linha,
        reply_markup: teclado });
  }
}

async function processar(update, env) {
  if (update.callback_query) {
    await tratarCallback(update.callback_query, env);
    return;
  }
  const mensagem = update.message || update.edited_message || null;
  if (!mensagem || !mensagem.chat || mensagem.chat.id === undefined) return;
  const chat_id = mensagem.chat.id;
  const texto = mensagem.text || "";
  const ehDono = chat_id === DONO_FIXO;

  // (O portão antigo por ID saiu: quem manda agora é a
  // SESSÃO POR SENHA, logo depois da chave do GitHub.)

  // Chave do GitHub colada na conversa: apaga a mensagem na hora.
  // Na nuvem a chave mora no Secret BOT_GITHUB_TOKEN do repo.
  const textoLimpo = texto.trim();
  if (ehDono && (textoLimpo.startsWith("github_pat_") || textoLimpo.startsWith("ghp_"))) {
    await tg(env, "deleteMessage", { chat_id, message_id: mensagem.message_id });
    await enviar(env, chat_id,
      "🔑 Apaguei sua mensagem. Na nuvem, a chave do GitHub fica " +
      "guardada no Secret BOT_GITHUB_TOKEN do repositório — se " +
      "um dia trocar a chave, atualiza lá (Settings → Secrets " +
      "and variables → Actions).");
    return;
  }

  // ------------------------------------------------------------
  // SESSÃO POR SENHA (2026-12-11): sem sessão válida de
  // HOJE, a única coisa aceita é a senha numérica — e a
  // mensagem da senha é apagada na hora, certa ou
  // errada. Com a sessão aberta, digitar a senha de um
  // cargo assume aquele cargo na hora; a do CEO dá
  // posse total imediata, sem espera nenhuma.
  // ------------------------------------------------------------
  const { dados: dadosAcesso } = await lerAcessos(env);
  let sessao = sessaoAtual(dadosAcesso, chat_id);
  const ehNumerico = /^\d+$/.test(textoLimpo);

  async function abrirSessao(cargoSenha) {
    const cargoFinal = ehDono ? "CEO" : cargoSenha;
    const nomeTg = nomeQuemClicou(mensagem.from || {});
    let nomeFinal = nomeTg;
    await atualizarAcessos(env, (d) => {
      const chave = String(chat_id);
      const idn = d.identidades[chave] ||
        { nome: "", cargo: cargoFinal, off: false,
          ultimo_login: null };
      idn.nome = ehDono ? "Rangel" : (idn.nome || nomeTg);
      idn.cargo = cargoFinal;
      idn.ultimo_login = agoraMaceioISO();
      d.identidades[chave] = idn;
      nomeFinal = idn.nome;
      d.sessoes[chave] = { cargo: cargoFinal, nome: idn.nome,
        dia: hojeMaceio(), desde: agoraMaceioISO() };
      if (cargoFinal === "CEO") {
        d.ultimo_login_ceo = agoraMaceioISO();
      }
    });
    await registrarAuditoria(env, { tid: chat_id,
      nome: nomeFinal, cargo: cargoFinal, acao: "login",
      qtd: 0, resumo: "entrou no bot" });
    await enviar(env, chat_id,
      `✅ Acesso liberado — você entrou como ${cargoFinal}.`
      + "\nA sessão vale até 23:59; amanhã o bot pede a "
      + "senha de novo.");
    await enviarTelaInicial(env, chat_id, cargoFinal);
  }

  if (!sessao) {
    if (ehNumerico) {
      await apagarMensagem(env, chat_id, mensagem.message_id);
      if (ehDono && !dadosAcesso.senhas.CEO) {
        // Bootstrap do CEO (2026-12-11): nenhuma senha
        // fica escrita no código — se o arquivo de
        // acessos um dia nascer do zero, a primeira
        // senha que o DONO digitar vira a senha de CEO.
        await atualizarAcessos(env, async (d) => {
          d.senhas.CEO = await hashSenha(textoLimpo);
        });
        await enviar(env, chat_id,
          "🔑 Pronto: essa virou sua senha de CEO, "
          + "guardada como código — não fica escrita "
          + "em lugar nenhum.");
        await abrirSessao("CEO");
        return;
      }
      const pessoal = ehDono ? null
        : await senhaPessoal(dadosAcesso, textoLimpo);
      if (pessoal) {
        if (pessoal.tid &&
            String(pessoal.tid) !== String(chat_id)) {
          await enviar(env, chat_id,
            "🔒 Essa senha é pessoal de outra pessoa — "
            + "cada um entra com a sua. Se você não tem "
            + "uma, pede pro CEO.");
          return;
        }
        if (dadosAcesso.cargos_off.includes(pessoal.cargo)) {
          await enviar(env, chat_id,
            `⏸️ O cargo ${pessoal.cargo} está desativado `
            + "temporariamente pelo CEO.");
          return;
        }
        const idnP = identidadeDe(dadosAcesso, chat_id);
        if (idnP && idnP.off) {
          await enviar(env, chat_id,
            "⏸️ Seu acesso está desativado "
            + "temporariamente pelo CEO.");
          return;
        }
        if (!pessoal.tid) {
          // Primeiro uso: a senha se vincula a ESTA
          // pessoa (pelo Telegram ID) — e a ninguém mais.
          const hP = await hashSenha(textoLimpo);
          await atualizarAcessos(env, (d) => {
            const reg = (d.senhas_pessoais || [])
              .find((p) => p && p.hash === hP);
            if (reg && !reg.tid) reg.tid = String(chat_id);
          });
        }
        await abrirSessao(pessoal.cargo);
        return;
      }
      const cargoSenha = await cargoDaSenha(dadosAcesso,
                                             textoLimpo);
      if (!cargoSenha) {
        await enviar(env, chat_id,
          "🔐 Senha não reconhecida. Tenta de novo — se "
          + "você não tem uma senha, pede pro CEO.");
        return;
      }
      if (cargoSenha !== "CEO" &&
          dadosAcesso.cargos_off.includes(cargoSenha)) {
        await enviar(env, chat_id,
          `⏸️ O cargo ${cargoSenha} está desativado `
          + "temporariamente pelo CEO.");
        return;
      }
      const idn0 = identidadeDe(dadosAcesso, chat_id);
      if (idn0 && idn0.off) {
        await enviar(env, chat_id,
          "⏸️ Seu acesso está desativado temporariamente "
          + "pelo CEO.");
        return;
      }
      await abrirSessao(cargoSenha);
      return;
    }
    await enviar(env, chat_id,
      "🔐 FÁBRICA OXENTE VISSE — ACESSO\n\n"
      + "Digite sua SENHA NUMÉRICA pra entrar. A mensagem "
      + "da senha é apagada do chat assim que você manda."
      + "\n\nA sessão vale até 23:59 — toda noite o bot "
      + "volta a pedir a senha.");
    return;
  }

  if (ehNumerico) {
    const pessoal = ehDono ? null
      : await senhaPessoal(dadosAcesso, textoLimpo);
    if (pessoal) {
      await apagarMensagem(env, chat_id, mensagem.message_id);
      if (pessoal.tid &&
          String(pessoal.tid) !== String(chat_id)) {
        await enviar(env, chat_id,
          "🔒 Essa senha é pessoal de outra pessoa.");
        return;
      }
      if (pessoal.cargo === sessao.cargo) {
        await enviar(env, chat_id,
          `✅ Você já está como ${sessao.cargo}.`);
        return;
      }
      if (dadosAcesso.cargos_off.includes(pessoal.cargo)) {
        await enviar(env, chat_id,
          `⏸️ O cargo ${pessoal.cargo} está desativado `
          + "temporariamente pelo CEO.");
        return;
      }
      if (!pessoal.tid) {
        const hP = await hashSenha(textoLimpo);
        await atualizarAcessos(env, (d) => {
          const reg = (d.senhas_pessoais || [])
            .find((p) => p && p.hash === hP);
          if (reg && !reg.tid) reg.tid = String(chat_id);
        });
      }
      await abrirSessao(pessoal.cargo);
      return;
    }
    const cargoSenha = await cargoDaSenha(dadosAcesso,
                                           textoLimpo);
    if (cargoSenha) {
      await apagarMensagem(env, chat_id, mensagem.message_id);
      const cargoFinal = ehDono ? "CEO" : cargoSenha;
      if (cargoFinal === sessao.cargo) {
        await enviar(env, chat_id,
          `✅ Você já está como ${sessao.cargo}.`);
        return;
      }
      if (cargoSenha !== "CEO" &&
          dadosAcesso.cargos_off.includes(cargoSenha)) {
        await enviar(env, chat_id,
          `⏸️ O cargo ${cargoSenha} está desativado `
          + "temporariamente pelo CEO.");
        return;
      }
      await abrirSessao(cargoSenha);
      return;
    }
    // Número que não é senha: segue o fluxo normal.
  }

  // Vídeo (video ou documento de vídeo): a legenda é o
  // comando CRIAR POST; sem comando, o file_id fica guardado
  // por 10 min. O vídeo em si NÃO passa por aqui — o
  // produzir.py baixa pela API do Telegram com o file_id.
  const videoMsg = mensagem.video ||
    (mensagem.document &&
     ((mensagem.document.mime_type || "").startsWith("video/") ||
      /\.(mp4|mov|m4v|webm)$/i.test(mensagem.document.file_name || ""))
      ? mensagem.document : null);
  if (videoMsg && videoMsg.file_id) {
    if (!temCargo(sessao.cargo, "ADMINISTRADOR")) {
      await enviar(env, chat_id,
        `🔒 Seu cargo (${sessao.cargo}) só usa OPEN e OFF.`);
      return;
    }
    const legenda = (mensagem.caption || "").trim();
    const mTituloVid = /^t[íi]tulo[:\s]+(.+)/is.exec(legenda);
    if (mTituloVid) {
      // TÍTULO na legenda do vídeo pronto: montagem
      // DIRETA no template, sem narração.
      await dispararDireto(env, chat_id,
        mTituloVid[1].trim(), videoMsg.file_id);
      await auditarAcao(env, chat_id, sessao,
        "titulo_video", [mTituloVid[1].trim()]);
      return;
    }
    const [acaoVid, argsVid] = interpretar(legenda);
    if (acaoVid === "juntar") {
      // JUNTAR: (1) respondendo outro vídeo, os dois são o
      // par (o respondido é o primeiro); (2) sem resposta,
      // o par é o vídeo anterior recente + este.
      const resp = mensagem.reply_to_message || {};
      const vidResp = resp.video ||
        (resp.document &&
         ((resp.document.mime_type || "").startsWith("video/") ||
          /\.(mp4|mov|m4v|webm)$/i.test(resp.document.file_name || ""))
          ? resp.document : null);
      if (vidResp && vidResp.file_id) {
        await dispararJuntar(env, chat_id, vidResp.file_id,
                             videoMsg.file_id);
        await auditarAcao(env, chat_id, sessao, "juntar", []);
        return;
      }
      const recentes = await videosRecentesIds(env, chat_id);
      const anterior = recentes.length
        ? recentes[recentes.length - 1] : "";
      await guardarVideo(env, chat_id, videoMsg.file_id);
      if (anterior && anterior !== videoMsg.file_id) {
        await dispararJuntar(env, chat_id, anterior,
                             videoMsg.file_id);
        await auditarAcao(env, chat_id, sessao, "juntar", []);
      }
      return;
    }
    // Vídeo com link/código da Shopee na legenda:
    // vira ACHADINHO e o vídeo dele é a mídia do
    // review (a fábrica baixa pelo file_id).
    const codVid = codigoAfiliado(legenda);
    const alvoVid = linkShopee(legenda)
      || (codVid ? `cod:${codVid}` : null);
    if (alvoVid) {
      await comandoAchadinho(env, chat_id, alvoVid,
                             null, videoMsg.file_id);
      return;
    }
    if (acaoVid === "achadinho" && argsVid[0]) {
      await comandoAchadinho(env, chat_id, argsVid[0],
                             null, videoMsg.file_id);
      return;
    }
    if (acaoVid === "criar_post" && argsVid[0]) {
      await comandoCriar(env, chat_id, "post", argsVid[0], [], [],
                         videoMsg.file_id);
      await auditarAcao(env, chat_id, sessao, "criar_post",
                        [argsVid[0]]);
      return;
    }
    if (acaoVid === "criar_carrossel") {
      await enviar(env, chat_id,
        "🎬 Vídeo junto só vale no CRIAR POST — manda o vídeo " +
        "com a legenda CRIAR POST <assunto> que eu uso ele " +
        "nas cenas do Reel.");
      return;
    }
    const pendTitulo = await tituloPendente(env, chat_id);
    if (pendTitulo) {
      // O título chegou ANTES do vídeo: o par se
      // completa agora — montagem direta.
      await dispararDireto(env, chat_id, pendTitulo,
        videoMsg.file_id);
      await auditarAcao(env, chat_id, sessao,
        "titulo_video", [pendTitulo]);
      return;
    }
    await guardarVideo(env, chat_id, videoMsg.file_id);
    return;
  }

  // Foto/documento: a legenda é o comando (LOGO ANUNCIANTE ou
  // CRIAR); sem legenda útil, a foto fica guardada por 10 min.
  if (mensagem.photo || mensagem.document) {
    if (!temCargo(sessao.cargo, "ADMINISTRADOR")) {
      await enviar(env, chat_id,
        `🔒 Seu cargo (${sessao.cargo}) só usa OPEN e OFF.`);
      return;
    }
    const bruto = await baixarMidia(env, mensagem);
    if (!bruto) {
      await enviar(env, chat_id, "📷 Não consegui baixar essa foto — tenta de novo.");
      return;
    }
    const legenda = (mensagem.caption || "").trim();
    if (legenda.toLowerCase() === "logo anunciante") {
      if (!temCargo(sessao.cargo, "CO-CEO")) {
        await enviar(env, chat_id,
          "🔒 A logo do anunciante é de CO-CEO pra cima.");
        return;
      }
      await registrarAuditoria(env, { tid: chat_id,
        nome: sessao.nome || "", cargo: sessao.cargo,
        acao: "logo", qtd: 0, resumo: "trocou a logo do anunciante" });
      await comandoLogoAnunciante(env, chat_id, bruto);
      return;
    }
    const fotosMsg = mensagem.photo || [];
    const fidFoto = fotosMsg.length
      ? fotosMsg[fotosMsg.length - 1].file_id
      : ((mensagem.document || {}).file_id || null);
    // Foto com link/código da Shopee na legenda:
    // vira ACHADINHO e a foto dele é o asset
    // principal do vídeo (a fábrica baixa pelo
    // file_id) — não depende do scraping.
    const codFoto = codigoAfiliado(legenda);
    const alvoFoto = linkShopee(legenda)
      || (codFoto ? `cod:${codFoto}` : null);
    if (alvoFoto) {
      await comandoAchadinho(env, chat_id, alvoFoto,
                             fidFoto);
      return;
    }
    const [acaoFoto, argsFoto] = interpretar(legenda);
    if (acaoFoto === "achadinho" && argsFoto[0]) {
      await comandoAchadinho(env, chat_id, argsFoto[0],
                             fidFoto);
      return;
    }
    if ((acaoFoto === "criar_post" || acaoFoto === "criar_carrossel") && argsFoto[0]) {
      await comandoCriar(env, chat_id,
                         acaoFoto === "criar_post" ? "post" : "carrossel",
                         argsFoto[0], [bruto], []);
      await auditarAcao(env, chat_id, sessao, acaoFoto,
                        [argsFoto[0]]);
      return;
    }
    await guardarFoto(env, chat_id, bruto);
    return;
  }

  const [acao, args] = interpretar(texto);
  // PORTÃO DE CARGO (2026-12-11): cada comando tem um
  // cargo mínimo. O que o cargo não pode usar nem
  // aparece na tela inicial dele — e a tentativa manual
  // é bloqueada aqui. AGENTE só OPEN e OFF;
  // ADMINISTRADOR produz; CO-CEO opera; CEO é tudo
  // (senhas, cargos, acessos e auditoria).
  const CARGO_DA_ACAO = {
    status_remoto: "CO-CEO", destravar: "CO-CEO",
    zerar: "CO-CEO", zerar_sim: "CO-CEO",
    reiniciar: "CO-CEO",
    fontes: "CO-CEO", add_fonte: "CO-CEO",
    tirar_fonte: "CO-CEO", ativar_fonte: "CO-CEO",
    remover_fonte: "CO-CEO", tirar_anunciante: "CO-CEO",
    logo_sem_foto: "CO-CEO",
    status: "ADMINISTRADOR", tema: "ADMINISTRADOR",
    tema_vazio: "ADMINISTRADOR",
    criar_post: "ADMINISTRADOR",
    criar_carrossel: "ADMINISTRADOR",
    criar_vazio: "ADMINISTRADOR",
    lote: "ADMINISTRADOR", bbb24h: "ADMINISTRADOR",
    juntar: "ADMINISTRADOR", fonte: "ADMINISTRADOR",
    gera: "ADMINISTRADOR", carrossel: "ADMINISTRADOR",
    achadinho: "ADMINISTRADOR",
    achadinho_sem_link: "ADMINISTRADOR",
    opcao_numero: "ADMINISTRADOR",
    auditoria: "CO-CEO", auditoria_busca: "CO-CEO",
    pix: "AGENTE", pix_vazio: "AGENTE",
    carteira: "AGENTE", pagamentos: "CO-CEO",
    acessos: "CEO", add_id: "CEO",
    add_id_invalido: "CEO", tirar_id: "CEO",
    tirar_id_invalido: "CEO",
    definir_senha: "CEO", definir_senha_invalido: "CEO",
    titulo_video: "ADMINISTRADOR",
    criar_senha: "CEO", criar_senha_invalido: "CEO",
    remover_senha_pessoal: "CEO",
    remover_senha_pessoal_invalido: "CEO",
    desativar_cargo: "CEO", ativar_cargo: "CEO",
    desativar_acesso: "CEO", ativar_acesso: "CEO",
  };
  const minimo = CARGO_DA_ACAO[acao];
  if (minimo && !temCargo(sessao.cargo, minimo)) {
    await enviar(env, chat_id,
      `🔒 Seu cargo (${sessao.cargo}) não tem acesso a esse comando.`);
    return;
  }
  switch (acao) {
    case "start":
      await enviarTelaInicial(env, chat_id, sessao.cargo);
      break;
    case "ajuda":
      await enviarTelaInicial(env, chat_id, sessao.cargo);
      break;
    case "open": await comandoOpen(env, chat_id); break;
    case "off": await comandoOff(env, chat_id); break;
    case "zerar": await comandoZerar(env, chat_id); break;
    case "zerar_sim": await comandoZerarConfirmar(env, chat_id); break;
    case "bbb24h": await comandoBbb24h(env, chat_id); break;
    case "lote": await comandoGerarLote(env, chat_id, args[0]); break;
    case "opcao_numero": await escolherOpcao(env, chat_id, null, args[0]); break;
    case "achadinho": await comandoAchadinho(env, chat_id, args[0]); break;
    case "achadinho_sem_link":
      await enviar(env, chat_id, ACHADINHO_ATIVO
        ? "🛍️ Manda junto o link do produto (completo ou encurtado shope.ee), ou o código: ACHADINHO <loja>.<produto> ou ACHADINHO <código do produto>"
        : MSG_ACHADINHO_OFF);
      break;
    case "juntar": await comandoJuntar(env, chat_id); break;
    case "status_remoto": await comandoStatusRemoto(env, chat_id); break;
    case "destravar": await comandoDestravar(env, chat_id); break;
    case "status": await comandoStatusNuvem(env, chat_id); break;
    case "tema": await comandoBuscar(env, chat_id, args[0] || ""); break;
    case "tema_vazio":
      await enviar(env, chat_id, "🔍 Manda o tema junto, assim: BUSCAR fazenda");
      break;
    case "fonte":
      await comandoFonte(env, chat_id, args[0] || "", args[1] || null);
      break;
    case "gera":
    case "carrossel":
      await comandoProducaoLocal(env, chat_id);
      break;
    case "acessos": await comandoAcessos(env, chat_id); break;
    case "sair": await comandoSair(env, chat_id); break;
    case "definir_senha":
      await comandoDefinirSenha(env, chat_id, args[0], args[1]);
      break;
    case "definir_senha_invalido":
      await enviar(env, chat_id, "🔑 Assim: DEFINIR SENHA <CARGO> <número> — ex.: DEFINIR SENHA AGENTE 1234. Cargos: CEO, CO-CEO, ADMINISTRADOR, AGENTE.");
      break;
    case "titulo_video":
      await comandoTituloVideo(env, chat_id, args[0]);
      break;
    case "criar_senha":
      await comandoCriarSenha(env, chat_id, args[0], args[1]);
      break;
    case "criar_senha_invalido":
      await enviar(env, chat_id, "🔑 Assim: CRIAR SENHA <CARGO> <número> — ex.: CRIAR SENHA ADMINISTRADOR 7777. Vale pra ADMINISTRADOR, AGENTE e CO-CEO (o CEO é único).");
      break;
    case "remover_senha_pessoal":
      await comandoRemoverSenhaPessoal(env, chat_id, args[0]);
      break;
    case "remover_senha_pessoal_invalido":
      await enviar(env, chat_id, "🔑 Assim: REMOVER SENHA PESSOAL <número>.");
      break;
    case "desativar_cargo":
      await comandoCargoOnOff(env, chat_id, args[0], false);
      break;
    case "ativar_cargo":
      await comandoCargoOnOff(env, chat_id, args[0], true);
      break;
    case "desativar_acesso":
      await comandoAcessoOnOff(env, chat_id, args[0], false);
      break;
    case "ativar_acesso":
      await comandoAcessoOnOff(env, chat_id, args[0], true);
      break;
    case "auditoria":
      await comandoAuditoria(env, chat_id, sessao);
      break;
    case "pix":
      await comandoPix(env, chat_id, sessao, args[0]);
      break;
    case "pix_vazio":
      await comandoPixVer(env, chat_id, sessao);
      break;
    case "carteira":
      await comandoCarteira(env, chat_id, sessao);
      break;
    case "pagamentos":
      await comandoPagamentos(env, chat_id, sessao);
      break;
    case "auditoria_busca":
      await comandoAuditoria(env, chat_id, sessao, args[0]);
      break;
    case "reiniciar": await comandoReiniciar(env, chat_id); break;
    case "add_id": await comandoAddId(env, chat_id, args[0], args[1] || ""); break;
    case "add_id_invalido":
      await enviar(env, chat_id, "🔑 Assim: ADD ID <numero> [nome] — ex.: ADD ID 123456789 Maria");
      break;
    case "tirar_id": await comandoTirarId(env, chat_id, args[0] || ""); break;
    case "tirar_id_invalido":
      await enviar(env, chat_id, "🔑 Assim: TIRAR ID <numero>");
      break;
    case "fontes": await comandoFontes(env, chat_id); break;
    case "add_fonte": await comandoAddFonte(env, chat_id, args[0], args[1]); break;
    case "add_fonte_invalido":
      await enviar(env, chat_id, "📰 Assim: ADD FONTE <nome> <link do site ou do feed RSS> — ex.: ADD FONTE Choquei https://choquei.com");
      break;
    case "tirar_fonte": await comandoTirarFonte(env, chat_id, args[0] || ""); break;
    case "ativar_fonte": await comandoAtivarFonte(env, chat_id, args[0] || ""); break;
    case "remover_fonte": await comandoRemoverFonte(env, chat_id, args[0] || ""); break;
    case "tirar_anunciante": await comandoTirarAnunciante(env, chat_id); break;
    case "logo_sem_foto":
      await enviar(env, chat_id, "🖼️ Manda a FOTO do anunciante com a legenda LOGO ANUNCIANTE que eu gravo ela no lugar do 'SUA LOGO AQUI'.");
      break;
    case "criar_post":
      await comandoCriar(env, chat_id, "post", args[0] || "", [], await fotosGuardadas(env, chat_id), await videoGuardado(env, chat_id));
      break;
    case "criar_carrossel":
      await comandoCriar(env, chat_id, "carrossel", args[0] || "", [], await fotosGuardadas(env, chat_id));
      break;
    case "criar_vazio":
      await enviar(env, chat_id, "✍️ Manda o assunto junto, assim: CRIAR POST gkay bbb ou CRIAR CARROSSEL gkay bbb");
      break;
    default:
      break; // ignorar: mensagem sem texto útil
  }
  // AUDITORIA da ação pedida (quem, cargo, quanto e o
  // quê) — nunca trava a operação. E a mensagem do
  // DEFINIR SENHA some do chat: ela carrega a senha nova.
  await auditarAcao(env, chat_id, sessao, acao, args);
  if (acao === "definir_senha" ||
      acao === "definir_senha_invalido" ||
      acao === "criar_senha" ||
      acao === "criar_senha_invalido" ||
      acao === "remover_senha_pessoal" ||
      acao === "remover_senha_pessoal_invalido" ||
      acao === "pix") {
    await apagarMensagem(env, chat_id, mensagem.message_id);
  }
}

export default {
  async fetch(request, env, ctx) {
    if (request.method === "GET") {
      return new Response("Bot Oxente Visse na nuvem — webhook ativo.",
                          { status: 200,
                            headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
    if (request.method !== "POST") {
      return new Response("Método não permitido", { status: 405 });
    }
    let update;
    try { update = await request.json(); }
    catch { return new Response("JSON inválido", { status: 400 }); }
    // Responde 200 na hora e processa em seguida (waitUntil):
    // resposta lenta faria o Telegram reenviar a mesma mensagem.
    ctx.waitUntil(processar(update, env).catch(() => {}));
    return new Response("ok", { status: 200 });
  },
};
