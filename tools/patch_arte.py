#!/usr/bin/env python3
"""Demandas de arte: aba própria 'Artes' (mesmo quadro, só as artes) e botão 'Arte (designer)' no formulário.
Aplica sobre o HTML já gerado: python3 tools/patch_arte.py app   (build_app.py também chama aplicar())"""
import sys, os, re, hashlib, shutil

def _rep(h, a, b, c=1):
    assert h.count(a) == c, (h.count(a), a[:80]); return h.replace(a, b)

def aplicar(h):
    # estado + filtro: na aba Artes só entram as artes; nas outras, só as demais
    h = _rep(h, '  let checklist = [], fStatus = "A fazer", fPri = "Média", calMonth = null, calSel = null;',
        '  let checklist = [], fStatus = "A fazer", fPri = "Média", calMonth = null, calSel = null, fArte = "Demanda comum";\n'
        '  const ARTE_OPC = ["Demanda comum", "Arte (designer)"];\n'
        '  function refItems(){ if (rawItems) items = rawItems.filter(i => areaIds().includes(i.frente) && (view === "today" || !!i.arte === (view === "artes"))); }')
    h = _rep(h, 'items = rawItems.filter(i => areaIds().includes(i.frente));', 'refItems();', 2)
    h = _rep(h, 'view = v; calSel = null; savePrefs(); render(); scrollTopApp();', 'view = v; calSel = null; refItems(); savePrefs(); render(); scrollTopApp();')
    # menu
    h = _rep(h, 'const VIEWS = [["today","Início"],["board","Quadro"],["month","Mês"]];', 'const VIEWS = [["today","Início"],["board","Quadro"],["artes","Artes"],["month","Mês"]];')
    h = _rep(h, '  const IC = {\n', '  const IC = {\n    artes:\'<path d="M12 3a9 9 0 1 0 0 18c1.2 0 1.8-.8 1.8-1.7 0-.6-.3-1-.5-1.4-.3-.4-.5-.8-.5-1.3 0-.9.7-1.6 1.6-1.6H17a4 4 0 0 0 4-4c0-4.4-4-8-9-8z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="15" cy="7" r="1"/>\',\n')
    h = _rep(h, 'board:renderBoard, agenda:renderAgenda', 'board:renderBoard, artes:renderBoard, agenda:renderAgenda')
    h = _rep(h, 'board:"Quadro", agenda:"Agenda"', 'board:"Quadro", artes:"Artes", agenda:"Agenda"')
    # formulário
    h = _rep(h, '<label class="fl">Tipo<select id="fTipo"></select></label>',
        '<div class="fl"><span>Esta demanda é de</span><div class="pills" id="fArte" role="group" aria-label="Demanda de arte"></div></div>\n        <label class="fl">Tipo<select id="fTipo"></select></label>')
    h = _rep(h, 'fPri = src.prioridade || "Média"; pills($("#fPri"), PRIS, fPri, v => fPri = v);',
        'fPri = src.prioridade || "Média"; pills($("#fPri"), PRIS, fPri, v => fPri = v);\n'
        '    fArte = ARTE_OPC[(it ? it.arte : view === "artes") ? 1 : 0]; pills($("#fArte"), ARTE_OPC, fArte, v => fArte = v);')
    h = _rep(h, 'prioridade: fPri, solicitante: $("#fSolic").value.trim(),', 'prioridade: fPri, arte: fArte === ARTE_OPC[1], solicitante: $("#fSolic").value.trim(),')
    # aprovação de solicitação: marcar como arte
    h = _rep(h, 'el("option",{value:p}, "Prioridade " + p.toLowerCase())));',
        'el("option",{value:p}, "Prioridade " + p.toLowerCase())));\n'
        '      const arteCk = el("input",{type:"checkbox", "data-arte":s.protocolo}); arteCk.checked = s.tipos.some(t => t === "Card / arte" || t === "Material impresso");\n'
        '      const arteLb = el("label",{class:"hint", style:"display:flex;gap:8px;align-items:center"}, arteCk, "Demanda de arte (vai para a aba Artes, do designer)");')
    h = _rep(h, '        prio,\n', '        prio, arteLb,\n')
    h = _rep(h, 'p_prioridade:prio.value}', 'p_prioridade:prio.value, p_arte:arteCk.checked}')
    h = _rep(h, 'toast("Aprovada: virou demanda da BM")', 'toast(arteCk.checked ? "Aprovada: virou arte, na aba Artes" : "Aprovada: virou demanda da BM")')
    return h

if __name__ == "__main__":
    pasta = sys.argv[1]; p = os.path.join(pasta, "index.html"); h = open(p, encoding="utf-8").read()
    ant = re.search(r'window.__BUILD="([0-9a-f]{10})"', h).group(1)
    h = aplicar(h.replace(ant, "__BUILD_ID__"))
    aqui = os.path.dirname(os.path.abspath(__file__))
    bid = hashlib.sha1((h + "".join(open(os.path.join(aqui, f), encoding="utf-8").read() for f in ("adapter.js", "config.js", "pwa/sw.js"))).encode()).hexdigest()[:10]
    open(p, "w", encoding="utf-8").write(h.replace("__BUILD_ID__", bid)); open(os.path.join(pasta, "versao.json"), "w").write('{"v":"%s"}' % bid)
    shutil.copy(os.path.join(aqui, "adapter.js"), os.path.join(pasta, "adapter.js")); print("ok", ant, "->", bid)
