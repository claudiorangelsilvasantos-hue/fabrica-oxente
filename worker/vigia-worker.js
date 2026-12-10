// ============================================================
// VIGIA DA BBB24H — o OLHO da função, na Cloudflare (grátis)
// ============================================================
// Arquitetura final do Rangel (2026-12-10 18:46): "vai ficar
// no bot: o GitHub + Cloudflare" — o olho lê as páginas do X
// a cada poucos minutos SEM login e SEM gastar o plano do
// Muse; a produção roda no GitHub (vigia.py chama este
// Worker como PRIMEIRA rota de leitura) e o comando é pelo
// bot do Telegram.
//
// POR QUE AQUI: o X não responde às leituras diretas dos
// computadores do GitHub (a vigia nasceu "cega" lá — 5
// tentativas, nenhuma rota respondeu), mas responde à rede
// da Cloudflare: o teste de 2026-12-10 18:38 leu a página da
// Central Reality daqui com status 200 e o mesmo post mais
// novo que a leitura da máquina da assistente.
//
// CONTRATO (o que a vigia.py consome — NÃO mudou):
//   GET https://vigia-teste.claudiorangelsilvasantos.workers.dev/?conta=<handle>
//   → 200 com um JSON: a LISTA dos posts da conta, do mais
//     novo pro mais antigo, cada um assim:
//       { "id": "2130...", "texto": "...", "fotos": [urls],
//         "video_url": "https://video.twimg.com/....mp4" | null,
//         "conta": "<handle>", "reply": false, "rt": false }
//   Erro de leitura → status 502 com {"erro": "..."} (a
//   vigia cai pras rotas de reserva dela: srv/cdn/RSS).
//
// RESILIÊNCIA (correção de 2026-12-10 20:00, desenho da
// auditoria do Gemini): o 429 do X é disparado por RAJADA
// e por insistência na mesma rota — então aqui dentro:
//   1. CACHE DE BORDA (Cache API): uma leitura boa serve
//      as checagens seguintes por até 120s SEM bater no X;
//      se todas as rotas falharem, o cache de até 600s é
//      servido mesmo velho (stale-if-error) — a vigia
//      atravessa o apagão curto sem ficar cega.
//   2. ROTAS EM CADEIA, sem retry no mesmo host: srv →
//      cdn (outro host do X, com balde de cota separado)
//      → relay público (codetabs, que sai por outra rede).
//      Uma rota que responde 429/erro passa a vez na hora.
// Sem segredos, sem estado além do cache: só lê rotas
// públicas de timeline do X (as mesmas que os espelhos
// públicos usam), extrai os posts do __NEXT_DATA__ e
// normaliza.
// ============================================================

const CONTAS = ["centralreality", "choquei", "bbb",
                "realitysocial", "hugogloss"];

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) " +
  "AppleWebKit/537.36 (KHTML, like Gecko) " +
  "Chrome/124.0.0.0 Safari/537.36";

const HEADERS = { "user-agent": UA,
                  "accept-language": "pt-BR,pt;q=0.9" };

// O cache de borda: fresco por 120s (a vigia checa a cada
// ~3 min, então a maioria das checagens nem encosta no X)
// e aproveitável velho por até 600s quando tudo falha.
const CACHE_FRESCO_MS = 120000;
const CACHE_VELHO_MS = 600000;

function urlSrv(conta) {
  return "https://syndication.twitter.com/srv/timeline-profile/screen-name/" + conta;
}

function urlCdn(conta) {
  return "https://cdn.syndication.twimg.com/timeline/profile?screen_name=" + conta;
}

// Extrai o objeto JSON do <script id="__NEXT_DATA__"> da
// página — é onde as rotas srv/cdn entregam a timeline.
function extrairNextData(html) {
  const m = html.match(/<script id="__NEXT_DATA__" type="application\/json">([\s\S]*?)<\/script>/);
  if (!m) throw new Error("__NEXT_DATA__ não veio na página");
  return JSON.parse(m[1]);
}

// ROTA A — o srv do X (a rota original do olho).
async function buscarViaSrv(conta) {
  const resp = await fetch(urlSrv(conta), { headers: HEADERS });
  if (resp.status !== 200) {
    throw new Error("srv: o X respondeu " + resp.status);
  }
  return extrairNextData(await resp.text());
}

// ROTA B — o cdn do X: outro host, balde de cota separado.
// A resposta é um JSON com o HTML da timeline no campo
// "body" — o __NEXT_DATA__ é extraído dele do mesmo jeito.
async function buscarViaCdn(conta) {
  const resp = await fetch(urlCdn(conta), { headers: HEADERS });
  if (resp.status !== 200) {
    throw new Error("cdn: o X respondeu " + resp.status);
  }
  const dados = JSON.parse(await resp.text());
  if (!dados || !dados.body) {
    throw new Error("cdn: a resposta veio sem o campo body");
  }
  return extrairNextData(dados.body);
}

