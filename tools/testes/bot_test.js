// Testes do bot Cloudflare Worker (bot/worker.js - Rodada 55)
// Uso: node tools/testes/bot_test.js
const assert = require("assert");
const path = require("path");
const { pathToFileURL } = require("url");

const ENV_TESTE = {
  WEBHOOK_SECRET: "teste-local",
  TELEGRAM_CHAT_ID: "999888777",
  TELEGRAM_BOT_TOKEN: "123:teste",
};

function makeBotFixture(geradoIso) {
  return {
    gerado: geradoIso || new Date().toISOString(),
    ordens: [
      {
        ticker: "BBSE3",
        quant: 1,
        limite: 35.0,
        limiteRegra: 35.0,
        ate: "2026-12-31",
        ultimo: 35.85,
        dataUltimo: "2026-12-18",
        noPreco: false,
      },
    ],
    textoOrdens:
      "📋 Ordens do dia 21/12 (Nubank: valem só hoje)\n• BBSE3 · 1 × R$ 35,00 · último R$ 35,85 (18/12)\nTotal se todas executarem: R$ 35,00",
    tetos: {
      ITSA3: { teto: 14.46, compra: 13.01, preco: 12.75, data: "2026-12-18", margemPct: 11.8, metodo: "Bazin projetivo", setor: "Holdings" },
      ITSA4: { teto: 14.46, compra: 13.01, preco: 12.68, data: "2026-12-18", margemPct: 12.3, metodo: "Bazin projetivo", setor: "Holdings" },
      ITUB4: { teto: 38.0, compra: 34.2, preco: 35.0, data: "2026-12-18", margemPct: 7.9, metodo: "Bazin projetivo", setor: "Bancos" },
      BBSE3: { teto: 45.72, compra: 41.15, preco: 35.85, data: "2026-12-18", margemPct: 21.6, metodo: "Bazin projetivo", setor: "Seguros" },
    },
    carteira: {
      total: 318.88,
      dataPrecos: "2026-12-18",
      notaRendaFixa: "(só renda variável)",
      ativos: {
        ITSA4: { quant: 11, preco: 12.68, data: "2026-12-18", valor: 139.48, varDiaPct: 0.1, teto: 14.46, compra: 13.01 },
        BBSE3: { quant: 5, preco: 35.88, data: "2026-12-18", valor: 179.4, varDiaPct: -1.2, teto: 45.72, compra: 41.15 },
        BTC: { quant: 0.001, preco: null, data: null, valor: null, varDiaPct: null, teto: null, compra: null },
      },
    },
    alertas: [
      { ticker: "BBSE3", tipo: "compra", condicao: "<=", valor: 35.0, texto: "esperar", ultimo: 35.85, disparada: false },
      { ticker: "ITSA4", tipo: "compra", condicao: "<=", valor: 12.7, texto: "reforço", ultimo: 12.68, disparada: true },
    ],
    vigia: [],
  };
}

function makeReq(text, chatId, secretHeader) {
  const headers = { "Content-Type": "application/json" };
  if (secretHeader !== undefined) {
    headers["X-Telegram-Bot-Api-Secret-Token"] = secretHeader;
  }
  return new Request("https://fehmir-bot.example.workers.dev/", {
    method: "POST",
    headers,
    body: JSON.stringify({
      update_id: 1,
      message: {
        message_id: 10,
        chat: { id: Number(chatId) },
        text,
      },
    }),
  });
}

