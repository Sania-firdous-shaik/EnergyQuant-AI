from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.planning import provider_plan
from app.forecasting.engine import compare, run
from app.services.knowledge import extract_answer
from app.services.statistics import exploratory
from app.trading.backtest import simulate
from app.validation.evidence import Claim, RequestPlan, validate


class State(TypedDict, total=False):
    objective: str
    intent: str
    evidence: dict
    claims: list
    events: list
    markdown: str
    failures: list
    market_sources: list
    exploration: dict
    comparisons: list
    selected_forecast: dict
    settlement: dict
    quality: dict


def execute(frame, objective, quality, progress=lambda event: None):
    def step(state, name, **results):
        progress(name)
        return {"events": [*state.get("events", []), name], **results}

    def supervisor(state):
        text = state["objective"].lower()
        intent = "exploration"
        if any(word in text for word in ("risk", "backtest", "strategy", "trad")):
            intent = "strategy"
        elif any(word in text for word in ("forecast", "predict", "model")):
            intent = "forecast"
        if any(word in text for word in ("driver", "compare", "complete research")) and any(
            word in text for word in ("risk", "strategy", "backtest")
        ):
            return step(state, "Supervisor scheduled a complete research workflow", intent="research")
        plan = provider_plan(state["objective"]) or RequestPlan(intent=intent)
        return step(state, "Supervisor selected " + plan.intent, intent=plan.intent)

    def inspect(state):
        return step(state, "Data quality inspected", quality=quality)

    def evidence(key, value, unit, time):
        return {key: {"value": float(value), "unit": unit, "timestamp": time}}

    def explore(state):
        eda = exploratory(frame)
        return step(state, "Computed descriptive statistics",
                    evidence=evidence("mean_price", eda["statistics"]["mean"]["price"], "EUR/MWh", quality["latest"]))

    def forecast(state):
        result, _ = run(frame)
        facts = evidence("model_mae", result["metrics"]["mae"], "EUR/MWh", result["rows"][-1]["timestamp"])
        facts.update(evidence("baseline_mae", result["baseline_metrics"]["mae"], "EUR/MWh", result["rows"][-1]["timestamp"]))
        return result, facts

    def forecast_step(state):
        _, facts = forecast(state)
        return step(state, "Evaluated price forecast on held-out intervals", evidence=facts)

    def trade(state):
        result, facts = forecast(state)
        progress("Evaluated price forecast on held-out intervals")
        backtest = simulate(result, frame)
        facts.update(evidence("simulated_pnl", backtest["pnl_eur"], "EUR", backtest["curve"][-1]["timestamp"]))
        facts.update(evidence("max_drawdown", backtest["risk"]["max_drawdown"], "fraction", backtest["curve"][-1]["timestamp"]))
        return step(state, "Settled hypothetical exposure and computed risk", evidence=facts)

    def research(state):
        response = extract_answer("German electricity prices wind power demand merit order residual load")
        return step(state, "Retrieved market structure evidence", market_sources=response["citations"])

    def analyze(state):
        stats = exploratory(frame)
        target = stats["statistics"]["mean"]["price"]
        facts = evidence("mean_price", target, "EUR/MWh", quality["latest"])
        correlations = stats["correlations"]["price"]
        for field in ("wind", "demand", "solar"):
            if correlations.get(field) is not None:
                facts.update(evidence(f"{field}_price_correlation", correlations[field], "Pearson r", quality["latest"]))
        return step(state, "Computed exploratory relationships", evidence=facts, exploration=stats)

    def compare_models(state):
        result = compare(frame)
        stamp = result["rows"][-1]["timestamp"]
        facts = {**state["evidence"], **evidence("recommended_model_mae", result["metrics"]["mae"], "EUR/MWh", stamp),
                 **evidence("baseline_mae", result["baseline_metrics"]["mae"], "EUR/MWh", stamp)}
        return step(state, f"Compared models and selected {result['recommended_model']} on calibration",
                    evidence=facts, comparisons=result["comparison"], selected_forecast=result)

    def settle(state):
        result = simulate(state["selected_forecast"], frame)
        return step(state, "Settled the held-out hypothetical cash spread", settlement=result, selected_forecast={})

    def assess_risk(state):
        result = state["settlement"]
        stamp = result["curve"][-1]["timestamp"]
        facts = dict(state["evidence"])
        for field, unit in (("max_drawdown", "fraction"), ("var_eur", "EUR"), ("expected_shortfall_eur", "EUR")):
            if result["risk"][field] is not None:
                facts.update(evidence(field, result["risk"][field], unit, stamp))
        facts.update(evidence("simulated_pnl", result["pnl_eur"], "EUR", stamp))
        return step(state, "Computed drawdown and historical tail risk", evidence=facts)

    def verify(state):
        claims = [Claim(evidence_id=key, **value) for key, value in state["evidence"].items()]
        failures = validate(claims, state["evidence"])
        return step(state, "Verified structured numerical claims",
                    claims=[claim.model_dump() for claim in claims], failures=failures)

    def report(state):
        lines = ["# EnergyQuant AI historical analysis", "", f"Objective — {objective}", ""]
        for claim in state["claims"]:
            key = claim["evidence_id"]
            lines.append(f'- {key.replace("_", " ").capitalize()} — {claim["value"]:.8g} {claim["unit"]} '
                         f'[{key}] (period ending {claim["timestamp"]})')
        if state.get("market_sources"):
            lines += ["", "## Market evidence", ""]
            for citation in state["market_sources"]:
                lines.append(f'- {citation["excerpt"]} [{citation["title"]}]({citation["source"]})')
        lines += ["", "Historical research. Strategy results, when present, use hypothetical cash settlement."]
        return step(state, "Rendered evidence-linked report", markdown="\n".join(lines))

    graph = StateGraph(State)
    for name, node in (("supervisor", supervisor), ("inspect", inspect), ("explore", explore),
                       ("forecast", forecast_step), ("trade", trade), ("research", research), ("analyze", analyze),
                       ("compare", compare_models), ("settle", settle), ("risk", assess_risk),
                       ("verify", verify), ("report", report)):
        graph.add_node(name, node)
    graph.add_edge(START, "supervisor")
    graph.add_edge("supervisor", "inspect")
    graph.add_conditional_edges("inspect", lambda state: state["intent"],
                                {"exploration": "explore", "forecast": "forecast", "strategy": "trade", "research": "research"})
    for first, second in zip(("research", "analyze", "compare", "settle"), ("analyze", "compare", "settle", "risk")):
        graph.add_edge(first, second)
    for node in ("explore", "forecast", "trade", "risk"):
        graph.add_edge(node, "verify")
    graph.add_conditional_edges("verify", lambda state: END if state["failures"] else "report")
    graph.add_edge("report", END)
    return graph.compile().invoke({"objective": objective}, config={"recursion_limit": 14})
