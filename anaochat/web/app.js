"use strict";
// anãochat — interface. Conversa com o servidor local em /api/*.

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sorteia = (a) => a[Math.floor(Math.random() * a.length)];
const corta = (s, n) => { s = String(s || "").replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n - 1) + "…" : s; };

// ------------------------------------------------------------ dados fixos
const TEMAS = [
  ["favela", "Favela (55chan)"], ["bunker", "Favela Bunker"], ["natalino", "Natalino"],
  ["yotsubab", "Yotsuba B"], ["futaba", "Futaba"], ["burichan", "Burichan"],
  ["jungle", "Jungle (1500chan)"], ["brchan", "Brchan"], ["cannabica", "Cannabica"],
  ["cafe", "Café"], ["guara", "Guará"], ["caralivro", "Caralivro"], ["orkut", "Orkut (brchan)"],
  ["27chan", "27chan"], ["magali", "Magalichan"], ["vhs", "VHS"], ["tomorrow", "Tomorrow (escuro)"],
  ["photon", "Photon"],
];
const TEMA_DO_SITE = { "55chan": "favela", "1500chan": "jungle", brchan: "brchan", "27chan": "27chan", magalichan: "magali", vhschan: "vhs", "8kun": "yotsubab", endchan: "tomorrow" };
const SITES = {
  "55chan": ["b", "pol", "mu", "tv", "an", "esp", "lit", "$", "arquivo", "abyss"],
  "1500chan": ["b", "pol", "mu", "lit", "sci", "fit", "med", "psico", "tr", "lang", "UFC", "clô", "muié", "arquivo"],
  brchan: ["b", "pol", "mu", "tv", "a", "v", "esp", "lit"],
  "27chan": ["b", "pol", "mu", "a", "v"],
  magalichan: ["b", "mu", "a"],
  vhschan: ["b", "vhs"],
  "8kun": ["55chan", "magali", "fio", "55sync"],
  endchan: ["55chan", "vhs", "brasil", "pt", "terrachan", "27ch"],
};
const TITULOS = {
  b: "Aleatório", pol: "Política", mu: "Música", tv: "TV e Cinema", an: "Animes", a: "Animes", v: "Videogames",
  esp: "Esportes", lit: "Literatura", sci: "Ciência", fit: "Fitness", med: "Medicina", psico: "Psicologia",
  tr: "Trabalho", lang: "Línguas", UFC: "Lutas", "clô": "Roupas", "muié": "Mulheres", arquivo: "Arquivo",
  abyss: "Abismo", $: "Dinheiro", "55chan": "55chan no exílio", magali: "Magalichan", fio: "Fio", "55sync": "55sync",
  brasil: "Brasil", pt: "Português", terrachan: "Terrachan", "27ch": "27chan no exílio", vhs: "VHS",
};
const SUBTITULOS = [
  "o chat onde todo mundo é anão", "100% local, 0% juízo", "seu PC agora tem um anon morando dentro",
  "nenhum anão foi ferido na produção deste chat", "inteligência artificial, burrice natural",
  "patrocinado por ninguém", "agora com 30% menos moderação (era 0%)", "os anons lembram de tudo, menos de pagar o boleto",
  "treinado em anos de chorume nacional", "sem login, sem nuvem, sem vergonha",
];
const QUIPS_CARREGANDO = [
  "acordando o anão", "passando café pro anão", "procurando o anão debaixo da cama", "carregando bilhões de parâmetros de chorume",
  "ensinando o anão a digitar", "o anão está colocando a meia", "convencendo o anão a sair do quarto",
];
const QUIPS_MASCOTE = [
  "para de clicar em mim, anon", "eu sou o anão. e você também.", "kek", "vai postar ou vai ficar me cutucando?",
  "não sou mascote, sou estagiário", "sabia que esse chat roda todinho no seu PC? nem eu sabia", ">clica no anão\n>nada acontece\n>feijoada",
  "se o anão falar besteira a culpa é da internet", "já bebeu água hoje, anon?",
];
const VAZIOS = [
  ["Nenhum fio aberto.", "Escreva alguma coisa ali em cima, ou clique em [o anão abre um fio] e deixe ele começar."],
  ["Board vazia.", "Tão vazia quanto sua caixa de mensagens. Posta algo."],
  ["Silêncio total.", "Os anons estão esperando você falar primeiro. Covardes."],
];
const OCUPADO = ["iniciando", "baixando", "conferindo", "tentando de novo"];

// ------------------------------------------------------------ estado
let S = null;            // estado do servidor
let cfg = {};            // config salva
let fio = null;          // fio atual
let fios = [];           // fios anteriores (salvos na pasta de dados)
let chat = null;         // conversa atual do modo chat
let chats = [];
let comu = { anons: [] };  // a comunidade de anons
let fila = [];           // posts esperando para serem gerados
let gerando = false;
let parado = false;
let abortar = null;
let chan = { fios: [], usadas: [], feitos: 0 };  // modo chan: a board que anda sozinha
let chanLigado = false;

