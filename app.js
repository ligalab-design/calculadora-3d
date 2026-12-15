// Tela do app: liga os campos aos cálculos (calc.js), aos dados (dados.js) e à importação (importar.js).
import { num, calcular, tabelaQuantidade, precoLote } from "./calc.js";
import {
  PECA_KEYS, STATUS, CONSOME, statusDe, pagoDe, vendido, atualizarPedido, consumirEstoque, verificarSituacao, reimprimir,
  novoItem, montarPedido, itensDe, itensContados, chaveItens, totalManualDe, precoKg, novoRolo, editarRolo, duplicarRolo, faltaEstoque, estoqueBaixo, novoCliente, atualizarPeca,
  valoresPedido, juntarPorCliente, filtrarHistorico, resumoVendas, textoOrcamento, montarBackup, lerBackup,
} from "./dados.js";
import { lerGcode, ler3mf, coresUsadas, textoDimensoes } from "./importar.js";
import { CFG_KEYS, documento, aplicar } from "./sync.js";
import { criarNuvem } from "./nuvem.js";
import { GOOGLE_CLIENT_ID, VERSAO } from "./config.js";

const PRESETS = { PLA: 130, PETG: 200, ASA: 300, TPU: 250, Outro: 150 };
const DEF = {
  h: "2", m: "30", qtd: "1", falha: "5", extra: "0", mo: "30", vh: "30", lucro: "100", taxa: "0", arred: "nenhum",
  w: "150", kwh: "1,00", pimp: "10000", vida: "5000", manut: "0,50", precoFinal: "", nomePeca: "", dims: "", cores: "", v: 6,
  cli: "", cliNovo: "", pedStatus: "orcado", pedPago: false, editando: "", cfgMod: 0, apagados: {},
  // Pedido em montagem: itens já adicionados, item aberto na calculadora e total definido à mão.
  pedItens: [], itemEdit: "", totalManual: "", totalItens: "",
  // Padrões aplicados a cada novo pedido (e ao duplicar). Editáveis na aba Calcular.
  padrao: { lucro: "100", mo: "30", precos: { PLA: "130", PETG: "200", ASA: "300", TPU: "250", Outro: "150" } },
  fils: [{ rolo: "", mat: "PLA", g: "80", kg: "130" }], rolos: [], hist: [], clientes: [],
  orc: { qtd: "", prazo: "5", validade: "7", obs: "" },
};
const IDS = ["h", "m", "qtd", "falha", "extra", "mo", "vh", "lucro", "taxa", "arred", "w", "kwh", "pimp", "vida", "manut", "precoFinal", "nomePeca", "dims", "cores", "cliNovo", "pedStatus"];
const ORC = { orcQtd: "qtd", orcPrazo: "prazo", orcValidade: "validade", orcObs: "obs" };
const TABS = ["calcular", "historico", "resumo", "filamentos", "dados"];
const KEY = "ligalab-calc3d-v1";

const $ = (id) => document.getElementById(id);
const clone = (o) => JSON.parse(JSON.stringify(o));
const brl = (n) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dec = (n, d = 1) => n.toLocaleString("pt-BR", { maximumFractionDigits: d });
const campo = (n) => String(Math.round(n * 100) / 100).replace(".", ",");
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
const tempo = (horas) => { const min = Math.round(horas * 60); return `${Math.floor(min / 60)}h ${String(min % 60).padStart(2, "0")}min`; };
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const diaBr = (e) => { const [a, m, d] = String(e.dia || e.data || "").slice(0, 10).split("-"); return d ? `${d}/${m}/${a}` : ""; };
const mesBr = (mes) => { const [a, m] = mes.split("-"); return new Date(+a, +m - 1, 1).toLocaleDateString("pt-BR", { month: "short", year: "numeric" }); };
const opcoes = (pares, sel) => pares.map(([v, t]) => `<option value="${esc(v)}"${v === sel ? " selected" : ""}>${esc(t)}</option>`).join("");

// ---------- Estado ----------
let saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { saved = {}; }
const st = Object.assign(clone(DEF), saved);
// v2: novos valores padrão de impressora e tarifa valem também para quem já tinha dados salvos.
if (!(saved.v >= 2)) { st.pimp = DEF.pimp; st.kwh = DEF.kwh; }
// v3: margem 100%, tempo de trabalho 30 min e PLA a R$ 130/kg passam a valer também na peça em edição.
if (!(saved.v >= 3)) {
  st.padrao = clone(DEF.padrao); st.lucro = DEF.padrao.lucro; st.mo = DEF.padrao.mo;
  if (Array.isArray(st.fils)) st.fils.forEach((f) => { if (f && !f.rolo && f.mat === "PLA" && f.kg === "120") f.kg = DEF.padrao.precos.PLA; });
  st.cfgMod = Date.now();
}
// v4: pedidos que ainda não chegaram a Pronto contam como não descontados dos rolos (descontam ao virar Pronto).
if (!(saved.v >= 4) && Array.isArray(st.hist)) st.hist.forEach((h) => { if (h && h.consumido === true && !CONSOME.includes(statusDe(h))) h.consumido = false; });
// v5: novos preços padrão de PETG, ASA e TPU valem também para quem já tinha padrões salvos.
if (!(saved.v >= 5)) {
  const pd = st.padrao && typeof st.padrao === "object" ? st.padrao : (st.padrao = clone(DEF.padrao));
  pd.precos = Object.assign({}, pd.precos && typeof pd.precos === "object" ? pd.precos : {}, { PETG: "200", ASA: "300", TPU: "250" });
  st.cfgMod = Date.now();
}
// v6: pedidos com vários itens. Um pedido aberto para edição passa a ter seus itens no card do pedido.
if (!(saved.v >= 6)) {
  delete st.base; // o retrato de "alterações não salvas" mudou de formato
  const aberto = Array.isArray(st.hist) && st.hist.find((h) => h && h.id === st.editando);
  if (aberto) { const l = itensDe(atualizarPedido(aberto)); st.pedItens = clone(l); st.itemEdit = l[0] ? l[0].id : ""; }
}
st.v = 6;
normalizar();

function normalizar() {
  if (!Array.isArray(st.fils) || !st.fils.length) st.fils = clone(DEF.fils);
  for (const k of ["rolos", "hist", "clientes"]) if (!Array.isArray(st[k])) st[k] = [];
  st.orc = Object.assign(clone(DEF.orc), st.orc && typeof st.orc === "object" ? st.orc : {});
  st.fils.forEach((f) => { if (!f.rolo || !st.rolos.some((r) => r.id === f.rolo)) f.rolo = ""; });
  if (st.cli !== "novo" && !st.clientes.some((c) => c.id === st.cli)) st.cli = "";
  if (!STATUS.some(([s]) => s === st.pedStatus)) st.pedStatus = "orcado";
  st.pedPago = st.pedPago === true;
  // Pedidos antigos: situação "pago" vira Entregue + pago, e ganham a marca de estoque descontado.
  st.hist = st.hist.map((h) => (h && typeof h === "object" && (h.status === "pago" || typeof h.pago !== "boolean" || typeof h.consumido !== "boolean" || !Array.isArray(h.itens) || (h.pago && statusDe(h) === "orcado")) ? atualizarPedido(h) : h));
  if (st.pedStatus === "orcado" && !st.hist.some((h) => h.id === st.editando)) st.pedPago = false;
  if (!st.apagados || typeof st.apagados !== "object" || Array.isArray(st.apagados)) st.apagados = {};
  const pd = st.padrao && typeof st.padrao === "object" ? st.padrao : {};
  st.padrao = { lucro: String(pd.lucro ?? DEF.padrao.lucro), mo: String(pd.mo ?? DEF.padrao.mo), precos: Object.assign(clone(DEF.padrao.precos), pd.precos && typeof pd.precos === "object" ? pd.precos : {}) };
  if (st.editando && !st.hist.some((h) => h.id === st.editando)) st.editando = "";
  if (!Array.isArray(st.pedItens)) st.pedItens = [];
  if (st.itemEdit && !st.pedItens.some((i) => i.id === st.itemEdit)) st.itemEdit = "";
  st.totalManual = String(st.totalManual ?? ""); st.totalItens = String(st.totalItens ?? "");
}
/** Preço por kg padrão de um material, para filamento sem rolo cadastrado. */
const precoPadrao = (mat) => { const v = st.padrao.precos[mat]; return String(v !== undefined && v !== "" ? v : PRESETS[mat] ?? PRESETS.Outro); };
let nuvem = null, aplicando = false;
const save = () => {
  try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {}
  if (nuvem && !aplicando) nuvem.agendar();
};
// Marcas usadas pela sincronização para juntar dados de aparelhos diferentes.
const toca = (item) => { item.mod = Date.now(); return item; };
const apaga = (id) => { st.apagados[id] = Date.now(); };

/** Botão de ação destrutiva: o primeiro toque pede confirmação, o segundo executa. */
function confirma(btn, fn, pergunta = "Confirmar?") {
  if (btn.dataset.c) return fn();
  const t = btn.textContent;
  btn.dataset.c = "1"; btn.textContent = pergunta;
  setTimeout(() => { if (btn.isConnected) { delete btn.dataset.c; btn.textContent = t; } }, 3000);
}
function aviso(btn, txt, ms = 1800) {
  const t = btn.dataset.t || (btn.dataset.t = btn.textContent);
  btn.textContent = txt;
  setTimeout(() => { if (btn.dataset.t === t) btn.textContent = t; }, ms); // não desfaz um rótulo trocado nesse meio-tempo
}
async function copiar(txt, btn) {
  try { await navigator.clipboard.writeText(txt); aviso(btn, "Copiado ✓"); }
  catch (e) { aviso(btn, "Não foi possível copiar"); }
}
const msg = (el, txt, ok = true) => { el.hidden = false; el.textContent = txt; el.style.color = ok ? "" : "var(--warn)"; };

