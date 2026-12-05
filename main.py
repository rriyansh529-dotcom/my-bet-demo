from flask import Flask, request, jsonify, session, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = "super-secret-sportsbook-key-change-me"
DB_PATH = "/tmp/betting_pro.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_or_id TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 5000.0,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                sport TEXT NOT NULL,
                league TEXT NOT NULL,
                team_a TEXT NOT NULL,
                team_b TEXT NOT NULL,
                score TEXT NOT NULL,
                match_time TEXT NOT NULL,
                is_live INTEGER NOT NULL DEFAULT 1,
                odds_1 REAL NOT NULL,
                odds_x REAL,
                odds_2 REAL NOT NULL,
                extra_markets INTEGER NOT NULL DEFAULT 20,
                status TEXT NOT NULL DEFAULT 'OPEN'
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                match_id INTEGER NOT NULL,
                match_title TEXT NOT NULL,
                selection TEXT NOT NULL,
                stake REAL NOT NULL,
                odds REAL NOT NULL,
                potential_win REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'OPEN',
                created_at TEXT NOT NULL
            )
        """)
        count = conn.execute("SELECT COUNT(*) as c FROM matches").fetchone()["c"]
        if count == 0:
            seed = [
                ("Live", "Cricket", "ICC Women's Tour", "India A (Women)", "England A (Women)", "5/0 (0.4) | 195/5", "LIVE", 1, 1.79, 30.0, 2.064, 24, "OPEN"),
                ("Sports", "Cricket", "Big Bash League", "Melbourne Renegades", "Perth Scorchers", "Starts 14:40", "12/12 14:40", 0, 2.515, 25.0, 1.557, 38, "OPEN"),
                ("Live", "Football", "Premier League", "Arsenal", "Liverpool", "1 - 1 (64')", "LIVE", 1, 2.35, 3.20, 2.90, 62, "OPEN"),
                ("Sports", "Football", "UEFA Champions League", "Real Madrid", "Bayern Munich", "Starts 01:30", "13/12 01:30", 0, 1.92, 3.65, 3.80, 85, "OPEN"),
                ("Esports", "CS 2", "BLAST Premier", "NAVI", "Team Spirit", "11 - 9 (Map 2)", "LIVE", 1, 1.68, None, 2.12, 18, "OPEN"),
                ("Esports", "Dota 2", "ESL One", "Team Liquid", "Gaimin Gladiators", "1 - 0", "LIVE", 1, 1.85, None, 1.92, 15, "OPEN"),
                ("Live", "Tennis", "ATP Masters", "C. Alcaraz", "J. Sinner", "6-4, 3-4", "LIVE", 1, 1.90, None, 1.90, 19, "OPEN"),
            ]
            conn.executemany("""
                INSERT INTO matches (category, sport, league, team_a, team_b, score, match_time, is_live, odds_1, odds_x, odds_2, extra_markets, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, seed)

