from helpers import save_data, load_data, get_next_gameweek_id
import variables


# global variables
next_event = get_next_gameweek_id()
all_seasons = variables.ALL_SEASONS


def clean_players_data():
    """
    Cleans the data for all the players.
    """

    all_players = load_data("players.json", "data/original")

    headers = [
        "first_name", "second_name", "team", "element_type", "status", "id",
        "gw_history", "seasons_history", "selected_by_percent",
        "influence_current", "creativity_current", "threat_current",
        "influence_3w_ago", "creativity_3w_ago", "threat_3w_ago",
        "minutes", "total_points", "points_per_game", "now_cost"
    ]

    filtered_players = []
    players_kept_count = 0
    players_with_ownership_no_history = 0

    for player in all_players:
        try:
            player = {header: player[header] for header in headers}
        except KeyError as e:
            print(
                f"Missing key: {e} for player: {player.get('first_name', '')} {player.get('second_name', '')}")
            continue

        player_name = f"{player['first_name']} {player['second_name']}"
        player["full_name"] = player_name.lower()

        player["points_per_game"] = float(player.get("points_per_game", 0.0))

        # Defensive default values
        for field in [
            "influence_current", "creativity_current", "threat_current",
            "influence_3w_ago", "creativity_3w_ago", "threat_3w_ago"
        ]:
            player[field] = player.get(field, 0)

        player_seasons = []

        # ALWAYS add CURRENT season data (even if 0 minutes/points) - this is crucial for ownership
        current_season_stats = {
            "season": variables.CURRENT_SEASON,
            "minutes": player.get("minutes", 0),
            "total_points": player.get("total_points", 0),
            "points_per_game": player["points_per_game"],
            "now_cost": player.get("now_cost", 0),
            "selected_by_percent": player.get("selected_by_percent", "0"),
            "influence_current": player["influence_current"],
            "creativity_current": player["creativity_current"],
            "threat_current": player["threat_current"],
            "influence_3w_ago": player["influence_3w_ago"],
            "creativity_3w_ago": player["creativity_3w_ago"],
            "threat_3w_ago": player["threat_3w_ago"]
        }

        # Process gameweek history if available
        gw_net_points = []
        for gw in reversed(player.get("gw_history", [])):
            if len(gw_net_points) >= 5:
                break
            mins = gw.get("minutes", 0)
            pts = gw.get("total_points", 0)
            if mins >= 60:
                net = pts - 2
            elif 0 < mins < 60:
                net = pts - 1
            else:
                net = pts
            gw_net_points.append(net)

        current_season_stats["gw_history"] = gw_net_points
        player_seasons.append(current_season_stats)

        # Add PAST seasons from seasons_history
        for season_entry in player.get("seasons_history", []):
            season_name = season_entry.get("season_name")
            if season_name not in all_seasons:
                continue

            past_season = {
                "season": season_name,
                "minutes": season_entry.get("minutes", 0),
                "total_points": season_entry.get("total_points", 0),
                "points_per_game": float(season_entry.get("total_points", 0)) / season_entry.get("minutes", 1) * 90 if season_entry.get("minutes", 0) > 0 else 0,
                "now_cost": season_entry.get("end_cost", 0),
                "selected_by_percent": "0",
                "influence_current": float(season_entry.get("influence", 0)),
                "creativity_current": float(season_entry.get("creativity", 0)),
                "threat_current": float(season_entry.get("threat", 0)),
                "influence_3w_ago": float(season_entry.get("influence", 0)),
                "creativity_3w_ago": float(season_entry.get("creativity", 0)),
                "threat_3w_ago": float(season_entry.get("threat", 0)),
                "gw_history": []  # We don't have per-GW for past seasons
            }
            player_seasons.append(past_season)

        player["seasons"] = player_seasons

        # UPDATED LOGIC: Keep players based on multiple criteria
        should_keep_player = False
        
        # Check ownership percentage for current season
        current_ownership = float(player.get("selected_by_percent", "0"))
        
        # Keep players if:
        # 1. They have ownership > 0% (most important for ownership-based selection)
        # 2. OR they have valid current season data (cost > 0)
        # 3. OR they have historical performance data
        
        if current_ownership > 0:
            should_keep_player = True
            if current_season_stats["minutes"] == 0 and current_season_stats["total_points"] == 0:
                players_with_ownership_no_history += 1
                
        elif player.get("now_cost", 0) > 0:
            # Keep players with valid cost even if 0% ownership (they might be viable)
            should_keep_player = True
            
        elif any(s["minutes"] > 0 or s["total_points"] > 0 for s in player_seasons):
            # Keep players with some historical performance
            should_keep_player = True

        if should_keep_player:
            filtered_players.append(player)
            players_kept_count += 1

    print(f"Data cleaning summary:")
    print(f"  - Total players processed: {len(all_players)}")
    print(f"  - Players kept: {players_kept_count}")
    print(f"  - Players with >0% ownership but no historical data: {players_with_ownership_no_history}")
    print(f"  - Players filtered out: {len(all_players) - players_kept_count}")

    save_data(filtered_players, "filtered_players.json", "data")


def clean_teams_data():
    """
    Cleans the data for the teams.
    """

    # load the teams data
    all_teams = load_data("teams.json", "data/original")

    # define headers that we need to keep
    headers = ["id", "name"]

    # list to store the filtered information
    filtered_teams = []

    # iterate over all the teams and remove unwanted information
    for team in all_teams:

        # remove unwanted keys from the team's data
        team = {header: team[header] for header in headers}
        filtered_teams.append(team)

    # save the data in a JSON file
    save_data(filtered_teams, "filtered_teams.json", "data")


def clean_fixtures_data():
    """
    Cleans the fixtures data and filters it.
    """

    # load the fixtures data
    all_fixtures = load_data("fixtures.json", "data/original")

    # define headers that we need to keep
    headers = headers = ["event", "finished", "team_a",
                         "team_a_difficulty", "team_h", "team_h_difficulty"]

    # list to store the filtered information
    filtered_fixtures = []

    # iterate over all the teams and remove unwanted information
    for fixture in all_fixtures:
        if fixture["event"] is not None:
            # remove unwanted keys from the fixture's data
            fixture = {header: fixture[header] for header in headers}
            filtered_fixtures.append(fixture)

    # only retain the fixtures that are yet to take place
    filtered_fixtures = [
        fixture for fixture in filtered_fixtures if fixture['event'] >= next_event]

    # save the data in a JSON file
    save_data(filtered_fixtures, "filtered_fixtures.json", "data")


if __name__ == "__main__":
    clean_players_data()
    print('Cleaned Players data.')
    clean_teams_data()
    print('Cleaned Teams data.')
    clean_fixtures_data()
    print('Cleaned Fixtures data.')