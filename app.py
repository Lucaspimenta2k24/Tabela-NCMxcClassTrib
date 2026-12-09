"""Painel consultivo NCM/NBS x cClassTrib x CBS, com o visual 'Saffron Aurora / Night'.

Como executar:
    pip install -r requirements.txt
    streamlit run app.py

Os dados vêm de dados_painel.json, gerado por dados.py a partir da calculadora oficial
da Receita Federal. O app recarrega o arquivo sozinho quando ele muda.
"""

import html as H
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import streamlit as st

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR))
import dados  # noqa: E402  (gerador da base, mesma pasta)

st.set_page_config(page_title="NCM/NBS × cClassTrib · Painel CBS", page_icon="🧾",
                   layout="wide", initial_sidebar_state="collapsed")

# ----------------------------------------------------------------- visual

ESTILO = """
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700;800&family=Source+Sans+3:wght@400;600;700&family=Source+Code+Pro:wght@400;600&display=swap');
:root{
  --bg-0:#f4faf7; --bg-1:#e9f4ef;
  --glow-a:rgba(255,138,61,.20); --glow-b:rgba(17,133,109,.14); --glow-c:rgba(107,63,196,.08);
  --grid:rgba(12,66,50,.065); --scan:rgba(255,255,255,.55);
  --glass:rgba(255,255,255,.72); --line:rgba(12,66,50,.12); --line-2:rgba(12,66,50,.20);
  --ink:#0b2119; --ink-2:#2f4d43; --ink-3:#5d7b71;
  --accent:#c23a00; --accent-2:#e8571a; --accent-soft:rgba(194,58,0,.12); --on-accent:#ffffff;
  --teal:#11856d; --teal-soft:rgba(17,133,109,.14); --cyan:#0a6f93; --violet:#6b3fc4;
  --c-int:#3d4f86; --c-int-bg:rgba(61,79,134,.10); --c-int-ln:rgba(61,79,134,.30);
  --c-red:#0a6f93; --c-red-bg:rgba(10,111,147,.10); --c-red-ln:rgba(10,111,147,.30);
  --c-zero:#0b7a52; --c-zero-bg:rgba(11,122,82,.10); --c-zero-ln:rgba(11,122,82,.30);
  --c-out:#6b3fc4; --c-out-bg:rgba(107,63,196,.10); --c-out-ln:rgba(107,63,196,.30);
  --info:#0a6f93; --info-bg:rgba(10,111,147,.08); --info-ln:rgba(10,111,147,.35);
  --warn:#9a4f00; --warn-bg:rgba(255,160,40,.13); --warn-ln:rgba(255,150,30,.45);
  --err:#b42318; --err-bg:rgba(220,38,38,.08); --err-ln:rgba(220,38,38,.35);
  --code:#0b6b57; --th-bg:rgba(12,66,50,.05); --row-hover:rgba(194,58,0,.05);
  --input-bg:rgba(255,255,255,.86); --chip-bg:rgba(255,255,255,.72); --nav-bg:rgba(244,250,247,.80);
  --shadow:0 22px 44px -30px rgba(11,33,25,.38), inset 0 1px 0 rgba(255,255,255,.7);
  --glow:0 0 0 3px var(--accent-soft), 0 12px 30px -14px rgba(194,58,0,.5);
  --font:'Source Sans 3','Helvetica Neue',Arial,sans-serif;
  --display:'Orbitron','Source Sans 3',Arial,sans-serif;
  --mono:'Source Code Pro',ui-monospace,SFMono-Regular,Menlo,monospace;
  --r:18px;
}
@media (prefers-color-scheme:dark){
  :root{
    --bg-0:#030a08; --bg-1:#071512;
    --glow-a:rgba(255,122,61,.22); --glow-b:rgba(63,224,180,.15); --glow-c:rgba(185,146,255,.12);
    --grid:rgba(140,255,220,.045); --scan:rgba(255,255,255,.06);
    --glass:rgba(12,28,23,.62); --line:rgba(140,255,220,.11); --line-2:rgba(140,255,220,.20);
    --ink:#eefcf6; --ink-2:#b5d2c7; --ink-3:#7c9c91;
    --accent:#ff7a3d; --accent-2:#ffb547; --accent-soft:rgba(255,122,61,.16); --on-accent:#120a04;
    --teal:#3fe0b4; --teal-soft:rgba(63,224,180,.14); --cyan:#46d6ff; --violet:#b992ff;
    --c-int:#b9c6ff; --c-int-bg:rgba(185,198,255,.11); --c-int-ln:rgba(185,198,255,.35);
    --c-red:#46d6ff; --c-red-bg:rgba(70,214,255,.11); --c-red-ln:rgba(70,214,255,.35);
    --c-zero:#5cf2b1; --c-zero-bg:rgba(92,242,177,.11); --c-zero-ln:rgba(92,242,177,.35);
    --c-out:#c9a2ff; --c-out-bg:rgba(201,162,255,.12); --c-out-ln:rgba(201,162,255,.35);
    --info:#46d6ff; --info-bg:rgba(70,214,255,.08); --info-ln:rgba(70,214,255,.35);
    --warn:#ffb547; --warn-bg:rgba(255,181,71,.10); --warn-ln:rgba(255,181,71,.42);
    --err:#ff7a7a; --err-bg:rgba(255,107,107,.10); --err-ln:rgba(255,107,107,.42);
    --code:#7af5cf; --th-bg:rgba(255,255,255,.03); --row-hover:rgba(255,122,61,.07);
    --input-bg:rgba(4,14,11,.62); --chip-bg:rgba(255,255,255,.03); --nav-bg:rgba(3,10,8,.72);
    --shadow:0 30px 60px -34px rgba(0,0,0,.9), inset 0 1px 0 rgba(255,255,255,.05);
    --glow:0 0 0 3px rgba(255,122,61,.18), 0 0 34px -6px rgba(255,122,61,.55);
  }
}

/* ----- fundo e estrutura do Streamlit ----- */
[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],footer{visibility:hidden!important;height:0!important}
.stApp{background-color:var(--bg-0)!important;background-image:radial-gradient(1100px 680px at 6% -12%,var(--glow-a),transparent 62%),radial-gradient(900px 620px at 100% 6%,var(--glow-b),transparent 58%),radial-gradient(820px 720px at 52% 118%,var(--glow-c),transparent 62%),linear-gradient(180deg,var(--bg-1),var(--bg-0))!important;background-attachment:fixed!important;color:var(--ink);font-family:var(--font)}
.stApp::before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);background-size:46px 46px;-webkit-mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 25%,transparent 80%);mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 25%,transparent 80%)}
[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:transparent!important}
[data-testid="stMainBlockContainer"],.block-container{position:relative;z-index:1;max-width:1220px!important;padding-top:1.2rem!important;padding-bottom:2rem!important}

/* ----- cabeçalho ----- */
.hero{position:relative;overflow:hidden;padding:6px 0 22px}
.hero::after{content:"";position:absolute;left:0;right:0;bottom:0;height:1px;background:linear-gradient(90deg,transparent,var(--accent),var(--teal),transparent);opacity:.8}
.scan{position:absolute;top:0;bottom:0;left:-40%;width:34%;background:linear-gradient(90deg,transparent,var(--scan),transparent);pointer-events:none;animation:scan 9s linear infinite}
@keyframes scan{from{left:-40%}to{left:110%}}
.hero-in{display:flex;flex-wrap:wrap;gap:22px 28px;align-items:center}
.brand{display:flex;gap:18px;align-items:center;min-width:0}
.logo{position:relative;width:64px;height:64px;flex:0 0 auto;background:linear-gradient(135deg,#ffb547 0%,#ff7a3d 55%,#3fe0b4 100%);clip-path:polygon(50% 0%,100% 25%,100% 75%,50% 100%,0% 75%,0% 25%);filter:drop-shadow(0 0 14px rgba(255,122,61,.4))}
.logo::after{content:"";position:absolute;inset:10px;background:var(--bg-0);clip-path:polygon(50% 0%,100% 25%,100% 75%,50% 100%,0% 75%,0% 25%)}
.logo::before{content:"";position:absolute;left:50%;top:50%;width:12px;height:12px;margin:-6px 0 0 -6px;border-radius:50%;background:linear-gradient(135deg,#ffb547,#ff7a3d);box-shadow:0 0 12px rgba(255,122,61,.6);z-index:1}
.kicker{display:flex;align-items:center;gap:9px;margin:0 0 8px;font:600 12px/1.2 var(--mono);letter-spacing:.18em;text-transform:uppercase;color:var(--ink-3)}
.kdot{width:7px;height:7px;border-radius:50%;background:var(--teal);box-shadow:0 0 12px var(--teal)}
.hero h1{margin:0;font:800 clamp(20px,3.3vw,34px)/1.12 var(--display);letter-spacing:.05em;text-transform:uppercase;background:linear-gradient(95deg,var(--accent-2),var(--accent) 40%,var(--teal) 94%);-webkit-background-clip:text;background-clip:text;color:transparent}
.sep{-webkit-text-fill-color:var(--ink-3)}
.lead{margin:10px 0 0;max-width:640px;color:var(--ink-2);font-size:15px}
.pill{display:inline-flex;align-items:center;gap:10px;padding:9px 15px;border-radius:999px;background:var(--glass);border:1px solid var(--line-2);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);box-shadow:var(--shadow);font:600 13.5px var(--font);color:var(--ink-2)}
.dot{position:relative;width:8px;height:8px;border-radius:50%;background:var(--teal);color:var(--teal)}
.dot::after{content:"";position:absolute;inset:-5px;border-radius:50%;border:1px solid currentColor;opacity:0;animation:ring 2.4s ease-out infinite}
@keyframes ring{0%{transform:scale(.55);opacity:.9}100%{transform:scale(1.7);opacity:0}}

/* ----- abas (Streamlit) em cápsula ----- */
[role="tablist"]{gap:6px!important;background:var(--nav-bg)!important;border:1px solid var(--line)!important;border-radius:999px!important;padding:6px!important;width:max-content!important;max-width:100%!important;backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
[data-testid="stTab"]{background:transparent!important;border:1px solid transparent!important;border-radius:999px!important;padding:9px 16px!important;color:var(--ink-2)!important;font:600 14px var(--font)!important;transition:background .25s,color .25s,box-shadow .25s;box-shadow:none!important}
[data-testid="stTab"] p{font:inherit!important;color:inherit!important}
[data-testid="stTab"]:hover{color:var(--ink)!important;border-color:var(--line-2)!important}
[data-testid="stTab"][aria-selected="true"]{background:linear-gradient(120deg,var(--accent-2),var(--accent))!important;color:var(--on-accent)!important;box-shadow:0 10px 26px -12px var(--accent)!important}
[data-testid="stTab"]::before,[data-testid="stTab"]::after{display:none!important}
[data-testid="stTabs"] [data-baseweb="tab-highlight"],[data-testid="stTabs"] [data-baseweb="tab-border"]{display:none!important}
[class*="SelectionIndicator"]{display:none!important}

/* ----- cartões de vidro ----- */
.card{position:relative;padding:20px 22px;margin-bottom:16px;background:var(--glass);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow);backdrop-filter:blur(18px) saturate(130%);-webkit-backdrop-filter:blur(18px) saturate(130%);animation:rise .5s cubic-bezier(.2,.7,.2,1) both}
.card::before,[class*="st-key-vid_"]::before{content:"";position:absolute;left:22px;right:22px;top:-1px;height:2px;border-radius:2px;background:linear-gradient(90deg,transparent,var(--accent),var(--teal),transparent);opacity:.9;pointer-events:none}
[class*="st-key-vid_"]{position:relative;background:var(--glass)!important;border:1px solid var(--line)!important;border-radius:var(--r)!important;box-shadow:var(--shadow);backdrop-filter:blur(18px) saturate(130%);-webkit-backdrop-filter:blur(18px) saturate(130%);padding:20px 22px!important}
.card h2{margin:0 0 6px;font:700 14.5px/1.3 var(--display);letter-spacing:.09em;text-transform:uppercase;color:var(--ink)}
.card h2.mt{margin-top:26px}
.sub{margin:0 0 14px;color:var(--ink-3);font-size:13.5px}
.muted{color:var(--ink-3)}
.ctrl-head{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
.tag{font:600 11px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--accent);padding:7px 10px;border-radius:9px;border:1px solid var(--line-2);background:var(--accent-soft)}
.tag-2{color:var(--teal);background:var(--teal-soft)}
.legend{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 16px}

/* ----- campos e botões (Streamlit) ----- */
[data-testid="stTextInputRootElement"],[data-testid="stDateInputField"],[data-testid="stSelectbox"] [data-baseweb="select"]>div{background:var(--input-bg)!important;border:1px solid var(--line-2)!important;border-radius:14px!important;box-shadow:none!important;transition:border-color .25s,box-shadow .25s}
[data-testid="stTextInputRootElement"]:focus-within,[data-testid="stDateInputField"]:focus-within,[data-testid="stSelectbox"] [data-baseweb="select"]>div:focus-within{border-color:var(--accent)!important;box-shadow:var(--glow)!important}
[data-testid="stTextInputField"],[data-testid="stDateInputField"] input{font:600 16px var(--font)!important;color:var(--ink)!important;background:transparent!important}
[data-testid="stSelectbox"] [data-baseweb="select"] *{font:600 16px var(--font)!important;color:var(--ink)!important}
[data-testid="stDateInputField"] span{color:var(--ink)!important}
[class*="st-key-q_"] input{font-family:var(--mono)!important;font-size:19px!important;letter-spacing:.08em!important}
[data-testid="stWidgetLabel"] p,[data-testid="stWidgetLabel"] label{font:600 11.5px var(--mono)!important;letter-spacing:.14em!important;text-transform:uppercase!important;color:var(--ink-3)!important}
[data-testid="stBaseButton-secondary"]{background:var(--chip-bg)!important;border:1px solid var(--line-2)!important;border-radius:999px!important;color:var(--ink-2)!important;font:600 12.5px var(--font)!important;transition:all .25s}
[data-testid="stBaseButton-secondary"]:hover{color:var(--ink)!important;border-color:var(--accent)!important;box-shadow:0 0 22px -8px var(--accent)!important;transform:translateY(-1px)}
[data-testid="stBaseButton-primary"]{background:linear-gradient(120deg,var(--accent-2),var(--accent))!important;border:0!important;border-radius:999px!important;color:var(--on-accent)!important;font:700 14px var(--font)!important;box-shadow:0 10px 26px -12px var(--accent)}
[data-testid="stPills"] button{border:1px solid var(--line-2)!important;border-radius:999px!important;background:var(--chip-bg)!important;color:var(--ink-2)!important;font:600 12.5px var(--font)!important}
[data-testid="stPills"] button[aria-checked="true"],[data-testid="stPills"] button[aria-pressed="true"]{background:var(--accent-soft)!important;border-color:var(--accent)!important;color:var(--accent)!important;box-shadow:0 0 20px -10px var(--accent)!important}

/* ----- selos, alertas, dados ----- */
.badge{display:inline-flex;align-items:center;gap:8px;padding:5px 12px 5px 10px;border-radius:999px;font:600 12.5px/1.25 var(--font);white-space:nowrap;border:1px solid transparent}
.badge::before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor;box-shadow:0 0 10px currentColor;flex:0 0 auto}
.b-integral{color:var(--c-int);background:var(--c-int-bg);border-color:var(--c-int-ln)}
.b-reducao{color:var(--c-red);background:var(--c-red-bg);border-color:var(--c-red-ln)}
.b-zero{color:var(--c-zero);background:var(--c-zero-bg);border-color:var(--c-zero-ln)}
.b-outro{color:var(--c-out);background:var(--c-out-bg);border-color:var(--c-out-ln)}
.b-mais{color:var(--warn);background:var(--warn-bg);border-color:var(--warn-ln)}
.b-mais::before{display:none}
.mono{font-family:var(--mono);font-size:13.5px;color:var(--code);white-space:nowrap;letter-spacing:.02em;text-transform:none}
.alert{position:relative;margin:14px 0;padding:14px 16px 14px 20px;border-radius:16px;border:1px solid var(--line);font-size:14.5px;color:var(--ink-2);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);animation:rise .5s cubic-bezier(.2,.7,.2,1) both}
.alert::before{content:"";position:absolute;left:0;top:12px;bottom:12px;width:3px;border-radius:3px;background:var(--bar,var(--info))}
.a-info{--bar:var(--info);background:var(--info-bg);border-color:var(--info-ln)}
.a-warn{--bar:var(--warn);background:var(--warn-bg);border-color:var(--warn-ln)}
.a-err{--bar:var(--err);background:var(--err-bg);border-color:var(--err-ln)}
.kv{display:grid;grid-template-columns:200px 1fr;gap:12px 18px;margin-top:14px;font-size:14.5px}
.kv>div:nth-child(odd){font:600 11.5px/1.5 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);padding-top:2px}
.kv>div:nth-child(even){color:var(--ink)}
@media (max-width:620px){.kv{grid-template-columns:1fr}.kv>div:nth-child(odd){margin-top:8px}}
.table-wrap{overflow:auto;margin-bottom:12px;border:1px solid var(--line);border-radius:var(--r);background:var(--glass);box-shadow:var(--shadow);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);scrollbar-width:thin;scrollbar-color:var(--accent) transparent}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;padding:13px 14px;font:600 11px/1.2 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--ink-3);background:var(--th-bg);border-bottom:1px solid var(--line-2);white-space:nowrap}
td{padding:12px 14px;vertical-align:top;color:var(--ink-2);border-bottom:1px solid var(--line)}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:var(--row-hover)}
td small{display:block;margin-top:4px;font-size:12.5px;line-height:1.4;color:var(--ink-3)}
.links{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.links li{display:grid;gap:4px;padding:14px 16px;border-radius:14px;border:1px solid var(--line);background:var(--input-bg);transition:border-color .25s,transform .25s}
.links li:hover{border-color:var(--accent);transform:translateY(-1px)}
.links b{font:700 14.5px var(--font);color:var(--ink)}
.links a{color:var(--cyan);word-break:break-all;text-decoration:none;border-bottom:1px dashed currentColor;width:max-content;max-width:100%}
.links a:hover{color:var(--accent)}
.rodape{margin-top:18px;padding-top:18px;border-top:1px solid var(--line-2);color:var(--ink-3);font-size:13px}
button:focus-visible,input:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
"""

