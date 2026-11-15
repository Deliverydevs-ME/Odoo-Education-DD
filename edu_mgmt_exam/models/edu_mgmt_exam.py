from odoo import api, fields, models
from odoo.exceptions import UserError


class EduMgmtExam(models.Model):
    _name = 'edu.mgmt.exam'
    _description = 'Examination'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'

    name = fields.Char(required=True, tracking=True, help='e.g. Mid Term Examination 2026, Fall 2026 Finals')
    code = fields.Char(help='Prefix of exam roll numbers, e.g. MT26')
    exam_type_id = fields.Many2one('edu.mgmt.exam.type', required=True, tracking=True)
    is_final = fields.Boolean(related='exam_type_id.is_final', store=True)
    academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', required=True,
        default=lambda self: self.env['edu.mgmt.academic.year']._get_current())
    term_id = fields.Many2one('edu.mgmt.academic.term', domain="[('academic_year_id', '=', academic_year_id)]")
    section_ids = fields.Many2many('edu.mgmt.section', string='Sections', required=True,
                                   domain="[('academic_year_id', '=', academic_year_id)]")
    class_ids = fields.Many2many('edu.mgmt.class', compute='_compute_class_ids', string='Classes')
    grading_scale_id = fields.Many2one(
        'edu.mgmt.grading.scale', required=True,
        default=lambda self: self.env.ref('edu_mgmt_exam.grading_bise', raise_if_not_found=False))
    date_start = fields.Date(required=True, default=fields.Date.context_today)
    date_end = fields.Date()
    supply_max_subjects = fields.Integer(
        string='Supplementary up to', default=2,
        help='Students failing in this many subjects or fewer get "Supplementary" instead of "Fail". '
             '0 disables supplementary.')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('scheduled', 'Date Sheet Published'),
        ('marks', 'Marks Entry'),
        ('published', 'Result Published'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, tracking=True)
    paper_ids = fields.One2many('edu.mgmt.exam.paper', 'exam_id', string='Papers / Date Sheet', copy=True)
    result_ids = fields.One2many('edu.mgmt.exam.result', 'exam_id', string='Results')
    paper_count = fields.Integer(compute='_compute_counts')
    result_count = fields.Integer(compute='_compute_counts')
    pass_rate = fields.Float(compute='_compute_counts', string='Pass %')
    instructions = fields.Html()
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)

    @api.depends('section_ids.class_id')
    def _compute_class_ids(self):
        for exam in self:
            exam.class_ids = exam.section_ids.class_id

    @api.depends('paper_ids', 'result_ids.result_status')
    def _compute_counts(self):
        for exam in self:
            exam.paper_count = len(exam.paper_ids)
            exam.result_count = len(exam.result_ids)
            judged = exam.result_ids.filtered(lambda r: r.result_status != 'pending')
            passed = judged.filtered(lambda r: r.result_status == 'pass')
            exam.pass_rate = len(passed) / len(judged) * 100.0 if judged else 0.0

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------
    def action_generate_papers(self):
        Paper = self.env['edu.mgmt.exam.paper']
        for exam in self:
            existing = {(p.class_id.id, p.subject_id.id) for p in exam.paper_ids}
            vals = []
            for klass in exam.class_ids:
                for line in klass.subject_line_ids:
                    if (klass.id, line.subject_id.id) in existing:
                        continue
                    vals.append({
                        'exam_id': exam.id,
                        'class_id': klass.id,
                        'subject_id': line.subject_id.id,
                        'max_marks_theory': line.max_marks or line.subject_id.max_marks or 100.0,
                        'credit_hours': line.credit_hours,
                        'date': exam.date_start,
                    })
            Paper.create(vals)
        return True

    def action_generate_results(self):
        Result = self.env['edu.mgmt.exam.result']
        Mark = self.env['edu.mgmt.exam.mark']
        for exam in self:
            if not exam.paper_ids:
                raise UserError(self.env._('Generate or add the papers first.'))
            enrollments = self.env['edu.mgmt.enrollment'].search([
                ('section_id', 'in', exam.section_ids.ids), ('state', '=', 'enrolled')])
            existing = {r.enrollment_id.id: r for r in exam.result_ids}
            counter = len(exam.result_ids)
            for enrollment in enrollments.sorted(lambda e: (e.section_id.id, e.roll_no_int)):
                result = existing.get(enrollment.id)
                if not result:
                    counter += 1
                    result = Result.create({
                        'exam_id': exam.id,
                        'enrollment_id': enrollment.id,
                        'student_id': enrollment.student_id.id,
                        'exam_roll_no': f'{exam.code or exam.id}-{counter:04d}',
                    })
                papers = exam.paper_ids.filtered(
                    lambda p, e=enrollment: p.class_id == e.class_id and p.subject_id in e.subject_ids)
                have = result.mark_ids.paper_id
                Mark.create([{'result_id': result.id, 'paper_id': p.id} for p in papers - have])
        return True

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_schedule(self):
        for exam in self:
            if not exam.paper_ids:
                raise UserError(self.env._('Add the papers / date sheet first.'))
        self.write({'state': 'scheduled'})

    def action_start_marks(self):
        self.action_generate_results()
        self.write({'state': 'marks'})

    def action_publish(self):
        for exam in self:
            missing = exam.result_ids.mark_ids.filtered(lambda m: not m.is_entered)
            if missing:
                raise UserError(self.env._(
                    '%(count)s marks are not entered yet (e.g. %(sample)s).',
                    count=len(missing), sample=missing[0].display_name))
            exam.result_ids._compute_positions()
            exam.result_ids.write({'state': 'published'})
            exam.result_ids._compute_cgpa()
            exam.state = 'published'
        return True

    def action_unpublish(self):
        self.result_ids.write({'state': 'draft'})
        self.write({'state': 'marks'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def _open(self, model, name, domain, context=None):
        return {
            'type': 'ir.actions.act_window', 'name': name, 'res_model': model,
            'view_mode': 'list,form', 'domain': domain, 'context': context or {},
        }

    def action_view_papers(self):
        self.ensure_one()
        return self._open('edu.mgmt.exam.paper', self.env._('Papers'), [('exam_id', '=', self.id)],
                          {'default_exam_id': self.id})

    def action_view_results(self):
        self.ensure_one()
        return self._open('edu.mgmt.exam.result', self.env._('Results'), [('exam_id', '=', self.id)],
                          {'create': False, 'search_default_group_section': 1})

    def action_view_marks(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('edu_mgmt_exam.edu_mgmt_exam_mark_action')
        action['domain'] = [('exam_id', '=', self.id)]
        action['context'] = {'search_default_group_paper': 1}
        return action

    def _tabulation_data(self, section):
        """Rows for the tabulation sheet of one section, ordered by position then roll number."""
        self.ensure_one()
        results = self.result_ids.filtered(lambda r: r.section_id == section)
        subjects = results.mark_ids.paper_id.sorted(lambda p: (p.subject_id.name or '')).subject_id
        rows = []
        for result in results.sorted(lambda r: (r.position_section or 9999, r.enrollment_id.roll_no_int)):
            marks = {m.subject_id.id: m for m in result.mark_ids}
            rows.append({'result': result, 'marks': marks})
        return subjects, rows
