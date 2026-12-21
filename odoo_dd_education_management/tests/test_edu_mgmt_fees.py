from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon
from .common import ensure_accounting


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtFees(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_accounting(cls.env)
        env = cls.env
        cls.section_9a.capacity = 10
        cls.tuition = env.ref('edu_mgmt_fees.fee_head_tuition')
        cls.admission = env.ref('edu_mgmt_fees.fee_head_admission')
        cls.annual = env.ref('edu_mgmt_fees.fee_head_annual')
        cls.security = env.ref('edu_mgmt_fees.fee_head_security')
        cls.structure = env['edu.mgmt.fee.structure'].create({
            'name': 'Class 9 Monthly',
            'academic_year_id': cls.year.id,
            'class_ids': [(6, 0, cls.class_9.ids)],
            'billing_cycle': 'monthly',
            'line_ids': [
                (0, 0, {'head_id': cls.tuition.id, 'amount': 5000, 'charge_on': 'every'}),
                (0, 0, {'head_id': cls.admission.id, 'amount': 10000, 'charge_on': 'once'}),
                (0, 0, {'head_id': cls.annual.id, 'amount': 6000, 'charge_on': 'session'}),
                (0, 0, {'head_id': cls.security.id, 'amount': 5000, 'charge_on': 'once'}),
            ],
        })
        cls.ali = cls._create_student('Ali Aslam')
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls.hafiz = cls._create_student('Bilal Hafiz', is_hafiz=True, cnic=False, guardian_link_ids=[])
        for student in (cls.ali, cls.sara, cls.hafiz):
            cls._enroll(student, cls.section_9a)

    def _batch(self, name, issue, due, **kw):
        vals = {
            'name': name, 'period_label': name, 'academic_year_id': self.year.id,
            'issue_date': issue, 'due_date': due, 'section_ids': [(6, 0, self.section_9a.ids)],
        }
        vals.update(kw)
        batch = self.env['edu.mgmt.fee.batch'].create(vals)
        batch.action_generate()
        return batch

    def _challan(self, batch, student):
        return batch.move_ids.filtered(lambda m: m.edu_mgmt_student_id == student and not m.edu_mgmt_is_late_fee)

    def _pay(self, move, amount=None):
        wizard = self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=move.ids).create({'amount': amount or move.amount_residual})
        wizard._create_payments()

    def test_structure_amounts(self):
        self.assertEqual(self.structure.amount_per_period, 5000)
        # 5000 x 12 + admission 10000 + annual 6000 (security deposit is not taxable)
        self.assertEqual(self.structure.amount_annual, 76000)
        self.assertTrue(self.tuition.product_id)
        self.assertFalse(self.security.allow_concession)

    def test_challans_concessions_once_and_session_heads(self):
        april = self._batch('Apr-2026', '2040-04-01', '2040-04-10')
        self.assertEqual(april.state, 'done')
        self.assertEqual(april.challan_count, 3)
        ali, sara, hafiz = (self._challan(april, s) for s in (self.ali, self.sara, self.hafiz))
        self.assertEqual(ali.state, 'posted')
        self.assertTrue(ali.edu_mgmt_consumer_no.startswith('1001'))
        self.assertEqual(ali.amount_total, 26000)                 # first child, no discount
        self.assertEqual(sara.amount_total, 26000 - 500)          # 10% sibling discount on tuition
        self.assertEqual(hafiz.amount_total, 26000 - 1250)        # 25% hafiz concession on tuition
        self.assertEqual(ali.edu_mgmt_section_id, self.section_9a)

        may = self._batch('May-2026', '2040-05-01', '2040-05-10')
        ali_may = self._challan(may, self.ali)
        self.assertEqual(ali_may.amount_total, 5000, 'admission, security and annual are not charged again')
        self.assertEqual(ali_may.edu_mgmt_arrears, 26000)
        self.assertEqual(ali_may.edu_mgmt_payable_within_due, 31000)
        self._pay(ali)
        ali_may.invalidate_recordset(['edu_mgmt_arrears'])
        self.assertEqual(ali_may.edu_mgmt_arrears, 0)
        self.assertEqual(self.ali.edu_mgmt_fee_due, 5000)

        # new session: annual charges again, admission still not
        section_next = self.env['edu.mgmt.section'].create({
            'name': 'A', 'class_id': self.class_9.id, 'academic_year_id': self.next_year.id, 'capacity': 10})
        structure_next = self.structure.copy({'academic_year_id': self.next_year.id})
        self.assertTrue(structure_next.line_ids)
        self.ali.current_enrollment_id.state = 'repeated'
        self._enroll(self.ali, section_next)
        april_next = self._batch('Apr-2027', '2041-04-01', '2041-04-10',
                                 academic_year_id=self.next_year.id,
                                 section_ids=[(6, 0, section_next.ids)])
        self.assertEqual(self._challan(april_next, self.ali).amount_total, 5000 + 6000)

    def test_regenerate_only_new_students(self):
        batch = self._batch('Apr-2026', '2040-04-01', '2040-04-10')
        late_joiner = self._create_student('Late Joiner', cnic=False, guardian_link_ids=[])
        self._enroll(late_joiner, self.section_9a)
        batch.action_generate()
        self.assertEqual(batch.challan_count, 4)
        self.assertEqual(len(self._challan(batch, self.ali)), 1)

    def test_manual_concession_fixed(self):
        concession_type = self.env['edu.mgmt.fee.concession.type'].create({
            'name': 'Principal Discretion', 'discount_type': 'fixed', 'value': 1500})
        self.env['edu.mgmt.student.concession'].create({
            'student_id': self.ali.id, 'type_id': concession_type.id})
        batch = self._batch('Apr-2026', '2040-04-01', '2040-04-10')
        # fixed applies on the first concession-eligible head (tuition), admission/annual/security excluded
        self.assertEqual(self._challan(batch, self.ali).amount_total, 26000 - 1500)

    def test_late_fee_cron(self):
        past = fields.Date.today() - timedelta(days=20)
        batch = self._batch('Old', past - timedelta(days=10), past, late_fee_amount=500)
        ali = self._challan(batch, self.ali)
        self.assertEqual(ali.edu_mgmt_payable_after_due, ali.edu_mgmt_payable_within_due + 500)
        self._pay(self._challan(batch, self.sara))
        self.env['account.move']._cron_edu_mgmt_late_fee()
        self.assertTrue(ali.edu_mgmt_late_fee_move_id)
        self.assertEqual(ali.edu_mgmt_late_fee_move_id.amount_total, 500)
        self.assertFalse(self._challan(batch, self.sara).edu_mgmt_late_fee_move_id, 'paid challans get no fine')
        # running again does not duplicate
        self.assertFalse(self.env['account.move']._cron_edu_mgmt_late_fee().filtered(
            lambda m: m.edu_mgmt_student_id == self.ali))

    def test_236i_advance_tax(self):
        company = self.env.company
        filer_tax = self.env['account.tax'].create({
            'name': '236I Filer 5%', 'amount': 5, 'amount_type': 'percent', 'type_tax_use': 'sale'})
        nonfiler_tax = self.env['account.tax'].create({
            'name': '236I Non-Filer 10%', 'amount': 10, 'amount_type': 'percent', 'type_tax_use': 'sale'})
        company.write({'edu_mgmt_236i_enabled': True, 'edu_mgmt_236i_threshold': 200000,
                       'edu_mgmt_236i_tax_id': filer_tax.id, 'edu_mgmt_236i_tax_nonfiler_id': nonfiler_tax.id})
        # 76,000 per year: below threshold, no tax
        batch = self._batch('Apr-2026', '2040-04-01', '2040-04-10')
        self.assertFalse(self._challan(batch, self.ali).amount_tax)
        # raise tuition to 20,000/month => 240,000 + 16,000 > 200,000
        self.structure.line_ids.filtered(lambda l: l.head_id == self.tuition).amount = 20000
        self.father.is_tax_filer = True
        may = self._batch('May-2026', '2040-05-01', '2040-05-10')
        self.assertAlmostEqual(self._challan(may, self.ali).amount_tax, 1000)             # 5% of 20,000
        self.assertAlmostEqual(self._challan(may, self.sara).amount_tax, 900)             # 5% of 18,000
        self.assertAlmostEqual(self._challan(may, self.hafiz).amount_tax, 1500)           # non-filer 10% of 15,000

    def test_challan_report_and_cancel(self):
        batch = self._batch('Apr-2026', '2040-04-01', '2040-04-10', late_fee_amount=300)
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_fees.action_report_fee_challan', batch.move_ids.ids)
        self.assertIn(b'BANK COPY', html)
        self.assertIn(b'Sibling Discount', html)
        self.assertIn(b'Payable after Due Date', html)
        self._pay(self._challan(batch, self.ali))
        with self.assertRaises(UserError):
            batch.action_cancel()
        batch2 = self._batch('May-2026', '2040-05-01', '2040-05-10')
        batch2.action_cancel()
        self.assertTrue(all(m.state == 'cancel' for m in batch2.move_ids))
        self.assertEqual(batch2.state, 'cancelled')


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestFeesMenus(TransactionCase):

    def test_fee_menus_live_in_invoicing_or_accounting(self):
        """Community: Invoicing app; Enterprise: Accounting app (edu_mgmt_fees_accountant)."""
        menu = self.env.ref('edu_mgmt_fees.menu_edu_mgmt_fees')
        expected = self.env.ref('accountant.menu_accounting', raise_if_not_found=False)             or self.env.ref('account.menu_finance')
        self.assertEqual(menu.parent_id, expected)
        self.assertFalse(self.env['ir.ui.menu'].search([('parent_id', '=', self.env.ref('edu_mgmt_core.menu_edu_mgmt_root').id),
                                                        ('name', '=', 'Fees')]))
