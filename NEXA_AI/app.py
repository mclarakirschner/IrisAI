import base64
import html
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from services.bot_service import BotServiceError, enviar_mensagem, iniciar_novo_chat
from services.manage_data import (
    ASSISTENTE_NOME,
    HORARIO_TEXTO,
    PROFISSIONAIS,
    SALAO_NOME,
    SERVICOS,
    agora,
    listar_agendamentos,
    status_exibicao,
)

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"

SAUDACAO = (
    f"Olá, eu sou a **{ASSISTENTE_NOME}**, concierge do {SALAO_NOME}. "
    "Posso agendar, consultar, remarcar ou cancelar o seu horário. Como posso ajudar?"
)

DIAS = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo")


# --------------------------------------------------------------------------- #
# Imagem
# --------------------------------------------------------------------------- #
def obter_foto():
    """Se existir assets/salao.(jpg|jpeg|png|webp), usa a foto do próprio salão."""
    tipos = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    for nome in ("salao.jpg", "salao.jpeg", "salao.png", "salao.webp"):
        caminho = ASSETS_DIR / nome
        if caminho.exists():
            b64 = base64.b64encode(caminho.read_bytes()).decode("utf-8")
            return f"data:{tipos[caminho.suffix.lower()]};base64,{b64}"
    return None


def gerar_arte() -> str:
    """Ilustração: espelho de mão em um arco, com folhas. Usada quando não há foto."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 420" fill="none">
  <path d="M40 420 V200 a140 140 0 0 1 280 0 V420 Z" fill="#F3DEDF"/>
  <path d="M62 420 V200 a118 118 0 0 1 236 0 V420" stroke="#B86B77" stroke-opacity="0.55" stroke-width="2"/>
  <ellipse cx="180" cy="205" rx="58" ry="76" fill="#DCE9E2" stroke="#B86B77" stroke-width="7"/>
  <path d="M146 172 Q152 148 178 142" stroke="#FFFFFF" stroke-width="6" stroke-linecap="round"/>
  <rect x="166" y="278" width="28" height="12" rx="6" fill="#9E5460"/>
  <rect x="171" y="286" width="18" height="76" rx="9" fill="#B86B77"/>
  <ellipse cx="88" cy="362" rx="12" ry="44" transform="rotate(-18 88 362)" fill="#7FA08F"/>
  <ellipse cx="118" cy="374" rx="10" ry="34" transform="rotate(14 118 374)" fill="#9DB9A9"/>
  <ellipse cx="64" cy="380" rx="9" ry="30" transform="rotate(-38 64 380)" fill="#5F8571"/>
  <ellipse cx="272" cy="362" rx="12" ry="44" transform="rotate(18 272 362)" fill="#7FA08F"/>
  <ellipse cx="242" cy="374" rx="10" ry="34" transform="rotate(-14 242 374)" fill="#9DB9A9"/>
  <ellipse cx="296" cy="380" rx="9" ry="30" transform="rotate(38 296 380)" fill="#5F8571"/>
  <path d="M92 98 Q94 116 112 118 Q94 120 92 138 Q90 120 72 118 Q90 116 92 98 Z" fill="#B86B77" fill-opacity="0.8"/>
  <path d="M270 140 Q272 152 284 154 Q272 156 270 168 Q268 156 256 154 Q268 152 270 140 Z" fill="#B86B77" fill-opacity="0.65"/>
</svg>"""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("utf-8")


FOTO_URI = obter_foto()
ARTE_URI = FOTO_URI or gerar_arte()
ARTE_CLASSE = "panel-art foto" if FOTO_URI else "panel-art"

st.set_page_config(
    page_title=f"{SALAO_NOME} | Agendamento",
    page_icon="✂️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Jost:wght@300;400;500;600&display=swap');

:root {
    color-scheme: light;
    --forest: #1F3B34;
    --forest-2: #17302A;
    --rose: #B86B77;
    --rose-dark: #9E5460;
    --blush: #F6E7E8;
    --paper: #F7F5F6;
    --surface: #FFFFFF;
    --line: #E6E0E2;
    --text: #22302C;
    --muted: #6F7C77;
    --sage: #BFD0C8;
}

/* ================= Base ================= */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: var(--paper) !important;
    color: var(--text) !important;
}
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp textarea,
.stApp input, .stApp h1, .stApp h2, .stApp h3 {
    font-family: 'Jost', 'Segoe UI', sans-serif;
}
footer, #MainMenu, [data-testid="stDecoration"],
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent !important; }
.block-container { max-width: 1240px; padding-top: 1.6rem; padding-bottom: 3rem; }

