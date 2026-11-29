import numpy as np


def risk_summary(equity, daily_pnl, trade_pnl, confidence=.95):
    equity = np.asarray(equity, dtype=float)
    pnl = np.asarray(trade_pnl, dtype=float)
    daily = np.asarray(daily_pnl, dtype=float)
    if not len(equity) or equity[0] <= 0 or not .5 < confidence < 1 or not all(
        np.isfinite(values).all() for values in (equity, pnl, daily)
    ):
        raise ValueError("Risk requires finite observations, positive opening equity and valid confidence.")
    opening = (equity[0] + np.r_[0., np.cumsum(daily)[:-1]]) if len(daily) else np.array([])
    returns = daily / opening if (opening > 0).all() else np.array([])
    volatility = np.std(returns, ddof=1) if len(returns) > 1 else 0
    downside = np.sqrt(np.mean(np.minimum(returns, 0) ** 2)) if len(returns) else 0
    losses = -daily
    var = float(np.quantile(losses, confidence, method="higher")) if len(losses) else None
    negative = -pnl[pnl < 0].sum()
    return {
        "max_drawdown": float(np.max(1 - equity / np.maximum.accumulate(equity))),
        "sharpe_daily": float(returns.mean() / volatility) if volatility else None,
        "sortino_daily": float(returns.mean() / downside) if downside else None,
        "volatility_daily": float(volatility) if len(returns) > 1 else None,
        "var_eur": var,
        "expected_shortfall_eur": float(losses[losses >= var].mean()) if var is not None else None,
        "daily_observations": len(daily), "trade_observations": len(pnl), "return_annualization": "none",
        "confidence": confidence, "win_rate": float((pnl > 0).mean()) if len(pnl) else None,
        "profit_factor": float(pnl[pnl > 0].sum() / negative) if negative else None,
        "warnings": ["Tail estimates are unstable with fewer than 60 daily observations."] if len(daily) < 60 else [],
    }
