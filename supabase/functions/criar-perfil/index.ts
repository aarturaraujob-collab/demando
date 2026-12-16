// Demandô · cadastro. A pessoa escolhe a ÁREA (FAF/BM) e o NOME na lista da equipe e cria a própria senha. Sem código.
// O perfil nasce SEM acesso (leitor, com o pedido anotado): o admin libera com um toque em Mais > Pessoas.
// Ações: {acao:"criar_secretaria", secretaria, nome, senha} (Central de Demandas) · {acao:"opcoes"} lista áreas e nomes (com os já usados) · {acao:"criar", area, nome, senha}.
// (O caminho antigo com "codigo" da equipe continua existindo só pra testes e pra uso do admin.)
import { createClient } from "npm:@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (corpo: unknown, status = 200) => new Response(JSON.stringify(corpo), { status, headers: { ...cors, "Content-Type": "application/json" } });
const limpa = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
const RESERVADOS = new Set(["admin", "administrador", "root", "suporte", "demando", "sistema", "equipe"]);
function igual(a: string, b: string) {
  if (a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ erro: "Método não permitido." }, 405);
  let b: Record<string, unknown>;
  try { b = await req.json(); } catch { return json({ erro: "Pedido inválido." }, 400); }
  const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
  const [local, dominio] = (Deno.env.get("EMAIL_CENTRAL") ?? "demandasbm@gmail.com").split("@");
  const emailDe = (u: string) => `${local}+${u}@${dominio}`;
  const acao = String(b.acao ?? "");

  // ---------- lista de áreas e nomes (os nomes já usados vêm marcados) ----------
  if (acao === "opcoes") {
    const { data: areas } = await sb.from("areas").select("id, sigla, nome, equipe, removida, so_admin, ordem").order("ordem");
    const { data: usados } = await sb.from("pessoas").select("nome_equipe").not("nome_equipe", "is", null);
    const ocupados = new Set((usados ?? []).map((p) => limpa(String(p.nome_equipe))));
    const lista = (areas ?? []).filter((a) => !a.removida && !a.so_admin && (a.equipe ?? []).length)
      .map((a) => ({ id: a.id, sigla: a.sigla, nome: a.nome, nomes: (a.equipe as string[]).map((n) => ({ nome: n, ocupado: ocupados.has(limpa(n)) })) }));
    return json({ ok: true, areas: lista });
  }

  // trava simples contra abuso: no máximo 20 perfis novos por hora
  const limite = async () => {
    const { count } = await sb.from("pessoas").select("id", { count: "exact", head: true }).gte("criado_em", new Date(Date.now() - 3600_000).toISOString());
    return (count ?? 0) >= 20;
  };
  const senha = String(b.senha ?? "");
  if (senha.length < 8) return json({ erro: "A senha precisa ter pelo menos 8 caracteres." }, 400);

  // ---------- secretaria da Prefeitura: escreve o nome da secretaria e o próprio nome; só pode mandar pedidos na Central ----------
  if (acao === "criar_secretaria") {
    const secretaria = String(b.secretaria ?? "").trim().replace(/\s+/g, " ").slice(0, 60), nome = String(b.nome ?? "").trim().replace(/\s+/g, " ").slice(0, 60);
    if (secretaria.length < 3 || nome.length < 2) return json({ erro: "Escreva o nome da secretaria e o seu nome." }, 400);
    if (await limite()) return json({ erro: "Muitos cadastros agora. Tente de novo daqui a pouco." }, 429);
    const primeiro = limpa(nome).split(" ")[0].replace(/[^a-z0-9]/g, ""), sec = limpa(secretaria).replace(/^(secretaria|sec\.?)\s+(municipal\s+)?(de |da |do |das |dos )?/, "").replace(/[^a-z0-9]/g, "").slice(0, 14);
    const candidatos = [`${primeiro}.${sec}`, `${primeiro}.${sec}.${Math.floor(Math.random() * 900 + 100)}`];
    let uid = "", usuario = "";
    for (const c of candidatos) {
      if (c.length < 3 || RESERVADOS.has(c)) continue;
      const r = await sb.auth.admin.createUser({ email: emailDe(c), password: senha, email_confirm: true, user_metadata: { nome, usuario: c } });
      if (!r.error) { uid = r.data.user!.id; usuario = c; break; }
      if (!/already|registered|exists|duplicate/i.test(r.error.message)) return json({ erro: "Não deu pra criar o perfil agora." }, 500);
    }
    if (!uid) return json({ erro: "Não deu pra criar o perfil agora." }, 500);
    const { error } = await sb.from("pessoas").update({ papel: "solicitante", secretaria }).eq("id", uid);
    if (error) { await sb.auth.admin.deleteUser(uid); return json({ erro: "Não deu pra criar o perfil agora." }, 500); }
    return json({ ok: true, usuario, mensagem: "Perfil criado. Já pode entrar e fazer o seu pedido." });
  }

  // ---------- cadastro novo: área + nome + senha ----------
  if (acao === "criar") {
    const areaId = String(b.area ?? ""), nome = String(b.nome ?? "").trim();
    const { data: area } = await sb.from("areas").select("id, sigla, equipe, removida, so_admin").eq("id", areaId).maybeSingle();
    if (!area || area.removida || area.so_admin || !(area.equipe ?? []).includes(nome)) return json({ erro: "Escolha a sua área e o seu nome na lista." }, 400);
    if (await limite()) return json({ erro: "Muitos cadastros agora. Tente de novo daqui a pouco." }, 429);
    const { data: usados } = await sb.from("pessoas").select("nome_equipe").not("nome_equipe", "is", null);
    if ((usados ?? []).some((p) => limpa(String(p.nome_equipe)) === limpa(nome))) return json({ erro: "Esse nome já tem perfil. Se é você, entre com o seu usuário. Se não, fale com o admin." }, 409);
    const base = limpa(nome).replace(/[^a-z0-9._-]/g, "");
    const candidatos = [base, `${base}.${limpa(String(area.sigla)).replace(/[^a-z0-9]/g, "")}`, `${base}.${Math.floor(Math.random() * 900 + 100)}`];
    let uid = "", usuario = "";
    for (const c of candidatos) {
      if (c.length < 3 || RESERVADOS.has(c)) continue;
      const r = await sb.auth.admin.createUser({ email: emailDe(c), password: senha, email_confirm: true, user_metadata: { nome, usuario: c } });
      if (!r.error) { uid = r.data.user!.id; usuario = c; break; }
      if (!/already|registered|exists|duplicate/i.test(r.error.message)) return json({ erro: "Não deu pra criar o perfil agora." }, 500);
    }
    if (!uid) return json({ erro: "Não deu pra criar o perfil agora." }, 500);
    const { error } = await sb.from("pessoas").update({ nome_equipe: nome, pedido_area: area.id }).eq("id", uid);
    if (error) {                                   // outra pessoa pegou o mesmo nome no mesmo instante
      await sb.auth.admin.deleteUser(uid);
      return json({ erro: "Esse nome acabou de ser escolhido por outra pessoa." }, 409);
    }
    return json({ ok: true, usuario, mensagem: "Perfil criado. Agora é só esperar o admin liberar o seu acesso." });
  }

  // ---------- caminho antigo (código da equipe): testes e uso do admin ----------
  const codigo = String(b.codigo ?? "").trim().toUpperCase();
  const nome = String(b.nome ?? "").trim().replace(/\s+/g, " ").slice(0, 60);
  const usuario = limpa(String(b.usuario ?? ""));
  const esperado = (Deno.env.get("CODIGO_EQUIPE") ?? "").trim().toUpperCase();
  if (!esperado || !igual(codigo, esperado)) return json({ erro: "Escolha a sua área e o seu nome na lista." }, 403);
  if (!/^[a-z0-9._-]{3,20}$/.test(usuario) || RESERVADOS.has(usuario)) return json({ erro: "Usuário inválido. Use de 3 a 20 letras minúsculas, números, ponto, traço ou sublinhado." }, 400);
  if (nome.length < 2) return json({ erro: "Escreva o seu nome." }, 400);
  if (await limite()) return json({ erro: "Muitos cadastros agora. Tente de novo daqui a pouco." }, 429);
  const { error } = await sb.auth.admin.createUser({ email: emailDe(usuario), password: senha, email_confirm: true, user_metadata: { nome, usuario } });
  if (error) {
    const repetido = /already|registered|exists|duplicate/i.test(error.message);
    return json({ erro: repetido ? "Esse usuário já existe. Escolha outro." : "Não deu pra criar o perfil agora." }, repetido ? 409 : 500);
  }
  return json({ ok: true, usuario, mensagem: "Perfil criado. Agora é só esperar o admin liberar o seu acesso." });
});
