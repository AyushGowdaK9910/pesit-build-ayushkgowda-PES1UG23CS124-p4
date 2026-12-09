"""Run: python3 -m unittest -v"""
import unittest

from app import create_app


class ServiceabilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    def get(self, **params):
        r = self.client.get("/serviceability", query_string=params)
        return r.status_code, r.get_json()

    def test_cod_allowed_within_limit(self):
        s, b = self.get(pincode="560067", cod_amount="1200")
        self.assertEqual(s, 200)
        self.assertTrue(b["serviceable"]); self.assertTrue(b["cod_allowed"])
        self.assertIsNone(b["reason"])

    def test_amount_equal_to_limit_is_allowed(self):
        s, b = self.get(pincode="560020", cod_amount="5000")
        self.assertTrue(b["cod_allowed"])

    def test_amount_over_limit(self):
        s, b = self.get(pincode="560020", cod_amount="5001")
        self.assertTrue(b["serviceable"]); self.assertFalse(b["cod_allowed"])
        self.assertIn("exceeds", b["reason"])

    def test_serviceable_but_cod_disabled(self):
        s, b = self.get(pincode="560014", cod_amount="100")
        self.assertTrue(b["serviceable"]); self.assertFalse(b["cod_allowed"])
        self.assertIn("not available", b["reason"])

    def test_not_serviceable_overrides_cod_flag(self):
        # 560023 is N serviceable but Y cod in the CSV
        s, b = self.get(pincode="560023", cod_amount="100")
        self.assertFalse(b["serviceable"]); self.assertFalse(b["cod_allowed"])

    def test_not_serviceable_hides_max_cod(self):
        # CSV has max_cod=25000 for 560023, but we don't deliver there
        s, b = self.get(pincode="560023", cod_amount="500")
        self.assertIsNone(b["max_cod"])

    def test_unknown_pincode(self):
        s, b = self.get(pincode="560034", cod_amount="1200")
        self.assertEqual(s, 200)
        self.assertFalse(b["serviceable"]); self.assertIn("not in our", b["reason"])

    def test_duplicate_pincode_uses_restrictive_row(self):
        s, b = self.get(pincode="411001", cod_amount="100")
        self.assertTrue(b["serviceable"]); self.assertFalse(b["cod_allowed"])

    def test_blank_max_cod_means_no_cod(self):
        s, b = self.get(pincode="411045", cod_amount="100")
        self.assertTrue(b["serviceable"]); self.assertFalse(b["cod_allowed"])
        self.assertIn("not configured", b["reason"])

    def test_no_amount_reports_cod_availability(self):
        s, b = self.get(pincode="560067")
        self.assertTrue(b["cod_allowed"]); self.assertEqual(b["max_cod"], 10000)

    def test_bad_inputs(self):
        for params in ({}, {"pincode": "56006"}, {"pincode": "056006"}, {"pincode": "abcdef"},
                       {"pincode": "560067", "cod_amount": "abc"},
                       {"pincode": "560067", "cod_amount": "-5"},
                       {"pincode": "560067", "cod_amount": "0"},
                       {"pincode": "560067", "cod_amount": "nan"}):
            s, b = self.get(**params)
            self.assertEqual(s, 400, params); self.assertIn("error", b)

    def test_whitespace_trimmed(self):
        s, b = self.get(pincode=" 560067 ", cod_amount=" 1200 ")
        self.assertEqual(s, 200); self.assertTrue(b["cod_allowed"])


if __name__ == "__main__":
    unittest.main()
