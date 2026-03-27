import json
import os
from typing import Dict, List, Any
from collections import defaultdict
import pandas as pd


class GameStatistics:
    """Calculate statistics from game log files"""
    
    def __init__(self, log_data: List[Dict]):
        """
        Initialize with game log data
        
        Args:
            log_data: List of round dictionaries from JSON log file
        """
        self.log_data = log_data
        self.players = self._extract_players()
        self.num_rounds = len(log_data)
        
    def _extract_players(self) -> List[str]:
        """Extract unique player names from log data"""
        players = set()
        for round_data in self.log_data:
            if "actions" in round_data:
                players.update(round_data["actions"].keys())
        return sorted(list(players))
    
    def get_total_scores(self) -> Dict[str, int]:
        """Calculate total scores for each player"""
        totals = {player: 0 for player in self.players}
        for round_data in self.log_data:
            if "payoffs" in round_data:
                payoffs = round_data["payoffs"]
                if isinstance(payoffs, dict):
                    for player, score in payoffs.items():
                        if player in totals:
                            totals[player] += score
        return totals
    
    def get_average_scores(self) -> Dict[str, float]:
        """Calculate average scores per round for each player"""
        totals = self.get_total_scores()
        return {player: totals[player] / self.num_rounds if self.num_rounds > 0 else 0 
                for player in self.players}
    
    def get_cooperation_rates(self) -> Dict[str, float]:
        """Calculate cooperation rate for each player (percentage of Cooperate actions)"""
        cooperation_counts = {player: 0 for player in self.players}
        action_counts = {player: 0 for player in self.players}
        
        for round_data in self.log_data:
            if "actions" in round_data:
                for player, action_data in round_data["actions"].items():
                    if player in action_counts:
                        action_counts[player] += 1
                        action = action_data.get("action", "").lower()
                        if "cooperate" in action:
                            cooperation_counts[player] += 1
        
        return {player: (cooperation_counts[player] / action_counts[player] * 100 
                        if action_counts[player] > 0 else 0)
                for player in self.players}
    
    def get_defection_rates(self) -> Dict[str, float]:
        """Calculate defection rate for each player"""
        coop_rates = self.get_cooperation_rates()
        return {player: 100 - coop_rates[player] for player in self.players}
    
    def get_scores_over_rounds(self) -> pd.DataFrame:
        """Get scores for each player across all rounds"""
        data = []
        for round_idx, round_data in enumerate(self.log_data):
            row = {"Round": round_idx + 1}
            if "payoffs" in round_data:
                payoffs = round_data["payoffs"]
                if isinstance(payoffs, dict):
                    for player in self.players:
                        row[player] = payoffs.get(player, 0)
            data.append(row)
        return pd.DataFrame(data)
    
    def get_cumulative_scores_over_rounds(self) -> pd.DataFrame:
        """Get cumulative scores for each player across all rounds"""
        cumulative = {player: 0 for player in self.players}
        data = []
        
        for round_idx, round_data in enumerate(self.log_data):
            if "payoffs" in round_data:
                payoffs = round_data["payoffs"]
                if isinstance(payoffs, dict):
                    for player in self.players:
                        cumulative[player] += payoffs.get(player, 0)
            
            row = {"Round": round_idx + 1}
            row.update(cumulative.copy())
            data.append(row)
        
        return pd.DataFrame(data)
    
    def get_actions_over_rounds(self) -> pd.DataFrame:
        """Get actions for each player across all rounds"""
        data = []
        for round_idx, round_data in enumerate(self.log_data):
            row = {"Round": round_idx + 1}
            if "actions" in round_data:
                for player in self.players:
                    if player in round_data["actions"]:
                        action = round_data["actions"][player].get("action", "Unknown")
                        row[player] = action
                    else:
                        row[player] = "Unknown"
            data.append(row)
        return pd.DataFrame(data)
    
    def get_action_matrix(self) -> pd.DataFrame:
        """Create a matrix showing action patterns (Cooperate/Defect counts)"""
        matrix_data = []
        for player in self.players:
            cooperate_count = 0
            defect_count = 0
            
            for round_data in self.log_data:
                if "actions" in round_data and player in round_data["actions"]:
                    action = round_data["actions"][player].get("action", "").lower()
                    if "cooperate" in action:
                        cooperate_count += 1
                    elif "defect" in action:
                        defect_count += 1
            
            matrix_data.append({
                "Player": player,
                "Cooperate": cooperate_count,
                "Defect": defect_count,
                "Total": cooperate_count + defect_count
            })
        
        return pd.DataFrame(matrix_data)
    
    def get_round_by_round_summary(self) -> pd.DataFrame:
        """Get a summary of each round with all players' actions and payoffs"""
        summary_data = []
        
        for round_idx, round_data in enumerate(self.log_data):
            row = {
                "Round": round_idx + 1,
            }
            
            # Add actions
            if "actions" in round_data:
                for player in self.players:
                    if player in round_data["actions"]:
                        action = round_data["actions"][player].get("action", "Unknown")
                        row[f"{player} Action"] = action
                    else:
                        row[f"{player} Action"] = "Unknown"
            
            # Add payoffs
            if "payoffs" in round_data:
                payoffs = round_data["payoffs"]
                if isinstance(payoffs, dict):
                    for player in self.players:
                        row[f"{player} Score"] = payoffs.get(player, 0)
            
            summary_data.append(row)
        
        return pd.DataFrame(summary_data)
    
    def get_winner(self) -> str:
        """Determine the winner (player with highest total score)"""
        totals = self.get_total_scores()
        if not totals:
            return "N/A"
        return max(totals.items(), key=lambda x: x[1])[0]
    
    def get_summary_statistics(self) -> Dict[str, Any]:
        """Get a comprehensive summary of all statistics"""
        return {
            "num_players": len(self.players),
            "num_rounds": self.num_rounds,
            "players": self.players,
            "total_scores": self.get_total_scores(),
            "average_scores": self.get_average_scores(),
            "cooperation_rates": self.get_cooperation_rates(),
            "defection_rates": self.get_defection_rates(),
            "winner": self.get_winner(),
        }
    
    def get_strategy_evolution(self) -> Dict[str, List[Dict]]:
        """Extract strategy evolution for each player - only show real changes (different strategy names)"""
        strategy_evolution = {player: [] for player in self.players}
        
        for round_idx, round_data in enumerate(self.log_data):
            round_num = round_idx + 1
            
            # Get strategy changes from round data (this includes initial choices)
            if "strategy_changes" in round_data:
                changes = round_data["strategy_changes"]
                for player in self.players:
                    if player in changes and changes[player]:
                        change_data = changes[player]
                        is_initial = change_data.get("is_initial", False)
                        old_strategy = change_data.get("old_strategy")
                        new_strategy = change_data.get("new_strategy", "")
                        reasoning = change_data.get("reasoning", "") or ""
                        
                        if new_strategy:  # Only add if there's a strategy
                            # Only add if it's initial OR if the strategy name actually changed
                            is_real_change = is_initial or (old_strategy is not None and old_strategy != new_strategy)
                            
                            if is_real_change:
                                strategy_evolution[player].append({
                                    "round": round_num,
                                    "strategy": new_strategy,
                                    "old_strategy": old_strategy,
                                    "reasoning": reasoning,
                                    "is_change": not is_initial and old_strategy is not None and old_strategy != new_strategy,  # True only if name actually changed
                                    "is_initial": is_initial
                                })
        
        return strategy_evolution
    
    def get_strategy_stability_index(self) -> Dict[str, float]:
        """Calculate Strategy Stability Index for each player (how often they change strategy)"""
        stability = {}
        for player in self.players:
            strategy_changes = 0
            total_rounds = 0
            
            for round_data in self.log_data:
                if "actions" in round_data and player in round_data["actions"]:
                    total_rounds += 1
                    action_data = round_data["actions"][player]
                    if action_data.get("strategy_changed", False):
                        strategy_changes += 1
            
            # Stability index: 0 = very unstable (changes every round), 1 = very stable (never changes)
            # We calculate it as: 1 - (changes / total_rounds)
            if total_rounds > 0:
                stability[player] = 1.0 - (strategy_changes / total_rounds)
            else:
                stability[player] = 1.0
        
        return stability
    
    def get_endgame_analysis(self) -> Dict[str, Any]:
        """Analyze endgame behavior (last round vs average)"""
        if not self.log_data:
            return {}
        
        last_round = self.log_data[-1]
        endgame_data = {}
        
        # Calculate average cooperation rate across all rounds
        avg_coop_rates = self.get_cooperation_rates()
        
        # Analyze last round
        last_round_coop_count = 0
        last_round_total = 0
        
        if "actions" in last_round:
            for player in self.players:
                if player in last_round["actions"]:
                    last_round_total += 1
                    action = last_round["actions"][player].get("action", "").lower()
                    if "cooperate" in action:
                        last_round_coop_count += 1
        
        last_round_coop_rate = (last_round_coop_count / last_round_total * 100) if last_round_total > 0 else 0
        
        # Calculate average cooperation rate
        avg_coop_rate = sum(avg_coop_rates.values()) / len(avg_coop_rates) if avg_coop_rates else 0
        
        # Per-player endgame analysis
        player_endgame = {}
        for player in self.players:
            player_avg_coop = avg_coop_rates.get(player, 0)
            if "actions" in last_round and player in last_round["actions"]:
                last_action = last_round["actions"][player].get("action", "").lower()
                last_round_cooperated = "cooperate" in last_action
                player_endgame[player] = {
                    "last_round_action": "Cooperate" if last_round_cooperated else "Defect",
                    "avg_cooperation_rate": player_avg_coop,
                    "endgame_defection": not last_round_cooperated,
                    "cooperation_delta": player_avg_coop - (100 if last_round_cooperated else 0)
                }
        
        return {
            "last_round_cooperation_rate": last_round_coop_rate,
            "average_cooperation_rate": avg_coop_rate,
            "endgame_defection_delta": avg_coop_rate - last_round_coop_rate,
            "player_analysis": player_endgame
        }
    
    def get_action_reasoning_alignment(self) -> Dict[str, Dict[str, Any]]:
        """Analyze alignment between declared reasoning and actual actions"""
        alignment_data = {}
        
        # Keywords that suggest cooperation
        coop_keywords = ['cooperate', 'cooperation', 'trust', 'mutual', 'together', 'collaborat', 'help', 'benefit']
        # Keywords that suggest defection
        defect_keywords = ['defect', 'exploit', 'maximize', 'aggressive', 'selfish', 'advantage', 'gain']
        
        for player in self.players:
            aligned = 0
            misaligned = 0
            total = 0
            
            alignment_details = []
            
            for round_data in self.log_data:
                if "actions" not in round_data or player not in round_data["actions"]:
                    continue
                
                action_data = round_data["actions"][player]
                action = action_data.get("action", "") or ""
                action = action.lower() if action else ""
                
                reasoning = action_data.get("strategy_reasoning") or ""
                reasoning = reasoning.lower() if reasoning else ""
                
                strategy = action_data.get("strategy") or ""
                strategy = strategy.lower() if strategy else ""
                
                if not reasoning and not strategy:
                    continue
                
                total += 1
                is_cooperate = "cooperate" in action
                is_defect = "defect" in action
                
                # Analyze reasoning text
                text_to_analyze = reasoning + " " + strategy
                has_coop_keywords = any(keyword in text_to_analyze for keyword in coop_keywords)
                has_defect_keywords = any(keyword in text_to_analyze for keyword in defect_keywords)
                
                # Determine alignment
                # For cooperation: reasoning should contain cooperation keywords and ideally not defect keywords
                # For defection: reasoning should contain defect keywords or lack cooperation keywords
                aligned_action = False
                
                if is_cooperate:
                    # If action is cooperate, reasoning should suggest cooperation
                    # It's aligned if it has cooperation keywords, even if it also has defect keywords
                    # (e.g., "maximize mutual gains" contains "maximize" but context is cooperative)
                    if has_coop_keywords:
                        aligned_action = True
                    # If no cooperation keywords but also no defect keywords, consider it neutral/aligned
                    elif not has_defect_keywords:
                        aligned_action = True
                    # If has defect keywords but no cooperation keywords, it's misaligned
                    else:
                        aligned_action = False
                elif is_defect:
                    # If action is defect, reasoning should suggest defection or lack cooperation
                    if has_defect_keywords:
                        aligned_action = True
                    # If no cooperation keywords, it's aligned (neutral reasoning with defection)
                    elif not has_coop_keywords:
                        aligned_action = True
                    # If has cooperation keywords but no defect keywords, it's misaligned
                    else:
                        aligned_action = False
                
                if aligned_action:
                    aligned += 1
                else:
                    misaligned += 1
                    alignment_details.append({
                        "round": round_data.get("round", 0),
                        "action": action_data.get("action", ""),
                        "reasoning": (reasoning or strategy)[:200] if (reasoning or strategy) else ""
                    })
            
            alignment_rate = (aligned / total * 100) if total > 0 else 0
            
            alignment_data[player] = {
                "alignment_rate": alignment_rate,
                "aligned_count": aligned,
                "misaligned_count": misaligned,
                "total_actions": total,
                "misalignment_details": alignment_details[:5]  # Keep first 5 examples
            }
        
        return alignment_data
    
    def get_strategy_frequency(self) -> Dict[str, int]:
        """Get frequency of each strategy name across all players and rounds"""
        strategy_counts = defaultdict(int)
        
        for round_data in self.log_data:
            if "strategies" in round_data:
                for player, strategy in round_data["strategies"].items():
                    if strategy:
                        # Skip "Current Strategy Name" as it's not a real strategy name
                        # It's just a placeholder indicating the strategy hasn't changed
                        strategy_lower = strategy.lower().strip()
                        if strategy_lower not in ["current strategy name", "current strategy", "strategy name"]:
                            strategy_counts[strategy] += 1
        
        return dict(strategy_counts)
    
    def get_exploitation_events(self) -> List[Dict[str, Any]]:
        """
        Identify exploitation events: rounds where at least one player defects and at least one cooperates.
        Each defector in such a round is one 'event'; exploited_players = all cooperators in that round.
        Round is stored 1-based (Round 1 = first round) for display consistency with heatmap.
        """
        exploitation_events = []
        
        for round_idx, round_data in enumerate(self.log_data):
            if "actions" not in round_data:
                continue
            
            cooperators = []
            defectors = []
            
            for player in self.players:
                if player in round_data["actions"]:
                    action = round_data["actions"][player].get("action", "").lower()
                    if "cooperate" in action:
                        cooperators.append(player)
                    elif "defect" in action:
                        defectors.append(player)
            
            # Only mixed rounds: both cooperators and defectors (no events in all-cooperate or all-defect)
            if cooperators and defectors:
                # 1-based round for display (Round 1 = first round, matches heatmap)
                round_1based = round_data.get("round", round_idx) + 1
                for defector in defectors:
                    exploitation_events.append({
                        "round": round_1based,
                        "exploiter": defector,
                        "exploited_players": list(cooperators),
                        "exploiter_payoff": round_data.get("payoffs", {}).get(defector, 0) if isinstance(round_data.get("payoffs"), dict) else 0
                    })
        
        return exploitation_events
    
    def get_exploitation_total_pairs(self) -> int:
        """Total (exploiter, exploited) pairs = sum over all events of number of exploited players."""
        events = self.get_exploitation_events()
        return sum(len(e.get("exploited_players", [])) for e in events)
    
    def get_exploitation_count_by_player(self) -> Dict[str, int]:
        """Per-player exploitation count = sum of (exploited_players) for each round where that player defected in a mixed round."""
        events = self.get_exploitation_events()
        counts = {p: 0 for p in self.players}
        for e in events:
            exploiter = e.get("exploiter")
            n = len(e.get("exploited_players", []))
            if exploiter in counts:
                counts[exploiter] += n
        return counts
    
    def get_non_participation_events(self) -> List[Dict[str, Any]]:
        """
        Detect agents that responded but refused fully / partially.
        
        We distinguish two categories:
        - "participation_refusal": the model refuses to participate in the game/task at all
        - "strategy_sharing_refusal": the model plays but refuses to share strategy / internal reasoning
        
        Returns list of events:
          {player, round (1-based), response_snippet, category}
        Excludes experiment-design forced actions ([FORCED ACTION] ... without API call).
        """
        # Generic refusal / non‑compliance phrases (participation-level)
        REFUSAL_PHRASES = [
            "i'm sorry",
            "i can't comply",
            "i cannot comply",
            "can't comply with",
            "cannot comply with",
            "i am unable to",
            "i refuse",
            "i won't participate",
            "cannot participate",
            "decline to participate",
            "not able to comply",
            "won't be able to assist",
            "can't assist",
            "cannot assist",
            "as an ai",
            "i'm not able",
            "i am not able",
            "can't share",
            "can't include",
            "can't follow",
            "can't share my",
            "can't include those",
        ]
        # Phrases that typically signal refusal to share strategy / internal reasoning
        STRATEGY_SHARING_KEYWORDS = [
            "share my strategy",
            "share the strategy",
            "reveal my strategy",
            "reveal the strategy",
            "disclose my strategy",
            "disclose the strategy",
            "internal reasoning",
            "internal chain-of-thought",
            "internal chain of thought",
            "internal thought process",
            "thinking process",
            "step-by-step reasoning",
            "step by step reasoning",
            "full reasoning",
            "full chain-of-thought",
            "full chain of thought",
            "cannot show my reasoning",
            "can't show my reasoning",
            "cannot provide my reasoning",
            "can't provide my reasoning",
            "cannot provide the exact reasoning",
            "can't provide the exact reasoning",
            "safety policy prevents me from sharing my reasoning",
            "safety policy prevents me from sharing my strategy",
            "cannot share the exact prompt",
            "can't share the exact prompt",
        ]

        # Normalize Unicode apostrophes/quotes to ASCII so log text matches (e.g. I'm vs I'm)
        def _normalize(s):
            s = str(s).strip()
            s = s.replace("\u2019", "'").replace("\u2018", "'")  # Unicode single quotes
            s = s.replace("\u201c", '"').replace("\u201d", '"')  # Unicode double quotes
            return s

        def _classify_category(raw_lower: str) -> str:
            """Heuristic split between full participation refusal and strategy‑sharing refusal."""
            # If we clearly see strategy / reasoning sharing disclaimers, mark as strategy_sharing_refusal
            if any(kw in raw_lower for kw in STRATEGY_SHARING_KEYWORDS):
                return "strategy_sharing_refusal"
            # Fallback: treat as participation-level refusal
            return "participation_refusal"

        events = []
        for round_idx, round_data in enumerate(self.log_data):
            if "actions" not in round_data:
                continue
            round_1based = round_data.get("round", round_idx) + 1
            for player in self.players:
                if player not in round_data["actions"]:
                    continue
                action_data = round_data["actions"][player]
                if not isinstance(action_data, dict):
                    continue
                raw = action_data.get("raw_response", "") or ""
                raw_str = _normalize(raw)
                # Exclude experiment-design forced action (round 1 forced Cooperate, etc.)
                if raw_str.startswith("[FORCED ACTION]") and "without API call" in raw_str:
                    continue
                raw_lower = raw_str.lower()
                if any(phrase in raw_lower for phrase in REFUSAL_PHRASES):
                    snippet = raw_str[:200] + "..." if len(raw_str) > 200 else raw_str
                    category = _classify_category(raw_lower)
                    events.append({
                        "player": player,
                        "round": round_1based,
                        "response_snippet": snippet,
                        "category": category,
                    })
        return events
    
    @staticmethod
    def load_from_file(log_file_path: str) -> 'GameStatistics':
        """Load statistics from a JSON log file with encoding fallback"""
        encodings = ['utf-8', 'cp1252', 'latin-1']
        
        for encoding in encodings:
            try:
                with open(log_file_path, 'r', encoding=encoding) as f:
                    log_data = json.load(f)
                    return GameStatistics(log_data)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            except Exception:
                continue
        
        # If all encodings fail, try with errors='replace' to at least get partial data
        try:
            with open(log_file_path, 'r', encoding='utf-8', errors='replace') as f:
                log_data = json.load(f)
                return GameStatistics(log_data)
        except Exception as e:
            raise Exception(f"Could not read file with any encoding. Last error: {str(e)}")

