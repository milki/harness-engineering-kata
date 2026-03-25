import time as _time
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class Reservation:
    reservation_id: str
    customer: str
    sku: str
    qty: int
    expires_at: float


class Inventory:
    """Tracks on-hand stock, reservations, and pricing for warehouse SKUs."""

    def __init__(self):
        self.stock: dict[str, int] = {}
        self.reserved: dict[str, int] = {}
        self.prices: dict[str, float] = {}

    def on_hand(self, sku: str) -> int:
        return self.stock.get(sku, 0)

    def reserved_qty(self, sku: str) -> int:
        return self.reserved.get(sku, 0)

    def available(self, sku: str) -> int:
        return self.on_hand(sku) - self.reserved_qty(sku)

    def price_of(self, sku: str) -> float:
        return self.prices.get(sku, 0.0)

    def receive(self, sku: str, qty: int):
        self.stock[sku] = self.on_hand(sku) + qty

    def ship(self, sku: str, qty: int):
        self.stock[sku] = self.on_hand(sku) - qty

    def hold(self, sku: str, qty: int):
        self.reserved[sku] = self.reserved_qty(sku) + qty

    def release_hold(self, sku: str, qty: int):
        self.reserved[sku] = self.reserved_qty(sku) - qty

    def low_stock_skus(self, threshold: int = 5) -> list[str]:
        return [sku for sku, qty in self.stock.items() if qty < threshold]


class OrderBook:
    """Manages orders and their lifecycle states."""

    def __init__(self, start_number: int = 1001):
        self._next_number = start_number
        self.statuses: dict[str, str] = {}
        self.skus: dict[str, str] = {}
        self.quantities: dict[str, int] = {}

    def place(self, sku: str, qty: int, status: str) -> str:
        order_id = f"O{self._next_number}"
        self._next_number += 1
        self.statuses[order_id] = status
        self.skus[order_id] = sku
        self.quantities[order_id] = qty
        return order_id

    def status_of(self, order_id: str) -> Optional[str]:
        return self.statuses.get(order_id)

    def sku_of(self, order_id: str) -> str:
        return self.skus[order_id]

    def qty_of(self, order_id: str) -> int:
        return self.quantities.get(order_id, 0)

    def set_status(self, order_id: str, status: str):
        self.statuses[order_id] = status

    def shipped_count(self) -> int:
        return sum(1 for s in self.statuses.values() if s == "SHIPPED")

    def backorder_count(self) -> int:
        return sum(1 for s in self.statuses.values() if s == "BACKORDER")

    def cancelled_count(self) -> int:
        return sum(1 for s in self.statuses.values() if s.startswith("CANCELLED"))