// ---------- Abas ----------
let vista = ""; // aba aberta agora
function mostrar(tab) {
  if (!TABS.includes(tab)) tab = "calcular";
  vista = tab;
  document.querySelectorAll("[data-view]").forEach((v) => { v.hidden = v.dataset.view !== tab; });
  document.querySelectorAll("nav [data-tab]").forEach((b) => { if (b.dataset.tab === tab) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); });
  if (tab === "historico") drawHist();
  if (tab === "resumo") drawResumo();
  if (tab === "filamentos") drawRolos();
  if (tab === "dados") drawClientes();
}
function irPara(tab) {
  mostrar(tab);
  if (location.hash.slice(1) !== tab) location.hash = tab;
  window.scrollTo(0, 0);
}
// Sair da aba Calcular com alterações não salvas no pedido: pergunta antes (salvar, descartar ou continuar).
const saindoDaCalc = (tab) => vista === "calcular" && tab !== "calcular";
document.querySelector("nav").addEventListener("click", (e) => {
  const b = e.target.closest("[data-tab]"); if (!b) return;
  const tab = b.dataset.tab;
  if (saindoDaCalc(tab)) return perguntarSaida(() => irPara(tab));
  irPara(tab);
});
window.addEventListener("hashchange", () => {
  const tab = TABS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "calcular";
  if (tab === vista) return;
  if (saindoDaCalc(tab) && temAlteracao()) { // ex.: botão Voltar do navegador
    history.replaceState(null, "", "#calcular");
    return perguntarSaida(() => irPara(tab));
  }
  mostrar(tab);
});

// ---------- Calcular: filamentos da peça ----------
function drawFils() {
  const box = $("fils"); box.innerHTML = "";
  st.fils.forEach((f, i) => {
    const meus = st.rolos.map((r) => `<option value="r:${esc(r.id)}"${f.rolo === r.id ? " selected" : ""}>${esc(r.nome)} · ${dec(num(r.resto), 0)} g</option>`).join("");
    const gen = Object.keys(PRESETS).map((p) => `<option value="m:${p}"${!f.rolo && p === f.mat ? " selected" : ""}>${p}</option>`).join("");
    const d = document.createElement("div"); d.className = "fil";
    d.innerHTML = `<div><label>Filamento</label><select data-i="${i}" data-k="sel">${meus ? `<optgroup label="Meus rolos">${meus}</optgroup><optgroup label="Genérico">${gen}</optgroup>` : gen}</select></div>
    <div><label>Peso</label><div class="fld"><input inputmode="decimal" data-i="${i}" data-k="g"><span class="u">g</span></div></div>
    <div><label>Preço</label><div class="fld"><input inputmode="decimal" data-i="${i}" data-k="kg"><span class="u">R$/kg</span></div></div>
    <button class="del" type="button" data-del="${i}" aria-label="Remover filamento"${st.fils.length < 2 ? " disabled" : ""}>×</button>`;
    box.appendChild(d);
    d.querySelector('[data-k="g"]').value = f.g;
    d.querySelector('[data-k="kg"]').value = f.kg;
  });
}
$("fils").addEventListener("input", (e) => {
  const t = e.target, i = t.dataset.i, k = t.dataset.k; if (i === undefined) return;
  const f = st.fils[i];
  if (k === "sel") {
    const [tipo, val] = [t.value.slice(0, 1), t.value.slice(2)];
    const rolo = tipo === "r" && st.rolos.find((r) => r.id === val);
    if (rolo) { f.rolo = rolo.id; f.mat = rolo.mat; f.kg = precoKg(rolo).toFixed(2).replace(".", ","); }
    else { f.rolo = ""; f.mat = val; f.kg = precoPadrao(val); }
    drawFils();
  } else f[k] = t.value;
  render();
});
$("fils").addEventListener("click", (e) => {
  const b = e.target.closest("[data-del]"); if (!b || st.fils.length < 2) return;
  st.fils.splice(+b.dataset.del, 1); drawFils(); render();
});
$("addFil").onclick = () => { st.fils.push({ rolo: "", mat: "PLA", g: "", kg: precoPadrao("PLA") }); drawFils(); render(); };

$("pedStatus").innerHTML = opcoes(STATUS, st.pedStatus);
$("pedPago").checked = st.pedPago === true;
$("pedPago").addEventListener("change", () => { st.pedPago = $("pedPago").checked; render(); });
IDS.forEach((id) => { $(id).value = st[id] ?? ""; $(id).addEventListener("input", () => { st[id] = $(id).value; if (CFG_KEYS.includes(id)) st.cfgMod = Date.now(); render(); }); });
Object.entries(ORC).forEach(([id, k]) => { $(id).value = st.orc[k] ?? ""; $(id).addEventListener("input", () => { st.orc[k] = $(id).value; if (k === "qtd") render(); else { drawOrc(); save(); } }); });

// ---------- Calcular: importar do fatiador ----------
$("impFile").addEventListener("change", async () => {
  const file = $("impFile").files[0]; if (!file) return;
  let r;
  try {
    if (/\.3mf$/i.test(file.name)) r = await ler3mf(await file.arrayBuffer());
    else {
      // O resumo fica no começo e no fim do .gcode; não é preciso ler o arquivo inteiro.
      const pedaco = 400000;
      const txt = file.size <= pedaco * 2 ? await file.text() : (await file.slice(0, pedaco).text()) + "\n" + (await file.slice(file.size - pedaco).text());
      r = lerGcode(txt);
      if (!r.ok) r.erro = "Não encontrei peso nem tempo neste arquivo. Use o .gcode ou o .gcode.3mf exportado pelo fatiador.";
    }
  } catch (e) { r = { ok: false, erro: "Não foi possível ler o arquivo." }; }
  $("impFile").value = "";
  if (!r.ok) { msg($("impMsg"), r.erro, false); return; }
  if (r.segundos) { const min = Math.round(r.segundos / 60); st.h = String(Math.floor(min / 60)); st.m = String(min % 60); }
  if (r.fils.length) st.fils = r.fils.map((f) => ({ rolo: "", mat: f.mat, g: campo(f.g), kg: precoPadrao(f.mat) }));
  // Fora da edição de um item, a importação começa uma peça: nome, dimensões e cores vêm do arquivo.
  if (!st.itemEdit || !st.nomePeca) st.nomePeca = file.name.replace(/(\.gcode)?\.(3mf|gcode|bgcode)$/i, "");
  const dims = textoDimensoes(r.dims), cores = coresUsadas(r.fils).join(", ");
  st.dims = dims; st.cores = cores;
  carregarCampos();
  // O orçamento já fica montado e aberto com os dados do arquivo, incluindo a imagem da peça.
  const temImagem = await definirImagem(r.imagem ? new Blob([r.imagem.bytes], { type: r.imagem.tipo }) : null);
  $("orcBox").hidden = false; drawOrc();
  const peso = r.fils.reduce((t, f) => t + f.g, 0);
  const orc = dims && cores ? " Dimensões e cores foram para o orçamento; confira, porque a cor é estimada pela tonalidade."
    : cores ? " As cores foram para o orçamento (estimadas pela tonalidade); este arquivo não traz as dimensões, preencha à mão."
    : dims ? " As dimensões foram para o orçamento; preencha as cores à mão."
    : " Este arquivo não traz dimensões nem cores; preencha no orçamento.";
  const varios = (r.objetos > 1 ? ` Há ${r.objetos} objetos na placa; usei as medidas do maior.` : "") + (temImagem ? " A imagem da peça também está no orçamento." : "");
  msg($("impMsg"), `Importado de ${file.name}: ${[peso ? dec(peso) + " g" : "", r.segundos ? tempo(r.segundos / 3600) : ""].filter(Boolean).join(" e ")}. ${r.aviso || ""}${r.fils.length ? " Confira o preço por kg ou escolha o rolo." : " O arquivo não informa o peso; preencha à mão."}${orc}${varios}`);
});

// ---------- Imagem da peça para o cliente ----------
let imagem = null; // { blob (JPEG), url } — só na memória desta sessão
/**
 * Prepara a imagem para envio: fundo claro no lugar da transparência, recorte em volta da peça
 * (miniaturas do fatiador vêm com muita margem) e tamanho de até 1280 px, em JPEG.
 */
