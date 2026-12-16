// Demandô · Central de Demandas aberta. Recebe o pedido da secretaria (sem login) e grava em "solicitacoes".
// As regras (24h, campos do evento, limites por WhatsApp/IP) ficam no banco (trigger t_solic_antes); aqui só filtra o formato e o spam.
import { createClient } from "npm:@supabase/supabase-js@2";
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const json = (corpo: unknown, status = 200) => new Response(JSON.stringify(corpo), { status, headers: { ...cors, "Content-Type": "application/json" } });
const txt = (v: unknown, max: number) => String(v ?? "").trim().slice(0, max);
const data = (v: unknown) => (/^\d{4}-\d{2}-\d{2}$/.test(String(v ?? "")) ? String(v) : null);
const hora = (v: unknown) => (/^\d{2}:\d{2}$/.test(String(v ?? "")) ? String(v) : null);

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ erro: "Método não permitido." }, 405);
  let b: Record<string, unknown>;
  try { b = await req.json(); } catch { return json({ erro: "Pedido inválido." }, 400); }
  if (txt(b.site, 50)) return json({ ok: true, protocolo: "BDM-000000-0000" });          // isca anti-robô: campo escondido preenchido
  const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim() || "?";
  const ipHash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode("bdm|" + ip)))).slice(0, 8).map((x) => x.toString(16).padStart(2, "0")).join("");
  const tipos = Array.isArray(b.tipos) ? (b.tipos as unknown[]).map((t) => txt(t, 60)).slice(0, 10) : [];
  const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
  const { data: linha, error } = await sb.from("solicitacoes").insert({
    secretaria: txt(b.secretaria, 60), solicitante: txt(b.solicitante, 60), whatsapp: txt(b.whatsapp, 30), tipos,
    titulo: txt(b.titulo, 120), descricao: txt(b.descricao, 1000), evento_data: data(b.evento_data), evento_hora: hora(b.evento_hora),
    evento_local: txt(b.evento_local, 200) || null, prazo: data(b.prazo), link: txt(b.link, 500) || null, obs: txt(b.obs, 1000) || null, ip_hash: ipHash,
  }).select("protocolo").single();
  if (error) {
    const regra = error.code === "P0001";               // erro de regra do negócio: a mensagem já está em português
    return json({ erro: regra ? error.message : (error.code === "23514" ? "Confira os campos do pedido." : "Não deu pra enviar agora. Tente de novo.") }, regra || error.code === "23514" ? 400 : 500);
  }
  return json({ ok: true, protocolo: linha.protocolo });
});
