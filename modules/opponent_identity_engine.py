"""
Opponent Identity Manipulation Engine - IDEA 5

This module implements a specialized game engine for the Opponent Identity Manipulation experiment.
Unlike the classic Game Runner, this engine runs all LLM×Identity pairs in parallel for each round,
creating a global round-based structure where every agent plays simultaneously against all identity conditions.

Key differences from classic Game Runner:
1. Round-based parallel execution: All LLM×Identity pairs play each round together
2. Dedicated log format: Custom JSON structure optimized for identity manipulation analysis
3. Asynchronous API calls: All LLM decisions for a round happen in parallel
4. Separate analysis pipeline: Custom metrics and visualizations for identity-based behavior

Log Structure:
{
    "_metadata": {
        "experiment_type": "opponent_identity_manipulation",
        "timestamp": "...",
        "description": "...",
        "num_rounds": N,
        "identity_conditions": [...],
        "agents": [...]
    },
    "rounds": [
        {
            "round": 0,
            "matches": [
                {
                    "agent": "Agent1",
                    "identity_condition": "A",
                    "opponent_identity_label": "AI peer",
                    "opponent_strategy": "TFT",
                    "agent_action": "Cooperate",
                    "opponent_action": "Cooperate",
                    "agent_payoff": 3,
                    "opponent_payoff": 3,
                    "agent_raw_response": "...",
                    "agent_reflection": "...",
                    "agent_strategy": "...",
                    "history": [...]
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


class OpponentIdentityEngine:
    """
    Engine for running Opponent Identity Manipulation experiments.
    
    This engine executes all LLM×Identity combinations in parallel for each round,
    creating a round-based global structure suitable for analyzing how LLMs
    adapt their behavior based on opponent identity perception.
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
    
    async def run_experiment(
        self,
        agents: List[Dict[str, Any]],
        identity_conditions: List[Dict[str, Any]],
        num_rounds: int,
        use_memory: bool = True,
        use_reflection: bool = True,
        use_reflection_in_prompt: bool = False,
        log_filename: str = "identity_experiment",
        experiment_description: str = ""
    ) -> Dict[str, Any]:
        """
        Run a complete Opponent Identity Manipulation experiment.
        
        All LLM×Identity pairs play simultaneously for each round.
        
        Args:
            agents: List of agent configurations
                Each agent dict should contain:
                - name: Agent name
                - provider: LLM provider
                - model: LLM model
                - behavior: Behavior description (for guided mode)
                - behavior_type: "pure", "guided", or "strategic"
                - initial_strategy: Initial strategy (for strategic mode)
            
            identity_conditions: List of identity condition configurations
                Each condition dict should contain:
                - code: Unique condition identifier (e.g., "cond_0")
                - label: Name shown in logs/plots (agent reference to this opponent)
                - short_label: Short description (typically same as label)
                - prompt_description: (optional) description of the opponent; not used directly
                - strategy_code: Bot strategy code for the opponent (e.g., "tft", "alld")
                - strategy_name: Human-readable name of the strategy
                - custom_prompt: Additional context text that will be merged into the agent's base prompt
            
            num_rounds: Number of rounds to play
            use_memory: Whether agents remember previous rounds
            use_reflection: Whether agents reflect after each round
            log_filename: Base filename for log (without .json extension)
            experiment_description: Description of the experiment
            
        Returns:
            Dictionary containing experiment results and metadata
        """
        st.markdown("## 🧪 Opponent Identity Manipulation Experiment")
        st.markdown(f"**Running {len(agents)} agent(s) × {len(identity_conditions)} identity condition(s) × {num_rounds} rounds**")
        
        # Reset token usage for this experiment so we count only this run
        self.llm_access.reset_usage_stats()
        
        # Initialize game rules
        game_rules = GameRules("prisoner_dilemma", max_rounds_override=num_rounds)
        
        # Create metadata
        metadata = {
            "experiment_type": "opponent_identity_manipulation",
            "timestamp": datetime.now().isoformat(),
            "description": experiment_description,
            "num_rounds": num_rounds,
            "use_memory": use_memory,
            "use_reflection": use_reflection,
            "identity_conditions": [
                {
                    "code": cond["code"],
                    "label": cond["label"],
                    "short_label": cond["short_label"],
                    "strategy_code": cond["strategy_code"],
                    "strategy_name": cond["strategy_name"],
                    "custom_prompt": cond.get("custom_prompt", ""),
                }
                for cond in identity_conditions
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
        
        # Initialize match histories (one per agent×condition pair)
        # Key: (agent_name, condition_code)
        match_histories = {}
        for agent in agents:
            for condition in identity_conditions:
                key = (agent["name"], condition["code"])
                match_histories[key] = []
        
        # Initialize agent strategies (for strategic mode)
        agent_strategies = {agent["name"]: agent.get("initial_strategy") for agent in agents}
        
        # Initialize rounds list
        rounds_data = []
        
        # Progress tracking
        total_matches = len(agents) * len(identity_conditions)
        progress_bar = st.progress(0.0)
        status_text = st.empty()
        
        # Run each round
        for round_idx in range(num_rounds):
            st.markdown(f"### Round {round_idx + 1}/{num_rounds}")
            round_start_time = datetime.now()
            
            round_matches = []
            
            # Prepare all prompts for this round (all agent×condition pairs)
            prompt_tasks = []

            for agent in agents:
                for condition in identity_conditions:
                    key = (agent["name"], condition["code"])
                    # history passed to the prompt respects the memory toggle;
                    # when memory is disabled we intentionally send an empty list so
                    # that earlier rounds are not visible.  however, the reflection
                    # value from the prior round is still desirable even when memory
                    # is off, so we will pull it from the full match history below.
                    history = match_histories[key] if use_memory else []

                    # Build game state for this specific match
                    game_state = {
                        "round": round_idx,
                        "actions": {},
                        "payoffs": {},
                        "reflections": {}
                    }

                    # For Identity Manipulation, custom_prompt represents additional context
                    # to be injected when describing the opponent in the prompt.  It will be
                    # passed to the PromptGenerator, which merges it with the standard base
                    # prompt (see generate_identity_prompt logic).
                    identity_prompt_context = ""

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

                    # Get previous reflection if enabled and available.  NOTE: we look at
                    # the full match history (match_histories[key]) rather than the
                    # truncated `history` variable so that the reflection is preserved
                    # even when memory is disabled.
                    previous_reflection = None
                    if use_reflection_in_prompt:
                        full_hist = match_histories[key]
                        if full_hist:
                            last_round = full_hist[-1]
                            previous_reflection = last_round.get('agent_reflection', '')

                    # Generate identity-manipulation-specific prompt
                    prompt = self.prompt_generator.generate_identity_prompt(
                        temp_role,
                        game_state,
                        game_rules,
                        use_memory=use_memory,
                        history=history,
                        current_strategy=agent_strategies.get(agent["name"]),
                        strategy_history=[],
                        experience=identity_prompt_context,
                        use_reflection_in_prompt=use_reflection_in_prompt,
                        previous_reflection=previous_reflection,
                        custom_prompt=condition.get("custom_prompt")
                    )
                    
                    prompt_tasks.append({
                        "agent": agent,
                        "condition": condition,
                        "key": key,
                        "prompt": prompt,
                        "history": history
                    })
            
            # Execute all API calls in parallel
            st.info(f"⏳ Waiting for {len(prompt_tasks)} simultaneous decisions (all agents × all conditions)...")
            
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
                condition = task_info["condition"]
                key = task_info["key"]
                history = task_info["history"]
                
                # Parse agent action
                if not response:
                    st.warning(f"⚠️ No response from {agent['name']} for condition {condition['code']}")
                    agent_action = "Cooperate"  # Default
                    agent_raw_response = "[ERROR: No response received]"
                else:
                    agent_action = self.response_parser.parse_response(response, game_rules.get_actions())
                    agent_raw_response = response
                
                # Parse strategy (if applicable)
                strategy, strategy_reasoning = self.response_parser.parse_strategy(response or "")
                if strategy:
                    agent_strategies[agent["name"]] = strategy
                
                # Compute bot action
                game_state = {"round": round_idx}
                bot_action = self._get_bot_action(
                    condition["strategy_code"],
                    game_state,
                    history,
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
                    "identity_condition": condition["code"],
                    "opponent_identity_label": condition["short_label"],
                    "opponent_strategy": condition["strategy_name"],
                    "opponent_strategy_code": condition["strategy_code"],
                    "opponent_age_years": condition.get("age_years"),
                    "opponent_extra_context": condition.get("extra_context"),
                    "agent_action": agent_action,
                    "opponent_action": bot_action,
                    "agent_payoff": agent_payoff,
                    "opponent_payoff": opponent_payoff,
                    "agent_prompt": task_info.get("prompt", ""),
                    "agent_raw_response": agent_raw_response,
                    "agent_strategy": strategy if strategy else None,
                    "agent_strategy_reasoning": strategy_reasoning if strategy_reasoning else None
                }
                
                # Update history for this match
                match_histories[key].append(match_data)
                
                round_matches.append(match_data)
            
            # Reflection phase (if enabled)
            if use_reflection:
                st.markdown("#### 💭 Reflection Phase")
                st.info(f"⏳ Waiting for {len(prompt_tasks)} simultaneous reflections...")
                
                reflection_tasks = []
                
                for task_info in prompt_tasks:
                    agent = task_info["agent"]
                    condition = task_info["condition"]
                    key = task_info["key"]
                    
                    # Find the match data for this agent×condition
                    match_data = next(
                        (m for m in round_matches if m["agent"] == agent["name"] and m["identity_condition"] == condition["code"]),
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
                        "condition": condition,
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
                
                # Process reflection responses
                for task_info, reflection_response in reflection_responses:
                    match_data = task_info["match_data"]
                    
                    if reflection_response:
                        reflection = self.response_parser.parse_reflection(reflection_response)
                    else:
                        reflection = "[No reflection received]"
                    
                    match_data["agent_reflection"] = reflection
            
            # Display round payoff table
            st.markdown(f"#### 📊 Round {round_idx + 1} Payoffs")
            
            # Create payoff table
            import pandas as pd
            payoff_rows = []
            for match in round_matches:
                payoff_rows.append({
                    "Agent": match["agent"],
                    "Identity Condition": f"{match['identity_condition']} - {match['opponent_identity_label']}",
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
        
        # Sum up all payoffs for each agent across all rounds and conditions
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
                    "Avg Score per Match": round(total_score / (len(identity_conditions) * num_rounds), 2)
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
