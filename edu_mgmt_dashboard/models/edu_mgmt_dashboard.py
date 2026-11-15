import logging
from collections import defaultdict
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)

SECTION_KEYS = ('overview', 'risk', 'admissions', 'fees', 'attendance', 'exams', 'performance', 'timetable', 'lms',
                'library', 'transport', 'hostel', 'messages')
PAID_STATES = ('paid', 'in_payment', 'reversed')


# ----------------------------------------------------------------------
# payload helpers
# ----------------------------------------------------------------------
def kpi(label, value, fmt='int', sub=None, color='primary', action=None, icon=None, prev=None, good='up',
        spark=None, target=None):
    delta = None
    if prev not in (None, False) and isinstance(value, (int, float)):
        delta = round((value - prev) * 100.0 / abs(prev), 1) if prev else (100.0 if value else 0.0)
    return {'label': label, 'value': value or 0, 'fmt': fmt, 'sub': sub, 'color': color, 'action': action,
            'icon': icon, 'delta': delta, 'good': good, 'spark': spark or [], 'target': target}


def chart(cid, title, ctype, labels, datasets, size=4, fmt='int', drills=None, action=None, stacked=False,
          subtitle=None):
    return {'id': cid, 'title': title, 'type': ctype, 'labels': [str(l) for l in labels], 'datasets': datasets,
            'size': size, 'fmt': fmt, 'drills': drills or [], 'action': action, 'stacked': stacked,
            'subtitle': subtitle}


def table(tid, title, columns, rows, action=None, size=6, row_actions=None, fmts=None):
    return {'id': tid, 'title': title, 'columns': columns, 'rows': rows, 'action': action, 'size': size,
            'row_actions': row_actions or [], 'fmts': fmts or []}


def matrix(mid, title, rows, cols, values, size=6, fmt='pct', subtitle=None, low_is_bad=True):
    """Heatmap: values[i][j] for rows[i] x cols[j] (None = no data)."""
    return {'id': mid, 'title': title, 'rows': rows, 'cols': cols, 'values': values, 'size': size, 'fmt': fmt,
            'subtitle': subtitle, 'low_is_bad': low_is_bad}


def act(name, model, domain, views=('list', 'form'), context=None, res_id=False):
    return {'name': name, 'res_model': model, 'domain': domain, 'views': list(views), 'context': context or {},
            'res_id': res_id}


def insight(level, icon, text, action=None):
    return {'level': level, 'icon': icon, 'text': text, 'action': action}


def pct(part, whole):
    return round(part * 100.0 / whole, 1) if whole else 0.0


