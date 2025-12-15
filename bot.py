import discord
from discord.ext import commands
import pandas as pd
import os # Keep os for checking environment variables and basic file paths
import sqlite3
import db_manager # Import the new database helper file

# --- Configuration ---
# We will read the token from environment variables for cloud deployment
# This is the industry standard for securing tokens.
BOT_TOKEN = os.environ.get('BOT_TOKEN') 

# If you want to keep the local check (which is fine), change the fallback:
if not BOT_TOKEN:
    print("WARNING: BOT_TOKEN not found in environment. Using placeholder.")
    # For local testing, you can use a placeholder, but the cloud will supply the real token.
    BOT_TOKEN = 'PLACEHOLDER_FOR_LOCAL_TESTS'
# ...

COMMAND_PREFIX = '!' 

# --- Bot Initialization ---
intents = discord.Intents.default()
intents.message_content = True 
intents.members = True 

bot = commands.Bot(command_prefix=COMMAND_PREFIX, intents=intents)

# --- Helper Functions ---
def get_player_deck_id(player_name, deck_name):
    # The unique identifier will be "PlayerName-DeckName"
    return f"{player_name.lower()}-{deck_name.lower()}"

# --- Bot Events ---
@bot.event
async def on_ready():
    print(f'{bot.user.name} has connected to Discord!')
    db_manager.initialize_database() # Initialize the database tables
    print("Database initialized.")

# ---
# NOTE: The old load/save_standings functions were REMOVED from bot.py
# They are now in db_manager.py
# ---

# Command to give advice: !walnutbrain
@bot.command(name='walnutbrain', help='Provides simple advice on Riftbound strategy.')
async def walnut_brain(ctx):
    await ctx.send("The optimal strategy is clear: **Play Sett.**")

# Command to log a complete match: !match <Winner> <W-Deck> W - <Loser> <L-Deck> L
@bot.command(name='match', help='Logs a full match result. Usage: !match Brandon Sett W - Raine Volibear L')
async def log_match(ctx, *, match_string: str):
    # ... (Keep the parsing logic from the previous response exactly the same here) ...
    if ' W - ' not in match_string:
        await ctx.send("❌ **Error:** Please use the correct format: `!match <Winner> <W-Deck> W - <Loser> <L-Deck> L`")
        return

    try:
        winner_side, loser_side = match_string.split(' W - ', 1)
        
        # --- Parsing Winner ---
        winner_parts = winner_side.strip().split()
        if len(winner_parts) < 2:
            await ctx.send("❌ **Error:** Winner's side needs at least a Player and a Deck.")
            return
            
        winner_player = winner_parts[0].capitalize()
        # Handle multi-word deck names or just single names
        winner_deck = ' '.join(winner_parts[1:]).strip().capitalize()
        if winner_deck.endswith(' W'):
            winner_deck = winner_deck[:-2].strip()

        # --- Parsing Loser ---
        if loser_side.strip().endswith(' L'):
            loser_side = loser_side.strip()[:-2].strip()
        else:
             await ctx.send("❌ **Error:** Loser's side must end with ' L'.")
             return
             
        loser_parts = loser_side.split()
        if len(loser_parts) < 2:
            await ctx.send("❌ **Error:** Loser's side needs at least a Player and a Deck.")
            return

        loser_player = loser_parts[0].capitalize()
        loser_deck = ' '.join(loser_parts[1:]).strip().capitalize()
            

    except Exception as e:
        await ctx.send(f"❌ **Parsing Error:** Could not interpret the full command. Check your spacing. Error details: {e}")
        return

    # --- Data Logging (NEW DATABASE LOGIC) ---
    
    # 5. Get standardized IDs
    winner_id = get_player_deck_id(winner_player, winner_deck)
    loser_id = get_player_deck_id(loser_player, loser_deck)
    
    # 6. Update scores in the DB
    db_manager.update_player_deck_score(winner_id, 'W')
    db_manager.update_player_deck_score(loser_id, 'L')
    
    # 7. Log the match in the historical file
    db_manager.add_match_to_log(winner_id, loser_id)

    # 8. Get current stats for the final message (TEMPORARY reload for display)
    standings_df_current = db_manager.get_standings_df() 
    winner_stats = standings_df_current.loc[winner_id]
    loser_stats = standings_df_current.loc[loser_id]

    await ctx.send(
        f"✅ **Match Logged!**\n"
        f"**{winner_player}** ({winner_deck}) is now **{int(winner_stats['wins'])}-{int(winner_stats['losses'])}** (W-L)\n"
        f"**{loser_player}** ({loser_deck}) is now **{int(loser_stats['wins'])}-{int(loser_stats['losses'])}** (W-L)"
    )

