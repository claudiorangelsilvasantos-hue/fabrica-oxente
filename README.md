# 🏭 Fábrica Oxente Visse — no GitHub Actions (grátis)

A fábrica produz os Reels **na nuvem do GitHub, de graça**, e entrega
**vídeo + legenda no seu Telegram**. Você só recebe no Telegram e posta
na mão no Instagram. **Nada roda no iPhone e nada posta sozinho.**

## 💰 Quanto custa? (a parte boa)

- **Repositório PÚBLICO = grátis e ILIMITADO.** O GitHub deixa usar os
  computadores dele (runners padrão) sem teto de minutos em repo público.
- **Repositório PRIVADO = 2.000 minutos por mês** no plano grátis.
  Nesse ritmo (29 Reels por dia, uns 3 a 4 minutos cada) dá uns
  100 minutos por dia, ou seja, uns 3.000 por mês — **estoura o limite
  do privado**. Por isso o repo tem que ser **PÚBLICO**.
- E é seguro ser público: **nenhuma chave fica no código**. A chave do
  Gemini, o token do bot e o chat id ficam só nos **Secrets** do GitHub,
  que ninguém vê. O código só tem os nomes deles, nunca os valores.
- O Gemini grátis e o Telegram também não cobram nada.
- ⚠️ **Nunca cole chave, token ou senha no código, numa issue ou num
  comentário do repo.** Se colar sem querer, apague e gere outra.

## 📱 O que você precisa ter na mão

1. A **chave do Gemini** (a mesma que já está no seu Termux).
2. O **token do bot** `@Oxentevissebot` (o que o BotFather te deu).
3. O **chat id** do Telegram — abre o `@userinfobot` no Telegram e ele
   mostra o seu número de chat. É só um número.
4. **(Opcional, recomendado)** A **chave do Groq** — é o **plano B
   automático**: quando a cota diária grátis do Gemini acaba, a fábrica
   troca sozinha pro Groq e continua produzindo, sem parar. A chave é
   grátis em **console.groq.com** (cria a conta, toca em **API Keys**
   e gera a sua). Sem ela, nada muda: a fábrica segue como sempre.

## 🚀 Passo a passo (tudo pelo iPhone)

### 1. Criar a conta no GitHub (grátis)
- Abre o Safari e vai em **github.com**.
- Toca em **Sign up**, cria usuário, e-mail e senha.
- Confirma o e-mail que o GitHub mandar.

### 2. Criar o repositório PÚBLICO
- Toca no **+** no topo e em **New repository**.
- Nome: `fabrica-oxente` (pode ser outro nome).
- Marca **Public** (é o ponto mais importante!).
- Marca **Add a README file**.
- Toca em **Create repository**.

### 3. Subir os arquivos desta pasta
- Dentro do repo, toca em **Add file** e depois em **Upload files**.
- Seleciona **todos os arquivos desta pasta** (inclusive a pasta
  `.github` e a pasta `assets` — o iPhone mostra elas se você subir
  a pasta inteira; se não aparecer, suba arquivo por arquivo mantendo
  os mesmos nomes e pastas).
- Toca em **Commit changes**.
- Confere se apareceram: `produzir.py`, `posted.json`, `README.md`,
  a pasta `.github/workflows/fabrica.yml` e a pasta `assets` com
  `logo.png` e `encerramento.png`.

### 4. Colocar os 3 Secrets (as chaves)
- No repo, toca em **Settings** e depois em **Secrets and variables**
  e em **Actions**.
- Toca em **New repository secret** e cria um por vez:
  - Nome: `GEMINI_API_KEY` — Valor: a sua chave do Gemini.
  - Nome: `TELEGRAM_BOT_TOKEN` — Valor: o token do bot.
  - Nome: `TELEGRAM_CHAT_ID` — Valor: o número do chat id.
  - **(Opcional)** Nome: `GROQ_API_KEY` — Valor: a sua chave do Groq
    (plano B automático: assume quando a cota do Gemini acaba).
- Toca em **Add secret** em cada um. Pronto, ninguém vê os valores.

