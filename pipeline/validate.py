"""Accounting-identity checks run on every fetched dataset before it is scored."""

def identity_exceptions(a, tol=2.0):
    errs, n = [], len(a.get("sales", []))
    def g(k, i):
        v = a.get(k, [None] * n)[i]
        return v if v is not None else 0.0
    for i in range(n):
        tests = [
            ("Sales - Expenses = Operating profit", g("sales", i) - g("expenses", i), g("ebitda", i)),
            ("OP + OI - Interest - Dep = PBT", g("ebitda", i) + g("other_income", i) - g("interest", i) - g("depreciation", i), g("pbt", i)),
            ("Liabilities add up", g("equity_capital", i) + g("reserves", i) + g("borrowings", i) + g("other_liabilities", i), g("total_liabilities", i)),
            ("Assets add up", g("fixed_assets", i) + g("cwip", i) + g("investments", i) + g("other_assets", i), g("total_assets", i)),
            ("CFO + CFI + CFF = Net cash flow", g("cfo", i) + g("cfi", i) + g("cff", i), g("net_cash_flow", i)),
        ]
        for name, lhs, rhs in tests:
            if abs(lhs - rhs) > tol:
                errs.append({"year_index": i, "test": name, "lhs": lhs, "rhs": rhs})
    return errs


REQUIRED = ["sales", "expenses", "ebitda", "other_income", "interest", "depreciation", "pbt", "tax_pct", "net_profit",
            "equity_capital", "reserves", "borrowings", "other_liabilities", "total_assets", "fixed_assets", "cwip",
            "investments", "other_assets", "cfo", "cfi", "cff", "fcf"]

def usable(a):
    """True if every required series exists with no gaps in the last 8 years."""
    return all(k in a and None not in a[k][-8:] for k in REQUIRED)
