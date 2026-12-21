from datetime import timedelta

from odoo import fields
from odoo.http import Request
from odoo.tests import HttpCase, tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestAdmissionWebsite(EduMgmtCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        today = fields.Date.today()
        cls.register = cls.env['edu.mgmt.admission.register'].create({
            'name': 'T Online Admissions Class 9', 'academic_year_id': cls.year.id,
            'program_id': cls.program.id, 'class_id': cls.class_9.id,
            'date_start': today - timedelta(days=1), 'date_end': today + timedelta(days=10),
            'weight_test': 100, 'application_fee': 1500, 'test_venue': 'T Hall',
            'company_id': cls.env.ref('website.default_website').company_id.id,
            'quota_ids': [(0, 0, {'category_id': cls.env.ref('edu_mgmt_core.category_open_merit').id,
                                  'is_open_merit': True, 'seats': 5})],
        })
        cls.register.action_open()

    def _payload(self, **kw):
        data = {
            'csrf_token': Request.csrf_token(self),
            'applicant_name': 'T Web Applicant', 'father_name': 'T Web Father', 'gender': 'female',
            'date_of_birth': '2011-03-15', 'cnic': '35202-5555555-2', 'father_cnic': '3520266666661',
            'father_phone': '0300-1234567', 'city': 'Lahore', 'religion': 'islam', 'is_hafiz': '1',
            'ssc_total': '1100', 'ssc_obtained': '990', 'ssc_year': '2025',
            'ssc_board_id': str(self.env.ref('edu_mgmt_core.board_bise_lahore').id),
        }
        data.update(kw)
        return data

    def test_online_application_flow(self):
        self.authenticate(None, None)
        index = self.url_open('/admission')
        self.assertEqual(index.status_code, 200)
        self.assertIn('T Online Admissions Class 9', index.text)
        form = self.url_open(f'/admission/apply/{self.register.id}')
        self.assertIn('name="father_cnic"', form.text)

        bad = self.url_open(f'/admission/apply/{self.register.id}/submit', data=self._payload(cnic='123'))
        self.assertIn('Enter 13 digits', bad.text)
        self.assertFalse(self.register.application_ids)

        response = self.url_open(
            f'/admission/apply/{self.register.id}/submit', data=self._payload(),
            files={'documents': ('bform.pdf', b'%PDF-1.4 bform', 'application/pdf')})
        self.assertEqual(response.status_code, 200)
        self.assertIn('Application Received', response.text)
        app = self.register.application_ids
        self.assertEqual(len(app), 1)
        self.assertEqual(app.state, 'submitted')
        self.assertEqual(app.cnic, '35202-5555555-2')
        self.assertTrue(app.is_hafiz)
        self.assertAlmostEqual(app.ssc_percentage, 90.0)
        self.assertIn(app.name, response.text)
        attachments = self.env['ir.attachment'].search([('res_model', '=', app._name), ('res_id', '=', app.id)])
        self.assertEqual(attachments.name, 'bform.pdf')

        dup = self.url_open(f'/admission/apply/{self.register.id}/submit', data=self._payload())
        self.assertIn('already exists', dup.text)
        self.assertEqual(len(self.register.application_ids), 1)

        status = self.url_open(f'/admission/status?application_no={app.name}&cnic=3520255555552')
        self.assertIn('T Web Applicant', status.text)
        self.assertNotIn('Download Admit Card', status.text)
        wrong = self.url_open(f'/admission/status?application_no={app.name}&cnic=35202-0000000-0')
        self.assertIn('No application found', wrong.text)

        app.action_verify()
        status = self.url_open(f'/admission/status?application_no={app.name}&cnic=35202-5555555-2')
        self.assertIn(app.test_roll_no, status.text)
        self.assertIn('Download Admit Card', status.text)
        pdf = self.url_open(f'/admission/status/admit-card?application_no={app.name}&cnic=35202-5555555-2')
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.headers['Content-Type'], 'application/pdf')

    def test_closed_or_hidden_campaign(self):
        self.authenticate(None, None)
        self.register.website_published = False
        self.assertEqual(self.url_open(f'/admission/apply/{self.register.id}').status_code, 404)
        self.register.website_published = True
        self.register.action_close()
        self.assertEqual(self.url_open(f'/admission/apply/{self.register.id}').status_code, 404)
