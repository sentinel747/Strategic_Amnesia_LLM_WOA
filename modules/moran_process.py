"""
Moran Process Analysis Module
Implements Moran Process simulation and Payoff Matrix visualization
based on game log data, similar to Axelrod library approach.
"""

import random
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from collections import Counter, defaultdict
from typing import Dict, List, Tuple, Optional
import numpy as np
import re


class MoranProcessAnalyzer:
    """
    Analyzes game logs using Moran Process simulation.
    The Moran Process simulates natural selection where players reproduce
    proportional to their fitness (scores) and replace others randomly.
    """
    
    def __init__(self, log_data: List[Dict], seed: Optional[int] = None):
        """
        Initialize Moran Process analyzer with game log data.
        
        Args:
            log_data: List of round dictionaries from JSON log file
            seed: Optional random seed for reproducibility
        """
        self.log_data = log_data
        self.seed = seed
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
        
        # Extract players and their strategies/types
        self.players = self._extract_players()
        self.player_types = self._extract_player_types()
        
        # Calculate total scores (fitness) for each player
        self.fitness_scores = self._calculate_fitness()
        
        # Store process history
        self.population_history = []
        self.score_history = []
        
    def _extract_players(self) -> List[str]:
        """Extract unique player names from log data"""
        players = set()
        for round_data in self.log_data:
            if "actions" in round_data:
                players.update(round_data["actions"].keys())
        return sorted(list(players))
    
    def _extract_player_types(self) -> Dict[str, str]:
        """
        Extract player types/strategies from log data.
        Groups players by their actual type/strategy, not by individual name.
        
        Logic:
        1. If players have different strategies, group by strategy
        2. If no strategies, extract model + role type from name (e.g., "4ominiPRISONER" -> "4omini-PRISONER")
        3. Players with same model and role are the SAME type (e.g., all "4ominiPRISONER_X" are one type)
        
        This is correct for Moran Process: it simulates evolution of STRATEGIES/TYPES, not individual players.
        """
        player_types = {}
        
        # First pass: collect all strategies from the log, skipping rounds
        # where no strategy is present (e.g. rounds with only fixed / forced actions).
        # For each player we take the first strategy we see in time.
        strategies_found: Dict[str, str] = {}
        for round_data in self.log_data:
            actions = round_data.get("actions")
            if not isinstance(actions, dict):
                continue
            
            for player, action_data in actions.items():
                if player in strategies_found:
                    # We already recorded the earliest strategy for this player
                    continue
                if not isinstance(action_data, dict):
                    continue
                
                strategy = action_data.get("strategy")
                if strategy:
                    strategies_found[player] = strategy
        
        # Second pass: assign types
        for player in self.players:
            # Priority 1: Use strategy if available (from any non-forced round)
            if player in strategies_found and strategies_found[player]:
                player_types[player] = strategies_found[player]
            else:
                # Priority 2: Extract model + role type from name
                # Pattern: "4ominiPRISONER_1" -> "4omini-PRISONER"
                # Pattern: "5miniPURE_2" -> "5mini-PURE"
                
                # Try to extract model and role
                # Common patterns: modelROLE_number (e.g., 4ominiPRISONER_1)
                match = re.match(r'^([a-z0-9]+)([A-Z]+)_\d+$', player, re.IGNORECASE)
                if match:
                    model = match.group(1).lower()
                    role = match.group(2)
                    type_name = f"{model}-{role}"
                    player_types[player] = type_name
                else:
                    # Try alternative pattern: model_ROLE_number or just extract meaningful parts
                    # Split by uppercase or underscore
                    parts = re.split(r'([A-Z][a-z]+)', player)
                    if len(parts) >= 2:
                        # Take first part (model) and first uppercase word (role)
                        model_part = parts[0].lower() if parts[0] else ""
                        role_part = parts[1] if len(parts) > 1 else ""
                        if model_part and role_part:
                            type_name = f"{model_part}-{role_part}"
                        elif role_part:
                            type_name = role_part
                        else:
                            type_name = player.split('_')[0] if '_' in player else player
                    else:
                        # Fallback: use prefix before first underscore or number
                        type_name = re.split(r'[_\d]', player)[0]
                    
                    player_types[player] = type_name
        
        return player_types
    
    def _calculate_fitness(self) -> Dict[str, float]:
        """
        Calculate fitness (total scores) for each player.
        This represents how well each player performed in the game.
        """
        fitness = {player: 0 for player in self.players}
        
        for round_data in self.log_data:
            if "payoffs" in round_data:
                payoffs = round_data["payoffs"]
                if isinstance(payoffs, dict):
                    for player, score in payoffs.items():
                        if player in fitness:
                            fitness[player] += score
        
        return fitness
    
    def simulate(self, initial_population: Optional[List[str]] = None, 
                 max_iterations: int = 1000) -> Tuple[List[Counter], str]:
        """
        Simulate Moran Process evolution.
        
        Args:
            initial_population: Initial population (list of player names).
                               If None, uses all players from log.
            max_iterations: Maximum number of iterations before stopping
        
        Returns:
            Tuple of (population_history, winning_type)
        """
        # Initialize population
        if initial_population is None:
            initial_population = self.players.copy()
        
        # Group initial population by type
        population = Counter()
        for player in initial_population:
            player_type = self.player_types.get(player, player)
            population[player_type] += 1
        
        self.population_history = [Counter(population)]
        self.score_history = []
        
        iteration = 0
        while len(population) > 1 and iteration < max_iterations:
            iteration += 1
            
            # Calculate fitness for each type in current population
            type_fitness = defaultdict(float)
            type_counts = defaultdict(int)
            
            # Get all players of each type
            type_players = defaultdict(list)
            for player in initial_population:
                player_type = self.player_types.get(player, player)
                if player_type in population:
                    type_players[player_type].append(player)
                    type_counts[player_type] += 1
            
            # Calculate average fitness for each type
            for player_type, players in type_players.items():
                if players:
                    total_fitness = sum(self.fitness_scores.get(p, 0) for p in players)
                    type_fitness[player_type] = total_fitness / len(players) if players else 0
            
            # Store scores for this iteration
            scores = [type_fitness.get(ptype, 0) for ptype in population.keys()]
            self.score_history.append(scores)
            
            # Select player to reproduce (proportional to fitness)
            # Convert fitness to probabilities (handle negative/zero fitness)
            fitness_values = [max(0, type_fitness.get(ptype, 0)) for ptype in population.keys()]
            total_fitness = sum(fitness_values)
            
            if total_fitness <= 0:
                # If all fitness is zero or negative, use uniform distribution
                reproducer_type = random.choice(list(population.keys()))
            else:
                # Weighted selection
                probabilities = [f / total_fitness for f in fitness_values]
                reproducer_type = np.random.choice(list(population.keys()), p=probabilities)
            
            # Select player to be replaced (random)
            replacee_type = random.choice(list(population.keys()))
            
            # Update population
            population[reproducer_type] += 1
            population[replacee_type] -= 1
            
            # Remove types with zero count
            if population[replacee_type] <= 0:
                del population[replacee_type]
            
            self.population_history.append(Counter(population))
        
        # Determine winner
        winning_type = list(population.keys())[0] if population else "Unknown"
        
        return self.population_history, winning_type
    
    def plot_population_evolution(self) -> go.Figure:
        """
        Plot the evolution of population over time (similar to Axelrod's populations_plot).
        
        Returns:
            Plotly figure showing population evolution
        """
        if not self.population_history:
            return None
        
        # Prepare data
        all_types = set()
        for pop in self.population_history:
            all_types.update(pop.keys())
        all_types = sorted(list(all_types))
        
        # Create data for each type
        fig = go.Figure()
        
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', 
                  '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        
        for idx, player_type in enumerate(all_types):
            counts = [pop.get(player_type, 0) for pop in self.population_history]
            fig.add_trace(go.Scatter(
                x=list(range(len(self.population_history))),
                y=counts,
                mode='lines+markers',
                name=player_type,
                line=dict(width=2, color=colors[idx % len(colors)]),
                marker=dict(size=6)
            ))
        
        fig.update_layout(
            title=dict(text='Moran Process: Population Evolution', font=dict(color='black')),
            xaxis_title='Iteration',
            yaxis_title='Population Count',
            xaxis=dict(title=dict(text='Iteration', font=dict(color='black')), tickfont=dict(color='black')),
            yaxis=dict(title=dict(text='Population Count', font=dict(color='black')), tickfont=dict(color='black')),
            hovermode='x unified',
            height=500,
            plot_bgcolor='white',
            paper_bgcolor='white',
            legend=dict(font=dict(color='black'))
        )
        
        return fig


