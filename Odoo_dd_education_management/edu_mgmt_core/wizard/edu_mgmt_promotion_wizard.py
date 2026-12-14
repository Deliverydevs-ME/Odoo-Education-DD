from odoo import api, fields, models
from odoo.exceptions import UserError


class EduMgmtPromotionWizard(models.TransientModel):
    _name = 'edu.mgmt.promotion.wizard'
    _description = 'Promote / Detain Students'

    section_id = fields.Many2one('edu.mgmt.section', string='From Section', required=True)
    to_academic_year_id = fields.Many2one(
        'edu.mgmt.academic.year', string='To Academic Year', required=True,
        compute='_compute_targets', store=True, readonly=False, precompute=True)
    to_class_id = fields.Many2one(
        'edu.mgmt.class', string='To Class',
        compute='_compute_targets', store=True, readonly=False, precompute=True)
    to_section_id = fields.Many2one(
        'edu.mgmt.section', string='To Section',
        domain="[('class_id', '=', to_class_id), ('academic_year_id', '=', to_academic_year_id)]")
    repeat_section_id = fields.Many2one(
        'edu.mgmt.section', string='Section for Detained Students',
        domain="[('class_id', '=', from_class_id), ('academic_year_id', '=', to_academic_year_id)]")
    from_class_id = fields.Many2one(related='section_id.class_id')
    line_ids = fields.One2many(
        'edu.mgmt.promotion.wizard.line', 'wizard_id', string='Students',
        compute='_compute_line_ids', store=True, readonly=False)

    @api.depends('section_id')
    def _compute_targets(self):
        for wizard in self:
            section = wizard.section_id
            wizard.to_class_id = section.class_id.next_class_id
            wizard.to_academic_year_id = self.env['edu.mgmt.academic.year'].search([
                ('company_id', '=', section.company_id.id),
                ('date_start', '>', section.academic_year_id.date_start),
            ], order='date_start', limit=1) if section else False

    @api.depends('section_id')
    def _compute_line_ids(self):
        for wizard in self:
            enrollments = wizard.section_id.enrollment_ids.filtered(lambda e: e.state == 'enrolled')
            wizard.line_ids = [(5, 0, 0)] + [
                (0, 0, {'enrollment_id': e.id, 'decision': 'promote'}) for e in enrollments]

    def _get_or_create_section(self, target_class, name_hint):
        source = self.section_id
        domain = [('class_id', '=', target_class.id),
                  ('academic_year_id', '=', self.to_academic_year_id.id),
                  ('name', '=', name_hint),
                  ('campus_id', '=', source.campus_id.id),
                  ('shift', '=', source.shift)]
        section = self.env['edu.mgmt.section'].search(domain, limit=1)
        if not section:
            section = self.env['edu.mgmt.section'].create({
                'name': name_hint,
                'class_id': target_class.id,
                'academic_year_id': self.to_academic_year_id.id,
                'campus_id': source.campus_id.id,
                'shift': source.shift,
                'gender': source.gender,
                'medium': source.medium,
                'capacity': source.capacity,
                'company_id': source.company_id.id,
            })
        return section

    def action_confirm(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(self.env._('There are no enrolled students in this section.'))
        Enrollment = self.env['edu.mgmt.enrollment']
        for line in self.line_ids:
            old = line.enrollment_id
            if line.decision == 'promote':
                if not self.to_class_id:
                    # final class: mark as completed / graduated
                    old.state = 'completed'
                    old.student_id.state = 'graduated'
                    continue
                target = self.to_section_id or self._get_or_create_section(
                    self.to_class_id, self.section_id.name)
                new_state = 'promoted'
            elif line.decision == 'repeat':
                target = self.repeat_section_id or self._get_or_create_section(
                    self.section_id.class_id, self.section_id.name)
                new_state = 'repeated'
            else:
                old.state = 'left'
                old.student_id.state = 'left'
                continue
            old.state = new_state
            new = Enrollment.create({
                'student_id': old.student_id.id,
                'section_id': target.id,
                'previous_enrollment_id': old.id,
                'elective_subject_ids': [(6, 0, old.elective_subject_ids.ids)],
            })
            new.action_enroll()
        return {'type': 'ir.actions.act_window_close'}


class EduMgmtPromotionWizardLine(models.TransientModel):
    _name = 'edu.mgmt.promotion.wizard.line'
    _description = 'Promotion Wizard Line'

    wizard_id = fields.Many2one('edu.mgmt.promotion.wizard', required=True, ondelete='cascade')
    enrollment_id = fields.Many2one('edu.mgmt.enrollment', required=True)
    student_id = fields.Many2one(related='enrollment_id.student_id')
    roll_no = fields.Char(related='enrollment_id.roll_no')
    decision = fields.Selection([
        ('promote', 'Promote'),
        ('repeat', 'Detain / Repeat'),
        ('leave', 'Leave'),
    ], required=True, default='promote')
