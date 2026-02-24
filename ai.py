"""
AI Trading Coach — ai.py
========================
Single-model setup: Claude (Anthropic) for all AI features:
  - Pre-trade check, post-trade analysis, deep analysis, weekly coaching report.
  Ollama and Perplexity are optional (not used when only Claude is configured).

All functions return plain text analysis strings.
Graceful fallback: if Claude is unreachable, returns a helpful message instead of crashing.
"""

import os
import json
import requests
from datetime import datetime, timedelta

# ─── CONFIG ───
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:14b")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
PERPLEXITY_API_KEY = os.environ.get("PERPLEXITY_API_KEY", "")


# ═══════════════════════════════════════════
#  OLLAMA (LOCAL) — Free, private, fast
# ═══════════════════════════════════════════

def _ollama_chat(prompt, system="Je bent een trading coach die in het Nederlands antwoordt. Wees kort, direct en concreet."):
    try:
        resp = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt}
                ],
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 800}
            },
            timeout=120
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except requests.exceptions.ConnectionError:
        return "⚠️ Ollama is niet bereikbaar. Start Ollama met: `ollama serve`"
    except requests.exceptions.Timeout:
        return "⚠️ Ollama timeout — het model is mogelijk nog aan het laden."
    except Exception as e:
        return f"⚠️ Ollama error: {str(e)}"


def pre_trade_check(trade_data):
    """Pre-trade AI validation against strategy rules."""
    try:
        entry = float(trade_data.get('entry') or 0)
        sl = float(trade_data.get('stop_loss') or 0)
        tp = float(trade_data.get('take_profit') or 0)
        risk = abs(entry - sl)
        reward = abs(tp - entry)
        rr_ratio = round(reward / risk, 2) if risk > 0 else 0
    except (ValueError, ZeroDivisionError):
        rr_ratio = 0

    prompt = f"""Je bent een strenge trading coach. Beoordeel deze trade setup.

TRADING PLAN REGELS:
- Instrument: alleen XAUUSD
- Minimaal R:R ratio van 1:2
- Stoch RSI bevestiging vereist (Oversold voor Long, Overbought voor Short)
- 4H en 1H trend moeten aligned zijn met de richting
- Geen trading tijdens belangrijk nieuws
- Emoties FOMO of Gehaast → extra voorzichtig

TRADE SETUP:
- Richting: {trade_data.get('richting', '?')}
- Entry: {trade_data.get('entry', '?')}
- Stop Loss: {trade_data.get('stop_loss', '?')}
- Take Profit: {trade_data.get('take_profit', '?')}
- Lot Size: {trade_data.get('lot_size', '?')}
- R:R Ratio: 1:{rr_ratio}
- 4H Trend: {trade_data.get('trend_4h', '?')}
- 1H Trend: {trade_data.get('trend_1h', '?')}
- Stoch RSI: {trade_data.get('stoch_rsi', '?')}
- Emotie: {trade_data.get('emotie_voor', '?')}
- Nieuws aanwezig: {'Ja' if trade_data.get('nieuws_aanwezig') else 'Nee'}

Geef je beoordeling in dit format:
VERDICT: [✅ APPROVED / ⚠️ WARNING / 🛑 REJECTED]

CHECKLIST:
- R:R Ratio: [✅/❌] ...
- Trend Alignment: [✅/❌] ...
- Stoch RSI: [✅/❌] ...
- Emotie: [✅/❌] ...
- Nieuws: [✅/❌] ...

ADVIES: (1-2 zinnen max)"""
    return _claude_chat(prompt)


def post_trade_analysis(trade_data):
    """Post-trade AI analysis after closing a trade."""
    prompt = f"""Analyseer deze afgesloten trade en geef concrete feedback.

TRADE INFO:
- Richting: {trade_data.get('richting', '?')}
- Entry: {trade_data.get('entry', '?')} → Exit: {trade_data.get('exit_prijs', '?')}
- Stop Loss: {trade_data.get('stop_loss', '?')} | Take Profit: {trade_data.get('take_profit', '?')}
- Resultaat: {trade_data.get('resultaat', '?')}
- Winst/Verlies: ${trade_data.get('winst_verlies', '?')}

SETUP:
- 4H Trend: {trade_data.get('trend_4h', '?')} | 1H Trend: {trade_data.get('trend_1h', '?')}
- Stoch RSI: {trade_data.get('stoch_rsi', '?')}
- Setup notitie: {trade_data.get('setup_omschrijving', '?')}

PSYCHOLOGIE:
- Emotie voor: {trade_data.get('emotie_voor', '?')}
- Emotie na: {trade_data.get('emotie_na', '?')}
- Notitie: {trade_data.get('trade_notitie', '?')}

Geef je analyse:
1. BEOORDELING: Was dit een goede trade ongeacht het resultaat? (plan gevolgd?)
2. WAT GING GOED: (1-2 punten)
3. WAT KAN BETER: (1-2 concrete verbeterpunten)
4. PATROON: Herken je een emotioneel of technisch patroon?"""
    return _claude_chat(prompt)


# ═══════════════════════════════════════════
#  PERPLEXITY API — Real-time news search
# ═══════════════════════════════════════════