(async () => {
  const mod = await import(pathToFileURL(path.resolve(__dirname, "../../bot/worker.js")).href);
  const worker = mod.default;

  const enviadas = [];
  let botAtual = makeBotFixture("2026-12-21T19:52:00-03:00");
  const origFetch = globalThis.fetch;

  globalThis.fetch = async (url, opts) => {
    const u = String(url);
    if (u.endsWith("/dados/bot.json")) {
      return new Response(JSON.stringify(botAtual), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    if (u.includes("/sendMessage")) {
      enviadas.push(JSON.parse(opts.body));
      return new Response(JSON.stringify({ ok: true, result: {} }), { status: 200 });
    }
    throw new Error(`Fetch inesperado: ${u}`);
  };

  try {
    // 1. Segredo do webhook errado -> 401 e zero chamadas ao Telegram
    const rBadSec = await worker.fetch(makeReq("/ajuda", ENV_TESTE.TELEGRAM_CHAT_ID, "errado"), ENV_TESTE);
    assert(rBadSec.status === 401 || rBadSec.status === 403, `Esperava 401/403, veio ${rBadSec.status}`);
    assert.strictEqual(enviadas.length, 0);

    // 2. Chat errado -> nenhuma resposta enviada no Telegram
    const rBadChat = await worker.fetch(makeReq("/ordens", "111222333", ENV_TESTE.WEBHOOK_SECRET), ENV_TESTE);
    assert.strictEqual(rBadChat.status, 200);
    assert.strictEqual(enviadas.length, 0);

    // Data fixa recente para os comandos exatos (menos de 1 dia util atras)
    botAtual = makeBotFixture(new Date(Date.now() - 3600 * 1000).toISOString());
    const seloEsperado = mod.seloDeDados(botAtual, Date.now());

    async function enviarCmd(txt) {
      enviadas.length = 0;
      const res = await worker.fetch(makeReq(txt, ENV_TESTE.TELEGRAM_CHAT_ID, ENV_TESTE.WEBHOOK_SECRET), ENV_TESTE);
      assert.strictEqual(res.status, 200);
      assert(enviadas.length >= 1, `Comando "${txt}" nao gerou resposta`);
      return enviadas.map(x => x.text);
    }

    // 3a. /ordens e ordens sem barra
    const [mOrdens] = await enviarCmd("/ordens");
    assert.strictEqual(mOrdens, `${botAtual.textoOrdens}\n${seloEsperado}`);
    const [mOrdensSemBarra] = await enviarCmd("ordens");
    assert.strictEqual(mOrdensSemBarra, mOrdens);

    // 3b & 4. /teto ITSA4 e /teto itsa4 minusculo
    const esperadoTeto = `ITSA4 · teto R$ 14,46 · compra até R$ 13,01 · último R$ 12,68 (18/12) · margem 12,3% · Bazin projetivo\n${seloEsperado}`;
    assert.strictEqual((await enviarCmd("/teto ITSA4"))[0], esperadoTeto);
    assert.strictEqual((await enviarCmd("/teto itsa4"))[0], esperadoTeto);

    // 5. Ticker desconhecido sugere parecidos
    const [mDesc] = await enviarCmd("/teto itsa9");
    assert.strictEqual(mDesc, `Não achei ITSA9. Parecidos: ITSA3, ITSA4.\n${seloEsperado}`);

    // /teto sem ticker
    const [mSemTk] = await enviarCmd("/teto");
    assert(mSemTk.includes("Exemplo: /teto ITSA4"), mSemTk);

    // 3c. /carteira (inclui ordenacao por valor, status, BTC sem cotacao e nota renda variavel)
    const [mCart] = await enviarCmd("/carteira");
    const espCart = [
      "BBSE3 · 5 · R$ 179,40 · -1,2% hoje · 📉 com margem",
      "ITSA4 · 11 · R$ 139,48 · +0,1% hoje · 📉 com margem",
      "BTC · 0,001 · cripto: ver no Nubank",
      "",
      "Total: R$ 318,88 (só renda variável) · preços de 18/12",
      "Margem não é ordem: compras só pelas /ordens.",
      seloEsperado,
    ].join("\n");
    assert.strictEqual(mCart, espCart);

    // 3d. /alertas (disparadas primeiro)
    const [mAlertas] = await enviarCmd("/alertas");
    const espAlertas = [
      "🟢 ITSA4 · R$ 12,68 (<= R$ 12,70) · ✅ no preço · reforço",
      "⚪ BBSE3 · R$ 35,85 (<= R$ 35,00) · esperar",
      seloEsperado,
    ].join("\n");
    assert.strictEqual(mAlertas, espAlertas);

    // 3e. /vigia (vazio, com itens e null)
    assert.strictEqual((await enviarCmd("/vigia"))[0], `✅ Vigia: tudo coerente\n${seloEsperado}`);
    botAtual.vigia = [{ cod: "V1", ticker: "SUZB3", texto: "V1 SUZB3 teto 41,60 → 89,46" }];
    assert.strictEqual((await enviarCmd("/vigia"))[0], `🔎 Vigia (1 ponto):\n• V1 SUZB3 teto 41,60 → 89,46\n${seloEsperado}`);
    botAtual.vigia = null;
    assert.strictEqual((await enviarCmd("/vigia"))[0], `Vigia ainda não instalado.\n${seloEsperado}`);

    // 3f. /ajuda e comando desconhecido
    const [mAjuda] = await enviarCmd("/ajuda");
    assert(mAjuda.includes("/ordens") && mAjuda.includes("/teto") && mAjuda.includes("/carteira"), mAjuda);
    assert.strictEqual((await enviarCmd("bom dia robo"))[0], mAjuda);

    // 6. Carteira com 60 ativos (linhas ~72 chars => > 4096 chars) divide em varias mensagens <= 4096 caracteres
    const cart60 = {};
    for (let i = 1; i <= 60; i++) {
      const tk = `ATIV${String(i).padStart(2, "0")}`;
      cart60[tk] = {
        quant: Number((i * 100 + 0.12345678).toFixed(8)),
        preco: 150.55,
        data: "2026-12-18",
        valor: Number(((i * 100 + 0.12345678) * 150.55).toFixed(2)),
        varDiaPct: 1.5,
        teto: 120.0,
        compra: 100.0,
      };
    }
    botAtual.carteira = { total: 2836500.0, dataPrecos: "2026-12-18", ativos: cart60 };
    const msgs60 = await enviarCmd("/carteira");
    assert(msgs60.length >= 2, `Esperava divisao em varias mensagens para 60 ativos, obteve ${msgs60.length}`);
    assert(msgs60.every(m => m.length <= 4096), "Alguma parte passou de 4096 caracteres");
    const junto60 = msgs60.join("\n");
    assert(junto60.includes("ATIV01") && junto60.includes("ATIV60"), "Faltou ativo na divisao");

    // 7. Dados de 5+ dias uteis atras mostram "⚠️ dados antigos"
    botAtual = makeBotFixture(new Date(Date.now() - 10 * 86400 * 1000).toISOString());
    const [mVelho] = await enviarCmd("/vigia");
    assert(mVelho.includes("⚠️ dados antigos"), `Esperava aviso de dados antigos: ${mVelho}`);

    console.log("[OK] bot_test.js: todas as 7 verificacoes do Worker passaram.");
  } finally {
    globalThis.fetch = origFetch;
  }
})().catch(err => {
  console.error(err);
  process.exit(1);
});
