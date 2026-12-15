"""Seattle buy-vs-rent-and-invest model.

Compares the after-tax net worth of two people who start with the same cash:
  * Owner: buys the house, pays mortgage, mortgage insurance, property tax,
    insurance and maintenance, gets the federal itemized-deduction benefit,
    and sells at the end (commission, misc costs, WA REET, federal tax on
    gains beyond the home-sale exclusion).
  * Renter: invests the owner's down payment and closing costs in stocks on
    day one, then invests the monthly gap whenever owning costs more than
    renting. When renting costs more, the owner invests the gap instead.
    Stock gains pay federal LTCG (15%) and WA capital gains tax (7% above
    the annual exemption) at the end.

Run `python model.py` for the scenario tables, or `python model.py --help`.
All defaults are Dec 2026 Seattle assumptions; see assumptions_dec2026.md.
"""
import argparse
from dataclasses import dataclass, replace


@dataclass
class Inputs:
    price: float = 850_000
    rent: float = 3_700           # monthly rent for a comparable house
    down: float = 0.20            # down payment fraction
    loan_type: str = "conv"       # "conv" or "fha"
    rate: float = 0.07            # 30-yr fixed, top-tier credit
    years: int = 10               # holding period
    appreciation: float = 0.045
    stock_return: float = 0.09    # nominal total return
    rent_growth: float = 0.035
    cost_growth: float = 0.04     # insurance growth
    property_tax: float = 0.009   # of value per year
    maintenance: float = 0.015    # of value per year
    insurance: float = 2_200      # per year, year 1
    renters_insurance: float = 300
    hoa: float = 0                # monthly
    buy_closing: float = 0.02
    sell_commission: float = 0.05
    sell_misc: float = 0.005
    seattle_reet: float = 0.005   # local REET on top of state graduated rate
    filing: str = "single"        # "single" or "mfj"
    marginal_rate: float = 0.24
    salt_cap: float = 40_400
    wa_capgains_exemption: float = 278_000


STD_DEDUCTION = {"single": 16_100, "mfj": 32_200}
HOME_EXCLUSION = {"single": 250_000, "mfj": 500_000}
# WA state REET brackets for 2026 sales (thresholds rise Jan 1, 2027).
STATE_REET = [(525_000, 0.011), (1_525_000, 0.0128), (3_025_000, 0.0275), (float("inf"), 0.03)]


def reet(price: float, local: float) -> float:
    tax, lo = 0.0, 0.0
    for hi, r in STATE_REET:
        if price > lo:
            tax += (min(price, hi) - lo) * r
        lo = hi
    return tax + local * price


def payment(loan: float, rate: float, months: int = 360) -> float:
    i = rate / 12
    return loan * i / (1 - (1 + i) ** -months)


def mortgage_insurance_rate(x: Inputs) -> float:
    if x.loan_type == "fha":
        return 0.0055  # annual MIP, life of loan when < 10% down
    if x.down >= 0.20:
        return 0.0
    return 0.0045 if x.down >= 0.10 else 0.0065  # PMI, 760+ credit


def loan_amount(x: Inputs) -> float:
    base = x.price * (1 - x.down)
    return base * 1.0175 if x.loan_type == "fha" else base  # FHA upfront MIP financed


def first_year_monthly(x: Inputs) -> dict:
    loan = loan_amount(x)
    pi = payment(loan, x.rate)
    mi = loan * mortgage_insurance_rate(x) / 12
    tax = x.price * x.property_tax / 12
    ins = x.insurance / 12
    maint = x.price * x.maintenance / 12
    total = pi + mi + tax + ins + maint + x.hoa
    interest = loan * x.rate * 0.99  # close enough for year 1
    deductible = interest * min(1, 750_000 / loan) + min(x.price * x.property_tax, x.salt_cap)
    saving = max(0, deductible - STD_DEDUCTION[x.filing]) * x.marginal_rate / 12
    return {k: round(v) for k, v in dict(
        principal_interest=pi, mortgage_insurance=mi, property_tax=tax, insurance=ins,
        maintenance=maint, hoa=x.hoa, total=total, after_tax=total - saving).items()}


