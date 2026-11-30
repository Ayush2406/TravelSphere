# TravelSphere backend deployment

This is a deployment guide, not a record of a live deployment. The backend is
one Python 3.12+ FastAPI service with PostgreSQL and persistent image storage.
The final contract is [API_DOCUMENTATION.md](API_DOCUMENTATION.md) and
[openapi.json](openapi.json). No deployment was performed by this workflow.

## Provision and configure

Provision a managed PostgreSQL database and a service capable of running the
backend from `code/backend/`. Use a database role that can apply Alembic schema
migrations. Enable the provider's required TLS settings; a typical SQLAlchemy
URL is `postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require`.
Percent-encode special characters in URL credentials and store the URL in the
hosting environment, outside source control.

Set these environment variables before migration/startup:

| Variable | Production value / purpose |
| --- | --- |
| `DATABASE_URL` | Required managed PostgreSQL URL using the psycopg driver |
| `JWT_SECRET` | Required nonempty random secret, e.g. 32 random bytes or more; `change-me` is rejected when debug is false |
| `DEBUG` | `false` |
| `JWT_EXPIRE_MINUTES` | Access token lifetime; default 10080 (seven days) |
| `FRONTEND_ORIGIN` | Explicit frontend origin(s), comma-separated; e.g. `https://travel.example,https://www.travel.example` |
| `UPLOAD_DIR` | Absolute persistent writable directory; Docker default `/app/uploads` |
| `APP_NAME` | Optional API title, default `TravelSphere` |
| `PORT` | Hosting HTTP port; Docker/Procfile default 8000 if absent |
| `MAP_API_ENABLED` | `true` for best-effort enrichment or `false` for offline/disabled geocoding |
| `MAP_API_URL` | Optional provider search URL, default public Nominatim search endpoint |
| `MAP_API_USER_AGENT` | Descriptive deployment identification, default `TravelSphere/0.1 (travel destination enrichment)` |
| `TEST_DATABASE_URL` | Local/CI disposable PostgreSQL only; omit from the deployed service |

Generate a secret locally with Python's `secrets.token_urlsafe(32)` and put it
in the hosting secret manager. The app refuses to import/start in non-debug
mode with an empty/default secret; settings errors hide input values. Keep
`DEBUG=false` so SQL parameters are not logged. Changing JWT_SECRET invalidates
existing access tokens. Logout is stateless; clients discard their token.

