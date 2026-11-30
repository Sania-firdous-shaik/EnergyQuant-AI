# EnergyQuant AI

### Intelligent Energy Markets. Data-Driven Decisions.

**AI-Powered Energy Market Intelligence, Forecasting & Quantitative Research Platform**

EnergyQuant AI brings electricity market data, time-series forecasts, explainable models, hypothetical trading simulations, and source-grounded AI research into one workspace. It focuses on European electricity markets, with a Germany–Luxembourg benchmark and a reproducible path from market observations to analytical reports.

[![Python](https://img.shields.io/badge/Python-analytics-23435F)](https://www.python.org/)
[![React and TypeScript](https://img.shields.io/badge/React%20%2B%20TypeScript-workspace-23435F)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-services-23435F)](https://fastapi.tiangolo.com/)
[![MIT](https://img.shields.io/badge/License-MIT-176B63)](LICENSE)

**[Live Demo](https://energy-quant-ai.vercel.app/) · [GitHub](https://github.com/Sania-firdous-shaik/EnergyQuant-AI) · [LinkedIn](https://www.linkedin.com/in/sania-firdous-shaik-)**

![EnergyQuant AI Overview showing synthetic day-ahead prices, load and renewable generation](documentation/demo-overview.jpg)

*Overview in the published application, using synthetic demo observations.*

[Platform](#platform) · [Forecasting and explainability](#forecasting-and-explainability) · [Trading research and risk](#trading-research-and-risk) · [AI research](#ai-research) · [Architecture](#architecture) · [Research results](#research-results) · [Technology](#technology) · [Live demo and engineering](#live-demo-and-engineering) · [Applications and vision](#applications-and-vision) · [Author and license](#author-and-license)

## Platform

Electricity prices respond to changing demand, intermittent renewable output, and constraints on supply and cross-border exchange. Forecast uncertainty translates into financial exposure. Analysts also have to reconcile information from multiple sources before they can test a hypothesis and communicate the result. A dashboard shows what changed. Research also needs to test what could have been known at the time, how a model compares with a baseline, and how a hypothetical decision behaves after costs.

EnergyQuant AI connects those steps in a research and decision-support workspace. Users can inspect data quality, compare models, explain predictions, evaluate hypothetical strategies, stress exposures, and produce reports alongside cited market research.

| Application modules | Historical benchmark | Forecasting targets | Assistant evaluation |
| ---: | ---: | ---: | ---: |
| **12** | **15,336** UTC delivery hours | **4** | **42** questions |

| Module | Capability |
| --- | --- |
| Overview | Review market indicators, recent analyses and data quality in one view. |
| Market Intelligence | Explore day-ahead prices, demand and renewable generation over time. |
| Data Explorer | Inspect observations, provenance and missing data, and manage datasets in the full workspace. |
| Forecasting Lab | Compare statistical and machine-learning forecasts and review model explanations. |
| Trading Research | Explore strategy hypotheses and simulation assumptions. |
| Backtesting | Evaluate hypothetical decisions on historical forecast results. |
| Risk Analytics | Inspect drawdown, exposure and tail-risk estimates from completed backtests. |
| Scenario Lab | Apply synthetic market shocks and explore sensitivity. |
| Agent Workspace | Run a multi-stage research workflow with traceable results. |
| Market Assistant | Ask electricity market questions and inspect supporting source citations. |
| Reports | Reopen completed analyses and export results. |
| Settings | Review integration status and manage account access in the full workspace. |

## Forecasting and explainability

Models forecast **day-ahead electricity prices, electricity demand, wind generation and solar generation**. The research workflow combines exploratory analysis, lagged and calendar features, optional R diagnostics, chronological validation, rolling-origin tuning and prediction intervals. The model set includes persistence, seasonal naive, Ridge, XGBoost, LightGBM and ensembles.

A weekly reference can be difficult to beat in markets with recurring delivery patterns. Comparing candidates on the same eligible timestamps makes it easier to tell whether added complexity improves the result. The workbench shows forecast errors, global feature importance and local prediction contributions. SHAP and linear explanations describe how the fitted model uses inputs. They do not establish causal effects.

![Forecasting Lab showing a completed XGBoost run and holdout metrics on synthetic data](documentation/demo-forecast.jpg)

*Forecasting Lab in the full workspace. The hosted demo lets visitors explore saved results.*

## Trading research and risk

Evaluate hypothetical hourly spreads with explicit transaction costs, slippage, sizing and exposure limits. Review P&L, Sharpe and Sortino ratios, maximum drawdown, historical Value at Risk and expected shortfall where the sample supports them. Scenario analysis provides a way to examine sensitivity to demand spikes, renewable shortfalls and other simulated conditions.

This workflow makes assumptions visible before a strategy is compared. Historical fills, market impact and commercial profitability are outside the scope of the simulations. [Backtesting methodology](documentation/BACKTESTING_METHODOLOGY.md) · [Risk methodology](documentation/RISK_METHODOLOGY.md)

## AI research

**Market Assistant** retrieves public market evidence and uses Groq to draft source-grounded responses when configured. The full workspace optionally combines lexical and Qdrant semantic retrieval. The lightweight demo uses lexical retrieval and supports verified synthesis, cited excerpts and abstention. Answers link back to source material.

**Agent Workspace** uses LangGraph to coordinate analysis, forecasting, hypothetical backtesting, risk assessment and reporting. Structured checks compare numerical report claims with results produced by the analytical tools.

![Market Assistant returning a cited public source on residual load](documentation/demo-assistant.jpg)

*Market Assistant showing a cited extract from public evidence. The private-document controls shown belong to the full workspace.*

## Architecture

```mermaid
flowchart LR
    A["Market data sources"] --> B["Data engineering"]
    B --> C["Forecasting and statistical analysis"]
    C --> D["Quantitative research and risk"]
    D --> E["AI research intelligence"]
    E --> F["Interactive dashboard and reports"]
```

## Research results

### Historical forecasting

The benchmark uses **15,336 hourly delivery slots** from the Open Power System Data DE–LU archive, covering October 2018 through June 2020. The data can be reproduced from the documented source. The table is an **exploratory comparison on a previously inspected holdout**. Candidates were chosen using pre-holdout validation MAE, with rolling origins, a 36-hour forecast lead and a 24-hour observation delay. Within each target, the model and baseline were evaluated on the same eligible deliveries.

| Target | Validation selection | Holdout deliveries | Selected MAE | Seasonal-naive MAE | Selected 90% interval coverage |
| --- | --- | ---: | ---: | ---: | ---: |
| Price (EUR/MWh) | LightGBM | 3,005 | 12.30 | **8.79** | 95.14% |
| Demand (MW) | Ensemble | 2,982 | **2,091.82** | 2,728.34 | 93.76% |
| Wind (MW) | XGBoost | 3,018 | **6,997.01** | 9,043.60 | 95.59% |
| Solar (MW) | Ensemble | 3,017 | **2,225.00** | 2,642.33 | 72.36% |

Seasonal naive led on price MAE. The selected solar model had lower MAE but substantially undercovered its nominal 90% interval. Historical publication vintages were unavailable. These exploratory results describe the archived sample and do not establish prospective performance. [Model evaluation](documentation/MODEL_EVALUATION.md) · [Benchmark reproduction](datasets/benchmark/README.md)

### Market Assistant evaluation

This is the documented **local lightweight-demo evaluation with Groq**, using 32 answerable and 10 unsupported prompts. It is separate from both the forecasting benchmark and the full-workspace hybrid retrieval evaluation.

| Check | Observed result |
| --- | ---: |
| Expected source and concepts on answerable prompts | 28/32 |
| Expected source retrieved in the top four | 30/32 |
| Unsupported questions correctly abstained | 10/10 |
| Emitted citation markers mapped to returned sources | 100% |
| Synthesized claims linked to exact support spans | 32/32 |

Citation linkage and exact support spans measure specific properties. The test uses a small, fixed question set, and two source hosts restricted direct access for the link checker. [Evaluation protocol and limitations](documentation/AI_EVALUATION.md)

## Technology

| Layer | Technologies |
| --- | --- |
| Programming and statistics | Python, R, TypeScript, SQL |
| Frontend | React, Vite, Tailwind CSS, Apache ECharts |
| Backend | FastAPI, REST APIs |
| Machine learning and explainability | scikit-learn, XGBoost, LightGBM, SHAP |
| Generative AI and workflows | Groq, retrieval-augmented generation, LangGraph |
| Storage and optional vector search | PostgreSQL, SQLite for local development, Qdrant |
| Delivery and engineering | Docker Compose, Vercel, Render, GitHub Actions, pytest, Ruff |

## Live demo and engineering

**[Open the live demo](https://energy-quant-ai.vercel.app/)** to explore the workspace without installing the full research environment. The public demonstration uses synthetic market data and precomputed research outputs to showcase the platform's analytical capabilities and user experience. It does not provide live commercial trading signals. The assistant is live and rate-limited, and the backend may take time to wake after inactivity.

The full workspace provides authenticated dataset and document workflows. The repository includes modular services, input validation, account-scoped access, 56 passing backend tests and automated frontend build checks, reproducible notebooks, dataset attribution, baseline comparisons, and containerised deployment. Chronological splits and delayed features reduce leakage risk in the documented experiments.

[Local setup and deployment](documentation/DEPLOYMENT.md) · [Research notebooks](notebooks/README.md) · [Dataset licensing](documentation/DATA_LICENSES.md) · [Release audit and dependency checks](documentation/RELEASE_AUDIT.md)

## Applications and vision

| Audience | Potential application |
| --- | --- |
| Market analysts and trading researchers | Investigate price drivers and compare hypotheses under consistent backtest assumptions. |
| Renewable and power generation teams | Examine demand and generation forecasts, uncertainty and the effect of synthetic shocks. |
| Quantitative researchers and risk teams | Compare model error, assess cost sensitivity, and review historical exposure and tail risk. |
| Academic research groups | Reproduce benchmark results and teach chronological validation, explainability and evidence-based reporting. |

Future directions include enterprise market intelligence, advanced forecasting services, scalable AI-assisted research and commercial decision support. These are product directions.

## Author and license

### Sania Firdous Shaik

AI & Data Science Undergraduate · Aspiring AI Engineer & Tech Entrepreneur

Building products at the intersection of AI, data science, quantitative research and software engineering. [GitHub](https://github.com/Sania-firdous-shaik) · [LinkedIn](https://www.linkedin.com/in/sania-firdous-shaik-)

The public portfolio edition's original source code is available under the [MIT License](LICENSE). Third-party data and dependencies retain their own terms. Future commercial developments may be maintained separately under different licensing terms.

EnergyQuant AI is intended for research and educational demonstration. Hypothetical trading results do not constitute financial advice or guarantee future performance.
