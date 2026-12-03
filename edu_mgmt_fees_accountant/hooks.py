def _move_fee_menu(env, parent_xmlid):
    menu = env.ref('edu_mgmt_fees.menu_edu_mgmt_fees', raise_if_not_found=False)
    parent = env.ref(parent_xmlid, raise_if_not_found=False)
    if menu and parent:
        menu.parent_id = parent


def post_init_hook(env):
    _move_fee_menu(env, 'accountant.menu_accounting')


def uninstall_hook(env):
    # Accounting's root menu is deleted with `accountant`; move the fee menu back to Invoicing first
    # (ir.ui.menu.parent_id is ondelete="restrict").
    _move_fee_menu(env, 'account.menu_finance')
