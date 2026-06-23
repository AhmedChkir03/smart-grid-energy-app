import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from streamlit_echarts import st_echarts
from streamlit_option_menu import option_menu

import html
import os
import sys
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError


APP_NAME = "Smart Grid"


def _ensure_sidebar_open() -> None:
        """Best-effort: if Streamlit restores a collapsed sidebar, auto-click the open control.

        Streamlit does not offer a Python API to expand the sidebar once collapsed.
        This tiny JS snippet runs in an iframe and clicks the parent document's
        "Open sidebar" control when the sidebar is missing.
        """

        components.html(
                """
<script>
(function () {
    const parentDoc = window.parent && window.parent.document ? window.parent.document : document;

    function hasSidebar() {
        return !!(
            parentDoc.querySelector('[data-testid="stSidebar"]') ||
            parentDoc.querySelector('section[data-testid="stSidebar"]') ||
            parentDoc.querySelector('aside')
        );
    }

    function findOpenButton() {
        return (
            parentDoc.querySelector('[data-testid="collapsedControl"] button') ||
            parentDoc.querySelector('[data-testid="stSidebarCollapsedControl"] button') ||
            parentDoc.querySelector('button[aria-label="Open sidebar"]') ||
            parentDoc.querySelector('button[title="Open sidebar"]')
        );
    }

    let tries = 0;
    const maxTries = 25;
    const timer = setInterval(() => {
        tries += 1;
        if (hasSidebar()) {
            clearInterval(timer);
            return;
        }
        const btn = findOpenButton();
        if (btn) {
            btn.click();
        }
        if (tries >= maxTries) {
            clearInterval(timer);
        }
    }, 120);
})();
</script>
                """,
                height=0,
        )


