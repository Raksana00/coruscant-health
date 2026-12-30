from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from . import models as m


class FlowTests(TestCase):
    def make(self, name, kind, approved=True):
        return m.User.objects.create_user(name, password="Str0ng-pass!", role=kind, is_approved=approved)

    def setUp(self):
        self.p = self.make("pat", "patient")
        self.d = self.make("doc", "doctor")

    def test_unapproved_cannot_sign_in(self):
        self.make("new", "patient", False)
        r = self.client.post("/login/", {"username": "new", "password": "Str0ng-pass!"})
        self.assertContains(r, "waiting for administrator approval")

    def test_only_admin_approves(self):
        u = self.make("new", "doctor", False)
        self.client.force_login(self.p)
        self.assertEqual(self.client.post(f"/approve/{u.pk}/").status_code, 403)
        self.client.force_login(self.make("boss", "admin"))
        self.client.post(f"/approve/{u.pk}/")
        u.refresh_from_db()
        self.assertTrue(u.is_approved)

    def test_patient_cannot_see_others(self):
        self.client.force_login(self.make("other", "patient"))
        self.assertEqual(self.client.get(f"/patient/{self.p.pk}/").status_code, 403)

    def test_document_is_encrypted_and_restored(self):
        self.client.force_login(self.p)
        self.client.post(f"/patient/{self.p.pk}/document/", {"file": SimpleUploadedFile("a.txt", b"secret-data")})
        doc = m.EncryptedDocument.objects.get()
        self.assertNotIn(b"secret-data", bytes(doc.blob))
        self.assertEqual(self.client.get(f"/document/{doc.pk}/").content, b"secret-data")

    def test_csv_import(self):
        self.client.force_login(self.p)
        data = b"heart_rate,spo2,temperature,systolic,diastolic\n80,98,36.6,120,80\n"
        self.client.post(f"/patient/{self.p.pk}/csv/", {"file": SimpleUploadedFile("d.csv", data)})
        self.assertEqual(m.BiometricReading.objects.count(), 1)

    def test_order_flow(self):
        self.client.force_login(self.d)
        self.client.post(f"/patient/{self.p.pk}/order/", {"service": "ct"})
        order = m.ServiceOrder.objects.get()
        self.client.force_login(self.make("lab", "department"))
        self.client.post(f"/order/{order.pk}/", {"result": "Clear"})
        order.refresh_from_db()
        self.assertEqual(order.status, "completed")

    def test_emergency_intake(self):
        self.client.force_login(self.make("er", "emergency"))
        self.client.post("/intake/", {"first_name": "A", "last_name": "B", "complaint": "Fever", "priority": 1})
        self.assertEqual(m.EmergencyIntake.objects.get().priority, 1)
