# analizapp/authentication.py
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.db.models import Q

UserModel = get_user_model()

class EmailAuthBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        try:
            user = UserModel.objects.get(Q(email=username) | Q(username=username))
            if user.check_password(password):
                # Check approval status unless superuser/staff
                if user.is_superuser or user.is_staff:
                    return user
                try:
                    from analiz.models import UserStatus
                    user_status = UserStatus.objects.get(user=user)
                    if user_status.status == 'approved':
                        return user
                except UserStatus.DoesNotExist:
                    pass  # No status means pending, block
                return None
        except UserModel.DoesNotExist:
            return None
        return None

    def get_user(self, user_id):
        try:
            return UserModel.objects.get(pk=user_id)
        except UserModel.DoesNotExist:
            return None
