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
// CONTRATO (o que a vigia.py consome):
//   GET https://vigia-teste.claudiorangelsilvasantos.workers.dev/?conta=<handle>
//   → 200 com um JSON: a LISTA dos posts da conta, do mais
//     novo pro mais antigo, cada um assim:
//       { "id": "2130...", "texto": "...", "fotos": [urls],
//         "video_url": "https://video.twimg.com/....mp4" | null,
//         "conta": "<handle>", "reply": false, "rt": false }
//   Erro de leitura → status 502 com {"erro": "..."} (a
//   vigia cai pras rotas de reserva dela: srv/cdn/RSS).
//
// Sem segredos, sem estado: só lê a rota pública de timeline
// do X (a mesma que os espelhos públicos usam), extrai os
// posts do __NEXT_DATA__ e normaliza. Um 429 ganha UMA
// segunda tentativa depois de uma pausa curta.
// ============================================================

const CONTAS = ["centralreality", "choquei", "bbb",
                "realitysocial", "hugogloss"];

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) " +
  "AppleWebKit/537.36 (KHTML, like Gecko) " +
  "Chrome/124.0.0.0 Safari/537.36";

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

// Busca a página da timeline da conta na rota srv do X. Um
// 429 (limite de taxa) ganha uma segunda tentativa.
async function buscarPagina(conta) {
  const url = "https://syndication.twitter.com/srv/timeline-profile/screen-name/" + conta;
  for (let tentativa = 1; tentativa <= 2; tentativa++) {
    const resp = await fetch(url, {
      headers: { "user-agent": UA, "accept-language": "pt-BR,pt;q=0.9" },
    });
    if (resp.status === 200) {
      return await resp.text();
    }
    if (resp.status === 429 && tentativa === 1) {
      await sleep(3000);
      continue;
    }
    throw new Error("o X respondeu " + resp.status);
  }
  throw new Error("o X respondeu 429 duas vezes");
}

// Extrai o objeto JSON do <script id="__NEXT_DATA__"> da
// página — é onde a rota srv entrega a timeline inteira.
function extrairNextData(html) {
  const m = html.match(/<script id="__NEXT_DATA__" type="application\/json">([\s\S]*?)<\/script>/);
  if (!m) throw new Error("__NEXT_DATA__ não veio na página");
  return JSON.parse(m[1]);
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
  async fetch(request) {
    const url = new URL(request.url);
    const conta = (url.searchParams.get("conta") || "centralreality")
      .replace(/^@/, "").toLowerCase();
    if (!CONTAS.includes(conta)) {
      return Response.json(
        { erro: "conta fora da lista da vigia: " + conta },
        { status: 400 });
    }
    try {
      const html = await buscarPagina(conta);
      const dados = extrairNextData(html);
      const posts = postsDaTimeline(dados, conta);
      if (!posts.length) {
        return Response.json(
          { erro: "a timeline veio sem posts" }, { status: 502 });
      }
      return Response.json(posts);
    } catch (e) {
      return Response.json(
        { erro: String(e && e.message || e) }, { status: 502 });
    }
  },
};
