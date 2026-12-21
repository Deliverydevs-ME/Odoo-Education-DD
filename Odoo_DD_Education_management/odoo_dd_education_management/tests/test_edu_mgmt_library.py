from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtLibrary(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write({'edu_mgmt_lib_student_days': 14, 'edu_mgmt_lib_student_limit': 2,
                               'edu_mgmt_lib_fine_per_day': 10})
        cls.book = cls.env['edu.mgmt.library.book'].create({'name': 'T Bang-e-Dra', 'author': 'Allama Iqbal',
                                                         'language': 'urdu'})
        cls.book.action_add_copies(3)
        cls.ref_book = cls.env['edu.mgmt.library.book'].create({'name': 'T Ferozsons Dictionary', 'is_reference': True,
                                                             'copy_ids': [(0, 0, {})]})
        cls.ali = cls._create_student('Ali Aslam')

    def _issue(self, copy, **kw):
        vals = {'copy_id': copy.id, 'borrower_type': 'student', 'student_id': self.ali.id}
        vals.update(kw)
        return self.env['edu.mgmt.library.issue'].create(vals)

    def test_issue_return_and_fine(self):
        copies = self.book.copy_ids
        self.assertTrue(copies[0].accession_no.startswith('ACC-'))
        self.assertEqual(self.book.available_count, 3)
        issue = self._issue(copies[0], issue_date=fields.Date.today() - timedelta(days=20))
        self.assertEqual(copies[0].state, 'issued')
        self.assertEqual(self.book.available_count, 2)
        self.assertEqual(issue.due_date, issue.issue_date + timedelta(days=14))
        self.assertEqual(issue.overdue_days, 6)
        self.assertEqual(issue.fine_amount, 60)
        with self.assertRaises(UserError):
            issue.action_renew()
        issue.action_return()
        self.assertEqual((issue.state, copies[0].state), ('returned', 'available'))
        self.assertEqual(issue.fine_amount, 60)
        self.assertEqual(self.ali.edu_mgmt_books_issued, 0)

    def test_limits_reference_and_lost(self):
        copies = self.book.copy_ids
        first = self._issue(copies[0])
        self._issue(copies[1])
        self.assertEqual(self.ali.edu_mgmt_books_issued, 2)
        with self.assertRaises(ValidationError):
            self._issue(copies[2])
        with self.assertRaises(UserError):
            self._issue(self.ref_book.copy_ids)
        first.action_renew()
        self.assertEqual(first.renew_count, 1)
        first.action_lost()
        self.assertEqual(copies[0].state, 'lost')
        self.assertEqual(self.book.copy_count, 2)
        with self.assertRaises(UserError):
            self._issue(copies[0])
