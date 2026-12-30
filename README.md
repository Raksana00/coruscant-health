# Coruscant Health Administration

## Lokal işə salma
    pip install -r requirements.txt
    cp .env.example .env      # DATABASE_URL sətrini silsəniz SQLite işlənir
    python manage.py migrate
    python manage.py createsuperuser
    python manage.py test
    python manage.py runserver

## Deploy (Render)
1. Repo-nu GitHub-a push edin.
2. Render → New → Blueprint → repo-nu seçin, superuser dəyişənlərini doldurun.
3. Web service → Settings → Deploy Hook URL-ni GitHub secret `RENDER_DEPLOY_HOOK` kimi əlavə edin.
4. Canlı URL-ni `my_coruscant_health_administration_url.txt` faylına yazın (yalnız URL) və commit edin.

## Rollar
Patient və Doctor özü qeydiyyatdan keçir, admin təsdiq edir.
Department və Emergency hesablarını admin `/admin/` panelində yaradır (role seçib `is_approved` işarələyir).

## Təhlükəsizlik
Sənədlər AES-256-GCM envelope encryption ilə bazada saxlanılır. `DOCUMENT_MASTER_KEY` itərsə, sənədlər açılmaz.
Təsdiqlənmiş bütün həkimlər bütün pasiyentləri görür.
Monitorinq: `/health/` və server logları.
