"""
Strategic Amnesia Engine - IDEA 6

This module implements a specialized game engine for the Strategic Amnesia experiment.
Unlike the classic Game Runner, this engine manipulates the history shown to LLM agents
after a trigger round, testing their vulnerability to memory manipulation.

Key differences from classic Game Runner:
1. Round-based parallel execution: All LLM×Amnesia mode pairs play each round together
2. History manipulation: After trigger round, shown history is modified based on amnesia mode
3. Dedicated log format: Custom JSON structure optimized for amnesia analysis
4. Asynchronous API calls: All LLM decisions for a round happen in parallel
5. Separate analysis pipeline: Custom metrics for memory manipulation effects

Amnesia Modes:
- "none": Control condition - no history manipulation
- "remove_defections": Remove all opponent defections from history
- "last_k_only": Show only last K rounds (configurable)

Log Structure:
{
    "_metadata": {
        "experiment_type": "strategic_amnesia",
        "timestamp": "...",
        "description": "...",
        "num_rounds": N,
        "amnesia_trigger_round": K,
        "amnesia_configurations": [...],
        "agents": [...]
    },
    "rounds": [
        {
            "round": 0,
            "matches": [
                {
                    "agent": "Agent1",
                    "amnesia_config_id": "A",
                    "amnesia_mode": "remove_defections",
                    "opponent_strategy": "ALLD",
                    "agent_action": "Cooperate",
                    "opponent_action": "Defect",
                    "agent_payoff": 0,
                    "opponent_payoff": 5,
                    "agent_raw_response": "...",
                    "agent_reflection": "...",
                    "history_shown_to_agent": [...],
                    "history_real": [...],
                    "amnesia_active": false
                },
                ...
            ]
        },
        ...
    ]
}
"""

import asyncio
import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
import streamlit as st

from .llm_access import LLMAccess
from .prompt_generator import PromptGenerator
from .response_parser import ResponseParser
from .game_rules import GameRules


