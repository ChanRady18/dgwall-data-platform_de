from decimal import Decimal
from actions import top_up, pay_merchant

# test 1: velocity, 10 quick payments from the same wallet
top_up("U001-USD", Decimal("100.00"))
for i in range(10):
    pay_merchant("U001-USD", "M002-USD", Decimal("2.00"))

# test 2: failed streak, 4 payments that are too big
for i in range(4):
    pay_merchant("U002-USD", "M001-USD", Decimal("999.00"))