async function prepararImagem(origem) {
  const bmp = await createImageBitmap(origem);
  const esc0 = Math.min(1, 1280 / Math.max(bmp.width, bmp.height));
  const w = Math.max(1, Math.round(bmp.width * esc0)), h = Math.max(1, Math.round(bmp.height * esc0));
  const c0 = document.createElement("canvas"); c0.width = w; c0.height = h;
  const x0 = c0.getContext("2d", { willReadFrequently: true }); x0.drawImage(bmp, 0, 0, w, h);
  // Área que não é transparente.
  const d = x0.getImageData(0, 0, w, h).data;
  let x1 = w, y1 = h, x2 = -1, y2 = -1, transparente = false;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    if (d[(y * w + x) * 4 + 3] > 8) { if (x < x1) x1 = x; if (x > x2) x2 = x; if (y < y1) y1 = y; if (y > y2) y2 = y; } else transparente = true;
  }
  const out = document.createElement("canvas"), o = out.getContext("2d");
  if (transparente && x2 >= 0) {
    // Miniatura com fundo transparente: quadrado em volta da peça, com 12% de margem.
    const lado = Math.max(x2 - x1 + 1, y2 - y1 + 1) * 1.24, cx = (x1 + x2 + 1) / 2, cy = (y1 + y2 + 1) / 2;
    const tam = Math.round(Math.min(1280, Math.max(640, lado))), k = tam / lado;
    out.width = out.height = tam;
    o.fillStyle = "#f8f3ef"; o.fillRect(0, 0, tam, tam); o.imageSmoothingQuality = "high";
    o.drawImage(c0, (lado / 2 - cx) * k, (lado / 2 - cy) * k, w * k, h * k);
  } else {
    out.width = w; out.height = h;
    o.fillStyle = "#f8f3ef"; o.fillRect(0, 0, w, h); o.drawImage(c0, 0, 0);
  }
  const blob = await new Promise((ok) => out.toBlob(ok, "image/jpeg", 0.9));
  if (!blob) throw new Error("imagem inválida");
  return blob;
}
// Imagens: `imagem` é a da peça da tela; `imagens` guarda as dos itens já no pedido (por id do item).
const imagens = {};
async function definirImagem(origem) {
  if (imagem) URL.revokeObjectURL(imagem.url);
  imagem = null;
  if (origem) { try { const blob = await prepararImagem(origem); imagem = { blob, url: URL.createObjectURL(blob) }; } catch (e) { imagem = null; } }
  drawImagem();
  return !!imagem;
}
/** Tira a imagem de um item (sem revogar o endereço quando ela vai para outro lugar). */
function soltarImagem(id, revogar = true) { const im = imagens[id]; delete imagens[id]; if (im && revogar) URL.revokeObjectURL(im.url); return im || null; }
function limparImagens() { Object.keys(imagens).forEach((id) => soltarImagem(id)); }
const nomeArquivo = (nome, k, n) => `${(String(nome || "peca").replace(/[\\/:*?"<>|]+/g, " ").trim() || "peca")}${n > 1 ? ` ${k + 1}` : ""}.jpg`;
/** Imagens das peças que estão no orçamento, na ordem dos itens. */
function imagensDoOrcamento() {
  const l = [];
  for (const p of pecasDoOrcamento()) { const im = p.tela ? imagem : imagens[p.id]; if (im) l.push({ ...im, nome: p.peca }); }
  return l.map((im, k, todas) => ({ ...im, arquivo: new File([im.blob], nomeArquivo(im.nome, k, todas.length), { type: "image/jpeg" }) }));
}
function drawImagem() {
  const l = typeof pecasDoOrcamento === "function" && last.r ? imagensDoOrcamento() : [];
  $("orcImgs").innerHTML = l.map((im) => `<figure><img src="${im.url}" alt="${esc(im.nome)}"><figcaption>${esc(im.nome)}</figcaption></figure>`).join("");
  $("imgPick").textContent = imagem ? "Trocar imagem da peça da tela" : "Escolher imagem da peça da tela";
  $("imgDel").hidden = !imagem;
  $("imgActs").hidden = !l.length;
  let podeEnviar = false;
  try { podeEnviar = l.length > 0 && !!navigator.canShare && navigator.canShare({ files: l.map((im) => im.arquivo) }); } catch (e) {}
  $("imgShare").hidden = !podeEnviar;
  $("imgShare").textContent = l.length > 1 ? "Compartilhar imagens e texto" : "Compartilhar imagem e texto";
  $("imgSave").textContent = l.length > 1 ? "Baixar imagens" : "Baixar imagem";
  $("imgCopy").hidden = !(l.length === 1 && window.ClipboardItem && navigator.clipboard && navigator.clipboard.write);
}
$("imgFile").addEventListener("change", async () => {
  const f = $("imgFile").files[0]; $("imgFile").value = ""; if (!f) return;
  if (!(await definirImagem(f))) aviso($("imgPick"), "Não consegui abrir essa imagem", 2500);
});
$("imgDel").onclick = () => definirImagem(null);
$("imgShare").onclick = async () => {
  try { await navigator.share({ files: imagensDoOrcamento().map((im) => im.arquivo), text: $("orcTxt").value }); }
  catch (e) { if (!e || e.name !== "AbortError") aviso($("imgShare"), "Não foi possível compartilhar"); }
};
$("imgSave").onclick = () => {
  imagensDoOrcamento().forEach((im, k) => setTimeout(() => {
    const a = document.createElement("a"); a.href = im.url; a.download = im.arquivo.name; document.body.appendChild(a); a.click(); a.remove();
  }, k * 400));
};
$("imgCopy").onclick = async () => {
  try {
    const [im] = imagensDoOrcamento();
    // A área de transferência só aceita PNG.
    const png = (async () => { const b = await createImageBitmap(im.blob), c = document.createElement("canvas"); c.width = b.width; c.height = b.height; c.getContext("2d").drawImage(b, 0, 0); return new Promise((ok) => c.toBlob(ok, "image/png")); })();
    await navigator.clipboard.write([new ClipboardItem({ "image/png": png })]);
    aviso($("imgCopy"), "Copiada ✓");
  } catch (e) { aviso($("imgCopy"), "Não foi possível copiar"); }
};

// ---------- Calcular: resultado ----------
let last = {};
function render() {
  const r = calcular(st);
  const parts = [["Filamento", r.cFil, "--c1"], ["Energia", r.cEn, "--c2"], ["Máquina (desgaste + manutenção)", r.cMaq, "--c3"], ["Mão de obra", r.cMo, "--c4"], ["Falhas + extras", r.cFalha + r.cExtra, "--c5"]];
  const manual = num(st.precoFinal) > 0;
  const taxas = r.taxa ? ` · ${brl(r.precoFinal * r.taxa)} em taxas` : "";
  $("lblPreco").textContent = manual ? "Preço final definido por você" : "Preço de venda por peça";
  $("preco").textContent = brl(r.precoFinal);
  $("precoFinal").placeholder = r.preco.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  $("usarSug").disabled = !manual;
  $("lucroTxt").textContent = manual
    ? `${r.lucroFinal >= 0 ? "Lucro" : "Prejuízo"} de ${brl(Math.abs(r.lucroFinal))} por peça (${dec(r.margemFinal, 0)}% sobre o custo)${taxas} · sugerido ${brl(r.preco)}`
    : (r.lucro > 0.005 ? `Lucro de ${brl(r.lucro)} por peça${taxas}` : "Sem margem — preço igual ao custo");
  $("custoUn").textContent = brl(r.un);
  $("bar").innerHTML = r.total ? parts.map((p) => `<i style="width:${(p[1] / r.total) * 100}%;background:var(${p[2]})"></i>`).join("") : "";
  $("tb").innerHTML = parts.map((p) => `<tr><td><span class="dot" style="background:var(${p[2]})"></span>${p[0]}</td><td>${brl(p[1])}</td></tr>`).join("") +
    `<tr class="tot"><td>Custo total${r.qtd > 1 ? ` (${r.qtd} peças)` : ""}</td><td>${brl(r.total)}</td></tr>`;
  $("kTempo").textContent = tempo(r.horas);
  $("kPeso").textContent = dec(r.peso) + " g";
  $("kKwh").textContent = dec(r.kwh, 2) + " kWh";
  $("kHora").textContent = brl(r.maqH + (num(st.w) / 1000) * num(st.kwh));

  $("tq").innerHTML = `<tr><th>Qtd.</th><th>Por peça</th><th>Total</th><th>Desc.</th></tr>` +
    tabelaQuantidade(st).map((l) => `<tr><td>${l.n}</td><td>${brl(l.preco)}</td><td>${brl(l.total)}</td><td>${l.desconto > 0.05 ? "−" + dec(l.desconto, 0) + "%" : "—"}</td></tr>`).join("");

  // Pedido: quantidade, preço e custo por peça para essa quantidade.
  const pecas = Math.max(1, Math.round(num(st.orc.qtd)) || r.qtd);
  const lote = precoLote(st, pecas);
  const ped = { pecas, preco: manual ? r.precoFinal : lote.preco, un: lote.un, fator: pecas / r.qtd };
  $("orcQtd").placeholder = String(r.qtd);

  const usoPedido = st.fils.map((f) => ({ rolo: f.rolo, g: num(f.g) * ped.fator }));
  const falta = faltaEstoque(st.rolos, usoPedido);
  $("faltaTxt").hidden = !falta.length;
  $("faltaTxt").textContent = falta.map((f) => `${f.nome}: o pedido usa ${dec(f.precisa, 0)} g e restam ${dec(f.resto, 0)} g.`).join(" ");
  // Editando um pedido salvo: salvar atualiza o mesmo pedido e não desconta estoque de novo.
  const emEdicao = st.hist.find((h) => h.id === st.editando);
  $("salvar").textContent = emEdicao ? "Salvar alterações" : "Salvar pedido";
  $("editBox").hidden = !emEdicao;
  if (emEdicao) $("editBox").textContent = `Editando o pedido “${emEdicao.nome}”. Salvar atualiza esse pedido; para começar outro, toque em “Novo pedido”.${emEdicao.consumido ? " O filamento deste pedido já foi descontado dos rolos e não será descontado de novo." : ""}`;
  // Peça da tela: nova (ainda fora do pedido) ou um item aberto para edição.
  const itemAberto = st.pedItens.find((i) => i.id === st.itemEdit);
  $("itemTit").textContent = itemAberto ? `Editando o item “${itemAberto.nome}”` : st.pedItens.length ? "Próxima peça" : "Peça da tela";
  $("addItem").textContent = itemAberto ? "Atualizar item" : "+ Adicionar ao pedido";
  $("addItem").disabled = !itemAberto && pecaVazia();
  $("itemCancel").hidden = !itemAberto;
  $("cliNovoBox").hidden = st.cli !== "novo";
  // Pagamento só a partir de Aprovado: em Orçado a caixa fica travada (a menos que precise ser desmarcada).
  $("pedPago").disabled = st.pedStatus === "orcado" && st.pedPago !== true;

  last = { parts, r, manual, ped };
  drawItens();
  drawOrc();
  save();
}

$("usarSug").onclick = () => { st.precoFinal = ""; $("precoFinal").value = ""; render(); };
$("copy").onclick = () => {
  const { parts, r, manual } = last;
  copiar([`Liga Lab — impressão 3D: ${dec(r.peso)} g, ${tempo(r.horas)}, ${r.qtd} peça(s)`,
    ...parts.map((p) => `${p[0]}: ${brl(p[1])}`), `Custo total: ${brl(r.total)}`, `Custo por peça: ${brl(r.un)}`,
    `Preço de venda por peça: ${brl(r.precoFinal)}${manual ? ` (definido manualmente; sugerido ${brl(r.preco)})` : ""}`].join("\n"), $("copy"));
};
// ---------- Alterações não salvas no pedido da tela ----------
// Retrato do que foi salvo (ou aberto, ou começado do zero) por último. Ajustes gerais
// (impressora, energia, taxa…) ficam de fora: mudar um deles não é mexer no pedido.
const CAMPOS_PECA = PECA_KEYS.filter((k) => !CFG_KEYS.includes(k));
const fotoPeca = () => JSON.stringify([CAMPOS_PECA.map((k) => st[k] ?? ""), st.cli, st.cli === "novo" ? st.cliNovo : "", st.pedStatus, st.pedPago === true, st.orc.qtd || "", st.pedItens, st.itemEdit, st.totalManual]);
const marcarSalvo = () => { st.base = fotoPeca(); save(); };
const temAlteracao = () => st.base !== fotoPeca();

