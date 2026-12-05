import sqlite3
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)
DB_FILE = "/tmp/betting_demo.db"

def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS wallet (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            balance REAL NOT NULL DEFAULT 5000.0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS bets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_name TEXT NOT NULL,
            pick TEXT NOT NULL,
            odds REAL NOT NULL,
            stake REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN'
        )
    """)
    row = conn.execute("SELECT balance FROM wallet WHERE id = 1").fetchone()
    if row is None:
        conn.execute("INSERT INTO wallet (id, balance) VALUES (1, 5000.0)")
    conn.commit()
    return conn

HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ApexPlay — Sportsbook Demo</title>
  <style>
    :root {
      --bg: #0b0f17;
      --card: #131a26;
      --card-2: #1a2436;
      --accent: #00e676;
      --text: #f3f6fb;
      --muted: #94a3b8;
      --border: rgba(255,255,255,0.08);
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; padding-bottom: 40px; }
    header {
      position: sticky; top: 0; z-index: 10;
      background: rgba(11, 15, 23, 0.92); backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
      padding: 14px 16px; display: flex; justify-content: space-between; align-items: center;
    }
    .brand { font-weight: 800; font-size: 1.1rem; }
    .brand span { color: var(--accent); }
    .wallet-pill {
      background: var(--card-2); border: 1px solid var(--border);
      padding: 7px 12px; border-radius: 999px; font-weight: 700; font-size: 0.9rem;
      color: var(--accent);
    }
    .container { max-width: 920px; margin: 18px auto; padding: 0 14px; display: grid; gap: 16px; }
    .hero {
      background: linear-gradient(135deg, #162238 0%, #0f1726 100%);
      border: 1px solid var(--border); border-radius: 16px; padding: 18px;
    }
    .hero h1 { font-size: 1.3rem; margin-bottom: 6px; }
    .hero p { color: var(--muted); font-size: 0.88rem; line-height: 1.4; }
    .grid { display: grid; gap: 16px; grid-template-columns: 1fr; }
    @media (min-width: 760px) { .grid { grid-template-columns: 1.3fr 1fr; } }
    .card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 16px; padding: 16px;
    }
    .card h2 { font-size: 1rem; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
    .match-item {
      background: var(--card-2); border: 1px solid var(--border);
      border-radius: 12px; padding: 12px; margin-bottom: 10px;
    }
    .match-title { font-weight: 700; font-size: 0.95rem; margin-bottom: 8px; }
    .odds-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .odd-btn {
      background: #101724; color: var(--text); border: 1px solid var(--border);
      padding: 9px; border-radius: 10px; cursor: pointer; font-weight: 600; font-size: 0.85rem;
    }
    .odd-btn.active { border-color: var(--accent); background: rgba(0, 230, 118, 0.14); color: var(--accent); }
    label { display: block; font-size: 0.8rem; color: var(--muted); margin: 10px 0 5px; }
    input {
      width: 100%; background: var(--card-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 10px; padding: 10px; font-size: 0.92rem;
    }
    .btn-primary {
      width: 100%; margin-top: 12px; background: var(--accent); color: #06110b;
      border: none; border-radius: 12px; padding: 11px; font-weight: 800; cursor: pointer; font-size: 0.95rem;
    }
    .btn-secondary {
      background: var(--card-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 10px; padding: 7px 10px; font-weight: 600; cursor: pointer; font-size: 0.8rem;
    }
    .bet-row {
      display: flex; justify-content: space-between; align-items: center;
      background: var(--card-2); border: 1px solid var(--border);
      border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; font-size: 0.85rem;
    }
    .badge { padding: 3px 8px; border-radius: 999px; font-size: 0.72rem; font-weight: 700; }
    .open { background: rgba(59, 130, 246, 0.2); color: #93c5fd; }
    .won { background: rgba(0, 230, 118, 0.2); color: var(--accent); }
    .lost { background: rgba(239, 68, 68, 0.2); color: #fca5a5; }
    .msg { margin-top: 10px; font-size: 0.85rem; color: var(--accent); min-height: 18px; }
  </style>
</head>
<body>
  <header>
    <div class="brand">APEX<span>PLAY</span> <small style="color:var(--muted);font-weight:500;">DEMO</small></div>
    <div class="wallet-pill" id="walletBox">₹5,000.00</div>
  </header>

  <div class="container">
    <div class="hero">
      <h1>Sportsbook & Virtual Wallet Demo</h1>
      <p>Free serverless prototype on Vercel. Demo balance and bets run in /tmp and reset on cold starts.</p>
    </div>

    <div class="grid">
      <div class="card">
        <h2>Live & Upcoming Matches</h2>
        <div class="match-item">
          <div class="match-title">India vs Australia — T20</div>
          <div class="odds-row">
            <button class="odd-btn" onclick="selectPick('India vs Australia — T20', 'India', 1.85, this)">India @ 1.85</button>
            <button class="odd-btn" onclick="selectPick('India vs Australia — T20', 'Australia', 2.05, this)">Australia @ 2.05</button>
          </div>
        </div>
        <div class="match-item">
          <div class="match-title">Real Madrid vs Arsenal — UCL</div>
          <div class="odds-row">
            <button class="odd-btn" onclick="selectPick('Real Madrid vs Arsenal — UCL', 'Real Madrid', 1.92, this)">Real Madrid @ 1.92</button>
            <button class="odd-btn" onclick="selectPick('Real Madrid vs Arsenal — UCL', 'Arsenal', 2.15, this)">Arsenal @ 2.15</button>
          </div>
        </div>
      </div>

      <div class="card">
        <h2>
          <span>Bet Slip</span>
          <button class="btn-secondary" onclick="topUp()">+ ₹1,000 Demo</button>
        </h2>
        <label>Selected Pick</label>
        <input id="pickInfo" type="text" readonly placeholder="Tap an odds button first" />
        <label>Stake (₹)</label>
        <input id="stakeInput" type="number" value="250" min="10" step="10" />
        <button class="btn-primary" onclick="placeBet()">Place Demo Bet</button>
        <div class="msg" id="statusMsg"></div>
      </div>
    </div>

    <div class="card">
      <h2>Recent Bets</h2>
      <div id="betsList">Loading...</div>
    </div>
  </div>

  <script>
    let currentBet = null;

    function selectPick(matchName, pick, odds, btn) {
      document.querySelectorAll('.odd-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentBet = { match_name: matchName, pick, odds };
      document.getElementById('pickInfo').value = `${pick} (${matchName}) @ ${odds}`;
    }

    async function refreshState() {
      try {
        const res = await fetch('/api/state');
        const data = await res.json();
        document.getElementById('walletBox').textContent = `₹${Number(data.balance || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
        const list = document.getElementById('betsList');
        const bets = data.bets || [];
        if (!bets.length) {
          list.innerHTML = '<p style="color:var(--muted);font-size:0.85rem;">No bets placed yet.</p>';
          return;
        }
        list.innerHTML = bets.map(b => `
          <div class="bet-row">
            <div>
              <strong>${b.pick}</strong> <span style="color:var(--muted);">(${b.match_name})</span><br/>
              <span style="color:var(--muted);">Stake: ₹${b.stake} • Odds: ${b.odds}</span>
            </div>
            <div style="display:flex;gap:6px;align-items:center;">
              <span class="badge ${String(b.status).toLowerCase()}">${b.status}</span>
              ${b.status === 'OPEN' ? `
                <button class="btn-secondary" onclick="settleBet(${b.id}, 'WON')">Win</button>
                <button class="btn-secondary" onclick="settleBet(${b.id}, 'LOST')">Lose</button>
              ` : ''}
            </div>
          </div>
        `).join('');
      } catch (e) {
        document.getElementById('betsList').innerHTML = '<p style="color:var(--muted);font-size:0.85rem;">Could not load state.</p>';
      }
    }

    async function topUp() {
      const res = await fetch('/api/topup', { method: 'POST' });
      const data = await res.json();
      document.getElementById('statusMsg').textContent = data.message || '';
      refreshState();
    }

    async function placeBet() {
      const stake = parseFloat(document.getElementById('stakeInput').value);
      if (!currentBet) {
        document.getElementById('statusMsg').textContent = 'Pehle koi odds select karein.';
        return;
      }
      const res = await fetch('/api/bet', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...currentBet, stake })
      });
      const data = await res.json();
      document.getElementById('statusMsg').textContent = data.message || data.error || '';
      refreshState();
    }

    async function settleBet(id, outcome) {
      const res = await fetch('/api/settle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, outcome })
      });
      const data = await res.json();
      document.getElementById('statusMsg').textContent = data.message || '';
      refreshState();
    }

    refreshState();
  </script>
</body>
</html>
"""

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def home(path):
    return render_template_string(HTML_PAGE)

