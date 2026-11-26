"""congress_trades 파서 테스트 (네트워크 없이 샘플 텍스트로)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from congress_trades import iso, parse_index, parse_ptr_text  # noqa: E402

# `pdftotext -layout`이 내는 형태를 흉내 낸 PTR 본문 (금액이 다음 줄로 넘어가는 경우 포함)
SAMPLE = """
Name:            Hon. Jane Doe
Status:          Member
State/District:  CA11

ID   Owner Asset                                      Transaction Date        Notification Amount
                                                      Type                    Date
     SP    NVIDIA Corporation - Common Stock (NVDA)   P       10/01/2026      10/05/2026   $1,000,001 -
           [ST]                                                                            $5,000,000
           F     S     : New
           D          : Purchased 50 call options with a strike price of $120 and an expiration date of 1/16/2027.

           Apple Inc. - Common Stock (AAPL) [ST]      S (partial) 11/02/2026 11/03/2026    $15,001 - $50,000

* For the complete list of asset type abbreviations, please visit https://fd.house.gov/reference/asset-type-codes.aspx.
Digitally Signed: Hon. Jane Doe , 11/20/2026
"""

INDEX_XML = b"""<?xml version="1.0"?>
<FinancialDisclosure>
  <Member><Prefix>Hon.</Prefix><Last>Doe</Last><First>Jane</First><Suffix/><FilingType>P</FilingType>
    <StateDst>CA11</StateDst><Year>2026</Year><FilingDate>11/20/2026</FilingDate><DocID>20030001</DocID></Member>
  <Member><Prefix>Hon.</Prefix><Last>Roe</Last><First>Rick</First><Suffix/><FilingType>O</FilingType>
    <StateDst>TX02</StateDst><Year>2026</Year><FilingDate>5/15/2026</FilingDate><DocID>10070002</DocID></Member>
</FinancialDisclosure>"""


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.res = parse_ptr_text(SAMPLE, filed="2026-11-20")
        self.rows = self.res["rows"]

    def test_header(self):
        self.assertEqual(self.res["name"], "Hon. Jane Doe")
        self.assertEqual(self.res["district"], "CA11")

    def test_two_trades(self):
        self.assertEqual([r["ticker"] for r in self.rows], ["NVDA", "AAPL"])

    def test_spouse_purchase_with_wrapped_amount_and_option(self):
        r = self.rows[0]
        self.assertEqual((r["owner_name"], r["type_name"], r["date"]), ("spouse", "purchase", "2026-10-01"))
        self.assertEqual((r["amount_low"], r["amount_high"]), (1000001, 5000000))
        self.assertEqual(r["asset_type"], "ST")
        self.assertEqual(r["option"]["kind"], "call")
        self.assertEqual(r["option"]["strike"], 120.0)
        self.assertEqual(r["days_to_disclose"], 50)
        self.assertTrue(r["late"])  # 45일 초과

    def test_partial_sale(self):
        r = self.rows[1]
        self.assertEqual((r["owner_name"], r["type_name"]), ("self", "partial sale"))
        self.assertEqual(r["asset"], "Apple Inc. - Common Stock")
        self.assertFalse(r["late"])


class IndexTest(unittest.TestCase):
    def test_parse_index(self):
        rows = parse_index(INDEX_XML, 2026)
        self.assertEqual(len(rows), 2)
        ptr = [r for r in rows if r["type"] == "P"][0]
        self.assertEqual(ptr["name"], "Hon. Jane Doe")
        self.assertEqual(ptr["filed"], "2026-11-20")
        self.assertTrue(ptr["url"].endswith("/ptr-pdfs/2026/20030001.pdf"))

    def test_iso(self):
        self.assertEqual(iso("8/1/26"), "2026-08-01")
        self.assertIsNone(iso("13/40/2026"))


if __name__ == "__main__":
    unittest.main()