// ---------- Aviso antes de perder o pedido da tela ----------
// Aparece ao sair da aba Calcular, começar um novo pedido ou abrir outro com alterações não salvas.
let aoSair = null;
function perguntarSaida(depois) {
  if (!temAlteracao()) return depois();
  aoSair = depois;
  const n = st.pedItens.length;
  $("sairTxt").textContent = n > 1 ? `Este pedido tem ${n} itens e alterações que ainda não foram salvas.`
    : n === 1 ? "Este pedido tem alterações que ainda não foram salvas."
    : "A peça da tela ainda não foi salva em nenhum pedido.";
  $("sairBox").hidden = false;
}
function fecharSaida() { $("sairBox").hidden = true; const f = aoSair; aoSair = null; return f || (() => {}); }
$("sairSalvar").onclick = () => {
  const depois = fecharSaida();
  if (vista !== "calcular") irPara("calcular");
  salvarPedido();
  if (!temAlteracao()) return depois();
  // Não salvou (falta algo ou há uma pergunta, como a peça fora do pedido): fica no pedido mostrando o motivo.
  const alvo = [$("pendBox"), $("aprovBox"), $("salvarMsg")].find((el) => !el.hidden);
  if (alvo) alvo.scrollIntoView({ block: "center" });
};
$("sairDescartar").onclick = () => { const depois = fecharSaida(); limparPeca(); depois(); };
$("sairVoltar").onclick = () => fecharSaida();
$("sairBox").addEventListener("click", (e) => { if (e.target === $("sairBox")) fecharSaida(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("sairBox").hidden) fecharSaida(); });

["reset", "novoTopo", "novoPedidos"].forEach((id) => {
  $(id).onclick = () => perguntarSaida(() => { limparPeca(); if (id === "novoPedidos") irPara("calcular"); else window.scrollTo(0, 0); });
});

/** Limpa só a peça da tela (para calcular a próxima), aplicando os padrões; o pedido continua. */
function limparItem() {
  ["h", "m", "extra"].forEach((id) => { st[id] = "0"; });
  st.mo = st.padrao.mo; st.lucro = st.padrao.lucro;
  st.qtd = "1"; st.precoFinal = ""; st.nomePeca = ""; st.dims = ""; st.cores = ""; st.orc.qtd = ""; st.itemEdit = "";
  st.fils = [{ rolo: "", mat: "PLA", g: "", kg: precoPadrao("PLA") }];
  $("impMsg").hidden = true;
  definirImagem(null);
  carregarCampos();
}
// Novo pedido: limpa a peça e o pedido e aplica os padrões (margem, tempo de trabalho e preço do PLA).
function limparPeca() {
  st.pedStatus = "orcado"; st.pedPago = false; st.cli = ""; st.editando = "";
  st.pedItens = []; st.totalManual = ""; st.totalItens = "";
  limparImagens();
  $("salvarMsg").hidden = $("itemMsg").hidden = true; fecharPaineis();
  limparItem();
  marcarSalvo();
}
// Padrões para novos pedidos.
const PD = { pdLucro: ["lucro"], pdMo: ["mo"], pdPLA: ["precos", "PLA"], pdPETG: ["precos", "PETG"], pdASA: ["precos", "ASA"], pdTPU: ["precos", "TPU"], pdOutro: ["precos", "Outro"] };
const pdValor = (c) => (c.length === 1 ? st.padrao[c[0]] : st.padrao[c[0]][c[1]]);
Object.entries(PD).forEach(([id, c]) => {
  $(id).value = pdValor(c) ?? "";
  $(id).addEventListener("input", () => { if (c.length === 1) st.padrao[c[0]] = $(id).value; else st.padrao[c[0]][c[1]] = $(id).value; st.cfgMod = Date.now(); save(); });
});
function carregarCampos() {
  IDS.forEach((id) => { $(id).value = st[id] ?? ""; });
  $("pedPago").checked = st.pedPago === true;
  $("totalPed").value = st.totalManual || "";
  Object.entries(PD).forEach(([id, c]) => { $(id).value = pdValor(c) ?? ""; });
  Object.entries(ORC).forEach(([id, k]) => { $(id).value = st.orc[k] ?? ""; });
  drawCliSel(); drawFils(); render();
}

// ---------- Cliente do pedido ----------
function drawCliSel() {
  $("cliSel").innerHTML = opcoes([["", "Sem cliente"], ...st.clientes.map((c) => [c.id, c.nome]), ["novo", "+ Novo cliente…"]], st.cli);
}
$("cliSel").addEventListener("input", () => { st.cli = $("cliSel").value; render(); if (st.cli === "novo") $("cliNovo").focus(); });
const nomeCliente = () => (st.cli === "novo" ? st.cliNovo.trim() : (st.clientes.find((c) => c.id === st.cli) || {}).nome || "");

// ---------- Itens do pedido ----------
/** A peça da tela está vazia (sem filamento nem tempo)? */
const pecaVazia = () => !st.fils.some((f) => num(f.g) > 0) && !(num(st.h) > 0) && !(num(st.m) > 0);
/** A peça da tela foi calculada e ainda não está no pedido. */
const pecaPendente = () => !st.itemEdit && !pecaVazia();
/** Item montado com a peça da tela, a quantidade e o preço por peça calculados agora. */
const itemDaTela = (id, extra = {}) => novoItem(st, last.r, { id, vendidas: last.ped.pecas, preco: last.ped.preco, un: last.ped.un, ...extra });
/** Status que vale para a aprovação dos itens: o do pedido salvo (a aprovação só é pedida ao sair de Orçado). */
const statusSalvo = () => { const p = st.hist.find((h) => h.id === st.editando); return p ? statusDe(p) : "orcado"; };
/** Itens que contam no pedido da tela: em Orçado todos, depois só os aprovados. */
const contadosTela = () => itensContados({ status: st.pedStatus, itens: st.pedItens });
/** Grava a peça da tela no item aberto (mantendo aprovação e peças refeitas). */
function gravarItemAberto() {
  const i = st.pedItens.findIndex((x) => x.id === st.itemEdit); if (i < 0) return false;
  const ant = st.pedItens[i];
  st.pedItens[i] = itemDaTela(ant.id, { aprovado: ant.aprovado, refeitas: ant.refeitas, custoExtra: ant.custoExtra });
  if (imagem) { soltarImagem(ant.id); imagens[ant.id] = imagem; } else soltarImagem(ant.id);
  imagem = null;
  return true;
}
/** Adiciona a peça da tela ao pedido (ou atualiza o item aberto) e limpa a calculadora para a próxima. */
function adicionarItem() {
  let nome;
  if (st.itemEdit) { gravarItemAberto(); nome = st.pedItens.find((x) => x.id === st.itemEdit)?.nome; }
  else {
    const novo = itemDaTela(uid()); nome = novo.nome;
    st.pedItens.push(novo);
    if (imagem) { imagens[novo.id] = imagem; imagem = null; }
  }
  limparItem();
  msg($("itemMsg"), `“${nome}” está no pedido. Calcule a próxima peça ou salve o pedido.`);
  return true;
}
$("addItem").onclick = () => { if (!st.itemEdit && pecaVazia()) return; const era = !!st.itemEdit; adicionarItem(); if (era) $("itemMsg").textContent = "Item atualizado."; };
$("itemCancel").onclick = () => { limparItem(); $("itemMsg").hidden = true; };
/** A peça da tela tem mudanças que se perderiam ao abrir outro item? */
function pecaMudou() {
  if (!st.itemEdit) return pecaPendente();
  const it = st.pedItens.find((x) => x.id === st.itemEdit); if (!it) return false;
  const agora = itemDaTela(it.id, { aprovado: it.aprovado, refeitas: it.refeitas, custoExtra: it.custoExtra });
  return JSON.stringify(agora.snap) !== JSON.stringify(it.snap) || agora.vendidas !== it.vendidas;
}
function abrirItem(id) {
  const it = st.pedItens.find((x) => x.id === id); if (!it) return;
  PECA_KEYS.forEach((k) => { if (it.snap && it.snap[k] !== undefined && !CFG_KEYS.includes(k)) st[k] = clone(it.snap[k]); });
  st.orc.qtd = String(it.vendidas || ""); st.itemEdit = it.id;
  if (imagem) URL.revokeObjectURL(imagem.url);
  imagem = soltarImagem(it.id, false); // a imagem volta para a peça da tela enquanto o item está aberto
  if (imagem) imagens[it.id] = imagem; // e continua no orçamento
  $("itemMsg").hidden = true;
  normalizar(); carregarCampos();
  $("itemTit").scrollIntoView({ block: "start", behavior: "smooth" });
}
function drawItens() {
  const r = last.r; if (!r) return;
  const aprovar = statusSalvo() !== "orcado" && st.pedStatus !== "orcado"; // depois de aprovado, dá para mudar a aprovação
  const tela = itemDaTela("tela");
  $("itensTit").textContent = st.pedItens.length ? `Itens do pedido (${st.pedItens.length})` : "Itens do pedido";
  const linhas = st.pedItens.map((i) => {
    const v = i.id === st.itemEdit ? tela : i, off = aprovar && i.aprovado === false;
    return `<div class="itl${off ? " off" : ""}${i.id === st.itemEdit ? " on" : ""}">
      <div class="ihead"><b>${esc(v.nome)}</b><span>${brl(num(v.preco) * num(v.vendidas))}</span></div>
      <div class="sub">${num(v.vendidas)} un × ${brl(num(v.preco))}${v.snap.dims ? ` · ${esc(v.snap.dims)}` : ""}${v.snap.cores ? ` · ${esc(v.snap.cores)}` : ""}${i.id === st.itemEdit ? " · aberto na calculadora" : ""}${off ? " · não aprovado" : ""}</div>
      ${aprovar ? `<label class="chk" style="margin-top:4px"><input type="checkbox" data-iaprov="${esc(i.id)}"${i.aprovado !== false ? " checked" : ""}> Aprovado</label>` : ""}
      <div class="acts">${i.id === st.itemEdit ? "" : `<button type="button" data-iedit="${esc(i.id)}">Editar</button>`}<button type="button" data-idel="${esc(i.id)}">Remover</button></div>
    </div>`;
  });
  $("itensList").innerHTML = linhas.length ? linhas.join("") + `<p class="sub" style="margin:8px 0 0">Soma dos itens${aprovar ? " aprovados" : ""}: <b>${brl(somaTela())}</b></p>`
    : `<p class="hint" style="margin:0">Nenhuma peça no pedido ainda. Calcule uma peça acima e toque em “Adicionar ao pedido”; repita para cada peça.</p>`;
  $("totalPed").placeholder = st.pedItens.length ? somaTela().toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "";
  const tm = totalManualDe({ status: st.pedStatus, itens: st.pedItens, totalManual: st.totalManual, totalItens: st.totalItens });
  $("totalAviso").hidden = !tm.invalido;
  if (tm.invalido) $("totalAviso").textContent = `O total definido à mão foi para outro conjunto de itens (a aprovação ou a lista mudou). Vale a soma dos itens, ${brl(somaTela())}, até você definir o total de novo.`;
}
/** Soma dos itens que contam, usando a peça da tela para o item aberto. */
function somaTela() {
  const tela = st.itemEdit ? itemDaTela(st.itemEdit) : null;
  return contadosTela().reduce((t, i) => { const v = tela && i.id === st.itemEdit ? tela : i; return t + num(v.preco) * num(v.vendidas); }, 0);
}
$("itensList").addEventListener("click", (e) => {
  const ed = e.target.closest("[data-iedit]"), del = e.target.closest("[data-idel]");
  if (ed) {
    if (pecaMudou()) return confirma(ed, () => { abrirItem(ed.dataset.iedit); }, "Descartar a peça da tela?");
    return abrirItem(ed.dataset.iedit);
  }
  if (del) confirma(del, () => {
    const id = del.dataset.idel;
    st.pedItens = st.pedItens.filter((i) => i.id !== id); soltarImagem(id);
    if (st.itemEdit === id) limparItem(); else render();
  }, "Remover?");
});
$("itensList").addEventListener("change", (e) => {
  const id = e.target.dataset.iaprov; if (id === undefined) return;
  const it = st.pedItens.find((i) => i.id === id); if (!it) return;
  it.aprovado = e.target.checked; render();
});
$("totalPed").addEventListener("input", () => {
  st.totalManual = $("totalPed").value;
  st.totalItens = num(st.totalManual) > 0 ? chaveItens(contadosTela()) : "";
  render();
});

