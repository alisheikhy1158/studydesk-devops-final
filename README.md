# StudyDesk

A course task planner built from three microservices, with a Jenkins pipeline that
builds, tests, publishes, deploys and monitors it on Kubernetes.

| Service | Folder | Job | Talks to |
|---|---|---|---|
| `web` | `services/web` | User interface (Flask, HTML) | `auth-service`, `task-service` |
| `auth-service` | `services/auth` | Accounts, sign-in, token checks | MySQL (`studydesk_auth`) |
| `task-service` | `services/tasks` | Create, list, complete, delete tasks | `auth-service`, MySQL (`studydesk_tasks`) |

Every service exposes `/health`, `/ready` and `/metrics`.

## Run it on one machine

    docker compose up -d --build

Open http://localhost:8088. Stop it with `docker compose down -v`.

## Pipeline

`Jenkinsfile`: Code Fetch, Code Build, Unit Tests, Docker Images, Functional Tests,
Kubernetes Deployment, Prometheus and Grafana, Performance Evaluation (optional), Cleanup.

## Folders

| Path | Contents |
|---|---|
| `services/` | Source, unit tests and Dockerfile of each service |
| `tests/functional/` | Selenium tests |
| `k8s/` | Deployments, Services, PV, PVC and HPA |
| `monitoring/` | Prometheus configuration and Grafana dashboard |
| `loadtest/` | Locust scenario |
| `scripts/` | Server setup, deployment, demonstrations and cleanup |
| `docs/SETUP-GUIDE.md` | Step-by-step AWS and Jenkins setup |