/* ================= Painel do salão ================= */
.panel {
    background: var(--forest); border-radius: 26px; padding: 30px 32px 30px 32px;
    min-height: 700px; display: flex; flex-direction: column;
}
div.panel .wordmark { font-size: 1.35rem; font-weight: 400; letter-spacing: 0.02em; color: #FFFFFF !important; }
.panel .panel-art { display: block; width: 72%; max-width: 300px; margin: 28px auto 26px auto; }
.panel .panel-art.foto {
    aspect-ratio: 4 / 5; object-fit: cover; border-radius: 220px 220px 18px 18px;
}
div.panel .panel-title {
    font-size: 2.15rem; font-weight: 300; line-height: 1.15; letter-spacing: -0.01em;
    color: #FFFFFF !important;
}
div.panel .panel-sub { margin-top: 12px; font-size: 1rem; line-height: 1.55; color: var(--sage) !important; max-width: 360px; }
.panel .facts { margin-top: auto; padding-top: 26px; }
.panel .fact { padding: 13px 0; border-top: 1px solid rgba(255, 255, 255, 0.14); }
div.panel .fact-l { font-size: 0.8rem; color: #8FA79C !important; }
div.panel .fact-v { font-size: 0.98rem; color: #F2F6F4 !important; margin-top: 2px; }

/* ================= Abas ================= */
[role="tablist"], [data-baseweb="tab-list"] { gap: 30px; background: transparent !important; }
[role="tab"], button[data-baseweb="tab"], [data-testid="stTab"] {
    background: transparent !important; padding: 10px 0 12px 0; height: auto;
    color: #4A5A54 !important;
}
[role="tab"] *, button[data-baseweb="tab"] *, [data-testid="stTab"] * {
    color: #4A5A54 !important; font-size: 1.02rem; font-weight: 500;
    font-family: 'Jost', 'Segoe UI', sans-serif;
}
[role="tab"]:hover, [role="tab"]:hover *,
[data-testid="stTab"]:hover, [data-testid="stTab"]:hover * { color: var(--rose-dark) !important; }
[role="tab"][aria-selected="true"], [role="tab"][aria-selected="true"] *,
[data-testid="stTab"][aria-selected="true"], [data-testid="stTab"][aria-selected="true"] * {
    color: var(--forest) !important; font-weight: 600;
}
[data-baseweb="tab-highlight"] { background: var(--rose) !important; height: 2px !important; }
[data-baseweb="tab-border"] { background: var(--line) !important; height: 1px !important; }

/* ================= Botões ================= */
.stApp .stButton button, .stApp .stDownloadButton button {
    background: var(--surface) !important; color: var(--forest) !important;
    border: 1px solid var(--line) !important; border-radius: 999px !important;
    font-weight: 500; font-size: 0.9rem; min-height: 2.5rem; padding: 0.3rem 1.1rem;
    box-shadow: none; transition: border-color .15s, color .15s, background .15s;
}
.stApp .stButton button p, .stApp .stDownloadButton button p { color: inherit !important; font-weight: 500; }
.stApp .stButton button:hover, .stApp .stDownloadButton button:hover {
    border-color: var(--rose) !important; color: var(--rose-dark) !important; background: var(--blush) !important;
}
.stApp .stButton button:focus-visible, .stApp .stDownloadButton button:focus-visible {
    outline: 2px solid var(--rose); outline-offset: 2px;
}

/* ================= Chat ================= */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--surface) !important; border: 1px solid var(--line) !important;
    border-radius: 22px !important;
}
div[data-testid="stChatMessage"] {
    background: transparent !important; border: none !important; box-shadow: none !important;
    padding: 8px 6px; margin: 0 0 4px 0; color: var(--text) !important;
}
div[data-testid="stChatMessage"] p, div[data-testid="stChatMessage"] li,
div[data-testid="stChatMessage"] span, div[data-testid="stChatMessage"] strong,
div[data-testid="stChatMessage"] td, div[data-testid="stChatMessage"] th {
    color: var(--text) !important; font-size: 0.98rem; line-height: 1.6;
}
div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    justify-content: flex-end;
}
div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"],
div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"] {
    flex: 0 1 auto; max-width: 78%; background: var(--blush);
    border-radius: 18px 18px 4px 18px; padding: 10px 18px;
}
[data-testid="stChatMessageAvatarUser"], [data-testid="chatAvatarIcon-user"] { display: none !important; }
[data-testid="stChatMessageAvatarAssistant"], [data-testid="chatAvatarIcon-assistant"] {
    background: var(--rose) !important; color: #fff !important; border-radius: 50% !important;
}
[data-testid="stChatMessageAvatarAssistant"] svg, [data-testid="chatAvatarIcon-assistant"] svg,
[data-testid="stChatMessageAvatarAssistant"] span { fill: #fff !important; color: #fff !important; }

/* ================= Campo de mensagem ================= */
[data-testid="stChatInput"] {
    background: var(--surface) !important; border: 1px solid var(--line) !important;
    border-radius: 999px !important; box-shadow: 0 10px 26px -18px rgba(31, 59, 52, 0.5);
}
[data-testid="stChatInput"] div, [data-testid="stChatInput"] textarea {
    background: var(--surface) !important; color: var(--text) !important;
    border-color: transparent !important; outline: none !important; box-shadow: none !important;
}
[data-testid="stChatInput"] textarea::placeholder { color: #8A9792 !important; opacity: 1; }
[data-testid="stChatInput"]:focus-within {
    border-color: var(--rose) !important;
    box-shadow: 0 0 0 3px rgba(184, 107, 119, 0.18) !important;
}
[data-testid="stChatInputSubmitButton"] { background: var(--rose) !important; color: #fff !important; border-radius: 50% !important; }
[data-testid="stChatInputSubmitButton"]:hover { background: var(--rose-dark) !important; }
[data-testid="stChatInputSubmitButton"] svg { fill: #fff !important; color: #fff !important; }

/* ================= Filtro (radio em formato de pílulas) ================= */
[data-testid="stRadio"] [role="radiogroup"] { gap: 8px; }
[data-testid="stRadio"] label {
    background: var(--surface); border: 1px solid var(--line); border-radius: 999px;
    padding: 4px 16px; cursor: pointer; margin: 0;
}
[data-testid="stRadio"] label > div:first-child { display: none; }
[data-testid="stRadio"] label p { color: var(--text) !important; font-size: 0.9rem; font-weight: 500; }
[data-testid="stRadio"] label:has(input:checked) { background: var(--forest); border-color: var(--forest); }
[data-testid="stRadio"] label:has(input:checked) p { color: #FFFFFF !important; }

/* ================= Agenda ================= */
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); margin: 18px 0 8px 0; }
.kpi { padding: 4px 0 4px 20px; border-left: 1px solid var(--line); }
.kpi:first-child { padding-left: 0; border-left: none; }
div.kpi .kpi-n { font-size: 2.1rem; font-weight: 300; line-height: 1.1; color: var(--forest) !important; font-variant-numeric: tabular-nums; }
div.kpi .kpi-l { font-size: 0.85rem; color: var(--muted) !important; margin-top: 2px; }
div.day-h { font-size: 0.9rem; font-weight: 500; color: var(--muted) !important; margin: 20px 0 8px 2px; }
.apt {
    display: grid; grid-template-columns: 72px 1fr auto; gap: 16px; align-items: center;
    background: var(--surface); border: 1px solid var(--line); border-radius: 16px;
    padding: 14px 18px; margin-bottom: 8px;
}
.apt.off { opacity: 0.6; }
div.apt .apt-t { font-size: 1.25rem; font-weight: 500; color: var(--forest) !important; font-variant-numeric: tabular-nums; }
div.apt .apt-d { font-size: 0.78rem; color: var(--muted) !important; }
div.apt .apt-n { font-weight: 500; color: var(--text) !important; }
div.apt .apt-s { font-size: 0.88rem; color: var(--muted) !important; margin-top: 1px; }
.chip { font-size: 0.78rem; font-weight: 500; padding: 4px 12px; border-radius: 999px; white-space: nowrap; }
.chip.agendado { background: #E3F0E9; color: #2F6B50 !important; }
.chip.cancelado { background: #F8E4E6; color: #A23B49 !important; }
.chip.concluido { background: #E8ECF4; color: #4A5B7C !important; }
div.empty {
    margin-top: 18px; padding: 34px 20px; text-align: center; color: var(--muted) !important;
    border: 1px dashed #D8CFD2; border-radius: 16px; background: rgba(255, 255, 255, 0.6);
}

/* ================= Serviços ================= */
.svc-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-top: 18px; }
.svc {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 15px 18px;
}
div.svc .svc-n { font-weight: 500; color: var(--text) !important; }
div.svc .svc-m { font-size: 0.82rem; color: var(--muted) !important; margin-top: 2px; }
div.svc .svc-p { font-size: 1.05rem; font-weight: 500; color: var(--rose-dark) !important; font-variant-numeric: tabular-nums; }
div.sec-h { font-size: 0.9rem; font-weight: 500; color: var(--muted) !important; margin: 26px 0 8px 2px; }
.team { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 4px 18px; }
.member { display: flex; justify-content: space-between; gap: 12px; padding: 13px 0; border-bottom: 1px solid var(--line); }
.member:last-child { border-bottom: none; }
div.member .mb-n { font-weight: 500; color: var(--text) !important; }
div.member .mb-f { font-size: 0.88rem; color: var(--muted) !important; text-align: right; }

@media (max-width: 800px) {
    .svc-grid { grid-template-columns: 1fr; }
    .panel { min-height: auto; }
    div.panel .panel-title { font-size: 1.8rem; }
    .apt { grid-template-columns: 60px 1fr; }
    .apt .chip { grid-column: 2; justify-self: start; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Utilitários de apresentação
# --------------------------------------------------------------------------- #
def esc(valor) -> str:
    return html.escape(str(valor))


def preco(valor: float) -> str:
    return f"R$ {valor:,.0f}".replace(",", ".")


def lista_pt(itens) -> str:
    itens = list(itens)
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def rotulo_dia(d, hoje) -> str:
    if d == hoje:
        return f"Hoje, {d:%d/%m}"
    if d == hoje + timedelta(days=1):
        return f"Amanhã, {d:%d/%m}"
    return f"{DIAS[d.weekday()]}, {d:%d/%m}"


def carregar_agenda():
    try:
        regs = listar_agendamentos()
    except Exception:
        st.error("Não foi possível carregar a agenda. Verifique o arquivo data/agendamentos.json.")
        return []
    for r in regs:
        r["_d"] = datetime.strptime(r["data"], "%d/%m/%Y").date()
    return regs


# --------------------------------------------------------------------------- #
# Estado
# --------------------------------------------------------------------------- #
if "chat_session" not in st.session_state:
    try:
        st.session_state.chat_session = iniciar_novo_chat()
    except Exception as exc:
        st.error(f"Não foi possível iniciar a {ASSISTENTE_NOME}: {exc}")
        st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": SAUDACAO}]

if "quick_prompt" not in st.session_state:
    st.session_state.quick_prompt = None

# --------------------------------------------------------------------------- #
# Layout
# --------------------------------------------------------------------------- #
col_painel, col_conteudo = st.columns([5, 7], gap="large")

with col_painel:
    st.markdown(
        '<div class="panel">'
        f'<div class="wordmark">{esc(SALAO_NOME)}</div>'
        f'<img class="{ARTE_CLASSE}" src="{ARTE_URI}" alt="">'
        '<div class="panel-title">Seu horário, sem espera.</div>'
        f'<div class="panel-sub">Converse com a {esc(ASSISTENTE_NOME)} para marcar, remarcar ou cancelar o seu atendimento.</div>'
        '<div class="facts">'
        f'<div class="fact"><div class="fact-l">Funcionamento</div><div class="fact-v">{esc(HORARIO_TEXTO)}</div></div>'
        f'<div class="fact"><div class="fact-l">Equipe</div><div class="fact-v">{esc(lista_pt(PROFISSIONAIS))}</div></div>'
        "</div></div>",
        unsafe_allow_html=True,
    )

with col_conteudo:
    aba_chat, aba_agenda, aba_servicos = st.tabs(["Atendimento", "Agenda", "Serviços"])

    # ----------------------------- Atendimento ----------------------------- #
    with aba_chat:
        st.write("")
        q1, q2, q3, _ = st.columns([1, 1.15, 1.4, 0.5])
        if q1.button("Agendar horário", use_container_width=True):
            st.session_state.quick_prompt = "Quero agendar um horário."
        if q2.button("Serviços e valores", use_container_width=True):
            st.session_state.quick_prompt = "Quais são os serviços e valores?"
        if q3.button("Remarcar ou cancelar", use_container_width=True):
            st.session_state.quick_prompt = "Preciso remarcar ou cancelar um horário."

        caixa = st.container(height=430, border=True)
        with caixa:
            for msg in st.session_state.messages:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

        prompt = st.chat_input(f"Escreva para a {ASSISTENTE_NOME}") or st.session_state.quick_prompt
        st.session_state.quick_prompt = None

        if prompt:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with caixa:
                with st.chat_message("user"):
                    st.markdown(prompt)
                with st.chat_message("assistant"):
                    with st.spinner(f"A {ASSISTENTE_NOME} está verificando..."):
                        try:
                            resposta = enviar_mensagem(st.session_state.chat_session, prompt)
                            st.markdown(resposta)
                            st.session_state.messages.append({"role": "assistant", "content": resposta})
                        except BotServiceError as exc:
                            erro = str(exc)
                            st.error(erro)
                            st.session_state.messages.append({"role": "assistant", "content": erro})
                        except Exception:
                            erro = "Não foi possível processar a mensagem. Tente novamente em instantes."
                            st.error(erro)
                            st.session_state.messages.append({"role": "assistant", "content": erro})
            st.rerun()

        if st.button("Nova conversa"):
            st.session_state.chat_session = iniciar_novo_chat()
            st.session_state.messages = [{"role": "assistant", "content": SAUDACAO}]
            st.rerun()

    # -------------------------------- Agenda -------------------------------- #
    with aba_agenda:
        regs = carregar_agenda()
        hoje = agora().date()
        validos = [r for r in regs if r["status"] != "cancelado"]
        n_hoje = sum(1 for r in validos if r["_d"] == hoje)
        n_semana = sum(1 for r in validos if hoje <= r["_d"] <= hoje + timedelta(days=6))
        n_cancel = sum(1 for r in regs if r["status"] == "cancelado")

        st.markdown(
            '<div class="kpis">'
            f'<div class="kpi"><div class="kpi-n">{n_hoje}</div><div class="kpi-l">Atendimentos hoje</div></div>'
            f'<div class="kpi"><div class="kpi-n">{n_semana}</div><div class="kpi-l">Nos próximos 7 dias</div></div>'
            f'<div class="kpi"><div class="kpi-n">{n_cancel}</div><div class="kpi-l">Cancelados</div></div>'
            "</div>",
            unsafe_allow_html=True,
        )

        filtro = st.radio(
            "Período",
            ("Hoje", "Próximos 7 dias", "Todos"),
            index=1,
            horizontal=True,
            label_visibility="collapsed",
            key="filtro_agenda",
        )
        if filtro == "Hoje":
            visiveis = [r for r in regs if r["_d"] == hoje]
        elif filtro == "Próximos 7 dias":
            visiveis = [r for r in regs if hoje <= r["_d"] <= hoje + timedelta(days=6)]
        else:
            visiveis = regs

        if not visiveis:
            st.markdown(
                f'<div class="empty">Nenhum atendimento neste período.<br>'
                f"Peça à {esc(ASSISTENTE_NOME)} para agendar um horário.</div>",
                unsafe_allow_html=True,
            )
        else:
            rotulos = {"agendado": "Agendado", "concluido": "Concluído", "cancelado": "Cancelado"}
            blocos, dia_atual = [], None
            for r in visiveis:
                if r["_d"] != dia_atual:
                    dia_atual = r["_d"]
                    blocos.append(f'<div class="day-h">{esc(rotulo_dia(dia_atual, hoje))}</div>')
                situacao = status_exibicao(r)
                off = " off" if situacao == "cancelado" else ""
                blocos.append(
                    f'<div class="apt{off}">'
                    f'<div><div class="apt-t">{esc(r["hora"])}</div><div class="apt-d">{esc(r["duracao_min"])} min</div></div>'
                    f'<div><div class="apt-n">{esc(r["cliente"])}</div>'
                    f'<div class="apt-s">{esc(r["servico"])} com {esc(r["profissional"])}</div></div>'
                    f'<div class="chip {situacao}">{rotulos[situacao]}</div>'
                    "</div>"
                )
            st.markdown("".join(blocos), unsafe_allow_html=True)

        if regs:
            st.write("")
            tabela = pd.DataFrame(regs).drop(columns=["_d"], errors="ignore")
            st.download_button(
                "Exportar agenda (CSV)",
                data=tabela.to_csv(index=False).encode("utf-8-sig"),
                file_name="agenda_atelie_iris.csv",
                mime="text/csv",
            )

    # ------------------------------- Serviços ------------------------------- #
    with aba_servicos:
        cartoes = "".join(
            f'<div class="svc"><div><div class="svc-n">{esc(s["nome"])}</div>'
            f'<div class="svc-m">{esc(s["duracao_min"])} min</div></div>'
            f'<div class="svc-p">{esc(preco(s["preco"]))}</div></div>'
            for s in SERVICOS.values()
        )
        equipe = "".join(
            f'<div class="member"><div class="mb-n">{esc(nome)}</div><div class="mb-f">{esc(d["funcao"])}</div></div>'
            for nome, d in PROFISSIONAIS.items()
        )
        st.markdown(
            f'<div class="svc-grid">{cartoes}</div>'
            '<div class="sec-h">Equipe</div>'
            f'<div class="team">{equipe}</div>',
            unsafe_allow_html=True,
        )