HERO = (
    '<header class="hero"><div class="scan" aria-hidden="true"></div><div class="hero-in"><div class="brand">'
    '<div class="logo" aria-hidden="true"></div>'
    '<div><p class="kicker"><span class="kdot" aria-hidden="true"></span>Reforma tributária · CBS · IBS</p>'
    '<h1>NCM / NBS <span class="sep">×</span> cClassTrib</h1>'
    '<p class="lead">Qual cClassTrib usar na nota e qual é o tratamento da CBS, com a base oficial da Receita Federal.</p>'
    '</div></div></div></header>'
)
LEGENDA = ('<div class="legend"><span class="badge b-integral">100% tributado</span>'
           '<span class="badge b-reducao">Com redução</span><span class="badge b-zero">Alíquota zero</span>'
           '<span class="badge b-outro">Regime específico</span></div>')
RODAPE = ('<div class="rodape"><b>Painel consultivo, sem valor oficial.</b> A classificação correta depende da operação, '
          'do regime e da legislação vigente. Confirme na tabela oficial antes de emitir a nota. Quando houver mais de '
          'uma classificação possível para o mesmo NCM ou NBS, a escolha é do contribuinte, com base na operação.</div>')

EXEMPLOS_NCM = [("10063021", "arroz"), ("02013000", "carne"), ("22030000", "cerveja")]
EXEMPLOS_CL = [("200003", "zero"), ("200034", "60%"), ("000001", "geral")]
CATEGORIAS = {"Todas": "todas", "100% tributado": "integral", "Com redução": "reducao",
              "Alíquota zero": "zero", "Regime específico": "outro"}
