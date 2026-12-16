"""DELETE /api/v1/account: delete your account and all your data."""

from flask_login import current_user, login_required, logout_user

from helpbot.api import api
from helpbot.services.account_service import delete_account


@api.delete("/account")
@login_required
def account():
    """Delete the current user's account, vehicles, and all their conversations."""
    user = current_user._get_current_object()
    delete_account(user)
    logout_user()

    return "", 204