from odoo import api, fields, models
from odoo.exceptions import ValidationError

RESULT_STATUSES = [
    ('pending', 'Pending'),
    ('pass', 'Pass'),
    ('supplementary', 'Supplementary'),
    ('fail', 'Fail'),
    ('absent', 'Absent'),
]


class EduMgmtExamResult(models.Model):
    _name = 'edu.mgmt.exam.result'
    _description = 'Exam Result (Mark Sheet)'
    _inherit = ['mail.thread']
    _order = 'exam_id desc, section_id, position_section, id'

    exam_id = fields.Many2one('edu.mgmt.exam', required=True, ondelete='cascade', index=True)
    is_final = fields.Boolean(related='exam_id.is_final', store=True)
    enrollment_id = fields.Many2one('edu.mgmt.enrollment', required=True, index=True)
    student_id = fields.Many2one('edu.mgmt.student', required=True, index=True)
    section_id = fields.Many2one(related='enrollment_id.section_id', store=True)
    class_id = fields.Many2one(related='enrollment_id.class_id', store=True)
    academic_year_id = fields.Many2one(related='exam_id.academic_year_id', store=True)
    roll_no = fields.Char(related='enrollment_id.roll_no')
    exam_roll_no = fields.Char(string='Exam Roll No.', readonly=True)
    mark_ids = fields.One2many('edu.mgmt.exam.mark', 'result_id', string='Marks')
    total_max = fields.Float(compute='_compute_totals', store=True, string='Total Marks')
    total_obtained = fields.Float(compute='_compute_totals', store=True, string='Obtained')
    percentage = fields.Float(compute='_compute_totals', store=True, digits=(16, 2))
    grade = fields.Char(compute='_compute_totals', store=True)
    grade_remarks = fields.Char(compute='_compute_totals', store=True)
    gpa = fields.Float(string='GPA', compute='_compute_totals', store=True, digits=(16, 2))
    credit_hours = fields.Float(compute='_compute_totals', store=True)
    failed_count = fields.Integer(compute='_compute_totals', store=True, string='Failed Subjects')
    result_status = fields.Selection(RESULT_STATUSES, compute='_compute_totals', store=True, string='Result')
    position_section = fields.Integer(string='Section Position', readonly=True, copy=False)
    position_class = fields.Integer(string='Class Position', readonly=True, copy=False)
    cgpa = fields.Float(string='CGPA', readonly=True, digits=(16, 2), copy=False)
    teacher_remarks = fields.Text()
    state = fields.Selection([('draft', 'Draft'), ('published', 'Published')], default='draft',
                             required=True, tracking=True)

    _sql_constraints = [
        ('exam_enrollment_uniq', 'unique(exam_id, enrollment_id)', 'The student already has a result for this exam.'),
    ]

    @api.depends('mark_ids.obtained', 'mark_ids.max_marks', 'mark_ids.is_entered', 'mark_ids.is_absent',
                 'mark_ids.is_pass', 'mark_ids.grade_point', 'mark_ids.credit_hours',
                 'exam_id.grading_scale_id', 'exam_id.supply_max_subjects')
    def _compute_totals(self):
        for result in self:
            marks = result.mark_ids
            scale = result.exam_id.grading_scale_id
            result.total_max = sum(marks.mapped('max_marks'))
            result.total_obtained = sum(marks.mapped('obtained'))
            result.percentage = (result.total_obtained / result.total_max * 100.0) if result.total_max else 0.0
            line = scale._get_line(result.percentage) if scale else self.env['edu.mgmt.grading.scale.line']
            result.grade = line.grade
            result.grade_remarks = line.remarks
            weights = [(m.grade_point, m.credit_hours or 1.0) for m in marks]
            total_weight = sum(w for _gp, w in weights)
            result.credit_hours = sum(marks.mapped('credit_hours'))
            result.gpa = sum(gp * w for gp, w in weights) / total_weight if total_weight else 0.0
            failed = marks.filtered(lambda m: m.is_entered and not m.is_pass)
            result.failed_count = len(failed)
            if not marks or not all(marks.mapped('is_entered')):
                result.result_status = 'pending'
            elif all(marks.mapped('is_absent')):
                result.result_status = 'absent'
            elif not failed and not line.is_fail:
                result.result_status = 'pass'
            elif failed and len(failed) <= result.exam_id.supply_max_subjects:
                result.result_status = 'supplementary'
            else:
                result.result_status = 'fail'

    def _rank(self, results):
        """Standard competition ranking (1, 1, 3) by percentage; absentees are not ranked."""
        ranked = results.filtered(lambda r: r.result_status not in ('absent', 'pending'))
        positions = {}
        previous, position = None, 0
        for index, result in enumerate(ranked.sorted(lambda r: -r.percentage), start=1):
            if previous is None or abs(result.percentage - previous) > 1e-6:
                position = index
                previous = result.percentage
            positions[result.id] = position
        return positions

    def _compute_positions(self):
        for exam in self.exam_id:
            results = self.filtered(lambda r, e=exam: r.exam_id == e)
            by_class = self._rank(results)
            by_section = {}
            for section in results.section_id:
                by_section.update(self._rank(results.filtered(lambda r, s=section: r.section_id == s)))
            for result in results:
                result.position_section = by_section.get(result.id, 0)
                result.position_class = by_class.get(result.id, 0)

    def _compute_cgpa(self):
        """Credit-weighted CGPA over all published final results of the student up to this exam."""
        for result in self.filtered('is_final'):
            history = self.search([
                ('student_id', '=', result.student_id.id), ('state', '=', 'published'), ('is_final', '=', True),
                ('exam_id.date_start', '<=', result.exam_id.date_start)])
            marks = history.mark_ids
            weight = sum((m.credit_hours or 1.0) for m in marks)
            result.cgpa = (sum(m.grade_point * (m.credit_hours or 1.0) for m in marks) / weight) if weight else 0.0

    @api.depends('student_id', 'exam_id')
    def _compute_display_name(self):
        for result in self:
            result.display_name = f'{result.exam_id.name} - {result.student_id.name}'