TIPOS = {"Todos": "NCM e NBS", "NCM": "Somente NCM", "NBS": "Somente NBS"}
TAMANHO_PAGINA = 150

# ------------------------------------------------------------------ dados

@st.cache_resource(show_spinner=False)
def carregar(caminho, versao_arquivo):
    """Lê o JSON e monta os índices. Recarrega quando o arquivo muda (versao_arquivo = data de modificação)."""
    with open(caminho, encoding="utf-8") as f:
        bruto = json.load(f)
    exc = {"NCM": defaultdict(list), "NBS": defaultdict(list)}
    for e in bruto["ncm_exc"]:
        exc["NCM"][e["rid"]].append(e)
    for e in bruto["nbs_exc"]:
        exc["NBS"][e["rid"]].append(e)
    return {
        "meta": bruto["meta"],
        "csts": {int(k): v for k, v in bruto["csts"].items()},
        "cltr": {int(k): v for k, v in bruto["cltr"].items()},
        "regras": {"NCM": bruto["ncm"], "NBS": bruto["nbs"]},
        "exc": exc,
        "desc": {"NCM": bruto["ncm_desc"], "NBS": bruto["nbs_desc"]},
    }


def obter_base():
    if not dados.JSON_PATH.exists():
        with st.spinner("Gerando a base a partir da fonte oficial da Receita Federal (primeira vez)..."):
            dados.atualizar()
    return carregar(str(dados.JSON_PATH), dados.JSON_PATH.stat().st_mtime)