def _inject_css() -> None:
    st.markdown(
        """
<style>
    :root {
        --sg-bg-0: #0b1020;
        --sg-bg-1: #070a14;
        --sg-card: rgba(255, 255, 255, 0.045);
        --sg-border: rgba(255, 255, 255, 0.085);
        --sg-box-radius: 18px;
        --sg-purple: #9b5cff;
        --sg-purple2: #c062ff;
        --sg-blue: #2f7dff;
        --sg-blue2: #57a0ff;
        --sg-green: #47d48c;
        --sg-orange: #ffb85a;
        --sg-red: #ff4d6d;
    }

    /* App background */
    .stApp {
        background:
            radial-gradient(1200px 700px at 10% 0%, rgba(155, 92, 255, 0.22), transparent 60%),
            radial-gradient(900px 600px at 95% 15%, rgba(192, 98, 255, 0.16), transparent 55%),
            linear-gradient(180deg, var(--sg-bg-0) 0%, var(--sg-bg-1) 100%);
    }

    /* Hide Streamlit chrome (keep toolbar visible so sidebar toggle works) */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header { visibility: visible; background: transparent !important; position: sticky; top: 0; z-index: 100000; }
    header [data-testid="stDecoration"] { visibility: hidden; }
    a.anchor-link { display: none !important; }
    .stMarkdown a.anchor-link { display: none !important; }

    /* Remove Streamlit sidebar collapse/expand chevrons (arrow button) */
    div[data-testid="collapsedControl"],
    div[data-testid="stSidebarCollapsedControl"],
    button[aria-label*="sidebar" i],
    button[title*="sidebar" i],
    button[aria-label*="collapse" i],
    button[title*="collapse" i],
    button[aria-label*="expand" i],
    button[title*="expand" i] {
        display: none !important;
        visibility: hidden !important;
    }

    /* Sidebar tweaks (desktop SaaS navbar layout) */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(23, 18, 48, 0.92) 0%, rgba(10, 10, 20, 0.97) 100%);
        border-right: 1px solid rgba(255, 255, 255, 0.07);
        min-width: 260px;
        max-width: 260px;
        width: 260px !important;
        flex: 0 0 260px !important;
        height: 100vh;
        /* Defensive: if Streamlit restores a collapsed sidebar state, don't slide it off-screen */
        transform: translateX(0) !important;
        left: 0 !important;
        margin-left: 0 !important;
        visibility: visible !important;
        display: block !important;
    }

    /* Streamlit DOM compatibility: some versions don't use <section> */
    *[data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(23, 18, 48, 0.92) 0%, rgba(10, 10, 20, 0.97) 100%) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.07) !important;
        width: 260px !important;
        min-width: 260px !important;
        max-width: 260px !important;
        flex: 0 0 260px !important;
        height: 100vh !important;
        transform: translateX(0) !important;
        left: 0 !important;
        margin-left: 0 !important;
        visibility: visible !important;
        display: block !important;
    }

    /* Sidebar 3-section structure using flexbox:
       TOP: logo
       MIDDLE: nav (scrollable)
       BOTTOM: user + report (pinned)
    */
    section[data-testid="stSidebar"] > div {
        height: 100vh;
        display: flex;
        flex-direction: column;
    }
    section[data-testid="stSidebar"] div[data-testid="stSidebarContent"] {
        height: 100vh;
        display: flex;
        flex-direction: column;
        overflow: hidden; /* middle becomes the only scroller */
        padding-top: 4px;
    }
    /* Make the option-menu container the scrollable middle */
    section[data-testid="stSidebar"] div[data-testid="stSidebarContent"] > div:has(ul.nav) {
        flex: 1 1 auto;
        overflow-y: auto;
        padding-bottom: 10px;
    }
    /* Bottom is pinned */
    .sg-side-bottom { margin-top: auto; }

    .sg-side-spacer { flex: 1 1 auto; }

    /* Sidebar header + menu (mock-like) */
    .sg-side-head {
        display:flex;
        align-items:center;
        gap: 10px;
        padding: 12px 12px 8px 12px;
        margin-top: 2px;
        margin-bottom: 6px;
    }
    .sg-side-logo {
        width: 28px;
        height: 28px;
        border-radius: 999px;
        display:flex;
        align-items:center;
        justify-content:center;
        background: radial-gradient(18px 18px at 35% 30%, rgba(255,255,255,0.20), rgba(0,0,0,0) 60%),
                    linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(87, 160, 255, 0.90) 100%);
        box-shadow: 0 14px 24px rgba(0,0,0,0.34);
        color: rgba(12, 12, 22, 0.95);
        font-size: 14px;
        font-weight: 950;
        flex: 0 0 auto;
    }
    .sg-side-title {
        font-size: 18px;
        font-weight: 950;
        letter-spacing: -0.2px;
        color: rgba(255,255,255,0.92);
        margin: 0;
    }

    /* Slim desktop SaaS nav list (not mobile tiles) */
    section[data-testid="stSidebar"] ul.nav {
        gap: 2px;
        margin-top: 4px;
        padding: 0 8px;
    }
    section[data-testid="stSidebar"] .nav-link {
        border-radius: 12px !important;
        padding: 0 10px !important;
        height: 46px !important;
        display: flex !important;
        align-items: center !important;
        color: rgba(255,255,255,0.78) !important;
        font-weight: 850 !important;
        background: rgba(0,0,0,0.00) !important;
        border: 1px solid rgba(255,255,255,0.00) !important;
    }

    section[data-testid="stSidebar"] .nav-link i {
        width: 18px;
        height: 18px;
        border-radius: 0px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        margin-right: 10px;
        background: transparent;
        border: none;
        color: rgba(255,255,255,0.86);
    }
    section[data-testid="stSidebar"] .nav-link:hover {
        background: rgba(255,255,255,0.05) !important;
        border-color: rgba(255,255,255,0.06) !important;
        color: rgba(255,255,255,0.90) !important;
    }
    section[data-testid="stSidebar"] .nav-link.active {
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.52) 0%, rgba(87, 160, 255, 0.16) 100%) !important;
        border-color: rgba(155, 92, 255, 0.26) !important;
        color: rgba(255,255,255,0.92) !important;
        box-shadow: inset 3px 0 0 rgba(155, 92, 255, 0.78);
    }
    section[data-testid="stSidebar"] .nav-link.active i {
        background: transparent;
        border-color: transparent;
        color: rgba(255,255,255,0.92);
    }

    /* Sidebar bottom blocks */
    .sg-side-user {
        display:flex;
        align-items:center;
        justify-content:space-between;
        gap: 10px;
        padding: 10px 12px;
        border-radius: var(--sg-box-radius);
        border: 1px solid rgba(255,255,255,0.10);
        background: rgba(255,255,255,0.028);
    }
    .sg-side-user .left { display:flex; align-items:center; gap: 10px; min-width: 0; }
    .sg-side-user .name { font-weight: 900; color: rgba(255,255,255,0.92); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sg-side-user .status {
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 900;
        color: rgba(230, 255, 245, 0.95);
        background: rgba(155, 92, 255, 0.18);
        border: 1px solid rgba(155, 92, 255, 0.30);
        flex: 0 0 auto;
    }

    .sg-side-bottom {
        padding: 8px 10px 12px 10px;
        text-align: left;
    }
    .sg-side-report-card {
        margin-top: 10px;
        border-radius: var(--sg-box-radius);
        border: 1px solid rgba(255,255,255,0.10);
        background: rgba(255,255,255,0.024);
        padding: 10px 10px 12px 10px;
    }
    .sg-side-report-title {
        font-size: 12px;
        font-weight: 850;
        color: rgba(255,255,255,0.72);
        margin: 0 0 10px 0;
    }

    /* Sidebar buttons (logout/action): slim SaaS rows */
    section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
        width: 100%;
        height: 46px;
        border-radius: 12px;
        padding: 0.45rem 0.70rem;
        font-weight: 900;
        justify-content: flex-start;
    }

    /* Make sidebar download button look like the mock */
    section[data-testid="stSidebar"] div.stDownloadButton > button {
        width: 100%;
        justify-content: space-between;
        border-radius: 14px;
        padding: 0.62rem 0.86rem;
        font-weight: 900;
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.75) 0%, rgba(192, 98, 255, 0.55) 100%);
        border: 1px solid rgba(255,255,255,0.14);
        color: rgba(255,255,255,0.95);
    }
    section[data-testid="stSidebar"] div.stDownloadButton > button:hover { filter: brightness(1.06); }

    /* Main container spacing like the mock */
    div.block-container {
        padding-top: 1.8rem;
        padding-bottom: 2rem;
        max-width: 1250px;
    }

    /* HTML cards (used across the app) */
    .sg-card {
        background:
            linear-gradient(135deg, rgba(155, 92, 255, 0.20) 0%, rgba(192, 98, 255, 0.12) 40%, rgba(0, 0, 0, 0.0) 100%),
            var(--sg-card);
        border: 1px solid var(--sg-border);
        border-radius: var(--sg-box-radius);
        padding: 16px 16px;
        box-shadow: 0 14px 40px rgba(0,0,0,0.32);
    }

    /* Dashboard right column spacing */
    .sg-week-card {
        margin-bottom: 16px;
    }

    /* Card-like container titles (used when we need Streamlit containers to hold widgets/charts) */
    .sg-card-title {
        margin: 0 0 10px 0;
        font-size: 18px;
        font-weight: 950;
        letter-spacing: -0.2px;
        color: rgba(255,255,255,0.94);
    }

    /* Zones grid: add vertical spacing when multiple cards stack in a column */
    .sg-zone-card {
        margin-bottom: 18px;
    }
    .sg-card h3 {
        margin: 0 0 10px 0;
        font-size: 16px;
        font-weight: 700;
        color: rgba(255,255,255,0.92);
    }

    /* Login background layer (injected as a fixed div) */
    .sg-login-bg {
        position: fixed;
        inset: 0;
        z-index: 0;
        pointer-events: none;
        background:
            radial-gradient(900px 680px at 12% 16%, rgba(155, 92, 255, 0.38), rgba(0,0,0,0) 60%),
            radial-gradient(760px 560px at 88% 18%, rgba(87, 160, 255, 0.28), rgba(0,0,0,0) 62%),
            radial-gradient(980px 740px at 70% 92%, rgba(192, 98, 255, 0.18), rgba(0,0,0,0) 64%),
            linear-gradient(135deg, #2a0a5a 0%, #0b1a6a 45%, #030615 100%);
        filter: saturate(1.08);
    }

    /* Glass card: (login-only CSS in main() will scope it) */
    div[data-testid="stVerticalBlock"].sg-login-card {
        position: relative;
        z-index: 1;
        isolation: isolate;
        width: clamp(420px, 92vw, 480px);
        border-radius: 24px;
        padding: 26px 26px 18px 26px;
        background:
            linear-gradient(135deg, rgba(255,255,255,0.10) 0%, rgba(255,255,255,0.04) 42%, rgba(255,255,255,0.02) 100%),
            rgba(24, 10, 52, 0.56);
        border: 1px solid rgba(180, 130, 255, 0.18);
        box-shadow:
            0 34px 92px rgba(0,0,0,0.62),
            0 0 0 1px rgba(155, 92, 255, 0.16),
            0 0 42px rgba(155, 92, 255, 0.22),
            0 0 64px rgba(87, 160, 255, 0.14);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        overflow: hidden;
    }
    div[data-testid="stVerticalBlock"].sg-login-card::before {
        content: "";
        position: absolute;
        inset: -2px;
        border-radius: 26px;
        background: linear-gradient(90deg, rgba(155,92,255,0.78), rgba(87,160,255,0.60), rgba(192,98,255,0.78));
        filter: blur(18px);
        opacity: 0.45;
        pointer-events: none;
    }
    div[data-testid="stVerticalBlock"].sg-login-card::after {
        content: "";
        position: absolute;
        inset: 0;
        border-radius: 24px;
        background: radial-gradient(900px 240px at 18% 0%, rgba(155, 92, 255, 0.22), rgba(0,0,0,0) 58%);
        opacity: 0.70;
        pointer-events: none;
    }

    /* Card header (logo + title) */
    .sg-login-head {
        position: relative;
        z-index: 1;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 10px;
        text-align: center;
        margin-bottom: 10px;
    }
    .sg-login-logo {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 62px;
        height: 62px;
        border-radius: 999px;
        background:
            radial-gradient(28px 28px at 35% 30%, rgba(255,255,255,0.18), rgba(0,0,0,0) 60%),
            linear-gradient(90deg, rgba(155, 92, 255, 0.98) 0%, rgba(87, 160, 255, 0.95) 100%);
        box-shadow:
            0 18px 44px rgba(0,0,0,0.48),
            0 0 28px rgba(155, 92, 255, 0.24),
            0 0 40px rgba(87, 160, 255, 0.16);
        flex: 0 0 auto;
    }
    .sg-login-logo svg { width: 30px; height: 30px; }
    .sg-login-title {
        margin: 0;
        font-size: 28px;
        font-weight: 950;
        letter-spacing: -0.3px;
        color: rgba(255,255,255,0.96);
        line-height: 1.05;
    }
    .sg-login-sub {
        margin-top: 2px;
        font-size: 13px;
        font-weight: 750;
        color: rgba(205, 195, 255, 0.72);
    }
    .sg-login-divider {
        height: 1px;
        background: linear-gradient(90deg, rgba(155,92,255,0.0) 0%, rgba(155,92,255,0.42) 25%, rgba(87,160,255,0.30) 50%, rgba(155,92,255,0.42) 75%, rgba(155,92,255,0.0) 100%);
        margin: 12px 0 14px 0;
        position: relative;
        z-index: 1;
        opacity: 0.9;
    }

    .sg-login-head {
        position: relative;
        z-index: 1;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 10px;
        text-align: center;
        margin-bottom: 10px;
    }
    .sg-login-badge {
        width: 56px;
        height: 56px;
        border-radius: 999px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: radial-gradient(26px 26px at 35% 30%, rgba(255,255,255,0.18), rgba(0,0,0,0) 60%),
                    linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(87, 160, 255, 0.92) 100%);
        box-shadow:
            0 18px 40px rgba(0,0,0,0.45),
            0 0 26px rgba(155, 92, 255, 0.25);
        color: rgba(10, 10, 18, 0.95);
        font-size: 22px;
        font-weight: 950;
        flex: 0 0 auto;
    }
    .sg-login-title {
        margin: 0;
        font-size: 28px;
        font-weight: 950;
        letter-spacing: -0.3px;
        color: rgba(255,255,255,0.96);
        line-height: 1.05;
    }
    .sg-login-sub {
        margin-top: 2px;
        font-size: 13px;
        font-weight: 700;
        color: rgba(200, 190, 255, 0.72);
    }
    .sg-login-divider {
        height: 1px;
        background: linear-gradient(90deg, rgba(155,92,255,0.0) 0%, rgba(155,92,255,0.35) 25%, rgba(87,160,255,0.25) 50%, rgba(155,92,255,0.35) 75%, rgba(155,92,255,0.0) 100%);
        margin: 10px 0 12px 0;
        position: relative;
        z-index: 1;
        opacity: 0.85;
    }

    /* Login-specific inputs (glass + glow) */
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stTextInput"] {
        position: relative;
        z-index: 1;
        width: 100%;
        margin-bottom: 12px;
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stTextInput"] input {
        width: 100% !important;
        border-radius: 16px !important;
        border: 1px solid rgba(255,255,255,0.14) !important;
        background: rgba(255, 255, 255, 0.06) !important;
        color: rgba(255,255,255,0.94) !important;
        font-weight: 780 !important;
        padding-left: 44px !important;
        height: 50px !important;
        box-shadow: 0 10px 30px rgba(0,0,0,0.34);
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stTextInput"] input:focus {
        outline: none !important;
        border-color: rgba(155, 92, 255, 0.55) !important;
        box-shadow:
            0 0 0 1px rgba(155, 92, 255, 0.28),
            0 0 22px rgba(155, 92, 255, 0.22),
            0 0 34px rgba(87, 160, 255, 0.14);
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stTextInput"] input::placeholder {
        color: rgba(235, 235, 255, 0.58) !important;
        font-weight: 760 !important;
    }
    /* Inline SVG icons via background-image (per placeholder) */
    div[data-testid="stVerticalBlock"].sg-login-card input[placeholder="Username"],
    div[data-testid="stVerticalBlock"].sg-login-card input[placeholder="Nom d’utilisateur"] {
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none'%3E%3Cpath d='M12 12c2.761 0 5-2.239 5-5S14.761 2 12 2 7 4.239 7 7s2.239 5 5 5Z' stroke='%23C8BEFF' stroke-width='1.8'/%3E%3Cpath d='M4 22c0-4.418 3.582-8 8-8s8 3.582 8 8' stroke='%2357A0FF' stroke-width='1.8' stroke-linecap='round'/%3E%3C/svg%3E");
        background-repeat: no-repeat;
        background-size: 18px 18px;
        background-position: 14px 50%;
    }
    div[data-testid="stVerticalBlock"].sg-login-card input[placeholder="Password"],
    div[data-testid="stVerticalBlock"].sg-login-card input[placeholder="Mot de passe"] {
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none'%3E%3Cpath d='M7 11V8a5 5 0 0 1 10 0v3' stroke='%23C8BEFF' stroke-width='1.8' stroke-linecap='round'/%3E%3Cpath d='M6.5 11h11A2.5 2.5 0 0 1 20 13.5v5A2.5 2.5 0 0 1 17.5 21h-11A2.5 2.5 0 0 1 4 18.5v-5A2.5 2.5 0 0 1 6.5 11Z' stroke='%2357A0FF' stroke-width='1.8'/%3E%3Cpath d='M12 15.2v2.2' stroke='%23FFFFFF' stroke-opacity='0.85' stroke-width='1.8' stroke-linecap='round'/%3E%3C/svg%3E");
        background-repeat: no-repeat;
        background-size: 18px 18px;
        background-position: 14px 50%;
    }

    /* Remember / forgot row */
    .sg-login-forgot-wrap {
        position: relative;
        z-index: 1;
        display: flex;
        justify-content: flex-end;
        align-items: center;
        height: 100%;
        padding-top: 4px;
    }
    .sg-login-forgot {
        font-size: 13px;
        font-weight: 800;
        color: rgba(200, 190, 255, 0.78);
        text-decoration: none;
        padding: 6px 10px;
        border-radius: 12px;
        border: 1px solid rgba(255,255,255,0.08);
        background: rgba(255,255,255,0.02);
    }
    .sg-login-forgot:hover {
        color: rgba(255,255,255,0.92);
        border-color: rgba(155,92,255,0.22);
        box-shadow: 0 0 0 1px rgba(155,92,255,0.12), 0 0 18px rgba(155,92,255,0.12);
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stCheckbox"] {
        margin-top: -2px;
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stCheckbox"] label {
        color: rgba(230, 230, 255, 0.72) !important;
        font-weight: 800 !important;
        font-size: 13px !important;
    }

    /* Main CTA button (glowing) */
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stButton"] > button {
        width: 100%;
        height: 52px;
        border-radius: 16px;
        border: 1px solid rgba(255,255,255,0.16);
        font-weight: 950;
        letter-spacing: 0.2px;
        color: rgba(255,255,255,0.96);
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.92) 0%, rgba(87, 160, 255, 0.92) 100%);
        box-shadow:
            0 18px 42px rgba(0,0,0,0.46),
            0 0 24px rgba(155, 92, 255, 0.22),
            0 0 34px rgba(87, 160, 255, 0.16);
        transition: transform 160ms ease, filter 160ms ease, box-shadow 160ms ease;
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stButton"] > button:hover {
        filter: brightness(1.05);
        transform: translateY(-1px);
        box-shadow:
            0 22px 52px rgba(0,0,0,0.52),
            0 0 30px rgba(155, 92, 255, 0.26),
            0 0 44px rgba(87, 160, 255, 0.18);
    }

    /* Footer sign-up row */
    .sg-login-footer {
        margin-top: 12px;
        text-align: center;
        font-size: 13px;
        font-weight: 800;
        color: rgba(210, 205, 255, 0.70);
        position: relative;
        z-index: 1;
    }

    /* Sign up inline under the button (like the reference) */
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stButton"] > button[kind="secondary"] {
        background: rgba(255,255,255,0.00) !important;
        border: 1px solid rgba(255,255,255,0.00) !important;
        box-shadow: none !important;
        color: rgba(155, 92, 255, 0.92) !important;
        font-weight: 950 !important;
        height: auto !important;
        padding: 0.18rem 0.40rem !important;
    }
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stButton"] > button[kind="secondary"]:hover {
        background: rgba(155, 92, 255, 0.10) !important;
        border-color: rgba(155, 92, 255, 0.16) !important;
        box-shadow: 0 0 0 1px rgba(155,92,255,0.10), 0 0 18px rgba(155,92,255,0.12) !important;
        transform: none !important;
        filter: none !important;
    }

    /* Center the secondary "Sign up" link-like button */
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stButton"]:has(> button[kind="secondary"]) {
        text-align: center;
        margin-top: -4px;
    }

    /* Compact the remember/forgot row spacing when Streamlit renders it as a horizontal block */
    div[data-testid="stVerticalBlock"].sg-login-card div[data-testid="stHorizontalBlock"] {
        gap: 12px;
        align-items: center;
    }

    /* Slider polish (used for SOC cursor) */
    div[data-testid="stSlider"] {
        padding-top: 0.1rem;
        padding-bottom: 0.2rem;
    }
    div[data-testid="stSlider"] > div {
        background: transparent !important;
    }

    /* Hero dashboard cards (mock-like) */
    .sg-hero-sep {
        height: 1px;
        margin: 14px 0 18px 0;
        background: linear-gradient(90deg, rgba(155,92,255,0.0) 0%, rgba(155,92,255,0.55) 20%, rgba(87,160,255,0.45) 50%, rgba(155,92,255,0.55) 80%, rgba(155,92,255,0.0) 100%);
        filter: blur(0.0px);
        opacity: 0.9;
    }

    .sg-hero-card {
        position: relative;
        overflow: hidden;
        border-radius: var(--sg-box-radius);
        padding: 22px 24px;
        height: 290px;
        background:
            radial-gradient(900px 220px at 20% 0%, rgba(155, 92, 255, 0.28), rgba(0,0,0,0) 55%),
            radial-gradient(700px 240px at 95% 20%, rgba(87, 160, 255, 0.16), rgba(0,0,0,0) 55%),
            linear-gradient(160deg, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0.018) 45%, rgba(0,0,0,0) 100%),
            rgba(255, 255, 255, 0.032);
        border: 1px solid rgba(255,255,255,0.12);
        box-shadow: 0 18px 46px rgba(0,0,0,0.40);
        backdrop-filter: blur(6px);
    }
    .sg-hero-card:before {
        content: "";
        position: absolute;
        inset: -2px;
        border-radius: calc(var(--sg-box-radius) + 2px);
        background: linear-gradient(90deg, rgba(155,92,255,0.55), rgba(87,160,255,0.40), rgba(192,98,255,0.55));
        filter: blur(12px);
        opacity: 0.38;
        pointer-events: none;
    }
    .sg-hero-card:after {
        content: "";
        position: absolute;
        inset: 0;
        border-radius: var(--sg-box-radius);
        background: radial-gradient(900px 360px at 10% 10%, rgba(255,255,255,0.06), rgba(0,0,0,0) 60%);
        pointer-events: none;
        opacity: 0.6;
    }

    .sg-hero-head {
        position: relative;
        z-index: 1;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 14px;
    }
    .sg-hero-left {
        display: flex;
        align-items: center;
        gap: 14px;
        min-width: 0;
    }
    .sg-hero-icon {
        width: 54px;
        height: 54px;
        border-radius: 18px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 22px;
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(87, 160, 255, 0.90) 100%);
        color: rgba(10, 10, 20, 0.95);
        box-shadow: 0 18px 30px rgba(0,0,0,0.30);
        flex: 0 0 auto;
    }
    .sg-hero-title {
        margin: 0;
        font-size: 26px;
        font-weight: 950;
        letter-spacing: -0.2px;
        color: rgba(255,255,255,0.94);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .sg-hero-pill {
        position: relative;
        z-index: 1;
        display: inline-flex;
        align-items: center;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 13px;
        font-weight: 900;
        color: rgba(200, 255, 235, 0.96);
        background: rgba(71, 212, 140, 0.14);
        border: 1px solid rgba(71, 212, 140, 0.30);
        box-shadow: 0 14px 26px rgba(0,0,0,0.18);
        flex: 0 0 auto;
    }

    .sg-hero-body {
        position: relative;
        z-index: 1;
        margin-top: 18px;
    }

    .sg-hero-big {
        display: flex;
        align-items: baseline;
        gap: 10px;
    }
    .sg-hero-big .num {
        font-size: 56px;
        font-weight: 950;
        letter-spacing: -0.6px;
        color: rgba(255,255,255,0.96);
        line-height: 1.0;
    }
    .sg-hero-big .unit {
        font-size: 18px;
        font-weight: 900;
        color: rgba(255,255,255,0.75);
    }
    .sg-hero-sub {
        margin-top: 10px;
        font-size: 14px;
        font-weight: 700;
        color: rgba(255,255,255,0.70);
    }

    .sg-hero-autonomy {
        height: 290px;
    }
    .sg-hero-split {
        display: grid;
        grid-template-columns: 1fr 1px 1fr;
        gap: 26px;
        align-items: start;
        margin-top: 24px;
    }
    .sg-hero-vline {
        width: 1px;
        height: 128px;
        background: rgba(255,255,255,0.10);
        margin-top: 6px;
    }
    .sg-hero-mini {
        margin-top: 14px;
        font-size: 16px;
        font-weight: 800;
        color: rgba(255,255,255,0.72);
    }

    .sg-hero-gauge {
        margin-top: 16px;
        display: flex;
        justify-content: center;
        align-items: center;
    }

    /* Use Streamlit containers as real cards (so widgets live inside). */
    div[data-testid="stContainer"],
    div[data-testid="stContainer"] > div:first-child {
        background:
            radial-gradient(900px 240px at 15% 0%, rgba(155, 92, 255, 0.22), rgba(0,0,0,0) 58%),
            linear-gradient(135deg, rgba(155, 92, 255, 0.20) 0%, rgba(192, 98, 255, 0.12) 40%, rgba(0, 0, 0, 0.0) 100%),
            var(--sg-card) !important;
        border: 1px solid var(--sg-border) !important;
        border-radius: var(--sg-box-radius) !important;
        box-shadow: 0 14px 40px rgba(0,0,0,0.32) !important;
    }
    div[data-testid="stContainer"] {
        padding: 0 !important;
    }
    div[data-testid="stContainer"] > div {
        padding: 14px 16px !important;
        background: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        box-shadow: none !important;
    }

    /* Match card headings inside container-cards */
    div[data-testid="stContainer"] h3 {
        margin: 0 0 10px 0;
        font-size: 18px;
        font-weight: 950;
        letter-spacing: -0.2px;
        color: rgba(255,255,255,0.94);
    }

    /* Ensure the solar coverage container uses the full purple/glass card look */
    div[data-testid="stContainer"].sg-coverage-card,
    div[data-testid="stContainer"].sg-coverage-card > div:first-child {
        background:
            radial-gradient(1000px 260px at 20% 0%, rgba(155, 92, 255, 0.28), rgba(0,0,0,0) 60%),
            radial-gradient(900px 280px at 95% 10%, rgba(87, 160, 255, 0.16), rgba(0,0,0,0) 60%),
            linear-gradient(135deg, rgba(155, 92, 255, 0.22) 0%, rgba(192, 98, 255, 0.14) 42%, rgba(0, 0, 0, 0.0) 100%),
            var(--sg-card) !important;
        border: 1px solid rgba(255,255,255,0.12) !important;
        border-radius: var(--sg-box-radius) !important;
        box-shadow: 0 18px 46px rgba(0,0,0,0.40) !important;
    }
    div[data-testid="stContainer"].sg-coverage-card > div:first-child {
        background: inherit !important;
        border-radius: inherit !important;
    }

    /* Make a container-card match sg-card exactly (Dashboard request) */
    div[data-testid="stContainer"].sg-card-match,
    div[data-testid="stContainer"].sg-card-match > div:first-child {
        background:
            linear-gradient(135deg, rgba(155, 92, 255, 0.20) 0%, rgba(192, 98, 255, 0.12) 40%, rgba(0, 0, 0, 0.0) 100%),
            var(--sg-card) !important;
        border: 1px solid var(--sg-border) !important;
        border-radius: var(--sg-box-radius) !important;
        box-shadow: 0 14px 40px rgba(0,0,0,0.32) !important;
    }
    div[data-testid="stContainer"].sg-card-match > div:first-child {
        background: inherit !important;
        border-radius: inherit !important;
    }

    .sg-divider {
        height: 1px;
        background: rgba(255,255,255,0.10);
        margin: 10px 0 12px 0;
    }

    .sg-stat {
        display: flex;
        flex-direction: column;
        gap: 8px;
    }
    .sg-stat .row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
    }
    .sg-stat .big {
        display: inline-flex;
        align-items: baseline;
        gap: 8px;
    }
    .sg-stat .num {
        font-size: 40px;
        font-weight: 900;
        line-height: 1.0;
        color: rgba(255,255,255,0.94);
    }
    .sg-stat .unit {
        font-size: 16px;
        font-weight: 800;
        color: rgba(255,255,255,0.72);
    }
    .sg-stat .sub {
        font-size: 12px;
        color: rgba(255,255,255,0.62);
        margin-top: -6px;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
        min-height: 32px;
    }

    .sg-battery-card {
        padding-bottom: 10px;
    }

    /* Dashboard top tiles: match Zones card sizing */
    .sg-top-tile {
        padding: 16px 18px;
        height: 230px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .sg-top-tile .head {
        align-items: flex-start;
    }
    .sg-top-tile .head .left {
        flex: 1 1 auto;
        min-width: 0;
    }
    .sg-top-tile .head .sg-pill {
        flex: 0 0 auto;
        margin-left: 10px;
        margin-top: 2px;
    }
    .sg-top-tile .head h3 {
        font-size: 18px;
        font-weight: 950;
        white-space: normal;
        line-height: 1.15;
    }
    .sg-top-tile .icon {
        width: 34px;
        height: 34px;
        border-radius: 12px;
        font-size: 16px;
    }
    .sg-top-tile .num {
        font-size: 42px;
        font-weight: 950;
    }
    .sg-top-tile .unit {
        font-size: 16px;
    }
    .sg-top-tile .sub {
        margin-top: 2px;
        min-height: 30px;
    }
    .sg-top-tile .sg-gauge {
        display: flex;
        flex: 1 1 auto;
        align-items: flex-end;
        justify-content: center;
    }

    /* Slightly tighter bottom for battery gauge */
    .sg-top-tile.sg-battery-card .sg-gauge {
        padding-bottom: 2px;
    }

    /* Stat card header icon (Dashboard) */
    .sg-stat .head {
        display:flex;
        align-items:center;
        justify-content:space-between;
        gap: 12px;
    }
    .sg-stat .head .left {
        display:flex;
        align-items:center;
        gap: 10px;
        min-width: 0;
    }
    .sg-stat .icon {
        width: 34px;
        height: 34px;
        border-radius: 12px;
        display:flex;
        align-items:center;
        justify-content:center;
        font-size: 16px;
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(87, 160, 255, 0.90) 100%);
        color: rgba(10, 10, 20, 0.95);
        box-shadow: 0 14px 26px rgba(0,0,0,0.26);
        flex: 0 0 auto;
    }
    .sg-stat .head h3 {
        margin: 0;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .sg-metric {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        gap: 10px;
        padding: 4px 0;
        color: rgba(255,255,255,0.82);
    }
    .sg-metric .k { font-size: 12px; color: rgba(255,255,255,0.62); }
    .sg-metric .v { font-size: 18px; font-weight: 800; }

    .sg-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.4px;
        border: 1px solid rgba(255,255,255,0.12);
    }
    .sg-pill.ok { background: rgba(71, 212, 140, 0.14); color: rgba(170, 255, 220, 0.95); }
    .sg-pill.bad { background: rgba(255, 77, 109, 0.14); color: rgba(255, 165, 185, 0.95); }
    .sg-pill.prio-high { background: rgba(255, 77, 109, 0.18); color: rgba(255, 200, 210, 0.96); border-color: rgba(255, 77, 109, 0.35); }
    .sg-pill.prio-med { background: rgba(255, 184, 90, 0.18); color: rgba(255, 230, 195, 0.96); border-color: rgba(255, 184, 90, 0.35); }
    .sg-pill.prio-low { background: rgba(71, 212, 140, 0.14); color: rgba(170, 255, 220, 0.95); border-color: rgba(71, 212, 140, 0.32); }

    .sg-zone-title {
        display:flex;
        align-items:baseline;
        gap:10px;
        flex-wrap:wrap;
    }
    .sg-zone-title h3 { margin: 0; }

    .sg-badge {
        display:inline-flex;
        align-items:center;
        justify-content:center;
        width: 22px;
        height: 22px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 900;
        color: rgba(10, 10, 20, 0.92);
        background: linear-gradient(90deg, rgba(255, 184, 90, 0.95) 0%, rgba(255, 206, 120, 0.95) 100%);
        box-shadow: 0 10px 18px rgba(0,0,0,0.25);
    }

    /* Buttons */
    div.stButton > button {
        border-radius: 12px;
        border: 1px solid rgba(255, 255, 255, 0.10);
        font-weight: 800;
        padding: 0.48rem 0.72rem;
        font-size: 13px;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(90deg, var(--sg-purple) 0%, var(--sg-purple2) 100%);
        border: 1px solid rgba(255,255,255,0.14);
        color: rgba(255,255,255,0.95);
        padding: 0.62rem 0.92rem;
        font-size: 14px;
    }
    div.stButton > button[kind="primary"]:hover { filter: brightness(1.06); }

    div.stButton > button:not([kind="primary"]) {
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.30) 0%, rgba(87, 160, 255, 0.18) 100%);
        border: 1px solid rgba(255,255,255,0.14);
        color: rgba(255,255,255,0.94);
    }
    div.stButton > button:not([kind="primary"]):hover { filter: brightness(1.06); }

    /* Solar & Battery page (scoped components) */
    .sg-solar-title {
        font-size: 34px;
        font-weight: 950;
        letter-spacing: -0.4px;
        margin: 0 0 2px 0;
        color: rgba(255,255,255,0.94);
    }
    .sg-solar-sub {
        font-size: 13px;
        font-weight: 700;
        color: rgba(255,255,255,0.62);
        margin: 0 0 14px 0;
    }

    .sg-section-head {
        display:flex;
        align-items:center;
        justify-content:space-between;
        gap: 12px;
        margin: 2px 0 10px 0;
    }
    .sg-section-head .left {
        display:flex;
        align-items:center;
        gap: 10px;
        min-width: 0;
    }
    .sg-section-head .icon {
        width: 34px;
        height: 34px;
        border-radius: 12px;
        display:flex;
        align-items:center;
        justify-content:center;
        font-size: 16px;
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(192, 98, 255, 0.95) 100%);
        color: rgba(10, 10, 20, 0.95);
        box-shadow: 0 14px 26px rgba(0,0,0,0.26);
        flex: 0 0 auto;
    }
    .sg-section-head .title {
        font-size: 16px;
        font-weight: 900;
        color: rgba(255,255,255,0.92);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .sg-section-head .badges {
        display:flex;
        align-items:center;
        gap: 8px;
        flex-wrap: wrap;
        justify-content: flex-end;
    }

    .sg-tile {
        height: 92px;
        border-radius: var(--sg-box-radius);
        padding: 14px 14px;
        border: 1px solid rgba(255,255,255,0.10);
        background:
            radial-gradient(420px 140px at 10% 15%, rgba(155, 92, 255, 0.30), transparent 60%),
            linear-gradient(135deg, rgba(155, 92, 255, 0.14) 0%, rgba(87, 160, 255, 0.10) 55%, rgba(0,0,0,0) 100%),
            rgba(255, 255, 255, 0.028);
        box-shadow: 0 14px 38px rgba(0,0,0,0.30);
        display:flex;
        flex-direction:column;
        justify-content:space-between;
        gap: 8px;
    }
    .sg-tile .k {
        font-size: 12px;
        font-weight: 800;
        color: rgba(255,255,255,0.64);
        letter-spacing: 0.25px;
    }
    .sg-tile .v {
        display:flex;
        align-items:baseline;
        gap: 8px;
        color: rgba(255,255,255,0.95);
    }
    .sg-tile .num {
        font-size: 36px;
        font-weight: 950;
        line-height: 1.0;
    }
    .sg-tile .unit {
        font-size: 14px;
        font-weight: 900;
        color: rgba(255,255,255,0.68);
    }
    .sg-tile.compact .num { font-size: 30px; }

    .sg-inline-metric {
        display:flex;
        justify-content:space-between;
        align-items:baseline;
        gap: 12px;
        padding: 6px 0;
        border-top: 1px solid rgba(255,255,255,0.08);
    }
    .sg-inline-metric:first-of-type { border-top: none; }
    .sg-inline-metric .k { font-size: 12px; color: rgba(255,255,255,0.62); font-weight: 800; }
    .sg-inline-metric .v { font-size: 18px; color: rgba(255,255,255,0.92); font-weight: 950; }

    .sg-bar {
        height: 10px;
        border-radius: 999px;
        background: rgba(255,255,255,0.08);
        border: 1px solid rgba(255,255,255,0.10);
        overflow: hidden;
    }
    .sg-bar > div {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(87, 160, 255, 0.85) 70%, rgba(71, 212, 140, 0.85) 100%);
    }

    /* Consumption page (mock-like) */
    .sg-cons-filters {
        display:flex;
        gap: 12px;
        align-items: center;
        flex-wrap: wrap;
        margin-bottom: 10px;
    }
    .sg-cons-title {
        font-size: 34px;
        font-weight: 950;
        letter-spacing: -0.4px;
        margin: 0 0 2px 0;
        color: rgba(255,255,255,0.94);
    }
    .sg-cons-sub {
        font-size: 13px;
        font-weight: 700;
        color: rgba(255,255,255,0.62);
        margin: 0 0 14px 0;
    }
    .sg-kpi-list { display:flex; flex-direction:column; gap: 10px; }
    .sg-kpi-row {
        display:flex;
        align-items:center;
        justify-content:space-between;
        gap: 12px;
        padding: 10px 12px;
        border-radius: var(--sg-box-radius);
        border: 1px solid rgba(255,255,255,0.10);
        background: rgba(255,255,255,0.026);
    }
    .sg-kpi-left { display:flex; align-items:center; gap: 10px; min-width: 0; }
    .sg-kpi-badge {
        width: 28px;
        height: 28px;
        border-radius: 999px;
        display:flex;
        align-items:center;
        justify-content:center;
        font-size: 13px;
        font-weight: 950;
        color: rgba(10, 10, 20, 0.94);
        background: linear-gradient(90deg, rgba(155, 92, 255, 0.95), rgba(87, 160, 255, 0.90));
        box-shadow: 0 12px 22px rgba(0,0,0,0.30);
        flex: 0 0 auto;
    }
    .sg-kpi-label { font-size: 13px; font-weight: 850; color: rgba(255,255,255,0.80); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sg-kpi-value { font-size: 22px; font-weight: 950; color: rgba(255,255,255,0.96); }

    .sg-break-row {
        display:grid;
        grid-template-columns: 44px 1fr 120px;
        gap: 12px;
        align-items:center;
        padding: 10px 0;
        border-top: 1px solid rgba(255,255,255,0.08);
    }
    .sg-break-row:first-of-type { border-top: none; }
    .sg-break-name { font-size: 14px; font-weight: 900; color: rgba(255,255,255,0.92); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .sg-break-sub { font-size: 12px; font-weight: 800; color: rgba(255,255,255,0.62); margin-top: 2px; }
    .sg-break-val { text-align:right; font-size: 14px; font-weight: 950; color: rgba(255,255,255,0.92); }
    .sg-break-bar { height: 10px; border-radius: 999px; background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.10); overflow: hidden; margin-top: 8px; }
    .sg-break-bar > div { height: 100%; border-radius: 999px; background: linear-gradient(90deg, rgba(192, 98, 255, 0.95) 0%, rgba(87, 160, 255, 0.80) 100%); }

    .sg-ring {
        --p: 50;
        --c: rgba(192, 98, 255, 0.95);
        width: 40px;
        height: 40px;
        border-radius: 999px;
        background: conic-gradient(var(--c) calc(var(--p) * 1%), rgba(255,255,255,0.10) 0);
        display:flex;
        align-items:center;
        justify-content:center;
        position: relative;
        box-shadow: 0 14px 26px rgba(0,0,0,0.32);
    }
    .sg-ring:after {
        content: "";
        position: absolute;
        inset: 4px;
        border-radius: 999px;
        background: rgba(10, 10, 20, 0.55);
        border: 1px solid rgba(255,255,255,0.10);
        backdrop-filter: blur(4px);
    }
    .sg-ring span {
        position: relative;
        z-index: 1;
        font-size: 11px;
        font-weight: 950;
        color: rgba(255,255,255,0.92);
    }

    .sg-sources {
        display:flex;
        align-items:center;
        justify-content:space-between;
        gap: 14px;
    }
    .sg-battery {
        width: 260px;
        height: 86px;
        border-radius: 18px;
        border: 1px solid rgba(255,255,255,0.12);
        background: rgba(255,255,255,0.02);
        box-shadow: inset 0 0 0 1px rgba(0,0,0,0.20);
        padding: 14px 14px;
        position: relative;
        display:flex;
        align-items:center;
        gap: 8px;
    }
    .sg-battery:after {
        content: "";
        position: absolute;
        right: -8px;
        top: 34px;
        width: 12px;
        height: 18px;
        border-radius: 5px;
        background: rgba(255,255,255,0.18);
        border: 1px solid rgba(255,255,255,0.12);
    }
    .sg-battery .seg {
        flex: 1 1 auto;
        height: 100%;
        border-radius: 10px;
        background: rgba(255,255,255,0.06);
        border: 1px solid rgba(255,255,255,0.08);
    }
    .sg-battery .seg.on {
        background: linear-gradient(180deg, rgba(71, 212, 140, 0.95) 0%, rgba(155, 92, 255, 0.85) 100%);
        border-color: rgba(71, 212, 140, 0.35);
    }

</style>
""",
        unsafe_allow_html=True,
    )
