from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    edu_mgmt_lib_student_days = fields.Integer(string='Student Loan Days', default=14)
    edu_mgmt_lib_staff_days = fields.Integer(string='Staff Loan Days', default=30)
    edu_mgmt_lib_student_limit = fields.Integer(string='Books per Student', default=2)
    edu_mgmt_lib_staff_limit = fields.Integer(string='Books per Staff', default=5)
    edu_mgmt_lib_fine_per_day = fields.Monetary(string='Late Fine per Day', default=10.0, currency_field='currency_id')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    edu_mgmt_lib_student_days = fields.Integer(related='company_id.edu_mgmt_lib_student_days', readonly=False)
    edu_mgmt_lib_staff_days = fields.Integer(related='company_id.edu_mgmt_lib_staff_days', readonly=False)
    edu_mgmt_lib_student_limit = fields.Integer(related='company_id.edu_mgmt_lib_student_limit', readonly=False)
    edu_mgmt_lib_staff_limit = fields.Integer(related='company_id.edu_mgmt_lib_staff_limit', readonly=False)
    edu_mgmt_lib_fine_per_day = fields.Monetary(related='company_id.edu_mgmt_lib_fine_per_day', readonly=False)


class EduMgmtLibraryCategory(models.Model):
    _name = 'edu.mgmt.library.category'
    _description = 'Book Category'
    _order = 'name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(help='Dewey / local classification code')


