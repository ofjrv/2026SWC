from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("이메일은 필수입니다.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("nickname", extra_fields.get("nickname", "admin"))
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    nickname = models.CharField(max_length=30)

    birth_date = models.DateField(null=True, blank=True)  # 추가: 년/월/일을 합쳐 저장

    weight_schedule = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    weight_stranger = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    weight_weather = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    sleep_hours_baseline = models.DecimalField(
        max_digits=3, decimal_places=1, null=True, blank=True
    )
    self_diagnosis_completed = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nickname"]

    def __str__(self):
        return self.email