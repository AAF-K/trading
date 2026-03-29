from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, request, redirect, url_for, jsonify, Response, send_file
from database import (
    init_db, sla_trade_op, haal_alle_trades_op, haal_trade_op,
    update_trade_resultaat, haal_stats_op, verwijder_trade,
    update_ai_analyse, haal_week_trades_op, sla_weekrapport_op,
    haal_weekrapporten_op, update_trade, haal_equity_curve
)
from ai import (
    pre_trade_check, post_trade_analysis, deep_trade_analysis,
    fetch_market_news, fetch_market_news, weekly_coaching_report,
    check_api_status
)
from datetime import datetime, timedelta
import logging
import csv
import io
import os
import secrets

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))

with app.app_context():
    init_db()


@app.route('/')
def dashboard():
    filter_type = request.args.get('filter', None)
    trades = haal_alle_trades_op(filter_resultaat=filter_type)
    stats = haal_stats_op()
    return render_template('index.html', trades=trades, stats=stats, active_filter=filter_type)


@app.route('/nieuwe-trade', methods=['GET', 'POST'])
def nieuwe_trade():
    if request.method == 'POST':
        try:
            trade_data = {
                'datum': request.form.get('datum'),
                'richting': request.form.get('richting'),
                'entry': request.form.get('entry'),
                'stop_loss': request.form.get('stop_loss'),
                'take_profit': request.form.get('take_profit'),
                'lot_size': request.form.get('lot_size', 0.01),
                'trend_4h': request.form.get('trend_4h'),
                'trend_1h': request.form.get('trend_1h'),
                'stoch_rsi': request.form.get('stoch_rsi'),
                'setup_omschrijving': request.form.get('setup_omschrijving'),
                'emotie_voor': request.form.get('emotie_voor'),
                'nieuws_aanwezig': 1 if request.form.get('nieuws_aanwezig') else 0,
            }
            ai_result = pre_trade_check(trade_data)
            trade_data['ai_pre_analyse'] = ai_result.get('analyse', '') if isinstance(ai_result, dict) else (ai_result or '')
            trade_id = sla_trade_op(trade_data)
            return redirect(url_for('trade_detail', trade_id=trade_id))
        except Exception as e:
            logging.error(f"Error saving trade: {e}")
            nu = datetime.now().strftime('%Y-%m-%dT%H:%M')
            return render_template('new_trade.html', nu=nu, error=str(e))
    nu = datetime.now().strftime('%Y-%m-%dT%H:%M')
    return render_template('new_trade.html', nu=nu)


@app.route('/trade/<int:trade_id>')
def trade_detail(trade_id):
    trade = haal_trade_op(trade_id)
    if not trade:
        return redirect(url_for('dashboard'))
    return render_template('trade_detail.html', trade=trade)


@app.route('/trade/<int:trade_id>/sluit', methods=['POST'])
def sluit_trade(trade_id):
    trade = haal_trade_op(trade_id)
    if not trade:
        return redirect(url_for('dashboard'))
    resultaat_data = {
        'resultaat': request.form.get('resultaat'),
        'winst_verlies': request.form.get('winst_verlies'),
        'exit_prijs': request.form.get('exit_prijs'),
        'emotie_na': request.form.get('emotie_na'),
        'trade_notitie': request.form.get('trade_notitie'),
    }
    trade_dict = dict(trade)
    trade_dict.update(resultaat_data)
    ai_analyse = post_trade_analysis(trade_dict)
    resultaat_data['ai_post_analyse'] = ai_analyse
    update_trade_resultaat(trade_id, resultaat_data)
    return redirect(url_for('trade_detail', trade_id=trade_id))


@app.route('/trade/<int:trade_id>/verwijder', methods=['POST'])
def verwijder_trade_route(trade_id):
    verwijder_trade(trade_id)
    return redirect(url_for('dashboard'))


