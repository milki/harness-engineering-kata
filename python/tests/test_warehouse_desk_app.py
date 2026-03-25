import time

from src.warehouse.warehouse_desk_app import WarehouseDeskApp


class TestRecvCommand:
    def test_recv_increases_stock(self):
        app = WarehouseDeskApp()
        app.process_line("RECV;WIDGET;10;2.00")
        assert app._stock["WIDGET"] == 10

    def test_recv_adds_to_existing_stock(self):
        app = WarehouseDeskApp()
        app._stock["WIDGET"] = 5
        app.process_line("RECV;WIDGET;10;2.00")
        assert app._stock["WIDGET"] == 15

    def test_recv_deducts_cost_from_cash(self):
        app = WarehouseDeskApp()
        app._cash_balance = 100.0
        app.process_line("RECV;WIDGET;10;2.00")
        assert app._cash_balance == 80.0

    def test_recv_logs_event(self):
        app = WarehouseDeskApp()
        app.process_line("RECV;WIDGET;10;2.00")
        assert app._event_log[-1] == "received 10 of WIDGET at 2.0"


class TestSellCommand:
    def test_sell_ships_when_stock_available(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 10
        app._price["PEN"] = 1.50
        app.process_line("SELL;alice;PEN;5")
        assert app._stock["PEN"] == 5
        assert app._order_status["O1001"] == "SHIPPED"

    def test_sell_adds_revenue_to_cash(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 10
        app._price["PEN"] = 1.50
        app._cash_balance = 100.0
        app.process_line("SELL;alice;PEN;5")
        assert app._cash_balance == 107.50

    def test_sell_backordered_when_insufficient_stock(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 2
        app._price["PEN"] = 1.50
        app.process_line("SELL;alice;PEN;5")
        assert app._stock["PEN"] == 2
        assert app._order_status["O1001"] == "BACKORDER"

    def test_sell_considers_reserved_stock(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 8
        app._price["PEN"] = 1.50
        app.process_line("SELL;alice;PEN;5")
        assert app._order_status["O1001"] == "BACKORDER"

    def test_sell_increments_order_number(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 20
        app._price["PEN"] = 1.50
        app.process_line("SELL;alice;PEN;5")
        app.process_line("SELL;bob;PEN;3")
        assert "O1001" in app._order_status
        assert "O1002" in app._order_status

    def test_sell_logs_shipped_event(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 10
        app._price["PEN"] = 1.50
        app.process_line("SELL;alice;PEN;5")
        assert "shipped" in app._event_log[-1]

    def test_sell_logs_backorder_event(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 1
        app._price["PEN"] = 1.50
        app.process_line("SELL;alice;PEN;5")
        assert "backordered" in app._event_log[-1]


class TestCancelCommand:
    def test_cancel_nonexistent_order(self):
        app = WarehouseDeskApp()
        app.process_line("CANCEL;O9999")
        assert "does not exist" in app._event_log[-1]

    def test_cancel_backorder(self):
        app = WarehouseDeskApp()
        app._order_status["O1001"] = "BACKORDER"
        app.process_line("CANCEL;O1001")
        assert app._order_status["O1001"] == "CANCELLED"

    def test_cancel_shipped_order_restocks(self):
        app = WarehouseDeskApp()
        app._order_status["O1001"] = "SHIPPED"
        app._order_sku["O1001"] = "PEN"
        app._order_qty["O1001"] = 5
        app._stock["PEN"] = 10
        app._price["PEN"] = 1.50
        app._cash_balance = 100.0
        app.process_line("CANCEL;O1001")
        assert app._stock["PEN"] == 15
        assert app._cash_balance == 92.50
        assert app._order_status["O1001"] == "CANCELLED_AFTER_SHIP"

    def test_cancel_already_cancelled_order(self):
        app = WarehouseDeskApp()
        app._order_status["O1001"] = "CANCELLED"
        app.process_line("CANCEL;O1001")
        assert "could not be cancelled" in app._event_log[-1]


class TestCountCommand:
    def test_count_reports_stock(self):
        app = WarehouseDeskApp()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 3
        app.process_line("COUNT;PEN")
        assert "onHand=10" in app._event_log[-1]
        assert "reserved=3" in app._event_log[-1]
        assert "available=7" in app._event_log[-1]

    def test_count_unknown_sku(self):
        app = WarehouseDeskApp()
        app.process_line("COUNT;UNKNOWN")
        assert "onHand=0" in app._event_log[-1]
        assert "available=0" in app._event_log[-1]


class TestUnknownCommand:
    def test_unknown_command_logged(self):
        app = WarehouseDeskApp()
        app.process_line("FOO;bar")
        assert "unknown command" in app._event_log[-1]


class TestSeedData:
    def test_seed_data_sets_stock(self):
        app = WarehouseDeskApp()
        app.seed_data()
        assert app._stock["PEN-BLACK"] == 40
        assert app._stock["PEN-BLUE"] == 25
        assert app._stock["NOTE-A5"] == 15
        assert app._stock["STAPLER"] == 4

    def test_seed_data_sets_prices(self):
        app = WarehouseDeskApp()
        app.seed_data()
        assert app._price["PEN-BLACK"] == 1.5
        assert app._price["STAPLER"] == 12.0

    def test_seed_data_sets_cash_balance(self):
        app = WarehouseDeskApp()
        app.seed_data()
        assert app._cash_balance == 300.0


class TestEndOfDayReport:
    def test_report_counts_order_statuses(self, capsys):
        app = WarehouseDeskApp()
        app._order_status = {
            "O1": "SHIPPED",
            "O2": "SHIPPED",
            "O3": "BACKORDER",
            "O4": "CANCELLED",
        }
        app.print_end_of_day_report()
        captured = capsys.readouterr()
        assert "orders shipped: 2" in captured.out
        assert "orders backordered: 1" in captured.out
        assert "orders cancelled: 1" in captured.out

    def test_report_shows_low_stock(self, capsys):
        app = WarehouseDeskApp()
        app._stock = {"PEN": 3, "STAPLER": 10}
        app.print_end_of_day_report()
        captured = capsys.readouterr()
        assert "PEN" in captured.out

    def test_report_prints_events(self, capsys):
        app = WarehouseDeskApp()
        app._event_log = ["something happened"]
        app.print_end_of_day_report()
        captured = capsys.readouterr()
        assert "something happened" in captured.out


class TestDumpCommand:
    def test_dump_prints_state(self, capsys):
        app = WarehouseDeskApp()
        app._stock = {"PEN": 5}
        app._reserved = {"PEN": 2}
        app._cash_balance = 50.0
        app.process_line("DUMP")
        captured = capsys.readouterr()
        assert "---- dump ----" in captured.out
        assert "PEN" in captured.out
        assert "50.0" in captured.out


class TestRunDemoDay:
    def test_run_demo_day_completes(self, capsys):
        app = WarehouseDeskApp()
        app.seed_data()
        app.run_demo_day()
        captured = capsys.readouterr()
        assert "end of day" in captured.out
        assert len(app._event_log) > 0


def _make_app(now=0.0):
    """Create an app with a controllable clock starting at `now`."""
    current_time = [now]

    def clock():
        return current_time[0]

    app = WarehouseDeskApp(time_provider=clock)

    def advance(seconds):
        current_time[0] += seconds

    return app, advance


class TestReserveCommand:
    def test_reserve_creates_reservation(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        assert "R1001" in app._event_log[-1]

    def test_reserve_increments_reserved_count(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        assert app._reserved["PEN"] == 3

    def test_reserve_does_not_change_on_hand_stock(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        assert app._stock["PEN"] == 10

    def test_reserve_fails_when_insufficient_available_stock(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 8
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;5;30")
        assert app._reserved["PEN"] == 8
        assert "insufficient" in app._event_log[-1].lower() or "cannot" in app._event_log[-1].lower()

    def test_reserve_increments_reservation_ids(self):
        app, _ = _make_app()
        app._stock["PEN"] = 20
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("RESERVE;bob;PEN;2;30")
        assert any("R1001" in e for e in app._event_log)
        assert any("R1002" in e for e in app._event_log)

    def test_reserve_tracks_customer(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        assert any("alice" in e for e in app._event_log)

    def test_multiple_reserves_accumulate_reserved(self):
        app, _ = _make_app()
        app._stock["PEN"] = 20
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("RESERVE;bob;PEN;5;30")
        assert app._reserved["PEN"] == 8


class TestConfirmCommand:
    def test_confirm_ships_reservation(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("CONFIRM;R1001")
        assert any("shipped" in e or "confirmed" in e for e in app._event_log)

    def test_confirm_decreases_reserved_and_stock(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("CONFIRM;R1001")
        assert app._reserved["PEN"] == 0
        assert app._stock["PEN"] == 7

    def test_confirm_adds_revenue(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app._cash_balance = 100.0
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("CONFIRM;R1001")
        assert app._cash_balance == 104.50

    def test_confirm_creates_shipped_order(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("CONFIRM;R1001")
        shipped_orders = [oid for oid, s in app._order_status.items() if s == "SHIPPED"]
        assert len(shipped_orders) == 1

    def test_confirm_nonexistent_reservation(self):
        app, _ = _make_app()
        app.process_line("CONFIRM;R9999")
        assert any("not found" in e.lower() or "does not exist" in e.lower() for e in app._event_log)

    def test_confirm_already_confirmed(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("CONFIRM;R1001")
        app.process_line("CONFIRM;R1001")
        assert any("already" in e.lower() or "not found" in e.lower() or "cannot" in e.lower()
                    for e in app._event_log[2:])


class TestReleaseCommand:
    def test_release_frees_reserved_stock(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("RELEASE;R1001")
        assert app._reserved["PEN"] == 0
        assert app._stock["PEN"] == 10

    def test_release_logs_event(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("RELEASE;R1001")
        assert any("release" in e.lower() for e in app._event_log)

    def test_release_nonexistent_reservation(self):
        app, _ = _make_app()
        app.process_line("RELEASE;R9999")
        assert any("not found" in e.lower() or "does not exist" in e.lower() for e in app._event_log)

    def test_release_already_released(self):
        app, _ = _make_app()
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;30")
        app.process_line("RELEASE;R1001")
        app.process_line("RELEASE;R1001")
        assert any("already" in e.lower() or "not found" in e.lower() or "cannot" in e.lower()
                    for e in app._event_log[2:])


class TestReservationExpiry:
    def test_expired_reservation_frees_stock(self):
        app, advance = _make_app(now=0.0)
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;1")  # 1 minute
        assert app._reserved["PEN"] == 3
        advance(61)  # advance past 1 minute
        app.process_line("COUNT;PEN")
        assert app._reserved["PEN"] == 0

    def test_unexpired_reservation_keeps_stock_reserved(self):
        app, advance = _make_app(now=0.0)
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;5")  # 5 minutes
        advance(60)  # only 1 minute
        app.process_line("COUNT;PEN")
        assert app._reserved["PEN"] == 3

    def test_expired_reservation_cannot_be_confirmed(self):
        app, advance = _make_app(now=0.0)
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;1")  # 1 minute
        advance(61)
        app.process_line("CONFIRM;R1001")
        assert app._stock["PEN"] == 10
        assert app._reserved["PEN"] == 0
        assert any("expired" in e.lower() or "not found" in e.lower() for e in app._event_log)

    def test_expiry_logs_event(self):
        app, advance = _make_app(now=0.0)
        app._stock["PEN"] = 10
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;1")
        advance(61)
        app.process_line("COUNT;PEN")
        assert any("expired" in e.lower() for e in app._event_log)

    def test_mixed_expired_and_active_reservations(self):
        app, advance = _make_app(now=0.0)
        app._stock["PEN"] = 20
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;3;1")   # expires at 60s
        advance(30)
        app.process_line("RESERVE;bob;PEN;5;5")     # expires at 330s
        advance(31)  # now at 61s, first should expire
        app.process_line("COUNT;PEN")
        assert app._reserved["PEN"] == 5

    def test_sell_sees_freed_stock_after_expiry(self):
        app, advance = _make_app(now=0.0)
        app._stock["PEN"] = 5
        app._reserved["PEN"] = 0
        app._price["PEN"] = 1.50
        app.process_line("RESERVE;alice;PEN;5;1")
        assert app._reserved["PEN"] == 5
        advance(61)
        app.process_line("SELL;bob;PEN;5")
        assert app._order_status["O1001"] == "SHIPPED"
