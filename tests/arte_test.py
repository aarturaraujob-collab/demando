"""Teste das demandas de arte no site publicado. Uso: SB=<token> ADMIN_SENHA=<..> python3 tests/arte_test.py"""
import asyncio, os, requests, datetime
from playwright.async_api import async_playwright
SB=os.environ['SB']; ADM=os.environ['ADMIN_SENHA']; REF='uaakiytxphmtwsthooih'
sql=lambda q: requests.post(f"https://api.supabase.com/v1/projects/{REF}/database/query", headers={"Authorization":"Bearer "+SB,"User-Agent":"t"}, json={"query":q}).json()
URL="https://aarturaraujob-collab.github.io/demando/app/index.html"; hoje=datetime.date.today().isoformat(); res=[]
def chk(n,c,d=""): res.append(bool(c)); print(("  ✅ " if c else "  ❌ ")+n+(" — "+str(d)[:150] if d else ""))
async def novo(pg, titulo, arte):
    await pg.click(".tab-plus"); await pg.click("#plusMenu .pm-i[data-op=new]"); await pg.wait_for_selector("#fTitulo")
    await pg.fill("#fTitulo", titulo); await pg.fill("#fPrazo", hoje)
    if arte: await pg.click("#fArte button:has-text('Arte (designer)')")
    await pg.click("#saveBtn"); await pg.wait_for_timeout(2500)
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); errs=[]; ctx=await b.new_context(viewport={"width":390,"height":844}); A=await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
    try:
      sql("delete from public.demandas where titulo like 'ARTE-T%'")
      await A.goto(URL); await A.wait_for_selector("#g-usuario"); await A.fill("#g-usuario","admin"); await A.fill("#g-senha",ADM); await A.click("#g-entrar"); await A.wait_for_selector("#tabbar", state="visible", timeout=25000); await A.wait_for_timeout(1500)
      chk("aba Artes no menu", await A.locator("#tabbar [data-view=artes]").count()==1)
      await A.click("#tabbar [data-view=board]"); await novo(A,"ARTE-T comum",False)
      await A.click("#tabbar [data-view=artes]"); await A.wait_for_timeout(600); await novo(A,"ARTE-T arte",True)
      r=sql("select titulo, arte from public.demandas where titulo like 'ARTE-T%' order by titulo"); chk("gravou arte=true só na de arte", [(x['titulo'],x['arte']) for x in r]==[("ARTE-T arte",True),("ARTE-T comum",False)], r)
      t=await A.locator("#view").inner_text(); chk("aba Artes mostra a arte e não a comum", "ARTE-T arte" in t and "ARTE-T comum" not in t)
      await A.click("#tabbar [data-view=board]"); await A.wait_for_timeout(600); t=await A.locator("#view").inner_text(); chk("Quadro mostra a comum e não a arte", "ARTE-T comum" in t and "ARTE-T arte" not in t)
      await A.click("#tabbar [data-view=today]"); await A.wait_for_timeout(600); t=await A.locator("#view").inner_text(); chk("Início não mostra a arte", "ARTE-T arte" not in t)
      await A.screenshot(path="/tmp/arte_board.png")
      chk("sem erro de JS", not errs, errs)
    finally:
      sql("delete from public.demandas where titulo like 'ARTE-T%'"); await b.close()
  print(f"{sum(res)}/{len(res)}"); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