@app.route('/api/pre-check', methods=['POST'])
def api_pre_check():
    try:
        data = request.get_json() or request.form.to_dict()
        result = pre_trade_check(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/deep-analyse/<int:trade_id>', methods=['POST'])
def api_deep_analyse(trade_id):
    trade = haal_trade_op(trade_id)
    if not trade:
        return jsonify({'error': 'Trade niet gevonden'}), 404
    trade_dict = dict(trade)
    nieuws = fetch_market_news(trade_dict)
    analyse = deep_trade_analysis(trade_dict, nieuws)
    if analyse:
        update_ai_analyse(trade_id, 'ai_post_analyse', analyse)
    return jsonify({
        'analyse': analyse or 'Analyse niet beschikbaar',
        'nieuws': nieuws or 'Geen nieuws beschikbaar'
    })


@app.route('/api/nieuws')
def api_nieuws():
    datum = request.args.get('datum')
    nieuws = fetch_market_news(datum)
    return jsonify({'nieuws': nieuws or 'Geen nieuws beschikbaar'})


@app.route('/weekrapport')
def weekrapport():
    rapporten = haal_weekrapporten_op()
    today = datetime.now()
    today_monday = (today - timedelta(days=today.weekday())).strftime('%Y-%m-%d')
    return render_template('weekrapport.html', rapporten=rapporten, today_monday=today_monday)


@app.route('/weekrapport/genereer', methods=['POST'])
def genereer_rapport():
    week_start = request.form.get('week_start')
    if not week_start:
        today = datetime.now()
        week_start = (today - timedelta(days=today.weekday())).strftime('%Y-%m-%d')
    week_eind = (datetime.strptime(week_start, '%Y-%m-%d') + timedelta(days=6)).strftime('%Y-%m-%d')
    trades = haal_week_trades_op(week_start)
    rapport = weekly_coaching_report(trades)
    wins = sum(1 for t in trades if t['resultaat'] == 'Win')
    losses = sum(1 for t in trades if t['resultaat'] == 'Loss')
    pnl = sum(t['winst_verlies'] or 0 for t in trades if t['winst_verlies'])
    gesloten = wins + losses
    winrate = round(wins / gesloten * 100, 1) if gesloten > 0 else 0
    sla_weekrapport_op(week_start, week_eind, rapport, {
        'totaal': len(trades), 'wins': wins, 'losses': losses,
        'pnl': round(pnl, 2), 'winrate': winrate
    })
    return redirect(url_for('weekrapport'))


@app.route('/api/status')
def api_status():
    return jsonify(check_api_status())


@app.route('/stats')
def stats_pagina():
    stats = haal_stats_op()
    return render_template('stats.html', stats=stats)


# ─── Quick Trade (simpele modus) ───
@app.route('/quick', methods=['GET', 'POST'])
def quick_trade():
    if request.method == 'POST':
        try:
            trade_data = {
                'datum': datetime.now().strftime('%Y-%m-%d %H:%M'),
                'richting': request.form.get('richting'),
                'entry': request.form.get('entry'),
                'stop_loss': request.form.get('stop_loss'),
                'take_profit': request.form.get('take_profit'),
                'lot_size': request.form.get('lot_size', 0.01),
                'emotie_voor': request.form.get('emotie_voor', 'Rustig'),
                'nieuws_aanwezig': 0,
            }
            ai_result = pre_trade_check(trade_data)
            trade_data['ai_pre_analyse'] = ai_result.get('analyse', '') if isinstance(ai_result, dict) else (ai_result or '')
            trade_id = sla_trade_op(trade_data)
            return redirect(url_for('trade_detail', trade_id=trade_id))
        except Exception as e:
            logging.error(f"Quick trade error: {e}")
    return render_template('quick_trade.html')


# ─── Trade Bewerken ───
@app.route('/trade/<int:trade_id>/edit', methods=['GET', 'POST'])
def edit_trade(trade_id):
    trade = haal_trade_op(trade_id)
    if not trade:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        updates = {
            'entry': request.form.get('entry'),
            'stop_loss': request.form.get('stop_loss'),
            'take_profit': request.form.get('take_profit'),
            'lot_size': request.form.get('lot_size'),
            'trend_4h': request.form.get('trend_4h'),
            'trend_1h': request.form.get('trend_1h'),
            'stoch_rsi': request.form.get('stoch_rsi'),
            'setup_omschrijving': request.form.get('setup_omschrijving'),
        }
        update_trade(trade_id, updates)
        return redirect(url_for('trade_detail', trade_id=trade_id))

    return render_template('edit_trade.html', trade=trade)


# ─── Export CSV ───
@app.route('/export/csv')
def export_csv():
    trades = haal_alle_trades_op(limit=9999)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'ID', 'Datum', 'Instrument', 'Richting', 'Entry', 'SL', 'TP',
        'Lot Size', 'R:R', '4H Trend', '1H Trend', 'Stoch RSI',
        'Emotie Voor', 'Nieuws', 'Resultaat', 'P&L', 'Exit',
        'Emotie Na', 'Notitie'
    ])
    for t in trades:
        writer.writerow([
            t['id'], t['datum'], t['instrument'], t['richting'],
            t['entry'], t['stop_loss'], t['take_profit'],
            t['lot_size'], t['risk_reward'], t['trend_4h'], t['trend_1h'],
            t['stoch_rsi'], t['emotie_voor'],
            'Ja' if t['nieuws_aanwezig'] else 'Nee',
            t['resultaat'], t['winst_verlies'], t['exit_prijs'],
            t['emotie_na'], t['trade_notitie']
        ])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment;filename=trades_{datetime.now().strftime("%Y%m%d")}.csv'}
    )


# ─── Equity Curve Data (JSON) ───
@app.route('/api/equity-curve')
def api_equity_curve():
    data = haal_equity_curve()
    return jsonify(data)


# ─── PWA Manifest ───
@app.route('/manifest.json')
def manifest():
    return jsonify({
        "name": "AI Trading Journal",
        "short_name": "TradeJournal",
        "description": "XAUUSD AI Trading Journal",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#080810",
        "theme_color": "#00ff88",
        "icons": [
            {
                "src": "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='80' font-size='80'>📊</text></svg>",
                "sizes": "any",
                "type": "image/svg+xml"
            }
        ]
    })


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5001, debug=False)
