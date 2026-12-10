// extras.js: peças puras usadas pelo app.js (sem tocar na tela)
//  - desleixa(): erros de português por anon (acento, abreviação, digitação)
//  - marcacao(): marcações de chan ('''negrito''', ''itálico'', **spoiler**, ==título==, ~~riscado~~)
//  - tripcode(): nome#senha vira nome!codigo
//  - personaDaNoticia(): qual personalidade combina com uma manchete
"use strict";

function hashTxt(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
function semAcento(s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }

// ---------------------------------------------------------------- erros de português
// nível 0: escreve certo. 1: relaxado (sem maiúscula, some acento aqui e ali). 2: internetês (vc, q, pq, sem
// acento, sem vírgula). 3: analfabeto funcional (tudo do 2 + erro de ortografia e de digitação).
// As decisões saem do hash de (semente, posição, palavra): o mesmo texto dá sempre o mesmo resultado, então
// o post não "pisca" enquanto chega aos pedaços.
const ABREV = { "você": "vc", "vocês": "vcs", "que": "q", "porque": "pq", "por que": "pq", "também": "tb", "não": "n", "está": "ta", "estão": "tao",
  "estou": "to", "para": "pra", "muito": "mto", "mesmo": "msm", "quando": "qnd", "então": "entao", "beleza": "blz", "comigo": "cmg", "contigo": "ctg",
  "obrigado": "vlw", "hoje": "hj", "agora": "agr", "nada": "nd", "tudo": "td", "qualquer": "qlqr", "verdade": "vdd", "depois": "dps", "sempre": "smp",
  "ninguém": "ngm", "alguém": "alg", "demais": "d+", "cadê": "kd", "aqui": "aki", "né": "ne", "é": "eh" };
const ERRADAS = { "mas": "mais", "a gente": "agente", "com certeza": "concerteza", "de repente": "derrepente", "por isso": "porisso", "menos": "menas",
  "exceção": "excessão", "ansioso": "ancioso", "através": "atravez", "talvez": "talves", "problema": "poblema", "mortadela": "mortandela",
  "perda": "perca", "bastante": "bastantes", "fazer": "faze", "comer": "come", "falar": "fala", "entender": "entende", "trabalhar": "trabaia",
  "mesmo": "mermo", "nenhum": "nem um", "há": "a", "havia": "avia", "hoje": "oje", "homem": "omem", "sério": "serio", "meio": "meia",
  "estava": "tava", "estavam": "tavam", "vamos": "vamo", "fizeram": "fizero", "foram": "foro", "têm": "tem", "trouxe": "trusse", "seja": "seje", "esteja": "esteje" };
function preservaCaixa(orig, novo) { return orig[0] !== orig[0].toLowerCase() && orig.length > 1 && orig.slice(1) === orig.slice(1).toLowerCase() ? novo[0].toUpperCase() + novo.slice(1) : orig === orig.toUpperCase() && orig.length > 1 ? novo.toUpperCase() : novo; }
function desleixa(texto, nivel, semente) {
  if (!texto || !nivel) return texto;
  const chance = (i, w, sal) => (hashTxt(semente + "|" + sal + "|" + i + "|" + w) % 1000) / 1000;
  return texto.split("\n").map((linha, li) => {
    if (/^\s*(>>\d+\s*)+$/.test(linha)) return linha;                       // linha só de citação
    let l = linha;
    if (nivel >= 3) for (const [a, b] of Object.entries(ERRADAS)) if (a.includes(" ")) l = l.replace(new RegExp("(^|[^\\p{L}])" + a + "(?![\\p{L}])", "giu"), (m, p1, off) => (chance(li, a + off, "e") < 0.6 ? p1 + b : m));
    let i = 0;
    l = l.replace(/>>\d+|\[[^\]\n]{1,40}\]|https?:\S+|[\p{L}][\p{L}'-]*/gu, (w) => {
      i++;
      if (/^(>>|\[|http)/.test(w)) return w;                                // citação, [link], [cpf]...
      const min = w.toLowerCase();
      let s = w;
      if (nivel >= 2 && ABREV[min] && chance(i, min, "a") < (nivel === 2 ? 0.55 : 0.75)) s = preservaCaixa(w, ABREV[min]);
      else if (nivel >= 3 && ERRADAS[min] && chance(i, min, "e") < 0.6) s = preservaCaixa(w, ERRADAS[min]);
      if (/[\u00c0-\u00ff]/.test(s) && chance(i, min, "c") < [0, 0.25, 0.8, 0.95][nivel]) s = semAcento(s).replace(/ç/g, "c").replace(/Ç/g, "C");
      if (nivel >= 3 && s.length > 4 && chance(i, min, "t") < 0.07) {       // erro de digitação: troca duas letras vizinhas ou dobra uma
        const k = 1 + (hashTxt(semente + min + i) % (s.length - 2));
        s = chance(i, min, "t2") < 0.5 ? s.slice(0, k) + s[k + 1] + s[k] + s.slice(k + 2) : s.slice(0, k) + s[k] + s.slice(k);
      }
      return s;
    });
    if (nivel >= 2) l = l.replace(/,(?=\s)/g, (m, off) => (chance(li, "v" + off, "v") < (nivel === 2 ? 0.6 : 0.9) ? "" : m));
    if (nivel >= 1 && chance(li, "M", "m") < [0, 0.6, 0.9, 0.95][nivel]) l = l.replace(/^(\s*>?\s*)(\p{Lu})(?=\p{Ll}|\s)/u, (m, a, b) => a + b.toLowerCase());
    if (nivel >= 1 && chance(li, "P", "p") < [0, 0.5, 0.85, 0.95][nivel]) l = l.replace(/\.\s*$/, "");
    if (nivel >= 2) l = l.replace(/([.!?])\s+(\p{Lu})(?=\p{Ll})/gu, (m, a, b, off) => (chance(li, "s" + off, "s") < 0.7 ? a + " " + b.toLowerCase() : m));
    if (nivel >= 3) l = l.replace(/\?+/g, (m, off) => (chance(li, "q" + off, "q") < 0.4 ? "???" : m)).replace(/!+/g, (m, off) => (chance(li, "x" + off, "x") < 0.4 ? "!!!1" : m));
    return l;
  }).join("\n");
}
// personalidades que escrevem pior (ou que nunca erram), somado ao sorteio de cada anon
const ERRO_PERSONA = { tiozao: 1, bebado: 2, newfag: 1, bocasuja: 1, esquizo: 1, revoltado: 1, corno: 1, maromba: 1, falho: 1, bolsonarista: 1, intervencionista: 1,
  sabichao: -9, filosofo: -9, programador: -9, olavete: -9, modfag: -9, monarquista: -9, tradcat: -2, hipster: -1 };
function sorteiaErro(persona) {
  const r = Math.random(), base = r < 0.35 ? 0 : r < 0.65 ? 1 : r < 0.9 ? 2 : 3;
  return Math.max(0, Math.min(3, base + (ERRO_PERSONA[persona] || 0)));
}
// o ajuste geral das configurações desloca o nível de cada anon: 0 desliga, 2 é o normal, 3 piora todo mundo
function nivelErro(anon, geral) {
  if (!anon || !geral) return 0;
  return Math.max(0, Math.min(3, (anon.erro || 0) + (geral - 2)));
}
// atividade: poucos anons postam muito, a maioria quase nunca (lognormal)
function sorteiaAtividade() {
  const g = Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random());
  return Math.round(Math.exp(g * 1.1) * 100) / 100;
}
function sorteiaPeso(itens, peso) {
  const ps = itens.map(peso), tot = ps.reduce((a, b) => a + b, 0);
  if (!itens.length || !(tot > 0)) return itens[Math.floor(Math.random() * itens.length)];
  let r = Math.random() * tot;
  for (let i = 0; i < itens.length; i++) if ((r -= ps[i]) <= 0) return itens[i];
  return itens[itens.length - 1];
}

