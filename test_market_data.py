import unittest
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from poster_generator.market import MarketDataError, MarketData, Mover, validate_market_data


class MarketValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = MarketData(
            market_date=date(2026, 10, 1), nepse_index=Decimal("2500"),
            index_change=Decimal("10"), index_change_percent=Decimal("0.4"),
            total_turnover=Decimal("1000000"), total_traded_shares=None,
            total_transactions=None, traded_companies=1,
            top_gainer=Mover("AAA", "Company A", Decimal("100"), Decimal("10")),
            top_loser=Mover("BBB", "Company B", Decimal("80"), Decimal("-5")),
            source="unit test only", source_url="https://example.invalid",
            generated_at=datetime(2026, 10, 1, 15, 15, tzinfo=ZoneInfo("Asia/Kathmandu")),
        )

    def test_accepts_current_date_and_valid_movers(self):
        validate_market_data(self.data, date(2026, 10, 1))

    def test_rejects_stale_market_date(self):
        with self.assertRaises(MarketDataError):
            validate_market_data(self.data, date(2026, 10, 2))

    def test_rejects_loser_reported_as_gainer(self):
        invalid = self.data.__class__(**{**self.data.__dict__, "top_gainer": Mover("AAA", "Company A", Decimal("100"), Decimal("-1"))})
        with self.assertRaises(MarketDataError):
            validate_market_data(invalid, date(2026, 10, 1))


if __name__ == "__main__":
    unittest.main()
