// Fehmir · Bot do Telegram em Cloudflare Worker (Rodada 55)
// Sem dependencias, sem estado local e sem calculos: apenas le dados/bot.json e responde comandos.
// Segredos configurados no painel da Cloudflare: WEBHOOK_SECRET, TELEGRAM_CHAT_ID, TELEGRAM_BOT_TOKEN.

const BOT_JSON_URL = "https://raw.githubusercontent.com/felipecosta-silva/painel-barsi/main/dados/bot.json";
const MAX_MSG_TELEGRAM = 4096;

// Mesmos feriados fixos B3 usados em tools/alertas.py (MM-DD)
const FERIADOS_FIXOS_B3 = new Set([
  "01-01", "04-21", "05-01", "09-07", "10-12",
  "11-02", "11-15", "11-20", "12-24", "12-25", "12-31",
]);

function fmtBR(valor, casas = 2) {
  const n = Number(valor);
  if (!Number.isFinite(n)) return "—";
  const neg = n < 0;
  const absStr = Math.abs(n).toFixed(casas);
  const [intPart, decPart] = absStr.split(".");
  const intMilhar = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const corpo = casas > 0 ? `${intMilhar},${decPart}` : intMilhar;
  return neg && n.toFixed(casas) !== (0).toFixed(casas) ? `-${corpo}` : corpo;
}

function fmtQtd(q) {
  const n = Number(q);
  if (!Number.isFinite(n)) return "—";
  if (Number.isInteger(n)) return fmtBR(n, 0);
  // Cripto e ETFs internacionais tem ate 8 casas decimais
  const s = n.toFixed(8).replace(/0+$/, "").replace(/\.$/, "");
  const [i, d] = s.split(".");
  const iMil = i.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return d ? `${iMil},${d}` : iMil;
}

