"""Static layout guardrails: the new navigation must remain functional."""
from pathlib import Path
import unittest

HTML = Path(__file__).resolve().parents[1] / "dashboard" / "index.html"

class DashboardLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = HTML.read_text(encoding="utf-8")
        cls.body = cls.page.split("<main>", 1)[1].split("</main>", 1)[0]

    def test_all_bank_cards_keep_their_container_and_behavior(self):
        self.assertEqual(self.body.count('id="banks"'), 1)
        self.assertIn("box.querySelectorAll('[data-bank]')", self.page)
        self.assertIn("const r=rowsFor(b)[meeting]", self.page)

    def test_removed_panels_do_not_return(self):
        for needle in ('class="meeting-selector"', 'data-meeting="0"',
                       'id="historyChart"', 'Historische Hike-Wahrscheinlichkeit'):
            self.assertNotIn(needle, self.body)

    def test_bank_strip_precedes_analysis(self):
        self.assertLess(self.body.index('class="bank-sidebar"'),
                        self.body.index('class="analysis-area"'))
        self.assertIn('position:sticky;top:0', self.page)
        self.assertIn('flex-direction:row;flex-wrap:nowrap', self.page)
        self.assertIn('overflow-x:auto', self.page)

    def test_dashboard_updates_only_after_explicit_user_click(self):
        self.assertIn('id="installDashboardUpdate"',self.page)
        self.assertIn('id="dashboardUpdateFile"',self.page)
        self.assertIn('id="refreshLocalData"',self.page)
        self.assertIn('/api/install-update',self.page)
        self.assertNotIn('window.setInterval(check,30000)',self.page)
        self.assertNotIn('window.location.replace(',self.page)

    def test_top_analysis_panels_are_side_by_side(self):
        main = self.body
        self.assertIn('class="top-analytics-grid"', main)
        start = main.index('class="top-analytics-grid"')
        repricing = main.index('class="panel repricing-panel"', start)
        paths = main.index('class="panel path-panel"', repricing)
        fx = main.index('id="repricingFX"', paths)
        self.assertLess(repricing, paths)
        self.assertLess(paths, fx)
        self.assertEqual(main.count('class="panel path-panel"'), 1)
        self.assertIn('grid-template-columns:minmax(0,1.3fr) minmax(0,1fr)', self.page)
        self.assertIn('@media(max-width:1000px)', self.page)

    def test_repricing_and_comparison_controls_remain(self):
        for needle in ('id="repricingHeatmap"', 'id="repricingSummary"',
                       'data-period-weeks="3"', 'data-reprice-horizon="3"'):
            self.assertIn(needle, self.body)

    def test_vertical_ranking_and_week_controls(self):
        main = self.body
        self.assertIn('class="repricing-filter-rail"', main)
        self.assertLess(main.index('class="repricing-filter-rail"'),main.index('class="panel repricing-panel"'))
        self.assertIn('class="filter-stack"', main)
        for month in (3,6,9,12):
            self.assertIn(f'data-reprice-horizon="{month}"',main)
        for weeks in (1,2,3,4,6,8):
            self.assertIn(f'data-period-weeks="{weeks}"',main)
        self.assertIn('flex-direction:column',self.page)

    def test_sticky_filters_span_entire_analysis_area(self):
        main=self.body
        self.assertIn('<div class="analysis-area">\n<aside class="repricing-filter-rail"',main)
        self.assertIn('<div class="analysis-content">',main)
        self.assertLess(main.index('class="repricing-filter-rail"'),main.index('class="analysis-content"'))
        self.assertIn('.analysis-area>.repricing-filter-rail{\n position:sticky;',self.page)
        self.assertIn('top:calc(var(--bank-strip-height, 170px) + 10px)',self.page)
        self.assertIn('new ResizeObserver(sync).observe(strip)',self.page)
        self.assertIn('max-height:calc(100dvh - var(--bank-strip-height, 170px) - 20px)',self.page)

    def test_bank_metadata_only_on_hover(self):
        self.assertIn('title="\'+esc(source+',self.page)
        self.assertIn('title="\'+esc(hover)',self.page)
        self.assertNotIn('bank-history-title',self.page)
        self.assertNotIn('<div class="small">\'+esc(source)',self.page)

    def test_rbnz_b2_independent_official_rates_panel(self):
        self.assertIn('id="rbnzB2Rates"',self.body)
        self.assertIn('id="rbnzB2AsOf"',self.body)
        self.assertIn('rbnz_b2_latest.json',self.page)
        self.assertIn('Keine Meeting-Wahrscheinlichkeiten und kein OCR-Repricing',self.page)
        self.assertIn('2026-12-30-bank-history-meeting-match-1',self.page)

    def test_historical_probability_bar_replaces_delta_heatmap(self):
        self.assertIn('function historicalProbabilityBar(b,meetingDate)',self.page)
        self.assertIn('historicalProbabilityBar(b,r.meeting_date)',self.page)
        self.assertIn('historyFor(b,meetingDate)',self.page)
        self.assertIn('Math.abs(x.t-target)<=within',self.page)
        self.assertIn('const within=3*86400000',self.page)
        self.assertIn('tatsächlich '+ "'+actualDays+'" + ' Tage zurück',self.page)
        self.assertIn('bank-history-bar',self.page)
        self.assertIn('Kein Vergleich um ',self.page)
        self.assertNotIn('bankDeltaHeatmap(',self.page)
        self.assertNotIn('bank-delta-grid',self.page)
        self.assertNotIn('id="repricingMeetings"',self.body)
        self.assertNotIn('id="weeklyCurve"',self.body)

if __name__ == "__main__":
    unittest.main()