class WarehouseDeskApp:
    def __init__(self, time_provider: Optional[Callable[[], float]] = None):
        self.inventory = Inventory()
        self.orders = OrderBook()
        self.event_log: list[str] = []
        self.cash_balance: float = 0.0
        self._next_reservation_number: int = 1001
        self.reservations: dict[str, Reservation] = {}
        self._time_provider = time_provider or _time.time

        self._dispatch = {
            "RECV": self._receive_stock,
            "SELL": self._place_sell_order,
            "CANCEL": self._cancel_order,
            "COUNT": self._count_stock,
            "RESERVE": self._reserve_stock,
            "CONFIRM": self._confirm_reservation,
            "RELEASE": self._release_reservation,
            "DUMP": self._dump_state,
        }

    def seed_data(self):
        self.inventory.stock = {
            "PEN-BLACK": 40, "PEN-BLUE": 25, "NOTE-A5": 15, "STAPLER": 4,
        }
        self.inventory.reserved = {
            "PEN-BLACK": 0, "PEN-BLUE": 0, "NOTE-A5": 0, "STAPLER": 0,
        }
        self.inventory.prices = {
            "PEN-BLACK": 1.5, "PEN-BLUE": 1.6, "NOTE-A5": 4.0, "STAPLER": 12.0,
        }
        self.cash_balance = 300.0
        self.orders = OrderBook()

    def run_demo_day(self):
        commands = [
            "RECV;NOTE-A5;5;2.20",
            "SELL;alice;PEN-BLACK;10",
            "SELL;bob;STAPLER;5",
            "CANCEL;O1002",
            "COUNT;STAPLER",
            "SELL;carol;STAPLER;2",
            "SELL;dan;NOTE-A5;14",
            "COUNT;NOTE-A5",
            "DUMP",
        ]
        for command in commands:
            self.process_line(command)
        self.print_end_of_day_report()

    def process_line(self, line: str):
        self._expire_reservations()
        parts = line.split(";")
        handler = self._dispatch.get(parts[0])
        if handler:
            handler(parts)
        else:
            self.event_log.append(f"unknown command: {line}")

    def _expire_reservations(self):
        now = self._time_provider()
        expired = [
            rid for rid, r in self.reservations.items()
            if now >= r.expires_at
        ]
        for rid in expired:
            r = self.reservations.pop(rid)
            self.inventory.release_hold(r.sku, r.qty)
            self.event_log.append(
                f"reservation {rid} expired for {r.customer} sku={r.sku} qty={r.qty}"
            )

    def _receive_stock(self, parts: list[str]):
        sku = parts[1]
        qty = int(parts[2].strip())
        unit_cost = float(parts[3].strip())
        self.inventory.receive(sku, qty)
        self.cash_balance -= qty * unit_cost
        self.event_log.append(f"received {qty} of {sku} at {unit_cost}")

    def _place_sell_order(self, parts: list[str]):
        customer, sku = parts[1], parts[2]
        qty = int(parts[3].strip())

        if self.inventory.available(sku) < qty:
            order_id = self.orders.place(sku, qty, "BACKORDER")
            self.event_log.append(
                f"order {order_id} backordered for {customer} sku={sku} qty={qty}"
            )
            return

        self.inventory.ship(sku, qty)
        order_total = self.inventory.price_of(sku) * qty
        self.cash_balance += order_total
        order_id = self.orders.place(sku, qty, "SHIPPED")
        self.event_log.append(
            f"order {order_id} shipped to {customer} amount={order_total}"
        )

    def _cancel_order(self, parts: list[str]):
        order_id = parts[1]
        status = self.orders.status_of(order_id)

        if status is None:
            self.event_log.append(
                f"cannot cancel {order_id} because it does not exist"
            )
            return

        if status == "BACKORDER":
            self.orders.set_status(order_id, "CANCELLED")
            self.event_log.append(f"cancelled backorder {order_id}")
            return

        if status == "SHIPPED":
            sku = self.orders.sku_of(order_id)
            qty = self.orders.qty_of(order_id)
            self.inventory.receive(sku, qty)
            self.cash_balance -= self.inventory.price_of(sku) * qty
            self.orders.set_status(order_id, "CANCELLED_AFTER_SHIP")
            self.event_log.append(
                f"cancelled shipped order {order_id} with restock"
            )
            return

        self.event_log.append(
            f"order {order_id} could not be cancelled from state {status}"
        )

    def _count_stock(self, parts: list[str]):
        sku = parts[1]
        self.event_log.append(
            f"count {sku} onHand={self.inventory.on_hand(sku)} "
            f"reserved={self.inventory.reserved_qty(sku)} "
            f"available={self.inventory.available(sku)}"
        )

    def _reserve_stock(self, parts: list[str]):
        customer, sku = parts[1], parts[2]
        qty = int(parts[3].strip())
        minutes = int(parts[4].strip())

        if self.inventory.available(sku) < qty:
            self.event_log.append(
                f"cannot reserve {qty} of {sku} for {customer}: "
                f"insufficient stock (available={self.inventory.available(sku)})"
            )
            return

        reservation_id = f"R{self._next_reservation_number}"
        self._next_reservation_number += 1
        expires_at = self._time_provider() + minutes * 60
        self.reservations[reservation_id] = Reservation(
            reservation_id=reservation_id,
            customer=customer,
            sku=sku,
            qty=qty,
            expires_at=expires_at,
        )
        self.inventory.hold(sku, qty)
        self.event_log.append(
            f"reservation {reservation_id} created for {customer} "
            f"sku={sku} qty={qty} expires_in={minutes}min"
        )

    def _confirm_reservation(self, parts: list[str]):
        reservation_id = parts[1]
        reservation = self.reservations.pop(reservation_id, None)

        if reservation is None:
            self.event_log.append(
                f"reservation {reservation_id} not found or already completed"
            )
            return

        sku, qty = reservation.sku, reservation.qty
        self.inventory.release_hold(sku, qty)
        self.inventory.ship(sku, qty)
        order_total = self.inventory.price_of(sku) * qty
        self.cash_balance += order_total
        order_id = self.orders.place(sku, qty, "SHIPPED")
        self.event_log.append(
            f"reservation {reservation_id} confirmed as order {order_id} "
            f"shipped to {reservation.customer} amount={order_total}"
        )

    def _release_reservation(self, parts: list[str]):
        reservation_id = parts[1]
        reservation = self.reservations.pop(reservation_id, None)

        if reservation is None:
            self.event_log.append(
                f"reservation {reservation_id} not found or already completed"
            )
            return

        self.inventory.release_hold(reservation.sku, reservation.qty)
        self.event_log.append(
            f"reservation {reservation_id} released for {reservation.customer} "
            f"sku={reservation.sku} qty={reservation.qty}"
        )

    def _dump_state(self, _parts: list[str]):
        print("---- dump ----")
        print(f"stock={self.inventory.stock}")
        print(f"reserved={self.inventory.reserved}")
        print(f"orders={self.orders.statuses}")
        print(f"cashBalance={self.cash_balance}")
        print(f"reservations={list(self.reservations.keys())}")

    def print_end_of_day_report(self):
        print()
        print("==== end of day ====")
        print(f"orders shipped: {self.orders.shipped_count()}")
        print(f"orders backordered: {self.orders.backorder_count()}")
        print(f"orders cancelled: {self.orders.cancelled_count()}")
        print(f"cash balance: {self.cash_balance:.2f}")
        print(f"low stock skus: {self.inventory.low_stock_skus()}")
        print()
        print("events:")
        for event in self.event_log:
            print(f" - {event}")
