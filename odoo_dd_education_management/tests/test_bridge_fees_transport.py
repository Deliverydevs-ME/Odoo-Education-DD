from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon
from odoo.addons.odoo_dd_education_management.tests.common_fees import ensure_accounting


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestTransportFees(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_accounting(cls.env)

    def test_transport_fee_on_challan(self):
        env = self.env
        tuition = env.ref('edu_mgmt_fees.fee_head_tuition')
        env['edu.mgmt.fee.structure'].create({
            'name': 'T Semester', 'academic_year_id': self.year.id, 'class_ids': [(6, 0, self.class_9.ids)],
            'billing_cycle': 'semester', 'line_ids': [(0, 0, {'head_id': tuition.id, 'amount': 50000})]})
        ali = self._create_student('Ali Aslam')
        self._enroll(ali, self.section_9a)
        route = env['edu.mgmt.transport.route'].create({'name': 'T Route', 'monthly_fee': 4000})
        alloc = env['edu.mgmt.transport.allocation'].create({
            'student_id': ali.id, 'route_id': route.id, 'date_from': '2040-01-01'})
        alloc.action_activate()
        batch = env['edu.mgmt.fee.batch'].create({
            'name': 'T Fall', 'period_label': 'Fall-2040', 'academic_year_id': self.year.id,
            'issue_date': '2040-04-01', 'due_date': '2040-04-10', 'section_ids': [(6, 0, self.section_9a.ids)]})
        batch.action_generate()
        challan = batch.move_ids
        self.assertEqual(challan.amount_total, 50000 + 4000 * 6, 'semester = 6 months of transport')
        product = env.ref('edu_mgmt_fees.fee_head_transport').product_id
        line = challan.invoice_line_ids.filtered(lambda l: l.product_id == product)
        self.assertIn('T Route', line.name)
