"""HTML rendering helpers for the МИСП dashboard.

National view + region detail. Clicking a scorecard cell or region name
sets `?region=XX`; `app.py` reads that param and switches between views.
"""
from __future__ import annotations

import urllib.parse

import numpy as np
import pandas as pd
import streamlit as st

from .index import BLOCK_IDS
from .spec import BLOCKS, NATIONAL_LAST_UPDATE, REGIONS, SOURCES, TIERS, tier_of

CSS = """
<style>
  /* ---- Streamlit chrome trimming ---- */
  .main .block-container {padding-top:0.6rem;padding-bottom:1rem;max-width:1440px;}
  div[data-testid="stVerticalBlock"] {gap:1.4rem;}
  header[data-testid="stHeader"] {background:transparent;}
  #MainMenu, footer, [data-testid="stToolbar"] {display:none;}

  /* ---- Card frame ---- */
  div[data-testid="stVerticalBlockBorderWrapper"] {
    background:#fff;
    border:1px solid #e2e8f0 !important;
    border-radius:10px !important;
    padding:18px 20px !important;
    box-shadow:0 1px 3px rgba(15,23,42,0.04);
    margin-bottom:0.4rem;
  }
  div[data-testid="stVerticalBlockBorderWrapper"] .card-title:first-child {margin-top:0;}

  /* ---- Header ---- */
  .misp-hdr {background:#1B3A6B;color:#fff;padding:18px 24px;border-radius:10px;margin-bottom:12px;
             display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;}
  .misp-hdr h1 {font-size:22px;font-weight:500;margin:0;letter-spacing:0.3px;line-height:1.2;}
  .misp-hdr .sub {font-size:13px;color:rgba(255,255,255,0.82);margin-top:5px;}
  .misp-hdr .filters {display:flex;gap:8px;flex-wrap:wrap;}
  .misp-hdr .chip {font-size:13px;padding:7px 14px;border-radius:7px;
                   border:1px solid rgba(255,255,255,0.30);
                   background:rgba(255,255,255,0.10);color:#fff;font-weight:500;}

  /* ---- KPI cards ---- */
  .kpi {background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:18px 20px;
        position:relative;overflow:hidden;height:100%;}
  .kpi .accent {position:absolute;top:0;left:0;width:5px;height:100%;}
  .kpi .lbl {font-size:13px;color:#475569;margin-bottom:6px;font-weight:500;
             text-transform:uppercase;letter-spacing:0.4px;}
  .kpi .val {font-size:30px;font-weight:600;color:#1E293B;line-height:1.1;}
  .kpi .chg {font-size:13px;margin-top:6px;color:#64748B;line-height:1.3;}

  /* ---- Card titles + captions ---- */
  .card-title {font-size:15px;font-weight:600;color:#1E293B;
               margin:2px 0 4px;display:flex;justify-content:space-between;align-items:center;gap:8px;}
  .card-title .badge {font-size:12px;padding:3px 10px;border-radius:10px;font-weight:500;
                      background:#E6F1FB;color:#0C447C;}
  .card-caption {font-size:12px;color:#64748B;margin:0 0 12px;line-height:1.45;}

  /* ---- Scorecard heatmap ---- */
  .scorecard {display:grid;grid-template-columns:repeat(7,1fr);grid-template-rows:repeat(4,1fr);
              gap:7px;height:380px;}
  .scorecard a.rg {border-radius:7px;display:flex;flex-direction:column;align-items:center;
                   justify-content:center;padding:6px;border:1px solid transparent;
                   text-decoration:none;cursor:pointer;transition:transform 0.15s, box-shadow 0.15s;
                   position:relative;}
  .scorecard a.rg .alert-badge {position:absolute;top:5px;right:5px;
                                color:#fff;font-size:11px;font-weight:700;
                                border-radius:50%;min-width:22px;height:22px;
                                display:flex;align-items:center;justify-content:center;
                                line-height:1;padding:0 6px;
                                box-shadow:0 2px 4px rgba(0,0,0,0.30);
                                border:1.5px solid #fff;}
  .scorecard a.rg:hover {transform:scale(1.04);z-index:2;border-color:#1B3A6B;
                          box-shadow:0 6px 14px rgba(27,58,107,0.22);}
  .scorecard .sc {font-size:26px;font-weight:700;line-height:1;}
  .scorecard .nm {font-size:12px;line-height:1.15;text-align:center;margin-top:5px;
                  font-weight:500;opacity:0.95;}
  .legend {display:flex;gap:18px;font-size:13px;color:#475569;margin-top:14px;flex-wrap:wrap;
           font-weight:500;}
  .legend .sq {width:14px;height:14px;border-radius:3px;display:inline-block;margin-right:6px;
               vertical-align:middle;border:1px solid #e2e8f0;}

  /* ---- Alerts ---- */
  .alerts {display:flex;flex-direction:column;gap:8px;}
  .alert {padding:10px 12px;background:#f8fafc;border-radius:7px;border-left:4px solid #94A3B8;}
  .alert .top {font-weight:600;font-size:13px;color:#1E293B;line-height:1.3;}
  .alert .bot {font-size:12px;color:#475569;margin-top:3px;line-height:1.4;}

  /* ---- Ranked table ---- */
  table.tbl {width:100%;border-collapse:collapse;font-size:13px;table-layout:auto;}
  table.tbl th {text-align:left;font-weight:600;font-size:12px;color:#475569;
                padding:9px 8px;border-bottom:1px solid #e2e8f0;
                text-transform:uppercase;letter-spacing:0.3px;}
  table.tbl td {padding:9px 8px;border-bottom:1px solid #f1f5f9;color:#1E293B;}
  table.tbl tr:last-child td {border-bottom:none;}
  table.tbl tr.crisis {background:#FFF5F5;}
  table.tbl tr.crisis td {color:#791F1F;}
  table.tbl th.active-block, table.tbl td.active-block {
    background:#E6F1FB;color:#0C447C;font-weight:700;}
  .pill {display:inline-block;padding:3px 11px;border-radius:11px;font-size:12px;font-weight:700;}
  .spark {display:inline-flex;align-items:flex-end;gap:1px;height:24px;}
  .spark .bar {width:4px;border-radius:1px 1px 0 0;}
  .dot {display:inline-block;width:10px;height:10px;border-radius:50%;}

  /* ---- Region hero ---- */
  .hero {display:grid;grid-template-columns:1fr auto;gap:24px;padding:22px 28px;
         background:linear-gradient(135deg,#1B3A6B 0%,#028090 100%);border-radius:10px;
         margin-bottom:12px;align-items:center;color:#fff;}
  .hero a.back {color:#fff;text-decoration:none;font-size:13px;font-weight:500;
                padding:7px 14px;border-radius:7px;background:rgba(255,255,255,0.15);
                border:1px solid rgba(255,255,255,0.28);display:inline-block;}
  .hero a.back:hover {background:rgba(255,255,255,0.25);}
  .hero .id {font-size:13px;color:rgba(255,255,255,0.78);letter-spacing:0.5px;
             margin-top:10px;text-transform:uppercase;font-weight:500;}
  .hero .nm {font-size:32px;font-weight:600;line-height:1.1;margin-top:4px;}
  .hero .sub {font-size:14px;color:rgba(255,255,255,0.85);margin-top:6px;line-height:1.4;}
  .hero .scbox {text-align:right;}
  .hero .sc {font-size:60px;font-weight:700;line-height:1;}
  .hero .sc-lbl {font-size:12px;color:rgba(255,255,255,0.78);text-transform:uppercase;
                 letter-spacing:0.5px;margin-top:4px;font-weight:500;}
  .hero .rk {display:inline-block;background:rgba(255,255,255,0.22);padding:5px 14px;
             border-radius:14px;font-size:13px;font-weight:500;margin-top:8px;}

  /* ---- District / mahalla grid ---- */
  .dist-grid {display:grid;grid-template-columns:repeat(7,1fr);gap:5px;}
  .mah-grid {display:grid;grid-template-columns:repeat(6,1fr);gap:5px;}
  .dist {padding:14px 8px;border-radius:6px;text-align:center;font-size:12px;font-weight:500;
         border:1px solid rgba(0,0,0,0.04);transition:transform 0.12s, box-shadow 0.12s;}
  .dist .dn {font-size:12px;opacity:0.85;line-height:1.15;font-weight:500;}
  .dist .dv {font-size:20px;font-weight:700;margin-top:5px;line-height:1;}
  .dist-link {display:block;text-decoration:none;color:inherit;}
  .dist-link:hover .dist {transform:scale(1.04);z-index:2;
                          box-shadow:0 4px 12px rgba(15,23,42,0.12);
                          border-color:#1B3A6B !important;}
  .dist-note {font-size:12px;color:#64748B;margin-top:12px;line-height:1.4;}

  .footer {font-size:12px;color:#64748B;padding:14px 4px;margin-top:14px;
           border-top:1px solid #e2e8f0;line-height:1.5;}

  /* ---- Auto recommendations (View 3 mockup) ---- */
  .recs-grid {display:grid;grid-template-columns:repeat(3,1fr);gap:14px;}
  .rec {padding:14px 16px;background:#f8fafc;border-radius:8px;border-left:4px solid #028090;
        display:flex;flex-direction:column;}
  .rec .head {display:flex;align-items:flex-start;gap:10px;margin-bottom:8px;}
  .rec .num {flex:0 0 28px;height:28px;border-radius:6px;background:#028090;color:#fff;
             font-weight:700;text-align:center;line-height:28px;font-size:13px;}
  .rec .title {flex:1;font-size:14px;font-weight:600;color:#1E293B;line-height:1.3;}
  .rec .desc {font-size:12px;color:#475569;margin-bottom:10px;line-height:1.5;}
  .rec .score-line {font-size:11px;font-weight:600;margin-bottom:10px;}
  .rec .meta {font-size:11px;color:#64748B;display:flex;flex-direction:column;gap:4px;
              border-top:1px solid #e2e8f0;padding-top:10px;margin-top:auto;}
  .rec .meta b {color:#475569;font-weight:600;margin-right:4px;}

  /* ---- Comparison panel (View 2 mockup bottom) ---- */
  .cmp {display:grid;grid-template-columns:1fr 40px 1fr;gap:14px;align-items:stretch;
        margin-top:6px;}
  .cmp-side {padding:14px 16px;background:#f8fafc;border-radius:8px;border:1px solid #e2e8f0;}
  .cmp-name {font-size:16px;font-weight:600;color:#1E293B;line-height:1.2;}
  .cmp-score {font-size:32px;font-weight:700;line-height:1;margin-top:6px;}
  .cmp-tier {font-size:11px;color:#64748B;text-transform:uppercase;letter-spacing:0.4px;
             margin-top:3px;margin-bottom:12px;font-weight:500;}
  .cmp-row {display:flex;align-items:center;font-size:12px;padding:5px 0;gap:6px;
            border-bottom:1px solid #f1f5f9;}
  .cmp-row:last-child {border-bottom:none;}
  .cmp-row .cmp-label {flex:0 0 110px;color:#475569;font-weight:500;}
  .cmp-row .cmp-bar {flex:1;height:8px;background:#e2e8f0;border-radius:4px;overflow:hidden;}
  .cmp-row .cmp-bar-fill {height:100%;border-radius:4px;}
  .cmp-row .cmp-val {flex:0 0 30px;text-align:right;font-weight:700;font-size:13px;
                      color:#1E293B;}
  .cmp-vs {display:flex;align-items:center;justify-content:center;font-size:22px;
           font-weight:700;color:#94A3B8;}
  .cmp-summary {margin-top:14px;padding:10px 14px;background:#fff;border-left:3px solid #028090;
                border-radius:6px;font-size:13px;color:#475569;line-height:1.5;}
  .cmp-summary b {color:#1E293B;}

  /* ---- Native <details> dropdowns inside the navy header ----
     Picking a year/quarter is a regular page navigation via <a href>, so
     no JS / inline event handlers / iframes / React-controlled selects. */
  .misp-hdr .dropdown {position:relative;display:inline-block;}
  .misp-hdr .dropdown summary.chip {
    cursor:pointer;list-style:none;user-select:none;
    transition:background-color 0.12s;
  }
  .misp-hdr .dropdown summary.chip::-webkit-details-marker {display:none;}
  .misp-hdr .dropdown summary.chip:hover {background-color:rgba(255,255,255,0.20);}
  .misp-hdr .dropdown[open] summary.chip {background-color:rgba(255,255,255,0.22);}
  .misp-hdr .dropdown ul.menu {
    position:absolute;top:calc(100% + 6px);left:0;
    background:#fff;color:#1E293B;
    border:1px solid #e2e8f0;border-radius:8px;
    box-shadow:0 6px 18px rgba(15,23,42,0.18);
    list-style:none;margin:0;padding:4px;
    min-width:140px;max-height:280px;overflow-y:auto;
    z-index:1000;
  }
  .misp-hdr .dropdown ul.menu li {padding:0;}
  .misp-hdr .dropdown ul.menu li a {
    display:block;padding:8px 12px;font-size:13px;
    color:#1E293B;text-decoration:none;border-radius:5px;font-weight:500;
  }
  .misp-hdr .dropdown ul.menu li a:hover {background:#f1f5f9;color:#028090;}
  .misp-hdr .dropdown ul.menu li a.active {background:#028090;color:#fff;font-weight:700;}
  .misp-hdr .dropdown ul.menu li a.active:hover {background:#0F766E;color:#fff;}
  .misp-hdr .dropdown ul.menu.region-menu {min-width:200px;max-height:340px;}

  /* ---- View 4 — Historical analysis ---- */
  .ind-grid {display:grid;grid-template-columns:repeat(7,1fr);gap:8px;margin-bottom:14px;}
  .ind-card {padding:11px 12px;background:#fff;border:1px solid #e2e8f0;border-radius:8px;
             text-decoration:none;color:#1E293B;text-align:center;transition:all 0.12s;
             display:flex;flex-direction:column;align-items:center;justify-content:center;}
  .ind-card:hover {border-color:#028090;background:#F0FDFA;}
  .ind-card.active {background:#028090;color:#fff;border-color:#028090;
                    box-shadow:0 4px 10px rgba(2,128,144,0.25);}
  .ind-card .ind-label {font-size:13px;font-weight:600;line-height:1.2;}
  .ind-card .ind-unit {font-size:11px;color:#94A3B8;margin-top:3px;}
  .ind-card.active .ind-unit {color:rgba(255,255,255,0.78);}

  .scen-list {display:flex;flex-direction:column;gap:8px;margin-top:6px;}
  .scen-row {display:flex;align-items:center;gap:10px;padding:10px 14px;
             background:#f8fafc;border-radius:7px;border-left:4px solid #94A3B8;}
  .scen-row.opt {border-left-color:#16A34A;}
  .scen-row.bas {border-left-color:#028090;}
  .scen-row.pes {border-left-color:#DC2626;}
  .scen-row .scen-name {flex:0 0 130px;font-size:13px;font-weight:600;color:#1E293B;}
  .scen-row .scen-desc {flex:1;font-size:11px;color:#64748B;line-height:1.4;}
  .scen-row .scen-val {flex:0 0 90px;text-align:right;font-size:15px;font-weight:700;}
  .scen-row .scen-prob {flex:0 0 50px;text-align:right;font-size:11px;color:#64748B;
                        background:#fff;border:1px solid #e2e8f0;border-radius:10px;
                        padding:2px 8px;}

  .stats-tbl {width:100%;border-collapse:collapse;font-size:13px;margin-top:6px;}
  .stats-tbl th {text-align:left;font-weight:600;font-size:12px;color:#475569;
                 padding:8px 8px;border-bottom:1px solid #e2e8f0;
                 text-transform:uppercase;letter-spacing:0.3px;}
  .stats-tbl td {padding:8px 8px;border-bottom:1px solid #f1f5f9;color:#1E293B;}
  .stats-tbl tr:last-child td {border-bottom:none;}
  .stats-tbl td b {font-weight:700;}
  .stats-tbl td.note {color:#64748B;font-size:12px;}

  .cycle-stats {display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-top:12px;}
  .cycle-stat {padding:10px 12px;background:#f8fafc;border-radius:7px;border:1px solid #e2e8f0;
               text-align:center;}
  .cycle-stat .cs-lbl {font-size:11px;color:#64748B;text-transform:uppercase;letter-spacing:0.4px;
                       font-weight:500;}
  .cycle-stat .cs-val {font-size:17px;font-weight:700;margin-top:5px;}

  /* ---- Block selector tabs (View 2 mockup) ---- */
  .block-tabs {display:flex;gap:4px;margin-bottom:14px;background:#fff;
               border:1px solid #e2e8f0;border-radius:8px;padding:5px;
               overflow-x:auto;box-shadow:0 1px 3px rgba(15,23,42,0.04);}
  .block-tab {flex:0 0 auto;padding:8px 14px;font-size:12px;font-weight:500;
              color:#475569;text-decoration:none;border-radius:6px;
              white-space:nowrap;transition:background 0.12s, color 0.12s;}
  .block-tab:hover {background:#F0FDFA;color:#028090;}
  .block-tab.active {background:#1B3A6B;color:#fff;}

  /* ---- Similar regions, barriers, opportunities (View 3 mockup) ---- */
  .sim-list {display:flex;flex-direction:column;gap:8px;}
  .sim-item {display:flex;align-items:center;gap:10px;padding:9px 12px;background:#f8fafc;
             border:1px solid #e2e8f0;border-radius:7px;text-decoration:none;color:inherit;
             transition:border-color 0.12s, transform 0.12s;}
  .sim-item:hover {border-color:#1B3A6B;transform:translateX(2px);}
  .sim-item .rk {flex:0 0 26px;height:26px;border-radius:50%;color:#fff;
                 display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;}
  .sim-item .nm {flex:1;font-size:13px;font-weight:600;color:#1E293B;}
  .sim-item .sc {flex:0 0 36px;text-align:right;font-size:14px;font-weight:700;color:#1E293B;}
  .sim-item .gp {flex:0 0 50px;text-align:right;font-size:12px;font-weight:600;}
  .sim-note {font-size:11px;color:#64748B;margin-top:8px;line-height:1.4;}

  .bo-list {display:flex;flex-direction:column;gap:8px;}
  .bo-item {display:flex;gap:10px;padding:10px 12px;background:#f8fafc;border-radius:7px;
            border-left:4px solid #94A3B8;}
  .bo-item.barrier {border-left-color:#DC2626;}
  .bo-item.opp {border-left-color:#16A34A;}
  .bo-item .ic {flex:0 0 22px;height:22px;border-radius:50%;display:flex;align-items:center;
                justify-content:center;font-size:12px;font-weight:700;}
  .bo-item.barrier .ic {background:#FCEBEB;color:#DC2626;}
  .bo-item.opp .ic {background:#DCFCE7;color:#16A34A;}
  .bo-item .tx {flex:1;}
  .bo-item .tx .t {font-size:13px;font-weight:600;color:#1E293B;line-height:1.3;}
  .bo-item .tx .d {font-size:11px;color:#64748B;margin-top:2px;line-height:1.4;}

  /* ---- Theme toggle chip ---- */
  .misp-hdr a.chip {text-decoration:none;cursor:pointer;}
  .misp-hdr a.chip:hover {background:rgba(255,255,255,0.20);}


  /* ---- Anomaly callout under region trend chart ---- */
  .anom-list {display:flex;flex-direction:column;gap:5px;margin-top:8px;}
  .anom-item {display:flex;gap:8px;font-size:12px;padding:6px 10px;background:#FFF5F5;
              border-left:3px solid #DC2626;border-radius:5px;}
  .anom-item .dt {flex:0 0 90px;color:#791F1F;font-weight:600;}
  .anom-item .vl {color:#1E293B;}
  .anom-item .vl b {color:#DC2626;}
</style>
"""