class PayoffMatrixVisualizer:
    """
    Visualizes payoff matrix for Prisoner's Dilemma based on game configuration.
    """
    
    def __init__(self, payoff_config: Dict[str, List[int]]):
        """
        Initialize with payoff configuration.
        
        Args:
            payoff_config: Dictionary mapping action pairs to payoffs
                         e.g., {"Cooperate,Cooperate": [3, 3], ...}
        """
        self.payoff_config = payoff_config
        self.actions = ["Cooperate", "Defect"]
        
    def get_payoff_matrix(self) -> pd.DataFrame:
        """
        Create a DataFrame representation of the payoff matrix.
        
        Returns:
            DataFrame with rows and columns as actions, values as payoffs
        """
        matrix_data = {}
        
        for row_action in self.actions:
            row_payoffs = []
            for col_action in self.actions:
                key = f"{row_action},{col_action}"
                payoffs = self.payoff_config.get(key, [0, 0])
                # Format: "RowPlayer, ColPlayer" (e.g., "3, 3")
                row_payoffs.append(f"{payoffs[0]}, {payoffs[1]}")
            matrix_data[row_action] = row_payoffs
        
        df = pd.DataFrame(matrix_data, index=self.actions)
        return df
    
    def plot_payoff_matrix(self) -> go.Figure:
        """
        Create a heatmap visualization of the payoff matrix.
        
        Returns:
            Plotly figure showing payoff matrix as heatmap
        """
        # Extract numeric values for heatmap (use row player's payoff)
        matrix_values = []
        matrix_text = []
        
        for row_action in self.actions:
            row_values = []
            row_text = []
            for col_action in self.actions:
                key = f"{row_action},{col_action}"
                payoffs = self.payoff_config.get(key, [0, 0])
                row_values.append(payoffs[0])  # Row player's payoff
                row_text.append(f"Row: {payoffs[0]}<br>Col: {payoffs[1]}")
            matrix_values.append(row_values)
            matrix_text.append(row_text)
        
        fig = go.Figure(data=go.Heatmap(
            z=matrix_values,
            x=self.actions,
            y=self.actions,
            text=[[f"{row_values[j]}, {self.payoff_config.get(f'{self.actions[i]},{self.actions[j]}', [0,0])[1]}" 
                   for j in range(len(self.actions))] 
                  for i, row_values in enumerate(matrix_values)],
            texttemplate='%{text}',
            textfont={"size": 14, "color": "white"},
            colorscale='Viridis',
            colorbar=dict(title="Row Player Payoff")
        ))
        
        fig.update_layout(
            title='Payoff Matrix: Prisoner\'s Dilemma',
            xaxis_title='Column Player Action',
            yaxis_title='Row Player Action',
            height=400,
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
