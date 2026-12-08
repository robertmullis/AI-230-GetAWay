terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# Turn on the Google Cloud services this project uses
resource "google_project_service" "run" {
  service = "run.googleapis.com"
}

resource "google_project_service" "registry" {
  service = "artifactregistry.googleapis.com"
}

resource "google_project_service" "monitoring" {
  service = "monitoring.googleapis.com"
}

resource "google_project_service" "iam" {
  service = "iam.googleapis.com"
}

resource "google_project_service" "resourcemanager" {
  service = "cloudresourcemanager.googleapis.com"
}

# Where the Docker images get stored
resource "google_artifact_registry_repository" "images" {
  repository_id = "getaway"
  location      = var.region
  format        = "DOCKER"
  depends_on    = [google_project_service.registry]
}

# The account GitHub Actions logs in as to deploy
resource "google_service_account" "deployer" {
  account_id   = "github-deployer"
  display_name = "GitHub Actions deployer"
  depends_on   = [google_project_service.iam, google_project_service.resourcemanager]
}

resource "google_project_iam_member" "deployer_run" {
  project = var.project_id
  role    = "roles/run.admin"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_project_iam_member" "deployer_registry" {
  project = var.project_id
  role    = "roles/artifactregistry.writer"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_project_iam_member" "deployer_act_as" {
  project = var.project_id
  role    = "roles/iam.serviceAccountUser"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

# The app itself
resource "google_cloud_run_v2_service" "app" {
  name                = "getaway"
  location            = var.region
  deletion_protection = false

  template {
    containers {
      # placeholder image; GitHub Actions deploys the real one
      image = "us-docker.pkg.dev/cloudrun/container/hello"
    }
  }

  # GitHub Actions changes the image on every deploy, so Terraform shouldn't undo it
  lifecycle {
    ignore_changes = [template, client, client_version]
  }

  depends_on = [google_project_service.run]
}

# Let anyone on the internet open the site
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.app.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}