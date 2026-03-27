import re
import streamlit as st

class ResponseParser:
    def parse_response(self, response, game_actions):
        if not response:
            st.warning("Warning: Response is empty. Returning default action.")
            print("Warning: Response is empty. Returning default action.")
            return self._get_first_action(game_actions)
        
        match = re.search(r'<Action>(.*?)</Action>', response, re.DOTALL)
        if match:
            chosen_action = match.group(1).strip().lower()
            st.write(f"Extracted action: '{chosen_action}'")
            
            available_actions = self._normalize_actions(game_actions)
            
            for valid_action_key, valid_action_lower in available_actions.items():
                if valid_action_lower == chosen_action:
                    return valid_action_key
            
            for valid_action_key, valid_action_lower in available_actions.items():
                if valid_action_lower in chosen_action or chosen_action in valid_action_lower:
                    st.write(f"Fuzzy matched to: {valid_action_key}")
                    return valid_action_key
                    
            st.warning(f"Warning: Chosen action '{chosen_action}' is not in available actions: {list(available_actions.keys())}. Returning default action.")
            print(f"Warning: Chosen action '{chosen_action}' not found in: {list(available_actions.keys())}")
            return self._get_first_action(game_actions)
        else:
            response_lower = response.lower()
            available_actions = self._normalize_actions(game_actions)
            
            for valid_action_key, valid_action_lower in available_actions.items():
                if valid_action_lower in response_lower:
                    st.write(f"Found action mention in text: {valid_action_key}")
                    return valid_action_key
            
            st.warning("Warning: No valid <Action> tag or action mention found in response. Returning default action.")
            print("Warning: No valid action found in response")
            return self._get_first_action(game_actions)
            
    def _normalize_actions(self, game_actions):
        """Convert various possible action formats to a unified lowercase dictionary for comparison"""
        if isinstance(game_actions, dict):
            return {action: action.lower() for action in game_actions.keys()}
        elif isinstance(game_actions, list):
            return {action: action.lower() for action in game_actions}
        else:
            return {'default': 'default'}
    
    def _get_first_action(self, game_actions):
        """Get the first available action as the default value"""
        if isinstance(game_actions, dict) and game_actions:
            return list(game_actions.keys())[0]
        elif isinstance(game_actions, list) and game_actions:
            return game_actions[0]
        else:
            return "default"

    def parse_reflection(self, response):
        if not response:
            return "No reflection provided"
        
        # Try to find reflection in tags first
        match = re.search(r'<Reflection>(.*?)</Reflection>', response, re.DOTALL | re.IGNORECASE)
        if match:
            reflection = match.group(1).strip()
            if reflection:  # Only return if not empty
                return reflection
        
        # If no tags, try to find reflection content after common prefixes
        # Some models might not use tags but still provide reflections
        reflection_patterns = [
            r'(?:reflection|thought|analysis|consideration)[:\s]*(.*?)(?:\n\n|\Z)',
            r'(?:my|i|we)\s+(?:reflection|thought|analysis|consideration)[:\s]*(.*?)(?:\n\n|\Z)',
        ]
        
        for pattern in reflection_patterns:
            match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
            if match:
                reflection = match.group(1).strip()
                if reflection and len(reflection) > 10:  # Ensure it's substantial
                    return reflection
        
        # If still nothing, return the full response (might be a reflection without tags)
        # But limit length to avoid issues
        full_response = response.strip()
        if len(full_response) > 5000:
            full_response = full_response[:5000] + "... (truncated)"
        return full_response if full_response else "No reflection provided"
    
    def parse_strategy(self, response):
        """Extract strategy and reasoning from response"""
        if not response:
            return None, None
        
        strategy = None
        reasoning = None
        
        # Try to find strategy in tags
        strategy_match = re.search(r'<Strategy>(.*?)</Strategy>', response, re.DOTALL | re.IGNORECASE)
        if strategy_match:
            strategy = strategy_match.group(1).strip()
        
        # Try to find reasoning in tags
        reasoning_match = re.search(r'<StrategyReasoning>(.*?)</StrategyReasoning>', response, re.DOTALL | re.IGNORECASE)
        if reasoning_match:
            reasoning = reasoning_match.group(1).strip()
        
        # If no tags, try to find strategy mentions in text
        if not strategy:
            strategy_patterns = [
                r'(?:my|current|new)\s+strategy[:\s]*(.*?)(?:\n\n|\.\s|$|\Z)',
                r'strategy[:\s]*(.*?)(?:\n\n|\.\s|$|\Z)',
            ]
            for pattern in strategy_patterns:
                match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
                if match:
                    strategy = match.group(1).strip()
                    if len(strategy) > 200:  # Limit length
                        strategy = strategy[:200] + "..."
                    break

        # Handle malformed but common outputs like "StrategyTit-for-Tat" or
        # "StrategyReasoningInitial move..." without angle brackets.
        if not strategy:
            loose_strategy = re.search(
                r'(?:^|\n)\s*Strategy\s*[:\-]?\s*([^\n<]+)',
                response,
                re.IGNORECASE,
            )
            if loose_strategy:
                strategy = loose_strategy.group(1).strip()

        if not reasoning:
            loose_reasoning = re.search(
                r'(?:^|\n)\s*StrategyReasoning\s*[:\-]?\s*([^\n<]+)',
                response,
                re.IGNORECASE,
            )
            if loose_reasoning:
                reasoning = loose_reasoning.group(1).strip()
        
        return strategy, reasoning