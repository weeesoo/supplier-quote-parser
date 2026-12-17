import unittest

from quote_parser.landed import compute_landed, landed_per_carton
from quote_parser.models import Assumptions, LineItem, Quote


def make_quote(currency="EGP", incoterm="EXW"):
    return Quote(supplier="Test", currency=currency, incoterm=incoterm, source=None)  # type: ignore[arg-type]


def make_item(price=100.0, basis=25.0, cbm=None):
    return LineItem(sku="T-1", name="فلفل أسود", unit_label="carton", basis_kg=basis, price=price, cbm_per_unit=cbm)


def base_assumptions(**overrides):
    assumptions = Assumptions(
        base_currency="EGP",
        fx_rates={"EGP": 1.0, "USD": 50.0},
        order_kg=1000.0,
        freight_per_kg_usd=0.5,
        freight_per_cbm_usd=100.0,
        insurance_pct=0.01,
        clearance_fee=1000.0,
        inland_fee=0.0,
        inspection_fee=0.0,
        losses_pct=0.0,
        duty_default=0.10,
        duty_by_category={"spices": 0.02},
    )
    for key, value in overrides.items():
        setattr(assumptions, key, value)
    return assumptions


class LandedCostTests(unittest.TestCase):
    def test_hand_computed_exw(self):
        landed = compute_landed(make_item(), make_quote(), base_assumptions())
        self.assertAlmostEqual(landed.exw_per_kg, 4.0)          # 100 / 25
        self.assertAlmostEqual(landed.freight_per_kg, 25.0)     # 0.5 USD * 50
        self.assertAlmostEqual(landed.insurance_per_kg, 0.29)   # 1% of 29.00
        self.assertAlmostEqual(landed.duty_per_kg, 2.929)       # 10% of CIF
        self.assertAlmostEqual(landed.fixed_per_kg, 1.0)        # 1000 over 1000 kg
        self.assertAlmostEqual(landed.total_per_kg, 33.219, places=3)

    def test_cif_already_paid_the_freight(self):
        landed = compute_landed(make_item(), make_quote(incoterm="CIF"), base_assumptions())
        self.assertAlmostEqual(landed.freight_per_kg, 0.0)
        self.assertAlmostEqual(landed.total_per_kg, 5.444, places=3)

    def test_ddp_already_paid_duty_and_freight(self):
        landed = compute_landed(make_item(), make_quote(incoterm="DDP"), base_assumptions())
        self.assertAlmostEqual(landed.freight_per_kg, 0.0)
        self.assertAlmostEqual(landed.duty_per_kg, 0.0)
        self.assertAlmostEqual(landed.total_per_kg, 5.04, places=3)

    def test_category_override(self):
        plain = compute_landed(make_item(), make_quote(), base_assumptions())
        spices = compute_landed(make_item(), make_quote(), base_assumptions(), category="spices")
        self.assertLess(spices.total_per_kg, plain.total_per_kg)

    def test_volume_based_freight(self):
        landed = compute_landed(make_item(cbm=0.05), make_quote(), base_assumptions())
        # 0.05 CBM * 100 USD * 50 / 25 kg = 10 per kg
        self.assertAlmostEqual(landed.freight_per_kg, 10.0)

    def test_currency_conversion(self):
        landed = compute_landed(make_item(), make_quote(currency="USD"), base_assumptions())
        self.assertAlmostEqual(landed.exw_per_kg, 200.0)        # 4 USD * 50

    def test_missing_fx_rate_is_loud(self):
        with self.assertRaises(KeyError):
            compute_landed(make_item(), make_quote(currency="SAR"), base_assumptions())

    def test_losses_add_up(self):
        landed = compute_landed(make_item(), make_quote(), base_assumptions(losses_pct=0.1))
        self.assertGreater(landed.losses_per_kg, 0)

    def test_per_carton(self):
        landed = compute_landed(make_item(), make_quote(), base_assumptions())
        self.assertAlmostEqual(landed_per_carton(make_item(), landed), landed.total_per_kg * 25, places=1)


if __name__ == "__main__":
    unittest.main()
