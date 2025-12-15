# db_manager.py

import sqlite3
import pandas as pd

DB_NAME = 'riftbound_data.db' # The name of your database file

def create_connection():
    """Create and return a database connection."""
    conn = sqlite3.connect(DB_NAME)
    return conn

def initialize_database():
    """Creates the necessary tables if they don't exist."""
    conn = create_connection()
    c = conn.cursor()
    
    # 1. Create the detailed_standings table (replacing riftbound_standings.csv)
    c.execute("""
        CREATE TABLE IF NOT EXISTS detailed_standings (
            player_deck_id TEXT PRIMARY KEY,
            wins INTEGER DEFAULT 0,
            losses INTEGER DEFAULT 0
        )
    """)
    
    # 2. Create the match_log table (replacing riftbound_match_log.csv)
    c.execute("""
        CREATE TABLE IF NOT EXISTS match_log (
            id INTEGER PRIMARY KEY,
            winner_id TEXT,
            loser_id TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()

# --- Functions for Standings Table ---

def get_standings_df():
    """Fetches all standings data into a Pandas DataFrame."""
    conn = create_connection()
    df = pd.read_sql_query("SELECT * FROM detailed_standings", conn, index_col='player_deck_id')
    conn.close()
    return df

def update_player_deck_score(player_deck_id, result_type):
    """Increments Wins or Losses for a player/deck."""
    conn = create_connection()
    c = conn.cursor()

    # Ensure the row exists (UPSERT operation)
    c.execute(
        "INSERT OR IGNORE INTO detailed_standings (player_deck_id) VALUES (?)", 
        (player_deck_id,)
    )

    if result_type == 'W':
        c.execute(
            "UPDATE detailed_standings SET wins = wins + 1 WHERE player_deck_id = ?",
            (player_deck_id,)
        )
    elif result_type == 'L':
        c.execute(
            "UPDATE detailed_standings SET losses = losses + 1 WHERE player_deck_id = ?",
            (player_deck_id,)
        )
    
    conn.commit()
    conn.close()

# --- Functions for Match Log Table ---

def add_match_to_log(winner_id, loser_id):
    """Logs a single match result."""
    conn = create_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO match_log (winner_id, loser_id) VALUES (?, ?)",
        (winner_id, loser_id)
    )
    conn.commit()
    conn.close()

def get_match_log_df():
    """Fetches the match log data into a Pandas DataFrame."""
    conn = create_connection()
    df = pd.read_sql_query("SELECT * FROM match_log ORDER BY timestamp ASC", conn)
    conn.close()
    return df

def clear_all_data():
    """Clears both tables."""
    conn = create_connection()
    c = conn.cursor()
    c.execute("DELETE FROM detailed_standings")
    c.execute("DELETE FROM match_log")
    conn.commit()
    conn.close()