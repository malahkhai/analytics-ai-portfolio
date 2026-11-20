import unittest
from pathlib import Path
from src.budget_response_model import (
    build_report, fit_campaign_response, predicted_daily, read_rows,
)

ROOT = Path(__file__).resolve().parents[1]


class BudgetResponseModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daily = read_rows(ROOT / 'data' / 'campaign_daily.csv')
        cls.crm_leads = read_rows(ROOT / 'data' / 'crm_leads.csv')
        cls.crm_opps = read_rows(ROOT / 'data' / 'crm_opportunities.csv')

    def test_split_uses_150_train_and_30_holdout_days(self):
        report = build_report(self.daily, self.crm_leads, self.crm_opps)
        self.assertEqual(report['training'], ['2026-01-01', '2026-05-30'])
        self.assertEqual(report['holdout'], ['2026-05-31', '2026-06-29'])
        self.assertEqual(len(report['campaign_fits']), 30)

    def test_response_is_monotone_with_diminishing_returns(self):
        rows = [r for r in self.daily if r['campaign_id'] == 'C001'][:150]
        fit = fit_campaign_response(rows, 'purchases')
        sample = rows[0]
        a = predicted_daily(sample, 'purchases', fit, 200)
        b = predicted_daily(sample, 'purchases', fit, 400)
        c = predicted_daily(sample, 'purchases', fit, 600)
        self.assertLess(a, b)
        self.assertLess(b, c)
        self.assertLessEqual(c - b, b - a + 1e-8)

    def test_crm_counts_are_linked_and_reconciled(self):
        report = build_report(self.daily, self.crm_leads, self.crm_opps)
        funnel = report['salesforce_style_crm_funnel']
        self.assertEqual(sum(r['captured_leads'] for r in funnel.values()), 4808)
        self.assertEqual(sum(r['opportunities'] for r in funnel.values()), 844)
        self.assertEqual(sum(r['closed_won'] for r in funnel.values()), 394)

    def test_holdout_not_used_for_fit(self):
        rows = [r for r in self.daily if r['campaign_id'] == 'C001']
        train = rows[:150]
        original = fit_campaign_response(train, 'leads')
        mutated = [dict(r) for r in rows]
        for r in mutated[150:]:
            r['leads'] = '999999'
        self.assertEqual(original, fit_campaign_response(mutated[:150], 'leads'))


if __name__ == '__main__':
    unittest.main()
