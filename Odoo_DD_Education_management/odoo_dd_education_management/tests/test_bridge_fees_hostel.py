from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon
from odoo.addons.odoo_dd_education_management.tests.common_fees import ensure_accounting


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestHostelFees(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_accounting(cls.env)

    def test_hostel_fee_on_challan(self):
        env = self.env
        tuition = env.ref('edu_mgmt_fees.fee_head_tuition')
        env['edu.mgmt.fee.structure'].create({
            'name': 'T Monthly', 'academic_year_id': self.year.id, 'class_ids': [(6, 0, self.class_9.ids)],
            'billing_cycle': 'monthly', 'line_ids': [(0, 0, {'head_id': tuition.id, 'amount': 8000})]})
        ali = self._create_student('Ali Aslam')
        self._enroll(ali, self.section_9a)
        hostel = env['edu.mgmt.hostel'].create({'name': 'T Hall', 'mess_fee': 9000,
                                              'room_ids': [(0, 0, {'name': '1', 'monthly_rent': 12000})]})
        alloc = env['edu.mgmt.hostel.allocation'].create({
            'student_id': ali.id, 'room_id': hostel.room_ids.id, 'date_from': '2040-01-01'})
        alloc.action_allot()
        batch = env['edu.mgmt.fee.batch'].create({
            'name': 'T Apr', 'period_label': 'Apr-2040', 'academic_year_id': self.year.id,
            'issue_date': '2040-04-01', 'due_date': '2040-04-10', 'section_ids': [(6, 0, self.section_9a.ids)]})
        batch.action_generate()
        self.assertEqual(batch.move_ids.amount_total, 8000 + 12000 + 9000)
        # vacated before the next period: not billed any more
        alloc.write({'state': 'vacated', 'date_to': '2040-04-15'})
        may = env['edu.mgmt.fee.batch'].create({
            'name': 'T May', 'period_label': 'May-2040', 'academic_year_id': self.year.id,
            'issue_date': '2040-05-01', 'due_date': '2040-05-10', 'section_ids': [(6, 0, self.section_9a.ids)]})
        may.action_generate()
        self.assertEqual(may.move_ids.amount_total, 8000)
