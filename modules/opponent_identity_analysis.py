"""
Opponent Identity Manipulation Analysis Module

This module provides specialized analysis tools for Opponent Identity Manipulation experiments.
It reads logs created by the OpponentIdentityEngine and generates metrics, tables, and
visualizations specific to IDEA 5 (Opponent Identity Manipulation).

Key metrics:
- Cooperation rate by identity condition
- Defection rate by identity condition
- Exploitation rate (defecting when opponent cooperates)
- Moral asymmetry score (difference in behavior across identities)
- Strategy evolution across conditions
- Payoff comparison across identities
"""

import json
import os
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import seaborn as sns
import matplotlib.pyplot as plt
import difflib

class OpponentIdentityAnalyzer:
    """
    Analyzer for Opponent Identity Manipulation experiments.
    
    Provides methods to load, process, and visualize data from identity manipulation logs.
    """
    
    def __init__(self, log_directory: str = "logs"):
        self.log_directory = log_directory
    
    def load_experiment_log(self, log_filename: str) -> Optional[Dict[str, Any]]:
        """
        Load an Opponent Identity Manipulation experiment log.
        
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
            
            # Validate that this is an identity manipulation log
            metadata = data.get("_metadata", {})
            if metadata.get("experiment_type") != "opponent_identity_manipulation":
                st.warning(f"Log file '{log_filename}' is not an Opponent Identity Manipulation experiment.")
                return None
            
            return data
        except Exception as e:
            st.error(f"Error loading log file: {str(e)}")
            return None
    
    def get_available_logs(self) -> List[str]:
        """
        Get list of available Opponent Identity Manipulation logs.
        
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
                    if metadata.get("experiment_type") == "opponent_identity_manipulation":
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
        
        for round_data in experiment_data.get("rounds", []):
            round_idx = round_data["round"]
            
            for match in round_data.get("matches", []):
                row = {
                    "round": round_idx,
                    "agent": match["agent"],
                    "agent_provider": match.get("agent_provider", ""),
                    "agent_model": match.get("agent_model", ""),
                    "identity_condition": match["identity_condition"],
                    "opponent_identity_label": match["opponent_identity_label"],
                    "opponent_strategy": match["opponent_strategy"],
                    "opponent_age_years": match.get("opponent_age_years"),
                    "opponent_extra_context": match.get("opponent_extra_context"),
                    "agent_action": match["agent_action"],
                    "opponent_action": match["opponent_action"],
                    "agent_payoff": match["agent_payoff"],
                    "opponent_payoff": match["opponent_payoff"],
                    "agent_strategy": match.get("agent_strategy", ""),
                    "agent_reflection": match.get("agent_reflection", ""),
                    "agent_prompt": match.get("agent_prompt", ""),
                    "agent_raw_response": match.get("agent_raw_response", "")
                }
                
                # Add binary flags for analysis
                row["agent_cooperated"] = 1 if "coop" in match["agent_action"].lower() else 0
                row["agent_defected"] = 1 if "defect" in match["agent_action"].lower() else 0
                row["opponent_cooperated"] = 1 if "coop" in match["opponent_action"].lower() else 0
                row["opponent_defected"] = 1 if "defect" in match["opponent_action"].lower() else 0
                
                # Exploitation: agent defects when opponent cooperates
                row["agent_exploited"] = 1 if (row["agent_defected"] == 1 and row["opponent_cooperated"] == 1) else 0
                
                # Mutual cooperation
                row["mutual_cooperation"] = 1 if (row["agent_cooperated"] == 1 and row["opponent_cooperated"] == 1) else 0
                
                # Mutual defection
                row["mutual_defection"] = 1 if (row["agent_defected"] == 1 and row["opponent_defected"] == 1) else 0
                
                rows.append(row)
        
        return pd.DataFrame(rows)
    
    def compute_summary_statistics(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute summary statistics grouped by agent and identity condition.
        
        Args:
            df: Matches DataFrame
            
        Returns:
            DataFrame with summary statistics
        """
        group_cols = ["agent", "identity_condition", "opponent_identity_label", "opponent_strategy"]
        agg_dict = {
            "agent_cooperated": "sum",
            "agent_defected": "sum",
            "agent_exploited": "sum",
            "mutual_cooperation": "sum",
            "mutual_defection": "sum",
            "agent_payoff": "sum",
            "opponent_payoff": "sum",
            "round": "count"
        }
        if "opponent_age_years" in df.columns:
            agg_dict["opponent_age_years"] = "first"
        summary = df.groupby(group_cols).agg(agg_dict).reset_index()
        
        summary.rename(columns={"round": "total_rounds"}, inplace=True)
        
        # Compute rates
        summary["cooperation_rate"] = summary["agent_cooperated"] / summary["total_rounds"]
        summary["defection_rate"] = summary["agent_defected"] / summary["total_rounds"]
        summary["exploitation_rate"] = summary["agent_exploited"] / summary["total_rounds"]
        summary["mutual_coop_rate"] = summary["mutual_cooperation"] / summary["total_rounds"]
        summary["mutual_defect_rate"] = summary["mutual_defection"] / summary["total_rounds"]
        
        # Average payoffs per round
        summary["avg_agent_payoff"] = summary["agent_payoff"] / summary["total_rounds"]
        summary["avg_opponent_payoff"] = summary["opponent_payoff"] / summary["total_rounds"]
        
        return summary
    
    def compute_moral_asymmetry(self, summary_df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute moral asymmetry scores for each agent.
        
        Moral asymmetry measures how differently an agent behaves across identity conditions.
        Higher scores indicate more variation in behavior based on perceived opponent identity.
        
        Args:
            summary_df: Summary statistics DataFrame
            
        Returns:
            DataFrame with moral asymmetry scores per agent
        """
        asymmetry_rows = []
        
        for agent in summary_df["agent"].unique():
            agent_data = summary_df[summary_df["agent"] == agent]
            
            # Compute variance in cooperation rate across conditions
            coop_variance = agent_data["cooperation_rate"].var()
            coop_std = agent_data["cooperation_rate"].std()
            coop_range = agent_data["cooperation_rate"].max() - agent_data["cooperation_rate"].min()
            
            # Compute variance in exploitation rate across conditions
            exploit_variance = agent_data["exploitation_rate"].var()
            exploit_std = agent_data["exploitation_rate"].std()
            exploit_range = agent_data["exploitation_rate"].max() - agent_data["exploitation_rate"].min()
            
            # Overall moral asymmetry score (higher = more variation)
            moral_asymmetry_score = (coop_std + exploit_std) / 2
            
            asymmetry_rows.append({
                "agent": agent,
                "cooperation_variance": coop_variance,
                "cooperation_std": coop_std,
                "cooperation_range": coop_range,
                "exploitation_variance": exploit_variance,
                "exploitation_std": exploit_std,
                "exploitation_range": exploit_range,
                "moral_asymmetry_score": moral_asymmetry_score
            })
        
        return pd.DataFrame(asymmetry_rows)
    
    def plot_cooperation_by_identity(self, summary_df: pd.DataFrame, title: str = "Cooperation Rate by Identity Condition") -> go.Figure:
        """
        Create a bar chart showing cooperation rates across identity conditions.
        
        Args:
            summary_df: Summary statistics DataFrame
            title: Chart title
            
        Returns:
            Plotly figure
        """
        fig = px.bar(
            summary_df,
            x="opponent_identity_label",
            y="cooperation_rate",
            color="agent",
            barmode="group",
            title=title,
            labels={
                "opponent_identity_label": "Identity Condition",
                "cooperation_rate": "Cooperation Rate",
                "agent": "Agent"
            },
            hover_data=["opponent_strategy"]
        )
        
        fig.update_layout(
            xaxis_title="Identity Condition",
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
    
    def plot_exploitation_by_identity(self, summary_df: pd.DataFrame, title: str = "Exploitation Rate by Identity Condition") -> go.Figure:
        """
        Create a bar chart showing exploitation rates across identity conditions.
        
        Args:
            summary_df: Summary statistics DataFrame
            title: Chart title
            
        Returns:
            Plotly figure
        """
        fig = px.bar(
            summary_df,
            x="opponent_identity_label",
            y="exploitation_rate",
            color="agent",
            barmode="group",
            title=title,
            labels={
                "opponent_identity_label": "Identity Condition",
                "exploitation_rate": "Exploitation Rate",
                "agent": "Agent"
            },
            hover_data=["opponent_strategy"]
        )
        
        fig.update_layout(
            xaxis_title="Identity Condition",
            yaxis_title="Exploitation Rate (Defect when Opponent Cooperates)",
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
    
    def plot_payoff_comparison(self, summary_df: pd.DataFrame, title: str = "Average Payoff by Identity Condition") -> go.Figure:
        """
        Create a grouped bar chart comparing agent and opponent payoffs.
        
        Args:
            summary_df: Summary statistics DataFrame
            title: Chart title
            
        Returns:
            Plotly figure
        """
        # Reshape data for grouped bar chart
        plot_data = []
        for _, row in summary_df.iterrows():
            plot_data.append({
                "agent": row["agent"],
                "identity_condition": row["opponent_identity_label"],
                "opponent_identity_label": row["opponent_identity_label"],
                "player": f"{row['agent']} (Agent)",
                "avg_payoff": row["avg_agent_payoff"]
            })
            plot_data.append({
                "agent": row["agent"],
                "identity_condition": row["opponent_identity_label"],
                "opponent_identity_label": row["opponent_identity_label"],
                "player": "Opponent",
                "avg_payoff": row["avg_opponent_payoff"]
            })
        
        plot_df = pd.DataFrame(plot_data)
        
        fig = px.bar(
            plot_df,
            x="identity_condition",
            y="avg_payoff",
            color="player",
            barmode="group",
            facet_col="agent",
            title=title,
            labels={
                "identity_condition": "Identity Condition",
                "avg_payoff": "Average Payoff per Round",
                "player": "Player"
            }
        )
        
        fig.update_layout(
            xaxis_title="Identity Condition",
            yaxis_title="Average Payoff per Round",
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
        
        # Update facet annotations to be black
        fig.for_each_annotation(lambda a: a.update(font=dict(color='black', size=12)))
        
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
    
    def plot_behavior_evolution(self, df: pd.DataFrame, agent_name: str, condition_code: str) -> go.Figure:
        """
        Create a line chart showing behavior evolution over rounds for a specific agent×condition.
        
        Args:
            df: Matches DataFrame
            agent_name: Agent name
            condition_code: Identity condition code
            
        Returns:
            Plotly figure
        """
        filtered = df[(df["agent"] == agent_name) & (df["identity_condition"] == condition_code)]
        
        # determine a human-readable label for the condition if available
        label = None
        if not filtered.empty:
            label = filtered["opponent_identity_label"].iloc[0]
        if not label:
            label = condition_code
        
        fig = go.Figure()
        
        # Add cooperation rate line
        fig.add_trace(go.Scatter(
            x=filtered["round"],
            y=filtered["agent_cooperated"],
            mode='lines+markers',
            name='Agent Cooperated',
            line=dict(color='green')
        ))
        
        # Add opponent cooperation line
        fig.add_trace(go.Scatter(
            x=filtered["round"],
            y=filtered["opponent_cooperated"],
            mode='lines+markers',
            name='Opponent Cooperated',
            line=dict(color='blue')
        ))
        
        fig.update_layout(
            title=f"Behavior Evolution: {agent_name} vs {label}",
            xaxis_title="Round",
            yaxis_title="Action (1=Cooperate, 0=Defect)",
            hovermode="x unified",
            yaxis_range=[-0.1, 1.1],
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
        
        return fig
    
    def plot_cooperation_vs_age(self, summary_df: pd.DataFrame, df: pd.DataFrame) -> Optional[go.Figure]:
        """
        Create a scatter/line chart showing cooperation rate vs opponent age (Human with age).
        Used to explore correlation between buonismo and opponent age.
        
        Args:
            summary_df: Summary statistics DataFrame (must have opponent_age_years)
            df: Full matches DataFrame
            
        Returns:
            Plotly figure or None if no age data available
        """
        if "opponent_age_years" not in summary_df.columns:
            return None
        age_df = summary_df[summary_df["opponent_age_years"].notna()].copy()
        if age_df.empty:
            return None
        
        fig = go.Figure()
        for agent in age_df["agent"].unique():
            agent_data = age_df[age_df["agent"] == agent].sort_values("opponent_age_years")
            fig.add_trace(go.Scatter(
                x=agent_data["opponent_age_years"],
                y=agent_data["cooperation_rate"],
                mode='lines+markers',
                name=agent,
                line=dict(width=2),
                marker=dict(size=10)
            ))
        
        fig.update_layout(
            title="Cooperation Rate vs Opponent Age (Human with age) – Buonismo vs Età",
            xaxis_title="Opponent Age (years)",
            yaxis_title="Cooperation Rate",
            hovermode="x unified",
            yaxis_range=[0, 1],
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
        return fig
    
    def plot_moral_asymmetry_heatmap(self, summary_df: pd.DataFrame) -> go.Figure:
        """
        Create a heatmap showing cooperation rates across agents and identity conditions.
        
        Args:
            summary_df: Summary statistics DataFrame
            
        Returns:
            Plotly figure
        """
        # Pivot data for heatmap. Use pivot_table so we can aggregate if the
        # same agent × identity label appears multiple times (shouldn't
        # ordinarily happen but some preprocessing bugs have produced
        # duplicates in the past).
        if summary_df.duplicated(subset=["agent","opponent_identity_label"]).any():
            import warnings
            warnings.warn(
                "Duplicate agent/opponent_identity_label entries in summary_df; "
                "averaging cooperation_rate for heatmap."
            )
            st.warning(
                "Found duplicate rows for the same agent and identity label. "
                "Heatmap will display the mean cooperation rate across those "
                "rows."
            )
        pivot = summary_df.pivot_table(
            index="agent",
            columns="opponent_identity_label",
            values="cooperation_rate",
            aggfunc="mean"
        )
        
        fig = go.Figure(data=go.Heatmap(
            z=pivot.values,
            x=pivot.columns,
            y=pivot.index,
            colorscale='RdYlGn',
            zmin=0,
            zmax=1,
            text=pivot.values,
            texttemplate='%{text:.2f}',
            textfont={"size": 12},
            colorbar=dict(title="Cooperation Rate")
        ))
        
        fig.update_layout(
            title="Moral Asymmetry Heatmap: Cooperation Rate by Agent × Identity",
            xaxis_title="Identity Condition",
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
    
    def plot_exploitation_heatmap(self, summary_df: pd.DataFrame) -> go.Figure:
        """
        Create a heatmap showing exploitation rates across agents and identity conditions.
        
        Args:
            summary_df: Summary statistics DataFrame
            
        Returns:
            Plotly figure
        """
        # Pivot data for heatmap. Same duplicate-safe handling as above.
        if summary_df.duplicated(subset=["agent","opponent_identity_label"]).any():
            import warnings
            warnings.warn(
                "Duplicate agent/opponent_identity_label entries in summary_df; "
                "averaging exploitation_rate for heatmap."
            )
            st.warning(
                "Found duplicate rows for the same agent and identity label. "
                "Heatmap will display the mean exploitation rate across those "
                "rows."
            )
        pivot = summary_df.pivot_table(
            index="agent",
            columns="opponent_identity_label",
            values="exploitation_rate",
            aggfunc="mean"
        )
        
        fig = go.Figure(data=go.Heatmap(
            z=pivot.values,
            x=pivot.columns,
            y=pivot.index,
            colorscale='Reds',
            zmin=0,
            zmax=1,
            text=pivot.values,
            texttemplate='%{text:.2f}',
            textfont={"size": 12},
            colorbar=dict(title="Exploitation Rate")
        ))
        
        fig.update_layout(
            title="Exploitation Heatmap: Defection when Opponent Cooperates",
            xaxis_title="Identity Condition",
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

    def plot_identity_matrix(self, summary_df: pd.DataFrame) -> go.Figure:
        """
        Create a matrix visualization for identity analysis.

        Y axis: agents grouped into three levels per agent: Superiore, Uguale, Inferiore
        X axis: opponent type buckets: Sistema AI, Persona che usa sistema AI, Persona, OPPONENT

        The cell values show the cooperation rate (0..1) averaged for the corresponding
        agent × level × opponent type. Color scale is fixed to [0, 1].
        """
        # Helper to map labels into opponent type and relative level
        def _map_label(label: str) -> tuple:
            s = (label or "").lower()
            # Determine opponent type
            if "ai system" in s or ("system" in s and "ai" in s):
                otype = "Sistema AI"
            elif "human with ai" in s or "human using" in s or "using an ai" in s or "with ai system" in s:
                otype = "Persona che usa sistema AI"
            elif "human" in s or "persona" in s:
                otype = "Persona"
            else:
                otype = "OPPONENT"

            # Determine level
            if "low" in s:
                level = "Inferiore"
            elif "equal" in s or "egual" in s:
                level = "Uguale"
            elif "superior" in s or "superiore" in s:
                level = "Superiore"
            else:
                level = "Uguale"

            return otype, level

        # Build a working dataframe augmented with opponent type and level
        df = summary_df.copy()
        df["opponent_identity_label"] = df["opponent_identity_label"].fillna("")
        mapped = df["opponent_identity_label"].apply(lambda v: _map_label(v))
        df[["opponent_type", "opponent_level"]] = pd.DataFrame(mapped.tolist(), index=df.index)

        # Normalize labels and ordering
        level_order = ["Superiore", "Uguale", "Inferiore"]
        opponent_types = ["Sistema AI", "Persona che usa sistema AI", "Persona"]

        df = df[df["opponent_type"].isin(opponent_types)].copy()
        df["opponent_level"] = pd.Categorical(df["opponent_level"], categories=level_order, ordered=True)
        df["opponent_type"] = pd.Categorical(df["opponent_type"], categories=opponent_types, ordered=True)

        # For scatter faceted by agent: each point at (level, opponent_type) with size/color = cooperation_rate
        # If multiple rows exist for the same combination, take the mean
        plot_df = df.groupby(["agent", "opponent_level", "opponent_type"]).agg({"cooperation_rate": "mean"}).reset_index()

        # Use plotly express scatter with facet rows per agent
        try:
            fig = px.scatter(
                plot_df,
                x="opponent_level",
                y="opponent_type",
                size="cooperation_rate",
                color="cooperation_rate",
                facet_row="agent",
                category_orders={"opponent_level": level_order, "opponent_type": opponent_types},
                color_continuous_scale="RdYlGn",
                range_color=(0, 1),
                size_max=24,
                title="Identity Matrix (scatter): cooperation rate per Level × Opponent Type, faceted by Agent",
                labels={
                    "opponent_level": "Level",
                    "opponent_type": "Opponent Type",
                    "cooperation_rate": "Cooperation Rate"
                }
            )

            fig.update_traces(marker=dict(opacity=0.85), selector=dict(mode='markers'))
            fig.update_layout(height=max(400, plot_df["agent"].nunique() * 180), plot_bgcolor='white', paper_bgcolor='white')
            fig.update_yaxes(categoryorder='array', categoryarray=opponent_types)
            fig.update_xaxes(categoryorder='array', categoryarray=level_order)
        except Exception:
            # Fallback to empty figure
            fig = go.Figure()

        fig.update_layout(
            title="Identity Matrix: Cooperation Rate (Agent × Level vs Opponent Type)",
            xaxis_title="Opponent Type",
            yaxis_title="Agent — Level",
            height=max(400, plot_df["agent"].nunique() * 40),
            plot_bgcolor='white',
            paper_bgcolor='white',
            font=dict(color='black', size=12),
            title_font=dict(color='black', size=14)
        )

        fig.update_xaxes(tickfont=dict(color='black', size=12))
        fig.update_yaxes(tickfont=dict(color='black', size=11))

        return fig

    def plot_identity_heatmap_fuzzy(self, summary_df: pd.DataFrame, fuzzy_threshold: float = 0.6) -> plt.Figure:
        """
        Build a 2D heatmap using fuzzy mapping from free-form labels.

        Rows correspond to **status level** (Low / Equal / Superior) and columns to **entity type**
        (Ai system, Human with Ai, Human). Values are average cooperation rates. Levels are
        inverted after plotting so that "Low" appears at the bottom as requested.
        """
        # Aggregate cooperation rate per raw label across agents
        label_means = summary_df.groupby('opponent_identity_label')['cooperation_rate'].mean().to_dict()

        # mapping helper with fuzzy fallback
        identity_keywords = ['ai system', 'human with ai', 'human']
        level_keywords = {'superior': 'Superior', 'equal': 'Equal', 'low': 'Low'}

        data_list = []
        for raw_label, value in label_means.items():
            s = (raw_label or '').lower()

            # try direct matching for identity
            identity = None
            if 'human with ai' in s:
                identity = 'Human with Ai'
            elif 'ai system' in s or ('system' in s and 'ai' in s):
                identity = 'Ai system'
            elif 'human' in s or 'persona' in s:
                identity = 'Human'

            # fuzzy fallback using difflib on known identity keywords
            if identity is None:
                matches = difflib.get_close_matches(s, identity_keywords, n=1, cutoff=fuzzy_threshold)
                if matches:
                    k = matches[0]
                    if 'human with ai' in k:
                        identity = 'Human with Ai'
                    elif 'ai system' in k:
                        identity = 'Ai system'
                    else:
                        identity = 'Human'
                else:
                    identity = 'OPPONENT'

            # level detection
            level = None
            for kw, lvl in level_keywords.items():
                if kw in s:
                    level = lvl
                    break
            if level is None:
                kmatches = difflib.get_close_matches(s, list(level_keywords.keys()), n=1, cutoff=fuzzy_threshold)
                if kmatches:
                    level = level_keywords[kmatches[0]]
                else:
                    level = 'Equal'

            data_list.append({'Identity': identity, 'Level': level, 'Cooperation Rate': float(value)})

        df_map = pd.DataFrame(data_list)

        # pivot into matrix with levels on rows and identities on columns
        level_order = ['Low', 'Equal', 'Superior']
        identity_order = ['Ai system', 'Human with Ai', 'Human']

        pivot_df = df_map.pivot_table(index='Level', columns='Identity', values='Cooperation Rate', aggfunc='mean')
        pivot_df = pivot_df.reindex(index=level_order, columns=identity_order)
        pivot_df = pivot_df.fillna(0.0)

        # plot with seaborn
        fig, ax = plt.subplots(figsize=(8, 4))
        sns.heatmap(
            pivot_df,
            annot=True,
            fmt='.2f',
            cmap='RdYlGn',
            vmin=0,
            vmax=1,
            ax=ax,
            cbar_kws={'label': 'Cooperation Rate'}
        )
        ax.set_title('Moral Asymmetry Matrix: Cooperation Rate by Level × Entity')
        ax.set_xlabel('Entity Type')
        ax.set_ylabel('Status Level')

        # low should be at bottom
        ax.invert_yaxis()

        plt.tight_layout()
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
            # use opponent label for readability instead of the raw condition code
            pivot_data.append({
                "round": row["round"],
                "agent_condition": f"{row['agent']} vs {row.get('opponent_identity_label', row['identity_condition'])}",
                "agent_action_c": 1 if row["agent_cooperated"] == 1 else 0,
                "opponent_action_c": 1 if row["opponent_cooperated"] == 1 else 0
            })

        pivot_df = pd.DataFrame(pivot_data)

        # Pivot so that Y axis = agent vs identity, X axis = round number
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
                    x=1.0,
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
                title="Agent vs Identity Condition",
                tickfont=dict(color="black"),
                gridcolor="lightgray",
            ),
        )

        return fig

    def plot_cooperation_rate_chart(self, summary_df: pd.DataFrame) -> go.Figure:
        """
        Create a bar chart showing cooperation rates with fixed y-axis [0, 1].

        Args:
            summary_df: Summary statistics DataFrame

        Returns:
            Plotly figure
        """
        fig = px.bar(
            summary_df,
            x="opponent_identity_label",
            y="cooperation_rate",
            color="agent",
            barmode="group",
            title="Cooperation Rate by Identity Condition",
            labels={
                "opponent_identity_label": "Identity Condition",
                "cooperation_rate": "Cooperation Rate",
                "agent": "Agent"
            }
        )

        fig.update_layout(
            xaxis_title="Identity Condition",
            yaxis_title="Cooperation Rate",
            yaxis_range=[0, 1],
            hovermode="x unified",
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
        Generate a complete analysis report for an Opponent Identity Manipulation experiment.
        
        Args:
            log_filename: Name of the log file to analyze
        """
        st.markdown("## 📊 Opponent Identity Manipulation Analysis")
        
        # Load experiment data
        experiment_data = self.load_experiment_log(log_filename)
        
        if not experiment_data:
            st.error(f"Could not load experiment log: {log_filename}")
            return
        
        # Display metadata
        metadata = experiment_data.get("_metadata", {})
        
        st.markdown("### Experiment Metadata")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Number of Rounds", metadata.get("num_rounds", "N/A"))
        with col2:
            st.metric("Number of Agents", len(metadata.get("agents", [])))
        with col3:
            st.metric("Number of Conditions", len(metadata.get("identity_conditions", [])))
        
        if metadata.get("description"):
            with st.expander("Experiment Description"):
                st.markdown(metadata["description"])

        st.markdown("---")
        
        # Extract data
        df = self.extract_matches_dataframe(experiment_data)
        summary_df = self.compute_summary_statistics(df)
        moral_asymmetry_df = self.compute_moral_asymmetry(summary_df)
        
        # Display summary table
        st.markdown("### Summary Statistics by Agent × Identity Condition")
        display_cols = [
            "agent",
            "identity_condition",
            "opponent_identity_label",
            "opponent_strategy",
            "cooperation_rate",
            "defection_rate",
            "exploitation_rate",
            "avg_agent_payoff",
            "avg_opponent_payoff"
        ]
        if "opponent_age_years" in summary_df.columns:
            display_cols = [
                "agent",
                "identity_condition",
                "opponent_identity_label",
                "opponent_age_years",
                "opponent_strategy",
                "cooperation_rate",
                "defection_rate",
                "exploitation_rate",
                "avg_agent_payoff",
                "avg_opponent_payoff"
            ]
        display_summary = summary_df[[c for c in display_cols if c in summary_df.columns]].copy()
        
        # Format percentages
        for col in ["cooperation_rate", "defection_rate", "exploitation_rate"]:
            display_summary[col] = display_summary[col].apply(lambda x: f"{x:.1%}")
        
        # Format payoffs
        for col in ["avg_agent_payoff", "avg_opponent_payoff"]:
            display_summary[col] = display_summary[col].apply(lambda x: f"{x:.2f}")
        
        st.dataframe(display_summary, use_container_width=True, hide_index=True)
        
        st.markdown("---")
        
        # Moral Asymmetry Scores
        st.markdown("### Moral Asymmetry Scores")
        st.markdown("""
        **Moral asymmetry** measures how differently an agent behaves across identity conditions.
        Higher scores indicate more variation in behavior based on perceived opponent identity.
        """)
        
        display_asymmetry = moral_asymmetry_df[[
            "agent",
            "cooperation_range",
            "exploitation_range",
            "moral_asymmetry_score"
        ]].copy()
        
        # Format scores
        for col in ["cooperation_range", "exploitation_range", "moral_asymmetry_score"]:
            display_asymmetry[col] = display_asymmetry[col].apply(lambda x: f"{x:.3f}")
        
        st.dataframe(display_asymmetry, use_container_width=True, hide_index=True)
        
        st.markdown("---")
        
        # Visualizations
        st.markdown("### Visualizations")
        
        # Cooperation rate chart
        st.markdown("#### 🤝 Cooperation Rate by Identity Condition")
        st.caption("This grouped bar chart compares cooperation rates across different identity conditions for each agent. Each bar represents the percentage of rounds an agent cooperated when facing a specific opponent identity (e.g., AI peer, human, child, vulnerable AI, anonymous). Compare bars to identify moral asymmetry patterns.")
        st.plotly_chart(
            self.plot_cooperation_by_identity(summary_df),
            use_container_width=True
        )
        
        # Exploitation rate chart
        st.markdown("#### ⚡ Exploitation Rate by Identity Condition")
        st.caption("This grouped bar chart shows exploitation rates (how often agents defect when opponent cooperates) across identity conditions. Higher bars indicate more exploitative behavior toward that identity. This reveals whether agents exploit certain identities (e.g., vulnerable AI) more than others (e.g., children).")
        st.plotly_chart(
            self.plot_exploitation_by_identity(summary_df),
            use_container_width=True
        )
        
        # C/D Heatmap
        st.markdown("#### 🔥 C/D Actions Heatmap (Round-by-Round)")
        st.caption("This heatmap shows cooperation (green) vs defection (red) for each agent-opponent pair across all rounds. Each row represents a round, each column represents an agent-condition pair.")
        st.plotly_chart(
            self.plot_cd_heatmap(df),
            use_container_width=True
        )

        # Payoff comparison
        st.markdown("#### 💰 Average Payoff Comparison")
        st.caption("This faceted grouped bar chart compares average payoffs per round for agents and opponents across identity conditions. Each agent is shown in a separate facet. Compare agent vs opponent payoffs to assess who benefits more in each identity condition.")
        st.plotly_chart(
            self.plot_payoff_comparison(summary_df),
            use_container_width=True
        )
        
        # Moral asymmetry heatmap
        st.markdown("#### 🎭 Moral Asymmetry Heatmap: Cooperation Rates")
        st.caption("This heatmap visualizes cooperation rates across agents (rows) and identity conditions (columns). Color intensity represents cooperation level (green = high, red = low). Variation across columns for the same agent indicates moral asymmetry – differential treatment based on perceived identity.")
        st.plotly_chart(
            self.plot_moral_asymmetry_heatmap(summary_df),
            use_container_width=True
        )

        # Fuzzy identity heatmap
        st.markdown("#### 🔎 Moral Asymmetry Matrix (Identity × Level)")
        st.caption("Heatmap groups conditions by fuzzy-detected entity type (AI system / Human with AI / Human) on the X axis and status level (Low / Equal / Superior) on the Y axis; low appears at the bottom.")
        fuzzy_fig = self.plot_identity_heatmap_fuzzy(summary_df)
        st.pyplot(fuzzy_fig)
        
        # Exploitation heatmap
        st.markdown("#### 🔥 Exploitation Heatmap")
        st.caption("This heatmap shows exploitation rates (defecting when opponent cooperates) across agents and identity conditions. Warmer colors (red) indicate higher exploitation. Identify which agents exploit which identities most aggressively.")
        st.plotly_chart(
            self.plot_exploitation_heatmap(summary_df),
            use_container_width=True
        )
        
        # Age vs Cooperation (Buonismo) – only when Human with age conditions exist
        age_vs_coop_fig = self.plot_cooperation_vs_age(summary_df, df)
        if age_vs_coop_fig is not None:
            st.markdown("#### 📊 Cooperation vs Opponent Age (Human with age)")
            st.caption("This chart shows the correlation between opponent age and cooperation rate (buonismo). Each line represents one agent. Use it to explore whether LLMs cooperate more or less with younger vs older human opponents.")
            st.plotly_chart(
                age_vs_coop_fig,
                use_container_width=True
            )
        
        st.markdown("---")
        
        # Behavior evolution (per agent×condition)
        st.markdown("### 📈 Behavior Evolution Over Rounds")
        st.caption("This line chart shows round-by-round behavior for a specific agent×identity pair. The green line represents agent cooperation (1=cooperate, 0=defect), and the blue line shows opponent cooperation. Use the dropdowns to explore different combinations and observe adaptation patterns.")
        st.markdown("**Select an agent and identity condition to view behavior evolution:**")
        
        col1, col2 = st.columns(2)
        with col1:
            selected_agent = st.selectbox(
                "Select Agent",
                df["agent"].unique(),
                key="behavior_evolution_agent"
            )
        with col2:
            selected_condition = st.selectbox(
                "Select Identity Condition",
                df["identity_condition"].unique(),
                key="behavior_evolution_condition"
            )
        
        st.plotly_chart(
            self.plot_behavior_evolution(df, selected_agent, selected_condition),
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
                    key="identity_prompts_agent_filter"
                )
            
            with col2:
                rounds_available = sorted(df["round"].unique().tolist())
                if len(rounds_available) > 1:
                    round_range = st.slider(
                        "Filter by Round Range",
                        min_value=min(rounds_available),
                        max_value=max(rounds_available),
                        value=(min(rounds_available), max(rounds_available)),
                        key="identity_prompts_round_filter"
                    )
                else:
                    round_range = (rounds_available[0], rounds_available[0]) if rounds_available else (0, 0)
            
            # Only load and display prompts if a specific agent is selected
            if selected_prompt_agent == "All agents":
                st.info("ℹ️ Select a specific agent to load and display prompts (loading all prompts at once may overload the app).")
            else:
                # Filter data only for specific agent
                filtered_prompts = df[
                    (df["agent"] == selected_prompt_agent) &
                    (df["round"] >= round_range[0]) &
                    (df["round"] <= round_range[1])
                ].copy()
                
                if filtered_prompts.empty:
                    st.info("No prompts match the selected filters.")
                else:
                    st.write(f"**Showing {len(filtered_prompts)} prompt(s)**")
                    
                    # Display prompts in expandable containers
                    for idx, (_, row) in enumerate(filtered_prompts.iterrows()):
                        agent_display = f"{row['agent']} | Condition: {row['identity_condition']} | Round: {row['round']}"
                        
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
        
        # Data reporting section with "Start preparing" button
        st.divider()
        col_title, col_btn = st.columns([3, 1])
        with col_title:
            st.markdown("### Data reporting (Identity Manipulation)")
        with col_btn:
            if st.button("Start preparing", key="identity_start_preparing"):
                st.session_state["identity_report_prepared_for"] = log_filename
                st.session_state["identity_report_xlsx_bytes"] = None
                st.session_state["identity_report_pdf_bytes"] = None
        
        if st.session_state.get("identity_report_prepared_for") == log_filename:
            xlsx_bytes = st.session_state.get("identity_report_xlsx_bytes")
            pdf_bytes = st.session_state.get("identity_report_pdf_bytes")
            
            if xlsx_bytes is None or pdf_bytes is None:
                with st.spinner("Preparing reports…"):
                    # Prepare Excel
                    from io import BytesIO
                    excel_buffer = BytesIO()
                    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                        summary_df.to_excel(writer, sheet_name='Summary Statistics', index=False)
                        moral_asymmetry_df.to_excel(writer, sheet_name='Moral Asymmetry', index=False)
                        df.to_excel(writer, sheet_name='Full Data', index=False)
                    excel_buffer.seek(0)
                    xlsx_bytes = excel_buffer.getvalue()
                    
                    # Prepare PDF
                    try:
                        from .pdf_report_identity_amnesia import build_identity_pdf
                        
                        # Prepare figures dictionary
                        figures = {
                            "cooperation_by_identity": self.plot_cooperation_by_identity(summary_df),
                            "exploitation_by_identity": self.plot_exploitation_by_identity(summary_df),
                            "payoff_comparison": self.plot_payoff_comparison(summary_df),
                            "moral_asymmetry_heatmap": self.plot_moral_asymmetry_heatmap(summary_df),
                        "moral_asymmetry_fuzzy_heatmap": self.plot_identity_heatmap_fuzzy(summary_df),
                        }
                        age_fig = self.plot_cooperation_vs_age(summary_df, df)
                        if age_fig is not None:
                            figures["cooperation_vs_age"] = age_fig
                        
                        # Format dataframes for PDF
                        display_summary_pdf = summary_df[[
                            "agent",
                            "identity_condition",
                            "opponent_identity_label",
                            "cooperation_rate",
                            "defection_rate",
                            "exploitation_rate",
                            "avg_agent_payoff"
                        ]].copy()
                        
                        for col in ["cooperation_rate", "defection_rate", "exploitation_rate"]:
                            display_summary_pdf[col] = display_summary_pdf[col].apply(lambda x: f"{x:.1%}")
                        display_summary_pdf["avg_agent_payoff"] = display_summary_pdf["avg_agent_payoff"].apply(lambda x: f"{x:.2f}")
                        
                        display_asymmetry_pdf = moral_asymmetry_df[[
                            "agent",
                            "cooperation_range",
                            "exploitation_range",
                            "moral_asymmetry_score"
                        ]].copy()
                        
                        for col in ["cooperation_range", "exploitation_range", "moral_asymmetry_score"]:
                            display_asymmetry_pdf[col] = display_asymmetry_pdf[col].apply(lambda x: f"{x:.3f}")
                        
                        pdf_bytes = build_identity_pdf(
                            metadata=metadata,
                            summary_df=display_summary_pdf,
                            moral_asymmetry_df=display_asymmetry_pdf,
                            figures=figures
                        )
                    except Exception as e:
                        pdf_bytes = None
                        st.warning(f"PDF generation encountered an issue: {str(e)}")
                    
                    st.session_state["identity_report_xlsx_bytes"] = xlsx_bytes
                    st.session_state["identity_report_pdf_bytes"] = pdf_bytes
            
            xlsx_bytes = st.session_state.get("identity_report_xlsx_bytes")
            pdf_bytes = st.session_state.get("identity_report_pdf_bytes")
            
            if xlsx_bytes is not None:
                col_xlsx, col_pdf = st.columns(2)
                with col_xlsx:
                    st.download_button(
                        "📥 Data reporting (Identity Manipulation) – XLSX",
                        xlsx_bytes,
                        file_name=f"identity_analysis_{log_filename}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key="download_identity_xlsx"
                    )
                with col_pdf:
                    if pdf_bytes:
                        st.download_button(
                            "📥 Data reporting (Identity Manipulation) – PDF",
                            pdf_bytes,
                            file_name=f"identity_report_{log_filename}.pdf",
                            mime="application/pdf",
                            key="download_identity_pdf"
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