// ------------------------------------------------------------ utilidades
async function api(path, body) {
  const r = await fetch("/api/" + path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  return r.json();
}
const dados = {
  async get(k, padrao) { try { const v = (await api("dados/" + k)).valor; return v ?? padrao; } catch { return padrao; } },
  _t: {},
  _v: {},
  set(k, v) { this._v[k] = v; clearTimeout(this._t[k]); this._t[k] = setTimeout(() => this.ja(k), 400); },
  // grava agora o que estiver pendente. fechando = a janela está fechando: aí o pedido vai com keepalive, que
  // sobrevive ao fechamento mas só aceita corpo pequeno (64 KB); por isso o app também grava a cada post.
  ja(k, fechando = false) {
    if (!(k in this._v)) return;
    const v = this._v[k]; delete this._v[k]; clearTimeout(this._t[k]);
    const corpo = JSON.stringify({ valor: v });
    const pequeno = fechando && new Blob([corpo]).size < 60000;
    return fetch("/api/dados/" + k, { method: "POST", headers: { "Content-Type": "application/json" }, body: corpo, keepalive: pequeno })
      .then((r) => { if (!r.ok) throw new Error(r.status); return r; })
      .catch(() => { if (!fechando && !(k in this._v)) this.set(k, v); });  // falhou: tenta de novo daqui a pouco
  },
  tudoJa(fechando = false) { return Promise.all(Object.keys(this._v).map((k) => this.ja(k, fechando))); },
};
function toast(msg, ms = 3200) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("mostra");
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.remove("mostra"), ms);
}
function abre(id) { $(id).classList.add("aberto"); }
function fecha(id) { $(id).classList.remove("aberto"); }
function gb(b) { return (b / 2 ** 30).toFixed(b > 10 * 2 ** 30 ? 0 : 1) + " GB"; }
function dataChan(d = new Date()) {
  const dias = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
  const p = (n) => String(n).padStart(2, "0");
  return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${String(d.getFullYear()).slice(2)}(${dias[d.getDay()]})${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}
function salvaCfg(upd) { Object.assign(cfg, upd); api("config", upd); }
function hash(s) { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return Math.abs(h); }
function novoId() { const c = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"; return Array.from({ length: 6 }, () => sorteia(c)).join(""); }

// ------------------------------------------------------------ texto: greentext e markdown
function formata(texto) {
  return String(texto).split("\n").map((linha) => {
    const e = esc(linha);
    let h = e.replace(/&gt;&gt;(\d+)/g, (m, n) => `<span class="postlink" data-ref="${n}">&gt;&gt;${n}</span>`);
    h = h.replace(/https?:\/\/[^\s<]+[^\s<.,;:!?)\]"']/g, (u) => `<a class="ext" data-ext="${u}" title="abrir no navegador">${u.length > 70 ? u.slice(0, 67) + "..." : u}</a>`);
    h = marcacao(h);
    if (/^&gt;(?!&gt;\d)/.test(e)) h = `<span class="quote">${h}</span>`;
    else if (/^&lt;(?!&lt;)\S/.test(e)) h = `<span class="rosa">${h}</span>`;
    return h;
  }).join("\n");
}
function md(texto) {
  const blocos = String(texto).split(/```/);
  return blocos.map((b, i) => {
    if (i % 2) return `<pre><code>${esc(b.replace(/^[^\n]*\n/, ""))}</code></pre>`;
    const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<i>$2</i>");
    let html = "", lista = null;
    const fechaLista = () => { if (lista) { html += `</${lista}>`; lista = null; } };
    for (const l of b.split("\n")) {
      let m;
      if ((m = l.match(/^\s*#{1,3}\s+(.*)/))) { fechaLista(); html += `<h3>${inline(m[1])}</h3>`; }
      else if ((m = l.match(/^\s*[-*•]\s+(.*)/))) { if (lista !== "ul") { fechaLista(); html += "<ul>"; lista = "ul"; } html += `<li>${inline(m[1])}</li>`; }
      else if ((m = l.match(/^\s*\d+[.)]\s+(.*)/))) { if (lista !== "ol") { fechaLista(); html += "<ol>"; lista = "ol"; } html += `<li>${inline(m[1])}</li>`; }
      else if (l.trim()) { fechaLista(); html += `<p>${inline(l)}</p>`; }
      else fechaLista();
    }
    fechaLista();
    return html;
  }).join("");
}
function limpaSaida(t) {
  return t.replace(/<think>[\s\S]*?(<\/think>|$)/g, "").replace(/^\s*(>>\d+\s*)+/, "").replace(/^\s+/, "").replace(/\n{3,}/g, "\n\n");
}

// ------------------------------------------------------------ geração em streaming (compartilhada)
async function gera(corpo, aoPedaco) {
  abortar = new AbortController();
  let bruto = "";
  const r = await fetch("/api/postar", {
    method: "POST", headers: { "Content-Type": "application/json" }, signal: abortar.signal, body: JSON.stringify(corpo),
  });
  if (!r.ok || !r.body) throw new Error((await r.json().catch(() => ({}))).erro || "o anão travou");
  const leitor = r.body.getReader();
  const dec = new TextDecoder();
  let resto = "", ultimo = 0;
  for (;;) {
    const { value, done } = await leitor.read();
    if (done) break;
    resto += dec.decode(value, { stream: true });
    const linhas = resto.split("\n");
    resto = linhas.pop();
    for (const l of linhas) {
      if (!l.startsWith("data:")) continue;
      const d = l.slice(5).trim();
      if (d === "[DONE]") continue;
      try { bruto += JSON.parse(d).choices?.[0]?.delta?.content || ""; } catch {}
    }
    if (Date.now() - ultimo > 60) { aoPedaco(limpaSaida(bruto)); ultimo = Date.now(); }
  }
  return limpaSaida(bruto);
}

// ------------------------------------------------------------ mídia (imagem, vídeo, áudio)
const MAX_AUDIO_S = 45;
function carregaImg(url) { return new Promise((ok, erro) => { const i = new Image(); i.onload = () => ok(i); i.onerror = erro; i.src = url; }); }
function paraJpeg(fonte, lado, q = 0.85) {
  const w = fonte.videoWidth || fonte.naturalWidth || fonte.width, h = fonte.videoHeight || fonte.naturalHeight || fonte.height;
  const k = Math.min(1, lado / Math.max(w, h));
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
  c.getContext("2d").drawImage(fonte, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", q);
}
async function quadrosDoVideo(url, n = 5) {
  const v = document.createElement("video");
  v.muted = true; v.preload = "auto"; v.src = url;
  await new Promise((ok, erro) => { v.onloadeddata = ok; v.onerror = () => erro(new Error("vídeo que o navegador não abre")); });
  if (!isFinite(v.duration)) {  // webm gravado no navegador não diz a duração: força o cálculo
    v.currentTime = 1e101;
    await new Promise((ok) => { v.ondurationchange = () => isFinite(v.duration) && ok(); setTimeout(ok, 3000); });
  }
  const dur = isFinite(v.duration) && v.duration > 0 ? v.duration : 1;
  const quadros = [];
  for (let i = 0; i < n; i++) {
    v.currentTime = Math.min(dur - 0.05, (dur * (i + 0.5)) / n);
    await new Promise((ok) => { v.onseeked = ok; setTimeout(ok, 1500); });
    quadros.push(paraJpeg(v, 512, 0.8));
  }
  return quadros;
}
function wav16(amostras, taxa) {
  const buf = new ArrayBuffer(44 + amostras.length * 2), d = new DataView(buf);
  const txt = (o, t) => [...t].forEach((c, i) => d.setUint8(o + i, c.charCodeAt(0)));
  txt(0, "RIFF"); d.setUint32(4, 36 + amostras.length * 2, true); txt(8, "WAVE"); txt(12, "fmt ");
  d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true); d.setUint32(24, taxa, true);
  d.setUint32(28, taxa * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); txt(36, "data"); d.setUint32(40, amostras.length * 2, true);
  for (let i = 0; i < amostras.length; i++) d.setInt16(44 + i * 2, Math.max(-1, Math.min(1, amostras[i])) * 0x7fff, true);
  let bin = ""; const b = new Uint8Array(buf);
  for (let i = 0; i < b.length; i += 0x8000) bin += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
  return btoa(bin);
}
async function audioParaWav(arquivo) {
  // qualquer formato que o navegador toque -> WAV 16 kHz mono (o que o motor entende)
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const dec = await ctx.decodeAudioData(await arquivo.arrayBuffer());
  ctx.close();
  const dur = Math.min(dec.duration, MAX_AUDIO_S);
  const off = new OfflineAudioContext(1, Math.ceil(dur * 16000), 16000);
  const src = off.createBufferSource(); src.buffer = dec; src.connect(off.destination); src.start(0, 0, dur);
  const r = await off.startRendering();
  return { b64: wav16(r.getChannelData(0), 16000), cortado: dec.duration > MAX_AUDIO_S, dur };
}
async function processaArquivo(arq) {
  const url = URL.createObjectURL(arq);
  const kb = Math.round(arq.size / 1024);
  const base = { nome: arq.name.slice(0, 80), tamanho: kb > 1024 ? (kb / 1024).toFixed(1) + " MB" : kb + " KB", url };
  if (arq.type.startsWith("image/")) {
    const img = await carregaImg(url);
    return { ...base, tipo: "imagem", imagens: [paraJpeg(img, 1024)], thumb: paraJpeg(img, 250, 0.7) };
  }
  if (arq.type.startsWith("video/")) {
    const q = await quadrosDoVideo(url);
    const th = await carregaImg(q[0]);
    return { ...base, tipo: "video", imagens: q, thumb: paraJpeg(th, 250, 0.7) };
  }
  if (arq.type.startsWith("audio/")) {
    const a = await audioParaWav(arq);
    if (a.cortado) toast(`Áudio grande: o anão só vai ouvir os primeiros ${MAX_AUDIO_S} segundos.`);
    return { ...base, tipo: "audio", audio: a.b64, duracao: Math.round(a.dur) };
  }
  throw new Error("esse tipo de arquivo o anão não entende");
}
function semPeso(m) { if (!m) return m; const { imagens, audio, ...resto } = m; return { ...resto, url: undefined }; }  // para salvar no histórico
function podeVer(tipo) { const c = S?.motor?.midia || []; return tipo === "audio" ? c.includes("audio") : c.includes(tipo === "video" ? "video" : "imagem"); }
function avisoMidia(m) {
  if (!m || podeVer(m.tipo)) return;
  const o = { imagem: "enxergar imagens", video: "ver vídeos", audio: "ouvir áudio" }[m.tipo];
  toast(`O cérebro atual não consegue ${o}. Os anons vão reagir sem ver.${m.tipo === "audio" ? " Para áudio use o Rádio de Pilha ou o Orelhão." : " Ligue os olhos do anão em [cérebro]."}`, 5200);
}
function htmlMidia(m) {
  if (!m) return "";
  const info = `<div class="arquivo-info">Arquivo: <a ${m.url ? `href="${m.url}" target="_blank"` : ""}>${esc(m.nome)}</a> (${esc(m.tamanho || "")}${m.tipo === "audio" && m.duracao ? `, ${m.duracao}s` : ""}${m.tipo === "video" ? ", vídeo" : ""})</div>`;
  if (m.tipo === "audio") return info + (m.url ? `<audio controls src="${m.url}"></audio>` : `<div class="arquivo-info">🔊 (áudio não guardado no histórico)</div>`);
  const img = `<img class="thumb" src="${m.thumb}" alt="">`;
  return info + (m.tipo === "video" ? `<span class="tag-video">${img}</span>` : img);
}
function itemCadeia(p, comMidia) {
  // no treino o OP entra como "[assunto]\ntexto"
  const texto = (p.assunto ? `[${p.assunto}]\n` : "") + (p.texto || "");
  if (!p.midia || !comMidia || (!p.midia.imagens && !p.midia.audio)) return texto;
  return { texto, imagens: p.midia.imagens, audio: p.midia.audio, nome: p.midia.nome, tipo: p.midia.tipo };
}
let anexoFio = null, anexoChat = null;
async function escolheArquivo(input, alvo, onde) {
  const arq = input.files[0];
  input.value = "";
  if (!arq) return null;
  $(onde).innerHTML = `<span class="digitando">processando ${esc(arq.name)}...</span>`;
  try {
    const m = await processaArquivo(arq);
    $(onde).innerHTML = (m.thumb ? `<img src="${m.thumb}" alt="">` : "🔊") + ` ${esc(m.nome)} <a class="link" data-tira="${alvo}">[x]</a>`;
    $(onde).querySelector("[data-tira]").onclick = () => { if (alvo === "fio") anexoFio = null; else anexoChat = null; $(onde).innerHTML = ""; };
    avisoMidia(m);
    return m;
  } catch (e) {
    $(onde).innerHTML = "";
    toast("Não deu pra abrir esse arquivo: " + e.message);
    return null;
  }
}

// ------------------------------------------------------------ comunidade de anons (personalidade + memória)
const MAX_COMUNIDADE = 500, MAX_POR_PERSONA = 60;
let _seqAnon = 0;
// cada anon: personalidade, memória, o quanto erra no português (erro 0 a 3) e o quanto posta (atv: poucos postam muito)
function novoAnon(persona) {
  return { k: "a" + Date.now().toString(36) + (_seqAnon++).toString(36) + Math.floor(Math.random() * 1296).toString(36), persona, memoria: [], posts: 0, erro: sorteiaErro(persona), atv: sorteiaAtividade() };
}
function ajustaComunidade(n) {  // muda o total: o app sorteia de que tipo são os que entram
  const chaves = Object.keys(S.personas);
  n = Math.max(2, Math.min(MAX_COMUNIDADE, n | 0));
  while (comu.anons.length > n) comu.anons.splice(Math.floor(Math.random() * comu.anons.length), 1);
  while (comu.anons.length < n) {
    const usadas = new Set(comu.anons.map((a) => a.persona));
    const livres = chaves.filter((k) => !usadas.has(k));
    // as personalidades em destaque (a direita do /pol/) entram com peso 4: são maioria, como nos chans de verdade
    const urna = (livres.length ? livres : chaves).flatMap((k) => ((S.personas_destaque || []).includes(k) ? [k, k, k, k] : [k]));
    comu.anons.push(novoAnon(sorteia(urna)));
  }
  dados.set("comunidade", comu);
}
function ajustaPersona(persona, n) {  // quantos anons existem desta personalidade
  n = Math.max(0, Math.min(MAX_POR_PERSONA, n | 0));
  let tem = comu.anons.filter((a) => a.persona === persona);
  while (tem.length > n && comu.anons.length > 2) {  // sai primeiro quem menos postou
    const sai = tem.reduce((x, y) => ((y.posts || 0) < (x.posts || 0) ? y : x));
    comu.anons = comu.anons.filter((a) => a !== sai); tem = tem.filter((a) => a !== sai);
  }
  while (tem.length < n && comu.anons.length < MAX_COMUNIDADE) { const a = novoAnon(persona); comu.anons.push(a); tem.push(a); }
  dados.set("comunidade", comu);
}
function banido(a) { return !!a && !!a.ban && (a.ban === -1 || a.ban > Date.now()); }
function anon(k) { return comu.anons.find((a) => a.k === k); }
function nomePersona(a) { return a ? S.personas[a.persona] || a.persona : ""; }
function memoriaDe(a, f = fio) {
  if (!cfg.memoria || !a) return [];
  return a.memoria.filter((m) => !f || m.fio !== f.id).slice(-3).map((m) => `no fio "${m.assunto}" você disse: "${m.disse}"`);
}
function lembrar(f = fio) {
  // grava, para cada anon que postou neste fio, o assunto e a última coisa que ele disse
  if (!f || !f.posts.length || !cfg.memoria) return;
  const assunto = corta(op(f).assunto || op(f).texto, 70);
  for (const a of comu.anons) {
    const meus = f.posts.filter((p) => p.autor === a.k && p.texto);
    if (!meus.length) continue;
    a.memoria = a.memoria.filter((m) => m.fio !== f.id);
    a.memoria.push({ fio: f.id, assunto, disse: corta(meus[meus.length - 1].texto, 140) });
    a.memoria = a.memoria.slice(-8);
  }
  dados.set("comunidade", comu);
}

// ------------------------------------------------------------ tema, site, board, modo
function aplicaTema(t) { document.documentElement.dataset.tema = t; $("#sel-tema").value = t; }
function montaSeletores() {
  $("#sel-tema").innerHTML = TEMAS.map(([v, n]) => `<option value="${v}">${n}</option>`).join("");
  $("#sel-site").innerHTML = Object.keys(SITES).map((s) => `<option>${s}</option>`).join("");
  $("#sel-tema").onchange = (e) => { aplicaTema(e.target.value); salvaCfg({ tema: e.target.value }); };
  $("#sel-site").onchange = (e) => {
    const site = e.target.value;
    const board = SITES[site].includes(cfg.board) ? cfg.board : SITES[site][0];
    salvaCfg({ site });
    if (TEMA_DO_SITE[site]) { aplicaTema(TEMA_DO_SITE[site]); salvaCfg({ tema: TEMA_DO_SITE[site] }); }
    trocaBoard(board);
  };
}
function montaBoardlist() {
  const boards = SITES[cfg.site] || SITES["55chan"];
  const links = boards.map((b) => `<a href="#" data-board="${esc(b)}" class="${b === cfg.board ? "atual" : ""}" title="${esc(TITULOS[b] || b)}">${esc(b)}</a>`).join(" / ");
  $("#boardlist").innerHTML =
    `<span class="grupo">[ ${links} ]</span>` +
    `<span class="grupo">[ <a href="#" id="board-outra" title="digitar uma board qualquer">outra...</a> ]</span>` +
    `<span class="grupo">[ <a href="#" id="bl-modelos">cérebro</a> / <a href="#" id="bl-config">config</a> ]</span>`;
  $("#boardlist").querySelectorAll("[data-board]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); trocaBoard(a.dataset.board); }));
  $("#board-outra").onclick = (e) => {
    e.preventDefault();
    const b = (prompt("Qual board, anon? (sem barras)", "") || "").replace(/\//g, "").trim();
    if (b) trocaBoard(b);
  };
  $("#bl-modelos").onclick = (e) => { e.preventDefault(); abreModelos(); };
  $("#bl-config").onclick = (e) => { e.preventDefault(); abreConfig(); };
}
function trocaBoard(b) {
  if (fio && fio.posts.length && (fio.board !== b || fio.site !== cfg.site)) novoFio(true);
  salvaCfg({ board: b });
  $("#titulo-board").textContent = `/${b}/ - ${TITULOS[b] || b}`;
  document.title = `/${b}/ - anãochat`;
  $("#sel-site").value = cfg.site;
  montaBoardlist();
  if (fio && !fio.posts.length) { fio.site = cfg.site; fio.board = b; }
  if (cfg.modo === "chan") renderChan();
}
function trocaModo(m) {
  salvaCfg({ modo: m });
  if (m !== "fio") $("#fio").innerHTML = "";
  if (m !== "chan") $("#chan-board").innerHTML = "";
  document.querySelectorAll(".aba").forEach((a) => a.classList.toggle("ativa", a.dataset.modo === m));
  $("#modo-fio").classList.toggle("escondido", m !== "fio");
  $("#modo-chat").classList.toggle("escondido", m !== "chat");
  $("#modo-chan").classList.toggle("escondido", m !== "chan");
  if (m === "chan") renderChan();
  if (m === "fio") render();
  if (m === "chat") { montaPersonasChat(); renderChat(); $("#chat-txt").focus(); }
  renderHistorico();
}

// ------------------------------------------------------------ fio
function fioNovo() {
  return { id: Date.now().toString(36), site: cfg.site, board: cfg.board, posts: [], ids: {}, prox: 1000000 + Math.floor(Math.random() * 8000000), criado: Date.now() };
}
// f = o fio em questão; por padrão o que está aberto na tela (no modo chan vários fios andam ao mesmo tempo)
function proxNo(f = fio) { f.prox += 1 + Math.floor(Math.random() * (Math.random() < 0.15 ? 60 : 9)); return f.prox; }
function op(f = fio) { return f.posts[0]; }
function acha(no, f = fio) { return f.posts.find((p) => p.no === no); }
function idDe(autor, f = fio) { f.ids = f.ids || {}; return (f.ids[autor] = f.ids[autor] || novoId()); }

function cadeia(alvo, f = fio) {
  // segue as citações do post alvo até o OP (mesma lógica do dataset de treino)
  // sai sempre [OP, ...até 5 posts da cadeia, terminando no alvo]
  const seq = [];
  let p = alvo;
  const vistos = new Set();
  while (p && p !== op(f) && !vistos.has(p.no) && seq.length < 5) {
    vistos.add(p.no);
    seq.unshift(itemCadeia(p, p === alvo));
    p = acha(p.cita[0], f);
  }
  seq.unshift(itemCadeia(op(f), true));
  return seq;
}

// O modelo aprendeu a escrever "[link]" (os endereços do acervo foram trocados por essa marca). Na tela ela vira
// um endereço que funciona: a matéria, quando o fio é de notícia; senão uma busca pelo assunto do fio, ora no
// YouTube, ora na web, que é o que os anons mais linkavam. A fonte "(Jornal)" da manchete também vira link.
function linkDoFio(p, f) {
  const o = f.posts[0] || p;
  if (o.url) return o.url;
  const assunto = corta((o.assunto || (o.texto || "").split("\n").find((l) => l.trim() && !l.startsWith(">")) || "chan brasileiro").replace(/\[link\]|>>\d+|[\[\]<>"']/g, " ").trim(), 70).replace(/…$/, "");
  const q = encodeURIComponent(assunto).replace(/%20/g, "+");
  return hash(String(p.no)) % 2 ? `https://www.youtube.com/results?search_query=${q}` : `https://duckduckgo.com/?q=${q}`;
}
function linka(h, p, f) {
  if (!cfg.links_reais) return h;
  if (h.includes("[link]")) {
    const u = esc(linkDoFio(p, f));
    h = h.replace(/\[link\]/g, `<a class="ext" data-ext="${u}" title="abrir no navegador">${u.length > 70 ? u.slice(0, 67) + "..." : u}</a>`);
  }
  return h;
}
function fioDoPost(no) {  // em que fio está o post de número `no` (no modo chan, qualquer fio da board)
  no = +no;
  if (cfg.modo !== "chan" && fio && fio.posts.some((p) => p.no === no)) return fio;
  return chan.fios.find((x) => x.posts.some((p) => p.no === no)) || (fio && fio.posts.some((p) => p.no === no) ? fio : null);
}
function htmlPost(p, f = fio, previa = false) {
  const ehOp = f.posts[0] === p;
  if (!previa && !ehOp && (f.ocultos || []).includes(p.no))
    return `<div class="reply-wrap"><div class="post reply oculto" id="p${p.no}">Post No.${p.no} oculto. <a data-pm="mostrar" data-no="${p.no}">[mostrar]</a></div></div>`;
  const cita = p.cita.filter((n) => !ehOp && !(p.texto || "").includes(">>" + n)).map((n) => `>>${n}`).join(" ");
  const corpo = (cita ? cita + "\n" : "") + (p.texto || "");
  const pid = idDe(p.autor || "voce", f);
  const a = anon(p.autor);
  // quem respondeu este post: vai ao lado do número, e passar o mouse mostra a resposta
  const respostas = previa ? "" : f.posts.filter((q) => q !== p && q.texto !== null && (q.cita.includes(p.no) || (q.texto || "").includes(">>" + p.no)))
    .map((q) => `<span class="postlink" data-ref="${q.no}">&gt;&gt;${q.no}</span>`).join(" ");
  const intro =
    (p.assunto ? `<span class="assunto">${esc(p.assunto)}</span>` : "") +
    (p.noticia ? `<span class="tag-noticia" title="a manchete e a fonte são reais; o comentário do anão é inventado">manchete real, comentário inventado</span>` : "") +
    `<span class="nome">${esc(p.nome || "Anônimo")}</span>` + (p.trip ? `<span class="trip">${esc(p.trip)}</span>` : "") +
    (p.sage ? `<span class="sage" title="postou com sage: o fio não sobe">sage</span>` : "") +
    `<span>ID: <span class="posterid" style="background:hsl(${hash(pid) % 360} 55% 45%)" title="${a && !cfg.mostrar_persona ? esc(nomePersona(a)) : "ID deste anon neste fio"}">${pid}</span></span>` +
    (p.meu ? `<span class="voce">(Você)</span>` : "") +
    (a && cfg.mostrar_persona ? `<span class="persona-tag">(${esc(nomePersona(a))})</span>` : "") +
    `<span class="data">${p.data}</span>` +
    `<a class="no" data-no="${p.no}" title="responder este post">No.${p.no}</a>` +
    (respostas ? `<span class="backlinks">${respostas}</span>` : "") +
    (ehOp ? `<span class="acoes">[<a data-acao="responder" data-no="${p.no}">Responder</a>]</span>` : "") +
    (previa || p.texto === null ? "" : `<span class="pmenu">${ehOp ? "" : `[<a data-pm="ocultar" data-no="${p.no}" title="esconder este post">ocultar</a>] `}` +
      `[<a data-pm="denunciar" data-no="${p.no}" title="denunciar para a moderação: o anon pode ser banido">denunciar</a>] [<a data-pm="apagar" data-no="${p.no}" title="apagar este post">apagar</a>]</span>`);
  const classe = `post ${ehOp && !previa ? "op" : "reply"} ${p.meu ? "voce-post" : ""}`;
  // >>123 ganha (OP) e (Você), como nos chans
  const marca = (h) => h.replace(/(<span class="postlink" data-ref="(\d+)">&gt;&gt;\d+)(<\/span>)/g, (m, x, n, z) => {
    const alvo = acha(+n, f);
    return x + (alvo && alvo === f.posts[0] ? " (OP)" : "") + (alvo && alvo.meu ? " (Você)" : "") + z;
  });
  const corpoHtml = p.texto === null ? `<span class="digitando">anon está digitando...</span>` : linka(marca(formata(corpo)), p, f);
  const extra = p.dado ? `<div class="dado">${esc(p.dado)}</div>` : "";
  const pena = p.ban ? `<div class="ban-msg">(${esc(p.ban)})</div>` : p.denunciado ? `<div class="denunciado">denúncia enviada à moderação...</div>` : "";
  const inner = `<div class="${classe}"${previa ? "" : ` id="p${p.no}"`}><div class="intro">${intro}</div>${htmlMidia(p.midia)}${p.url && cfg.links_reais ? `<div class="arquivo-info">Link: <a class="ext" data-ext="${esc(p.url)}" title="abrir a matéria no navegador">${esc(p.url.length > 90 ? p.url.slice(0, 87) + "..." : p.url)}</a></div>` : ""}<div class="corpo${p.vivo ? " cursor" : ""}">${extra}${corpoHtml}${pena}</div></div>`;
  if (previa) return inner;
  return ehOp ? inner : `<div class="reply-wrap">${inner}</div>`;
}
function render() {
  const el = $("#fio");
  if (!fio || !fio.posts.length) {
    el.innerHTML = "";
    const [a, b] = sorteia(VAZIOS);
    $("#vazio").innerHTML = `<div class="grande">${a}</div><div>${b}</div>`;
    $("#vazio").classList.remove("escondido");
  } else {
    $("#vazio").classList.add("escondido");
    el.innerHTML = fio.posts.map((p) => htmlPost(p)).join("");  // sem a seta o map passa o índice no lugar do fio
  }
  const daBoard = fio && chan.fios.includes(fio);
  $("#fio-rodape").innerHTML = !fio || !fio.posts.length ? "" :
    (daBoard ? `[<a data-nav="voltar">Voltar</a>] [<a data-nav="catalogo">Catálogo</a>] ` : "") + `[<a data-nav="topo">Topo</a>] [<a data-nav="atualizar">Atualizar</a>]` +
    ` <span class="stats">${fio.posts.length - 1} respostas · ${new Set(fio.posts.map((p) => p.autor)).size} posters${(fio.ocultos || []).length ? ` · ${fio.ocultos.length} ocultos` : ""}${fio.posts.length >= CHAN_BUMP && daBoard ? " · limite de bumps atingido" : ""}</span>`;
  renderHistorico();
}
function pinta(f = fio) {  // redesenha a tela onde o fio f aparece
  if (cfg.modo === "chan") renderChan();
  else if (f === fio && cfg.modo === "fio") render();
}
function atualizaPost(p, f = fio) {
  const div = document.getElementById("p" + p.no);
  if (!div) return pinta(f);
  const tmp = document.createElement("div");
  tmp.innerHTML = htmlPost(p, f);
  div.replaceWith(tmp.querySelector(".post"));
}

// clique em No. = citar; passar o mouse em >>N = destacar
document.addEventListener("click", (e) => {
  const no = e.target.closest(".no, [data-acao=responder]");
  if (no) {
    e.preventDefault();
    if (cfg.modo === "chan") {  // na board do modo chan, clicar num post abre o fio dele para você responder
      const f = chan.fios.find((x) => x.posts.some((p) => String(p.no) === no.dataset.no));
      if (!f) return;
      abreFioChan(f);
    }
    const ta = $("#f-msg");
    ta.value += (ta.value && !ta.value.endsWith("\n") ? "\n" : "") + `>>${no.dataset.no}\n`;
    ta.focus();
    $("#postform").scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  const ref = e.target.closest(".postlink");
  if (ref) document.getElementById("p" + ref.dataset.ref)?.scrollIntoView({ behavior: "smooth", block: "center" });
});
document.addEventListener("mouseover", (e) => {
  const ref = e.target.closest(".postlink");
  if (ref && ref === previaDe) return;
  previaDe = ref;
  document.querySelectorAll(".destacado").forEach((d) => d.classList.remove("destacado"));
  document.getElementById("previa")?.remove();
  if (!ref) return;
  document.getElementById("p" + ref.dataset.ref)?.classList.add("destacado");
  const f = fioDoPost(ref.dataset.ref), p = f && acha(+ref.dataset.ref, f);
  if (!p) return;
  const d = document.createElement("div");  // prévia flutuante do post citado, como nos chans
  d.id = "previa"; d.className = "previa";
  d.innerHTML = htmlPost(p, f, true);
  document.body.appendChild(d);
  const r = ref.getBoundingClientRect();
  d.style.left = Math.max(4, Math.min(r.left + 24, innerWidth - d.offsetWidth - 12)) + "px";
  d.style.top = (r.bottom + d.offsetHeight + 8 > innerHeight ? Math.max(4, r.top - d.offsetHeight - 6) : r.bottom + 6) + "px";
});
let previaDe = null;
// menu de cada post (ocultar, denunciar, apagar) e a navegação do fio e da board
document.addEventListener("click", (e) => {
  const ext = e.target.closest("[data-ext]");
  if (ext) { e.preventDefault(); api("abrir", { url: ext.dataset.ext }).catch(() => toast("Não consegui abrir o link.")); return; }
  const pm = e.target.closest("[data-pm]");
  if (pm) { e.preventDefault(); return acaoPost(pm.dataset.pm, +pm.dataset.no); }
  const nav = e.target.closest("[data-nav]");
  if (!nav) return;
  e.preventDefault();
  const n = nav.dataset.nav;
  if (n === "topo") window.scrollTo({ top: 0, behavior: "smooth" });
  else if (n === "fundo") window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
  else if (n === "atualizar") { render(); toast(sorteia(["Atualizado. Nada mudou, como sempre.", "F5 mental aplicado.", "Fio atualizado."]), 1500); }
  else if (n === "voltar" || n === "indice" || n === "catalogo") { chanVista = n === "catalogo" ? "catalogo" : "indice"; if (cfg.modo !== "chan") trocaModo("chan"); else renderChan(); window.scrollTo({ top: 0 }); }
  else if (n === "ocultos") { chanMostraOcultos = !chanMostraOcultos; renderChan(); }
});
const PENAS = [["por 1 hora", 3600e3], ["por 1 dia", 864e5], ["por 3 dias", 3 * 864e5], ["por 1 semana", 7 * 864e5], ["permanentemente", -1]];
const MOTIVOS = ["ser newfag demais", "flood", "não lurkar o suficiente", "post de baixa qualidade", "isso aqui não é seu blog", "irritar a moderação", "samefag", "erro de português", "ter opinião"];
function acaoPost(acao, no) {
  const f = fioDoPost(no), p = f && acha(no, f);
  if (!p) return;
  const salva = () => { if (chan.fios.includes(f)) salvaChan(); if (f === fio) salvaFio(); if (cfg.modo === "chan") renderChan(); else if (f === fio) render(); };
  if (acao === "ocultar") { f.ocultos = [...(f.ocultos || []), no]; return salva(); }
  if (acao === "mostrar") { f.ocultos = (f.ocultos || []).filter((x) => x !== no); return salva(); }
  if (acao === "ocultar-fio") { f.oculto = true; return salva(); }
  if (acao === "mostrar-fio") { f.oculto = false; return salva(); }
  if (acao === "apagar") {
    if (p.vivo) return toast("Espera o anão terminar de digitar.");
    if (f.posts[0] === p) {  // apagar o OP apaga o fio
      if (!confirm("Apagar o fio inteiro?")) return;
      if (f === fio && gerando && !chanLigado) pararTudo();
      chan.fios = chan.fios.filter((x) => x !== f); fios = fios.filter((x) => x.id !== f.id); dados.set("fios", fios); salvaChan();
      if (f === fio) fio = fioNovo();
      toast("Fio apagado. A moderação agradece.");
      if (cfg.modo === "chan") renderChan(); else render();
      return;
    }
    f.posts = f.posts.filter((x) => x !== p);
    return salva();
  }
  if (acao === "denunciar") {
    if (p.meu) return toast(sorteia(["Se denunciando? A moderação admira a honestidade, mas não.", "Você não pode se banir. Quem dera."]));
    if (p.ban || p.denunciado) return toast("Esse post já foi denunciado.");
    const a = anon(p.autor);
    p.denunciado = true; salva();
    toast("Denúncia enviada. A moderação está analisando (ou dormindo)...", 2200);
    setTimeout(() => {
      p.denunciado = false;
      if (!a || Math.random() < 0.15) {  // de vez em quando a moderação ignora, como em todo chan
        toast(sorteia(["A moderação leu, riu e arquivou a denúncia.", "Denúncia ignorada: o mod é amigo dele.", "A moderação está AFK. Tenta de novo depois."]), 4200);
        return salva();
      }
      const [quanto, ms] = sorteia(PENAS);
      a.ban = ms === -1 ? -1 : Date.now() + ms;
      p.ban = `USUÁRIO FOI BANIDO ${quanto.toUpperCase()} POR ESTE POST. Motivo: ${sorteia(MOTIVOS)}`;
      dados.set("comunidade", comu);
      toast(`${nomePersona(a)} foi banido ${quanto}. Dá para anistiar nas configurações.`, 5000);
      salva();
    }, 1800 + Math.random() * 1500);
  }
}

// ------------------------------------------------------------ histórico (fios ou conversas)
function salvaFio() {
  if (!fio || !fio.posts.length) return;
  const prontos = fio.posts.filter((p) => p.texto !== null).map((p) => ({ ...p, vivo: false, midia: semPeso(p.midia) }));
  if (!prontos.length) return;  // fio só com post ainda sendo escrito: não vira entrada vazia no histórico
  fios = fios.filter((f) => f.id !== fio.id);
  fios.unshift({ ...fio, posts: prontos });
  fios = fios.slice(0, 40);
  dados.set("fios", fios);
}
function salvaChat() {
  if (!chat || !chat.msgs.length) return;
  chats = chats.filter((c) => c.id !== chat.id);
  chats.unshift({ ...chat, msgs: chat.msgs.filter((m) => m.content || m.midia).map((m) => ({ ...m, midia: semPeso(m.midia) })) });
  chats = chats.slice(0, 40);
  dados.set("chats", chats);
}
function renderHistorico() {
  if (cfg.modo === "chan") { $("#historico-box").classList.add("escondido"); return; }
  const modoChat = cfg.modo === "chat";
  const lista = modoChat ? chats.filter((c) => !chat || c.id !== chat.id) : fios.filter((f) => !fio || f.id !== fio.id);
  $("#historico-titulo").innerHTML = `${modoChat ? "Conversas anteriores" : "Fios anteriores"} <small>(salvos só neste PC)</small>`;
  $("#historico-box").classList.toggle("escondido", !lista.length);
  $("#historico").innerHTML = lista.map((f, i) => {
    let resumo;
    if (modoChat) resumo = `${esc(nomeChat(f.persona))} — ${esc(corta(f.msgs[0]?.content, 80))} <small>(${f.msgs.length} msgs)</small>`;
    else { const o = f.posts[0] || {}; resumo = `/${esc(f.board)}/ No.${o.no} — ${esc(corta(o.assunto || o.texto, 80))} <small>(${f.posts.length} posts)</small>`; }
    return `<li><a data-hist="${i}">${resumo}</a> <a class="apagar-fio" data-apaga="${i}" title="apagar">[x]</a></li>`;
  }).join("");
  $("#historico").querySelectorAll("[data-hist]").forEach((a) => (a.onclick = () => {
    const item = lista[+a.dataset.hist];
    if (modoChat) { pararTudo(); salvaChat(); chat = item; montaPersonasChat(); renderChat(); renderHistorico(); }
    else {
      pararTudo(); lembrar(); salvaFio();
      fio = item;
      salvaCfg({ site: fio.site });
      trocaBoard(fio.board);
      render();
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }));
  $("#historico").querySelectorAll("[data-apaga]").forEach((a) => (a.onclick = () => {
    const item = lista[+a.dataset.apaga];
    if (modoChat) { chats = chats.filter((c) => c.id !== item.id); dados.set("chats", chats); }
    else { fios = fios.filter((f) => f.id !== item.id); dados.set("fios", fios); }
    renderHistorico();
  }));
}

// ------------------------------------------------------------ fio: postar e gerar
function motorPronto() {
  if (S && S.motor.fase === "pronto") return true;
  if (S && S.motor.fase === "carregando") toast("Calma, o anão ainda está acordando...");
  else { toast("Primeiro escolha um cérebro pro anão."); abreModelos(); }
  return false;
}

function postaUsuario() {
  const texto = $("#f-msg").value.replace(/\s+$/, "");
  if (!texto.trim() && !anexoFio) { toast(sorteia(["Post vazio? Nem o anão faz isso.", "Escreve alguma coisa, anon.", "Post sem texto é coisa de normie."])); return; }
  if (!motorPronto()) return;
  if ($("#f-anexo .digitando")) return toast("Espera o arquivo terminar de processar.");
  const bruto = $("#f-nome").value.trim() || "Anônimo";
  if (bruto !== cfg.nome) salvaCfg({ nome: bruto });
  const { nome, trip } = tripcode(bruto);
  const email = $("#f-email").value.trim();
  if (!fio) fio = fioNovo();
  const citados = [...texto.matchAll(/>>(\d+)/g)].map((m) => +m[1]).filter((n) => acha(n));
  const p = { no: proxNo(), nome, assunto: $("#f-assunto").value.trim(), texto, data: dataChan(), meu: true, autor: "voce", cita: [], midia: anexoFio };
  if (trip) p.trip = trip;
  if (/\bsage\b/i.test(email)) p.sage = true;
  const dado = rolaDado(email); if (dado) p.dado = dado;
  anexoFio = null; $("#f-anexo").innerHTML = "";
  if (fio.posts.length) p.cita = citados.length ? citados : [op().no];
  fio.posts.push(p);
  if (chan.fios.includes(fio) && !p.sage) chan.fios = [fio, ...chan.fios.filter((x) => x !== fio)];  // seu post sobe o fio (sem sage)
  $("#f-msg").value = "";
  $("#f-assunto").value = "";
  if (dado) $("#f-email").value = email.replace(/dado\s*\d{0,2}d\d{1,4}/i, "").trim();
  render();
  document.getElementById("p" + p.no)?.scrollIntoView({ behavior: "smooth", block: "center" });
  parado = false;
  for (let i = 0; i < cfg.anons; i++) fila.push({ tipo: "resp", alvo: p.no, f: fio });
  for (let i = 0; i < Math.max(0, cfg.continuar); i++) fila.push({ tipo: "auto", f: fio });
  salvaFio();
  if (chan.fios.includes(fio)) salvaChan();
  processaFila();
}

function escolheAlvo(item, f = fio) {
  if (item.tipo === "resp") return acha(item.alvo, f);
  const posts = f.posts.filter((x) => x.texto);
  const r = Math.random();
  if (r < 0.45) return posts[posts.length - 1];
  if (r < 0.85) return sorteia(posts.slice(-5));
  return op(f);
}
function escolheAutor(alvo, f = fio, noticia = null) {
  const livres = comu.anons.filter((a) => !banido(a));
  const vivos = livres.length ? livres : comu.anons;  // todo mundo banido: a moderação faz vista grossa
  const cands = vivos.filter((a) => !alvo || a.k !== alvo.autor);
  const base = cands.length ? cands : vivos;
  if (noticia) {  // fio de notícia: abre quem mais tem a ver com a manchete (o ancap com imposto, o animefag com anime...)
    const pts = pontosNoticia(noticia);
    const melhor = Math.max(0, ...base.map((a) => pts[a.persona] || 0));
    if (melhor > 0) {
      const afins = base.filter((a) => (pts[a.persona] || 0) >= melhor * 0.75);
      return sorteiaPeso(afins, (a) => (pts[a.persona] || 0) * (a.atv || 1)).k;
    }
  }
  // quem foi respondido costuma voltar pra treta
  if (alvo) {
    const anterior = acha(alvo.cita[0], f), aa = anterior && anon(anterior.autor);
    if (aa && anterior.autor !== alvo.autor && !banido(aa) && Math.random() < 0.45) return anterior.autor;
  }
  // o resto é desigual de propósito: cada anon tem a sua atividade (poucos postam muito, a maioria quase
  // nunca) e quem já está no fio tem mais chance de voltar. Assim não aparece "um de cada" em todo fio.
  const noFio = {};
  for (const p of f.posts) noFio[p.autor] = (noFio[p.autor] || 0) + 1;
  return sorteiaPeso(base, (a) => (a.atv || 1) * (noFio[a.k] ? 1.5 + Math.min(3, noFio[a.k]) : 1)).k;
}

async function processaFila() {
  if (gerando) return;
  gerando = true;
  $("#b-parar").classList.remove("escondido");
  try {
    while (!parado) {
      if (!fila.length) {
        if (cfg.continuar === -1 && fio.posts.length) fila.push({ tipo: "auto", f: fio });  // modo "até eu mandar parar"
        else break;
      }
      const item = fila.shift();
      const f = item.f || fio;  // o fio em que o pedido nasceu, mesmo que você tenha aberto outro depois
      if (item.tipo === "fio") await geraPost(null, escolheAutor(null, f, item.noticia), f, item.noticia);
      else {
        const alvo = escolheAlvo(item, f);
        if (alvo) await geraPost(alvo, escolheAutor(alvo, f), f);
      }
      if (f === fio) salvaFio();
      if (chan.fios.includes(f)) salvaChan();
    }
  } finally {
    gerando = false;
    fila = [];
    $("#b-parar").classList.add("escondido");
    lembrar();
    salvaFio();
  }
}

// noticia = {titulo, resumo, fonte}: o fio abre com a manchete colada (como num chan de verdade) e o anão
// comenta embaixo. O comentário é gerado como resposta à manchete, que é o formato que o modelo conhece.
async function geraPost(alvo, autor, f = fio, noticia = null) {
  const a = anon(autor);
  const p = { no: proxNo(f), nome: "Anônimo", assunto: "", texto: null, data: dataChan(), meu: false, autor, cita: alvo ? [alvo.no] : [], vivo: true };
  const abreFio = !alvo;
  const nv = nivelErro(a, cfg.erros ?? 2), suja = (t) => (nv ? desleixa(t, nv, String(p.no)) : t);
  if (alvo && Math.random() < (a?.persona === "modfag" ? 0.35 : a?.persona === "lurker" ? 0.15 : 0.05)) p.sage = true;
  const manchete = abreFio && noticia ? `${noticia.titulo}${noticia.resumo ? "\n" + noticia.resumo : ""}\n(${noticia.fonte || "notícia"})` : "";
  let erro = false, dito = "";
  f.posts.push(p);
  pinta(f);
  if (cfg.rolar && cfg.modo === "fio" && f === fio) document.getElementById("p" + p.no)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  try {
    const fim = await gera({
      site: f.site, board: f.board, cadeia: manchete ? [manchete] : abreFio ? [] : cadeia(alvo, f), personalidade: a?.persona,
      memoria: memoriaDe(a, f), temperatura: cfg.temperatura, max_tokens: cfg.max_tokens,
    }, (t) => { dito = suja(t); p.texto = manchete ? manchete + "\n\n" + dito : dito; atualizaPost(p, f); });
    dito = suja(fim || "");
  } catch (e) {
    if (e.name !== "AbortError") { toast("Erro: " + e.message); parado = true; erro = true; }
  }
  p.vivo = false;
  p.texto = dito.trim();  // só o que o anão escreveu; a manchete entra abaixo, uma vez só
  if (manchete && p.texto) {
    p.texto = (manchete + "\n\n" + p.texto).trim();
    p.assunto = corta(noticia.titulo, 80); p.noticia = true;
    if (noticia.link) p.url = noticia.link;
  }
  if (erro || !p.texto.trim()) { f.posts = f.posts.filter((x) => x !== p); pinta(f); return erro ? "erro" : "vazio"; }
  if (a) a.posts = (a.posts || 0) + 1;
  if (abreFio && !manchete) {
    const [l1, ...resto] = p.texto.split("\n");
    const m = l1.match(/^\[(.{1,100})\]\s*$/);  // o modelo treinado abre o fio como "[assunto]\ntexto"
    if (m && resto.join("").trim()) { p.assunto = m[1].trim(); p.texto = resto.join("\n").trim(); }
    // sem treino: primeira linha curta vira assunto, de vez em quando
    else if (resto.length && l1.length < 60 && !l1.startsWith(">") && Math.random() < 0.5) { p.assunto = l1; p.texto = resto.join("\n").trim(); }
  }
  atualizaPost(p, f);
  return "ok";
}

// ------------------------------------------------------------ modo chan: a board anda sozinha
const CHAN_MAX_FIOS = 15;   // fios vivos por board; o mais parado cai da última página
const CHAN_BUMP = 60;       // depois disso o fio não recebe mais resposta automática
const dorme = (ms) => new Promise((ok) => setTimeout(ok, ms));
let chanNot = { board: null, quando: 0, itens: [] };
let chanRelogio = [];
let chanRodando = false;
let chanVista = "indice";         // indice | catalogo
let chanMostraOcultos = false;
function fiosDaBoard() { return chan.fios.filter((f) => f.site === cfg.site && f.board === cfg.board && f.posts.length); }
function salvaChan() {
  dados.set("chan", { ...chan, fios: chan.fios.filter((f) => f.posts.length).map((f) => ({ ...f, posts: f.posts.filter((p) => p.texto !== null).map((p) => ({ ...p, vivo: false, midia: semPeso(p.midia) })) })) });
}
// ---- não repetir notícia nem assunto
// Cada manchete vira um conjunto de palavras-chave (sem acento, sem palavra vazia, cortadas em 6 letras para
// "eleição"/"eleições" baterem). O histórico guarda as últimas 80 manchetes usadas, de todos os modos.
// Uma candidata é descartada se for a mesma história de uma já usada (metade das palavras em comum), e as
// outras pagam um custo por: parecer com algo recente, repetir palavras dos últimos 12 fios (o "tema": se
// acabou de sair fio de Lula e de Palmeiras, outra de Lula ou de Palmeiras fica para depois) e vir da mesma
// fonte dos últimos 3. Sorteia entre as 4 de menor custo, para não virar uma fila previsível.
const VAZIAS = new Set(("para com como mais sobre apos entre pela pelo pelos pelas esta este essa esse isso aquele ainda quando onde quem qual " +
  "quais sera seus suas dele dela dizem afirma veja saiba entenda novo nova novos novas anos pode podem deve devem contra desde tambem muito " +
  "depois antes foram fazer fica ficam hoje ontem video fotos brasil brasileiro brasileira after over says will with from that this what have " +
  "the and for los las del una por con que sur les des dans pour").split(" "));
function chavesDe(t) {
  const ps = String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().split(/[^a-z0-9]+/);
  return [...new Set(ps.filter((p) => (p.length >= 4 || /^\d{2,}$/.test(p)) && !VAZIAS.has(p)).map((p) => p.slice(0, 6)))];
}
function parecida(a, b) {  // 0 a 1: quanto do conjunto menor está no outro
  if (!a.length || !b.length) return 0;
  const sb = new Set(b);
  return a.filter((x) => sb.has(x)).length / Math.min(a.length, b.length);
}
function escolheNoticia(itens) {
  const hist = chan.vistas || [];
  const recentes = hist.slice(-12), freq = {};
  for (const h of recentes) for (const k of h.c) freq[k] = (freq[k] || 0) + 1;
  const fontes = hist.slice(-3).map((h) => h.f);
  const cand = [];
  for (const n of itens) {
    const c = chavesDe(n.titulo);
    if (!c.length || chan.usadas.includes(n.titulo)) continue;
    let sim = 0;
    hist.forEach((h, i) => { sim = Math.max(sim, parecida(c, h.c) * Math.pow(0.985, hist.length - 1 - i)); });
    const tema = c.reduce((s, k) => s + (freq[k] || 0), 0) / Math.sqrt(c.length);
    cand.push({ n, c, mesma: sim >= 0.5, custo: 3 * sim + 0.8 * tema + (fontes.includes(n.fonte) ? 1 : 0) });
  }
  let bons = cand.filter((x) => !x.mesma);
  if (!bons.length) bons = cand;  // acabou a novidade: vai a menos repetida
  if (!bons.length) return null;
  bons.sort((a, b) => a.custo - b.custo);
  const e = sorteia(bons.slice(0, 4));
  chan.usadas = [...chan.usadas, e.n.titulo].slice(-300);
  chan.vistas = [...hist, { c: e.c, f: e.n.fonte }].slice(-80);
  return e.n;
}
async function noticiasChan() {
  if (!cfg.internet || !cfg.chan_noticias) return [];
  if (chanNot.board !== cfg.board || Date.now() - chanNot.quando > 10 * 60e3) {
    let itens = [];
    try { itens = (await api("noticias/" + encodeURIComponent(cfg.board))).itens || []; } catch {}
    if (!itens.length) return [];  // falhou agora: tenta de novo no próximo fio, sem guardar o vazio
    chanNot = { board: cfg.board, quando: Date.now(), itens };
  }
  return chanNot.itens;
}
async function passoChan() {
  const abertos = fiosDaBoard().filter((f) => f.posts.length < CHAN_BUMP);
  let f, alvo = null, noticia = null;
  if (abertos.length < 3 || Math.random() < 0.14) {  // fio novo
    f = fioNovo();
    const ns = await noticiasChan();
    if (ns.length && Math.random() < 0.5) noticia = escolheNoticia(ns);
    chan.fios.unshift(f);
  } else {  // resposta: os fios do topo (bumpados há pouco) recebem mais, como num chan de verdade
    const pesos = abertos.map((_, i) => 1 / (i + 1.5));
    let r = Math.random() * pesos.reduce((x, y) => x + y, 0);
    f = abertos.find((_, i) => (r -= pesos[i]) <= 0) || abertos[0];
    alvo = escolheAlvo({ tipo: "auto" }, f);
  }
  const res = await geraPost(alvo, escolheAutor(alvo, f, noticia), f, noticia);
  chan.fios = chan.fios.filter((x) => x.posts.length || x === fio);
  if (res !== "ok") return res;
  if (!f.posts[f.posts.length - 1]?.sage) chan.fios = [f, ...chan.fios.filter((x) => x !== f)];  // bump (post com sage não sobe o fio)
  const daqui = fiosDaBoard();
  for (const velho of daqui.slice(CHAN_MAX_FIOS)) chan.fios = chan.fios.filter((x) => x !== velho || x === fio);
  chan.feitos = (chan.feitos || 0) + 1;
  chanRelogio = [...chanRelogio, Date.now()].filter((t) => Date.now() - t < 5 * 60e3);
  lembrar(f);
  return res;
}
async function rodaChan() {
  if (chanLigado || !motorPronto()) return;
  while (chanRodando) await dorme(100);  // o laço anterior ainda está saindo
  if (chanLigado) return;
  chanLigado = true; chanRodando = true;
  renderChan();
  let falhas = 0;
  try {
    while (chanLigado) {
      while (gerando && chanLigado) await dorme(250);  // você postou num fio: os anões de lá respondem primeiro
      if (!chanLigado) break;
      gerando = true;
      let res;
      try { res = await passoChan(); } finally { gerando = false; }
      if (res === "erro") { chanLigado = false; break; }
      falhas = res === "vazio" ? falhas + 1 : 0;
      if (falhas >= 5) { toast("O anão só devolve post vazio. Parei o chan."); break; }
      salvaChan();
      renderChan();
      if (fila.length) processaFila();
      const t0 = Date.now(), espera = Math.max(0, +cfg.chan_ritmo || 0) * 1000;
      while (chanLigado && Date.now() - t0 < espera) await dorme(200);
    }
  } finally {
    chanLigado = false; chanRodando = false;
    salvaChan();
    renderChan();
  }
}
function paraChan() {
  if (!chanLigado) return;
  chanLigado = false;
  if (abortar) abortar.abort();
}
function abreFioChan(f) {
  if (fio !== f) { lembrar(); salvaFio(); fio = f; }
  trocaModo("fio");
  window.scrollTo({ top: 0, behavior: "smooth" });
}
function renderChan() {
  const lista = fiosDaBoard();
  const ppm = chanRelogio.filter((t) => Date.now() - t < 60e3).length;
  $("#b-chan").textContent = chanLigado ? "Parar o chan" : "Ligar o chan";
  $("#b-chan").classList.toggle("ligado", chanLigado);
  $("#ch-ritmo").value = String(cfg.chan_ritmo ?? 20);
  $("#ch-noticias").checked = !!cfg.chan_noticias && !!cfg.internet;
  $("#ch-noticias").disabled = !cfg.internet;
  $("#chan-info").textContent = `${chanLigado ? "no ar" : "parado"} · ${lista.length} fios · ${chan.feitos || 0} posts feitos` + (chanLigado ? ` · ${ppm} no último minuto` : "");
  const ocultos = lista.filter((f) => f.oculto).length;
  const nav = `[<a data-nav="indice"${chanVista === "indice" ? ' class="aqui"' : ""}>Índice</a>] [<a data-nav="catalogo"${chanVista === "catalogo" ? ' class="aqui"' : ""}>Catálogo</a>] ` +
    `[<a data-nav="fundo">Fundo</a>] [<a data-nav="topo">Topo</a>]` + (ocultos ? ` [<a data-nav="ocultos">${chanMostraOcultos ? "esconder" : "mostrar"} ${ocultos} fio(s) oculto(s)</a>]` : "");
  $("#chan-nav").innerHTML = nav; $("#chan-nav2").innerHTML = lista.length > 2 ? nav : "";
  const visiveis = lista.filter((f) => !f.oculto || chanMostraOcultos);
  if (chanVista === "catalogo" && lista.length) {
    $("#chan-board").innerHTML = `<div class="catalogo">` + visiveis.map((f) => {
      const o = f.posts[0];
      return `<div class="cat-fio post reply${f.oculto ? " cat-oculto" : ""}" data-abre="${esc(f.id)}" title="abrir o fio">` +
        `<div class="cat-stats">R: <b>${f.posts.length - 1}</b> / P: <b>${new Set(f.posts.map((p) => p.autor)).size}</b>${o.noticia ? " / notícia" : ""}${f.posts.length >= CHAN_BUMP ? " / afundou" : ""}</div>` +
        (o.assunto ? `<div class="assunto">${esc(corta(o.assunto, 70))}</div>` : "") + `<div class="cat-texto">${formata(corta(o.texto || "", 230))}</div></div>`;
    }).join("") + `</div>`;
    $("#chan-board").querySelectorAll("[data-abre]").forEach((x) => (x.onclick = () => { const f = chan.fios.find((y) => y.id === x.dataset.abre); if (f) abreFioChan(f); }));
    return;
  }
  $("#chan-board").innerHTML = visiveis.map((f) => {
    if (f.oculto) return `<div class="chan-fio fio-oculto">[<a data-pm="mostrar-fio" data-no="${f.posts[0].no}">+</a>] Fio oculto: No.${f.posts[0].no} ${esc(corta(f.posts[0].assunto || f.posts[0].texto || "", 60))}</div><hr>`;
    const resto = f.posts.slice(1), ult = resto.slice(-3), omit = resto.length - ult.length;
    return `<div class="chan-fio"><span class="esconde-fio">[<a data-pm="ocultar-fio" data-no="${f.posts[0].no}" title="ocultar este fio">–</a>]</span>${htmlPost(f.posts[0], f)}` +
      `<div class="omitidos">${omit > 0 ? `${omit} ${omit === 1 ? "resposta omitida" : "respostas omitidas"}. ` : ""}<a data-abre="${esc(f.id)}">[abrir o fio]</a>${f.posts.length >= CHAN_BUMP ? " <small>(afundou: chegou no limite de posts)</small>" : ""}</div>` +
      ult.map((p) => htmlPost(p, f)).join("") + `</div><hr>`;
  }).join("") || `<div class="vazio"><div class="grande">/${esc(cfg.board)}/ está deserta.</div><div>Liga o chan aí em cima que os anões começam a abrir fio e a brigar sozinhos.</div></div>`;
  $("#chan-board").querySelectorAll("[data-abre]").forEach((x) => (x.onclick = () => { const f = chan.fios.find((y) => y.id === x.dataset.abre); if (f) abreFioChan(f); }));
}

function novoFio(silencioso) {
  pararTudo();
  lembrar();
  salvaFio();
  fio = fioNovo();
  render();
  if (!silencioso) toast(sorteia(["Fio novo, vida nova.", "Página em branco. Vai.", "O fio antigo foi pro histórico lá embaixo."]));
}
function pararTudo() {
  parado = true;
  fila = [];
  if (abortar) abortar.abort();
}

// ------------------------------------------------------------ modo chat
function nomeChat(persona) {
  if (persona === "normal") return "assistente normal";
  if (persona === "anao") return "anão genérico";
  const a = anon(persona);
  return a ? `anon ${nomePersona(a)}` : "anon que sumiu da comunidade";
}
function montaPersonasChat() {
  const sel = $("#c-persona");
  const opts = [["normal", "assistente normal (sem treino de chan)"], ["anao", "anão genérico do chan"],
    ...comu.anons.map((a, i, todos) => { const iguais = todos.filter((x) => x.persona === a.persona); return [a.k, `anon ${nomePersona(a)}${iguais.length > 1 ? " #" + (iguais.indexOf(a) + 1) : ""} (da comunidade)`]; })];
  sel.innerHTML = opts.map(([v, n]) => `<option value="${esc(v)}">${esc(n)}</option>`).join("");
  sel.value = chat?.persona || cfg.persona_chat || "normal";
  if (!sel.value) sel.value = "normal";
}
function chatNovo() { return { id: Date.now().toString(36), persona: $("#c-persona").value || cfg.persona_chat || "normal", msgs: [], criado: Date.now() }; }
function renderChat() {
  const el = $("#chat-msgs");
  if (!chat || !chat.msgs.length) {
    const p = chat?.persona || $("#c-persona").value;
    el.innerHTML = `<div class="chat-vazio">${p === "normal"
      ? "<b>Assistente normal.</b> Pergunta o que quiser: código, receita, dúvida, trabalho da escola. Sem sermão."
      : "<b>Papo 1 a 1 com um anon.</b> Ele fala como no chan. Não espere educação."}</div>`;
    return;
  }
  el.innerHTML = chat.msgs.map((m, i) => {
    const quem = m.role === "user" ? "Você" : nomeChat(chat.persona);
    const txt = (m.midia ? htmlMidia(m.midia) : "") + (m.role === "assistant" && chat.persona === "normal" ? `<div class="txt md">${md(m.content)}</div>` : `<div class="txt">${formata(m.content)}</div>`);
    return `<div class="msg ${m.role}${m.vivo ? " vivo" : ""}" id="m${i}"><div class="quem">${esc(quem)}</div>${m.content === "" && m.vivo ? '<div class="txt digitando">digitando...</div>' : txt}</div>`;
  }).join("");
}
async function enviaChat() {
  const t = $("#chat-txt").value.trim();
  if (!t && !anexoChat) return;
  if (gerando) return toast(chanLigado ? "O chan está no ar e o anão só digita um post por vez. Pare o chan para conversar." : "Espera o anão terminar o que está escrevendo.");
  if (!motorPronto()) return;
  if (!chat) chat = chatNovo();
  const conversa = chat;  // o usuário pode trocar de conversa enquanto a resposta chega
  chat.msgs.push({ role: "user", content: t, midia: anexoChat });
  anexoChat = null; $("#chat-anexo").innerHTML = "";
  $("#chat-txt").value = "";
  const m = { role: "assistant", content: "", vivo: true };
  chat.msgs.push(m);
  renderChat();
  $("#chat-msgs").lastElementChild?.scrollIntoView({ behavior: "smooth", block: "end" });
  gerando = true;
  $("#b-chat-parar").classList.remove("escondido");
  const persona = chat.persona;
  const a = anon(persona);
  try {
    m.content = await gera({
      modo: "chat", persona: a ? a.persona : persona, memoria: a ? memoriaDe(a) : [], site: cfg.site, board: cfg.board,
      historico: chat.msgs.slice(0, -1).map(({ role, content, midia }) => ({
        role, content, midia: midia && (midia.imagens || midia.audio) ? { imagens: midia.imagens, audio: midia.audio, nome: midia.nome, tipo: midia.tipo } : undefined,
      })),
      temperatura: cfg.temperatura, max_tokens: cfg.max_tokens,
    }, (txt) => { m.content = txt; if (chat === conversa) { renderChat(); $("#chat-msgs").lastElementChild?.scrollIntoView({ block: "end" }); } });
  } catch (e) {
    if (e.name !== "AbortError") toast("Erro: " + e.message);
  }
  m.vivo = false;
  if (!m.content.trim()) conversa.msgs = conversa.msgs.filter((x) => x !== m);
  gerando = false;
  $("#b-chat-parar").classList.add("escondido");
  renderChat();
  if (chat === conversa) salvaChat();
  else if (conversa.msgs.length) {  // a conversa antiga já foi pro histórico: atualiza a cópia de lá
    chats = [{ ...conversa, msgs: conversa.msgs.map((x) => ({ ...x, vivo: false, midia: semPeso(x.midia) })) }, ...chats.filter((c) => c.id !== conversa.id)].slice(0, 40);
    dados.set("chats", chats); renderHistorico();
  }
  if (fila.length && !parado) processaFila();  // você postou num fio enquanto o chat respondia
}

// ------------------------------------------------------------ modelos
function abreModelos() { renderModelos(); abre("#m-modelos"); }
function renderModelos() {
  if (!S) return;
  const hw = S.hardware;
  const gpus = hw.gpus.length ? hw.gpus.map((g) => `${esc(g.nome)} (${g.total_gb.toFixed(1)} GB${g.integrada ? ", integrada" : ""})`).join(", ") : "nenhuma que preste";
  $("#hw").innerHTML = `<b>Seu PC:</b> ${esc(hw.cpu)} · ${hw.ram_gb} GB de RAM · GPU: ${gpus} · ${S.espaco_livre_gb} GB livres no disco` +
    `<div class="veredito">${esc(hw.veredito || "")}</div>`;
  $("#pasta").textContent = S.pasta_dados;
  $("#midia-setup").innerHTML = cfg.midia === null || cfg.midia === undefined
    ? `<div class="pergunta"><b>Olhos e ouvidos do anão?</b> Com eles os anons reagem a <b>imagens e vídeos</b> que você postar (e a <b>áudios</b>, nos cérebros que ouvem). Custa mais um download de 0,1–0,6 GB por cérebro e um pouco mais de memória.
       <div class="botoes"><button class="botao grande" data-midia="1">Sim, quero que ele veja e ouça</button><button class="botao" data-midia="0">Não, só texto</button></div></div>`
    : `<label class="check"><input type="checkbox" id="midia-check" ${cfg.midia ? "checked" : ""}> Olhos e ouvidos do anão (imagens, vídeos e áudio; baixa um arquivo extra por cérebro)</label>`;
  $("#midia-setup").querySelectorAll("[data-midia]").forEach((b) => (b.onclick = () => { salvaCfg({ midia: b.dataset.midia === "1" }); renderModelos(); }));
  $("#midia-check")?.addEventListener("change", (e) => { salvaCfg({ midia: e.target.checked }); renderModelos(); toast(e.target.checked ? "Ok. Baixe os olhos nos cérebros abaixo e recarregue o anão." : "Ok, só texto. Recarregue o anão pra valer."); });
  $("#cards").innerHTML = S.modelos.map((m) => {
    const d0 = S.downloads[m.id], dO = S.downloads[m.id + ":olhos"];
    const d = d0 && OCUPADO.includes(d0.fase) ? d0 : dO && OCUPADO.includes(dO.fase) ? dO : d0 || dO;
    const baixando = d && OCUPADO.includes(d.fase);
    const ativo = S.motor.modelo === m.id && ["pronto", "carregando"].includes(S.motor.fase);
    const cabe = m.mem_gb <= hw.orcamento_gb;
    const tags = [
      m.id === S.recomendado ? `<span class="tag rec">RECOMENDADO P/ SEU PC</span>` : "",
      ativo ? `<span class="tag ativo">EM USO</span>` : "",
      m.adapter ? `<span class="tag treinado" title="tem o LoRA do anãochat${m.treinado ? "" : " (o arquivo do LoRA não foi encontrado — vai rodar só com prompt)"}">TREINADO EM CHAN${m.treinado ? "" : "?"}</span>` : `<span class="tag prompt">SÓ PROMPT</span>`,
      cabe ? "" : `<span class="tag naocabe">PESADO DEMAIS P/ SEU PC</span>`,
      (m.midia || []).includes("audio") ? `<span class="tag olhos">VÊ E OUVE</span>` : m.mmproj ? `<span class="tag olhos">VÊ IMAGEM/VÍDEO</span>` : "",
    ].join("");
    let acoes;
    if (baixando) {
      const pct = d.total ? (100 * (d.fase === "conferindo" ? d.conferido || 0 : d.baixado) / d.total) : 0;
      const eta = d.velocidade > 0 ? Math.round((d.total - d.baixado) / d.velocidade / 60) : null;
      acoes = `<div style="width:100%"><div class="barra"><div style="width:${pct.toFixed(1)}%"></div></div>` +
        `<div class="progresso-txt">${d.fase === "conferindo" ? "conferindo se veio inteiro" : d.fase}: ${pct.toFixed(0)}%` +
        (d.velocidade ? ` · ${(d.velocidade / 2 ** 20).toFixed(1)} MB/s` : "") + (eta !== null && d.fase === "baixando" ? ` · ~${eta} min` : "") +
        `</div></div><button class="botao" data-cancela="${m.id}">Cancelar</button>`;
    } else if (m.instalado) {
      acoes = (ativo ? `<button class="botao" disabled>${S.motor.fase === "pronto" ? "Em uso" : "Carregando..."}</button>` : `<button class="botao grande" data-usa="${m.id}">Usar este</button>`) +
        `<a class="link" data-apaga-modelo="${m.id}">[apagar]</a>` +
        (cfg.midia && m.mmproj && !m.olhos ? `<button class="botao" data-olhos="${m.id}">Baixar olhos (+${gb(m.mmproj.size)})</button>` : "");
    } else {
      acoes = `<button class="botao grande" data-baixa="${m.id}">Baixar (${gb(m.size + (cfg.midia && m.mmproj ? m.mmproj.size : 0))})</button>`;
    }
    if (d && d.fase === "erro") acoes += `<div class="progresso-txt" style="color:#c00">${esc(d.erro || "")}</div>`;
    return `<div class="card ${m.id === S.recomendado ? "rec" : ""} ${ativo ? "ativo" : ""}">
      <h4>${esc(m.tier)}</h4><div class="modelo">${esc(m.name)} · precisa ~${m.mem_gb} GB de memória</div>
      <div>${tags}</div><div>${esc(m.tagline)}</div><div class="acoes">${acoes}</div></div>`;
  }).join("");
  $("#cards").querySelectorAll("[data-baixa]").forEach((b) => (b.onclick = async () => {
    const m = S.modelos.find((x) => x.id === b.dataset.baixa);
    if (m.size / 2 ** 30 > S.espaco_livre_gb - 1) return toast("Não cabe no seu disco. Apaga uns memes primeiro.");
    if (m.mem_gb > S.hardware.orcamento_gb && !confirm("Esse modelo é pesado demais pro seu PC e pode ficar MUITO lento ou nem abrir. Baixar mesmo assim?")) return;
    if (cfg.midia === null || cfg.midia === undefined) salvaCfg({ midia: false });
    await api("baixar", { id: m.id, olhos: !!cfg.midia });
    toast("Baixando. Pode ir tomar um café.");
    atualiza();
  }));
  $("#cards").querySelectorAll("[data-olhos]").forEach((b) => (b.onclick = async () => { await api("baixar", { id: b.dataset.olhos, so_olhos: true }); toast("Baixando os olhos do anão."); atualiza(); }));
  $("#cards").querySelectorAll("[data-cancela]").forEach((b) => (b.onclick = async () => { await api("cancelar", { id: b.dataset.cancela }); atualiza(); }));
  $("#cards").querySelectorAll("[data-usa]").forEach((b) => (b.onclick = async () => { await api("carregar", { id: b.dataset.usa }); atualiza(); toast("Trocando o cérebro do anão..."); }));
  $("#cards").querySelectorAll("[data-apaga-modelo]").forEach((b) => (b.onclick = async () => {
    if (!confirm("Apagar esse modelo do disco? Dá pra baixar de novo depois.")) return;
    await api("apagar", { id: b.dataset.apagaModelo });
    atualiza();
  }));
}

// ------------------------------------------------------------ configurações
function renderRoster() {
  const NIVEL = ["escreve certo", "relaxado", "internetês", "semianalfabeto"];
  $("#c-roster").innerHTML = Object.keys(S.personas).map((k) => {
    const meus = comu.anons.filter((a) => a.persona === k), ban = meus.filter(banido).length;
    const posts = meus.reduce((n, a) => n + (a.posts || 0), 0);
    const dica = meus.map((a, i) => `#${i + 1}: ${a.posts || 0} posts, ${NIVEL[a.erro || 0]}${banido(a) ? ", BANIDO" : ""}`).join("\n");
    return `<li${meus.length ? "" : ' class="zero"'} title="${esc(dica)}"><input type="number" min="0" max="${MAX_POR_PERSONA}" value="${meus.length}" data-persona="${esc(k)}"> <b>${esc(S.personas[k])}</b>` +
      (meus.length ? ` — ${posts} posts` : "") + (ban ? ` <span class="ban-msg">${ban} banido(s)</span>` : "") + `</li>`;
  }).join("");
  $("#c-roster").querySelectorAll("input[data-persona]").forEach((i) => (i.onchange = () => {
    ajustaPersona(i.dataset.persona, +i.value);
    salvaCfg({ comunidade: comu.anons.length });
    $("#c-comunidade").value = comu.anons.length;
    renderRoster(); montaPersonasChat();
  }));
}
function abreConfig() {
  $("#c-temp").value = cfg.temperatura; $("#v-temp").textContent = (+cfg.temperatura).toFixed(2);
  $("#c-max").value = cfg.max_tokens; $("#v-max").textContent = cfg.max_tokens;
  $("#c-cpu").checked = !!cfg.so_cpu;
  $("#c-ctx").value = String(cfg.contexto);
  $("#c-comunidade").value = comu.anons.length;
  $("#c-erros").value = String(cfg.erros ?? 2);
  $("#c-rolar").checked = !!cfg.rolar;
  $("#c-links").checked = !!cfg.links_reais;
  $("#c-memoria").checked = !!cfg.memoria;
  $("#c-persona-vis").checked = !!cfg.mostrar_persona;
  $("#c-internet").checked = !!cfg.internet;
  $("#c-versao").value = cfg.versao_lora || "personas";
  $("#c-feeds").value = (cfg.feeds_extra || []).join("\n");
  $("#c-mundo").checked = cfg.feeds_mundo !== false;
  fetch("/api/fontes").then((r) => r.json()).then((f) => {
    $("#c-fontes-lista").innerHTML = `<b>Brasil (${f.brasil.length}):</b> ${esc(f.brasil.join(", "))}.<br><b>Mundo (${f.mundo.length}):</b> ${esc(f.mundo.join(", "))}.<br>Mais o Google Notícias Brasil.`;
  }).catch(() => {});
  const mAtual = S.modelos.find((x) => x.id === S.motor.modelo);
  const tem = mAtual ? mAtual.versoes_lora || [] : null;
  $("#c-versao-falta").textContent = !tem ? "" : !tem.length ? "(O modelo carregado não tem treino de chan: essa escolha não muda nada nele.)"
    : tem.length === 1 ? `(Para o modelo carregado só existe a versão "${tem[0] === "personas" ? "com personalidades" : "original"}"; é ela que está em uso.)`
    : `(Em uso agora: ${S.motor.versao_lora === "personas" ? "com personalidades" : "original"}.)`;
  renderRoster();
  abre("#m-config");
}
$("#c-temp").oninput = (e) => { $("#v-temp").textContent = (+e.target.value).toFixed(2); salvaCfg({ temperatura: +e.target.value }); };
$("#c-max").oninput = (e) => { $("#v-max").textContent = e.target.value; salvaCfg({ max_tokens: +e.target.value }); };
$("#c-cpu").onchange = (e) => salvaCfg({ so_cpu: e.target.checked });
$("#c-ctx").onchange = (e) => salvaCfg({ contexto: +e.target.value });
$("#c-comunidade").onchange = (e) => { ajustaComunidade(+e.target.value); salvaCfg({ comunidade: comu.anons.length }); e.target.value = comu.anons.length; renderRoster(); montaPersonasChat(); };
$("#c-memoria").onchange = (e) => { salvaCfg({ memoria: e.target.checked }); renderRoster(); };
$("#c-persona-vis").onchange = (e) => { salvaCfg({ mostrar_persona: e.target.checked }); if (cfg.modo === "chan") renderChan(); else render(); };
$("#c-internet").onchange = (e) => { salvaCfg({ internet: e.target.checked }); if (cfg.modo === "chan") renderChan(); };
$("#c-mundo").onchange = (e) => { salvaCfg({ feeds_mundo: e.target.checked }); chanNot = { board: null, quando: 0, itens: [] }; };
$("#b-feeds").onclick = async () => {
  const res = $("#c-feeds-res");
  cfg = await api("config", { feeds_extra: $("#c-feeds").value.split("\n") });
  const aceitos = cfg.feeds_extra || [];
  $("#c-feeds").value = aceitos.join("\n");
  chanNot = { board: null, quando: 0, itens: [] };
  if (!aceitos.length) { res.textContent = "Nenhuma fonte extra salva. (Endereço precisa começar com http:// ou https://.)"; return; }
  res.textContent = "Testando...";
  const linhas = [];
  for (const url of aceitos) {
    let r; try { r = await api("testar-feed", { url }); } catch { r = { ok: false, erro: "sem resposta" }; }
    linhas.push(r.ok ? `✔ ${url} — ${r.n} notícias (ex.: "${corta(r.exemplo, 60)}")` : `✘ ${url} — ${r.erro}`);
  }
  res.innerHTML = linhas.map(esc).join("<br>");
};
$("#c-versao").onchange = async (e) => {
  cfg = await api("config", { versao_lora: e.target.value });
  const nome = e.target.value === "personas" ? "com personalidades" : "original";
  const nota = $("#c-versao-falta");
  if (!(S.motor.modelo && S.motor.treinado)) { nota.textContent = "(Vale quando um modelo com treino de chan for carregado.)"; return atualiza(); }
  await api("carregar", { id: S.motor.modelo });
  nota.textContent = `(Recarregando o anão na versão ${nome}...)`;
  toast(`Trocando para a versão ${nome}...`);
  for (let i = 0; i < 120; i++) {  // espera o motor voltar para dizer o que ficou em uso de verdade
    await new Promise((r) => setTimeout(r, 1000));
    await atualiza();
    if (S.motor.fase !== "carregando") break;
  }
  const uso = S.motor.versao_lora === "personas" ? "com personalidades" : "original";
  nota.textContent = S.motor.fase === "pronto" ? `(Em uso agora: ${uso}.)` : "(O anão não recarregou; veja o aviso lá em cima.)";
  if (S.motor.fase === "pronto") toast(S.motor.versao_lora === e.target.value ? `Pronto: versão ${uso} em uso.` : `Este modelo só tem a versão ${uso}.`);
};
$("#c-erros").onchange = (e) => salvaCfg({ erros: +e.target.value });
$("#c-rolar").onchange = (e) => salvaCfg({ rolar: e.target.checked });
$("#c-links").onchange = (e) => { salvaCfg({ links_reais: e.target.checked }); pinta(); };
$("#b-desbanir").onclick = () => {
  const n = comu.anons.filter(banido).length;
  for (const a of comu.anons) delete a.ban;
  dados.set("comunidade", comu); renderRoster();
  toast(n ? `Anistia: ${n} anon(s) de volta. Eles não aprenderam nada.` : "Ninguém está banido. Ainda.");
};
$("#b-auto").onclick = async () => {
  cfg = await api("auto", {});
  ajustaComunidade(cfg.comunidade);
  $("#f-anons").value = String(cfg.anons); $("#f-continuar").value = String(cfg.continuar);
  abreConfig();
  toast(`Ajustado: ${cfg.comunidade} anons, ${cfg.anons} respondem, o fio anda mais ${cfg.continuar} posts.`);
};
$("#b-esquecer").onclick = () => {
  if (!confirm("Mandar a comunidade inteira embora e chamar anons novos? Eles esquecem tudo.")) return;
  comu = { anons: [], criada: Date.now() };
  ajustaComunidade(cfg.comunidade);
  renderRoster();
  montaPersonasChat();
  toast("Comunidade nova. Ninguém lembra de você. Como na vida real.");
};
$("#b-recarregar").onclick = async () => {
  if (!S.motor.modelo) return toast("Nenhum modelo carregado ainda.");
  const id = S.motor.modelo;
  await api("parar", {});
  await api("carregar", { id });
  fecha("#m-config");
  atualiza();
};

// ------------------------------------------------------------ status
let quipIdx = 0;
function renderStatus() {
  const m = S.motor;
  const mod = S.modelos.find((x) => x.id === m.modelo);
  let txt;
  const sentidos = (m.midia || []).includes("audio") ? " · vê e ouve" : (m.midia || []).length ? " · enxerga imagens" : "";
  if (m.fase === "pronto") txt = `anão acordado · ${mod ? mod.tier + " (" + mod.name + ")" : ""}${m.treinado ? (m.versao_lora === "personas" ? " · treinado em chan, com personalidades" : " · treinado em chan, versão original") : " · só prompt"}${sentidos}`;
  else if (m.fase === "carregando") txt = m.detalhe === "esquentando a placa de vídeo" ? "esquentando a placa de vídeo (só na primeira vez demora)..." : `${QUIPS_CARREGANDO[Math.floor(quipIdx++ / 3) % QUIPS_CARREGANDO.length]}...`;
  else if (m.fase === "erro") txt = "o anão passou mal: " + (m.erro || "").split("\n")[0];
  else txt = S.modelos.some((x) => x.instalado) ? "anão dormindo · escolha um cérebro" : "o anão ainda não tem cérebro · baixe um modelo";
  $("#status").className = "status " + m.fase;
  $("#status").innerHTML = `<span class="bolinha"></span><span>${esc(txt)}</span>` + (m.fase === "pronto" ? "" : ` <button class="link" id="st-modelos">[resolver]</button>`);
  $("#st-modelos")?.addEventListener("click", abreModelos);
}
let timer = null;
async function atualiza() {
  try { S = await api("state"); } catch { $("#status").textContent = "o servidor do anão morreu? reabra o app."; return; }
  Object.assign(cfg, S.config, { modo: cfg.modo || S.config.modo });
  renderStatus();
  if ($("#m-modelos").classList.contains("aberto")) renderModelos();
  const ocupado = S.motor.fase === "carregando" || Object.values(S.downloads).some((d) => OCUPADO.includes(d.fase));
  clearTimeout(timer);
  timer = setTimeout(atualiza, ocupado ? 900 : 4000);
}

// ------------------------------------------------------------ início
async function inicia() {
  montaSeletores();
  S = await api("state");
  cfg = S.config;
  [fios, chats, comu, chan] = await Promise.all([dados.get("fios", []), dados.get("chats", []), dados.get("comunidade", { anons: [] }), dados.get("chan", null)]);
  chan = { fios: [], usadas: [], vistas: [], feitos: 0, ...(chan || {}) };
  fios = (fios || []).filter((f) => f && f.posts && f.posts.length);  // limpa entradas vazias de versões antigas
  comu.anons = comu.anons || [];
  for (const a of comu.anons) {  // comunidades de versões antigas ganham jeito de escrever e nível de atividade
    if (a.erro === undefined) a.erro = sorteiaErro(a.persona);
    if (a.atv === undefined) a.atv = sorteiaAtividade();
  }
  if (comu.anons.length !== cfg.comunidade) ajustaComunidade(comu.anons.length ? comu.anons.length : cfg.comunidade);
  aplicaTema(cfg.tema);
  $("#sel-site").value = cfg.site;
  $("#f-nome").value = cfg.nome === "Anônimo" ? "" : cfg.nome;
  $("#f-anons").value = String(cfg.anons);
  $("#f-continuar").value = String(cfg.continuar);
  $("#subtitulo").textContent = sorteia(SUBTITULOS);
  $("#versao").textContent = "v" + S.versao;
  $("#pasta2").textContent = S.pasta_dados;
  trocaBoard(cfg.board);
  fio = fioNovo();
  render();
  trocaModo(cfg.modo || "fio");
  renderStatus();
  atualiza();
  if (!cfg.aceitou_termos) abre("#m-portao");
  else if (!S.modelos.some((m) => m.instalado)) abreModelos();
}

$("#postform").onsubmit = (e) => { e.preventDefault(); postaUsuario(); };
$("#f-arquivo").onchange = async (e) => { anexoFio = await escolheArquivo(e.target, "fio", "#f-anexo"); };
$("#chat-arquivo").onchange = async (e) => { anexoChat = await escolheArquivo(e.target, "chat", "#chat-anexo"); };
document.addEventListener("click", (e) => {
  const t = e.target.closest(".post .thumb");
  if (!t) return;
  const p = fio && acha(+t.closest(".post").id.slice(1));
  if (p?.midia?.imagens && !t.classList.contains("grande")) t.src = p.midia.imagens[0];
  t.classList.toggle("grande");
});
$("#f-msg").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); postaUsuario(); } });
$("#f-anons").onchange = (e) => salvaCfg({ anons: +e.target.value });
$("#f-continuar").onchange = (e) => salvaCfg({ continuar: +e.target.value });
$("#b-anao-abre").onclick = () => {
  if (!motorPronto()) return;
  if (fio.posts.length) novoFio(true);
  parado = false;
  fila.push({ tipo: "fio" });
  for (let i = 0; i < Math.max(0, cfg.continuar); i++) fila.push({ tipo: "auto" });
  processaFila();
};
$("#b-mais").onclick = () => {
  if (!fio || !fio.posts.length) return toast("Não tem fio pra continuar. Posta algo antes.");
  if (!motorPronto()) return;
  parado = false;
  const n = cfg.continuar > 0 ? cfg.continuar : 4;
  for (let i = 0; i < n; i++) fila.push({ tipo: "auto" });
  processaFila();
};
$("#b-novo").onclick = () => novoFio(false);
$("#b-noticia").onclick = async () => {
  if (!motorPronto()) return;
  if (!cfg.internet) return toast("A internet do anão está desligada (configurações).");
  let itens = [];
  toast("Buscando as manchetes de hoje...", 30000);
  try { itens = (await api("noticias/" + encodeURIComponent(cfg.board))).itens || []; } catch {}
  if (!itens.length) return toast("Não consegui pegar notícia nenhuma. Sem internet?");
  toast("Manchete escolhida. O anão vai comentar.", 1800);
  if (fio.posts.length) novoFio(true);
  parado = false;
  const noticia = escolheNoticia(itens);
  if (!noticia) return toast("Não sobrou notícia nova. Tenta daqui a pouco.");
  salvaChan();
  fila.push({ tipo: "fio", noticia });
  for (let i = 0; i < Math.max(0, cfg.continuar); i++) fila.push({ tipo: "auto" });
  processaFila();
};
$("#b-chan").onclick = () => (chanLigado ? paraChan() : rodaChan());
$("#ch-ritmo").onchange = (e) => salvaCfg({ chan_ritmo: +e.target.value });
$("#ch-noticias").onchange = (e) => salvaCfg({ chan_noticias: e.target.checked });
$("#b-chan-limpa").onclick = () => {
  if (!confirm(`Apagar todos os fios do modo chan em /${cfg.board}/?`)) return;
  chan.fios = chan.fios.filter((f) => !(f.site === cfg.site && f.board === cfg.board) || f === fio);
  salvaChan(); renderChan();
};
$("#b-parar").onclick = () => { pararTudo(); toast(sorteia(["Os anons foram silenciados.", "Ok, ok, eles calaram.", "Banidos por 0 segundos."])); };
document.querySelectorAll(".aba").forEach((a) => (a.onclick = () => trocaModo(a.dataset.modo)));
$("#chat-form").onsubmit = (e) => { e.preventDefault(); enviaChat(); };
$("#chat-txt").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); enviaChat(); } });
$("#c-persona").onchange = (e) => {
  salvaCfg({ persona_chat: e.target.value });
  if (chat && chat.msgs.length) { salvaChat(); chat = null; toast("Conversa nova com " + nomeChat(e.target.value) + "."); }
  chat = chatNovo();
  renderChat(); renderHistorico();
};
$("#b-chat-nova").onclick = () => { pararTudo(); salvaChat(); chat = chatNovo(); renderChat(); renderHistorico(); };
$("#b-chat-parar").onclick = () => pararTudo();
$("#b-modelos").onclick = abreModelos;
$("#b-config").onclick = abreConfig;
$("#b-sobre").onclick = () => abre("#m-sobre");
$("#b-sair").onclick = async () => {
  if (!confirm("Desligar o anãochat?")) return;
  paraChan(); pararTudo(); lembrar(); salvaFio(); salvaChat(); salvaChan();
  dados.set("comunidade", comu);
  await dados.tudoJa();  // grava já tudo o que estava na fila (fios, conversas, comunidade, chan)
  document.body.innerHTML = `<div class="vazio"><div class="grande">Tchau, anon.</div><div>Pode fechar esta janela.</div></div>`;
  api("sair", {}).catch(() => {});
};
$("#b-maior").onclick = () => {
  salvaCfg({ aceitou_termos: true });
  fecha("#m-portao");
  toast("Bem-vindo ao anãochat, anon.");
  if (!S.modelos.some((m) => m.instalado)) setTimeout(abreModelos, 400);
};
$("#b-menor").onclick = () => { fecha("#m-portao"); abre("#m-menor"); };
$("#b-tchau").onclick = () => api("sair", {}).finally(() => { document.body.innerHTML = `<div class="vazio"><div class="grande">Tchau.</div></div>`; });
$("#mascote").onclick = () => {
  const m = $("#mascote");
  m.classList.remove("pula"); void m.offsetWidth; m.classList.add("pula");
  toast(sorteia(QUIPS_MASCOTE));
};
document.querySelectorAll("[data-fechar]").forEach((b) => (b.onclick = () => b.closest(".modal").classList.remove("aberto")));
document.querySelectorAll(".modal").forEach((m) => m.addEventListener("click", (e) => {
  if (e.target === m && m.id !== "m-portao" && m.id !== "m-menor") m.classList.remove("aberto");
}));
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  document.querySelectorAll(".modal.aberto").forEach((m) => { if (m.id !== "m-portao" && m.id !== "m-menor") m.classList.remove("aberto"); });
});
window.addEventListener("beforeunload", () => { lembrar(); salvaFio(); salvaChat(); salvaChan(); dados.tudoJa(true); });

inicia();