DARK_CSS = """
<style>
  /* Page + main background */
  [data-testid="stApp"], [data-testid="stMain"], .main .block-container {
    background:#0F172A !important; color:#E2E8F0;
  }
  /* Card frames */
  div[data-testid="stVerticalBlockBorderWrapper"] {
    background:#1E293B !important; border-color:#334155 !important;
    box-shadow:0 1px 3px rgba(0,0,0,0.35) !important;
  }
  /* KPI cards */
  .kpi {background:#1E293B;border-color:#334155;}
  .kpi .val {color:#F1F5F9;}
  .kpi .lbl {color:#94A3B8;}
  .kpi .chg {color:#94A3B8;}
  /* Card titles + captions */
  .card-title {color:#F1F5F9;}
  .card-caption {color:#94A3B8;}
  /* Ranked table */
  table.tbl th {color:#94A3B8;border-bottom-color:#334155;}
  table.tbl td {color:#E2E8F0;border-bottom-color:#1E293B;}
  table.tbl tr.crisis {background:rgba(220,38,38,0.18);}
  table.tbl tr.crisis td {color:#FCA5A5;}
  table.tbl th.active-block, table.tbl td.active-block {
    background:rgba(2,128,144,0.18) !important;color:#67E8F9 !important;
  }
  /* Alerts */
  .alert {background:#0F172A;}
  .alert .top {color:#F1F5F9;}
  .alert .bot {color:#94A3B8;}
  /* Districts / mahallas */
  .dist {border-color:rgba(255,255,255,0.04);}
  .dist-note {color:#94A3B8;}
  /* Comparison panel */
  .cmp-side {background:#0F172A;border-color:#334155;}
  .cmp-name {color:#F1F5F9;}
  .cmp-row {border-bottom-color:#334155;}
  .cmp-row .cmp-label {color:#94A3B8;}
  .cmp-row .cmp-bar {background:#334155;}
  .cmp-row .cmp-val {color:#F1F5F9;}
  .cmp-vs {color:#475569;}
  .cmp-summary {background:#1E293B;color:#94A3B8;border-left-color:#67E8F9;}
  .cmp-summary b {color:#F1F5F9;}
  /* Recommendations */
  .rec {background:#0F172A;}
  .rec .title {color:#F1F5F9;}
  .rec .desc {color:#94A3B8;}
  .rec .meta {color:#94A3B8;border-top-color:#334155;}
  .rec .meta b {color:#E2E8F0;}
  /* Anomaly list */
  .anom-item {background:rgba(220,38,38,0.10);}
  .anom-item .vl {color:#FCA5A5;}
  .anom-item .vl b {color:#FCA5A5;}
  /* Footer */
  .footer {color:#94A3B8;border-top-color:#334155;}
  /* Block tabs */
  .block-tabs {background:#1E293B;border-color:#334155;box-shadow:0 1px 3px rgba(0,0,0,0.3);}
  .block-tab {color:#94A3B8;}
  .block-tab:hover {background:#334155;color:#67E8F9;}
  .block-tab.active {background:#028090;color:#fff;}
  /* Similar regions / barriers / opportunities */
  .sim-item {background:#0F172A;border-color:#334155;}
  .sim-item:hover {border-color:#67E8F9;}
  .sim-item .nm {color:#F1F5F9;}
  .sim-item .sc {color:#F1F5F9;}
  .sim-note {color:#94A3B8;}
  .bo-item {background:#0F172A;}
  .bo-item .tx .t {color:#F1F5F9;}
  .bo-item .tx .d {color:#94A3B8;}
  /* View 4 — Historical analysis */
  .ind-card {background:#1E293B;border-color:#334155;color:#F1F5F9;}
  .ind-card:hover {background:#0F2421;border-color:#67E8F9;}
  .ind-card.active {background:#028090;border-color:#028090;color:#fff;}
  .ind-card .ind-unit {color:#94A3B8;}
  .scen-row {background:#0F172A;}
  .scen-row .scen-name {color:#F1F5F9;}
  .scen-row .scen-desc {color:#94A3B8;}
  .scen-row .scen-prob {background:#1E293B;border-color:#334155;color:#94A3B8;}
  .stats-tbl th {color:#94A3B8;border-bottom-color:#334155;}
  .stats-tbl td {color:#E2E8F0;border-bottom-color:#1E293B;}
  .stats-tbl td.note {color:#94A3B8;}
  .cycle-stat {background:#0F172A;border-color:#334155;}
  .cycle-stat .cs-lbl {color:#94A3B8;}
  /* Dropdown menus inside navy header */
  .misp-hdr .dropdown ul.menu {
    background:#1E293B !important;color:#F1F5F9 !important;border-color:#334155 !important;
    box-shadow:0 6px 18px rgba(0,0,0,0.45) !important;
  }
  .misp-hdr .dropdown ul.menu li a {color:#F1F5F9 !important;}
  .misp-hdr .dropdown ul.menu li a:hover {background:#334155 !important;color:#67E8F9 !important;}
  /* Streamlit native widgets (selectbox, multiselect dropdowns) */
  [data-baseweb="select"] > div {background:#1E293B !important;border-color:#334155 !important;}
  [data-baseweb="select"] [class*="ValueContainer"] {color:#F1F5F9 !important;}
  [data-baseweb="popover"] {background:#1E293B !important;}
  [data-baseweb="popover"] li {color:#F1F5F9 !important;}
  [data-baseweb="tag"] {background:#334155 !important;color:#F1F5F9 !important;}
</style>
"""