function fmtDDMM(iso) {
  if (!iso) return "";
  const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}/${m[2]}` : String(iso);
}

function infoDataBRT(isoStr) {
  if (!isoStr) return { isoData: null, ddmmHm: "sem data" };
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return { isoData: null, ddmmHm: String(isoStr) };
  // Converter para UTC-3 (Brasilia, sem horario de verao desde 2019)
  const brt = new Date(dt.getTime() - 3 * 3600 * 1000);
  const yyyy = brt.getUTCFullYear();
  const mm = String(brt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(brt.getUTCDate()).padStart(2, "0");
  const hh = String(brt.getUTCHours()).padStart(2, "0");
  const mi = String(brt.getUTCMinutes()).padStart(2, "0");
  return { isoData: `${yyyy}-${mm}-${dd}`, ddmmHm: `${dd}/${mm} ${hh}:${mi}` };
}

function diasUteisEntre(isoIni, isoFim) {
  if (!isoIni || !isoFim || isoFim <= isoIni) return 0;
  const ini = new Date(`${isoIni}T12:00:00Z`);
  const fim = new Date(`${isoFim}T12:00:00Z`);
  if (Number.isNaN(ini.getTime()) || Number.isNaN(fim.getTime())) return 0;
  let uteis = 0;
  const cur = new Date(ini.getTime() + 86400000);
  while (cur.getTime() <= fim.getTime()) {
    const wd = cur.getUTCDay();
    const mmdd = `${String(cur.getUTCMonth() + 1).padStart(2, "0")}-${String(cur.getUTCDate()).padStart(2, "0")}`;
    if (wd !== 0 && wd !== 6 && !FERIADOS_FIXOS_B3.has(mmdd)) {
      uteis++;
    }
    cur.setUTCDate(cur.getUTCDate() + 1);
  }
  return uteis;
}

function seloDeDados(bot, agoraMs) {
  const { isoData, ddmmHm } = infoDataBRT(bot && bot.gerado);
  const agoraBrt = infoDataBRT(new Date(agoraMs).toISOString()).isoData;
  const atrasado = isoData && agoraBrt ? diasUteisEntre(isoData, agoraBrt) > 2 : false;
  return `dados de ${ddmmHm}${atrasado ? " · ⚠️ dados antigos" : ""}`;
}

function compararSegredo(recebido, esperado) {
  if (!esperado || typeof recebido !== "string" || recebido.length !== esperado.length) return false;
  let diff = 0;
  for (let i = 0; i < esperado.length; i++) {
    diff |= recebido.charCodeAt(i) ^ esperado.charCodeAt(i);
  }
  return diff === 0;
}

function sugerirTickers(alvo, universo) {
  const t = String(alvo || "").toUpperCase();
  const keys = Object.keys(universo || {}).sort();
  for (const tam of [4, 3, 2]) {
    if (t.length < tam) continue;
    const pref = t.slice(0, tam);
    const achados = keys.filter(k => k.startsWith(pref)).slice(0, 3);
    if (achados.length) return achados;
  }
  return keys.filter(k => k.includes(t.slice(0, 2))).slice(0, 3);
}

function cmdOrdens(bot, selo) {
  if (bot && typeof bot.textoOrdens === "string" && bot.textoOrdens.trim()) {
    return `${bot.textoOrdens.trim()}\n${selo}`;
  }
  const lista = (bot && Array.isArray(bot.ordens)) ? bot.ordens : [];
  if (!lista.length) return `Nenhuma ordem para hoje.\n${selo}`;
  const linhas = lista.map(o => {
    const ult = o.ultimo != null ? `último R$ ${fmtBR(o.ultimo)}` : "último indisponível";
    return `• ${o.ticker} · ${fmtQtd(o.quant)} × R$ ${fmtBR(o.limite)} · ${ult}${o.noPreco ? " · ✅ já no preço" : ""}`;
  });
  return `${linhas.join("\n")}\n${selo}`;
}

function cmdTeto(bot, arg, selo) {
  const raw = String(arg || "").trim();
  if (!raw) return `Informe o ticker. Exemplo: /teto ITSA4\n${selo}`;
  const tk = raw.split(/\s+/)[0].toUpperCase();
  const tetos = (bot && bot.tetos) || {};
  const d = tetos[tk];
  if (!d) {
    const parecidos = sugerirTickers(tk, tetos);
    const sug = parecidos.length ? ` Parecidos: ${parecidos.join(", ")}.` : "";
    return `Não achei ${tk}.${sug}\n${selo}`;
  }
  if (d.teto == null) {
    return `${tk} · sem teto calculado${d.metodo ? ` · ${d.metodo}` : ""}\n${selo}`;
  }
  const partes = [tk, `teto R$ ${fmtBR(d.teto)}`];
  if (d.compra != null) partes.push(`compra até R$ ${fmtBR(d.compra)}`);
  if (d.preco != null) {
    const dtTxt = d.data ? ` (${fmtDDMM(d.data)})` : "";
    partes.push(`último R$ ${fmtBR(d.preco)}${dtTxt}`);
  }
  if (d.margemPct != null) partes.push(`margem ${fmtBR(d.margemPct, 1)}%`);
  if (d.metodo) partes.push(d.metodo);
  return `${partes.join(" · ")}\n${selo}`;
}

function cmdCarteira(bot, selo) {
  const cart = (bot && bot.carteira) || {};
  const ativos = cart.ativos || {};
  const entradas = Object.entries(ativos).sort((a, b) => {
    const va = a[1] && a[1].valor != null ? Number(a[1].valor) : -1;
    const vb = b[1] && b[1].valor != null ? Number(b[1].valor) : -1;
    if (vb !== va) return vb - va;
    return a[0].localeCompare(b[0]);
  });

  if (!entradas.length) return `Carteira vazia.\n${selo}`;

  const linhas = entradas.map(([tk, a]) => {
    if (a.preco == null) {
      if (/^(BTC|ETH|SOL)$/i.test(tk)) return `${tk} · ${fmtQtd(a.quant)} · cripto: ver no Nubank`;
      return `${tk} · ${fmtQtd(a.quant)} · sem cotação`;
    }
    const valTxt = a.valor != null ? `R$ ${fmtBR(a.valor)}` : `R$ ${fmtBR(a.preco * a.quant)}`;
    let varTxt = "sem var.";
    if (a.varDiaPct != null) {
      const sinal = Number(a.varDiaPct) > 0 ? "+" : "";
      varTxt = `${sinal}${fmtBR(a.varDiaPct, 1)}% hoje`;
    }
    let status = "—";
    if (a.selo && a.compra != null && Number(a.preco) <= Number(a.compra)) status = `🔎 ${a.selo}`; // Rodada 56 C.4
    else if (a.compra != null && Number(a.preco) <= Number(a.compra)) status = "📉 com margem";
    else if (a.teto != null && Number(a.preco) > Number(a.teto)) status = "⚠️ acima do teto";
    return `${tk} · ${fmtQtd(a.quant)} · ${valTxt} · ${varTxt} · ${status}`;
  });

  const dataPrecosTxt = cart.dataPrecos ? ` · preços de ${fmtDDMM(cart.dataPrecos)}` : "";
  // Revisao 21/12: margem nao e ordem (RECR11/GGRC11/TRXF11 tinham margem e decisao de nao comprar).
  const rodape = `Total: R$ ${fmtBR(cart.total || 0)} (só renda variável)${dataPrecosTxt}\nMargem não é ordem: compras só pelas /ordens.`;
  return `${linhas.join("\n")}\n\n${rodape}\n${selo}`;
}

function cmdAlertas(bot, selo) {
  const lista = (bot && Array.isArray(bot.alertas)) ? bot.alertas : [];
  if (!lista.length) return `Nenhuma regra de alerta cadastrada.\n${selo}`;
  const ordenados = [
    ...lista.filter(a => a && a.disparada),
    ...lista.filter(a => a && !a.disparada),
  ];
  const linhas = ordenados.map(a => {
    const ehTaxa = a.tipo === "taxa";
    const icon = a.disparada ? (ehTaxa ? "🏦" : "🟢") : "⚪";
    const atualTxt = a.ultimo != null
      ? (ehTaxa ? `${fmtBR(a.ultimo)}%` : `R$ ${fmtBR(a.ultimo)}`)
      : "sem cotação";
    const alvoTxt = a.valor != null
      ? (ehTaxa ? `${fmtBR(a.valor)}%` : `R$ ${fmtBR(a.valor)}`)
      : "—";
    const tag = a.disparada ? " · ✅ no preço" : "";
    const nota = a.texto ? ` · ${a.texto}` : "";
    return `${icon} ${a.ticker} · ${atualTxt} (${a.condicao || ""} ${alvoTxt})${tag}${nota}`;
  });
  return `${linhas.join("\n")}\n${selo}`;
}

function cmdVigia(bot, selo) {
  if (!bot || bot.vigia === null || bot.vigia === undefined) {
    return `Vigia ainda não instalado.\n${selo}`;
  }
  const itens = Array.isArray(bot.vigia)
    ? bot.vigia
    : (Array.isArray(bot.vigia.itens) ? bot.vigia.itens : []);
  if (!itens.length) {
    return `✅ Vigia: tudo coerente\n${selo}`;
  }
  const linhas = itens.map(it => `• ${it.texto || `${it.cod || ""} ${it.ticker || ""}`.trim()}`);
  return `🔎 Vigia (${itens.length} ${itens.length === 1 ? "ponto" : "pontos"}):\n${linhas.join("\n")}\n${selo}`;
}

function cmdAjuda(selo) {
  return [
    "🤖 Comandos do Painel Barsi:",
    "/ordens — ordens abertas do dia",
    "/teto TICKER — preço-teto, compra e margem do ativo",
    "/carteira — posições em renda variável e variação do dia",
    "/alertas — regras manuais e o que já está no preço",
    "/vigia — conferência diária de coerência dos robôs",
    "/ajuda — lista estes comandos",
    selo,
  ].join("\n");
}

function montarResposta(textoUsuario, bot, agoraMs = Date.now()) {
  const selo = seloDeDados(bot, agoraMs);
  const limpo = String(textoUsuario || "").trim();
  const m = limpo.match(/^\/?([a-záéíóúãõç]+)(?:@\S+)?(?:\s+([\s\S]*))?$/i);
  const cmd = m ? m[1].toLowerCase() : "";
  const arg = m && m[2] ? m[2].trim() : "";

  switch (cmd) {
    case "ordens":
      return cmdOrdens(bot, selo);
    case "teto":
      return cmdTeto(bot, arg, selo);
    case "carteira":
      return cmdCarteira(bot, selo);
    case "alertas":
      return cmdAlertas(bot, selo);
    case "vigia":
      return cmdVigia(bot, selo);
    case "ajuda":
    case "start":
    default:
      return cmdAjuda(selo);
  }
}

function dividirMensagem(texto, limite = MAX_MSG_TELEGRAM) {
  const s = String(texto || "");
  if (s.length <= limite) return [s];
  const partes = [];
  let atual = "";
  for (const linha of s.split("\n")) {
    const cand = atual ? `${atual}\n${linha}` : linha;
    if (cand.length <= limite) {
      atual = cand;
    } else {
      if (atual) {
        partes.push(atual);
        atual = "";
      }
      if (linha.length <= limite) {
        atual = linha;
      } else {
        for (let i = 0; i < linha.length; i += limite) {
          partes.push(linha.slice(i, i + limite));
        }
      }
    }
  }
  if (atual) partes.push(atual);
  return partes;
}

async function responderTelegram(env, chatId, texto) {
  const url = `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`;
  const partes = dividirMensagem(texto, MAX_MSG_TELEGRAM);
  for (const parte of partes) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chat_id: chatId,
        text: parte,
        disable_web_page_preview: true,
      }),
    });
    if (!resp.ok) {
      const corpo = await resp.text().catch(() => "");
      throw new Error(`Telegram sendMessage HTTP ${resp.status}: ${corpo.slice(0, 200)}`);
    }
  }
}

export {
  montarResposta,
  dividirMensagem,
  fmtBR,
  fmtQtd,
  diasUteisEntre,
  seloDeDados,
  BOT_JSON_URL,
};

export default {
  async fetch(request, env) {
    if (request.method !== "POST") {
      return new Response("Method Not Allowed", { status: 405 });
    }

    const secretHeader = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
    if (!compararSegredo(secretHeader, env && env.WEBHOOK_SECRET)) {
      return new Response("Unauthorized", { status: 401 });
    }

    let update;
    try {
      update = await request.json();
    } catch {
      return new Response("Bad Request", { status: 400 });
    }

    const msg = update && (update.message || update.edited_message);
    if (!msg || !msg.chat || msg.chat.id == null) {
      return new Response("OK", { status: 200 });
    }

    const chatPermitido = String((env && env.TELEGRAM_CHAT_ID) || "").trim();
    if (!chatPermitido || String(msg.chat.id) !== chatPermitido) {
      // Outro chat e ignorado em silencio
      return new Response("OK", { status: 200 });
    }

    let textoFinal;
    try {
      const respDados = await fetch(BOT_JSON_URL, {
        cf: { cacheTtl: 60, cacheEverything: true },
      });
      if (!respDados.ok) {
        throw new Error(`HTTP ${respDados.status}`);
      }
      const bot = await respDados.json();
      textoFinal = montarResposta(msg.text || "", bot, Date.now());
    } catch (err) {
      textoFinal = `Não consegui ler os dados do painel agora (${err && err.message ? err.message : "erro"}). Tente em 1 minuto.`;
    }

    try {
      await responderTelegram(env, msg.chat.id, textoFinal);
    } catch (err) {
      // Revisao 21/12: responder 200 mesmo assim; com 500 o Telegram repete o update por horas.
      console.log(`falha ao responder: ${err && err.message ? err.message : err}`);
    }
    return new Response("OK", { status: 200 });
  },
};
