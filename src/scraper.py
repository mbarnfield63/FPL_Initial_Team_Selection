"""
Module to scrape the data from the Fantasy Premier League API.
"""


import json
import os
import sys
import time
import requests
from helpers import save_data, get_next_gameweek_id


def download_players_data():
    """
    Downloads the players data.
    """

    # load the player specific data from the FPL RestAPI Endpoint
    data = json.loads(requests.get(
        'https://fantasy.premierleague.com/api/bootstrap-static/').text)
    players = data['elements']

    for player in players:
        player_id = player['id']

        data = json.loads(requests.get(
            f'https://fantasy.premierleague.com/api/element-summary/{player_id}/').text)

        # gameweek-level history for current season
        player['gw_history'] = data.get('history', [])
        # summary history for previous seasons
        player['seasons_history'] = data.get('history_past', [])

        # Extract individual ICT components from recent gameweeks
        recent_history = player['gw_history'][-3:] if len(
            player['gw_history']) >= 3 else player['gw_history']

        if recent_history:
            player['influence_current'] = sum(
                gw.get('influence', 0) for gw in recent_history) / len(recent_history)
            player['creativity_current'] = sum(
                gw.get('creativity', 0) for gw in recent_history) / len(recent_history)
            player['threat_current'] = sum(gw.get('threat', 0)
                                           for gw in recent_history) / len(recent_history)
        else:
            player['influence_current'] = 0
            player['creativity_current'] = 0
            player['threat_current'] = 0

        # ICT from 3 weeks ago
        if len(player['gw_history']) >= 6:
            three_weeks_ago = player['gw_history'][-6:-3]
            player['influence_3w_ago'] = sum(
                gw.get('influence', 0) for gw in three_weeks_ago) / len(three_weeks_ago)
            player['creativity_3w_ago'] = sum(
                gw.get('creativity', 0) for gw in three_weeks_ago) / len(three_weeks_ago)
            player['threat_3w_ago'] = sum(gw.get('threat', 0)
                                          for gw in three_weeks_ago) / len(three_weeks_ago)
        else:
            player['influence_3w_ago'] = player['influence_current']
            player['creativity_3w_ago'] = player['creativity_current']
            player['threat_3w_ago'] = player['threat_current']

    # save the data in a JSON file
    save_data(players, 'players.json', 'data/original')


def download_teams_data():
    """
    Downloads the teams data.
    """

    # load the team specific data from the FPL RestAPI Endpoint
    data = json.loads(requests.get(
        'https://fantasy.premierleague.com/api/bootstrap-static/').text)
    teams = data['teams']

    # save the data in a JSON file
    save_data(teams, 'teams.json', 'data/original')


def download_fixtures_data():
    """
    Downloads the fixtures data.
    """

    # load the fixture specific data from the FPL RestAPI Endpoint
    fixtures = json.loads(requests.get(
        'https://fantasy.premierleague.com/api/fixtures/').text)

    # save the data in a JSON file
    save_data(fixtures, 'fixtures.json', 'data/original')


def download_gameweeks_data():
    """
    Downloads the gameweeks (events) data.
    """

    # load the gameweek specific data from the FPL RestAPI Endpoint
    data = json.loads(requests.get(
        'https://fantasy.premierleague.com/api/bootstrap-static/').text)
    gameweeks = data['events']

    # save the data in a JSON file
    save_data(gameweeks, 'gameweeks.json', 'data/original')

if __name__ == '__main__':
    print(f"Downloading data from FPL API...")
    start_time = time.time()
    download_players_data()
    download_fixtures_data()
    download_teams_data()
    download_gameweeks_data()
    print(f"Data downloaded successful.\nTime taken: {time.time() - start_time:.2f} seconds")
