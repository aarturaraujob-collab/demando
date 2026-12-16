  /* ---------- Solicitações (só admin): pedidos da Central. Só entram no Demandô depois que você aprova ---------- */
  async function panelSolic(box){
    const sbc = window.DEMANDO_API.sb;
    box.append(el("p",{class:"hint", style:"margin-bottom:12px"},"Pedidos das secretarias (link: /demando/app/central/). Aprovar cria a demanda da BM em A fazer. Devolver pede o motivo e a secretaria vê."));
    const lista = el("div",{class:"list dml", id:"solicLista"}); box.append(lista);
    const r = await sbc.from("solicitacoes").select("*").order("criado_em",{ascending:false}).limit(80);
    if (r.error){ lista.append(el("p",{class:"hint"},"Não deu pra carregar agora.")); return; }
    const zapF = z => { const d = String(z || "").replace(/\D/g,"").replace(/^55(?=\d{10,11}$)/,""); return d.length === 11 ? "(" + d.slice(0,2) + ") " + d.slice(2,7) + "-" + d.slice(7) : d.length === 10 ? "(" + d.slice(0,2) + ") " + d.slice(2,6) + "-" + d.slice(6) : d; };
    const br = s => s ? s.slice(8,10) + "/" + s.slice(5,7) : "";
    const novas = r.data.filter(s => s.status === "recebida").reverse(), tratadas = r.data.filter(s => s.status !== "recebida").slice(0, 20);
    if (!novas.length) lista.append(el("p",{class:"hint", id:"solicVazia"},"Nenhuma solicitação esperando."));
    novas.forEach(s => {
      const prio = el("select",{"data-prio":s.protocolo}, ...["Média","Alta","Baixa"].map(p => el("option",{value:p}, "Prioridade " + p.toLowerCase())));
      const quando = s.evento_data ? "Evento: " + br(s.evento_data) + (s.evento_hora ? " às " + s.evento_hora.slice(0,5) : "") + (s.evento_local ? " · " + s.evento_local : "") : "";
      lista.append(el("div",{class:"rw dm today", style:"flex-direction:column;align-items:stretch;gap:10px;cursor:default", "data-solic":s.protocolo},
        el("div",null, el("b",{style:"font-size:16px"}, s.titulo), el("div",{class:"hint"}, s.secretaria + " · " + s.solicitante + " · " + s.protocolo)),
        el("div",{class:"hint"}, s.tipos.join(", ")),
        el("div",null, s.descricao),
        quando ? el("div",{class:"hint"}, quando) : null,
        s.prazo ? el("div",{class:"hint"}, "Entrega até " + br(s.prazo)) : null,
        s.link ? el("a",{href:s.link, target:"_blank", rel:"noopener"}, "Anexos") : null,
        s.obs ? el("div",{class:"hint"}, s.obs) : null,
        el("a",{href:"https://wa.me/55" + s.whatsapp.replace(/\D/g,"").replace(/^55/,""), target:"_blank", rel:"noopener"}, "WhatsApp " + zapF(s.whatsapp)),
        prio,
        el("div",{style:"display:flex;gap:10px;flex-wrap:wrap"},
          el("button",{type:"button", class:"btn pri", "data-aprovar":s.protocolo, onclick:async e => { e.currentTarget.disabled = true;
            const a = await sbc.rpc("aprovar_solicitacao",{p_id:s.id, p_prioridade:prio.value}); if (a.error){ e.currentTarget.disabled = false; return toast("Não deu pra aprovar."); }
            toast("Aprovada: virou demanda da BM"); tSolic = 0; renderMais(); }}, "Aprovar"),
          el("button",{type:"button", class:"btn", "data-recusar-sol":s.protocolo, onclick:async e => { const m = prompt("Motivo da devolução (a secretaria vai ver):"); if (!m || m.trim().length < 3) return;
            e.currentTarget.disabled = true; const a = await sbc.rpc("recusar_solicitacao",{p_id:s.id, p_motivo:m}); if (a.error){ e.currentTarget.disabled = false; return toast("Não deu pra devolver."); }
            toast("Devolvida"); tSolic = 0; renderMais(); }}, "Devolver"))));
    });
    if (tratadas.length){
      lista.append(el("p",{class:"sec-l", style:"margin-top:14px"}, "Já tratadas"));
      tratadas.forEach(s => lista.append(el("div",{class:"rw dm", style:"cursor:default", "data-tratada":s.protocolo}, el("div",null, el("b",null, s.titulo), el("div",{class:"hint"}, s.secretaria + " · " + s.protocolo + " · " + (s.status === "aprovada" ? "Aprovada" : "Recusada" + (s.motivo ? ": " + s.motivo : "")))))));
    }
  }
