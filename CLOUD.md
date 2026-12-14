# Get-A-Way · Cloud

Cloud Computing capstone

**Live:** <https://getaway-ob3sz5clma-ue.a.run.app>

## Architecture

```
 git push to main
      │
      ▼
 GitHub Actions ──► test ──► build container ──► push to Artifact Registry ──► deploy to Cloud Run ──► smoke test
                                                                                      │
                                                                         public HTTPS URL (scales 0 → N)
                                                                                      │
 Cloud Monitoring ◄── uptime check hits /health every minute from several regions ────┘
      │               + Cloud Run request latency
      ▼
 email alert: "Get-A-Way is DOWN" / "Get-A-Way is SLOW"

 Terraform (terra/) creates everything above except the container image.
```

## Park pieces

| Piece | File | What it does |
|---|---|---|
| **The box** (container) | [Dockerfile](Dockerfile) | Python 3.12 slim image with the app and road data, running gunicorn as a non-root user |
| **The robot's recipe** (infrastructure as code) | [terra/](terra/) | Terraform creates the APIs, image registry, Cloud Run service, public access, deploy account, uptime check, email channel and both alert rules |
| **A pipeline** (CI/CD) | [.github/workflows/deploy.yml](.github/workflows/deploy.yml) | On every push to `main`: test, build, push, deploy, smoke test. Nothing reaches the site by hand. |
| Bonus: **serverless / autoscaling** | Cloud Run | Scales from 0 to N instances on its own, and is billed only while handling requests |

## Gauge and alarm

| | What | Where |
|---|---|---|
| **Gauge 1: availability** | Uptime check on `/health` every 60 s from several regions. `/health` plans a real route, so it only passes if the app actually works. | [terra/monitoring.tf](terra/monitoring.tf) |
| **Gauge 2: latency** | Cloud Run's built-in request latency | Cloud Run → getaway → Metrics |
| **Alarm 1: "Get-A-Way is DOWN"** | Emails me when fewer than half the check regions pass for a minute | `google_monitoring_alert_policy.down` |
| **Alarm 2: "Get-A-Way is SLOW"** | Emails me when the slowest 5% of requests take over 2 s for 5 minutes | `google_monitoring_alert_policy.slow` |

Would a customer notice? Yes: when DOWN fires, nobody can plan a route, and SLOW means waiting seconds for directions.

**To ring it on purpose:** `/health` waits `HEALTH_DELAY` seconds before answering.
```bash
gcloud run services update getaway --region us-east1 --update-env-vars HEALTH_DELAY=3    # SLOW email in ~10-15 min
gcloud run services update getaway --region us-east1 --update-env-vars HEALTH_DELAY=15   # DOWN email in ~5 min (checks time out at 10 s)
gcloud run services update getaway --region us-east1 --remove-env-vars HEALTH_DELAY      # back to normal; "resolved" email follows
```

## Rebuild from nothing

You need a Google account, Terraform, the gcloud CLI and a GitHub fork of this repo.

1. **Create a Google Cloud project** and link billing (the free tier covers this app).
2. **Log in:**
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   gcloud auth application-default login
   ```
3. **Create the infrastructure:**
   ```bash
   cd terra
   cp terraform.tfvars.example terraform.tfvars     # fill in project_id and alert_email
   terraform init
   terraform apply
   ```
   Then click the verification link that Google Cloud Monitoring emails you. Until the first deploy, the URL shows a placeholder "hello" page.
4. **Give GitHub a way to deploy:**
   ```bash
   gcloud iam service-accounts keys create ~/key.json \
     --iam-account github-deployer@YOUR_PROJECT_ID.iam.gserviceaccount.com
   ```
   In the GitHub repo, go to **Settings → Secrets and variables → Actions**:
   - add the secret `GCP_SA_KEY` with the whole contents of `key.json`;
   - add the variable `GCP_PROJECT` with your project ID.

   Then delete `~/key.json`.
5. **Deploy:** push to `main`, or click **Run workflow** on the Actions tab. When it finishes, `terraform output url` is the live site.

**Tear it down:** `cd terra && terraform destroy`

Not in Terraform on purpose: the project, billing, the deploy key (keeping it out of Terraform keeps the private key out of the state file) and the two GitHub settings.

## The three questions

**What's the monthly bill?** About **$0**. Everything fits in the free tiers:

| Line | This app |
|---|---|
| Compute | Cloud Run, billed only while handling a request; about 26,000 vCPU-seconds a month (mostly the uptime checks) against a 180,000 free tier |
| Memory | The road graph is held in each instance's memory (512 MB limit). No database. |
| Dev copies | None. One service; Terraform can destroy and rebuild it in one command. |
| Storage | Container images in Artifact Registry, about 160 MB each: a few cents at most |
| Egress | Small JSON responses and one HTML page. Map tiles come from OpenStreetMap, not my server. |

**Build vs. rent:** I built the router instead of renting Google's Routes API (about $5 per 1,000 requests at list price), because no rented router lets you draw police zones or ban left turns. I *rent* address search instead, from OpenStreetMap's free Nominatim service, behind a cache and a one-request-per-second limit.

**What breaks first?**
1. **Free outside services:** map tiles and address search come from OpenStreetMap's free servers, which aren't meant for heavy traffic. Typed search would fail first; clicking on the map would still work.
2. **CPU under a crowd:** each route is about 20 ms of pure Python on one worker per instance, with Cloud Run capped at its default instance count. A big burst of long routes would queue and trip the SLOW alarm.
3. **Cold starts:** the first request after a quiet spell has to start a container and load the graph. The every-minute uptime check mostly keeps one instance warm.
