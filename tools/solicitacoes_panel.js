  /* ---------- Solicitações (só admin): pedidos que as secretarias fizeram na Central. Eles já entram no quadro da BM (A fazer, sem equipe). ---------- */
  async function panelSolic(box){
    const sbc = window.DEMANDO_API.sb;
    box.append(el("p",{class:"hint", style:"margin-bottom:12px"},"Os pedidos das secretarias (link: /demando/app/central/) entram direto no quadro da BM, em A fazer e sem equipe. Aqui você vê quem pediu e o contato. Escale a equipe pela própria demanda."));
    const lista = el("div",{class:"list dml", id:"solicLista"}); box.append(lista);
    const r = await sbc.from("solicitacoes").select("*").order("criado_em",{ascending:false}).limit(60);
    if (r.error){ lista.append(el("p",{class:"hint"},"Não deu pra carregar agora.")); return; }
    if (!r.data.length){ lista.append(el("p",{class:"hint", id:"solicVazia"},"Nenhum pedido das secretarias ainda.")); return; }
    const ids = r.data.map(s => s.demanda_id).filter(Boolean), dm = {};
    if (ids.length){ const d = await sbc.from("demandas").select("id,status,equipe,cancelada_em").in("id", ids); (d.data || []).forEach(x => dm[x.id] = x); }
    const br = s => s ? s.slice(8,10) + "/" + s.slice(5,7) : "";
    const zapF = z => { const d = String(z || "").replace(/\D/g,"").replace(/^55(?=\d{10,11}$)/,""); return d.length === 11 ? "(" + d.slice(0,2) + ") " + d.slice(2,7) + "-" + d.slice(7) : d.length === 10 ? "(" + d.slice(0,2) + ") " + d.slice(2,6) + "-" + d.slice(6) : z; };
    r.data.forEach(s => {
      const d = dm[s.demanda_id], sit = !d ? "" : d.cancelada_em ? "Cancelada" : d.status + ((d.equipe || []).length ? "" : " · sem equipe");
      const quando = s.evento_data ? "Evento: " + br(s.evento_data) + (s.evento_hora ? " às " + s.evento_hora.slice(0,5) : "") + (s.evento_local ? " · " + s.evento_local : "") : (s.prazo ? "Entrega até " + br(s.prazo) : "");
      lista.append(el("div",{class:"rw dm" + (d && !d.cancelada_em && d.status === "A fazer" && !(d.equipe || []).length ? " today" : ""), style:"flex-direction:column;align-items:stretch;gap:8px;cursor:default", "data-solic":s.protocolo},
        el("div",null, el("b",{style:"font-size:16px"}, s.titulo), el("div",{class:"hint"}, s.secretaria + " · " + s.solicitante + " · " + s.protocolo)),
        el("div",{class:"hint"}, s.tipos.join(", ") + (quando ? " · " + quando : "")),
        el("div",null, s.descricao),
        s.link ? el("a",{href:s.link, target:"_blank", rel:"noopener"}, "Anexos") : null,
        el("a",{href:"https://wa.me/55" + s.whatsapp.replace(/\D/g,"").replace(/^55/,""), target:"_blank", rel:"noopener"}, "WhatsApp " + zapF(s.whatsapp)),
        sit ? el("div",{class:"hint", "data-situacao":s.protocolo}, "Na BM: " + sit) : null));
    });
  }