### 5. Testar agora (botão Run workflow)
- Toca na aba **Actions** e depois em **Fabrica Oxente Visse**.
- Toca em **Run workflow** e depois no botão verde **Run workflow**.
- Espera uns 3 a 4 minutos e olha o Telegram: tem que chegar
  **primeiro o vídeo sozinho** e **depois a legenda sozinha**.
- Se der erro, abre a execução na aba Actions e lê as últimas linhas
  em vermelho — lá diz o que faltou (quase sempre é um Secret errado).

### 6. Pronto — ela trabalha sozinha
- A partir daí a fábrica roda **sozinha, de 30 em 30 minutos,
  das 8h às 22h30** (horário de Brasília), e entrega tudo no Telegram.
- Você só posta na mão no Instagram, no modo **Original (fit)**.

## 🎛️ Como mudar o ritmo

- Abre o arquivo `.github/workflows/fabrica.yml` no GitHub e toca no
  lápis pra editar as duas linhas de `cron`.
- O horário do GitHub é em **UTC** — Brasília é UTC menos 3 horas.
  Então `11` no cron = `8h` em Brasília.
- Exemplos:
  - De hora em hora, 8h às 22h: `'0 11-22 * * *'` (uma linha só).
  - De 30 em 30 min, só de dia: as duas linhas que já estão lá.
  - Parar tudo: apaga as linhas de `cron` e deixa só o
    `workflow_dispatch` (aí só roda quando você apertar o botão).

## 🧾 O que cada arquivo faz

| Arquivo | Pra que serve |
|---|---|
| `produzir.py` | O cérebro: busca notícia fresca, escreve legenda e narração, monta o vídeo e manda pro Telegram. |
| `.github/workflows/fabrica.yml` | O relógio: diz quando rodar e o que instalar. |
| `posted.json` | A memória: guarda os eventos já entregues pra nunca repetir. |
| `assets/logo.png` | A logo do sertão que vai no canto do vídeo. |
| `assets/encerramento.png` | A imagem final SIGA / COMENTE / COMPARTILHE. |
| `SETUP-RAPIDO.txt` | Este guia em versão curtinha. |

## 🛡️ Regras que a fábrica já segue sozinha

- 1 Reel por execução, sempre com notícia fresca e conferida na fonte.
- Nunca repete o mesmo evento (nem com número diferente: "800 mil sem
  luz" e "840 mil sem luz" contam como o mesmo fato).
- Legenda no formato da casa: título com emojis, `PARA TUDO! OXENTE!`,
  história completa no post, linha `Fonte:`, pergunta final e
  **exatamente 5 hashtags**, sempre com `#OxenteVisse`.
- Nunca manda o leitor pro site da fonte e nunca faz publi grátis.
- Narração 100% nossa, voz masculina, sem a voz original de ninguém.
- Vídeo 1080x1920, logo 200px no canto, título longe da borda,
  final de 4 segundos parado.
- **Nunca posta no Instagram.** Só entrega no Telegram.

## 🆘 Se algo der errado

- **Não chegou nada no Telegram:** confere os 3 Secrets (nome e valor).
  O mais comum é o chat id errado — pega de novo no `@userinfobot`.
- **A execução falhou e diz "nenhum assunto fresco e novo":** é normal
  de vez em quando (nada novo nos portais). Na próxima ela tenta de novo.
- **O vídeo chegou mas a legenda não:** o vídeo e a legenda ficam
  guardados 7 dias na aba Actions, na execução, em **Artifacts** —
  baixa de lá e copia a legenda na mão.
- **Gemini fora do ar:** a fábrica não para — ela monta o Reel direto
  do resumo do portal e entrega do mesmo jeito.
- **Cota diária do Gemini acabou:** se você criou o Secret opcional
  `GROQ_API_KEY`, a fábrica troca sozinha pro Groq e continua
  produzindo no mesmo padrão (você vê no log da execução a frase
  "trocando pro Groq (plano B)"). Sem o Secret, ela usa o modo do
  resumo do portal até a cota do Gemini voltar no dia seguinte.
- **Quero parar tudo:** apaga as linhas de `cron` do `fabrica.yml`
  ou desativa o workflow na aba Actions.