def fetch_market_news(context="XAUUSD gold price movement today"):
    if not PERPLEXITY_API_KEY:
        return "Geen real-time nieuws opgehaald (Perplexity niet in gebruik). Focus op trade- en gedragsanalyse."
    try:
        resp = requests.post(
            "https://api.perplexity.ai/chat/completions",
            headers={
                "Authorization": f"Bearer {PERPLEXITY_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "sonar",
                "messages": [
                    {"role": "system", "content": "Je bent een financieel nieuws analyst. Geef een kort overzicht van het belangrijkste recente nieuws dat de goudprijs (XAUUSD) beïnvloedt. Focus op: Fed beslissingen, CPI/NFP data, geopolitiek, dollar sterkte. Antwoord in het Nederlands, max 200 woorden."},
                    {"role": "user", "content": context}
                ],
                "max_tokens": 500
            },
            timeout=30
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ Perplexity nieuws ophalen mislukt: {str(e)}"


# ═══════════════════════════════════════════
#  CLAUDE API — Deep analysis + news context
# ═══════════════════════════════════════════

def _claude_chat(prompt, system="Je bent een elite trading coach en psycholoog. Antwoord in het Nederlands."):
    if not ANTHROPIC_API_KEY:
        return "⚠️ Anthropic API key niet geconfigureerd. Set ANTHROPIC_API_KEY in je environment."
    try:
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 1500,
                "system": system,
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=60
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]
    except Exception as e:
        return f"⚠️ Claude API error: {str(e)}"


def deep_trade_analysis(trade_data, news_context=None):
    """Deep analysis using Claude API; optional market news if Perplexity is configured."""
    if news_context is None:
        news_context = fetch_market_news(
            f"XAUUSD gold news on {trade_data.get('datum', '')}, important economic events"
        )

    prompt = f"""Analyseer deze trade met marktcontext.

TRADE:
- Richting: {trade_data.get('richting', '?')}
- Entry: {trade_data.get('entry', '?')} → Exit: {trade_data.get('exit_prijs', '?')}
- SL: {trade_data.get('stop_loss', '?')} | TP: {trade_data.get('take_profit', '?')}
- Resultaat: {trade_data.get('resultaat', '?')} | P&L: ${trade_data.get('winst_verlies', '?')}
- Emotie voor: {trade_data.get('emotie_voor', '?')} | Emotie na: {trade_data.get('emotie_na', '?')}

MARKT NIEUWS:
{news_context}

Beantwoord:
1. Was het resultaat beïnvloed door nieuws/externe factoren of door de trader zelf?
2. Was deze trade een goede beslissing los van het resultaat?
3. Geef 2 concrete lessen voor vergelijkbare trades in de toekomst."""
    return _claude_chat(prompt)


def weekly_coaching_report(trades_data, stats):
    """Generate weekly coaching report using Claude API."""
    if not trades_data:
        return "Geen trades deze week om te analyseren."

    trades_summary = ""
    for i, t in enumerate(trades_data, 1):
        trades_summary += f"""
Trade #{i}: {t.get('richting', '?')} @ {t.get('entry', '?')}
  Resultaat: {t.get('resultaat', 'Open')} | P&L: ${t.get('winst_verlies', '?')}
  Emotie voor: {t.get('emotie_voor', '?')} | Emotie na: {t.get('emotie_na', '?')}
  Setup: {t.get('setup_omschrijving', '-')}
  Notitie: {t.get('trade_notitie', '-')}
"""

    total = max(stats.get('totaal_trades', 1), 1)
    winrate = round((stats.get('wins', 0) / total) * 100)

    prompt = f"""Maak een weekrapport als trading coach.

WEEK STATS:
- Totaal trades: {stats.get('totaal_trades', 0)}
- Wins: {stats.get('wins', 0)} | Losses: {stats.get('losses', 0)}
- Winrate: {winrate}%
- Totaal P&L: ${stats.get('totaal_pnl', 0)}
- Gemiddeld per trade: ${stats.get('gemiddeld_pnl', 0)}

ALLE TRADES:
{trades_summary}

Maak een rapport met deze structuur:

📊 WEEK SAMENVATTING
- Korte samenvatting van de week in 2-3 zinnen

💪 WAT GING GOED
- Top 2-3 positieve punten

⚠️ AANDACHTSPUNTEN
- Top 2-3 verbeterpunten

🧠 PSYCHOLOGIE ANALYSE
- Emotie patronen (welke emoties → welke resultaten)
- Wanneer trade je het best?

📋 ACTIEPLAN VOLGENDE WEEK
- 3 concrete, meetbare acties

Wees direct, eerlijk en motiverend."""
    return _claude_chat(prompt, system="Je bent een elite trading coach en performance psycholoog. Je combineert data-analyse met psychologisch inzicht. Antwoord in het Nederlands. Wees streng maar motiverend.")


# ═══════════════════════════════════════════
#  UTILITY
# ═══════════════════════════════════════════

def check_ollama_status():
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        if any(OLLAMA_MODEL.split(":")[0] in m for m in models):
            return {"status": "online", "model": OLLAMA_MODEL, "models": models}
        return {"status": "model_missing", "model": OLLAMA_MODEL, "models": models}
    except:
        return {"status": "offline", "model": OLLAMA_MODEL, "models": []}


def check_api_status():
    return {
        "ollama": None,
        "ollama_model": "niet in gebruik (alleen Claude)",
        "claude": "configured" if ANTHROPIC_API_KEY else "not_configured",
        "perplexity": "configured" if PERPLEXITY_API_KEY else None
    }