@app.get("/api/state")
def api_state():
    conn = None
    try:
        conn = get_db()
        bal = conn.execute("SELECT balance FROM wallet WHERE id = 1").fetchone()["balance"]
        bets = [dict(r) for r in conn.execute("SELECT * FROM bets ORDER BY id DESC LIMIT 15").fetchall()]
        return jsonify({"balance": bal, "bets": bets})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.post("/api/topup")
def api_topup():
    conn = None
    try:
        conn = get_db()
        conn.execute("UPDATE wallet SET balance = balance + 1000.0 WHERE id = 1")
        conn.commit()
        return jsonify({"message": "₹1,000 demo balance add ho gaya."})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.post("/api/bet")
def api_bet():
    conn = None
    try:
        data = request.get_json(force=True) or {}
        match_name = str(data.get("match_name", "")).strip()
        pick = str(data.get("pick", "")).strip()
        odds = float(data.get("odds", 0))
        stake = float(data.get("stake", 0))

        if not match_name or not pick or odds <= 1 or stake <= 0:
            return jsonify({"error": "Invalid bet details."}), 400

        conn = get_db()
        bal = conn.execute("SELECT balance FROM wallet WHERE id = 1").fetchone()["balance"]
        if stake > bal:
            return jsonify({"error": "Insufficient demo balance."}), 400

        conn.execute("UPDATE wallet SET balance = balance - ? WHERE id = 1", (stake,))
        conn.execute(
            "INSERT INTO bets (match_name, pick, odds, stake, status) VALUES (?, ?, ?, ?, 'OPEN')",
            (match_name, pick, odds, stake),
        )
        conn.commit()
        return jsonify({"message": f"Bet placed: {pick} @ {odds} for ₹{stake}."})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.post("/api/settle")
def api_settle():
    conn = None
    try:
        data = request.get_json(force=True) or {}
        bet_id = int(data.get("id", 0))
        outcome = str(data.get("outcome", "")).upper()
        if outcome not in ("WON", "LOST"):
            return jsonify({"error": "Invalid outcome."}), 400

        conn = get_db()
        bet = conn.execute("SELECT * FROM bets WHERE id = ? AND status = 'OPEN'", (bet_id,)).fetchone()
        if not bet:
            return jsonify({"error": "Bet not found or already settled."}), 404

        if outcome == "WON":
            payout = round(bet["stake"] * bet["odds"], 2)
            conn.execute("UPDATE wallet SET balance = balance + ? WHERE id = 1", (payout,))
            msg = f"Bet WON! ₹{payout} wallet mein add hua."
        else:
            msg = "Bet LOST settled."

        conn.execute("UPDATE bets SET status = ? WHERE id = ?", (outcome, bet_id))
        conn.commit()
        return jsonify({"message": msg})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()
