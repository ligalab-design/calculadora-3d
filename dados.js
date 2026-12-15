// Dados do app (filamentos, estoque, histórico, orçamento e backup) — sem dependência de tela.
import { num } from "./calc.js";

/** Campos que descrevem uma peça; são os guardados no histórico e restaurados ao reabrir. */
export const PECA_KEYS = ["fils", "h", "m", "qtd", "falha", "extra", "mo", "lucro", "taxa", "arred", "precoFinal", "nomePeca", "dims", "cores"];

const copia = (o) => JSON.parse(JSON.stringify(o));
const brl = (n) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }).replace(/ /g, " ");

// ---------- Filamentos e estoque ----------

/** Preço por kg de um rolo, a partir do que foi pago e do peso do rolo cheio. */
export function precoKg(rolo) {
  return num(rolo.peso) ? (num(rolo.preco) / num(rolo.peso)) * 1000 : 0;
}

/** Cria um rolo novo, cheio. Sem nome vira "<material> sem nome"; peso padrão 1000 g. */
export function novoRolo({ nome, mat, peso, preco }, id) {
  const p = num(peso) || 1000;
  const material = mat || "PLA";
  return { id, nome: String(nome || "").trim() || `${material} sem nome`, mat: material, peso: p, preco: num(preco), resto: p };
}

/**
 * Devolve o rolo com os campos editados. Nome vazio e peso inválido mantêm o valor anterior;
 * o peso restante pode ser informado à parte (não é recalculado ao mudar o peso do rolo).
 */
export function editarRolo(rolo, { nome, mat, peso, preco, resto }) {
  const novo = { ...rolo };
  if (String(nome ?? "").trim()) novo.nome = String(nome).trim();
  if (mat) novo.mat = mat;
  if (num(peso)) novo.peso = num(peso);
  if (preco !== undefined && String(preco).trim() !== "") novo.preco = num(preco);
  if (resto !== undefined && String(resto).trim() !== "") novo.resto = num(resto);
  return novo;
}

/** Cópia de um rolo, cheia e com novo id — para cadastrar outro parecido (outra cor, por exemplo). */
export function duplicarRolo(rolo, id) {
  const { mod, ...resto } = rolo; // a marca de alteração é do novo rolo, não a do original
  return { ...resto, id, resto: num(rolo.peso) };
}

/** Gramas usados por rolo numa impressão: { idDoRolo: gramas }. */
function usoPorRolo(fils) {
  const uso = {};
  for (const f of fils || []) if (f.rolo) uso[f.rolo] = (uso[f.rolo] || 0) + num(f.g);
  return uso;
}

/**
 * Devolve uma nova lista de rolos com o peso da impressão descontado (nunca abaixo de zero).
 * `fator` multiplica o consumo: pedido de 10 peças com 2 por mesa = fator 5.
 */
export function baixarEstoque(rolos, fils, fator = 1) {
  const uso = usoPorRolo(fils);
  const f = fator > 0 ? fator : 1;
  return (rolos || []).map((r) => (uso[r.id] ? { ...r, resto: Math.max(0, num(r.resto) - uso[r.id] * f) } : { ...r }));
}

/** Rolos que não têm filamento suficiente para a impressão. */
export function faltaEstoque(rolos, fils) {
  const uso = usoPorRolo(fils);
  return (rolos || [])
    .filter((r) => uso[r.id] > num(r.resto))
    .map((r) => ({ id: r.id, nome: r.nome, precisa: uso[r.id], resto: num(r.resto) }));
}

/** Rolo acabando: menos de 15% do peso original. */
export function estoqueBaixo(rolo) {
  return num(rolo.resto) < num(rolo.peso) * 0.15;
}

// ---------- Clientes ----------

export function novoCliente({ nome, contato }, id) {
  return { id, nome: String(nome || "").trim() || "Cliente sem nome", contato: String(contato || "").trim() };
}

// ---------- Pedidos (histórico) ----------

