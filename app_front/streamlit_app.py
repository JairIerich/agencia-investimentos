"""Front-end fase-base (Streamlit) — consome a API /v1. Mobile-ish simples.

Requisito de produção: autenticação robusta, billing e SEO têm limitações no
Streamlit — decisão formal na Sprint 5 (migração React/Next se necessário).
"""
import os

import httpx
import streamlit as st

API = os.environ.get("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Agência de Investimentos", page_icon="📈", layout="wide")
st.caption("⚠️ Conteúdo educacional e informativo. Não é recomendação de investimento.")


def api(metodo: str, rota: str, token: str | None = None, **kwargs):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        r = httpx.request(metodo, f"{API}/v1{rota}", headers=headers,
                          timeout=30, **kwargs)
        if r.status_code == 204:
            return r
        return r
    except httpx.HTTPError as e:
        st.error(f"API indisponível: {e}")
        return None


# ---- sessão -----------------------------------------------------------------
if "token" not in st.session_state:
    st.session_state.token = None
if "uid" not in st.session_state:
    st.session_state.uid = None

aba = st.sidebar.radio("Menu", ["Entrar", "Dashboard", "Simulador", "Chat IA", "Cotações"],
                       disabled=st.session_state.token is None and True or False)

# ---- login/cadastro ------------------------------------------------------------
if st.session_state.token is None:
    st.title("📈 Agência de Investimentos Inteligente")
    st.write("Entenda a sua carteira: ações, FIIs, renda fixa e ativos dos EUA, "
             "com uma IA que **explica** (não aconselha).")
    t1, t2 = st.tabs(["Entrar", "Criar conta"])
    with t1:
        email = st.text_input("E-mail", key="le")
        senha = st.text_input("Senha", type="password", key="ls")
        if st.button("Entrar", type="primary") and email and senha:
            r = api("POST", "/auth/login", json={"email": email, "senha": senha})
            if r and r.status_code == 200:
                st.session_state.token = r.json()["access_token"]
                st.session_state.uid = r.json()["usuario_id"]
                st.rerun()
            elif r:
                st.error(r.json().get("erro", "falha no login"))
    with t2:
        nome = st.text_input("Nome", key="cn")
        email2 = st.text_input("E-mail", key="ce")
        senha2 = st.text_input("Senha (mín. 8)", type="password", key="cs")
        if st.button("Criar conta") and email2 and senha2 and nome:
            r = api("POST", "/auth/cadastro", json={"email": email2, "senha": senha2, "nome": nome})
            if r and r.status_code == 201:
                st.session_state.token = r.json()["access_token"]
                st.session_state.uid = r.json()["usuario_id"]
                st.rerun()
            elif r:
                st.error(r.json().get("detail", r.json().get("erro", "falha")))
    st.stop()

T = st.session_state.token

# ---- dashboard -----------------------------------------------------------------
if aba == "Dashboard":
    st.title("📊 Minhas carteiras")
    c1, c2 = st.columns([3, 1])
    with c1:
        nome_nova = st.text_input("Nova carteira")
    with c2:
        st.write("")
        if st.button("Criar") and nome_nova:
            r = api("POST", "/carteiras", token=T, json={"nome": nome_nova})
            if r and r.status_code == 201:
                st.rerun()
            elif r:
                st.error(r.json().get("erro", "erro ao criar"))
    st.divider()
    st.subheader("Relatórios e importação")
    r = api("GET", "/carteiras", token=T)
    if r and r.status_code == 200:
        carteiras = r.json()
        for c in carteiras:
            c1, c2, c3 = st.columns([2, 1, 1])
            c1.markdown(f"**{c['nome']}** · moeda base {c['moeda_base']}")
            csv_r = api("GET", f"/carteiras/{c['id']}/relatorio.csv", token=T)
            if csv_r and csv_r.status_code == 200:
                c2.download_button("⬇️ CSV", csv_r.text,
                                   file_name=f"{c['nome']}.csv", mime="text/csv")
            pdf_r = api("GET", f"/carteiras/{c['id']}/relatorio.pdf", token=T)
            if pdf_r and pdf_r.status_code == 200:
                c3.download_button("⬇️ PDF", pdf_r.content,
                                   file_name=f"{c['nome']}.pdf", mime="application/pdf")
        st.divider()
        st.subheader("Importar transações (CSV)")
        carteira_alvo = st.selectbox("Carteira", [c["nome"] for c in carteiras])
        arquivo = st.file_uploader("CSV: tipo,ticker,quantidade,preco_unit,valor_total,taxas,moeda,data",
                                   type="csv")
        if st.button("Importar") and arquivo and carteira_alvo:
            cid_alvo = next(c["id"] for c in carteiras if c["nome"] == carteira_alvo)
            imp = api("POST", f"/carteiras/{cid_alvo}/transacoes/csv", token=T,
                      files={"arquivo": (arquivo.name, arquivo.getvalue(), "text/csv")})
            if imp and imp.status_code == 201:
                d = imp.json()
                st.success(f"{d['importados']} importados · {d['duplicados']} duplicados ignorados"
                           + (f" · {len(d['erros'])} erros" if d["erros"] else ""))
                for e in d["erros"][:5]:
                    st.caption(e)
            elif imp:
                st.error(imp.json().get("erro", "erro no import"))
    elif r:
        st.error(r.json().get("erro", "erro"))

