from odoo import api, fields, models


class EduMgmtExamPaper(models.Model):
    _name = 'edu.mgmt.exam.paper'
    _description = 'Exam Paper (Date Sheet Line)'
    _order = 'exam_id, date, start_time, class_id, id'

    exam_id = fields.Many2one('edu.mgmt.exam', required=True, ondelete='cascade', index=True)
    exam_state = fields.Selection(related='exam_id.state')
    class_id = fields.Many2one('edu.mgmt.class', required=True, index=True)
    subject_id = fields.Many2one('edu.mgmt.subject', required=True)
    date = fields.Date()
    start_time = fields.Float()
    end_time = fields.Float()
    room_id = fields.Many2one('edu.mgmt.room', string='Hall / Room')
    invigilator_id = fields.Many2one('hr.employee', domain="[('edu_mgmt_is_teacher', '=', True)]")
    examiner_id = fields.Many2one('hr.employee', string='Examiner / Marks Entry',
                                  domain="[('edu_mgmt_is_teacher', '=', True)]")
    max_marks_theory = fields.Float(string='Theory Marks', default=100.0)
    max_marks_practical = fields.Float(string='Practical Marks')
    max_marks = fields.Float(compute='_compute_max_marks', store=True, string='Total Marks')
    pass_marks = fields.Float(compute='_compute_pass_marks', store=True, readonly=False)
    credit_hours = fields.Float()
    mark_ids = fields.One2many('edu.mgmt.exam.mark', 'paper_id')
    entered_count = fields.Integer(compute='_compute_progress')
    student_count = fields.Integer(compute='_compute_progress')
    average_percentage = fields.Float(compute='_compute_progress', string='Average %')

    _sql_constraints = [
        ('exam_class_subject_uniq', 'unique(exam_id, class_id, subject_id)', 'A subject can only have one paper per class in an exam.'),
    ]

    @api.depends('max_marks_theory', 'max_marks_practical')
    def _compute_max_marks(self):
        for paper in self:
            paper.max_marks = paper.max_marks_theory + paper.max_marks_practical

    @api.depends('max_marks', 'exam_id.grading_scale_id.pass_percentage')
    def _compute_pass_marks(self):
        for paper in self:
            paper.pass_marks = paper.max_marks * (paper.exam_id.grading_scale_id.pass_percentage or 0.0) / 100.0

    @api.depends('mark_ids.is_entered', 'mark_ids.percentage')
    def _compute_progress(self):
        for paper in self:
            entered = paper.mark_ids.filtered('is_entered')
            paper.student_count = len(paper.mark_ids)
            paper.entered_count = len(entered)
            present = entered.filtered(lambda m: not m.is_absent)
            paper.average_percentage = (sum(present.mapped('percentage')) / len(present)) if present else 0.0

    @api.depends('subject_id', 'class_id', 'exam_id')
    def _compute_display_name(self):
        for paper in self:
            paper.display_name = f'{paper.exam_id.name} / {paper.class_id.display_name} / {paper.subject_id.name}'

    def action_enter_marks(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('edu_mgmt_exam.edu_mgmt_exam_mark_action')
        action['domain'] = [('paper_id', '=', self.id)]
        action['context'] = {'create': False}
        action['name'] = self.env._('Marks: %s', self.display_name)
        return action
