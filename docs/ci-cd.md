# CI/CD pipeline

EVIDEA is built, tested, packaged and deployed by GitHub Actions. Every push and pull request runs
the full set of checks. A push to `main`, or a manual run, also publishes Docker images and deploys
them to the production environment on a self-hosted runner.

Workflow files:

- [.github/workflows/ci.yml](../.github/workflows/ci.yml): the main pipeline.
- [.github/workflows/db-check.yml](../.github/workflows/db-check.yml): database migrations, seeds and
  constraint tests. It runs only when `backend/db/` changes.

## Pipeline diagram

```mermaid
flowchart LR
    trigger([push / pull request / manual run])

    subgraph CI["CI: GitHub-hosted runners (ubuntu-latest)"]
        direction TB
        backend["backend<br/>lint, format, mypy<br/>unit + integration tests, coverage ≥ 80%<br/>Schemathesis contract tests<br/>pip-audit"]
        ml["ml<br/>lint<br/>unit tests, coverage ≥ 70%"]
        frontend["frontend<br/>typecheck, ESLint, Prettier<br/>Vitest unit tests<br/>vite build, npm audit"]
        openapi["openapi<br/>Redocly contract lint"]
        sonar["sonar<br/>SonarCloud analysis<br/>quality gate"]
    end

    subgraph Artifacts["Artifacts"]
        direction TB
        reports["test reports + coverage.xml"]
        dist["frontend-dist"]
        images["Docker images in GHCR<br/>evidea-backend, evidea-migrate, evidea-web<br/>tag = commit SHA"]
    end

    subgraph CD["CD: self-hosted runner, main or manual run only"]
        deploy["deploy<br/>compose pull + up<br/>auto migrations<br/>health check<br/>rollback on failure"]
    end

    trigger --> backend & ml & frontend & openapi
    backend & ml & frontend --> sonar
    backend & ml --> reports
    frontend --> dist
    backend & ml & frontend & openapi --> docker["docker<br/>build images<br/>push on main"]
    docker --> images
    images --> deploy
    sonar --> deploy
```

Jobs that do not depend on each other run in parallel. Any failure stops every job that depends on
it, so a broken build or a failed test never reaches the image registry or the deployment.

## Tool

The pipeline uses **GitHub Actions**. It is part of the repository hosting, needs no separate
server, and keeps secrets, environments, the container registry (GitHub Container Registry, GHCR)
and branch rules in one place. Builds run on GitHub-hosted Ubuntu runners. The deployment runs on a
self-hosted runner on the machine that hosts the application.

## Triggers

| Event                            | What runs                                                      |
| :------------------------------- | :------------------------------------------------------------- |
| Push to any branch               | All CI jobs. Docker images are built but not pushed            |
| Pull request                     | All CI jobs. Docker images are built but not pushed            |
| Push to `main`                   | All CI jobs, image push to GHCR, deploy                        |
| Manual run (`workflow_dispatch`) | All CI jobs, image push to GHCR, deploy of the selected branch |

A new push to a branch cancels the older run for that branch. Runs on `main` are never cancelled,
so a deployment cannot be interrupted halfway.

## Stages and why they are automated

