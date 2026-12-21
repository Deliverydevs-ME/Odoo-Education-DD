from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "edu_mgmt")
class TestFeesInAccountingApp(HttpCase):
    """Only meaningful when Enterprise accountant is installed in the test
    database; on Community this feature is a no-op (see hooks.py)."""

    def test_fee_menu_moves_when_accountant_present(self):
        accountant = self.env["ir.module.module"].sudo().search(
            [("name", "=", "accountant"), ("state", "=", "installed")], limit=1
        )
        if not accountant:
            self.skipTest("accountant (Enterprise) is not installed")
        menu = self.env.ref("menu_edu_mgmt_fees")
        self.assertEqual(menu.parent_id, self.env.ref("accountant.menu_accounting"))
        self.start_tour("/odoo", "edu_mgmt_fees_accounting_menus", login="admin")
