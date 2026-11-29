# Risk methodology

Drawdown is one minus current equity divided by the prior running high-water mark. Maximum drawdown is the largest decline. Daily UTC P&L is divided by opening equity to compute daily returns over the settlement dates. Sharpe uses the mean divided by sample standard deviation at a zero reference rate. Sortino divides by the root mean squared negative return. These ratios and volatility remain daily figures without annualization. Returns are omitted when opening equity is nonpositive.

Historical VaR is the discontinuous higher empirical quantile of daily EUR losses at the selected confidence. Expected Shortfall is the mean loss at or above the VaR threshold. Estimates are flagged with fewer than 60 observed days. Win rate divides positive trades by trades taken. Profit factor divides gains by absolute losses and is undefined when no trades lost money. Stress applies parallel settlement shifts while holding strikes, size and fees constant.
