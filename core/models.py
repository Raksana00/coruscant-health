from django.contrib.auth.models import AbstractUser
from django.db import models

ROLES = [(r, r.title()) for r in ("patient", "doctor", "department", "admin", "emergency")]


class User(AbstractUser):
    role = models.CharField(max_length=12, choices=ROLES, default="patient")
    is_approved = models.BooleanField(default=False)

    @property
    def kind(self):
        return "admin" if self.is_superuser else self.role

    def __str__(self):
        return self.get_full_name() or self.username


class PatientProfile(models.Model):
    user = models.OneToOneField(User, models.CASCADE, related_name="patient_profile")
    birth_date = models.DateField(null=True, blank=True)
    blood_type = models.CharField(max_length=3, blank=True)
    allergies = models.TextField(blank=True)


class DoctorProfile(models.Model):
    user = models.OneToOneField(User, models.CASCADE, related_name="doctor_profile")
    license_number = models.CharField(max_length=40, blank=True)
    speciality = models.CharField(max_length=80, blank=True)


class Record(models.Model):
    patient = models.ForeignKey(User, models.CASCADE, related_name="%(class)ss")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["-created", "-id"]


class BiometricReading(Record):
    heart_rate = models.PositiveIntegerField()
    spo2 = models.PositiveIntegerField("SpO2 %")
    temperature = models.DecimalField("Temperature °C", max_digits=4, decimal_places=1)
    systolic = models.PositiveIntegerField()
    diastolic = models.PositiveIntegerField()

    @property
    def alerts(self):
        checks = {"Heart rate": not 50 <= self.heart_rate <= 110, "Oxygen": self.spo2 < 94,
                  "Temperature": not 35.5 <= float(self.temperature) <= 37.8,
                  "Blood pressure": self.systolic >= 140 or self.diastolic >= 90}
        return [name for name, bad in checks.items() if bad]


class MedicalReport(Record):
    doctor = models.ForeignKey(User, models.PROTECT, related_name="+")
    diagnosis = models.TextField()
    prescription = models.TextField()


class ServiceOrder(Record):
    doctor = models.ForeignKey(User, models.PROTECT, related_name="+")
    service = models.CharField(max_length=10, choices=[("ct", "CT scan"), ("pet", "PET scan"), ("mri", "MRI"), ("xray", "X-ray"), ("blood", "Blood test")])
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=12, default="ordered", choices=[("ordered", "Ordered"), ("progress", "In progress"), ("completed", "Completed")])
    result = models.TextField(blank=True)


class Message(Record):
    sender = models.ForeignKey(User, models.CASCADE, related_name="+")
    body = models.TextField(max_length=2000)


class EncryptedDocument(Record):
    uploaded_by = models.ForeignKey(User, models.PROTECT, related_name="+")
    order = models.ForeignKey(ServiceOrder, models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=200)
    wrapped_key = models.BinaryField()
    blob = models.BinaryField()


class EmergencyIntake(Record):
    created_by = models.ForeignKey(User, models.PROTECT, related_name="+")
    complaint = models.TextField()
    priority = models.PositiveSmallIntegerField(choices=[(1, "Critical"), (2, "Urgent"), (3, "Stable")])