| Job      | Stage                          | Tool                                         | Why                                                                                        |
| :------- | :----------------------------- | :------------------------------------------- | :----------------------------------------------------------------------------------------- |
| backend  | Lint                           | Ruff                                         | Catches bugs and insecure code (Bandit rules) before review                                |
| backend  | Format check                   | Ruff formatter                               | Keeps diffs free of style noise                                                            |
| backend  | Type check                     | mypy                                         | Finds type errors that tests can miss                                                      |
| backend  | Unit and integration tests     | pytest, real PostgreSQL 16 service container | Proves the API works against the same database engine and row-level security as production |
| backend  | Coverage gate                  | pytest-cov, `fail_under = 80`                | Fails the build when untested code is added                                                |
| backend  | Contract tests                 | Schemathesis against a running API           | Proves the running API matches the published OpenAPI contract                              |
| backend  | Dependency audit               | pip-audit                                    | Fails on Python packages with known vulnerabilities                                        |
| ml       | Lint, tests, coverage gate     | Ruff, pytest, `fail_under = 70`              | Keeps the training and inference code tested                                               |
| frontend | Type check, lint, format       | tsc, ESLint, Prettier                        | Same reasons as for the backend                                                            |
| frontend | Unit tests                     | Vitest                                       | Checks components and state logic                                                          |
| frontend | Build                          | Vite                                         | Proves the production bundle builds                                                        |
| frontend | Dependency audit               | `npm audit --omit=dev --audit-level=high`    | Fails on vulnerable production dependencies                                                |
| openapi  | Contract lint                  | Redocly CLI                                  | Keeps the API contract valid and consistent                                                |
| sonar    | Static analysis                | SonarCloud                                   | Finds bugs, code smells, vulnerabilities and duplication; enforces the quality gate        |
| docker   | Build and publish images       | Docker Buildx, GHCR                          | Produces versioned, immutable images; the same image is tested and deployed                |
| deploy   | Deploy                         | Docker Compose on a self-hosted runner       | Removes manual deployment steps; checks health and rolls back automatically                |
| db-check | Migrations, seeds, constraints | Alembic, psql                                | Proves migrations apply cleanly and seeds are idempotent                                   |

## Caching

| What          | How                                                           |
| :------------ | :------------------------------------------------------------ |
| pip packages  | `actions/setup-python` with `cache: pip`                      |
| npm packages  | `actions/setup-node` with `cache: npm`                        |
| Docker layers | Buildx GitHub Actions cache (`type=gha`), one scope per image |

## Artifacts

| Artifact                                             | Produced by | Where                       | Kept          |
| :--------------------------------------------------- | :---------- | :-------------------------- | :------------ |
| `backend-test-reports` (`junit.xml`, `coverage.xml`) | backend     | Run page, Artifacts section | 90 days       |
| `ml-test-reports` (`junit.xml`, `coverage.xml`)      | ml          | Run page, Artifacts section | 90 days       |
| `frontend-dist` (production bundle)                  | frontend    | Run page, Artifacts section | 14 days       |
| `ghcr.io/iampollyy/evidea-backend:<sha>`             | docker      | GHCR (repository Packages)  | Until deleted |
| `ghcr.io/iampollyy/evidea-migrate:<sha>`             | docker      | GHCR                        | Until deleted |
| `ghcr.io/iampollyy/evidea-web:<sha>`                 | docker      | GHCR                        | Until deleted |

Images are tagged with the full commit SHA, so every deployment can be traced to a commit. Images
built from `main` also get the `latest` tag; manual runs from other branches get `manual`. The image
labels record the source repository and the commit.

## Reports

Each run page shows a summary with:

- number of tests per suite (total, passed, failed, skipped, time) for backend, ML and frontend;
- coverage tables for backend and ML;
- the published image tags;
- the deployed version, the previous version and the URL.

Ruff and ESLint findings appear as annotations on the changed lines in the pull request and on the
run page.

## Containers

Docker Compose ([docker-compose.yml](../docker-compose.yml)) runs six services: `postgres`,
`migrate` (one-shot migrations), `api`, `worker` (prediction worker, same image as the API), `web`
(nginx with the frontend) and `mailpit`. Services start in dependency order: the database must be
healthy, migrations must finish, and the API must be healthy before the worker and the web server
start.

Every image is built in two stages. The first stage has the full toolchain: it installs
dependencies, builds the application (Python package or Vite bundle) and then removes pip. The
final stage starts again from a clean base image and copies only the result: a ready virtual
environment for the Python images, static files for nginx. Source code, build caches, pip and
Node.js never reach the images that run in production. The final images run as a non-root user
and have health checks.

