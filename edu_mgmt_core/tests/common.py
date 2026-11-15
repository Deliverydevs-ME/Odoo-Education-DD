from odoo.tests.common import TransactionCase


class EduMgmtCommon(TransactionCase):
    """Reusable fixture: one school with Class 9 -> Class 10 (Matric Science)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.year = env['edu.mgmt.academic.year'].create({
            'name': 'T2040-41', 'date_start': '2040-04-01', 'date_end': '2041-03-31'})
        cls.year.action_set_current()
        cls.next_year = env['edu.mgmt.academic.year'].create({
            'name': 'T2041-42', 'date_start': '2041-04-01', 'date_end': '2042-03-31'})
        cls.campus = env['edu.mgmt.campus'].create({'name': 'Main Campus', 'code': 'T-MC'})
        cls.math = env['edu.mgmt.subject'].create({'name': 'Mathematics', 'code': 'T-MATH'})
        cls.bio = env['edu.mgmt.subject'].create({'name': 'Biology', 'code': 'T-BIO', 'category': 'elective'})
        cls.cs = env['edu.mgmt.subject'].create({'name': 'Computer Science', 'code': 'T-CS', 'category': 'elective'})
        cls.program = env['edu.mgmt.program'].create({
            'name': 'Matric Science', 'code': 'T-MAT-SCI', 'level': 'secondary',
            'board_id': env.ref('edu_mgmt_core.board_bise_lahore').id})
        cls.class_10 = env['edu.mgmt.class'].create({
            'name': 'Class 10', 'program_id': cls.program.id, 'sequence': 2})
        cls.class_9 = env['edu.mgmt.class'].create({
            'name': 'Class 9', 'program_id': cls.program.id, 'sequence': 1,
            'next_class_id': cls.class_10.id,
            'subject_line_ids': [
                (0, 0, {'subject_id': cls.math.id, 'requirement': 'compulsory'}),
                (0, 0, {'subject_id': cls.bio.id, 'requirement': 'elective', 'elective_group': 'BIO/CS'}),
                (0, 0, {'subject_id': cls.cs.id, 'requirement': 'elective', 'elective_group': 'BIO/CS'}),
            ]})
        cls.section_9a = env['edu.mgmt.section'].create({
            'name': 'A', 'class_id': cls.class_9.id, 'academic_year_id': cls.year.id,
            'campus_id': cls.campus.id, 'capacity': 3})
        cls.father = env['edu.mgmt.guardian'].create({
            'name': 'Muhammad Aslam', 'cnic': '3520299999991', 'phone': '+923001234567'})

    @classmethod
    def _create_student(cls, name, **kw):
        vals = {
            'name': name, 'father_name': 'Muhammad Aslam', 'gender': 'male',
            'date_of_birth': '2012-05-10', 'cnic': '35202-1234567-3',
            'guardian_link_ids': [(0, 0, {'guardian_id': cls.father.id, 'relation': 'father',
                                          'is_primary': True})],
        }
        vals.update(kw)
        return cls.env['edu.mgmt.student'].create(vals)

    @classmethod
    def _enroll(cls, student, section):
        enrollment = cls.env['edu.mgmt.enrollment'].create({
            'student_id': student.id, 'section_id': section.id})
        enrollment.action_enroll()
        return enrollment
