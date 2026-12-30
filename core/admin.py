from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from . import models as m


@admin.register(m.User)
class CHAUserAdmin(UserAdmin):
    list_display = ["username", "role", "is_approved"]
    list_filter = ["role", "is_approved"]
    fieldsets = UserAdmin.fieldsets + (("CHA", {"fields": ["role", "is_approved"]}),)
    actions = ["approve"]

    @admin.action(description="Approve selected users")
    def approve(self, request, queryset):
        queryset.update(is_approved=True)


admin.site.register([m.PatientProfile, m.DoctorProfile, m.BiometricReading, m.MedicalReport, m.ServiceOrder, m.EmergencyIntake])
