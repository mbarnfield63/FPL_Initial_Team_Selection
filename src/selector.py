"""
Module to select the best FPL team based on percentage ownership with parallel processing.
"""

import json
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from helpers import load_data, save_data
import variables
from itertools import combinations
import time

# Configuration
FILTER_PERCENTILE = 25  # Bottom x% of owned players to filter out
NUM_THREADS = 4         # No. parallel threads for team generation
NUM_TEAMS = 1000000        # Number of teams to analyze
SELCTED_METRIC = 'arithmetic_mean'  # Metric to optimize for team selection


class OwnershipTeamSelector:
    def __init__(self, filter_percentile=75, num_threads=4, metric='harmonic_mean'):
        """
        Initialize the team selector.
        
        Args:
            filter_percentile: Percentage of players to filter out (bottom X%)
            num_threads: Number of parallel threads for team generation
            metric: Optimization metric - 'harmonic_mean', 'geometric_mean', 'arithmetic_mean', 'total_ownership', 'median'
        """
        print(f"  Conditions:\n  - Filter percentile: {filter_percentile}%\n  - Threads: {num_threads}\n  - Metric: {metric}")
        
        # Validate metric
        valid_metrics = ['harmonic_mean', 'geometric_mean', 'arithmetic_mean', 'total_ownership', 'median']
        if metric not in valid_metrics:
            raise ValueError(f"Invalid metric '{metric}'. Valid options: {valid_metrics}")
        
        try:
            self.players = load_data("filtered_players.json", "data")
            print(f"  Loaded {len(self.players)} players from filtered_players.json")
        except Exception as e:
            print(f"ERROR loading players data: {e}")
            raise
            
        try:
            self.teams = load_data("filtered_teams.json", "data")
            print(f"  Loaded {len(self.teams)} teams from filtered_teams.json")
        except Exception as e:
            print(f"ERROR loading teams data: {e}")
            raise
            
        self.positions = variables.positions()
        self.formations = variables.formations()
        self.budget = 1000  # £100.0m in tenths (FPL API uses tenths)
        self.filter_percentile = filter_percentile
        self.num_threads = num_threads
        self.metric = metric
        self.lock = Lock()
        
        # Create team name to ID mapping
        self.team_mapping = {team['name']: team['id'] for team in self.teams}
        
        # Prepare and filter players data
        self._prepare_players_data()
        self._filter_players()
        print("  Initialization complete!")
    
    def _prepare_players_data(self):
        """Prepare and enrich players data for selection."""
        valid_players = []
        skipped_no_season = 0
        skipped_no_cost = 0
        skipped_no_ownership = 0
        
        for player in self.players:
            # Get current season data
            current_season = None
            previous_season = None
            
            for season in player.get('seasons', []):
                if season['season'] == variables.CURRENT_SEASON:
                    current_season = season
                elif season['season'] == "2024-25":  # Previous season
                    previous_season = season
            
            # Skip players without current season data
            if not current_season:
                skipped_no_season += 1
                continue
                
            cost = current_season.get('now_cost', 0)
            if cost == 0:
                skipped_no_cost += 1
                continue
            
            # Set ownership percentage (convert to float)
            ownership_str = current_season.get('selected_by_percent', '0')
            try:
                ownership_pct = float(ownership_str)
            except (ValueError, TypeError):
                ownership_pct = 0.0
            
            player['ownership_pct'] = ownership_pct
            
            # Skip players with 0% ownership
            if player['ownership_pct'] == 0:
                skipped_no_ownership += 1
                continue
            
            # Set current cost and other metrics
            player['cost'] = cost
            player['prev_season_points'] = previous_season.get('total_points', 0) if previous_season else 0
            player['current_points'] = current_season.get('total_points', 0)
            player['position_name'] = self.positions.get(player['element_type'], 'Unknown')
            
            # Calculate value metrics for analysis
            player['points_per_million'] = (player['current_points'] / (player['cost'] / 10)) if player['cost'] > 0 else 0
            player['ownership_per_million'] = (player['ownership_pct'] / (player['cost'] / 10)) if player['cost'] > 0 else 0
            
            valid_players.append(player)
        
        print(f"  Valid players: {len(valid_players)} (skipped: {skipped_no_season + skipped_no_cost + skipped_no_ownership})")
        
        self.players = valid_players
        
        if len(self.players) == 0:
            print("ERROR: No valid players found! Check your data.")
            raise ValueError("No valid players available for team selection")
    
    def _filter_players(self):
        """Filter out bottom X% of players by ownership to improve efficiency."""
        if not self.players:
            return
        
        # Calculate ownership percentile threshold
        ownership_values = [p['ownership_pct'] for p in self.players]
        threshold = np.percentile(ownership_values, self.filter_percentile)
        
        # Group by position and filter each position separately to maintain balance
        players_by_position = {pos: [] for pos in self.positions.values()}
        
        for player in self.players:
            position = player['position_name']
            if position in players_by_position:
                players_by_position[position].append(player)
        
        filtered_players = []
        
        for position, pos_players in players_by_position.items():
            # Sort by ownership descending
            pos_players.sort(key=lambda x: x['ownership_pct'], reverse=True)
            
            # Keep top players but ensure minimum viable pool
            pos_threshold = max(threshold, np.percentile([p['ownership_pct'] for p in pos_players], 50))
            
            # Keep at least 15-20 players per position for viable combinations
            min_players = {"Goalkeeper": 8, "Defender": 20, "Midfielder": 20, "Forward": 15}
            
            top_players = [p for p in pos_players if p['ownership_pct'] >= pos_threshold]
            if len(top_players) < min_players.get(position, 15):
                top_players = pos_players[:min_players.get(position, 15)]
            
            filtered_players.extend(top_players)
        
        self.players = filtered_players
        print(f"  Filtered to {len(self.players)} high-ownership players")
    
    def _get_players_by_position(self):
        """Group players by position and sort by ownership."""
        players_by_position = {pos: [] for pos in self.positions.values()}
        
        for player in self.players:
            position = player['position_name']
            if position in players_by_position:
                players_by_position[position].append(player)
        
        # Sort by ownership percentage (descending)
        for position in players_by_position:
            players_by_position[position].sort(
                key=lambda x: x['ownership_pct'], reverse=True
            )
        
        return players_by_position
    
    def _check_team_constraints(self, selected_players):
        """Check if team constraints are satisfied."""
        team_counts = {}
        total_cost = 0
        position_counts = {pos: 0 for pos in self.positions.values()}
        
        for player in selected_players:
            # Count players per team
            team_id = player['team']
            team_counts[team_id] = team_counts.get(team_id, 0) + 1
            if team_counts[team_id] > 3:
                return False, "Too many players from same team"
            
            # Sum total cost
            total_cost += player['cost']
            if total_cost > self.budget:
                return False, "Budget exceeded"
            
            # Count positions
            position_counts[player['position_name']] += 1
        
        # Check position requirements (must be exactly 15 players)
        if sum(position_counts.values()) != 15:
            return False, "Must select exactly 15 players"
        
        # Check specific position requirements
        required_positions = {
            "Goalkeeper": 2,
            "Defender": 5, 
            "Midfielder": 5,
            "Forward": 3
        }
        
        for pos, required in required_positions.items():
            if position_counts[pos] != required:
                return False, f"Wrong number of {pos}s"
        
        return True, f"Valid team - Cost: £{total_cost/10:.1f}m"
    
    def _calculate_team_metrics(self, team):
        """Calculate various ownership metrics for team analysis."""
        if not team:
            return {}
        
        ownership_values = [p['ownership_pct'] for p in team]
        
        return {
            'total_ownership': sum(ownership_values),
            'arithmetic_mean': np.mean(ownership_values),
            'median': np.median(ownership_values),
            'std_ownership': np.std(ownership_values),
            'min_ownership': min(ownership_values),
            'max_ownership': max(ownership_values),
            'ownership_range': max(ownership_values) - min(ownership_values),
            'harmonic_mean': len(ownership_values) / sum(1/x if x > 0 else float('inf') for x in ownership_values),
            'geometric_mean': np.power(np.prod([x for x in ownership_values if x > 0]), 1/len(ownership_values)) if all(x > 0 for x in ownership_values) else 0,
        }
    
    def _generate_team_combinations(self, thread_id, players_by_position, num_combinations=1000):
        """Generate team combinations for a specific thread."""
        best_teams = []
        combinations_tried = 0
        valid_teams_found = 0
        
        # Required players per position
        position_requirements = {
            "Goalkeeper": 2,
            "Defender": 5,
            "Midfielder": 5, 
            "Forward": 3
        }
        
        # Pre-calculate top players for efficiency
        top_players = {}
        for pos, count in position_requirements.items():
            available_count = len(players_by_position[pos])
            take_count = min(available_count, count * 3)
            top_players[pos] = players_by_position[pos][:take_count]
        
        # Check if we have enough players
        for pos, count in position_requirements.items():
            if len(top_players[pos]) < count:
                print(f"Thread {thread_id}: ERROR - Not enough {pos}s: need {count}, have {len(top_players[pos])}")
                return []
        
        import random
        random.seed(thread_id)  # Different seed per thread
        
        while combinations_tried < num_combinations:
            try:
                selected_team = []
                team_counts = {}
                total_cost = 0
                
                # Select players for each position
                valid_team = True
                for position, required_count in position_requirements.items():
                    available = top_players[position].copy()
                    
                    # Weight by ownership percentage for selection probability
                    weights = [p['ownership_pct'] for p in available]
                    
                    for _ in range(required_count):
                        if not available:
                            valid_team = False
                            break
                        
                        attempts = 0
                        selected_player = None
                        
                        while attempts < 50 and not selected_player:  # Limit attempts to avoid infinite loops
                            # Weighted random selection
                            if weights:
                                try:
                                    candidate = random.choices(available, weights=weights)[0]
                                except (IndexError, ValueError):
                                    candidate = random.choice(available) if available else None
                            else:
                                candidate = random.choice(available) if available else None
                            
                            if not candidate:
                                break
                            
                            # Check constraints
                            team_id = candidate['team']
                            if team_counts.get(team_id, 0) >= 3:
                                # Remove this player and try again
                                try:
                                    idx = available.index(candidate)
                                    available.pop(idx)
                                    if weights and idx < len(weights):
                                        weights.pop(idx)
                                except ValueError:
                                    pass
                                attempts += 1
                                continue
                            
                            if total_cost + candidate['cost'] > self.budget:
                                # Remove this player and try again
                                try:
                                    idx = available.index(candidate)
                                    available.pop(idx)
                                    if weights and idx < len(weights):
                                        weights.pop(idx)
                                except ValueError:
                                    pass
                                attempts += 1
                                continue
                            
                            # Valid selection
                            selected_player = candidate
                            break
                        
                        if not selected_player:
                            valid_team = False
                            break
                        
                        # Add player
                        selected_team.append(selected_player)
                        team_counts[selected_player['team']] = team_counts.get(selected_player['team'], 0) + 1
                        total_cost += selected_player['cost']
                        
                        # Remove from available
                        try:
                            idx = available.index(selected_player)
                            available.pop(idx)
                            if weights and idx < len(weights):
                                weights.pop(idx)
                        except ValueError:
                            pass
                    
                    if not valid_team:
                        break
                
                if valid_team and len(selected_team) == 15:
                    # Validate team
                    valid, _ = self._check_team_constraints(selected_team)
                    if valid:
                        valid_teams_found += 1
                        metrics = self._calculate_team_metrics(selected_team)
                        team_data = {
                            'team': selected_team,
                            'cost': total_cost,
                            'metrics': metrics,
                            'thread_id': thread_id
                        }
                        best_teams.append(team_data)
                        
                        # Keep only top 10 teams per thread
                        if len(best_teams) > 10:
                            best_teams.sort(key=lambda x: x['metrics']['harmonic_mean'], reverse=True)
                            best_teams = best_teams[:10]
                
                combinations_tried += 1
                    
            except Exception as e:
                print(f"Thread {thread_id}: Exception in combination {combinations_tried}: {e}")
                combinations_tried += 1
                continue
        return best_teams
    
    def _select_captain_vice(self, team):
        """Select captain and vice-captain based on previous season points."""
        # Sort by previous season points (descending), then current points, then ownership
        sorted_players = sorted(team, key=lambda x: (
            x['prev_season_points'],
            x['current_points'],
            x['ownership_pct']
        ), reverse=True)
        
        captain = sorted_players[0] if sorted_players else None
        vice_captain = sorted_players[1] if len(sorted_players) > 1 else None
        
        return captain, vice_captain
    
    def select_best_teams_parallel(self, num_teams=10000):
        """Select best teams using parallel processing."""
        print(f"  Generating {num_teams} team combinations using {self.num_threads} threads...")
        print(f"  Optimizing for: {self.metric}")
        
        players_by_position = self._get_players_by_position()
        combinations_per_thread = num_teams // self.num_threads
        
        all_teams = []
        
        # Run parallel team generation
        with ThreadPoolExecutor(max_workers=self.num_threads) as executor:
            futures = []
            
            for thread_id in range(self.num_threads):
                future = executor.submit(
                    self._generate_team_combinations,
                    thread_id,
                    players_by_position,
                    combinations_per_thread
                )
                futures.append(future)
            
            # Collect results
            for future in as_completed(futures):
                try:
                    thread_teams = future.result()
                    all_teams.extend(thread_teams)
                except Exception as e:
                    print(f"Thread failed: {e}")
        
        if not all_teams:
            print("No valid teams generated!")
            return None
        
        # Find best team using selected metric
        print(f"  Analyzing {len(all_teams)} valid teams...")
        
        # Sort by selected metric
        best_team_data = sorted(all_teams, key=lambda x: x['metrics'][self.metric], reverse=True)[0]
        best_team = best_team_data['team']
        
        # Generate comparison with other metrics
        available_metrics = ['harmonic_mean', 'geometric_mean', 'arithmetic_mean', 'total_ownership', 'median']
        
        for metric in available_metrics:
            if all_teams:  # Make sure we have teams to analyze
                best_for_metric = sorted(all_teams, key=lambda x: x['metrics'][metric], reverse=True)[0]
        
        # Select captain and vice-captain
        captain, vice_captain = self._select_captain_vice(best_team)
        
        result = {
            "team": best_team,
            "captain": captain,
            "vice_captain": vice_captain,
            "total_cost": best_team_data['cost'],
            "budget_remaining": self.budget - best_team_data['cost'],
            "metrics": best_team_data['metrics'],
            "selected_metric": self.metric,
        }
        
        return result
    
    def display_team(self, result):
        """Display the selected team in a readable format."""
        if not result:
            print("No valid team found!")
            return
        
        team = result['team']
        captain = result['captain']
        vice_captain = result['vice_captain']
        metrics = result['metrics']
        
        print("\n" + "="*70)
        print("HIGHEST OWNERSHIP OPTIMIZED FPL TEAM")
        print("="*70)
        
        # Group by position
        positions_order = ["Goalkeeper", "Defender", "Midfielder", "Forward"]
        
        for position in positions_order:
            position_players = [p for p in team if p['position_name'] == position]
            if position_players:
                print(f"\n{position.upper()}S:")
                for player in position_players:
                    name = f"{player['first_name']} {player['second_name']}"
                    cost = f"£{player['cost']/10:.1f}m"
                    ownership = f"{player['ownership_pct']:.1f}%"
                    
                    # Mark captain/vice-captain
                    marker = ""
                    if player == captain:
                        marker = " (C)"
                    elif player == vice_captain:
                        marker = " (VC)"
                    
                    print(f"  {name:<25} {cost:<8} {ownership:<8} owned{marker}")
        
        print(f"\n{'-'*70}")
        print(f"Total Cost: £{result['total_cost']/10:.1f}m")
        print(f"Budget Remaining: £{result['budget_remaining']/10:.1f}m")
        
        print(f"\nOWNERSHIP METRICS:")
        print(f"  Median Ownership: {metrics['median']:.2f}%")
        print(f"  Arithmetic Mean: {metrics['arithmetic_mean']:.2f}%")
        print(f"  Harmonic Mean: {metrics['harmonic_mean']:.2f}%")
        print(f"  Geometric Mean: {metrics['geometric_mean']:.2f}%")
        print(f"  Total Ownership: {metrics['total_ownership']:.1f}%")
        print(f"  Range: {metrics['min_ownership']:.1f}% - {metrics['max_ownership']:.1f}%")