init_db()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>MELPRO Sports & Casino</title>
<style>
  :root {
    --dark: #18191b;
    --dark-2: #232528;
    --dark-3: #2f3237;
    --yellow: #f6b900;
    --yellow-hover: #ffca28;
    --light-bg: #f1f2f4;
    --white: #ffffff;
    --text-dark: #18191b;
    --text-muted: #767b82;
    --green: #16a34a;
    --red: #dc2626;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { background: var(--light-bg); color: var(--text-dark); padding-bottom: 105px; }

  /* Top App Download Strip */
  .top-strip {
    background: #fff;
    padding: 6px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid #e5e7eb;
    font-size: 12px;
  }
  .strip-left { display: flex; align-items: center; gap: 8px; }
  .mini-icon { background: #18191b; color: var(--yellow); font-weight: 900; padding: 4px 6px; border-radius: 5px; font-size: 10px; }
  .stars { color: #22c55e; font-size: 11px; }

  /* Main Dark Header */
  header {
    background: var(--dark);
    padding: 10px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    position: sticky;
    top: 0;
    z-index: 60;
  }
  .brand { display: flex; align-items: center; gap: 6px; font-size: 20px; font-weight: 900; font-style: italic; color: #fff; letter-spacing: 0.5px; cursor: pointer; }
  .brand span { color: var(--yellow); }
  .flag-badge { font-size: 15px; }
  .auth-btns { display: flex; gap: 8px; align-items: center; }
  .btn-login {
    background: var(--dark-3);
    color: #fff;
    border: none;
    padding: 8px 14px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  .btn-reg {
    background: var(--yellow);
    color: #111;
    border: none;
    padding: 8px 14px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
  }
  .user-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    background: var(--dark-2);
    padding: 5px 10px;
    border-radius: 6px;
    color: #fff;
    font-size: 13px;
  }
  .user-bal { color: var(--yellow); font-weight: 800; }

  /* Subheader Bar */
  .sub-header {
    background: var(--dark-2);
    padding: 8px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    color: #fff;
  }
  .sub-title { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 700; }
  .icon-btn {
    background: var(--dark-3);
    color: #fff;
    border: none;
    width: 34px;
    height: 34px;
    border-radius: 6px;
    font-size: 15px;
    cursor: pointer;
  }

  /* Sport Filter Bar */
  .sport-strip {
    background: var(--dark);
    padding: 8px 10px;
    display: flex;
    gap: 8px;
    overflow-x: auto;
  }
  .sport-tile {
    background: var(--dark-2);
    color: #fff;
    min-width: 74px;
    padding: 8px 6px;
    border-radius: 8px;
    text-align: center;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    border: 1px solid transparent;
    flex-shrink: 0;
  }
  .sport-tile.active { border-color: var(--yellow); color: var(--yellow); }
  .sport-tile div { font-size: 16px; margin-bottom: 3px; }

  /* Search Input */
  .search-wrap {
    padding: 10px 12px;
    display: flex;
    gap: 0;
  }
  .search-input {
    flex: 1;
    background: #fff;
    border: 1px solid #d1d5db;
    border-right: none;
    padding: 10px 12px;
    border-radius: 8px 0 0 8px;
    font-size: 13px;
    outline: none;
  }
  .search-btn {
    background: var(--dark-2);
    color: #fff;
    border: none;
    padding: 0 14px;
    border-radius: 0 8px 8px 0;
    font-size: 15px;
    cursor: pointer;
  }

  /* Promo Hero Banner */
  .hero-banner {
    margin: 6px 12px 12px;
    background: linear-gradient(120deg, #111315 45%, #b45309 100%);
    border-radius: 12px;
    padding: 18px 16px;
    color: #fff;
    position: relative;
    overflow: hidden;
  }
  .hero-tag { font-size: 11px; color: var(--yellow); font-weight: 700; text-transform: uppercase; }
  .hero-title { font-size: 18px; font-weight: 900; margin: 4px 0; }
  .hero-sub { font-size: 12px; color: #e5e7eb; margin-bottom: 12px; }

  /* Section Headings */
  .sec-head {
    padding: 6px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 15px;
    font-weight: 800;
  }
  .sec-more { font-size: 12px; color: var(--text-muted); font-weight: 600; cursor: pointer; }

  /* Horizontal Cards (Popular / Casino / Esports) */
  .h-scroll {
    display: flex;
    gap: 10px;
    overflow-x: auto;
    padding: 6px 12px 12px;
  }
  .game-card {
    min-width: 135px;
    height: 110px;
    border-radius: 10px;
    padding: 10px;
    color: #fff;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    font-weight: 800;
    font-size: 13px;
    flex-shrink: 0;
    cursor: pointer;
    box-shadow: 0 3px 8px rgba(0,0,0,0.15);
  }

  /* Match Odds Card (Melbet Light Card Style) */
  .match-card {
    background: #fff;
    margin: 0 12px 10px;
    border-radius: 10px;
    padding: 12px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
  }
  .m-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
    color: var(--text-muted);
    margin-bottom: 8px;
  }
  .badge-live {
    background: var(--yellow);
    color: #111;
    font-weight: 800;
    font-size: 10px;
    padding: 2px 6px;
    border-radius: 4px;
  }
  .team-line {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 14px;
    font-weight: 700;
    margin-bottom: 5px;
  }
  .m-sub { font-size: 11px; color: var(--text-muted); margin-bottom: 10px; }
  .odds-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(68px, 1fr));
    gap: 6px;
  }
  .odd-pill {
    background: #eceef1;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 7px 6px;
    text-align: center;
    cursor: pointer;
    transition: 0.15s;
  }
  .odd-pill:hover, .odd-pill.active {
    background: var(--yellow);
    color: #111;
  }
  .odd-lbl { font-size: 10px; color: var(--text-muted); font-weight: 700; display: block; }
  .odd-pill.active .odd-lbl { color: #111; }
  .odd-num { font-size: 13px; font-weight: 800; }

  /* Quick Bet Slip Bar (Above Bottom Nav) */
  .quick-slip-bar {
    position: fixed;
    bottom: 56px;
    left: 0;
    right: 0;
    background: #fff;
    border-top: 1px solid #d1d5db;
    padding: 8px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    z-index: 70;
    box-shadow: 0 -2px 10px rgba(0,0,0,0.08);
  }
  .slip-drawer {
    position: fixed;
    bottom: 56px;
    left: 0;
    right: 0;
    background: #18191b;
    color: #fff;
    border-top: 3px solid var(--yellow);
    padding: 14px;
    z-index: 80;
    display: none;
  }
  .slip-drawer.open { display: block; }

  /* Bottom 6-Tab Navigation */
  .bottom-nav {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    height: 56px;
    background: #fff;
    border-top: 1px solid #e5e7eb;
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    z-index: 90;
  }
  .b-tab {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-size: 10px;
    font-weight: 700;
    color: #4b5563;
    cursor: pointer;
    border-bottom: 3px solid transparent;
  }
  .b-tab.active { color: #111; border-bottom-color: var(--yellow); }
  .b-tab span { font-size: 16px; margin-bottom: 2px; }

  /* Login/Register & Menu Views */
  .view { display: none; }
  .view.active { display: block; }
  .auth-box {
    background: #fff;
    margin: 12px;
    border-radius: 12px;
    padding: 16px;
  }
  .auth-tabs { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 14px; }
  .auth-tab {
    padding: 10px;
    text-align: center;
    border-radius: 8px;
    font-weight: 700;
    font-size: 13px;
    background: #eceef1;
    cursor: pointer;
  }
  .auth-tab.active { background: var(--dark); color: #fff; }
  .inp {
    width: 100%;
    padding: 12px;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    margin-bottom: 10px;
    font-size: 14px;
    background: #f9fafb;
  }
  .menu-list { background: #fff; margin: 10px 12px; border-radius: 10px; overflow: hidden; }
  .menu-item {
    padding: 14px 16px;
    border-bottom: 1px solid #f1f2f4;
    display: flex;
    justify-content: space-between;
    font-weight: 600;
    font-size: 14px;
    cursor: pointer;
  }
</style>
</head>
<body>

<div class="top-strip">
  <div class="strip-left">
    <div class="mini-icon">MELPRO</div>
    <div>
      <strong>MelPro App</strong>
      <div class="stars">★★★★★</div>
    </div>
  </div>
  <div style="font-weight:800; font-size:11px;">WEB PRO ⬇</div>
</div>

<header>
  <div class="brand" onclick="switchView('home')">MEL<span>PRO</span> <span class="flag-badge">🇮🇳</span></div>
  <div id="header-guest" class="auth-btns">
    <button class="btn-login" onclick="openAuth('login')">Log in</button>
    <button class="btn-reg" onclick="openAuth('register')">Registration</button>
  </div>
  <div id="header-user" class="user-pill" style="display:none;">
    <span class="user-bal">₹<span id="u-bal">0.00</span></span>
    <button class="btn-reg" style="padding:4px 8px; font-size:11px;" onclick="depositFunds()">+₹1000</button>
  </div>
</header>

<!-- HOME / CASINO / SPORTS / LIVE / ESPORTS VIEW -->
<div id="view-main" class="view active">
  <div class="sub-header">
    <div class="sub-title" id="page-heading">🔥 Top & Live Events</div>
    <div style="display:flex; gap:6px;">
      <button class="icon-btn" onclick="document.getElementById('search-q').focus()">🔍</button>
      <button class="icon-btn" onclick="switchView('mybets')">🎫</button>
    </div>
  </div>

  <div class="sport-strip">
    <div class="sport-tile active" onclick="setSport('ALL', this)"><div>🔥</div>All</div>
    <div class="sport-tile" onclick="setSport('Cricket', this)"><div>🏏</div>Cricket</div>
    <div class="sport-tile" onclick="setSport('Football', this)"><div>⚽</div>Football</div>
    <div class="sport-tile" onclick="setSport('Tennis', this)"><div>🎾</div>Tennis</div>
    <div class="sport-tile" onclick="setSport('CS 2', this)"><div>🎮</div>CS 2</div>
    <div class="sport-tile" onclick="setSport('Dota 2', this)"><div>⚔️</div>Dota 2</div>
  </div>

  <div class="search-wrap">
    <input id="search-q" class="search-input" placeholder="Search for matches, competitions..." oninput="renderMatches()">
    <button class="search-btn" onclick="renderMatches()">🔍</button>
  </div>

  <div id="promo-area" class="hero-banner">
    <div class="hero-tag">CRICKET & ESPORTS FEST</div>
    <div class="hero-title">Play Smart — Instant Live Odds</div>
    <div class="hero-sub">Register in 1 click & get ₹5,000 demo welcome bonus</div>
    <button class="btn-reg" onclick="openAuth('register')">Find Out More</button>
  </div>

  <div id="casino-strip-area">
    <div class="sec-head">
      <span>🎰 Popular Games & Disciplines</span>
      <span class="sec-more" onclick="playInstantGame()">Play Demo »</span>
    </div>
    <div class="h-scroll">
      <div class="game-card" style="background:linear-gradient(135deg,#1e3a8a,#3b82f6);" onclick="playInstantGame('Aviator Crash')">
        <span>✈️ Aviator</span>
        <span style="font-size:11px; color:var(--yellow);">Instant Win</span>
      </div>
      <div class="game-card" style="background:linear-gradient(135deg,#7f1d1d,#ef4444);" onclick="setSport('CS 2')">
        <span>🎯 CS 2</span>
        <span style="font-size:11px; color:var(--yellow);">Esports Live</span>
      </div>
      <div class="game-card" style="background:linear-gradient(135deg,#14532d,#22c55e);" onclick="setSport('Cricket')">
        <span>🏏 Cricket TV</span>
        <span style="font-size:11px; color:var(--yellow);">In-Play</span>
      </div>
      <div class="game-card" style="background:linear-gradient(135deg,#4c1d95,#8b5cf6);" onclick="playInstantGame('Live Roulette')">
        <span>🎡 Live Casino</span>
        <span style="font-size:11px; color:var(--yellow);">24/7 Tables</span>
      </div>
    </div>
  </div>

  <div class="sec-head">
    <span id="list-label">🔥 Top Live & Upcoming</span>
    <span class="sec-more" id="match-counter">0 events</span>
  </div>
  <div id="matches-container"></div>
</div>

<!-- AUTH VIEW (LOG IN / REGISTRATION) -->
<div id="view-auth" class="view">
  <div class="sub-header">
    <div class="sub-title" onclick="switchView('home')" style="cursor:pointer;">← LOG IN / REGISTRATION</div>
  </div>
  <div class="auth-box">
    <div class="auth-tabs">
      <div id="tab-login" class="auth-tab active" onclick="setAuthMode('login')">Log in</div>
      <div id="tab-reg" class="auth-tab" onclick="setAuthMode('register')">Registration</div>
    </div>
    <input id="auth-id" class="inp" placeholder="E-mail, Phone or User ID*">
    <input id="auth-pass" type="password" class="inp" placeholder="Password*">
    <button id="auth-submit-btn" class="btn-reg" style="width:100%; padding:13px; font-size:14px;" onclick="submitAuth()">LOG IN</button>
    <p style="font-size:12px; color:var(--text-muted); text-align:center; margin-top:12px;">
      New accounts automatically receive <strong>₹5,000</strong> demo balance.
    </p>
  </div>
</div>

<!-- MY BETS VIEW -->
<div id="view-mybets" class="view">
  <div class="sub-header">
    <div class="sub-title" onclick="switchView('home')" style="cursor:pointer;">← My Bet History</div>
  </div>
  <div id="mybets-container" style="padding-top:10px;"></div>
</div>

<!-- MENU & ADMIN VIEW -->
<div id="view-menu" class="view">
  <div class="sub-header">
    <div class="sub-title">☰ Menu & Admin Controls</div>
  </div>
  <div class="menu-list">
    <div class="menu-item" onclick="switchView('home')"><span>🏠 Main Page</span><span>›</span></div>
    <div class="menu-item" onclick="switchCat('Live')"><span>🔴 Live Events</span><span>›</span></div>
    <div class="menu-item" onclick="switchCat('Sports')"><span>⚽ Sports Line</span><span>›</span></div>
    <div class="menu-item" onclick="switchCat('Esports')"><span>🎮 Esports</span><span>›</span></div>
    <div class="menu-item" onclick="switchView('mybets')"><span>🎫 My Bets</span><span>›</span></div>
    <div class="menu-item" id="logout-row" style="display:none; color:var(--red);" onclick="logoutUser()"><span>🚪 Log out</span><span>›</span></div>
  </div>

  <div class="auth-box">
    <h4 style="margin-bottom:10px;">⚙️ Admin: Add / Settle Matches</h4>
    <select id="adm-cat" class="inp">
      <option value="Live">Live</option>
      <option value="Sports">Sports</option>
      <option value="Esports">Esports</option>
    </select>
    <input id="adm-sport" class="inp" placeholder="Sport (Cricket, Football, CS 2)">
    <input id="adm-league" class="inp" placeholder="League (e.g. IPL 2026)">
    <input id="adm-ta" class="inp" placeholder="Team 1">
    <input id="adm-tb" class="inp" placeholder="Team 2">
    <input id="adm-score" class="inp" placeholder="Score / Time (e.g. 120/2 (14.1))">
    <div style="display:flex; gap:6px;">
      <input id="adm-o1" type="number" step="0.01" class="inp" placeholder="W1 (1.85)">
      <input id="adm-ox" type="number" step="0.01" class="inp" placeholder="Draw">
      <input id="adm-o2" type="number" step="0.01" class="inp" placeholder="W2 (2.05)">
    </div>
    <button class="btn-reg" style="width:100%; padding:11px;" onclick="adminAddMatch()">+ Publish Match</button>
    <div id="admin-settle-list" style="margin-top:14px;"></div>
  </div>
</div>

<!-- QUICK BET SLIP BAR -->
<div class="quick-slip-bar" onclick="toggleSlipDrawer()">
  <div style="font-size:13px; font-weight:700;">🎫 Quick bet slip ▲</div>
  <div id="slip-badge" style="background:#fef3c7; padding:4px 12px; border-radius:6px; font-weight:800; font-size:12px;">-</div>
</div>

<!-- EXPANDED BET SLIP DRAWER -->
<div class="slip-drawer" id="slip-drawer">
  <div style="display:flex; justify-content:space-between; margin-bottom:8px;">
    <strong style="color:var(--yellow);" id="d-match">No selection</strong>
    <span onclick="closeSlip()" style="cursor:pointer; font-size:18px;">✕</span>
  </div>
  <div style="font-size:12px; margin-bottom:10px;">
    Selection: <strong id="d-pick">-</strong> @ <strong style="color:var(--yellow);" id="d-odds">0.00</strong>
    &nbsp;|&nbsp; Win: <strong style="color:#4ade80;">₹<span id="d-win">0.00</span></strong>
  </div>
  <div style="display:flex; gap:8px;">
    <input id="d-stake" type="number" value="100" min="10" oninput="calcWin()" style="flex:1; padding:10px; border-radius:6px; border:none; font-weight:800;">
    <button class="btn-reg" style="padding:10px 18px;" onclick="confirmBet()">PLACE BET</button>
  </div>
</div>

<!-- BOTTOM 6-TAB NAVIGATION -->
<div class="bottom-nav">
  <div class="b-tab" id="nav-casino" onclick="switchCat('Casino')"><span>🎰</span>Casino</div>
  <div class="b-tab" id="nav-live" onclick="switchCat('Live')"><span>🔥</span>Live</div>
  <div class="b-tab active" id="nav-sports" onclick="switchCat('ALL')"><span>⚽</span>Sports</div>
  <div class="b-tab" id="nav-esports" onclick="switchCat('Esports')"><span>🎮</span>Esports</div>
  <div class="b-tab" id="nav-login" onclick="openAuth('login')"><span>👤</span><div id="nav-user-lbl">Log in</div></div>
  <div class="b-tab" id="nav-menu" onclick="switchView('menu')"><span>☰</span>Menu</div>
</div>

<script>
let state = { user: null, matches: [], bets: [] };
let filterCat = 'ALL';
let filterSport = 'ALL';
let authMode = 'login';
let slip = null;

async function sync() {
  const res = await fetch('/api/bootstrap');
  state = await res.json();

  if (state.user) {
    document.getElementById('header-guest').style.display = 'none';
    document.getElementById('header-user').style.display = 'flex';
    document.getElementById('u-bal').innerText = state.user.balance.toFixed(2);
    document.getElementById('nav-user-lbl').innerText = 'Account';
    document.getElementById('logout-row').style.display = 'flex';
  } else {
    document.getElementById('header-guest').style.display = 'flex';
    document.getElementById('header-user').style.display = 'none';
    document.getElementById('nav-user-lbl').innerText = 'Log in';
    document.getElementById('logout-row').style.display = 'none';
  }
  renderMatches();
  renderBets();
  renderAdminSettle();
}

function renderMatches() {
  const q = (document.getElementById('search-q').value || '').toLowerCase();
  let list = state.matches;
  if (filterCat !== 'ALL' && filterCat !== 'Casino') {
    list = list.filter(m => m.category === filterCat);
  }
  if (filterSport !== 'ALL') {
    list = list.filter(m => m.sport === filterSport);
  }
  if (q) {
    list = list.filter(m => (m.team_a + ' ' + m.team_b + ' ' + m.league).toLowerCase().includes(q));
  }
  document.getElementById('match-counter').innerText = list.length + ' events';
  const box = document.getElementById('matches-container');
  if (!list.length) {
    box.innerHTML = '<div class="match-card" style="text-align:center; color:#767b82;">No events found.</div>';
    return;
  }
  box.innerHTML = list.map(m => {
    const title = `${m.team_a} vs ${m.team_b}`;
    return `
      <div class="match-card">
        <div class="m-top">
          <span>${m.sport} • ${m.league}</span>
          ${m.is_live ? '<span class="badge-live">LIVE</span>' : `<span>${m.match_time}</span>`}
        </div>
        <div class="team-line"><span>${m.team_a}</span><span style="color:#16a34a; font-size:12px;">${m.score}</span></div>
        <div class="team-line"><span>${m.team_b}</span><span></span></div>
        <div class="m-sub">Full Time Result</div>
        <div class="odds-row">
          <div class="odd-pill" onclick="pickOdd(${m.id}, '${title}', '${m.team_a}', ${m.odds_1})">
            <span class="odd-lbl">W1</span>
            <span class="odd-num">${m.odds_1}</span>
          </div>
          ${m.odds_x ? `
          <div class="odd-pill" onclick="pickOdd(${m.id}, '${title}', 'Draw', ${m.odds_x})">
            <span class="odd-lbl">DRAW</span>
            <span class="odd-num">${m.odds_x}</span>
          </div>` : ''}
          <div class="odd-pill" onclick="pickOdd(${m.id}, '${title}', '${m.team_b}', ${m.odds_2})">
            <span class="odd-lbl">W2</span>
            <span class="odd-num">${m.odds_2}</span>
          </div>
          <div class="odd-pill" onclick="alert('${m.extra_markets} extra markets available in full feed')">
            <span class="odd-lbl">MORE</span>
            <span class="odd-num">+${m.extra_markets}</span>
          </div>
        </div>
      </div>
    `;
  }).join('');
}

function renderBets() {
  const box = document.getElementById('mybets-container');
  if (!state.user) {
    box.innerHTML = '<div class="match-card" style="text-align:center;">Please Log in to view your bets.</div>';
    return;
  }
  if (!state.bets.length) {
    box.innerHTML = '<div class="match-card" style="text-align:center; color:#767b82;">No bets placed yet.</div>';
    return;
  }
  box.innerHTML = state.bets.map(b => `
    <div class="match-card">
      <div class="m-top">
        <strong>${b.match_title}</strong>
        <span class="badge-live" style="background:${b.status==='WON'?'#16a34a':b.status==='LOST'?'#dc2626':'#f6b900'}; color:${b.status==='OPEN'?'#111':'#fff'};">${b.status}</span>
      </div>
      <div style="font-size:13px; margin-bottom:4px;">Pick: <strong>${b.selection}</strong> @ <strong>${b.odds}</strong></div>
      <div style="display:flex; justify-content:space-between; font-size:12px; color:#555;">
        <span>Stake: ₹${b.stake}</span>
        <span>Return: <strong>₹${b.potential_win}</strong></span>
      </div>
    </div>
  `).join('');
}

function renderAdminSettle() {
  const box = document.getElementById('admin-settle-list');
  box.innerHTML = state.matches.map(m => `
    <div style="border-top:1px solid #e5e7eb; padding:8px 0;">
      <div style="font-size:13px; font-weight:700; margin-bottom:6px;">${m.team_a} vs ${m.team_b}</div>
      <div style="display:flex; gap:6px; flex-wrap:wrap;">
        <button class="btn-reg" style="padding:5px 8px; font-size:11px;" onclick="settleMatch(${m.id}, '${m.team_a}')">${m.team_a} Wins</button>
        ${m.odds_x ? `<button class="btn-reg" style="padding:5px 8px; font-size:11px;" onclick="settleMatch(${m.id}, 'Draw')">Draw</button>` : ''}
        <button class="btn-reg" style="padding:5px 8px; font-size:11px;" onclick="settleMatch(${m.id}, '${m.team_b}')">${m.team_b} Wins</button>
      </div>
    </div>
  `).join('');
}

function pickOdd(matchId, matchTitle, selection, odds) {
  slip = { matchId, matchTitle, selection, odds };
  document.getElementById('slip-badge').innerText = '1 (' + odds + ')';
  document.getElementById('d-match').innerText = matchTitle;
  document.getElementById('d-pick').innerText = selection;
  document.getElementById('d-odds').innerText = odds;
  document.getElementById('slip-drawer').classList.add('open');
  calcWin();
}

function toggleSlipDrawer() {
  if (!slip) { alert('Tap any match odd (W1 / DRAW / W2) first'); return; }
  document.getElementById('slip-drawer').classList.toggle('open');
}

function closeSlip() {
  document.getElementById('slip-drawer').classList.remove('open');
}

function calcWin() {
  if (!slip) return;
  const st = parseFloat(document.getElementById('d-stake').value) || 0;
  document.getElementById('d-win').innerText = (st * slip.odds).toFixed(2);
}

async function confirmBet() {
  if (!state.user) {
    closeSlip();
    openAuth('login');
    return;
  }
  const stake = parseFloat(document.getElementById('d-stake').value);
  const res = await fetch('/api/bet', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ match_id: slip.matchId, selection: slip.selection, stake, odds: slip.odds })
  });
  const data = await res.json();
  if (!res.ok) { alert(data.detail); return; }
  slip = null;
  document.getElementById('slip-badge').innerText = '-';
  closeSlip();
  sync();
  alert('Bet placed successfully!');
}

function switchView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  if (name === 'home') document.getElementById('view-main').classList.add('active');
  else document.getElementById('view-' + name).classList.add('active');
}

function switchCat(cat) {
  filterCat = cat;
  filterSport = 'ALL';
  switchView('home');
  document.getElementById('page-heading').innerText = cat === 'ALL' ? '⚽ Sports' : '🔥 ' + cat;
  renderMatches();
}

function setSport(sp, el) {
  filterSport = sp;
  if (el) {
    document.querySelectorAll('.sport-tile').forEach(t => t.classList.remove('active'));
    el.classList.add('active');
  }
  renderMatches();
}

function openAuth(mode) {
  if (state.user && mode === 'login') { switchView('mybets'); return; }
  setAuthMode(mode);
  switchView('auth');
}

function setAuthMode(mode) {
  authMode = mode;
  document.getElementById('tab-login').classList.toggle('active', mode === 'login');
  document.getElementById('tab-reg').classList.toggle('active', mode === 'register');
  document.getElementById('auth-submit-btn').innerText = mode === 'login' ? 'LOG IN' : 'REGISTER NOW';
}

async function submitAuth() {
  const email_or_id = document.getElementById('auth-id').value.trim();
  const password = document.getElementById('auth-pass').value.trim();
  if (!email_or_id || !password) { alert('Enter ID/Email and password'); return; }
  const res = await fetch('/api/' + authMode, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ email_or_id, password })
  });
  const data = await res.json();
  if (!res.ok) { alert(data.detail); return; }
  await sync();
  switchView('home');
}