def after_tax_portfolio(value: float, basis: float, x: Inputs) -> float:
    gain = max(0, value - basis)
    return value - 0.15 * gain - 0.07 * max(0, gain - x.wa_capgains_exemption)


def simulate(x: Inputs) -> dict:
    loan = loan_amount(x)
    pmt = payment(loan, x.rate)
    mi_rate = mortgage_insurance_rate(x)
    bal, value, rent, ins = loan, x.price, x.rent, x.insurance
    cash0 = x.price * (x.down + x.buy_closing)
    renter_port, renter_basis = cash0, cash0
    owner_port, owner_basis = 0.0, 0.0
    total_interest = 0.0
    g = 1 + x.stock_return
    mid_year = g ** 0.5  # monthly gaps invested on average mid-year

    for _ in range(x.years):
        interest = mi = 0.0
        for _ in range(12):
            it = bal * x.rate / 12
            if x.loan_type == "fha" or bal > 0.78 * x.price:
                mi += bal * mi_rate / 12
            bal -= pmt - it
            interest += it
        tax = value * x.property_tax
        deductible = interest * min(1, 750_000 / loan) + min(tax, x.salt_cap)
        tax_saving = max(0, deductible - STD_DEDUCTION[x.filing]) * x.marginal_rate
        own_cost = pmt * 12 + mi + tax + value * x.maintenance + ins + x.hoa * 12 - tax_saving
        rent_cost = rent * 12 + x.renters_insurance
        gap = own_cost - rent_cost

        renter_port *= g
        owner_port *= g
        if gap > 0:
            renter_port += gap * mid_year
            renter_basis += gap
        else:
            owner_port += -gap * mid_year
            owner_basis += -gap

        total_interest += interest
        value *= 1 + x.appreciation
        rent *= 1 + x.rent_growth
        ins *= 1 + x.cost_growth

    selling = value * (x.sell_commission + x.sell_misc) + reet(value, x.seattle_reet)
    home_gain = max(0, value - selling - x.price * (1 + x.buy_closing) - HOME_EXCLUSION[x.filing])
    home_net = value - selling - bal - 0.15 * home_gain
    owner = home_net + after_tax_portfolio(owner_port, owner_basis, x)
    renter = after_tax_portfolio(renter_port, renter_basis, x)
    return dict(owner=round(owner), renter=round(renter), edge=round(owner - renter),
                home_value=round(value), balance=round(bal), total_interest=round(total_interest))


def breakeven_appreciation(x: Inputs) -> float:
    """Annual appreciation at which owning ties renting."""
    lo, hi = -0.05, 0.20
    for _ in range(50):
        mid = (lo + hi) / 2
        if simulate(replace(x, appreciation=mid))["edge"] < 0:
            lo = mid
        else:
            hi = mid
    return mid


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for f, v in Inputs.__dataclass_fields__.items():
        p.add_argument("--" + f.replace("_", "-"), type=type(v.default), default=v.default)
    x = Inputs(**{k: v for k, v in vars(p.parse_args()).items()})

    print("Year-1 monthly cost of owning:", first_year_monthly(x))
    print(f"Rent: ${x.rent:,.0f}/mo")
    print("\nNet-worth edge, owner minus renter (negative = renting wins):")
    print("years  " + "  ".join(f"{y:>10}" for y in (5, 7, 10, 15, 30)))
    for app, stk in [(0.02, 0.09), (0.035, 0.08), (x.appreciation, x.stock_return), (0.05, 0.07)]:
        row = [simulate(replace(x, years=y, appreciation=app, stock_return=stk))["edge"] for y in (5, 7, 10, 15, 30)]
        print(f"app {app:.1%} / stocks {stk:.0%}: " + "  ".join(f"{e:>10,}" for e in row))
    print("\nBreak-even appreciation by holding period:")
    for y in (5, 7, 10, 15, 30):
        print(f"  {y:>2} yrs: {breakeven_appreciation(replace(x, years=y)):.2%}")

    loan = loan_amount(x)
    print(f"\nTotal paid on the loan over 30 years: ${payment(loan, x.rate) * 360:,.0f} "
          f"(plus ${x.price * x.down:,.0f} down)")


if __name__ == "__main__":
    main()