/** Situações de um pedido, na ordem do fluxo. O pagamento é uma marca à parte (pago / não pago). */
export const STATUS = [["orcado", "Orçado"], ["aprovado", "Aprovado"], ["producao", "Em produção"], ["pronto", "Pronto"], ["entregue", "Entregue"]];
/** Situações que contam como venda (orçamento ainda não aprovado não conta, a menos que já esteja pago). */
export const VENDIDO = ["aprovado", "producao", "pronto", "entregue"];
/** Situações a partir das quais o filamento do pedido é descontado dos rolos. */
export const CONSOME = ["pronto", "entregue"];

/** Situação do pedido. Registros antigos com a situação "pago" contam como entregues. */
export const statusDe = (e) => { const s = e && e.status; return s === "pago" ? "entregue" : STATUS.some(([x]) => x === s) ? s : "orcado"; };
/**
 * O pedido está pago? Um pedido em "Orçado" nunca está pago: o pagamento só existe de Aprovado em diante.
 * Registros antigos com a situação "pago" contam como pagos.
 */
export const pagoDe = (e) => !!e && statusDe(e) !== "orcado" && (e.pago === true || (e.pago === undefined && e.status === "pago"));
/** Conta como venda: aprovado em diante. */
export const vendido = (e) => VENDIDO.includes(statusDe(e));

/** Todos os filamentos com peso são rolos cadastrados que ainda existem (e há pelo menos um). */
export function filamentosDefinidos(fils, rolos) {
  const usados = (Array.isArray(fils) ? fils : []).filter((f) => f && num(f.g) > 0);
  return usados.length > 0 && usados.every((f) => f.rolo && (rolos || []).some((r) => r.id === f.rolo));
}

/**
 * Confere se um pedido pode ficar na situação `para`. Devolve "" se pode, ou o motivo da recusa:
 * - "rolo": em "Pronto" e "Entregue" (quando o filamento é descontado), todos os filamentos
 *   precisam ser rolos cadastrados; "Aprovado" e "Em produção" não exigem;
 * - "pago": um pedido pago não volta para "Orçado" (é preciso desmarcar o pagamento antes).
 */
export function verificarSituacao({ para, fils, rolos, pago }) {
  const s = statusDe({ status: para });
  if (s === "orcado") return pago ? "pago" : "";
  if (!CONSOME.includes(s)) return "";
  return filamentosDefinidos(fils, rolos) ? "" : "rolo";
}

// ---------- Itens do pedido ----------

/** Monta um item de pedido a partir da peça calculada na tela. `r` é o resultado de calcular(st). */
export function novoItem(st, r, { id, vendidas, preco, un, aprovado, refeitas, custoExtra }) {
  const snap = {};
  for (const k of PECA_KEYS) if (st[k] !== undefined) snap[k] = copia(st[k]);
  return {
    id,
    nome: String(st.nomePeca || "").trim() || "Peça sem nome",
    qtd: r.qtd,
    vendidas: Math.max(1, Math.round(num(vendidas)) || r.qtd),
    peso: r.peso,
    horas: r.horas,
    un: un ?? r.un,
    total: r.total,
    taxa: r.taxa,
    preco: preco ?? r.precoFinal,
    aprovado: aprovado !== false,
    refeitas: Math.round(num(refeitas)) || 0,
    custoExtra: num(custoExtra),
    snap,
  };
}

/** Itens de um pedido. Um pedido antigo, de uma peça só, vira um pedido de 1 item. */
export function itensDe(e) {
  if (!e) return [];
  if (Array.isArray(e.itens)) return e.itens;
  return [{
    id: `${e.id || "p"}-1`, nome: String(e.nome || "").trim() || "Peça sem nome",
    qtd: e.qtd, vendidas: e.vendidas, peso: e.peso, horas: e.horas, un: e.un, total: e.total, taxa: e.taxa, preco: e.preco,
    aprovado: true, refeitas: Math.round(num(e.refeitas)) || 0, custoExtra: num(e.custoExtra), snap: e.snap || {},
  }];
}