# Command to clear all standings: !clear
@bot.command(name='clear', help='⚠️ CLEARS ALL STANDINGS. Usage: !clear confirm')
async def clear_standings(ctx, confirmation: str = None):
    if confirmation and confirmation.lower() == 'confirm':
        db_manager.clear_all_data() 
        await ctx.send("🔥 **STANDINGS CLEARED!** The Riftbound scoreboard has been completely reset. Time for a new season!")
    else:
        await ctx.send("⚠️ **WARNING!** This command will permanently delete ALL recorded wins and losses.")
        await ctx.send("To confirm and reset the scoreboard, use the command: `!clear confirm`")

# Command to show the overall player standings: !overall
@bot.command(name='overall', help='Shows the overall standings grouped by player, regardless of deck.')
async def show_overall_standings(ctx):
    standings_df = db_manager.get_standings_df()

    if standings_df.empty:
        await ctx.send("The detailed standings are empty. Log some games first!")
        return

    # 2. Extract the player name from the index and sum the scores
    standings_df['Player'] = standings_df.index.str.split('-').str[0]
    overall_df = standings_df.groupby('Player')[['wins', 'losses']].sum() # Note lowercase column names

    # 3. Calculate Win Rate and Total Games
    overall_df['Total Games'] = overall_df['wins'] + overall_df['losses']
    overall_df['Win Rate'] = overall_df.apply(
        lambda row: row['wins'] / row['Total Games'] if row['Total Games'] > 0 else 0, 
        axis=1
    )

    # 4. Sort and Format (rest of the logic remains the same as before)
    sorted_overall = overall_df.sort_values(by=['Win Rate', 'wins'], ascending=False)
    overall_list = []
    
    for rank, (player_id, row) in enumerate(sorted_overall.iterrows(), 1):
        display_player = player_id.capitalize()
        wins = int(row['wins'])
        losses = int(row['losses'])
        total_games = int(row['Total Games'])
        win_rate_percent = f"{row['Win Rate'] * 100:.1f}%" 
        
        entry = (
            f"{rank}. 🏆 **{display_player}** "
            f"**{wins}-{losses}** (W-L) in {total_games} games | WR: {win_rate_percent}"
        )
        overall_list.append(entry)

    message = (
        "👑 **Riftbound OVERALL Player Standings** 👑\n"
        "--------------------------------------------\n"
        + "\n".join(overall_list)
    )

    await ctx.send(message)

# Command to show the current standings: !standings
@bot.command(name='standings', help='Shows the current Riftbound standings.')
async def show_standings(ctx):
    standings_df = db_manager.get_standings_df() # Load from DB

    if standings_df.empty:
        await ctx.send("The standings are empty! Start playing and log your first game with `!match`.")
        return

    # 1. Calculate the overall win rate and total games
    standings_df['Total Games'] = standings_df['wins'] + standings_df['losses']
    standings_df['Win Rate'] = standings_df.apply(
        lambda row: row['wins'] / row['Total Games'] if row['Total Games'] > 0 else 0, 
        axis=1
    )

    # 2. Sort the standings by Win Rate and Format (rest of the logic remains the same as before)
    sorted_standings = standings_df.sort_values(by=['Win Rate', 'wins'], ascending=False)
    standings_list = []
    
    for rank, (player_id, row) in enumerate(sorted_standings.iterrows(), 1):
        # Extract original Player and Deck names from the ID 
        try:
            player, deck = player_id.split('-', 1) 
        except ValueError:
            player = player_id
            deck = "Unknown" 
        
        display_player = player.capitalize()
        display_deck = deck.capitalize()
        
        wins = int(row['wins'])
        losses = int(row['losses'])
        total_games = int(row['Total Games'])
        win_rate_percent = f"{row['Win Rate'] * 100:.1f}%"
        
        entry = (
            f"{rank}. **{display_player}** (Deck: *{display_deck}*) "
            f"**{wins}-{losses}** (W-L) in {total_games} games | WR: {win_rate_percent}"
        )
        standings_list.append(entry)

    message = (
        "🏆 **Riftbound Standings** 🏆\n"
        "-------------------------------\n"
        + "\n".join(standings_list)
    )

    await ctx.send(message)


