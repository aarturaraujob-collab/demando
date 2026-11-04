"""Cadastro novo: FAF/BM -> nome na lista -> senha própria (sem código). Admin libera/recusa com um toque. Nome da equipe único. Sarah com H.
Uso: TZ=America/Maceio SB=<token> ADMIN_SENHA=<..> CODIGO_EQUIPE=<..> python3 tests/cadastro_test.py   (só cria/apaga contas de teste com nomes da equipe; apaga no fim)"""
import asyncio, os, requests
from playwright.async_api import async_playwright
SB=os.environ['SB']; REF='uaakiytxphmtwsthooih'; BASE=f"https://{REF}.supabase.co"; M={"Authorization":"Bearer "+SB,"User-Agent":"demando-test"}
sql=lambda s: requests.post(f"https://api.supabase.com/v1/projects/{REF}/database/query", headers=M, json={"query":s}).json()
keys=requests.get(f"https://api.supabase.com/v1/projects/{REF}/api-keys?reveal=true", headers=M).json(); SERVICE=[k['api_key'] for k in keys if k['name']=='service_role'][0]; ANON=[k['api_key'] for k in keys if k['name']=='anon'][0]
SV={"apikey":SERVICE,"Authorization":"Bearer "+SERVICE,"Content-Type":"application/json"}; AN={"apikey":ANON,"Content-Type":"application/json"}
URL=os.environ.get("APP","http://localhost:8766/index.html"); ADMIN=os.environ['ADMIN_SENHA']; CODIGO=os.environ['CODIGO_EQUIPE']; res=[]
def chk(n,c,d=""): res.append(bool(c)); print(("  ✅ " if c else "  ❌ ")+n+(" — "+str(d)[:150] if d else ""))
api=lambda corpo: requests.post(BASE+"/functions/v1/criar-perfil", headers=AN, json=corpo)
def limpar():
    for u in ("mauro","arthur","tst.leg","arthur.faf"):
        r=requests.get(f"{BASE}/auth/v1/admin/users?per_page=200", headers=SV).json().get('users',[])
        for x in r:
            if x['email'].startswith(f"demandasbm+{u}@"): requests.delete(f"{BASE}/auth/v1/admin/users/{x['id']}", headers=SV)