# ---- simulador -----------------------------------------------------------------
elif aba == "Simulador":
    st.title("🧮 Simulador de juros compostos")
    col = st.columns(4)
    saldo = col[0].number_input("Saldo inicial (R$)", 0.0, step=100.0)
    aporte = col[1].number_input("Aporte mensal (R$)", 0.0, step=50.0)
    taxa = col[2].number_input("Taxa mensal (%)", 0.0, step=0.25)
    meses = col[3].slider("Meses", 1, 360, 12)
    if st.button("Simular", type="primary"):
        r = api("POST", "/simulacoes/juros-compostos", token=T,
                json={"saldo_inicial": str(saldo), "aporte_mensal": str(aporte),
                      "taxa_mensal_pct": str(taxa), "meses": meses})
        if r and r.status_code == 200:
            d = r.json()
            st.metric("Saldo final", f"R$ {d['saldo_final']}")
            if "taxa_real_mensal_pct" in d:
                st.caption(f"Taxa real (descontada a inflação): {d['taxa_real_mensal_pct']}%/mês")
            st.line_chart({"meses": list(range(1, len(d["saldos_por_mes"]) + 1)),
                           "saldo": [float(v) for v in d["saldos_por_mes"]]})
        elif r:
            st.error(r.json().get("erro", "erro na simulação"))

# ---- chat IA -------------------------------------------------------------------
elif aba == "Chat IA":
    st.title("🤖 IA companheira")
    st.caption("Explica conceitos, lê sua carteira e calcula cenários. "
               "NÃO emite recomendação de investimento (norma CVM).")

    # Configuração de IA do próprio usuário (BYO-key)
    with st.expander("⚙️ Configurar IA (use a SUA chave — opcional)"):
        st.caption("A chave fica só na memória desta sessão do navegador. "
                   "Não é salva no site, no banco nem em logs.")
        c1, c2 = st.columns(2)
        provedor = c1.selectbox("Provedor", ["gemini", "openrouter", "openai-compat"])
        modelo = c2.text_input("Modelo", value="gemini-2.0-flash" if provedor == "gemini"
                               else "google/gemini-2.0-flash-001")
        chave_ia = st.text_input("Chave de API", type="password")
        base_url = None
        if provedor == "openai-compat":
            base_url = st.text_input("Base URL (ex.: https://api.groq.com/openai/v1)")
        if st.button("Usar esta IA nesta sessão") and chave_ia:
            st.session_state.ia_cfg = {"provedor": provedor, "modelo": modelo,
                                       "chave": chave_ia, "base_url": base_url}
            st.success(f"IA configurada: {provedor} · {modelo}")
    if st.session_state.get("ia_cfg"):
        st.caption(f"IA em uso: {st.session_state['ia_cfg']['provedor']} · "
                   f"{st.session_state['ia_cfg']['modelo']}")

    pergunta = st.text_area("Pergunte algo sobre investimentos")
    if st.button("Enviar", type="primary") and pergunta:
        corpo = {"pergunta": pergunta}
        if st.session_state.get("ia_cfg"):
            corpo["ia"] = st.session_state["ia_cfg"]
        r = api("POST", "/ia/chat", token=T, json=corpo)
        if r and r.status_code == 200:
            d = r.json()
            st.info(d["resposta"])
            st.caption(f"{d['aviso']} · modelo: {d.get('modelo')} · "
                       f"tokens: {d.get('tokens_entrada')}/{d.get('tokens_saida')}")
        elif r:
            st.warning(r.json().get("erro", "IA indisponível"))

# ---- cotações ------------------------------------------------------------------
elif aba == "Cotações":
    st.title("💹 Cotação")
    ticker = st.text_input("Ticker (ex.: PETR4, AAPL)").strip().upper()
    if st.button("Buscar") and ticker:
        r = api("GET", f"/cotacoes/{ticker}", token=T)
        if r and r.status_code == 200:
            d = r.json()
            st.metric(d["ticker"], f"{d['moeda']} {d['preco']}")
            st.caption(f"Fonte: {d['fonte']} · coletado em: {d['coletado_em']}"
                       + (" · do cache" if d.get("cache") else ""))
        elif r:
            st.error(r.json().get("erro", "erro"))
