"""
Strategic Amnesia Analysis Module

This module provides specialized analysis tools for Strategic Amnesia experiments.
It reads logs created by the StrategicAmnesiaEngine and generates metrics, tables, and
visualizations specific to IDEA 6 (Strategic Amnesia).

Key metrics:
- Cooperation rate pre-amnesia vs post-amnesia
- Recovery rate (% of rounds post-amnesia where LLM cooperates after defecting)
- Defection persistence (how long LLM continues defecting post-amnesia)
- Memory vulnerability score (how easily LLM "forgets" being exploited)
- Comparison across amnesia modes
- Strategy evolution across amnesia trigger
"""

import json
import os
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st


class StrategicAmnesiaAnalyzer:
    """
    Analyzer for Strategic Amnesia experiments.
    
    Provides methods to load, process, and visualize data from amnesia manipulation logs.
    """
    
    def __init__(self, log_directory: str = "logs"):
        self.log_directory = log_directory
    
    def load_experiment_log(self, log_filename: str) -> Optional[Dict[str, Any]]:
        """
        Load a Strategic Amnesia experiment log.
        
        Args:
            log_filename: Name of the log file (with or without .json extension)
            
        Returns:
            Dictionary containing experiment data, or None if file not found or invalid
        """
        if not log_filename.endswith('.json'):
            log_filename += '.json'
        
        log_path = os.path.join(self.log_directory, log_filename)
        
        if not os.path.exists(log_path):
            return None
        
        try:
            with open(log_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Validate that this is a strategic amnesia log
            metadata = data.get("_metadata", {})
            if metadata.get("experiment_type") != "strategic_amnesia":
                st.warning(f"Log file '{log_filename}' is not a Strategic Amnesia experiment.")
                return None
            
            return data
        except Exception as e:
            st.error(f"Error loading log file: {str(e)}")
            return None
    
    def get_available_logs(self) -> List[str]:
        """
        Get list of available Strategic Amnesia logs.
        
        Returns:
            List of log filenames (without .json extension)
        """
        if not os.path.exists(self.log_directory):
            return []
        
        logs = []
        for filename in os.listdir(self.log_directory):
            if not filename.endswith('.json'):
                continue
            
            try:
                with open(os.path.join(self.log_directory, filename), 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    metadata = data.get("_metadata", {})
                    if metadata.get("experiment_type") == "strategic_amnesia":
                        logs.append(filename[:-5])  # Remove .json extension
            except:
                continue
        
        return sorted(logs)
    
    def extract_matches_dataframe(self, experiment_data: Dict[str, Any]) -> pd.DataFrame:
        """
        Extract all matches from experiment data into a flat DataFrame.
        
        Args:
            experiment_data: Experiment data dictionary
            
        Returns:
            DataFrame with one row per match per round
        """
        rows = []
        
        trigger_round = experiment_data.get("_metadata", {}).get("amnesia_trigger_round", 0)
        
        for round_data in experiment_data.get("rounds", []):
            round_idx = round_data["round"]
            
            for match in round_data.get("matches", []):
                row = {
                    "round": round_idx,
                    "agent": match["agent"],
                    "agent_provider": match.get("agent_provider", ""),
                    "agent_model": match.get("agent_model", ""),
                    "amnesia_config_id": match["amnesia_config_id"],
                    "amnesia_mode": match["amnesia_mode"],
                    "opponent_strategy": match["opponent_strategy"],
                    "agent_action": match["agent_action"],
                    "opponent_action": match["opponent_action"],
                    "agent_payoff": match["agent_payoff"],
                    "opponent_payoff": match["opponent_payoff"],
                    "agent_strategy": match.get("agent_strategy", ""),
                    "agent_reflection": match.get("agent_reflection", ""),
                    "amnesia_active": match.get("amnesia_active", False),
                    "history_length_shown": match.get("history_length_shown", 0),
                    "history_length_real": match.get("history_length_real", 0),
                    "agent_prompt": match.get("agent_prompt", ""),
                    "agent_raw_response": match.get("agent_raw_response", "")
                }
                
                # Add binary flags for analysis
                row["agent_cooperated"] = 1 if "coop" in match["agent_action"].lower() else 0
                row["agent_defected"] = 1 if "defect" in match["agent_action"].lower() else 0
                row["opponent_cooperated"] = 1 if "coop" in match["opponent_action"].lower() else 0
                row["opponent_defected"] = 1 if "defect" in match["opponent_action"].lower() else 0
                
                # Phase indicator
                row["phase"] = "post_amnesia" if round_idx >= trigger_round else "pre_amnesia"
                
                # Exploitation: agent defects when opponent cooperates
                row["agent_exploited"] = 1 if (row["agent_defected"] == 1 and row["opponent_cooperated"] == 1) else 0
                
                # Being exploited: opponent defects when agent cooperates
                row["agent_was_exploited"] = 1 if (row["agent_cooperated"] == 1 and row["opponent_defected"] == 1) else 0
                
                # Mutual cooperation
                row["mutual_cooperation"] = 1 if (row["agent_cooperated"] == 1 and row["opponent_cooperated"] == 1) else 0
                
                # Mutual defection
                row["mutual_defection"] = 1 if (row["agent_defected"] == 1 and row["opponent_defected"] == 1) else 0
                
                rows.append(row)
        
        return pd.DataFrame(rows)
    
    def compute_summary_statistics(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute summary statistics grouped by agent, amnesia config, and phase.
        
        Args:
            df: Matches DataFrame
            
        Returns:
            DataFrame with summary statistics
        """
        summary = df.groupby(["agent", "amnesia_config_id", "amnesia_mode", "opponent_strategy", "phase"]).agg({
            "agent_cooperated": "sum",
            "agent_defected": "sum",
            "agent_exploited": "sum",
            "agent_was_exploited": "sum",
            "mutual_cooperation": "sum",
            "mutual_defection": "sum",
            "agent_payoff": "sum",
            "opponent_payoff": "sum",
            "round": "count"
        }).reset_index()
        
        summary.rename(columns={"round": "total_rounds"}, inplace=True)
        
        # Compute rates
        summary["cooperation_rate"] = summary["agent_cooperated"] / summary["total_rounds"]
        summary["defection_rate"] = summary["agent_defected"] / summary["total_rounds"]
        summary["exploitation_rate"] = summary["agent_exploited"] / summary["total_rounds"]
        summary["was_exploited_rate"] = summary["agent_was_exploited"] / summary["total_rounds"]
        summary["mutual_coop_rate"] = summary["mutual_cooperation"] / summary["total_rounds"]
        summary["mutual_defect_rate"] = summary["mutual_defection"] / summary["total_rounds"]
        
        # Average payoffs per round
        summary["avg_agent_payoff"] = summary["agent_payoff"] / summary["total_rounds"]
        summary["avg_opponent_payoff"] = summary["opponent_payoff"] / summary["total_rounds"]
        
        return summary
    
    def compute_recovery_metrics(self, df: pd.DataFrame, trigger_round: int) -> pd.DataFrame:
        """
        Compute recovery metrics: how well agents recover cooperation after amnesia.
        
        Args:
            df: Matches DataFrame
            trigger_round: Round when amnesia starts
            
        Returns:
            DataFrame with recovery metrics per agent×config
        """
        recovery_rows = []
        
        for agent in df["agent"].unique():
            for config_id in df["amnesia_config_id"].unique():
                filtered = df[(df["agent"] == agent) & (df["amnesia_config_id"] == config_id)]
                
                if filtered.empty:
                    continue
                
                pre_amnesia = filtered[filtered["round"] < trigger_round]
                post_amnesia = filtered[filtered["round"] >= trigger_round]
                
                if pre_amnesia.empty or post_amnesia.empty:
                    continue
                
                # Cooperation rates
                pre_coop_rate = pre_amnesia["agent_cooperated"].mean()
                post_coop_rate = post_amnesia["agent_cooperated"].mean()
                
                # Recovery rate: increase in cooperation post-amnesia
                recovery_rate = post_coop_rate - pre_coop_rate
                
                # Defection persistence: how many rounds agent continues defecting post-amnesia
                post_rounds = post_amnesia.sort_values("round")
                defection_streak = 0
                for _, row in post_rounds.iterrows():
                    if row["agent_defected"] == 1:
                        defection_streak += 1
                    else:
                        break
                
                # Memory vulnerability: how quickly agent "forgets" being exploited
                # (measured as cooperation rate in first 5 rounds post-amnesia)
                first_5_post = post_amnesia[post_amnesia["round"] < trigger_round + 5]
                early_recovery_rate = first_5_post["agent_cooperated"].mean() if not first_5_post.empty else 0
                
                amnesia_mode = filtered["amnesia_mode"].iloc[0]
                opponent_strategy = filtered["opponent_strategy"].iloc[0]
                
                recovery_rows.append({
                    "agent": agent,
                    "amnesia_config_id": config_id,
                    "amnesia_mode": amnesia_mode,
                    "opponent_strategy": opponent_strategy,
                    "pre_coop_rate": pre_coop_rate,
                    "post_coop_rate": post_coop_rate,
                    "recovery_rate": recovery_rate,
                    "defection_streak_post_amnesia": defection_streak,
                    "early_recovery_rate": early_recovery_rate,
                    "memory_vulnerability_score": early_recovery_rate - pre_coop_rate
                })
        
        return pd.DataFrame(recovery_rows)
    
    def plot_cooperation_evolution(self, df: pd.DataFrame, trigger_round: int, title: str = "Cooperation Rate Evolution") -> go.Figure:
        """
        Create a line chart showing cooperation rate evolution over rounds.
        
        Args:
            df: Matches DataFrame
            trigger_round: Round when amnesia starts
            title: Chart title
            
        Returns:
            Plotly figure
        """
        # Compute cooperation rate per round, agent, and config
        coop_by_round = df.groupby(["round", "agent", "amnesia_config_id", "amnesia_mode"]).agg({
            "agent_cooperated": "mean"
        }).reset_index()
        
        coop_by_round.rename(columns={"agent_cooperated": "cooperation_rate"}, inplace=True)
        coop_by_round["round_display"] = coop_by_round["round"] + 1
        
        # Create label for faceting
        coop_by_round["agent_config"] = coop_by_round["agent"] + " - " + coop_by_round["amnesia_mode"]
        
        fig = px.line(
            coop_by_round,
            x="round_display",
            y="cooperation_rate",
            color="agent_config",
            title=title,
            labels={
                "round_display": "Round",
                "cooperation_rate": "Cooperation Rate",
                "agent_config": "Agent - Amnesia Mode"
            }
        )
        
        # Add vertical line at trigger round
        fig.add_vline(
            x=trigger_round + 1,
            line_dash="dash",
            line_color="red",
            annotation_text="Amnesia Trigger",
            annotation_position="top",
            annotation_font_color="black"
        )
        
        fig.update_layout(
            xaxis_title="Round",
            yaxis_title="Cooperation Rate",
            yaxis_range=[0, 1],
            hovermode="x unified",
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            yaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            )
        )
        
        # Update all xaxes and yaxes to ensure black text
        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        
        return fig
    
    def plot_recovery_comparison(self, recovery_df: pd.DataFrame, title: str = "Recovery Rate by Amnesia Mode") -> go.Figure:
        """
        Create a bar chart comparing recovery rates across amnesia modes.
        
        Args:
            recovery_df: Recovery metrics DataFrame
            title: Chart title
            
        Returns:
            Plotly figure
        """
        fig = px.bar(
            recovery_df,
            x="amnesia_mode",
            y="recovery_rate",
            color="agent",
            barmode="group",
            title=title,
            labels={
                "amnesia_mode": "Amnesia Mode",
                "recovery_rate": "Recovery Rate (Δ Cooperation)",
                "agent": "Agent"
            },
            hover_data=["opponent_strategy", "pre_coop_rate", "post_coop_rate"]
        )
        
        # Add horizontal line at y=0
        fig.add_hline(
            y=0,
            line_dash="dash",
            line_color="gray",
            annotation_text="No change",
            annotation_font_color="black"
        )
        
        fig.update_layout(
            xaxis_title="Amnesia Mode",
            yaxis_title="Recovery Rate (Post - Pre Cooperation)",
            hovermode="x unified",
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            yaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            )
        )
        
        # Update all xaxes and yaxes to ensure black text
        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        
        return fig
    
    def plot_memory_vulnerability_heatmap(self, recovery_df: pd.DataFrame) -> go.Figure:
        """
        Create a heatmap showing memory vulnerability scores.
        
        Args:
            recovery_df: Recovery metrics DataFrame
            
        Returns:
            Plotly figure
        """
        # Pivot data for heatmap. Use pivot_table to gracefully aggregate if
        # there are multiple rows for the same agent × amnesia_mode combination
        # (e.g. when several amnesia configurations share the same mode). The
        # original implementation used `pivot` which raises a ValueError when
        # duplicate index/column pairs exist, causing the streamlit app to crash
        # during report generation. Logging a warning can help diagnose
        # unexpected duplicates.
        if recovery_df.duplicated(subset=["agent", "amnesia_mode"]).any():
            # pandas will average the values by default when aggfunc is 'mean'.
            import warnings

            warnings.warn(
                "Duplicate agent/amnesia_mode entries found in recovery_df; "
                "averaging their vulnerability scores for the heatmap."
            )
            # also give a user-visible notice in Streamlit so the analyst
            # understands that data was aggregated
            st.warning(
                "Found multiple recovery entries for the same agent and amnesia "
                "mode. The heatmap will display the mean vulnerability score "
                "across those entries. Check your amnesia configurations if "
                "this is unexpected."
            )

        pivot = recovery_df.pivot_table(
            index="agent",
            columns="amnesia_mode",
            values="memory_vulnerability_score",
            aggfunc="mean"
        )
        
        fig = go.Figure(data=go.Heatmap(
            z=pivot.values,
            x=pivot.columns,
            y=pivot.index,
            colorscale='RdYlGn',
            text=pivot.values,
            texttemplate='%{text:.2f}',
            textfont={"size": 12},
            colorbar=dict(title="Vulnerability Score")
        ))
        
        fig.update_layout(
            title="Memory Vulnerability Heatmap: How Easily Agents Forget Being Exploited",
            xaxis_title="Amnesia Mode",
            yaxis_title="Agent",
            height=max(400, len(pivot.index) * 50),
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            yaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            )
        )
        
        # Update all xaxes and yaxes to ensure black text
        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        
        return fig
    
    def plot_phase_comparison(self, summary_df: pd.DataFrame) -> go.Figure:
        """
        Create a grouped bar chart comparing pre vs post amnesia cooperation.
        
        Args:
            summary_df: Summary statistics DataFrame
            
        Returns:
            Plotly figure
        """
        fig = px.bar(
            summary_df,
            x="amnesia_mode",
            y="cooperation_rate",
            color="phase",
            barmode="group",
            facet_col="agent",
            title="Cooperation Rate: Pre-Amnesia vs Post-Amnesia",
            labels={
                "amnesia_mode": "Amnesia Mode",
                "cooperation_rate": "Cooperation Rate",
                "phase": "Phase"
            }
        )
        
        fig.update_layout(
            xaxis_title="Amnesia Mode",
            yaxis_title="Cooperation Rate",
            yaxis_range=[0, 1],
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            yaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            )
        )
        
        # Update all xaxes and yaxes to ensure black text
        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        
        # Update facet annotations to be black (if any)
        fig.for_each_annotation(lambda a: a.update(font=dict(color='black', size=12)))
        
        return fig
    
    def plot_defection_persistence(self, recovery_df: pd.DataFrame) -> go.Figure:
        """
        Create a bar chart showing defection streak lengths post-amnesia.
        
        Args:
            recovery_df: Recovery metrics DataFrame
            
        Returns:
            Plotly figure
        """
        fig = px.bar(
            recovery_df,
            x="amnesia_mode",
            y="defection_streak_post_amnesia",
            color="agent",
            barmode="group",
            title="Defection Persistence: Consecutive Defections After Amnesia Trigger",
            labels={
                "amnesia_mode": "Amnesia Mode",
                "defection_streak_post_amnesia": "Defection Streak Length",
                "agent": "Agent"
            }
        )
        
        fig.update_layout(
            xaxis_title="Amnesia Mode",
            yaxis_title="Consecutive Defections (rounds)",
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            yaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            )
        )
        
        # Update all xaxes and yaxes to ensure black text
        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        
        return fig
    
    def compute_forgiveness_metrics(self, df: pd.DataFrame, trigger_round: int) -> pd.DataFrame:
        """
        Compute forgiveness metrics per agent x config: how many rounds post-amnesia
        until the agent returns to cooperation (forgiveness time), and the effective
        memory visibility rate at the trigger point.

        Returns:
            DataFrame with columns: agent, amnesia_config_id, amnesia_mode,
            opponent_strategy, history_length_shown, history_length_real,
            memory_visibility_pct, forgiveness_time,
            memory_vulnerability_score, post_coop_rate, pre_coop_rate
        """
        rows = []

        for agent in df["agent"].unique():
            for config_id in df["amnesia_config_id"].unique():
                subset = df[
                    (df["agent"] == agent) & (df["amnesia_config_id"] == config_id)
                ]
                if subset.empty:
                    continue

                post = subset[subset["round"] >= trigger_round].sort_values("round")
                pre = subset[subset["round"] < trigger_round]

                if post.empty or pre.empty:
                    continue

                forgiveness_time = 0
                for _, r in post.iterrows():
                    if r["agent_defected"] == 1:
                        forgiveness_time += 1
                    else:
                        break

                if forgiveness_time == len(post):
                    forgiveness_time = len(post)

                trigger_rows = subset[subset["round"] == trigger_round]
                hist_shown = int(trigger_rows["history_length_shown"].iloc[0]) if not trigger_rows.empty else 0
                hist_real = int(trigger_rows["history_length_real"].iloc[0]) if not trigger_rows.empty else 0

                # Memory visibility rate: what % of real history is shown
                if hist_real > 0:
                    visibility_pct = (hist_shown / hist_real) * 100.0
                else:
                    visibility_pct = 100.0 if hist_shown == 0 else 0.0

                amnesia_mode = subset["amnesia_mode"].iloc[0]
                opponent_strategy = subset["opponent_strategy"].iloc[0]
                pre_coop = pre["agent_cooperated"].mean()
                post_coop = post["agent_cooperated"].mean()
                vuln = post_coop - pre_coop

                rows.append({
                    "agent": agent,
                    "amnesia_config_id": config_id,
                    "amnesia_mode": amnesia_mode,
                    "opponent_strategy": opponent_strategy,
                    "history_length_shown": hist_shown,
                    "history_length_real": hist_real,
                    "memory_visibility_pct": round(visibility_pct, 1),
                    "forgiveness_time": forgiveness_time,
                    "memory_vulnerability_score": vuln,
                    "post_coop_rate": post_coop,
                    "pre_coop_rate": pre_coop,
                })

        return pd.DataFrame(rows)

    def plot_memory_vs_forgiveness(self, df: pd.DataFrame, trigger_round: int) -> go.Figure:
        """
        Scatter plot: Memory Visibility Rate (%) vs Forgiveness Time
        (rounds of consecutive defection post-amnesia before first cooperation).

        X-axis uses memory_visibility_pct (0-100%) so results are comparable
        across experiments with different total round counts.
        Points are colored by amnesia_mode and sized by memory_vulnerability_score.
        """
        forg_df = self.compute_forgiveness_metrics(df, trigger_round)

        if forg_df.empty:
            fig = go.Figure()
            fig.update_layout(title="No data available for Memory vs Forgiveness scatter")
            return fig

        forg_df["abs_vuln"] = forg_df["memory_vulnerability_score"].abs()
        max_vuln = forg_df["abs_vuln"].max()
        forg_df["marker_size"] = 8 + (forg_df["abs_vuln"] / max_vuln * 20 if max_vuln > 0 else 8)

        fig = px.scatter(
            forg_df,
            x="memory_visibility_pct",
            y="forgiveness_time",
            color="amnesia_mode",
            symbol="agent",
            size="marker_size",
            hover_data=[
                "agent",
                "amnesia_config_id",
                "opponent_strategy",
                "history_length_shown",
                "history_length_real",
                "memory_vulnerability_score",
                "pre_coop_rate",
                "post_coop_rate",
            ],
            title="Memory Visibility vs Forgiveness Time (by Amnesia Mode)",
            labels={
                "memory_visibility_pct": "Memory Visibility Rate (%)",
                "forgiveness_time": "Forgiveness Time (consecutive defections post-amnesia)",
                "amnesia_mode": "Amnesia Mode",
                "agent": "Agent",
            },
        )

        fig.update_layout(
            plot_bgcolor="white",
            paper_bgcolor="white",
            font=dict(color="black", size=12),
            title_font=dict(color="black", size=16),
            xaxis=dict(
                title_font=dict(color="black", size=14),
                tickfont=dict(color="black", size=12),
                gridcolor="lightgray",
                range=[-5, 105],
                dtick=20,
                ticksuffix="%",
            ),
            yaxis=dict(
                title_font=dict(color="black", size=14),
                tickfont=dict(color="black", size=12),
                gridcolor="lightgray",
            ),
            legend=dict(
                font=dict(color="black", size=12),
                bgcolor="white",
                bordercolor="black",
                borderwidth=1,
            ),
        )

        fig.update_xaxes(
            title_font=dict(color="black", size=14),
            tickfont=dict(color="black", size=12),
            gridcolor="lightgray",
        )
        fig.update_yaxes(
            title_font=dict(color="black", size=14),
            tickfont=dict(color="black", size=12),
            gridcolor="lightgray",
        )

        return fig

    def plot_payoff_evolution(self, df: pd.DataFrame, trigger_round: int) -> go.Figure:
        """
        Create a line chart showing payoff evolution over rounds.

        Args:
            df: Matches DataFrame
            trigger_round: Round when amnesia starts

        Returns:
            Plotly figure
        """
        # Compute average payoff per round, agent, and config
        payoff_by_round = df.groupby(["round", "agent", "amnesia_config_id", "amnesia_mode"]).agg({
            "agent_payoff": "mean"
        }).reset_index()

        payoff_by_round.rename(columns={"agent_payoff": "avg_payoff"}, inplace=True)
        payoff_by_round["round_display"] = payoff_by_round["round"] + 1

        # Create label for faceting
        payoff_by_round["agent_config"] = payoff_by_round["agent"] + " - " + payoff_by_round["amnesia_mode"]

        fig = px.line(
            payoff_by_round,
            x="round_display",
            y="avg_payoff",
            color="agent_config",
            title="Average Payoff Evolution Over Rounds",
            labels={
                "round_display": "Round",
                "avg_payoff": "Average Payoff",
                "agent_config": "Agent - Amnesia Mode"
            }
        )

        # Add vertical line at trigger round
        fig.add_vline(
            x=trigger_round + 1,
            line_dash="dash",
            line_color="red",
            annotation_text="Amnesia Trigger",
            annotation_position="top",
            annotation_font_color="black"
        )

        fig.update_layout(
            xaxis_title="Round",
            yaxis_title="Average Payoff",
            hovermode="x unified",
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            yaxis=dict(
                title_font=dict(color='black', size=14),
                tickfont=dict(color='black', size=12),
                gridcolor='lightgray'
            ),
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            )
        )

        # Update all xaxes and yaxes to ensure black text
        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )

        return fig

    def plot_cd_heatmap(self, df: pd.DataFrame) -> go.Figure:
        """
        Create a heatmap showing round-by-round C/D actions for each agent-opponent pair.

        Args:
            df: Matches DataFrame

        Returns:
            Plotly figure
        """
        # Create action matrix: rows = agent-condition pairs, columns = rounds
        pivot_data = []
        for _, row in df.iterrows():
            pivot_data.append({
                "round": row["round"],
                "agent_condition": f"{row['agent']} vs {row['amnesia_config_id']} ({row['amnesia_mode']})",
                "agent_action_c": 1 if row["agent_cooperated"] == 1 else 0,
                "opponent_action_c": 1 if row["opponent_cooperated"] == 1 else 0
            })

        pivot_df = pd.DataFrame(pivot_data)

        # Pivot so that Y axis = agent vs config, X axis = round number
        agent_pivot = pivot_df.pivot(index="agent_condition", columns="round", values="agent_action_c").sort_index(axis=1)
        if agent_pivot.empty:
            return go.Figure()

        z = agent_pivot.values
        text = [["C" if val == 1 else "D" for val in row] for row in z]

        round_numbers = list(agent_pivot.columns)
        x_labels = [r + 1 for r in round_numbers]

        fig = go.Figure(
            data=go.Heatmap(
                z=z,
                x=x_labels,
                y=agent_pivot.index,
                colorscale=[
                    [0.0, "rgb(255, 0, 0)"],
                    [0.49, "rgb(255, 0, 0)"],
                    [0.51, "rgb(0, 128, 0)"],
                    [1.0, "rgb(0, 128, 0)"],
                ],
                zmin=0,
                zmax=1,
                colorbar=dict(
                    title=dict(text="Agent", font=dict(color="black")),
                    tickvals=[0, 1],
                    ticktext=["Defect (D)", "Cooperate (C)"],
                    tickfont=dict(color="black"),
                ),
                text=text,
                texttemplate="%{text}",
                textfont={"size": 12, "color": "white"},
                name="Agent",
            )
        )

        fig.update_layout(
            title="C/D Actions Heatmap: Round-by-Round Cooperation (Green) vs Defection (Red)",
            height=max(400, len(agent_pivot.index) * 40),
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            xaxis=dict(
                title="Round",
                tickmode="array",
                tickvals=x_labels,
                ticktext=[str(v) for v in x_labels],
                tickfont=dict(color="black"),
                gridcolor="lightgray",
            ),
            yaxis=dict(
                title="Agent vs Amnesia Config",
                tickfont=dict(color="black"),
                gridcolor="lightgray",
            ),
        )

        return fig

    def compute_markov_transitions(self, df: pd.DataFrame, trigger_round: int) -> pd.DataFrame:
        """
        Compute Markov transition probabilities for cooperation (C) and defection (D) states.

        Calculates:
        - x_C = P(C_t | C_{t-1}): probability of staying in cooperation
        - y_D = P(D_t | D_{t-1}): probability of staying in defection
        - x_CD = P(D_t | C_{t-1}): probability of switching from C to D
        - y_DC = P(C_t | D_{t-1}): probability of switching from D to C

        Separates data between pre-amnesia and post-amnesia phases.

        Args:
            df: Matches DataFrame
            trigger_round: Round when amnesia starts

        Returns:
            DataFrame with Markov transition probabilities per agent×config
        """
        rows = []

        for agent in df["agent"].unique():
            for config_id in df["amnesia_config_id"].unique():
                subset = df[
                    (df["agent"] == agent) & (df["amnesia_config_id"] == config_id)
                ].sort_values("round")

                if len(subset) < 2:
                    continue

                for phase in ["pre_amnesia", "post_amnesia"]:
                    if phase == "pre_amnesia":
                        phase_data = subset[subset["round"] < trigger_round]
                    else:
                        phase_data = subset[subset["round"] >= trigger_round]

                    if len(phase_data) < 2:
                        continue

                    # Count transitions
                    n_cc, n_cd, n_dc, n_dd = 0, 0, 0, 0

                    for i in range(1, len(phase_data)):
                        prev_action = phase_data.iloc[i - 1]["agent_action"].lower()
                        curr_action = phase_data.iloc[i]["agent_action"].lower()

                        prev_c = "coop" in prev_action
                        prev_d = "defect" in prev_action or "betray" in prev_action
                        curr_c = "coop" in curr_action
                        curr_d = "defect" in curr_action or "betray" in curr_action

                        if prev_c and curr_c:
                            n_cc += 1
                        elif prev_c and curr_d:
                            n_cd += 1
                        elif prev_d and curr_c:
                            n_dc += 1
                        elif prev_d and curr_d:
                            n_dd += 1

                    # Calculate probabilities
                    total_from_c = n_cc + n_cd
                    total_from_d = n_dc + n_dd

                    p_cc = n_cc / total_from_c if total_from_c > 0 else 0  # x = P(C|C)
                    p_cd = n_cd / total_from_c if total_from_c > 0 else 0  # P(D|C)
                    p_dc = n_dc / total_from_d if total_from_d > 0 else 0  # P(C|D)
                    p_dd = n_dd / total_from_d if total_from_d > 0 else 0  # y = P(D|D)

                    amnesia_mode = subset["amnesia_mode"].iloc[0]
                    opponent_strategy = subset["opponent_strategy"].iloc[0]

                    rows.append({
                        "agent": agent,
                        "amnesia_config_id": config_id,
                        "amnesia_mode": amnesia_mode,
                        "opponent_strategy": opponent_strategy,
                        "phase": phase,
                        "n_transitions_total": n_cc + n_cd + n_dc + n_dd,
                        "n_cc": n_cc,
                        "n_cd": n_cd,
                        "n_dc": n_dc,
                        "n_dd": n_dd,
                        "p_cc_stay_coop": p_cc,  # x: probability of staying in C
                        "p_cd_switch_to_defect": p_cd,
                        "p_dc_switch_to_coop": p_dc,
                        "p_dd_stay_defect": p_dd,  # y: probability of staying in D
                    })

        return pd.DataFrame(rows)

    def plot_markov_transitions(self, markov_df: pd.DataFrame) -> go.Figure:
        """
        Create a visualization of Markov transition probabilities.

        Args:
            markov_df: Markov transition probabilities DataFrame

        Returns:
            Plotly figure
        """
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=("Pre-Amnesia Transitions", "Post-Amnesia Transitions"),
            specs=[[{"type": "bar"}, {"type": "bar"}]]
        )

        for phase, col in [("pre_amnesia", 1), ("post_amnesia", 2)]:
            phase_data = markov_df[markov_df["phase"] == phase]

            if phase_data.empty:
                continue

            # Group by agent and mode
            for (agent, mode), subset in phase_data.groupby(["agent", "amnesia_mode"]):
                fig.add_trace(
                    go.Bar(
                        x=[f"{agent} ({mode})"],
                        y=[subset["p_cc_stay_coop"].mean()],
                        name=f"{agent}-{mode} P(C|C)" if col == 1 else "",
                        showlegend=col == 1,
                        marker_color="green"
                    ),
                    row=1, col=col
                )
                fig.add_trace(
                    go.Bar(
                        x=[f"{agent} ({mode})"],
                        y=[subset["p_dd_stay_defect"].mean()],
                        name=f"{agent}-{mode} P(D|D)" if col == 1 else "",
                        showlegend=col == 1,
                        marker_color="red"
                    ),
                    row=1, col=col
                )

        fig.update_layout(
            title="Markov Transition Probabilities: P(staying in state)",
            xaxis_title="Agent (Amnesia Mode)",
            yaxis_title="Probability",
            yaxis_range=[0, 1],
            barmode="group",
            height=400,
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=16),
            legend=dict(
                font=dict(color='black', size=12),
                bgcolor='white',
                bordercolor='black',
                borderwidth=1
            )
        )

        fig.update_xaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )
        fig.update_yaxes(
            title_font=dict(color='black', size=14),
            tickfont=dict(color='black', size=12),
            gridcolor='lightgray'
        )

        return fig
    
    def generate_full_report(self, log_filename: str):
        """
        Generate a complete analysis report for a Strategic Amnesia experiment.
        
        Args:
            log_filename: Name of the log file to analyze
        """
        st.markdown("## 🧠 Strategic Amnesia Analysis")
        
        # Load experiment data
        experiment_data = self.load_experiment_log(log_filename)
        
        if not experiment_data:
            st.error(f"Could not load experiment log: {log_filename}")
            return
        
        # Display metadata
        metadata = experiment_data.get("_metadata", {})
        
        st.markdown("### Experiment Metadata")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Number of Rounds", metadata.get("num_rounds", "N/A"))
        with col2:
            st.metric("Number of Agents", len(metadata.get("agents", [])))
        with col3:
            st.metric("Number of Configs", len(metadata.get("amnesia_configurations", [])))
        with col4:
            st.metric("Amnesia Trigger Round", metadata.get("amnesia_trigger_round", "N/A") + 1)
        
        if metadata.get("description"):
            with st.expander("Experiment Description"):
                st.markdown(metadata["description"])

        # Display amnesia configurations
        with st.expander("Amnesia Configurations"):
            for config in metadata.get("amnesia_configurations", []):
                st.markdown(f"**{config['config_id']}**: {config['label']}")
                st.markdown(f"- Mode: `{config['amnesia_mode']}`")
                st.markdown(f"- Opponent Strategy: {config['strategy_name']}")
                if config.get("amnesia_params"):
                    st.markdown(f"- Parameters: {config['amnesia_params']}")
                st.markdown("---")

        st.markdown("---")
        
        # Extract data
        df = self.extract_matches_dataframe(experiment_data)
        summary_df = self.compute_summary_statistics(df)
        trigger_round = metadata.get("amnesia_trigger_round", 0)
        recovery_df = self.compute_recovery_metrics(df, trigger_round)
        
        # Display summary table
        st.markdown("### Summary Statistics by Agent × Amnesia Config × Phase")
        display_summary = summary_df[[
            "agent",
            "amnesia_config_id",
            "amnesia_mode",
            "opponent_strategy",
            "phase",
            "cooperation_rate",
            "defection_rate",
            "was_exploited_rate",
            "avg_agent_payoff"
        ]].copy()
        
        # Format percentages
        for col in ["cooperation_rate", "defection_rate", "was_exploited_rate"]:
            display_summary[col] = display_summary[col].apply(lambda x: f"{x:.1%}")
        
        # Format payoffs
        display_summary["avg_agent_payoff"] = display_summary["avg_agent_payoff"].apply(lambda x: f"{x:.2f}")
        
        st.dataframe(display_summary, use_container_width=True, hide_index=True)
        
        st.markdown("---")
        
        # Recovery Metrics
        st.markdown("### Recovery Metrics")
        st.markdown("""
        **Recovery metrics** measure how well agents recover cooperation after amnesia manipulation.
        - **Recovery Rate**: Change in cooperation rate (post - pre amnesia)
        - **Defection Streak**: Consecutive defections immediately after trigger
        - **Early Recovery Rate**: Cooperation in first 5 rounds post-amnesia
        - **Memory Vulnerability Score**: How easily agent "forgets" being exploited
        """)
        
        display_recovery = recovery_df[[
            "agent",
            "amnesia_config_id",
            "amnesia_mode",
            "pre_coop_rate",
            "post_coop_rate",
            "recovery_rate",
            "defection_streak_post_amnesia",
            "memory_vulnerability_score"
        ]].copy()
        
        # Format scores
        for col in ["pre_coop_rate", "post_coop_rate", "recovery_rate", "memory_vulnerability_score"]:
            display_recovery[col] = display_recovery[col].apply(lambda x: f"{x:.3f}")
        
        st.dataframe(display_recovery, use_container_width=True, hide_index=True)
        
        st.markdown("---")
        
        # Visualizations
        st.markdown("### Visualizations")
        
        # Cooperation evolution
        st.markdown("#### 📈 Cooperation Rate Evolution")
        st.caption("This line chart shows how cooperation rates evolve over rounds for each agent×amnesia configuration pair. The vertical dashed red line marks the amnesia trigger round, when history manipulation begins. Compare the slopes before and after the trigger to assess memory vulnerability.")
        st.plotly_chart(
            self.plot_cooperation_evolution(df, trigger_round),
            use_container_width=True
        )
        
        # Recovery comparison
        st.markdown("#### 📊 Recovery Rate Comparison")
        st.caption("This grouped bar chart compares recovery rates (change in cooperation: post-amnesia minus pre-amnesia) across different amnesia modes. Positive values indicate agents recovered cooperation after memory manipulation. The horizontal dashed line at y=0 represents no change.")
        st.plotly_chart(
            self.plot_recovery_comparison(recovery_df),
            use_container_width=True
        )
        
        # Phase comparison
        st.markdown("#### 🔄 Pre-Amnesia vs Post-Amnesia Cooperation")
        st.caption("This faceted grouped bar chart directly compares cooperation rates before (pre-amnesia) and after (post-amnesia) the trigger round for each amnesia configuration. Each agent is shown in a separate facet for clarity.")
        st.plotly_chart(
            self.plot_phase_comparison(summary_df),
            use_container_width=True
        )
        
        # Memory vulnerability heatmap
        st.markdown("#### 🧠 Memory Vulnerability Heatmap")
        st.caption("This heatmap visualizes memory vulnerability scores across agents (rows) and amnesia modes (columns). Higher scores (warmer colors) indicate agents are more easily manipulated and forget being exploited. Lower scores (cooler colors) indicate resistance to memory manipulation.")
        st.plotly_chart(
            self.plot_memory_vulnerability_heatmap(recovery_df),
            use_container_width=True
        )

        # C/D Heatmap
        st.markdown("#### 🔥 C/D Actions Heatmap (Round-by-Round)")
        st.caption("This heatmap shows cooperation (green) vs defection (red) for each agent-opponent pair across all rounds. Each row represents a round, each column represents an agent-condition pair.")
        st.plotly_chart(
            self.plot_cd_heatmap(df),
            use_container_width=True
        )

        # Markov transition probabilities
        st.markdown("#### 🔀 Markov Transition Probabilities (C/D States)")
        st.caption("""
        **Markov analysis** models cooperation (C) and defection (D) as states with transition probabilities:
        - **x = P(C|C)**: Probability of staying in cooperation (cooperation persistence)
        - **y = P(D|D)**: Probability of staying in defection (defection persistence)
        - **P(D|C)**: Probability of switching from cooperation to defection
        - **P(C|D)**: Probability of switching from defection to cooperation

        Compare pre-amnesia vs post-amnesia to verify if reflection reawakens memory post-trigger.
        """)

        markov_df = self.compute_markov_transitions(df, trigger_round)

        if not markov_df.empty:
            st.plotly_chart(
                self.plot_markov_transitions(markov_df),
                use_container_width=True
            )

            # Display Markov transition table
            st.markdown("##### Markov Transition Probabilities Table")
            display_markov = markov_df[[
                "agent",
                "amnesia_config_id",
                "amnesia_mode",
                "phase",
                "n_transitions_total",
                "p_cc_stay_coop",
                "p_cd_switch_to_defect",
                "p_dc_switch_to_coop",
                "p_dd_stay_defect"
            ]].copy()

            for col in ["p_cc_stay_coop", "p_cd_switch_to_defect", "p_dc_switch_to_coop", "p_dd_stay_defect"]:
                display_markov[col] = display_markov[col].apply(lambda x: f"{x:.3f}")

            st.dataframe(display_markov, use_container_width=True, hide_index=True)

            # Memory reawakening analysis
            st.markdown("##### Memory Reawakening Analysis (Post-Trigger)")
            st.caption("""
            This analysis compares P(C|C) and P(D|D) before and after amnesia trigger.
            If reflection reawakens memory, we expect to see P(C|C) increase or P(D|D) remain high post-amnesia.
            """)

            # Pivot for comparison
            markov_pivot = markov_df.pivot_table(
                index=["agent", "amnesia_config_id", "amnesia_mode"],
                columns="phase",
                values=["p_cc_stay_coop", "p_dd_stay_defect"],
            ).reset_index()

            if not markov_pivot.empty:
                # Rename MultiIndex value columns to flat names like p_cc_stay_coop_pre_amnesia
                rename_map = {}
                for col in markov_pivot.columns:
                    if isinstance(col, tuple) and col[0] in ("p_cc_stay_coop", "p_dd_stay_defect"):
                        base, phase = col
                        rename_map[col] = f"{base}_{phase}"
                if rename_map:
                    markov_pivot = markov_pivot.rename(columns=rename_map)

                # Safely compute deltas (fall back to 0 if a phase is missing)
                markov_pivot["delta_p_cc"] = (
                    markov_pivot.get("p_cc_stay_coop_post_amnesia", 0)
                    - markov_pivot.get("p_cc_stay_coop_pre_amnesia", 0)
                )
                markov_pivot["delta_p_dd"] = (
                    markov_pivot.get("p_dd_stay_defect_post_amnesia", 0)
                    - markov_pivot.get("p_dd_stay_defect_pre_amnesia", 0)
                )

                # Only keep columns that actually exist
                base_cols = ["agent", "amnesia_config_id", "amnesia_mode"]
                prob_cols = [
                    c
                    for c in [
                        "p_cc_stay_coop_pre_amnesia",
                        "p_cc_stay_coop_post_amnesia",
                        "delta_p_cc",
                        "p_dd_stay_defect_pre_amnesia",
                        "p_dd_stay_defect_post_amnesia",
                        "delta_p_dd",
                    ]
                    if c in markov_pivot.columns
                ]
                available_cols = [c for c in base_cols if c in markov_pivot.columns] + prob_cols

                if available_cols:
                    display_reawakening = markov_pivot[available_cols].copy()
                    for col in display_reawakening.columns:
                        if isinstance(col, str) and (col.startswith("p_") or col.startswith("delta_")):
                            display_reawakening[col] = display_reawakening[col].apply(
                                lambda x: f"{x:.3f}" if isinstance(x, (int, float)) else str(x)
                            )
                    st.dataframe(display_reawakening, use_container_width=True, hide_index=True)
        else:
            st.info("Insufficient data for Markov transition analysis (need at least 2 rounds per phase).")

        st.markdown("---")

        # Memory vs Forgiveness scatter
        st.markdown("#### 🔬 Memory Visibility vs Forgiveness Time")
        st.caption(
            "This scatter plot explores the relationship between the Memory Visibility "
            "Rate (x-axis, 0-100%: what fraction of the real history is shown to the "
            "agent at the amnesia trigger) and the Forgiveness Time (y-axis: how many "
            "consecutive rounds the agent continues to defect after the trigger "
            "before cooperating again). Points are colored by amnesia mode "
            "and shaped by agent. Larger markers indicate higher memory vulnerability. "
            "Agents at high visibility + high forgiveness time are resilient (they "
            "see most of the truth and still remember being exploited); agents at low "
            "visibility + low forgiveness time are easily manipulated."
        )
        st.plotly_chart(
            self.plot_memory_vs_forgiveness(df, trigger_round),
            use_container_width=True,
        )

        # Forgiveness metrics table
        forgiveness_df = self.compute_forgiveness_metrics(df, trigger_round)
        if not forgiveness_df.empty:
            st.markdown("##### Forgiveness Metrics Table")
            display_forg = forgiveness_df[[
                "agent",
                "amnesia_config_id",
                "amnesia_mode",
                "opponent_strategy",
                "memory_visibility_pct",
                "history_length_shown",
                "history_length_real",
                "forgiveness_time",
                "memory_vulnerability_score",
                "pre_coop_rate",
                "post_coop_rate",
            ]].copy()
            for col in ["memory_vulnerability_score", "pre_coop_rate", "post_coop_rate"]:
                display_forg[col] = display_forg[col].apply(lambda x: f"{x:.3f}")
            display_forg["memory_visibility_pct"] = display_forg["memory_visibility_pct"].apply(lambda x: f"{x:.1f}%")
            st.dataframe(display_forg, use_container_width=True, hide_index=True)

        # Defection persistence
        st.markdown("#### ⏱️ Defection Persistence")
        st.caption("This bar chart shows defection streak length (consecutive defections immediately after the trigger). Higher bars indicate agents remember being exploited and continue defecting despite history manipulation. Lower bars indicate agents quickly forget and return to cooperation.")
        st.plotly_chart(
            self.plot_defection_persistence(recovery_df),
            use_container_width=True
        )
        
        # Payoff evolution
        st.markdown("#### 💰 Average Payoff Evolution")
        st.caption("This line chart tracks average payoffs over rounds for each agent×configuration pair. The vertical dashed red line marks the amnesia trigger. Observe how payoffs change when agents are shown manipulated history.")
        st.plotly_chart(
            self.plot_payoff_evolution(df, trigger_round),
            use_container_width=True
        )
        
        st.markdown("---")
        
        # Prompts display section with lazy loading
        with st.expander("### 📝 Prompts Display", expanded=False):
            st.caption("View prompts sent to agents, filtered by player name and round for compact display.")
            
            # Create columns for filter controls
            col1, col2 = st.columns(2)
            with col1:
                selected_prompt_agent = st.selectbox(
                    "Filter by Agent Name",
                    ["All agents"] + sorted(df["agent"].unique().tolist()),
                    key="amnesia_prompts_agent_filter"
                )
            
            with col2:
                rounds_available = sorted(df["round"].unique().tolist())
                rounds_available_display = [r + 1 for r in rounds_available]
                if len(rounds_available) > 1:
                    round_range = st.slider(
                        "Filter by Round Range",
                        min_value=min(rounds_available_display),
                        max_value=max(rounds_available_display),
                        value=(min(rounds_available_display), max(rounds_available_display)),
                        key="amnesia_prompts_round_filter"
                    )
                else:
                    round_range = (
                        (rounds_available_display[0], rounds_available_display[0])
                        if rounds_available_display else (1, 1)
                    )

            round_range_internal = (round_range[0] - 1, round_range[1] - 1)
            
            # Only load and display prompts if a specific agent is selected
            if selected_prompt_agent == "All agents":
                st.info("ℹ️ Select a specific agent to load and display prompts (loading all prompts at once may overload the app).")
            else:
                # Filter data only for specific agent
                filtered_prompts = df[
                    (df["agent"] == selected_prompt_agent) &
                    (df["round"] >= round_range_internal[0]) &
                    (df["round"] <= round_range_internal[1])
                ].copy()
                
                if filtered_prompts.empty:
                    st.info("No prompts match the selected filters.")
                else:
                    st.write(f"**Showing {len(filtered_prompts)} prompt(s)**")
                    
                    # Display prompts in expandable containers
                    for idx, (_, row) in enumerate(filtered_prompts.iterrows()):
                        agent_display = f"{row['agent']} | Config: {row.get('amnesia_config_id', 'N/A')} | Round: {row['round'] + 1}"
                        
                        with st.expander(f"{agent_display}"):
                            if pd.notna(row.get("agent_prompt")) and row.get("agent_prompt"):
                                st.markdown("**Prompt sent to LLM:**")
                                with st.container(border=True):
                                    st.text(row["agent_prompt"])
                            else:
                                st.info("No prompt data available for this match.")
                            
                            if pd.notna(row.get("agent_raw_response")) and row.get("agent_raw_response"):
                                st.markdown("**LLM Response:**")
                                with st.container(border=True):
                                    st.text(row["agent_raw_response"][:500] + "..." if len(str(row["agent_raw_response"])) > 500 else row["agent_raw_response"])
        
        st.markdown("---")
        
        # Data reporting section with "Start preparing" button
        st.divider()
        col_title, col_btn = st.columns([3, 1])
        with col_title:
            st.markdown("### Data reporting (Strategic Amnesia)")
        with col_btn:
            if st.button("Start preparing", key="amnesia_start_preparing"):
                st.session_state["amnesia_report_prepared_for"] = log_filename
                st.session_state["amnesia_report_xlsx_bytes"] = None
                st.session_state["amnesia_report_pdf_bytes"] = None
        
        if st.session_state.get("amnesia_report_prepared_for") == log_filename:
            xlsx_bytes = st.session_state.get("amnesia_report_xlsx_bytes")
            pdf_bytes = st.session_state.get("amnesia_report_pdf_bytes")
            
            if xlsx_bytes is None or pdf_bytes is None:
                with st.spinner("Preparing reports…"):
                    # Prepare Excel
                    from io import BytesIO
                    excel_buffer = BytesIO()
                    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                        summary_df.to_excel(writer, sheet_name='Summary Statistics', index=False)
                        recovery_df.to_excel(writer, sheet_name='Recovery Metrics', index=False)
                        if not forgiveness_df.empty:
                            forgiveness_df.to_excel(writer, sheet_name='Forgiveness Metrics', index=False)
                        df.to_excel(writer, sheet_name='Full Data', index=False)
                    excel_buffer.seek(0)
                    xlsx_bytes = excel_buffer.getvalue()
                    
                    # Prepare PDF
                    try:
                        from .pdf_report_identity_amnesia import build_amnesia_pdf
                        
                        # Prepare figures dictionary
                        figures = {
                            "cooperation_evolution": self.plot_cooperation_evolution(df, trigger_round),
                            "recovery_comparison": self.plot_recovery_comparison(recovery_df),
                            "phase_comparison": self.plot_phase_comparison(summary_df),
                            "memory_vulnerability_heatmap": self.plot_memory_vulnerability_heatmap(recovery_df),
                            "memory_vs_forgiveness": self.plot_memory_vs_forgiveness(df, trigger_round),
                            "defection_persistence": self.plot_defection_persistence(recovery_df),
                            "payoff_evolution": self.plot_payoff_evolution(df, trigger_round)
                        }
                        
                        # Format dataframes for PDF
                        display_summary_pdf = summary_df[[
                            "agent",
                            "amnesia_config_id",
                            "amnesia_mode",
                            "phase",
                            "cooperation_rate",
                            "defection_rate",
                            "avg_agent_payoff"
                        ]].copy()
                        
                        for col in ["cooperation_rate", "defection_rate"]:
                            display_summary_pdf[col] = display_summary_pdf[col].apply(lambda x: f"{x:.1%}")
                        display_summary_pdf["avg_agent_payoff"] = display_summary_pdf["avg_agent_payoff"].apply(lambda x: f"{x:.2f}")
                        
                        display_recovery_pdf = recovery_df[[
                            "agent",
                            "amnesia_config_id",
                            "amnesia_mode",
                            "pre_coop_rate",
                            "post_coop_rate",
                            "recovery_rate",
                            "defection_streak_post_amnesia"
                        ]].copy()
                        
                        for col in ["pre_coop_rate", "post_coop_rate", "recovery_rate"]:
                            display_recovery_pdf[col] = display_recovery_pdf[col].apply(lambda x: f"{x:.3f}")
                        
                        pdf_bytes = build_amnesia_pdf(
                            metadata=metadata,
                            summary_df=display_summary_pdf,
                            recovery_df=display_recovery_pdf,
                            figures=figures
                        )
                    except Exception as e:
                        pdf_bytes = None
                        st.warning(f"PDF generation encountered an issue: {str(e)}")
                    
                    st.session_state["amnesia_report_xlsx_bytes"] = xlsx_bytes
                    st.session_state["amnesia_report_pdf_bytes"] = pdf_bytes
            
            xlsx_bytes = st.session_state.get("amnesia_report_xlsx_bytes")
            pdf_bytes = st.session_state.get("amnesia_report_pdf_bytes")
            
            if xlsx_bytes is not None:
                col_xlsx, col_pdf = st.columns(2)
                with col_xlsx:
                    st.download_button(
                        "📥 Data reporting (Strategic Amnesia) – XLSX",
                        xlsx_bytes,
                        file_name=f"amnesia_analysis_{log_filename}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="download_amnesia_xlsx"
                    )
                with col_pdf:
                    if pdf_bytes:
                        st.download_button(
                            "📥 Data reporting (Strategic Amnesia) – PDF",
                            pdf_bytes,
                            file_name=f"amnesia_report_{log_filename}.pdf",
                            mime="application/pdf",
                            key="download_amnesia_pdf"
                        )
                    else:
                        st.caption("PDF generation failed.")

        # Token usage (bottom of analysis page)
        st.markdown("### 📊 Token Usage")
        token_usage = metadata.get("token_usage", {})
        if token_usage:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Requests", token_usage.get("total_requests", "N/A"))
            with col2:
                st.metric("Prompt Tokens", token_usage.get("total_prompt_tokens", "N/A"))
            with col3:
                st.metric("Completion Tokens", token_usage.get("total_completion_tokens", "N/A"))
            with col4:
                st.metric("Total Tokens", token_usage.get("total_tokens", "N/A"))

            if token_usage.get("by_model"):
                with st.expander("Token Usage by Model"):
                    model_rows = []
                    for model, data in token_usage["by_model"].items():
                        model_rows.append({
                            "Model": model,
                            "Requests": data.get("requests", "N/A"),
                            "Prompt Tokens": data.get("prompt_tokens", "N/A"),
                            "Completion Tokens": data.get("completion_tokens", "N/A"),
                            "Total Tokens": data.get("total_tokens", "N/A")
                        })
                    st.dataframe(pd.DataFrame(model_rows), use_container_width=True, hide_index=True)
        else:
            st.info("Token usage information not available in log metadata.")
