"""库存分析领域 - 值对象定义

包含库存数量(InventoryQuantity)、产品价格(ProductPrice)等值对象
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class InventoryQuantity:
    """库存数量值对象"""

    quantity: int
    min_quantity: int = 0
    max_quantity: int = 999999

    def __post_init__(self):
        """验证库存数量的合法性"""
        if self.quantity < 0:
            raise ValueError("库存数量不能为负数")
        if self.min_quantity < 0:
            raise ValueError("安全库存不能为负数")
        if self.max_quantity < self.min_quantity:
            raise ValueError("最大库存不能小于安全库存")

    def is_low_stock(self) -> bool:
        """判断是否低库存"""
        return 0 < self.quantity <= self.min_quantity

    def is_out_of_stock(self) -> bool:
        """判断是否缺货"""
        return self.quantity <= 0

    def is_overstocked(self) -> bool:
        """判断是否超储"""
        return self.quantity >= self.max_quantity

    def can_inbound(self, amount: int) -> tuple[bool, str]:
        """检查是否可以入库"""
        if amount <= 0:
            return False, "入库数量必须大于0"
        if self.quantity + amount > self.max_quantity:
            return False, "超过最大库存"
        return True, ""

    def can_outbound(self, amount: int) -> tuple[bool, str]:
        """检查是否可以出库"""
        if amount <= 0:
            return False, "出库数量必须大于0"
        if self.quantity < amount:
            return False, "库存不足"
        return True, ""


@dataclass(frozen=True)
class ProductPrice:
    """产品价格值对象"""

    price: float
    cost: float = 0.0

    def __post_init__(self):
        """验证价格的合法性"""
        if self.price < 0:
            raise ValueError("售价不能为负数")
        if self.cost < 0:
            raise ValueError("成本价不能为负数")

    def calculate_profit_margin(self) -> float:
        """计算利润率"""
        if self.price == 0:
            return 0.0
        return round(((self.price - self.cost) / self.price) * 100, 2)

    def calculate_profit_amount(self) -> float:
        """计算利润金额"""
        return round(self.price - self.cost, 2)

    def is_profitable(self) -> bool:
        """判断是否盈利"""
        return self.price > self.cost

    def apply_discount(self, discount_percent: float) -> "ProductPrice":
        """应用折扣"""
        if discount_percent < 0 or discount_percent > 100:
            raise ValueError("折扣百分比必须在0-100之间")
        discounted_price = self.price * (1 - discount_percent / 100)
        return ProductPrice(price=round(discounted_price, 2), cost=self.cost)
