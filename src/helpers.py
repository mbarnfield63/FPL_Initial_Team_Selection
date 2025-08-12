"""
Helper functions for the AI.
"""


from datetime import datetime, timedelta
import json
import os


def load_data(file_name, directory='data'):
    """
    Load the specified file from the given directory(optional).
    """

    with open(f'{directory}/{file_name}', 'r') as f:
        data = json.load(f)

    return data


def save_data(data, file_name, directory='data'):
    """
    Save the data to the specified file.
    """

    if not os.path.exists(directory):
        os.makedirs(directory)

    with open(f'{directory}/{file_name}', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=True, indent=2)


def get_next_gameweek_id():
    """
    Returns the next gameweek's ID.
    """

    gameweeks = load_data('gameweeks.json', 'data/original')

    now = datetime.utcnow()
    for gameweek in gameweeks:
        next_deadline_date = datetime.strptime(
            gameweek['deadline_time'], '%Y-%m-%dT%H:%M:%SZ')
        if next_deadline_date > now:
            break

    return gameweek['id']