/** Itens que contam no pedido: em "Orçado", todos; de Aprovado em diante, só os aprovados. */
export function itensContados(e) {
  const l = itensDe(e);
  return statusDe(e) === "orcado" ? l : l.filter((i) => i.aprovado !== false);
}

/** Identifica um conjunto de itens (para saber se o total definido à mão ainda vale). */
export const chaveItens = (itens) => (itens || []).map((i) => i.id).sort().join(",");

/**
 * Total do pedido definido à mão. Vale só para o conjunto de itens para o qual foi definido;
 * se os itens que contam mudaram (aprovação, item novo ou removido), `invalido` é true e vale a soma.
 */
export function totalManualDe(e) {
  const t = num(e && e.totalManual);
  if (!(t > 0)) return { valor: 0, invalido: false };
  const ok = String(e.totalItens || "") === chaveItens(itensContados(e));
  return { valor: ok ? t : 0, invalido: !ok };
}

/** Nome do pedido: os nomes dos itens. */
export const nomePedido = (itens) => (itens || []).map((i) => String(i.nome || "").trim() || "Peça sem nome").join(", ") || "Pedido sem itens";

/** Monta o registro de um pedido com seus itens. */
export function montarPedido({ id, data, dia, cliente, clienteNome, status, pago, consumido, itens, totalManual, totalItens }) {
  const lista = (itens || []).map((i) => ({ ...i, aprovado: i.aprovado !== false }));
  const t = num(totalManual);
  return {
    id, data,
    dia: dia || String(data || "").slice(0, 10),
    nome: nomePedido(lista),
    cliente: cliente || "",
    clienteNome: String(clienteNome || "").trim(),
    status: statusDe({ status }),
    pago: pagoDe({ status, pago }),
    consumido: consumido === true,
    itens: lista,
    totalManual: t > 0 ? t : 0,
    totalItens: t > 0 ? String(totalItens || "") : "",
  };
}

/**
 * Traz um pedido antigo para o formato atual: lista de itens, situação válida, marca de pago e de estoque descontado.
 * Pedidos de antes da marca de estoque contam como ainda não descontados: descontam ao virar Pronto.
 */
export function atualizarPedido(e) {
  const { qtd, vendidas, peso, horas, un, total, taxa, preco, snap, refeitas, custoExtra, ...resto } = e;
  const itens = itensDe(e).map((i) => ({ ...i, aprovado: i.aprovado !== false, refeitas: Math.round(num(i.refeitas)) || 0, custoExtra: num(i.custoExtra) }));
  const t = num(e.totalManual);
  return {
    ...resto,
    nome: String(e.nome || "").trim() || nomePedido(itens),
    status: statusDe(e), pago: pagoDe(e), consumido: e.consumido === true,
    itens, totalManual: t > 0 ? t : 0, totalItens: t > 0 ? String(e.totalItens || "") : "",
  };
}

const pecasDe = (i) => { const qm = Math.max(1, Math.round(num(i.qtd)) || 1); return { qm, pecas: Math.max(1, Math.round(num(i.vendidas)) || qm) }; };

/**
 * Contabiliza de novo o filamento de peças refeitas (defeito, reimpressão) de um item: desconta dos rolos o
 * filamento de `pecas` peças e registra no item. Com `reduzirLucro`, soma o custo dessas peças ao item, o que
 * diminui o lucro do pedido. Sem `itemId`, usa o primeiro item. Devolve { rolos, pedido } novos, ou null.
 */
export function reimprimir(rolos, pedido, pecas, reduzirLucro, itemId) {
  const n = Math.round(num(pecas));
  if (!pedido || !(n > 0)) return null;
  const itens = itensDe(pedido), item = itens.find((i) => i.id === itemId) || itens[0];
  if (!item) return null;
  const { qm } = pecasDe(item);
  const novo = { ...item, refeitas: (Math.round(num(item.refeitas)) || 0) + n, custoExtra: num(item.custoExtra) + (reduzirLucro ? num(item.un) * n : 0) };
  return {
    rolos: baixarEstoque(rolos, (item.snap && item.snap.fils) || [], n / qm),
    pedido: { ...atualizarPedido(pedido), itens: itens.map((i) => (i === item ? novo : { ...i })) },
  };
}

