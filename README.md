# Mystic Learn

Mystic Learn es una plataforma de aprendizaje gamificada hecha con Django. Permite publicar cursos por niveles, combinar distintos tipos de contenido en una lección y seguir el avance de cada estudiante. La interfaz usa una estética retro y fuentes locales del proyecto.

## Qué se puede hacer

- **Aprender:** buscar cursos, inscribirse, reproducir videos, descargar materiales y resolver cuestionarios. Completar lecciones da experiencia (XP) y permite avanzar hacia logros y certificados.
- **Enseñar:** crear cursos gratuitos o de pago, organizarlos en módulos (niveles) y lecciones, y añadir bloques de título, texto Markdown, imagen, video, archivo o cuestionario. El editor permite reordenar bloques y el personal del curso puede previsualizar las lecciones.
- **Participar:** publicar reseñas y participar en conversaciones del curso o de una lección según los permisos de la cuenta.
- **Administrar:** gestionar usuarios, roles, cursos y categorías; consultar estadísticas y pausar cursos sin perder inscripciones ni progreso.
- **Cobrar y certificar:** procesar compras con Stripe y emitir comprobantes y certificados en PDF. Para una demostración local se pueden simular los pagos sin usar Stripe.

## Ejecutar en local

**Requisitos:** Python 3.11 o posterior y [uv](https://docs.astral.sh/uv/). Django usa SQLite por defecto en desarrollo. Node.js y pnpm solo hacen falta si quieres recompilar los estilos o los recursos JS de terceros.

1. Crea un archivo `.env` junto a `manage.py`. Esta configuración sirve para probar el registro por correo y las compras sin servicios externos:

   ```dotenv
   PUBLIC_BASE_URL=http://127.0.0.1:8000
   LOCAL_PAYMENT_MODE=demo

   EMAIL_DELIVERY_BACKEND=django.core.mail.backends.console.EmailBackend
   EMAIL_BACKEND=mystic@example.test
   EMAIL_BACKEND_PASSWORD=

   GOOGLE_CLIENT_ID=
   GOOGLE_CLIENT_SECRET=
   STRIPE_PUBLIC_KEY=
   STRIPE_SECRET_KEY=
   STRIPE_WEBHOOK_SECRET=
   ```

   Mantén presentes las variables vacías del ejemplo: Django las lee al cargar la configuración. Con el backend de correo de consola, los enlaces de verificación y recuperación aparecen en la terminal donde corre Django.

2. Desde la raíz del proyecto, instala las dependencias, aplica las migraciones y arranca Django:

   ```bash
   uv sync --frozen --no-install-project
   uv run --frozen --no-install-project python manage.py migrate
   uv run --frozen --no-install-project python manage.py createsuperuser
   uv run --frozen --no-install-project python manage.py runserver
   ```

   Usa `createsuperuser` solo si la base todavía no tiene una cuenta superadministradora. Si el servidor ya está activo en el puerto 8000, úsalo directamente.

3. Abre [Mystic Learn](http://127.0.0.1:8000/). Desde [Administración](http://127.0.0.1:8000/management/dashboard/) puedes crear una cuenta de instructor o crear tu primer curso. Para recorrer el flujo de estudiante, registra una cuenta aparte y confírmala con el enlace de la terminal.

Una base nueva empieza sin cursos ni cuentas de demostración. El archivo `video.mp4`, si está presente en la raíz, se puede subir desde un bloque de video; las migraciones no lo importan.

### Con Docker Compose

Con Docker y el complemento Docker Compose v2, usa el mismo `.env` y ejecuta desde la raíz:

```bash
docker compose up --build -d
docker compose exec web python manage.py createsuperuser
docker compose logs -f web
```

Abre [http://localhost:8000/](http://localhost:8000/) también al iniciar sesión y seguir enlaces de correo: Compose usa `localhost` como URL pública. El contenedor aplica las migraciones al iniciar y guarda SQLite y los archivos subidos en volúmenes separados de los de tu ejecución local. `docker compose down` detiene los contenedores sin eliminar esos volúmenes.

## Roles y permisos

| Rol | Acceso |
| --- | --- |
| Estudiante | Consulta el catálogo, se inscribe y accede a las lecciones de los cursos en los que está inscrito. Su avance, intentos y XP quedan registrados. |
| Instructor | Crea y gestiona sus propios cursos y asigna ayudantes. Puede consultar las estadísticas de sus cursos. |
| Ayudante / moderador | Previsualiza y modera los cursos a los que está asignado. No modifica su estructura. |
| Administrador | Gestiona cualquier curso, categorías y cuentas sin privilegios administrativos. No puede conceder el rol de administrador ni cambiar, desactivar o eliminar cuentas de otros administradores. |
| Superadministrador | Es una cuenta Django con `is_superuser`, no un quinto valor del campo `role`. Puede conceder el rol de administrador y gestionar esas cuentas. El panel de Mystic Learn protege las cuentas de superadministrador contra cambios y eliminación. |

Administradores, instructores y ayudantes autorizados pueden abrir lecciones en **vista previa**. La vista previa no registra intentos, XP ni avance de estudiante.

## Integraciones

| Integración | Configuración |
| --- | --- |
| Correo SMTP | En desarrollo, usa `EMAIL_DELIVERY_BACKEND=django.core.mail.backends.smtp.EmailBackend`. `EMAIL_BACKEND` contiene la dirección remitente de Gmail y `EMAIL_BACKEND_PASSWORD` su contraseña de aplicación. Pese al nombre, `EMAIL_BACKEND` no es la clase del backend. |
| Google OAuth | Configura `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`, y registra la URL de retorno del mismo host que usas para abrir el sitio, por ejemplo `http://127.0.0.1:8000/accounts/google/login/callback/`. Si dejas las claves vacías, usa el acceso por usuario y contraseña. |
| Stripe | Usa `LOCAL_PAYMENT_MODE=stripe`, carga `STRIPE_PUBLIC_KEY`, `STRIPE_SECRET_KEY` y `STRIPE_WEBHOOK_SECRET`, y configura el webhook en `/payments/webhook/`. Usa claves de prueba durante el desarrollo. |

No publiques `.env`, bases locales ni archivos de usuarios. Para producción, la configuración `elearning.settings.prod` exige una clave Django propia, `ALLOWED_HOSTS` y una `PUBLIC_BASE_URL` HTTPS. Usa un servidor de aplicación en lugar de `runserver`.

## Desarrollo

```bash
uv run --frozen --no-install-project python manage.py check
uv run --frozen --no-install-project python manage.py test
```

Para recompilar recursos, usa Node.js 24 y pnpm 11, como en el `Dockerfile`:

```bash
pnpm install --frozen-lockfile
pnpm run build
pnpm run dev   # Recompilación de Tailwind al editar estilos
```

| Ruta | Contenido |
| --- | --- |
| `apps/common/` | Portada, autenticación, perfiles y utilidades compartidas. |
| `apps/education/` | Cursos, lecciones, inscripciones, reseñas y notificaciones. |
| `apps/learning/` | Progreso, gamificación, estadísticas y certificados. |
| `apps/commerce/` | Pagos y comprobantes. |
| `apps/admin/management/` | Panel administrativo de Mystic Learn. |
| `templates/`, `static/` | Plantillas compartidas, estilos, scripts y fuentes. |
| `elearning/settings/` | Configuración de Django para desarrollo y producción. |

Consulta [DESIGN.md](DESIGN.md) para conocer las decisiones de interfaz.