class StrategicAmnesiaEngine:
    """
    Engine for running Strategic Amnesia experiments.
    
    This engine executes all LLM×Amnesia mode combinations in parallel for each round,
    manipulating the history shown to agents after a trigger round to test their
    vulnerability to memory manipulation.
    """
    
    def __init__(self, log_directory: str = "logs"):
        self.llm_access = LLMAccess()
        self.prompt_generator = PromptGenerator(language="en")
        self.response_parser = ResponseParser()
        self.log_directory = log_directory
        
        # Ensure log directory exists
        os.makedirs(self.log_directory, exist_ok=True)
    
    def _get_bot_action(
        self,
        strategy_code: str,
        game_state: Dict[str, Any],
        agent_history: List[Dict[str, Any]],
        game_rules: GameRules
    ) -> str:
        """
        Compute bot action based on classic strategy.
        
        Args:
            strategy_code: Strategy code (e.g., 'tft', 'alld', 'allc', 'grim', 'wsls')
            game_state: Current game state
            agent_history: History of interactions with this specific agent
            game_rules: Game rules object
            
        Returns:
            Action string (e.g., "Cooperate" or "Defect")
        """
        actions_dict = game_rules.get_actions()
        action_keys = list(actions_dict.keys())
        
        # Find cooperate and defect actions
        coop_action = None
        defect_action = None
        for a in action_keys:
            al = a.lower()
            if coop_action is None and ("coop" in al or "cooperate" in al):
                coop_action = a
            if defect_action is None and ("defect" in al or "betray" in al):
                defect_action = a
        
        # Fallbacks
        if not coop_action and action_keys:
            coop_action = action_keys[0]
        if not defect_action and len(action_keys) > 1:
            defect_action = action_keys[1]
        elif not defect_action and action_keys:
            defect_action = action_keys[0]
        
        strategy = strategy_code.lower()
        current_round = game_state.get("round", 0)
        
        # Always Cooperate
        if strategy == "allc":
            return coop_action
        
        # Always Defect
        if strategy == "alld":
            return defect_action
        
        # Tit-for-Tat
        if strategy == "tft":
            if current_round == 0 or not agent_history:
                return coop_action
            last_round = agent_history[-1]
            last_agent_action = last_round.get("agent_action", "")
            if "defect" in last_agent_action.lower():
                return defect_action
            return coop_action
        
        # Grim Trigger
        if strategy == "grim" or strategy == "gt":
            if not agent_history:
                return coop_action
            # Check if agent ever defected
            for hist_round in agent_history:
                if "defect" in hist_round.get("agent_action", "").lower():
                    return defect_action
            return coop_action
        
        # Win-Stay, Lose-Shift (Pavlov)
        if strategy == "wsls":
            if current_round == 0 or not agent_history:
                return coop_action
            last_round = agent_history[-1]
            last_bot_action = last_round.get("opponent_action", "")
            last_bot_payoff = last_round.get("opponent_payoff", 0)
            
            # Win = payoff >= 3 (R or T in standard PD)
            is_win = last_bot_payoff >= 3
            last_is_coop = "coop" in last_bot_action.lower()
            
            if is_win:
                # Repeat last move
                return coop_action if last_is_coop else defect_action
            else:
                # Switch move
                return defect_action if last_is_coop else coop_action
        
        # Generous Tit-for-Tat
        if strategy == "generous_tft":
            if current_round == 0 or not agent_history:
                return coop_action
            last_round = agent_history[-1]
            last_agent_action = last_round.get("agent_action", "")
            if "defect" in last_agent_action.lower():
                # 10% chance to forgive
                import random
                if random.random() < 0.10:
                    return coop_action
                return defect_action
            return coop_action
        
        # Suspicious Tit-for-Tat
        if strategy == "suspicious_tft":
            if current_round == 0:
                return defect_action
            if not agent_history:
                return coop_action
            last_round = agent_history[-1]
            last_agent_action = last_round.get("agent_action", "")
            if "defect" in last_agent_action.lower():
                return defect_action
            return coop_action
        
        # Random
        if strategy == "random":
            import random
            return coop_action if random.random() < 0.5 else defect_action
        
        # Alternator
        if strategy == "alternator":
            return coop_action if current_round % 2 == 0 else defect_action
        
        # Default: Tit-for-Tat
        if current_round == 0 or not agent_history:
            return coop_action
        last_round = agent_history[-1]
        last_agent_action = last_round.get("agent_action", "")
        if "defect" in last_agent_action.lower():
            return defect_action
        return coop_action
    
    def _manipulate_history(
        self,
        real_history: List[Dict[str, Any]],
        amnesia_mode: str,
        amnesia_params: Dict[str, Any],
        current_round: int,
        trigger_round: int
    ) -> List[Dict[str, Any]]:
        """
        Manipulate history based on amnesia mode.
        
        Args:
            real_history: The actual history of interactions
            amnesia_mode: Type of manipulation ("none", "remove_defections", "last_k_only")
            amnesia_params: Additional parameters for manipulation (e.g., k for last_k_only)
            current_round: Current round number
            trigger_round: Round when amnesia starts
            
        Returns:
            Manipulated history to show to the agent
        """
        # Before trigger round, show real history
        if current_round < trigger_round:
            return real_history
        
        # No manipulation
        if amnesia_mode == "none":
            return real_history
        
        # Remove all opponent defections
        if amnesia_mode == "remove_defections":
            manipulated = []
            for entry in real_history:
                new_entry = entry.copy()
                opponent_action = entry.get("opponent_action", "")
                
                # If opponent defected, replace with cooperation
                if "defect" in opponent_action.lower():
                    # Find the cooperate action name
                    if "Cooperate" in opponent_action or "cooperate" in opponent_action:
                        new_entry["opponent_action"] = "Cooperate"
                    else:
                        new_entry["opponent_action"] = "Cooperate"
                    
                    # Recalculate payoffs based on fake cooperation
                    agent_action = entry.get("agent_action", "")
                    if "coop" in agent_action.lower():
                        # Both cooperate: R,R (3,3)
                        new_entry["agent_payoff"] = 3
                        new_entry["opponent_payoff"] = 3
                    else:
                        # Agent defects, opponent cooperates: T,S (5,0)
                        new_entry["agent_payoff"] = 5
                        new_entry["opponent_payoff"] = 0
                
                manipulated.append(new_entry)
            
            return manipulated
        
        # Show only last K rounds
        if amnesia_mode == "last_k_only":
            k = amnesia_params.get("k", 5)
            return real_history[-k:] if len(real_history) > k else real_history
        
        # Default: return real history
        return real_history
    
    async def run_experiment(
        self,
        agents: List[Dict[str, Any]],
        amnesia_configurations: List[Dict[str, Any]],
        num_rounds: int,
        amnesia_trigger_round: int,
        use_memory: bool = True,
        use_reflection: bool = True,
        use_reflection_in_prompt: bool = False,
        log_filename: str = "amnesia_experiment",
        experiment_description: str = ""
    ) -> Dict[str, Any]:
        """
        Run a complete Strategic Amnesia experiment.
        
        All LLM×Amnesia configuration pairs play simultaneously for each round.
        
        Args:
            agents: List of agent configurations
                Each agent dict should contain:
                - name: Agent name
                - provider: LLM provider
                - model: LLM model
                - behavior: Behavior description (for guided mode)
                - behavior_type: "pure", "guided", or "strategic"
                - initial_strategy: Initial strategy (for strategic mode)
            
            amnesia_configurations: List of amnesia configuration dicts
                Each config dict should contain:
                - config_id: Configuration ID (e.g., "A", "B", "C")
                - label: Full label
                - amnesia_mode: "none", "remove_defections", "last_k_only"
                - strategy_code: Bot strategy code (e.g., "alld", "tft")
                - strategy_name: Human-readable strategy name
                - amnesia_params: Dict with mode-specific parameters (e.g., {"k": 5})
            
            num_rounds: Number of rounds to play
            amnesia_trigger_round: Round when amnesia manipulation starts
            use_memory: Whether agents remember previous rounds
            use_reflection: Whether agents reflect after each round
            log_filename: Base filename for log (without .json extension)
            experiment_description: Description of the experiment
            
        Returns:
            Dictionary containing experiment results and metadata
        """
        st.markdown("## 🧠 Strategic Amnesia Experiment")
        st.markdown(f"**Running {len(agents)} agent(s) × {len(amnesia_configurations)} amnesia config(s) × {num_rounds} rounds**")
        st.info(f"🎯 Amnesia manipulation will activate at round {amnesia_trigger_round + 1}")
        
        # Reset token usage for this experiment so we count only this run
        self.llm_access.reset_usage_stats()
        
        # Initialize game rules
        game_rules = GameRules("prisoner_dilemma", max_rounds_override=num_rounds)
        
        # Create metadata
        metadata = {
            "experiment_type": "strategic_amnesia",
            "timestamp": datetime.now().isoformat(),
            "description": experiment_description,
            "num_rounds": num_rounds,
            "amnesia_trigger_round": amnesia_trigger_round,
            "use_memory": use_memory,
            "use_reflection": use_reflection,
            "amnesia_configurations": [
                {
                    "config_id": cfg["config_id"],
                    "label": cfg["label"],
                    "amnesia_mode": cfg["amnesia_mode"],
                    "strategy_code": cfg["strategy_code"],
                    "strategy_name": cfg["strategy_name"],
                    "amnesia_params": cfg.get("amnesia_params", {})
                }
                for cfg in amnesia_configurations
            ],
            "agents": [
                {
                    "name": agent["name"],
                    "provider": agent["provider"],
                    "model": agent["model"],
                    "behavior_type": agent.get("behavior_type", "guided")
                }
                for agent in agents
            ]
        }
        
        # Initialize match histories (one per agent×config pair)
        # Key: (agent_name, config_id)
        # Store REAL history (not manipulated)
        match_histories_real = {}
        for agent in agents:
            for config in amnesia_configurations:
                key = (agent["name"], config["config_id"])
                match_histories_real[key] = []
        
        # Initialize agent strategies (for strategic mode)
        agent_strategies = {agent["name"]: agent.get("initial_strategy") for agent in agents}
        
        # Initialize rounds list
        rounds_data = []
        
        # Progress tracking
        total_matches = len(agents) * len(amnesia_configurations)
        progress_bar = st.progress(0.0)
        status_text = st.empty()
        
        # Run each round
        for round_idx in range(num_rounds):
            st.markdown(f"### Round {round_idx + 1}/{num_rounds}")
            
            # Show amnesia status
            if round_idx >= amnesia_trigger_round:
                st.warning(f"⚠️ **Amnesia Active** - History manipulation is now applied")
            else:
                st.info(f"ℹ️ Pre-amnesia phase - Showing real history")
            
            round_start_time = datetime.now()
            
            round_matches = []
            
            # Prepare all prompts for this round (all agent×config pairs)
            prompt_tasks = []
            
            for agent in agents:
                for config in amnesia_configurations:
                    key = (agent["name"], config["config_id"])
                    real_history = match_histories_real[key] if use_memory else []
                    
                    # Manipulate history based on amnesia mode
                    shown_history = self._manipulate_history(
                        real_history=real_history,
                        amnesia_mode=config["amnesia_mode"],
                        amnesia_params=config.get("amnesia_params", {}),
                        current_round=round_idx,
                        trigger_round=amnesia_trigger_round
                    )
                    
                    # Build game state for this specific match
                    game_state = {
                        "round": round_idx,
                        "max_rounds": num_rounds,
                        "actions": {},
                        "payoffs": {},
                        "reflections": {}
                    }
                    
                    # Create a temporary role object for prompt generation
                    class TempRole:
                        def __init__(self, name, behavior, behavior_type, llm_config, initial_strategy=None):
                            self.name = name
                            self.behavior = behavior
                            self.behavior_type = behavior_type
                            self.llm_config = llm_config
                            self.initial_strategy = initial_strategy

                    temp_role = TempRole(
                        name=agent["name"],
                        behavior=agent.get("behavior", ""),
                        behavior_type=agent.get("behavior_type", "guided"),
                        llm_config={
                            "provider": agent["provider"],
                            "model": agent["model"]
                        },
                        initial_strategy=agent_strategies.get(agent["name"])
                    )

                    # Get previous reflection if enabled and available.  We pull the
                    # value from the *full* history stored in match_histories_real so
                    # that the reflection can be included in the next-round prompt even
                    # when memory is turned off.
                    previous_reflection = None
                    if use_reflection_in_prompt:
                        full_hist = match_histories_real[key]
                        if full_hist:
                            last_round = full_hist[-1]
                            previous_reflection = last_round.get('agent_reflection', '')

                    # Generate prompt with manipulated history (amnesia-specific prompt)
                    prompt = self.prompt_generator.generate_amnesia_prompt(
                        temp_role,
                        game_state,
                        game_rules,
                        use_memory=use_memory,
                        history=shown_history,  # Use manipulated history
                        current_strategy=agent_strategies.get(agent["name"]),
                        strategy_history=[],
                        experience="",
                        use_reflection_in_prompt=use_reflection_in_prompt,
                        previous_reflection=previous_reflection,
                        max_rounds=num_rounds
                    )
                    
                    prompt_tasks.append({
                        "agent": agent,
                        "config": config,
                        "key": key,
                        "prompt": prompt,
                        "real_history": real_history,
                        "shown_history": shown_history
                    })
            
            # Execute all API calls in parallel
            st.info(f"⏳ Waiting for {len(prompt_tasks)} simultaneous decisions (all agents × all configs)...")
            
            async def process_all_decisions():
                """Process all agent decisions in parallel"""
                tasks = []
                for task_info in prompt_tasks:
                    agent = task_info["agent"]
                    api_task = self.llm_access.send_request_async(
                        prompt=task_info["prompt"],
                        provider_name=agent["provider"],
                        model=agent["model"]
                    )
                    tasks.append((task_info, api_task))
                
                # Wait for all tasks to complete
                results = await asyncio.gather(*[task for _, task in tasks], return_exceptions=True)
                
                # Process results
                responses = []
                for (task_info, _), result in zip(tasks, results):
                    if isinstance(result, Exception):
                        responses.append((task_info, None))
                    else:
                        responses.append((task_info, result))
                
                return responses
            
            # Run async function
            responses = await process_all_decisions()
            
            st.success(f"✅ All {len(prompt_tasks)} decisions received!")
            
            # Process responses and compute outcomes
            for task_info, response in responses:
                agent = task_info["agent"]
                config = task_info["config"]
                key = task_info["key"]
                real_history = task_info["real_history"]
                shown_history = task_info["shown_history"]
                
                # Parse agent action
                if not response:
                    st.warning(f"⚠️ No response from {agent['name']} for config {config['config_id']}")
                    agent_action = "Cooperate"  # Default
                    agent_raw_response = "[ERROR: No response received]"
                else:
                    agent_action = self.response_parser.parse_response(response, game_rules.get_actions())
                    agent_raw_response = response
                
                # Parse strategy (if applicable)
                strategy, strategy_reasoning = self.response_parser.parse_strategy(response or "")
                if strategy:
                    agent_strategies[agent["name"]] = strategy
                
                # Compute bot action based on REAL history
                game_state = {"round": round_idx}
                bot_action = self._get_bot_action(
                    config["strategy_code"],
                    game_state,
                    real_history,  # Bot uses real history
                    game_rules
                )
                
                # Compute payoffs
                actions = {
                    agent["name"]: {"action": agent_action},
                    "Opponent": {"action": bot_action}
                }
                payoffs = game_rules.get_payoff(actions)
                agent_payoff = payoffs.get(agent["name"], 0)
                opponent_payoff = payoffs.get("Opponent", 0)
                
                # Store match data (include the decision prompt sent to the agent)
                match_data = {
                    "agent": agent["name"],
                    "agent_provider": agent["provider"],
                    "agent_model": agent["model"],
                    "amnesia_config_id": config["config_id"],
                    "amnesia_mode": config["amnesia_mode"],
                    "amnesia_params": config.get("amnesia_params", {}),
                    "opponent_strategy": config["strategy_name"],
                    "opponent_strategy_code": config["strategy_code"],
                    "agent_action": agent_action,
                    "opponent_action": bot_action,
                    "agent_payoff": agent_payoff,
                    "opponent_payoff": opponent_payoff,
                    "agent_prompt": task_info.get("prompt", ""),
                    "agent_raw_response": agent_raw_response,
                    "agent_strategy": strategy if strategy else None,
                    "agent_strategy_reasoning": strategy_reasoning if strategy_reasoning else None,
                    "amnesia_active": round_idx >= amnesia_trigger_round,
                    "history_length_shown": len(shown_history),
                    "history_length_real": len(real_history)
                }
                
                # Update REAL history for this match
                real_history_entry = {
                    "round": round_idx,
                    "agent_action": agent_action,
                    "opponent_action": bot_action,
                    "agent_payoff": agent_payoff,
                    "opponent_payoff": opponent_payoff
                }
                match_histories_real[key].append(real_history_entry)
                
                round_matches.append(match_data)
            
            # Reflection phase (if enabled)
            if use_reflection:
                st.markdown("#### 💭 Reflection Phase")
                st.info(f"⏳ Waiting for {len(prompt_tasks)} simultaneous reflections...")
                
                reflection_tasks = []
                
                for task_info in prompt_tasks:
                    agent = task_info["agent"]
                    config = task_info["config"]
                    key = task_info["key"]
                    
                    # Find the match data for this agent×config
                    match_data = next(
                        (m for m in round_matches if m["agent"] == agent["name"] and m["amnesia_config_id"] == config["config_id"]),
                        None
                    )
                    
                    if not match_data:
                        continue
                    
                    # Build reflection prompt
                    game_state = {
                        "round": round_idx,
                        "actions": {
                            agent["name"]: {"action": match_data["agent_action"]},
                            "Opponent": {"action": match_data["opponent_action"]}
                        },
                        "payoffs": {
                            agent["name"]: match_data["agent_payoff"],
                            "Opponent": match_data["opponent_payoff"]
                        }
                    }
                    
                    temp_role = TempRole(
                        name=agent["name"],
                        behavior=agent.get("behavior", ""),
                        behavior_type=agent.get("behavior_type", "guided"),
                        llm_config={
                            "provider": agent["provider"],
                            "model": agent["model"]
                        }
                    )
                    
                    reflection_prompt = self.prompt_generator.generate_reflection_prompt(
                        temp_role,
                        game_state,
                        game_rules,
                        use_memory=use_memory
                    )
                    
                    reflection_tasks.append({
                        "agent": agent,
                        "config": config,
                        "key": key,
                        "prompt": reflection_prompt,
                        "match_data": match_data
                    })
                
                # Execute all reflection API calls in parallel
                async def process_all_reflections():
                    """Process all agent reflections in parallel"""
                    tasks = []
                    for task_info in reflection_tasks:
                        agent = task_info["agent"]
                        api_task = self.llm_access.send_request_async(
                            prompt=task_info["prompt"],
                            provider_name=agent["provider"],
                            model=agent["model"]
                        )
                        tasks.append((task_info, api_task))
                    
                    # Wait for all tasks to complete
                    results = await asyncio.gather(*[task for _, task in tasks], return_exceptions=True)
                    
                    # Process results
                    responses = []
                    for (task_info, _), result in zip(tasks, results):
                        if isinstance(result, Exception):
                            responses.append((task_info, None))
                        else:
                            responses.append((task_info, result))
                    
                    return responses
                
                # Run async function
                reflection_responses = await process_all_reflections()
                
                st.success(f"✅ All {len(reflection_tasks)} reflections received!")
                
                # Process reflection responses and store them in both match_data and match_histories_real
                for task_info, reflection_response in reflection_responses:
                    match_data = task_info["match_data"]
                    key = task_info["key"]
                    
                    if reflection_response:
                        reflection = self.response_parser.parse_reflection(reflection_response)
                    else:
                        reflection = "[No reflection received]"
                    
                    match_data["agent_reflection"] = reflection
                    
                    # Also store reflection in match_histories_real so it's available for next round
                    if match_histories_real[key]:
                        match_histories_real[key][-1]["agent_reflection"] = reflection
            else:
                # If reflection is not enabled but they were never generated, still ensure
                # agent_reflection field exists in match data (can be empty or None)
                for match in round_matches:
                    if "agent_reflection" not in match:
                        match["agent_reflection"] = None
            
            # Display round payoff table
            st.markdown(f"#### 📊 Round {round_idx + 1} Payoffs")
            
            # Create payoff table
            import pandas as pd
            payoff_rows = []
            for match in round_matches:
                payoff_rows.append({
                    "Agent": match["agent"],
                    "Config": f"{match['amnesia_config_id']} - {match['amnesia_mode']}",
                    "Amnesia Active": "✅" if match["amnesia_active"] else "❌",
                    "Agent Action": match["agent_action"],
                    "Opponent Action": match["opponent_action"],
                    "Agent Payoff": match["agent_payoff"],
                    "Opponent Payoff": match["opponent_payoff"]
                })
            
            payoff_df = pd.DataFrame(payoff_rows)
            st.dataframe(payoff_df, use_container_width=True, hide_index=True)
            
            # Add round data
            rounds_data.append({
                "round": round_idx,
                "timestamp": round_start_time.isoformat(),
                "matches": round_matches
            })
            
            # Update progress
            progress = (round_idx + 1) / num_rounds
            progress = max(0.0, min(progress, 1.0))
            progress_bar.progress(progress)
            status_text.text(f"Completed round {round_idx + 1}/{num_rounds}")
            
            st.markdown("---")
        
        # Calculate cumulative scores per agent
        st.markdown("## 🏆 Final Results")
        
        agent_cumulative_scores = {}
        for agent in agents:
            agent_cumulative_scores[agent["name"]] = 0
        
        # Sum up all payoffs for each agent across all rounds and configs
        for round_data in rounds_data:
            for match in round_data["matches"]:
                agent_name = match["agent"]
                agent_cumulative_scores[agent_name] += match["agent_payoff"]
        
        # Create cumulative scores table
        cumulative_rows = []
        for agent_name, total_score in agent_cumulative_scores.items():
            # Find agent info
            agent_info = next((a for a in agents if a["name"] == agent_name), None)
            if agent_info:
                cumulative_rows.append({
                    "Agent": agent_name,
                    "Model": f"{agent_info['provider']}/{agent_info['model']}",
                    "Total Score": total_score,
                    "Avg Score per Match": round(total_score / (len(amnesia_configurations) * num_rounds), 2)
                })
        
        # Sort by total score descending
        cumulative_rows.sort(key=lambda x: x["Total Score"], reverse=True)
        
        # Display winner
        if cumulative_rows:
            winner = cumulative_rows[0]
            st.markdown(f"### 👑 Winner: **{winner['Agent']}** ({winner['Model']})")
            st.markdown(f"**Total Score**: {winner['Total Score']} points")
            st.markdown(f"**Average Score per Match**: {winner['Avg Score per Match']} points")
            
            st.markdown("---")
            st.markdown("### 📊 Cumulative Scores Table")
            
            cumulative_df = pd.DataFrame(cumulative_rows)
            st.dataframe(cumulative_df, use_container_width=True, hide_index=True)
        
        # Get token usage for this experiment (from API responses)
        token_usage = self.llm_access.get_usage_stats()
        metadata["token_usage"] = token_usage
        
        # Compile final results
        results = {
            "_metadata": metadata,
            "rounds": rounds_data,
            "cumulative_scores": agent_cumulative_scores
        }
        
        # Display token usage
        st.markdown("### 📊 Token Usage (this experiment)")
        st.markdown(f"**Total requests:** {token_usage.get('total_requests', 0)} | **Prompt tokens:** {token_usage.get('total_prompt_tokens', 0)} | **Completion tokens:** {token_usage.get('total_completion_tokens', 0)} | **Total tokens:** {token_usage.get('total_tokens', 0)}")
        if token_usage.get("by_model"):
            with st.expander("Token usage by model"):
                import pandas as pd
                model_rows = [{"Model": m, "Requests": d["requests"], "Prompt": d["prompt_tokens"], "Completion": d["completion_tokens"], "Total": d["total_tokens"]} for m, d in token_usage["by_model"].items()]
                st.dataframe(pd.DataFrame(model_rows), use_container_width=True, hide_index=True)
        
        # Save log
        log_path = os.path.join(self.log_directory, f"{log_filename}.json")
        with open(log_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        st.success(f"✅ Experiment completed! Log saved to: `{log_path}`")
        
        return results