// ROTA C — o relay público (codetabs): busca a MESMA
// página do srv, mas saindo pela rede de outro provedor —
// quando o 429 é do endereço da Cloudflare, esta rota
// escapa dele. A resposta é o HTML cru, igual à Rota A.
async function buscarViaRelay(conta) {
  const alvo = "https://api.codetabs.com/v1/proxy?quest=" +
    encodeURIComponent(urlSrv(conta));
  const resp = await fetch(alvo, { headers: HEADERS });
  if (resp.status !== 200) {
    throw new Error("relay: respondeu " + resp.status);
  }
  return extrairNextData(await resp.text());
}

const ROTAS = [buscarViaSrv, buscarViaCdn, buscarViaRelay];

// A cadeia de rotas: a primeira que entregar posts vence.
// NENHUMA rota ganha segunda tentativa no mesmo host —
// 429/erro passa a vez na hora pra próxima.
async function buscarPosts(conta) {
  let ultimoErro = null;
  for (const rota of ROTAS) {
    try {
      const posts = postsDaTimeline(await rota(conta), conta);
      if (posts.length) return posts;
      ultimoErro = new Error("a timeline veio sem posts");
    } catch (e) {
      ultimoErro = e;
    }
  }
  throw ultimoErro || new Error("nenhuma rota respondeu");
}

// A melhor variante mp4 de um vídeo do post: a de MAIOR
// bitrate entre as variantes video/mp4 (progressivas).
function melhorVideo(media) {
  const info = media.video_info;
  if (!info || !Array.isArray(info.variants)) return null;
  let melhor = null;
  let maior = -1;
  for (const v of info.variants) {
    if (v.content_type === "video/mp4" && v.url) {
      const b = v.bitrate || 0;
      if (b > maior) {
        maior = b;
        melhor = v.url;
      }
    }
  }
  return melhor;
}

// Normaliza UM tweet da timeline pro contrato da vigia.
function normalizar(tw, conta) {
  const fotos = [];
  let video = null;
  const entidades = (tw.extended_entities && tw.extended_entities.media) ||
                    (tw.entities && tw.entities.media) || [];
  for (const md of entidades) {
    if (md.type === "photo" && md.media_url_https) {
      fotos.push(md.media_url_https + "?name=orig");
    } else if ((md.type === "video" || md.type === "animated_gif") && !video) {
      video = melhorVideo(md);
    }
  }
  const texto = (tw.full_text || tw.text || "")
    .replace(/https:\/\/t\.co\/\S+\s*$/g, "").trim();
  return {
    id: String(tw.id_str || tw.id || ""),
    texto: texto,
    fotos: fotos,
    video_url: video,
    conta: conta,
    reply: !!tw.in_reply_to_status_id_str,
    rt: (tw.full_text || tw.text || "").startsWith("RT @"),
  };
}

// A timeline mora em props.pageProps.timeline.entries, com
// os tweets em entry.content.tweet — o mesmo caminho que a
// vigia.py lê nas rotas dela.
function postsDaTimeline(dados, conta) {
  const pp = (dados.props && dados.props.pageProps) || {};
  const entradas = (pp.timeline && pp.timeline.entries) || [];
  const posts = [];
  for (const e of entradas) {
    const tw = e && e.content && e.content.tweet;
    if (!tw) continue;
    const p = normalizar(tw, conta);
    if (p.id) posts.push(p);
  }
  return posts;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const conta = (url.searchParams.get("conta") || "centralreality")
      .replace(/^@/, "").toLowerCase();
    if (!CONTAS.includes(conta)) {
      return Response.json(
        { erro: "conta fora da lista da vigia: " + conta },
        { status: 400 });
    }

    // 1) O CACHE primeiro: leitura fresca (até 120s) nem
    // encosta no X — é o que quebra a rajada da vigia.
    const cache = caches.default;
    const chave = new Request(url.toString(), { method: "GET" });
    let emCache = null;
    let idadeCacheMs = Infinity;
    try {
      emCache = await cache.match(chave);
      if (emCache) {
        idadeCacheMs = Date.now() -
          Number(emCache.headers.get("x-vigia-ts") || 0);
      }
    } catch (e) {
      emCache = null;  // o cache é melhor-esforço, nunca trava
    }
    if (emCache && idadeCacheMs <= CACHE_FRESCO_MS) {
      return emCache;
    }

    // 2) As rotas em cadeia (srv → cdn → relay).
    try {
      const posts = await buscarPosts(conta);
      const resp = Response.json(posts, {
        headers: { "x-vigia-ts": String(Date.now()) },
      });
      const gravar = cache.put(chave, resp.clone())
        .catch(() => {});
      if (ctx && ctx.waitUntil) ctx.waitUntil(gravar);
      else await gravar;
      return resp;
    } catch (e) {
      // 3) Tudo falhou: o cache velho (até 600s) segura a
      // vigia de pé durante o apagão curto do X.
      if (emCache && idadeCacheMs <= CACHE_VELHO_MS) {
        return emCache;
      }
      return Response.json(
        { erro: String(e && e.message || e) }, { status: 502 });
    }
  },
};