class EduMgmtLibraryBook(models.Model):
    _name = 'edu.mgmt.library.book'
    _description = 'Library Book (Title)'
    _inherit = ['mail.thread']
    _order = 'name'
    _rec_names_search = ['name', 'isbn', 'author']

    name = fields.Char(string='Title', required=True, tracking=True)
    author = fields.Char()
    isbn = fields.Char(string='ISBN')
    publisher = fields.Char()
    edition = fields.Char()
    year = fields.Integer(string='Publication Year')
    language = fields.Selection([
        ('english', 'English'), ('urdu', 'Urdu'), ('arabic', 'Arabic'), ('sindhi', 'Sindhi'),
        ('pashto', 'Pashto'), ('punjabi', 'Punjabi'), ('other', 'Other'),
    ], default='english')
    category_id = fields.Many2one('edu.mgmt.library.category')
    subject_id = fields.Many2one('edu.mgmt.subject')
    is_reference = fields.Boolean(string='Reference Only', help='Can be read in the library but not issued.')
    image_1920 = fields.Image(string='Cover', max_width=512, max_height=512)
    copy_ids = fields.One2many('edu.mgmt.library.copy', 'book_id', string='Copies')
    copy_count = fields.Integer(compute='_compute_copies', store=True)
    available_count = fields.Integer(compute='_compute_copies', store=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.depends('copy_ids.state')
    def _compute_copies(self):
        for book in self:
            book.copy_count = len(book.copy_ids.filtered(lambda c: c.state not in ('lost', 'withdrawn')))
            book.available_count = len(book.copy_ids.filtered(lambda c: c.state == 'available'))

    def action_add_copies(self, quantity=1):
        for book in self:
            self.env['edu.mgmt.library.copy'].create([{'book_id': book.id} for _i in range(quantity)])


class EduMgmtLibraryCopy(models.Model):
    _name = 'edu.mgmt.library.copy'
    _description = 'Book Copy (Accession)'
    _order = 'accession_no'
    _rec_name = 'accession_no'

    accession_no = fields.Char(required=True, copy=False, default='New', index=True)
    book_id = fields.Many2one('edu.mgmt.library.book', required=True, ondelete='cascade', index=True)
    rack = fields.Char(string='Rack / Shelf')
    purchase_date = fields.Date()
    price = fields.Float()
    state = fields.Selection([
        ('available', 'Available'), ('issued', 'Issued'), ('lost', 'Lost'), ('damaged', 'Damaged'),
        ('withdrawn', 'Withdrawn'),
    ], default='available', required=True)
    current_issue_id = fields.Many2one('edu.mgmt.library.issue', compute='_compute_current_issue')

    _sql_constraints = [
        ('accession_uniq', 'unique(accession_no)', 'Accession number must be unique.'),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('accession_no', 'New') == 'New':
                vals['accession_no'] = self.env['ir.sequence'].next_by_code('edu.mgmt.library.copy') or 'New'
        return super().create(vals_list)

    def _compute_current_issue(self):
        for copy in self:
            copy.current_issue_id = self.env['edu.mgmt.library.issue'].search(
                [('copy_id', '=', copy.id), ('state', '=', 'issued')], limit=1)

    @api.depends('accession_no', 'book_id.name')
    def _compute_display_name(self):
        for copy in self:
            copy.display_name = f'[{copy.accession_no}] {copy.book_id.name or ""}'


class EduMgmtLibraryIssue(models.Model):
    _name = 'edu.mgmt.library.issue'
    _description = 'Book Issue'
    _inherit = ['mail.thread']
    _order = 'issue_date desc, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    copy_id = fields.Many2one('edu.mgmt.library.copy', string='Copy', required=True,
                              domain="[('state', '=', 'available'), ('book_id.is_reference', '=', False)]")
    book_id = fields.Many2one(related='copy_id.book_id', store=True)
    borrower_type = fields.Selection([('student', 'Student'), ('staff', 'Teacher / Staff')],
                                     required=True, default='student')
    student_id = fields.Many2one('edu.mgmt.student')
    employee_id = fields.Many2one('hr.employee', string='Teacher / Staff')
    partner_id = fields.Many2one('res.partner', compute='_compute_partner', store=True, string='Borrower')
    issue_date = fields.Date(required=True, default=fields.Date.context_today)
    due_date = fields.Date(compute='_compute_due_date', store=True, readonly=False, required=True, precompute=True)
    return_date = fields.Date(readonly=True, copy=False)
    renew_count = fields.Integer(readonly=True, copy=False)
    state = fields.Selection([('issued', 'Issued'), ('returned', 'Returned'), ('lost', 'Lost')],
                             default='issued', required=True, tracking=True)
    overdue_days = fields.Integer(compute='_compute_fine', store=True)
    fine_amount = fields.Monetary(compute='_compute_fine', store=True, currency_field='currency_id')
    fine_paid = fields.Boolean(tracking=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    note = fields.Char()

    @api.depends('book_id.name', 'partner_id.name')
    def _compute_name(self):
        for rec in self:
            rec.name = f'{rec.book_id.name or ""} - {rec.partner_id.name or ""}'

    @api.depends('borrower_type', 'student_id', 'employee_id')
    def _compute_partner(self):
        for rec in self:
            rec.partner_id = (rec.student_id.partner_id if rec.borrower_type == 'student'
                              else rec.employee_id.work_contact_id)

    @api.depends('issue_date', 'borrower_type')
    def _compute_due_date(self):
        for rec in self:
            company = rec.company_id or self.env.company
            days = company.edu_mgmt_lib_student_days if rec.borrower_type == 'student' else company.edu_mgmt_lib_staff_days
            rec.due_date = (rec.issue_date or fields.Date.context_today(rec)) + timedelta(days=days)

    @api.depends('due_date', 'return_date', 'state')
    def _compute_fine(self):
        today = fields.Date.context_today(self)
        for rec in self:
            end = rec.return_date or today
            days = max(0, (end - rec.due_date).days) if rec.due_date and rec.state != 'lost' else 0
            rec.overdue_days = days
            rec.fine_amount = days * (rec.company_id or self.env.company).edu_mgmt_lib_fine_per_day

    @api.constrains('borrower_type', 'student_id', 'employee_id', 'state', 'copy_id')
    def _check_borrower(self):
        for rec in self:
            if rec.borrower_type == 'student' and not rec.student_id:
                raise ValidationError(self.env._('Select the student.'))
            if rec.borrower_type == 'staff' and not rec.employee_id:
                raise ValidationError(self.env._('Select the teacher / staff member.'))
            if rec.state != 'issued':
                continue
            company = rec.company_id or self.env.company
            limit = company.edu_mgmt_lib_student_limit if rec.borrower_type == 'student' else company.edu_mgmt_lib_staff_limit
            field = 'student_id' if rec.borrower_type == 'student' else 'employee_id'
            count = self.search_count([(field, '=', rec[field].id), ('state', '=', 'issued')])
            if limit and count > limit:
                raise ValidationError(self.env._(
                    '%(name)s already has %(limit)s books issued (limit).', name=rec.partner_id.name, limit=limit))
            if self.search_count([('copy_id', '=', rec.copy_id.id), ('state', '=', 'issued')]) > 1:
                raise ValidationError(self.env._('Copy %s is already issued.', rec.copy_id.accession_no))

    @api.model_create_multi
    def create(self, vals_list):
        issues = super().create(vals_list)
        for issue in issues:
            if issue.copy_id.book_id.is_reference:
                raise UserError(self.env._('"%s" is a reference book and cannot be issued.', issue.book_id.name))
            if issue.copy_id.state not in ('available', 'issued'):
                raise UserError(self.env._('Copy %s is not available.', issue.copy_id.accession_no))
            issue.copy_id.state = 'issued'
        return issues

    @api.model
    def _cron_update_fines(self):
        """The fine of issued books grows every day: refresh the stored values."""
        self.search([('state', '=', 'issued')])._compute_fine()

    def action_return(self):
        for rec in self.filtered(lambda r: r.state == 'issued'):
            rec.write({'state': 'returned', 'return_date': fields.Date.context_today(rec)})
            rec.copy_id.state = 'available'

    def action_renew(self):
        for rec in self.filtered(lambda r: r.state == 'issued'):
            if rec.overdue_days:
                raise UserError(self.env._('Overdue books must be returned (fine: %s) before renewal.', rec.fine_amount))
            company = rec.company_id or self.env.company
            days = company.edu_mgmt_lib_student_days if rec.borrower_type == 'student' else company.edu_mgmt_lib_staff_days
            rec.write({'due_date': fields.Date.context_today(rec) + timedelta(days=days),
                       'renew_count': rec.renew_count + 1})

    def action_lost(self):
        for rec in self.filtered(lambda r: r.state == 'issued'):
            rec.write({'state': 'lost', 'return_date': fields.Date.context_today(rec)})
            rec.copy_id.state = 'lost'
            rec.message_post(body=self.env._('Copy reported lost. Replacement price: %s', rec.copy_id.price))


class EduMgmtStudent(models.Model):
    _inherit = 'edu.mgmt.student'

    edu_mgmt_library_issue_ids = fields.One2many('edu.mgmt.library.issue', 'student_id', string='Library Books')
    edu_mgmt_books_issued = fields.Integer(compute='_compute_edu_mgmt_books_issued')

    def _compute_edu_mgmt_books_issued(self):
        for student in self:
            student.edu_mgmt_books_issued = len(student.edu_mgmt_library_issue_ids.filtered(lambda i: i.state == 'issued'))

    def action_view_library(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Library'), 'res_model': 'edu.mgmt.library.issue',
            'view_mode': 'list,form', 'domain': [('student_id', '=', self.id)],
            'context': {'default_student_id': self.id, 'default_borrower_type': 'student'},
        }
