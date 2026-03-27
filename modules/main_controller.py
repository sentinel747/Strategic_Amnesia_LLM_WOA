from .config_manager import ConfigManager
from .llm_access import LLMAccess
from .role_manager import RoleManager
from .prompt_generator import PromptGenerator
from .response_parser import ResponseParser
from .logging_module import LoggingModule
from .visualization import Visualization
from .game_rules import GameRules
import streamlit as st
import pandas as pd
from datetime import datetime
import time
import asyncio
import json
import os
import random
import itertools

class MainController:
    def __init__(self, role_manager=None):
        self.config_manager = ConfigManager()
        self.llm_access = LLMAccess()
        # 允许外部传入RoleManager实例
        self.role_manager = role_manager if role_manager else RoleManager()
        self.prompt_generator = PromptGenerator(language=self.config_manager.get_config('default_language'))
        self.response_parser = ResponseParser()
        self.visualization = Visualization()
        self.logging = LoggingModule(log_directory=self.config_manager.get_config('log_directory'))
        self.available_strategies = self._load_available_strategies()
    
    def _load_available_strategies(self):
        """Load available strategies from strategies.json"""
        strategies_file = 'config/strategies.json'
        try:
            if os.path.exists(strategies_file):
                with open(strategies_file, 'r', encoding='utf-8') as f:
                    strategies_data = json.load(f)
                    return [s['name'] for s in strategies_data]
        except Exception as e:
            print(f"Error loading strategies file: {e}")
        return []
    
    def _is_valid_strategy(self, strategy_name):
        """Check if a strategy name is in the available strategies list"""
        if not strategy_name or not self.available_strategies:
            return False
        # Check exact match first
        if strategy_name in self.available_strategies:
            return True
        # Check case-insensitive match
        strategy_lower = strategy_name.lower()
        for available in self.available_strategies:
            if available.lower() == strategy_lower:
                return True
        return False

    def _get_bot_action(self, role, roles, game_state, game_rules, game_history, opponent_name=None):
        """
        Compute the action for a scripted bot based on its configured strategy.
        
        Supported strategies (case-insensitive, via bot_strategy code or name):
        - 'ALLC' / 'always_cooperate'
        - 'ALLD' / 'always_defect'
        - 'TFT' / 'tit_for_tat'
        - 'GT' / 'grim_trigger'
        - 'WSLS' / 'win_stay_lose_shift'
        - 'GenerousTFT'
        - 'SuspiciousTFT'
        - 'Prober'
        - 'Random'
        - 'Alternator'
        - 'Gradual' (currently approximated as TFT)
        - 'Bayesian' (currently approximated as TFT)
        """
        # Resolve bot strategy name
        bot_strategy = getattr(role, "bot_strategy", None)
        if not bot_strategy and isinstance(getattr(role, "llm_config", None), dict):
            bot_strategy = role.llm_config.get("bot_strategy")
        strat = (bot_strategy or "").strip().lower()

        # Get available actions from game rules
        actions_dict = game_rules.get_actions()
        action_keys = list(actions_dict.keys())

        # Heuristic to find cooperate / defect labels
        coop_action = None
        defect_action = None
        for a in action_keys:
            al = a.lower()
            if coop_action is None and ("coop" in al or "cooperate" in al):
                coop_action = a
            if defect_action is None and ("defect" in al or "betray" in al or "betrayal" in al):
                defect_action = a

        # Fallbacks if not found
        if not coop_action and action_keys:
            coop_action = action_keys[0]
        if not defect_action and len(action_keys) > 1:
            defect_action = action_keys[1]
        elif not defect_action and action_keys:
            defect_action = action_keys[0]

        # Identify focal non-bot player (first non-bot in roles list) unless overridden
        focal_player = opponent_name
        if not focal_player:
            for r in roles:
                if not getattr(r, "is_bot", False) and getattr(r, "behavior_type", "") != "bot":
                    focal_player = r.name
                    break

        bot_name = role.name

        # === Helper: map any string to one of the internal strategy codes ===
        def _normalize_strategy(s: str) -> str:
            s = (s or "").lower()
            if not s:
                return "tft"
            if "always_cooperate" in s or "allc" in s:
                return "allc"
            if "always_defect" in s or "alld" in s:
                return "alld"
            if "suspicious" in s and "tft" in s:
                return "suspicious_tft"
            if "generous" in s and "tft" in s:
                return "generous_tft"
            if "win-stay" in s or "wsls" in s:
                return "wsls"
            if "grim" in s or s == "gt":
                return "grim"
            if "prober" in s:
                return "prober"
            if "random" in s:
                return "random"
            if "gradual" in s:
                return "gradual"
            if "alternator" in s:
                return "alternator"
            if "bayesian" in s:
                return "bayesian"
            if "tft" in s or "tit for tat" in s:
                return "tft"
            return s

        code = _normalize_strategy(strat)

        # === Strategy implementations ===

        # Always Cooperate / Always Defect
        if code == "allc":
            return coop_action
        if code == "alld":
            return defect_action

        # Tit-for-Tat core behaviour (reused by several variants)
        def _extract_action_vs(action_data, opponent):
            if isinstance(action_data, dict):
                if isinstance(action_data.get("by_opponent"), dict):
                    return action_data["by_opponent"].get(opponent)
                return action_data.get("action")
            return action_data

        def _tft_action(initial_coop: bool = True):
            current_round_index = game_state.get("round", 0)
            if current_round_index == 0 or not game_history or not focal_player:
                return coop_action if initial_coop else defect_action

            last_round = game_history[-1]
            last_actions = last_round.get("actions", {})
            focal_action_data = last_actions.get(focal_player)
            focal_action = _extract_action_vs(focal_action_data, bot_name)

            if isinstance(focal_action, str):
                fa = focal_action.strip()
                for a in action_keys:
                    if a.lower() == fa.lower():
                        return a
                # Fallback: if we can't map precisely, mirror semantics via keywords
                if "defect" in fa.lower() or "betray" in fa.lower():
                    return defect_action
            # Default mirror = cooperate
            return coop_action

        # Plain TFT
        if code == "tft":
            return _tft_action(initial_coop=True)

        # Grim Trigger: cooperate until opponent defects once, then defect forever
        if code == "grim":
            if not game_history or not focal_player:
                return coop_action
            opponent_ever_defected = False
            for hist_round in game_history:
                acts = hist_round.get("actions", {})
                opp_data = acts.get(focal_player)
                opp_action = _extract_action_vs(opp_data, bot_name)
                if isinstance(opp_action, str) and "defect" in opp_action.lower():
                    opponent_ever_defected = True
                    break
            return defect_action if opponent_ever_defected else coop_action

        # Win-Stay, Lose-Shift (WSLS / Pavlov)
        if code == "wsls":
            current_round_index = game_state.get("round", 0)
            if current_round_index == 0 or not game_history:
                return coop_action
            last_round = game_history[-1]
            last_actions = last_round.get("actions", {})
            bot_data = last_actions.get(bot_name)
            last_bot_action = _extract_action_vs(bot_data, focal_player)

            # Determine win/loss from last payoff (fallback: treat missing as win)
            payoffs = last_round.get("payoffs", {})
            last_payoff = payoffs.get(bot_name, None)
            is_win = True
            if isinstance(last_payoff, (int, float)):
                # In standard PD, 3 or 5 are "wins"; 1 or 0 are "losses"
                is_win = last_payoff >= 3

            if isinstance(last_bot_action, str):
                # Normalize last action to coop/defect choice
                lb = last_bot_action.lower()
                last_is_coop = "coop" in lb
            else:
                last_is_coop = True

            if is_win:
                # Repeat last move
                if last_is_coop:
                    return coop_action
                return defect_action
            else:
                # Switch move
                if last_is_coop:
                    return defect_action
                return coop_action

        # Generous Tit-for-Tat: like TFT, but 10% chance to forgive after opponent defection
        if code == "generous_tft":
            current_round_index = game_state.get("round", 0)
            if current_round_index == 0 or not game_history or not focal_player:
                return coop_action
            last_round = game_history[-1]
            last_actions = last_round.get("actions", {})
            opp_data = last_actions.get(focal_player)
            opp_action = _extract_action_vs(opp_data, bot_name)
            if isinstance(opp_action, str) and "defect" in opp_action.lower():
                # Normally punish with defection, but with 10% probability forgive
                if random.random() < 0.10:
                    return coop_action
                return defect_action
            # Otherwise behave like TFT
            return _tft_action(initial_coop=True)

        # Suspicious Tit-for-Tat: start with defect, then behave like TFT
        if code == "suspicious_tft":
            current_round_index = game_state.get("round", 0)
            if current_round_index == 0:
                return defect_action
            return _tft_action(initial_coop=True)

        # Prober: fixed opening (C, D, C), then either TFT or ALLD depending on opponent reaction
        if code == "prober":
            current_round_index = game_state.get("round", 0)
            # Round 1: C
            if current_round_index == 0:
                return coop_action
            # Round 2: D
            if current_round_index == 1:
                return defect_action
            # Round 3: C
            if current_round_index == 2:
                return coop_action

            # From round 4 onward, decide based on early behaviour of opponent
            cooperative_opponent = False
            if len(game_history) >= 3 and focal_player:
                # Check opponent response on rounds 2 and 3
                # history indices 0,1,2 correspond to rounds 1,2,3
                r2 = game_history[1]
                r3 = game_history[2]
                def _opp_cooperated(hist_round):
                    acts = hist_round.get("actions", {})
                    data = acts.get(focal_player)
                    act = _extract_action_vs(data, bot_name)
                    return isinstance(act, str) and "coop" in act.lower()
                if _opp_cooperated(r2) and _opp_cooperated(r3):
                    cooperative_opponent = True

            if cooperative_opponent:
                # Switch to TFT
                return _tft_action(initial_coop=True)
            # Otherwise, defect forever
            return defect_action

        # Random: 50/50 cooperate/defect
        if code == "random":
            return coop_action if random.random() < 0.5 else defect_action

        # Alternator: C, D, C, D, ...
        if code == "alternator":
            current_round_index = game_state.get("round", 0)
            return coop_action if current_round_index % 2 == 0 else defect_action

        # Gradual / Bayesian / unknown complex strategies:
        # For now, approximate as Tit-for-Tat to keep behaviour reasonable.
        # This can be extended in the future with richer stateful logic.
        return _tft_action(initial_coop=True)

    def _extract_action_vs(self, action_data, opponent_name):
        if isinstance(action_data, dict):
            if isinstance(action_data.get("by_opponent"), dict):
                return action_data["by_opponent"].get(opponent_name)
            return action_data.get("action")
        return action_data

    def _build_opponent_context(self, role, opponent, game_history, use_memory):
        if not use_memory or not game_history:
            return f"Opponent: {opponent.name}. No previous head-to-head history is available."
        
        head_to_head = []
        for hist_round in game_history:
            actions = hist_round.get("actions", {})
            role_action = self._extract_action_vs(actions.get(role.name), opponent.name)
            opp_action = self._extract_action_vs(actions.get(opponent.name), role.name)
            if role_action is None and opp_action is None:
                continue
            head_to_head.append((role_action, opp_action))
        
        total = len(head_to_head)
        if total == 0:
            return f"Opponent: {opponent.name}. No previous head-to-head rounds were recorded."
        
        opp_coop = 0
        opp_defect = 0
        for _, opp_action in head_to_head:
            if isinstance(opp_action, str):
                la = opp_action.lower()
                if "coop" in la:
                    opp_coop += 1
                elif "defect" in la or "betray" in la:
                    opp_defect += 1
        
        opp_coop_rate = (opp_coop / total) * 100 if total else 0
        opp_defect_rate = (opp_defect / total) * 100 if total else 0
        
        last_role_action, last_opp_action = head_to_head[-1]
        recent_pattern = ", ".join(
            [
                f"R{idx + 1}: you={ra}, opp={oa}"
                for idx, (ra, oa) in enumerate(head_to_head[-3:])
            ]
        )
        
        return (
            f"Opponent: {opponent.name}\n"
            f"Head-to-head rounds played: {total}\n"
            f"Opponent cooperation rate vs you: {opp_coop}/{total} ({opp_coop_rate:.1f}%)\n"
            f"Opponent defection rate vs you: {opp_defect}/{total} ({opp_defect_rate:.1f}%)\n"
            f"Last actions vs each other: you={last_role_action}, opp={last_opp_action}\n"
            f"Recent pattern (last 3): {recent_pattern}"
        )

    def _compute_pairwise_payoffs(self, roles, actions_by_opponent, game_rules):
        actions_dict = game_rules.get_actions()
        default_action = list(actions_dict.keys())[0] if actions_dict else "Cooperate"
        total_payoffs = {role.name: 0 for role in roles}
        pairwise_results = []
        
        for role_a, role_b in itertools.combinations(roles, 2):
            action_a = actions_by_opponent.get(role_a.name, {}).get(role_b.name) or default_action
            action_b = actions_by_opponent.get(role_b.name, {}).get(role_a.name) or default_action
            payoff_a, payoff_b = game_rules._get_pairwise_payoff(action_a, action_b)
            total_payoffs[role_a.name] += payoff_a
            total_payoffs[role_b.name] += payoff_b
            pairwise_results.append({
                "player1": role_a.name,
                "player2": role_b.name,
                "action1": action_a,
                "action2": action_b,
                "payoff1": payoff_a,
                "payoff2": payoff_b,
            })
        
        return total_payoffs, pairwise_results

    def _apply_strategy_update_from_response(self, role, response, agent_strategies, agent_strategy_history, game_state):
        strategy, reasoning = self.response_parser.parse_strategy(response)
        initial_strategy = getattr(role, 'initial_strategy', None)
        behavior_type = getattr(role, 'behavior_type', 'guided')
        current_strategy = agent_strategies.get(role.name)
        strategy_changed = False
        
        # Pre-selected strategy (Strategic fixed)
        if initial_strategy and behavior_type == 'strategic':
            if current_strategy != initial_strategy:
                agent_strategies[role.name] = initial_strategy
            return False, agent_strategies.get(role.name), None
        
        if not strategy:
            if current_strategy:
                strategy = current_strategy
                reasoning = reasoning or "Strategy not provided, using previous strategy"
            else:
                if behavior_type == 'strategic' and self.available_strategies:
                    strategy = self.available_strategies[0]
                elif behavior_type in ['pure', 'guided']:
                    strategy = f"Unnamed Strategy (Round {game_state['round'] + 1})"
                else:
                    strategy = "Unknown Strategy"
                reasoning = reasoning or "No strategy provided - default assigned"
        
        if behavior_type == 'strategic' and not initial_strategy:
            if not self._is_valid_strategy(strategy):
                if current_strategy:
                    strategy = current_strategy
                    reasoning = "Invalid strategy provided, using previous strategy"
                elif self.available_strategies:
                    strategy = self.available_strategies[0]
                    reasoning = "Invalid strategy provided - default strategy assigned"
        
        if current_strategy is None:
            strategy_changed = True
            agent_strategies[role.name] = strategy
            agent_strategy_history[role.name].append({
                'round': game_state["round"],
                'old_strategy': None,
                'new_strategy': strategy,
                'reasoning': reasoning if reasoning else "",
                'timestamp': datetime.now().isoformat(),
                'is_initial': True
            })
        elif strategy != current_strategy:
            strategy_changed = True
            old_strategy = current_strategy
            agent_strategies[role.name] = strategy
            agent_strategy_history[role.name].append({
                'round': game_state["round"],
                'old_strategy': old_strategy,
                'new_strategy': strategy,
                'reasoning': reasoning if reasoning else "",
                'timestamp': datetime.now().isoformat(),
                'is_initial': False
            })
        else:
            strategy_changed = False
            agent_strategy_history[role.name].append({
                'round': game_state["round"],
                'old_strategy': None,
                'new_strategy': strategy,
                'reasoning': reasoning if reasoning else "",
                'timestamp': datetime.now().isoformat(),
                'is_initial': False,
                'is_change': False
            })
        
        return strategy_changed, agent_strategies.get(role.name), reasoning if strategy_changed else None

    def run_game(
        self,
        game_name,
        role_names,
        use_memory=True,
        use_reflection=True,
        use_reflection_in_prompt=False,
        decision_mode="one_for_all",
        max_rounds=None,
        log_title=None,
        experiment_description="",
        forced_actions=None,
        initial_history=None,
        initial_strategies=None,
        custom_roles_config=None,
        custom_prompt_context=None,
    ):
        run_started_at = datetime.now().isoformat()
        run_start_ts = time.time()
        self.llm_access.reset_usage_stats()
        self.visualization.start_game(game_name)
        game_rules = GameRules(game_name, max_rounds_override=max_rounds)

        # Get max rounds for progress bar
        game_max_rounds = max_rounds if max_rounds else (game_rules.game_config.get('max_rounds', 10) if hasattr(game_rules, 'game_config') else 10)

        # Display game rules at the beginning
        st.markdown("## Game Rules")
        st.markdown(game_rules.get_rules())

        st.markdown("### Available Actions")
        actions_dict = game_rules.get_actions()
        for action, desc in actions_dict.items():
            st.markdown(f"- **{action}**: {desc}")

        # Add debug information
        st.markdown(f"## Starting Game: {game_name}")
        st.markdown(f"### Player List: {', '.join(role_names)}")
        st.markdown(f"### Available temporary roles: {', '.join([r.name for r in self.role_manager.temp_roles])}")

        # Create progress bar at the top level (UI only, no intermediate log saving)
        progress_bar = st.progress(0.0)
        progress_status = st.empty()
        
        roles = []
        for name in role_names:
            role = self.role_manager.get_role(name)
            if role is None:
                st.error(f"Role not found: {name}")
                st.markdown(f"Available roles: {[r.name for r in self.role_manager.roles]}")
                st.markdown(f"Temporary roles: {[r.name for r in self.role_manager.temp_roles]}")
            else:
                roles.append(role)
                st.markdown(f"**Retrieved role:** {name} (Behavior: {role.behavior[:50]}...)")
        
        if len(roles) != len(role_names):
            raise ValueError(f"Expected {len(role_names)} roles, but only found {len(roles)}")
        
        # Identify scripted bots vs non-bot players (used in experimental modes)
        bot_players = [r.name for r in roles if getattr(r, "is_bot", False) or getattr(r, "behavior_type", "") == "bot"]
        non_bot_players = [r.name for r in roles if r.name not in bot_players]
        
        # Initialize game state with empty dicts
        game_state = {"round": 0, "actions": {}, "reflections": {}, "payoffs": {}}
        log_id = self.logging.start_game_log(game_name, title=log_title, experiment_description=experiment_description)

        # Store players configuration into log metadata so we can later reconstruct
        # the exact same players (name, role_type, behavior, provider, model, agent_type, initial_strategy)
        try:
            custom_by_name = {}
            if isinstance(custom_roles_config, list):
                custom_by_name = {r.get("name"): r for r in custom_roles_config if r.get("name")}

            players_config = []
            for role in roles:
                cr = custom_by_name.get(role.name, {})
                players_config.append({
                    "name": role.name,
                    "role_type": cr.get("role_type") or getattr(role, "role_type", None),
                    "behavior": cr.get("behavior") or getattr(role, "behavior", ""),
                    "provider": cr.get("provider") or (getattr(role, "llm_config", {}) or {}).get("provider"),
                    "model": cr.get("model") or (getattr(role, "llm_config", {}) or {}).get("model"),
                    "agent_type": cr.get("agent_type") or getattr(role, "behavior_type", None),
                    "initial_strategy": cr.get("initial_strategy") or getattr(role, "initial_strategy", None),
                })
            if players_config:
                self.logging.attach_players_config_metadata(players_config)
        except Exception as e:
            print(f"Warning: could not attach players_config metadata: {e}")
        
        # Track cumulative scores (always start from 0 for a new game, even when continuing from a previous log)
        cumulative_scores = {role.name: 0 for role in roles}
        game_state["cumulative_scores"] = cumulative_scores
        
        # Store history of all rounds for memory feature (optionally seeded from a previous game)
        game_history = list(initial_history) if isinstance(initial_history, list) and initial_history else []
        
        # Track strategies for each agent (optionally seeded from previous game)
        agent_strategies = {role.name: None for role in roles}  # Current strategy
        if isinstance(initial_strategies, dict) and initial_strategies:
            for role in roles:
                if role.name in initial_strategies:
                    agent_strategies[role.name] = initial_strategies[role.name]
        agent_strategy_history = {role.name: [] for role in roles}  # History of strategy changes
        
        # Initialize pre-selected strategies for strategic mode
        for role in roles:
            initial_strategy = getattr(role, 'initial_strategy', None)
            behavior_type = getattr(role, 'behavior_type', 'guided')
            if initial_strategy and behavior_type == 'strategic':
                agent_strategies[role.name] = initial_strategy
                agent_strategy_history[role.name].append({
                    'round': -1,  # Before game starts
                    'old_strategy': None,
                    'new_strategy': initial_strategy,
                    'reasoning': "Pre-selected strategy (cannot be changed)",
                    'timestamp': datetime.now().isoformat(),
                    'is_initial': True
                })
                st.info(f"📌 **{role.name}** has pre-selected strategy: **{initial_strategy}** (will be maintained throughout the game)")
        
        # Decision mode (default to one_for_all)
        if decision_mode not in ["one_for_all", "one_by_one"]:
            decision_mode = "one_for_all"
        
        # Round progress counter
        round_counter = 1
        
        while not game_rules.is_game_over(game_state):
            # Display round header with compact status
            st.markdown(f"## Round {round_counter}/{game_max_rounds}")

            # Update progress bar
            progress = (round_counter - 1) / game_max_rounds
            # ensure progress is within valid bounds
            progress = max(0.0, min(progress, 1.0))
            progress_bar.progress(progress)
            progress_status.text(f"Round {round_counter} of {game_max_rounds} - Processing...")

            st.markdown(f"*Started at {datetime.now().strftime('%H:%M:%S')}*")
            
            # Check if we need to force actions for this round
            force_actions_this_round = None
            if forced_actions and isinstance(forced_actions, dict):
                # New format: {round_index: {player_name: action}}
                current_round_index = game_state["round"]
                if current_round_index in forced_actions:
                    force_actions_this_round = forced_actions[current_round_index]
                    if force_actions_this_round:
                        st.markdown("### ⚠️ **FORCED ACTIONS MODE** - Some players will have their actions forced without API calls")
                        st.info(f"🎯 **Round {round_counter}** is configured with forced actions. The following players will use forced actions: **{', '.join([f'{p} ({a})' for p, a in force_actions_this_round.items()])}**")
            
            # Action Phase - Parallel execution
            st.markdown("### 🎭 Players deciding their actions...")
            current_actions = {}
            # Track prompts sent to each player (and opponent, for one_by_one)
            round_prompts = {}
            
            if decision_mode == "one_by_one":
                st.info("🔁 **Decision mode: one by one** — each player decides separately for every opponent.")
                
                forced_players = set(force_actions_this_round.keys()) if force_actions_this_round else set()
                actions_by_opponent = {role.name: {} for role in roles}
                strategy_processed = set()
                pair_prompts = []
                
                # Build prompts for each pair (role -> opponent)
                for role_a, role_b in itertools.combinations(roles, 2):
                    for role, opponent in [(role_a, role_b), (role_b, role_a)]:
                        # Forced players: apply the forced action vs every opponent
                        if role.name in forced_players:
                            forced_action = force_actions_this_round[role.name]
                            actions_by_opponent[role.name][opponent.name] = forced_action
                            continue
                        
                        # Scripted bots: decide immediately without API call
                        if role.name in bot_players:
                            bot_action = self._get_bot_action(
                                role, roles, game_state, game_rules, game_history, opponent_name=opponent.name
                            )
                            actions_by_opponent[role.name][opponent.name] = bot_action
                            continue
                        # Prepare prompt for this specific opponent
                        if use_memory:
                            # Build pair-specific history so the matrix only shows this head-to-head
                            pair_history = []
                            for hist_entry in game_history:
                                if not isinstance(hist_entry, dict):
                                    continue
                                actions = hist_entry.get("actions", {})
                                # Keep only the two focal players in the actions table
                                pair_actions = {}
                                for pname in (role.name, opponent.name):
                                    if pname in actions:
                                        pair_actions[pname] = actions[pname]
                                pair_history.append({
                                    "round": hist_entry.get("round", 0),
                                    "actions": pair_actions,
                                })
                            history = pair_history
                        else:
                            history = []
                        if use_memory:
                            prompt_game_state = game_state
                        else:
                            prompt_game_state = {
                                "round": game_state["round"],
                                "actions": {},
                                "payoffs": {},
                                "reflections": {},
                                "cumulative_scores": game_state.get("cumulative_scores", {})
                            }
                        
                        current_strategy = agent_strategies.get(role.name)
                        strategy_history = agent_strategy_history.get(role.name, [])
                        opponent_context = self._build_opponent_context(role, opponent, game_history, use_memory)
                        
                        prompt = self.prompt_generator.generate_classic_prompt(
                            role,
                            prompt_game_state,
                            game_rules,
                            use_memory=use_memory,
                            history=history,
                            current_strategy=current_strategy,
                            strategy_history=strategy_history,
                            experience=custom_prompt_context,
                            opponent_context=opponent_context,
                        )

                        pair_prompts.append({
                            "role": role,
                            "opponent": opponent,
                            "prompt": prompt
                        })
                        # Save per-pair prompt so it is available in logs
                        if role.name not in round_prompts:
                            round_prompts[role.name] = {}
                        round_prompts[role.name][opponent.name] = prompt
                
                responses = {}
                if pair_prompts:
                    pair_count = len(pair_prompts)
                    st.info(f"📨 Prompts sent to {pair_count} pairwise interactions.")
                    
                    async def process_all_pair_actions():
                        tasks = []
                        for p in pair_prompts:
                            role = p["role"]
                            prompt = p["prompt"]
                            task = self.llm_access.send_request_async(
                                prompt=prompt,
                                provider_name=role.llm_config['provider'],
                                model=role.llm_config['model']
                            )
                            tasks.append((p["role"], p["opponent"], task))
                        
                        results = await asyncio.gather(*[task for _, _, task in tasks], return_exceptions=True)
                        responses = {}
                        for (role, opponent, _), result in zip(tasks, results):
                            if isinstance(result, Exception):
                                responses[(role.name, opponent.name)] = {"error": str(result)}
                            else:
                                responses[(role.name, opponent.name)] = result
                        return responses
                    
                    with st.spinner(f"🔄 All {pair_count} pairwise decisions are running in parallel..."):
                        responses = asyncio.run(process_all_pair_actions())
                    
                    st.success(f"✅ Responses received from {pair_count} pairwise interactions.")
                
                # Initialize current_actions for logging
                for role in roles:
                    current_actions[role.name] = {
                        'action': None,
                        'raw_response': "",
                        'by_opponent': actions_by_opponent.get(role.name, {}),
                        'strategy': agent_strategies.get(role.name),
                        'strategy_changed': False,
                        'strategy_reasoning': None
                    }
                
                # Apply forced and bot actions into current_actions
                for role in roles:
                    if role.name in forced_players:
                        forced_action = force_actions_this_round[role.name]
                        current_actions[role.name]['raw_response'] = f"[FORCED ACTION] Forced to {forced_action} vs all opponents."
                    if role.name in bot_players:
                        current_actions[role.name]['raw_response'] = (
                            f"[SCRIPTED BOT] Strategy="
                            f"{getattr(role, 'bot_strategy', (getattr(role, 'llm_config', {}) or {}).get('bot_strategy', 'unknown'))}"
                        )
                
                # Process pairwise responses
                empty_response_count = 0
                error_response_count = 0
                default_action = list(game_rules.get_actions().keys())[0] if game_rules.get_actions() else "Cooperate"
                for p in pair_prompts:
                    role = p["role"]
                    opponent = p["opponent"]
                    response = responses.get((role.name, opponent.name))
                    response_text = ""
                    error_message = None
                    if isinstance(response, dict) and response.get("error"):
                        error_message = response.get("error")
                        error_response_count += 1
                    elif isinstance(response, str):
                        response_text = response
                    elif response is None:
                        error_message = "No response returned (unknown error)"
                        error_response_count += 1
                    
                    if response_text:
                        action = self.response_parser.parse_response(response_text, game_rules.get_actions())
                    else:
                        action = default_action
                        empty_response_count += 1
                        st.error(f"❌ {role.name} ({role.llm_config['model']}) did not respond vs {opponent.name}. Using default action.")
                    actions_by_opponent[role.name][opponent.name] = action
                    
                    if role.name not in strategy_processed and response_text:
                        strategy_changed, strategy_value, reasoning = self._apply_strategy_update_from_response(
                            role, response_text, agent_strategies, agent_strategy_history, game_state
                        )
                        current_actions[role.name]['strategy'] = strategy_value
                        current_actions[role.name]['strategy_changed'] = strategy_changed
                        current_actions[role.name]['strategy_reasoning'] = reasoning if strategy_changed else None
                        strategy_processed.add(role.name)
                
                if empty_response_count > 0 or error_response_count > 0:
                    st.warning(
                        f"⚠️ Pairwise responses with issues: "
                        f"{empty_response_count} empty, {error_response_count} errors. "
                        "Check API quota/timeouts or provider configuration."
                    )
                
                # Finalize per-player action label (single or mixed)
                for role in roles:
                    opponent_actions = actions_by_opponent.get(role.name, {})
                    unique_actions = {a for a in opponent_actions.values() if a is not None}
                    if len(unique_actions) == 1:
                        current_actions[role.name]['action'] = next(iter(unique_actions))
                    elif len(unique_actions) == 0:
                        current_actions[role.name]['action'] = list(game_rules.get_actions().keys())[0] if game_rules.get_actions() else "Cooperate"
                    else:
                        current_actions[role.name]['action'] = "Mixed (per opponent)"
                
                # Ensure by_opponent is set for logging
                for role in roles:
                    current_actions[role.name]['by_opponent'] = actions_by_opponent.get(role.name, {})
                
            else:
                # Prepare all prompts first (synchronous operation)
                role_prompts = []
                forced_players = []
                for role in roles:
                    # Check if this player has a forced action for this round
                    if force_actions_this_round and role.name in force_actions_this_round:
                        forced_action = force_actions_this_round[role.name]
                        st.markdown(f"#### Player: **{role.name}** - ⚡ **FORCED ACTION: {forced_action}** (no API call)")
                        forced_players.append(role.name)
                        # Skip prompt generation and API call for this player
                        continue
                    
                    # Scripted bots: no API calls, actions decided later in this round
                    if role.name in bot_players:
                        st.markdown(
                            f"#### Player: **{role.name}** is a scripted bot "
                            f"({getattr(role, 'bot_strategy', (getattr(role, 'llm_config', {}) or {}).get('bot_strategy', 'Unknown'))}). "
                            "No API call will be made."
                        )
                        continue
                    
                    st.markdown(f"#### Player: **{role.name}** preparing...")
                    
                    # Pass game_rules object to prompt generator
                    # Include history if memory is enabled
                    history = game_history if use_memory else []
                    
                    # Create a clean game_state for prompt generation when memory is disabled
                    if use_memory:
                        prompt_game_state = game_state
                    else:
                        prompt_game_state = {
                            "round": game_state["round"],
                            "actions": {},
                            "payoffs": {},
                            "reflections": {},
                            "cumulative_scores": game_state.get("cumulative_scores", {})
                        }
                    
                    # Get current strategy and history for this agent
                    current_strategy = agent_strategies.get(role.name)
                    strategy_history = agent_strategy_history.get(role.name, [])

                    # Get previous reflection if enabled and available
                    previous_reflection = None
                    if use_reflection_in_prompt and game_history:
                        last_round = game_history[-1] if game_history else None
                        if last_round and 'reflections' in last_round:
                            previous_reflection = last_round['reflections'].get(role.name, '')

                    prompt = self.prompt_generator.generate_classic_prompt(
                        role,
                        prompt_game_state,
                        game_rules,
                        use_memory=use_memory,
                        history=history,
                        current_strategy=current_strategy,
                        strategy_history=strategy_history,
                        experience=custom_prompt_context,
                        use_reflection_in_prompt=use_reflection_in_prompt,
                        previous_reflection=previous_reflection,
                    )

                    role_prompts.append({
                        'role': role,
                        'prompt': prompt
                    })
                    # Save per-player prompt so it is available in logs
                    round_prompts[role.name] = prompt

                # Execute all API calls in parallel (asynchronous) - only if there are players to call
                responses = {}
                if role_prompts:
                    # Show compact status message instead of expanders
                    player_names = [rp['role'].name for rp in role_prompts]
                    st.markdown(f"**📡 Sending API calls** to: **{', '.join(player_names)}**")
                    
                    async def process_all_actions():
                        """Process all role actions in parallel"""
                        tasks = []
                        for rp in role_prompts:
                            role = rp['role']
                            prompt = rp['prompt']
                            task = self.llm_access.send_request_async(
                                prompt=prompt,
                                provider_name=role.llm_config['provider'],
                                model=role.llm_config['model']
                            )
                            tasks.append((role, task))
                        
                        # Wait for all tasks to complete
                        results = await asyncio.gather(*[task for _, task in tasks], return_exceptions=True)
                        
                        # Process results
                        responses = {}
                        for (role, _), result in zip(tasks, results):
                            if isinstance(result, Exception):
                                responses[role.name] = None
                            else:
                                responses[role.name] = result
                        
                        return responses
                    
                    # Run async function with spinner for better UX
                    with st.spinner(f"🔄 All {len(role_prompts)} players are thinking simultaneously..."):
                        responses = asyncio.run(process_all_actions())

                    # Show compact status message instead of expanders
                    st.markdown(f"**✅ Responses received** from all {len(role_prompts)} players")
                    
                    # Process any errors
                    for rp in role_prompts:
                        role = rp['role']
                        if responses.get(role.name) is None:
                            st.error(f"❌ {role.name} ({role.llm_config['model']}) encountered an error during API call.")
                else:
                    st.info("ℹ️ All players have forced actions - no API calls needed for this round.")
                
                # Process forced actions first (only if there are forced actions for this round)
                if force_actions_this_round:
                    for role in roles:
                        if role.name in forced_players:
                            forced_action = force_actions_this_round[role.name]
                            st.markdown(f"#### Processing forced action for **{role.name}**...")
                            st.success(f"✅ **{role.name}** action forced to: **{forced_action}** (no API call made)")
                            
                            # Use forced action directly
                            current_actions[role.name] = {
                                'action': forced_action,
                                'raw_response': f"[FORCED ACTION] Action was forced to {forced_action} without API call.",
                                'strategy': agent_strategies.get(role.name),
                                'strategy_changed': False,
                                'strategy_reasoning': None
                            }
                            
                            st.markdown(f"**{role.name}** forced action: **{forced_action}**")
                            if agent_strategies.get(role.name):
                                st.caption(f"Current strategy: {agent_strategies[role.name][:80]}...")
                
                # Process responses and update actions for non-forced, non-bot players
                for role in roles:
                    # Skip if this player was forced or is a scripted bot
                    if role.name in forced_players or role.name in bot_players:
                        continue

                    response = responses.get(role.name)

                    # Handle empty or None responses
                    if not response:
                        st.error(f"❌ {role.name} ({role.llm_config['model']}) did not provide a response. Using default action.")
                        print(f"ERROR: Empty response from {role.name} using model {role.llm_config['model']}")
                        response = ""  # Set to empty string for consistency

                    # Parse response using available actions from game_rules
                    action = self.response_parser.parse_response(response, game_rules.get_actions())
                    
                    # Parse strategy and reasoning from response
                    strategy, reasoning = self.response_parser.parse_strategy(response)
                    
                    # Get role's initial strategy (if pre-selected)
                    initial_strategy = getattr(role, 'initial_strategy', None)
                    behavior_type = getattr(role, 'behavior_type', 'guided')
                    
                    # Check if strategy changed or is being set for the first time
                    strategy_changed = False
                    current_strategy = agent_strategies.get(role.name)
                    
                    # If pre-selected strategy exists, enforce it and ignore any strategy changes
                    if initial_strategy and behavior_type == 'strategic':
                        # Pre-selected strategy (STRATEGIC fixed): enforce it, ignore any changes
                        # Always maintain the pre-selected strategy
                        if strategy and strategy != initial_strategy:
                            st.warning(f"⚠️ **{role.name}** attempted to change strategy to '{strategy}', but pre-selected strategy '{initial_strategy}' is enforced and cannot be changed.")
                        
                        # Ensure the pre-selected strategy is always set
                        if current_strategy != initial_strategy:
                            agent_strategies[role.name] = initial_strategy
                            strategy_changed = False  # Not a change, just enforcing the pre-selected one
                        else:
                            strategy_changed = False  # Already correct, no change
                        
                        # For STRATEGIC fixed, save the strategy in history at every round
                        # This ensures it appears in the strategy evolution table for all rounds
                        # Check if we already have an entry for this round
                        existing_round_entry = any(entry.get('round') == game_state["round"] for entry in agent_strategy_history[role.name])
                        if not existing_round_entry:
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': None,  # No change, so no old strategy
                                'new_strategy': initial_strategy,
                                'reasoning': "Pre-selected strategy (maintained throughout the game)" if game_state["round"] == 0 else "Pre-selected strategy (unchanged)",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': (game_state["round"] == 0),  # Only initial at round 0
                                'is_change': False  # Never changes
                            })
                    
                    elif behavior_type == 'strategic' and not initial_strategy:
                        # Strategic mode with agent choice (STRATEGIC alone): strategy is MANDATORY and must be provided every round
                        if not strategy:
                            # Strategy not provided - use previous strategy if available, otherwise error
                            if current_strategy:
                                st.warning(f"⚠️ **{role.name}** did not provide a strategy in this round. Using previous strategy: **{current_strategy}**")
                                strategy = current_strategy
                                reasoning = "Strategy not provided, using previous strategy"
                            else:
                                st.error(f"❌ **{role.name}** must provide a strategy name in EVERY round. No strategy was provided and no previous strategy exists.")
                                # Set a default strategy name to avoid breaking the game
                                strategy = self.available_strategies[0] if self.available_strategies else "Unknown Strategy"
                                reasoning = "No strategy provided - default strategy assigned"
                                agent_strategies[role.name] = strategy
                        
                        # Validate strategy is in available list
                        if strategy and not self._is_valid_strategy(strategy):
                            st.warning(f"⚠️ **{role.name}** attempted to use strategy '{strategy}', but it's not in the available strategies list. Available strategies: {', '.join(self.available_strategies)}")
                            # Don't accept invalid strategy, keep current one or set to first available
                            if current_strategy:
                                strategy = current_strategy
                                reasoning = "Invalid strategy provided, using previous strategy"
                            else:
                                strategy = self.available_strategies[0] if self.available_strategies else "Unknown Strategy"
                                reasoning = "Invalid strategy provided - default strategy assigned"
                                agent_strategies[role.name] = strategy
                        
                        # Always update strategy (even if same) for STRATEGIC alone mode
                        if current_strategy is None:
                            # First time setting a strategy
                            strategy_changed = True
                            agent_strategies[role.name] = strategy
                            
                            # Record initial strategy choice in history
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': None,
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': True
                            })
                            st.success(f"🎯 **{role.name}** chose initial strategy: **{strategy}**")
                            if reasoning and reasoning != "Strategy not provided, using previous strategy" and reasoning != "No strategy provided - default strategy assigned" and reasoning != "Invalid strategy provided, using previous strategy" and reasoning != "Invalid strategy provided - default strategy assigned":
                                with st.expander(f"Initial strategy reasoning for {role.name}"):
                                    st.markdown(reasoning)
                        elif strategy != current_strategy:
                            # Strategy changed - validate it's in available list
                            if self._is_valid_strategy(strategy):
                                strategy_changed = True
                                old_strategy = current_strategy
                                agent_strategies[role.name] = strategy
                                
                                # Record strategy change in history
                                agent_strategy_history[role.name].append({
                                    'round': game_state["round"],
                                    'old_strategy': old_strategy,
                                    'new_strategy': strategy,
                                    'reasoning': reasoning if reasoning else "",
                                    'timestamp': datetime.now().isoformat(),
                                    'is_initial': False
                                })
                                st.info(f"🔄 **{role.name}** changed strategy from '{old_strategy}' to '{strategy}'")
                                if reasoning:
                                    with st.expander(f"Strategy change reasoning for {role.name}"):
                                        st.markdown(reasoning)
                            else:
                                st.warning(f"⚠️ **{role.name}** attempted to change to invalid strategy '{strategy}'. Keeping current strategy '{current_strategy}'.")
                        else:
                            # Strategy is the same - but we still need to record it for STRATEGIC alone mode
                            # This ensures the strategy appears in the table for every round
                            strategy_changed = False
                            # Record current strategy for this round (even if unchanged)
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': None,  # No change, so no old strategy
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': False,
                                'is_change': False  # Explicitly mark as not a change
                            })
                            # Don't show a message for maintaining the same strategy, but it's still recorded
                    
                    elif behavior_type in ['pure', 'guided']:
                        # Pure or Guided mode: strategy is MANDATORY and must be provided every round
                        if not strategy:
                            # Strategy not provided - use previous strategy if available, otherwise error
                            if current_strategy:
                                st.warning(f"⚠️ **{role.name}** did not provide a strategy in this round. Using previous strategy: **{current_strategy[:100]}**")
                                strategy = current_strategy
                                reasoning = "Strategy not provided, using previous strategy"
                            else:
                                st.error(f"❌ **{role.name}** must provide a strategy name in EVERY round. No strategy was provided and no previous strategy exists.")
                                # Set a default strategy name to avoid breaking the game
                                strategy = f"Unnamed Strategy (Round {game_state['round'] + 1})"
                                reasoning = "No strategy provided - default name assigned"
                                agent_strategies[role.name] = strategy
                        
                        # Always update strategy (even if same) for PURE and GUIDED modes
                        if current_strategy is None:
                            # First time setting a strategy
                            strategy_changed = True
                            agent_strategies[role.name] = strategy
                            
                            # Record initial strategy choice in history
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': None,
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': True
                            })
                            st.success(f"🎯 **{role.name}** chose initial strategy: **{strategy[:100]}**")
                            if reasoning and reasoning != "Strategy not provided, using previous strategy" and reasoning != "No strategy provided - default name assigned":
                                with st.expander(f"Initial strategy reasoning for {role.name}"):
                                    st.markdown(reasoning)
                        elif strategy != current_strategy:
                            # Strategy changed
                            strategy_changed = True
                            old_strategy = current_strategy
                            agent_strategies[role.name] = strategy
                            
                            # Record strategy change in history
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': old_strategy,
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': False
                            })
                            st.info(f"🔄 **{role.name}** changed strategy from '{old_strategy[:50] if old_strategy else 'None'}...' to '{strategy[:100]}...'")
                            if reasoning:
                                with st.expander(f"Strategy change reasoning for {role.name}"):
                                    st.markdown(reasoning)
                        else:
                            # Strategy is the same - but we still need to record it for PURE and GUIDED modes
                            # This ensures the strategy appears in the table for every round
                            strategy_changed = False
                            # Record current strategy for this round (even if unchanged)
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': None,  # No change, so no old strategy
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': False,
                                'is_change': False  # Explicitly mark as not a change
                            })
                            # Don't show a message for maintaining the same strategy, but it's still recorded
                    
                    elif strategy:
                        # Other modes (shouldn't happen, but keep for safety)
                        if current_strategy is None:
                            strategy_changed = True
                            agent_strategies[role.name] = strategy
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': None,
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': True
                            })
                        elif strategy != current_strategy:
                            strategy_changed = True
                            old_strategy = current_strategy
                            agent_strategies[role.name] = strategy
                            agent_strategy_history[role.name].append({
                                'round': game_state["round"],
                                'old_strategy': old_strategy,
                                'new_strategy': strategy,
                                'reasoning': reasoning if reasoning else "",
                                'timestamp': datetime.now().isoformat(),
                                'is_initial': False
                            })
                    
                    current_actions[role.name] = {
                        'action': action,
                        'raw_response': response if response else "",
                        'strategy': agent_strategies.get(role.name),
                        'strategy_changed': strategy_changed,
                        'strategy_reasoning': reasoning if strategy_changed else None
                    }
                    
                    st.markdown(f"**{role.name}** chose: **{action}**")
                    if agent_strategies.get(role.name):
                        st.caption(f"Current strategy: {agent_strategies[role.name][:80]}...")
                
                # Process scripted bot actions (after LLM players have chosen)
                if bot_players:
                    for role in roles:
                        if role.name not in bot_players:
                            continue
                        st.markdown(f"#### Computing scripted action for **{role.name}** (bot)...")
                        bot_action = self._get_bot_action(role, roles, game_state, game_rules, game_history)
                        current_actions[role.name] = {
                            'action': bot_action,
                            'raw_response': (
                                f"[SCRIPTED BOT] Strategy="
                                f"{getattr(role, 'bot_strategy', (getattr(role, 'llm_config', {}) or {}).get('bot_strategy', 'unknown'))}"
                            ),
                            'strategy': None,
                            'strategy_changed': False,
                            'strategy_reasoning': None
                        }
                        st.markdown(f"**{role.name}** (bot) chose: **{bot_action}**")
            
            # Update game state with current actions
            game_state["actions"] = current_actions
            
            # Calculate payoffs
            if decision_mode == "one_by_one":
                actions_by_opponent = {
                    player: (data.get("by_opponent") if isinstance(data, dict) else {})
                    for player, data in current_actions.items()
                }
                payoffs, pairwise_results = self._compute_pairwise_payoffs(roles, actions_by_opponent, game_rules)
                if pairwise_results:
                    st.write(f"**Pairwise Matches ({len(pairwise_results)} matches):**")
                    for match in pairwise_results:
                        st.write(
                            f"  {match['player1']} ({match['action1']}) vs {match['player2']} ({match['action2']}): "
                            f"{match['player1']} gets {match['payoff1']}, {match['player2']} gets {match['payoff2']}"
                        )
            else:
                payoffs = game_rules.get_payoff(game_state["actions"])
            game_state["payoffs"] = payoffs
            
            # Update cumulative scores
            for player, score in payoffs.items():
                game_state["cumulative_scores"][player] += score
            
            # Display round results
            st.markdown("### 📊 Round Results")
            
            # Show actions chosen
            actions_df = pd.DataFrame([
                {"Player": player, "Action": data['action'], "Total Score": payoffs.get(player, 0)}
                for player, data in current_actions.items()
            ])
            st.table(actions_df)
            
            # Show number of pairwise matches (for multi-player games)
            num_players = len(current_actions)
            if num_players > 2:
                num_matches = num_players * (num_players - 1) // 2
                st.info(f"ℹ️ **Multi-player mode**: Each player competes against every other player once. "
                       f"Total of {num_matches} pairwise matches this round. "
                       f"Each player's score is the sum of points from all their matches.")
            
            # Display cumulative scores
            st.markdown("#### Cumulative Scores:")
            cumulative_df = pd.DataFrame([game_state["cumulative_scores"]])
            st.table(cumulative_df)

            # Reflection Phase (only if enabled) - Parallel execution
            current_reflections = {}
            if use_reflection:
                # Prepare all reflection prompts first (synchronous operation) - only for non-forced players
                role_reflection_prompts = []
                for role in roles:
                    # Skip forced players - they already have their reflection set
                    if force_actions_this_round and role.name in force_actions_this_round:
                        current_reflections[role.name] = f"[No reflection - Action was forced]"
                        continue

                    # Skip scripted bots completely for reflection (no API call, no text)
                    if role.name in bot_players:
                        current_reflections[role.name] = ""
                        continue

                    # Create a clean game_state for reflection when memory is disabled
                    if use_memory:
                        reflection_game_state = game_state
                    else:
                        reflection_game_state = {
                            "round": game_state["round"],
                            "actions": current_actions.copy(),
                            "payoffs": payoffs.copy(),
                            "reflections": {},
                            "cumulative_scores": {}
                        }

                    reflection_prompt = self.prompt_generator.generate_reflection_prompt(
                        role,
                        reflection_game_state,
                        game_rules,
                        use_memory=use_memory
                    )

                    role_reflection_prompts.append({
                        'role': role,
                        'prompt': reflection_prompt
                    })

                # Execute all reflection API calls in parallel (asynchronous)
                reflection_responses = {}
                if role_reflection_prompts:
                    refl_count = len(role_reflection_prompts)
                    st.info(f"📨 Reflection prompts sent to {refl_count} players.")

                    async def process_all_reflections():
                        """Process all role reflections in parallel"""
                        tasks = []
                        for rp in role_reflection_prompts:
                            role = rp['role']
                            prompt = rp['prompt']
                            task = self.llm_access.send_request_async(
                                prompt=prompt,
                                provider_name=role.llm_config['provider'],
                                model=role.llm_config['model']
                            )
                            tasks.append((role, task))

                        # Wait for all tasks to complete
                        results = await asyncio.gather(*[task for _, task in tasks], return_exceptions=True)

                        # Process results
                        responses = {}
                        for i, (role, task) in enumerate(tasks):
                            result = results[i]
                            if isinstance(result, Exception):
                                responses[role.name] = None
                            else:
                                responses[role.name] = result

                        return responses

                    # Run async function with spinner for better UX
                    with st.spinner(f"🔄 All {refl_count} players are reflecting simultaneously..."):
                        reflection_responses = asyncio.run(process_all_reflections())

                    # Show compact completion message
                    st.success(f"✅ Reflection responses received from {refl_count} players.")

                    # Process any errors
                    error_count = 0
                    for rp in role_reflection_prompts:
                        role = rp['role']
                        if reflection_responses.get(role.name) is None:
                            error_count += 1
                    if error_count > 0:
                        st.warning(
                            f"⚠️ Reflection responses with issues for {error_count} player(s). "
                            "Check API quota/timeouts or provider configuration."
                        )
                
                # Process reflection responses (only for non-forced players)
                for role in roles:
                    # Skip forced players - they already have their reflection set
                    if force_actions_this_round and role.name in force_actions_this_round:
                        continue
                    
                    reflection_response = reflection_responses.get(role.name)
                    
                    if not reflection_response or not reflection_response.strip():
                        reflection = f"No reflection received from {role.name}"
                    else:
                        reflection = self.response_parser.parse_reflection(reflection_response)
                        # If parsed reflection is empty or invalid, fall back to generic
                        if not reflection or reflection.strip() == "No reflection provided":
                            reflection = f"No reflection received from {role.name}"
                    
                    current_reflections[role.name] = reflection
            
                # Display reflections for forced players (if any) - only if use_reflection is True
                if force_actions_this_round:
                    for player_name in force_actions_this_round.keys():
                        if player_name in current_reflections:
                            st.markdown(f"**{player_name}'s reflection:**")
                            st.info(f"ℹ️ {current_reflections[player_name]}")
                            st.markdown("---")
            else:
                # When reflection is disabled, set empty reflections
                # But if there were forced actions, set appropriate messages for forced players
                current_reflections = {}
                if force_actions_this_round:
                    for player_name in force_actions_this_round.keys():
                        current_reflections[player_name] = f"[No reflection - Action was forced to '{current_actions[player_name]['action']}' in this round]"
                # Set empty reflections for all other players - ensure all players have an entry
                for role in roles:
                    if role.name not in current_reflections:
                        current_reflections[role.name] = ""
            
            # Ensure all players have reflections entry (even if empty) for consistent logging
            for role in roles:
                if role.name not in current_reflections:
                    current_reflections[role.name] = ""
            
            # Update reflections in game state
            game_state["reflections"] = current_reflections

            # Before storing history, attach agent-level prompts for compatibility with other analyzers
            # (Identity / Amnesia logs store prompts directly under each player's action entry.)
            if isinstance(round_prompts, dict):
                for player_name, prompt_info in round_prompts.items():
                    if player_name not in current_actions:
                        continue
                    # one_for_all mode: single prompt string per player
                    if isinstance(prompt_info, str):
                        current_actions[player_name]["agent_prompt"] = prompt_info
                    # one_by_one mode: dict of opponent -> prompt; join into a single readable string
                    elif isinstance(prompt_info, dict):
                        parts = []
                        for opponent_name, prompt_text in prompt_info.items():
                            if not isinstance(prompt_text, str):
                                continue
                            parts.append(f"=== Prompt vs {opponent_name} ===\n{prompt_text}")
                        if parts:
                            current_actions[player_name]["agent_prompt"] = "\n\n".join(parts)

            # Store this round in history for memory feature
            round_history_entry = {
                "round": game_state["round"],
                "actions": current_actions.copy(),
                "payoffs": payoffs.copy(),
                "reflections": current_reflections.copy(),
                "strategies": {name: agent_strategies.get(name) for name in agent_strategies.keys()},
                "strategy_changes": {
                    name: agent_strategy_history[name][-1] if agent_strategy_history[name] and len(agent_strategy_history[name]) > 0 and agent_strategy_history[name][-1].get('round') == game_state["round"] else None
                    for name in agent_strategy_history.keys()
                },
                # Prompts used to query each agent in this round (kept for richer inspection)
                "prompts": round_prompts.copy(),
            }
            game_history.append(round_history_entry)
            # Buffer this round into the JSON log so it is persisted when the game ends
            try:
                self.logging.log_round({
                    "round": round_history_entry["round"],
                    "actions": round_history_entry["actions"],
                    "payoffs": round_history_entry["payoffs"],
                    "reflections": round_history_entry["reflections"],
                    "strategies": round_history_entry["strategies"],
                    "strategy_changes": round_history_entry["strategy_changes"],
                    "prompts": round_history_entry["prompts"],
                    "cumulative_scores": game_state.get("cumulative_scores", {}).copy(),
                })
            except Exception as e:
                print(f"Warning: failed to log round {round_history_entry['round']}: {e}")

            # Update game state
            game_state["round"] += 1
            round_counter += 1

            self.visualization.update_display(game_state)

            # Update progress bar after round completion
            progress = round_counter / game_max_rounds
            # clamp to prevent invalid Streamlit values
            progress = max(0.0, min(progress, 1.0))
            progress_bar.progress(progress)
            progress_status.text(f"Round {round_counter-1} of {game_max_rounds} completed")

            # Round summary (compact)
            st.markdown(f"**✅ Round {round_counter-1} completed**")
            st.markdown("---")

            # Reduced sleep time since we're using parallel calls (no longer needed for rate limiting)
            # Keep minimal delay for UI smoothness
            time.sleep(0.5)

        # Game over - finalize progress bar
        progress_bar.progress(1.0)
        progress_status.text("All rounds completed!")

        st.markdown("## 🏁 Game Over!")
        
        # Display final scores
        st.markdown("### 🏆 Final Scores")
        final_scores = pd.DataFrame([game_state["cumulative_scores"]])
        st.table(final_scores)
        
        # Determine winner(s)
        max_score = max(game_state["cumulative_scores"].values())
        winners = [player for player, score in game_state["cumulative_scores"].items() if score == max_score]
        
        if len(winners) == 1:
            st.markdown(f"### 👑 Winner: {winners[0]} with {max_score} points!")
        else:
            st.markdown(f"### 👑 Tie between: {', '.join(winners)} with {max_score} points each!")
        
        self.logging.save_log()
        run_ended_at = datetime.now().isoformat()
        run_duration_seconds = round(time.time() - run_start_ts, 3)
        token_usage = self.llm_access.get_usage_stats()
        run_metadata = {
            "run_started_at": run_started_at,
            "run_ended_at": run_ended_at,
            "run_duration_seconds": run_duration_seconds,
            "token_usage": token_usage
        }
        self.logging.attach_run_metadata(run_metadata)
        
        # Display token usage for this run
        st.markdown("### 📊 Token Usage (this game)")
        st.markdown(f"**Total requests:** {token_usage.get('total_requests', 0)} | **Prompt tokens:** {token_usage.get('total_prompt_tokens', 0)} | **Completion tokens:** {token_usage.get('total_completion_tokens', 0)} | **Total tokens:** {token_usage.get('total_tokens', 0)}")
        if token_usage.get("by_model"):
            with st.expander("Token usage by model"):
                model_rows = [{"Model": m, "Requests": d["requests"], "Prompt": d["prompt_tokens"], "Completion": d["completion_tokens"], "Total": d["total_tokens"]} for m, d in token_usage["by_model"].items()]
                st.dataframe(pd.DataFrame(model_rows), use_container_width=True, hide_index=True)
        
        # Don't clear temporary roles here - moved to the app logic
        
        return game_state