async function logoutUser() {
  await fetch('/api/logout', { method: 'POST' });
  await sync();
  switchView('home');
}

async function depositFunds() {
  await fetch('/api/deposit', { method: 'POST' });
  sync();
}

async function playInstantGame(name) {
  if (!state.user) { openAuth('login'); return; }
  const res = await fetch('/api/instant-game', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ game: name || 'Aviator' })
  });
  const d = await res.json();
  alert(d.message);
  sync();
}

async function adminAddMatch() {
  const payload = {
    category: document.getElementById('adm-cat').value,
    sport: document.getElementById('adm-sport').value || 'Cricket',
    league: document.getElementById('adm-league').value || 'Pro League',
    team_a: document.getElementById('adm-ta').value,
    team_b: document.getElementById('adm-tb').value,
    score: document.getElementById('adm-score').value || 'LIVE',
    odds_1: parseFloat(document.getElementById('adm-o1').value),
    odds_x: document.getElementById('adm-ox').value ? parseFloat(document.getElementById('adm-ox').value) : null,
    odds_2: parseFloat(document.getElementById('adm-o2').value)
  };
  if (!payload.team_a || !payload.team_b || !payload.odds_1 || !payload.odds_2) {
    alert('Fill Team 1, Team 2 and Odds');
    return;
  }
  await fetch('/api/matches', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  sync();
  alert('Match published!');
}

async function settleMatch(matchId, winner) {
  await fetch('/api/settle', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ match_id: matchId, winner })
  });
  sync();
}

