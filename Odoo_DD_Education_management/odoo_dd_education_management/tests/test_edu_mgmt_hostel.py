from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtHostel(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.hostel = cls.env['edu.mgmt.hostel'].create({
            'name': 'T Iqbal Hall', 'hostel_type': 'boys', 'mess_fee': 9000,
            'room_ids': [(0, 0, {'name': '101', 'capacity': 1, 'monthly_rent': 12000})]})
        cls.room = cls.hostel.room_ids
        cls.ali = cls._create_student('Ali Aslam')
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls.bilal = cls._create_student('Bilal Khan', cnic=False, guardian_link_ids=[])

    def _allot(self, student, **kw):
        vals = {'student_id': student.id, 'room_id': self.room.id}
        vals.update(kw)
        alloc = self.env['edu.mgmt.hostel.allocation'].create(vals)
        alloc.action_allot()
        return alloc

    def test_allocation_rules(self):
        alloc = self._allot(self.ali)
        self.assertEqual((alloc.monthly_rent, alloc.monthly_mess), (12000, 9000))
        self.assertEqual((self.hostel.capacity, self.hostel.occupied, self.hostel.available), (1, 1, 0))
        self.assertEqual(self.ali.edu_mgmt_hostel_room_id, self.room)
        with self.assertRaises(ValidationError):
            self._allot(self.sara)  # female student in a boys hostel
        with self.assertRaises(ValidationError):
            self._allot(self.bilal)  # room full
        alloc.action_vacate()
        no_mess = self._allot(self.bilal, with_mess=False)
        self.assertEqual(no_mess.monthly_mess, 0)
