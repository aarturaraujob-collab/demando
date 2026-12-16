"""Central de Demandas ABERTA (sem perfil): pedido em 5 passos, regras (24h, evento), consulta por protocolo+WhatsApp, triagem do admin e isolamento.
Uso: SB=<token supabase> ADMIN_SENHA=<senha do admin> [APP=url] python3 tests/central_test.py   (app local em http://localhost:8766)"""
import asyncio, os, re, random, datetime, requests
from playwright.async_api import async_playwright
SB=os.environ['SB']; ADM=os.environ['ADMIN_SENHA']; REF='uaakiytxphmtwsthooih'; BASE=f"https://{REF}.supabase.co"; M={"Authorization":"Bearer "+SB,"User-Agent":"demando-test"}
sql=lambda s: requests.post(f"https://api.supabase.com/v1/projects/{REF}/database/query", headers=M, json={"query":s}).json()
keys=requests.get(f"https://api.supabase.com/v1/projects/{REF}/api-keys?reveal=true", headers=M).json(); ANON=[k['api_key'] for k in keys if k['name']=='anon'][0]
A={"apikey":ANON,"Authorization":"Bearer "+ANON,"Content-Type":"application/json"}
URL=os.environ.get("APP","http://localhost:8766"); res=[]
def chk(n,c,d=""): res.append(bool(c)); print(("  ✅ " if c else "  ❌ ")+n+(" — "+str(d)[:150] if d else ""))
dia=lambda n:(datetime.date.today()+datetime.timedelta(days=n)).isoformat()
ZAP="82"+"9"+"".join(random.choice("0123456789") for _ in range(8)); ZAPM=f"({ZAP[:2]}) {ZAP[2:7]}-{ZAP[7:]}"
async def tipo(pg,t): await pg.click(f'#tipos .tile:has-text("{t}")')
async def vai(pg): await pg.click("#continuar")
async def erro(pg): await pg.wait_for_selector("#erro:not([hidden])"); return await pg.locator("#erro").inner_text()
async def escolhe_dia(pg,n):
  await pg.click(f'#dias [data-d="{dia(n)}"]')
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(**p.devices['iPhone 13'], timezone_id="America/Maceio"); pg=await ctx.new_page(); errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    try:
      print("\n######## PEDIDO EM 5 PASSOS (sem perfil)")
      await pg.goto(URL+"/central/"); await pg.wait_for_selector("#tipos")
      chk("abre direto no formulário, sem login nem cadastro", await pg.locator("#usuario, #senha").count()==0)
      chk("10 tipos de pedido em botões", await pg.locator("#tipos .tile").count()==10)
      chk("continuar começa desligado", await pg.locator("#continuar").is_disabled())
      await tipo(pg,"Card / arte"); chk("marcar liga o continuar e o cronômetro aparece", not await pg.locator("#continuar").is_disabled() and await pg.locator("#clock").is_visible())
      await vai(pg); await pg.wait_for_selector("#dias")
      chk("card pergunta 'Para quando você precisa?' e não pede local", "Para quando" in await pg.locator("h1").inner_text() and await pg.locator("#local").count()==0)
      await vai(pg); chk("sem data é barrado", "até quando" in await erro(pg))
      await escolhe_dia(pg,4); await vai(pg); await pg.wait_for_selector("#titulo")
      await vai(pg); chk("sem título é barrado", "título" in await erro(pg))
      await pg.fill("#titulo","Card da vacinação (teste)"); await vai(pg); chk("sem descrição é barrada", "descrição" in await erro(pg))
      await pg.fill("#descricao","Vacinação para idosos nas UBS"); await pg.click("#mais"); await pg.fill("#link","drive.google.com/x"); await vai(pg); chk("link sem http é barrado", "http" in await erro(pg))
      await pg.fill("#link","https://drive.google.com/x"); await vai(pg); await pg.wait_for_selector("#secretaria")
      await vai(pg); chk("sem secretaria é barrado", "secretaria" in (await erro(pg)).lower())
      await pg.fill("#secretaria","Secretaria de Teste Central"); await vai(pg); chk("sem nome é barrado", "nome" in (await erro(pg)).lower())
      await pg.fill("#nome","Ana Teste"); await pg.fill("#whatsapp","8299"); await vai(pg); chk("WhatsApp incompleto é barrado", "WhatsApp" in await erro(pg))
      await pg.fill("#whatsapp",ZAP); chk("WhatsApp ganha máscara (82) 9XXXX-XXXX", await pg.input_value("#whatsapp")==ZAPM, await pg.input_value("#whatsapp"))
      await vai(pg); await pg.wait_for_selector(".rev"); rv=await pg.locator(".rev").inner_text(); chk("revisão mostra tudo antes de enviar", "Card da vacinação" in rv and "Ana Teste" in rv and "Secretaria de Teste Central" in rv)
      await pg.click('.rv:has-text("Pedido") button >> nth=0'); await pg.wait_for_selector("#tipos"); chk("dá pra voltar e editar (escolha mantida)", await pg.locator('#tipos .tile[aria-pressed=true]').count()==1)
      for _ in range(4): await vai(pg); await pg.wait_for_timeout(250)
      await pg.wait_for_selector("#enviar"); await pg.click("#enviar"); await pg.wait_for_selector("#protocolo", timeout=30000)
      proto=(await pg.locator("#protocolo").inner_text()).strip(); chk("ticket com protocolo BDM-AAMMDD-XXXX", re.fullmatch(r"BDM-\d{6}-[A-Z2-9]{4}",proto), proto)
      chk("mostra o tempo que levou", re.search(r"Pronto em \d+ s", await pg.locator("#ticket").inner_text()) is not None)
      chk("elogio de pedido rápido (<1 min)", "menos de 1 minuto" in await pg.locator("main").inner_text())
      s1=sql(f"select secretaria,solicitante,whatsapp,status,perfil_id,link,prazo,tipos from solicitacoes where protocolo='{proto}'")[0]
      chk("gravou secretaria, nome e WhatsApp digitados (sem perfil)", s1['secretaria']=="Secretaria de Teste Central" and s1['solicitante']=="Ana Teste" and s1['whatsapp']==ZAP and s1['perfil_id'] is None and s1['status']=='aprovada', s1)
      # 2º pedido: cobertura com evento
      await pg.click("#outro"); await pg.wait_for_selector("#tipos"); await tipo(pg,"Cobertura"); await vai(pg); await pg.wait_for_selector("#dias")
      chk("cobertura pergunta 'Quando vai acontecer?' e pede local", "Quando vai" in await pg.locator("h1").inner_text() and await pg.locator("#local").count()==1)
      await escolhe_dia(pg,1); await pg.fill("#hora","00:30"); await pg.fill("#local","Praça Central"); await vai(pg); chk("evento amanhã de madrugada (menos de 24h) é barrado com mensagem clara", "24 horas" in await erro(pg))
      await pg.fill("#local",""); await escolhe_dia(pg,5); await pg.fill("#hora","09:00"); await pg.evaluate("document.querySelector('#local').dispatchEvent(new Event('input'))"); await vai(pg); chk("evento sem local é barrado", "onde" in (await erro(pg)).lower())
      await pg.fill("#local","Praça Central"); await vai(pg); await pg.wait_for_selector("#titulo"); await pg.fill("#titulo","Cobertura da feira de saúde (teste)"); await pg.fill("#descricao","Feira na praça"); await vai(pg)
      await pg.wait_for_selector("#secretaria"); chk("dados da pessoa já vêm lembrados", await pg.input_value("#nome")=="Ana Teste" and await pg.input_value("#whatsapp")==ZAPM)
      await vai(pg); await pg.wait_for_selector("#enviar"); await pg.click("#enviar"); await pg.wait_for_function("(o)=>{const e=document.querySelector('#protocolo');return e&&e.textContent.trim()!==o}", arg=proto, timeout=30000)
      proto2=(await pg.locator("#protocolo").inner_text()).strip(); chk("segundo pedido enviado ('2º pedido por aqui')", "2º pedido" in await pg.locator("main").inner_text(), proto2)
      s2=sql(f"select evento_data,evento_hora,evento_local from solicitacoes where protocolo='{proto2}'")[0]; chk("evento com data, hora e local gravados", s2['evento_data']==dia(5) and s2['evento_hora'].startswith("09:00") and s2['evento_local']=="Praça Central", s2)

      print("\n######## SEGURANÇA")
      r=requests.get(f"{BASE}/rest/v1/solicitacoes?select=id",headers=A).json(); chk("anônimo não lê a tabela de pedidos", r==[] or 'message' in r, r)
      r=requests.post(f"{BASE}/rest/v1/solicitacoes",headers=A,json={"whatsapp":ZAP,"tipos":["Outro"],"titulo":"direto","descricao":"direto","prazo":dia(4),"secretaria":"X Y Z","solicitante":"Fulano"}).json(); chk("anônimo não grava direto na tabela (só pela função)", isinstance(r,dict) and 'message' in r, r)
      r=requests.post(f"{BASE}/functions/v1/receber-solicitacao",headers=A,json={"secretaria":"Secretaria Robô","solicitante":"Robô","whatsapp":ZAP,"tipos":["Outro"],"titulo":"robô","descricao":"robô","prazo":dia(4),"site":"http://spam"}).json(); chk("isca anti-robô descarta sem gravar", r.get('ok') and sql("select count(*) c from solicitacoes where titulo='robô'")[0]['c']==0, r)
      r=requests.post(f"{BASE}/functions/v1/receber-solicitacao",headers=A,json={"secretaria":"Secretaria Teste","solicitante":"Ana","whatsapp":ZAP,"tipos":["Outro"],"titulo":"hoje","descricao":"hoje","prazo":dia(0)}); chk("servidor também barra prazo < 24h", r.status_code==400 and "24 horas" in r.json().get('erro',''), r.text)
      r=requests.post(f"{BASE}/functions/v1/receber-solicitacao",headers=A,json={"secretaria":"Secretaria Teste","solicitante":"Ana","whatsapp":ZAP,"tipos":["Tipo inventado"],"titulo":"inventado","descricao":"x","prazo":dia(4)}); chk("tipo inventado é barrado", r.status_code in (400,500) and not r.json().get('ok'), r.text)
      r=requests.post(f"{BASE}/rest/v1/rpc/consultar_solicitacoes",headers=A,json={"p_protocolos":[proto],"p_whatsapp":"82911112222"}).json(); chk("consulta com WhatsApp errado não devolve nada", r==[], r)
      r=requests.post(f"{BASE}/rest/v1/rpc/consultar_solicitacoes",headers=A,json={"p_protocolos":[proto],"p_whatsapp":ZAPM}).json(); chk("consulta com protocolo + WhatsApp certos devolve o pedido", len(r)==1 and r[0]['status']=='aprovada', r)

      print("\n######## ENTRA DIRETO NO QUADRO DA BM")
      d=sql(f"select d.* from demandas d join solicitacoes s on s.demanda_id=d.id where s.protocolo='{proto}'")
      chk("o pedido já virou demanda da BM em A fazer, sem equipe", len(d)==1 and d[0]['area_id']=='asc' and d[0]['status']=='A fazer' and d[0]['equipe']==[] and d[0]['criado_por_nome']=='Central', d and {k:d[0][k] for k in ('titulo','tipo','status','prazo','secretaria','solicitante','equipe')})
      chk("demanda leva WhatsApp, protocolo e link", d and ZAP in d[0]['obs'] and proto in d[0]['obs'] and d[0]['link']=="https://drive.google.com/x")
      d2=sql(f"select d.* from demandas d join solicitacoes s on s.demanda_id=d.id where s.protocolo='{proto2}'")
      chk("cobertura vira 'Cobertura de evento' com data, hora e local", len(d2)==1 and d2[0]['tipo']=='Cobertura de evento' and str(d2[0]['prazo'])==dia(5) and d2[0]['local']=="Praça Central" and d2[0]['hora'].startswith("09:00"), d2 and {k:d2[0][k] for k in ('tipo','prazo','hora','local')})
      print("\n######## ACOMPANHAR")
      await pg.click("#acomp"); await pg.wait_for_selector(f'[data-protocolo="{proto}"]', timeout=20000); t=await pg.locator("#ac-lista").inner_text()
      chk("secretaria vê 'Recebido pela Comunicação, na fila de produção'", "Recebido pela Comunicação, na fila de produção" in t, t[:200])
      sql(f"update demandas set status='Em produção' where id='{d[0]['id']}'"); sql(f"update demandas set cancelada_em=now() where id='{d2[0]['id']}'")
      await pg.click("#ac-buscar"); await pg.wait_for_timeout(2500); t=await pg.locator("#ac-lista").inner_text()
      chk("andamento acompanha a etapa da demanda (em produção)", "em produção" in t, t[:200]); chk("demanda cancelada aparece como 'Cancelado pela Comunicação'", "Cancelado pela Comunicação" in t, t[:300])

      print("\n######## O ADMIN VÊ NO DEMANDÔ")
      pa=await ctx.new_page(); pa.on("pageerror", lambda e: errs.append(str(e)))
      sql(f"update demandas set status='A fazer', cancelada_em=null where id='{d[0]['id']}'")
      await pa.goto(URL+"/index.html"); await pa.wait_for_selector("#g-usuario"); await pa.fill("#g-usuario","admin"); await pa.fill("#g-senha",ADM); await pa.click("#g-entrar"); await pa.wait_for_selector("#tabbar", timeout=30000); await pa.wait_for_timeout(2000)
      chk("aviso ao abrir: pedidos de secretarias sem equipe", await pa.locator('#pedidosT').count()==1 and "secretaria" in await pa.locator('#pedidosT').inner_text())
      await pa.click('#tabbar [data-view=board]'); await pa.wait_for_timeout(1500); body=await pa.locator("#app, main, body").first.inner_text()
      chk("a demanda aparece no Quadro do Demandô", "Card da vacinação (teste)" in body)
      await pa.click('#tabbar [data-view=mais]'); await pa.wait_for_selector('.mtabs'); await pa.click('.mtabs button:has-text("Solicitações")'); await pa.wait_for_selector(f'[data-solic="{proto}"]', timeout=20000)
      card=await pa.locator(f'[data-solic="{proto}"]').inner_text(); chk("Mais > Solicitações mostra secretaria, quem pediu, WhatsApp e situação", "Secretaria de Teste Central" in card and "Ana Teste" in card and ZAPM in card and "A fazer · sem equipe" in card, card[:240])
      chk("sem erros de JavaScript", not errs, errs)
    finally:
      print("\n######## LIMPEZA")
      for x in sql(f"select demanda_id from solicitacoes where whatsapp='{ZAP}' and demanda_id is not null"): sql(f"delete from demandas where id='{x['demanda_id']}'")
      sql("delete from lixeira where (dados->>'titulo') like '%(teste)%'"); sql(f"delete from solicitacoes where whatsapp='{ZAP}'")
      print("  restam:", sql(f"select count(*) c from solicitacoes where whatsapp='{ZAP}'")[0]['c'], "pedidos ·", sql("select count(*) c from demandas where titulo like '%(teste)%'")[0]['c'], "demandas de teste")
      await b.close()
  ok=sum(res); print(f"\n== {ok}/{len(res)} =="); raise SystemExit(0 if ok==len(res) else 1)
asyncio.run(main())
