import pathlib, sys

T = {}
T["config/settings.py"] = [
('''CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]
''','''CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]
# Hospedagem Render: o endereço público é informado pela própria plataforma.
_host_render = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if _host_render:
    ALLOWED_HOSTS.append(_host_render)
    CSRF_TRUSTED_ORIGINS.append(f"https://{_host_render}")
'''),
]
T["core/management/commands/criar_usuario.py"] = [
('''from getpass import getpass
''','''import os
from getpass import getpass
'''),
('''        parser.add_argument("--nome", default="")
''','''        parser.add_argument("--nome", default="")
        parser.add_argument("--senha-env", default="",
                            help="Nome de uma variável de ambiente com a senha (uso na implantação).")
        parser.add_argument("--se-nao-existir", action="store_true",
                            help="Não falha se o usuário já existir.")
'''),
('''        if User.objects.filter(username=username).exists():
            raise CommandError("Este usuário já existe.")
        senha = getpass("Senha: ")
        if senha != getpass("Repita a senha: "):
            raise CommandError("As senhas não coincidem.")
''','''        if User.objects.filter(username=username).exists():
            if opcoes["se_nao_existir"]:
                self.stdout.write(f"Usuário {username} já existe. Nada foi feito.")
                return
            raise CommandError("Este usuário já existe.")
        if opcoes["senha_env"]:
            senha = os.environ.get(opcoes["senha_env"], "")
            if not senha:
                raise CommandError(f"A variável {opcoes['senha_env']} está vazia ou não existe.")
        else:
            senha = getpass("Senha: ")
            if senha != getpass("Repita a senha: "):
                raise CommandError("As senhas não coincidem.")
'''),
]
T["core/views.py"] = [
('''from django.contrib import messages
''','''from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
'''),
('''from django.http import HttpResponse
''','''from django.db import connection
from django.http import HttpResponse, JsonResponse
'''),
('''# ------------------------------------------------------------------ início
''','''# ------------------------------------------------------------------ monitoramento

@login_not_required
def saude(request):
    """Verificação de saúde para o monitor externo: responde 200 se app e banco estão no ar, 503 se não."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "erro"}, status=503)
    return JsonResponse({"status": "ok"})


# ------------------------------------------------------------------ início
'''),
]
T["core/urls.py"] = [
('''    path("", views.home, name="home"),
''','''    path("saude/", views.saude, name="saude"),
    path("", views.home, name="home"),
'''),
]

NOVOS = {}
NOVOS["render.yaml"] = '''# Blueprint do Render: cria o banco PostgreSQL e o serviço web a partir deste repositório.
databases:
  - name: maos-solidarias-db
    plan: free
    databaseName: maos_solidarias
    user: maos_solidarias

services:
  - type: web
    name: maos-solidarias
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt && python manage.py collectstatic --noinput
    startCommand: >-
      python manage.py migrate --noinput &&
      python manage.py criar_usuario presidente --perfil presidente --nome "Presidente" --senha-env SENHA_PRESIDENTE --se-nao-existir &&
      python manage.py criar_usuario voluntaria --perfil voluntario --nome "Voluntária" --senha-env SENHA_VOLUNTARIA --se-nao-existir &&
      gunicorn config.wsgi
    healthCheckPath: /saude/
    envVars:
      - key: PYTHON_VERSION
        value: 3.12.8
      - key: DJANGO_SECRET_KEY
        generateValue: true
      - key: DJANGO_DEBUG
        value: "0"
      - key: POSTGRES_DB
        fromDatabase:
          name: maos-solidarias-db
          property: database
      - key: POSTGRES_USER
        fromDatabase:
          name: maos-solidarias-db
          property: user
      - key: POSTGRES_PASSWORD
        fromDatabase:
          name: maos-solidarias-db
          property: password
      - key: POSTGRES_HOST
        fromDatabase:
          name: maos-solidarias-db
          property: host
      - key: POSTGRES_PORT
        fromDatabase:
          name: maos-solidarias-db
          property: port
      - key: SENHA_PRESIDENTE
        sync: false
      - key: SENHA_VOLUNTARIA
        sync: false
'''

TESTES = '''

# ---- implantação e monitoramento ----

def test_saude_responde_ok_sem_login(client, db):
    r = client.get(reverse("saude"))
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_criar_usuario_com_senha_em_variavel_e_idempotente(db, monkeypatch):
    from django.core.management import call_command
    monkeypatch.setenv("SENHA_X", "Senha-Teste-12345")
    call_command("criar_usuario", "nova", "--perfil", "presidente", "--senha-env", "SENHA_X", "--se-nao-existir")
    call_command("criar_usuario", "nova", "--perfil", "presidente", "--senha-env", "SENHA_X", "--se-nao-existir")
    u = User.objects.get(username="nova")
    assert User.objects.filter(username="nova").count() == 1
    assert u.check_password("Senha-Teste-12345") and u.is_superuser
'''

raiz = pathlib.Path(".")
if not (raiz / "manage.py").exists():
    sys.exit("Rode na raiz do projeto (onde fica o manage.py).")
if (raiz / "render.yaml").exists():
    sys.exit("Já aplicado (render.yaml existe). Nada foi feito.")
novos = {}
for arq, pares in T.items():
    txt = (raiz / arq).read_text(encoding="utf-8")
    for antigo, novo in pares:
        if txt.count(antigo) != 1:
            sys.exit(f"ERRO em {arq}: trecho não encontrado. Nada foi alterado.\n---\n{antigo[:120]}")
        txt = txt.replace(antigo, novo)
    novos[arq] = txt
for arq, txt in novos.items():
    (raiz / arq).write_text(txt, encoding="utf-8")
for arq, txt in NOVOS.items():
    (raiz / arq).write_text(txt, encoding="utf-8")
with open(raiz / "core/tests/test_views.py", "a", encoding="utf-8") as f:
    f.write(TESTES)
print("Pronto. Agora rode: pytest")
