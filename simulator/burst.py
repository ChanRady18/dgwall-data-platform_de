from decimal import Decimal
from actions import top_up, pay_merchant

top_up("U001-USD", Decimal("100.00"))
# simulate guessing: 4 payments that are too big → all fail
for i in range(4):
    pay_merchant("U002-USD", "M001-USD", Decimal("999.00"))