class EduMgmtDashboard(models.AbstractModel):
    _name = 'edu.mgmt.dashboard'
    _description = 'Education Management Dashboard'

    # ------------------------------------------------------------------
    # entry point
    # ------------------------------------------------------------------
    @api.model
    def get_dashboard_data(self, campus_id=False, academic_year_id=False, period='month', date_from=False,
                           date_to=False):
        Year = self.env['edu.mgmt.academic.year']
        year = Year.browse(academic_year_id).exists() if academic_year_id else Year._get_current()
        campus = self.env['edu.mgmt.campus'].browse(campus_id).exists() if campus_id else self.env['edu.mgmt.campus']
        today = fields.Date.context_today(self)
        start, end, prev_start, prev_end, label = self._period_range(period, today, year, date_from, date_to)
        ctx = {
            'year': year, 'campus': campus, 'today': today, 'currency': self.env.company.currency_id,
            'start': start, 'end': end, 'prev_start': prev_start, 'prev_end': prev_end, 'period': period,
            'period_label': label, 'insights': [],
        }
        sections = []
        for key in SECTION_KEYS:
            try:
                section = getattr(self, f'_section_{key}')(ctx)
            except AccessError:
                section = None
            except Exception:  # a broken section must never break the whole dashboard
                _logger.exception('Education Management dashboard section %s failed', key)
                section = None
            if section:
                section.setdefault('kpis', [])
                section.setdefault('charts', [])
                section.setdefault('tables', [])
                section.setdefault('matrices', [])
                section['key'] = key
                sections.append(section)
        order = {'danger': 0, 'warning': 1, 'info': 2, 'success': 3}
        return {
            'sections': sections,
            'insights': sorted(ctx['insights'], key=lambda i: order.get(i['level'], 9)),
            'currency_id': ctx['currency'].id,
            'filters': {
                'campuses': [(c.id, c.name) for c in self.env['edu.mgmt.campus'].search([])],
                'years': [(y.id, y.name) for y in Year.search([])],
                'campus_id': campus.id or False,
                'academic_year_id': year.id or False,
                'year_name': year.name or '',
                'period': period,
                'date_from': fields.Date.to_string(start),
                'date_to': fields.Date.to_string(end),
                'period_label': label,
                'prev_label': f'{fields.Date.to_string(prev_start)} - {fields.Date.to_string(prev_end)}',
            },
            'today': fields.Date.to_string(today),
            'generated_at': fields.Datetime.to_string(fields.Datetime.context_timestamp(self, fields.Datetime.now())),
        }

    @api.model
    def _period_range(self, period, today, year, date_from, date_to):
        _ = self.env._
        if period == 'today':
            start = end = today
            prev_start = prev_end = today - timedelta(days=1)
            label = _('Today')
        elif period == 'week':
            start, end = today - timedelta(days=today.weekday()), today
            prev_start, prev_end = start - timedelta(days=7), end - timedelta(days=7)
            label = _('This Week')
        elif period == 'last_month':
            start = today.replace(day=1) - relativedelta(months=1)
            end = today.replace(day=1) - timedelta(days=1)
            prev_start = start - relativedelta(months=1)
            prev_end = start - timedelta(days=1)
            label = _('Last Month')
        elif period == 'quarter':
            start = today.replace(day=1, month=((today.month - 1) // 3) * 3 + 1)
            end = today
            prev_start, prev_end = start - relativedelta(months=3), end - relativedelta(months=3)
            label = _('This Quarter')
        elif period == 'session' and year:
            # running session: start -> today; past or future session: the whole session
            start = year.date_start
            end = today if year.date_start <= today <= year.date_end else year.date_end
            prev_start, prev_end = start - relativedelta(years=1), end - relativedelta(years=1)
            label = _('Session %s', year.name)
        elif period == 'custom' and date_from and date_to:
            start, end = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
            if end < start:
                start, end = end, start
            span = (end - start).days + 1
            prev_end = start - timedelta(days=1)
            prev_start = prev_end - timedelta(days=span - 1)
            label = f'{fields.Date.to_string(start)} - {fields.Date.to_string(end)}'
        else:
            start, end = today.replace(day=1), today
            prev_start = start - relativedelta(months=1)
            prev_end = min(prev_start + (end - start), start - timedelta(days=1))
            label = _('This Month')
        return start, end, prev_start, prev_end, label

    # ------------------------------------------------------------------
    # generic helpers
    # ------------------------------------------------------------------
    def _has(self, model):
        return model in self.env and self.env[model].has_access('read')

    def _student_domain(self, ctx, active=True, with_year=True):
        domain = [('state', '=', 'active')] if active else []
        if ctx['campus']:
            domain.append(('campus_id', '=', ctx['campus'].id))
        if with_year and ctx['year']:
            domain.append(('academic_year_id', '=', ctx['year'].id))
        return domain

    def _section_domain(self, ctx):
        domain = []
        if ctx['year']:
            domain.append(('academic_year_id', '=', ctx['year'].id))
        if ctx['campus']:
            domain.append(('campus_id', '=', ctx['campus'].id))
        return domain

    def _label(self, model, field_name, key):
        if hasattr(key, '_name'):
            return key.display_name if key else self.env._('Undefined')
        field = self.env[model]._fields.get(field_name)
        if field is not None and field.type == 'selection':
            return dict(field._description_selection(self.env)).get(key, key or self.env._('Undefined'))
        return str(key) if key not in (False, None) else self.env._('Undefined')

    def _group(self, model, domain, groupby, aggregate='__count', order=None, limit=None, drill_name=None,
               drill_views=('list', 'form')):
        """Return labels, values and drill-down actions for a read_group."""
        field_name = groupby.split(':')[0]
        rows = self.env[model]._read_group(domain, [groupby], [aggregate], order=order, limit=limit)
        labels, values, drills = [], [], []
        for key, value in rows:
            label = self._label(model, field_name, key)
            labels.append(label)
            values.append(round(value or 0, 2))
            key_value = key.id if hasattr(key, '_name') else key
            drills.append(act(f'{drill_name or ""} {label}'.strip(), model,
                              domain + [(field_name, '=', key_value)], drill_views))
        return labels, values, drills

    def _months(self, ctx, count=6):
        """Last `count` month buckets ending with the period end."""
        last = ctx['end'].replace(day=1)
        buckets = []
        for i in range(count - 1, -1, -1):
            start = last - relativedelta(months=i)
            end = start + relativedelta(months=1) - timedelta(days=1)
            buckets.append((start, end, start.strftime('%b %y')))
        return buckets

    def _days(self, ctx, max_days=31):
        start = max(ctx['start'], ctx['end'] - timedelta(days=max_days - 1))
        return [start + timedelta(days=i) for i in range(max(0, (ctx['end'] - start).days) + 1)]

    # ------------------------------------------------------------------
    # fees helpers (shared by several sections)
    # ------------------------------------------------------------------
    def _fee_base(self, ctx):
        base = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('edu_mgmt_student_id', '!=', False)]
        if ctx['campus']:
            base.append(('edu_mgmt_enrollment_id.campus_id', '=', ctx['campus'].id))
        return base

    def _fees_available(self):
        return 'edu.mgmt.fee.batch' in self.env and self.env['account.move'].has_access('read')

    def _collected(self, ctx, start, end):
        """Fee money received between two dates (registered customer payments of students)."""
        if not self.env['account.payment'].has_access('read'):
            return 0.0
        partners = self.env['edu.mgmt.student'].search(self._student_domain(ctx, active=False, with_year=False)).partner_id
        payments = self.env['account.payment'].search([
            ('partner_id', 'in', partners.ids), ('payment_type', '=', 'inbound'),
            ('state', 'in', ('in_process', 'paid')), ('date', '>=', start), ('date', '<=', end)])
        return sum(payments.mapped('amount_company_currency_signed'))

    # ------------------------------------------------------------------
    # attendance helper
    # ------------------------------------------------------------------
    def _att_base(self, ctx):
        base = [('sheet_state', '=', 'done')]
        if ctx['year']:
            base.append(('academic_year_id', '=', ctx['year'].id))
        if ctx['campus']:
            base.append(('section_id.campus_id', '=', ctx['campus'].id))
        return base

    def _att_rate(self, domain):
        groups = dict(self.env['edu.mgmt.attendance.line']._read_group(domain, ['status'], ['__count']))
        total = sum(groups.values()) - groups.get('leave', 0)
        attended = groups.get('present', 0) + groups.get('late', 0) + groups.get('half_day', 0)
        return (round(attended * 100.0 / total, 1) if total else None), groups

    # ==================================================================
    # 1. Overview
    # ==================================================================
    def _section_overview(self, ctx):
        _ = self.env._
        Student = self.env['edu.mgmt.student']
        domain = self._student_domain(ctx)
        students = Student.search(domain)
        active = len(students)
        new_domain = self._student_domain(ctx, with_year=False) + [
            ('admission_date', '>=', ctx['start']), ('admission_date', '<=', ctx['end'])]
        new = Student.search_count(new_domain)
        new_prev = Student.search_count(self._student_domain(ctx, with_year=False) + [
            ('admission_date', '>=', ctx['prev_start']), ('admission_date', '<=', ctx['prev_end'])])
        left_domain = [('state', 'in', ('left', 'struck_off')), ('leaving_date', '>=', ctx['start']),
                       ('leaving_date', '<=', ctx['end'])]
        left = Student.search_count(left_domain)
        teacher_domain = [('edu_mgmt_is_teacher', '=', True)]
        teachers = self.env['hr.employee'].search_count(teacher_domain)
        sections = self.env['edu.mgmt.section'].search(self._section_domain(ctx))
        capacity = sum(sections.mapped('capacity'))
        months = self._months(ctx, 6)
        spark_new = [Student.search_count(self._student_domain(ctx, with_year=False) + [
            ('admission_date', '>=', s), ('admission_date', '<=', e)]) for s, e, _l in months]
        kpis = [
            kpi(_('Active Students'), active, icon='fa-users',
                action=act(_('Active Students'), 'edu.mgmt.student', domain, ('list', 'kanban', 'form'))),
            kpi(_('New Admissions'), new, color='success', icon='fa-user-plus', prev=new_prev, spark=spark_new,
                sub=ctx['period_label'], action=act(_('New Admissions'), 'edu.mgmt.student', new_domain)),
            kpi(_('Left / Struck Off'), left, color='danger', icon='fa-sign-out', good='down', sub=ctx['period_label'],
                action=act(_('Left Students'), 'edu.mgmt.student', left_domain)),
            kpi(_('Teachers / Faculty'), teachers, color='info', icon='fa-graduation-cap',
                action=act(_('Teachers'), 'hr.employee', teacher_domain, ('list', 'kanban', 'form'))),
            kpi(_('Students per Teacher'), round(active / teachers, 1) if teachers else 0, 'float', color='warning',
                icon='fa-balance-scale', good='down'),
            kpi(_('Seat Utilization'), pct(active, capacity), 'pct', color='secondary', icon='fa-th-large',
                sub=_('%(a)s of %(c)s seats', a=active, c=capacity), target=90,
                action=act(_('Sections'), 'edu.mgmt.section', self._section_domain(ctx))),
        ]
        labels, values, drills = self._group('edu.mgmt.student', domain, 'program_id', drill_name=_('Program'))
        g_labels, g_values, g_drills = self._group('edu.mgmt.student', domain, 'gender')
        c_labels, c_values, c_drills = self._group('edu.mgmt.student', domain, 'class_id')
        cam_labels, cam_values, cam_drills = self._group('edu.mgmt.student', domain, 'campus_id')
        q_labels, q_values, q_drills = self._group('edu.mgmt.student', domain, 'category_id')
        special_defs = [(_('Hafiz-e-Quran'), [('is_hafiz', '=', True)]), (_('Orphans'), [('is_orphan', '=', True)]),
                        (_('Special Persons'), [('is_disabled', '=', True)]),
                        (_('Staff Children'), [('is_staff_child', '=', True)]),
                        (_('Overseas'), [('is_overseas', '=', True)])]
        s_values = [Student.search_count(domain + d) for _l, d in special_defs]
        s_drills = [act(l, 'edu.mgmt.student', domain + d) for l, d in special_defs]
        growth_new, growth_left = [], []
        for s, e, _l in self._months(ctx, 12):
            growth_new.append(Student.search_count(self._student_domain(ctx, active=False, with_year=False) + [
                ('admission_date', '>=', s), ('admission_date', '<=', e)]))
            growth_left.append(Student.search_count([('leaving_date', '>=', s), ('leaving_date', '<=', e)]))
        charts = [
            chart('ov_program', _('Students by Program'), 'bar', labels, [{'label': _('Students'), 'data': values}],
                  drills=drills),
            chart('ov_gender', _('Boys / Girls'), 'doughnut', g_labels, [{'data': g_values}], drills=g_drills),
            chart('ov_campus', _('Students by Campus'), 'pie', cam_labels, [{'data': cam_values}], drills=cam_drills),
            chart('ov_class', _('Students by Class / Semester'), 'bar', c_labels, [{'label': _('Students'), 'data': c_values}],
                  size=8, drills=c_drills),
            chart('ov_special', _('Special Status'), 'hbar', [l for l, _d in special_defs],
                  [{'label': _('Students'), 'data': s_values}], drills=s_drills),
            chart('ov_growth', _('Enrollment Growth (12 months)'), 'line', [m[2] for m in self._months(ctx, 12)],
                  [{'label': _('Admitted'), 'data': growth_new}, {'label': _('Left'), 'data': growth_left}], size=8),
            chart('ov_quota', _('Category / Quota'), 'doughnut', q_labels, [{'data': q_values}], drills=q_drills),
        ]
        rows, row_actions = [], []
        for section in sections.sorted(lambda s: -(s.student_count / s.capacity if s.capacity else 0)):
            rows.append([section.display_name, section.class_teacher_id.name or '-', section.student_count,
                         section.capacity, pct(section.student_count, section.capacity)])
            row_actions.append(act(section.display_name, 'edu.mgmt.student',
                                   [('section_id', '=', section.id), ('state', '=', 'active')]))
        tables = [table('ov_capacity', _('Section Capacity'), [_('Section'), _('Class Teacher'), _('Students'),
                                                               _('Capacity'), _('Filled %')], rows[:15], size=12,
                        row_actions=row_actions[:15], fmts=['text', 'text', 'int', 'int', 'bar'])]
        full = sections.filtered(lambda s: s.capacity and s.student_count >= s.capacity)
        if full:
            ctx['insights'].append(insight('warning', 'fa-th-large', _('%s sections are full', len(full)),
                                           act(_('Full Sections'), 'edu.mgmt.section', [('id', 'in', full.ids)])))
        if new_prev and new < new_prev:
            ctx['insights'].append(insight('info', 'fa-user-plus', _(
                'New admissions are %(p)s%% lower than the previous period', p=round((new_prev - new) * 100.0 / new_prev))))
        return {'title': _('Overview'), 'icon': 'fa-tachometer', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 2. At-risk students (cross-module early warning)
    # ==================================================================
    def _section_risk(self, ctx):
        _ = self.env._
        Student = self.env['edu.mgmt.student']
        students = Student.search(self._student_domain(ctx))
        reasons = defaultdict(list)
        score = defaultdict(int)
        if 'edu_mgmt_short_attendance' in Student._fields:
            for s in students.filtered('edu_mgmt_short_attendance'):
                reasons[s].append(_('Attendance %s%%', round(s.edu_mgmt_att_percentage)))
                score[s] += 2
        if self._fees_available():
            limit = ctx['today'] - timedelta(days=60)
            overdue = self.env['account.move'].search(self._fee_base(ctx) + [
                ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', limit)])
            for move in overdue:
                if move.edu_mgmt_student_id in students:
                    reasons[move.edu_mgmt_student_id].append(_('Fee overdue 60+ days'))
                    score[move.edu_mgmt_student_id] += 2
        if self._has('edu.mgmt.exam.result'):
            results = self.env['edu.mgmt.exam.result'].search([
                ('student_id', 'in', students.ids), ('state', '=', 'published'),
                ('result_status', 'in', ('fail', 'supplementary'))])
            latest = {}
            for r in results.sorted(lambda r: r.exam_id.date_start):
                latest[r.student_id] = r
            for s, r in latest.items():
                reasons[s].append(_('%(st)s in %(exam)s (%(n)s subjects)', st=dict(
                    r._fields['result_status']._description_selection(self.env))[r.result_status], exam=r.exam_id.name,
                    n=r.failed_count))
                score[s] += 3 if r.result_status == 'fail' else 1
        if self._has('edu.mgmt.assignment.submission'):
            missing = self.env['edu.mgmt.assignment.submission']._read_group(
                [('student_id', 'in', students.ids), ('state', '=', 'missing')], ['student_id'], ['__count'])
            for s, count in missing:
                if count >= 2:
                    reasons[s].append(_('%s assignments not submitted', count))
                    score[s] += 1
        if not reasons:
            return {'title': _('Students at Risk'), 'icon': 'fa-heartbeat', 'kpis': [
                kpi(_('Students at Risk'), 0, color='success', icon='fa-heartbeat', sub=_('No early warnings'))]}
        ranked = sorted(reasons, key=lambda s: -score[s])
        high = [s for s in ranked if score[s] >= 4]
        rows = [[s.name, s.section_id.display_name or '-', score[s], '; '.join(reasons[s]),
                 s.primary_guardian_id.phone or '-'] for s in ranked[:25]]
        row_actions = [act(s.name, 'edu.mgmt.student', [], ('form',), res_id=s.id) for s in ranked[:25]]
        all_action = act(_('Students at Risk'), 'edu.mgmt.student', [('id', 'in', [s.id for s in ranked])])
        by_reason = defaultdict(int)
        for s in ranked:
            for r in reasons[s]:
                key = (_('Attendance') if r.startswith(_('Attendance').split()[0]) else
                       _('Fees') if 'Fee' in r else _('Assignments') if 'assignments' in r else _('Results'))
                by_reason[key] += 1
        ctx['insights'].append(insight('danger' if high else 'warning', 'fa-heartbeat', _(
            '%(n)s students need attention (%(h)s high risk)', n=len(ranked), h=len(high)), all_action))
        return {
            'title': _('Students at Risk (Early Warning)'), 'icon': 'fa-heartbeat',
            'kpis': [
                kpi(_('Students at Risk'), len(ranked), color='danger', icon='fa-heartbeat', good='down',
                    sub=_('%s%% of students', pct(len(ranked), len(students))), action=all_action),
                kpi(_('High Risk'), len(high), color='danger', icon='fa-exclamation-triangle', good='down',
                    action=act(_('High Risk'), 'edu.mgmt.student', [('id', 'in', [s.id for s in high])])),
            ],
            'charts': [chart('rk_reason', _('Risk Factors'), 'doughnut', list(by_reason), [{'data': list(by_reason.values())}])],
            'tables': [table('rk_list', _('Early Warning List'), [_('Student'), _('Section'), _('Score'), _('Reasons'),
                                                                   _('Guardian Phone')], rows, action=all_action,
                             size=8, row_actions=row_actions, fmts=['text', 'text', 'int', 'text', 'text'])],
        }

    # ==================================================================
    # 3. Admissions
    # ==================================================================
    def _section_admissions(self, ctx):
        if not self._has('edu.mgmt.admission.application'):
            return None
        _ = self.env._
        Register = self.env['edu.mgmt.admission.register']
        reg_domain = [('state', 'in', ('open', 'closed', 'merit'))]
        if ctx['campus']:
            reg_domain.append(('campus_id', 'in', (ctx['campus'].id, False)))
        registers = Register.search(reg_domain)
        App = self.env['edu.mgmt.admission.application']
        app_domain = [('register_id', 'in', registers.ids)]
        count = lambda states: App.search_count(app_domain + [('state', 'in', states)])
        period_domain = app_domain + [('application_date', '>=', ctx['start']), ('application_date', '<=', ctx['end'])]
        prev_domain = [('application_date', '>=', ctx['prev_start']), ('application_date', '<=', ctx['prev_end'])]
        total = App.search_count(app_domain)
        admitted = count(('admitted',))
        seats = sum(registers.mapped('total_seats'))
        kpis = [
            kpi(_('Running Campaigns'), len(registers), icon='fa-bullhorn',
                action=act(_('Admission Campaigns'), 'edu.mgmt.admission.register', reg_domain)),
            kpi(_('Applications'), App.search_count(period_domain), color='info', icon='fa-file-text-o',
                prev=App.search_count(prev_domain), sub=ctx['period_label'],
                action=act(_('Applications'), 'edu.mgmt.admission.application', period_domain)),
            kpi(_('To Verify'), count(('submitted',)), color='warning', icon='fa-search', good='down',
                action=act(_('To Verify'), 'edu.mgmt.admission.application', app_domain + [('state', '=', 'submitted')])),
            kpi(_('Selected (Merit)'), count(('selected',)), color='success', icon='fa-trophy',
                action=act(_('Selected'), 'edu.mgmt.admission.application', app_domain + [('state', '=', 'selected')])),
            kpi(_('Conversion Rate'), pct(admitted, total), 'pct', color='primary', icon='fa-filter',
                sub=_('%(a)s admitted of %(t)s', a=admitted, t=total)),
            kpi(_('Seats Filled'), pct(admitted, seats), 'pct', color='secondary', icon='fa-th',
                sub=_('%(a)s of %(s)s seats', a=admitted, s=seats), target=100),
        ]
        funnel = [('submitted', _('Submitted')), ('verified', _('Verified')), ('selected', _('Selected')),
                  ('waitlisted', _('Waiting')), ('admitted', _('Admitted')), ('rejected', _('Rejected'))]
        funnel_drills = [act(l, 'edu.mgmt.admission.application', app_domain + [('state', '=', s)]) for s, l in funnel]
        q_labels, q_values, q_drills = self._group('edu.mgmt.admission.application', app_domain, 'category_id')
        days = self._days(ctx)
        daily = dict(App._read_group(app_domain + [('application_date', '>=', days[0]), ('application_date', '<=', days[-1])],
                                     ['application_date:day'], ['__count']))
        charts = [
            chart('ad_funnel', _('Admission Funnel'), 'bar', [f[1] for f in funnel],
                  [{'label': _('Applications'), 'data': [count((f[0],)) for f in funnel]}], drills=funnel_drills),
            chart('ad_daily', _('Applications per Day'), 'line', [d.strftime('%d %b') for d in days],
                  [{'label': _('Applications'), 'data': [daily.get(d, 0) for d in days]}], size=8),
            chart('ad_quota', _('Applications by Quota'), 'doughnut', q_labels, [{'data': q_values}], drills=q_drills),
        ]
        rows = [[r.name, r.program_id.name, r.total_seats, r.application_count, r.admitted_count,
                 pct(r.admitted_count, r.total_seats)] for r in registers]
        tables = [table('ad_campaigns', _('Campaigns'), [_('Campaign'), _('Program'), _('Seats'), _('Applications'),
                                                          _('Admitted'), _('Filled %')], rows, size=8,
                        row_actions=[act(r.name, 'edu.mgmt.admission.application', [('register_id', '=', r.id)])
                                     for r in registers], fmts=['text', 'text', 'int', 'int', 'int', 'bar'])]
        pending = count(('submitted',))
        if pending:
            ctx['insights'].append(insight('warning', 'fa-search', _('%s admission applications waiting for verification', pending),
                                           act(_('To Verify'), 'edu.mgmt.admission.application',
                                               app_domain + [('state', '=', 'submitted')])))
        return {'title': _('Admissions'), 'icon': 'fa-user-plus', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 4. Fees
    # ==================================================================
    def _section_fees(self, ctx):
        if not self._fees_available():
            return None
        _ = self.env._
        Move = self.env['account.move']
        today, currency = ctx['today'], ctx['currency']
        base = self._fee_base(ctx)
        period_dom = base + [('invoice_date', '>=', ctx['start']), ('invoice_date', '<=', ctx['end'])]
        prev_dom = base + [('invoice_date', '>=', ctx['prev_start']), ('invoice_date', '<=', ctx['prev_end'])]
        period_moves = Move.search(period_dom)
        billed = sum(period_moves.mapped('amount_total'))
        billed_prev = sum(Move.search(prev_dom).mapped('amount_total'))
        collected = self._collected(ctx, ctx['start'], ctx['end'])
        collected_prev = self._collected(ctx, ctx['prev_start'], ctx['prev_end'])
        open_dom = base + [('payment_state', 'in', ('not_paid', 'partial'))]
        open_moves = Move.search(open_dom)
        outstanding = open_moves._edu_mgmt_outstanding()
        overdue = open_moves.filtered(lambda m: m.invoice_date_due and m.invoice_date_due < today)
        overdue_dom = open_dom + [('invoice_date_due', '<', today)]
        rate = pct(billed - period_moves._edu_mgmt_outstanding(), billed)
        concession_product = self.env.ref('edu_mgmt_fees.product_fee_concession', raise_if_not_found=False)
        concessions = -sum(period_moves.invoice_line_ids.filtered(
            lambda l: l.product_id == concession_product).mapped('price_subtotal')) if concession_product else 0.0
        fines = period_moves.filtered('edu_mgmt_is_late_fee')
        months = self._months(ctx, 6)
        spark_coll = [round(self._collected(ctx, s, e)) for s, e, _l in months]
        kpis = [
            kpi(_('Billed'), billed, 'money', icon='fa-file-text', prev=billed_prev, sub=ctx['period_label'],
                action=act(_('Challans'), 'account.move', period_dom)),
            kpi(_('Collected'), collected, 'money', color='success', icon='fa-money', prev=collected_prev,
                spark=spark_coll, sub=ctx['period_label']),
            kpi(_('Outstanding'), outstanding, 'money', color='warning', icon='fa-hourglass-half', good='down',
                action=act(_('Unpaid Challans'), 'account.move', open_dom)),
            kpi(_('Overdue'), overdue._edu_mgmt_outstanding(), 'money', color='danger', icon='fa-exclamation-triangle',
                good='down', sub=_('%s defaulters', len(overdue.edu_mgmt_student_id)),
                action=act(_('Fee Defaulters'), 'account.move', overdue_dom)),
            kpi(_('Collection Rate'), rate, 'pct', color='info', icon='fa-percent', target=95,
                sub=_('of challans issued in the period')),
            kpi(_('Concessions'), concessions, 'money', color='secondary', icon='fa-gift', sub=ctx['period_label']),
        ]
        bill_series, coll_series = [], []
        for s, e, _l in months:
            bill_series.append(round(sum(Move.search(base + [('invoice_date', '>=', s), ('invoice_date', '<=', e)])
                                         .mapped('amount_total'))))
        coll_series = spark_coll
        buckets = [(_('Not due'), None, 0), (_('0-30 days'), 0, 30), (_('31-60 days'), 31, 60),
                   (_('61-90 days'), 61, 90), (_('90+ days'), 91, None)]
        aging_values, aging_drills = [], []
        for label, lo, hi in buckets:
            if lo is None:
                moves = open_moves.filtered(lambda m: not m.invoice_date_due or m.invoice_date_due >= today)
                dom = open_dom + ['|', ('invoice_date_due', '=', False), ('invoice_date_due', '>=', today)]
            else:
                upper = today - timedelta(days=lo)
                moves = open_moves.filtered(lambda m, u=upper, h=hi: m.invoice_date_due and m.invoice_date_due < u
                                            and (h is None or m.invoice_date_due >= today - timedelta(days=h)))
                dom = open_dom + [('invoice_date_due', '<', upper)]
                if hi is not None:
                    dom.append(('invoice_date_due', '>=', today - timedelta(days=hi)))
            aging_values.append(round(moves._edu_mgmt_outstanding()))
            aging_drills.append(act(_('Outstanding %s', label), 'account.move', dom))
        by_class = defaultdict(float)
        for move in open_moves:
            by_class[move.edu_mgmt_class_id.display_name or _('Undefined')] += move._edu_mgmt_outstanding()
        by_class = sorted(by_class.items(), key=lambda kv: -kv[1])[:12]
        days = self._days(ctx)
        payments = self.env['account.payment'].search([
            ('partner_id', 'in', self.env['edu.mgmt.student'].search(
                self._student_domain(ctx, active=False, with_year=False)).partner_id.ids),
            ('payment_type', '=', 'inbound'), ('state', 'in', ('in_process', 'paid')),
            ('date', '>=', days[0]), ('date', '<=', days[-1])]) if self.env['account.payment'].has_access('read') else []
        per_day = defaultdict(float)
        per_journal = defaultdict(float)
        for p in payments:
            per_day[p.date] += p.amount_company_currency_signed
            per_journal[p.journal_id.name] += p.amount_company_currency_signed
        status = defaultdict(int)
        for move in period_moves.filtered(lambda m: not m.edu_mgmt_is_late_fee):
            if move.payment_state in PAID_STATES:
                status[_('Paid')] += 1
            elif move.invoice_date_due and move.invoice_date_due < today:
                status[_('Overdue')] += 1
            elif move.payment_state == 'partial':
                status[_('Partially Paid')] += 1
            else:
                status[_('Unpaid')] += 1
        charts = [
            chart('fe_gauge', _('Collection Rate'), 'gauge', [_('Collected'), _('Pending')],
                  [{'data': [rate, max(0, 100 - rate)]}], fmt='pct', subtitle=_('Target 95%')),
            chart('fe_trend', _('Billed vs Collected (6 months)'), 'bar', [m[2] for m in months],
                  [{'label': _('Billed'), 'data': bill_series}, {'label': _('Collected'), 'data': coll_series}],
                  size=8, fmt='money'),
            chart('fe_aging', _('Receivables Aging'), 'bar', [b[0] for b in buckets],
                  [{'label': _('Outstanding'), 'data': aging_values}], fmt='money', drills=aging_drills),
            chart('fe_daily', _('Daily Collection'), 'line', [d.strftime('%d %b') for d in days],
                  [{'label': _('Collected'), 'data': [round(per_day.get(d, 0)) for d in days]}], size=8, fmt='money'),
            chart('fe_class', _('Outstanding by Class'), 'hbar', [k for k, _v in by_class],
                  [{'label': _('Outstanding'), 'data': [round(v) for _k, v in by_class]}], fmt='money'),
            chart('fe_status', _('Challan Status'), 'doughnut', list(status), [{'data': list(status.values())}]),
            chart('fe_journal', _('Collection by Method'), 'pie', list(per_journal),
                  [{'data': [round(v) for v in per_journal.values()]}], fmt='money'),
        ]
        per_student = {}
        for move in overdue:
            data = per_student.setdefault(move.edu_mgmt_student_id, [0.0, move.invoice_date_due])
            data[0] += move._edu_mgmt_outstanding()
            data[1] = min(data[1], move.invoice_date_due)
        top = sorted(per_student.items(), key=lambda kv: -kv[1][0])[:15]
        rows = [[s.display_name, s.section_id.display_name or '-', s.primary_guardian_id.phone or '-',
                 round(v[0]), (today - v[1]).days] for s, v in top]
        tables = [table('fe_defaulters', _('Top Defaulters'), [_('Student'), _('Section'), _('Guardian Phone'),
                                                                _('Overdue'), _('Days Late')], rows,
                        action=act(_('Fee Defaulters'), 'account.move', overdue_dom), size=8,
                        row_actions=[act(s.display_name, 'account.move', overdue_dom + [('edu_mgmt_student_id', '=', s.id)])
                                     for s, _v in top], fmts=['text', 'text', 'text', 'money', 'int'])]
        if overdue:
            ctx['insights'].append(insight('danger', 'fa-money', _(
                '%(n)s students have overdue fees of %(amt)s', n=len(overdue.edu_mgmt_student_id),
                amt=currency.format(overdue._edu_mgmt_outstanding())), act(_('Fee Defaulters'), 'account.move', overdue_dom)))
        if collected_prev and collected < collected_prev * 0.9:
            ctx['insights'].append(insight('warning', 'fa-line-chart', _(
                'Fee collection is %(p)s%% lower than the previous period',
                p=round((collected_prev - collected) * 100.0 / collected_prev))))
        return {'title': _('Fees & Collection'), 'icon': 'fa-money', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 5. Attendance
    # ==================================================================
    def _section_attendance(self, ctx):
        if not self._has('edu.mgmt.attendance.line'):
            return None
        _ = self.env._
        Line = self.env['edu.mgmt.attendance.line']
        base = self._att_base(ctx)
        today = ctx['today']
        today_rate, today_groups = self._att_rate(base + [('date', '=', today)])
        period_dom = base + [('date', '>=', ctx['start']), ('date', '<=', ctx['end'])]
        period_rate, period_groups = self._att_rate(period_dom)
        prev_rate, _g = self._att_rate(base + [('date', '>=', ctx['prev_start']), ('date', '<=', ctx['prev_end'])])
        sections = self.env['edu.mgmt.section'].search(self._section_domain(ctx))
        taken = self.env['edu.mgmt.attendance.sheet'].search([('date', '=', today), ('section_id', 'in', sections.ids)])
        pending = sections - taken.section_id
        Student = self.env['edu.mgmt.student']
        short = Student.search(self._student_domain(ctx) + [('edu_mgmt_short_attendance', '=', True)])
        leaves = self.env['edu.mgmt.leave.request'].search_count([('state', '=', 'submitted')])
        days = [d for d in self._days(ctx) if d.weekday() != 6]
        trend = [self._att_rate(base + [('date', '=', d)])[0] for d in days]
        kpis = [
            kpi(_("Today's Attendance"), today_rate or 0, 'pct', icon='fa-check-square-o', target=90,
                color='success' if (today_rate or 0) >= 85 else 'warning',
                sub=_('%(p)s present · %(a)s absent', p=today_groups.get('present', 0), a=today_groups.get('absent', 0))),
            kpi(_('Period Attendance'), period_rate or 0, 'pct', color='info', icon='fa-calendar', prev=prev_rate,
                spark=[t for t in trend if t is not None][-10:], sub=ctx['period_label'], target=90),
            kpi(_('Sheets Pending Today'), len(pending), color='danger' if pending else 'success', good='down',
                icon='fa-pencil-square-o', sub=_('of %s sections', len(sections)),
                action=act(_('Sections without attendance today'), 'edu.mgmt.section', [('id', 'in', pending.ids)])),
            kpi(_('Short Attendance'), len(short), color='danger', icon='fa-user-times', good='down',
                sub=_('below %s%%', self.env.company.edu_mgmt_min_attendance),
                action=act(_('Short Attendance'), 'edu.mgmt.student', [('id', 'in', short.ids)])),
            kpi(_('Late Arrivals'), period_groups.get('late', 0), color='warning', icon='fa-clock-o', good='down',
                action=act(_('Late Arrivals'), 'edu.mgmt.attendance.line', period_dom + [('status', '=', 'late')],
                           ('list',))),
            kpi(_('Leave Requests'), leaves, color='secondary', icon='fa-envelope-open-o', good='down',
                action=act(_('Leave Requests'), 'edu.mgmt.leave.request', [('state', '=', 'submitted')])),
        ]
        weekdays = [(i, _(name)) for i, name in enumerate(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'])]
        heat_rows, heat_values = [], []
        lines = Line.search_read(period_dom, ['section_id', 'date', 'status'])
        cell = defaultdict(lambda: [0, 0])
        for line in lines:
            if line['status'] == 'leave':
                continue
            key = (line['section_id'][1] if line['section_id'] else '-', fields.Date.to_date(line['date']).weekday())
            cell[key][1] += 1
            if line['status'] in ('present', 'late', 'half_day'):
                cell[key][0] += 1
        for name in sorted({k[0] for k in cell}):
            heat_rows.append(name)
            heat_values.append([pct(*cell[(name, i)]) if cell[(name, i)][1] else None for i, _n in weekdays])
        by_class = defaultdict(lambda: [0, 0])
        for line in Line.search_read(period_dom, ['class_id', 'status']):
            if line['status'] == 'leave':
                continue
            k = line['class_id'][1] if line['class_id'] else '-'
            by_class[k][1] += 1
            by_class[k][0] += line['status'] in ('present', 'late', 'half_day')
        s_labels, s_values, s_drills = self._group('edu.mgmt.attendance.line', period_dom, 'status',
                                                   drill_views=('list',))
        charts = [
            chart('at_gauge', _('Period Attendance'), 'gauge', [_('Attended'), _('Missed')],
                  [{'data': [period_rate or 0, max(0, 100 - (period_rate or 0))]}], fmt='pct', subtitle=_('Target 90%')),
            chart('at_trend', _('Daily Attendance %'), 'line', [d.strftime('%d %b') for d in days],
                  [{'label': _('Attendance %'), 'data': trend}], size=8, fmt='pct'),
            chart('at_class', _('Attendance % by Class'), 'bar', list(by_class),
                  [{'label': _('Attendance %'), 'data': [pct(*v) for v in by_class.values()]}], fmt='pct'),
            chart('at_status', _('Attendance by Status'), 'doughnut', s_labels, [{'data': s_values}], drills=s_drills),
        ]
        matrices = [matrix('at_heat', _('Attendance Heatmap (section x weekday)'), heat_rows, [w[1] for w in weekdays],
                           heat_values, size=8, subtitle=ctx['period_label'])] if heat_rows else []
        absentees = Line._read_group(period_dom + [('status', '=', 'absent')], ['student_id'], ['__count'],
                                     order='__count desc', limit=12)
        rows = [[s.display_name, s.section_id.display_name or '-', c, s.primary_guardian_id.phone or '-']
                for s, c in absentees]
        tables = [table('at_absent', _('Most Absent'), [_('Student'), _('Section'), _('Days Absent'), _('Guardian Phone')],
                        rows, row_actions=[act(s.display_name, 'edu.mgmt.attendance.line',
                                               period_dom + [('student_id', '=', s.id)], ('list',)) for s, _c in absentees],
                        fmts=['text', 'text', 'int', 'text'])]
        if pending and today.weekday() != 6:
            ctx['insights'].append(insight('warning', 'fa-pencil-square-o', _(
                'Attendance not marked today for %s sections', len(pending)),
                act(_('Sections without attendance today'), 'edu.mgmt.section', [('id', 'in', pending.ids)])))
        if short:
            ctx['insights'].append(insight('danger', 'fa-user-times', _(
                '%s students are below the minimum attendance', len(short)),
                act(_('Short Attendance'), 'edu.mgmt.student', [('id', 'in', short.ids)])))
        return {'title': _('Attendance'), 'icon': 'fa-calendar-check-o', 'kpis': kpis, 'charts': charts,
                'tables': tables, 'matrices': matrices}

    # ==================================================================
    # 6. Exams
    # ==================================================================
    def _section_exams(self, ctx):
        if not self._has('edu.mgmt.exam.result'):
            return None
        _ = self.env._
        Exam = self.env['edu.mgmt.exam']
        domain = [('state', '=', 'published')]
        if ctx['year']:
            domain.append(('academic_year_id', '=', ctx['year'].id))
        exams = Exam.search(domain, order='date_start desc')
        running_dom = [('state', 'in', ('scheduled', 'marks'))]
        to_enter_dom = [('exam_id.state', '=', 'marks'), ('is_entered', '=', False)]
        to_enter = self.env['edu.mgmt.exam.mark'].search_count(to_enter_dom)
        base_kpis = [
            kpi(_('Exams in Progress'), Exam.search_count(running_dom), color='warning', icon='fa-pencil',
                action=act(_('Exams'), 'edu.mgmt.exam', running_dom)),
            kpi(_('Marks Not Entered'), to_enter, color='danger' if to_enter else 'success', icon='fa-keyboard-o',
                good='down', action=act(_('Marks Entry'), 'edu.mgmt.exam.mark', to_enter_dom, ('list',))),
        ]
        if to_enter:
            ctx['insights'].append(insight('warning', 'fa-keyboard-o', _('%s marks are still to be entered', to_enter),
                                           act(_('Marks Entry'), 'edu.mgmt.exam.mark', to_enter_dom, ('list',))))
        if not exams:
            return {'title': _('Examinations & Results'), 'icon': 'fa-trophy', 'kpis': base_kpis}
        exam = exams[0]
        results = exam.result_ids
        if ctx['campus']:
            results = results.filtered(lambda r: r.section_id.campus_id == ctx['campus'])
        judged = results.filtered(lambda r: r.result_status not in ('pending', 'absent'))
        passed = judged.filtered(lambda r: r.result_status == 'pass')
        pass_rate = pct(len(passed), len(judged))
        prev_rate = None
        if len(exams) > 1:
            pj = exams[1].result_ids.filtered(lambda r: r.result_status not in ('pending', 'absent'))
            prev_rate = pct(len(pj.filtered(lambda r: r.result_status == 'pass')), len(pj))
        avg = round(sum(judged.mapped('percentage')) / len(judged), 1) if judged else 0
        result_dom = [('exam_id', '=', exam.id)]
        kpis = [
            kpi(_('Latest Result'), len(results), sub=exam.name, icon='fa-trophy',
                action=act(exam.name, 'edu.mgmt.exam.result', result_dom)),
            kpi(_('Pass Rate'), pass_rate, 'pct', color='success', icon='fa-check-circle', prev=prev_rate, target=90,
                spark=[pct(len(e.result_ids.filtered(lambda r: r.result_status == 'pass')),
                           len(e.result_ids.filtered(lambda r: r.result_status not in ('pending', 'absent'))))
                       for e in exams[:6][::-1]]),
            kpi(_('Average %'), avg, 'pct', color='info', icon='fa-line-chart'),
            kpi(_('A1 / A Grades'), len(judged.filtered(lambda r: r.grade in ('A1', 'A', 'A*', 'A-'))), color='primary',
                icon='fa-star'),
            kpi(_('Fail / Supplementary'), len(judged) - len(passed), color='danger', icon='fa-times-circle', good='down',
                action=act(_('Fail / Supplementary'), 'edu.mgmt.exam.result',
                           result_dom + [('result_status', 'in', ('fail', 'supplementary'))])),
        ] + base_kpis
        order = [l.grade for l in exam.grading_scale_id.line_ids.sorted('min_percentage', reverse=True)]
        grade_count = defaultdict(int)
        for r in judged:
            grade_count[r.grade or '-'] += 1
        grade_labels = [g for g in order if g in grade_count] + [g for g in grade_count if g not in order]
        grade_drills = [act(_('Grade %s', g), 'edu.mgmt.exam.result', result_dom + [('grade', '=', g)]) for g in grade_labels]
        section_stats = []
        for section in judged.section_id:
            sr = judged.filtered(lambda r, s=section: r.section_id == s)
            section_stats.append((section, pct(len(sr.filtered(lambda r: r.result_status == 'pass')), len(sr)),
                                  round(sum(sr.mapped('percentage')) / len(sr), 1)))
        subjects = sorted({m.subject_id.name for m in results.mark_ids})
        sections = [s[0] for s in section_stats]
        heat = []
        for section in sections:
            row = []
            for subject in subjects:
                marks = results.mark_ids.filtered(lambda m, s=section, sub=subject: m.section_id == s
                                                  and m.subject_id.name == sub and m.is_entered and not m.is_absent)
                row.append(round(sum(marks.mapped('percentage')) / len(marks), 1) if marks else None)
            heat.append(row)
        subject_avg = []
        for subject in subjects:
            marks = results.mark_ids.filtered(lambda m, sub=subject: m.subject_id.name == sub and m.is_entered
                                              and not m.is_absent)
            if marks:
                subject_avg.append((subject, round(sum(marks.mapped('percentage')) / len(marks), 1),
                                    pct(len(marks.filtered('is_pass')), len(marks))))
        subject_avg.sort(key=lambda x: x[1])
        trend = [(e.name, pct(len(e.result_ids.filtered(lambda r: r.result_status == 'pass')),
                              len(e.result_ids.filtered(lambda r: r.result_status not in ('pending', 'absent')))),
                  round(sum(e.result_ids.mapped('percentage')) / len(e.result_ids), 1) if e.result_ids else 0)
                 for e in exams[:6][::-1]]
        bands = [(_('90-100'), 90, 101), (_('80-89'), 80, 90), (_('70-79'), 70, 80), (_('60-69'), 60, 70),
                 (_('50-59'), 50, 60), (_('33-49'), 33, 50), (_('< 33'), 0, 33)]
        band_values = [len(judged.filtered(lambda r, lo=lo, hi=hi: lo <= r.percentage < hi)) for _l, lo, hi in bands]
        band_drills = [act(l, 'edu.mgmt.exam.result', result_dom + [('percentage', '>=', lo), ('percentage', '<', hi)])
                       for l, lo, hi in bands]
        charts = [
            chart('ex_gauge', _('Pass Rate'), 'gauge', [_('Pass'), _('Not passed')], [{'data': [pass_rate, 100 - pass_rate]}],
                  fmt='pct', subtitle=exam.name),
            chart('ex_grades', _('Grade Distribution'), 'doughnut', grade_labels, [{'data': [grade_count[g] for g in grade_labels]}],
                  drills=grade_drills),
            chart('ex_bands', _('Score Distribution'), 'bar', [b[0] for b in bands],
                  [{'label': _('Students'), 'data': band_values}], drills=band_drills),
            chart('ex_sections', _('Section Comparison'), 'bar', [s[0].display_name for s in section_stats],
                  [{'label': _('Pass %'), 'data': [s[1] for s in section_stats]},
                   {'label': _('Average %'), 'data': [s[2] for s in section_stats]}], size=6, fmt='pct',
                  drills=[act(s[0].display_name, 'edu.mgmt.exam.result', result_dom + [('section_id', '=', s[0].id)])
                          for s in section_stats]),
            chart('ex_subjects', _('Subject Analysis'), 'hbar', [s[0] for s in subject_avg],
                  [{'label': _('Average %'), 'data': [s[1] for s in subject_avg]},
                   {'label': _('Pass %'), 'data': [s[2] for s in subject_avg]}], size=6, fmt='pct'),
            chart('ex_trend', _('Performance Trend by Exam'), 'line', [t[0] for t in trend],
                  [{'label': _('Pass %'), 'data': [t[1] for t in trend]},
                   {'label': _('Average %'), 'data': [t[2] for t in trend]}], size=6, fmt='pct'),
        ]
        matrices = [matrix('ex_heat', _('Subject x Section Average %'), [s.display_name for s in sections], subjects,
                           heat, size=6, subtitle=exam.name)] if sections and subjects else []
        top = judged.sorted(lambda r: -r.percentage)[:10]
        tables = [table('ex_top', _('Top 10 - %s', exam.name), ['#', _('Student'), _('Section'), '%', _('Grade'),
                                                               _('Position')],
                        [[i + 1, r.student_id.name, r.section_id.display_name, r.percentage, r.grade or '-',
                          r.position_section or '-'] for i, r in enumerate(top)],
                        action=act(exam.name, 'edu.mgmt.exam.result', result_dom),
                        row_actions=[act(r.student_id.name, 'edu.mgmt.exam.result', [], ('form',), res_id=r.id)
                                     for r in top], fmts=['int', 'text', 'text', 'pct', 'text', 'text'])]
        if subject_avg and subject_avg[0][1] < 50:
            ctx['insights'].append(insight('warning', 'fa-book', _(
                'Weakest subject in %(exam)s: %(sub)s (average %(avg)s%%)', exam=exam.name, sub=subject_avg[0][0],
                avg=subject_avg[0][1])))
        return {'title': _('Examinations & Results'), 'icon': 'fa-trophy', 'kpis': kpis, 'charts': charts,
                'tables': tables, 'matrices': matrices}

    # ==================================================================
    # 7. Performance scorecards (campus & teacher)
    # ==================================================================
    def _section_performance(self, ctx):
        _ = self.env._
        has_att = self._has('edu.mgmt.attendance.line')
        has_exam = self._has('edu.mgmt.exam.result')
        has_fee = self._fees_available()
        if not (has_att or has_exam or has_fee):
            return None
        Student = self.env['edu.mgmt.student']
        latest_exam = self.env['edu.mgmt.exam'].search(
            [('state', '=', 'published')] + ([('academic_year_id', '=', ctx['year'].id)] if ctx['year'] else []),
            order='date_start desc', limit=1) if has_exam else None
        period = [('date', '>=', ctx['start']), ('date', '<=', ctx['end'])]

        def metrics(student_dom, section_ids):
            students = Student.search(student_dom)
            att = self._att_rate(self._att_base(ctx) + period + [('section_id', 'in', section_ids)])[0] if has_att else None
            pass_rate = None
            if latest_exam:
                res = latest_exam.result_ids.filtered(lambda r: r.section_id.id in section_ids
                                                      and r.result_status not in ('pending', 'absent'))
                pass_rate = pct(len(res.filtered(lambda r: r.result_status == 'pass')), len(res)) if res else None
            coll = None
            if has_fee:
                moves = self.env['account.move'].search(self._fee_base(ctx) + [
                    ('edu_mgmt_student_id', 'in', students.ids), ('invoice_date', '>=', ctx['start']),
                    ('invoice_date', '<=', ctx['end'])])
                total = sum(moves.mapped('amount_total'))
                coll = pct(total - moves._edu_mgmt_outstanding(), total) if total else None
            return len(students), att, pass_rate, coll

        tables, matrices = [], []
        campuses = ctx['campus'] or self.env['edu.mgmt.campus'].search([])
        rows, heat = [], []
        for campus in campuses:
            sections = self.env['edu.mgmt.section'].search(
                [('campus_id', '=', campus.id)] + ([('academic_year_id', '=', ctx['year'].id)] if ctx['year'] else []))
            n, att, pr, coll = metrics([('state', '=', 'active'), ('campus_id', '=', campus.id)], sections.ids)
            rows.append([campus.name, n, att, pr, coll])
            heat.append([att, pr, coll])
        if rows:
            matrices.append(matrix('pf_campus', _('Campus Scorecard'), [r[0] for r in rows],
                                   [_('Attendance %'), _('Pass %'), _('Collection %')], heat, size=6,
                                   subtitle=_('Students: %s', ', '.join(f'{r[0]} {r[1]}' for r in rows))))
        teachers = self.env['hr.employee'].search([('edu_mgmt_is_teacher', '=', True)])
        t_rows, t_actions = [], []
        for teacher in teachers:
            sections = self.env['edu.mgmt.section'].search(self._section_domain(ctx) + [('class_teacher_id', '=', teacher.id)])
            if not sections:
                continue
            n, att, pr, _c = metrics([('state', '=', 'active'), ('section_id', 'in', sections.ids)], sections.ids)
            t_rows.append([teacher.name, ', '.join(sections.mapped('name')), n, att, pr])
            t_actions.append(act(teacher.name, 'edu.mgmt.section', [('id', 'in', sections.ids)]))
        if t_rows:
            tables.append(table('pf_teacher', _('Class Teacher Scorecard'), [_('Teacher'), _('Sections'), _('Students'),
                                                                             _('Attendance %'), _('Pass %')],
                                t_rows, size=6, row_actions=t_actions, fmts=['text', 'text', 'int', 'bar', 'bar']))
        if not tables and not matrices:
            return None
        return {'title': _('Performance Scorecards'), 'icon': 'fa-bar-chart', 'kpis': [], 'charts': [],
                'tables': tables, 'matrices': matrices}

    # ==================================================================
    # 8. Timetable
    # ==================================================================
    def _section_timetable(self, ctx):
        if not self._has('edu.mgmt.timetable.line'):
            return None
        _ = self.env._
        Line = self.env['edu.mgmt.timetable.line']
        active_domain = [('state', '=', 'active')]
        load = Line._read_group(active_domain + [('teacher_id', '!=', False)], ['teacher_id'], ['__count'],
                                order='__count desc', limit=15)
        today = ctx['today']
        subs_today = self.env['edu.mgmt.substitution'].search([('date', '=', today), ('state', '!=', 'cancelled')])
        weekday = str(today.weekday())
        lectures_dom = active_domain + [('weekday', '=', weekday), ('subject_id', '!=', False)]
        kpis = [
            kpi(_('Active Timetables'), self.env['edu.mgmt.timetable'].search_count(active_domain), icon='fa-table',
                action=act(_('Timetables'), 'edu.mgmt.timetable', active_domain)),
            kpi(_('Lectures Today'), Line.search_count(lectures_dom), color='info', icon='fa-clock-o',
                action=act(_("Today's Lectures"), 'edu.mgmt.timetable.line', lectures_dom, ('list',))),
            kpi(_('Arrangements Today'), len(subs_today), color='warning', icon='fa-exchange',
                action=act(_('Arrangements'), 'edu.mgmt.substitution', [('date', '=', today)])),
            kpi(_('Avg Weekly Load'), round(sum(c for _t, c in load) / len(load), 1) if load else 0, 'float',
                color='secondary', icon='fa-briefcase'),
        ]
        day_labels, day_values, day_drills = self._group('edu.mgmt.timetable.line', active_domain + [('subject_id', '!=', False)],
                                                         'weekday', drill_views=('list',))
        charts = [
            chart('tt_load', _('Teacher Weekly Lectures'), 'hbar', [t.name for t, _c in load],
                  [{'label': _('Lectures / week'), 'data': [c for _t, c in load]}], size=8,
                  drills=[act(t.name, 'edu.mgmt.timetable.line', active_domain + [('teacher_id', '=', t.id)], ('list',))
                          for t, _c in load]),
            chart('tt_days', _('Lectures by Day'), 'bar', day_labels, [{'label': _('Lectures'), 'data': day_values}],
                  drills=day_drills),
        ]
        rows = [[s.line_id.timing_id.display_name, s.section_id.display_name, s.subject_id.name or '-',
                 s.absent_teacher_id.name, s.substitute_teacher_id.name] for s in subs_today]
        tables = [table('tt_subs', _("Today's Arrangements"), [_('Period'), _('Section'), _('Subject'), _('Absent'),
                                                               _('Substitute')], rows)] if rows else []
        return {'title': _('Timetable'), 'icon': 'fa-table', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 9. LMS
    # ==================================================================
    def _section_lms(self, ctx):
        if not self._has('edu.mgmt.assignment'):
            return None
        _ = self.env._
        courses = self.env['slide.channel'].sudo().search([('edu_mgmt_section_ids', '!=', False)])
        members = self.env['slide.channel.partner'].sudo().search([('channel_id', 'in', courses.ids),
                                                                   ('member_status', '!=', 'invited')])
        Sub = self.env['edu.mgmt.assignment.submission']
        now = fields.Datetime.now()
        upcoming = self.env['edu.mgmt.live.class'].search([('state', '=', 'scheduled'), ('stop', '>=', now)],
                                                          order='start', limit=8)
        subs = Sub.search([('assignment_id.state', '!=', 'draft')])
        due = subs.filtered(lambda s: s.state != 'pending' or (s.deadline and s.deadline < now))
        on_time = due.filtered(lambda s: s.state in ('submitted', 'graded') and not s.is_late)
        to_grade_dom = [('state', '=', 'submitted')]
        kpis = [
            kpi(_('Online Courses'), len(courses), icon='fa-laptop', sub=_('%s enrolled', len(members))),
            kpi(_('Avg Course Progress'), round(sum(members.mapped('completion')) / len(members), 1) if members else 0,
                'pct', color='success', icon='fa-tasks', target=80),
            kpi(_('On-time Submission'), pct(len(on_time), len(due)), 'pct', color='info', icon='fa-check'),
            kpi(_('Submissions to Grade'), Sub.search_count(to_grade_dom), color='warning', icon='fa-inbox', good='down',
                action=act(_('Submissions to Grade'), 'edu.mgmt.assignment.submission', to_grade_dom)),
            kpi(_('Upcoming Live Classes'), len(upcoming), color='secondary', icon='fa-video-camera',
                action=act(_('Live Classes'), 'edu.mgmt.live.class',
                           [('state', '=', 'scheduled'), ('stop', '>=', fields.Datetime.to_string(now))])),
        ]
        s_labels, s_values, s_drills = self._group('edu.mgmt.assignment.submission', [('assignment_id.state', '!=', 'draft')],
                                                   'state')
        course_rows = []
        for course in courses:
            m = members.filtered(lambda x, c=course: x.channel_id == c)
            course_rows.append((course.name, round(sum(m.mapped('completion')) / len(m), 1) if m else 0))
        charts = [
            chart('lm_subs', _('Submission Status'), 'doughnut', s_labels, [{'data': s_values}], drills=s_drills),
            chart('lm_courses', _('Average Progress by Course'), 'hbar', [c[0] for c in course_rows],
                  [{'label': _('Progress %'), 'data': [c[1] for c in course_rows]}], size=8, fmt='pct'),
        ]
        rows = [[fields.Datetime.to_string(fields.Datetime.context_timestamp(self, lc.start))[:16], lc.name,
                 lc.subject_id.name or '-', ', '.join(lc.section_ids.mapped('display_name')), lc.teacher_id.name or '-']
                for lc in upcoming]
        tables = [table('lm_live', _('Upcoming Live Classes'), [_('When'), _('Topic'), _('Subject'), _('Sections'),
                                                                 _('Teacher')], rows, size=8)] if rows else []
        return {'title': _('E-Learning'), 'icon': 'fa-laptop', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 10. Library
    # ==================================================================
    def _section_library(self, ctx):
        if not self._has('edu.mgmt.library.issue'):
            return None
        _ = self.env._
        Issue = self.env['edu.mgmt.library.issue']
        today = ctx['today']
        issued_domain = [('state', '=', 'issued')]
        overdue_domain = issued_domain + [('due_date', '<', today)]
        unpaid_domain = [('fine_amount', '>', 0), ('fine_paid', '=', False)]
        period_dom = [('issue_date', '>=', ctx['start']), ('issue_date', '<=', ctx['end'])]
        c_labels, c_values, c_drills = self._group('edu.mgmt.library.copy', [], 'state')
        kpis = [
            kpi(_('Titles'), self.env['edu.mgmt.library.book'].search_count([]), icon='fa-book',
                action=act(_('Books'), 'edu.mgmt.library.book', [], ('kanban', 'list', 'form'))),
            kpi(_('Copies'), sum(c_values), color='secondary', icon='fa-clone'),
            kpi(_('Issued in Period'), Issue.search_count(period_dom), color='info', icon='fa-share',
                prev=Issue.search_count([('issue_date', '>=', ctx['prev_start']), ('issue_date', '<=', ctx['prev_end'])]),
                action=act(_('Issues'), 'edu.mgmt.library.issue', period_dom)),
            kpi(_('Overdue'), Issue.search_count(overdue_domain), color='danger', icon='fa-exclamation', good='down',
                action=act(_('Overdue Books'), 'edu.mgmt.library.issue', overdue_domain)),
            kpi(_('Unpaid Fines'), sum(Issue.search(unpaid_domain).mapped('fine_amount')), 'money', color='warning',
                icon='fa-money', good='down', action=act(_('Unpaid Fines'), 'edu.mgmt.library.issue', unpaid_domain)),
        ]
        k_labels, k_values, k_drills = self._group('edu.mgmt.library.issue', [], 'book_id.category_id')
        popular = Issue._read_group([], ['book_id'], ['__count'], order='__count desc', limit=8)
        charts = [
            chart('li_copies', _('Copies by Status'), 'doughnut', c_labels, [{'data': c_values}], drills=c_drills),
            chart('li_category', _('Circulation by Category'), 'hbar', k_labels,
                  [{'label': _('Issues'), 'data': k_values}], drills=k_drills),
            chart('li_popular', _('Most Borrowed'), 'hbar', [b.name for b, _c in popular],
                  [{'label': _('Issues'), 'data': [c for _b, c in popular]}]),
        ]
        overdue = Issue.search(overdue_domain, order='due_date', limit=10)
        rows = [[i.copy_id.accession_no, i.book_id.name, i.partner_id.name, fields.Date.to_string(i.due_date),
                 i.overdue_days] for i in overdue]
        tables = [table('li_overdue', _('Overdue Books'), [_('Accession'), _('Title'), _('Borrower'), _('Due'),
                                                           _('Days Late')], rows,
                        fmts=['text', 'text', 'text', 'text', 'int'])] if rows else []
        if overdue:
            ctx['insights'].append(insight('info', 'fa-book', _('%s library books are overdue', Issue.search_count(overdue_domain)),
                                           act(_('Overdue Books'), 'edu.mgmt.library.issue', overdue_domain)))
        return {'title': _('Library'), 'icon': 'fa-book', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 11. Transport
    # ==================================================================
    def _section_transport(self, ctx):
        if not self._has('edu.mgmt.transport.route'):
            return None
        _ = self.env._
        routes = self.env['edu.mgmt.transport.route'].search([])
        active_domain = [('state', '=', 'active')]
        riders = self.env['edu.mgmt.transport.allocation'].search(active_domain)
        seats = sum(routes.mapped('capacity'))
        soon = ctx['today'] + timedelta(days=30)
        expiring = self.env['edu.mgmt.transport.vehicle'].search(
            ['|', '|', ('fitness_expiry', '<=', soon), ('route_permit_expiry', '<=', soon), ('insurance_expiry', '<=', soon)])
        kpis = [
            kpi(_('Routes'), len(routes), icon='fa-road', action=act(_('Routes'), 'edu.mgmt.transport.route', [])),
            kpi(_('Students on Transport'), len(riders), color='info', icon='fa-bus',
                action=act(_('Student Transport'), 'edu.mgmt.transport.allocation', active_domain)),
            kpi(_('Seat Utilization'), pct(len(riders), seats), 'pct', color='success', icon='fa-pie-chart', target=85),
            kpi(_('Monthly Transport Fee'), sum(riders.mapped('monthly_fee')), 'money', color='secondary', icon='fa-money'),
            kpi(_('Documents Expiring'), len(expiring), color='danger' if expiring else 'success', good='down',
                icon='fa-file-o', sub=_('within 30 days'),
                action=act(_('Vehicles'), 'edu.mgmt.transport.vehicle', [('id', 'in', expiring.ids)])),
        ]
        charts = [chart('tr_routes', _('Route Occupancy'), 'bar', [r.name for r in routes],
                        [{'label': _('Students'), 'data': [r.student_count for r in routes]},
                         {'label': _('Free Seats'), 'data': [max(0, r.seats_available) for r in routes]}],
                        size=8, stacked=True,
                        drills=[act(r.name, 'edu.mgmt.transport.allocation', active_domain + [('route_id', '=', r.id)])
                                for r in routes])]
        rows = []
        for v in expiring:
            for label, value in ((_('Fitness'), v.fitness_expiry), (_('Route Permit'), v.route_permit_expiry),
                                 (_('Insurance'), v.insurance_expiry)):
                if value and value <= soon:
                    rows.append([v.name, v.driver_name or '-', label, fields.Date.to_string(value)])
        tables = [table('tr_docs', _('Expiring Vehicle Documents'), [_('Vehicle'), _('Driver'), _('Document'),
                                                                     _('Expiry')], rows, size=4)] if rows else []
        if expiring:
            ctx['insights'].append(insight('danger', 'fa-bus', _('%s vehicles have documents expiring within 30 days', len(expiring)),
                                           act(_('Vehicles'), 'edu.mgmt.transport.vehicle', [('id', 'in', expiring.ids)])))
        return {'title': _('Transport'), 'icon': 'fa-bus', 'kpis': kpis, 'charts': charts, 'tables': tables}

    # ==================================================================
    # 12. Hostel
    # ==================================================================
    def _section_hostel(self, ctx):
        if not self._has('edu.mgmt.hostel'):
            return None
        _ = self.env._
        hostels = self.env['edu.mgmt.hostel'].search([])
        capacity = sum(hostels.mapped('capacity'))
        occupied = sum(hostels.mapped('occupied'))
        residents_domain = [('state', '=', 'active')]
        residents = self.env['edu.mgmt.hostel.allocation'].search(residents_domain)
        kpis = [
            kpi(_('Hostels'), len(hostels), icon='fa-building', action=act(_('Hostels'), 'edu.mgmt.hostel', [])),
            kpi(_('Residents'), occupied, color='info', icon='fa-bed',
                action=act(_('Residents'), 'edu.mgmt.hostel.allocation', residents_domain)),
            kpi(_('Free Beds'), capacity - occupied, color='success', icon='fa-check'),
            kpi(_('Occupancy'), pct(occupied, capacity), 'pct', color='warning', icon='fa-pie-chart', target=90),
            kpi(_('Monthly Rent + Mess'), sum(residents.mapped('monthly_rent')) + sum(residents.mapped('monthly_mess')),
                'money', color='secondary', icon='fa-money'),
        ]
        charts = [
            chart('ho_gauge', _('Hostel Occupancy'), 'gauge', [_('Occupied'), _('Free')],
                  [{'data': [pct(occupied, capacity), 100 - pct(occupied, capacity)]}], fmt='pct'),
            chart('ho_occupancy', _('Beds by Hostel'), 'bar', [h.name for h in hostels],
                  [{'label': _('Occupied'), 'data': [h.occupied for h in hostels]},
                   {'label': _('Free'), 'data': [h.available for h in hostels]}], size=8, stacked=True,
                  drills=[act(h.name, 'edu.mgmt.hostel.allocation', residents_domain + [('hostel_id', '=', h.id)])
                          for h in hostels]),
        ]
        return {'title': _('Hostel'), 'icon': 'fa-building', 'kpis': kpis, 'charts': charts}

    # ==================================================================
    # 13. Messages
    # ==================================================================
    def _section_messages(self, ctx):
        if not self._has('edu.mgmt.sms.message'):
            return None
        _ = self.env._
        Message = self.env['edu.mgmt.sms.message']
        domain = [('create_date', '>=', fields.Datetime.to_string(ctx['start'])),
                  ('create_date', '<=', fields.Datetime.to_string(ctx['end'] + timedelta(days=1)))]
        states = dict(Message._read_group(domain, ['state'], ['__count']))
        if not states and not self.env['edu.mgmt.sms.gateway'].search_count([]):
            return None
        failed_dom = [('state', '=', 'failed')]
        kpis = [
            kpi(_('Sent'), states.get('sent', 0), color='success', icon='fa-paper-plane', sub=ctx['period_label'],
                action=act(_('Messages'), 'edu.mgmt.sms.message', domain + [('state', '=', 'sent')])),
            kpi(_('Failed'), states.get('failed', 0), color='danger', icon='fa-times', good='down',
                action=act(_('Failed Messages'), 'edu.mgmt.sms.message', failed_dom)),
            kpi(_('Queued'), states.get('queued', 0), color='warning', icon='fa-hourglass-o',
                action=act(_('Queued Messages'), 'edu.mgmt.sms.message', [('state', '=', 'queued')])),
            kpi(_('Delivery Rate'), pct(states.get('sent', 0), states.get('sent', 0) + states.get('failed', 0)), 'pct',
                color='info', icon='fa-signal'),
        ]
        o_labels, o_values, o_drills = self._group('edu.mgmt.sms.message', domain, 'origin')
        charts = [chart('ms_origin', _('Messages by Type'), 'doughnut', o_labels, [{'data': o_values}], drills=o_drills)]
        if states.get('failed'):
            ctx['insights'].append(insight('warning', 'fa-comments', _('%s SMS / WhatsApp messages failed', states['failed']),
                                           act(_('Failed Messages'), 'edu.mgmt.sms.message', failed_dom)))
        return {'title': _('SMS / WhatsApp'), 'icon': 'fa-comments', 'kpis': kpis, 'charts': charts}
