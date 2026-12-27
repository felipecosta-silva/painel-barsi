// Driver Chrome CDP em Node puro (sem pacotes externos). Não lê storage nem sessões guardadas de navegador.
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const locais = require('./locais');

function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}

function aleatorioEntre(par) {
  if (!Array.isArray(par) || par.length < 2) return 1000;
  const min = Math.max(0, Number(par[0]) || 0);
  const max = Math.max(min, Number(par[1]) || min);
  return Math.floor(min + Math.random() * (max - min + 1));
}

function codigoErro(msg, codigo) {
  const err = new Error(msg);
  err.codigo = codigo;
  return err;
}

// Expressão executada no contexto da página para achar o primeiro elemento visível por CSS ou `texto:...`.
function fnResolverElemento() {
  return function resolver(sel) {
    if (!sel || typeof sel !== 'string') return null;
    const visivel = el => {
      if (!el) return false;
      const st = window.getComputedStyle(el);
      if (st && (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0)) return false;
      return !!(el.offsetParent !== null || el.getClientRects().length > 0);
    };
    if (sel.startsWith('texto:')) {
      const alvo = sel.slice(6).trim().toLowerCase();
      if (!alvo) return null;
      const todos = Array.from(document.querySelectorAll('a,button,label,span,div,li,td,th,p,h1,h2,h3,h4,[role="button"],[role="tab"],[role="option"]'));
      const exatos = [];
      const parciais = [];
      for (const el of todos) {
        if (!visivel(el)) continue;
        const txt = String(el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
        if (!txt) continue;
        if (txt === alvo) exatos.push(el);
        else if (txt.includes(alvo)) parciais.push(el);
      }
      const lista = exatos.length ? exatos : parciais;
      if (!lista.length) return null;
      // Prefere o elemento mais específico (menor área / mais profundo no DOM)
      lista.sort((a, b) => String(a.innerText || '').length - String(b.innerText || '').length);
      return lista[0];
    }
    // "nth:<n>:<css>" = o n-ésimo (1, 2, …) elemento VISÍVEL que casa com o CSS (campos sem id estável).
    const mNth = sel.match(/^nth:(\d+):([\s\S]+)$/);
    if (mNth) {
      const vis = Array.from(document.querySelectorAll(mNth[2])).filter(visivel);
      return vis[Number(mNth[1]) - 1] || null;
    }
    const achados = Array.from(document.querySelectorAll(sel));
    return achados.find(visivel) || achados[0] || null;
  };
}

async function esperarJson(porta, childExitedRef) {
  for (let i = 0; i < 40; i++) {
    if (childExitedRef.saiu) return null;
    // O Chrome visível às vezes escuta só em IPv6 ([::1]); o headless, em 127.0.0.1. Tentar os dois.
    for (const host of ['127.0.0.1', '[::1]']) {
      try {
        const r = await fetch(`http://${host}:${porta}/json`);
        if (r.ok) {
          const lista = await r.json();
          const pagina = (lista || []).find(t => t.type === 'page' && t.webSocketDebuggerUrl);
          if (pagina) return pagina;
        }
      } catch {
        // Chrome ainda inicializando (ou não escuta neste endereço)
      }
    }
    await sleep(400);
  }
  return null;
}

async function abrir(opts = {}) {
  const baseDir = opts.baseDir || locais.BASE;
  const p = locais.garantirPastas(baseDir);
  const chromeExe = opts.chrome || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
  if (!fs.existsSync(chromeExe)) {
    throw codigoErro(`Executável do Chrome não encontrado: ${chromeExe}`, 2);
  }

  const porta = 9800 + Math.floor(Math.random() * 150);
  const args = [
    `--user-data-dir=${p.chromePerfil}`,
    `--remote-debugging-port=${porta}`,
    '--no-first-run',
    '--no-default-browser-check',
    '--window-size=1366,900',
  ];
  const visivel = Boolean(opts.visivel);
  const minimizado = Boolean(opts.minimizado);
  if (!visivel && opts.headless) {
    args.push('--headless=new');
  } else if (!visivel && minimizado) {
    args.push('--start-minimized');
  }
  args.push('about:blank');

  const childExited = { saiu: false, codigo: null };
  const child = spawn(chromeExe, args, { stdio: 'ignore', detached: false });
  child.on('exit', code => {
    childExited.saiu = true;
    childExited.codigo = code;
  });

  const alvo = await esperarJson(porta, childExited);
  if (!alvo) {
    try { child.kill(); } catch {}
    throw codigoErro('Chrome não respondeu na porta CDP — perfil em uso por outra janela?', 2);
  }

  const ws = new WebSocket(alvo.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(codigoErro('Timeout abrindo WebSocket CDP', 2)), 10000);
    ws.addEventListener('open', () => { clearTimeout(t); resolve(); }, { once: true });
    ws.addEventListener('error', err => { clearTimeout(t); reject(codigoErro(`Falha WebSocket CDP: ${err.message || err}`, 2)); }, { once: true });
  });

  let seq = 0;
  const pendentesCb = new Map();
  let esperaLoad = [];
  let wsFechado = false;
  const listenersFechar = [];

  ws.addEventListener('message', ev => {
    let m;
    try { m = JSON.parse(typeof ev.data === 'string' ? ev.data : String(ev.data)); } catch { return; }
    if (m.id && pendentesCb.has(m.id)) {
      const { resolve, reject } = pendentesCb.get(m.id);
      pendentesCb.delete(m.id);
      if (m.error) reject(new Error(m.error.message || JSON.stringify(m.error)));
      else resolve(m.result);
    } else if (m.method === 'Page.loadEventFired') {
      const lista = esperaLoad.splice(0, esperaLoad.length);
      for (const fn of lista) fn();
    }
  });

  ws.addEventListener('close', () => {
    wsFechado = true;
    for (const { reject } of pendentesCb.values()) {
      reject(new Error('Conexão CDP fechada'));
    }
    pendentesCb.clear();
    for (const fn of listenersFechar.splice(0)) fn();
  });

  function send(method, params = {}) {
    if (wsFechado || ws.readyState !== WebSocket.OPEN) {
      return Promise.reject(new Error(`CDP fechado antes de ${method}`));
    }
    const id = ++seq;
    ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => pendentesCb.set(id, { resolve, reject }));
  }

  await send('Page.enable');
  await send('Runtime.enable');

  const esperaPaginaMs = Number(opts.esperaPaginaMs) || 30000;
  const esperaSeletorMs = Number(opts.esperaSeletorMs) || 12000;

  async function avaliar(expression) {
    const res = await send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res && res.exceptionDetails) {
      const desc = res.exceptionDetails.exception?.description || res.exceptionDetails.text || 'Erro JS na página';
      throw new Error(desc);
    }
    return res && res.result ? res.result.value : undefined;
  }

  async function ir(url, timeoutMs = esperaPaginaMs) {
    let resolvido = false;
    const promLoad = new Promise(resolve => {
      const done = () => {
        if (!resolvido) {
          resolvido = true;
          clearTimeout(timer);
          resolve(true);
        }
      };
      const timer = setTimeout(() => {
        const idx = esperaLoad.indexOf(done);
        if (idx >= 0) esperaLoad.splice(idx, 1);
        done();
      }, timeoutMs);
      esperaLoad.push(done);
    });
    const nav = await send('Page.navigate', { url });
    if (nav && nav.errorText) {
      throw new Error(`Falha ao navegar para ${url}: ${nav.errorText}`);
    }
    await promLoad;
    await sleep(400);
  }

  async function existeAgora(seletor) {
    const expr = `(() => {
      const resolver = ${fnResolverElemento.toString()}();
      const el = resolver(${JSON.stringify(seletor)});
      if (!el) return false;
      const st = window.getComputedStyle(el);
      if (st && (st.display === 'none' || st.visibility === 'hidden')) return false;
      return !!(el.offsetParent !== null || el.getClientRects().length > 0);
    })()`;
    return Boolean(await avaliar(expr));
  }

  async function esperar(seletor, timeoutMs = esperaSeletorMs) {
    const fim = Date.now() + timeoutMs;
    while (Date.now() <= fim) {
      try {
        if (await existeAgora(seletor)) return true;
      } catch {
        // Página pode estar recarregando
      }
      await sleep(250);
    }
    return false;
  }

  async function clicar(seletor, timeoutMs = esperaSeletorMs) {
    const achou = await esperar(seletor, timeoutMs);
    if (!achou) return false;
    const info = await avaliar(`(() => {
      const resolver = ${fnResolverElemento.toString()}();
      const el = resolver(${JSON.stringify(seletor)});
      if (!el) return null;
      el.scrollIntoView({ block: 'center', inline: 'center' });
      const r = el.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height };
    })()`);
    if (!info) return false;
    if (info.w > 0 && info.h > 0) {
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: info.x, y: info.y });
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: info.x, y: info.y, button: 'left', clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: info.x, y: info.y, button: 'left', clickCount: 1 });
    } else {
      await avaliar(`(() => {
        const resolver = ${fnResolverElemento.toString()}();
        const el = resolver(${JSON.stringify(seletor)});
        if (el) el.click();
      })()`);
    }
    return true;
  }

  async function digitar(seletor, valor, timeoutMs = esperaSeletorMs) {
    const achou = await esperar(seletor, timeoutMs);
    if (!achou) return false;
    const okFoco = await avaliar(`(() => {
      const resolver = ${fnResolverElemento.toString()}();
      const el = resolver(${JSON.stringify(seletor)});
      if (!el) return false;
      el.scrollIntoView({ block: 'center', inline: 'center' });
      el.focus();
      if ('value' in el) {
        const desc = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value');
        if (desc && desc.set) desc.set.call(el, '');
        else el.value = '';
        el.dispatchEvent(new Event('input', { bubbles: true }));
      }
      return true;
    })()`);
    if (!okFoco) return false;
    await sleep(60);
    await send('Input.insertText', { text: String(valor ?? '') });
    await avaliar(`(() => {
      const resolver = ${fnResolverElemento.toString()}();
      const el = resolver(${JSON.stringify(seletor)});
      if (!el) return;
      el.dispatchEvent(new Event('input', { bubbles: true }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
    })()`);
    return true;
  }

  // Teclas reais (campos de máscara/numéricos, ex. PrimeVue InputNumber, não aceitam valor colado pelo setter).
  async function tecla(key, code, vk, modifiers = 0, text) {
    const extra = text ? { text, unmodifiedText: text } : {};
    await send('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode: vk, modifiers, ...extra });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: vk, modifiers });
  }

  async function teclar(seletor, valor, timeoutMs = esperaSeletorMs) {
    if (!(await clicar(seletor, timeoutMs))) return false;
    await sleep(120);
    await tecla('a', 'KeyA', 65, 2); // Ctrl+A
    await tecla('Backspace', 'Backspace', 8);
    await sleep(80);
    for (const ch of String(valor ?? '')) {
      if (/\d/.test(ch)) await tecla(ch, 'Digit' + ch, 48 + Number(ch), 0, ch);
      else if (ch === ',') await tecla(',', 'Comma', 188, 0, ',');
      else if (ch === '.') await tecla('.', 'Period', 190, 0, '.');
      else if (ch === '/') await tecla('/', 'Slash', 191, 0, '/');
      else if (ch === '-') await tecla('-', 'Minus', 189, 0, '-');
      else await send('Input.insertText', { text: ch });
      await sleep(25);
    }
    await tecla('Tab', 'Tab', 9);
    await sleep(150);
    return true;
  }

  async function selecionar(seletor, valorOuTexto, timeoutMs = esperaSeletorMs) {
    const achou = await esperar(seletor, timeoutMs);
    if (!achou) return false;
    return Boolean(await avaliar(`(() => {
      const resolver = ${fnResolverElemento.toString()}();
      const el = resolver(${JSON.stringify(seletor)});
      if (!el) return false;
      if (el.tagName === 'SELECT') {
        const alvo = String(${JSON.stringify(valorOuTexto)} || '').trim().toLowerCase();
        const opts = Array.from(el.options || []);
        const match = opts.find(o => String(o.value).trim().toLowerCase() === alvo || String(o.text || '').trim().toLowerCase().includes(alvo));
        if (!match) return false;
        el.value = match.value;
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
      }
      el.click();
      return true;
    })()`));
  }

  async function valorDe(seletor) {
    return avaliar(`(() => {
      const resolver = ${fnResolverElemento.toString()}();
      const el = resolver(${JSON.stringify(seletor)});
      if (!el) return null;
      if ('value' in el && el.tagName !== 'BUTTON') {
        return String(el.value ?? '').trim();
      }
      return String(el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
    })()`);
  }

  async function captura(nome = 'tela') {
    const dt = new Date();
    const pad = n => String(n).padStart(2, '0');
    const prefixo = `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}_${pad(dt.getHours())}${pad(dt.getMinutes())}`;
    const limpo = String(nome || 'tela').replace(/[^a-zA-Z0-9_-]/g, '_').slice(0, 60);
    const destino = path.join(opts.pastaCapturas || p.capturas, `${prefixo}_${limpo}.png`);
    fs.mkdirSync(path.dirname(destino), { recursive: true });
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(destino, Buffer.from(shot.data, 'base64'));
    return destino;
  }

  async function pausa(par = [1000, 3000]) {
    await sleep(aleatorioEntre(par));
  }

  async function esperarFechar() {
    if (childExited.saiu) return;
    await new Promise(resolve => {
      const checar = setInterval(() => {
        if (childExited.saiu) {
          clearInterval(checar);
          resolve();
        }
      }, 300);
      child.once('exit', () => {
        clearInterval(checar);
        resolve();
      });
    });
  }

  async function fechar() {
    try {
      if (!wsFechado && ws.readyState === WebSocket.OPEN) {
        await send('Browser.close').catch(() => {});
      }
    } catch {}
    try { ws.close(); } catch {}
    await sleep(200);
    if (!childExited.saiu) {
      try { child.kill(); } catch {}
    }
  }

  return {
    send,
    avaliar,
    ir,
    esperar,
    clicar,
    digitar,
    teclar,
    tecla,
    selecionar,
    valorDe,
    captura,
    pausa,
    esperarFechar,
    fechar,
    fnResolverElemento: fnResolverElemento.toString(),
  };
}

module.exports = {
  abrir,
  sleep,
  aleatorioEntre,
};
