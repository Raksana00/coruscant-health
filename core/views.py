import csv
import io
import logging
import uuid
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import crypto
from . import forms as f
from . import models as m

log = logging.getLogger("cha.audit")


def role(*allowed):
    def decorate(view):
        @wraps(view)
        @login_required
        def inner(request, *args, **kwargs):
            u = request.user
            if not (u.is_approved or u.is_superuser) or u.kind not in allowed:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return inner
    return decorate


def health(request):
    m.User.objects.exists()
    return JsonResponse({"status": "ok"})


def register(request):
    form = f.RegisterForm(request.POST or None)
    if form.is_valid():
        with transaction.atomic():
            user = form.save()
            if user.role == "doctor":
                m.DoctorProfile.objects.create(user=user, license_number=form.cleaned_data["license_number"])
            else:
                m.PatientProfile.objects.create(user=user)
        messages.success(request, "Registered. You can sign in once an administrator approves you.")
        return redirect("login")
    return render(request, "form.html", {"form": form, "title": "Create your account", "button": "Register"})


@login_required
def home(request):
    u = request.user
    if u.kind == "patient":
        return redirect("patient", u.pk)
    ctx = {}
    if u.kind == "doctor":
        ctx["patients"] = m.User.objects.filter(role="patient").order_by("last_name")
        ctx["intakes"] = m.EmergencyIntake.objects.order_by("priority", "-created")[:10]
    elif u.kind == "department":
        ctx["orders"] = m.ServiceOrder.objects.order_by("status", "created").reverse()
    elif u.kind == "admin":
        ctx["pending"] = m.User.objects.filter(is_approved=False, is_superuser=False, is_active=True)
    elif u.kind == "emergency":
        ctx["form"] = f.IntakeForm()
    return render(request, "home.html", ctx)


@role("admin")
@require_POST
def approve(request, pk):
    user = get_object_or_404(m.User, pk=pk)
    user.is_approved = True
    user.save(update_fields=["is_approved"])
    log.info("user %s approved by %s", pk, request.user.pk)
    return redirect("home")


@role("emergency")
@require_POST
def intake(request):
    form = f.IntakeForm(request.POST)
    if not form.is_valid():
        return render(request, "home.html", {"form": form})
    d = form.cleaned_data
    with transaction.atomic():
        p = m.User(username=f"er-{uuid.uuid4().hex[:10]}", first_name=d["first_name"], last_name=d["last_name"])
        p.set_unusable_password()
        p.save()
        m.PatientProfile.objects.create(user=p, blood_type=d["blood_type"], allergies=d["allergies"])
        m.EmergencyIntake.objects.create(patient=p, created_by=request.user, complaint=d["complaint"], priority=d["priority"])
    messages.success(request, f"{p} admitted as {p.username}.")
    return redirect("home")


ACTIONS = {
    "reading": (f.ReadingForm, "patient", "Add reading"),
    "csv": (f.CsvForm, "patient", "Upload device CSV"),
    "report": (f.ReportForm, "doctor", "Write report"),
    "order": (f.OrderForm, "doctor", "Order service"),
    "message": (f.MessageForm, "patient doctor", "Send message"),
    "document": (f.FileForm, "patient doctor", "Upload document"),
}


def get_patient(user, pk):
    if user.kind != "doctor" and user.pk != pk:
        raise PermissionDenied
    return get_object_or_404(m.User, pk=pk, role="patient")


def store(upload, patient, user, order=None):
    wrapped, blob = crypto.encrypt(upload.read(), f"patient:{patient.pk}".encode())
    m.EncryptedDocument.objects.create(patient=patient, uploaded_by=user, order=order, name=upload.name[-200:], wrapped_key=wrapped, blob=blob)


def import_csv(upload, patient):
    try:
        rows = list(csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig"))))
    except (UnicodeDecodeError, csv.Error):
        return False
    items = [f.ReadingForm(row) for row in rows]
    if not items or not all(i.is_valid() for i in items):
        return False
    with transaction.atomic():
        for item in items:
            item.instance.patient = patient
            item.save()
    return True


@role("patient", "doctor")
def patient(request, pk):
    p = get_patient(request.user, pk)
    readings = list(p.biometricreadings.all()[:30])
    trend = "Not enough data"
    if len(readings) > 1:
        diff = len(readings[0].alerts) - len(readings[1].alerts)
        trend = "Improving" if diff < 0 else "Worsening" if diff > 0 else "Unchanged"
    chart = [{"t": r.created.strftime("%d %b %H:%M"), "hr": r.heart_rate, "o2": r.spo2} for r in reversed(readings)]
    actions = [(k, v[2], v[0]()) for k, v in ACTIONS.items() if request.user.kind in v[1]]
    return render(request, "patient.html", {"p": p, "readings": readings, "trend": trend, "chart": chart, "actions": actions})


@role("patient", "doctor")
@require_POST
def add(request, pk, kind):
    p = get_patient(request.user, pk)
    if kind not in ACTIONS or request.user.kind not in ACTIONS[kind][1]:
        raise PermissionDenied
    form = ACTIONS[kind][0](request.POST, request.FILES)
    ok = form.is_valid()
    if ok and kind == "csv":
        ok = import_csv(form.cleaned_data["file"], p)
    elif ok and kind == "document":
        store(form.cleaned_data["file"], p, request.user)
    elif ok:
        obj = form.save(commit=False)
        obj.patient = p
        if kind in ("report", "order"):
            obj.doctor = request.user
        if kind == "message":
            obj.sender = request.user
        obj.save()
    if ok:
        messages.success(request, "Saved.")
    else:
        messages.error(request, "Nothing was saved. Check the values or file (CSV columns: heart_rate,spo2,temperature,systolic,diastolic).")
    return redirect("patient", pk)


@role("department")
def order(request, pk):
    o = get_object_or_404(m.ServiceOrder, pk=pk)
    if o.status == "completed":
        raise PermissionDenied
    if request.method == "POST" and "start" in request.POST:
        o.status = "progress"
        o.save(update_fields=["status"])
        return redirect("order", pk)
    form = f.ResultForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        with transaction.atomic():
            o.result, o.status = form.cleaned_data["result"], "completed"
            o.save()
            if form.cleaned_data["file"]:
                store(form.cleaned_data["file"], o.patient, request.user, o)
        return redirect("home")
    return render(request, "form.html", {"form": form, "title": f"{o.get_service_display()} for {o.patient}", "button": "Complete order", "order": o})


@role("patient", "doctor", "department")
def download(request, pk):
    doc = get_object_or_404(m.EncryptedDocument, pk=pk)
    u = request.user
    if not (u.kind == "doctor" or u.pk in (doc.patient_id, doc.uploaded_by_id)):
        raise PermissionDenied
    log.info("document %s downloaded by %s", pk, u.pk)
    data = crypto.decrypt(doc.wrapped_key, doc.blob, f"patient:{doc.patient_id}".encode())
    response = HttpResponse(data, content_type="application/octet-stream")
    response["Content-Disposition"] = f"attachment; filename*=UTF-8''{__import__('urllib.parse').parse.quote(doc.name)}"
    response["Cache-Control"] = "no-store"
    return response