async def main():
  async with async_playwright() as p:
    b=await p.webkit.launch(); dev=p.devices['iPhone 13']; errs=[]
    try:
      limpar()
      print("######## EQUIPE E NOMES")
      areas=sql("select id, equipe from public.areas where id in ('fed','asc')"); eq={a['id']:a['equipe'] for a in areas}
      chk("BM tem 'Sarah' (com H) e não tem 'Sara'", 'Sarah' in eq['asc'] and 'Sara' not in eq['asc'], eq['asc'])
      chk("nenhuma demanda ficou com 'Sara'", sql("select count(*) n from public.demandas where 'Sara'=any(equipe)")[0]['n']==0)
      ap=open(os.path.join(os.path.dirname(__file__),"..","app","index.html"),encoding="utf8").read(); chk("o app usa 'Sarah', 'Kadu' (era Cadu) e 'Cleiton' na BM", '"Celso","Sarah","Arthur","Mauro","Cleiton"' in ap and '"Malu","Kadu","Ester"' in ap and '"Sara"' not in ap and '"Cadu"' not in ap)
      ad=sql("select nome_equipe from public.pessoas where usuario='admin'")[0]['nome_equipe']; chk("admin: nome nos avisos é 'Admin' (sem Leopoldo)", ad=='Admin', ad)
      print("\n######## SERVIDOR")
      o=api({"acao":"opcoes"}).json(); nomes={a['sigla']:[n['nome'] for n in a['nomes']] for a in o['areas']}
      chk("opções: só FAF e BM, com os nomes da equipe (Life não entra)", list(nomes)==['FAF','BM'] and nomes['BM']==['Juninho','Leopoldo','Celso','Sarah','Arthur','Mauro','Cleiton'], nomes)
      ocup0={n['nome'] for a in o['areas'] for n in a['nomes'] if n['ocupado']}   # nomes que já têm perfil de verdade (o teste não mexe neles)
      chk("senha curta é recusada", api({"acao":"criar","area":"asc","nome":"Mauro","senha":"curta"}).status_code==400)
      chk("nome que não é da equipe daquela área é recusado", api({"acao":"criar","area":"asc","nome":"Malu","senha":"SenhaForte123"}).status_code==400)
      chk("área inventada é recusada", api({"acao":"criar","area":"xyz","nome":"Mauro","senha":"SenhaForte123"}).status_code==400)
      print("\n######## TELA DE CADASTRO (celular)")
      ctx=await b.new_context(**dev); pg=await ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
      await pg.goto(URL); await pg.wait_for_selector("#g-criar"); await pg.click("#g-criar"); await pg.wait_for_selector("#g-areas")
      areas_ui=await pg.evaluate("[...document.querySelectorAll('#g-areas .op')].map(b=>[b.dataset.area, b.querySelector('span').childNodes[0].textContent, !!b.querySelector('img')])")
      chk("passo 1: 'Qual é a sua área?' com FAF e BM (cada um com o escudo)", areas_ui==[['fed','FAF',True],['asc','BM',True]], areas_ui)
      chk("não pede código da equipe", "código" not in (await pg.inner_text("#gate")).lower())
      await pg.click("#g-areas [data-area=asc]"); await pg.wait_for_selector("#g-nomes")
      ns=await pg.evaluate("[...document.querySelectorAll('#g-nomes .op')].map(b=>[b.dataset.nome, b.disabled])"); chk("passo 2: 'Quem é você?' com a equipe da BM (os que já têm perfil aparecem desativados, os outros livres)", [n for n,_ in ns]==['Juninho','Leopoldo','Celso','Sarah','Arthur','Mauro','Cleiton'] and not any(d for n,d in ns if n not in ocup0) and all(d for n,d in ns if n in ocup0), ns)
      await pg.click("#g-nomes [data-nome=Mauro]"); await pg.wait_for_selector("#g-senha1")
      chk("passo 3: mostra o usuário que a pessoa vai usar (mauro)", "mauro" in await pg.inner_text("#g-usuario-info"))
      await pg.fill("#g-senha1","curta"); await pg.fill("#g-senha2","curta"); await pg.click("#g-enviar"); chk("senha curta: avisa", "8 caracteres" in await pg.inner_text("#g-erro"))
      await pg.fill("#g-senha1","SenhaForte123"); await pg.fill("#g-senha2","SenhaForte124"); await pg.click("#g-enviar"); chk("senhas diferentes: avisa", "não são iguais" in await pg.inner_text("#g-erro"))
      await pg.fill("#g-senha2","SenhaForte123"); await pg.click("#g-enviar"); await pg.wait_for_selector("#g-atualizar", timeout=30000)
      txt=await pg.inner_text("#gate"); chk("cria e já entra: 'Aguardando liberação', chamando pelo nome e mostrando o usuário", "Aguardando liberação" in txt and "Olá, Mauro" in txt and "Seu usuário: mauro" in txt, txt[:120])
      r=sql("select papel, nome_equipe, pedido_area, (select count(*) from public.acessos a where a.pessoa_id=p.id) ac from public.pessoas p where usuario='mauro'")[0]
      chk("no banco: sem papel de trabalho, sem acesso, com o pedido anotado", r=={'papel':'leitor','nome_equipe':'Mauro','pedido_area':'asc','ac':0}, r)
      await ctx.close()
      print("\n######## NOME NÃO REPETE")
      ctx=await b.new_context(**dev); pg=await ctx.new_page(); await pg.goto(URL); await pg.wait_for_selector("#g-criar"); await pg.click("#g-criar"); await pg.wait_for_selector("#g-areas"); await pg.click("#g-areas [data-area=asc]"); await pg.wait_for_selector("#g-nomes")
      ns=await pg.evaluate("Object.fromEntries([...document.querySelectorAll('#g-nomes .op')].map(b=>[b.dataset.nome, b.disabled]))"); chk("o Mauro já aparece como 'já tem perfil' (desativado) e os outros seguem livres", ns['Mauro'] and not ns['Celso'] and "já tem perfil" in await pg.inner_text("#g-nomes [data-nome=Mauro]"), ns)
      await ctx.close()
      chk("tentar o mesmo nome pelo servidor: recusado (409)", api({"acao":"criar","area":"asc","nome":"Mauro","senha":"SenhaForte123"}).status_code==409)
      r=api({"acao":"criar","area":"fed","nome":"Arthur","senha":"SenhaForte123"}); chk("Arthur cria pela FAF", r.status_code==200 and r.json()['usuario']=='arthur', r.text[:100])
      o=api({"acao":"opcoes"}).json(); bm=[n for a in o['areas'] if a['sigla']=='BM' for n in a['nomes'] if n['nome']=='Arthur'][0]; chk("a mesma pessoa não cria de novo pela BM (Arthur aparece 'já tem perfil' lá)", bm['ocupado'])
      try: u=requests.post(f"https://api.supabase.com/v1/projects/{REF}/database/query", headers=M, json={"query":"update public.pessoas set nome_equipe='Mauro' where usuario='admin'"}); chk("o banco também não deixa duas contas com o mesmo nome", u.status_code>=400 or 'duplicate' in u.text.lower() or 'unique' in u.text.lower(), u.text[:100])
      finally: sql("update public.pessoas set nome_equipe='Admin' where usuario='admin'")
      print("\n######## ADMIN LIBERA / RECUSA")
      ctx=await b.new_context(**dev); A=await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e))); A.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
      await A.goto(URL); await A.wait_for_selector("#g-usuario"); await A.fill("#g-usuario","admin"); await A.fill("#g-senha",ADMIN); await A.click("#g-entrar"); await A.wait_for_selector("#tabbar", state="visible", timeout=30000); await A.wait_for_timeout(2500)
      t=await A.evaluate("(document.getElementById('pedidosT')||{}).textContent||''"); chk("ao entrar, o admin recebe o aviso de quem pediu acesso", "2 pessoas pediram acesso" in t, t)
      await A.click("#tabbar [data-view=mais]"); await A.click(".mtabs button:has-text('Pessoas')"); await A.wait_for_selector("[data-pedido='mauro']")
      topo=await A.evaluate("[...document.querySelectorAll('#pessoasLista > [data-pessoa]')].slice(0,2).map(x=>x.dataset.pessoa).sort()"); chk("os pedidos ficam no topo da lista, com 'Liberar na BM'", topo==['arthur','mauro'] and "Liberar na BM" in await A.inner_text("[data-pedido='mauro']"), topo)
      await A.click("[data-liberar='mauro']"); await A.wait_for_timeout(2500)
      r=sql("select papel, pedido_area, (select string_agg(area_id,',') from public.acessos a where a.pessoa_id=p.id) ac from public.pessoas p where usuario='mauro'")[0]; chk("Liberar: vira Membro da BM e o pedido some", r=={'papel':'membro','pedido_area':None,'ac':'asc'}, r)
      await A.click("#tabbar [data-view=mais]"); await A.click(".mtabs button:has-text('Pessoas')"); await A.wait_for_selector("[data-recusar='arthur']"); await A.click("[data-recusar='arthur']"); await A.wait_for_timeout(2500)
      chk("Recusar: apaga o perfil do Arthur e o nome volta a ficar livre", sql("select count(*) n from public.pessoas where usuario='arthur'")[0]['n']==0 and not [n for a in api({"acao":"opcoes"}).json()['areas'] for n in a['nomes'] if n['nome']=='Arthur' and n['ocupado']])
      await ctx.close()
      print("\n######## A PESSOA ENTRA")
      ctx=await b.new_context(**dev); pg=await ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
      await pg.goto(URL); await pg.wait_for_selector("#g-usuario"); await pg.fill("#g-usuario","mauro"); await pg.fill("#g-senha","SenhaForte123"); await pg.click("#g-entrar"); await pg.wait_for_selector("#tabbar", state="visible", timeout=30000); await pg.wait_for_timeout(3000)
      chk("liberado, ele entra direto: NÃO pergunta 'Quem é você?' (a conta já é dele)", not await pg.evaluate("!!document.getElementById('whoDlg')"))
      await pg.click("#tabbar [data-view=minhas]"); await pg.wait_for_timeout(1000); chk("em Minhas aparece 'Olá, Mauro'", "Olá, Mauro" in await pg.inner_text("#view"), (await pg.inner_text("#view"))[:60])
      await ctx.close()
      print("\n######## CAMINHO ANTIGO (código) SEGUE PRA TESTES")
      r=requests.post(BASE+"/functions/v1/criar-perfil", headers=AN, json={"nome":"Teste Legado","usuario":"tst.leg","senha":"SenhaForte123","codigo":CODIGO}); chk("com o código da equipe ainda cria (uso de testes/admin)", r.status_code==200, r.text[:80])
      chk("sem código e sem ação: recusado", requests.post(BASE+"/functions/v1/criar-perfil", headers=AN, json={"nome":"X","usuario":"tst.zz","senha":"SenhaForte123"}).status_code==403)
    finally:
      limpar(); print("\nerros de JS:", errs, "| restos:", sql("select count(*) n from public.pessoas where usuario in ('mauro','arthur','tst.leg')")[0]['n'], "| admin:", sql("select nome_equipe from public.pessoas where usuario='admin'")[0]['nome_equipe'])
      print(f"RESULTADO: {sum(res)} de {len(res)}"); await b.close()
asyncio.run(main())