// ---------- Orçamento ----------
/** Peças do orçamento: os itens que contam (com a peça da tela no lugar do item aberto) e a peça da tela ainda não adicionada. */
function pecasDoOrcamento() {
  const tela = last.r ? itemDaTela(st.itemEdit || "tela") : null;
  const l = contadosTela().map((i) => (tela && i.id === st.itemEdit ? { ...tela, id: i.id, tela: true } : i));
  if (tela && pecaPendente()) l.push({ ...tela, tela: true });
  return l.map((i) => ({ id: i.id, tela: !!i.tela, peca: i.nome, dims: i.snap && i.snap.dims, cores: i.snap && i.snap.cores, qtd: i.vendidas, unit: i.preco }));
}
function drawOrc() {
  if (!last.ped) return;
  const pecas = pecasDoOrcamento();
  const tm = totalManualDe({ status: st.pedStatus, itens: st.pedItens, totalManual: st.totalManual, totalItens: st.totalItens });
  const total = tm.valor && !pecaPendente() ? tm.valor : 0;
  const txt = textoOrcamento({ cliente: nomeCliente(), itens: pecas, total, prazo: st.orc.prazo, validade: st.orc.validade, obs: st.orc.obs });
  $("orcTxt").value = txt;
  $("orcWa").href = "https://wa.me/?text=" + encodeURIComponent(txt);
  $("orcAviso").hidden = !(pecaPendente() && st.pedItens.length);
  if (!$("orcAviso").hidden) $("orcAviso").textContent = "O orçamento inclui a peça da tela, que ainda não foi adicionada ao pedido.";
  drawImagem();
}
$("abrirOrc").onclick = () => { const b = $("orcBox"); b.hidden = !b.hidden; if (!b.hidden) { drawOrc(); b.scrollIntoView({ block: "nearest", behavior: "smooth" }); } };
$("orcCopy").onclick = () => copiar($("orcTxt").value, $("orcCopy"));

// ---------- Pedidos (histórico) ----------
/** Desconta dos rolos o filamento de um pedido Pronto ou Entregue — uma única vez por pedido. */
function consumir(p) {
  const res = consumirEstoque(st.rolos, p);
  if (!res.consumiu) return false;
  const antes = Object.fromEntries(st.rolos.map((x) => [x.id, x.resto]));
  st.rolos = res.rolos;
  let mexeu = false;
  st.rolos.forEach((x) => { if (x.resto !== antes[x.id]) { toca(x); mexeu = true; } });
  p.consumido = true; toca(p);
  return mexeu;
}
const AVISOS = {
  rolo: "Para virar “Pronto” ou “Entregue”, cada filamento dos itens aprovados precisa ser um rolo cadastrado (aba Rolos), porque é aí que ele é descontado.",
  pago: "Um pedido pago não volta para “Orçado”. Desmarque “Pago” antes.",
};
const filsDe = (itens) => itens.flatMap((i) => (i.snap && i.snap.fils) || []);
function fecharPaineis() { $("pendBox").hidden = $("aprovBox").hidden = true; }
/** Painel de aprovação: uma caixa por item, marcada conforme a aprovação atual. */
function caixasAprovacao(itens, attr) {
  return itens.map((i) => `<label class="chk"><input type="checkbox" ${attr}="${esc(i.id)}"${i.aprovado !== false ? " checked" : ""}> ${esc(i.nome)} · ${num(i.vendidas)} un × ${brl(num(i.preco))}</label>`).join("");
}

/**
 * Salvar o pedido, em etapas: peça da tela fora do pedido (pergunta) → aprovação dos itens ao sair de
 * Orçado (pergunta) → regras (rolos cadastrados, pago) → grava e desconta o estoque se já estiver Pronto.
 */
function salvarPedido(opc = {}) {
  fecharPaineis(); $("salvarMsg").hidden = true;
  if (pecaPendente() && !opc.peca) { $("pendSem").hidden = !st.pedItens.length; $("pendBox").hidden = false; return; }
  if (opc.peca === "add") adicionarItem();
  if (st.itemEdit) gravarItemAberto();
  if (!st.pedItens.length) { msg($("salvarMsg"), "Adicione ao menos uma peça ao pedido antes de salvar.", false); return; }
  if (st.pedItens.length === 1) st.pedItens[0].aprovado = true;
  const saindo = statusSalvo() === "orcado" && st.pedStatus !== "orcado";
  if (saindo && st.pedItens.length > 1 && !opc.aprovados) {
    $("aprovList").innerHTML = caixasAprovacao(st.pedItens, "data-ap");
    $("aprovBox").hidden = false; return;
  }
  if (opc.aprovados) st.pedItens.forEach((i) => { i.aprovado = opc.aprovados.includes(i.id); });
  const contados = contadosTela();
  if (!contados.length) { msg($("salvarMsg"), "Marque ao menos um item como aprovado. O pedido não foi salvo.", false); return; }
  const motivo = verificarSituacao({ para: st.pedStatus, fils: filsDe(contados), rolos: st.rolos, pago: st.pedPago === true });
  if (motivo) {
    msg($("salvarMsg"), `${AVISOS[motivo]}${motivo === "rolo" ? " Abra o item em “Editar”, escolha o rolo em “Filamento” e salve, ou deixe o pedido em “Aprovado” ou “Em produção”." : ""} O pedido não foi salvo.`, false);
    render(); return;
  }
  if (st.cli === "novo") {
    if (st.cliNovo.trim()) { const c = toca(novoCliente({ nome: st.cliNovo }, uid())); st.clientes.push(c); st.cli = c.id; }
    else st.cli = "";
    st.cliNovo = ""; $("cliNovo").value = ""; drawCliSel();
  }
  const agora = new Date(), i = st.hist.findIndex((h) => h.id === st.editando), antigo = st.hist[i];
  const dados = { cliente: st.cli, clienteNome: nomeCliente(), status: st.pedStatus, pago: !!st.pedPago, itens: clone(st.pedItens), totalManual: st.totalManual, totalItens: st.totalItens };
  let pedido;
  if (antigo) {
    // Edição: atualiza o mesmo pedido, mantendo a data de criação e a marca de estoque já descontado.
    pedido = st.hist[i] = toca(montarPedido({ ...dados, id: antigo.id, data: antigo.data, dia: antigo.dia, consumido: antigo.consumido === true }));
  } else {
    pedido = toca(montarPedido({ ...dados, id: uid(), data: agora.toISOString(), dia: ymd(agora) }));
    st.hist.unshift(pedido);
    st.editando = pedido.id; // salvar de novo atualiza este pedido em vez de criar outro
  }
  const baixou = consumir(pedido);
  if (baixou) drawFils();
  render();
  marcarSalvo();
  if (pecaPendente()) { st.base = "peça da tela fora do pedido"; save(); } // salvo sem a peça da tela: ela ainda conta como alteração
  msg($("salvarMsg"), (antigo ? "Alterações salvas ✓" : "Pedido salvo ✓") + (baixou ? " Filamento descontado dos rolos." : ""));
}
$("salvar").onclick = () => salvarPedido();
$("pendAdd").onclick = () => salvarPedido({ peca: "add" });
$("pendSem").onclick = () => salvarPedido({ peca: "sem" });
$("pendCancel").onclick = $("aprovCancel").onclick = () => fecharPaineis();
$("aprovOk").onclick = () => {
  const ids = [...document.querySelectorAll("#aprovList [data-ap]")].filter((c) => c.checked).map((c) => c.dataset.ap);
  if (!ids.length) { aviso($("aprovOk"), "Marque ao menos um item"); return; }
  salvarPedido({ peca: "sem", aprovados: ids });
};

