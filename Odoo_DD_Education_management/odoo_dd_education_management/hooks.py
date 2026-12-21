def _move_fee_menu(env, parent_xmlid):
    menu = env.ref("menu_edu_mgmt_fees", raise_if_not_found=False)
    parent = env.ref(parent_xmlid, raise_if_not_found=False)
    if menu and parent:
        menu.parent_id = parent


def post_init_hook(env):
    """If Enterprise Accounting (accountant) happens to be installed, move the
    Education Fees menu into it. No hard dependency on accountant: on
    Community this is a no-op (env.ref safely returns None)."""
    _move_fee_menu(env, "accountant.menu_accounting")