class EduMgmtExamMark(models.Model):
    _name = 'edu.mgmt.exam.mark'
    _description = 'Subject Marks'
    _order = 'paper_id, roll_no_sort, id'

    result_id = fields.Many2one('edu.mgmt.exam.result', required=True, ondelete='cascade', index=True)
    paper_id = fields.Many2one('edu.mgmt.exam.paper', required=True, ondelete='cascade', index=True)
    exam_id = fields.Many2one(related='result_id.exam_id', store=True)
    student_id = fields.Many2one(related='result_id.student_id', store=True)
    section_id = fields.Many2one(related='result_id.section_id', store=True)
    roll_no = fields.Char(related='result_id.roll_no')
    roll_no_sort = fields.Integer(related='result_id.enrollment_id.roll_no_int', store=True)
    subject_id = fields.Many2one(related='paper_id.subject_id', store=True)
    examiner_id = fields.Many2one(related='paper_id.examiner_id', store=True)
    max_marks_theory = fields.Float(related='paper_id.max_marks_theory', string='Theory Max')
    max_marks_practical = fields.Float(related='paper_id.max_marks_practical', string='Practical Max')
    max_marks = fields.Float(related='paper_id.max_marks', store=True)
    pass_marks = fields.Float(related='paper_id.pass_marks', store=True)
    credit_hours = fields.Float(related='paper_id.credit_hours', store=True)
    theory_marks = fields.Float()
    practical_marks = fields.Float()
    is_absent = fields.Boolean(string='Absent')
    is_entered = fields.Boolean(string='Entered', readonly=True)
    obtained = fields.Float(compute='_compute_score', store=True)
    percentage = fields.Float(compute='_compute_score', store=True, digits=(16, 2))
    grade = fields.Char(compute='_compute_score', store=True)
    grade_point = fields.Float(compute='_compute_score', store=True, digits=(16, 2))
    is_pass = fields.Boolean(compute='_compute_score', store=True, string='Passed')
    result_state = fields.Selection(related='result_id.state')
    remarks = fields.Char()

    _sql_constraints = [
        ('result_paper_uniq', 'unique(result_id, paper_id)', 'Marks for this paper already exist for the student.'),
    ]

    @api.depends('theory_marks', 'practical_marks', 'is_absent', 'max_marks', 'pass_marks',
                 'result_id.exam_id.grading_scale_id')
    def _compute_score(self):
        for mark in self:
            obtained = 0.0 if mark.is_absent else mark.theory_marks + mark.practical_marks
            mark.obtained = obtained
            mark.percentage = obtained / mark.max_marks * 100.0 if mark.max_marks else 0.0
            scale = mark.result_id.exam_id.grading_scale_id
            line = scale._get_line(mark.percentage) if scale else self.env['edu.mgmt.grading.scale.line']
            mark.grade = 'Abs' if mark.is_absent else line.grade
            mark.grade_point = 0.0 if mark.is_absent else line.grade_point
            mark.is_pass = not mark.is_absent and obtained >= mark.pass_marks - 1e-9 and not line.is_fail

    @api.constrains('theory_marks', 'practical_marks')
    def _check_marks(self):
        for mark in self:
            if mark.theory_marks < 0 or mark.practical_marks < 0:
                raise ValidationError(self.env._('Marks cannot be negative.'))
            if mark.theory_marks > mark.max_marks_theory + 1e-9:
                raise ValidationError(self.env._(
                    '%(student)s: theory marks %(got)s exceed the maximum %(max)s (%(subject)s).',
                    student=mark.student_id.name, got=mark.theory_marks, max=mark.max_marks_theory,
                    subject=mark.subject_id.name))
            if mark.practical_marks > mark.max_marks_practical + 1e-9:
                raise ValidationError(self.env._(
                    '%(student)s: practical marks %(got)s exceed the maximum %(max)s (%(subject)s).',
                    student=mark.student_id.name, got=mark.practical_marks, max=mark.max_marks_practical,
                    subject=mark.subject_id.name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if {'theory_marks', 'practical_marks', 'is_absent'} & set(vals):
                vals['is_entered'] = True
        return super().create(vals_list)

    def write(self, vals):
        if self.filtered(lambda m: m.result_state == 'published') and (
                {'theory_marks', 'practical_marks', 'is_absent'} & set(vals)):
            raise ValidationError(self.env._('The result is published; un-publish the exam to change marks.'))
        if {'theory_marks', 'practical_marks', 'is_absent'} & set(vals):
            vals['is_entered'] = True
        return super().write(vals)

    @api.depends('student_id', 'subject_id')
    def _compute_display_name(self):
        for mark in self:
            mark.display_name = f'{mark.student_id.name} / {mark.subject_id.name}'
