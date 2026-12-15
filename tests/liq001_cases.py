"""Threshold cases (FIN-004) and opening cases (FIN-002). Amounts as decimal strings (USD, 2 dp)."""
TH = [  # id, description, opening cash, floor, flows [(in,out)], (multiplier, haircut%) or None
 ("T01", "exact equality, no movement", "10000000.00", "10000000.00", [("0", "0")], None),
 ("T02", "one cent below the floor", "9999999.99", "10000000.00", [("0", "0")], None),
 ("T03", "one cent above the floor", "10000000.01", "10000000.00", [("0", "0")], None),
 ("T04", "5 x 0.07 outflows land exactly on floor", "10000000.35", "10000000.00", [("0", "0.07")] * 5, None),
 ("T05", "0.60 - 0.10 - 0.20 lands exactly on floor 0.30", "0.60", "0.30", [("0", "0.10"), ("0", "0.20")], None),
 ("T06", "large value lands exactly on floor", "123456789012.34", "100000000000.00", [("0", "23456789012.34")], None),
 ("T07", "large value one cent below floor", "123456789012.34", "100000000000.00", [("0", "23456789012.35")], None),
 ("T08", "365 daily 0.07 outflows land exactly on floor", "10000025.55", "10000000.00", [("0", "0.07")] * 365, None),
 ("T09", "negative cash below a zero floor", "1000000.00", "0", [("0", "3000000.00")], None),
 ("T10", "zero cash, zero floor (equality)", "0", "0", [("0", "0")], None),
 ("T11", "cash falls to zero, floor 0.01 (genuine breach)", "0.01", "0.01", [("0", "0.01")], None),
 ("T12", "stress x1.1 outflow lands exactly on floor", "11000000.00", "9900000.00", [("0", "1000000.00")], ("1.1", "0")),
 ("T13", "stress 30% haircut lands exactly on floor", "10000000.00", "9100000.00", [("3000000.00", "3000000.00")], ("1", "30")),
 ("T14", "stress x1.1 one cent below floor", "11000000.00", "9900000.01", [("0", "1000000.00")], ("1.1", "0")),
 ("T15", "fractional in/out cancel back to floor", "10000000.00", "10000000.00", [("0.10", "0.30"), ("0.20", "0")], None),
 ("T16", "fractional floor 10000000.10 reached exactly", "10000000.20", "10000000.10", [("0", "0.07"), ("0", "0.03")], None),
 ("T17", "stress x1.1 on 1,000,000 outflow lands exactly on floor 884.99", "1100884.99", "884.99", [("0", "1000000.00")], ("1.1", "0")),
]
OPENING = [
 ("O01", "mandatory reference: 5M cash, 10M floor, +10M later", "5000000.00", "10000000.00", [("10000000.00", "0")], None),
 ("O02", "same, under a stress scenario x1.5 / 0%", "5000000.00", "10000000.00", [("10000000.00", "0")], ("1.5", "0")),
 ("O03", "opening exactly at floor then inflow (no breach)", "10000000.00", "10000000.00", [("1.00", "0")], None),
 ("O04", "opening one cent below then inflow", "9999999.99", "10000000.00", [("5.00", "0")], None),
 ("O05", "opening breach and later deeper breach", "5000000.00", "10000000.00", [("0", "1000000.00"), ("20000000.00", "0")], None),
]
