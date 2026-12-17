from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install', 'edu_mgmt')
class TestFeesInAccountingApp(HttpCase):

    def test_fee_menus_live_in_accounting(self):
        menu = self.env.ref('edu_mgmt_fees.menu_edu_mgmt_fees')
        self.assertEqual(menu.parent_id, self.env.ref('accountant.menu_accounting'))
        self.start_tour('/odoo', 'edu_mgmt_fees_accounting_menus', login='admin')

    def test_uninstall_hook_moves_menu_back(self):
        from odoo.addons.edu_mgmt_fees_accountant.hooks import uninstall_hook
        uninstall_hook(self.env)
        self.assertEqual(self.env.ref('edu_mgmt_fees.menu_edu_mgmt_fees').parent_id,
                         self.env.ref('account.menu_finance'))