// ---------------------------------------------------------------- marcações de chan (em HTML já escapado)
function marcacao(h) {
  return h
    .replace(/\[spoiler\]([\s\S]+?)\[\/spoiler\]/gi, '<span class="spoiler">$1</span>')
    .replace(/\*\*([^*\n]+)\*\*/g, '<span class="spoiler">$1</span>')
    .replace(/&#39;&#39;&#39;(.+?)&#39;&#39;&#39;/g, "<b>$1</b>").replace(/'''(.+?)'''/g, "<b>$1</b>")
    .replace(/&#39;&#39;(.+?)&#39;&#39;/g, "<i>$1</i>").replace(/''(.+?)''/g, "<i>$1</i>")
    .replace(/~~([^~\n]+)~~/g, "<s>$1</s>")
    .replace(/__([^_\n]+)__/g, "<u>$1</u>");
}
function tripcode(nome) {
  const m = String(nome).match(/^([^#]*)#(.+)$/);
  if (!m) return { nome: nome, trip: "" };
  const c = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789./";
  let h = hashTxt("anao" + m[2]), t = "";
  for (let i = 0; i < 10; i++) { t += c[h % 64]; h = Math.imul(h ^ (h >>> 7), 2654435761) >>> 0; }
  return { nome: m[1].trim() || "Anônimo", trip: "!" + t };
}
function rolaDado(campo) {  // "dado 2d6" no campo de e-mail, como no 55chan
  const m = String(campo).match(/dado\s*(\d{0,2})d(\d{1,4})/i);
  if (!m) return "";
  const n = Math.max(1, Math.min(20, +m[1] || 1)), l = Math.max(2, Math.min(1000, +m[2]));
  const rs = Array.from({ length: n }, () => 1 + Math.floor(Math.random() * l));
  return `Rolou ${n}d${l}: ${rs.join(", ")}${n > 1 ? " = " + rs.reduce((a, b) => a + b, 0) : ""}`;
}

// ---------------------------------------------------------------- que personalidade abre fio sobre esta notícia
const TEMAS_PERSONA = {
  bolsonarista: "bolsonaro lula pt petista stf moraes eleicao eleicoes direita esquerda governo congresso presidente ministro cpi impeachment janja michelle",
  polaco: "governo congresso stf imigracao onu globalista china eua trump esquerda comunista censura politica senado deputado ministro",
  olavete: "universidade cultura marxismo educacao mec professor filosofia ideologia genero escola enem intelectual",
  intervencionista: "exercito militar militares forcas armadas general golpe seguranca crime violencia policia assalto faccao pcc trafico",
  monarquista: "republica imperio familia real rei rainha principe monarquia historia feriado proclamacao",
  ancap: "imposto impostos receita tributo taxa estatal privatizacao bitcoin cripto dolar inflacao juros selic banco central economia mercado bolsa pix reforma tributaria",
  tradcat: "papa igreja vaticano catolico padre bispo aborto familia religiao missa natal pascoa casamento",
  nacionalista: "china chines importacao industria petrobras amazonia soberania fronteira ong tarifa exportacao agro embraer",
  conspiracao: "ovni ufo nasa vacina oms pandemia 5g chip ia inteligencia artificial vigilancia espionagem misterio desaparece bilderberg maconaria elite",
  weeb: "anime manga japao japones otaku cosplay crunchyroll studio ghibli naruto one piece dublagem",
  gamer: "jogo jogos game games playstation xbox nintendo steam console gta fps esports patch dlc lancamento gameplay",
  programador: "linux windows microsoft google apple software programacao hacker vazamento dados ia openai chip processador nvidia celular android app bug",
  maromba: "academia treino musculacao dieta suplemento anabolizante whey fisiculturismo ufc luta maratona obesidade ozempic",
  filosofo: "livro livros escritor literatura premio nobel filosofo poesia romance editora flip",
  hipster: "banda album show festival musica cantor cantora rock rap funk sertanejo lollapalooza grammy spotify disco turne",
  tarado: "onlyfans privacy playboy sensual nudes ensaio modelo atriz porno adulto",
  corno: "traicao divorcio separacao ex casamento namorada namoro termino pensao",
  tiozao: "aposentadoria inss gasolina preco precos carro transito salario minimo novela globo futebol selecao",
  deprimido: "depressao suicidio solidao desemprego crise ansiedade saude mental demissao demissoes burnout",
  falho: "desemprego neet morar com os pais auxilio bolsa familia concurso emprego jovens geracao",
  incel: "feminismo feminista mulheres tinder relacionamento solteiros casamentos natalidade assedio",
  esquizo: "vigilancia camera reconhecimento facial rastreamento espiao satelite radiacao sinal apagao",
  sabichao: "estudo pesquisa cientistas ciencia descoberta universidade dados estatistica ibge",
  modfag: "moderacao banido bloqueio rede social twitter regras censura denuncia plataforma regulacao",
  oldfag: "orkut msn internet antiga nostalgia anos 2000 lan house fim encerrado desativado aniversario",
  bebado: "cerveja bar bebida alcool carnaval ressaca churrasco cachaca festa",
  larper: "milionario bilionario fortuna heranca investidor empresario luxo ferrari",
  bocasuja: "futebol flamengo corinthians palmeiras arbitro var briga torcida tecnico demitido",
  revoltado: "aumento tarifa onibus greve corrupcao desvio escandalo propina preco conta de luz",
};
const _temasProntos = Object.fromEntries(Object.entries(TEMAS_PERSONA).map(([k, v]) => [k, v.split(" ").filter((p) => p.length > 3 || /^(pt|ia|stf|eua|onu|oms|ufc|var|pix|ong|mec|cpi|pcc|ufo|5g|gta|fps|dlc|ex|bar|rei|rap)$/.test(p))]));
// devolve {persona: pontos} para o título+resumo; palavra do título vale o dobro
function pontosNoticia(noticia) {
  const limpa = (s) => " " + semAcento(String(s || "").toLowerCase()).replace(/[^a-z0-9]+/g, " ") + " ";
  const t = limpa(noticia.titulo), r = limpa(noticia.resumo);
  const out = {};
  for (const [k, palavras] of Object.entries(_temasProntos)) {
    let n = 0;
    for (const p of palavras) { if (t.includes(" " + p + " ") || t.includes(" " + p + "s ")) n += 2; else if (r.includes(" " + p + " ")) n += 1; }
    if (n) out[k] = n;
  }
  return out;
}
