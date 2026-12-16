# Seattle buy vs rent-and-invest model

`model.py` compares the after-tax net worth of a Seattle buyer and a renter who invests the
down payment, closing costs and monthly cost gap in stocks. No dependencies beyond Python 3.9+.

```
python buy_vs_rent/model.py                                  # $850k house, 20% down, 7.0%
python buy_vs_rent/model.py --price 720000 --rent 3400 --down 0.035 --loan-type fha
python buy_vs_rent/model.py --rate 0.06 --filing mfj --stock-return 0.07
```

Every input is a flag (`--help` lists them). Defaults and sources are in
[assumptions_dec2026.md](assumptions_dec2026.md).

What it models: P&I, PMI or FHA MIP, property tax, insurance, maintenance, HOA, federal
itemized deduction (SALT cap, $750k interest limit, standard deduction), buyer closing costs,
seller commission and WA REET (state graduated + Seattle local), home-sale exclusion,
federal LTCG and WA capital gains tax on stocks.

What it does not model: refinancing, stock or home price volatility, whether the renter really
invests the gap, moving costs, rent control, and the non-financial value of owning.
