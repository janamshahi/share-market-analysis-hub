import tempfile
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

from poster_generator.market import MarketData, Mover
from poster_generator.renderer import generate_poster


class PosterRenderTests(unittest.TestCase):
    def test_generates_facebook_portrait_png(self):
        data = MarketData(
            market_date=date(2026, 10, 1), nepse_index=Decimal("2500"),
            index_change=Decimal("10"), index_change_percent=Decimal("0.4"),
            total_turnover=Decimal("1000000"), total_traded_shares=None,
            total_transactions=None, traded_companies=2,
            top_gainer=Mover("AAA", "Company A", Decimal("100"), Decimal("10")),
            top_loser=Mover("BBB", "Company B", Decimal("80"), Decimal("-5")),
            source="unit test only", source_url="https://example.invalid",
            generated_at=datetime(2026, 10, 1, 15, 15, tzinfo=ZoneInfo("Asia/Kathmandu")),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "poster.png"
            generate_poster(data, output)
            with Image.open(output) as image:
                self.assertEqual(image.size, (1080, 1350))
                self.assertEqual(image.format, "PNG")


if __name__ == "__main__":
    unittest.main()
