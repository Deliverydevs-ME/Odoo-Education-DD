from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.odoo_dd_education_management.tests.common import EduMgmtCommon


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestEduMgmtTransport(EduMgmtCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.van = cls.env['edu.mgmt.transport.vehicle'].create({
            'name': 'T-LEA-1234', 'capacity': 2, 'driver_name': 'Rafiq', 'driver_cnic': '3520211111113'})
        cls.route = cls.env['edu.mgmt.transport.route'].create({
            'name': 'T Route 1', 'vehicle_id': cls.van.id, 'monthly_fee': 5000,
            'stop_ids': [(0, 0, {'name': 'Barkat Market', 'pickup_time': 7.25}),
                         (0, 0, {'name': 'Far Stop', 'fee': 6000})]})
        cls.ali = cls._create_student('Ali Aslam')
        cls.sara = cls._create_student('Sara Aslam', gender='female', cnic=False)
        cls.bilal = cls._create_student('Bilal Khan', cnic=False, guardian_link_ids=[])

    def _alloc(self, student, stop=None, **kw):
        vals = {'student_id': student.id, 'route_id': self.route.id,
                'stop_id': (stop or self.route.stop_ids[0]).id}
        vals.update(kw)
        alloc = self.env['edu.mgmt.transport.allocation'].create(vals)
        alloc.action_activate()
        return alloc

    def test_fees_capacity_and_uniqueness(self):
        self.assertEqual(self.van.driver_cnic, '35202-1111111-3')
        a1 = self._alloc(self.ali)
        self.assertEqual(a1.monthly_fee, 5000)
        a2 = self._alloc(self.sara, stop=self.route.stop_ids[1], trip_type='pickup')
        self.assertEqual(a2.monthly_fee, 3600)  # 60% of the stop fee 6000
        self.assertEqual((self.route.student_count, self.route.seats_available), (2, 0))
        with self.assertRaises(ValidationError):
            self._alloc(self.bilal)
        with self.assertRaises(ValidationError):
            self._alloc(self.ali)
        self.assertEqual(self.ali.edu_mgmt_route_id, self.route)
        a1.action_stop()
        self.assertFalse(self.ali.edu_mgmt_route_id)
        self._alloc(self.bilal)
        html, _ = self.env['ir.actions.report']._render_qweb_html(
            'edu_mgmt_transport.action_report_route_sheet', self.route.ids)
        self.assertIn(b'Barkat Market', html)
