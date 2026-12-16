"""Central de Demandas: cadastro de secretaria, pedido (regras), triagem do admin (aprovar/recusar), isolamento (RLS) e limpeza.
Uso: SB=<token supabase> ADMIN_SENHA=<senha do admin> python3 tests/central_test.py   (app local em http://localhost:8766)"""
import asyncio, os, json, time, datetime, requests
from playwright.async_api import async_playwright
SB=os.environ['SB']; ADM=os.environ['ADMIN_SENHA']; REF='uaakiytxphmtwsthooih'; BASE=f"https://{REF}.supabase.co"; M={"Authorization":"Bearer "+SB,"User-Agent":"demando-test"}
sql=lambda s: requests.post(f"https://api.supabase.com/v1/projects/{REF}/database/query", headers=M, json={"query":s}).json()
keys=requests.get(f"https://api.supabase.com/v1/projects/{REF}/api-keys?reveal=true", headers=M).json()
SERVICE=[k['api_key'] for k in keys if k['name']=='service_role'][0]; ANON=[k['api_key'] for k in keys if k['name']=='anon'][0]
SV={"apikey":SERVICE,"Authorization":"Bearer "+SERVICE}
URL=os.environ.get("APP","http://localhost:8766"); res=[]
def chk(n,c,d=""): res.append(bool(c)); print(("  ✅ " if c else "  ❌ ")+n+(" — "+str(d)[:140] if d else ""))
dia=lambda n:(datetime.date.today()+datetime.timedelta(days=n)).isoformat()
SENHA="SenhaForte123"; USU=None
async def clica_tipo(pg,t): await pg.click(f'#tipos button:has-text("{t}")')
async def main():
  global USU
  async with async_playwright() as p:
    b=await p.chromium.launch(); dev=p.devices['iPhone 13']; ctx=await b.new_context(**dev, timezone_id="America/Maceio"); pg=await ctx.new_page(); errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
      print("\n######## CADASTRO DA SECRETARIA")
      await pg.goto(URL+"/central/"); await pg.wait_for_selector("#usuario")
      chk("abre na tela de entrar com a aba Criar perfil", await pg.locator('button:has-text("Criar perfil")').count()>=1)
      await pg.click('.seg button:has-text("Criar perfil")'); await pg.wait_for_selector("#secretaria")
      await pg.fill("#secretaria","Secretaria Teste Central"); await pg.fill("#nome","Teste Central")
      await pg.fill("#senha1","curta"); await pg.fill("#senha2","curta"); await pg.click("#criar")
      chk("senha curta é barrada", "pelo menos 8" in (await pg.locator(".err").inner_text()))
      await pg.fill("#senha1",SENHA); await pg.fill("#senha2","outraSenha123"); await pg.click("#criar")
      chk("senhas diferentes são barradas", "não são iguais" in (await pg.locator(".err").inner_text()))
      await pg.fill("#senha2",SENHA); await pg.click("#criar"); await pg.wait_for_selector("#enviar", timeout=30000)
      chk("perfil criado e já entra no formulário", True)
      txt=await pg.locator("main").inner_text(); chk("mostra o usuário pra guardar", "teste.testecentral" in txt, txt[:200])
      USU=sql("select usuario from pessoas where nome='Teste Central' order by criado_em desc limit 1")[0]['usuario']
      pe=sql(f"select papel,secretaria,ativo,pedido_area from pessoas where usuario='{USU}'")[0]
      chk("perfil nasce como solicitante, ativo, com a secretaria", pe['papel']=='solicitante' and pe['ativo'] and pe['secretaria']=="Secretaria Teste Central", pe)
      acs=sql(f"select count(*) c from acessos where pessoa_id=(select id from pessoas where usuario='{USU}')")[0]['c']; chk("sem acesso a nenhuma área da equipe", acs==0)

      print("\n######## REGRAS DO FORMULÁRIO")
      await pg.fill("#titulo","Card da vacinação"); await pg.fill("#descricao","Vacinação para idosos nas UBS"); await pg.fill("#whatsapp","82999990000")
      await pg.click("#enviar"); chk("sem tipo marcado é barrado", "O que você precisa" in (await pg.locator(".err").inner_text()) or "Escolha" in (await pg.locator(".err").inner_text()))
      await clica_tipo(pg,"Card / arte"); chk("card não pede data/local do evento", await pg.locator("#bloco-evento").is_hidden())
      await pg.click("#enviar"); chk("card exige o prazo de entrega", "até quando" in (await pg.locator(".err").inner_text()))
      await pg.fill("#prazo",dia(0)); await pg.click("#enviar"); chk("regra das 24h no formulário (prazo hoje)", "24 horas" in (await pg.locator(".err").inner_text()))
      await clica_tipo(pg,"Card / arte"); await clica_tipo(pg,"Cobertura"); chk("cobertura mostra data, hora e local", await pg.locator("#bloco-evento").is_visible())
      await pg.click("#enviar"); chk("cobertura exige data e local", "data e o local" in (await pg.locator(".err").inner_text()))
      await clica_tipo(pg,"Cobertura"); await clica_tipo(pg,"Card / arte"); await pg.fill("#prazo",dia(3))
      await pg.click("#enviar"); await pg.wait_for_selector("#ok-protocolo", timeout=30000)
      proto=(await pg.locator("#ok-protocolo .proto").inner_text()).strip(); import re
      chk("pedido enviado com protocolo BDM-AAMMDD-XXXX", re.fullmatch(r"BDM-\d{6}-[A-Z2-9]{4}",proto), proto)
      await pg.wait_for_selector('#meus [data-protocolo]'); chk("aparece em Meus pedidos como Recebida", "Recebida" in await pg.locator('#meus').inner_text())
      s1=sql(f"select secretaria,solicitante,status,tipos from solicitacoes where protocolo='{proto}'")[0]; chk("secretaria e nome vêm do perfil", s1['secretaria']=="Secretaria Teste Central" and s1['solicitante']=="Teste Central" and s1['status']=='recebida', s1)
      # 2º pedido: cobertura com evento (pra recusar depois)
      await pg.fill("#titulo","Cobertura da feira de saúde"); await pg.fill("#descricao","Feira na praça"); await clica_tipo(pg,"Cobertura")
      await pg.fill("#evento-data",dia(5)); await pg.fill("#evento-hora","09:00"); await pg.fill("#evento-local","Praça Central")
      await pg.click("#enviar"); await pg.wait_for_function("(o)=>{const e=document.querySelector('#ok-protocolo .proto');return e&&e.textContent.trim()!==o}", arg=proto, timeout=30000); proto2=(await pg.locator("#ok-protocolo .proto").inner_text()).strip()
      chk("pedido de cobertura com evento enviado", proto2!=proto, proto2)
      chk("WhatsApp fica lembrado", await pg.input_value("#whatsapp")=="82999990000")

      print("\n######## SEGURANÇA (RLS)")
      tk=requests.post(f"{BASE}/auth/v1/token?grant_type=password",headers={"apikey":ANON},json={"email":f"demandasbm+{USU}@gmail.com","password":SENHA}).json()['access_token']; H={"apikey":ANON,"Authorization":"Bearer "+tk,"Content-Type":"application/json","Prefer":"return=representation"}
      r=requests.get(f"{BASE}/rest/v1/demandas?select=id&limit=5",headers=H).json(); chk("solicitante não enxerga nenhuma demanda da equipe", r==[], r)
      r=requests.patch(f"{BASE}/rest/v1/solicitacoes?protocolo=eq.{proto}",headers=H,json={"status":"aprovada"}).json(); chk("solicitante não consegue aprovar o próprio pedido", r==[] or 'code' in r, r)
      r=requests.post(f"{BASE}/rest/v1/rpc/aprovar_solicitacao",headers=H,json={"p_id":"00000000-0000-0000-0000-000000000000"}).json(); chk("solicitante não executa a aprovação", isinstance(r,dict) and 'message' in r, r)
      r=requests.post(f"{BASE}/rest/v1/solicitacoes",headers=H,json={"perfil_id":"05d59c06-17fb-453c-81c3-46da800b3feb","whatsapp":"82999990000","tipos":["Outro"],"titulo":"falso","descricao":"falso","prazo":dia(4)}).json(); chk("não dá pra pedir em nome de outra pessoa", isinstance(r,dict) and 'message' in r, r)
      r=requests.post(f"{BASE}/rest/v1/solicitacoes",headers=H,json={"perfil_id":tk and requests.get(f"{BASE}/auth/v1/user",headers=H).json()['id'],"whatsapp":"82999990000","tipos":["Outro"],"titulo":"hoje","descricao":"hoje","prazo":dia(0)}).json(); chk("servidor também barra prazo < 24h", isinstance(r,dict) and '24 horas' in str(r), r)
      r=requests.get(f"{BASE}/rest/v1/solicitacoes?select=id&protocolo=neq.{proto}",headers={"apikey":ANON,"Authorization":"Bearer "+ANON}).json(); chk("anônimo não lê pedidos", r==[] or 'message' in r, r)

      print("\n######## TRIAGEM DO ADMIN")
      pa=await ctx.new_page(); pa.on("pageerror", lambda e: errs.append(str(e))); pa.on("dialog", lambda d: asyncio.ensure_future(d.accept("Sem equipe disponível nesse dia")))
      await pa.goto(URL+"/index.html"); await pa.wait_for_selector("#g-usuario"); await pa.fill("#g-usuario","admin"); await pa.fill("#g-senha",ADM); await pa.click("#g-entrar"); await pa.wait_for_selector("#tabbar", timeout=30000)
      await pa.wait_for_timeout(1500); chk("admin recebe o aviso das solicitações novas", "solicita" in ((await pa.locator('#pedidosT').inner_text()) if await pa.locator('#pedidosT').count() else ""))
      await pa.click('#tabbar [data-view=mais]'); await pa.wait_for_selector('.mtabs'); await pa.click('.mtabs button:has-text("Solicitações")'); await pa.wait_for_selector(f'[data-solic="{proto}"]', timeout=20000)
      chk("os dois pedidos aparecem na fila", await pa.locator(f'[data-solic="{proto2}"]').count()==1)
      await pa.select_option(f'[data-prio="{proto}"]',"Alta"); await pa.click(f'[data-aprovar="{proto}"]'); await pa.wait_for_timeout(2500)
      d=sql(f"select d.* from demandas d join solicitacoes s on s.demanda_id=d.id where s.protocolo='{proto}'")
      chk("aprovar cria a demanda da BM em A fazer", len(d)==1 and d[0]['area_id']=='asc' and d[0]['status']=='A fazer' and d[0]['prioridade']=='Alta', d and {k:d[0][k] for k in ('titulo','tipo','area_id','status','prazo','secretaria','solicitante')})
      chk("demanda leva secretaria, solicitante, WhatsApp e protocolo", d and d[0]['secretaria']=="Secretaria Teste Central" and "82999990000" in d[0]['obs'] and proto in d[0]['obs'])
      await pa.click(f'[data-recusar-sol="{proto2}"]'); await pa.wait_for_timeout(2500)
      s2=sql(f"select status,motivo from solicitacoes where protocolo='{proto2}'")[0]; chk("recusar guarda o motivo", s2['status']=='recusada' and 'Sem equipe' in (s2['motivo'] or ''), s2)
      print("\n######## ACOMPANHAMENTO PELA SECRETARIA")
      await pg.reload(); await pg.wait_for_selector('#meus [data-protocolo]')
      t=await pg.locator('#meus').inner_text(); chk("vê Aprovada com a etapa da demanda", "Aprovada · A fazer" in t, t[:200]); chk("vê Recusada com o motivo", "Recusada" in t and "Sem equipe" in t)
      chk("sem erros de JavaScript", not errs, errs)
      print("\n######## ENTRAR DE NOVO + EQUIPE NÃO ENTRA NA CENTRAL")
      await pg.click("#sair"); await pg.wait_for_selector("#usuario"); await pg.fill("#usuario",USU); await pg.fill("#senha",SENHA); await pg.click("#entrar"); await pg.wait_for_selector("#enviar", timeout=20000); chk("entra com usuário e senha", True)
      await pg.click("#sair"); await pg.wait_for_selector("#usuario"); await pg.fill("#usuario","admin"); await pg.fill("#senha",ADM); await pg.click("#entrar"); await pg.wait_for_timeout(2500)
      chk("conta da equipe é mandada pro Demandô", "Demandô" in await pg.locator("main").inner_text())
    finally:
      print("\n######## LIMPEZA")
      if USU:
        ids=sql(f"select id from pessoas where usuario='{USU}'")
        dem=sql(f"select demanda_id from solicitacoes where perfil_id in (select id from pessoas where usuario='{USU}') and demanda_id is not null")
        for x in dem: sql(f"delete from demandas where id='{x['demanda_id']}'")
        sql("delete from lixeira where (dados->>'titulo') in ('Card da vacinação')")
        for x in ids: requests.delete(f"{BASE}/auth/v1/admin/users/{x['id']}",headers=SV)
        print("  restam:", sql(f"select count(*) c from pessoas where usuario='{USU}'")[0]['c'], "perfil ·", sql("select count(*) c from solicitacoes where titulo in ('Card da vacinação','Cobertura da feira de saúde')")[0]['c'], "pedidos")
      await b.close()
  ok=sum(res); print(f"\n== {ok}/{len(res)} =="); raise SystemExit(0 if ok==len(res) else 1)
asyncio.run(main())
