"""Full-cycle QA for the Education Management suite.

* click-everywhere robot over the app as administrator, officer and teacher
* end-to-end business flow across all modules
* every PDF report renders
* access-rights matrix
"""
import logging
from datetime import timedelta
from unittest.mock import MagicMock, patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged
from odoo.tools.safe_eval import safe_eval

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon
from odoo.addons.odoo_dd_education_management.tests.common_fees import ensure_accounting

_logger = logging.getLogger(__name__)
APP_MENU = 'edu_mgmt_core.menu_edu_mgmt_root'


@tagged('post_install', '-at_install', 'edu_mgmt', 'edu_mgmt_qa')
class TestFullCycleQA(EduMgmtCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ensure_accounting(cls.env)
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        employee_group = cls.env.ref('base.group_user')
        cls.officer = Users.create({
            'name': 'QA Officer', 'login': 'qa_officer', 'password': 'qa_officer_pw#1',
            'group_ids': [(6, 0, [cls.env.ref('edu_mgmt_core.group_edu_officer').id, employee_group.id,
                                  cls.env.ref('account.group_account_invoice').id])]})
        cls.teacher_user = Users.create({
            'name': 'QA Teacher', 'login': 'qa_teacher', 'password': 'qa_teacher_pw#1',
            'group_ids': [(6, 0, [cls.env.ref('edu_mgmt_core.group_edu_teacher').id, employee_group.id])]})
        cls.teacher = cls.env['hr.employee'].create({'name': 'QA Teacher', 'user_id': cls.teacher_user.id,
                                                     'edu_mgmt_is_teacher': True})

    # ------------------------------------------------------------------
    # 1. Click everywhere (every menu, view, filter, group-by)
    # ------------------------------------------------------------------
    def _click_everywhere(self, login, password):
        self.browser_js(
            '/odoo',
            "odoo.loader.modules.get('@web/webclient/clickbot/clickbot_loader').startClickEverywhere({ xmlId: '%s' });" % APP_MENU,
            'odoo.isReady === true', login=login, password=password, timeout=1500,
            success_signal='clickbot test succeeded')

    def test_01_click_everywhere_admin(self):
        self._click_everywhere('admin', 'admin')

    def test_02_click_everywhere_officer(self):
        self._click_everywhere('qa_officer', 'qa_officer_pw#1')

    def test_03_click_everywhere_teacher(self):
        self._click_everywhere('qa_teacher', 'qa_teacher_pw#1')

    # ------------------------------------------------------------------
    # 2. End-to-end business cycle
    # ------------------------------------------------------------------
    def test_10_end_to_end_cycle(self):
        env = self.env
        today = fields.Date.today()
        # --- admission ---------------------------------------------------
        register = env['edu.mgmt.admission.register'].create({
            'name': 'QA Admissions', 'academic_year_id': self.year.id, 'program_id': self.program.id,
            'class_id': self.class_9.id, 'campus_id': self.campus.id, 'date_start': today - timedelta(days=5),
            'date_end': today + timedelta(days=5), 'weight_ssc': 50, 'weight_test': 50, 'min_percentage': 50,
            'quota_ids': [(0, 0, {'category_id': env.ref('edu_mgmt_core.category_open_merit').id,
                                  'is_open_merit': True, 'seats': 2})]})
        register.action_open()
        self.section_9a.write({'campus_id': self.campus.id, 'capacity': 30})
        apps = env['edu.mgmt.admission.application']
        for i, (name, ssc, test) in enumerate([('QA Ayesha', 950, 80), ('QA Bilal', 900, 70), ('QA Danish', 700, 40)]):
            app = apps.create({
                'register_id': register.id, 'applicant_name': name, 'father_name': f'{name} Father', 'gender': 'male',
                'cnic': f'35202-77777{i:02d}-1', 'father_cnic': f'35202-88888{i:02d}-1', 'father_phone': f'0300-111222{i}',
                'test_marks': test, 'qualification_ids': [(0, 0, {'level': 'ssc', 'total_marks': 1100, 'obtained_marks': ssc,
                                                                  'passing_year': 2039})]})
            app.action_submit()
            app.action_verify()
            apps |= app
        register.action_close()
        register.action_generate_merit_list()
        selected = apps.filtered(lambda a: a.state == 'selected')
        self.assertEqual(selected.mapped('applicant_name'), ['QA Ayesha', 'QA Bilal'])
        env['edu.mgmt.admission.admit.wizard'].create({'application_ids': [(6, 0, selected.ids)]}).action_confirm()
        students = selected.student_id
        self.assertEqual(len(students), 2)
        self.assertTrue(all(s.state == 'active' and s.section_id == self.section_9a for s in students))
        ayesha = students.filtered(lambda s: s.name == 'QA Ayesha')

        # --- transport, hostel ---------------------------------------------
        route = env['edu.mgmt.transport.route'].create({'name': 'QA Route', 'monthly_fee': 3000})
        env['edu.mgmt.transport.allocation'].create({'student_id': ayesha.id, 'route_id': route.id,
                                                    'date_from': today - timedelta(days=30)}).action_activate()
        hostel = env['edu.mgmt.hostel'].create({'name': 'QA Hall', 'hostel_type': 'boys', 'mess_fee': 5000,
                                               'room_ids': [(0, 0, {'name': 'Q1', 'capacity': 2, 'monthly_rent': 7000})]})
        env['edu.mgmt.hostel.allocation'].create({'student_id': ayesha.id, 'room_id': hostel.room_ids.id,
                                                 'date_from': today - timedelta(days=30)}).action_allot()

        # --- fees ---------------------------------------------------------
        tuition = env.ref('edu_mgmt_fees.fee_head_tuition')
        admission_fee = env.ref('edu_mgmt_fees.fee_head_admission')
        env['edu.mgmt.fee.structure'].create({
            'name': 'QA Class 9', 'academic_year_id': self.year.id, 'class_ids': [(6, 0, self.class_9.ids)],
            'line_ids': [(0, 0, {'head_id': tuition.id, 'amount': 8000}),
                         (0, 0, {'head_id': admission_fee.id, 'amount': 10000, 'charge_on': 'once'})]})
        batch = env['edu.mgmt.fee.batch'].create({
            'name': 'QA Fee', 'period_label': 'QA-Month', 'academic_year_id': self.year.id, 'issue_date': today,
            'due_date': today + timedelta(days=10), 'section_ids': [(6, 0, self.section_9a.ids)], 'late_fee_amount': 500})
        batch.action_generate()
        challan = batch.move_ids.filtered(lambda m: m.edu_mgmt_student_id == ayesha)
        self.assertEqual(challan.amount_total, 8000 + 10000 + 3000 + 7000 + 5000)
        self.assertEqual(ayesha.edu_mgmt_fee_due, challan.amount_total)
        env['account.payment.register'].with_context(active_model='account.move', active_ids=challan.ids)\
            .create({})._create_payments()
        self.assertIn(challan.payment_state, ('paid', 'in_payment'))
        self.assertEqual(ayesha.edu_mgmt_fee_due, 0)

        # --- attendance + SMS ----------------------------------------------
        env['edu.mgmt.sms.gateway'].search([]).write({'active': False})
        env['edu.mgmt.sms.gateway'].create({'name': 'QA GW', 'provider': 'http', 'http_url': 'https://x.test/?t={to}&m={message}'})
        env.company.write({'edu_mgmt_notify_absent': True, 'edu_mgmt_absent_sms': True})
        sheet = env['edu.mgmt.attendance.sheet'].create({'section_id': self.section_9a.id, 'date': today})
        sheet.line_ids.filtered(lambda l: l.student_id == ayesha).status = 'absent'
        sheet.action_done()
        sms = env['edu.mgmt.sms.message'].search([('student_id', '=', ayesha.id), ('origin', '=', 'Absent alert')])
        self.assertEqual(len(sms), 1)
        with patch('odoo.addons.odoo_dd_education_management.models.edu_mgmt_notify.requests.get',
                   return_value=MagicMock(status_code=200, text='OK')):
            env['edu.mgmt.sms.message']._cron_send_queue()
        self.assertEqual(sms.state, 'sent')

        # --- exam + results -------------------------------------------------
        exam = env['edu.mgmt.exam'].create({
            'name': 'QA Final', 'exam_type_id': env.ref('edu_mgmt_exam.exam_type_final').id,
            'academic_year_id': self.year.id, 'section_ids': [(6, 0, self.section_9a.ids)], 'date_start': today})
        exam.action_generate_papers()
        exam.action_schedule()
        exam.action_start_marks()
        for mark in exam.result_ids.mark_ids:
            mark.theory_marks = 72 if mark.student_id == ayesha else 30
        exam.action_publish()
        ayesha_result = exam.result_ids.filtered(lambda r: r.student_id == ayesha)
        self.assertEqual((ayesha_result.result_status, ayesha_result.position_section), ('pass', 1))
        self.assertTrue(ayesha_result.cgpa or ayesha_result.percentage)

        # --- LMS ------------------------------------------------------------
        course = env['slide.channel'].create({'name': 'QA Course', 'edu_mgmt_section_ids': [(6, 0, self.section_9a.ids)]})
        self.assertTrue(students.partner_id <= course.sudo().channel_partner_ids.partner_id)
        assignment = env['edu.mgmt.assignment'].create({
            'name': 'QA Homework', 'section_ids': [(6, 0, self.section_9a.ids)], 'subject_id': self.math.id,
            'deadline': fields.Datetime.now() + timedelta(days=1)})
        assignment.action_publish()
        self.assertEqual(len(assignment.submission_ids), len(self.section_9a.enrollment_ids.filtered(
            lambda e: e.state == 'enrolled')))

        # --- library ----------------------------------------------------------
        book = env['edu.mgmt.library.book'].create({'name': 'QA Book', 'copy_ids': [(0, 0, {})]})
        issue = env['edu.mgmt.library.issue'].create({'copy_id': book.copy_ids.id, 'student_id': ayesha.id})
        issue.action_return()
        self.assertEqual(book.available_count, 1)

        # --- dashboard reflects everything -----------------------------------
        data = env['edu.mgmt.dashboard'].get_dashboard_data(academic_year_id=self.year.id, period='session')
        keys = {s['key'] for s in data['sections']}
        for key in ('overview', 'admissions', 'fees', 'attendance', 'exams', 'lms', 'library', 'transport', 'hostel'):
            self.assertIn(key, keys)

        # --- leaving & promotion ---------------------------------------------
        bilal = students - ayesha
        env['edu.mgmt.leaving.wizard'].create({'student_ids': [(6, 0, bilal.ids)], 'reason': 'transfer',
                                               'print_certificate': False}).action_confirm()
        self.assertEqual(bilal.state, 'left')
        self.assertFalse(bilal.partner_id in course.sudo().channel_partner_ids.partner_id,
                         'leaving removes the student from online courses')
        promo = env['edu.mgmt.promotion.wizard'].create({'section_id': self.section_9a.id})
        promo.action_confirm()
        self.assertEqual(ayesha.class_id, self.class_10)

    # ------------------------------------------------------------------
    # 3. Every report renders
    # ------------------------------------------------------------------
    def test_20_all_reports_render(self):
        reports = self.env['ir.actions.report'].search([('report_name', '=like', 'edu_mgmt%')])
        self.assertGreater(len(reports), 15)
        rendered, skipped = [], []
        for report in reports:
            Model = self.env[report.model]
            domain = safe_eval(report.domain) if report.domain else []
            if report.model.endswith('.wizard'):
                skipped.append(report.report_name)
                continue
            record = Model.search(domain, limit=1)
            if not record:
                skipped.append(report.report_name)
                continue
            html, _fmt = self.env['ir.actions.report']._render_qweb_html(report.report_name, record.ids)
            self.assertTrue(html, report.report_name)
            rendered.append(report.report_name)
        _logger.info('QA reports rendered: %s; skipped (no data / wizard): %s', len(rendered), skipped)

    # ------------------------------------------------------------------
    # 4. Access rights
    # ------------------------------------------------------------------
    def test_30_every_model_has_access_rules(self):
        models = self.env['ir.model'].search([('model', '=like', 'edu.mgmt.%'), ('transient', '=', False)])
        missing = [m.model for m in models if not m.access_ids and m.model != 'edu.mgmt.dashboard']
        self.assertFalse(missing, f'Models without access rights: {missing}')

    def test_31_role_permissions(self):
        student = self._create_student('QA Rights')
        Student = self.env['edu.mgmt.student']
        # teacher: read yes, write / delete no
        self.assertTrue(Student.with_user(self.teacher_user).browse(student.id).name)
        with self.assertRaises(AccessError):
            Student.with_user(self.teacher_user).browse(student.id).write({'name': 'hack'})
        with self.assertRaises(AccessError):
            self.env['edu.mgmt.fee.structure'].with_user(self.teacher_user).create({
                'name': 'x', 'academic_year_id': self.year.id})
        # officer: manage students but not configuration
        Student.with_user(self.officer).browse(student.id).write({'father_name': 'QA Officer Edit'})
        with self.assertRaises(AccessError):
            self.env['edu.mgmt.grading.scale'].with_user(self.officer).create({'name': 'x'})
        # portal: no backend access at all
        portal = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'QA Portal', 'login': 'qa_portal', 'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        for model in ('edu.mgmt.student', 'edu.mgmt.guardian', 'edu.mgmt.exam.result', 'edu.mgmt.fee.batch',
                      'edu.mgmt.attendance.line'):
            with self.assertRaises(AccessError, msg=model):
                self.env[model].with_user(portal).search([])

    def test_32_multi_company_isolation(self):
        other = self.env['res.company'].create({'name': 'QA Other School'})
        campus = self.env['edu.mgmt.campus'].create({'name': 'QA Other Campus', 'code': 'QAO', 'company_id': other.id})
        visible = self.env['edu.mgmt.campus'].with_user(self.officer).search([])
        self.assertNotIn(campus, visible)
