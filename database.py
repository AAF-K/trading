import sqlite3
from datetime import datetime, timedelta

DATABASE = 'trading_journal.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            datum TEXT NOT NULL,
            instrument TEXT DEFAULT 'XAUUSD',
            richting TEXT NOT NULL,
            entry REAL,
            stop_loss REAL,
            take_profit REAL,
            lot_size REAL DEFAULT 0.01,
            trend_4h TEXT,
            trend_1h TEXT,
            stoch_rsi TEXT,
            setup_omschrijving TEXT,
            emotie_voor TEXT,
            nieuws_aanwezig INTEGER DEFAULT 0,
            resultaat TEXT,
            winst_verlies REAL,
            exit_prijs REAL,
            emotie_na TEXT,
            trade_notitie TEXT,
            screenshot_pad TEXT,
            ai_pre_analyse TEXT,
            ai_post_analyse TEXT,
            aangemaakt_op TEXT DEFAULT CURRENT_TIMESTAMP,
            gesloten_op TEXT
        );

        CREATE TABLE IF NOT EXISTS weekrapporten (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            week_start TEXT NOT NULL,
            week_eind TEXT NOT NULL,
            ai_rapport TEXT,
            stats_json TEXT,
            aangemaakt_op TEXT DEFAULT CURRENT_TIMESTAMP
        );
    ''')
    conn.commit()
    conn.close()

def sla_trade_op(trade_data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO trades (
            datum, instrument, richting, entry, stop_loss, take_profit,
            lot_size, trend_4h, trend_1h, stoch_rsi, setup_omschrijving,
            emotie_voor, nieuws_aanwezig, screenshot_pad, ai_pre_analyse
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        trade_data.get('datum', datetime.now().strftime('%Y-%m-%d %H:%M')),
        trade_data.get('instrument', 'XAUUSD'),
        trade_data['richting'],
        trade_data.get('entry'),
        trade_data.get('stop_loss'),
        trade_data.get('take_profit'),
        trade_data.get('lot_size', 0.01),
        trade_data.get('trend_4h'),
        trade_data.get('trend_1h'),
        trade_data.get('stoch_rsi'),
        trade_data.get('setup_omschrijving'),
        trade_data.get('emotie_voor'),
        trade_data.get('nieuws_aanwezig', 0),
        trade_data.get('screenshot_pad'),
        trade_data.get('ai_pre_analyse')
    ))
    conn.commit()
    trade_id = cursor.lastrowid
    conn.close()
    return trade_id

def update_trade_resultaat(trade_id, resultaat_data):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE trades SET
            resultaat = ?,
            winst_verlies = ?,
            exit_prijs = ?,
            emotie_na = ?,
            trade_notitie = ?,
            ai_post_analyse = ?,
            gesloten_op = ?
        WHERE id = ?
    ''', (
        resultaat_data.get('resultaat'),
        resultaat_data.get('winst_verlies'),
        resultaat_data.get('exit_prijs'),
        resultaat_data.get('emotie_na'),
        resultaat_data.get('trade_notitie'),
        resultaat_data.get('ai_post_analyse'),
        datetime.now().strftime('%Y-%m-%d %H:%M'),
        trade_id
    ))
    conn.commit()
    conn.close()

