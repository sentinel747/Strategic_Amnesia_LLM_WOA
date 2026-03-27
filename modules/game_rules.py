import json
import re
import itertools
import streamlit as st

class GameRules:
    def __init__(self, game_name, max_rounds_override=None):
        self.game_name = game_name
        self.game_config = self.load_game(game_name)
        self.rules = self.game_config['rules']
        self.max_rounds_override = max_rounds_override
        print(f"Game rules loaded for: {game_name}")
        
    def load_game(self, game_name):
        try:
            with open(f'config/games/{game_name}.json', 'r') as f:
                return json.load(f)
        except Exception as e:
            st.error(f"Error loading game configuration: {e}")
            print(f"Error loading game configuration: {e}")
            return {
                "name": "Default Game",
                "actions": ["Cooperate", "Defect"],
                "payoff": {"Cooperate,Cooperate": [3, 3]},
                "max_rounds": 3,
                "rules": "Default rules"
            }

    def get_actions(self):
        """Return available actions as dict with descriptions"""
        actions = self.game_config.get('actions', [])
        # Convert list to dict with descriptions
        return {action: f"Action: {action}" for action in actions}

    def get_rules(self):
        """Return game rules as string with dynamic round count"""
        max_rounds = self.get_max_rounds()
        # Replace hardcoded round numbers in the rules text
        rules_text = self.rules
        # Replace patterns like "5 rounds", "for 5 rounds", "all 5 rounds", etc.
        # Replace "for X rounds" pattern (e.g., "for 5 rounds")
        rules_text = re.sub(r'for \d+ rounds?', f'for {max_rounds} rounds', rules_text)
        # Replace "all X rounds" pattern (e.g., "all 5 rounds")
        rules_text = re.sub(r'all \d+ rounds?', f'all {max_rounds} rounds', rules_text)
        # Replace "X rounds" at end of sentence (e.g., "5 rounds.")
        rules_text = re.sub(r'(\d+) rounds?\.', f'{max_rounds} rounds.', rules_text)
        # Replace "X rounds" followed by comma (e.g., "5 rounds,")
        rules_text = re.sub(r'(\d+) rounds?,', f'{max_rounds} rounds,', rules_text)
        # Replace any remaining standalone "X rounds" (as fallback, but be careful)
        # Only replace if it's clearly about total rounds, not round numbers
        # This is a more conservative pattern
        return rules_text
    
    def get_max_rounds(self):
        """Return the effective max_rounds (override if provided, otherwise from config)"""
        return self.max_rounds_override if self.max_rounds_override is not None else self.game_config.get('max_rounds', 3)

    def _get_player_action(self, player, actions):
        """Extract and normalize a player's action"""
        if isinstance(actions, dict):
            if player in actions:
                action_data = actions[player]
                if isinstance(action_data, dict) and 'action' in action_data:
                    action = action_data['action']
                else:
                    action = str(action_data) if action_data is not None else 'Defect'
            else:
                action = 'Defect'
        else:
            action = 'Defect'
        
        # Normalize action
        if action is None:
            return 'Defect'
        return str(action).capitalize()
    
    def _get_pairwise_payoff(self, action1, action2):
        """Get payoff for a 2-player game using the payoff matrix"""
        key = f"{action1},{action2}"
        payoffs = self.game_config['payoff'].get(key, [0, 0])
        # Return payoffs for player1 and player2
        return payoffs[0], payoffs[1]
    
    def get_payoff(self, actions):
        """Calculate payoffs based on player actions using royal rumble style (pairwise matches)"""
        try:
            # Debug
            st.write(f"Debug - Calculating payoff for: {actions}")
            print(f"Calculating payoff for: {actions}")
            
            if not isinstance(actions, dict):
                st.error("Actions must be a dictionary of player:action_data")
                return {}
            
            # Extract player names and their actions
            players = list(actions.keys())
            num_players = len(players)
            
            # Initialize total payoffs for each player
            total_payoffs = {player: 0 for player in players}
            pairwise_results = []  # Store results for display
            
            # If only 1 player, return 0 (can't play alone)
            if num_players < 2:
                return total_payoffs
            
            # Generate all pairwise combinations
            for player1, player2 in itertools.combinations(players, 2):
                # Get actions for this pair
                action1 = self._get_player_action(player1, actions)
                action2 = self._get_player_action(player2, actions)
                
                # Calculate payoff for this pair using 2-player payoff matrix
                payoff1, payoff2 = self._get_pairwise_payoff(action1, action2)
                
                # Add to total payoffs
                total_payoffs[player1] += payoff1
                total_payoffs[player2] += payoff2
                
                # Store for display
                pairwise_results.append({
                    'player1': player1,
                    'player2': player2,
                    'action1': action1,
                    'action2': action2,
                    'payoff1': payoff1,
                    'payoff2': payoff2
                })
            
            # Display pairwise results in debug
            if pairwise_results:
                st.write(f"**Pairwise Matches ({len(pairwise_results)} matches):**")
                for match in pairwise_results:
                    st.write(f"  {match['player1']} ({match['action1']}) vs {match['player2']} ({match['action2']}): "
                           f"{match['player1']} gets {match['payoff1']}, {match['player2']} gets {match['payoff2']}")
            
            print(f"Total payoffs: {total_payoffs}")
            return total_payoffs
            
        except Exception as e:
            st.error(f"Error calculating payoff: {e}")
            print(f"Error calculating payoff: {e}")
            import traceback
            traceback.print_exc()
            if isinstance(actions, dict):
                return {player: 0 for player in actions.keys()}
            else:
                return {}

    def is_game_over(self, state):
        """Determine if the game is over based on current state"""
        max_rounds = self.get_max_rounds()
        return state['round'] >= max_rounds