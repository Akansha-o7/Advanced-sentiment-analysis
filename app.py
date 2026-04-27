"""
Multi-Source Review Sentiment Analyzer  ·  Frontend v2.0
=========================================================
Pages (button-based nav, NO radio / tabs for pages):
  Landing → Login → Dashboard → Review Analysis → Rating Analysis → History

Run: streamlit run frontend/app.py
"""

import time, random, re
from datetime import datetime
from collections import Counter, defaultdict
from typing import Optional

import requests as rq
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

# ──────────────────────────────────────────────────────────────────────────────
# App config
# ──────────────────────────────────────────────────────────────────────────────
API_BASE = "http://127.0.0.1:8000/api/v1"
st.write(f"🔍 Using API_BASE: {API_BASE}")   
DEMO_USERS = {"admin": "admin123", "user": "review2024"}

st.set_page_config(page_title="SentimentIQ", page_icon="🔮",
                   layout="wide", initial_sidebar_state="collapsed")

# ──────────────────────────────────────────────────────────────────────────────
# Session state
# ──────────────────────────────────────────────────────────────────────────────
_DEF = {
    "page":             "landing",
    "logged_in":        False,
    "username":         "",
    "result":           None,   # last full analysis result
    "history":          [],     # list of past result dicts
    "analysis_records": [],     # flat per-review records
    "suggestions":      [],     # location suggestions
}
for k, v in _DEF.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────
C = {"positive":"#10b981","neutral":"#f59e0b","negative":"#ef4444","angry":"#dc2626"}
EMO_C = {"joy":"#fbbf24","anger":"#ef4444","sadness":"#818cf8","fear":"#a78bfa",
          "surprise":"#34d399","disgust":"#f97316","trust":"#60a5fa","anticipation":"#e879f9"}
EMO_ICON = {"joy":"😄","anger":"😡","sadness":"😢","fear":"😨",
            "surprise":"😮","disgust":"🤢","trust":"🤝","anticipation":"🤩"}
LABEL_EMOJI = {"positive":"😊","neutral":"😐","negative":"😡","angry":"😤"}

# ──────────────────────────────────────────────────────────────────────────────
# Global CSS
# ──────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;900&family=DM+Mono:wght@400;500&display=swap');