def verwijder_trade(trade_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM trades WHERE id = ?', (trade_id,))
    conn.commit()
    conn.close()

def haal_alle_trades_op(filter_resultaat=None):
    conn = get_db()
    cursor = conn.cursor()
    if filter_resultaat:
        f = filter_resultaat.strip().lower()
        if f == 'open':
            cursor.execute('SELECT * FROM trades WHERE resultaat IS NULL ORDER BY aangemaakt_op DESC')
        elif f in ('win', 'loss', 'breakeven'):
            cursor.execute(
                'SELECT * FROM trades WHERE LOWER(resultaat) = ? ORDER BY aangemaakt_op DESC',
                (f,)
            )
        else:
            cursor.execute('SELECT * FROM trades ORDER BY aangemaakt_op DESC')
    else:
        cursor.execute('SELECT * FROM trades ORDER BY aangemaakt_op DESC')
    trades = cursor.fetchall()
    conn.close()
    return trades

def haal_trade_op(trade_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM trades WHERE id = ?', (trade_id,))
    trade = cursor.fetchone()
    conn.close()
    return trade

def haal_stats_op():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT
            COUNT(*) as totaal_trades,
            SUM(CASE WHEN resultaat = 'Win' THEN 1 ELSE 0 END) as wins,
            SUM(CASE WHEN resultaat = 'Loss' THEN 1 ELSE 0 END) as losses,
            SUM(CASE WHEN resultaat = 'Breakeven' THEN 1 ELSE 0 END) as breakevens,
            ROUND(SUM(winst_verlies), 2) as totaal_pnl,
            ROUND(AVG(winst_verlies), 2) as gemiddeld_pnl,
            COUNT(CASE WHEN resultaat IS NULL THEN 1 END) as open_trades
        FROM trades
    ''')
    row = cursor.fetchone()
    wins = row['wins'] or 0
    losses = row['losses'] or 0
    breakevens = row['breakevens'] or 0
    gesloten = wins + losses + breakevens
    winrate = round(100 * wins / gesloten) if gesloten > 0 else 0

    cursor.execute('''
        SELECT
            ROUND(AVG(CASE WHEN resultaat = 'Win' THEN winst_verlies END), 2) as gem_win,
            ROUND(AVG(CASE WHEN resultaat = 'Loss' THEN winst_verlies END), 2) as gem_loss,
            MAX(CASE WHEN resultaat = 'Win' THEN winst_verlies END) as beste,
            MIN(CASE WHEN resultaat = 'Loss' THEN winst_verlies END) as slechtste
        FROM trades
        WHERE resultaat IS NOT NULL
    ''')
    extra = cursor.fetchone()
    gem_win = (extra['gem_win'] if extra and extra['gem_win'] is not None else 0) or 0
    gem_loss = (extra['gem_loss'] if extra and extra['gem_loss'] is not None else 0) or 0
    beste = (extra['beste'] if extra and extra['beste'] is not None else 0) or 0
    slechtste = (extra['slechtste'] if extra and extra['slechtste'] is not None else 0) or 0

    cursor.execute(
        "SELECT COUNT(*) as n FROM trades WHERE date(aangemaakt_op) = date('now', 'localtime')"
    )
    row_vandaag = cursor.fetchone()
    trades_vandaag = row_vandaag['n'] if row_vandaag and row_vandaag['n'] is not None else 0

    cursor.execute('''
        SELECT emotie_voor,
               COUNT(*) as cnt,
               ROUND(100.0 * SUM(CASE WHEN resultaat = 'Win' THEN 1 ELSE 0 END) / COUNT(*), 0) as winrate_emotie
        FROM trades
        WHERE resultaat IS NOT NULL AND emotie_voor IS NOT NULL AND emotie_voor != ''
        GROUP BY emotie_voor
    ''')
    emotie_rows = cursor.fetchall()
    emotie_stats = [dict(r) for r in emotie_rows] if emotie_rows else []

    conn.close()
    return {
        'totaal_trades': row['totaal_trades'] or 0,
        'wins': wins,
        'losses': losses,
        'breakevens': breakevens,
        'gesloten': gesloten,
        'winrate': winrate,
        'totaal_pnl': row['totaal_pnl'] or 0,
        'gemiddeld_pnl': row['gemiddeld_pnl'] or 0,
        'open_trades': row['open_trades'] or 0,
        'gem_win': gem_win,
        'gem_loss': gem_loss,
        'beste': beste,
        'slechtste': slechtste,
        'trades_vandaag': trades_vandaag,
        'emotie_stats': emotie_stats,
    }

def haal_week_trades_op(week_offset=0):
    """Get trades from a specific week. 0 = current week, 1 = last week, etc."""
    today = datetime.now()
    start = today - timedelta(days=today.weekday() + (week_offset * 7))
    start = start.replace(hour=0, minute=0, second=0)
    end = start + timedelta(days=7)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT * FROM trades WHERE datum >= ? AND datum < ? ORDER BY datum ASC',
        (start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d'))
    )
    trades = cursor.fetchall()
    conn.close()
    return trades, start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d')

def haal_week_stats_op(week_offset=0):
    """Get stats for a specific week."""
    today = datetime.now()
    start = today - timedelta(days=today.weekday() + (week_offset * 7))
    start = start.replace(hour=0, minute=0, second=0)
    end = start + timedelta(days=7)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT
            COUNT(*) as totaal_trades,
            SUM(CASE WHEN resultaat = 'Win' THEN 1 ELSE 0 END) as wins,
            SUM(CASE WHEN resultaat = 'Loss' THEN 1 ELSE 0 END) as losses,
            ROUND(SUM(winst_verlies), 2) as totaal_pnl,
            ROUND(AVG(winst_verlies), 2) as gemiddeld_pnl
        FROM trades
        WHERE resultaat IS NOT NULL AND datum >= ? AND datum < ?
    ''', (start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d')))
    row = cursor.fetchone()
    conn.close()
    return {
        'totaal_trades': row['totaal_trades'] or 0,
        'wins': row['wins'] or 0,
        'losses': row['losses'] or 0,
        'totaal_pnl': row['totaal_pnl'] or 0,
        'gemiddeld_pnl': row['gemiddeld_pnl'] or 0
    }

def sla_weekrapport_op(week_start, week_eind, rapport, stats_json=""):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO weekrapporten (week_start, week_eind, ai_rapport, stats_json) VALUES (?, ?, ?, ?)',
        (week_start, week_eind, rapport, stats_json)
    )
    conn.commit()
    conn.close()

def haal_weekrapporten_op(limit=10):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM weekrapporten ORDER BY aangemaakt_op DESC LIMIT ?', (limit,))
    rapporten = cursor.fetchall()
    conn.close()
    return rapporten


def update_trade(trade_id, updates):
    """Update specifieke velden van een trade."""
    conn = get_db()
    cursor = conn.cursor()

    # Herbereken R:R
    entry = updates.get('entry')
    sl = updates.get('stop_loss')
    tp = updates.get('take_profit')
    rr = None
    if entry and sl and tp:
        try:
            e, s, t = float(entry), float(sl), float(tp)
            risk = abs(e - s)
            reward = abs(t - e)
            if risk > 0:
                rr = round(reward / risk, 2)
        except (ValueError, TypeError):
            pass

    cursor.execute('''
        UPDATE trades SET
            entry = COALESCE(?, entry),
            stop_loss = COALESCE(?, stop_loss),
            take_profit = COALESCE(?, take_profit),
            lot_size = COALESCE(?, lot_size),
            trend_4h = COALESCE(?, trend_4h),
            trend_1h = COALESCE(?, trend_1h),
            stoch_rsi = COALESCE(?, stoch_rsi),
            setup_omschrijving = COALESCE(?, setup_omschrijving),
            risk_reward = COALESCE(?, risk_reward)
        WHERE id = ?
    ''', (
        updates.get('entry'), updates.get('stop_loss'), updates.get('take_profit'),
        updates.get('lot_size'), updates.get('trend_4h'), updates.get('trend_1h'),
        updates.get('stoch_rsi'), updates.get('setup_omschrijving'),
        rr, trade_id
    ))

    conn.commit()
    conn.close()


def haal_equity_curve():
    """Haal cumulatief P&L op voor equity curve chart."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT datum, winst_verlies, resultaat
        FROM trades
        WHERE resultaat IS NOT NULL AND winst_verlies IS NOT NULL
        ORDER BY gesloten_op ASC, datum ASC
    ''')

    trades = cursor.fetchall()
    conn.close()

    curve = []
    cumulative = 0
    for t in trades:
        cumulative += t['winst_verlies'] or 0
        curve.append({
            'datum': t['datum'][:10],
            'pnl': round(cumulative, 2),
            'trade_pnl': t['winst_verlies'],
            'resultaat': t['resultaat']
        })

    return curve

if __name__ == '__main__':
    init_db()


def update_ai_analyse(trade_id, veld, tekst):
    """Update ai_pre_analyse of ai_post_analyse voor een trade."""
    conn = get_db()
    cursor = conn.cursor()
    if veld not in ('ai_pre_analyse', 'ai_post_analyse'):
        return
    cursor.execute(f'UPDATE trades SET {veld} = ? WHERE id = ?', (tekst, trade_id))
    conn.commit()
    conn.close()


def update_trade(trade_id, updates):
    conn = get_db()
    cursor = conn.cursor()
    entry = updates.get('entry')
    sl = updates.get('stop_loss')
    tp = updates.get('take_profit')
    rr = None
    if entry and sl and tp:
        try:
            e, s, t = float(entry), float(sl), float(tp)
            risk = abs(e - s)
            reward = abs(t - e)
            if risk > 0:
                rr = round(reward / risk, 2)
        except (ValueError, TypeError):
            pass
    cursor.execute('''
        UPDATE trades SET
            entry = COALESCE(?, entry),
            stop_loss = COALESCE(?, stop_loss),
            take_profit = COALESCE(?, take_profit),
            lot_size = COALESCE(?, lot_size),
            trend_4h = COALESCE(?, trend_4h),
            trend_1h = COALESCE(?, trend_1h),
            stoch_rsi = COALESCE(?, stoch_rsi),
            setup_omschrijving = COALESCE(?, setup_omschrijving),
            risk_reward = COALESCE(?, risk_reward)
        WHERE id = ?
    ''', (
        updates.get('entry'), updates.get('stop_loss'), updates.get('take_profit'),
        updates.get('lot_size'), updates.get('trend_4h'), updates.get('trend_1h'),
        updates.get('stoch_rsi'), updates.get('setup_omschrijving'),
        rr, trade_id
    ))
    conn.commit()
    conn.close()


def haal_equity_curve():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT datum, winst_verlies, resultaat
        FROM trades
        WHERE resultaat IS NOT NULL AND winst_verlies IS NOT NULL
        ORDER BY gesloten_op ASC, datum ASC
    ''')
    trades = cursor.fetchall()
    conn.close()
    curve = []
    cumulative = 0
    for t in trades:
        cumulative += t['winst_verlies'] or 0
        curve.append({
            'datum': t['datum'][:10],
            'pnl': round(cumulative, 2),
            'trade_pnl': t['winst_verlies'],
            'resultaat': t['resultaat']
        })
    return curve
