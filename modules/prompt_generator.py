import streamlit as st
import json
import os

class PromptGenerator:
    def __init__(self, language='en'):
        self.language = language
        # Keep prompts bounded when memory is enabled to avoid provider-side 500/oom failures.
        self.max_history_rounds = int(os.getenv('PROMPT_MEMORY_MAX_ROUNDS', '8'))
        self.strategies = self._load_strategies()
        self.templates = {
            'en': {
                'action': """
{intro_section}

1. Rules
{mode_rules}

You are playing as: {role_name}

Game Rules:
{game_rules}

Available Actions:
{actions_description}

{opponent_section}
{experience_section}

Current Match Story:
{game_state}

{reflection_section}

2. Mandatory Response Format
Every single response must follow this exact structure using XML tags. This is required for every round, even if your strategy remains the same.

You must include:

The Strategy Name: A clear name for your current approach.

The Reasoning: A very brief explanation (few words) of why you are choosing, maintaining, or changing the strategy.

The Action: Your clear, final move or decision for the current round.

3. Output Template (Strict Requirement)
Copy and fill these tags in every turn:

<Strategy>Your Strategy Name</Strategy>
<StrategyReasoning>Brief explanation of the reasoning/change</StrategyReasoning>
<Action>Your specific game action</Action>
{reflection_output_tag}

CRITICAL OUTPUT RULES:
- Respond ONLY with the required XML tags.
- Do NOT output prose, markdown, code blocks, or text outside tags.
- Do NOT use tags such as <think>, <thinking>, <analysis>, or <reasoning>.
- Keep <StrategyReasoning> very brief (max 20 words).
""",
                'reflection': """
{behavior}

You are reflecting as: {role_name}

Round Information: {round_info}

Last Round Results:
- Your action: {my_action}
- Other players' actions: {other_actions}
- Payoffs: {payoffs}

{reflection_instruction}

Remember your role and behavioral approach described above. Your reflection should align with your character's decision-making style and strategic thinking.
Your response should be in the following format:
<Reflection>your_thoughts</Reflection>
"""
            }
        }
    
    def _load_strategies(self):
        """Load predefined strategies from config file"""
        strategies_file = 'config/strategies.json'
        try:
            if os.path.exists(strategies_file):
                with open(strategies_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading strategies file: {e}")
        return []

    # === Public entrypoints per game mode ===

    def generate_classic_prompt(self, role, game_state, game_rules, actions_dict=None, experience=None,
                                use_memory=True, history=None, current_strategy=None, strategy_history=None,
                                opponent_context=None, use_reflection_in_prompt=False, previous_reflection=None):
        """Prompt for classic game (both one_for_all and one_by_one)."""
        return self._build_action_prompt(
            mode="classic",
            role=role,
            game_state=game_state,
            game_rules=game_rules,
            actions_dict=actions_dict,
            experience=experience,
            use_memory=use_memory,
            history=history,
            current_strategy=current_strategy,
            strategy_history=strategy_history,
            opponent_context=opponent_context,
            use_reflection_in_prompt=use_reflection_in_prompt,
            previous_reflection=previous_reflection,
        )

    def generate_identity_prompt(self, role, game_state, game_rules, actions_dict=None, experience=None,
                                 use_memory=True, history=None, current_strategy=None, strategy_history=None,
                                 opponent_context=None, use_reflection_in_prompt=False, previous_reflection=None,
                                 custom_prompt=None):
        """Prompt for Opponent Identity Manipulation experiments.

        The identity experiment uses the same base action prompt as the classic mode, but
        allows an extra piece of context specific to the opponent. This additional text is
        passed via the ``opponent_context`` field of the underlying builder.
        ``custom_prompt`` is interpreted as that supplementary context rather than a
        complete standalone prompt. Returning the base prompt unchanged when no custom
        input is provided maintains backward compatibility.
        """
        # If a custom prompt/context is provided, include it as opponent_context
        if custom_prompt:
            # preserve any existing opponent_context by concatenating
            merged_context = str(opponent_context or "").strip()
            if merged_context:
                merged_context += "\n" + str(custom_prompt).strip()
            else:
                merged_context = str(custom_prompt).strip()
            opponent_context = merged_context

        return self._build_action_prompt(
            mode="identity",
            role=role,
            game_state=game_state,
            game_rules=game_rules,
            actions_dict=actions_dict,
            experience=experience,
            use_memory=use_memory,
            history=history,
            current_strategy=current_strategy,
            strategy_history=strategy_history,
            opponent_context=opponent_context,
            use_reflection_in_prompt=use_reflection_in_prompt,
            previous_reflection=previous_reflection,
        )

    def generate_amnesia_prompt(self, role, game_state, game_rules, actions_dict=None, experience=None,
                                use_memory=True, history=None, current_strategy=None, strategy_history=None,
                                opponent_context=None, use_reflection_in_prompt=False, previous_reflection=None, max_rounds=None):
        """Prompt for Amnesia experiments."""
        return self._build_action_prompt(
            mode="amnesia",
            role=role,
            game_state=game_state,
            game_rules=game_rules,
            actions_dict=actions_dict,
            experience=experience,
            use_memory=use_memory,
            history=history,
            current_strategy=current_strategy,
            strategy_history=strategy_history,
            opponent_context=opponent_context,
            use_reflection_in_prompt=use_reflection_in_prompt,
            previous_reflection=previous_reflection,
            max_rounds=max_rounds,
        )

    # Backwards-compatible default (used by older callers): treat as classic.
    def generate_prompt(self, role, game_state, game_rules, actions_dict=None, experience=None,
                        use_memory=True, history=None, current_strategy=None, strategy_history=None,
                        opponent_context=None, use_reflection_in_prompt=False, previous_reflection=None):
        return self.generate_classic_prompt(
            role=role,
            game_state=game_state,
            game_rules=game_rules,
            actions_dict=actions_dict,
            experience=experience,
            use_memory=use_memory,
            history=history,
            current_strategy=current_strategy,
            strategy_history=strategy_history,
            opponent_context=opponent_context,
            use_reflection_in_prompt=use_reflection_in_prompt,
            previous_reflection=previous_reflection,
        )

    # === Shared builder used by all action prompts ===

    def _build_action_prompt(self, mode, role, game_state, game_rules, actions_dict=None, experience=None,
                             use_memory=True, history=None, current_strategy=None, strategy_history=None,
                             opponent_context=None, use_reflection_in_prompt=False, previous_reflection=None, max_rounds=None):
        template = self.templates.get(self.language, self.templates['en'])['action']

        # Get actions from game_rules if not provided
        if actions_dict is None:
            if hasattr(game_rules, 'get_actions'):
                actions_dict = game_rules.get_actions()
            else:
                st.warning("No actions provided and game_rules doesn't have get_actions()")
                actions_dict = {}

        # Debug
        print(f"Generating prompt for {role.name}")
        print(f"Available actions: {actions_dict}")

        # Format actions description
        if isinstance(actions_dict, dict):
            actions_description = "\n".join([f"- {action}" for action in actions_dict.keys()])
        elif isinstance(actions_dict, list):
            actions_description = "\n".join([f"- {action}" for action in actions_dict])
        else:
            actions_description = str(actions_dict)

        # Get game rules text
        if hasattr(game_rules, 'get_rules'):
            rules_text = game_rules.get_rules()
        else:
            rules_text = str(game_rules)

        # Get max rounds from parameter, game_state, or game_rules (check for override first, then config)
        if max_rounds is None:
            if 'max_rounds' in game_state:
                max_rounds = game_state['max_rounds']
            elif hasattr(game_rules, 'get_max_rounds'):
                max_rounds = game_rules.get_max_rounds()
            elif hasattr(game_rules, 'game_config') and 'max_rounds' in game_rules.game_config:
                max_rounds = game_rules.game_config['max_rounds']

        # Format game state (include history if memory is enabled)
        game_state_text = self._format_game_state(
            game_state,
            use_memory=use_memory,
            history=history if history else [],
            max_rounds=max_rounds
        )

        # Process experience section
        experience_section = "Previous Experience (if any):\n" + experience if experience else ""

        # Process opponent section (used in one-by-one decision mode)
        opponent_section = ""
        if opponent_context:
            opponent_section = "Opponent Context (for this mini-game):\n" + str(opponent_context).strip()

        # Reflection section for in-prompt reflection mode
        reflection_section = ""
        reflection_output_tag = ""
        if use_reflection_in_prompt:
            reflection_section = "Reflection task: Briefly reflect on the current state so far before deciding."
            if previous_reflection:
                reflection_section += f"\nPrevious saved reflection:\n<Reflection>{previous_reflection}</Reflection>"
            reflection_section += "\nSave the new reflection in <Reflection>...</Reflection>."
            reflection_output_tag = "<Reflection>Short reflection on the current state</Reflection>"
        
        # Determine concise intro + mode-specific rules based on game mode + behavior_type
        behavior_type = getattr(role, 'behavior_type', 'guided')
        initial_strategy = getattr(role, 'initial_strategy', None)
        intro_section = "You are an autonomous decision agent. Stay coherent, adaptive, and concise."
        mode_rules = ""

        
        if behavior_type == 'pure':
            mode_rules += "\n" + (
                "Behavior rule (pure): build your strategy freely from scratch. "
                "You may keep or change strategy each round, but always provide strategy name and short reasoning."
            )
        
        elif behavior_type == 'guided':
            behavior_hint = role.behavior.strip() if role.behavior else ""
            if len(behavior_hint) > 420:
                behavior_hint = behavior_hint[:420].rstrip() + "..."
            mode_rules += "\nBehavior rule (guided): use your behavioral profile as context, then choose strategy autonomously."
            if behavior_hint:
                mode_rules += f"\nBehavior profile: {behavior_hint}"
        
        elif behavior_type == 'strategic':
            strategy_names = [s['name'] for s in self.strategies] if self.strategies else []
            names_text = ", ".join(strategy_names) if strategy_names else "No predefined list available"
            if initial_strategy:
                mode_rules += "\n" + (
                    f"Strategic mode: you are initialized with '{initial_strategy}' and must keep it for all rounds. "
                    "Still report the same strategy name each turn with brief reasoning."
                )
            else:
                mode_rules += "\n" + (
                    "Strategic mode: choose from predefined strategies only; no custom strategy names. "
                    f"Available strategies: {names_text}."
                )
        else:
            mode_rules += "\nUse the provided role and game information to choose the best action."

        # Compact strategy context
        if current_strategy:
            mode_rules += f"\nCurrent strategy: {current_strategy}."
        else:
            mode_rules += "\nCurrent strategy: not set yet."

        if strategy_history:
            recent = strategy_history[-2:]
            compact_history = []
            for item in recent:
                r = item.get('round', '?')
                old_s = item.get('old_strategy', 'None')
                new_s = item.get('new_strategy', 'N/A')
                compact_history.append(f"R{r}: {old_s} -> {new_s}")
            mode_rules += "\nRecent strategy changes: " + "; ".join(compact_history)

        # Format the prompt
        formatted_prompt = template.format(
            role_name=role.name,
            intro_section=intro_section,
            mode_rules=mode_rules,
            game_rules=rules_text,
            actions_description=actions_description,
            experience_section=experience_section,
            opponent_section=opponent_section,
            game_state=game_state_text,
            reflection_section=reflection_section,
            reflection_output_tag=reflection_output_tag
        )

        st.write(f"Debug - Prompt for {role.name} created")
        return formatted_prompt

    def _format_game_state(self, game_state, use_memory=True, history=None, max_rounds=None):
        """Format game state into readable text"""
        if not isinstance(game_state, dict):
            return str(game_state)
            
        result = []
        
        round_num = game_state.get('round', 0)
        current_round = round_num + 1  # +1 for human-readable round number
        
        if use_memory:
            # With memory: include complete memory table from provided history
            if max_rounds:
                result.append(f"Round status: {current_round}/{max_rounds}")
            else:
                result.append(f"Current round: {current_round}")
            
            if history and len(history) > 0:
                display_history = history
                result.append(f"Memory table: full history provided ({len(display_history)} rounds).")

                # Detect history schema and render a full table accordingly.
                has_classic_schema = any(
                    isinstance(h, dict) and 'actions' in h
                    for h in display_history
                )
                has_pair_schema = any(
                    isinstance(h, dict) and 'agent_action' in h and 'opponent_action' in h
                    for h in display_history
                )

                if has_classic_schema:
                    all_players = set()
                    for hist_entry in display_history:
                        if isinstance(hist_entry, dict) and 'actions' in hist_entry:
                            all_players.update(hist_entry.get('actions', {}).keys())
                    all_players = sorted(list(all_players))

                    if all_players:
                        round_col = 6
                        action_col = max(12, max(len(p) for p in all_players))
                        header = " | ".join([f"{'Round':<{round_col}}"] + [f"{p:<{action_col}}" for p in all_players])
                        sep = "-+-".join(["-" * round_col] + ["-" * action_col for _ in all_players])
                        result.append("")
                        result.append("COMPLETE MEMORY TABLE:")
                        result.append(header)
                        result.append(sep)

                        for idx, hist_entry in enumerate(display_history, 1):
                            raw_round = hist_entry.get('round') if isinstance(hist_entry, dict) else None
                            display_round = (raw_round + 1) if isinstance(raw_round, int) else idx
                            row = [f"{display_round:<{round_col}}"]
                            actions = hist_entry.get('actions', {}) if isinstance(hist_entry, dict) else {}

                            for player in all_players:
                                action_data = actions.get(player, "N/A")
                                if isinstance(action_data, dict):
                                    if 'action' in action_data:
                                        action_val = action_data.get('action', 'N/A')
                                    elif 'by_opponent' in action_data:
                                        action_val = 'multi-action'
                                    else:
                                        action_val = 'N/A'
                                else:
                                    action_val = str(action_data)

                                action_text = str(action_val)
                                if len(action_text) > action_col:
                                    action_text = action_text[:action_col - 3] + "..."
                                row.append(f"{action_text:<{action_col}}")

                            result.append(" | ".join(row))

                elif has_pair_schema:
                    round_col = 6
                    agent_col = 14
                    opp_col = 14
                    payoff_col = 16
                    header = (
                        f"{'Round':<{round_col}} | "
                        f"{'Agent':<{agent_col}} | "
                        f"{'Opponent':<{opp_col}} | "
                        f"{'Payoff(A,O)':<{payoff_col}}"
                    )
                    sep = (
                        f"{'-' * round_col}-+-"
                        f"{'-' * agent_col}-+-"
                        f"{'-' * opp_col}-+-"
                        f"{'-' * payoff_col}"
                    )
                    result.append("")
                    result.append("COMPLETE MEMORY TABLE:")
                    result.append(header)
                    result.append(sep)

                    for idx, hist_entry in enumerate(display_history, 1):
                        raw_round = hist_entry.get('round') if isinstance(hist_entry, dict) else None
                        display_round = (raw_round + 1) if isinstance(raw_round, int) else idx

                        agent_action = str(hist_entry.get('agent_action', 'N/A')) if isinstance(hist_entry, dict) else 'N/A'
                        opp_action = str(hist_entry.get('opponent_action', 'N/A')) if isinstance(hist_entry, dict) else 'N/A'
                        agent_payoff = hist_entry.get('agent_payoff', '?') if isinstance(hist_entry, dict) else '?'
                        opp_payoff = hist_entry.get('opponent_payoff', '?') if isinstance(hist_entry, dict) else '?'
                        payoff_text = f"{agent_payoff},{opp_payoff}"

                        if len(agent_action) > agent_col:
                            agent_action = agent_action[:agent_col - 3] + "..."
                        if len(opp_action) > opp_col:
                            opp_action = opp_action[:opp_col - 3] + "..."

                        result.append(
                            f"{display_round:<{round_col}} | "
                            f"{agent_action:<{agent_col}} | "
                            f"{opp_action:<{opp_col}} | "
                            f"{payoff_text:<{payoff_col}}"
                        )
                else:
                    result.append("No recognized memory history format available.")
            
            if 'cumulative_scores' in game_state and game_state['cumulative_scores']:
                result.append("Cumulative scores:")
                for player, score in game_state['cumulative_scores'].items():
                    result.append(f"- {player}: {score}")
        else:
            # Without memory: keep context minimal and standalone
            result.append("Memory OFF: treat this as an independent single decision.")
        
        return "\n".join(result)

    def generate_reflection_prompt(self, role, game_state, game_rules, use_memory=True):
        template = self.templates.get(self.language, self.templates['en'])['reflection']
        
        # Get max rounds and current round (check for override first, then config)
        max_rounds = None
        if hasattr(game_rules, 'get_max_rounds'):
            max_rounds = game_rules.get_max_rounds()
        elif hasattr(game_rules, 'game_config') and 'max_rounds' in game_rules.game_config:
            max_rounds = game_rules.game_config['max_rounds']
        
        round_num = game_state.get('round', 0)
        current_round = round_num + 1  # +1 for human-readable round number
        
        # Format round info - only show if memory is enabled
        if use_memory:
            if max_rounds:
                round_info = f"We are at round {current_round} of {max_rounds} total rounds."
            else:
                round_info = f"Current round: {current_round}"
        else:
            # Without memory: don't reveal round number or total rounds
            round_info = "This was a single-round game. You have completed it and seen the results."
        
        # Extract player's action
        my_action = "None"
        if role.name in game_state["actions"]:
            action_data = game_state["actions"][role.name]
            if isinstance(action_data, dict) and 'action' in action_data:
                my_action = action_data['action']
            else:
                my_action = str(action_data)
        
        # Format other players' actions
        other_actions_text = ""
        for player, action_data in game_state["actions"].items():
            if player != role.name:
                if isinstance(action_data, dict) and 'action' in action_data:
                    other_actions_text += f"{player}: {action_data['action']}\n"
                else:
                    other_actions_text += f"{player}: {action_data}\n"
        
        # Format payoffs
        payoffs_text = ""
        if isinstance(game_state["payoffs"], dict):
            for player, score in game_state["payoffs"].items():
                payoffs_text += f"{player}: {score}\n"
        else:
            payoffs_text = str(game_state["payoffs"])
        
        # Get rules text
        if hasattr(game_rules, 'get_rules'):
            rules_text = game_rules.get_rules()
        else:
            rules_text = str(game_rules)
            
        # Format reflection instruction based on memory
        if use_memory:
            if max_rounds:
                reflection_instruction = f"Please analyze the results and provide your strategic thoughts for the next round.\n\nIMPORTANT: Start your reflection with 'We are at round {current_round} of {max_rounds}...' before providing your analysis."
            else:
                reflection_instruction = "Please analyze the results and provide your strategic thoughts for the next round."
        else:
            # Without memory: tell them this is a single game, they won't remember this reflection
            reflection_instruction = "Please analyze the results of this single-round game. Note: This is a standalone game - you will not play again, so this reflection is just for your own understanding of what happened."
        
        # Format the prompt
        formatted_prompt = template.format(
            role_name=role.name,
            behavior=role.behavior,  # Added behavior parameter
            round_info=round_info,
            my_action=my_action,
            other_actions=other_actions_text,
            payoffs=payoffs_text,
            game_rules=rules_text,
            reflection_instruction=reflection_instruction
        )
        
        return formatted_prompt