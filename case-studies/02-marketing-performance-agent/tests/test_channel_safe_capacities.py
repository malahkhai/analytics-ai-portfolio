
"""Test channel investment capacities against campaign headroom."""

import unittest
from decimal import Decimal
from unittest.mock import patch

from src.budget_comparison import (
    _manual_campaign_plan,
    channel_safe_capacities,
)
from src.streamlit_budget_adapter import (
    load_inputs,
    channel_capacities,
    compare,
)


class ChannelCapacityTests(unittest.TestCase):

    def test_channel_capacity_matches_manual_allocation_limit(self):
        """Check channel capacity aggregation using controlled inputs."""

        campaigns = [
            {"campaign_id": "C001", "channel": "Paid Search"},
            {"campaign_id": "C002", "channel": "Paid Search"},
            {"campaign_id": "C003", "channel": "Retail Media"},
        ]

        headroom = {
            "C001": Decimal("100.00"),
            "C002": Decimal("200.00"),
            "C003": Decimal("50.00"),
        }

        eligible = ["Paid Search", "Retail Media"]

        with patch(
            "src.budget_comparison._safe_headroom",
            return_value=headroom,
        ):
            capacities = channel_safe_capacities(
                campaigns,
                None,
                None,
                None,
                None,
                eligible,
            )

        self.assertEqual(
            capacities["Paid Search"],
            Decimal("300.00"),
        )

        self.assertEqual(
            capacities["Retail Media"],
            Decimal("50.00"),
        )

        # Existing engine must reject allocations above capacity.
        with self.assertRaisesRegex(ValueError, "safe capacity"):
            _manual_campaign_plan(
                campaigns,
                {"Paid Search": "300.01"},
                headroom,
                eligible,
                Decimal("1000.00"),
            )

    def test_adapter_enforces_real_channel_capacity(self):
        """Check the adapter using the real synthetic case-study data."""

        data = load_inputs()
        eligible = ["Paid Search", "Retail Media"]

        capacities = channel_capacities(data, eligible)

        self.assertEqual(set(capacities), set(eligible))

        for value in capacities.values():
            self.assertIsInstance(value, Decimal)
            self.assertGreater(value, Decimal("0.00"))

        paid_search_limit = capacities["Paid Search"]

        self.assertLess(
            paid_search_limit,
            Decimal("150000.00"),
        )

        # A real comparison must reject one cent above safe capacity.
        with self.assertRaisesRegex(ValueError, "safe capacity"):
            compare(
                data,
                150000,
                eligible,
                {
                    "Paid Search": str(
                        paid_search_limit + Decimal("0.01")
                    )
                },
                "contribution",
            )


if __name__ == "__main__":
    unittest.main()
