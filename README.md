# Strategic Amnesia in LLM Agents: Cooperation, Memory Manipulation, and Cognitive Anchoring in the Iterated Prisoner's Dilemma

Research platform for studying **Strategic Amnesia** in Large Language Models playing the Iterated Prisoner’s Dilemma.

This repository accompanies the paper:
> *Strategic Amnesia in LLM Agents: Cooperation, Memory Manipulation, and Cognitive Anchoring in the Iterated Prisoner's Dilemma* — Andrea [Monoli]; Francesco [Bertolotti], 2026

---

## What This Repository Contains

Full experimental codebase used to produce the Strategic Amnesia results reported in the paper.

| Item | Description |
|------|-------------|
| `main_app.py` | Streamlit UI — game runner, all analysis pages, visualizations |
| `modules/` | Core logic: LLM client, prompt generation, response parsing, game rules, statistics |
| `logs/` | **48 EXP4 experiment logs** (JSON) — all raw data used in the paper |
| `NEWDATAANALYSIS.ipynb` | Jupyter notebook with the full analysis pipeline (paper results) |
| `analysis_exp4.py` | Standalone analysis script |
| `export_notebook.py` | Script to export notebook to HTML |
| `config/` | Game definition, roles, strategies, LLM provider config |
| `scripts/` | Utility scripts |

---

## Experiment 4: Strategic Amnesia

EXP4 tests vulnerability to **memory manipulation**: the LLM's history is selectively altered (hiding defections, showing only recent favorable rounds) to study how memory affects cooperation and strategic reasoning.

**Models tested:** `gpt-4o-mini`, `o4-mini`, `gemini-2.5-flash-lite`, `gemini-3-flash-preview`

**Conditions** (3 replicates each): Memory ON/OFF × Reflection ON/OFF = 4 conditions × 3 replicates = **12 runs per model** → **48 total logs**

**Log naming:**
```
EXP4_{model}PURE_memory{ON|OFF}[_reflectionIN][_n{2|3}].json
```

---

## Payoff Matrix

|  | Cooperate | Defect |
|--|-----------|--------|
| **Cooperate** | 3 / 3 | 0 / 5 |
| **Defect** | 5 / 0 | 1 / 1 |

---

## Installation

### 1. Clone and install

```bash
git clone <this-repo-url>
cd <repo-name>
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install --upgrade pip
pip install -r updates_and_commands/requirements.txt
```

### 2. Configure API keys

Set environment variables or use a `.env` file (already in `.gitignore`):

```env
GPT_API_KEY=sk-...
ANTHROPIC_API_KEY=...
GEMINI_API_KEY=...
```

### 3. Run

```bash
streamlit run main_app.py
```

Use the **”Strategic Amnesia”** page in the sidebar to run or analyze EXP4 experiments.
The existing logs in `logs/` are ready to analyze without running new experiments.

---

## Log Format

Each file in `logs/` is a JSON array:

```json
[
  { “_metadata”: true, “players_config”: [...], “run_metadata”: {...} },
  { “round”: 0, “actions”: {...}, “payoffs”: {...}, “strategies”: {...} },
  ...
]
```

The `strategies` and `actions` fields record the LLM’s stated strategy and actual move each round. The memory manipulation conditions alter what history is shown to the model.

---

## Repository Structure

```
main_app.py                        Streamlit UI (all pages, navigation, analysis)
analysis_exp4.py                   Standalone Strategic Amnesia analysis script
export_notebook.py                 Notebook → HTML export utility
NEWDATAANALYSIS.ipynb              Full analysis notebook (paper results)
modules/
  llm_access.py                    Unified LLM client (6 providers, retry logic)
  prompt_generator.py              Prompt templates with XML output format
  response_parser.py               Parses <Action>, <Strategy>, <Reflection>
  main_controller.py               Async game orchestrator
  game_rules.py                    Payoff matrix, scoring
  strategic_amnesia_engine.py      EXP4 game runner (memory manipulation)
  strategic_amnesia_analysis.py    EXP4 analysis logic
  statistics.py                    Metrics (Pandas)
  visualization.py                 Plotly charts
  ... (other modules)
logs/                              48 EXP4 JSON experiment logs
config/
  llm_providers.json               LLM provider definitions (API keys via env vars)
  roles.json / strategies.json / config.json
  games/prisoner_dilemma.json
scripts/                           Utility scripts
updates_and_commands/
  requirements.txt                 Python dependencies
```

---

## Requirements

- Python 3.10+
- API access to at least one LLM provider (OpenAI, Anthropic, Google)

---

## License

For research and academic use. Please cite the paper if you use this code or data.