| Image            | Build stage                                            | Final stage                                                     |
| :--------------- | :----------------------------------------------------- | :-------------------------------------------------------------- |
| `evidea-backend` | `python:3.12-slim`, virtual environment, package build | `python:3.12-slim` + virtual environment + OpenAPI contract     |
| `evidea-migrate` | `python:3.12-slim`, virtual environment                | `python:3.12-slim` + virtual environment + migrations and seeds |
| `evidea-web`     | `node:22-alpine`, `npm ci`, `vite build`               | `nginx:1.27-alpine` + `dist`                                    |

## Environments

| Environment | Where                                                        | How it is created                          | Data                                   |
| :---------- | :----------------------------------------------------------- | :----------------------------------------- | :------------------------------------- |
| Development | Developer machine, `docker compose up --build`, port 8080    | Images built locally from the working tree | Local volumes, demo seed               |
| Test        | GitHub-hosted runner, one per job                            | Fresh PostgreSQL service container per run | Created by tests, thrown away          |
| Production  | Self-hosted runner, Compose project `evidea-prod`, port 8090 | `deploy` job from GHCR images              | Persistent `evidea-prod_pgdata` volume |

Production runs as a separate Compose project with its own ports and volumes, so it does not clash
with a development stack on the same machine. The production environment is a GitHub Environment
named `production`: it holds the production secrets and shows the deployment history on the
repository page.

## Deployment

The `deploy` job runs [.github/scripts/deploy.sh](../.github/scripts/deploy.sh) on the self-hosted
runner:

1. It logs in to GHCR with the job's own short-lived `GITHUB_TOKEN`.
2. It records the image tag that is running now.
3. `docker compose pull` downloads the new images.
4. `docker compose up -d --no-build --wait` starts the stack. The `migrate` service applies Alembic
   migrations before the API starts, so database migrations are part of every deployment.
5. Compose waits for container health checks, then a smoke test calls `/healthz` (nginx) and
   `/api/v1/health/live` (API through nginx).
6. If anything fails, the job prints container status and logs, starts the previous image tag again
   for `api`, `worker` and `web`, and fails.

The rollback swaps application images only; it does not downgrade the database. Migrations
therefore have to stay compatible with the previous release (add columns and tables first, remove
them in a later release).

The job cannot start unless every CI job, the image build and the SonarCloud quality gate passed.
Only one deployment runs at a time.

### Setting up the self-hosted runner

1. Install Docker Desktop and Git for Windows. The job calls Git Bash by its full path
   (`C:\Program Files\Git\bin\bash.exe`): a plain `bash` on Windows resolves to the WSL launcher,
   and the `docker-desktop` WSL distribution has no `/bin/bash`.
2. Repository **Settings → Actions → Runners → New self-hosted runner**, pick the OS and follow the
   commands. When asked for labels, add `evidea`.
3. Start the runner with `run.cmd` in a logged-in session, so it can reach Docker Desktop.
4. **Settings → Environments → New environment** `production`, then add the secrets listed below.
   Optionally add the variable `WEB_PORT` (default `8090`).
5. **Settings → Actions → General → Fork pull request workflows**: require approval for all outside
   collaborators. Workflows from forks must never run on the self-hosted runner.

The application is then served at `http://localhost:8090`.

## Security

Secrets are stored in GitHub Secrets and are never written to the repository or to workflow files.
GitHub masks them in logs.

| Secret                 | Scope                    | Used for                                           |
| :--------------------- | :----------------------- | :------------------------------------------------- |
| `CI_POSTGRES_PASSWORD` | Repository               | Throwaway PostgreSQL in CI                         |
| `CI_APP_PASSWORD`      | Repository               | `evidea_app` role in CI                            |
| `CI_JWT_SECRET`        | Repository               | Session signing in contract tests (32+ characters) |
| `CI_USER_PASSWORD`     | Repository               | Admin user created for contract tests              |
| `SONAR_TOKEN`          | Repository               | SonarCloud analysis                                |
| `POSTGRES_PASSWORD`    | Environment `production` | Production database owner                          |
| `EVIDEA_APP_PASSWORD`  | Environment `production` | Production `evidea_app` role                       |
| `JWT_SECRET`           | Environment `production` | Production session signing (32+ characters)        |