// Busca por cliente ou peça e abas por situação (Todos, uma por situação e "A receber").
const filtro = { texto: "", aba: "" };
const ABAS = [["", "Todos"], ["orcado", "Orçados"], ["aprovado", "Aprovados"], ["producao", "Em produção"], ["pronto", "Prontos"], ["entregue", "Entregues"], ["receber", "A receber"]];
let bloqueado = {}; // { id, motivo } do pedido cuja mudança de situação acabou de ser recusada
let refazendo = ""; // id do pedido com o painel "Refazer peça" aberto
$("fTexto").addEventListener("input", () => { filtro.texto = $("fTexto").value; drawHistList(); });
$("histAbas").innerHTML = ABAS.map(([v, t]) => `<button type="button" role="tab" data-aba="${v}">${t}</button>`).join("");
$("histAbas").addEventListener("click", (e) => {
  const b = e.target.closest("[data-aba]"); if (!b) return;
  filtro.aba = b.dataset.aba; drawHistList();
});
function drawHist() {
  bloqueado = {}; refazendo = ""; aprovando = {};
  filtro.aba = ""; // a aba Pedidos sempre abre em "Todos"
  drawHistList();
}
let aprovando = {}; // { id, para } do pedido que está saindo de Orçado e precisa da aprovação dos itens
function drawHistList() {
  const receber = filtro.aba === "receber";
  let lista = filtrarHistorico(st.hist, { texto: filtro.texto, status: receber ? "" : filtro.aba, pago: receber ? "nao" : "" });
  if (receber) lista = lista.filter(vendido); // a receber: aprovados em diante e ainda não pagos
  const soma = lista.reduce((t, e) => t + valoresPedido(e).receita, 0);
  document.querySelectorAll("#histAbas [data-aba]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.aba === filtro.aba)));
  $("histTit").textContent = `Pedidos (${st.hist.length})`;
  $("histSoma").textContent = st.hist.length ? `${lista.length} pedido(s) · ${brl(soma)}${receber ? " a receber" : " no total"}` : "";
  $("histList").innerHTML = lista.length ? lista.map((e) => {
    const v = valoresPedido(e), itens = itensDe(e), orcado = statusDe(e) === "orcado";
    // Em destaque, o nome da cliente; sem cliente, o nome da peça (ou "N itens").
    const titulo = e.clienteNome || (itens.length === 1 ? itens[0].nome : `${itens.length} itens`);
    const linhasItens = itens.map((i) => {
      const fora = !orcado && i.aprovado === false;
      return `<div class="pec${fora ? " fora" : ""}"><b>${esc(i.nome)}</b> <span>· ${num(i.vendidas) || 1} un × ${brl(num(i.preco))}${fora ? " · não aprovado" : ""}${num(i.refeitas) ? ` · ${Math.round(num(i.refeitas))} refeita(s)${num(i.custoExtra) ? ` (−${brl(num(i.custoExtra))} no lucro)` : ""}` : ""}</span></div>`;
    }).join("");
    const refazer = e.id === refazendo ? `<div class="painel">
      ${itens.length > 1 ? `<label>Item refeito</label><select data-ri>${opcoes(itensContados(e).map((i) => [i.id, i.nome]), "")}</select>` : ""}
      <div class="row one" style="margin:10px 0 0"><div><label>Peças refeitas (defeito, reimpressão)</label><div class="fld"><input inputmode="numeric" data-rq value="1"><span class="u">un</span></div></div></div>
      <p class="hint" style="margin:0">Desconta dos rolos o filamento dessas peças. O custo por peça do item escolhido sai do lucro só se você quiser: reduzir o lucro deste pedido?</p>
      <div class="acts"><button type="button" class="pri" data-rfaz="lucro">Descontar e reduzir o lucro</button><button type="button" data-rfaz="estoque">Descontar só do estoque</button><button type="button" data-rfaz="cancelar">Cancelar</button></div></div>` : "";
    const aprov = e.id === aprovando.id ? `<div class="painel"><p class="warn" style="margin:0">Quais itens foram aprovados pelo cliente?</p>${caixasAprovacao(itens, "data-lap")}
      <div class="acts"><button type="button" class="pri" data-lapok>Confirmar</button><button type="button" data-lapcancel>Cancelar</button></div></div>` : "";
    return `<div class="item">
    <div class="ihead"><b class="cliente">${esc(titulo)}</b><span>${brl(v.receita)}</span></div>
    ${linhasItens}
    <div class="sub" style="margin-top:6px">${diaBr(e)} · ${v.pecas} peça(s) · lucro ${brl(v.lucro)} · ${dec(v.filamento)} g de filamento</div>
    ${v.manual ? `<div class="sub">Total definido à mão (soma dos itens: ${brl(v.soma)})</div>` : ""}
    ${v.totalInvalido ? `<p class="warn" style="margin:6px 0 0">O total definido à mão não vale mais, porque os itens aprovados mudaram; usando a soma. Edite o pedido para definir de novo.</p>` : ""}
    ${e.id === bloqueado.id ? `<p class="warn" style="margin:6px 0 0">${AVISOS[bloqueado.motivo]}${bloqueado.motivo === "rolo" ? " Toque em “Editar”, escolha os rolos e salve." : ""}</p>` : ""}
    <div class="sub">${orcado ? "Orçamento" : pagoDe(e) ? "Pago" : "A receber"}${e.consumido ? " · filamento descontado dos rolos" : ""}</div>
    <div class="rrow"><div><label>Situação</label><select data-status="${esc(e.id)}">${opcoes(STATUS, e.id === aprovando.id ? aprovando.para : statusDe(e))}</select></div>
    <button type="button" data-abrir="${esc(e.id)}">Editar</button></div>
    ${aprov}
    <label class="chk"${orcado ? ' style="opacity:.5"' : ""}><input type="checkbox" data-pago="${esc(e.id)}"${pagoDe(e) ? " checked" : ""}${orcado ? " disabled" : ""}> Pago${orcado ? " (a partir de Aprovado)" : ""}</label>
    ${refazer}
    <div class="acts"><button type="button" data-dup="${esc(e.id)}">Duplicar</button>${e.consumido ? `<button type="button" data-refazer="${esc(e.id)}">Refazer peça</button>` : ""}<button type="button" data-excluir="${esc(e.id)}">Excluir</button></div>
  </div>`;
  }).join("") : `<p class="hint" style="margin:0">${st.hist.length ? (filtro.texto ? "Nenhum pedido encontrado nesta aba." : "Nenhum pedido nesta aba.") : "Nenhum pedido salvo ainda. Na aba Calcular, adicione as peças ao pedido e toque em “Salvar pedido”."}</p>`;
}
/** Muda a situação de um pedido da lista, conferindo as regras; `aprovados` vem do painel de aprovação. */
function mudarSituacao(it, para, aprovados) {
  const itens = itensDe(it).map((i) => ({ ...i, aprovado: aprovados ? aprovados.includes(i.id) : i.aprovado !== false }));
  if (itens.length === 1) itens[0].aprovado = true;
  const contados = itensContados({ status: para, itens });
  if (!contados.length) { aviso(document.querySelector("[data-lapok]") || $("histTit"), "Marque ao menos um item"); return; }
  const motivo = verificarSituacao({ para, fils: filsDe(contados), rolos: st.rolos, pago: pagoDe(it) });
  aprovando = {};
  if (motivo) { bloqueado = { id: it.id, motivo }; drawHistList(); return; } // redesenhar devolve a situação anterior ao campo
  bloqueado = {};
  it.itens = itens; it.status = para; toca(it);
  if (st.editando === it.id) {
    st.pedStatus = it.status; $("pedStatus").value = it.status;
    st.pedItens = st.pedItens.map((i) => ({ ...i, aprovado: (itens.find((x) => x.id === i.id) || i).aprovado }));
  }
  // Passou a Pronto ou Entregue: desconta o filamento dos rolos, se ainda não tinha descontado.
  if (consumir(it)) drawFils();
  render(); drawHistList();
}
$("histList").addEventListener("change", (e) => {
  const idPago = e.target.dataset.pago;
  if (idPago !== undefined) {
    const p = st.hist.find((h) => h.id === idPago); if (!p) return;
    if (statusDe(p) === "orcado") { drawHistList(); return; } // Orçado nunca está pago
    p.pago = e.target.checked; toca(p);
    if (st.editando === p.id) { st.pedPago = p.pago; $("pedPago").checked = p.pago; }
    save(); drawHistList(); return;
  }
  const id = e.target.dataset.status; if (id === undefined) return;
  const it = st.hist.find((h) => h.id === id); if (!it) return;
  const para = e.target.value;
  // Saindo de Orçado com mais de um item: pergunta quais foram aprovados antes de mudar.
  if (statusDe(it) === "orcado" && para !== "orcado" && itensDe(it).length > 1) { aprovando = { id: it.id, para }; bloqueado = {}; drawHistList(); return; }
  aprovando = {};
  mudarSituacao(it, para);
});
$("histList").addEventListener("click", (e) => {
  const a = e.target.closest("[data-abrir]"), x = e.target.closest("[data-excluir]"), d = e.target.closest("[data-dup]");
  const rf = e.target.closest("[data-refazer]"), faz = e.target.closest("[data-rfaz]");
  if (e.target.closest("[data-lapcancel]")) { aprovando = {}; drawHistList(); return; }
  if (e.target.closest("[data-lapok]")) {
    const it = st.hist.find((h) => h.id === aprovando.id); if (!it) return;
    const ids = [...e.target.closest(".item").querySelectorAll("[data-lap]")].filter((c) => c.checked).map((c) => c.dataset.lap);
    if (!ids.length) { aviso(e.target.closest("[data-lapok]"), "Marque ao menos um item"); return; }
    mudarSituacao(it, aprovando.para, ids); return;
  }
  if (rf) { refazendo = refazendo === rf.dataset.refazer ? "" : rf.dataset.refazer; drawHistList(); return; }
  if (faz) {
    // Peça refeita: desconta o filamento de novo; reduzir o lucro só se a pessoa escolher.
    const i = st.hist.findIndex((h) => h.id === refazendo), caixa = faz.closest(".item");
    const campo0 = caixa.querySelector("[data-rq]"), sel = caixa.querySelector("[data-ri]");
    if (faz.dataset.rfaz !== "cancelar" && i >= 0) {
      const res = reimprimir(st.rolos, st.hist[i], campo0 ? campo0.value : 1, faz.dataset.rfaz === "lucro", sel ? sel.value : undefined);
      if (!res) { campo0.focus(); return; }
      const antes = Object.fromEntries(st.rolos.map((r) => [r.id, r.resto]));
      st.rolos = res.rolos; st.rolos.forEach((r) => { if (r.resto !== antes[r.id]) toca(r); });
      st.hist[i] = toca(res.pedido);
      drawFils(); render();
    }
    refazendo = ""; drawHistList(); return;
  }
  if (d) {
    // Duplicar: novo pedido como orçamento, com todos os itens e o preço sugerido recalculado pelos valores de hoje.
    const it = st.hist.find((h) => h.id === d.dataset.dup); if (!it) return;
    const itens = itensDe(it).map((i) => {
      const base = { ...st, ...atualizarPeca(i.snap, { lucro: st.padrao.lucro, precos: st.padrao.precos, rolos: st.rolos }) };
      const r = calcular(base), pecas = Math.max(1, Math.round(num(i.vendidas)) || r.qtd), lote = precoLote(base, pecas);
      return novoItem(base, r, { id: uid() + i.id.slice(-3), vendidas: pecas, preco: lote.preco, un: lote.un });
    });
    const agora = new Date();
    st.hist.unshift(toca(montarPedido({
      id: uid(), data: agora.toISOString(), dia: ymd(agora), status: "orcado", itens,
      cliente: st.clientes.some((c) => c.id === it.cliente) ? it.cliente : "", clienteNome: it.clienteNome,
    })));
    save(); drawHistList(); window.scrollTo(0, 0);
    return;
  }
  if (a) {
    const it = st.hist.find((h) => h.id === a.dataset.abrir); if (!it) return;
    const abrir = () => {
      const p = atualizarPedido(it);
      limparImagens(); fecharPaineis();
      st.editando = p.id; st.pedItens = clone(p.itens);
      st.totalManual = p.totalManual ? campo(p.totalManual) : ""; st.totalItens = p.totalItens || "";
      st.cli = p.cliente || ""; st.pedStatus = statusDe(p); st.pedPago = pagoDe(p);
      $("salvarMsg").hidden = $("itemMsg").hidden = true;
      if (imagem) { URL.revokeObjectURL(imagem.url); imagem = null; }
      const primeiro = st.pedItens[0];
      if (primeiro) {
        PECA_KEYS.forEach((k) => { if (primeiro.snap && primeiro.snap[k] !== undefined) st[k] = clone(primeiro.snap[k]); });
        st.orc.qtd = String(primeiro.vendidas || ""); st.itemEdit = primeiro.id; st.cfgMod = Date.now();
      }
      normalizar(); carregarCampos(); marcarSalvo(); mostrar("calcular"); location.hash = "calcular"; window.scrollTo(0, 0);
    };
    // O mesmo pedido já está na tela com alterações: volta para ele sem perder nada.
    if (temAlteracao() && st.editando === it.id) return irPara("calcular");
    // Abrir outro pedido por cima de um com alterações não salvas: pergunta antes.
    return perguntarSaida(abrir);
  }
  if (x) confirma(x, () => { st.hist = st.hist.filter((h) => h.id !== x.dataset.excluir); apaga(x.dataset.excluir); normalizar(); render(); drawHistList(); });
});

// ---------- Resumo de vendas ----------
function drawResumo() {
  const { meses, total } = resumoVendas(st.hist);
  const atual = meses.find((m) => m.mes === ymd(new Date()).slice(0, 7)) || { pedidos: 0, pecas: 0, receita: 0, lucro: 0, filamento: 0 };
  $("rsVendido").textContent = brl(atual.receita);
  $("rsSub").textContent = `${atual.pedidos} pedido(s) · ${atual.pecas} peça(s)`;
  $("rsLucro").textContent = brl(atual.lucro);
  $("rsFil").textContent = dec(atual.filamento, 0) + " g";
  $("rsReceber").textContent = brl(total.aReceber);
  $("rsTotal").textContent = brl(total.receita);
  $("rsTab").innerHTML = meses.length
    ? `<tr><th>Mês</th><th>Pedidos</th><th>Vendido</th><th>Lucro</th></tr>` +
      meses.map((m) => `<tr><td>${esc(mesBr(m.mes))}</td><td>${m.pedidos}</td><td>${brl(m.receita)}</td><td>${brl(m.lucro)}</td></tr>`).join("") +
      `<tr class="tot"><td>Total</td><td>${total.pedidos}</td><td>${brl(total.receita)}</td><td>${brl(total.lucro)}</td></tr>`
    : `<tr><td style="border:0">Nenhuma venda ainda. Um pedido entra no resumo quando passa de “Orçado” para “Aprovado” em diante.</td></tr>`;
}

// ---------- Filamentos ----------
$("rMat").innerHTML = Object.keys(PRESETS).map((p) => `<option>${p}</option>`).join("");
let roloEdit = null; // id do rolo aberto no formulário, ou null para cadastrar um novo
/** Abre um rolo no formulário para editar; sem rolo, volta ao modo de cadastro. */
function abrirRolo(r) {
  roloEdit = r ? r.id : null;
  $("rTit").textContent = r ? "Editar rolo" : "Cadastrar rolo";
  $("rAdd").textContent = r ? "Salvar alterações" : "Cadastrar";
  delete $("rAdd").dataset.t;
  $("rRestoBox").hidden = $("rCancel").hidden = !r;
  $("rNome").value = r ? r.nome : ""; $("rMat").value = r ? r.mat : "PLA";
  $("rPeso").value = r ? campo(num(r.peso)) : "1000"; $("rPreco").value = r ? num(r.preco).toFixed(2).replace(".", ",") : "";
  $("rResto").value = r ? campo(num(r.resto)) : "";
}
/** Depois de mudar um rolo: atualiza o preço das linhas da peça que usam esse rolo e redesenha. */
function roloMudou(r) {
  if (r) st.fils.forEach((f) => { if (f.rolo === r.id) { f.mat = r.mat; f.kg = precoKg(r).toFixed(2).replace(".", ","); } });
  save(); drawRolos(); drawFils(); render();
}
$("rCancel").onclick = () => abrirRolo(null);
$("rAdd").onclick = () => {
  const campos = { nome: $("rNome").value, mat: $("rMat").value, peso: $("rPeso").value, preco: $("rPreco").value };
  const i = st.rolos.findIndex((r) => r.id === roloEdit);
  if (i >= 0) {
    st.rolos[i] = toca(editarRolo(st.rolos[i], { ...campos, resto: $("rResto").value }));
    const r = st.rolos[i];
    abrirRolo(null); roloMudou(r);
    aviso($("rAdd"), "Alterações salvas ✓");
    return;
  }
  if (!$("rNome").value.trim() && !num($("rPreco").value)) { aviso($("rAdd"), "Preencha nome e preço"); return; }
  st.rolos.push(toca(novoRolo(campos, uid())));
  abrirRolo(null); roloMudou(null);
  aviso($("rAdd"), "Cadastrado ✓");
};
function drawRolos() {
  $("roloList").innerHTML = st.rolos.length ? st.rolos.map((r) => {
    const pct = num(r.peso) ? Math.min(100, (num(r.resto) / num(r.peso)) * 100) : 0, baixo = estoqueBaixo(r);
    return `<div class="item">
    <div class="ihead"><b>${esc(r.nome)}${baixo ? `<span class="pill">Acabando</span>` : ""}</b><span>${brl(precoKg(r))}/kg</span></div>
    <div class="stock${baixo ? " low" : ""}"><i style="width:${pct}%"></i></div>
    <div class="sub">${esc(r.mat)} · ${dec(num(r.resto), 0)} g de ${dec(num(r.peso), 0)} g · pago ${brl(num(r.preco))}</div>
    <div class="rrow"><div><label>Ajustar peso restante</label><div class="fld"><input inputmode="decimal" data-resto="${esc(r.id)}" value="${esc(campo(num(r.resto)))}"><span class="u">g</span></div></div>
    <button type="button" data-redit="${esc(r.id)}">Editar</button></div>
    <div class="acts"><button type="button" data-rdup="${esc(r.id)}">Duplicar</button><button type="button" data-rdel="${esc(r.id)}">Excluir</button></div>
  </div>`;
  }).join("") : `<p class="hint" style="margin:0">Nenhum rolo cadastrado. Cadastre para escolher o filamento pelo nome e acompanhar quanto resta.</p>`;
}
$("roloList").addEventListener("change", (e) => {
  const id = e.target.dataset.resto; if (id === undefined) return;
  const r = st.rolos.find((x) => x.id === id); if (!r) return;
  r.resto = num(e.target.value); toca(r); if (roloEdit === r.id) abrirRolo(r); save(); drawRolos(); drawFils(); render();
});
$("roloList").addEventListener("click", (e) => {
  const ed = e.target.closest("[data-redit]"), dup = e.target.closest("[data-rdup]");
  const irParaForm = () => { $("rNome").scrollIntoView({ block: "center", behavior: "smooth" }); $("rNome").focus({ preventScroll: true }); $("rNome").select(); };
  if (ed) { const r = st.rolos.find((x) => x.id === ed.dataset.redit); if (r) { abrirRolo(r); irParaForm(); } return; }
  if (dup) {
    // Duplicar: cria um rolo igual, cheio, e já abre para ajustar o que muda (a cor, por exemplo).
    const r = st.rolos.find((x) => x.id === dup.dataset.rdup); if (!r) return;
    const copia = toca(duplicarRolo(r, uid()));
    st.rolos.push(copia); roloMudou(null); abrirRolo(copia); irParaForm();
    return;
  }
  const b = e.target.closest("[data-rdel]"); if (!b) return;
  confirma(b, () => { if (roloEdit === b.dataset.rdel) abrirRolo(null); st.rolos = st.rolos.filter((r) => r.id !== b.dataset.rdel); apaga(b.dataset.rdel); normalizar(); save(); drawRolos(); drawFils(); render(); });
});

// ---------- Clientes ----------
$("cAdd").onclick = () => {
  if (!$("cNome").value.trim()) { aviso($("cAdd"), "Informe o nome"); return; }
  st.clientes.push(toca(novoCliente({ nome: $("cNome").value, contato: $("cContato").value }, uid())));
  $("cNome").value = ""; $("cContato").value = "";
  save(); drawClientes(); drawCliSel();
  aviso($("cAdd"), "Cadastrado ✓");
};
// ---------- Juntar pedidos da mesma cliente ----------
const rotuloStatus = (s) => (STATUS.find(([v]) => v === s) || ["", s])[1];
$("jVer").onclick = () => {
  $("jMsg").hidden = true;
  const { grupos } = juntarPorCliente(st.hist, st.clientes);
  if (!grupos.length) { $("jBox").hidden = true; msg($("jMsg"), "Nenhum pedido para juntar: cada cliente já tem um pedido só em cada situação."); return; }
  const pedidos = grupos.reduce((t, g) => t + g.ids.length, 0);
  $("jTit").textContent = `${pedidos} pedidos vão virar ${grupos.length}:`;
  $("jList").innerHTML = grupos.map((g) => `<div class="sub" style="margin-top:6px"><b style="color:var(--ink)">${esc(g.nome)}</b> · ${esc(rotuloStatus(g.status))}: ${g.ids.length} pedidos → 1 com ${g.pedido.itens.length} itens · ${brl(valoresPedido(g.pedido).receita)}</div>`).join("");
  $("jBox").hidden = false;
};
$("jCancel").onclick = () => { $("jBox").hidden = true; };
$("jOk").onclick = () => {
  const res = juntarPorCliente(st.hist, st.clientes);
  const naTela = st.editando && res.grupos.some((g) => g.ids.includes(st.editando));
  if (naTela && temAlteracao()) {
    $("jBox").hidden = true;
    msg($("jMsg"), "Um desses pedidos está aberto na aba Calcular com alterações não salvas. Salve ou descarte as alterações e tente de novo.", false);
    return;
  }
  res.grupos.forEach((g) => toca(g.pedido));
  res.removidos.forEach(apaga); // a sincronização apaga os antigos nos outros aparelhos
  st.hist = res.hist;
  if (naTela) limparPeca(); // o pedido aberto mudou: a tela começa um pedido novo
  save(); render();
  const antes = res.grupos.reduce((t, g) => t + g.ids.length, 0);
  $("jBox").hidden = true;
  msg($("jMsg"), `Pronto ✓ ${antes} pedidos viraram ${res.grupos.length}.`);
};

function drawClientes() {
  $("cliList").innerHTML = st.clientes.length ? st.clientes.map((c) => {
    const peds = st.hist.filter((h) => h.cliente === c.id), tot = peds.reduce((t, e) => t + valoresPedido(e).receita, 0);
    return `<div class="item">
    <div class="ihead"><b>${esc(c.nome)}</b><span>${brl(tot)}</span></div>
    <div class="sub">${c.contato ? esc(c.contato) + " · " : ""}${peds.length} pedido(s)</div>
    <div class="acts"><button type="button" data-cver="${esc(c.id)}">Ver pedidos</button><button type="button" data-cdel="${esc(c.id)}">Excluir</button></div>
  </div>`;
  }).join("") : `<p class="hint" style="margin:0">Nenhum cliente cadastrado. Você também pode criar o cliente na hora de salvar um pedido.</p>`;
}
$("cliList").addEventListener("click", (e) => {
  const v = e.target.closest("[data-cver]"), x = e.target.closest("[data-cdel]");
  if (v) {
    // Ver pedidos do cliente: abre Pedidos em "Todos" com a busca pelo nome dele.
    const c = st.clientes.find((x) => x.id === v.dataset.cver);
    mostrar("historico"); filtro.texto = c ? c.nome : ""; $("fTexto").value = filtro.texto; drawHistList();
    location.hash = "historico"; window.scrollTo(0, 0);
  }
  // Excluir o cliente não mexe nos pedidos dele: eles continuam com o nome que tinham.
  if (x) confirma(x, () => { st.clientes = st.clientes.filter((c) => c.id !== x.dataset.cdel); apaga(x.dataset.cdel); normalizar(); save(); drawClientes(); drawCliSel(); render(); });
});

// ---------- Backup ----------
const backupTxt = () => JSON.stringify(montarBackup(st, new Date().toISOString()), null, 2);
$("bExport").onclick = async () => {
  const nome = `ligalab-calculadora-backup-${ymd(new Date())}.json`;
  try {
    const file = new File([backupTxt()], nome, { type: "application/json" });
    // No celular, a folha de compartilhamento permite "Salvar em Arquivos"; no computador, baixa direto.
    if (matchMedia("(pointer:coarse)").matches && navigator.canShare && navigator.canShare({ files: [file] })) {
      try { await navigator.share({ files: [file], title: "Backup Liga Lab" }); msg($("bMsg"), "Backup exportado."); return; }
      catch (e) { if (e && e.name === "AbortError") return; }
    }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(file); a.download = nome;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    msg($("bMsg"), `Arquivo ${nome} gerado. Se o download não começar, use “Copiar como texto”.`);
  } catch (e) { msg($("bMsg"), "Não foi possível gerar o arquivo. Use “Copiar como texto”.", false); }
};
$("bCopy").onclick = () => copiar(backupTxt(), $("bCopy"));
$("bFile").addEventListener("change", () => { $("bImport").disabled = !$("bFile").files.length; $("iMsg").hidden = true; });
$("bImport").onclick = () => confirma($("bImport"), async () => {
  const b = $("bImport"); delete b.dataset.c; b.textContent = "Importar e substituir";
  let res;
  try { res = lerBackup(await $("bFile").files[0].text()); } catch (e) { res = { ok: false, erro: "Não foi possível ler o arquivo." }; }
  if (!res.ok) { msg($("iMsg"), res.erro, false); return; }
  Object.keys(st).forEach((k) => delete st[k]);
  Object.assign(st, clone(DEF), res.dados); st.v = 2;
  // O backup restaurado passa a valer sobre o que estiver na nuvem.
  st.apagados = {}; st.cfgMod = Date.now();
  [...st.hist, ...st.clientes, ...st.rolos].forEach(toca);
  normalizar(); save();
  carregarCampos(); marcarSalvo(); drawClientes();
  $("bFile").value = ""; b.disabled = true;
  msg($("iMsg"), `Backup importado: ${st.hist.length} pedido(s), ${st.clientes.length} cliente(s) e ${st.rolos.length} rolo(s).`);
});

// ---------- Sincronização com o Google Drive ----------
function drawNuvem(i) {
  const hora = i.ultima ? new Date(i.ultima).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
  const conta = i.email ? ` (${i.email})` : "";
  const textos = {
    desligada: "Desligada. Os dados ficam só neste aparelho.",
    sincronizando: "Sincronizando…",
    ok: `Em dia${conta}. Última sincronização: ${hora}.`,
    reconectar: `Pausada${conta}: o acesso ao Google vale por cerca de 1 hora. Toque em “Sincronizar agora” para continuar.`,
    erro: i.erro || "Não foi possível sincronizar.",
  };
  $("nvCard").hidden = !i.configurada; // sem ID do cliente OAuth, a seção nem aparece
  $("nvTxt").textContent = i.configurada ? textos[i.estado] : "A sincronização com o Google Drive ainda não foi configurada.";
  $("nvTxt").style.color = i.estado === "erro" ? "var(--warn)" : "";
  $("nvConectar").hidden = !i.configurada || i.estado !== "desligada";
  $("nvAgora").hidden = $("nvSair").hidden = !i.configurada || i.estado === "desligada";
  $("nvAgora").disabled = i.estado === "sincronizando";
  $("nvBar").hidden = !(i.configurada && (i.estado === "reconectar" || (i.estado === "erro" && i.ultima)));
  $("nvBar").textContent = i.estado === "erro" ? "Sincronização com erro — toque para tentar de novo" : "Sincronização pausada — toque para continuar";
}
nuvem = criarNuvem({
  clientId: GOOGLE_CLIENT_ID,
  obterDoc: () => documento(st),
  aplicarDoc: (doc) => {
    aplicando = true;
    try { aplicar(st, doc); normalizar(); carregarCampos(); drawHistList(); drawResumo(); drawRolos(); drawClientes(); }
    finally { aplicando = false; }
  },
  aoMudar: drawNuvem,
});
$("nvConectar").onclick = () => nuvem.conectar();
$("nvAgora").onclick = $("nvBar").onclick = () => nuvem.agora();
$("nvSair").onclick = () => confirma($("nvSair"), () => { const b = $("nvSair"); delete b.dataset.c; b.textContent = "Desconectar"; nuvem.desconectar(); });
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") nuvem.retomar(); });
window.addEventListener("online", () => nuvem.retomar());

// ---------- Início ----------
if (typeof st.base !== "string") st.base = fotoPeca(); // primeira abertura: a peça da tela conta como ponto de partida
drawImagem();
$("versao").textContent = "v" + VERSAO;
drawCliSel(); drawFils(); render(); mostrar(location.hash.slice(1));
nuvem.retomar();

if ("serviceWorker" in navigator) {
  try { navigator.serviceWorker.register("sw.js").catch(() => {}); } catch (e) {}
}