# Command to compare two decks: !versus <DeckA> vs <DeckB>
@bot.command(name='versus', help='Compares the head-to-head record between two decks. Usage: !versus Sett vs Viktor')
async def compare_decks(ctx, deck_a: str, comparison_word: str, deck_b: str):
    if comparison_word.lower() != 'vs':
        await ctx.send("❌ **Error:** Please use the format: `!versus DeckA vs DeckB`")
        return

    deck_a = deck_a.capitalize()
    deck_b = deck_b.capitalize()
    
    match_log_df = db_manager.get_match_log_df()

    # Create the filter conditions based on standardized deck names
    deck_a_lower = deck_a.lower()
    deck_b_lower = deck_b.lower()

    # Filter matches where Deck A or Deck B was involved (checking the lowercased IDs)
    filtered_matches = match_log_df[
        ((match_log_df['winner_id'].str.contains(f'-{deck_a_lower}', case=False, na=False)) & 
         (match_log_df['loser_id'].str.contains(f'-{deck_b_lower}', case=False, na=False))) |
        ((match_log_df['winner_id'].str.contains(f'-{deck_b_lower}', case=False, na=False)) & 
         (match_log_df['loser_id'].str.contains(f'-{deck_a_lower}', case=False, na=False)))
    ]

    if filtered_matches.empty:
        await ctx.send(f"No historical matches found between **{deck_a}** and **{deck_b}**.")
        return

    # Calculate Head-to-Head Wins
    wins_a = filtered_matches[
        filtered_matches['winner_id'].str.contains(f'-{deck_a_lower}', case=False, na=False)
    ].shape[0]
    wins_b = filtered_matches[
        filtered_matches['winner_id'].str.contains(f'-{deck_b_lower}', case=False, na=False)
    ].shape[0]
    total_games = wins_a + wins_b
    
    # Format Output
    win_rate_a = f"{(wins_a / total_games) * 100:.1f}%" if total_games > 0 else "N/A"
    
    await ctx.send(
        f"⚔️ **Head-to-Head: {deck_a} vs {deck_b}** ⚔️\n"
        f"----------------------------------------\n"
        f"**{deck_a}** Record: **{wins_a} - {wins_b}** (W-L) | Win Rate: {win_rate_a}\n"
        f"Total Matches: {total_games}"
    )

# Command to show current winning and losing streaks: !streaks
@bot.command(name='streaks', help='Shows the longest current win and loss streaks for all decks.')
async def show_streaks(ctx):
    standings_df = db_manager.get_standings_df() # Reload latest standings

    if standings_df.empty:
        await ctx.send("No games have been logged yet to track streaks!")
        return

    match_log_df = db_manager.get_match_log_df() # Load the full match log
    streak_data = {}
    
    # Iterate through every player-deck combination in the standings
    for player_id in standings_df.index:
        
        # Filter the match log to only include games for this specific player-deck
        player_deck_log = match_log_df[
            (match_log_df['winner_id'] == player_id) |
            (match_log_df['loser_id'] == player_id)
        ]
        
        if player_deck_log.empty:
            continue
            
        current_streak = 0
        current_streak_type = None # 'W' or 'L'
        
        # Iterate through the games in reverse chronological order (most recent first)
        for index, row in player_deck_log.iloc[::-1].iterrows():
            is_win = (row['winner_id'] == player_id)
            
            match_type = 'W' if is_win else 'L'
                
            if current_streak == 0:
                current_streak_type = match_type
                current_streak = 1
            elif match_type == current_streak_type:
                current_streak += 1
            else:
                break # Streak broken

        # Store the result
        player, deck = player_id.split('-', 1)
        display_name = f"{player.capitalize()} ({deck.capitalize()})"
        
        streak_data[display_name] = {
            'length': current_streak,
            'type': current_streak_type
        }

    # Find the overall longest streaks
    longest_win_streak = {'name': 'None', 'length': 0}
    longest_loss_streak = {'name': 'None', 'length': 0}
    
    for name, data in streak_data.items():
        if data['type'] == 'W' and data['length'] > longest_win_streak['length']:
            longest_win_streak = {'name': name, 'length': data['length']}
        elif data['type'] == 'L' and data['length'] > longest_loss_streak['length']:
            longest_loss_streak = {'name': name, 'length': data['length']}

    # Format the final message
    win_emoji = "🔥" * min(longest_win_streak['length'], 5) 
    loss_emoji = "🥶" * min(longest_loss_streak['length'], 5)

    message = (
        "📊 **Current Riftbound Streaks** 📊\n"
        "-------------------------------------\n"
        f"**Longest WIN Streak {win_emoji}**\n"
        f"   - **{longest_win_streak['name']}**: {longest_win_streak['length']} wins\n\n"
        f"**Longest LOSS Streak {loss_emoji}**\n"
        f"   - **{longest_loss_streak['name']}**: {longest_loss_streak['length']} losses"
    )

    await ctx.send(message)

    # --- Run the Bot ---
if BOT_TOKEN == 'YOUR_BOT_TOKEN_HERE':
    print("\n\n---------------------------------------------------------")
    print("FATAL ERROR: BOT_TOKEN is still set to the placeholder.")
    print("Please set your actual token in the environment or replace the placeholder for local test.")
    print("---------------------------------------------------------\n")
else:
    try:
        bot.run(BOT_TOKEN)
    except discord.errors.LoginFailure:
        print("\n\n---------------------------------------------------------")
        print("FATAL ERROR: Invalid Bot Token.")
        print("Please check that the BOT_TOKEN is correct and all Intents are enabled.")
        print("---------------------------------------------------------\n")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")