def _backend_imports() -> None:
    """Make backend 'app.*' importable from Streamlit without relying on HTTP."""

    backend_dir = os.path.join(os.getcwd(), "backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)


_backend_imports()

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.core.security import hash_password, verify_password  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.device_service import (  # noqa: E402
    create_device,
    delete_device,
    get_device,
    list_devices,
    update_device,
)
from app.services.simulation_service import (  # noqa: E402
    aggregate_by_zone,
    autonomy_est_days,
    battery_sizing,
    house_totals,
    monthly_cost,
    monthly_yearly_energy,
    solar_production_wh_day,
    solar_sizing,
    weekly_series,
    smart_grid_status,
)
from app.services.zone_service import create_zone, delete_zone, get_zone, list_zones, update_zone  # noqa: E402
from app.services.settings_service import get_or_create_settings, update_settings  # noqa: E402


def _apply_soc_priority_policy(zones_status: list[dict], battery_soc_percent: float) -> list[dict]:
    """Apply a simple 5-band SOC policy to zone activation.

    Priority convention in this UI:
    - Priority 1 = highest (most critical)
    - Priority 5 = lowest

    Bands requested:
    - 100–80%: all zones ON
    - 80–60% : priority 5 OFF
    - 60–40% : priority 4 OFF
    - 40–20% : priority 3 OFF
    - 20–0%  : priority 2 OFF (=> only priority 1 ON)
    """

    soc = float(battery_soc_percent)
    if soc >= 80.0:
        allowed_max_priority = 5
    elif soc >= 60.0:
        allowed_max_priority = 4
    elif soc >= 40.0:
        allowed_max_priority = 3
    elif soc >= 20.0:
        allowed_max_priority = 2
    else:
        allowed_max_priority = 1

    out: list[dict] = []
    for item in zones_status:
        prio = int(item.get("priority", 5))
        is_active = bool(prio <= allowed_max_priority)
        new_item = dict(item)
        new_item["is_active"] = is_active
        out.append(new_item)
    return out


def _device_power_w(quantity: int, unit_power_w: float) -> float:
    return float(quantity) * float(unit_power_w)


def _device_energy_wh_day(quantity: int, unit_power_w: float, hours_per_day: float) -> float:
    return _device_power_w(quantity, unit_power_w) * float(hours_per_day)


def login_form() -> None:
    username: str = ""
    password: str = ""

    def _local_register(db) -> None:
        existing = db.scalar(select(User).where(User.username == username))
        if existing:
            st.error("Ce nom d’utilisateur existe déjà")
            return
        user = User(username=username, password_hash=hash_password(password))
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            st.error("Ce nom d’utilisateur existe déjà")
            return
        db.refresh(user)
        st.success("Compte créé. Cliquez maintenant sur Connexion.")

    def _local_login(db) -> None:
        user = db.scalar(select(User).where(User.username == username))
        if not user or not verify_password(password, user.password_hash):
            st.error("Nom d’utilisateur ou mot de passe incorrect")
            return
        st.session_state["user_id"] = int(user.id)
        st.session_state["username"] = user.username
        st.rerun()

    # IMPORTANT (Streamlit layout): style the Streamlit container (not a raw HTML wrapper)
    # so inputs/buttons are constrained to the card width (not full-screen).
    with st.container():
        st.markdown(
            """
<div class='sg-login-mode'></div>
<div class='sg-login-bg'></div>
<div class='sg-login-card-marker'></div>
<div class='sg-login-head'>
  <div class='sg-login-logo' aria-label='Smart Grid'>
    <svg viewBox='0 0 24 24' fill='none' xmlns='http://www.w3.org/2000/svg'>
      <path d='M13 2L4 14h7l-1 8 10-14h-7l0-6Z' fill='rgba(10,10,18,0.92)'/>
    </svg>
  </div>
  <div class='sg-login-title'>Smart Grid</div>
  <div class='sg-login-sub'>Accédez à votre tableau de bord</div>
</div>
<div class='sg-login-divider'></div>
""",
            unsafe_allow_html=True,
        )

        username = st.text_input(
            "Nom d’utilisateur",
            key="auth_username",
            placeholder="Nom d’utilisateur",
            label_visibility="collapsed",
        )
        password = st.text_input(
            "Mot de passe",
            type="password",
            key="auth_password",
            placeholder="Mot de passe",
            label_visibility="collapsed",
        )

        meta_left, meta_right = st.columns([1, 1])
        with meta_left:
            st.checkbox("Se souvenir de moi", value=True, key="auth_remember")
        with meta_right:
            st.markdown(
                "<div class='sg-login-forgot-wrap'><a class='sg-login-forgot' href='#'>Mot de passe oublié ?</a></div>",
                unsafe_allow_html=True,
            )

        if st.button("Connexion", type="primary", use_container_width=True, key="auth_login"):
            if not username or not password:
                st.error("Saisissez un nom d’utilisateur et un mot de passe")
            else:
                init_db()
                db = SessionLocal()
                try:
                    _local_login(db)
                finally:
                    db.close()

        st.markdown(
            "<div class='sg-login-footer'>Vous n’avez pas de compte ? Créez-en un</div>",
            unsafe_allow_html=True,
        )
        if st.button("Créer un compte", key="auth_signup"):
            if not username or not password:
                st.error("Saisissez un nom d’utilisateur et un mot de passe")
            else:
                init_db()
                db = SessionLocal()
                try:
                    _local_register(db)
                finally:
                    db.close()


def soc_gauge(soc: float) -> None:
    soc_gauge_compact(soc)


def soc_gauge_compact(
    soc: float,
    *,
    height_px: int = 200,
    progress_width: int = 14,
    pointer_length: str = "70%",
    pointer_width: int = 5,
    detail_font_size: int = 28,
    show_detail: bool = True,
) -> None:
    # Half-gauge similar to the design references.
    v = max(0.0, min(100.0, float(soc)))
    detail = (
        {
            "valueAnimation": True,
            "formatter": "{value}%",
            "color": "rgba(255,255,255,0.92)",
            "fontSize": int(detail_font_size),
            "fontWeight": "bolder",
            "offsetCenter": [0, "20%"],
            "textShadowColor": "rgba(0,0,0,0.35)",
            "textShadowBlur": 12,
        }
        if bool(show_detail)
        else {"show": False}
    )

    option = {
        "backgroundColor": "transparent",
        "series": [
            {
                "type": "gauge",
                "startAngle": 210,
                "endAngle": -30,
                "min": 0,
                "max": 100,
                "splitNumber": 5,
                "progress": {"show": True, "width": int(progress_width), "roundCap": True, "clip": True},
                "axisLine": {
                    "lineStyle": {
                        "width": int(progress_width),
                        "roundCap": True,
                        "shadowBlur": 18,
                        "shadowColor": "rgba(0,0,0,0.35)",
                        "color": [
                            [0.25, "#ff4d6d"],
                            [0.55, "#ffb85a"],
                            [0.80, "#47d48c"],
                            [1.00, "#9b5cff"],
                        ],
                    }
                },
                "axisTick": {"show": True, "distance": -22, "splitNumber": 4, "lineStyle": {"color": "rgba(255,255,255,0.25)", "width": 1}},
                "splitLine": {"show": True, "distance": -26, "length": 10, "lineStyle": {"color": "rgba(255,255,255,0.35)", "width": 2}},
                "axisLabel": {"show": False},
                # Aiguille (needle)
                "pointer": {"show": True, "length": str(pointer_length), "width": int(pointer_width)},
                "anchor": {
                    "show": True,
                    "size": 10,
                    "showAbove": True,
                    "itemStyle": {"color": "rgba(242,244,255,0.96)", "shadowBlur": 12, "shadowColor": "rgba(0,0,0,0.35)"},
                },
                "itemStyle": {"color": "rgba(242,244,255,0.96)", "shadowBlur": 10, "shadowColor": "rgba(0,0,0,0.35)"},
                "title": {"show": False},
                "detail": detail,
                "data": [{"value": round(v, 1)}],
            }
        ],
    }
    # NOTE: Some Streamlit component versions can keep stale ECharts state.
    # Using a value-dependent key forces a clean re-mount when SOC changes.
    st_echarts(
        options=option,
        height=f"{int(height_px)}px",
        key=f"soc_gauge_{int(height_px)}_{int(bool(show_detail))}_{int(round(v))}",
    )


def percent_gauge(percent: float, *, height_px: int = 160) -> None:
    # Needle gauge for percentage (requested).
    v = max(0.0, min(100.0, float(percent)))
    option = {
        "backgroundColor": "transparent",
        "series": [
            {
                "type": "gauge",
                "startAngle": 210,
                "endAngle": -30,
                "min": 0,
                "max": 100,
                "splitNumber": 5,
                "progress": {"show": True, "width": 10, "roundCap": True, "clip": True},
                "axisLine": {
                    "lineStyle": {
                        "width": 10,
                        "roundCap": True,
                        "shadowBlur": 16,
                        "shadowColor": "rgba(0,0,0,0.35)",
                        "color": [
                            [0.25, "#ff4d6d"],
                            [0.55, "#ffb85a"],
                            [0.80, "#47d48c"],
                            [1.00, "#9b5cff"],
                        ],
                    }
                },
                "pointer": {"show": True, "length": "74%", "width": 4},
                "anchor": {
                    "show": True,
                    "size": 9,
                    "showAbove": True,
                    "itemStyle": {"color": "rgba(242,244,255,0.96)", "shadowBlur": 12, "shadowColor": "rgba(0,0,0,0.35)"},
                },
                "itemStyle": {"color": "rgba(242,244,255,0.96)", "shadowBlur": 10, "shadowColor": "rgba(0,0,0,0.35)"},
                "axisTick": {"show": True, "distance": -18, "splitNumber": 4, "lineStyle": {"color": "rgba(255,255,255,0.22)", "width": 1}},
                "splitLine": {"show": True, "distance": -22, "length": 8, "lineStyle": {"color": "rgba(255,255,255,0.30)", "width": 2}},
                "axisLabel": {"show": False},
                "title": {"show": False},
                "detail": {
                    "valueAnimation": True,
                    "formatter": "{value}%",
                    "color": "rgba(255,255,255,0.92)",
                    "fontSize": 22,
                    "fontWeight": "bolder",
                    "offsetCenter": [0, "25%"],
                    "textShadowColor": "rgba(0,0,0,0.35)",
                    "textShadowBlur": 10,
                },
                "data": [{"value": round(v, 1)}],
            }
        ],
    }
    # Same rationale as soc_gauge(): ensure the gauge refreshes on value changes.
    st_echarts(
        options=option,
        height=f"{height_px}px",
        key=f"pct_gauge_{int(height_px)}_{int(round(v))}",
    )


def _maybe_show_low_soc_alert(soc_percent: float) -> None:
    """Show a one-time alert when SOC drops below 20%.

    UI-only: does not modify any calculations.
    Resets automatically once SOC goes back >= 20%.
    """

    v = float(soc_percent)
    if v >= 20.0:
        st.session_state.pop("_low_soc_alert_shown", None)
        return

    if st.session_state.get("_low_soc_alert_shown"):
        return

    st.session_state["_low_soc_alert_shown"] = True

    msg = "Attention: batterie inférieure à 20%"
    if hasattr(st, "dialog"):

        @st.dialog("⚠️ Alerte batterie")
        def _dlg_low_soc() -> None:
            st.markdown("### Attention")
            st.write(msg)
            st.write(f"Niveau actuel: {v:.0f}%")
            if st.button("OK", type="primary", key="low_soc_ok"):
                st.rerun()

        _dlg_low_soc()
    else:
        st.warning(f"⚠️ {msg}")


def _init_settings_defaults() -> None:
    # Centralize settings so the UI doesn't feel duplicated.
    defaults = {
        "set_price_eur_kwh": 0.20,
        "set_sun_hours": 5.0,
        "set_k_loss": 0.75,
        "set_panel_type": "Monocristallin",
        "set_panel_power_w": 400.0,
        "set_panels_installed": 2,
        "set_battery_type": "LiFePO4",
        "set_battery_voltage_v": 12.0,
        "set_battery_capacity_ah": 200.0,
        "set_batteries_installed": 2,
        "set_dod": 0.8,
        "set_efficiency": 0.9,
        "set_battery_soc": 80,
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


def _settings_signature() -> tuple:
    return (
        float(st.session_state.get("set_price_eur_kwh", 0.0)),
        float(st.session_state.get("set_sun_hours", 0.0)),
        float(st.session_state.get("set_k_loss", 0.0)),
        str(st.session_state.get("set_panel_type", "")),
        float(st.session_state.get("set_panel_power_w", 0.0)),
        int(st.session_state.get("set_panels_installed", 0)),
        str(st.session_state.get("set_battery_type", "")),
        float(st.session_state.get("set_battery_voltage_v", 0.0)),
        float(st.session_state.get("set_battery_capacity_ah", 0.0)),
        int(st.session_state.get("set_batteries_installed", 0)),
        float(st.session_state.get("set_dod", 0.0)),
        float(st.session_state.get("set_efficiency", 0.0)),
        int(st.session_state.get("set_battery_soc", 0)),
    )


def _load_settings_from_db(user_id: int) -> None:
    # Load once per session (browser refresh creates a new session -> loads again).
    if st.session_state.get("settings_loaded_user_id") == int(user_id):
        return

    init_db()
    db = SessionLocal()
    try:
        s = get_or_create_settings(db, int(user_id))
    finally:
        db.close()

    st.session_state["set_price_eur_kwh"] = float(s.price_eur_kwh)
    st.session_state["set_sun_hours"] = float(s.sun_hours)
    st.session_state["set_k_loss"] = float(s.k_loss)

    st.session_state["set_panel_type"] = str(s.panel_type)
    st.session_state["set_panel_power_w"] = float(s.panel_power_w)
    st.session_state["set_panels_installed"] = int(s.panels_installed)

    st.session_state["set_battery_type"] = str(s.battery_type)
    st.session_state["set_battery_voltage_v"] = float(s.battery_voltage_v)
    st.session_state["set_battery_capacity_ah"] = float(s.battery_capacity_ah)
    st.session_state["set_batteries_installed"] = int(s.batteries_installed)
    st.session_state["set_dod"] = float(s.dod)
    st.session_state["set_efficiency"] = float(s.efficiency)
    st.session_state["set_battery_soc"] = int(s.battery_soc_percent)

    # Ensure all page-specific SOC sliders re-sync to the persisted value.
    st.session_state["_soc_version"] = int(st.session_state.get("_soc_version", 0)) + 1

    st.session_state["settings_loaded_user_id"] = int(user_id)
    st.session_state["settings_last_saved_sig"] = _settings_signature()


def _persist_settings_to_db(user_id: int) -> None:
    # Persist on change to survive refresh/restart.
    sig = _settings_signature()
    if st.session_state.get("settings_last_saved_sig") == sig:
        return

    init_db()
    db = SessionLocal()
    try:
        update_settings(
            db,
            int(user_id),
            price_eur_kwh=float(st.session_state["set_price_eur_kwh"]),
            sun_hours=float(st.session_state["set_sun_hours"]),
            k_loss=float(st.session_state["set_k_loss"]),
            panel_type=str(st.session_state["set_panel_type"]),
            panel_power_w=float(st.session_state["set_panel_power_w"]),
            panels_installed=int(st.session_state["set_panels_installed"]),
            battery_type=str(st.session_state["set_battery_type"]),
            battery_voltage_v=float(st.session_state["set_battery_voltage_v"]),
            battery_capacity_ah=float(st.session_state["set_battery_capacity_ah"]),
            batteries_installed=int(st.session_state["set_batteries_installed"]),
            dod=float(st.session_state["set_dod"]),
            efficiency=float(st.session_state["set_efficiency"]),
            battery_soc_percent=int(st.session_state["set_battery_soc"]),
        )
    finally:
        db.close()

    st.session_state["settings_last_saved_sig"] = sig


def _force_persist_settings_to_db(user_id: int) -> None:
    # Used by explicit "Save" actions and callbacks to guarantee DB sync.
    st.session_state.pop("settings_last_saved_sig", None)
    _persist_settings_to_db(int(user_id))


def _on_settings_widget_change() -> None:
    user_id = st.session_state.get("user_id")
    if not user_id:
        return
    _force_persist_settings_to_db(int(user_id))


def _sync_soc_from_widget(widget_key: str) -> None:
    """Sync SOC from a page-specific widget key into the persisted master key.

    Using the same Streamlit widget key across multiple pages can cause state
    clobbering on navigation in some setups. This keeps `set_battery_soc` stable.
    """

    new_soc = int(st.session_state.get(widget_key, st.session_state.get("set_battery_soc", 0)))
    st.session_state["set_battery_soc"] = int(max(0, min(100, new_soc)))
    st.session_state["_soc_version"] = int(st.session_state.get("_soc_version", 0)) + 1
    st.session_state[f"_soc_widget_version_{widget_key}"] = int(st.session_state["_soc_version"])
    _on_settings_widget_change()


def _sync_int_setting_from_widget(master_key: str, widget_key: str, *, min_value: int, max_value: int) -> None:
    new_val = int(st.session_state.get(widget_key, st.session_state.get(master_key, min_value)))
    new_val = int(max(int(min_value), min(int(max_value), new_val)))
    st.session_state[master_key] = new_val
    version_key = f"_ver_{master_key}"
    st.session_state[version_key] = int(st.session_state.get(version_key, 0)) + 1
    st.session_state[f"_wver_{widget_key}"] = int(st.session_state[version_key])
    _on_settings_widget_change()


def int_setting_slider(
    *,
    master_key: str,
    widget_key: str,
    label: str,
    min_value: int,
    max_value: int,
    label_visibility: str = "visible",
) -> None:
    """Integer slider with page-specific widget key synced into a master setting key."""

    version_key = f"_ver_{master_key}"
    st.session_state.setdefault(version_key, 0)
    master_ver = int(st.session_state.get(version_key, 0))
    widget_ver_key = f"_wver_{widget_key}"

    if widget_key not in st.session_state or st.session_state.get(widget_ver_key) != master_ver:
        st.session_state[widget_key] = int(st.session_state.get(master_key, min_value))
        st.session_state[widget_ver_key] = master_ver

    st.slider(
        label,
        min_value=int(min_value),
        max_value=int(max_value),
        key=widget_key,
        on_change=_sync_int_setting_from_widget,
        args=(str(master_key), str(widget_key)),
        kwargs={"min_value": int(min_value), "max_value": int(max_value)},
        label_visibility=label_visibility,
    )


def soc_slider(*, widget_key: str, label_visibility: str = "visible") -> None:
    """Render a SOC slider that persists across page navigation."""

    st.session_state.setdefault("_soc_version", 0)
    master_ver = int(st.session_state.get("_soc_version", 0))
    widget_ver_key = f"_soc_widget_version_{widget_key}"
    # Widgets may get de-mounted between pages; if the widget key is missing,
    # Streamlit can recreate it with the default (min_value=0). Always hydrate.
    if widget_key not in st.session_state or st.session_state.get(widget_ver_key) != master_ver:
        st.session_state[widget_key] = int(st.session_state.get("set_battery_soc", 80))
        st.session_state[widget_ver_key] = master_ver

    st.slider(
        "SOC batterie (%)",
        min_value=0,
        max_value=100,
        key=widget_key,
        on_change=_sync_soc_from_widget,
        args=(str(widget_key),),
        label_visibility=label_visibility,
    )
def card(title: str, lines: list[tuple[str, str]], *, class_name: str | None = None) -> None:
    metrics = "".join(
        [
            f"<div class='sg-metric'><div class='k'>{k}</div><div class='v'>{v}</div></div>"
            for k, v in lines
        ]
    )
    extra = f" {class_name}" if class_name else ""
    st.markdown(f"<div class='sg-card{extra}'><h3>{title}</h3>{metrics}</div>", unsafe_allow_html=True)


def stat_card(
    title: str,
    value: float,
    unit: str,
    subtitle: str | None = None,
    *,
    icon: str | None = None,
    class_name: str | None = None,
) -> None:
    sub = f"<div class='sub'>{subtitle}</div>" if subtitle else ""
    icon_html = f"<div class='icon'>{icon}</div>" if icon else ""
    extra_class = f" {class_name}" if class_name else ""
    st.markdown(
        f"""
<div class='sg-card sg-stat{extra_class}'>
    <div class='head'>
        <div class='left'>
            {icon_html}
            <h3>{title}</h3>
        </div>
    </div>
    <div class='big'>
        <div class='num'>{value}</div>
        <div class='unit'>{unit}</div>
    </div>
    {sub}
</div>
""",
        unsafe_allow_html=True,
    )


def stat_card_inner(
    title: str,
    value: float,
    unit: str,
    subtitle: str | None = None,
    *,
    icon: str | None = None,
) -> None:
    """Same visual content as stat_card(), but without the outer sg-card wrapper.

    Useful when the parent container already provides the card background.
    """

    sub = f"<div class='sub'>{subtitle}</div>" if subtitle else ""
    icon_html = f"<div class='icon'>{icon}</div>" if icon else ""
    st.markdown(
        f"""
<div class='sg-stat'>
    <div class='head'>
        <div class='left'>
            {icon_html}
            <h3>{title}</h3>
        </div>
    </div>
    <div class='big'>
        <div class='num'>{value}</div>
        <div class='unit'>{unit}</div>
    </div>
    {sub}
</div>
""",
        unsafe_allow_html=True,
    )


def _priority_pill_class(priority: int) -> str:
    # 1 is highest priority; show higher urgency as red.
    p = int(priority)
    if p <= 1:
        return "prio-high"
    if p <= 3:
        return "prio-med"
    return "prio-low"


def _ring_html(percent: float, *, color: str = "rgba(192, 98, 255, 0.95)") -> str:
    p = float(max(0.0, min(100.0, float(percent))))
    return f"<div class='sg-ring' style='--p:{p:.2f};--c:{color}'><span>{int(round(p))}%</span></div>"


def _break_row_html(name: str, *, percent: float, value_right: str, subtitle: str | None = None) -> str:
    safe_name = html.escape(str(name))
    sub = f"<div class='sg-break-sub'>{html.escape(str(subtitle))}</div>" if subtitle else ""
    p = float(max(0.0, min(100.0, float(percent))))
    bar = f"<div class='sg-break-bar'><div style='width:{p:.2f}%'></div></div>"
    return (
        "<div class='sg-break-row'>"
        f"  {_ring_html(p)}"
        "  <div>"
        f"    <div class='sg-break-name'>{safe_name}</div>"
        f"    {sub}"
        f"    {bar}"
        "  </div>"
        f"  <div class='sg-break-val'>{html.escape(str(value_right))}</div>"
        "</div>"
    )


def zone_card(name: str, power_w: float, energy_wh: float, is_active: bool, priority: int | None = None) -> None:
    pill = "ok" if is_active else "bad"
    pill_text = "ACTIF" if is_active else "HORS LIGNE"
    prio_html = ""
    if priority is not None:
        prio_html = f"<span class='sg-pill {_priority_pill_class(int(priority))}'>Priorité {int(priority)}</span>"

    st.markdown(
        f"""
<div class='sg-card sg-zone-card'>
    <div class='sg-zone-head'>
        <div class='sg-zone-title'>
            <h3>{name}</h3>
            {prio_html}
        </div>
        <span class='sg-pill {pill}'>{pill_text}</span>
    </div>
    <div class='sg-metric'><div class='k'>Puissance</div><div class='v'>{power_w:.0f} W</div></div>
    <div class='sg-metric'><div class='k'>Énergie</div><div class='v'>{energy_wh/1000:.2f} kWh/j</div></div>
</div>
""",
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title=f"{APP_NAME} — Simulateur",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_css()
    _init_settings_defaults()

    # --- Login gate: never show sidebar on the login screen ---
    user_id = st.session_state.get("user_id")
    if not user_id:
        st.markdown(
            """
<style>
    /* Hide sidebar + its controls on login */
    section[data-testid="stSidebar"],
    *[data-testid="stSidebar"],
    div[data-testid="collapsedControl"],
    div[data-testid="stSidebarCollapsedControl"],
    button[aria-label="Open sidebar"],
    button[title="Open sidebar"] {
        display: none !important;
        visibility: hidden !important;
    }

    /* Fullscreen center layout */
    section.main > div.block-container {
        max-width: 100% !important;
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        min-height: 100vh;
        display: flex;
        align-items: center;
        justify-content: center;
        position: relative;
        z-index: 1;
    }

    /* Ensure the login background sits behind */
    section.main { position: relative; z-index: 1; }
</style>
            """,
            unsafe_allow_html=True,
        )

                # Tag the main vertical block as our card container (Streamlit widgets can't be nested in raw HTML).
        components.html(
            """
<script>
(function () {
  const parentDoc = window.parent && window.parent.document ? window.parent.document : document;
  let tries = 0;
  const maxTries = 30;
  const timer = setInterval(() => {
    tries += 1;
    const marker = parentDoc.querySelector('.sg-login-mode');
    if (!marker) {
      if (tries >= maxTries) clearInterval(timer);
      return;
    }
        const root = parentDoc.querySelector('section.main div.block-container > div[data-testid="stVerticalBlock"]');
        if (root) {
            root.classList.add('sg-login-card');
            clearInterval(timer);
        }
    if (tries >= maxTries) clearInterval(timer);
  }, 120);
})();
</script>
            """,
            height=0,
        )

        login_form()
        return

    with st.sidebar:
        st.markdown(
            "<div class='sg-side-head'><div class='sg-side-logo'>✓</div><div class='sg-side-title'>Smart Grid</div></div>",
            unsafe_allow_html=True,
        )

        options = [
            "Tableau de bord",
            "Zones",
            "Appareils",
            "Consommation",
            "Solaire & Batterie",
            "Paramètres",
        ]
        icons = ["speedometer2", "geo-alt", "cpu", "bar-chart", "sun", "gear"]

        # Navigation programmatique (évite le double-clic et l'exception Streamlit)
        target = st.session_state.pop("nav_target", None)
        if target in options:
            st.session_state["nav_menu"] = target

        selected = option_menu(
            menu_title=None,
            options=options,
            icons=icons,
            default_index=0,
            key="nav_menu",
            styles={
                "container": {"padding": "0!important"},
                "icon": {"font-size": "16px"},
                "nav-link": {"font-size": "14px", "text-align": "left", "margin": "0px"},
                "nav-link-selected": {"background-color": "rgba(155, 92, 255, 0.30)"},
            },
        )

        # Push bottom content to the bottom (mock-like)
        st.markdown("<div class='sg-side-spacer'></div>", unsafe_allow_html=True)

        # Sidebar bottom (admin/user + report)
        if st.session_state.get("user_id"):
            st.markdown("<div class='sg-side-bottom'>", unsafe_allow_html=True)

            username = str(st.session_state.get("username", "Administrateur"))
            st.markdown(
                "<div class='sg-side-user'>"
                "  <div class='left'>"
                "    <div style='width:28px;height:28px;border-radius:999px;display:flex;align-items:center;justify-content:center;"
                "         background:rgba(155, 92, 255, 0.16);border:1px solid rgba(155, 92, 255, 0.22);'>🧑</div>"
                f"    <div class='name'>{html.escape(username)}</div>"
                "  </div>"
                "  <div class='status'>Administrateur</div>"
                "</div>",
                unsafe_allow_html=True,
            )

            # (Optional) logout as a secondary action
            if st.button("Déconnexion", use_container_width=True, key="sidebar_logout"):
                st.session_state.pop("user_id", None)
                st.session_state.pop("username", None)
                st.rerun()

            # Build a simple CSV export of current data
            init_db()
            db = SessionLocal()
            try:
                zlist = list_zones(db, int(st.session_state["user_id"]))
                dlist = list_devices(db, int(st.session_state["user_id"]))
            finally:
                db.close()

            import io
            import csv

            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["Rapport énergétique", "—", "—"])
            w.writerow(["Date", "", ""])
            w.writerow(["Utilisateur", st.session_state.get("username", ""), ""])
            w.writerow([])
            w.writerow(["Zones", "Priorité", ""])
            for z in zlist:
                w.writerow([z.name, int(z.priority), ""])
            w.writerow([])
            w.writerow(["Appareils", "Zone", "Énergie (kWh/j)"])
            zone_name_by_id = {int(z.id): z.name for z in zlist}
            for d in dlist:
                e_kwh_day = _device_energy_wh_day(int(d.quantity), float(d.unit_power_w), float(d.hours_per_day)) / 1000.0
                w.writerow([d.name, zone_name_by_id.get(int(d.zone_id), ""), f"{e_kwh_day:.3f}"])

            st.markdown("<div class='sg-side-report-card'>", unsafe_allow_html=True)
            st.markdown("<div class='sg-side-report-title'>Rapport énergétique</div>", unsafe_allow_html=True)
            st.download_button(
                "Télécharger  ⬇",
                data=buf.getvalue().encode("utf-8"),
                file_name="rapport_energie.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

            st.markdown("</div>", unsafe_allow_html=True)

    # Load persisted settings for this user (fixes reset-on-refresh).
    _load_settings_from_db(int(user_id))

    payload = {
        "electricity_price_per_kwh": float(st.session_state["set_price_eur_kwh"]),
        # NOTE: Historically this app stored daily irradiation as `sun_hours` (Peak Sun Hours).
        # For the OFFICIAL sizing formulas, this value is treated as Irradiation in kWh/m²/day.
        "irradiation_kwh_m2_day": float(st.session_state["set_sun_hours"]),
        "k_loss": float(st.session_state["set_k_loss"]),
        "panel_power_w": float(st.session_state["set_panel_power_w"]),
        "panels_installed": int(st.session_state["set_panels_installed"]),
        "battery_type": str(st.session_state["set_battery_type"]),
        "battery_voltage_v": float(st.session_state["set_battery_voltage_v"]),
        "single_battery_capacity_ah": float(st.session_state["set_battery_capacity_ah"]),
        "batteries_installed": int(st.session_state["set_batteries_installed"]),
        "dod": float(st.session_state["set_dod"]),
        "battery_efficiency": float(st.session_state["set_efficiency"]),
        "battery_soc_percent": float(st.session_state["set_battery_soc"]),
        # Derived for sizing only (how many days you want the system to cover)
        "autonomy_days": 1.0,
    }

    # Persist settings if the user changed them via sliders/forms.
    _persist_settings_to_db(int(user_id))

    init_db()
    db = SessionLocal()
    try:
        zones_agg = aggregate_by_zone(db, int(user_id))
        p_total, e_total = house_totals(zones_agg)
        e_month, e_year = monthly_yearly_energy(e_total)
        cost_month = monthly_cost(e_month, payload["electricity_price_per_kwh"])

        # Recommended solar sizing based on current load
        e_p, p_c_req, n_panels_req = solar_sizing(
            e_total,
            payload["panel_power_w"],
            k_loss=payload["k_loss"],
            irradiation_kwh_m2_day=payload["irradiation_kwh_m2_day"],
        )
        cap_ah, n_batt = battery_sizing(
            e_total_wh_day=e_total,
            autonomy_days=payload["autonomy_days"],
            dod=payload["dod"],
            efficiency=payload["battery_efficiency"],
            voltage_v=payload["battery_voltage_v"],
            single_battery_capacity_ah=payload["single_battery_capacity_ah"],
        )

        # Installed PV based on user settings (more professional UX)
        p_c_inst = float(payload["panels_installed"]) * float(payload["panel_power_w"])
        solar_prod = solar_production_wh_day(p_c_inst, irradiation_kwh_m2_day=payload["irradiation_kwh_m2_day"])
        # Autonomy remaining should be based on what is *installed* (batteries + current SOC),
        # not on the *required* sizing (which would always mirror the requested autonomy_days).
        installed_ah_for_autonomy = float(payload["batteries_installed"]) * float(payload["single_battery_capacity_ah"])
        usable_wh_total_for_autonomy = (
            installed_ah_for_autonomy
            * float(payload["battery_voltage_v"])
            * float(payload["dod"])
            * float(payload["battery_efficiency"])
        )
        energy_left_wh_for_autonomy = usable_wh_total_for_autonomy * (float(payload["battery_soc_percent"]) / 100.0)
        autonomy_left_days = float(energy_left_wh_for_autonomy / float(e_total)) if float(e_total) > 0 else 0.0

        summary = {
            "battery_soc_percent": float(payload["battery_soc_percent"]),
            "p_total_w": float(p_total),
            "e_total_wh_day": float(e_total),
            "e_month_wh": float(e_month),
            "e_year_wh": float(e_year),
            "cost_month": float(cost_month),
            "e_p_wh_day": float(e_p),
            "p_c_required_w": float(p_c_req),
            "n_panels_required": float(n_panels_req),
            "p_c_installed_w": float(p_c_inst),
            "n_panels_installed": float(payload["panels_installed"]),
            "battery_capacity_ah_required": float(cap_ah),
            "n_batteries_required": float(n_batt),
            "n_batteries_installed": float(payload["batteries_installed"]),
            "solar_production_wh_day": float(solar_prod),
            "autonomy_days_est": float(autonomy_left_days),
            "weekly": weekly_series(e_total),
            "zones": _apply_soc_priority_policy(
                smart_grid_status(zones_agg, float(payload["battery_soc_percent"])),
                float(payload["battery_soc_percent"]),
            ),
        }

        zones = [{"id": z.id, "name": z.name, "priority": z.priority} for z in list_zones(db, int(user_id))]
    finally:
        db.close()

    weekly_total_kwh = float(sum(summary["weekly"]["e_wh"]) / 1000.0)
    solar_day_kwh = float(summary["solar_production_wh_day"] / 1000.0)
    solar_week_kwh = solar_day_kwh * 7.0
    solar_savings_kwh = float(min(weekly_total_kwh, solar_week_kwh))
    installed_ah = float(summary["n_batteries_installed"]) * float(payload["single_battery_capacity_ah"])
    usable_wh_total = installed_ah * float(payload["battery_voltage_v"]) * float(payload["dod"])
    usable_wh_total *= float(payload["battery_efficiency"])
    energy_left_kwh = float(max(0.0, usable_wh_total * (float(payload["battery_soc_percent"]) / 100.0) / 1000.0))
    # Couverture solaire utile (semaine) = économies solaires / conso semaine
    solar_coverage_percent = float((solar_savings_kwh / weekly_total_kwh) * 100.0) if weekly_total_kwh > 0 else 0.0

    _maybe_show_low_soc_alert(float(summary["battery_soc_percent"]))

    if selected == "Tableau de bord":
        st.markdown("# Tableau de bord")
        st.markdown("<div class='sg-hero-sep'></div>", unsafe_allow_html=True)

        # Wider first two cards so French titles fit comfortably.
        c1, c2, c3 = st.columns([1.6, 1.3, 2.1], gap="large")

        hero_card_css = """
            :root {
                --sg-border: rgba(255, 255, 255, 0.12);
                --sg-box-radius: 18px;
            }
            html, body { height: 100%; }
            body {
                margin: 0;
                background: transparent;
                font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Arial;
            }

            .card {
                height: 290px;
                border-radius: var(--sg-box-radius);
                padding: 22px 24px;
                background:
                    radial-gradient(900px 220px at 20% 0%, rgba(155, 92, 255, 0.28), rgba(0,0,0,0) 55%),
                    radial-gradient(700px 240px at 95% 20%, rgba(87, 160, 255, 0.16), rgba(0,0,0,0) 55%),
                    linear-gradient(160deg, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0.018) 45%, rgba(0,0,0,0) 100%),
                    rgba(255, 255, 255, 0.032);
                border: 1px solid var(--sg-border);
                box-shadow: 0 18px 46px rgba(0,0,0,0.40);
                position: relative;
                overflow: hidden;
            }
            .card:before {
                content: "";
                position: absolute;
                inset: -2px;
                border-radius: calc(var(--sg-box-radius) + 2px);
                background: linear-gradient(90deg, rgba(155,92,255,0.55), rgba(87,160,255,0.40), rgba(192,98,255,0.55));
                filter: blur(12px);
                opacity: 0.38;
                pointer-events: none;
            }
            .card:after {
                content: "";
                position: absolute;
                inset: 0;
                border-radius: var(--sg-box-radius);
                background: radial-gradient(900px 360px at 10% 10%, rgba(255,255,255,0.06), rgba(0,0,0,0) 60%);
                pointer-events: none;
                opacity: 0.6;
            }
            .head {
                position: relative;
                z-index: 1;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 14px;
            }
            .left {
                display: flex;
                align-items: center;
                gap: 14px;
                min-width: 0;
            }
            .icon {
                width: 52px;
                height: 52px;
                border-radius: 18px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 22px;
                background: linear-gradient(90deg, rgba(155, 92, 255, 0.95) 0%, rgba(87, 160, 255, 0.90) 100%);
                color: rgba(10, 10, 20, 0.95);
                box-shadow: 0 18px 30px rgba(0,0,0,0.30);
                flex: 0 0 auto;
            }
            .title {
                margin: 0;
                font-size: 22px;
                font-weight: 950;
                letter-spacing: -0.2px;
                color: rgba(255,255,255,0.94);
                line-height: 1.1;
                white-space: normal;
                overflow: hidden;
                display: -webkit-box;
                -webkit-box-orient: vertical;
                -webkit-line-clamp: 2;
            }
            .pill {
                position: relative;
                z-index: 1;
                display: inline-flex;
                align-items: center;
                padding: 6px 10px;
                border-radius: 999px;
                font-size: 12px;
                font-weight: 900;
                color: rgba(200, 255, 235, 0.96);
                background: rgba(71, 212, 140, 0.14);
                border: 1px solid rgba(71, 212, 140, 0.30);
                box-shadow: 0 14px 26px rgba(0,0,0,0.18);
                flex: 0 0 auto;
            }
            .body {
                position: relative;
                z-index: 1;
                margin-top: 18px;
            }
            .big {
                display: flex;
                align-items: baseline;
                gap: 10px;
            }
            .big .num {
                font-size: 56px;
                font-weight: 950;
                letter-spacing: -0.6px;
                color: rgba(255,255,255,0.96);
                line-height: 1.0;
            }
            .big .unit {
                font-size: 18px;
                font-weight: 900;
                color: rgba(255,255,255,0.75);
            }
            .sub {
                margin-top: 10px;
                font-size: 14px;
                font-weight: 700;
                color: rgba(255,255,255,0.70);
            }
            .split {
                display: grid;
                grid-template-columns: 1fr 1px 1fr;
                gap: 26px;
                align-items: start;
                margin-top: 24px;
            }
            .vline {
                width: 1px;
                height: 128px;
                background: rgba(255,255,255,0.10);
                margin-top: 6px;
            }
            .mini {
                margin-top: 14px;
                font-size: 16px;
                font-weight: 800;
                color: rgba(255,255,255,0.72);
            }
        """

        with c1:
            soc_now = float(summary["battery_soc_percent"])
            v = max(0.0, min(100.0, float(soc_now)))
            battery_card_html = f"""<!doctype html>
<html>
    <head>
        <meta charset='utf-8' />
        <meta name='viewport' content='width=device-width, initial-scale=1' />
        <style>
            {hero_card_css}
            #chart {{ height: 205px; width: 100%; margin-top: 16px; }}
        </style>
    </head>
    <body>
        <div class='card'>
            <div class='head'>
                <div class='left'>
                    <div class='icon'>🔋</div>
                    <div class='title'>Niveau de batterie</div>
                </div>
            </div>
            <div id='chart'></div>
        </div>

        <script src='https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js'></script>
        <script>
            const el = document.getElementById('chart');
            const chart = echarts.init(el, null, {{renderer: 'canvas'}});
            const option = {{
                backgroundColor: 'transparent',
                series: [{{
                    type: 'gauge',
                    startAngle: 210,
                    endAngle: -30,
                    min: 0,
                    max: 100,
                    splitNumber: 5,
                    progress: {{ show: true, width: 16, roundCap: true, clip: true }},
                    axisLine: {{
                        lineStyle: {{
                            width: 16,
                            roundCap: true,
                            shadowBlur: 18,
                            shadowColor: 'rgba(0,0,0,0.35)',
                            color: [
                                [0.25, '#ff4d6d'],
                                [0.55, '#ffb85a'],
                                [0.80, '#47d48c'],
                                [1.00, '#9b5cff']
                            ]
                        }}
                    }},
                    axisTick: {{ show: true, distance: -22, splitNumber: 4, lineStyle: {{ color: 'rgba(255,255,255,0.25)', width: 1 }} }},
                    splitLine: {{ show: true, distance: -26, length: 10, lineStyle: {{ color: 'rgba(255,255,255,0.35)', width: 2 }} }},
                    axisLabel: {{ show: false }},
                    pointer: {{ show: true, length: '72%', width: 5 }},
                    anchor: {{ show: true, size: 10, showAbove: true, itemStyle: {{ color: 'rgba(242,244,255,0.96)', shadowBlur: 12, shadowColor: 'rgba(0,0,0,0.35)' }} }},
                    itemStyle: {{ color: 'rgba(242,244,255,0.96)', shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.35)' }},
                    title: {{ show: false }},
                    detail: {{
                        valueAnimation: true,
                        formatter: '{{value}}%',
                        color: 'rgba(255,255,255,0.92)',
                        fontSize: 46,
                        fontWeight: 'bolder',
                        offsetCenter: [0, '20%'],
                        textShadowColor: 'rgba(0,0,0,0.35)',
                        textShadowBlur: 12
                    }},
                    data: [{{ value: {v:.1f} }}]
                }}]
            }};
            chart.setOption(option);
            window.addEventListener('resize', () => chart.resize());
        </script>
    </body>
</html>"""
            components.html(battery_card_html, height=300, scrolling=False)

        with c2:
            solar_kw = round(float(summary["p_c_installed_w"]) / 1000.0, 1)
            solar_kwh_day = float(summary["solar_production_wh_day"]) / 1000.0
            solar_card_html = f"""<!doctype html>
<html>
    <head>
        <meta charset='utf-8' />
        <meta name='viewport' content='width=device-width, initial-scale=1' />
        <style>
            {hero_card_css}
            .body {{ margin-top: 34px; }}
        </style>
    </head>
    <body>
        <div class='card'>
            <div class='head'>
                <div class='left'>
                    <div class='icon'>☀️</div>
                    <div class='title'>Sortie solaire</div>
                </div>
            </div>
            <div class='body'>
                <div class='big'>
                    <div class='num'>{solar_kw:.1f}</div>
                    <div class='unit'>kW</div>
                </div>
                <div class='sub'>Production {solar_kwh_day:.1f} kWh/j</div>
            </div>
        </div>
    </body>
</html>"""
            components.html(solar_card_html, height=300, scrolling=False)

        with c3:
            autonomy_days = float(summary["autonomy_days_est"])
            autonomy_hours = autonomy_days * 24.0
            e_day_kwh = float(summary["e_total_wh_day"]) / 1000.0
            autonomy_card_html = f"""<!doctype html>
<html>
    <head>
        <meta charset='utf-8' />
        <meta name='viewport' content='width=device-width, initial-scale=1' />
        <style>
            {hero_card_css}
            .big .num {{ font-size: 52px; }}
            .sub {{ max-width: 100%; }}
        </style>
    </head>
    <body>
        <div class='card'>
            <div class='head'>
                <div class='left'>
                    <div class='icon'>⏱️</div>
                    <div class='title'>Autonomie restante</div>
                </div>
            </div>

            <div class='split'>
                <div>
                    <div class='big'>
                        <div class='num'>{energy_left_kwh:.1f}</div>
                        <div class='unit'>kWh</div>
                    </div>
                    <div class='sub'>≈ {autonomy_hours:.0f} h (conso {e_day_kwh:.1f} kWh/j)</div>
                </div>

                <div class='vline'></div>

                <div>
                    <div class='big'>
                        <div class='num'>{autonomy_hours:.0f}</div>
                        <div class='unit'>h</div>
                    </div>
                    <div class='sub'>({autonomy_days:.1f} jours)</div>
                    <div class='mini'>Panneaux: {float(summary['n_panels_installed']):.0f}</div>
                </div>
            </div>
        </div>
    </body>
</html>"""
            components.html(autonomy_card_html, height=300, scrolling=False)

        st.markdown("## Zones")
        cols = st.columns(4)
        for idx, z in enumerate(summary["zones"]):
            with cols[idx % 4]:
                zone_card(z["name"], z["p_zone_w"], z["e_zone_wh_day"], z["is_active"], int(z["priority"]))

        st.markdown("## Aperçu énergétique")
        left, right = st.columns([3, 1])
        with left:
            # Série consommation + économies solaires
            cons_kwh = [float(x) / 1000.0 for x in summary["weekly"]["e_wh"]]
            solar_day_wh = float(summary["solar_production_wh_day"])
            savings_kwh = [min(float(x), solar_day_wh) / 1000.0 for x in summary["weekly"]["e_wh"]]

            fig = go.Figure()
            fig.add_trace(
                go.Bar(
                    x=summary["weekly"]["days"],
                    y=cons_kwh,
                    name="Consommation",
                    marker=dict(color="rgba(87, 160, 255, 0.65)"),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=summary["weekly"]["days"],
                    y=savings_kwh,
                    mode="lines+markers",
                    name="Économies solaires",
                    line=dict(color="rgba(192, 98, 255, 0.95)", width=3),
                    marker=dict(size=7),
                )
            )
            fig.update_layout(template="plotly_dark", height=320, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
            fig.update_yaxes(title_text="kWh")
            st.plotly_chart(fig, use_container_width=True)
        with right:
            card(
                "Cette semaine",
                [
                    ("Cette semaine", f"{weekly_total_kwh:.1f} kWh"),
                    ("Économies solaires", f"{solar_savings_kwh:.1f} kWh"),
                    ("Coût estimé", f"{summary['cost_month']:.2f} DT"),
                ],
                class_name="sg-week-card",
            )

            st.markdown("<div id='sg-cov-marker-dashboard'></div>", unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("<h3>Couverture solaire</h3>", unsafe_allow_html=True)
                percent_gauge(solar_coverage_percent, height_px=150)
                st.caption("Part de consommation couverte par le solaire (semaine)")

            components.html(
                """
<script>
(function () {
    const parentDoc = window.parent && window.parent.document ? window.parent.document : document;
    const marker = parentDoc.getElementById('sg-cov-marker-dashboard');
    if (!marker) return;

    function findContainerAfterMarker() {
        const start = marker.closest('div[data-testid="stElementContainer"]') || marker.parentElement;
        let el = start;
        for (let i = 0; i < 80; i += 1) {
            el = el && el.nextElementSibling;
            if (!el) break;
            if (el.matches && el.matches('div[data-testid="stContainer"]')) return el;
            const inner = el.querySelector && el.querySelector('div[data-testid="stContainer"]');
            if (inner) return inner;
        }
        return null;
    }

    const card = findContainerAfterMarker();
    if (card) {
        card.classList.add('sg-card-match');
        const inner = card.querySelector && card.querySelector(':scope > div');
        if (inner) inner.classList.add('sg-card-match');
    }
})();
</script>
                """,
                height=0,
            )

        b1, b2 = st.columns(2)
        if b1.button("Gérer les zones", type="primary", use_container_width=True):
            st.session_state["nav_target"] = "Zones"
            st.rerun()
        if b2.button("Les appareils", use_container_width=True):
            st.session_state["nav_target"] = "Appareils"
            st.rerun()

    elif selected == "Zones":
        # Screenshot-style zones grid + quick actions.
        left, right = st.columns([3, 1])
        with left:
            st.markdown("# Zones")
        with right:
            if st.button("+ Ajouter une zone", type="primary", use_container_width=True, key="zones_add_btn"):
                st.session_state["zones_add_open"] = True

        def _open_edit(zone_id: int) -> None:
            st.session_state["zones_edit_id"] = int(zone_id)
            st.session_state["zones_edit_open"] = True

        def _open_delete(zone_id: int) -> None:
            st.session_state["zones_delete_id"] = int(zone_id)
            st.session_state["zones_delete_open"] = True

        def _open_devices(zone_id: int) -> None:
            st.session_state["zones_devices_id"] = int(zone_id)
            st.session_state["zones_devices_open"] = True

        def _open_add_device(zone_id: int) -> None:
            st.session_state["zones_add_device_id"] = int(zone_id)
            st.session_state["zones_add_device_open"] = True

        # Dialogs
        if st.session_state.get("zones_add_open"):
            st.session_state["zones_add_open"] = False

            @st.dialog("Ajouter une zone")
            def _dlg_add_zone() -> None:
                with st.form("dlg_add_zone"):
                    zn = st.text_input("Nom de la zone")
                    zp = st.number_input("Priorité (1–5)", min_value=1, max_value=5, value=3, step=1)
                    ok = st.form_submit_button("Créer", use_container_width=True)
                if ok:
                    init_db()
                    db = SessionLocal()
                    try:
                        create_zone(db, int(user_id), zn.strip(), int(zp))
                    finally:
                        db.close()
                    st.rerun()

            _dlg_add_zone()

        if st.session_state.get("zones_edit_open"):
            st.session_state["zones_edit_open"] = False
            zid = int(st.session_state.get("zones_edit_id") or 0)

            @st.dialog("Modifier la zone")
            def _dlg_edit_zone() -> None:
                init_db()
                db = SessionLocal()
                try:
                    zobj = get_zone(db, int(user_id), int(zid))
                finally:
                    db.close()
                if not zobj:
                    st.error("Zone introuvable")
                    return
                with st.form("dlg_edit_zone"):
                    new_name = st.text_input("Nom", value=str(zobj.name))
                    new_prio = st.number_input("Priorité (1–5)", min_value=1, max_value=5, value=int(zobj.priority), step=1)
                    ok = st.form_submit_button("Enregistrer", use_container_width=True)
                if ok:
                    init_db()
                    db = SessionLocal()
                    try:
                        zfresh = get_zone(db, int(user_id), int(zid))
                        if zfresh:
                            update_zone(db, zfresh, name=new_name.strip(), priority=int(new_prio))
                    finally:
                        db.close()
                    st.rerun()

            _dlg_edit_zone()

        if st.session_state.get("zones_delete_open"):
            st.session_state["zones_delete_open"] = False
            zid = int(st.session_state.get("zones_delete_id") or 0)

            @st.dialog("Supprimer la zone")
            def _dlg_delete_zone() -> None:
                st.warning("Cette action supprimera la zone et ses appareils.")
                col1, col2 = st.columns(2)
                if col1.button("Annuler", use_container_width=True):
                    return
                if col2.button("Supprimer", type="primary", use_container_width=True):
                    init_db()
                    db = SessionLocal()
                    try:
                        zobj = get_zone(db, int(user_id), int(zid))
                        if zobj:
                            delete_zone(db, zobj)
                    finally:
                        db.close()
                    st.session_state.pop("zones_detail_id", None)
                    st.rerun()

            _dlg_delete_zone()

        if st.session_state.get("zones_devices_open"):
            st.session_state["zones_devices_open"] = False
            zid = int(st.session_state.get("zones_devices_id") or 0)

            @st.dialog("Appareils de la zone")
            def _dlg_zone_devices() -> None:
                zone_name = next((z["name"] for z in zones if int(z["id"]) == int(zid)), "Zone")
                st.caption(f"{zone_name} • appareils de cette zone")
                init_db()
                db = SessionLocal()
                try:
                    all_devs = list_devices(db, int(user_id))
                    zone_devs = [d for d in all_devs if int(d.zone_id) == int(zid)]
                finally:
                    db.close()

                if zone_devs:
                    rows = []
                    for d in zone_devs:
                        p = _device_power_w(int(d.quantity), float(d.unit_power_w))
                        e = _device_energy_wh_day(int(d.quantity), float(d.unit_power_w), float(d.hours_per_day))
                        rows.append(
                            {
                                "id": int(d.id),
                                "Nom": d.name,
                                "Quantité": int(d.quantity),
                                "Puissance unitaire (W)": float(d.unit_power_w),
                                "Heures/jour": float(d.hours_per_day),
                                "Puissance (W)": float(p),
                                "Énergie (kWh/j)": float(e / 1000.0),
                            }
                        )
                    st.dataframe(rows, use_container_width=True, hide_index=True)
                else:
                    st.info("Aucun appareil dans cette zone pour le moment.")

                c1, c2 = st.columns([1, 1])
                if c1.button("Fermer", use_container_width=True, key=f"zones_devs_close_{zid}"):
                    st.session_state.pop("zones_devices_id", None)
                    st.rerun()
                if c2.button("Ouvrir la page Appareils", type="primary", use_container_width=True, key=f"zones_devs_openpage_{zid}"):
                    st.session_state["devices_filter_zone"] = int(zid)
                    st.session_state["nav_target"] = "Appareils"
                    st.rerun()

            _dlg_zone_devices()

        if st.session_state.get("zones_add_device_open"):
            st.session_state["zones_add_device_open"] = False
            zid = int(st.session_state.get("zones_add_device_id") or 0)

            @st.dialog("Ajouter un appareil")
            def _dlg_add_device() -> None:
                init_db()
                db = SessionLocal()
                try:
                    zobj = get_zone(db, int(user_id), int(zid))
                finally:
                    db.close()
                if not zobj:
                    st.error("Zone introuvable")
                    return

                st.caption(f"Zone : {zobj.name}")
                with st.form("dlg_add_device"):
                    dn = st.text_input("Nom de l’appareil")
                    qty = st.number_input("Quantité", min_value=1, value=1, step=1)
                    pwr = st.number_input("Puissance unitaire (W)", min_value=0.0, value=100.0, step=10.0)
                    hpd = st.number_input("Heures par jour", min_value=0.0, value=1.0, step=0.5)
                    ok = st.form_submit_button("Créer", type="primary", use_container_width=True)

                if ok:
                    if not dn.strip():
                        st.error("Saisissez un nom d’appareil")
                        return
                    init_db()
                    db = SessionLocal()
                    try:
                        zfresh = get_zone(db, int(user_id), int(zid))
                        if not zfresh:
                            st.error("Zone introuvable")
                            return
                        create_device(
                            db,
                            int(user_id),
                            zone=zfresh,
                            name=dn.strip(),
                            quantity=int(qty),
                            unit_power_w=float(pwr),
                            hours_per_day=float(hpd),
                        )
                    finally:
                        db.close()
                    st.rerun()

            _dlg_add_device()

        def _zone_tile(z: dict, *, idx: int, featured: bool, key_prefix: str) -> None:
            name = str(z.get("name") or "Zone")
            zid = int(z.get("zone_id") or 0)
            power_w = float(z.get("p_zone_w") or 0)
            energy_kwh_day = float(z.get("e_zone_wh_day") or 0) / 1000.0

            pill = "ok" if bool(z.get("is_active")) else "bad"
            pill_text = "ACTIF" if bool(z.get("is_active")) else "HORS LIGNE"
            prio = int(z.get("priority") or 3)
            prio_html = f"<span class='sg-pill {_priority_pill_class(prio)}'>Priorité {prio}</span>"

            with st.container(border=True):
                if featured:
                    # Header
                    st.markdown(
                        f"<div class='sg-zone-title'><h3 style='font-size:22px'>{name}</h3><span class='sg-badge'>{idx}</span>{prio_html}</div>",
                        unsafe_allow_html=True,
                    )
                    st.markdown("<div class='sg-divider'></div>", unsafe_allow_html=True)

                    # Metrics + status + actions (single columns row, no nesting)
                    m_col, s_col, b_edit, b_devs, b_add, b_del = st.columns([2.2, 1.2, 1.1, 1.3, 1.4, 0.9])
                    with m_col:
                        st.markdown(
                            f"<div class='sg-metric'><div class='k'>Puissance</div><div class='v'>{power_w:.0f} W</div></div>"
                            f"<div class='sg-metric'><div class='k'>Énergie</div><div class='v'>{energy_kwh_day:.1f} kWh/j</div></div>",
                            unsafe_allow_html=True,
                        )
                    with s_col:
                        st.markdown(f"<span class='sg-pill {pill}'>{pill_text}</span>", unsafe_allow_html=True)
                    with b_edit:
                        if st.button("✏️ Modifier", use_container_width=True, key=f"{key_prefix}_edit_{zid}"):
                            _open_edit(zid)
                            st.rerun()
                    with b_devs:
                        if st.button("📱 Appareils", use_container_width=True, key=f"{key_prefix}_devs_{zid}"):
                            _open_devices(zid)
                            st.rerun()
                    with b_add:
                        if st.button("➕ Appareil", type="primary", use_container_width=True, key=f"{key_prefix}_adddev_{zid}"):
                            _open_add_device(zid)
                            st.rerun()
                    with b_del:
                        if st.button("🗑", use_container_width=True, key=f"{key_prefix}_del_{zid}", help="Supprimer la zone"):
                            _open_delete(zid)
                            st.rerun()

                else:
                    # Compact card like the mock grid
                    t_col, p_col = st.columns([4, 1.6])
                    with t_col:
                        st.markdown(
                            f"<div class='sg-zone-title'><h3 style='font-size:20px'>{name}</h3><span class='sg-badge'>{idx}</span></div>",
                            unsafe_allow_html=True,
                        )
                    with p_col:
                        st.markdown(prio_html, unsafe_allow_html=True)

                    st.markdown("<div class='sg-divider'></div>", unsafe_allow_html=True)

                    st.markdown(
                        f"<div class='sg-metric'><div class='k'>Puissance</div><div class='v'>{power_w:.0f} W</div></div>"
                        f"<div class='sg-metric'><div class='k'>Énergie</div><div class='v'>{energy_kwh_day:.1f} kWh/j</div></div>",
                        unsafe_allow_html=True,
                    )

                    st.markdown("", unsafe_allow_html=True)
                    st.markdown(f"<span class='sg-pill {pill}'>{pill_text}</span>", unsafe_allow_html=True)

                    a1, a2, a3, a4 = st.columns([1, 1, 1, 0.8])
                    with a1:
                        if st.button("✏️", use_container_width=True, key=f"{key_prefix}_edit_{zid}", help="Modifier la zone"):
                            _open_edit(zid)
                            st.rerun()
                    with a2:
                        if st.button("📱", use_container_width=True, key=f"{key_prefix}_devs_{zid}", help="Voir les appareils"):
                            _open_devices(zid)
                            st.rerun()
                    with a3:
                        if st.button("➕", type="primary", use_container_width=True, key=f"{key_prefix}_adddev_{zid}", help="Ajouter un appareil"):
                            _open_add_device(zid)
                            st.rerun()
                    with a4:
                        if st.button("🗑", use_container_width=True, key=f"{key_prefix}_del_{zid}", help="Supprimer la zone"):
                            _open_delete(zid)
                            st.rerun()

        zones_view = sorted(list(summary.get("zones", [])), key=lambda x: (int(x.get("priority", 99)), str(x.get("name", "")).lower()))
        if not zones_view:
            st.info("Aucune zone pour le moment. Cliquez sur « Ajouter une zone » pour créer la première.")
        else:
            # Featured first zone (wide), then a grid like the screenshot.
            featured = zones_view[0]

            _zone_tile(featured, idx=1, featured=True, key_prefix="zone_featured")

            rest = zones_view[1:]
            if rest:
                cols = st.columns(3)
                for i, z in enumerate(rest):
                    with cols[i % 3]:
                        _zone_tile(z, idx=i + 2, featured=False, key_prefix="zone_grid")

        # Energy overview (same content as dashboard, placed below zones like the screenshot)
        st.markdown("## Aperçu énergétique")
        left, right = st.columns([3, 1])
        with left:
            cons_kwh = [float(x) / 1000.0 for x in summary["weekly"]["e_wh"]]
            solar_day_wh = float(summary["solar_production_wh_day"])
            savings_kwh = [min(float(x), solar_day_wh) / 1000.0 for x in summary["weekly"]["e_wh"]]

            fig = go.Figure()
            fig.add_trace(
                go.Bar(
                    x=summary["weekly"]["days"],
                    y=cons_kwh,
                    name="Consommation",
                    marker=dict(color="rgba(87, 160, 255, 0.65)"),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=summary["weekly"]["days"],
                    y=savings_kwh,
                    mode="lines+markers",
                    name="Économies solaires",
                    line=dict(color="rgba(192, 98, 255, 0.95)", width=3),
                    marker=dict(size=7),
                )
            )
            fig.update_layout(template="plotly_dark", height=320, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
            fig.update_yaxes(title_text="kWh")
            st.plotly_chart(fig, use_container_width=True)
        with right:
            card(
                "Cette semaine",
                [
                    ("Cette semaine", f"{weekly_total_kwh:.1f} kWh"),
                    ("Économies solaires", f"{solar_savings_kwh:.1f} kWh"),
                    ("Coût estimé", f"{summary['cost_month']:.2f} DT"),
                ],
            )

        # Clear legacy (older UI used an inline detail section)
        st.session_state.pop("zones_detail_id", None)

    elif selected == "Appareils":
        head_l, head_r = st.columns([3, 1])
        with head_l:
            st.markdown("# Appareils")
        with head_r:
            if st.button("+ Ajouter un appareil", type="primary", use_container_width=True, key="devices_add_btn"):
                st.session_state["devices_add_open"] = True

        init_db()
        db = SessionLocal()
        try:
            zlist = list_zones(db, int(user_id))
            devs = list_devices(db, int(user_id))
        finally:
            db.close()

        zlist_sorted = sorted(zlist, key=lambda z: (int(z.priority), str(z.name).lower()))
        zone_by_id = {int(z.id): z for z in zlist_sorted}

        # Filter: All Zones or one zone (supports navigation from Zones dialog)
        incoming_filter_zone_id = st.session_state.pop("devices_filter_zone", None)
        incoming_filter_zone_id = int(incoming_filter_zone_id) if incoming_filter_zone_id is not None else None

        all_zones_label = "Toutes les zones"
        zone_options = [all_zones_label] + [str(z.name) for z in zlist_sorted]
        default_idx = 0
        if incoming_filter_zone_id is not None and incoming_filter_zone_id in zone_by_id:
            incoming_name = str(zone_by_id[incoming_filter_zone_id].name)
            if incoming_name in zone_options:
                default_idx = zone_options.index(incoming_name)

        selected_zone_name = st.selectbox("Zone", options=zone_options, index=default_idx, key="devices_zone_filter")
        selected_zone_id = None
        if selected_zone_name != all_zones_label:
            # Find matching zone id
            selected_zone_id = next((int(z.id) for z in zlist_sorted if str(z.name) == selected_zone_name), None)

        # Dialog helpers
        def _open_device_edit(device_id: int) -> None:
            st.session_state["devices_edit_id"] = int(device_id)
            st.session_state["devices_edit_open"] = True

        def _open_device_delete(device_id: int) -> None:
            st.session_state["devices_delete_id"] = int(device_id)
            st.session_state["devices_delete_open"] = True

        # Add Device dialog
        if st.session_state.get("devices_add_open"):
            st.session_state["devices_add_open"] = False

            @st.dialog("Ajouter un appareil")
            def _dlg_add_device_global() -> None:
                if not zlist_sorted:
                    st.info("Créez d’abord une zone.")
                    return
                zone_names = [str(z.name) for z in zlist_sorted]
                preselect = 0
                if selected_zone_id is not None and selected_zone_id in zone_by_id:
                    preselect = zone_names.index(str(zone_by_id[selected_zone_id].name))

                with st.form("dlg_add_device_global"):
                    zname = st.selectbox("Zone", options=zone_names, index=preselect)
                    dn = st.text_input("Nom de l’appareil")
                    qty = st.number_input("Quantité", min_value=1, value=1, step=1)
                    pwr = st.number_input("Puissance unitaire (W)", min_value=0.0, value=100.0, step=10.0)
                    hpd = st.number_input("Heures actives / jour", min_value=0.0, value=1.0, step=0.5)
                    ok = st.form_submit_button("Créer", type="primary", use_container_width=True)

                if ok:
                    if not dn.strip():
                        st.error("Saisissez un nom d’appareil")
                        return
                    zid = next((int(z.id) for z in zlist_sorted if str(z.name) == zname), None)
                    if zid is None:
                        st.error("Zone introuvable")
                        return
                    init_db()
                    db = SessionLocal()
                    try:
                        zobj = get_zone(db, int(user_id), int(zid))
                        if not zobj:
                            st.error("Zone introuvable")
                            return
                        create_device(
                            db,
                            int(user_id),
                            zone=zobj,
                            name=dn.strip(),
                            quantity=int(qty),
                            unit_power_w=float(pwr),
                            hours_per_day=float(hpd),
                        )
                    finally:
                        db.close()
                    st.rerun()

            _dlg_add_device_global()

        # Edit device dialog
        if st.session_state.get("devices_edit_open"):
            st.session_state["devices_edit_open"] = False
            did = int(st.session_state.get("devices_edit_id") or 0)

            @st.dialog("Modifier l’appareil")
            def _dlg_edit_device() -> None:
                init_db()
                db = SessionLocal()
                try:
                    dobj = get_device(db, int(user_id), int(did))
                finally:
                    db.close()
                if not dobj:
                    st.error("Appareil introuvable")
                    return

                zone_names = [str(z.name) for z in zlist_sorted]
                current_zone_name = str(zone_by_id.get(int(dobj.zone_id)).name) if int(dobj.zone_id) in zone_by_id else zone_names[0]
                current_idx = zone_names.index(current_zone_name) if current_zone_name in zone_names else 0

                with st.form("dlg_edit_device"):
                    zname = st.selectbox("Zone", options=zone_names, index=current_idx)
                    dn = st.text_input("Nom de l’appareil", value=str(dobj.name))
                    qty = st.number_input("Quantité", min_value=1, value=int(dobj.quantity), step=1)
                    pwr = st.number_input("Puissance unitaire (W)", min_value=0.0, value=float(dobj.unit_power_w), step=10.0)
                    hpd = st.number_input("Heures actives / jour", min_value=0.0, value=float(dobj.hours_per_day), step=0.5)
                    ok = st.form_submit_button("Enregistrer", type="primary", use_container_width=True)

                if ok:
                    zid = next((int(z.id) for z in zlist_sorted if str(z.name) == zname), None)
                    if zid is None:
                        st.error("Zone introuvable")
                        return
                    init_db()
                    db = SessionLocal()
                    try:
                        dobj2 = get_device(db, int(user_id), int(did))
                        zobj = get_zone(db, int(user_id), int(zid))
                        if not dobj2 or not zobj:
                            st.error("Introuvable")
                            return
                        update_device(
                            db,
                            dobj2,
                            zone=zobj,
                            name=dn.strip() if dn is not None else None,
                            quantity=int(qty),
                            unit_power_w=float(pwr),
                            hours_per_day=float(hpd),
                        )
                    finally:
                        db.close()
                    st.rerun()

            _dlg_edit_device()

        # Delete device dialog
        if st.session_state.get("devices_delete_open"):
            st.session_state["devices_delete_open"] = False
            did = int(st.session_state.get("devices_delete_id") or 0)

            @st.dialog("Supprimer l’appareil")
            def _dlg_delete_device() -> None:
                st.warning("Cette action supprimera l’appareil.")
                c1, c2 = st.columns(2)
                if c1.button("Annuler", use_container_width=True):
                    return
                if c2.button("Supprimer", type="primary", use_container_width=True):
                    init_db()
                    db = SessionLocal()
                    try:
                        dobj = get_device(db, int(user_id), int(did))
                        if dobj:
                            delete_device(db, dobj)
                    finally:
                        db.close()
                    st.rerun()

            _dlg_delete_device()

        if not zlist_sorted:
            st.info("Aucune zone pour le moment. Créez d’abord une zone.")
            return

        # Group devices by zone
        devs_by_zone: dict[int, list] = {}
        for d in devs:
            devs_by_zone.setdefault(int(d.zone_id), []).append(d)

        zones_to_render = zlist_sorted
        if selected_zone_id is not None:
            zones_to_render = [zone_by_id[selected_zone_id]] if selected_zone_id in zone_by_id else []

        if not devs and selected_zone_id is None:
            st.info("Aucun appareil pour le moment. Cliquez sur « + Ajouter un appareil » pour créer le premier.")

        for zidx, z in enumerate(zones_to_render, start=1):
            z_devs = devs_by_zone.get(int(z.id), [])
            # Hide empty zones when filtering All Zones (matches the mock better)
            if selected_zone_id is None and not z_devs:
                continue

            with st.container(border=True):
                h1, h2, h3 = st.columns([5, 1.6, 1.6])
                with h1:
                    st.markdown(
                        f"<div class='sg-zone-title'><h3 style='font-size:22px'>{z.name}</h3>"
                        f"<span class='sg-badge'>{len(z_devs)}</span></div>",
                        unsafe_allow_html=True,
                    )
                with h2:
                    st.markdown(f"<span class='sg-pill {_priority_pill_class(int(z.priority))}'>Priorité {int(z.priority)}</span>", unsafe_allow_html=True)
                with h3:
                    # Zone-level quick action: add device in this zone
                    if st.button("➕ Ajouter", type="primary", use_container_width=True, key=f"dev_zone_add_{int(z.id)}"):
                        # Don't mutate the selectbox session key after instantiation.
                        # Instead, set the incoming filter and rerun; the selectbox will preselect.
                        st.session_state["devices_filter_zone"] = int(z.id)
                        st.session_state["devices_add_open"] = True
                        st.rerun()

                st.markdown("<div class='sg-divider'></div>", unsafe_allow_html=True)

                # Table header
                col = st.columns([3.0, 1.1, 1.2, 1.4, 1.3, 1.4, 1.0, 0.9])
                headers = [
                    "Appareil",
                    "Qté",
                    "Puissance",
                    "Heures actives / jour",
                    "Puissance totale",
                    "Énergie / jour",
                    "Modifier",
                    "Supprimer",
                ]
                for c, t in zip(col, headers):
                    c.markdown(f"<div style='font-size:12px; color:rgba(255,255,255,0.68); font-weight:800'>{t}</div>", unsafe_allow_html=True)

                total_zone_kwh = 0.0
                for d in sorted(z_devs, key=lambda x: str(x.name).lower()):
                    qty = int(d.quantity)
                    unit_w = float(d.unit_power_w)
                    hours = float(d.hours_per_day)
                    total_w = _device_power_w(qty, unit_w)
                    e_kwh = _device_energy_wh_day(qty, unit_w, hours) / 1000.0
                    total_zone_kwh += float(e_kwh)

                    r = st.columns([3.0, 1.1, 1.2, 1.4, 1.3, 1.4, 1.0, 0.9])
                    r[0].markdown(f"<div style='font-weight:800'>{d.name}</div>", unsafe_allow_html=True)
                    r[1].markdown(f"<div style='font-weight:800'>{qty}</div>", unsafe_allow_html=True)
                    r[2].markdown(f"<div style='font-weight:800'>{unit_w:.0f} W</div>", unsafe_allow_html=True)
                    r[3].markdown(f"<div style='font-weight:800'>{hours:.1f} h</div>", unsafe_allow_html=True)
                    r[4].markdown(f"<div style='font-weight:900'>{total_w:.0f} W</div>", unsafe_allow_html=True)
                    r[5].markdown(f"<div style='font-weight:900'>{e_kwh:.1f} kWh/j</div>", unsafe_allow_html=True)
                    if r[6].button("✏️", use_container_width=True, key=f"dev_edit_{int(d.id)}", help="Modifier l’appareil"):
                        _open_device_edit(int(d.id))
                        st.rerun()
                    if r[7].button("🗑", use_container_width=True, key=f"dev_del_{int(d.id)}", help="Supprimer l’appareil"):
                        _open_device_delete(int(d.id))
                        st.rerun()

                st.markdown("<div class='sg-divider'></div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div style='display:flex; justify-content:flex-end; gap:10px; font-weight:900; color:rgba(255,255,255,0.86)'>"
                    f"Total : {total_zone_kwh:.1f} kWh/j"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    elif selected == "Consommation":
        st.markdown("<div class='sg-cons-title'>Consommation</div>", unsafe_allow_html=True)
        st.markdown(
            "<div class='sg-cons-sub'>Consommation totale d’énergie, par zone, et répartition en pourcentage.</div>",
            unsafe_allow_html=True,
        )

        init_db()
        db = SessionLocal()
        try:
            zlist = list_zones(db, int(user_id))
            devs = list_devices(db, int(user_id))
        finally:
            db.close()

        zlist_sorted = sorted(zlist, key=lambda z: (int(z.priority), str(z.name).lower()))
        zone_by_id = {int(z.id): z for z in zlist_sorted}
        zone_name_by_id = {int(z.id): str(z.name) for z in zlist_sorted}

        # Filters (UI only)
        f1, f2, f3 = st.columns([1.2, 1.4, 1.0])
        with f1:
            all_zones_label = "Toutes les zones"
            zone_options = [all_zones_label] + [str(z.name) for z in zlist_sorted]
            selected_zone_name = st.selectbox("Zone", options=zone_options, key="consumption_zone_filter")
        with f2:
            import datetime as _dt

            today = _dt.date.today()
            default_range = (today - _dt.timedelta(days=6), today)
            date_range = st.date_input("Période", value=default_range, key="consumption_date_range")
        with f3:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            st.download_button(
                "Télécharger le rapport",
                data="",
                file_name="rapport_energetique.csv",
                mime="text/csv",
                disabled=True,
                use_container_width=True,
            )

        selected_zone_id: int | None = None
        if selected_zone_name != all_zones_label:
            selected_zone_id = next((int(z.id) for z in zlist_sorted if str(z.name) == selected_zone_name), None)

        # Compute series for selected scope
        total_wh_day = float(summary["e_total_wh_day"])
        scope_wh_day = total_wh_day
        if selected_zone_id is not None:
            # Use aggregated zone energy (Wh/day)
            z_agg = next((z for z in zones_agg if int(z.zone_id) == int(selected_zone_id)), None)
            scope_wh_day = float(z_agg.e_zone_wh_day) if z_agg is not None else 0.0

        wk = weekly_series(scope_wh_day)
        cons_kwh = [float(x) / 1000.0 for x in wk["e_wh"]]
        solar_line_kwh = [float(solar_day_kwh) for _ in wk["days"]]
        weekly_total_kwh_scope = float(sum(cons_kwh))
        solar_week_kwh = float(solar_day_kwh) * 7.0
        solar_savings_kwh_scope = float(min(weekly_total_kwh_scope, solar_week_kwh))
        price_per_kwh = float(payload["electricity_price_per_kwh"])
        # Estimated weekly cost: gross consumption cost (not netted by solar).
        # Netting out solar often yields 0€ when solar covers the load, which is confusing UX.
        est_cost_week = float(max(0.0, weekly_total_kwh_scope) * price_per_kwh)

        # Top: chart + KPI list
        left, right = st.columns([3.1, 1.2], gap="large")
        with left:
            st.markdown("<div class='sg-card'><h3>Utilisation de l’énergie</h3>", unsafe_allow_html=True)
            fig = go.Figure()
            fig.add_trace(
                go.Bar(
                    x=wk["days"],
                    y=cons_kwh,
                    name="Consommation",
                    marker=dict(color="rgba(87, 160, 255, 0.62)", line=dict(color="rgba(87, 160, 255, 0.15)", width=1)),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=wk["days"],
                    y=solar_line_kwh,
                    mode="lines+markers",
                    name="Production solaire",
                    line=dict(color="rgba(192, 98, 255, 0.95)", width=3, shape="spline", smoothing=1.1),
                    marker=dict(size=7, color="rgba(192, 98, 255, 0.95)"),
                )
            )
            fig.update_layout(
                height=360,
                margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1.0,
                    bgcolor="rgba(0,0,0,0)",
                    font=dict(color="rgba(255,255,255,0.78)", size=12),
                ),
                xaxis=dict(showgrid=False, tickfont=dict(color="rgba(255,255,255,0.60)", size=11), zeroline=False),
                yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.08)", tickfont=dict(color="rgba(255,255,255,0.60)", size=11), zeroline=False, title="kWh"),
            )
            st.plotly_chart(fig, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with right:
            st.markdown("<div class='sg-card'><h3>Résumé</h3>", unsafe_allow_html=True)
            kpi_html = (
                "<div class='sg-kpi-list'>"
                "  <div class='sg-kpi-row'>"
                "    <div class='sg-kpi-left'><div class='sg-kpi-badge'>1</div><div class='sg-kpi-label'>Cette semaine</div></div>"
                f"    <div class='sg-kpi-value'>{weekly_total_kwh_scope:.0f}<span style='opacity:.75; font-size:14px; font-weight:900'> kWh</span></div>"
                "  </div>"
                "  <div class='sg-kpi-row'>"
                "    <div class='sg-kpi-left'><div class='sg-kpi-badge'>2</div><div class='sg-kpi-label'>Économies solaires</div></div>"
                f"    <div class='sg-kpi-value'>{solar_savings_kwh_scope:.0f}<span style='opacity:.75; font-size:14px; font-weight:900'> kWh</span></div>"
                "  </div>"
                "  <div class='sg-kpi-row'>"
                "    <div class='sg-kpi-left'><div class='sg-kpi-badge'>3</div><div class='sg-kpi-label'>Coût estimé (semaine)</div></div>"
                f"    <div class='sg-kpi-value'>{est_cost_week:.2f}<span style='opacity:.75; font-size:14px; font-weight:900'> €</span></div>"
                "  </div>"
                "</div>"
            )
            st.markdown(kpi_html, unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

        # Breakdown + donut share
        bleft, bright = st.columns([2.1, 1.2], gap="large")
        with bleft:
            st.markdown("<div class='sg-card'><h3>Répartition</h3>", unsafe_allow_html=True)

            if not zlist_sorted:
                st.info("Ajoutez des zones pour voir la répartition.")
            else:
                # All Zones -> breakdown by zones
                if selected_zone_id is None:
                    # Build zone weekly totals
                    zone_items: list[tuple[int, str, float]] = []
                    for z in zones_agg:
                        wkz = weekly_series(float(z.e_zone_wh_day))
                        zone_kwh_week = float(sum(float(x) for x in wkz["e_wh"]) / 1000.0)
                        zone_items.append((int(z.zone_id), str(z.name), zone_kwh_week))
                    zone_items.sort(key=lambda t: (-t[2], t[1].lower()))

                    denom = weekly_total_kwh_scope if weekly_total_kwh_scope > 0 else 1.0
                    for zid, zname, zweek in zone_items:
                        pct = float((zweek / denom) * 100.0)
                        st.markdown(
                            _break_row_html(
                                zname,
                                percent=pct,
                                value_right=f"{zweek:.1f} kWh",
                                subtitle="Zone",
                            ),
                            unsafe_allow_html=True,
                        )

                        # Devices details under each zone (percent of zone)
                        zone_devs = [d for d in devs if int(d.zone_id) == int(zid)]
                        if zone_devs:
                            with st.expander("Appareils", expanded=False):
                                zone_den_wh = 0.0
                                dev_rows: list[tuple[str, float]] = []
                                for d in zone_devs:
                                    e_kwh_day = _device_energy_wh_day(int(d.quantity), float(d.unit_power_w), float(d.hours_per_day)) / 1000.0
                                    wk_d = weekly_series(float(e_kwh_day) * 1000.0)
                                    kwh_week = float(sum(float(x) for x in wk_d["e_wh"]) / 1000.0)
                                    dev_rows.append((str(d.name), kwh_week))
                                    zone_den_wh += kwh_week
                                zone_den = zone_den_wh if zone_den_wh > 0 else 1.0
                                dev_rows.sort(key=lambda t: (-t[1], t[0].lower()))
                                for dname, dkwh in dev_rows:
                                    dpct = float((dkwh / zone_den) * 100.0)
                                    st.markdown(
                                        _break_row_html(
                                            dname,
                                            percent=dpct,
                                            value_right=f"{dkwh:.1f} kWh",
                                            subtitle="Appareil",
                                        ),
                                        unsafe_allow_html=True,
                                    )

                # One zone selected -> breakdown by devices
                else:
                    zone_title = zone_name_by_id.get(int(selected_zone_id), "Zone")
                    st.markdown(
                        f"<div style='font-weight:950; color:rgba(255,255,255,0.90); margin-bottom:6px'>Sélectionné : {html.escape(zone_title)}</div>",
                        unsafe_allow_html=True,
                    )
                    zone_devs = [d for d in devs if int(d.zone_id) == int(selected_zone_id)]
                    if not zone_devs:
                        st.info("Aucun appareil dans cette zone.")
                    else:
                        rows: list[tuple[str, float]] = []
                        den = 0.0
                        for d in zone_devs:
                            e_kwh_day = _device_energy_wh_day(int(d.quantity), float(d.unit_power_w), float(d.hours_per_day)) / 1000.0
                            wk_d = weekly_series(float(e_kwh_day) * 1000.0)
                            kwh_week = float(sum(float(x) for x in wk_d["e_wh"]) / 1000.0)
                            rows.append((str(d.name), kwh_week))
                            den += kwh_week
                        den = den if den > 0 else 1.0
                        rows.sort(key=lambda t: (-t[1], t[0].lower()))
                        for name, kwh in rows:
                            pct = float((kwh / den) * 100.0)
                            st.markdown(
                                _break_row_html(
                                    name,
                                    percent=pct,
                                    value_right=f"{kwh:.1f} kWh",
                                    subtitle="Appareil",
                                ),
                                unsafe_allow_html=True,
                            )

            st.markdown("</div>", unsafe_allow_html=True)

        with bright:
            st.markdown("<div class='sg-card'><h3>Part des zones</h3>", unsafe_allow_html=True)

            labels: list[str] = []
            values: list[float] = []
            if selected_zone_id is None:
                for z in zones_agg:
                    wkz = weekly_series(float(z.e_zone_wh_day))
                    labels.append(str(z.name))
                    values.append(float(sum(float(x) for x in wkz["e_wh"]) / 1000.0))
            else:
                zone_devs = [d for d in devs if int(d.zone_id) == int(selected_zone_id)]
                for d in zone_devs:
                    e_kwh_day = _device_energy_wh_day(int(d.quantity), float(d.unit_power_w), float(d.hours_per_day)) / 1000.0
                    wk_d = weekly_series(float(e_kwh_day) * 1000.0)
                    labels.append(str(d.name))
                    values.append(float(sum(float(x) for x in wk_d["e_wh"]) / 1000.0))

            if not values or sum(values) <= 0:
                st.info("Pas de données pour afficher le graphique.")
            else:
                fig2 = go.Figure(
                    data=[
                        go.Pie(
                            labels=labels,
                            values=values,
                            hole=0.65,
                            textinfo="percent",
                            textfont=dict(color="rgba(255,255,255,0.88)", size=14),
                            marker=dict(
                                colors=[
                                    "rgba(192, 98, 255, 0.85)",
                                    "rgba(87, 160, 255, 0.80)",
                                    "rgba(71, 212, 140, 0.75)",
                                    "rgba(255, 184, 90, 0.75)",
                                    "rgba(255, 77, 109, 0.75)",
                                ],
                                line=dict(color="rgba(255,255,255,0.08)", width=1),
                            ),
                        )
                    ]
                )
                fig2.update_layout(
                    height=320,
                    margin=dict(l=10, r=10, t=10, b=10),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    showlegend=False,
                )
                st.plotly_chart(fig2, use_container_width=True)

            st.markdown("</div>", unsafe_allow_html=True)

    elif selected == "Solaire & Batterie":
        # Enhanced UI: keep all numbers/logic, improve layout + styling only.
        def _clamp01(x: float) -> float:
            return float(max(0.0, min(1.0, float(x))))

        def _tile(label: str, value: str, unit: str = "", *, compact: bool = False) -> str:
            cls = "sg-tile compact" if compact else "sg-tile"
            unit_html = f"<span class='unit'>{unit}</span>" if unit else ""
            return (
                f"<div class='{cls}'>"
                f"<div class='k'>{label}</div>"
                f"<div class='v'><span class='num'>{value}</span>{unit_html}</div>"
                f"</div>"
            )

        def _battery_segments(soc_percent: float, *, segments: int = 6) -> str:
            soc = _clamp01(float(soc_percent) / 100.0)
            on_count = int(round(soc * segments))
            segs: list[str] = []
            for i in range(segments):
                seg_class = "seg on" if i < on_count else "seg"
                segs.append(f"<div class='{seg_class}'></div>")
            return "".join(segs)

        main_col, adjust_col = st.columns([3.2, 1.1])

        with adjust_col:
            st.markdown("<div class='sg-card'><h3>Ajustements rapides</h3>", unsafe_allow_html=True)
            int_setting_slider(
                master_key="set_panels_installed",
                widget_key="panels_solar",
                label="Panneaux installés",
                min_value=0,
                max_value=50,
            )
            int_setting_slider(
                master_key="set_batteries_installed",
                widget_key="batteries_solar",
                label="Batteries installées",
                min_value=0,
                max_value=20,
            )
            soc_slider(widget_key="soc_solar")
            st.caption("Ces réglages recalculent PV/production/SOC automatiquement.")
            st.markdown("</div>", unsafe_allow_html=True)

            # Persist once more after the widgets are applied.
            # This avoids the "changes apply once then revert" behavior that can happen
            # if widget-state hydration occurs after the earlier persist pass.
            _persist_settings_to_db(int(user_id))

            st.markdown("<div id='sg-cov-marker-solar'></div>", unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("<h3>Couverture solaire</h3>", unsafe_allow_html=True)
                percent_gauge(solar_coverage_percent, height_px=160)
                st.caption("Part de consommation couverte (semaine)")

            components.html(
                """
<script>
(function () {
    const parentDoc = window.parent && window.parent.document ? window.parent.document : document;
    const marker = parentDoc.getElementById('sg-cov-marker-solar');
    if (!marker) return;

    function findContainerAfterMarker() {
        const start = marker.closest('div[data-testid="stElementContainer"]') || marker.parentElement;
        let el = start;
        for (let i = 0; i < 80; i += 1) {
            el = el && el.nextElementSibling;
            if (!el) break;
            if (el.matches && el.matches('div[data-testid="stContainer"]')) return el;
            const inner = el.querySelector && el.querySelector('div[data-testid="stContainer"]');
            if (inner) return inner;
        }
        return null;
    }

    const card = findContainerAfterMarker();
    if (card) {
        card.classList.add('sg-coverage-card');
        const inner = card.querySelector && card.querySelector(':scope > div');
        if (inner) inner.classList.add('sg-coverage-card');
    }
})();
</script>
                """,
                height=0,
            )

        with main_col:
            st.markdown("<div class='sg-solar-title'>Solaire &amp; Batterie</div>", unsafe_allow_html=True)
            st.markdown("<div class='sg-solar-sub'>Panneaux, production et batterie — style tableau de bord.</div>", unsafe_allow_html=True)

            # --- Solar panels KPI row (like the reference UI) ---
            st.markdown(
                "<div class='sg-section-head'>"
                "  <div class='left'>"
                "    <div class='icon'>☀️</div>"
                "    <div class='title'>Panneaux solaires</div>"
                "  </div>"
                "  <div class='badges'>"
                f"    <span class='sg-pill ok'>{float(payload['irradiation_kwh_m2_day']):.1f} kWh/m²/j</span>"
                f"    <span class='sg-pill prio-low'>k={float(payload['k_loss']):.2f}</span>"
                "  </div>"
                "</div>",
                unsafe_allow_html=True,
            )

            t1, t2, t3, t4 = st.columns([1.35, 1, 1, 1])
            t1.markdown(_tile("Nombre de panneaux", f"{summary['n_panels_installed']:.0f}"), unsafe_allow_html=True)
            t2.markdown(_tile("PV installé", f"{summary['p_c_installed_w']/1000.0:.1f}", "kW", compact=True), unsafe_allow_html=True)
            t3.markdown(
                _tile("Irradiation quotidienne", f"{payload['irradiation_kwh_m2_day']:.1f}", "kWh/m²/j", compact=True),
                unsafe_allow_html=True,
            )
            t4.markdown(_tile("Facteur de conversion", f"{payload['k_loss']:.2f}", "k", compact=True), unsafe_allow_html=True)

            # --- Solar production chart (hourly-shaped curve + consumption bars) ---
            st.markdown(
                "<div class='sg-section-head'>"
                "  <div class='left'>"
                "    <div class='icon'>📈</div>"
                "    <div class='title'>Production solaire</div>"
                "  </div>"
                "  <div class='badges'>"
                f"    <span class='sg-pill ok'>{solar_day_kwh:.1f} kWh/j</span>"
                f"    <span class='sg-pill prio-med'>{weekly_total_kwh:.1f} kWh/sem</span>"
                "  </div>"
                "</div>",
                unsafe_allow_html=True,
            )

            # Visualization-only: deterministic hourly profile that sums to the same daily totals.
            import math

            hours = list(range(6, 21))  # 6 -> 20
            labels = [f"{h % 12 if h % 12 else 12}{'am' if h < 12 else 'pm'}" for h in hours]

            sigma = max(1.6, float(payload["irradiation_kwh_m2_day"]) / 2.2)
            raw = [math.exp(-((h - 13.0) ** 2) / (2.0 * sigma**2)) for h in hours]
            raw_sum = sum(raw) if sum(raw) > 0 else 1.0
            solar_kwh_h = [(r / raw_sum) * float(solar_day_kwh) for r in raw]

            cons_day_kwh = float(summary["e_total_wh_day"]) / 1000.0
            weights = [0.55, 0.55, 0.62, 0.70, 0.78, 0.88, 0.95, 1.00, 1.02, 1.00, 0.95, 0.88, 0.80, 0.72, 0.64]
            wsum = sum(weights) if sum(weights) > 0 else 1.0
            cons_kwh_h = [(w / wsum) * cons_day_kwh for w in weights[: len(hours)]]

            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=labels,
                    y=solar_kwh_h,
                    mode="lines+markers",
                    name="Production solaire",
                    line=dict(color="rgba(192, 98, 255, 0.95)", width=3, shape="spline", smoothing=1.2),
                    marker=dict(size=7, color="rgba(192, 98, 255, 0.95)", line=dict(width=0)),
                )
            )
            fig.add_trace(
                go.Bar(
                    x=labels,
                    y=cons_kwh_h,
                    name="Consommation",
                    marker=dict(color="rgba(87, 160, 255, 0.55)", line=dict(color="rgba(87, 160, 255, 0.15)", width=1)),
                )
            )
            fig.update_layout(
                height=320,
                margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1.0,
                    bgcolor="rgba(0,0,0,0)",
                    font=dict(color="rgba(255,255,255,0.78)", size=12),
                ),
                xaxis=dict(showgrid=False, tickfont=dict(color="rgba(255,255,255,0.60)", size=11), zeroline=False),
                yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.08)", tickfont=dict(color="rgba(255,255,255,0.60)", size=11), zeroline=False),
            )
            st.plotly_chart(fig, use_container_width=True)

            # --- Battery + Sources row ---
            left, right = st.columns([1.35, 1.0])
            with left:
                st.markdown(
                    "<div class='sg-section-head'>"
                    "  <div class='left'>"
                    "    <div class='icon'>🔋</div>"
                    "    <div class='title'>Stockage batterie</div>"
                    "  </div>"
                    "  <div class='badges'>"
                    f"    <span class='sg-pill ok'>{summary['battery_soc_percent']:.0f}%</span>"
                    "  </div>"
                    "</div>",
                    unsafe_allow_html=True,
                )

                cap_nominal_kwh = (installed_ah * float(payload["battery_voltage_v"])) / 1000.0
                autonomy_hours_left = 0.0
                if float(summary["e_total_wh_day"]) > 0:
                    autonomy_hours_left = (float(energy_left_kwh) / (float(summary["e_total_wh_day"]) / 1000.0)) * 24.0

                st.markdown(
                    "<div class='sg-inline-metric'>"
                    f"  <div class='k'>Capacité</div><div class='v'>{cap_nominal_kwh*1000.0:,.0f} Wh <span style='opacity:.70'>( {cap_nominal_kwh:.1f} kWh )</span></div>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    "<div class='sg-inline-metric'>"
                    f"  <div class='k'>Niveau de batterie</div><div class='v'>{summary['battery_soc_percent']:.0f}%</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div class='sg-bar'><div style='width:{_clamp01(summary['battery_soc_percent']/100.0)*100:.1f}%;'></div></div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    "<div class='sg-inline-metric'>"
                    f"  <div class='k'>Autonomie restante</div><div class='v'>{autonomy_hours_left:.1f} h</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )

            with right:
                st.markdown(
                    "<div class='sg-section-head'>"
                    "  <div class='left'>"
                    "    <div class='icon'>⚡</div>"
                    "    <div class='title'>Sources d’énergie</div>"
                    "  </div>"
                    "</div>",
                    unsafe_allow_html=True,
                )

                solar_share = _clamp01(float(solar_coverage_percent) / 100.0)
                grid_share = 1.0 - solar_share
                st.markdown(
                    "<div class='sg-sources'>"
                    f"  <div class='sg-battery'>{_battery_segments(float(summary['battery_soc_percent']))}</div>"
                    f"  <div style='text-align:right; min-width:120px;'>"
                    f"    <div style='font-size:12px; color:rgba(255,255,255,0.62); font-weight:800'>Plein</div>"
                    f"    <div style='font-size:42px; font-weight:950; line-height:1.0; color:rgba(255,255,255,0.94)'>{summary['battery_soc_percent']:.0f}%</div>"
                    f"  </div>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div style='margin-top:10px'>"
                    f"  <div class='sg-bar'><div style='width:{solar_share*100:.1f}%;'></div></div>"
                    f"  <div style='display:flex; justify-content:space-between; margin-top:8px; color:rgba(255,255,255,0.70); font-weight:800; font-size:12px;'>"
                    f"    <div><span style='color:rgba(192,98,255,0.95)'>■</span> Solaire {solar_share*100:.0f}%</div>"
                    f"    <div><span style='color:rgba(87,160,255,0.75)'>■</span> Réseau {grid_share*100:.0f}%</div>"
                    f"  </div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

            # Quick sizing summary (kept, but cleaner)
            st.markdown(
                "<div class='sg-section-head'>"
                "  <div class='left'>"
                "    <div class='icon'>🧮</div>"
                "    <div class='title'>Synthèse du dimensionnement</div>"
                "  </div>"
                "</div>",
                unsafe_allow_html=True,
            )
            c1, c2, c3, c4 = st.columns(4)
            c1.markdown(_tile("Panneaux (installés)", f"{summary['n_panels_installed']:.0f}"), unsafe_allow_html=True)
            c2.markdown(_tile("Panneaux (recommandés)", f"{summary['n_panels_required']:.1f}"), unsafe_allow_html=True)
            c3.markdown(_tile("Batteries (installées)", f"{summary['n_batteries_installed']:.0f}"), unsafe_allow_html=True)
            c4.markdown(_tile("Batteries (requises)", f"{summary['n_batteries_required']:.1f}"), unsafe_allow_html=True)

    else:
        st.markdown("# Paramètres")
        st.caption("Configurez le système (panneaux, batterie, tarifs).")

        st.markdown("<div class='sg-card'><h3>Compte</h3>", unsafe_allow_html=True)
        st.write(f"Utilisateur : **{st.session_state.get('username','—')}**")
        st.markdown("</div>", unsafe_allow_html=True)

        left, right = st.columns([1, 1])
        with left:
            st.markdown("<div class='sg-card'><h3>Tarifs & Soleil</h3>", unsafe_allow_html=True)
            with st.form("settings_tarifs"):
                price = st.number_input("Prix de l’électricité (DT/kWh)", min_value=0.0, value=float(st.session_state["set_price_eur_kwh"]), step=0.01)
                sun_hours = st.number_input(
                    "Irradiation (kWh/m²/j)",
                    min_value=0.1,
                    value=float(st.session_state["set_sun_hours"]),
                    step=0.1,
                )
                # OFFICIAL constraint: k must be between 0.55 and 0.75.
                k_loss = st.number_input(
                    "Coefficient pertes (k)",
                    min_value=0.55,
                    max_value=0.75,
                    value=float(st.session_state["set_k_loss"]),
                    step=0.01,
                )
                save1 = st.form_submit_button("Enregistrer", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
            if save1:
                st.session_state["set_price_eur_kwh"] = float(price)
                st.session_state["set_sun_hours"] = float(sun_hours)
                st.session_state["set_k_loss"] = float(k_loss)
                _force_persist_settings_to_db(int(user_id))
                st.rerun()

        with right:
            st.markdown("<div class='sg-card'><h3>Panneaux</h3>", unsafe_allow_html=True)
            panel_types = {
                "Monocristallin": 400.0,
                "Polycristallin": 330.0,
                "Film mince": 200.0,
            }
            with st.form("settings_pv"):
                ptype = st.selectbox("Type de panneau", options=list(panel_types.keys()), index=list(panel_types.keys()).index(str(st.session_state["set_panel_type"])) if str(st.session_state["set_panel_type"]) in panel_types else 0)
                pwr = st.number_input("Puissance d’un panneau (W)", min_value=50.0, value=float(st.session_state["set_panel_power_w"]), step=10.0)
                n_inst = st.number_input("Nombre de panneaux installés", min_value=0, value=int(st.session_state["set_panels_installed"]), step=1)
                apply_defaults = st.checkbox("Utiliser la puissance par défaut du type", value=False)
                save2 = st.form_submit_button("Enregistrer", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
            if save2:
                st.session_state["set_panel_type"] = str(ptype)
                st.session_state["set_panel_power_w"] = float(panel_types[ptype] if apply_defaults else pwr)
                st.session_state["set_panels_installed"] = int(n_inst)
                _force_persist_settings_to_db(int(user_id))
                st.rerun()

        st.markdown("<div class='sg-card'><h3>Batterie</h3>", unsafe_allow_html=True)
        # SOC: live slider (no need to click "Enregistrer")
        soc_slider(widget_key="soc_settings")
        st.caption("Le SOC est sauvegardé automatiquement.")

        with st.form("settings_battery"):
            btype = st.selectbox(
                "Type de batterie",
                options=["LiFePO4", "Plomb-acide", "NMC"],
                index=["LiFePO4", "Plomb-acide", "NMC"].index(str(st.session_state["set_battery_type"]))
                if str(st.session_state["set_battery_type"]) in ["LiFePO4", "Plomb-acide", "NMC"]
                else 0,
            )
            voltage = st.number_input(
                "Tension batterie (V)",
                min_value=6.0,
                value=float(st.session_state["set_battery_voltage_v"]),
                step=1.0,
            )
            cap_ah = st.number_input(
                "Capacité d’une batterie (Ah)",
                min_value=1.0,
                value=float(st.session_state["set_battery_capacity_ah"]),
                step=10.0,
            )
            n_batt = st.number_input(
                "Nombre de batteries installées",
                min_value=0,
                value=int(st.session_state["set_batteries_installed"]),
                step=1,
            )
            dod = st.number_input(
                "DOD (0–1)",
                min_value=0.1,
                max_value=1.0,
                value=float(st.session_state["set_dod"]),
                step=0.05,
            )
            eff = st.number_input(
                "Rendement (0–1)",
                min_value=0.1,
                max_value=1.0,
                value=float(st.session_state["set_efficiency"]),
                step=0.05,
            )
            save3 = st.form_submit_button("Enregistrer", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
        if save3:
            st.session_state["set_battery_type"] = str(btype)
            st.session_state["set_battery_voltage_v"] = float(voltage)
            st.session_state["set_battery_capacity_ah"] = float(cap_ah)
            st.session_state["set_batteries_installed"] = int(n_batt)
            st.session_state["set_dod"] = float(dod)
            st.session_state["set_efficiency"] = float(eff)
            _force_persist_settings_to_db(int(user_id))
            st.rerun()

        st.markdown("<div class='sg-card'><h3>Sauvegarde</h3>", unsafe_allow_html=True)
        st.caption("Si vous modifiez des champs et actualisez la page, cliquez ici pour forcer l’enregistrement dans SQLite.")
        if st.button("💾 Sauvegarder maintenant dans la base", use_container_width=True):
            _force_persist_settings_to_db(int(user_id))
            st.success("Paramètres sauvegardés.")
        st.markdown("</div>", unsafe_allow_html=True)

    # Final persist pass (captures widget-driven changes before refresh/navigation).
    _persist_settings_to_db(int(user_id))



if __name__ == "__main__":
    main()