def is_dark() -> bool:
    """Whether the dashboard is currently in dark-mode (URL-driven)."""
    return st.query_params.get("theme") == "dark"


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    if is_dark():
        st.markdown(DARK_CSS, unsafe_allow_html=True)


def _theme_q() -> str:
    """`&theme=dark` if dark mode is active, else empty — append to any href."""
    return "&theme=dark" if is_dark() else ""


def _theme_q_first() -> str:
    """`?theme=dark` (or `?`) — use when href has no other params."""
    return "?theme=dark" if is_dark() else "?"


def _preserve_q(*, drop: list[str] | None = None, **overrides) -> str:
    """Build an href that preserves current `st.query_params` with selective changes.

    `overrides` set or replace params (value=None removes the param).
    `drop` removes named params before applying overrides.

    This is the canonical way to build internal navigation links so that the
    user's full URL state — period filter (year/quarter), dark theme, current
    block — survives drill-down clicks. Without it, every cell click would
    silently reset year/quarter back to defaults.
    """
    params = dict(st.query_params.to_dict())
    if drop:
        for k in drop:
            params.pop(k, None)
    for k, v in overrides.items():
        if v is None:
            params.pop(k, None)
        else:
            params[k] = str(v)
    params = {k: v for k, v in params.items() if v not in (None, "")}
    return "?" + urllib.parse.urlencode(params) if params else "?"


