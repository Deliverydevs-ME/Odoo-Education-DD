from odoo import fields
from odoo.tests import HttpCase, tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtDashboard(EduMgmtCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ali = cls._create_student('Ali Aslam', is_hafiz=True)
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls._enroll(cls.ali, cls.section_9a)
        cls._enroll(cls.sara, cls.section_9a)

    def test_every_installed_section_builds(self):
        Dashboard = self.env['edu.mgmt.dashboard']
        from odoo.addons.odoo_dd_education_management.models.edu_mgmt_dashboard import SECTION_KEYS
        today = fields.Date.today()
        for period in ('today', 'week', 'month', 'last_month', 'quarter', 'session'):
            start, end, prev_start, prev_end, label = Dashboard._period_range(period, today, self.year, False, False)
            self.assertLessEqual(start, end)
            self.assertLess(prev_start, start)
        start, end, prev_start, prev_end, label = Dashboard._period_range('session', today, self.year, False, False)
        ctx = {'year': self.year, 'campus': self.env['edu.mgmt.campus'], 'today': today,
               'currency': self.env.company.currency_id, 'start': start, 'end': end, 'prev_start': prev_start,
               'prev_end': prev_end, 'period': 'session', 'period_label': label, 'insights': []}
        for key in SECTION_KEYS:
            # call builders directly so that errors are not swallowed by get_dashboard_data
            section = getattr(Dashboard, f'_section_{key}')(ctx)
            if section:
                for k in section['kpis']:
                    self.assertIn('value', k)
                for ch in section.get('charts', []):
                    if ch['labels']:
                        self.assertEqual(len(ch['labels']), len(ch['datasets'][0]['data']), ch['id'])
                    if ch['drills']:
                        self.assertEqual(len(ch['drills']), len(ch['labels']), ch['id'])
                for tb in section.get('tables', []):
                    for row in tb['rows']:
                        self.assertEqual(len(row), len(tb['columns']), tb['id'])
                for mx in section.get('matrices', []):
                    self.assertEqual(len(mx['values']), len(mx['rows']), mx['id'])
        for ins in ctx['insights']:
            self.assertIn(ins['level'], ('danger', 'warning', 'info', 'success'))

    def test_overview_numbers_and_actions(self):
        data = self.env['edu.mgmt.dashboard'].get_dashboard_data(academic_year_id=self.year.id, period='session')
        custom = self.env['edu.mgmt.dashboard'].get_dashboard_data(period='custom', date_from='2040-05-01',
                                                                     date_to='2040-04-01')
        self.assertEqual((custom['filters']['date_from'], custom['filters']['date_to']), ('2040-04-01', '2040-05-01'))
        overview = next(s for s in data['sections'] if s['key'] == 'overview')
        values = {k['label']: k['value'] for k in overview['kpis']}
        self.assertEqual(values['Active Students'], 2)
        action = overview['kpis'][0]['action']
        self.assertEqual(self.env[action['res_model']].search_count(action['domain']), 2)
        gender = next(c for c in overview['charts'] if c['id'] == 'ov_gender')
        self.assertEqual(sum(gender['datasets'][0]['data']), 2)
        special = next(c for c in overview['charts'] if c['id'] == 'ov_special')
        self.assertEqual(dict(zip(special['labels'], special['datasets'][0]['data']))['Hafiz-e-Quran'], 1)
        self.assertEqual(data['filters']['academic_year_id'], self.year.id)

    def test_teacher_only_sees_allowed_sections(self):
        teacher = self.env['res.users'].create({
            'name': 'T Dash Teacher', 'login': 't_dash_teacher',
            'group_ids': [(6, 0, [self.env.ref('edu_mgmt_core.group_edu_teacher').id])]})
        data = self.env['edu.mgmt.dashboard'].with_user(teacher).get_dashboard_data()
        keys = [s['key'] for s in data['sections']]
        self.assertIn('overview', keys)
        self.assertNotIn('fees', keys)

    def test_dashboard_client_action_loads(self):
        self.authenticate('admin', 'admin')
        action = self.env.ref('edu_mgmt_dashboard.action_edu_mgmt_dashboard')
        self.start_tour(f'/odoo/action-{action.id}', 'edu_mgmt_dashboard_tour', login='admin')