sync();
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/bootstrap")
def bootstrap():
    with get_conn() as conn:
        user_data = None
        bets_data = []
        if "user_id" in session:
            u = conn.execute("SELECT id, email_or_id, balance FROM users WHERE id = ?", (session["user_id"],)).fetchone()
            if u:
                user_data = dict(u)
                bets = conn.execute("SELECT * FROM bets WHERE user_id = ? ORDER BY id DESC LIMIT 30", (u["id"],)).fetchall()
                bets_data = [dict(b) for b in bets]
        matches = conn.execute("SELECT * FROM matches WHERE status = 'OPEN' ORDER BY id DESC").fetchall()
        return jsonify({
            "user": user_data,
            "matches": [dict(m) for m in matches],
            "bets": bets_data
        })

@app.route("/api/register", methods=["POST"])
def register():
    d = request.get_json()
    uid = d["email_or_id"]
    pw = d["password"]
    with get_conn() as conn:
        exists = conn.execute("SELECT id FROM users WHERE email_or_id = ?", (uid,)).fetchone()
        if exists:
            return jsonify({"detail": "Account already exists, please Log in"}), 400
        cur = conn.execute(
            "INSERT INTO users (email_or_id, password_hash, balance, created_at) VALUES (?, ?, 5000.0, ?)",
            (uid, generate_password_hash(pw), datetime.now().isoformat())
        )
        conn.commit()
        session["user_id"] = cur.lastrowid
    return jsonify({"ok": True})