/**
 * Desconta dos rolos o filamento dos itens que contam de um pedido Pronto ou Entregue — uma única vez.
 * Devolve { rolos, consumiu }; quem chama marca o pedido como consumido quando consumiu for true.
 */
export function consumirEstoque(rolos, pedido) {
  if (!pedido || pedido.consumido || !CONSOME.includes(statusDe(pedido))) return { rolos, consumiu: false };
  let r = rolos;
  for (const i of itensContados(pedido)) { const { qm, pecas } = pecasDe(i); r = baixarEstoque(r, (i.snap && i.snap.fils) || [], pecas / qm); }
  return { rolos: r, consumiu: true };
}

const diaDe = (e) => String(e.dia || e.data || "").slice(0, 10);
const semAcento = (t) => String(t ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/**
 * Números de um pedido (só os itens que contam): peças, receita, lucro e filamento gasto (g).
 * Com total definido à mão e válido, a receita é esse total e a diferença para a soma entra no lucro.
 * Aceita registros antigos.
 */
export function valoresPedido(e) {
  let pecas = 0, soma = 0, lucro = 0, filamento = 0, taxaPond = 0;
  for (const i of itensContados(e)) {
    const { qm, pecas: p } = pecasDe(i), preco = num(i.preco), taxa = Math.min(num(i.taxa), 0.95);
    pecas += p; soma += preco * p; taxaPond += taxa * preco * p;
    lucro += (preco * (1 - taxa) - num(i.un)) * p - num(i.custoExtra); // custoExtra: peças refeitas que reduziram o lucro
    filamento += (num(i.peso) / qm) * p;
  }
  const tm = totalManualDe(e), receita = tm.valor || soma, taxaMed = soma ? taxaPond / soma : 0;
  lucro += (receita - soma) * (1 - taxaMed);
  return { pecas, receita, lucro, filamento, soma, manual: tm.valor > 0, totalInvalido: tm.invalido };
}

/**
 * Filtra pedidos. Todos os filtros são opcionais:
 * texto (nome de um item ou do cliente, sem diferenciar acentos), status, cliente (id),
 * pago ("sim" ou "nao"), de / ate (datas "AAAA-MM-DD", inclusive).
 */
export function filtrarHistorico(hist, { texto, status, cliente, pago, de, ate } = {}) {
  const t = semAcento(texto).trim();
  return (hist || []).filter((e) => {
    if (t && !semAcento(e.nome).includes(t) && !semAcento(e.clienteNome).includes(t) && !itensDe(e).some((i) => semAcento(i.nome).includes(t))) return false;
    if (status && statusDe(e) !== status) return false;
    if (pago === "sim" && !pagoDe(e)) return false;
    if (pago === "nao" && pagoDe(e)) return false;
    if (cliente && e.cliente !== cliente) return false;
    const d = diaDe(e);
    if (de && d < de) return false;
    if (ate && d > ate) return false;
    return true;
  });
}

/** Resumo de vendas por mês (mais recente primeiro) e no total. Conta pedidos de Aprovado em diante. */
export function resumoVendas(hist) {
  const zero = () => ({ pedidos: 0, pecas: 0, receita: 0, lucro: 0, filamento: 0, aReceber: 0 });
  const meses = {}, total = zero();
  for (const e of hist || []) {
    if (!vendido(e)) continue;
    const v = valoresPedido(e), mes = diaDe(e).slice(0, 7);
    for (const alvo of [meses[mes] || (meses[mes] = { mes, ...zero() }), total]) {
      alvo.pedidos += 1; alvo.pecas += v.pecas; alvo.receita += v.receita; alvo.lucro += v.lucro; alvo.filamento += v.filamento;
      if (!pagoDe(e)) alvo.aReceber += v.receita;
    }
  }
  return { meses: Object.values(meses).sort((a, b) => (a.mes < b.mes ? 1 : -1)), total };
}

/**
 * Atualiza os campos de uma peça (snap de um pedido) com os valores de hoje, para duplicar:
 * margem padrão, preço atual dos filamentos (do rolo, se ainda existir; senão o padrão do material)
 * e sem preço definido à mão — o preço volta a ser o sugerido.
 */
export function atualizarPeca(snap, { lucro, precos, rolos }) {
  const p = copia(snap || {});
  p.lucro = String(lucro ?? p.lucro ?? "");
  p.precoFinal = "";
  p.fils = (Array.isArray(p.fils) ? p.fils : []).map((f) => {
    const rolo = (rolos || []).find((r) => r.id === f.rolo);
    if (rolo) return { ...f, mat: rolo.mat, kg: precoKg(rolo).toFixed(2).replace(".", ",") };
    const padrao = precos && precos[f.mat];
    return { ...f, rolo: "", kg: padrao !== undefined && padrao !== "" ? String(padrao) : f.kg };
  });
  return p;
}

// ---------- Orçamento ----------

/**
 * Texto de orçamento para enviar ao cliente. Não expõe custos, só preço.
 * Aceita `itens` ([{ peca, dims, cores, qtd, unit }]) ou os campos de uma peça só (peca, dims, cores, qtd, unit).
 * Com `total` (definido à mão), os itens aparecem sem valor e só o total é mostrado.
 */
export function textoOrcamento({ cliente, itens, total, peca, dims, cores, qtd, unit, prazo, validade, obs }) {
  const lista = (Array.isArray(itens) && itens.length ? itens : [{ peca, dims, cores, qtd, unit }]).map((i) => ({
    peca: String(i.peca || "").trim() || "Impressão 3D", dims: String(i.dims || "").trim(), cores: String(i.cores || "").trim(),
    n: Math.max(1, Math.round(num(i.qtd)) || 1), unit: num(i.unit),
  }));
  const soTotal = num(total) > 0;
  const soma = lista.reduce((t, i) => t + i.unit * i.n, 0);
  const rotCor = (c) => `${/,| e /.test(c) ? "Cores" : "Cor"}: ${c}`;
  const linhas = ["*LIGA LAB. — Design & Objetos*", cliente && String(cliente).trim() ? `Orçamento para ${String(cliente).trim()}` : "Orçamento", ""];
  if (lista.length === 1) {
    const i = lista[0];
    linhas.push(`Peça: ${i.peca}`);
    if (i.dims) linhas.push(`Dimensões: ${i.dims}`);
    if (i.cores) linhas.push(rotCor(i.cores));
    linhas.push(`Quantidade: ${i.n}`);
    if (i.n > 1 && !soTotal) linhas.push(`Valor unitário: ${brl(i.unit)}`);
  } else {
    lista.forEach((i, k) => {
      if (k) linhas.push("");
      linhas.push(`${k + 1}. ${i.peca}`);
      if (i.dims) linhas.push(`   Dimensões: ${i.dims}`);
      if (i.cores) linhas.push(`   ${rotCor(i.cores)}`);
      linhas.push(soTotal ? `   Quantidade: ${i.n}` : `   ${i.n} un × ${brl(i.unit)} = ${brl(i.unit * i.n)}`);
    });
    linhas.push("");
  }
  linhas.push(`Total: ${brl(soTotal ? num(total) : soma)}`);
  if (num(prazo)) linhas.push(`Prazo de produção: ${Math.round(num(prazo))} dia(s) útil(eis)`);
  if (num(validade)) linhas.push(`Validade do orçamento: ${Math.round(num(validade))} dia(s)`);
  if (obs && String(obs).trim()) linhas.push("", String(obs).trim());
  linhas.push("", "_Uma ideia começa aqui._");
  return linhas.join("\n");
}

// ---------- Backup ----------

const APP_ID = "ligalab-calc3d";

/** Empacota todos os dados do app para exportar. */
export function montarBackup(st, agora) {
  return { app: APP_ID, versao: 1, exportadoEm: agora, dados: copia(st) };
}

/** Lê e valida um backup. Devolve { ok: true, dados } ou { ok: false, erro }. */
export function lerBackup(texto) {
  let obj;
  try {
    obj = JSON.parse(texto);
  } catch (e) {
    return { ok: false, erro: "O arquivo não é um backup válido (não é JSON)." };
  }
  if (!obj || typeof obj !== "object" || obj.app !== APP_ID) return { ok: false, erro: "Este arquivo não é um backup da calculadora Liga Lab." };
  const d = obj.dados;
  if (!d || typeof d !== "object" || !Array.isArray(d.fils)) return { ok: false, erro: "O backup está incompleto ou corrompido." };
  for (const k of ["rolos", "hist", "clientes"]) if (d[k] !== undefined && !Array.isArray(d[k])) return { ok: false, erro: "O backup está incompleto ou corrompido." };
  return { ok: true, dados: d };
}

/**
 * Junta os pedidos de um mesmo cliente que estão na mesma situação em um pedido só.
 * O cliente é reconhecido pelo cadastro ou pelo nome (sem diferenciar maiúsculas e acentos).
 * Pedidos com o estoque em pontos diferentes (um já descontado, outro não) ficam separados.
 * O pedido junto fica com o id e a data do mais recente, os itens de todos (do mais antigo ao mais
 * recente), "pago" só se todos estavam pagos, e o mesmo valor total de antes.
 * Devolve { grupos, hist, removidos }: grupos juntados, a nova lista e os ids que deixaram de existir.
 */
export function juntarPorCliente(hist, clientes = []) {
  const cadastro = new Map((clientes || []).map((c) => [c.id, c.nome]));
  const nomeDe = (e) => String(cadastro.get(e.cliente) || e.clienteNome || "").trim();
  const quando = (e) => String(e.data || e.dia || "");
  const grupos = new Map();
  for (const e of hist || []) {
    const chave = semAcento(nomeDe(e)).replace(/\s+/g, " ").trim();
    if (!chave) continue; // pedido sem cliente fica como está
    const k = `${chave}|${statusDe(e)}|${e.consumido === true}`;
    if (!grupos.has(k)) grupos.set(k, []);
    grupos.get(k).push(e);
  }
  const juntos = [], novos = new Map(), sai = new Set();
  for (const lista of grupos.values()) {
    if (lista.length < 2) continue;
    const ord = [...lista].sort((a, b) => quando(a).localeCompare(quando(b)));
    const recente = ord[ord.length - 1], comCadastro = [...ord].reverse().find((e) => e.cliente);
    const base = {
      id: recente.id, data: recente.data, dia: recente.dia,
      cliente: comCadastro ? comCadastro.cliente : "", clienteNome: nomeDe(recente),
      status: statusDe(recente), pago: ord.every((e) => pagoDe(e)), consumido: recente.consumido === true,
      itens: ord.flatMap((e) => itensDe(e).map((i) => ({ ...i }))),
    };
    let pedido = montarPedido(base);
    if (ord.some((e) => totalManualDe(e).valor > 0)) {
      // Algum tinha total definido à mão: o pedido junto mantém a soma dos valores de cada um.
      const total = ord.reduce((t, e) => t + valoresPedido(e).receita, 0);
      pedido = montarPedido({ ...base, totalManual: Math.round(total * 100) / 100, totalItens: chaveItens(itensContados(pedido)) });
    }
    juntos.push({ nome: base.clienteNome, status: base.status, ids: ord.map((e) => e.id), pedido });
    novos.set(recente.id, pedido);
    ord.forEach((e) => sai.add(e.id));
  }
  const nova = [];
  for (const e of hist || []) {
    if (novos.has(e.id)) nova.push(novos.get(e.id));
    else if (!sai.has(e.id)) nova.push(e);
  }
  return { grupos: juntos, hist: nova, removidos: [...sai].filter((id) => !novos.has(id)) };
}