Database passwords are placed into connection URLs, so use letters and digits only.

Static security analysis: `pip-audit` for Python dependencies, `npm audit` for frontend
dependencies, Ruff Bandit rules (`S`) for Python code, and SonarCloud security rules for all code.
Workflows get read-only repository access by default; only the `docker` job may write packages.

Supply chain:

- Every third-party action is pinned to a full commit SHA, so a moved or hijacked tag cannot change
  what runs in the pipeline. All pinned actions run on Node.js 24.
- Python images install dependencies from `requirements.lock` with `--require-hashes` and
  `--only-binary :all:`: every package, including transitive ones, has an exact version and a
  checked hash, and no package runs setup scripts during the build. `requirements.txt` stays the
  short list of direct dependencies for local development and CI tests.

| Action                              | Version |
| :---------------------------------- | :------ |
| `actions/checkout`                  | v7.0.1  |
| `actions/setup-python`              | v7.1.0  |
| `actions/setup-node`                | v7.2.0  |
| `actions/upload-artifact`           | v7.0.2  |
| `actions/download-artifact`         | v8.0.2  |
| `SonarSource/sonarqube-scan-action` | v8.5.1  |
| `docker/setup-buildx-action`        | v4.4.1  |
| `docker/login-action`               | v4.8.0  |
| `docker/build-push-action`          | v7.4.0  |

After changing `requirements.txt` in `backend/app` or `backend/db`, regenerate the lock files on
Linux with Python 3.12 (from the repository root):

```bash
docker run --rm -v "$PWD/backend:/w" -w /w python:3.12-slim sh -c   'pip install -q pip-tools && for d in app db; do pip-compile -q --generate-hashes --allow-unsafe --strip-extras --no-header --no-annotate -o $d/requirements.lock $d/requirements.txt; done'
```

## Quality gates

| Gate                    | Where enforced                                                   | Rule                                                                                                                            |
| :---------------------- | :--------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------ |
| Backend coverage        | `backend` job                                                    | ≥ 80% line and branch coverage or the job fails                                                                                 |
| ML coverage             | `ml` job                                                         | ≥ 70% or the job fails                                                                                                          |
| SonarCloud quality gate | `sonar` job (`sonar.qualitygate.wait=true`)                      | Bugs, vulnerabilities, code smells, duplication and coverage on new code; a failed gate fails the job and blocks the deployment |
| Successful pipeline     | Branch protection on `main`                                      | All CI jobs must pass before a pull request can be merged                                                                       |
| Code review             | Branch protection on `main`, [CODEOWNERS](../.github/CODEOWNERS) | At least one approving review                                                                                                   |

SonarCloud measures coverage for the backend and ML packages. The frontend, database migrations and
ML command-line scripts are analysed for bugs, smells and vulnerabilities but excluded from the
coverage figure, matching the coverage gates above.

### Setting up SonarCloud

1. Sign in to [sonarcloud.io](https://sonarcloud.io) with GitHub and import the repository.
2. In the project, **Administration → Analysis Method**: turn off Automatic Analysis.
3. **My Account → Security**: generate a token and save it as the repository secret `SONAR_TOKEN`.
4. Check that `sonar.organization` and `sonar.projectKey` in
   [sonar-project.properties](../sonar-project.properties) match the SonarCloud project.

Until `SONAR_TOKEN` is set, the `sonar` job skips the analysis with a warning.

### Branch protection on `main`

**Settings → Branches → Add branch ruleset** (or classic branch protection rule) for `main`:

- Require a pull request before merging, with 1 approval and review from Code Owners.
- Require status checks to pass: `backend`, `ml`, `frontend`, `openapi`, `sonar`, `docker`.
- Require branches to be up to date before merging.
- Block force pushes and deletions.

GitHub does not let authors approve their own pull requests. In a single-developer project the
reviewer is a collaborator added to the repository, or the owner merges with an explicit admin
bypass that GitHub records on the pull request.