def render_header(
    *,
    year_options: list[int],
    quarter_options: list[str],
    current_year: int,
    current_quarter: str,
    current_region: str | None,
    subtitle: str | None = None,
    historical_chips: list[dict] | None = None,
) -> None:
    """Navy banner with title + 4 inline native HTML <select> chips.

    Year, quarter, region, and block selectors are native `<select>` elements
    styled as navy chips. `onchange` updates URL params and Streamlit picks
    them up on the next rerun. Picking a region clears any active district;
    picking "Барча блоклар" (block default) clears `?block=`.
    """
    sub_line = subtitle or f"Ижроия хулоса · охирги янгиланиш {NATIONAL_LAST_UPDATE}"

    year_html = "".join(
        f'<option value="{y}"{" selected" if y == current_year else ""}>{y} йил</option>'
        for y in year_options
    )
    qtr_html = "".join(
        f'<option value="{q}"{" selected" if q == current_quarter else ""}>{q} чорак</option>'
        for q in quarter_options
    )
    # Region dropdown: pick "Миллий · 14 вилоят" or any of the 14 regions.
    # Picking a region navigates straight to that region's profile (same as
    # clicking a scorecard cell). Block tabs are rendered separately by
    # `render_block_tabs` above the national-view scorecard.
    if current_region is None:
        region_chip = "Миллий · 14 вилоят"
    else:
        region_chip = next(r["name"] for r in REGIONS if r["code"] == current_region)

    region_items = (
        '<li><a target="_self" href="'
        f'{_preserve_q(drop=["region", "district", "mahalla", "block"])}'
        '">Миллий · 14 вилоят</a></li>'
    )
    for r in REGIONS:
        href = _preserve_q(drop=["district", "mahalla", "block"], region=r["code"])
        region_items += f'<li><a target="_self" href="{href}">{r["name"]}</a></li>'

    current_block = st.query_params.get("block")

    year_items = "".join(
        f'<li><a target="_self" href="{_preserve_q(year=y)}">{y} йил</a></li>'
        for y in year_options
    )
    qtr_items = "".join(
        f'<li><a target="_self" href="{_preserve_q(quarter=q)}">{q} чорак</a></li>'
        for q in quarter_options
    )

    # If we're in historical view, the period filter (year/quarter) is bypassed
    # — instead surface the View-4-specific chips: range / granularity / display.
    is_historical_view = historical_chips is not None
    historical_chips_html = ""
    if is_historical_view:
        for chip in historical_chips:
            param_name = chip["param"]
            current_value = chip["current"]
            label = chip["label"]
            options = chip["options"]  # dict[value, display_label]
            items = "".join(
                f'<li><a target="_self" href="{_preserve_q(**{param_name: v})}"'
                f'{" class=\"active\"" if v == current_value else ""}>{lbl}</a></li>'
                for v, lbl in options.items()
            )
            current_label = options.get(current_value, current_value)
            historical_chips_html += (
                '<details class="dropdown">'
                f'<summary class="chip">{label}: {current_label} ▾</summary>'
                f'<ul class="menu">{items}</ul>'
                "</details>"
            )

    # Theme toggle: link to opposite mode, preserving everything else.
    if is_dark():
        toggle_href = _preserve_q(theme=None)
        toggle_label = "☀️ Ёруғ"
    else:
        toggle_href = _preserve_q(theme="dark")
        toggle_label = "🌙 Қоронғу"

    # View dropdown: single chip with the current view name; clicking opens
    # a 2-item menu (Executive Summary + Historical Analysis) with the active
    # option highlighted.
    current_view_qp = st.query_params.get("view")
    is_historical = current_view_qp == "historical"

    exec_href = _preserve_q(drop=["view", "indicator"])
    # Going to historical clears the spatial drill-down (no district level there).
    hist_href = _preserve_q(drop=["district", "mahalla", "block"], view="historical")

    # Period chips: in executive views show year + quarter dropdowns; in
    # historical view show range / granularity / display chips instead.
    if is_historical_view:
        period_chips_html = historical_chips_html
    else:
        period_chips_html = (
            '<details class="dropdown">'
            f'<summary class="chip">{current_year} йил ▾</summary>'
            f'<ul class="menu">{year_items}</ul>'
            '</details>'
            '<details class="dropdown">'
            f'<summary class="chip">{current_quarter} чорак ▾</summary>'
            f'<ul class="menu">{qtr_items}</ul>'
            '</details>'
        )

    view_chip_label = "📊 Тарихий таҳлил" if is_historical else "🏠 Ижроия хулоса"
    exec_active_cls = ' class="active"' if not is_historical else ""
    hist_active_cls = ' class="active"' if is_historical else ""
    view_items = (
        f'<li><a target="_self" href="{exec_href}"{exec_active_cls}>🏠 Ижроия хулоса</a></li>'
        f'<li><a target="_self" href="{hist_href}"{hist_active_cls}>📊 Тарихий таҳлил</a></li>'
    )

    st.markdown(
        f"""
        <div class="misp-hdr">
          <div class="title">
            <h1>МИСП — минтақавий иқтисодий соғлиқ панели</h1>
            <div class="sub">{sub_line}</div>
          </div>
          <div class="filters">
            {period_chips_html}
            <details class="dropdown">
              <summary class="chip">{region_chip} ▾</summary>
              <ul class="menu region-menu">{region_items}</ul>
            </details>
            <details class="dropdown">
              <summary class="chip">{view_chip_label} ▾</summary>
              <ul class="menu">{view_items}</ul>
            </details>
            <a class="chip" target="_self" href="{toggle_href}" title="Тема ўзгартириш">{toggle_label}</a>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_block_tabs(current_block: str | None) -> None:
    """Horizontal block-selector tabs above the scorecard (View 2 mockup pattern).

    The default tab "Ялпи МИСП" clears `?block=` and shows composite scores;
    each of the 7 block tabs sets `?block=<id>` so the scorecard heatmap and the
    ranked-table active column re-scope to that block. Year, quarter, theme,
    region — every other URL param — survives the tab click via `_preserve_q`.
    """
    tabs = []
    cls = "block-tab active" if current_block is None else "block-tab"
    tabs.append(
        f'<a class="{cls}" target="_self" href="{_preserve_q(block=None)}">Ялпи МИСП</a>'
    )
    for b in BLOCKS:
        cls = "block-tab active" if b["id"] == current_block else "block-tab"
        tabs.append(
            f'<a class="{cls}" target="_self" href="{_preserve_q(block=b["id"])}">'
            f'{b["id"]}. {b["short"]}</a>'
        )
    st.markdown(f'<div class="block-tabs">{"".join(tabs)}</div>', unsafe_allow_html=True)


def card_head(title: str, badge: str = "", badge_style: str = "", caption: str = "") -> str:
    """One-line helper for a card-title + optional badge + optional caption (used by app.py)."""
    badge_html = f'<span class="badge" style="{badge_style}">{badge}</span>' if badge else ""
    caption_html = f'<div class="card-caption">{caption}</div>' if caption else ""
    return f'<div class="card-title">{title}{badge_html}</div>{caption_html}'


def render_kpi_strip(scorecard: pd.DataFrame, comp_hist: pd.DataFrame, alerts: pd.DataFrame) -> None:
    months = sorted(comp_hist["month"].unique())
    cur_national = float(scorecard["composite"].mean())
    prev_q = comp_hist[comp_hist["month"] == months[-4]]["composite"].mean()
    delta = cur_national - float(prev_q)

    crisis = scorecard[scorecard["composite"] < 30].sort_values("composite")
    crisis_names = " · ".join(f"{r.region_short} ({r.composite:.1f})" for r in crisis.itertuples())

    cur = comp_hist[comp_hist["month"] == months[-1]].set_index("region_code")["composite"]
    prev6 = comp_hist[comp_hist["month"] == months[-7]].set_index("region_code")["composite"]
    deltas = (cur - prev6).sort_values(ascending=False)
    best_code = deltas.index[0]
    best_short = next(r["short"] for r in REGIONS if r["code"] == best_code)
    best_delta = float(deltas.iloc[0])
    best_color = "#16A34A" if best_delta >= 0 else "#DC2626"
    best_label = "Энг яхши тренд" if best_delta < 0 else "Энг яхши ўсиш"

    n_alerts = len(alerts)
    by_sev = alerts.groupby("severity").size().to_dict() if not alerts.empty else {}
    sev_breakdown = " · ".join(f"{n} та {sev}-даража" for sev, n in sorted(by_sev.items(), reverse=True)) or "—"

    delta_color = "#16A34A" if delta >= 0 else "#DC2626"

    cards = [
        {"accent": "#1B3A6B", "lbl": "Миллий МИСП индекси", "val": f"{cur_national:.1f}",
         "val_color": "#1E293B", "chg": f"{delta:+.1f} олдинги чоракдан", "chg_color": delta_color},
        {"accent": "#DC2626", "lbl": "Тангли вилоятлар", "val": f"{len(crisis)}",
         "val_color": "#DC2626", "chg": crisis_names or "—", "chg_color": "#64748B"},
        {"accent": best_color, "lbl": best_label, "val": best_short,
         "val_color": best_color,
         "chg": f"{best_delta:+.1f} пункт ({float(prev6[best_code]):.0f}→{float(cur[best_code]):.0f})",
         "chg_color": best_color},
        {"accent": "#EA580C", "lbl": "Фаол огоҳлантиришлар", "val": str(n_alerts),
         "val_color": "#EA580C", "chg": sev_breakdown, "chg_color": "#64748B"},
    ]
    cols = st.columns(4)
    for col, c in zip(cols, cards):
        col.markdown(_kpi_html(c), unsafe_allow_html=True)


def render_region_kpi_strip(
    region_code: str,
    scorecard: pd.DataFrame,
    comp_hist: pd.DataFrame,
    alerts: pd.DataFrame,
    nat_avg: pd.DataFrame,
) -> None:
    region_row = scorecard[scorecard["region_code"] == region_code].iloc[0]
    composite = float(region_row["composite"])
    t = tier_of(composite)

    months = sorted(comp_hist["month"].unique())
    region_hist = comp_hist[comp_hist["region_code"] == region_code].set_index("month")["composite"]
    prev_q = float(region_hist.loc[months[-4]])
    delta = composite - prev_q

    nat_lookup = nat_avg.set_index("block_id")["national_score"]
    block_scores = {bid: float(region_row[bid]) for bid in BLOCK_IDS}
    nat_block_scores = {bid: float(nat_lookup[bid]) for bid in BLOCK_IDS}
    gaps = {bid: block_scores[bid] - nat_block_scores[bid] for bid in BLOCK_IDS}
    weakest_bid = min(gaps, key=gaps.get)
    strongest_bid = max(gaps, key=gaps.get)
    weakest_block = next(b for b in BLOCKS if b["id"] == weakest_bid)
    strongest_block = next(b for b in BLOCKS if b["id"] == strongest_bid)

    region_alerts = alerts[alerts["region"] == region_row["region_short"]] if not alerts.empty else alerts
    n_region_alerts = len(region_alerts)

    delta_color = "#16A34A" if delta >= 0 else "#DC2626"
    delta_sign = "+" if delta >= 0 else ""
    accent = "#DC2626" if t["level"] == 4 else ("#EA580C" if t["level"] == 3 else "#1B3A6B")

    cards = [
        {"accent": accent, "lbl": "МИСП балл (вилоят)", "val": f"{composite:.1f}",
         "val_color": t["fg"],
         "chg": f"{delta_sign}{delta:.1f} олдинги чоракдан · {t['label']}", "chg_color": delta_color},
        {"accent": "#16A34A", "lbl": "Энг кучли блок", "val": f"{strongest_block['id']}. {strongest_block['short']}",
         "val_color": "#16A34A",
         "chg": f"{block_scores[strongest_bid]:.0f} ({gaps[strongest_bid]:+.1f} миллий ўртамага)", "chg_color": "#16A34A"},
        {"accent": "#DC2626", "lbl": "Энг заиф блок", "val": f"{weakest_block['id']}. {weakest_block['short']}",
         "val_color": "#DC2626",
         "chg": f"{block_scores[weakest_bid]:.0f} ({gaps[weakest_bid]:+.1f} миллий ўртамага)", "chg_color": "#DC2626"},
        {"accent": "#EA580C", "lbl": "Огоҳлантиришлар (вилоят)", "val": str(n_region_alerts),
         "val_color": "#EA580C",
         "chg": " · ".join(f"{a.indicator}" for a in region_alerts.itertuples()) or "—",
         "chg_color": "#64748B"},
    ]
    cols = st.columns(4)
    for col, c in zip(cols, cards):
        col.markdown(_kpi_html(c), unsafe_allow_html=True)


def _kpi_html(c: dict) -> str:
    return (
        f'<div class="kpi"><div class="accent" style="background:{c["accent"]}"></div>'
        f'<div class="lbl">{c["lbl"]}</div>'
        f'<div class="val" style="color:{c["val_color"]}">{c["val"]}</div>'
        f'<div class="chg" style="color:{c["chg_color"]}">{c["chg"]}</div></div>'
    )


_LEGEND_RANGES = ["≥70", "50–69", "30–49", "<30"]


def render_scorecard_map(
    scorecard: pd.DataFrame,
    selected_block: str | None = None,
    alerts: pd.DataFrame | None = None,
) -> None:
    """Click-to-drill scorecard. Each cell is an `<a>` that sets `?region=XX`.

    If `selected_block` is one of I..VII, cells colour by that block's score
    instead of the composite, and the title/caption reflect the active block.

    If `alerts` is provided, each cell with one or more active alerts gets a
    coloured badge in its top-right corner showing the alert count; the badge
    colour reflects the highest-severity alert active in that region.
    """
    if selected_block in [b["id"] for b in BLOCKS]:
        block = next(b for b in BLOCKS if b["id"] == selected_block)
        score_col = selected_block
        title = f"Минтақавий скоркард — {block['id']}. {block['short']}"
        badge = f"{len(REGIONS)} вилоят · {block['id']} блок"
        caption = (f"Ҳар бир вилоятнинг <b>{block['id']}. {block['name']}</b> "
                   "блоки бўйича 0–100 балли. Композит балл ўрнига ушбу блок акс эттирилган.")
    else:
        score_col = "composite"
        title = "Минтақавий скоркард харитаси"
        badge = f"{len(REGIONS)} вилоят · босинг"
        caption = ("14 вилоят композит МИСП баллига кўра рангланган. Чуқурроқ таҳлил учун "
                   "ҳужайрани босинг. Қизил/жигарранг/сариқ нишон — фаол огоҳлантиришлар сони.")

    # Per-region alert counts and worst severity (for badge color)
    alert_counts: dict[str, int] = {}
    alert_max_sev: dict[str, int] = {}
    if alerts is not None and not alerts.empty:
        grp = alerts.groupby("region")
        alert_counts = grp.size().to_dict()
        alert_max_sev = grp["severity"].max().to_dict()
    sev_color = {4: "#DC2626", 3: "#EA580C", 2: "#C8922A"}

    cells = []
    for region in REGIONS:
        row = scorecard[scorecard["region_code"] == region["code"]].iloc[0]
        score = float(row[score_col])
        t = tier_of(score)
        c1, c2, r1, r2 = region["grid"]
        href = _preserve_q(
            drop=["block", "view", "indicator", "district", "mahalla"],
            region=region["code"],
        )
        n_alerts = int(alert_counts.get(region["short"], 0))
        max_sev = int(alert_max_sev.get(region["short"], 0))
        badge_html = ""
        title_alerts = ""
        if n_alerts:
            color = sev_color.get(max_sev, "#94A3B8")
            badge_html = (
                f'<span class="alert-badge" style="background:{color}" '
                f'title="{n_alerts} та фаол огоҳлантириш">{n_alerts}</span>'
            )
            title_alerts = f" · {n_alerts} огоҳлантириш"
        cells.append(
            f'<a class="rg" target="_self" href="{href}" '
            f'style="background:{t["bg"]};color:{t["fg"]};'
            f'grid-column:{c1}/{c2};grid-row:{r1}/{r2};" '
            f'title="{region["name"]} · {score:.0f} балл{title_alerts}">'
            f'{badge_html}'
            f'<span class="sc">{score:.0f}</span><span class="nm">{region["short"]}</span></a>'
        )
    legend = "".join(
        f'<span><span class="sq" style="background:{t["bg"]}"></span>{t["label"]} {_LEGEND_RANGES[i]}</span>'
        for i, t in enumerate(TIERS)
    )
    st.markdown(
        card_head(title, badge=badge, caption=caption)
        + f'<div class="scorecard">{"".join(cells)}</div>'
        + f'<div class="legend">{legend}</div>',
        unsafe_allow_html=True,
    )


_TIER_DOT = {1: "#16A34A", 2: "#16A34A", 3: "#C8922A", 4: "#DC2626"}


def render_ranked_table(
    scorecard: pd.DataFrame,
    comp_hist: pd.DataFrame,
    selected_block: str | None = None,
) -> None:
    months = sorted(comp_hist["month"].unique())
    last6 = months[-6:]
    spark = (
        comp_hist[comp_hist["month"].isin(last6)]
        .pivot(index="region_code", columns="month", values="composite")
    )

    block_active = selected_block if selected_block in [b["id"] for b in BLOCKS] else None

    rows_html = []
    for i, r in enumerate(scorecard.itertuples(), start=1):
        t = tier_of(float(r.composite))
        vals = spark.loc[r.region_code].tolist()
        v_min, v_max = min(vals), max(vals)
        if v_max == v_min:
            heights = [50.0] * len(vals)
        else:
            heights = [25 + 75 * (v - v_min) / (v_max - v_min) for v in vals]
        bar_color = "#DC2626" if t["level"] == 4 else t["fg"]
        bars = "".join(f'<div class="bar" style="height:{h:.0f}%;background:{bar_color}"></div>' for h in heights)
        block_cells = "".join(
            f'<td class="{"active-block" if bid == block_active else ""}">{getattr(r, bid):.0f}</td>'
            for bid in BLOCK_IDS
        )
        row_class = "crisis" if t["level"] == 4 else ""
        rows_html.append(
            f'<tr class="{row_class}">'
            f"<td>{i}</td>"
            f'<td style="font-weight:500"><a target="_self" href="{_preserve_q(drop=["block","view","indicator","district","mahalla"], region=r.region_code)}" '
            f'style="color:inherit;text-decoration:none">{r.region_short}</a></td>'
            f'<td><span class="pill" style="background:{t["bg"]};color:{t["fg"]}">{r.composite:.0f}</span></td>'
            f'<td><div class="spark">{bars}</div></td>'
            f"{block_cells}"
            f'<td><span class="dot" style="background:{_TIER_DOT[t["level"]]}"></span></td>'
            f"</tr>"
        )
    block_headers = "".join(
        f'<th class="{"active-block" if b["id"] == block_active else ""}">{b["id"]}</th>'
        for b in BLOCKS
    )
    if block_active:
        block_obj = next(b for b in BLOCKS if b["id"] == block_active)
        caption = f"Жорий блок: <b>{block_obj['id']}. {block_obj['name']}</b> устуни ажратилган."
    else:
        caption = "14 вилоят композит баллга кўра тартибда. Спарклайн — охирги 6 ой; қизил қатор — танглик зонаси."
    st.markdown(
        card_head("Вилоятлар рейтинги ва тренд", badge="охирги ой", caption=caption)
        + '<table class="tbl">'
        '<thead><tr><th>#</th><th>Вилоят</th><th>МИСП</th><th>Тренд (6 ой)</th>'
        f"{block_headers}<th>Сигнал</th></tr></thead>"
        f'<tbody>{"".join(rows_html)}</tbody></table>',
        unsafe_allow_html=True,
    )


def render_alerts_panel(alerts: pd.DataFrame, region_short: str | None = None) -> None:
    if region_short is not None and not alerts.empty:
        alerts = alerts[alerts["region"] == region_short]
    title_label = f"Фаол огоҳлантиришлар · {region_short}" if region_short else "Фаол огоҳлантиришлар"
    title = card_head(
        title_label,
        badge=f"{len(alerts)} та",
        badge_style="background:#FCEBEB;color:#791F1F",
        caption="Огоҳлантириш даражаси: қизил — кризис (4), жигарранг — огоҳ (3), сариқ — диққат (2).",
    )
    if alerts.empty:
        st.markdown(title + '<div style="font-size:13px;color:#64748B">Огоҳлантиришлар йўқ.</div>',
                    unsafe_allow_html=True)
        return
    items = "".join(
        f'<div class="alert" style="border-left-color:{a.color}">'
        f'<div class="top">{a.region} · {a.indicator}</div>'
        f'<div class="bot">{a.detail}</div></div>'
        for a in alerts.itertuples()
    )
    st.markdown(title + f'<div class="alerts">{items}</div>', unsafe_allow_html=True)


def render_region_hero(region_code: str, scorecard: pd.DataFrame, n_districts: int) -> None:
    region = next(r for r in REGIONS if r["code"] == region_code)
    row = scorecard[scorecard["region_code"] == region_code].iloc[0]
    composite = float(row["composite"])
    rank = int((scorecard["composite"] > composite).sum()) + 1
    t = tier_of(composite)
    st.markdown(
        f"""
        <div class="hero">
          <div>
            <a class="back" href="{_preserve_q(drop=["region", "district", "mahalla", "view", "indicator", "block"])}" target="_self">← Миллий кўриниш</a>
            <div class="id">ВИЛОЯТ КОДИ · UZ-{region["code"]}</div>
            <div class="nm">{region["name"]}</div>
            <div class="sub">Аҳоли: {region["pop_mln"]} млн · {n_districts} туман</div>
          </div>
          <div class="scbox">
            <div class="sc">{composite:.0f}</div>
            <div class="sc-lbl">МИСП балл · {t["label"]}</div>
            <div class="rk">{rank}-ўрин · {len(REGIONS)} дан</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_district_grid(region_code: str, district_data: pd.DataFrame) -> None:
    """Districts as clickable cells. Click → drill into mahalla view for that district."""
    sub = district_data[district_data["region_code"] == region_code].sort_values("district_idx")
    cells = []
    for d in sub.itertuples():
        t = tier_of(float(d.composite))
        href = _preserve_q(drop=["block", "view", "indicator", "mahalla"],
                           region=region_code, district=d.district_idx)
        cells.append(
            f'<a class="dist-link" target="_self" href="{href}" '
            f'title="{d.district_name} · {d.composite:.0f} балл — маҳалла даражасига ўтиш">'
            f'<div class="dist" style="background:{t["bg"]};color:{t["fg"]}">'
            f'<div class="dn">{d.district_name}</div>'
            f'<div class="dv">{d.composite:.0f}</div></div></a>'
        )
    st.markdown(
        card_head(
            "Туман даражасига zoom",
            badge=f"{len(cells)} туман · босинг",
            badge_style="background:#FAEEDA;color:#633806",
            caption="Туман баллари вилоят балли атрофида тарқалади. Маҳалла даражасига чуқурлашиш учун туманни босинг.",
        )
        + f'<div class="dist-grid">{"".join(cells)}</div>'
        + '<div class="dist-note">Прокси усул: электр энергия + логистика + солиқ базаси (АТБ РЭМС методологияси).</div>',
        unsafe_allow_html=True,
    )


def render_district_hero(
    region_code: str,
    district_idx: int,
    district_data: pd.DataFrame,
    n_mahallas: int,
) -> None:
    """Hero header for the district (level 2 → level 3) view."""
    region = next(r for r in REGIONS if r["code"] == region_code)
    row = district_data[
        (district_data["region_code"] == region_code)
        & (district_data["district_idx"] == district_idx)
    ].iloc[0]
    composite = float(row["composite"])
    t = tier_of(composite)
    st.markdown(
        f"""
        <div class="hero">
          <div>
            <a class="back" href="{_preserve_q(drop=["district", "mahalla", "view", "indicator", "block"], region=region_code)}" target="_self">← {region["short"]} вилоятига</a>
            <div class="id">ТУМАН · {region["short"]} / {row["district_name"]}</div>
            <div class="nm">{row["district_name"]} тумани</div>
            <div class="sub">{region["name"]} · {n_mahallas} маҳалла</div>
          </div>
          <div class="scbox">
            <div class="sc">{composite:.0f}</div>
            <div class="sc-lbl">МИСП балл · {t["label"]}</div>
            <div class="rk">прокси баҳо</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_district_kpi_strip(
    region_code: str,
    district_idx: int,
    district_data: pd.DataFrame,
    mahalla_data: pd.DataFrame,
    scorecard: pd.DataFrame,
) -> None:
    """Four KPI cards for the district view."""
    district_row = district_data[
        (district_data["region_code"] == region_code)
        & (district_data["district_idx"] == district_idx)
    ].iloc[0]
    district_score = float(district_row["composite"])
    region_score = float(scorecard.loc[scorecard["region_code"] == region_code, "composite"].iloc[0])
    delta_vs_region = district_score - region_score

    sub_mah = mahalla_data[
        (mahalla_data["region_code"] == region_code)
        & (mahalla_data["district_idx"] == district_idx)
    ]
    top = sub_mah.nlargest(1, "composite").iloc[0]
    bot = sub_mah.nsmallest(1, "composite").iloc[0]

    t = tier_of(district_score)
    delta_color = "#16A34A" if delta_vs_region >= 0 else "#DC2626"
    accent = "#DC2626" if t["level"] == 4 else ("#EA580C" if t["level"] == 3 else "#1B3A6B")

    cards = [
        {"accent": accent, "lbl": "Туман МИСП", "val": f"{district_score:.0f}",
         "val_color": t["fg"],
         "chg": f"{t['label']} · {region_score:.0f} миллий", "chg_color": "#64748B"},
        {"accent": delta_color, "lbl": "Вилоят ўртамасига", "val": f"{delta_vs_region:+.1f}",
         "val_color": delta_color,
         "chg": f"вилоят {region_score:.0f} → туман {district_score:.0f}", "chg_color": "#64748B"},
        {"accent": "#16A34A", "lbl": "Энг кучли маҳалла", "val": top["mahalla_name"],
         "val_color": "#16A34A",
         "chg": f"{float(top['composite']):.0f} балл", "chg_color": "#16A34A"},
        {"accent": "#DC2626", "lbl": "Энг паст маҳалла", "val": bot["mahalla_name"],
         "val_color": "#DC2626",
         "chg": f"{float(bot['composite']):.0f} балл", "chg_color": "#DC2626"},
    ]
    cols = st.columns(4)
    for col, c in zip(cols, cards):
        col.markdown(_kpi_html(c), unsafe_allow_html=True)


def render_mahalla_grid(
    region_code: str,
    district_idx: int,
    mahalla_data: pd.DataFrame,
    *,
    exclude_idx: int | None = None,
) -> None:
    """Mahalla (level-3) grid for the selected district. Cells link to mahalla detail.

    `exclude_idx` skips one mahalla from the grid — used by the mahalla
    detail view when rendering the "neighbours" panel so the active mahalla
    isn't shown as a link to itself.
    """
    sub = mahalla_data[
        (mahalla_data["region_code"] == region_code)
        & (mahalla_data["district_idx"] == district_idx)
    ].sort_values("mahalla_idx")
    if exclude_idx is not None:
        sub = sub[sub["mahalla_idx"] != exclude_idx]
    cells = []
    for m in sub.itertuples():
        t = tier_of(float(m.composite))
        href = _preserve_q(drop=["block", "view", "indicator"],
                           region=region_code, district=district_idx, mahalla=m.mahalla_idx)
        cells.append(
            f'<a class="dist-link" target="_self" href="{href}" '
            f'title="{m.mahalla_name} · {m.composite:.0f} балл">'
            f'<div class="dist" style="background:{t["bg"]};color:{t["fg"]}">'
            f'<div class="dn">{m.mahalla_name}</div>'
            f'<div class="dv">{m.composite:.0f}</div></div></a>'
        )
    st.markdown(
        card_head(
            "Маҳалла даражаси",
            badge=f"{len(cells)} маҳалла · прокси",
            badge_style="background:#EEEDFE;color:#3C3489",
            caption="Энг кичик маъмурий бирлик. Маҳалла баллари туман балли атрофида тарқалади (±11 пункт). "
                    "Тўлиқ маълумот учун маҳаллани босинг.",
        )
        + f'<div class="dist-grid">{"".join(cells)}</div>'
        + '<div class="dist-note">Бу бирликлар синтетик. Реал маълумотлар йиғилгач, ҳар бир маҳалла '
        'учун ўзига хос балл ҳисоблаб чиқилади (мобил CDR + солиқ + ижтимоий нафақалар).</div>',
        unsafe_allow_html=True,
    )


def render_similar_regions(scorecard: pd.DataFrame, region_code: str, k: int = 5) -> None:
    """Top-k similar regions panel (k-NN by 7-block Euclidean distance)."""
    from .similarity import similar_regions

    items = similar_regions(scorecard, region_code, k=k)
    title = card_head(
        "Ўхшаш вилоятлар",
        badge=f"{k} та · k-NN",
        badge_style="background:#FAEEDA;color:#633806",
        caption="7 блок профилидаги Эвклид масофаси бўйича энг яқин вилоятлар. Босилса — ўша вилоят профилига ўтасиз.",
    )
    if not items:
        st.markdown(title + '<div style="font-size:13px;color:#64748B;">Маълумот етарли эмас.</div>',
                    unsafe_allow_html=True)
        return

    rank_palette = ["#16A34A", "#16A34A", "#94A3B8", "#EA580C", "#EA580C"]
    rows = []
    for i, item in enumerate(items, start=1):
        rank_color = rank_palette[i - 1] if i - 1 < len(rank_palette) else "#475569"
        gap = item["gap"]
        gap_color = "#16A34A" if gap > 0 else ("#DC2626" if gap < 0 else "#64748B")
        href = _preserve_q(drop=["block", "view", "indicator", "district", "mahalla"],
                           region=item["region_code"])
        rows.append(
            f'<a class="sim-item" target="_self" href="{href}">'
            f'<span class="rk" style="background:{rank_color}">{i}</span>'
            f'<span class="nm">{item["region_short"]}</span>'
            f'<span class="sc">{item["composite"]:.0f}</span>'
            f'<span class="gp" style="color:{gap_color}">{gap:+.1f}</span>'
            "</a>"
        )
    st.markdown(
        title + f'<div class="sim-list">{"".join(rows)}</div>'
        + '<div class="sim-note">Ўхшашлик: 7 блок (Иқтисод, Меҳнат, Тадбиркорлик, Инсоний, Инфра, Молия, Эколог.) Эвклид масофаси.</div>',
        unsafe_allow_html=True,
    )


def render_barriers(barriers: list[dict]) -> None:
    """Auto-derived barriers list for a region."""
    title = card_head(
        "Ўсиш тўсиқлари",
        badge=f"{len(barriers)} та" if barriers else "—",
        badge_style="background:#FCEBEB;color:#791F1F",
        caption="Миллий ўртамадан паст блоклар + фаол 3+ даражали огоҳлантиришлар.",
    )
    if not barriers:
        st.markdown(title + '<div style="font-size:13px;color:#64748B;">Сезиларли тўсиқ аниқланмади.</div>',
                    unsafe_allow_html=True)
        return
    items = "".join(
        f'<div class="bo-item barrier"><span class="ic">!</span>'
        f'<div class="tx"><div class="t">{b["title"]}</div>'
        f'<div class="d">{b["detail"]}</div></div></div>'
        for b in barriers
    )
    st.markdown(title + f'<div class="bo-list">{items}</div>', unsafe_allow_html=True)


def render_opportunities(opportunities: list[dict]) -> None:
    """Auto-derived opportunities list for a region."""
    title = card_head(
        "Имкониятлар",
        badge=f"{len(opportunities)} та" if opportunities else "—",
        badge_style="background:#DCFCE7;color:#085041",
        caption="Миллий ўртамадан баланд блоклар — устунлик нуқталари.",
    )
    if not opportunities:
        st.markdown(title + '<div style="font-size:13px;color:#64748B;">Сезиларли устунлик аниқланмади.</div>',
                    unsafe_allow_html=True)
        return
    items = "".join(
        f'<div class="bo-item opp"><span class="ic">↑</span>'
        f'<div class="tx"><div class="t">{o["title"]}</div>'
        f'<div class="d">{o["detail"]}</div></div></div>'
        for o in opportunities
    )
    st.markdown(title + f'<div class="bo-list">{items}</div>', unsafe_allow_html=True)


def render_mahalla_hero(
    region_code: str,
    district_idx: int,
    mahalla_idx: int,
    district_data: pd.DataFrame,
    mahalla_data: pd.DataFrame,
) -> None:
    """Hero header for the mahalla (level-4) detail view."""
    region = next(r for r in REGIONS if r["code"] == region_code)
    drow = district_data[
        (district_data["region_code"] == region_code)
        & (district_data["district_idx"] == district_idx)
    ].iloc[0]
    mrow = mahalla_data[
        (mahalla_data["region_code"] == region_code)
        & (mahalla_data["district_idx"] == district_idx)
        & (mahalla_data["mahalla_idx"] == mahalla_idx)
    ].iloc[0]
    composite = float(mrow["composite"])
    t = tier_of(composite)
    st.markdown(
        f"""
        <div class="hero">
          <div>
            <a class="back" href="{_preserve_q(drop=["mahalla", "view", "indicator", "block"], region=region_code, district=district_idx)}" target="_self">
              ← {drow["district_name"]} туманига
            </a>
            <div class="id">МАҲАЛЛА · {region["short"]} / {drow["district_name"]} / {mrow["mahalla_name"]}</div>
            <div class="nm">{mrow["mahalla_name"]}</div>
            <div class="sub">{region["name"]} · {drow["district_name"]} тумани</div>
          </div>
          <div class="scbox">
            <div class="sc">{composite:.0f}</div>
            <div class="sc-lbl">МИСП балл · {t["label"]}</div>
            <div class="rk">прокси баҳо</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_mahalla_kpi_strip(
    region_code: str,
    district_idx: int,
    mahalla_idx: int,
    mahalla_data: pd.DataFrame,
    district_data: pd.DataFrame,
    scorecard: pd.DataFrame,
) -> None:
    """Mahalla detail KPI strip — composite, vs district, vs region, vs national."""
    mrow = mahalla_data[
        (mahalla_data["region_code"] == region_code)
        & (mahalla_data["district_idx"] == district_idx)
        & (mahalla_data["mahalla_idx"] == mahalla_idx)
    ].iloc[0]
    drow = district_data[
        (district_data["region_code"] == region_code)
        & (district_data["district_idx"] == district_idx)
    ].iloc[0]
    mahalla_score = float(mrow["composite"])
    district_score = float(drow["composite"])
    region_score = float(scorecard.loc[scorecard["region_code"] == region_code, "composite"].iloc[0])
    national_score = float(scorecard["composite"].mean())

    sub = mahalla_data[
        (mahalla_data["region_code"] == region_code)
        & (mahalla_data["district_idx"] == district_idx)
    ]
    rank = int((sub["composite"] > mahalla_score).sum()) + 1
    n_total = len(sub)

    t = tier_of(mahalla_score)
    accent = "#DC2626" if t["level"] == 4 else ("#EA580C" if t["level"] == 3 else "#1B3A6B")

    def _delta_card(label: str, baseline: float, baseline_name: str) -> dict:
        delta = mahalla_score - baseline
        color = "#16A34A" if delta >= 0 else "#DC2626"
        return {
            "accent": color, "lbl": label, "val": f"{delta:+.1f}", "val_color": color,
            "chg": f"{baseline_name} {baseline:.1f} → маҳалла {mahalla_score:.1f}",
            "chg_color": "#64748B",
        }

    cards = [
        {"accent": accent, "lbl": "Маҳалла МИСП", "val": f"{mahalla_score:.0f}",
         "val_color": t["fg"],
         "chg": f"{t['label']} · {rank}/{n_total} рейтинг", "chg_color": "#64748B"},
        _delta_card("Туман ўртамасига", district_score, "туман"),
        _delta_card("Вилоят ўртамасига", region_score, "вилоят"),
        _delta_card("Миллий ўртамасига", national_score, "миллий"),
    ]
    cols = st.columns(4)
    for col, c in zip(cols, cards):
        col.markdown(_kpi_html(c), unsafe_allow_html=True)


def render_recommendations(
    scorecard: pd.DataFrame,
    nat_avg: pd.DataFrame,
    region_code: str,
    n: int = 3,
) -> None:
    """Three policy recommendation cards for the region's weakest blocks."""
    from .recs import top_recommendations  # local import to avoid circular load

    items = top_recommendations(scorecard, nat_avg, region_code, n=n)
    cards = []
    for i, item in enumerate(items, start=1):
        block = item["block"]
        rec = item["rec"]
        gap_color = "#DC2626" if item["gap"] < 0 else "#16A34A"
        cards.append(
            f'<div class="rec">'
            f'<div class="head"><span class="num">{i:02d}</span>'
            f'<span class="title">{rec["title"]}</span></div>'
            f'<div class="desc">{rec["description"]}</div>'
            f'<div class="score-line" style="color:{gap_color}">'
            f'Блок {block["id"]}. {block["short"]}: {item["region_score"]:.0f} балл '
            f'({item["gap"]:+.1f} миллий ўртамага)</div>'
            f'<div class="meta">'
            f'<span><b>Масъул:</b>{rec["owner"]}</span>'
            f'<span><b>Бюджет:</b>{rec["budget"]}</span>'
            f'<span><b>Муддат:</b>{rec["deadline"]}</span>'
            f"</div></div>"
        )
    st.markdown(
        card_head(
            "Сиёсий тавсиялар (авто-генерация)",
            badge=f"{len(items)} та устувор",
            badge_style="background:#FCEBEB;color:#791F1F",
            caption="Энг заиф 3 блок учун автоматик равишда тавсия шакллантирилди. "
                    "Тавсиялар маҳаллий контекстга мослаштирилиши шарт.",
        )
        + f'<div class="recs-grid">{"".join(cards)}</div>',
        unsafe_allow_html=True,
    )


def render_comparison_panel(scorecard: pd.DataFrame, default_a: str = "SA", default_b: str = "AN") -> None:
    """Side-by-side region comparison with selectboxes + per-block bars + auto summary."""
    options = [(r["code"], r["name"]) for r in REGIONS]
    st.markdown(
        card_head(
            "Вилоятлар таққослаш",
            badge="икки вилоят · ёнма-ён",
            caption="Икки вилоятни танланг. Ҳар бир блок бўйича баҳолар уст-устига солиштирилган. "
                    "Тўқ чизиқ — ютаётган томон.",
        ),
        unsafe_allow_html=True,
    )
    sel_col_a, sel_col_b = st.columns(2)
    with sel_col_a:
        idx_a = next(i for i, (c, _) in enumerate(options) if c == default_a)
        a = st.selectbox(
            "Вилоят А",
            options=[c for c, _ in options],
            format_func=lambda c: dict(options)[c],
            index=idx_a,
            key="cmp_region_a",
        )
    with sel_col_b:
        idx_b = next(i for i, (c, _) in enumerate(options) if c == default_b)
        b = st.selectbox(
            "Вилоят Б",
            options=[c for c, _ in options],
            format_func=lambda c: dict(options)[c],
            index=idx_b,
            key="cmp_region_b",
        )

    a_row = scorecard[scorecard["region_code"] == a].iloc[0]
    b_row = scorecard[scorecard["region_code"] == b].iloc[0]
    a_name = next(r["name"] for r in REGIONS if r["code"] == a)
    b_name = next(r["name"] for r in REGIONS if r["code"] == b)
    a_composite = float(a_row["composite"])
    b_composite = float(b_row["composite"])
    a_tier = tier_of(a_composite)
    b_tier = tier_of(b_composite)

    a_wins = b_wins = 0
    rows_a = []
    rows_b = []
    for blk in BLOCKS:
        bid = blk["id"]
        sa = float(a_row[bid])
        sb = float(b_row[bid])
        if sa > sb:
            a_wins += 1
        elif sb > sa:
            b_wins += 1
        rows_a.append((blk, sa, sa >= sb))
        rows_b.append((blk, sb, sb >= sa))

    def _side(name: str, composite: float, tier: dict, rows: list) -> str:
        rows_html = "".join(
            f'<div class="cmp-row">'
            f'<span class="cmp-label">{blk["id"]}. {blk["short"]}</span>'
            f'<span class="cmp-bar"><span class="cmp-bar-fill" '
            f'style="width:{score:.0f}%;background:{"#028090" if winner else "#94A3B8"}">'
            f"</span></span>"
            f'<span class="cmp-val">{score:.0f}</span></div>'
            for blk, score, winner in rows
        )
        return (
            f'<div class="cmp-side">'
            f'<div class="cmp-name">{name}</div>'
            f'<div class="cmp-score" style="color:{tier["fg"]}">{composite:.1f}</div>'
            f'<div class="cmp-tier">МИСП балл · {tier["label"]}</div>'
            f"{rows_html}</div>"
        )

    if a_composite > b_composite:
        winner_name, delta = a_name, a_composite - b_composite
    elif b_composite > a_composite:
        winner_name, delta = b_name, b_composite - a_composite
    else:
        winner_name, delta = None, 0.0

    if winner_name:
        summary = (
            f"<b>{winner_name}</b> композит балл бўйича {delta:+.1f} пункт устун. "
            f"Блокларнинг тақсимоти: <b>{a_name}</b> — {a_wins} та блокда, "
            f"<b>{b_name}</b> — {b_wins} та блокда устун."
        )
    else:
        summary = f"Композит балл тенг ({a_composite:.1f}). Блокларга кўра: A — {a_wins}, B — {b_wins}."

    st.markdown(
        f'<div class="cmp">{_side(a_name, a_composite, a_tier, rows_a)}'
        f'<div class="cmp-vs">VS</div>'
        f"{_side(b_name, b_composite, b_tier, rows_b)}</div>"
        f'<div class="cmp-summary">{summary}</div>',
        unsafe_allow_html=True,
    )


def render_anomaly_callout(comp_hist: pd.DataFrame, region_code: str) -> None:
    """List anomalies under the region's trend chart (z-score > 1.5σ)."""
    from .analysis import anomaly_records

    sub = (comp_hist[comp_hist["region_code"] == region_code]
           .sort_values("month")
           .reset_index(drop=True))
    months = sub["month"]
    values = sub["composite"]
    records = anomaly_records(months, values, threshold=1.5)
    if not records:
        st.markdown(
            '<div style="font-size:12px;color:#64748B;margin-top:8px">'
            "Сезиларли аномалия аниқланмади (24 ой давомида ±1.5σ ичида).</div>",
            unsafe_allow_html=True,
        )
        return
    items = []
    for rec in records:
        arrow = "↑" if rec["direction"] == "high" else "↓"
        items.append(
            f'<div class="anom-item"><span class="dt">{rec["month"].strftime("%Y-%m")} {arrow}</span>'
            f'<span class="vl">МИСП = <b>{rec["value"]:.1f}</b> '
            f'(z = {rec["z_score"]:+.2f}σ)</span></div>'
        )
    st.markdown(
        f'<div class="anom-list">{"".join(items)}</div>',
        unsafe_allow_html=True,
    )


# ============================================================
# View 4 — Historical Analysis (helpers)
# ============================================================

# Indicator catalogue for View 4. Maps `signal_id` (matches misp.data
# SIGNAL_INDICATORS) to a display label + unit so the indicator selector,
# axis title and KPI strip stay consistent.
HISTORICAL_INDICATORS = [
    ("electricity_yoy", "Электр энергия", "% й/й"),
    ("entity_ratio",    "Корхона нисбати", ""),
    ("migration_bal",   "Миграция баланси", "киши"),
    ("npl_pct",         "НПЛ", "%"),
    ("youth_unemp",     "Ёш ишсизлик", "%"),
    ("budget_exec",     "Бюджет ижроси", "улуш"),
    ("water_intensity", "Сув сарфи", "м³ / 1000 USD"),
]


def render_indicator_selector(current_indicator: str, build_url) -> None:
    """7 selectable indicator pills. `build_url(indicator=id)` returns each href."""
    cards = []
    for ind_id, label, unit in HISTORICAL_INDICATORS:
        active = ind_id == current_indicator
        cls = "ind-card active" if active else "ind-card"
        cards.append(
            f'<a class="{cls}" target="_self" href="{build_url(indicator=ind_id)}">'
            f'<div class="ind-label">{label}</div>'
            f'<div class="ind-unit">{unit or "—"}</div>'
            f"</a>"
        )
    st.markdown(f'<div class="ind-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def render_indicator_kpi_strip(
    *,
    scope_label: str,
    indicator_label: str,
    unit: str,
    values,
    forecast: dict,
    n_anomalies: int,
) -> None:
    """4 KPI cards above the historical chart."""
    import numpy as np

    arr = np.asarray(values, dtype=float)
    five_year_mean = float(arr.mean()) if len(arr) else 0.0
    current = float(arr[-1]) if len(arr) else 0.0
    forecast_avg = float(np.mean(forecast["forecast"])) if len(forecast["forecast"]) else 0.0
    delta_from_baseline = current - five_year_mean
    delta_color = "#16A34A" if delta_from_baseline >= 0 else "#DC2626"

    cards = [
        {"accent": "#028090", "lbl": "5+ йиллик ўртама", "val": f"{five_year_mean:.2f}",
         "val_color": "#1E293B", "chg": f"{indicator_label} · базис чизиқ", "chg_color": "#94A3B8"},
        {"accent": delta_color, "lbl": "Жорий қиймат", "val": f"{current:.2f}",
         "val_color": delta_color,
         "chg": f"{delta_from_baseline:+.2f} {unit} базисдан", "chg_color": delta_color},
        {"accent": "#EA580C", "lbl": "Аномалиялар (тарихда)", "val": str(n_anomalies),
         "val_color": "#EA580C", "chg": "z-score > 1.5σ", "chg_color": "#94A3B8"},
        {"accent": "#7C3AED", "lbl": "6 ой прогноз (ўрт.)", "val": f"{forecast_avg:.2f}",
         "val_color": "#7C3AED",
         "chg": f"±{forecast['residual_std']:.2f} {unit} ишонч интервали", "chg_color": "#94A3B8"},
    ]
    cols = st.columns(4)
    for col, c in zip(cols, cards):
        col.markdown(_kpi_html(c), unsafe_allow_html=True)


def render_anomalies_table(records: list, unit: str) -> None:
    """Anomaly list under the historical chart (date + value + sigma)."""
    title = card_head(
        "Аникланган аномалиялар",
        badge=f"{len(records)} та · 1.5σ +",
        badge_style="background:#FCEBEB;color:#791F1F",
        caption="Z-score қоидаси билан аникланган четга чиқишлар. Қизил чегара — статистик тасодиф эмас.",
    )
    if not records:
        st.markdown(title + '<div style="font-size:13px;color:#64748B;margin-top:6px">'
                    'Сезиларли аномалия аниқланмади.</div>',
                    unsafe_allow_html=True)
        return
    items = "".join(
        f'<div class="anom-item"><span class="dt">{r["month"].strftime("%Y-%m")} '
        f'{"↑" if r["direction"] == "high" else "↓"}</span>'
        f'<span class="vl">Қиймат = <b>{r["value"]:.2f}</b> {unit} '
        f'(z = {r["z_score"]:+.2f}σ)</span></div>'
        for r in records
    )
    st.markdown(title + f'<div class="anom-list">{items}</div>', unsafe_allow_html=True)


def render_cycle_stats(cycle_info: dict, stats: dict) -> None:
    """4 mini cards under the cycle chart: phase, amplitude, trend slope, cycle length."""
    phase_color = {"Кенгайиш": "#16A34A", "Қисқариш": "#DC2626",
                    "Барқарор": "#028090"}.get(cycle_info["phase"], "#475569")
    cards_html = (
        f'<div class="cycle-stat"><div class="cs-lbl">Жорий цикл фазаси</div>'
        f'<div class="cs-val" style="color:{phase_color}">{cycle_info["phase"]}</div></div>'
        f'<div class="cycle-stat"><div class="cs-lbl">Цикл амплитудаси</div>'
        f'<div class="cs-val">±{cycle_info["amplitude"]:.2f}</div></div>'
        f'<div class="cycle-stat"><div class="cs-lbl">Тренд (OLS қиялик)</div>'
        f'<div class="cs-val" style="color:#028090">{stats["ols_slope"]:+.3f}/ой</div></div>'
        f'<div class="cycle-stat"><div class="cs-lbl">Цикл ўрта узунлиги</div>'
        f'<div class="cs-val">{cycle_info["length_months"]} ой</div></div>'
    )
    st.markdown(f'<div class="cycle-stats">{cards_html}</div>', unsafe_allow_html=True)


def render_forecast_scenarios(scen: dict, unit: str) -> None:
    """3 scenario rows — optimistic / base / pessimistic with probabilities."""
    horizon = scen["horizon"]
    last_opt = float(scen["optimistic"][-1])
    last_bas = float(scen["base"][-1])
    last_pes = float(scen["pessimistic"][-1])
    rows = [
        ("opt", "Оптимистик", "Сармоя оқими + экспорт йўли очилиши + ислоҳот тезлашиши",
         last_opt, "#16A34A", scen["probabilities"]["optimistic"]),
        ("bas", "Базис", "Жорий тренд давом этади, бошқа шарт-шароитлар сақланади",
         last_bas, "#028090", scen["probabilities"]["base"]),
        ("pes", "Пессимистик", "Глобал ритсессия, энергия нархи ўсиши, ёмғир йўқлиги",
         last_pes, "#DC2626", scen["probabilities"]["pessimistic"]),
    ]
    items = "".join(
        f'<div class="scen-row {cls}">'
        f'<div class="scen-name">{name}</div>'
        f'<div class="scen-desc">{desc}</div>'
        f'<div class="scen-val" style="color:{color}">{value:+.2f}</div>'
        f'<div class="scen-prob">{int(prob*100)}%</div>'
        f"</div>"
        for cls, name, desc, value, color, prob in rows
    )
    st.markdown(
        card_head(
            f"Прогноз сценариялари ({horizon} ой)",
            badge="3 сценарий",
            badge_style="background:#EEEDFE;color:#3C3489",
            caption="Линеар тренд экстраполяция + ±σ конверти. Сценарий эҳтимоллари — эвристик.",
        )
        + f'<div class="scen-list">{items}</div>',
        unsafe_allow_html=True,
    )


def render_stats_table(stats: dict, unit: str) -> None:
    """Statistical metrics table for the indicator series."""
    rows = [
        ("Ўртама қиймат (μ)", f"{stats['mean']:.3f}", f"5+ йиллик база ({stats['n']} ой)"),
        ("Стандарт оғиш (σ)", f"{stats['std']:.3f}",
         "юқори волатиллик" if stats["std"] > abs(stats["mean"]) * 0.3 else "паст волатиллик"),
        ("Тренд (OLS)", f"{stats['ols_slope']:+.4f}", "пункт/ой"),
        ("Авто-корреляция (lag-1)", f"{stats['autocorr_lag1']:.3f}" if not np.isnan(stats['autocorr_lag1']) else "—",
         "тренд кучли" if not np.isnan(stats["autocorr_lag1"]) and abs(stats["autocorr_lag1"]) > 0.6 else "тренд заиф"),
        ("Вариация коэффициенти (CV)",
         f"{stats['cv']:.3f}" if not np.isnan(stats['cv']) else "—",
         "нисбий волатиллик: σ/μ"),
    ]
    body = "".join(
        f"<tr><td>{label}</td><td><b>{value}</b></td><td class='note'>{note}</td></tr>"
        for label, value, note in rows
    )
    st.markdown(
        card_head(
            "Статистик кўрсаткичлар",
            badge=f"{stats['n']} ой",
            badge_style="background:#FAEEDA;color:#633806",
        )
        + '<table class="stats-tbl">'
        '<thead><tr><th>Метрика</th><th>Қиймат</th><th>Изоҳ</th></tr></thead>'
        f"<tbody>{body}</tbody></table>",
        unsafe_allow_html=True,
    )


def render_footer(cutoff_iso: str | None = None) -> None:
    """Footer with the data cutoff label. Defaults to the mockup's last-update
    date; the orchestrator passes the active period's cutoff so the footer
    doesn't lie when the user picks a historical year/quarter."""
    label = cutoff_iso or NATIONAL_LAST_UPDATE
    st.markdown(
        f'<div class="footer">Маълумот ҳолати: {label} · '
        f"Манба: {SOURCES} · Прототип (синтетик маълумотлар)</div>",
        unsafe_allow_html=True,
    )
