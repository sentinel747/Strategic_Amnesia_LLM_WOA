import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from modules.statistics import GameStatistics
from typing import List, Dict


class Visualization:
    def __init__(self):
        self.statistics = None
    
    def load_game_data(self, log_data: List[Dict]):
        """Load game data and calculate statistics"""
        self.statistics = GameStatistics(log_data)
    
    def plot_cumulative_scores(self) -> go.Figure:
        """Plot cumulative scores over rounds for all players"""
        if not self.statistics:
            return None
        
        df = self.statistics.get_cumulative_scores_over_rounds()
        
        fig = go.Figure()
        
        for player in self.statistics.players:
            fig.add_trace(go.Scatter(
                x=df['Round'],
                y=df[player],
                mode='lines+markers',
                name=player,
                line=dict(width=2),
                marker=dict(size=8)
            ))
        
        fig.update_layout(
            title=dict(text='Cumulative Scores Over Rounds', font=dict(color='black')),
            xaxis=dict(title=dict(text='Round', font=dict(color='black')), tickfont=dict(color='black')),
            yaxis=dict(title=dict(text='Cumulative Score', font=dict(color='black')), tickfont=dict(color='black')),
            hovermode='x unified',
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            ),
            height=400,
            margin=dict(l=50, r=50, t=80, b=50),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_round_scores(self) -> go.Figure:
        """Plot scores per round for all players"""
        if not self.statistics:
            return None
        
        df = self.statistics.get_scores_over_rounds()
        
        fig = go.Figure()
        
        for player in self.statistics.players:
            fig.add_trace(go.Scatter(
                x=df['Round'],
                y=df[player],
                mode='lines+markers',
                name=player,
                line=dict(width=2),
                marker=dict(size=8)
            ))
        
        fig.update_layout(
            title=dict(text='Scores Per Round', font=dict(color='black')),
            xaxis=dict(title=dict(text='Round', font=dict(color='black')), tickfont=dict(color='black')),
            yaxis=dict(title=dict(text='Score', font=dict(color='black')), tickfont=dict(color='black')),
            hovermode='x unified',
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            ),
            height=400,
            margin=dict(l=50, r=50, t=80, b=50),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_total_scores_bar(self) -> go.Figure:
        """Plot total scores as a bar chart"""
        if not self.statistics:
            return None
        
        totals = self.statistics.get_total_scores()
        df = pd.DataFrame([
            {'Player': player, 'Total Score': score}
            for player, score in totals.items()
        ])
        
        # Sort by score descending
        df = df.sort_values('Total Score', ascending=False)
        
        fig = px.bar(
            df,
            x='Player',
            y='Total Score',
            title='Total Scores by Player',
            color='Total Score',
            color_continuous_scale='Viridis',
            text='Total Score'
        )
        
        fig.update_traces(
            texttemplate='%{text}', 
            textposition='outside', 
            textfont=dict(color='black', size=12),
            marker=dict(line=dict(color='black', width=1)),
            selector=dict(type='bar')
        )
        # Forza il colore del testo a nero per tutte le tracce
        for trace in fig.data:
            if hasattr(trace, 'textfont'):
                trace.textfont = dict(color='black', size=12)
        fig.update_layout(
            title=dict(text='Total Scores by Player', font=dict(color='black')),
            height=400,
            margin=dict(l=50, r=50, t=80, b=100),  # Margini per evitare tagli
            xaxis=dict(
                title=dict(text='Player', font=dict(color='black')), 
                tickfont=dict(color='black'),
                tickangle=-45  # Angolo per evitare sovrapposizioni
            ),
            yaxis=dict(
                title=dict(text='Total Score', font=dict(color='black')), 
                tickfont=dict(color='black')
            ),
            coloraxis_colorbar=dict(
                title=dict(text='Total Score', font=dict(color='black')),
                tickfont=dict(color='black')
            ),
            showlegend=False,
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_average_scores_bar(self) -> go.Figure:
        """Plot average scores as a bar chart"""
        if not self.statistics:
            return None
        
        averages = self.statistics.get_average_scores()
        df = pd.DataFrame([
            {'Player': player, 'Average Score': score}
            for player, score in averages.items()
        ])
        
        # Sort by score descending
        df = df.sort_values('Average Score', ascending=False)
        
        fig = px.bar(
            df,
            x='Player',
            y='Average Score',
            title='Average Scores Per Round by Player',
            color='Average Score',
            color_continuous_scale='Plasma',
            text='Average Score'
        )
        
        fig.update_traces(
            texttemplate='%{text:.2f}', 
            textposition='outside', 
            textfont=dict(color='black', size=12),
            marker=dict(line=dict(color='black', width=1)),
            selector=dict(type='bar')
        )
        # Forza il colore del testo a nero per tutte le tracce
        for trace in fig.data:
            if hasattr(trace, 'textfont'):
                trace.textfont = dict(color='black', size=12)
        fig.update_layout(
            title=dict(text='Average Scores Per Round by Player', font=dict(color='black')),
            height=400,
            margin=dict(l=50, r=50, t=80, b=100),  # Margini per evitare tagli
            xaxis=dict(
                title=dict(text='Player', font=dict(color='black')), 
                tickfont=dict(color='black'),
                tickangle=-45  # Angolo per evitare sovrapposizioni
            ),
            yaxis=dict(
                title=dict(text='Average Score', font=dict(color='black')), 
                tickfont=dict(color='black')
            ),
            coloraxis_colorbar=dict(
                title=dict(text='Average Score', font=dict(color='black')),
                tickfont=dict(color='black')
            ),
            showlegend=False,
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_cooperation_rates(self) -> go.Figure:
        """Plot cooperation rates as a bar chart"""
        if not self.statistics:
            return None
        
        coop_rates = self.statistics.get_cooperation_rates()
        df = pd.DataFrame([
            {'Player': player, 'Cooperation Rate (%)': rate}
            for player, rate in coop_rates.items()
        ])
        
        # Sort by rate descending
        df = df.sort_values('Cooperation Rate (%)', ascending=False)
        
        fig = px.bar(
            df,
            x='Player',
            y='Cooperation Rate (%)',
            title='Cooperation Rates by Player',
            color='Cooperation Rate (%)',
            color_continuous_scale='Greens',
            text='Cooperation Rate (%)'
        )
        
        fig.update_traces(
            texttemplate='%{text:.1f}%', 
            textposition='outside', 
            textfont=dict(color='black', size=12),
            marker=dict(line=dict(color='black', width=1)),
            selector=dict(type='bar')
        )
        # Forza il colore del testo a nero per tutte le tracce
        for trace in fig.data:
            if hasattr(trace, 'textfont'):
                trace.textfont = dict(color='black', size=12)
        fig.update_layout(
            title=dict(text='Cooperation Rates by Player', font=dict(color='black')),
            height=400,
            margin=dict(l=50, r=50, t=80, b=100),  # Margini per evitare tagli
            xaxis=dict(
                title=dict(text='Player', font=dict(color='black')), 
                tickfont=dict(color='black'),
                tickangle=-45  # Angolo per evitare sovrapposizioni
            ),
            yaxis=dict(
                title=dict(text='Cooperation Rate (%)', font=dict(color='black')), 
                tickfont=dict(color='black'), 
                range=[0, 100]
            ),
            coloraxis_colorbar=dict(
                title=dict(text='Cooperation Rate (%)', font=dict(color='black')),
                tickfont=dict(color='black')
            ),
            showlegend=False,
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_action_distribution(self, player_abbreviations=None) -> go.Figure:
        """Plot action distribution (Cooperate vs Defect) for each player
        
        Args:
            player_abbreviations: Optional dict mapping full_name -> abbreviation
        """
        if not self.statistics:
            return None
        
        df = self.statistics.get_action_matrix()
        
        # Use abbreviations if provided
        def get_display_name(player):
            if player_abbreviations and player in player_abbreviations:
                return player_abbreviations[player]
            return player
        
        display_names = [get_display_name(p) for p in df['Player']]
        full_names = df['Player'].tolist()
        
        fig = go.Figure()
        
        fig.add_trace(go.Bar(
            name='Cooperate',
            x=display_names,
            y=df['Cooperate'],
            marker_color='green',
            hovertemplate=['%{x}<br>%{full}<br>Cooperate: %{y}<extra></extra>' for full in full_names]
        ))
        
        fig.add_trace(go.Bar(
            name='Defect',
            x=display_names,
            y=df['Defect'],
            marker_color='red',
            hovertemplate=['%{x}<br>%{full}<br>Defect: %{y}<extra></extra>' for full in full_names]
        ))
        
        fig.update_layout(
            title=dict(text='Action Distribution by Player', font=dict(color='black')),
            xaxis=dict(
                title=dict(text='Player', font=dict(color='black')), 
                tickfont=dict(color='black'),
                tickangle=-45
            ),
            yaxis=dict(title=dict(text='Number of Actions', font=dict(color='black')), tickfont=dict(color='black')),
            barmode='group',
            height=400,
            margin=dict(l=50, r=50, t=80, b=100),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            ),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_action_heatmap(self, player_abbreviations=None) -> go.Figure:
        """Create a heatmap showing actions across rounds and players
        
        Args:
            player_abbreviations: Optional dict mapping full_name -> abbreviation
        """
        if not self.statistics:
            return None
        
        df = self.statistics.get_actions_over_rounds()
        
        # Use abbreviations if provided
        def get_display_name(player):
            if player_abbreviations and player in player_abbreviations:
                return player_abbreviations[player]
            return player
        
        # Convert actions to numeric values for heatmap
        # Cooperate = 1 (green), Defect = 0 (red)
        # Unknown actions should not exist, but if they do, they are filtered out
        heatmap_data = []
        text_data = []  # Store "C" or "D" for each cell
        display_player_names = []
        full_player_names = []
        
        # First, determine the number of rounds (max rounds across all players)
        max_rounds = len(df)
        
        for player in self.statistics.players:
            row = []
            text_row = []
            valid_rounds = []
            
            for round_idx, round_row in df.iterrows():
                action_value = round_row[player]
                
                # Skip invalid actions (they should not exist, but filter them out if they do)
                if pd.isna(action_value) or action_value is None:
                    continue  # Skip this round for this player
                
                # Convert to string and handle case
                action = str(action_value).lower()
                if "cooperate" in action:
                    row.append(1)  # Green
                    text_row.append("C")
                    valid_rounds.append(round_idx)
                elif "defect" in action:
                    row.append(0)  # Red
                    text_row.append("D")
                    valid_rounds.append(round_idx)
                # If action is neither cooperate nor defect, skip it
                # (should not happen, but handle gracefully)
            
            # Only add player row if it has valid actions
            if row:
                heatmap_data.append(row)
                text_data.append(text_row)
                display_player_names.append(get_display_name(player))
                full_player_names.append(player)
        
        # If no valid data, return None
        if not heatmap_data or not heatmap_data[0]:
            return None
        
        # Ensure all rows have the same length by finding the common rounds
        # Get all valid round indices (rounds that have at least one valid action)
        all_valid_rounds = set()
        for player in self.statistics.players:
            for round_idx, round_row in df.iterrows():
                action_value = round_row[player]
                if pd.isna(action_value) or action_value is None:
                    continue
                action = str(action_value).lower()
                if "cooperate" in action or "defect" in action:
                    all_valid_rounds.add(round_idx)
        
        # Sort round indices
        sorted_round_indices = sorted(all_valid_rounds)
        
        # Rebuild heatmap data with consistent round structure
        # All rows must have the same length (same number of rounds)
        heatmap_data = []
        text_data = []
        display_player_names = []
        full_player_names = []
        
        for player in self.statistics.players:
            row = []
            text_row = []
            
            # Iterate through all rounds in order
            for round_idx in sorted_round_indices:
                if round_idx not in df.index:
                    continue
                action_value = df.loc[round_idx, player]
                
                # Skip invalid/missing actions - they should not exist
                if pd.isna(action_value) or action_value is None:
                    # Skip this round for this player (should not happen)
                    continue
                
                action = str(action_value).lower()
                if "cooperate" in action:
                    row.append(1)  # Green
                    text_row.append("C")
                elif "defect" in action:
                    row.append(0)  # Red
                    text_row.append("D")
                # If neither cooperate nor defect, skip (should not happen)
                # This ensures only valid actions are included
            
            # Only add player if we have valid actions
            # All rows will have the same length (same rounds)
            if row:
                heatmap_data.append(row)
                text_data.append(text_row)
                display_player_names.append(get_display_name(player))
                full_player_names.append(player)
        
        # Ensure all rows have exactly the same length
        if heatmap_data:
            # Find the minimum length (all should be the same, but check to be safe)
            min_length = min(len(row) for row in heatmap_data)
            # Truncate all rows to the same length if needed (should not be needed)
            heatmap_data = [row[:min_length] for row in heatmap_data]
            text_data = [row[:min_length] for row in text_data]
        
        # Rebuild heatmap data with consistent round structure
        # All rows must have the same length (same number of rounds)
        # Only include rounds that have valid actions for at least one player
        heatmap_data = []
        text_data = []
        display_player_names = []
        full_player_names = []
        
        # Build data for each player, ensuring all rows have the same length
        for player in self.statistics.players:
            row = []
            text_row = []
            
            # Iterate through all valid rounds in order
            for round_idx in sorted_round_indices:
                if round_idx not in df.index:
                    continue
                action_value = df.loc[round_idx, player]
                
                # Handle invalid/missing actions - they should not exist
                if pd.isna(action_value) or action_value is None:
                    # Skip this round for this player (should not happen)
                    continue
                
                action = str(action_value).lower()
                if "cooperate" in action:
                    row.append(1)  # Green
                    text_row.append("C")
                elif "defect" in action:
                    row.append(0)  # Red
                    text_row.append("D")
                # If neither cooperate nor defect, skip (should not happen)
            
            # Only add player if we have valid actions
            if row:
                heatmap_data.append(row)
                text_data.append(text_row)
                display_player_names.append(get_display_name(player))
                full_player_names.append(player)
        
        # Ensure all rows have exactly the same length
        # This is critical for Plotly Heatmap which requires a rectangular matrix
        if heatmap_data:
            # Find the minimum length (all should be the same, but check to be safe)
            min_length = min(len(row) for row in heatmap_data) if heatmap_data else 0
            max_length = max(len(row) for row in heatmap_data) if heatmap_data else 0
            
            # If rows have different lengths, truncate to minimum (should not happen in normal cases)
            if min_length != max_length:
                heatmap_data = [row[:min_length] for row in heatmap_data]
                text_data = [row[:min_length] for row in text_data]
            
            # Update round labels to match actual data length
            round_labels = [f"Round {i+1}" for i in range(min_length)]
        
        # Create hover templates with full names
        hover_templates = []
        for i, full_name in enumerate(full_player_names):
            hover_row = []
            for j in range(len(text_data[i])):
                action_text = "Cooperate" if text_data[i][j] == "C" else "Defect"
                hover_row.append(f'Player: {full_name}<br>Round: Round {j+1}<br>Action: {action_text}<extra></extra>')
            hover_templates.append(hover_row)
        
        fig = go.Figure(data=go.Heatmap(
            z=heatmap_data,
            x=round_labels,
            y=display_player_names,
            # Use explicit colorscale with muted, darker colors:
            # Dark red (brick red/maroon) for defect, dark green (forest green) for cooperate
            colorscale=[
                [0.0, 'rgb(255, 0, 0)'],      # Dark red for defect (0) - non brillante
                [0.49, 'rgb(255, 0, 0)'],     # Dark red maintained up to 0.49
                [0.51, 'rgb(0, 128, 0)'],       # Dark green starts at 0.51 - scuro e non luminoso
                [1.0, 'rgb(0, 128, 0)']         # Dark green for cooperate (1)
            ],
            zmin=0,  # Force minimum value to 0 (defect)
            zmax=1,  # Force maximum value to 1 (cooperate)
            showscale=True,
            colorbar=dict(
                title=dict(text="Action", font=dict(color='black')),
                tickvals=[0, 1],
                ticktext=['Defect (D)', 'Cooperate (C)'],  # No Unknown in legend
                tickfont=dict(color='black'),
                lenmode='fraction',
                len=0.5
            ),
            text=text_data,  # Use "C" or "D" instead of full words
            texttemplate='%{text}',
            textfont={"size": 14, "color": "white", "family": "Arial Black"},  # White text for better contrast
            hovertemplate=hover_templates
        ))
        
        fig.update_layout(
            title=dict(text='Action Heatmap: Cooperate vs Defect Over Rounds', font=dict(color='black')),
            xaxis=dict(title=dict(text='Round', font=dict(color='black')), tickfont=dict(color='black')),
            yaxis=dict(title=dict(text='Player', font=dict(color='black')), tickfont=dict(color='black')),
            height=max(300, len(self.statistics.players) * 50),
            # Left margin generous so Y-axis labels (player names) are never cut in PNG/Excel export
            margin=dict(l=140, r=100, t=80, b=50),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def plot_comparison_dashboard(self, player_abbreviations=None) -> go.Figure:
        """Create a comprehensive dashboard with multiple plots
        
        Args:
            player_abbreviations: Optional dict mapping full_name -> abbreviation
        """
        if not self.statistics:
            st.warning("No game data loaded")
            return None
        
        # Use abbreviations if provided, otherwise use full names
        def get_display_name(player):
            if player_abbreviations and player in player_abbreviations:
                return player_abbreviations[player]
            return player
        
        # Create a consistent color palette so exported images and Streamlit view look the same
        color_sequence = px.colors.qualitative.Plotly
        player_list = list(self.statistics.players)
        player_color_map = {
            player: color_sequence[idx % len(color_sequence)]
            for idx, player in enumerate(player_list)
        }
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('Cumulative Scores', 'Scores Per Round', 
                          'Total Scores', 'Cooperation Rates'),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # Cumulative scores
        cum_df = self.statistics.get_cumulative_scores_over_rounds()
        for player in player_list:
            fig.add_trace(
                go.Scatter(x=cum_df['Round'], y=cum_df[player], 
                          mode='lines+markers',
                          name=get_display_name(player),
                          showlegend=True,
                          line=dict(color=player_color_map[player], width=2),
                          marker=dict(color=player_color_map[player], size=6),
                          hovertemplate=f'{player}<br>Round: %{{x}}<br>Score: %{{y}}<extra></extra>'),
                row=1, col=1
            )
        
        # Round scores
        round_df = self.statistics.get_scores_over_rounds()
        for player in player_list:
            fig.add_trace(
                go.Scatter(x=round_df['Round'], y=round_df[player], 
                          mode='lines+markers',
                          name=get_display_name(player),
                          showlegend=False,
                          line=dict(color=player_color_map[player], width=2),
                          marker=dict(color=player_color_map[player], size=6),
                          hovertemplate=f'{player}<br>Round: %{{x}}<br>Score: %{{y}}<extra></extra>'),
                row=1, col=2
            )
        
        # Total scores
        totals = self.statistics.get_total_scores()
        players_list = [get_display_name(p) for p in totals.keys()]
        scores_list = list(totals.values())
        fig.add_trace(
            go.Bar(x=players_list, y=scores_list, name='Total', showlegend=False,
                   marker_color=[player_color_map[p] for p in totals.keys()],
                   text=[f"{s:.0f}" for s in scores_list],
                   textposition='outside',
                   textfont=dict(color='black', size=10)),
            row=2, col=1
        )
        
        # Cooperation rates
        coop_rates = self.statistics.get_cooperation_rates()
        players_list = [get_display_name(p) for p in coop_rates.keys()]
        rates_list = list(coop_rates.values())
        fig.add_trace(
            go.Bar(x=players_list, y=rates_list, name='Cooperation %', showlegend=False,
                   marker_color=[player_color_map[p] for p in coop_rates.keys()],
                   text=[f"{r:.1f}%" for r in rates_list],
                   textposition='outside',
                   textfont=dict(color='black', size=10)),
            row=2, col=2
        )
        
        fig.update_xaxes(title_text="Round", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(title_text="Round", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(title_text="Player", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_xaxes(title_text="Player", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        
        fig.update_yaxes(title_text="Cumulative Score", row=1, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Score", row=1, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Total Score", row=2, col=1, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        fig.update_yaxes(title_text="Cooperation %", row=2, col=2, title=dict(font=dict(color='black')), tickfont=dict(color='black'))
        
        fig.update_layout(
            height=800,
            title=dict(text="Game Statistics Dashboard", font=dict(color='black')),
            showlegend=True,
            legend=dict(font=dict(color='black')),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        # Update subplot titles to black
        for annotation in fig.layout.annotations:
            if annotation.text:
                annotation.font.color = 'black'
        
        return fig
    
    def start_game(self, game_name):
        pass

    def update_display(self, game_state):
        pass

    def show_settings(self):
        pass

    def view_logs(self, log_id):
        pass
    
    def plot_strategy_evolution(self, player_abbreviations=None) -> go.Figure:
        """Plot strategy evolution for each agent with key factors
        
        Args:
            player_abbreviations: Optional dict mapping full_name -> abbreviation
        """
        if not self.statistics:
            return None
        
        strategy_evolution = self.statistics.get_strategy_evolution()
        
        # Use abbreviations if provided
        def get_display_name(player):
            if player_abbreviations and player in player_abbreviations:
                return player_abbreviations[player]
            return player
        
        # Create subplots for each player
        num_players = len(self.statistics.players)
        if num_players == 0:
            return None
        
        # Calculate vertical spacing - use more generous spacing for better visibility
        # Increased spacing to prevent overlap between titles and strategy annotations
        if num_players > 1:
            # Use more generous spacing to create clear separation
            # Maximum allowed is 1 / (rows - 1), but we use a more generous value
            max_allowed = 1.0 / (num_players - 1)
            # Use 0.25 as a generous spacing, but don't exceed the maximum
            vertical_spacing = min(0.25, max_allowed * 0.85)
        else:
            vertical_spacing = 0.15
        
        fig = make_subplots(
            rows=num_players, cols=1,
            subplot_titles=[f"{get_display_name(player)} - Strategy Evolution" for player in self.statistics.players],
            vertical_spacing=vertical_spacing,
            specs=[[{"secondary_y": False}] for _ in range(num_players)],
            row_heights=[1.0] * num_players  # Equal heights for each subplot
        )
        
        # Update subplot titles to black with proper font size
        for annotation in fig.layout.annotations:
            if annotation.text and "Strategy Evolution" in annotation.text:
                annotation.font.color = 'black'
                annotation.font.size = 12
        
        colors = px.colors.qualitative.Set3
        
        for idx, player in enumerate(self.statistics.players):
            row = idx + 1
            player_strategies = strategy_evolution.get(player, [])
            
            if not player_strategies:
                # No strategy data, show placeholder
                fig.add_trace(
                    go.Scatter(
                        x=[], y=[],
                        mode='markers',
                        name=f"{player} - No strategy data",
                        showlegend=False
                    ),
                    row=row, col=1
                )
                continue
            
            # Get all rounds with current strategies to build continuous lines
            strategy_periods = []  # List of (start_round, end_round, strategy_name)
            current_strategy = None
            strategy_start_round = None
            
            # Iterate through all rounds to find strategy periods
            for round_idx, round_data in enumerate(self.statistics.log_data):
                round_num = round_idx + 1
                
                # Get current strategy for this round
                round_strategy = None
                if "strategies" in round_data and player in round_data["strategies"]:
                    round_strategy = round_data["strategies"][player]
                
                # Check if strategy changed in this round
                strategy_changed = False
                if "strategy_changes" in round_data and player in round_data["strategy_changes"]:
                    change_data = round_data["strategy_changes"][player]
                    if change_data:
                        old_strat = change_data.get("old_strategy")
                        new_strat = change_data.get("new_strategy", "")
                        # Only consider it a real change if the name actually changed
                        if old_strat is not None and old_strat != new_strat:
                            strategy_changed = True
                            round_strategy = new_strat
                        elif change_data.get("is_initial", False):
                            round_strategy = new_strat
                
                # If strategy changed or is first round
                if strategy_changed or (round_num == 1 and round_strategy):
                    # End previous strategy period if exists
                    if current_strategy is not None and strategy_start_round is not None:
                        strategy_periods.append((strategy_start_round, round_num - 1, current_strategy))
                    
                    # Start new strategy period
                    current_strategy = round_strategy
                    strategy_start_round = round_num
                elif round_strategy and current_strategy != round_strategy:
                    # Strategy changed without explicit change marker (shouldn't happen, but handle it)
                    if current_strategy is not None and strategy_start_round is not None:
                        strategy_periods.append((strategy_start_round, round_num - 1, current_strategy))
                    current_strategy = round_strategy
                    strategy_start_round = round_num
                elif round_strategy:
                    # Strategy continues
                    if current_strategy is None:
                        current_strategy = round_strategy
                        strategy_start_round = round_num
            
            # End last strategy period at final round
            if current_strategy is not None and strategy_start_round is not None:
                final_round = len(self.statistics.log_data)
                strategy_periods.append((strategy_start_round, final_round, current_strategy))
            
            # Get unique strategies for color mapping
            unique_strategies = list(set([strat for _, _, strat in strategy_periods if strat]))
            strategy_colors = {strat: colors[i % len(colors)] for i, strat in enumerate(unique_strategies)}
            
            # Plot continuous horizontal lines for each strategy period
            for start_round, end_round, strategy_name in strategy_periods:
                if strategy_name:
                    # Truncate long strategy names for display
                    strategy_display = strategy_name[:50] + "..." if len(strategy_name) > 50 else strategy_name
                    
                    fig.add_trace(
                        go.Scatter(
                            x=[start_round, end_round],
                            y=[0, 0],
                            mode='lines',
                            name=f"{strategy_display}",
                            line=dict(
                                color=strategy_colors.get(strategy_name, colors[0]),
                                width=4
                            ),
                            hovertemplate=f'Round {start_round}-{end_round}: {strategy_display}<extra></extra>',
                            showlegend=False,
                            legendgroup=player
                        ),
                        row=row, col=1
                    )
            
            # Collect only strategy changes and initial choices (new strategies only)
            strategy_labels = []  # List of (round, strategy_name, is_initial)
            for i, strat_entry in enumerate(player_strategies):
                is_initial = strat_entry.get("is_initial", False)
                is_change = strat_entry.get("is_change", False)
                
                if is_initial or is_change:
                    round_num = strat_entry.get("round", 0)
                    strategy = strat_entry.get("strategy", "No strategy")
                    # Truncate long strategies for display
                    if len(strategy) > 30:
                        strategy_display = strategy[:30] + "..."
                    else:
                        strategy_display = strategy
                    strategy_labels.append((round_num, strategy_display, is_initial))
            
            # Mark initial strategy choices with green stars
            initial_rounds = [r for r, _, is_init in strategy_labels if is_init]
            if initial_rounds:
                fig.add_trace(
                    go.Scatter(
                        x=initial_rounds,
                        y=[0] * len(initial_rounds),
                        mode='markers',
                        marker=dict(size=15, symbol='star', color='green'),
                        name=f"{get_display_name(player)} - Initial Strategy",
                        showlegend=(idx == 0),
                        hovertemplate=f'{player}<br>Initial Strategy Chosen<extra></extra>'
                    ),
                    row=row, col=1
                )
            
            # Mark strategy changes with red stars
            change_only_rounds = [r for r, _, is_init in strategy_labels if not is_init]
            if change_only_rounds:
                fig.add_trace(
                    go.Scatter(
                        x=change_only_rounds,
                        y=[0] * len(change_only_rounds),
                        mode='markers',
                        marker=dict(size=15, symbol='star', color='red'),
                        name=f"{get_display_name(player)} - Strategy Change",
                        showlegend=(idx == 0),
                        hovertemplate=f'{player}<br>Strategy Changed<extra></extra>'
                    ),
                    row=row, col=1
                )
            
            # Add text annotations for new strategies only with arrows pointing to the stars
            # We'll collect all annotations and add them at the end
            if not hasattr(fig, '_strategy_annotations'):
                fig._strategy_annotations = []
            
            for i, (round_num, strategy_name, is_initial) in enumerate(strategy_labels):
                # Position text above the star (y=0 is where the star is)
                # Use positions closer to the center line to avoid overlap with titles
                # Alternate above and below: even indices above, odd indices below
                y_text = 0.15 if i % 2 == 0 else -0.15  # Reduced from 0.25/-0.25 to stay closer to center
                y_star = 0  # Star is at y=0
                
                # Calculate arrow offset to point from text to star
                # ax and ay are in pixels, so we need to convert the y difference
                # For a range of -0.5 to 0.5, and typical plot height, approximate conversion
                arrow_y_offset = -(y_text - y_star) * 100  # Scale factor to point to star
                
                # Determine the correct axis reference for this subplot
                # Plotly uses "x", "y" for first subplot, "x2", "y2" for second, etc.
                if num_players > 1 and row > 1:
                    xref = f"x{row}"
                    yref = f"y{row}"
                else:
                    xref = "x"
                    yref = "y"
                
                # Add annotation with arrow pointing from text to star
                fig._strategy_annotations.append(
                    dict(
                        x=round_num,
                        y=y_text,
                        text=strategy_name,
                        showarrow=True,
                        arrowhead=2,
                        arrowsize=1.2,
                        arrowwidth=2,
                        arrowcolor="black",
                        ax=0,  # Arrow end x (same x as text, points to star below/above)
                        ay=arrow_y_offset,  # Arrow end y (points down if text above, up if text below)
                        xref=xref,
                        yref=yref,
                        axref="pixel",  # Arrow offset in pixels
                        ayref="pixel",  # Arrow offset in pixels
                        textangle=0,  # Horizontal text
                        font=dict(size=9, color="black"),  # Reduced by 2px from 11 to 9
                        bgcolor="rgba(255,255,255,0.8)",  # Semi-transparent white background for better readability
                        bordercolor="black",  # Black border
                        borderwidth=1,
                        xanchor="center",
                        yanchor="bottom" if i % 2 == 0 else "top"
                    )
                )
            
            # Update axes for this subplot
            # Increase top margin to create more space between title and graph content
            fig.update_xaxes(
                title_text="Round", 
                row=row, col=1, 
                range=[0, self.statistics.num_rounds + 1], 
                title=dict(font=dict(color='black')), 
                tickfont=dict(color='black')
            )
            fig.update_yaxes(
                title_text="Strategy", 
                row=row, col=1, 
                showticklabels=False, 
                range=[-0.5, 0.5], 
                title=dict(font=dict(color='black'))
            )
        
        # Collect all strategy annotations from all players
        all_strategy_annotations = []
        if hasattr(fig, '_strategy_annotations'):
            all_strategy_annotations = fig._strategy_annotations
            delattr(fig, '_strategy_annotations')
        
        # Get existing annotations (subplot titles) - these are already in fig.layout.annotations
        existing_annotations = list(fig.layout.annotations) if hasattr(fig.layout, 'annotations') and fig.layout.annotations else []
        
        # Combine existing annotations (subplot titles) with strategy annotations
        all_annotations = existing_annotations + all_strategy_annotations
        
        # Increase height significantly for better visibility
        # Use more height per player to accommodate increased spacing between titles and graphs
        fig.update_layout(
            height=max(600 * num_players, 1000),  # Increased from 500px to 600px per player for more spacing
            title=dict(text="Strategy Evolution by Agent", font=dict(color='black')),
            showlegend=True,
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            ),
            margin=dict(l=50, r=50, t=120, b=50),  # Increased top margin from 100 to 120
            annotations=all_annotations,
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def get_strategy_evolution_tables(self) -> Dict[str, pd.DataFrame]:
        """Get strategy evolution tables for each agent, round by round - shows all rounds with current strategy"""
        if not self.statistics:
            return {}
        
        tables = {}
        
        # Get all rounds with strategies from log data (not just changes)
        for player in self.statistics.players:
            table_data = []
            current_strategy = None
            previous_strategy = None
            
            # Iterate through all rounds to build complete table
            for round_idx, round_data in enumerate(self.statistics.log_data):
                round_num = round_idx + 1
                
                # Get current strategy for this round
                if "strategies" in round_data and player in round_data["strategies"]:
                    current_strategy = round_data["strategies"][player]
                
                # Check if there was a strategy change in this round
                strategy_changed = False
                is_initial = False
                reasoning = ""
                
                if "strategy_changes" in round_data and player in round_data["strategy_changes"]:
                    change_data = round_data["strategy_changes"][player]
                    if change_data:
                        old_strat = change_data.get("old_strategy")
                        new_strat = change_data.get("new_strategy", "")
                        is_initial = change_data.get("is_initial", False)
                        
                        # Only consider it a real change if the name actually changed
                        if old_strat is not None and old_strat != new_strat:
                            strategy_changed = True
                            previous_strategy = old_strat
                            current_strategy = new_strat
                        elif is_initial:
                            # Initial strategy
                            current_strategy = new_strat
                            previous_strategy = None
                        
                        reasoning = change_data.get("reasoning", "") or ""
                
                # Only add row if we have a strategy
                if current_strategy:
                    # Determine type - only show "Strategy Change" if the name actually changed
                    if is_initial:
                        strategy_type = "Initial Strategy"
                    elif strategy_changed and previous_strategy and previous_strategy != current_strategy:
                        strategy_type = "Strategy Change"
                    else:
                        # Strategy name didn't change, so it's just the current strategy being maintained
                        strategy_type = "Current Strategy"
                    
                    # Process reasoning to make it shorter and more cohesive
                    reasoning_display = self._format_reasoning(reasoning) if (strategy_changed or is_initial) and reasoning else ""
                    
                    # For "Previous Strategy" column: show previous strategy only if it actually changed
                    prev_strategy_display = previous_strategy if (strategy_changed and previous_strategy) else "-"
                    
                    table_data.append({
                        "Round": round_num,
                        "Strategy": current_strategy,
                        "Previous Strategy": prev_strategy_display,
                        "Type": strategy_type,
                        "Reasoning": reasoning_display
                    })
                    
                    # Update previous_strategy for next round
                    # If strategy changed, update it; otherwise keep the same
                    if strategy_changed or is_initial:
                        previous_strategy = current_strategy
            
            # Create DataFrame
            if table_data:
                df = pd.DataFrame(table_data)
                tables[player] = df
            else:
                # Create empty table with proper structure
                tables[player] = pd.DataFrame(columns=["Round", "Strategy", "Previous Strategy", "Type", "Reasoning"])
        
        return tables
    
    def _format_reasoning(self, reasoning: str, max_length: int = 100) -> str:
        """
        Format reasoning text to be shorter and more cohesive for table display.
        Extracts key sentences and removes redundant information.
        Returns empty string if no reasoning provided (e.g., when strategy doesn't change).
        """
        if not reasoning or not reasoning.strip():
            return ""  # Return empty string when no reasoning (e.g., when strategy doesn't change)
        
        # Clean up the reasoning text
        reasoning = reasoning.strip()
        
        # Remove excessive whitespace
        import re
        reasoning = re.sub(r'\s+', ' ', reasoning)
        
        # If reasoning is already short enough, return as is
        if len(reasoning) <= max_length:
            return reasoning
        
        # Try to find a good breaking point (end of sentence, comma, etc.)
        # First, try to break at sentence boundaries
        sentences = re.split(r'[.!?]\s+', reasoning)
        if sentences:
            # Take first sentence(s) that fit within max_length
            result = ""
            for sentence in sentences:
                if len(result) + len(sentence) + 2 <= max_length - 3:  # -3 for "..."
                    if result:
                        result += ". " + sentence
                    else:
                        result = sentence
                else:
                    break
            
            if result and len(result) < len(reasoning):
                # If we got something meaningful, return it with ellipsis
                if not result.endswith(('.', '!', '?')):
                    result += "..."
                return result
        
        # If sentence splitting didn't work well, try breaking at commas
        if ',' in reasoning:
            parts = reasoning.split(',')
            result = parts[0]
            for part in parts[1:]:
                if len(result) + len(part) + 2 <= max_length - 3:
                    result += ", " + part
                else:
                    break
            if len(result) < len(reasoning):
                return result + "..."
        
        # Last resort: simple truncation at word boundary
        if len(reasoning) > max_length:
            truncated = reasoning[:max_length - 3]
            # Try to break at last space to avoid cutting words
            last_space = truncated.rfind(' ')
            if last_space > max_length * 0.7:  # Only use if we got most of the text
                truncated = truncated[:last_space]
            return truncated + "..."
        
        return reasoning