def main():
    """Main function with parallel processing."""
    print("="*50)
    print("OWNERSHIP-BASED FPL TEAM SELECTOR")
    print("="*50)
    
    try:
        start_time = time.time()
        
        print("Step 1: Initializing selector...")
        # Initialize selector
        selector = OwnershipTeamSelector(
            filter_percentile=FILTER_PERCENTILE,
            num_threads=NUM_THREADS,
            metric=SELCTED_METRIC
        )
        
        print(f"\nStep 2: Generating {NUM_TEAMS} team combinations...")
        # Generate best team using parallel processing
        result = selector.select_best_teams_parallel(num_teams=NUM_TEAMS)
        
        end_time = time.time()
        
        if result:
            print(f"\nStep 3: Displaying results...")
            selector.display_team(result)
            
            # Save team data
            save_data(result, "best_ownership_team_parallel.json", "data")
            print(f"\nTeam saved to data/best_ownership_team_parallel.json")
            print(f"Total processing time: {end_time - start_time:.2f} seconds")
        else:
            print("Failed to generate a valid team.")
            print("\nDEBUGGING TIPS:")
            print("1. Check if filtered_players.json has valid data")
            print("2. Verify players have 'selected_by_percent' values > 0")
            print("3. Ensure 'seasons' data includes current season (2025-26)")
            print("4. Check if costs ('now_cost') are reasonable (40-150)")
      
        
    except FileNotFoundError as e:
        print(f"ERROR: Required data file not found: {e}")
        print("Make sure you've run scraper.py and data_cleaning.py first")
    except ValueError as e:
        print(f"ERROR: Data validation failed: {e}")
        print("Check your data files for correct format and content")
    except Exception as e:
        print(f"UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        print("\nPlease share this error trace for debugging help")


if __name__ == "__main__":
    main()