BASE = obter_base()
META, CSTS, CLTR = BASE["meta"], BASE["csts"], BASE["cltr"]


# ------------------------------------------------------------- utilidades

def esc(texto):
    return H.escape("" if texto is None else str(texto), quote=True)


def ativo(ini, fim, d):
    """Vigência: início <= data <= fim (fim vazio = em aberto)."""
    return (not ini or ini <= d) and (not fim or fim >= d)


def br(data_iso):
    return "/".join(str(data_iso)[:10].split("-")[::-1]) if data_iso else ""


def vigencia(ini, fim):
    fim_txt = "vigente" if (not fim or str(fim) >= "9999") else br(fim)
    return f"{br(ini) or '—'} a {fim_txt}"


def numero(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def digitos(texto):
    return re.sub(r"\D+", "", texto or "")


def curto(texto, n):
    return texto if len(texto or "") <= n else texto[: n - 1] + "…"


def fmt_codigo(tipo, cod):
    if tipo == "NCM" and len(cod) == 8:
        return f"{cod[:4]}.{cod[4:6]}.{cod[6:]}"
    if tipo == "NCM" and len(cod) == 6:
        return f"{cod[:4]}.{cod[4:]}"
    return cod


# ------------------------------------------------------- regras e CBS

def cltr_ativo(cid, d):
    r = CLTR.get(cid)
    return r is not None and ativo(r["ini"], r["fim"], d)


def cltr_vigente(cd, d):
    return next((cid for cid, r in CLTR.items() if r["cd"] == cd and ativo(r["ini"], r["fim"], d)), None)


def pct_valor(r, sigla, d):
    p = next((x for x in r["pct"] if x[0] == sigla and ativo(x[2], x[3], d)), None)
    return float(p[1]) if p and p[1] is not None else None


def pct_texto(r, sigla, d):
    v = pct_valor(r, sigla, d)
    return f"{numero(v)}%" if v is not None else "—"


def cbs_de(cid, d):
    """Tributação da CBS na data: 100% tributado, com redução, alíquota zero ou regime específico."""
    r = CLTR[cid]
    cst = CSTS.get(r["cst"], {"cd": "", "desc": ""})
    v = pct_valor(r, "CBS", d)
    if v is not None and v >= 100:
        cat, texto = "zero", "Alíquota zero (100%)"
    elif v is not None and v > 0:
        cat = "reducao"
        texto = f"Com redução de {numero(v)}%" + (" · diferimento" if cst["cd"] == "515" else "")
    elif cst["cd"] == "000" and (v is None or v == 0):
        cat, texto = "integral", "100% tributado"
    else:
        cat, texto = "outro", cst["desc"] or "Regime específico"
    return {"cat": cat, "texto": texto, "cst_cd": cst["cd"], "cst_desc": cst["desc"]}


def descricao_regra(tipo, r):
    return r["txt"] or BASE["desc"][tipo].get(r["cod"], "")


def anexo_texto(r):
    if not r["anx"]:
        return "—"
    return f"Anexo {r['anx']}" + (f", item {r['item']}" if r["item"] else "")


def aplicaveis(tipo, cod, d):
    """Regras cujo código é prefixo do NCM/NBS, sem as exceções vigentes (mais específica primeiro)."""
    cands, afastadas, vistos = [], [], set()
    for r in BASE["regras"][tipo]:
        if not (cod.startswith(r["cod"]) and ativo(r["ini"], r["fim"], d) and cltr_ativo(r["cltr"], d)):
            continue
        excecao = next((e for e in BASE["exc"][tipo].get(r["id"], [])
                        if cod.startswith(e["cod"]) and ativo(e["ini"], e["fim"], d)), None)
        if excecao is not None:
            afastadas.append((r, excecao))
            continue
        chave = (r["cod"], CLTR[r["cltr"]]["cd"])
        if chave not in vistos:
            vistos.add(chave)
            cands.append(r)
    cands.sort(key=lambda r: (-len(r["cod"]), CLTR[r["cltr"]]["cd"]))
    return cands, afastadas


def linhas_regras(d, tipo_sel, cat_sel, busca):
    """Regras NCM/NBS vigentes na data, com filtros. Devolve (linhas, regras que começam depois)."""
    itens, vistos, futuras = [], set(), 0
    for tipo in ("NCM", "NBS"):
        if tipo_sel not in ("Todos", tipo):
            continue
        for r in BASE["regras"][tipo]:
            if not cltr_ativo(r["cltr"], d):
                continue
            if not ativo(r["ini"], r["fim"], d):
                if (r["ini"] or "") > d:
                    futuras += 1
                continue
            cl = CLTR[r["cltr"]]
            chave = (tipo, r["cod"], cl["cd"])
            if chave in vistos:
                continue
            vistos.add(chave)
            info = cbs_de(r["cltr"], d)
            dsc = descricao_regra(tipo, r)
            if cat_sel != "todas" and info["cat"] != cat_sel:
                continue
            if busca and busca not in f"{r['cod']} {cl['cd']} {cl['desc']} {dsc}".lower():
                continue
            itens.append((chave, {
                "tipo": tipo, "cod": fmt_codigo(tipo, r["cod"]), "dsc": dsc,
                "cl_cd": cl["cd"], "cl_desc": cl["desc"], "info": info,
                "cst": info["cst_cd"], "anexo": anexo_texto(r), "vig": vigencia(r["ini"], r["fim"]),
            }))
    itens.sort(key=lambda x: x[0])
    return [x[1] for x in itens], futuras


def linhas_catalogo(d, cat_sel, busca):
    por_cd = {}
    for cid, r in CLTR.items():
        if ativo(r["ini"], r["fim"], d) and r["cd"] not in por_cd:
            por_cd[r["cd"]] = cid
    linhas = []
    for cd in sorted(por_cd):
        cid = por_cd[cd]
        r, info = CLTR[cid], cbs_de(cid, d)
        if cat_sel != "todas" and info["cat"] != cat_sel:
            continue
        if busca and busca not in f"{cd} {r['desc']}".lower():
            continue
        linhas.append({"cd": cd, "desc": r["desc"], "info": info, "cst": info["cst_cd"],
                       "ibs": f"{pct_texto(r, 'IBSUF', d)} / {pct_texto(r, 'IBSMun', d)}",
                       "tipo": r["tipo"] or "—", "nomen": r["nomen"] or "—", "vig": vigencia(r["ini"], r["fim"])})
    return linhas


# ------------------------------------------------------ montagem em HTML

def badge(info):
    return f'<span class="badge b-{info["cat"]}">{esc(info["texto"])}</span>'


def alerta(tipo, conteudo_html):
    return f'<div class="alert a-{tipo}">{conteudo_html}</div>'


def tabela(cabecalhos, corpo_html):
    cab = "".join(f"<th>{esc(c)}</th>" for c in cabecalhos)
    return f'<div class="table-wrap"><table><thead><tr>{cab}</tr></thead><tbody>{corpo_html}</tbody></table></div>'


def html_candidatos(tipo, cands, d):
    corpo = []
    for i, r in enumerate(cands):
        cl, info = CLTR[r["cltr"]], cbs_de(r["cltr"], d)
        mais = ' <span class="badge b-mais">mais específica</span>' if (i == 0 and len(cands) > 1) else ""
        corpo.append(
            f'<tr><td><span class="mono">{esc(fmt_codigo(tipo, r["cod"]))}</span>{mais}'
            f'<small>{esc(curto(descricao_regra(tipo, r), 260))}</small></td>'
            f'<td><span class="mono">{esc(cl["cd"])}</span><small>{esc(cl["desc"])}</small></td>'
            f'<td>{badge(info)}<small>CST {esc(info["cst_cd"])} · {esc(info["cst_desc"])}</small></td>'
            f'<td>{esc(anexo_texto(r))}</td><td>{esc(vigencia(r["ini"], r["fim"]))}</td></tr>')
    return tabela(["Regra", "cClassTrib", "Tributação CBS", "Anexo", "Vigência"], "".join(corpo))


def html_linhas_regras(linhas):
    corpo = "".join(
        f'<tr><td>{esc(l["tipo"])}</td><td><span class="mono">{esc(l["cod"])}</span></td>'
        f'<td>{esc(curto(l["dsc"], 140))}</td>'
        f'<td><span class="mono">{esc(l["cl_cd"])}</span><small>{esc(curto(l["cl_desc"], 120))}</small></td>'
        f'<td>{badge(l["info"])}</td><td>{esc(l["cst"])}</td><td>{esc(l["anexo"])}</td><td>{esc(l["vig"])}</td></tr>'
        for l in linhas)
    return tabela(["Tipo", "Código", "Descrição (anexo)", "cClassTrib", "Tributação CBS", "CST", "Anexo", "Vigência"],
                  corpo)


def html_catalogo(linhas):
    corpo = "".join(
        f'<tr><td><span class="mono">{esc(l["cd"])}</span></td><td>{esc(l["desc"])}</td><td>{esc(l["cst"])}</td>'
        f'<td>{badge(l["info"])}</td><td>{esc(l["ibs"])}</td><td>{esc(l["tipo"])}</td>'
        f'<td>{esc(l["nomen"])}</td><td>{esc(l["vig"])}</td></tr>' for l in linhas)
    return tabela(["cClassTrib", "Descrição", "CST", "Tributação CBS", "IBS (UF / Mun.)", "Tipo de alíquota",
                   "Usado com", "Vigência"], corpo)


def card_cltr_html(cid, d):
    r, info = CLTR[cid], cbs_de(cid, d)
    legal = "<br>".join(
        esc(ref) + (f" · {esc(txt)}" if txt else "") for txt, ref in r["leg"]) or "—"
    return (
        f'<div class="card"><h2><span class="mono">cClassTrib {esc(r["cd"])}</span></h2>'
        f'<p class="sub">{esc(r["desc"])}</p><div class="kv">'
        f'<div>Tributação CBS</div><div>{badge(info)}</div>'
        f'<div>CST IBS/CBS</div><div>{esc(info["cst_cd"])} — {esc(info["cst_desc"])}</div>'
        f'<div>IBS (UF / Mun.)</div><div>{pct_texto(r, "IBSUF", d)} / {pct_texto(r, "IBSMun", d)}</div>'
        f'<div>Tipo de alíquota</div><div>{esc(r["tipo"] or "—")}</div>'
        f'<div>Usado com</div><div>{esc(r["nomen"] or "—")}</div>'
        f'<div>Vigência</div><div>{esc(vigencia(r["ini"], r["fim"]))}</div>'
        f'<div>Base legal</div><div>{legal}</div></div></div>')


def html_consulta_codigo(cod, d):
    if not cod:
        return ""
    if len(cod) not in (8, 9):
        return alerta("info", esc(f"Digite 8 dígitos para um NCM ou 9 dígitos para uma NBS "
                                  f"(já foram digitados {len(cod)})."))
    tipo = "NCM" if len(cod) == 8 else "NBS"
    cands, afastadas = aplicaveis(tipo, cod, d)
    partes = [f'<div class="card"><h2>{tipo} <span class="mono">{esc(fmt_codigo(tipo, cod))}</span></h2>'
              f'<p class="sub">Data de referência {esc(br(d))}</p>']
    if not cands:
        partes.append(alerta("info", f"Nenhuma regra de anexo vincula este {tipo} a um cClassTrib específico nesta "
                                     "data. A regra geral é o <b>cClassTrib 000001</b> (tributação integral, 100%), "
                                     "desde que não haja outro regime aplicável à operação."))
    else:
        if len(cands) > 1:
            partes.append(alerta("warn", f"Há {len(cands)} regras possíveis para este código. A primeira é a mais "
                                         "específica (código mais longo), mas o cClassTrib depende da operação e do "
                                         "anexo. Confirme antes de emitir."))
        partes.append(html_candidatos(tipo, cands, d))
    if afastadas:
        exc = "; ".join(f"{fmt_codigo(tipo, r['cod'])} → cClassTrib {CLTR[r['cltr']]['cd']}" for r, _ in afastadas)
        partes.append(f'<p class="sub">Exceções vigentes que afastam {len(afastadas)} regra(s) para este código: '
                      f'{esc(exc)}.</p>')
    if tipo == "NBS":
        partes.append('<p class="sub">Para serviços, o cClassTrib também depende do indicador de operação (cIndOp). '
                      'Confirme na calculadora oficial.</p>')
    partes.append("</div>")
    if not cands:
        cid = cltr_vigente("000001", d)
        if cid is not None:
            partes.append(card_cltr_html(cid, d))
        partes.append("")
    return "".join(partes)


def html_consulta_cl(cd, d):
    if not cd:
        return ""
    if len(cd) != 6:
        return alerta("info", esc(f"O cClassTrib tem 6 dígitos (já foram digitados {len(cd)})."))
    ids = [cid for cid, r in CLTR.items() if r["cd"] == cd]
    if not ids:
        return alerta("err", f"O cClassTrib {esc(cd)} não existe na tabela oficial.")
    cid = cltr_vigente(cd, d)
    if cid is None:
        vig = "; ".join(vigencia(CLTR[i]["ini"], CLTR[i]["fim"]) for i in ids)
        return alerta("warn", esc(f"O cClassTrib {cd} não está vigente em {br(d)}. Vigência: {vig}."))
    html_bloco = card_cltr_html(cid, d)
    vinculados = [(tipo, r) for tipo in ("NCM", "NBS") for r in BASE["regras"][tipo]
                  if CLTR[r["cltr"]]["cd"] == cd and ativo(r["ini"], r["fim"], d)]
    if not vinculados:
        return html_bloco + alerta("info", "Nenhum NCM ou NBS vinculado a este cClassTrib nesta data. Ele pode depender "
                                           "apenas da operação.")
    corpo = "".join(
        f'<tr><td>{t}</td><td><span class="mono">{esc(fmt_codigo(t, r["cod"]))}</span></td>'
        f'<td>{esc(curto(descricao_regra(t, r), 220))}</td><td>{esc(anexo_texto(r))}</td>'
        f'<td>{esc(vigencia(r["ini"], r["fim"]))}</td></tr>' for t, r in vinculados)
    return html_bloco + (
        f'<div class="card"><h2>NCM e NBS vinculados ({len(vinculados)})</h2>'
        f'<p class="sub">Regras vigentes em {esc(br(d))}. Exceções não aparecem nesta lista: use a consulta por '
        f'NCM/NBS para conferi-las.</p>'
        + tabela(["Tipo", "Código", "Descrição (anexo)", "Anexo", "Vigência"], corpo) + "</div>")


# ---------------------------------------------------- estado e callbacks

def definir(chave, valor):
    st.session_state[chave] = valor


def aumentar_tabela():
    st.session_state["t_lim"] = st.session_state.get("t_lim", TAMANHO_PAGINA) + TAMANHO_PAGINA


# ------------------------------------------------------------------ tela

st.html(f"<style>{ESTILO}</style>")
st.html(HERO)

c_data, c_base, _ = st.columns([2, 2, 3], vertical_alignment="bottom")
with c_data:
    with st.container(key="pill_data"):
        padrao = date.fromisoformat(META["data_ref_padrao"])
        dia = st.date_input("Data de referência", value=padrao, min_value=date(2020, 1, 1),
                            max_value=date(2100, 12, 31), format="DD/MM/YYYY", key="dia")
with c_base:
    st.html(f'<span class="pill"><span class="dot" aria-hidden="true"></span>'
            f'<span>Base oficial {esc(META["versao_base"])} · {esc(br(META["data_versao_base"]))}</span></span>')
if isinstance(dia, tuple):  # seleção de intervalo incompleta
    dia = dia[0] if dia else padrao
d = dia.isoformat()

aba_consulta, aba_tabela, aba_catalogo, aba_fontes = st.tabs(
    ["Consulta", "Tabela NCM/NBS × cClassTrib", "Catálogo cClassTrib", "Fontes e atualização"])

with aba_consulta:
    st.html('<p class="sub">Digite um NCM ou NBS para ver o cClassTrib aplicável e o tratamento da CBS. Ou digite um '
            'cClassTrib para ver a regra e os códigos vinculados.</p>')
    esquerda, direita = st.columns(2, gap="medium")
    with esquerda:
        with st.container(key="vid_ncm"):
            st.html('<div class="ctrl-head"><span class="tag">NCM · 8 dígitos</span>'
                    '<span class="tag tag-2">NBS · 9 dígitos</span></div>')
            q_ncm = st.text_input("NCM ou NBS", key="q_ncm", placeholder="10063021", autocomplete="off")
            for coluna, (cod, nome) in zip(st.columns(len(EXEMPLOS_NCM)), EXEMPLOS_NCM):
                coluna.button(f"{cod} · {nome}", key=f"ex_ncm_{cod}", on_click=definir, args=("q_ncm", cod))
    with direita:
        with st.container(key="vid_cl"):
            st.html('<div class="ctrl-head"><span class="tag tag-2">cClassTrib · 6 dígitos</span></div>')
            q_cl = st.text_input("cClassTrib", key="q_cl", placeholder="200003", autocomplete="off", max_chars=6)
            for coluna, (cod, nome) in zip(st.columns(len(EXEMPLOS_CL)), EXEMPLOS_CL):
                coluna.button(f"{cod} · {nome}", key=f"ex_cl_{cod}", on_click=definir, args=("q_cl", cod))
    st.html(LEGENDA)
    conteudo = html_consulta_codigo(digitos(q_ncm), d) + html_consulta_cl(digitos(q_cl), d)
    if conteudo:
        st.html(conteudo)

with aba_tabela:
    with st.container(key="vid_toolbar"):
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        busca = c1.text_input("Filtrar por código, descrição ou cClassTrib", key="t_busca",
                              placeholder="arroz, 1006, 200003…", autocomplete="off")
        tipo_sel = c2.selectbox("Tipo", list(TIPOS), format_func=TIPOS.get, key="t_tipo")
    cat_sel = st.pills("Tributação CBS", list(CATEGORIAS), default="Todas", key="t_cat") or "Todas"
    assinatura = (busca, tipo_sel, cat_sel)
    if st.session_state.get("t_assinatura") != assinatura:
        st.session_state["t_assinatura"] = assinatura
        st.session_state["t_lim"] = TAMANHO_PAGINA
    linhas, futuras = linhas_regras(d, tipo_sel, CATEGORIAS[cat_sel], busca.strip().lower())
    lim = st.session_state.get("t_lim", TAMANHO_PAGINA)
    info = f"Mostrando {min(lim, len(linhas))} de {len(linhas)} regras vigentes em {br(d)}."
    if futuras:
        info += f" {futuras} regra(s) começam depois dessa data."
    st.html(f'<p class="sub">{esc(info)}</p>' + html_linhas_regras(linhas[:lim]))
    if len(linhas) > lim:
        st.button("Mostrar mais", key="t_mais", on_click=aumentar_tabela)
    st.html(LEGENDA)

with aba_catalogo:
    with st.container(key="vid_toolbar_c"):
        busca_c = st.text_input("Filtrar por código ou descrição", key="c_busca", placeholder="medicamento, 6001…",
                                autocomplete="off")
    cat_c = st.pills("Tributação CBS", list(CATEGORIAS), default="Todas", key="c_cat") or "Todas"
    linhas_c = linhas_catalogo(d, CATEGORIAS[cat_c], busca_c.strip().lower())
    st.html(f'<p class="sub">{len(linhas_c)} cClassTrib exibidos (vigentes em {esc(br(d))}).</p>'
            + html_catalogo(linhas_c))

with aba_fontes:
    esquerda, direita = st.columns(2, gap="medium")
    with esquerda:
        with st.container(key="vid_fontes"):
            st.html(
                '<h2>Fontes oficiais</h2><p class="sub">Confira sempre nas fontes oficiais antes de emitir a nota.</p>'
                '<ul class="links">'
                '<li><b>Tabela de classificação tributária (cClassTrib e CST)</b><a href="https://consumo.tributos.gov.br/'
                'servico/calcular-tributos-consumo/calculadora/classificacoestributarias" target="_blank" rel="noopener">'
                'consumo.tributos.gov.br · Receita Federal</a></li>'
                '<li><b>Tabela online nos portais de DF-e (SVRS)</b><a href="https://dfe-portal.svrs.rs.gov.br/DFE/'
                'TabelaClassificacaoTributaria" target="_blank" rel="noopener">dfe-portal.svrs.rs.gov.br</a></li>'
                '<li><b>Informe Técnico IT 2025.002</b><span class="muted">Portal Nacional da NF-e · aba Documentos · '
                'opção Diversos</span></li>'
                '<li><b>Código-fonte oficial da calculadora</b><a href="https://github.com/ReceitaFederal/'
                'calculadora-rtc-regime-regular" target="_blank" rel="noopener">github.com/ReceitaFederal/'
                'calculadora-rtc-regime-regular</a></li>'
                '<li><b>Lei Complementar 214/2025</b><a href="https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm" '
                'target="_blank" rel="noopener">planalto.gov.br</a></li></ul>')
    with direita:
        with st.container(key="vid_base"):
            st.html(
                '<h2>Base deste painel</h2><div class="kv">'
                f'<div>Base oficial</div><div>{esc(META["versao_base"])} ({esc(br(META["data_versao_base"]))}): '
                f'{esc(META["descricao_versao"])}</div>'
                '<div>Informe Técnico de referência</div><div>IT 2025.002 v1.71 (outubro/2026)</div>'
                f'<div>Regras NCM × cClassTrib</div><div>{len(BASE["regras"]["NCM"]):,}</div>'
                f'<div>Regras NBS × cClassTrib</div><div>{len(BASE["regras"]["NBS"]):,}</div>'
                f'<div>cClassTrib cadastrados</div><div>{len(CLTR)} (todas as versões)</div>'
                f'<div>Painel gerado em</div><div>{esc(META["gerado_em"])}</div></div>'
                '<h2 class="mt">Como manter atualizado</h2><p class="sub">Este painel é um retrato da base oficial no '
                'momento em que foi gerado. Ele não se atualiza sozinho. Rode <b>python dados.py</b> uma vez por dia '
                '(cron, Agendador de Tarefas ou GitHub Actions) ou use o botão abaixo. O app recarrega o arquivo sozinho.</p>')
            if st.button("Verificar atualização da base oficial", key="btn_atualizar", type="primary"):
                with st.spinner("Consultando o repositório oficial da Receita Federal..."):
                    try:
                        mudou, mensagem = dados.atualizar()
                    except Exception as erro:  # sem rede, por exemplo
                        mudou, mensagem = False, f"Não foi possível atualizar agora: {erro}"
                st.session_state["aviso_atualizacao"] = mensagem
                if mudou:
                    st.rerun()
            if "aviso_atualizacao" in st.session_state:
                st.html(alerta("info", esc(st.session_state.pop("aviso_atualizacao"))))

st.html(RODAPE)