*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html,body,[data-testid="stAppViewContainer"]{
    background:#0b0818 !important;font-family:'Outfit',sans-serif !important;color:#ede9ff !important}
#MainMenu,footer,header,[data-testid="stToolbar"],[data-testid="stDecoration"]{display:none !important}
::-webkit-scrollbar{width:5px}::-webkit-scrollbar-track{background:#100c24}
::-webkit-scrollbar-thumb{background:#7c3aed;border-radius:3px}

[data-testid="stAppViewContainer"]::before{
    content:'';position:fixed;inset:0;
    background:radial-gradient(ellipse 80% 60% at 20% 10%,rgba(124,58,237,.32) 0%,transparent 60%),
               radial-gradient(ellipse 55% 45% at 80% 85%,rgba(139,92,246,.22) 0%,transparent 55%),
               radial-gradient(ellipse 45% 40% at 55% 50%,rgba(67,20,150,.18) 0%,transparent 70%);
    pointer-events:none;z-index:0}
[data-testid="stAppViewContainer"]::after{
    content:'';position:fixed;inset:0;
    background-image:radial-gradient(circle,rgba(167,139,250,.65) 1px,transparent 1px),
                     radial-gradient(circle,rgba(139,92,246,.45) 1px,transparent 1px);
    background-size:130px 130px,85px 85px;background-position:0 0,45px 45px;
    animation:drift 35s linear infinite;pointer-events:none;opacity:.25;z-index:0}
@keyframes drift{0%{transform:translateY(0)}100%{transform:translateY(-130px)}}
@keyframes fadeUp{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:translateY(0)}}
.fade{animation:fadeUp .45s ease forwards}

/* glass */
.glass{background:rgba(255,255,255,.038);backdrop-filter:blur(22px);
    border:1px solid rgba(167,139,250,.18);border-radius:20px;padding:1.8rem;
    position:relative;z-index:1;transition:border-color .3s,box-shadow .3s}
.glass:hover{border-color:rgba(167,139,250,.42);box-shadow:0 0 38px rgba(124,58,237,.18)}

/* hero */
.hero{font-size:clamp(2.6rem,5.5vw,5rem);font-weight:900;line-height:1.05;
    background:linear-gradient(135deg,#c4b5fd 0%,#a78bfa 30%,#7c3aed 60%,#ddd6fe 100%);
    -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
    animation:shimmer 4s ease-in-out infinite alternate}
@keyframes shimmer{0%{filter:brightness(1)}100%{filter:brightness(1.3) saturate(1.15)}}

/* buttons */
.stButton>button{
    background:linear-gradient(135deg,#7c3aed,#9333ea) !important;
    color:#fff !important;border:none !important;border-radius:50px !important;
    padding:.65rem 2rem !important;font-family:'Outfit',sans-serif !important;
    font-size:.93rem !important;font-weight:600 !important;letter-spacing:.04em !important;
    transition:all .28s !important;box-shadow:0 4px 18px rgba(124,58,237,.38) !important}
.stButton>button:hover{transform:translateY(-2px) !important;
    box-shadow:0 8px 28px rgba(124,58,237,.55) !important;
    background:linear-gradient(135deg,#6d28d9,#7c3aed) !important}

/* inputs */
.stTextInput>div>div>input,.stTextArea>div>div>textarea{
    background:rgba(124,58,237,.09) !important;border:1px solid rgba(167,139,250,.28) !important;
    border-radius:12px !important;color:#ede9ff !important;font-family:'Outfit',sans-serif !important}
.stTextInput>div>div>input:focus,.stTextArea>div>div>textarea:focus{
    border-color:#7c3aed !important;box-shadow:0 0 0 3px rgba(124,58,237,.18) !important}
.stTextInput label,.stTextArea label,.stSelectbox label,.stFileUploader label{
    color:#c4b5fd !important;font-weight:500 !important}
[data-baseweb="select"]>div{background:rgba(124,58,237,.09) !important;
    border:1px solid rgba(167,139,250,.28) !important;border-radius:12px !important;color:#ede9ff !important}

/* metric card */
.mc{background:rgba(124,58,237,.12);border:1px solid rgba(167,139,250,.2);
    border-radius:16px;padding:1.3rem;text-align:center;transition:transform .3s,box-shadow .3s}
.mc:hover{transform:translateY(-4px);box-shadow:0 10px 32px rgba(124,58,237,.26)}
.mc .v{font-size:2.2rem;font-weight:900;
    background:linear-gradient(135deg,#c4b5fd,#7c3aed);
    -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}
.mc .l{font-size:.75rem;color:#a78bfa;font-weight:500;text-transform:uppercase;
    letter-spacing:.08em;margin-top:.15rem}

/* review card */
.rc{background:rgba(255,255,255,.022);border-left:4px solid #7c3aed;
    border-radius:12px;padding:.85rem 1rem;margin-bottom:.65rem;transition:background .25s}
.rc.positive{border-left-color:#10b981}.rc.negative{border-left-color:#ef4444}
.rc.neutral{border-left-color:#f59e0b}.rc.angry{border-left-color:#dc2626}
.rc:hover{background:rgba(124,58,237,.07)}
.badge{display:inline-block;padding:.15rem .65rem;border-radius:50px;
    font-size:.7rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase}
.badge.positive{background:rgba(16,185,129,.18);color:#34d399}
.badge.negative{background:rgba(239,68,68,.18);color:#f87171}
.badge.neutral{background:rgba(245,158,11,.18);color:#fbbf24}
.badge.angry{background:rgba(220,38,38,.18);color:#f87171}
.rt{color:#d4c8ff;font-size:.9rem;margin-top:.4rem;line-height:1.55}
.mono{font-family:'DM Mono',monospace;font-size:.74rem;color:#7c6aad}

/* section title */
.st2{font-size:1.4rem;font-weight:700;color:#c4b5fd;letter-spacing:-.01em;
    margin-bottom:.85rem;display:flex;align-items:center;gap:.4rem}

/* grade badge */
.gb{display:inline-block;font-size:2.4rem;font-weight:900;padding:.35rem 1.1rem;
    border-radius:13px;background:linear-gradient(135deg,#7c3aed,#9333ea);
    color:#fff;box-shadow:0 5px 22px rgba(124,58,237,.48)}

/* divider */
.div{height:1px;background:linear-gradient(90deg,transparent,rgba(167,139,250,.32),transparent);margin:1.1rem 0}

/* alerts */
.alert{background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.26);
    border-radius:12px;padding:.8rem;color:#fca5a5;font-size:.86rem}
.ok{background:rgba(16,185,129,.1);border:1px solid rgba(16,185,129,.26);
    border-radius:12px;padding:.8rem;color:#6ee7b7;font-size:.86rem}
.warn{background:rgba(245,158,11,.1);border:1px solid rgba(245,158,11,.26);
    border-radius:12px;padding:.8rem;color:#fcd34d;font-size:.86rem}

/* tabs */
[data-baseweb="tab-list"]{background:rgba(124,58,237,.1) !important;border-radius:12px !important;padding:.18rem !important}
[data-baseweb="tab"]{color:#a78bfa !important;font-family:'Outfit' !important;border-radius:10px !important}
[aria-selected="true"]{background:rgba(124,58,237,.5) !important;color:#fff !important}

/* file uploader */
[data-testid="stFileUploader"] section{background:rgba(124,58,237,.07) !important;
    border:2px dashed rgba(167,139,250,.28) !important;border-radius:12px !important}

/* score bar */
.sbw{background:rgba(255,255,255,.06);border-radius:50px;height:7px;overflow:hidden;margin-top:.35rem}
.sbf{height:100%;border-radius:50px}

/* emotion pill */
.ep{display:inline-block;padding:.22rem .8rem;border-radius:50px;
    font-size:.76rem;font-weight:600;margin:.15rem .1rem}

/* aspect chip */
.ac{display:inline-flex;align-items:center;gap:.3rem;padding:.25rem .8rem;
    border-radius:50px;font-size:.76rem;font-weight:600;margin:.15rem .1rem;border:1px solid}
.ac.positive{background:rgba(16,185,129,.12);border-color:rgba(16,185,129,.3);color:#34d399}
.ac.negative{background:rgba(239,68,68,.12);border-color:rgba(239,68,68,.3);color:#f87171}
.ac.neutral{background:rgba(245,158,11,.12);border-color:rgba(245,158,11,.3);color:#fbbf24}

/* star rating */
.star{color:#fbbf24;font-size:1.1rem}
.star-empty{color:#374151;font-size:1.1rem}

/* history row */
.hr{background:rgba(255,255,255,.022);border:1px solid rgba(167,139,250,.13);
    border-radius:14px;padding:.9rem 1.1rem;margin-bottom:.55rem;
    transition:background .25s,border-color .25s}
.hr:hover{background:rgba(124,58,237,.08);border-color:rgba(167,139,250,.35)}

/* keyword pill */
.kw{display:inline-block;background:rgba(124,58,237,.18);border:1px solid rgba(167,139,250,.25);
    border-radius:50px;padding:.2rem .7rem;font-size:.75rem;color:#c4b5fd;
    font-weight:500;margin:.15rem .1rem}

[data-testid="stProgressBar"]>div{background:rgba(124,58,237,.2) !important;border-radius:4px}
[data-testid="stProgressBar"]>div>div{background:linear-gradient(90deg,#7c3aed,#a855f7) !important;border-radius:4px}
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────────────────
# API helpers
# ──────────────────────────────────────────────────────────────────────────────
def _api(method, path, **kw):
    try:
        r = getattr(rq, method)(f"{API_BASE}{path}", timeout=90, **kw)
        r.raise_for_status()
        return r.json(), None
    except rq.exceptions.ConnectionError:
        return None, "offline"
    except rq.exceptions.HTTPError as e:
        return None, f"API {e.response.status_code}: {e.response.text[:180]}"
    except Exception as e:
        return None, str(e)

def live():
    url = f"{API_BASE}/health"
    try:
        r = rq.get(url, timeout=5)
        st.write(f"DEBUG live() – status: {r.status_code}, text: {r.text[:100]}")
        return r.status_code == 200
    except Exception as e:
        st.write(f"DEBUG live() – exception: {type(e).__name__}: {str(e)}")
        return False


# ──────────────────────────────────────────────────────────────────────────────
# Chart helpers
# ──────────────────────────────────────────────────────────────────────────────
def _dl(**kw):
    return dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Outfit", color="#ede9ff"),
                margin=dict(t=22,b=14,l=10,r=10), **kw)

def pie_chart(s):
    fig = go.Figure(go.Pie(
        labels=["Positive","Neutral","Negative","Angry"],
        values=[s.get("positive",0),s.get("neutral",0),s.get("negative",0),s.get("angry",0)],
        hole=.55, marker_colors=[C["positive"],C["neutral"],C["negative"],C["angry"]],
        textinfo="percent+label", textfont=dict(color="#ede9ff",family="Outfit")))
    fig.update_layout(**_dl(legend=dict(font=dict(color="#c4b5fd"))))
    return fig

def bar_chart(s):
    cats = ["Positive 😊","Neutral 😐","Negative 😡","Angry 😤"]
    vals = [s.get("positive",0),s.get("neutral",0),s.get("negative",0),s.get("angry",0)]
    fig  = go.Figure(go.Bar(x=cats,y=vals,
        marker_color=[C["positive"],C["neutral"],C["negative"],C["angry"]],
        text=vals,textposition="outside",textfont=dict(color="#ede9ff")))
    fig.update_layout(**_dl(
        xaxis=dict(showgrid=False,color="#a78bfa"),
        yaxis=dict(showgrid=True,gridcolor="rgba(167,139,250,.1)",color="#a78bfa")))
    return fig

def gauge_chart(score):
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=round(score*100,1),
        number=dict(suffix="%",font=dict(family="Outfit",color="#c4b5fd",size=30)),
        gauge=dict(
            axis=dict(range=[0,100],tickcolor="#a78bfa",tickfont=dict(color="#a78bfa")),
            bar=dict(color="#7c3aed"),bgcolor="rgba(0,0,0,0)",bordercolor="rgba(167,139,250,.18)",
            steps=[dict(range=[0,33],color="rgba(239,68,68,.15)"),
                   dict(range=[33,66],color="rgba(245,158,11,.15)"),
                   dict(range=[66,100],color="rgba(16,185,129,.15)")],
            threshold=dict(line=dict(color="#a855f7",width=3),thickness=.8,value=score*100))))
    fig.update_layout(**_dl(height=230))
    return fig

def emotion_bar(emo_summary: dict):
    if not emo_summary: return None
    items = sorted(emo_summary.items(), key=lambda x: x[1], reverse=True)
    labels = [f"{EMO_ICON.get(e,'')}{e.title()}" for e, _ in items]
    vals   = [round(v*100,1) for _, v in items]
    colors = [EMO_C.get(e,"#a78bfa") for e, _ in items]
    fig = go.Figure(go.Bar(x=labels,y=vals,marker_color=colors,
        text=[f"{v}%" for v in vals],textposition="outside",textfont=dict(color="#ede9ff")))
    fig.update_layout(**_dl(height=250,
        xaxis=dict(showgrid=False,color="#a78bfa"),
        yaxis=dict(showgrid=True,gridcolor="rgba(167,139,250,.08)",color="#a78bfa",title="Avg % Share")))
    return fig

def aspect_radar(aspect_summary: dict):
    if not aspect_summary: return None
    aspects = list(aspect_summary.keys())
    scores  = [aspect_summary[a].get("avg_score",0.5)*100 for a in aspects]
    fig = go.Figure(go.Scatterpolar(
        r=scores+[scores[0]], theta=aspects+[aspects[0]], fill="toself",
        fillcolor="rgba(124,58,237,.18)", line=dict(color="#a78bfa",width=2),
        marker=dict(color="#c4b5fd",size=7)))
    fig.update_layout(**_dl(height=300,polar=dict(
        bgcolor="rgba(0,0,0,0)",
        radialaxis=dict(visible=True,range=[0,100],color="#5b4d8a",gridcolor="rgba(167,139,250,.12)"),
        angularaxis=dict(color="#a78bfa",gridcolor="rgba(167,139,250,.12)"))))
    return fig

def timeline_chart(reviews):
    if not reviews: return None
    df = pd.DataFrame([{"#":i+1,"score":r.get("final_score",.5),
        "label":r.get("final_label","neutral"),"text":r.get("text","")[:55]} for i,r in enumerate(reviews)])
    fig = px.scatter(df,x="#",y="score",color="label",color_discrete_map=C,
        hover_data={"text":True,"score":":.3f"},trendline="lowess",
        labels={"#":"Review #","score":"Sentiment Score"})
    fig.update_traces(marker=dict(size=9,line=dict(width=1,color="#0b0818")))
    fig.update_layout(**_dl(
        xaxis=dict(showgrid=False,color="#a78bfa"),
        yaxis=dict(showgrid=True,gridcolor="rgba(167,139,250,.1)",color="#a78bfa",range=[-.05,1.05]),
        legend=dict(font=dict(color="#c4b5fd"))))
    return fig

def star_dist_chart(dist: dict):
    stars = [f"{'★'*i}{'☆'*(5-i)} {i}" for i in range(5,0,-1)]
    vals  = [dist.get(i,0) for i in range(5,0,-1)]
    colors = ["#10b981","#34d399","#fbbf24","#f97316","#ef4444"]
    fig = go.Figure(go.Bar(x=vals,y=stars,orientation="h",
        marker_color=colors,text=vals,textposition="outside",textfont=dict(color="#ede9ff")))
    fig.update_layout(**_dl(height=240,
        xaxis=dict(showgrid=True,gridcolor="rgba(167,139,250,.08)",color="#a78bfa"),
        yaxis=dict(showgrid=False,color="#a78bfa")))
    return fig

def rating_trend_chart(reviews):
    """Show how ratings trend across reviews if available."""
    rated = [(i+1, float(r["rating"])) for i,r in enumerate(reviews) if r.get("rating") is not None]
    if len(rated) < 3: return None
    df = pd.DataFrame(rated, columns=["#","Rating"])
    fig = px.line(df,x="#",y="Rating",color_discrete_sequence=["#a78bfa"],markers=True)
    fig.update_traces(marker=dict(size=8,color="#7c3aed",line=dict(width=1.5,color="#c4b5fd")),line=dict(width=2.5))
    fig.update_layout(**_dl(height=220,
        xaxis=dict(showgrid=False,color="#a78bfa"),
        yaxis=dict(showgrid=True,gridcolor="rgba(167,139,250,.1)",color="#a78bfa",range=[0.5,5.5]),
        yaxis_title="Star Rating"))
    return fig


# ──────────────────────────────────────────────────────────────────────────────
# Shared UI helpers
# ──────────────────────────────────────────────────────────────────────────────
def score_to_grade(s):
    if s>=.80: return "A+"
    if s>=.70: return "A"
    if s>=.60: return "B"
    if s>=.50: return "C"
    if s>=.40: return "D"
    return "F"

def _nav(active: str):
    c1,c2,c3 = st.columns([2,6,2])
    c1.markdown("""
    <div style='display:flex;align-items:center;gap:.5rem;padding:.35rem 0'>
        <span style='font-size:1.5rem'>🔮</span>
        <span style='font-weight:900;font-size:1.25rem;background:linear-gradient(135deg,#c4b5fd,#7c3aed);
            -webkit-background-clip:text;-webkit-text-fill-color:transparent'>SentimentIQ</span>
    </div>""", unsafe_allow_html=True)

    pages = [("🏠","Dashboard","dashboard"),("🔍","Reviews","review_analysis"),
             ("⭐","Ratings","rating_analysis"),("📜","History","history")]
    with c2:
        cols = st.columns(len(pages))
        for col,(icon,label,pg) in zip(cols,pages):
            if col.button(f"{icon} {label}", key=f"n_{pg}", use_container_width=True):
                st.session_state.page = pg; st.rerun()

    with c3:
        u1,u2 = st.columns([2,1])
        u1.markdown(f"<div style='text-align:right;color:#a78bfa;padding:.6rem 0;font-size:.83rem'>"
                    f"👤 <strong style='color:#c4b5fd'>{st.session_state.username}</strong></div>",
                    unsafe_allow_html=True)
        if u2.button("⇐", key="nav_out"):
            st.session_state.logged_in = False
            st.session_state.page = "landing"; st.rerun()

    st.markdown("<div class='div'></div>", unsafe_allow_html=True)

def _backend_warn():
    ok = live()
    if not ok:
        st.markdown("<div class='warn' style='margin-bottom:.9rem'>⚠️ <strong>Backend offline.</strong> "
                    "Run: <code>uvicorn backend.main:app --reload</code> — showing demo data.</div>",
                    unsafe_allow_html=True)
    return ok

def _review_card(r, idx=None):
    lbl  = r.get("final_label","neutral")
    sc   = r.get("final_score",.5)
    pct  = int(sc*100)
    num  = f"#{idx+1} · " if idx is not None else ""
    text = str(r.get("text",""))[:320]
    bc   = C.get(lbl,"#7c3aed")
    dom_emo = r.get("dominant_emotion","")
    emo_tag = f"<span style='color:{EMO_C.get(dom_emo,'#a78bfa')};font-size:.8rem'>" \
              f"{EMO_ICON.get(dom_emo,'')} {dom_emo}</span>" if dom_emo else ""
    aspects = r.get("aspects",{}).get("aspects_found",{})
    asp_html = "".join([
        f"<span class='ac {v}'>{k}</span>" for k,v in list(aspects.items())[:3]
    ])
    rating = r.get("rating")
    star_html = ""
    if rating:
        stars = int(round(float(rating)))
        star_html = f"<span style='margin-left:.5rem'>{'★'*stars}{'☆'*(5-stars)}</span>"

    st.markdown(f"""
    <div class='rc {lbl}'>
        <div style='display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.3rem'>
            <span class='badge {lbl}'>{LABEL_EMOJI.get(lbl,'❓')} {lbl.upper()}</span>
            <span class='mono'>{num}{r.get('source','')}{star_html} · {r.get('language','en')} · {sc:.3f}</span>
        </div>
        <div class='rt'>{text}</div>
        {f"<div style='margin-top:.4rem'>{emo_tag} &nbsp; {asp_html}</div>" if emo_tag or asp_html else ""}
        <div class='sbw'><div class='sbf' style='width:{pct}%;background:{bc}88'></div></div>
    </div>""", unsafe_allow_html=True)

def _metrics5(stats):
    m1,m2,m3,m4,m5 = st.columns(5)
    for col,icon,lbl,val in [(m1,"📋","Total",stats.get("total",0)),(m2,"😊","Positive",stats.get("positive",0)),
                              (m3,"😐","Neutral",stats.get("neutral",0)),(m4,"😡","Negative",stats.get("negative",0)),
                              (m5,"😤","Angry",stats.get("angry",0))]:
        col.markdown(f"<div class='mc'><div style='font-size:1.2rem'>{icon}</div>"
                     f"<div class='v'>{val}</div><div class='l'>{lbl}</div></div>",
                     unsafe_allow_html=True)
    st.markdown("<br>",unsafe_allow_html=True)

def _demo_result(company, location, texts):
    possible = ["positive","negative","neutral","angry"]
    reviews  = []
    for t in (texts or ["Sample review."]):
        lbl   = random.choice(possible)
        score = {"positive":.7+random.random()*.29,"neutral":.38+random.random()*.22,
                 "negative":.08+random.random()*.25,"angry":random.random()*.12}[lbl]
        rating = random.choice([None, random.randint(1,5)])
        emo    = random.choice(list(EMO_C.keys()))
        reviews.append({
            "text":["text"] if isinstance(t,dict) else t,"final_label":lbl,
            "final_score":round(score,3),"source":"manual","language":"en",
            "dominant_emotion":emo,"rating":rating,
            "aspects":{"aspects_found":{},"aspect_scores":{},"aspect_sentences":{},"dominant_aspect":""},
        })
    lc  = Counter(r["final_label"] for r in reviews)
    avg = sum(r["final_score"] for r in reviews)/max(len(reviews),1)
    # build demo emotion summary
    emo_sum = {e: round(random.random()*.5,3) for e in EMO_C}
    # build demo aspect
    asp_sum = {a: {"positive":random.randint(0,5),"negative":random.randint(0,3),"neutral":random.randint(0,2),
                   "avg_score":round(random.random(),3),"dominant":"positive"}
               for a in ["food","service","price"]}
    # demo rating data
    rd = {"available":True,"avg_rating":round(random.uniform(2.5,4.8),1),"total_rated":len(reviews),
          "distribution":{1:random.randint(0,2),2:random.randint(0,3),3:random.randint(1,4),
                          4:random.randint(2,6),5:random.randint(1,5)},
          "mismatches":[],"mismatch_count":0}
    kw = ["quality","service","delivery","staff","product","experience","good","bad","price","worth"]
    return {
        "company":company,"location":location,"entity_type":"unknown","reviews":reviews,
        "stats":{"total":len(reviews),"positive":lc["positive"],"negative":lc["negative"],
                 "neutral":lc["neutral"],"angry":lc["angry"],"avg_score":round(avg,4),
                 "overall_sentiment":"positive" if avg>=.6 else "negative" if avg<=.35 else "neutral"},
        "emotion_summary":emo_sum,"aspect_summary":asp_sum,"keywords":kw,
        "rating_data":rd,"ai_summary":f"Demo analysis for {company}. Results are simulated.",
        "grade":score_to_grade(avg),"sources_used":["manual"],"warning":"Demo mode — backend offline.",
        "suggestions":[],"timestamp":datetime.utcnow().isoformat(),
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PAGE: Landing
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def page_landing():
    st.markdown("""
    <div style='text-align:center;padding:4.5rem 1rem 2.5rem' class='fade'>
        <div style='font-size:.82rem;letter-spacing:.2em;color:#a78bfa;text-transform:uppercase;margin-bottom:1.2rem'>✦ AI-Powered Insights ✦</div>
        <div class='hero'>SentimentIQ  v2</div>
        <div style='margin-top:1.2rem;font-size:1.1rem;color:#c4b5fd;font-weight:300'>
            Any company · restaurant · college · school · mall — just enter the name
        </div>
        <div style='margin-top:.5rem;color:#5b4d8a;font-size:.9rem'>
            English · Hindi · Punjabi · Hinglish  ·  VADER + BERT + Emotion + Aspect
        </div>
    </div>""", unsafe_allow_html=True)

    feats = [
        ("🏢","Name-Only Input","Just type a name — auto-fetches reviews"),
        ("🧠","Emotion Detection","Joy, anger, sadness, fear + 4 more"),
        ("🎯","Aspect Analysis","Food, service, price, quality & more"),
        ("📊","Dual Analysis","Separate Review & Rating analysis pages"),
    ]
    cols = st.columns(4)
    for col,(icon,title,desc) in zip(cols,feats):
        col.markdown(f"""
        <div class='glass' style='text-align:center;padding:1.3rem .85rem'>
            <div style='font-size:1.9rem;margin-bottom:.4rem'>{icon}</div>
            <div style='font-weight:700;color:#c4b5fd;margin-bottom:.18rem'>{title}</div>
            <div style='font-size:.8rem;color:#7c6aad'>{desc}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>",unsafe_allow_html=True)
    _,btn,_ = st.columns([2,1,2])
    with btn:
        if st.button("🚀  Get Started",use_container_width=True):
            st.session_state.page = "login"; st.rerun()
    st.markdown("<div style='text-align:center;margin-top:3.5rem;color:#2d2460;font-size:.76rem'>Industrial Training Portfolio · FastAPI + Streamlit</div>",unsafe_allow_html=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PAGE: Login
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def page_login():
    _,center,_ = st.columns([1,1.2,1])
    with center:
        st.markdown("""
        <div style='text-align:center;margin-bottom:1.8rem'>
            <div style='font-size:2.8rem'>🔮</div>
            <div class='hero' style='font-size:2.2rem'>Welcome Back</div>
            <div style='color:#a78bfa;margin-top:.5rem'>Sign in to access your dashboard</div>
        </div>""", unsafe_allow_html=True)
        st.markdown("<div class='glass'>", unsafe_allow_html=True)
        username = st.text_input("👤  Username", placeholder="Enter username")
        password = st.text_input("🔑  Password", type="password", placeholder="Enter password")
        st.markdown("<br>",unsafe_allow_html=True)
        if st.button("Sign In →", use_container_width=True):
            if DEMO_USERS.get(username) == password:
                st.session_state.logged_in = True
                st.session_state.username  = username
                st.session_state.page      = "dashboard"
                st.rerun()
            else:
                st.markdown("<div class='alert'>❌ Invalid credentials. Try <code>admin / admin123</code></div>", unsafe_allow_html=True)
        st.markdown("</div>",unsafe_allow_html=True)
        st.markdown("<br>",unsafe_allow_html=True)
        if st.button("← Back", use_container_width=True):
            st.session_state.page = "landing"; st.rerun()
        st.markdown("<div style='text-align:center;margin-top:1rem;color:#4a3d6b;font-size:.78rem'>Demo: <code style='color:#a78bfa'>admin / admin123</code></div>",unsafe_allow_html=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PAGE: Dashboard (input + summary result)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def page_dashboard():
    _nav("dashboard")
    backend = _backend_warn()

    left, right = st.columns([1.1, 1.9], gap="large")

    # ── INPUT FORM ────────────────────────────────────────────────────────────
    with left:
        st.markdown("<div class='st2'>📝 Input</div>",unsafe_allow_html=True)

        company     = st.text_input("🏢  Company / Restaurant / College / Mall *",
                                    placeholder="e.g. Zomato · IIT Delhi · Select City Walk")
        location    = st.text_input("📍  Location (optional)",
                                    placeholder="e.g. Delhi, Mumbai, Bangalore")

        st.markdown("<div class='div'></div>",unsafe_allow_html=True)
        st.markdown("<div style='color:#a78bfa;font-size:.8rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em;margin-bottom:.6rem'>Optional Inputs (Priority: Text > File > URL > Auto-fetch)</div>",unsafe_allow_html=True)

        review_text = st.text_area("✍️  Review Text", height=110,
                                   placeholder="Paste reviews here (one per line).\nLeave blank to auto-fetch by name.")
        url         = st.text_input("🌐  Scrape URL", placeholder="https://example.com/reviews")
        uploaded    = st.file_uploader("📁  Upload CSV / TXT / PDF / DOCX",
                                       type=["csv","txt","pdf","docx","doc"])

        st.markdown("<br>",unsafe_allow_html=True)
        run_btn = st.button("🔍  Analyze", use_container_width=True)

        # Priority indicator
        if review_text:   priority_msg = "✅ Priority: Review Text"
        elif uploaded:    priority_msg = "✅ Priority: Uploaded File"
        elif url:         priority_msg = "✅ Priority: URL Scraping"
        elif company:     priority_msg = "✅ Priority: Auto-fetch by Name"
        else:             priority_msg = ""
        if priority_msg:
            st.markdown(f"<div style='color:#a78bfa;font-size:.8rem;margin-top:.4rem'>{priority_msg}</div>",unsafe_allow_html=True)

        # Quick single test
        st.markdown("<div class='div'></div>",unsafe_allow_html=True)
        st.markdown("<div class='st2' style='font-size:1rem'>⚡ Quick Single Test</div>",unsafe_allow_html=True)
        quick = st.text_input("Type one review for instant result", placeholder="Great food, terrible service!")
        if quick:
            if backend:
                with st.spinner(""):
                    d,err = _api("post","/analyze/",json={"text":quick,"company":company or "Quick","save":False})
                if d:
                    _review_card({**d,"text":quick})
                    st.session_state.analysis_records.insert(0,{**d,"text":quick,"company":company or "Quick","timestamp":datetime.utcnow().isoformat()})
                else:
                    st.markdown(f"<div class='alert'>{err}</div>",unsafe_allow_html=True)
            else:
                lbl = random.choice(["positive","negative","neutral","angry"])
                _review_card({"text":quick,"final_label":lbl,"final_score":round(.4+random.random()*.6,3),"source":"quick","language":"en"})

    # ── RESULT PANEL ─────────────────────────────────────────────────────────
    with right:
        if run_btn:
            if not company:
                st.markdown("<div class='alert'>Please enter a company / entity name.</div>",unsafe_allow_html=True)
            elif not backend:
                texts = [l.strip() for l in (review_text or "").splitlines() if l.strip()] or ["Sample review."]
                result = _demo_result(company, location or "", texts)
                result["timestamp"] = datetime.utcnow().isoformat()
                st.session_state.result = result
                st.session_state.history.insert(0, result)
                for r in result["reviews"]:
                    st.session_state.analysis_records.insert(0,{**r,"company":company,"timestamp":result["timestamp"]})
                st.markdown("<div class='ok'>✅ Demo analysis complete.</div>",unsafe_allow_html=True)
                time.sleep(.3); st.rerun()
            else:
                with st.spinner("🔮 Fetching and analysing reviews…"):
                    form = {"company": company, "location": location or ""}
                    if review_text: form["review_text"] = review_text
                    if url:         form["url"]         = url
                    files = {}
                    if uploaded:
                        files["file"] = (uploaded.name, uploaded.getvalue(), uploaded.type or "application/octet-stream")
                    d, err = _api("post", "/aggregate/", data=form, files=files if files else None)

                if d:
                    d["timestamp"] = datetime.utcnow().isoformat()
                    st.session_state.result = d
                    st.session_state.history.insert(0, d)
                    for r in d.get("reviews",[]):
                        st.session_state.analysis_records.insert(0,{**r,"company":company,"timestamp":d["timestamp"]})
                    if d.get("warning"):
                        st.markdown(f"<div class='warn'>⚠️ {d['warning']}</div>",unsafe_allow_html=True)
                    if d.get("suggestions"):
                        st.markdown("<div class='warn'>📍 Did you mean one of these locations?</div>",unsafe_allow_html=True)
                        for sug in d["suggestions"][:3]:
                            st.markdown(f"<div style='color:#c4b5fd;font-size:.85rem;margin-left:1rem'>• {sug.get('description','')}</div>",unsafe_allow_html=True)
                    st.markdown("<div class='ok'>✅ Analysis complete!</div>",unsafe_allow_html=True)
                    time.sleep(.35); st.rerun()
                else:
                    st.markdown(f"<div class='alert'>{err}</div>",unsafe_allow_html=True)

        result = st.session_state.get("result")
        if not result:
            st.markdown("""
            <div class='glass' style='text-align:center;padding:4.5rem 2rem'>
                <div style='font-size:3.2rem;margin-bottom:.9rem'>🔮</div>
                <div style='font-size:1.05rem;color:#5b4d8a'>
                    Enter a <strong style='color:#a78bfa'>company name</strong> and click
                    <strong style='color:#a78bfa'>Analyze</strong>.<br>
                    All other fields are optional — the system auto-fetches reviews by name.
                </div>
            </div>""",unsafe_allow_html=True)
            return

        _render_summary(result)


def _render_summary(result):
    """Company header + summary overview on dashboard."""
    stats   = result.get("stats",{})
    company = result.get("company","")
    loc     = result.get("location","")
    grade   = result.get("grade",score_to_grade(stats.get("avg_score",.5)))
    overall = stats.get("overall_sentiment","neutral")
    et      = result.get("entity_type","")

    h1,h2 = st.columns([3,1])
    h1.markdown(f"""
    <div class='fade'>
        <div style='color:#a78bfa;font-size:.76rem;text-transform:uppercase;letter-spacing:.1em'>{et.replace("_"," ").title()} · Report</div>
        <div style='font-size:1.85rem;font-weight:900;color:#ede9ff'>{company}</div>
        <div style='color:#7c6aad;font-size:.84rem;margin-top:.18rem'>
            {("📍 "+loc+" · ") if loc else ""}{LABEL_EMOJI.get(overall,"❓")} <strong style='color:#c4b5fd'>{overall.title()}</strong>
            · {stats.get("total",0)} reviews · {", ".join(result.get("sources_used",[]))}
        </div>
    </div>""", unsafe_allow_html=True)
    h2.markdown(f"""
    <div style='text-align:right;padding-top:.3rem'>
        <div style='font-size:.68rem;color:#7c6aad;text-transform:uppercase;letter-spacing:.1em;margin-bottom:.18rem'>Grade</div>
        <span class='gb'>{grade}</span>
    </div>""", unsafe_allow_html=True)
    st.markdown("<div class='div'></div>",unsafe_allow_html=True)

    _metrics5(stats)

    # AI Summary
    ai = result.get("ai_summary","")
    if ai:
        st.markdown(f"""
        <div style='background:rgba(124,58,237,.08);border:1px solid rgba(167,139,250,.2);
                    border-radius:14px;padding:1rem 1.2rem;margin-bottom:1rem'>
            <div style='font-size:.75rem;color:#a78bfa;text-transform:uppercase;letter-spacing:.08em;margin-bottom:.4rem'>🧠 AI Summary</div>
            <div style='color:#d4c8ff;font-size:.9rem;line-height:1.65'>{ai}</div>
        </div>""", unsafe_allow_html=True)

    # Keywords
    kw = result.get("keywords",[])
    if kw:
        kw_html = "".join([f"<span class='kw'>{k}</span>" for k in kw[:12]])
        st.markdown(f"<div style='margin-bottom:.8rem'><span style='color:#a78bfa;font-size:.78rem;font-weight:600;text-transform:uppercase;letter-spacing:.08em'>Keywords: </span>{kw_html}</div>",unsafe_allow_html=True)

    # Quick charts
    c1,c2 = st.columns(2)
    c1.plotly_chart(pie_chart(stats), use_container_width=True)
    c2.plotly_chart(gauge_chart(stats.get("avg_score",.5)), use_container_width=True)

    # Navigation buttons to deep-dive pages
    st.markdown("<div class='div'></div>",unsafe_allow_html=True)
    b1,b2,b3 = st.columns(3)
    if b1.button("🔍 Full Review Analysis", use_container_width=True):
        st.session_state.page = "review_analysis"; st.rerun()
    if b2.button("⭐ Rating Analysis", use_container_width=True):
        st.session_state.page = "rating_analysis"; st.rerun()
    if b3.button("📜 View History", use_container_width=True):
        st.session_state.page = "history"; st.rerun()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PAGE: Review Analysis  (sentiment + emotion + aspect + keywords)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def page_review_analysis():
    _nav("review_analysis")
    _backend_warn()

    result = st.session_state.get("result")
    if not result:
        st.markdown("""
        <div class='glass' style='text-align:center;padding:4rem 2rem'>
            <div style='font-size:3rem;margin-bottom:.8rem'>🔍</div>
            <div style='font-size:1.05rem;color:#5b4d8a'>
                No analysis yet. Go to <strong style='color:#a78bfa'>Dashboard</strong> and run an analysis first.
            </div>
        </div>""", unsafe_allow_html=True)
        if st.button("← Go to Dashboard"): st.session_state.page="dashboard"; st.rerun()
        return

    stats   = result.get("stats",{})
    reviews = result.get("reviews",[])
    company = result.get("company","")
    emo_sum = result.get("emotion_summary",{})
    asp_sum = result.get("aspect_summary",{})
    kw      = result.get("keywords",[])
    ai      = result.get("ai_summary","")

    # Header
    st.markdown(f"<div class='st2'>🔍 Review Analysis — {company}</div>",unsafe_allow_html=True)

    # ── Section 1: Sentiment ──────────────────────────────────────────────────
    st.markdown("#### 📊 Sentiment Distribution", unsafe_allow_html=False)
    _metrics5(stats)
    c1,c2,c3 = st.columns(3)
    c1.plotly_chart(pie_chart(stats), use_container_width=True)
    c2.plotly_chart(bar_chart(stats), use_container_width=True)
    c3.plotly_chart(gauge_chart(stats.get("avg_score",.5)), use_container_width=True)

    tl = timeline_chart(reviews)
    if tl:
        st.markdown("#### 📈 Sentiment Timeline")
        st.plotly_chart(tl, use_container_width=True)

    st.markdown("<div class='div'></div>",unsafe_allow_html=True)

    # ── Section 2: Emotion Detection ─────────────────────────────────────────
    st.markdown("#### 🧠 Emotion Detection", unsafe_allow_html=False)

    if emo_sum:
        # Emotion bar chart
        ef = emotion_bar(emo_sum)
        if ef: st.plotly_chart(ef, use_container_width=True)

        # Dominant emotion highlight
        dom_emo = max(emo_sum, key=emo_sum.get, default="")
        dom_pct = round(emo_sum.get(dom_emo,0)*100,1)
        st.markdown(f"""
        <div style='background:rgba(124,58,237,.08);border:1px solid rgba(167,139,250,.2);
                    border-radius:14px;padding:1rem 1.3rem;margin-bottom:1rem'>
            <div style='font-size:.75rem;color:#a78bfa;text-transform:uppercase;letter-spacing:.08em;margin-bottom:.5rem'>Dominant Emotion</div>
            <div style='display:flex;align-items:center;gap:1rem;flex-wrap:wrap'>
                <span style='font-size:2.5rem'>{EMO_ICON.get(dom_emo,'❓')}</span>
                <div>
                    <div style='font-size:1.4rem;font-weight:700;color:#c4b5fd'>{dom_emo.title()}</div>
                    <div style='font-size:.85rem;color:#7c6aad'>Avg share across all reviews: {dom_pct}%</div>
                </div>
            </div>
        </div>""", unsafe_allow_html=True)

        # All emotions as pills
        pills = "".join([
            f"<span class='ep' style='background:{EMO_C.get(e,'#a78bfa')}22;color:{EMO_C.get(e,'#a78bfa')};border:1px solid {EMO_C.get(e,'#a78bfa')}44'>"
            f"{EMO_ICON.get(e,'')} {e.title()}: {round(v*100,1)}%</span>"
            for e, v in sorted(emo_sum.items(), key=lambda x:x[1], reverse=True)
        ])
        st.markdown(f"<div style='margin-bottom:1rem'>{pills}</div>",unsafe_allow_html=True)
    else:
        st.info("No emotion data available.")

    st.markdown("<div class='div'></div>",unsafe_allow_html=True)

    # ── Section 3: Aspect-Based Sentiment ────────────────────────────────────
    st.markdown("#### 🎯 Aspect-Based Sentiment", unsafe_allow_html=False)

    if asp_sum:
        ar = aspect_radar(asp_sum)
        if ar:
            a1,a2 = st.columns([1.2,1.8])
            a1.plotly_chart(ar, use_container_width=True)
            with a2:
                st.markdown("<br>",unsafe_allow_html=True)
                for asp, data in sorted(asp_sum.items(), key=lambda x:x[1].get("avg_score",0.5), reverse=True):
                    dom  = data.get("dominant","neutral")
                    avg  = data.get("avg_score",0.5)
                    pct  = int(avg*100)
                    bc   = C.get(dom,"#7c3aed")
                    st.markdown(f"""
                    <div style='display:flex;align-items:center;gap:.75rem;margin-bottom:.5rem'>
                        <span style='width:100px;color:#c4b5fd;font-size:.88rem;font-weight:600;text-transform:capitalize'>{asp}</span>
                        <span class='ac {dom}'>{dom}</span>
                        <div style='flex:1'>
                            <div class='sbw'><div class='sbf' style='width:{pct}%;background:{bc}'></div></div>
                        </div>
                        <span class='mono'>{avg:.2f}</span>
                    </div>""", unsafe_allow_html=True)
    else:
        st.info("No aspect data detected. Aspect analysis requires text with specific topic mentions.")

    st.markdown("<div class='div'></div>",unsafe_allow_html=True)

    # ── Section 4: Keywords + AI Summary ─────────────────────────────────────
    c_kw, c_ai = st.columns(2)
    with c_kw:
        st.markdown("#### 🔑 Top Keywords")
        if kw:
            kw_html = "".join([f"<span class='kw'>{k}</span>" for k in kw])
            st.markdown(f"<div>{kw_html}</div>",unsafe_allow_html=True)
        else:
            st.info("No keywords extracted.")
    with c_ai:
        st.markdown("#### 🧠 AI Summary")
        if ai:
            st.markdown(f"<div style='color:#d4c8ff;font-size:.88rem;line-height:1.65'>{ai}</div>",unsafe_allow_html=True)

    st.markdown("<div class='div'></div>",unsafe_allow_html=True)

    # ── Section 5: Individual Reviews ────────────────────────────────────────
    st.markdown("#### 📋 Individual Reviews")
    fa,fb,fc_ = st.columns([2,2,3])
    fltr = fa.selectbox("Sentiment",["All","positive","negative","neutral","angry"],key="ra_fltr")
    femo = fb.selectbox("Emotion",["All"]+list(EMO_ICON.keys()),key="ra_emo")
    fsrch= fc_.text_input("🔍 Search",placeholder="keyword…",key="ra_srch")

    shown = reviews
    if fltr != "All": shown = [r for r in shown if r.get("final_label")==fltr]
    if femo != "All": shown = [r for r in shown if r.get("dominant_emotion","") == femo]
    if fsrch: shown = [r for r in shown if fsrch.lower() in r.get("text","").lower()]

    st.markdown(f"<div style='color:#7c6aad;font-size:.8rem;margin-bottom:.6rem'>"
                f"Showing <strong style='color:#c4b5fd'>{len(shown)}</strong> / {len(reviews)}</div>",unsafe_allow_html=True)

    for i,r in enumerate(shown[:80]):
        _review_card(r, i)

    if reviews:
        df_exp = pd.DataFrame([{"Company":company,"Text":r.get("text",""),"Label":r.get("final_label",""),
                                 "Score":r.get("final_score",""),"Emotion":r.get("dominant_emotion",""),
                                 "Language":r.get("language",""),"Source":r.get("source","")} for r in reviews])
        st.download_button("⬇️ Export Reviews CSV", df_exp.to_csv(index=False).encode(),
                           f"{company}_reviews.csv","text/csv",use_container_width=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PAGE: Rating Analysis  (stars, distribution, trend, mismatch)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def page_rating_analysis():
    _nav("rating_analysis")
    _backend_warn()

    result = st.session_state.get("result")
    if not result:
        st.markdown("""
        <div class='glass' style='text-align:center;padding:4rem 2rem'>
            <div style='font-size:3rem;margin-bottom:.8rem'>⭐</div>
            <div style='font-size:1.05rem;color:#5b4d8a'>
                No analysis yet. Go to <strong style='color:#a78bfa'>Dashboard</strong> and run an analysis first.
            </div>
        </div>""", unsafe_allow_html=True)
        if st.button("← Go to Dashboard"): st.session_state.page="dashboard"; st.rerun()
        return

    company = result.get("company","")
    reviews = result.get("reviews",[])
    rd      = result.get("rating_data",{})
    stats   = result.get("stats",{})

    st.markdown(f"<div class='st2'>⭐ Rating Analysis — {company}</div>",unsafe_allow_html=True)

    if not rd.get("available"):
        st.markdown("""
        <div class='warn'>
            ⚠️ <strong>No star ratings available</strong> in the current dataset.<br>
            Ratings are extracted from Trustpilot, Google Places, or CSV files with a 'rating' column.
            The analysis below is based on <strong>sentiment scores</strong> as a proxy.
        </div>""",unsafe_allow_html=True)
        st.markdown("<br>",unsafe_allow_html=True)

        # Sentiment-as-rating proxy
        st.markdown("#### 📊 Sentiment Score Distribution (as proxy for rating)")
        c1,c2 = st.columns(2)
        c1.plotly_chart(gauge_chart(stats.get("avg_score",.5)),use_container_width=True)
        tl = timeline_chart(reviews)
        if tl: c2.plotly_chart(tl,use_container_width=True)

        st.markdown("#### 🧠 Sentiment vs Perceived Rating")
        st.markdown("""
        <div style='background:rgba(124,58,237,.08);border:1px solid rgba(167,139,250,.2);
                    border-radius:14px;padding:1rem 1.2rem'>
            <div style='color:#d4c8ff;font-size:.88rem;line-height:1.65'>
                No explicit star ratings were found. The sentiment score (0–100%) can be interpreted
                as a proxy: <strong style='color:#10b981'>≥65% ≈ 4–5 stars</strong>,
                <strong style='color:#f59e0b'>40–65% ≈ 3 stars</strong>,
                <strong style='color:#ef4444'>&lt;40% ≈ 1–2 stars</strong>.
            </div>
        </div>""",unsafe_allow_html=True)
        return

    # ── Section 1: Overview ───────────────────────────────────────────────────
    avg_r    = rd.get("avg_rating",0)
    total_r  = rd.get("total_rated",0)
    dist     = rd.get("distribution",{})

    # Star display
    full  = int(avg_r)
    half  = 1 if avg_r - full >= 0.5 else 0
    empty = 5 - full - half
    star_html = "★"*full + ("½" if half else "") + "☆"*empty

    ov1,ov2,ov3 = st.columns(3)
    ov1.markdown(f"""
    <div class='mc' style='padding:1.5rem'>
        <div style='font-size:3rem;color:#fbbf24'>{star_html}</div>
        <div class='v' style='font-size:2.8rem'>{avg_r}</div>
        <div class='l'>Average Rating</div>
    </div>""",unsafe_allow_html=True)
    ov2.markdown(f"<div class='mc'><div class='v'>{total_r}</div><div class='l'>Total Rated</div></div>",unsafe_allow_html=True)
    ov3.markdown(f"<div class='mc'><div class='v'>{rd.get('mismatch_count',0)}</div><div class='l'>Mismatches</div></div>",unsafe_allow_html=True)

    st.markdown("<br>",unsafe_allow_html=True)

    # ── Section 2: Star Distribution ─────────────────────────────────────────
    st.markdown("#### 📊 Star Distribution")
    d1,d2 = st.columns([1.4,1.6])
    d1.plotly_chart(star_dist_chart(dist),use_container_width=True)
    with d2:
        total_d = max(sum(dist.values()),1)
        for star in range(5,0,-1):
            count = dist.get(star,0)
            pct   = int(count/total_d*100)
            bar_c = ["#10b981","#34d399","#fbbf24","#f97316","#ef4444"][5-star]
            st.markdown(f"""
            <div style='display:flex;align-items:center;gap:.7rem;margin-bottom:.55rem'>
                <span style='color:#fbbf24;font-size:1rem;width:80px'>{"★"*star}{"☆"*(5-star)}</span>
                <div style='flex:1'><div class='sbw'><div class='sbf' style='width:{pct}%;background:{bar_c}'></div></div></div>
                <span class='mono'>{count} ({pct}%)</span>
            </div>""",unsafe_allow_html=True)

    st.markdown("<div class='div'></div>",unsafe_allow_html=True)

    # ── Section 3: Rating Trend ───────────────────────────────────────────────
    st.markdown("#### 📈 Rating Trend")
    rt = rating_trend_chart(reviews)
    if rt:
        st.plotly_chart(rt, use_container_width=True)
    else:
        # Sentiment trend as proxy
        tl = timeline_chart(reviews)
        if tl:
            st.markdown("<div style='color:#7c6aad;font-size:.82rem;margin-bottom:.5rem'>Showing sentiment score trend (no per-review star ratings available)</div>",unsafe_allow_html=True)
            st.plotly_chart(tl, use_container_width=True)

    # ── Section 4: Sentiment vs Rating Mismatch ───────────────────────────────
    st.markdown("<div class='div'></div>",unsafe_allow_html=True)
    st.markdown("#### 🔀 Sentiment vs Rating Mismatch")

    mismatches = rd.get("mismatches",[])
    if mismatches:
        st.markdown(f"""
        <div class='warn' style='margin-bottom:.9rem'>
            ⚠️ Found <strong>{len(mismatches)}</strong> mismatches where star rating and sentiment disagree.
            These reviews may indicate sarcasm, mixed feedback, or rating bias.
        </div>""",unsafe_allow_html=True)
        for mm in mismatches:
            mtype = mm.get("type","")
            icon  = "⬆️" if "positive_rating" in mtype else "⬇️"
            label_color = "#34d399" if "positive_rating" in mtype else "#f87171"
            stars = int(round(float(mm.get("rating",3))))
            st.markdown(f"""
            <div class='rc neutral' style='border-left-color:#f59e0b'>
                <div style='display:flex;align-items:center;gap:.6rem;flex-wrap:wrap'>
                    <span style='font-size:1rem'>{icon}</span>
                    <span style='color:#fbbf24'>{"★"*stars}{"☆"*(5-stars)}</span>
                    <span class='badge {"negative" if "positive_rating" in mtype else "positive"}'>{mm.get("sentiment","").upper()}</span>
                    <span style='color:#7c6aad;font-size:.78rem'>{mtype.replace("_"," ")}</span>
                </div>
                <div class='rt'>{mm.get("text","")[:200]}…</div>
            </div>""",unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class='ok'>
            ✅ No significant sentiment vs rating mismatches detected.
            Ratings and sentiments are generally aligned.
        </div>""",unsafe_allow_html=True)

    # ── Export ────────────────────────────────────────────────────────────────
    rated_reviews = [r for r in reviews if r.get("rating") is not None]
    if rated_reviews:
        st.markdown("<br>",unsafe_allow_html=True)
        df_r = pd.DataFrame([{"Text":r.get("text",""),"Rating":r.get("rating",""),
                               "Sentiment":r.get("final_label",""),"Score":r.get("final_score","")} for r in rated_reviews])
        st.download_button("⬇️ Export Ratings CSV",df_r.to_csv(index=False).encode(),
                           f"{company}_ratings.csv","text/csv",use_container_width=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PAGE: History
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def page_history():
    _nav("history")
    bk = _backend_warn()

    st.markdown("<div class='st2'>📜 Analysis History</div>",unsafe_allow_html=True)

    sessions = list(st.session_state.history)

    if bk:
        d,_ = _api("get","/aggregate/sessions?limit=50")
        if d:
            existing = {s.get("session_id") for s in sessions}
            for row in d:
                if row.get("id") not in existing:
                    sessions.append({
                        "company":row["company"],"location":row.get("location",""),
                        "entity_type":row.get("entity_type",""),
                        "stats":{"total":row["total"],"positive":row["positive"],"negative":row["negative"],
                                 "neutral":row["neutral"],"angry":row["angry"],"avg_score":row["avg_score"],
                                 "overall_sentiment":"positive" if row["avg_score"]>=.6 else "negative" if row["avg_score"]<=.35 else "neutral"},
                        "grade":row["grade"],"sources_used":row.get("sources",[]),
                        "emotion_summary":row.get("emotion_summary",{}),"aspect_summary":row.get("aspect_summary",{}),
                        "ai_summary":row.get("ai_summary",""),"reviews":[],"rating_data":{"available":False},
                        "keywords":[],"timestamp":row["created_at"],"session_id":row["id"],
                    })

    if not sessions:
        st.markdown("""
        <div class='glass' style='text-align:center;padding:4rem 2rem'>
            <div style='font-size:3rem;margin-bottom:.8rem'>📜</div>
            <div style='font-size:1.05rem;color:#5b4d8a'>No history yet. Run an analysis from the Dashboard.</div>
        </div>""",unsafe_allow_html=True)
        return

    # Lifetime stats
    companies  = list({s["company"] for s in sessions})
    all_scores = [s["stats"]["avg_score"] for s in sessions]
    tot_revs   = sum(s["stats"].get("total",0) for s in sessions)

    ls1,ls2,ls3,ls4 = st.columns(4)
    ls1.markdown(f"<div class='mc'><div class='v'>{len(sessions)}</div><div class='l'>Sessions</div></div>",unsafe_allow_html=True)
    ls2.markdown(f"<div class='mc'><div class='v'>{tot_revs}</div><div class='l'>Reviews</div></div>",unsafe_allow_html=True)
    ls3.markdown(f"<div class='mc'><div class='v'>{len(companies)}</div><div class='l'>Companies</div></div>",unsafe_allow_html=True)
    ls4.markdown(f"<div class='mc'><div class='v'>{sum(all_scores)/max(len(all_scores),1)*100:.0f}%</div><div class='l'>Avg Score</div></div>",unsafe_allow_html=True)
    st.markdown("<br>",unsafe_allow_html=True)

    # Trend chart
    if len(sessions)>=2:
        df_t = pd.DataFrame([{"#":i+1,"Company":s["company"],"Score":s["stats"]["avg_score"]}
                              for i,s in enumerate(reversed(sessions))])
        fig_t = px.line(df_t,x="#",y="Score",color_discrete_sequence=["#a78bfa"],markers=True,hover_data={"Company":True})
        fig_t.update_traces(marker=dict(size=9,color="#7c3aed",line=dict(width=1.5,color="#c4b5fd")),line=dict(width=2.5))
        fig_t.update_layout(**_dl(height=200,
            xaxis=dict(showgrid=False,color="#a78bfa"),
            yaxis=dict(showgrid=True,gridcolor="rgba(167,139,250,.1)",color="#a78bfa",range=[0,1.05])))
        st.plotly_chart(fig_t,use_container_width=True)

    # Filter bar
    ha,hb,hc_ = st.columns([2,2,3])
    h_comp  = ha.selectbox("Company",["All"]+sorted(companies),key="hc")
    h_grade = hb.selectbox("Grade",["All","A+","A","B","C","D","F"],key="hg")
    h_srch  = hc_.text_input("🔍 Search",placeholder="company name…",key="hs")

    shown = sessions
    if h_comp  != "All": shown = [s for s in shown if s["company"]==h_comp]
    if h_grade != "All": shown = [s for s in shown if s.get("grade")==h_grade]
    if h_srch:           shown = [s for s in shown if h_srch.lower() in s["company"].lower()]

    st.markdown(f"<div style='color:#7c6aad;font-size:.8rem;margin-bottom:.7rem'>"
                f"Showing <strong style='color:#c4b5fd'>{len(shown)}</strong> of {len(sessions)}</div>",unsafe_allow_html=True)

    for i,s in enumerate(shown):
        stats  = s.get("stats",{})
        comp   = s.get("company","")
        loc    = s.get("location","")
        grade  = s.get("grade",score_to_grade(stats.get("avg_score",.5)))
        overall= stats.get("overall_sentiment","neutral")
        avg    = stats.get("avg_score",.5)
        total  = stats.get("total",0)
        ts     = str(s.get("timestamp",""))[:19].replace("T"," ")
        pct    = int(avg*100)
        gc     = {"A+":"#10b981","A":"#34d399","B":"#a78bfa","C":"#f59e0b","D":"#f87171","F":"#ef4444"}.get(grade,"#7c3aed")
        pos_w  = int(stats.get("positive",0)/max(total,1)*100)
        neu_w  = int(stats.get("neutral",0)/max(total,1)*100)
        neg_w  = int(stats.get("negative",0)/max(total,1)*100)
        ang_w  = max(0,100-pos_w-neu_w-neg_w)
        et     = s.get("entity_type","")
        dom_emo= (max(s.get("emotion_summary",{}),key=s.get("emotion_summary",{}).get) if s.get("emotion_summary") else "")
        ai_short = s.get("ai_summary","")[:120]+"…" if len(s.get("ai_summary",""))>120 else s.get("ai_summary","")

        st.markdown(f"""
        <div class='hr'>
            <div style='display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.5rem'>
                <div style='display:flex;align-items:center;gap:.7rem'>
                    <span style='font-size:1.6rem'>{LABEL_EMOJI.get(overall,"❓")}</span>
                    <div>
                        <div style='font-weight:700;font-size:.98rem;color:#ede9ff'>{comp}</div>
                        <div style='font-size:.73rem;color:#7c6aad;margin-top:.08rem'>
                            {("📍"+loc+" · ") if loc else ""}{ts} · {et.replace("_"," ")} · {total} reviews
                            {(" · 🧠 "+dom_emo) if dom_emo else ""}
                        </div>
                    </div>
                </div>
                <div style='display:flex;align-items:center;gap:.9rem'>
                    <div style='text-align:center'>
                        <div style='font-size:1.45rem;font-weight:900;color:{gc}'>{grade}</div>
                        <div style='font-size:.66rem;color:#7c6aad;text-transform:uppercase'>grade</div>
                    </div>
                    <div style='text-align:center'>
                        <div style='font-size:1.2rem;font-weight:700;color:#c4b5fd'>{pct}%</div>
                        <div style='font-size:.66rem;color:#7c6aad;text-transform:uppercase'>score</div>
                    </div>
                    <div style='font-size:.76rem;color:#7c6aad'>😊{stats.get("positive",0)} 😐{stats.get("neutral",0)} 😡{stats.get("negative",0)} 😤{stats.get("angry",0)}</div>
                </div>
            </div>
            <div style='margin-top:.65rem;height:6px;border-radius:50px;overflow:hidden;display:flex;gap:2px'>
                <div style='width:{pos_w}%;background:#10b981'></div>
                <div style='width:{neu_w}%;background:#f59e0b'></div>
                <div style='width:{neg_w}%;background:#ef4444'></div>
                <div style='width:{ang_w}%;background:#dc2626'></div>
            </div>
            {f"<div style='color:#7c6aad;font-size:.78rem;margin-top:.45rem;font-style:italic'>{ai_short}</div>" if ai_short else ""}
        </div>""",unsafe_allow_html=True)

        if s.get("reviews"):
            if st.button(f"📊 View Report — {comp}", key=f"hv_{i}"):
                st.session_state.result = s
                st.session_state.page = "dashboard"; st.rerun()

    # Export
    if shown:
        st.markdown("<br>",unsafe_allow_html=True)
        df_h = pd.DataFrame([{
            "Company":s.get("company",""),"Location":s.get("location",""),
            "EntityType":s.get("entity_type",""),"Total":s["stats"].get("total",0),
            "Positive":s["stats"].get("positive",0),"Negative":s["stats"].get("negative",0),
            "Neutral":s["stats"].get("neutral",0),"Angry":s["stats"].get("angry",0),
            "AvgScore":s["stats"].get("avg_score",0),"Grade":s.get("grade",""),
            "Sources":", ".join(s.get("sources_used",[])),"Timestamp":s.get("timestamp",""),
        } for s in shown])
        st.download_button("⬇️ Export History CSV",df_h.to_csv(index=False).encode(),
                           "history.csv","text/csv",use_container_width=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Router
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def main():
    page = st.session_state.page
    protected = {"dashboard","review_analysis","rating_analysis","history"}
    if page in protected and not st.session_state.logged_in:
        st.session_state.page = "login"; page = "login"

    if   page == "landing":         page_landing()
    elif page == "login":           page_login()
    elif page == "dashboard":       page_dashboard()
    elif page == "review_analysis": page_review_analysis()
    elif page == "rating_analysis": page_rating_analysis()
    elif page == "history":         page_history()

if __name__ == "__main__":
    main()