CORS origins include scheme and port, with no URL path. Multiple origins are
split on commas and trimmed. Use explicit origins for authenticated browser
requests, following the [FastAPI CORS guidance](https://fastapi.tiangolo.com/tutorial/cors/).
Terminate HTTPS at the host/reverse proxy and forward requests to the service.

## Build, migrate, and start

Native process from `code/backend/`:

```bash
uv sync --frozen --no-dev
uv run --frozen --no-dev alembic upgrade head
uv run --frozen --no-dev uvicorn app.main:app --host 0.0.0.0 --port 8000
```

If the hosting build uses pip/Procfile, install `requirements.txt` (exported from
uv.lock) and use the supplied Procfile. Its shell migrates and then starts
uvicorn using `$PORT` or 8000. A release-phase migration is also acceptable;
ensure it succeeds before serving the new application. Run migration once per
release, not concurrently across independent replicas.

Docker build/run example (after setting environment values in a local private
env file and provisioning PostgreSQL):

```bash
docker build -t travelsphere-backend .
docker volume create travelsphere_uploads
docker run --rm --env-file /path/to/private/backend.env -p 8000:8000 \
  -v travelsphere_uploads:/app/uploads travelsphere-backend
```

The Docker image uses Python 3.12 and the locked pip export. It runs as UID
10001, migrates on startup, and then runs a single uvicorn worker. The build
context excludes `.env` files, virtual environments, uploads, and test artifacts.
The Compose file supplies **local PostgreSQL only**, bound to localhost, with
a health check; it does not provision a hosted app or a managed database.

## Persistent uploads

Mount durable storage at `UPLOAD_DIR`. Images are stored under its `images/`
subdirectory and served at `/uploads/images/<uuid>.<ext>`, independent of the
physical storage path. Relative UPLOAD_DIR values resolve against the backend
folder, not the shell working directory. Docker uses `/app/uploads`; ensure
bind-mounted storage is writable by UID 10001. A named Docker volume inherits
the image directory's initial permissions.

Many hosting filesystems are ephemeral: without a persistent volume, restarts
or releases can leave image URLs pointing to missing files. Preserve the volume
across releases and include it in backups alongside PostgreSQL. Local image URLs must use the backend origin. Alternatively, enable Supabase
Storage as described below to avoid relying on a Render disk.

## Geocoding operation

The [public Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/)
requires rate limiting, application identification, and attribution. This
implementation uses a process-local limiter, so run **one worker and one app
instance** with the public endpoint, and stop it before manual backfill. For
other arrangements, disable geocoding or configure an appropriate hosted/self-
hosted provider via MAP_API_URL. Display OpenStreetMap attribution where its
geocoded data is shown. Do not schedule bulk public-service backfills; the
README documents the small, one-off manual command. Enrichment failures keep
nullable location data and do not reject otherwise valid posts.

## Validate after deployment

Check `/api/health` returns `{"status":"ok"}` and inspect startup logs for a
successful migration. Verify an allowed frontend origin passes a CORS
preflight and an unlisted origin does not. Run the end-to-end smoke script:

```bash
PYTHONPATH=. uv run python scripts/smoke_test.py --base-url https://YOUR_BACKEND_ORIGIN
```

It exercises register/login/profile/upload/posts/follow/feed/like/comment/
notification/save/destination flows, delete permissions, and post deletion
propagation. It creates three uniquely named test accounts and an image;
its own posts/follows are cleaned up. Accounts and uploads remain because
those delete endpoints are not part of the API. Use a staging database for
repeated checks. Local workflow verification instead uses a fresh disposable
database and temporary uploads, with geocoding disabled.

Afterward, verify a fresh upload still resolves after a service restart with
the persistent volume attached, confirm feed/profile/destination/saved views
reflect deletions, and confirm another user cannot mark someone else's
notification read. No hosted resources are created by the smoke script.

## Regenerate release artifacts

From `code/backend/` with valid configuration:

```bash
PYTHONPATH=. uv run python scripts/export_api_docs.py
uv export --frozen --no-dev --no-emit-project --no-hashes \
  --format requirements-txt --output-file requirements.txt
```

The first command calls `app.openapi()` and writes both API docs and schema;
it performs no database queries or geocoding. Regenerate after contract changes
and validate the exported schema matches the runtime app before release.

## Supabase Storage for Render Free

New uploads can be stored in Supabase instead of the service filesystem. This
covers both post images and profile pictures through the existing authenticated
`POST /api/uploads/images` endpoint. No database migration or frontend change is
needed. The response remains `{"url": "..."}`, with an absolute HTTPS URL in
Supabase mode. Existing `mediaUrl` leaves absolute URLs unchanged.

1. In your Supabase project, open **Storage → New bucket**. Create
   `travelsphere-images`, enable **Public bucket**, and restrict uploads to
   JPEG (`image/jpeg`), PNG, WebP and GIF with a maximum of **5,242,880 bytes**.
   Public is intentional: posts and profile photos are publicly visible in this
   app. Anyone with an image URL can view it.
2. In **Project Settings → API Keys**, create/copy a backend **secret key**
   (`sb_secret_...`). A legacy **service_role** JWT key also works. Do not use
   the publishable/anon key, your database password, or a TravelSphere JWT.
3. On the **Render backend → Environment**, add:

   | Key | Value |
   | --- | --- |
   | `STORAGE_BACKEND` | `supabase` |
   | `SUPABASE_URL` | Your project origin, e.g. `https://YOUR_PROJECT_REF.supabase.co` (not the database/pooler URL) |
   | `SUPABASE_STORAGE_KEY` | The backend secret key or legacy service_role key |
   | `SUPABASE_STORAGE_BUCKET` | `travelsphere-images` |

   Keep this key exclusively on the backend. Do not add it to Vercel or any
   `VITE_*` variable, commit it, or include it in screenshots. The server key
   bypasses Storage RLS; no anonymous/public upload policies are required.
   Authentication and file validation remain enforced by the backend.
4. Push the code changes yourself and deploy the updated backend. Setting these
   variables on the old code will not enable cloud storage. Startup rejects
   incomplete Supabase configuration. `STORAGE_BACKEND=local` is the default for
   development and still returns `/uploads/images/...`.
5. Upload a new photo. Confirm the upload response URL starts with
   `https://YOUR_PROJECT_REF.supabase.co/storage/v1/object/public/travelsphere-images/images/`
   and the file appears in the bucket. Create a post and update a profile image;
   verify both display. Restart/redeploy Render and verify these images still
   load. Provider failures return a generic 503 (no secret/provider response
   exposed); files are never silently saved locally when cloud mode is enabled.

Existing posts keep their previous image URLs: this change only affects new
uploads. Files already lost on Render cannot be recovered by this change;
re-upload them. Existing surviving local files are not automatically migrated.
Deleting a post or replacing an avatar does not delete the associated image
object (matching the previous upload lifecycle); unused objects can accumulate
and should be removed manually when safe. Track your Supabase Storage quota.
For local-storage deployments, the earlier persistent-disk instructions still
apply. Supabase mode requires no Render disk.

References: [standard uploads](https://supabase.com/docs/guides/storage/uploads/standard-uploads),
[public buckets](https://supabase.com/docs/guides/storage/buckets/fundamentals),
[server keys and RLS](https://supabase.com/docs/guides/storage/security/access-control),
[API keys](https://supabase.com/docs/guides/api/api-keys).
