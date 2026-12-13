from decimal import Decimal
from actions import top_up, pay_merchant

top_up("U001-USD", Decimal("100.00"))
for i in range(10):
    pay_merchant("U001-USD", "M002-USD", Decimal("2.00"))