@app.route("/api/login", methods=["POST"])
def login():
    d = request.get_json()
    with get_conn() as conn:
        u = conn.execute("SELECT * FROM users WHERE email_or_id = ?", (d["email_or_id"],)).fetchone()
        if not u or not check_password_hash(u["password_hash"], d["password"]):
            return jsonify({"detail": "Invalid credentials"}), 401
        session["user_id"] = u["id"]
    return jsonify({"ok": True})

@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"ok": True})

@app.route("/api/deposit", methods=["POST"])
def deposit():
    if "user_id" not in session:
        return jsonify({"detail": "Unauthorized"}), 401
    with get_conn() as conn:
        conn.execute("UPDATE users SET balance = balance + 1000 WHERE id = ?", (session["user_id"],))
        conn.commit()
    return jsonify({"ok": True})

@app.route("/api/bet", methods=["POST"])
def place_bet():
    if "user_id" not in session:
        return jsonify({"detail": "Please log in first"}), 401
    d = request.get_json()
    stake = float(d["stake"])
    odds = float(d["odds"])
    if stake < 10:
        return jsonify({"detail": "Minimum bet ₹10"}), 400

    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        u = conn.execute("SELECT balance FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        m = conn.execute("SELECT * FROM matches WHERE id = ? AND status = 'OPEN'", (int(d["match_id"]),)).fetchone()
        if not m:
            conn.rollback()
            return jsonify({"detail": "Market closed"}), 400
        if u["balance"] < stake:
            conn.rollback()
            return jsonify({"detail": "Insufficient balance"}), 400

        pot = round(stake * odds, 2)
        title = f"{m['team_a']} vs {m['team_b']}"
        conn.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (stake, session["user_id"]))
        conn.execute("""
            INSERT INTO bets (user_id, match_id, match_title, selection, stake, odds, potential_win, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
        """, (session["user_id"], m["id"], title, d["selection"], stake, odds, pot, datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit()
    return jsonify({"ok": True})

@app.route("/api/instant-game", methods=["POST"])
def instant_game():
    import random
    if "user_id" not in session:
        return jsonify({"detail": "Log in first"}), 401
    stake = 100.0
    with get_conn() as conn:
        u = conn.execute("SELECT balance FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if u["balance"] < stake:
            return jsonify({"message": "Insufficient balance (₹100 needed)"}), 400
        win = random.choice([True, False])
        if win:
            conn.execute("UPDATE users SET balance = balance + 100 WHERE id = ?", (session["user_id"],))
            msg = "You won ₹200 (2.0x) in demo round!"
        else:
            conn.execute("UPDATE users SET balance = balance - 100 WHERE id = ?", (session["user_id"],))
            msg = "Crashed at 1.12x! Lost ₹100 demo stake."
        conn.commit()
    return jsonify({"message": msg})

@app.route("/api/matches", methods=["POST"])
def add_match():
    d = request.get_json()
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO matches (category, sport, league, team_a, team_b, score, match_time, is_live, odds_1, odds_x, odds_2, extra_markets, status)
            VALUES (?, ?, ?, ?, ?, ?, 'LIVE', 1, ?, ?, ?, 25, 'OPEN')
        """, (d["category"], d["sport"], d["league"], d["team_a"], d["team_b"], d["score"], d["odds_1"], d["odds_x"], d["odds_2"]))
        conn.commit()
    return jsonify({"ok": True})

@app.route("/api/settle", methods=["POST"])
def settle():
    d = request.get_json()
    mid = int(d["match_id"])
    winner = d["winner"]
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE matches SET status = 'SETTLED' WHERE id = ?", (mid,))
        bets = conn.execute("SELECT * FROM bets WHERE match_id = ? AND status = 'OPEN'", (mid,)).fetchall()
        for b in bets:
            if b["selection"] == winner:
                conn.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (b["potential_win"], b["user_id"]))
                conn.execute("UPDATE bets SET status = 'WON' WHERE id = ?", (b["id"],))
            else:
                conn.execute("UPDATE bets SET status = 'LOST' WHERE id = ?", (b["id"],))
        conn.commit()
    return jsonify({"ok": True})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
