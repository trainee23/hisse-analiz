from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User


class UserStatus(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    registration_date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'user_status'
        verbose_name = 'User Status'
        verbose_name_plural = 'User Statuses'

    def __str__(self):
        return f"{self.user.username} - {self.get_status_display()}"


# Base model for dynamic tables
class DynamicTable(models.Model):
    """Base model for dynamically created tables"""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class MadenlerData(models.Model):
    id = models.IntegerField(primary_key=True)
    urun = models.DateField()
    simdi = models.DecimalField(max_digits=15, decimal_places=4)
    acilis = models.DecimalField(max_digits=15, decimal_places=4)
    yuksek = models.DecimalField(max_digits=15, decimal_places=4)
    dusuk = models.DecimalField(max_digits=15, decimal_places=4)
    fark = models.CharField(max_length=20)

    class Meta:
        managed = True
        db_table = 'madenler'

    def __str__(self):
        return f"{self.urun} - {self.simdi}"

class HisselerData(models.Model):
    id = models.AutoField(primary_key=True)
    urun = models.CharField(max_length=50, null=True, blank=True)
    tarih = models.DateField(null=True, blank=True)

    simdi = models.FloatField(null=True, blank=True)
    acilis = models.FloatField(null=True, blank=True)
    yuksek = models.FloatField(null=True, blank=True)
    dusuk = models.FloatField(null=True, blank=True)
    hac = models.FloatField(null=True, blank=True)
    fark = models.FloatField(null=True, blank=True)

    usdtry = models.FloatField(null=True, blank=True)
    dxy = models.FloatField(null=True, blank=True)
    bist = models.FloatField(null=True, blank=True)
    brent = models.FloatField(null=True, blank=True)
    gold = models.FloatField(null=True, blank=True)
    faiz = models.FloatField(null=True, blank=True)

    class Meta:
        managed = True
        db_table = 'hisseler'

    def __str__(self):
        return f"{self.urun} - {self.simdi}"

class Tbldenmee(models.Model):
    fiyat = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    tarih = models.DateField(null=True, blank=True)
    degisim = models.FloatField(null=True, blank=True)

    class Meta:
        managed = True
        db_table = 'tbldenmee'

    def __str__(self):
        return f"{self.fiyat} - {self.degisim}"


# Model to track uploaded files/tables
class UploadedFile(models.Model):
    """Track all uploaded CSV files and their table names"""
    table_name = models.CharField(max_length=100, unique=True)
    file_name = models.CharField(max_length=255)
    row_count = models.IntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'uploaded_files'
        verbose_name = 'Uploaded File'
        verbose_name_plural = 'Uploaded Files'

    def __str__(self):
        return f"{self.table_name} ({self.row_count} rows)"
