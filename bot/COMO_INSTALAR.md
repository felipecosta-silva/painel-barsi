# Como ligar o bot que responde comandos no Telegram

Este guia explica passo a passo como colocar no ar o Cloudflare Worker gratuito do Painel Barsi. Depois de configurado, você manda `/ordens`, `/teto ITSA4`, `/carteira`, `/alertas` ou `/vigia` no Telegram e o bot responde em segundos.

> **Importante sobre `tools/telegram_configurar.py`:** depois que você registrar o webhook abaixo, o script `tools/telegram_configurar.py` (que usa `getUpdates`) para de funcionar enquanto o webhook estiver ativo. Isso é normal no Telegram — ele só serve para descobrir seu `TELEGRAM_CHAT_ID`, que você já tem salvo.

---

## Passo 1 — Criar a conta gratuita na Cloudflare

1. Acesse https://dash.cloudflare.com/sign-up e crie uma conta gratuita (plano **Free**; não precisa cadastrar cartão de crédito).
2. Confirme o seu e-mail no link enviado pela Cloudflare.

---

## Passo 2 — Criar o Worker e colar o código

1. No menu esquerdo do painel da Cloudflare, clique em **Compute (Workers)** → **Workers & Pages**.
2. Clique em **Create** (ou **Create application**) → **Start with Hello World!** (ou **Create Worker**).
3. Dê um nome simples ao Worker, por exemplo `fehmir-bot`, e clique em **Deploy**.
4. Na tela seguinte, clique em **Edit code** (no canto superior direito).
5. Apague todo o código de exemplo que vier no editor e cole **todo o conteúdo** do arquivo `bot/worker.js` deste repositório.
6. Clique em **Deploy** (canto superior direito) para salvar.
7. Anote a URL do Worker exibida no topo (será algo como `https://fehmir-bot.SEU-SUBDOMINIO.workers.dev`).

---

## Passo 3 — Cadastrar os 3 segredos na Cloudflare

Antes de cadastrar, gere uma senha aleatória forte para o `WEBHOOK_SECRET` rodando um destes comandos no computador:

- No **PowerShell** (Windows):
  ```powershell
  [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
  ```
- Ou no **Python**:
  ```bash
  python -c "import secrets; print(secrets.token_hex(24))"
  ```

Anote essa senha gerada (vamos chamá-la de `SUA_SENHA_WEBHOOK`).

Agora cadastre os **3 segredos** no Worker (nunca no código):

1. Na página do Worker `fehmir-bot` na Cloudflare, clique na aba **Settings** → **Variables and Secrets**.
2. Em **Variables and Secrets**, clique em **+ Add** e selecione **Secret** (criptografado) para cada um dos 3 itens abaixo:
   - **Nome:** `WEBHOOK_SECRET` · **Valor:** a senha gerada acima (`SUA_SENHA_WEBHOOK`)
   - **Nome:** `TELEGRAM_CHAT_ID` · **Valor:** o número do seu chat (ex.: `123456789`). O GitHub não deixa ler um segredo depois de salvo; para descobrir de novo, **antes do Passo 4**, mande um "oi" ao bot e rode `python tools/telegram_configurar.py`.
   - **Nome:** `TELEGRAM_BOT_TOKEN` · **Valor:** o token do bot. Para vê-lo de novo: no Telegram, abra o `@BotFather` → `/mybots` → escolha o seu bot → **API Token**.
3. Clique em **Deploy** / **Save** após adicionar os 3 segredos.

---

## Passo 4 — Registrar o webhook no Telegram

1. Monte a URL abaixo substituindo os três trechos entre `<...>` pelos seus valores reais (sem os sinais `<` e `>`):

   ```text
   https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook?url=<URL_DO_WORKER>&secret_token=<SUA_SENHA_WEBHOOK>
   ```

   Exemplo ilustrativo (com dados fictícios):
   `https://api.telegram.org/bot123456:ABC/setWebhook?url=https://fehmir-bot.exemplo.workers.dev&secret_token=abc123...`

2. Cole essa URL pronta na barra de endereços do navegador e aperte **Enter**.
3. O navegador deve mostrar uma resposta parecida com:
   ```json
   {"ok":true,"result":true,"description":"Webhook was set"}
   ```

---

## Passo 5 — Testar no Telegram

1. Abra a conversa com o seu bot no Telegram.
2. Envie `/ajuda`.
3. O bot deve responder imediatamente com a lista de comandos. Teste também `/ordens`, `/teto ITSA4`, `/carteira`, `/alertas` e `/vigia`.

*(Se os dados no `bot.json` ainda não tiverem sido publicados no GitHub depois desta rodada, faça o commit + push e rode o workflow **Analista automatico** uma vez na mão pelo Actions.)*

---

## Como desfazer (desligar o webhook)

Se algum dia quiser desligar este bot ou voltar a usar `tools/telegram_configurar.py`:

1. Abra no navegador (trocando `<TELEGRAM_BOT_TOKEN>` pelo token real):
   ```text
   https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/deleteWebhook
   ```
2. Quando aparecer `{"ok":true,"result":true,"description":"Webhook was deleted"}`, o bot volta ao modo anterior (apenas avisos automáticos do GitHub Actions).
3. Se quiser, você também pode apagar o Worker `fehmir-bot` no painel da Cloudflare (**Settings** → **Delete**).
